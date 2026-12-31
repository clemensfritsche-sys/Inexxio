"""►►► **Korrigieren und mahnen (E5a)** – Gutschrift, Storno, Rückzahlung, Mahnung, die Aufgaben «mahnen»,
«Betreibung» und «zurückbezahlen», Lieferstopp als Hinweis (Soll
``docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`` G1–G8, S1–S5, Z1–Z3, M1–M6; Invarianten I23–I27). ◄◄◄

Je Regel ein Test und eine Gegenprobe; die Zahlen sind die des MWST-Solls (``money_cases/mwst_soll.md``).
Die Karte (Webhook ``charge.refunded``) steht in ``test_karte.py``."""

from __future__ import annotations

import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import competences as comp
from app.domain import money
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import Document, MoneyEvent, MoneyLine, Reminder, UserProfile
from app.schemas.communication import MessageIn
from app.schemas.money import CancelIn, CreditIn, FeeIn, PartIn, ReminderIn, ServiceIn
from app.services import communication, credits, documents, invoices, offers, payments, reminders, tasks
from app.services import money as beleg
from tests import invariants
from tests.factories import document, house, new_person
from tests.runner import session
from tests.test_geld import _channel, line, make_order
from tests.test_offerte_schluss import _accept, _purge, content

D = Decimal


@pytest.fixture
def db():
    s = session()
    house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def staff(db):
    who = new_person(db, "admin", first_name="Rita", last_name="Beispiel")
    act(db, "person", who.object_id, "test")
    return who


def _order(db, staff, *lines, due_days=None, before="nothing", percent=None, customer=None):
    order = make_order(db, staff, content=content(before, percent), customer=customer)
    for ln in lines or (line(quantity="3", price="320.00"),):
        beleg.add_line(db, order.object_id, ln)
    if due_days is not None:
        beleg.set_terms(db, order.object_id, due_days)
    return order


def _two_rates():
    return (line(quantity="3", price="320.00"),
            line(text="Buch", quantity="2", price="45.50", tax_code="reduced"))


def _invoiced(db, staff, *lines, due_days=None, customer=None):
    order = _order(db, staff, *lines, due_days=due_days, customer=customer)
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    return order, beleg.voucher_of(db, order), doc


def _lines(db, event) -> dict[str, tuple[Decimal, Decimal]]:
    return {ln.tax_code: (ln.net, ln.tax) for ln in
            db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)}


def _pos(db, voucher, n: int) -> int:
    return [ln for ln in beleg.lines_of(db, voucher) if ln.pos == n][0].id


def _credit(db, staff, order, doc, mode="whole", reason="Mängel an der Lieferung", **kw):
    data = CreditIn(invoice=f"{doc.object_id:09d}", mode=mode, reason=reason, **kw)
    return credits.release(db, staff, order.object_id, data)


def _ok(db, *keys):
    found = {f.check.key: f for f in invariants.run(db, only=set(keys))}
    assert all(f.ok for f in found.values()), {k: f.violations for k, f in found.items()}


# ---------------------------------------------------------------------------
# Gutschrift (G1–G8)
# ---------------------------------------------------------------------------

def test_a_partial_credit_per_position_has_its_own_paper_and_event(db, staff):
    """MWST-Soll ``gutschrift_teil_position`` + Abnahme 1: Position 1, 1 von 3 Stück → 320.00 / 25.92 zum Satz
    der Rechnung; eigenes Papier (Faden Auftrag | Rechnung, «Rechnung vom», Grund), Geldereignis ``credit`` mit
    Journalnummer 1:1, offen 785.21. Gegenprobe ``gutschrift_nie_mehr``: noch einmal 3 Stück → abgewiesen, der
    Satz nennt den Rest «2 Stk, 640.00 netto zu 8.1 %»."""
    order, v, doc = _invoiced(db, staff, *_two_rates())
    assert payments.balance_of(db, v).open == D("1131.13")
    from app.schemas.money import CreditLineIn
    event, paper = _credit(db, staff, order, doc, mode="lines",
                           lines=[CreditLineIn(line=_pos(db, v, 1), quantity="1")])
    assert event.kind == "credit" and event.credits_id is not None and event.reason == "Mängel an der Lieferung"
    assert _lines(db, event) == {"normal": (D("320.00"), D("25.92"))}
    assert event.document_id == paper.id and event.journal_no == 2
    assert paper.art == "Gutschrift" and paper.name.startswith(f"Gutschrift {paper.object_id:09d}")
    b = payments.balance_of(db, v)
    assert b.open == D("785.21") and b.state == "partial" and b.credited == D("345.92")
    with pytest.raises(Invalid) as e:
        _credit(db, staff, order, doc, mode="lines", lines=[CreditLineIn(line=_pos(db, v, 1), quantity="3")])
    assert e.value.field == "lines.0.quantity" and "gutschreibbar sind noch 2 Stk, 640.00 netto zu 8.1 %" in e.value.detail
    assert documents.frozen_problem(db, paper)                          # G7: nie abgelöst, nie gelöscht
    _ok(db, "I17", "I18", "I19", "I23", "I24")


def test_the_credit_paper_names_its_invoice_and_reason(db, staff):
    """Abnahme 1: zuoberst in den Fakten der Faden «Auftrag …», «Rechnung …» (B1), in den Angaben «Rechnung vom <Datum>» und der Grund
    (escaped), «Gutschrift total», kein Zahlteil. Gegenprobe: das Rechnungspapier trägt einen Zahlteil."""
    order, v, doc = _invoiced(db, staff)
    c = credits.draft(db, staff, order.object_id, CreditIn(invoice=str(doc.object_id), reason="Kratzer <b>"))
    html = credits.paper(db, c, None)
    assert (f'<span class="ref">Auftrag</span><span class="ref num">{order.object_id:09d}</span>'
            f'<span class="ref">Rechnung</span><span class="ref num">{doc.object_id:09d}</span>') in html
    assert "Rechnung vom" in html and clock.written(clock.today()).split("\u00a0")[-1] in html
    assert "Kratzer &lt;b&gt;" in html and "Gutschrift total" in html
    assert "Empfangsschein" not in html
    assert "Empfangsschein" in invoices.paper(db, invoices._draft(db, _order(db, staff).object_id, ServiceIn()),
                                              None)


def test_credit_paper_has_payslip_with_rest(db, staff):
    """R1 Punkt 7: Rechnung 1037.76, Gutschrift 200.00 brutto → die Gutschrift trägt den Zahlteil über den neuen
    offenen Betrag 837.76 mit Referenz und Mitteilung der Rechnung und den Satz «Neu offen». Dieselbe Zahl zeigt
    danach die Mahnung (eine Rechenstelle, ``reminders.states``). Gegenprobe: ohne Gutschrift steht der Rest
    nicht so da."""
    from app.services import qrbill
    order, v, doc = _invoiced(db, staff)
    nr = f"{doc.object_id:09d}"
    data = CreditIn(invoice=nr, mode="rates", reason="Preisnachlass", rates=[_rate("normal", "200.00")])
    c = credits.draft(db, staff, order.object_id, data)
    assert c.rest == D("837.76")
    html = credits.paper(db, c, None)
    ref = qrbill.reference(nr)
    assert "Empfangsschein" in html and "837.76" in html and f"Rechnung {nr}" in html
    assert " ".join(ref[i:i + 4] for i in range(0, len(ref), 4)) in html
    assert credits.NEW_OPEN.format(amount="CHF 837.76", invoice=nr) in html
    _event, paper = credits.release(db, staff, order.object_id, data)
    assert "Empfangsschein" in documents.raw_of(db, paper).decode()
    [state] = reminders.of_voucher(db, v)
    assert state.open == D("837.76")
    assert credits.credit_note(db, doc) == (f"Offen sind noch CHF 837.76 (Gutschrift {paper.object_id:09d} vom "
                                            f"{clock.day(clock.today())}). Bitte mit dem Zahlteil der Gutschrift "
                                            "bezahlen – der Zahlteil dieser Rechnung gilt nicht mehr.")


def test_credit_whole_no_payslip(db, staff):
    """Ganz gutgeschrieben: nichts mehr offen – kein Zahlteil, kein Satz «Neu offen»."""
    order, _v, doc = _invoiced(db, staff)
    c = credits.draft(db, staff, order.object_id, CreditIn(invoice=str(doc.object_id), reason="Rücknahme"))
    assert c.rest == 0
    html = credits.paper(db, c, None)
    assert "Empfangsschein" not in html and "Neu offen" not in html
    assert credits.credit_note(db, doc) is None                         # noch keine Gutschrift
    _credit(db, staff, order, doc, reason="Rücknahme")
    assert credits.credit_note(db, doc) is None                         # nichts mehr offen


def test_credit_payslip_threshold_is_the_tolerance(db, staff):
    """R1-Prüfung 2: bleibt nach der Gutschrift höchstens die Toleranz offen (0.04), trägt sie keinen Zahlteil –
    dieselbe Schwelle wie die Mahnung (``InvoiceState.owed``). Gegenprobe: 0.06 offen → Zahlteil."""
    order, _v, doc = _invoiced(db, staff)
    nr = f"{doc.object_id:09d}"
    small = credits.draft(db, staff, order.object_id, CreditIn(invoice=nr, mode="rates", reason="Nachlass",
                                                               rates=[_rate("normal", "1037.72")]))
    assert small.rest == D("0.04") and not credits.carries_slip(small.rest)
    assert "Empfangsschein" not in credits.paper(db, small, None)
    more = credits.draft(db, staff, order.object_id, CreditIn(invoice=nr, mode="rates", reason="Nachlass",
                                                              rates=[_rate("normal", "1037.70")]))
    assert more.rest == D("0.06") and "Empfangsschein" in credits.paper(db, more, None)


def test_credit_note_only_while_the_slip_still_fits(db, staff):
    """R1-Prüfung 5: der Satz «mit dem Zahlteil der Gutschrift bezahlen» nur, solange der offene Rest genau der
    Betrag ihres Zahlteils ist. Nach einer Teilzahlung nur «Offen sind noch CHF …» ohne Zahlteil; wird die Zahlung
    gegengebucht, stimmt der Zahlteil wieder (Gegenprobe)."""
    order, v, doc = _invoiced(db, staff)
    _credit(db, staff, order, doc, mode="rates", reason="Nachlass", rates=[_rate("normal", "200.00")])
    assert "Zahlteil der Gutschrift" in credits.credit_note(db, doc)
    paid = payments.record(db, staff, v, day=clock.today(), amount=D("100.00"), method="bank")
    assert credits.credit_note(db, doc) == "Offen sind noch CHF 737.76."
    payments.reverse(db, staff, paid.id, reason="falsch erfasst")
    assert "Zahlteil der Gutschrift" in credits.credit_note(db, doc)


def test_credit_note_none_when_the_credit_had_no_slip(db, staff):
    """R1-Prüfung 5: bezahlt, dann gutgeschrieben (kein Zahlteil, nichts offen), dann die Zahlung gegengebucht –
    jetzt ist wieder etwas offen, aber die Gutschrift trug keinen Zahlteil: kein Satz, der auf ihn zeigt."""
    order, v, doc = _invoiced(db, staff)
    paid = payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    _credit(db, staff, order, doc, mode="rates", reason="Nachlass", rates=[_rate("normal", "200.00")])
    payments.reverse(db, staff, paid.id, reason="falsch erfasst")
    assert reminders.of_voucher(db, v)[0].owed
    assert credits.credit_note(db, doc) is None


def test_credit_after_payment_no_payslip(db, staff):
    """Schon bezahlt, dann gutgeschrieben: an der Rechnung ist nichts offen (es ist zu viel bezahlt) – kein
    Zahlteil."""
    order, v, doc = _invoiced(db, staff)
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    c = credits.draft(db, staff, order.object_id, CreditIn(invoice=str(doc.object_id), mode="rates",
                                                             reason="Preisnachlass", rates=[_rate("normal", "200.00")]))
    assert c.rest == 0 and "Empfangsschein" not in credits.paper(db, c, None)


def test_old_qr_after_credit_is_matched_as_overpayment(db, staff):
    """Zahlt der Kunde nach der Gutschrift trotzdem mit dem alten Zahlteil den alten Betrag, ordnet die Bankdatei
    über dieselbe Referenz zu (``matched``) – der Beleg ist danach überzahlt (Rückzahlung, E5a)."""
    from app.services import bank_file, qrbill
    from tests.test_bankdatei import _camt054, _entry, _tx
    order, v, doc = _invoiced(db, staff)
    nr = f"{doc.object_id:09d}"
    _credit(db, staff, order, doc, mode="rates", rates=[_rate("normal", "200.00")])
    raw = _camt054(_entry("1037.76", [_tx("1037.76", qrbill.reference(nr), kind="SCOR")], ref="OLD-QR"))
    company = order.company_object_id
    [row] = bank_file.preview(db, staff, company, raw)["rows"]
    assert row["state"] == "matched"
    bank_file.book(db, staff, company, raw, "camt.xml")
    assert payments.balance_of(db, v).state == "overpaid"


def test_rounding_leaves_no_rest(db, staff):
    """MWST-Soll ``gutschrift_rundung_rest``: 2 × 0.55 = 1.10 / 0.09; 1 Stück → 0.55 / 0.04, das zweite →
    0.55 / 0.05 (der Rest). Gegenprobe: ``tax_on`` allein gäbe 0.04 – ein Rappen bliebe."""
    from app.schemas.money import CreditLineIn
    order, v, doc = _invoiced(db, staff, line(quantity="2", price="0.55"))
    pos = _pos(db, v, 1)
    first, _ = _credit(db, staff, order, doc, mode="lines", lines=[CreditLineIn(line=pos, quantity="1")])
    second, _ = _credit(db, staff, order, doc, mode="lines", lines=[CreditLineIn(line=pos, quantity="1")])
    assert _lines(db, first) == {"normal": (D("0.55"), D("0.04"))}
    assert _lines(db, second) == {"normal": (D("0.55"), D("0.05"))}
    assert money.tax_on(D("0.55"), D("8.1"), "CHF") == D("0.04")
    assert payments.balance_of(db, v).open == 0
    [bill] = credits.bills(db, v)
    assert credits.credit_problem(db, v, bill)                         # ganz gutgeschrieben
    _ok(db, "I19", "I23", "I24")


def test_credit_by_rate_and_whole(db, staff):
    """«Betrag je Satz» brutto (Steuer aus dem Brutto, nie über den Rest) und «ganze Rechnung» (genau der
    Rest). Gegenprobe: über dem Rest → abgewiesen, der Satz nennt den Rest je Satz."""
    from app.schemas.money import CreditRateIn
    order, v, doc = _invoiced(db, staff, *_two_rates())
    event, _ = _credit(db, staff, order, doc, mode="rates", reason="Preisnachlass",
                       rates=[CreditRateIn(code="reduced", gross="50.00")])
    assert _lines(db, event) == {"reduced": (D("48.73"), D("1.27"))}
    with pytest.raises(Invalid) as e:
        _credit(db, staff, order, doc, mode="rates", rates=[CreditRateIn(code="reduced", gross="43.65")])
    assert e.value.field == "rates.0.gross" and "Gutschreibbar sind noch" in e.value.detail
    assert "CHF 42.27 netto zu 2.6 % (43.37 brutto)" in e.value.detail
    whole, _ = _credit(db, staff, order, doc)
    assert _lines(db, whole) == {"normal": (D("960.00"), D("77.76")), "reduced": (D("42.27"), D("1.10"))}
    assert payments.balance_of(db, v).open == 0
    with pytest.raises(Conflict) as e:
        _credit(db, staff, order, doc)
    assert e.value.code == "credit" and "ganz gutgeschrieben" in e.value.detail
    _ok(db, "I19", "I23", "I24")


def test_credit_needs_an_invoice_of_the_order_a_reason_and_the_right(db, staff):
    """G1/G5: nur eine Rechnung desselben Auftrags, Grund Pflicht, «je Position» nur an der Rechnung mit
    Positionen, nur wer Geld bucht. Gegenprobe: dieselbe Eingabe an der richtigen Rechnung geht."""
    order, v, doc = _invoiced(db, staff)
    other, _v2, other_doc = _invoiced(db, staff)
    with pytest.raises(Invalid) as e:
        _credit(db, staff, order, other_doc)
    assert e.value.field == "invoice"
    with pytest.raises(Invalid) as e:
        _credit(db, staff, order, doc, reason="   ")
    assert e.value.field == "reason"
    clerk = new_person(db, "employee", first_name="Lea", last_name="Lager")
    with pytest.raises(Forbidden):
        _credit(db, clerk, order, doc)
    assert _credit(db, staff, order, doc)[0].kind == "credit"


def test_lines_only_at_the_invoice_with_positions(db, staff):
    """G2: an einer Anzahlungsrechnung gibt es «je Position» nicht (Feld ``mode``), «Betrag je Satz» geht."""
    from app.schemas.money import CreditLineIn, CreditRateIn
    order = _order(db, staff, line(quantity="1", price="10000.00"), before="deposit", percent=30)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _ev, dep = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    v = beleg.voucher_of(db, order)
    with pytest.raises(Invalid) as e:
        _credit(db, staff, order, dep, mode="lines", lines=[CreditLineIn(line=_pos(db, v, 1), quantity="1")])
    assert e.value.field == "mode"
    event, _ = _credit(db, staff, order, dep, mode="rates", rates=[CreditRateIn(code="normal", gross="1081.00")])
    assert _lines(db, event) == {"normal": (D("1000.00"), D("81.00"))}


def test_the_confirmation_names_the_invoice_the_payment_went_to(db, staff):
    """R1-Prüfung 8: Anzahlungs- und danach Teilrechnung, dann eine Zahlung – sie geht der Reihe nach an die
    älteste offene (``money.open_per_invoice``): die Bestätigung nennt die Anzahlung, nicht die jüngste Rechnung.
    Nennt die Referenz der Zahlung die Teilrechnung (QR-Referenz), diese. Gegenprobe: ist die Anzahlung bezahlt,
    nennt die nächste Zahlung die Teilrechnung."""
    from app.services import qrbill
    order = _order(db, staff, line(quantity="1", price="10000.00"), before="deposit", percent=30)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _ev, dep = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    _ev, part = invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=20))
    v = beleg.voucher_of(db, order)
    some = payments.record(db, staff, v, day=clock.today(), amount=D("100.00"), method="bank")
    assert payments._invoice_of_payment(db, v, some).id == dep.id
    ref = qrbill.reference(f"{part.object_id:09d}")
    named = payments.record(db, staff, v, day=clock.today(), amount=D("50.00"), method="bank", reference=ref)
    assert payments._invoice_of_payment(db, v, named).id == part.id
    rest = reminders.of_voucher(db, v)[0].open
    payments.record(db, staff, v, day=clock.today(), amount=rest, method="bank")
    later = payments.record(db, staff, v, day=clock.today(), amount=D("10.00"), method="bank")
    assert payments._invoice_of_payment(db, v, later).id == part.id


def test_i23_catches_a_credit_over_the_invoice(db, staff, monkeypatch):
    """Gegenprobe I23: ohne die Schranke (``credit_problem`` sagt nie etwas) geht eine zweite Gutschrift über
    den Rest – I23 wird rot."""
    from app.schemas.money import CreditRateIn
    order, v, doc = _invoiced(db, staff)
    _credit(db, staff, order, doc)
    _ok(db, "I23")
    monkeypatch.setattr(money, "_credit_why", lambda *a, **k: None)                 # Bug-Form
    bill = credits.bills(db, v)[0]
    bill.left.append({"code": "normal", "rate": "8.10", "net": "0.00", "tax": "0.00"})
    monkeypatch.setattr(credits, "credit_problem", lambda *a, **k: None)
    monkeypatch.setattr(credits, "bills", lambda db_, v_: [bill])
    _credit(db, staff, order, doc, mode="rates", rates=[CreditRateIn(code="normal", gross="100.00")])
    [i23] = invariants.run(db, only={"I23"})
    assert not i23.ok


def test_i23_catches_a_credit_on_a_code_the_invoice_lacks(db, staff):
    """Gegenprobe I23 (Befund der Prüfung): eine Gutschrift zu einem Steuercode, den die Rechnung gar nicht hat,
    gilt gegen gestellt 0 – rot (vorher fiel sie durch den inneren JOIN)."""
    order, v, doc = _invoiced(db, staff)
    _ok(db, "I23")
    inv = db.query(MoneyEvent).filter(MoneyEvent.document_id == doc.id).one()
    invoices._issue(db, staff, order, v, kind="credit", art="Gutschrift", bill=beleg.billing(db, order),
                    html_of=lambda nr: f"<p>{nr}</p>", doc_date=clock.today(), service=(None, None),
                    rows=[{"code": "reduced", "rate": "2.60", "net": "1.00", "tax": "0.03"}],
                    gross=D("1.03"), credits=inv, reason="falsch")
    [i23] = invariants.run(db, only={"I23"})
    assert not i23.ok and "Satz reduced" in i23.violations[0]


def test_i24_catches_a_credit_of_a_foreign_invoice(db, staff):
    """Gegenprobe I24: eine Gutschrift, deren Rechnung zu einem anderen Beleg gehört → rot."""
    order, v, doc = _invoiced(db, staff)
    _other, _v2, other_doc = _invoiced(db, staff)
    _ok(db, "I24")
    foreign = db.query(MoneyEvent).filter(MoneyEvent.document_id == other_doc.id).one()
    invoices._issue(db, staff, order, v, kind="credit", art="Gutschrift", bill=beleg.billing(db, order),
                    html_of=lambda nr: f"<p>{nr}</p>", doc_date=clock.today(), service=(None, None),
                    rows=[{"code": "normal", "rate": "8.10", "net": "1.00", "tax": "0.08"}],
                    gross=D("1.08"), credits=foreign, reason="falsch")
    [i24] = invariants.run(db, only={"I24"})
    assert not i24.ok


def test_after_a_credit_the_overpayment_is_refunded_not_kept(db, staff):
    """Z3 + G8: bezahlt 1037.76, dann Gutschrift 345.92 → überzahlt; behalten lässt sich nichts (es gehört dem
    Kunden), «Rückzahlung erfassen» geht bis zur Überzahlung; die Aufgabe «zurückbezahlen» steht, bis
    zurückbezahlt ist. Gegenprobe: zu viel bezahlt ohne Gutschrift lässt sich behalten."""
    order, v, doc = _invoiced(db, staff)
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    _credit(db, staff, order, doc, mode="rates", rates=[_rate("normal", "345.92")])
    b = payments.balance_of(db, v)
    assert b.state == "overpaid" and b.open == D("-345.92")
    assert money.keepable(b) == 0 and money.keep_problem(b)
    with pytest.raises(Conflict) as e:
        payments.keep_overpayment(db, staff, v, day=clock.today())
    assert e.value.code == "keep"
    key = f"money-refund:{v.id}"
    assert key in {t.key for t in tasks.collect(db)}
    with pytest.raises(Conflict) as e:
        payments.refund(db, staff, v, day=clock.today(), amount=D("345.93"), method="bank")
    assert e.value.code == "refund" and e.value.field == "amount"
    view = beleg.view(db, order.object_id, staff)
    assert view["may_refund"] and view["refund_amount"] == "345.92" and not view["may_keep"]
    assert view["refund_payee"]["object_id"] == order.party_object_id
    r = payments.refund(db, staff, v, day=clock.today(), amount=D("345.92"), method="bank")
    assert r.kind == "refund" and payments.balance_of(db, v).state == "settled"
    assert key not in {t.key for t in tasks.collect(db)}
    with pytest.raises(Conflict):                                    # nichts mehr zu viel bezahlt
        payments.refund(db, staff, v, day=clock.today(), amount=D("1.00"), method="bank")
    payments.reverse(db, staff, r.id, reason="falsches Konto")          # gegenbuchbar wie eine Zahlung
    assert payments.balance_of(db, v).state == "overpaid"
    _ok(db, "I19", "I21")
    _o2, v2, _d2 = _invoiced(db, staff)
    payments.record(db, staff, v2, day=clock.today(), amount=D("1040.00"), method="bank")
    assert money.keep_problem(payments.balance_of(db, v2)) is None


def _rate(code, gross):
    from app.schemas.money import CreditRateIn
    return CreditRateIn(code=code, gross=gross)


def test_i25_catches_a_wrong_sign(db, staff, monkeypatch):
    """Gegenprobe I25 (I19 mit Gutschrift, Rückzahlung, Gebühr): ``SIGN[refund] = −1`` → rot."""
    order, v, doc = _invoiced(db, staff)
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    _credit(db, staff, order, doc, mode="rates", rates=[_rate("normal", "100.00")])
    payments.refund(db, staff, v, day=clock.today(), amount=D("100.00"), method="bank")
    _ok(db, "I19")
    monkeypatch.setitem(money.SIGN, "refund", -1)                                    # Bug-Form
    [i19] = invariants.run(db, only={"I19"})
    assert not i19.ok


# ---------------------------------------------------------------------------
# Storno (S1–S5)
# ---------------------------------------------------------------------------

def _deposit_paid(db, staff):
    order = _order(db, staff, line(quantity="1", price="10000.00"), before="deposit", percent=30)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    v = beleg.voucher_of(db, order)
    payments.record(db, staff, v, day=clock.today(), amount=D("3243.00"), method="bank")
    return order, v


def test_cancel_after_a_paid_deposit(db, staff):
    """MWST-Soll ``storno_nach_anzahlung`` + Abnahme 2: Gutschrift der Anzahlung 3000.00 / 243.00, Rechnung
    «Stornogebühr» 500.00 / 40.50; offen −2702.50 überzahlt → Rückzahlung → beglichen. Danach keine Offerte,
    keine Rechnung, keine Position; die Gebühr bleibt gutschreibbar; kein zweiter Storno."""
    order, v = _deposit_paid(db, staff)
    preview = credits.cancel_preview(db, staff, order.object_id,
                                     CancelIn(reason="Kunde verzichtet", fee=FeeIn(net="500.00", kind="remuneration", tax_code="normal")))
    assert [p["word"] for p in preview["papers"]] == ["Gutschrift", "Rechnung"]
    assert db.query(MoneyEvent).filter(MoneyEvent.kind == "credit").count() == 0    # Vorschau: nichts
    docs = credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde verzichtet", fee=FeeIn(net="500.00", kind="remuneration", tax_code="normal")))
    assert [d.art for d in docs] == ["Gutschrift", "Rechnung"]
    events = {e.kind: e for e in payments.events_of(db, v)}
    assert _lines(db, events["credit"]) == {"normal": (D("3000.00"), D("243.00"))}
    assert events["credit"].reason == "Storno"
    assert _lines(db, events["fee"]) == {"normal": (D("500.00"), D("40.50"))}
    b = payments.balance_of(db, v)
    assert b.open == D("-2702.50") and b.state == "overpaid" and money.keepable(b, cancelled=True) == 0
    view = beleg.view(db, order.object_id, staff)
    assert view["cancelled"] and view["cancelled_words"].startswith("Storniert am ")
    assert view["cancelled_reason"] and view["cancelled_by"]
    assert view["stage"] == "cancelled" and not view["may_cancel"] and not view["may_offer"]
    assert not view["may_issue"] and not view["may_edit"] and not view["may_deposit"]
    fee_row = [i for i in view["invoices"] if i["kind"] == "fee"][0]
    dep_row = [i for i in view["invoices"] if i["kind"] == "deposit"][0]
    assert fee_row["may_credit"] and not dep_row["may_credit"]
    for fn in (lambda: invoices.release(db, staff, order.object_id, ServiceIn()),
               lambda: offers.release(db, staff, order.object_id, None),
               lambda: beleg.add_line(db, order.object_id, line()),
               lambda: credits.cancel(db, staff, order.object_id, CancelIn(reason="noch einmal"))):
        with pytest.raises(Conflict) as e:
            fn()
        assert e.value.code == "cancelled"
    payments.refund(db, staff, v, day=clock.today(), amount=D("2702.50"), method="bank")
    assert payments.balance_of(db, v).state == "settled"
    _ok(db, "I17", "I18", "I19", "I23", "I24", "I26")


def test_cancel_without_an_invoice_refunds_the_prepayment(db, staff):
    """S4: ohne Rechnung entsteht keine Gutschrift; die Quittung bleibt Geld beim Beleg → überzahlt →
    Rückzahlung (verteilt wie die Zahlung). Gegenprobe: vor dem Storno ist die Vorauszahlung nicht zu viel."""
    order = _order(db, staff)
    v = beleg.voucher_of(db, order)
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert payments.balance_of(db, v).state == "settled"
    assert credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde zieht zurück")) == []
    b = payments.balance_of(db, v)
    assert b.state == "overpaid" and b.open == D("-1037.76")
    assert f"money-refund:{v.id}" in {t.key for t in tasks.collect(db)}
    r = payments.refund(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert _lines(db, r) == {"normal": (D("960.00"), D("77.76"))}
    assert payments.balance_of(db, v).state == "settled"
    assert not beleg.view(db, order.object_id, staff)["may_pay"]
    _ok(db, "I19", "I26")


def test_i26_catches_an_invoice_left_out_of_the_cancel(db, staff, monkeypatch):
    """Gegenprobe I26: der Storno lässt die Anzahlung aus (keine Gutschrift) → rot."""
    order, v = _deposit_paid(db, staff)
    real = credits.bills
    monkeypatch.setattr(credits, "bills", lambda db_, v_: real(db_, v_)[1:])                  # Bug-Form
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde verzichtet"))
    [i26] = invariants.run(db, only={"I26"})
    assert not i26.ok


def test_the_cancel_mail_carries_all_papers(db, staff):
    """Eine Mail mit allen Papieren des Storno, Betreff = das erste («Gutschrift <Nr>»); ihre Vorschau zieht
    keine Nummer. Gegenprobe: ohne Rechnung und Gebühr kein Papier – die Mail wird abgewiesen."""
    order, v = _deposit_paid(db, staff)
    data = {"order": order.object_id, "paper": "cancel",
            "cancel": {"reason": "Kunde verzichtet", "fee": {"net": "500.00", "kind": "remuneration", "tax_code": "normal"}}}
    msg_in = MessageIn(channel=_channel(db, staff), to=[order.party_object_id], subject="Storno",
                       body="Wie besprochen.", invoice=data)
    before = db.query(Document).count()
    communication.preview(db, msg_in, staff)
    assert db.query(Document).count() == before
    msg = communication.create(db, msg_in, staff)
    [credit_ev] = [e for e in payments.events_of(db, v) if e.kind == "credit"]
    first = db.get(Document, credit_ev.document_id)
    assert msg.subject == f"Gutschrift {first.object_id:09d}"
    bare = _order(db, staff)
    with pytest.raises(Invalid):
        communication.create(db, MessageIn(
            channel=_channel(db, staff), to=[bare.party_object_id], subject="Storno", body="x",
            invoice={"order": bare.object_id, "paper": "cancel", "cancel": {"reason": "weg"}}), staff)


def test_the_credit_mail_releases_the_credit(db, staff):
    """«Freigeben und senden»: die Mail stellt die Gutschrift, Betreff «Gutschrift <Nr>»."""
    order, v, doc = _invoiced(db, staff)
    msg = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="x", body="Anbei.",
        invoice={"order": order.object_id, "paper": "credit",
                 "credit": {"invoice": str(doc.object_id), "reason": "Preisnachlass"}}), staff)
    [ev] = [e for e in payments.events_of(db, v) if e.kind == "credit"]
    assert msg.subject == f"Gutschrift {db.get(Document, ev.document_id).object_id:09d}"


# ---------------------------------------------------------------------------
# Mahnung (M1–M6)
# ---------------------------------------------------------------------------

def _remind(db, staff, order, doc):
    return reminders.release(db, staff, order.object_id, ReminderIn(invoice=str(doc.object_id)))


def test_three_reminders_in_order_then_collection(db, staff, monkeypatch):
    """M1–M4 + Abnahme 3: Stufe 1 erst nach «Zahlbar bis», Stufe 2 erst nach der Frist von Stufe 1 (Satz mit
    Datum), Stufe 3, keine vierte; je ein Papier (kein Geldereignis) mit gross der Rechnungsnummer, offen und
    neuer Frist; Aufgabe «mahnen» je Stufe, danach «Betreibung», bis der Zahlungsbefehl liegt."""
    order, v, doc = _invoiced(db, staff, due_days=10)
    today = clock.today()
    due = today + timedelta(days=10)
    monkeypatch.setattr(clock, "today", lambda: due)
    with pytest.raises(Conflict) as e:
        _remind(db, staff, order, doc)
    assert e.value.code == "remind" and "gemahnt wird ab dem" in e.value.detail
    day = due + timedelta(days=1)
    monkeypatch.setattr(clock, "today", lambda: day)
    [task] = [t for t in tasks.collect(db) if t.key == f"money-due:{v.id}"]
    assert task.since == tasks.start_of(day) and task.competence == comp.BUERO
    jno = db.query(MoneyEvent).count()
    row, paper = _remind(db, staff, order, doc)
    assert row.level == 1 and paper.art == "Zahlungserinnerung" and db.query(MoneyEvent).count() == jno
    assert row.pay_until == day + timedelta(days=10) and row.open_amount == D("1037.76")
    html = reminders.paper(db, reminders.ReminderDraft(
        order=order, voucher=v, bill=beleg.billing(db, order), state=reminders.of_voucher(db, v)[0],
        level=2, word="2. Mahnung", doc_date=day), None)
    assert f"Rechnung {doc.object_id:09d} vom" in html and "Neue Frist" in html
    assert documents.frozen_problem(db, paper)
    assert f"money-due:{v.id}" not in {t.key for t in tasks.collect(db)}
    with pytest.raises(Conflict) as e:
        _remind(db, staff, order, doc)
    assert "die 2. Mahnung geht ab dem" in e.value.detail
    for level in (2, 3):
        day = row.pay_until + timedelta(days=1)
        monkeypatch.setattr(clock, "today", lambda d=day: d)
        assert f"money-due:{v.id}" in {t.key for t in tasks.collect(db)}
        row, paper = _remind(db, staff, order, doc)
        assert row.level == level and paper.art == money.REMIND_LEVELS[level - 1]
    inv = beleg.view(db, order.object_id, staff)["invoices"][0]
    assert inv["state"] == "overdue" and not inv["may_collect"] and inv["collect_part"] is None
    monkeypatch.setattr(clock, "today", lambda: row.pay_until + timedelta(days=1))
    with pytest.raises(Conflict) as e:
        _remind(db, staff, order, doc)
    assert "Betreibung" in e.value.detail
    key = f"money-collect:{doc.object_id:09d}"
    assert key in {t.key for t in tasks.collect(db)}
    # Dieselbe Regel am Knopf «Zahlungsbefehl ablegen» (Befund der Prüfung: die Aufgabe war nicht lösbar).
    inv = beleg.view(db, order.object_id, staff)["invoices"][0]
    assert inv["may_collect"] and inv["collect_part"] == f"money:collect-{doc.object_id:09d}"
    proof = document(db, raw=b"Zahlungsbefehl", name="Zahlungsbefehl")
    from app.services import fields
    fields.apply(db, actor=staff, doc=proof, object_id=order.object_id,
                 part=inv["collect_part"], field="money.collection")
    assert key not in {t.key for t in tasks.collect(db)}
    assert not beleg.view(db, order.object_id, staff)["invoices"][0]["may_collect"]
    _ok(db, "I27")


def test_a_paid_invoice_ends_the_reminders(db, staff, monkeypatch):
    """M6: bezahlt (oder gutgeschrieben) → keine Mahnung, keine Aufgabe; ein Teil bezahlt mahnt den Rest.
    Gegenprobe: offen → die Aufgabe steht."""
    order, v, doc = _invoiced(db, staff, due_days=0)
    day = clock.today() + timedelta(days=1)
    monkeypatch.setattr(clock, "today", lambda: day)
    assert f"money-due:{v.id}" in {t.key for t in tasks.collect(db)}
    payments.record(db, staff, v, day=clock.today(), amount=D("1000.00"), method="bank")
    row, _ = _remind(db, staff, order, doc)
    assert row.open_amount == D("37.76")
    payments.record(db, staff, v, day=clock.today(), amount=D("37.76"), method="bank")
    assert f"money-due:{v.id}" not in {t.key for t in tasks.collect(db)}
    with pytest.raises(Conflict) as e:
        _remind(db, staff, order, doc)
    assert "beglichen" in e.value.detail


def test_reminder_mail_subject_and_the_delivery_hint(db, staff, monkeypatch):
    """Abnahme 3: die Mail heisst «Zahlungserinnerung zur Rechnung <Nr>»; ab der 2. Mahnung sagt ein
    anderer Auftrag der Partei «2. Mahnung offen: Rechnung … – vor einer Lieferung klären». Gegenprobe: nach
    der 1. Mahnung kein Hinweis."""
    order, v, doc = _invoiced(db, staff, due_days=0)
    from app.services import people
    customer = people.by_object_id(db, order.party_object_id)
    other = _order(db, staff, customer=customer)
    day = clock.today() + timedelta(days=1)
    monkeypatch.setattr(clock, "today", lambda: day)
    msg = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="x", body="Bitte bezahlen.",
        invoice={"order": order.object_id, "paper": "reminder", "reminder": {"invoice": str(doc.object_id)}}),
        staff)
    [row] = db.query(Reminder).filter(Reminder.money_event_id == beleg.issued(db, v)[0].id).all()
    assert msg.subject == f"Zahlungserinnerung zur Rechnung {doc.object_id:09d}"
    assert beleg.view(db, other.object_id, staff)["delivery_hint"] is None
    monkeypatch.setattr(clock, "today", lambda: row.pay_until + timedelta(days=1))
    _remind(db, staff, order, doc)
    hint = beleg.view(db, other.object_id, staff)["delivery_hint"]
    assert hint == f"2. Mahnung offen: Rechnung {doc.object_id:09d} – vor einer Lieferung klären."
    assert beleg.view(db, order.object_id, staff)["delivery_hint"] is None
    inv = beleg.view(db, order.object_id, staff)["invoices"][0]
    assert inv["reminder"]["level"] == 3 and [r["level"] for r in inv["reminders"]] == [1, 2]


def test_i27_catches_a_reminder_before_the_deadline(db, staff, monkeypatch):
    """Gegenprobe I27: ohne die Fristprüfung geht Stufe 2 am Tag von Stufe 1 → rot."""
    order, v, doc = _invoiced(db, staff, due_days=0)
    day = clock.today() + timedelta(days=1)
    monkeypatch.setattr(clock, "today", lambda: day)
    _remind(db, staff, order, doc)
    _ok(db, "I27")
    monkeypatch.setattr(money, "remind_problem", lambda **k: None)                         # Bug-Form
    _remind(db, staff, order, doc)
    [i27] = invariants.run(db, only={"I27"})
    assert not i27.ok


def test_i27_catches_a_first_reminder_before_the_due_day(db, staff, monkeypatch):
    """Gegenprobe I27 (Befund der Prüfung): ohne die Fristprüfung geht Stufe 1 am Tag der Rechnung, vor
    «Zahlbar bis» → rot."""
    order, v, doc = _invoiced(db, staff, due_days=10)
    _ok(db, "I27")
    monkeypatch.setattr(money, "remind_problem", lambda **k: None)                         # Bug-Form
    _remind(db, staff, order, doc)
    [i27] = invariants.run(db, only={"I27"})
    assert not i27.ok and "vor dem Tag nach «Zahlbar bis»" in i27.violations[0]


# ---------------------------------------------------------------------------
# Über die Routen
# ---------------------------------------------------------------------------

@pytest.fixture
def http(db, staff, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


def test_the_routes(db, staff, http):
    """Gutschrift (Vorschau ohne Nummer, Freigabe), Storno-Vorschau, Rückzahlung, Mahnung (409 mit Satz) und
    der Abschnitt mit ``may_*`` / Satz je Handlung. Gegenprobe: eine Abweisung nennt ihr Feld."""
    order, v, doc = _invoiced(db, staff)
    base = f"/api/v1/erp/orders/{order.object_id}/money"
    r = http.get(base)
    assert r.status_code == 200
    body = r.json()
    [inv] = body["invoices"]
    assert inv["may_credit"] and inv["credit_left"][0]["gross"] == "1037.76"
    assert [x["quantity"] for x in inv["lines_left"]] == ["3"] and body["may_cancel"]
    assert inv["remind_why"] and not inv["may_remind"]
    r = http.post(f"{base}/credit/preview", json={"invoice": str(doc.object_id), "reason": "Mängel"})
    assert r.status_code == 200 and r.json()["number"] is None and "Gutschrift" in r.json()["html"]
    assert r.json()["lead"] == ("Gerne schicken wir Ihnen die Gutschrift über CHF 1'037.76 zu unserer Rechnung "
                                 f"{doc.object_id:09d}.\n\nIst noch etwas unklar, melden Sie sich jederzeit gerne.")
    r = http.post(f"{base}/credit", json={"invoice": str(doc.object_id), "mode": "rates", "reason": "Mängel",
                                          "rates": [{"code": "normal", "gross": "9999.00"}]})
    assert r.status_code == 400 and r.json()["field"] == "rates.0.gross"
    r = http.post(f"{base}/credit", json={"invoice": str(doc.object_id), "reason": "Mängel"})
    assert r.status_code == 200 and r.json()["kind"] == "credit"
    r = http.post(f"{base}/cancel/preview", json={"reason": "weg", "fee": {"net": "100.00", "kind": "remuneration", "tax_code": "normal"}})
    assert r.status_code == 200 and [p["word"] for p in r.json()["papers"]] == ["Rechnung"]
    r = http.post(f"{base}/refunds", json={"amount": "1.00", "method": "bank"})
    assert r.status_code == 409 and r.json()["code"] == "refund"
    r = http.post(f"{base}/reminder", json={"invoice": str(doc.object_id)})
    assert r.status_code == 409 and r.json()["code"] == "remind"
    r = http.post(f"{base}/cancel", json={"reason": "weg"})
    assert r.status_code == 200 and r.json()["money"]["cancelled"]


# ---------------------------------------------------------------------------
# Zwei gleichzeitige Gutschriften (G3 unter der Sperre)
# ---------------------------------------------------------------------------

def _committed_invoice():
    s = session()
    house(s)
    who = new_person(s, "admin", first_name="Gina", last_name="Gleichzeitig")
    act(s, "person", who.object_id, "test")
    order = _order(s, who)
    _ev, doc = invoices.release(s, who, order.object_id, ServiceIn())
    s.commit()
    out = order.object_id, who.id, doc.object_id
    s.close()
    return out


def _race(order_nr: int, staff_id: int, invoice: int, monkeypatch, wait: float = 2) -> list[str]:
    """Zwei Sitzungen schreiben gleichzeitig die ganze Rechnung gut; die erste wartet nach ihrer Prüfung auf
    die zweite – ohne Sperre prüfen beide, bevor eine schreibt."""
    met = threading.Barrier(2)
    real = invoices._issue

    def slow(*a, **k):
        try:
            met.wait(wait)
        except threading.BrokenBarrierError:
            pass
        return real(*a, **k)
    monkeypatch.setattr(invoices, "_issue", slow)
    out: list[str] = []

    def one():
        s = session()
        try:
            who = s.get(UserProfile, staff_id)
            act(s, "person", who.object_id, "test")
            credits.release(s, who, order_nr, CreditIn(invoice=str(invoice), reason="Mängel"))
            s.commit()
            out.append("ok")
        except (Invalid, Conflict) as exc:
            s.rollback()
            out.append(type(exc).__name__)
        finally:
            s.close()
    threads = [threading.Thread(target=one) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    return out


def _credited(order_nr: int) -> Decimal:
    s = session()
    v = beleg.voucher_of(s, beleg.order_of(s, order_nr))
    total = payments.balance_of(s, v).credited
    s.close()
    return total


def test_two_credits_at_once_never_exceed_the_invoice(monkeypatch):
    """Zwei gleichzeitige Gutschriften über die ganze Rechnung: eine geht durch, die andere wird abgewiesen.
    Gegenprobe ohne die Sperre vor dem Prüfen: beide gehen durch – zusammen das Doppelte."""
    order_nr, staff_id, invoice = _committed_invoice()
    try:
        assert sorted(_race(order_nr, staff_id, invoice, monkeypatch)) == ["Conflict", "ok"]
        assert _credited(order_nr) == D("1037.76")
    finally:
        _purge(order_nr, staff_id)
    monkeypatch.undo()
    order_nr, staff_id, invoice = _committed_invoice()
    try:
        monkeypatch.setattr(beleg, "lock", lambda db, order: None)                   # Bug-Form
        assert _race(order_nr, staff_id, invoice, monkeypatch, wait=20) == ["ok", "ok"]
        assert _credited(order_nr) == D("2075.52")
    finally:
        _purge(order_nr, staff_id)


# ---------------------------------------------------------------------------
# Befunde der unabhängigen Prüfung (E5a)
# ---------------------------------------------------------------------------

def test_writeoff_then_cancel_credits_nothing_and_refunds_nothing(db, staff, monkeypatch):
    """Befund 1, Fall 1: 1'081.00 gestellt, ganz ausgebucht, dann storniert. Eine Ausbuchung mindert wie eine
    Gutschrift – es bleibt nichts gutzuschreiben, der Storno stellt kein Papier, der Saldo bleibt 0 und
    zurückzuzahlen ist nichts (nie Geld, das nie kam). Gegenproben: ohne den Abzug der Ausbuchung schreibt der
    Storno 1'081.00 gut → I30 rot (die Rückzahlung bleibt trotzdem zu, nichts kam herein, keine Aufgabe); ohne
    die Schranke «nur was eingegangen ist» geht die Rückzahlung → I31 rot."""
    order, v, doc = _invoiced(db, staff, line(quantity="1", price="1000.00"))
    payments.write_off(db, staff, v, day=clock.today(), reason="Uneinbringlich")
    [bill] = credits.bills(db, v)
    assert bill.left == [] and "ausgebucht" in credits.credit_problem(db, v, bill)
    assert beleg.view(db, order.object_id, staff)["cancel_credits"] == 0
    assert credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg")) == {"papers": [], "lead": ""}
    assert credits.cancel(db, staff, order.object_id, CancelIn(reason="weg")) == []
    b = payments.balance_of(db, v)
    assert b.state == "settled" and money.refundable(b) == 0
    assert not beleg.view(db, order.object_id, staff)["may_refund"]
    assert f"money-refund:{v.id}" not in {t.key for t in tasks.collect(db)}
    _ok(db, "I19", "I26", "I30", "I31")
    w = [e for e in payments.events_of(db, v) if e.kind == "writeoff"][0]
    assert "storniert" in payments.reverse_problem(db, w)        # sonst wäre am stornierten Auftrag wieder offen

    order, v, doc = _invoiced(db, staff, line(quantity="1", price="1000.00"))
    payments.write_off(db, staff, v, day=clock.today(), reason="Uneinbringlich")
    monkeypatch.setattr(money, "writeoff_left", lambda lefts, off, currency="CHF": lefts)      # Bug-Form
    credits.cancel(db, staff, order.object_id, CancelIn(reason="weg"))
    b = payments.balance_of(db, v)
    assert b.open == D("-1081.00") and money.refundable(b) == 0
    assert f"money-refund:{v.id}" not in {t.key for t in tasks.collect(db)}
    with pytest.raises(Conflict) as e:
        payments.refund(db, staff, v, day=clock.today(), amount=D("1081.00"), method="bank")
    assert "nie eingegangen" in e.value.detail
    [i30] = invariants.run(db, only={"I30"})
    assert not i30.ok
    monkeypatch.setattr(money, "refundable", lambda b: -b.open if b.overpaid else D(0))        # Bug-Form
    payments.refund(db, staff, v, day=clock.today(), amount=D("1081.00"), method="bank")
    [i31] = invariants.run(db, only={"I31"})
    assert not i31.ok


def test_writeoff_then_whole_credit_refunds_what_was_paid(db, staff):
    """Befund 1, Fall 2 – nachgerechnet: gestellt 108.10 (100.00 + 8.10 MWST 8.1 %), bezahlt 100.00 (verteilt
    92.51 / 7.49, Steuer aus dem Brutto), der Rest 8.10 ausgebucht (7.49 / 0.61). Gutschreibbar bleibt je
    Netto und Steuer: 100.00 − 7.49 = 92.51 und 8.10 − 0.61 = 7.49, zusammen 100.00 – «ganze Rechnung» schreibt
    genau das gut. Saldo 108.10 − 100.00 − 8.10 − 100.00 = −100.00 (überzahlt); zurückzuzahlen höchstens
    min(100.00, bezahlt 100.00 − zurückbezahlt 0 − behalten 0) = 100.00 – das Geld, das kam; behalten lässt sich
    nichts (bezahlt < gestellt). Gutschrift + Ausbuchung = 108.10 = gestellt (I30); danach beglichen."""
    order, v, doc = _invoiced(db, staff, line(quantity="1", price="100.00"))
    pay = payments.record(db, staff, v, day=clock.today(), amount=D("100.00"), method="bank")
    assert _lines(db, pay) == {"normal": (D("92.51"), D("7.49"))}
    w = payments.write_off(db, staff, v, day=clock.today(), reason="Skonto")
    assert _lines(db, w) == {"normal": (D("7.49"), D("0.61"))}
    [bill] = credits.bills(db, v)
    assert [(r["net"], r["tax"]) for r in bill.left] == [("92.51", "7.49")]
    seen = credits.preview(db, staff, order.object_id, CreditIn(invoice=f"{doc.object_id:09d}", reason="Mängel"))
    assert seen["gross"] == "100.00"
    assert "Was Sie zu viel bezahlt haben, überweisen wir Ihnen zurück." in seen["lead"]
    ev, _ = _credit(db, staff, order, doc)
    assert _lines(db, ev) == {"normal": (D("92.51"), D("7.49"))}
    b = payments.balance_of(db, v)
    assert b.open == D("-100.00") and money.refundable(b) == D("100.00") and money.keepable(b) == 0
    view = beleg.view(db, order.object_id, staff)
    assert view["may_refund"] and view["refund_amount"] == "100.00" and view["refund_note"] is None
    assert f"money-refund:{v.id}" in {t.key for t in tasks.collect(db)}
    payments.refund(db, staff, v, day=clock.today(), amount=D("100.00"), method="bank")
    assert payments.balance_of(db, v).state == "settled"
    _ok(db, "I19", "I23", "I30", "I31")


def test_a_reversed_writeoff_frees_the_credit_rest(db, staff):
    """Befund 1: die Gegenbuchung einer Ausbuchung gibt den Rest wieder frei."""
    order, v, doc = _invoiced(db, staff)
    w = payments.write_off(db, staff, v, day=clock.today(), reason="Kulanz")
    assert credits.bills(db, v)[0].left == []
    payments.reverse(db, staff, w.id, reason="falsch ausgebucht")
    assert credits.bills(db, v)[0].left[0]["gross"] == "1037.76"


def test_one_rule_for_the_reason_and_the_refund_sentence(db, staff):
    """Befunde 8, 9: der Grund einer Gutschrift folgt ``money.reason_problem`` (``assert_reason``), Satz und
    Feld; eine Rückzahlung ≤ 0 sagt «Eine Rückzahlung ist grösser als 0.», nicht den Satz der Zahlung."""
    order, v, doc = _invoiced(db, staff)
    with pytest.raises(Invalid) as e:
        _credit(db, staff, order, doc, reason="   ")
    assert e.value.field == "reason" and e.value.detail == money.reason_problem(money.CREDIT, "")
    with pytest.raises(Invalid) as e:
        credits.draft(db, staff, order.object_id, CreditIn.model_construct(
            invoice=f"{doc.object_id:09d}", mode="whole", lines=[], rates=[], reason="x" * (money.REASON_MAX + 1)))
    assert e.value.field == "reason" and "zu lang" in e.value.detail
    with pytest.raises(Invalid) as e:
        payments.refund(db, staff, v, day=clock.today(), amount=D("0"), method="bank")
    assert e.value.field == "amount" and e.value.detail == "Eine Rückzahlung ist grösser als 0."
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, v, day=clock.today(), amount=D("0"), method="bank")
    assert e.value.detail.startswith("Eine Zahlung ist grösser als 0")


def test_a_refusal_names_its_path(db, staff):
    """Befund 7: eine Abweisung nennt den Pfad der Zeile – ``lines.<i>.quantity`` · ``lines.<i>.net`` ·
    ``lines.<i>.line`` · ``rates.<i>.gross`` · ``rates.<i>.code``."""
    from app.schemas.money import CreditLineIn, CreditRateIn
    order, v, doc = _invoiced(db, staff, *_two_rates())
    one, two = _pos(db, v, 1), _pos(db, v, 2)
    cases = [
        ("lines", {"lines": [CreditLineIn(line=one, quantity="1"), CreditLineIn(line=two, net="999.00")]},
         "lines.1.net"),
        ("lines", {"lines": [CreditLineIn(line=one, quantity="1"), CreditLineIn(line=one, quantity="1")]},
         "lines.1.line"),
        ("lines", {"lines": [CreditLineIn(line=two, quantity="1", net="1.00")]}, "lines.0"),
        ("rates", {"rates": [CreditRateIn(code="normal", gross="1.00"),
                             CreditRateIn(code="reduced", gross="99.00")]}, "rates.1.gross"),
        ("rates", {"rates": [CreditRateIn(code="normal", gross="1.00"),
                             CreditRateIn(code="normal", gross="2.00")]}, "rates.1.code"),
    ]
    for mode, kw, path in cases:
        with pytest.raises(Invalid) as e:
            _credit(db, staff, order, doc, mode=mode, **kw)
        assert e.value.field == path, (path, e.value.field, e.value.detail)


def test_the_state_of_an_invoice_comes_from_the_server(db, staff):
    """Befund 10: der Stand je Rechnung ist ``state`` (``money.invoice_state``): offen → beglichen; eine ganz
    gutgeschriebene «gutgeschrieben»; die Mail-Sätze der Gutschrift folgen dem Saldo danach (Befund 11)."""
    order, v, doc = _invoiced(db, staff)
    assert beleg.view(db, order.object_id, staff)["invoices"][0]["state"] == "open"
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert beleg.view(db, order.object_id, staff)["invoices"][0]["state"] == "settled"
    order, v, doc = _invoiced(db, staff)
    from app.schemas.money import CreditLineIn
    data = CreditIn(invoice=f"{doc.object_id:09d}", mode="lines", reason="Mängel",
                    lines=[CreditLineIn(line=_pos(db, v, 1), quantity="1")])
    assert credits.preview(db, staff, order.object_id, data)["lead"] == (
        f"Gerne schicken wir Ihnen die Gutschrift über CHF 345.92 zu unserer Rechnung {doc.object_id:09d}. "
        "Sie mindert den offenen Betrag auf CHF 691.84.\n\nIst noch etwas unklar, melden Sie sich jederzeit gerne.")
    _credit(db, staff, order, doc)
    [row] = beleg.view(db, order.object_id, staff)["invoices"]
    assert row["state"] == "credited" and not row["may_collect"]
    assert money.invoice_state(gross=D("10"), credited=D("4"), open_=D("6"), overdue=True) == "overdue"


def test_the_storno_mail_says_what_lies_in_it(db, staff):
    """Befund 11: der Satz der Storno-Mail nennt, was online steht; ohne Papier bietet der Abschnitt das Senden
    nicht an (``cancel_credits`` = 0, ohne Gebühr)."""
    assert money.storno_lead(credits=1, fee=False).startswith(
        "Wie besprochen haben wir den Auftrag storniert. Die Gutschrift können Sie online ansehen.\n\n")
    assert "Die Gutschriften und die Rechnung über die Stornogebühr können Sie online ansehen." in money.storno_lead(credits=2,
                                                                                                    fee=True)
    assert "Die Rechnung über die Stornogebühr können Sie online ansehen." in money.storno_lead(credits=0, fee=True)
    order, v = _deposit_paid(db, staff)
    assert beleg.view(db, order.object_id, staff)["cancel_credits"] == 1
    seen = credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(net="500.00", kind="remuneration", tax_code="normal")))
    assert "Die Gutschrift und die Rechnung über die Stornogebühr können Sie online ansehen." in seen["lead"]
    bare = _order(db, staff)
    assert beleg.view(db, bare.object_id, staff)["cancel_credits"] == 0


def _committed_order():
    s = session()
    house(s)
    who = new_person(s, "admin", first_name="Gina", last_name="Gleichzeitig")
    act(s, "person", who.object_id, "test")
    order = _order(s, who)
    s.commit()
    out = order.object_id, who.id
    s.close()
    return out


def _race_cancel(order_nr: int, staff_id: int, other, hook: tuple, monkeypatch, wait: float = 2) -> list[str]:
    """Storno und ``other`` gleichzeitig: der Storno beginnt, prüft und wartet vor dem Schreiben auf den anderen;
    ``hook`` (Modul, Name) ist die Stelle, an der ``other`` nach seiner Prüfung wartet. Mit der Sperre wartet
    ``other`` schon vor der Prüfung – und sieht danach den Storno."""
    import time

    met = threading.Barrier(2)

    def meet():
        try:
            met.wait(wait)
        except threading.BrokenBarrierError:
            pass
    real_draft, (mod, name) = credits.cancel_draft, hook
    real_hook = getattr(mod, name)

    def slow_draft(*a, **k):
        found = real_draft(*a, **k)
        meet()
        return found

    def slow_hook(*a, **k):
        meet()
        return real_hook(*a, **k)
    monkeypatch.setattr(credits, "cancel_draft", slow_draft)
    monkeypatch.setattr(mod, name, slow_hook)
    out: dict[str, str] = {}

    def run(label, fn):
        s = session()
        try:
            who = s.get(UserProfile, staff_id)
            act(s, "person", who.object_id, "test")
            fn(s, who)
            s.commit()
            out[label] = "ok"
        except (Invalid, Conflict) as exc:
            s.rollback()
            out[label] = getattr(exc, "code", None) or type(exc).__name__
        finally:
            s.close()
    first = threading.Thread(target=run, args=("cancel", lambda s, who: credits.cancel(
        s, who, order_nr, CancelIn(reason="weg"))))
    second = threading.Thread(target=run, args=("other", other))
    first.start()
    time.sleep(0.5)
    second.start()
    for t in (first, second):
        t.join(30)
    return [out.get("cancel", "?"), out.get("other", "?")]


@pytest.mark.parametrize("what", ["payment", "line"])
def test_nothing_slips_in_beside_a_cancel(monkeypatch, what):
    """Befund 5: eine Vorauszahlung bzw. eine Position gleichzeitig mit dem Storno – sie prüft «storniert?»
    unter derselben Sperre (``locks.JOURNAL``) und wird abgewiesen (409 ``cancelled``). Gegenprobe ohne die
    Sperre: beide gehen durch – Geld bzw. eine Position am stornierten Auftrag."""
    from app.core import locks

    def other(s, who):
        if what == "payment":
            v = beleg.voucher_of(s, beleg.order_of(s, order_nr))
            payments.record(s, who, v, day=clock.today(), amount=D("100.00"), method="bank")
        else:
            beleg.add_line(s, order_nr, line(text="Noch etwas"))
    hook = (payments, "_book") if what == "payment" else (beleg, "_apply")
    order_nr, staff_id = _committed_order()
    try:
        assert _race_cancel(order_nr, staff_id, other, hook, monkeypatch) == ["ok", "cancelled"]
    finally:
        _purge(order_nr, staff_id)
    monkeypatch.undo()
    order_nr, staff_id = _committed_order()
    try:
        monkeypatch.setattr(locks, "xact", lambda *a, **k: None)                            # Bug-Form
        assert _race_cancel(order_nr, staff_id, other, hook, monkeypatch, wait=20) == ["ok", "ok"]
    finally:
        _purge(order_nr, staff_id)
