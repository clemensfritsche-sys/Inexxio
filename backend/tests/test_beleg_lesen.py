"""►►► **Beleglesen – nie still falsch, keine Seite hält auf, der Lieferant erkannt** ◄◄◄ (Befunde 22.12.2026)

Zwei echte Rechnungen auf Dev: 400.00 + 32.40 wurde 832.40 (das Nettototal stand als steuerfreier Betrag daneben),
bei 60.00 + 4.86 fiel die Vorsteuer weg. Eine leere Rückseite eines Scans blieb für immer «noch nicht gelesen», jeder
Lauf bezahlte sie neu, und die Seiten danach kamen nie dran."""

from __future__ import annotations

import io
import random
import time
from datetime import date
from types import SimpleNamespace

import pytest
from PIL import Image

from app.domain import bill_reading
from app.domain.errors import Unavailable
from app.models import Document
from app.schemas.expenses import BillLineIn, CompanyExpensesOut
from app.services import ai, bill_supplier, documents, expenses, pages, reading, scan_pdf, sites
from tests.factories import new_firm, new_person
from tests.test_ausgaben import DAY, _bill, _home, _paper, _today, db, staff  # noqa: F401 – Fixtures

UID = "CHE-116.281.710"
IBAN = "CH93 0076 2011 6238 5295 7"
CHF = {"Währung": "CHF"}


# ─── 1. Die Beträge gehen auf, oder sie bleiben leer ─────────────────────────

def _read(**facts):
    return reading.bill_checked({**CHF, **{k.replace("_", " "): v for k, v in facts.items()}})


def _amounts(got):
    return {k: v for k, v in got.values.items() if k.startswith(("net_", "tax_"))}


NORMAL = {"net_normal": "400.00", "tax_normal": "32.40"}


@pytest.mark.parametrize("facts", [
    {"Gesamtbetrag": "432.40", "Netto 8.1 %": "400", "MWST 8.1 %": "32.40"},
    {"Gesamtbetrag": "432.40", "Netto 8.1 %": "400", "MWST 8.1 %": "32.40", "ohne MWST": "400"},        # Dev 1
    {"Gesamtbetrag": "432.40", "MWST 8.1 %": "32.40", "ohne MWST": "400"},                              # Dev 2
    {"Gesamtbetrag": "432.40", "Total exkl. MWST": "400", "Total MWST": "32.40"},
    {"Gesamtbetrag": "432.40", "MWST 8.1%": "32.40", "Total exkl. MWST": "400"},
    {"Gesamtbetrag": "432.40", "Netto 8.1 %": "432.40", "MWST 8.1 %": "32.40"},
    {"Gesamtbetrag": "432.40", "Netto 8.1 %": "400", "MWST 8.1 %": "32.40", "MWST 2.6 %": "0.00"},
])
def test_what_adds_up_is_taken(facts):
    got = reading.bill_checked({**CHF, **facts})
    assert _amounts(got) == NORMAL and got.doubts == {}


def test_net_and_total_alike_without_tax_is_without_vat():
    """Bug-Form: ein Lieferant ohne MWST – «gehen nicht auf (netto 500.00, Total 500.00)»."""
    got = reading.bill_checked({**CHF, "Gesamtbetrag": "500", "Total exkl. MWST": "500"})
    assert _amounts(got) == {"net_none": "500.00"} and "lines" not in got.doubts


def test_the_net_total_beside_its_net_without_printed_tax():
    """Ohne gedruckte MWST sagt nur das Weglassen des doppelten Nettos, was aufgeht."""
    got = reading.bill_checked({**CHF, "Gesamtbetrag": "432.40", "Netto 8.1 %": "400", "ohne MWST": "400"})
    assert _amounts(got) == {"net_normal": "400.00"} and not got.doubts


def test_a_tax_free_part_stays_one():
    """100.00 zu 8.1 % und 50.00 steuerfrei – ein echter 0-%-Anteil ist keine Verwechslung."""
    got = reading.bill_checked({**CHF, "Gesamtbetrag": "158.10", "Netto 8.1 %": "100", "MWST 8.1 %": "8.10",
                                "Total exkl. MWST": "150", "steuerfreier Betrag zu 0 %": "50"})
    assert _amounts(got) == {"net_normal": "100.00", "tax_normal": "8.10", "net_none": "50.00"} and not got.doubts


@pytest.mark.parametrize("facts, says", [
    ({"Gesamtbetrag": "500", "Netto 8.1 %": "400", "MWST 8.1 %": "32.40"}, "gehen nicht auf (netto 400.00, MWST 32.40, Total 500.00)"),
    ({"Gesamtbetrag": "119", "Total exkl. MWST": "100", "Total MWST": "19"}, "gehen nicht auf"),       # 19 % gibt es nicht
    ({"Gesamtbetrag": "60", "ohne MWST": "60", "Total MWST": "4.86"}, "gehen nicht auf"),              # Vorsteuer nie still weg
    ({"Netto 8.1 %": "400", "MWST 8.1 %": "32.40", "ohne MWST": "400"}, "gehen nicht auf"),            # zwei Lesarten
    ({"Gesamtbetrag": "432.40"}, "gelesen ist nur Total 432.40"),
])
def test_what_does_not_add_up_stays_empty_and_says_so(facts, says):
    got = reading.bill_checked({**CHF, **facts})
    assert _amounts(got) == {} and says in got.doubts["lines"] and got.doubts["lines"].startswith("Bitte prüfen: ")


def test_missing_total_or_currency_is_said():
    got = reading.bill_checked({"Netto 8.1 %": "400", "MWST 8.1 %": "32.40"})
    assert _amounts(got) == NORMAL and "Gesamtbetrag" in got.doubts["lines"] and "Währung" in got.doubts["currency"]
    assert reading.bill_checked({}).doubts == {}, "nichts gelesen: nichts zu prüfen"


def test_the_rate_is_the_one_of_the_bill_date():
    old = bill_reading.settle({"net_normal": "100.00", "tax_normal": "7.70", "amount": "107.70", "currency": "CHF"},
                              date(2026, 12, 1), date(2023, 5, 1))
    assert not old.doubts
    assert bill_reading.settle({"net_normal": "100.00", "tax_normal": "7.70", "amount": "107.70", "currency": "CHF"},
                               date(2026, 12, 1)).doubts, "heute sind es 8.1 %"


def test_the_ai_is_told_what_the_tax_free_field_is_not():
    said = reading._prompt([], [])
    assert "NIE das Total exkl. MWST" in said and "«ohne MWST»:" not in said
    assert set(reading.OLD_BILL_FIELDS).isdisjoint(reading.BILL_FIELDS)


def test_the_ai_is_told_that_a_till_receipt_is_a_bill_of_ours():
    """Kassenbon und Tankquittung sind Käufe von uns – als «Quittung» abgelegt, fragte sie niemand mehr zum Buchen."""
    said = reading._prompt([], ["Quittung", "Lieferantenrechnung"])
    assert "Kassenbon" in said and "nie art «Quittung»" in said and "Nummer des Bons" in said


# ─── 2. Eine Seite hält nie auf ──────────────────────────────────────────────

def _scan(db, n=3) -> Document:  # noqa: F811
    def page():
        buf = io.BytesIO()
        Image.new("RGB", (60, 80), (random.randrange(256), 9, 9)).save(buf, "PNG")
        return buf.getvalue()
    raw = scan_pdf.build([page() for _ in range(n)]) + f"%{random.random()}".encode()
    doc, _ = documents.file(db, raw=raw, filename="s.pdf", mime="application/pdf", art="Vertrag", name="Scan",
                            source="file", refs=[], actor=None, text="Vertrag")
    db.flush()
    return doc


class _Ki:
    """Die KI an der Leitung: je Seite eine Antwort – Text, eine Ausnahme, oder nichts."""

    def __init__(self, monkeypatch, said):
        self.said, self.asked = said, []
        monkeypatch.setattr(ai, "ready", lambda: True)
        monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)  # noqa: F811
        monkeypatch.setattr(ai, "_gate", lambda: "")
        monkeypatch.setattr(ai, "_client", lambda *a: None)
        monkeypatch.setattr(ai, "_turn", self.turn)

    def turn(self, client, on_text, on_step=None, *, messages, **kw):
        n = int(messages[0]["content"][1]["text"].split()[1])
        self.asked.append(n)
        got = self.said.get(n, f"Text {n}")
        if isinstance(got, Exception):
            raise got
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=got)] if got else [], stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=1, output_tokens=1))


def _run(db, doc):  # noqa: F811
    return pages._catch_up_one(db, doc, time.monotonic() + 60)


def test_an_empty_page_is_read_once(db, monkeypatch):  # noqa: F811
    doc, ki = _scan(db), _Ki(monkeypatch, {2: "[leer]"})
    assert _run(db, doc) == 3
    assert pages.split(doc.text) == {1: ("", "Text 1"), 2: (pages.EMPTY, ""), 3: ("", "Text 3")}
    assert _run(db, doc) == 0 and ki.asked == [1, 2, 3]
    assert pages.page_text(db, doc, 2) == (3, pages.EMPTY, "") and len(ki.asked) == 3


def test_a_failing_page_never_blocks_and_gives_up(db, monkeypatch):  # noqa: F811
    doc, ki = _scan(db), _Ki(monkeypatch, {2: ""})
    _run(db, doc)
    assert pages.split(doc.text)[3] == ("", "Text 3"), "die Seite danach kommt sofort dran"
    for _ in range(5):
        _run(db, doc)
    assert ki.asked == [1, 2, 3, 2, 2], "dreimal versucht, dann nie mehr bezahlt"
    assert pages.split(doc.text)[2] == (pages.UNREADABLE, "")
    assert pages.MISSING not in [note for note, _ in pages.split(doc.text).values()]


def test_a_page_the_pdf_cannot_give_counts_too(db, monkeypatch):  # noqa: F811
    doc, real = _scan(db), pages.pdf.image
    _Ki(monkeypatch, {})

    def image(raw, n, edge):
        if n == 2:
            raise Unavailable("Das PDF liess sich nicht lesen.")
        return real(raw, n, edge)
    monkeypatch.setattr(pages.pdf, "image", image)
    for _ in range(3):
        _run(db, doc)
    assert pages.split(doc.text)[2][0] == pages.UNREADABLE and pages.split(doc.text)[3][1] == "Text 3"


def test_an_outage_is_not_the_fault_of_the_page(db, monkeypatch):  # noqa: F811
    """Netz weg, Guthaben leer: eine Stunde Ausfall macht keine Seite «nicht lesbar»."""
    doc, ki = _scan(db), _Ki(monkeypatch, {n: ConnectionError("weg") for n in (1, 2, 3)})
    for _ in range(5):
        _run(db, doc)
    assert ki.asked == [1] * 5 and pages.split(doc.text)[1][0] == pages.MISSING
    ki.said = {}
    assert _run(db, doc) == 3


# ─── 3. Der Lieferant ────────────────────────────────────────────────────────

def _suggest(db, who, **read):  # noqa: F811
    got = bill_supplier.suggest(db, read, who)
    return got and got["object_id"]


def test_supplier_by_uid_then_name(db, staff):  # noqa: F811
    firm = new_firm(db, "Hydro Beleg", uid=UID)
    sites._rekey(firm)
    twin = new_firm(db, "Hydro Beleg", form="GmbH")
    db.flush()
    got = bill_supplier.suggest(db, {"party_uid": UID, "party_name": "Hydro Beleg GmbH"}, staff)
    assert got["object_id"] == firm.object_id and UID in got["why"], "die MWST-Nummer geht vor"
    assert _suggest(db, staff, party_name="HYDRO-BELEG GmbH") == twin.object_id
    assert _suggest(db, staff, party_name="Hydro Beleg") is None, "zwei heissen so: keiner"
    assert _suggest(db, staff, party_name="Hydro Beleg AG", party_uid="CHE-109.322.551") is None, "andere Nummer, andere Firma"
    assert _suggest(db, staff) is None


def test_supplier_is_never_one_of_ours(db, staff):  # noqa: F811
    own = sites.find_operator(db)
    assert _suggest(db, staff, party_name=sites.legal_name(own)) is None
    own.uid_number = UID
    sites._rekey(own)
    firm = new_firm(db, "Selten Gleich")
    db.flush()
    assert _suggest(db, staff, party_uid=UID) is None
    assert _suggest(db, staff, party_uid=UID, party_name="Selten Gleich AG") == firm.object_id, "unsere Nummer sagt nichts"


def _booked(db, staff, firm, kind="rent", number="R-1", **facts):  # noqa: F811
    home = _home(db)
    doc = _paper(db, home, name=number, facts=facts)
    line = [BillLineIn(kind="cost", text="Kosten", price="100.00", tax_code="normal")]
    expenses.book(db, staff, home, _bill(doc, firm.object_id, number=number, lines=line, cost_kind=kind), at_order=False)
    return doc


def test_supplier_by_the_account_of_an_earlier_bill(db, staff):  # noqa: F811
    firm, other = new_firm(db, "Konto Eins"), new_firm(db, "Konto Zwei")
    kinds = list(expenses.ck.KINDS)
    doc = _booked(db, staff, firm, kinds[0], IBAN=IBAN.replace(" ", ""))
    assert _suggest(db, staff, iban=IBAN) == firm.object_id
    clerk = new_person(db, "employee")
    assert _suggest(db, clerk, iban=IBAN) == firm.object_id
    doc.viewers = [staff.object_id]
    db.flush()
    assert _suggest(db, clerk, iban=IBAN) is None, "ein vertrauliches Papier verrät nichts"
    _booked(db, staff, other, kinds[0], number="R-2", IBAN=IBAN)
    assert _suggest(db, staff, iban=IBAN) is None, "zwei mit demselben Konto: keiner"


def test_the_form_comes_filled_and_nothing_is_booked(db, staff):  # noqa: F811
    """Die Ansicht der Gesellschaft liefert alles für einen Klick: Beträge, Lieferant, Kostenart wie beim letzten Mal."""
    firm, home = new_firm(db, "Miete Beleg"), _home(db)
    a, b = [k for k, c in expenses.ck.KINDS.items() if not c.retired][:2]
    _booked(db, staff, firm, a, "M-1")
    _booked(db, staff, firm, b, "M-2")
    doc = _paper(db, home, name="Miete M-3", facts={
        **CHF, "Name des Lieferanten": "Miete Beleg AG", "Rechnungsnummer": "M-3", "Rechnungsdatum": "2027-03-01",
        "Gesamtbetrag": "432.40", "Netto 8.1 %": "400.00", "MWST 8.1 %": "32.40", "ohne MWST": "400.00"})
    before = db.query(expenses.MoneyEvent).count()
    view = CompanyExpensesOut.model_validate(expenses.company_view(db, home, staff))
    got = next(d for d in view.documents if d.object_id == doc.object_id)
    assert (got.supplier.object_id, got.supplier.why, got.cost_kind, got.doubts) == (firm.object_id, "gleicher Name", b, {})
    assert (got.read.net_normal, got.read.tax_normal, got.read.net_none) == ("400.00", "32.40", None)
    assert db.query(expenses.MoneyEvent).count() == before
    out = expenses.preview(db, staff, home, _bill(doc, got.supplier.object_id, number=got.read.reference, lines=[
        BillLineIn(kind="cost", text="Miete", price=got.read.net_normal, tax_code="normal")],
        taxes=[("normal", got.read.tax_normal)], cost_kind=got.cost_kind), at_order=False)
    assert out["gross"] == "432.40" and out["hints"] == []


def test_a_rejection_counts_for_the_page_only_when_it_is_about_the_image(monkeypatch):
    """Bug-Form: ein Limit beim Anbieter (400) machte in drei Läufen jede Seite für immer «nicht lesbar»."""
    from app.services import ai, pages
    said = "Die KI weist die Anfrage ab (400): "
    monkeypatch.setattr(ai, "problem", lambda: said + "You have reached your specified API usage limits.")
    assert not pages._page_fault(1.0)
    monkeypatch.setattr(ai, "problem", lambda: said + "Could not process image")
    assert pages._page_fault(1.0)


# ─── 4. Das Konto des Lieferanten ────────────────────────────────────────────

QR_IBAN = "CH44 3199 9123 0008 8901 2"
OTHER = "CH66 0076 2011 6238 5295 8"


def _waits(db, staff, firm, name, account):  # noqa: F811
    """Eine gelesene Rechnung von ``firm``, die auf das Buchen wartet: (die Maske beim Öffnen, ihre Vorschau)."""
    home, kind = _home(db), next(iter(expenses.ck.KINDS))
    doc = _paper(db, home, name=name, facts={"MWST-Nummer": UID, **({"IBAN": account} if account else {})})
    view = CompanyExpensesOut.model_validate(expenses.company_view(db, home, staff))
    shown = expenses.preview(db, staff, home, _bill(doc, firm.object_id, number=name, cost_kind=kind), at_order=False)
    return next(d for d in view.documents if d.object_id == doc.object_id), shown


def test_a_new_account_of_a_known_supplier_is_said(db, staff):  # noqa: F811
    """Die MWST-Nummer stimmt, das Konto ist ein anderes als auf allen gebuchten Rechnungen: die Warnung, ohne Sperre."""
    firm, kind = new_firm(db, "Konto Bekannt", uid=UID), next(iter(expenses.ck.KINDS))
    sites._rekey(firm)
    db.flush()
    first, shown = _waits(db, staff, firm, "K-0", IBAN)
    assert first.supplier.object_id == firm.object_id and not first.account_note.changed and not shown["account_note"]["changed"]
    papers = [_booked(db, staff, firm, kind, "K-1", IBAN=IBAN.replace(" ", "")), _booked(db, staff, firm, kind, "K-2", IBAN=QR_IBAN)]
    for account in (IBAN, QR_IBAN, None):
        same, shown = _waits(db, staff, firm, f"K-3 {account}", account)
        assert same.supplier.object_id == firm.object_id and same.account_note is None and shown["account_note"] is None, account
    papers[0].viewers = [firm.object_id]                     # ein verschlossenes Papier: das Konto ist trotzdem bekannt
    db.flush()
    assert _waits(db, staff, firm, "K-4", IBAN)[0].account_note is None
    new, shown = _waits(db, staff, firm, "K-5", OTHER)
    assert new.supplier.why.startswith("gleiche MWST-Nummer") and new.read.iban == OTHER
    assert new.account_note.model_dump() == shown["account_note"] == {"changed": True, "text": bill_supplier.OTHER_ACCOUNT}
    assert "zuerst anrufen" in bill_supplier.OTHER_ACCOUNT
    _booked(db, staff, firm, kind, "K-6", IBAN=OTHER)         # gebucht ist es bekannt
    assert _waits(db, staff, firm, "K-7", OTHER)[0].account_note is None
