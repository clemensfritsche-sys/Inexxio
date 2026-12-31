"""►►► **E5 Runde 2 – Rechtsgrund der Stornogebühr, Gutschrift zur Quittung, Vorlage und Offerte** (Entscheide
``docs/konzept/neubau/e5-runde2-entscheide.md`` A1, A2; Invarianten I24, I32). ◄◄◄

* **A1**: die Stornogebühr verlangt ihren Rechtsgrund ohne Vorbelegung – Entgelt mit Steuercode, oder
  Schadenersatz ohne MWST (MWSTG Art. 18 Abs. 2 Bst. i): Satz 0, keine Zeile MWST auf dem Papier, der
  Grund steht am Storno (``cancellations.fee_kind``). Jede Abweisung nennt ihren Pfad.
* **A2**: eine Rückzahlung vor jeder Rechnung korrigiert die Quittung – Papier «Gutschrift zur Quittung <Nr>
  vom <Datum>» mit Netto und Steuer je Satz; danach rechnet keine Rechnung die zurückbezahlte Quittung an.
  Nach einer Rechnung (Gutschrift, doppelte Zahlung) bleibt die Rückzahlung ohne Papier.
* **D1–D5**: die Verrechnung als EINE Frage (Migration 224 bildet die alten Schalter ab), «Schlussrechnung
  stellen» als Aufgabe, «gültig bis» einmal auf dem Papier, die Anzahlung in der Offerte, Offerte ablehnen.

Je Regel die Gegenprobe."""

from __future__ import annotations

import importlib.util
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user, maybe_user
from app.core.database import get_db
from app.domain import competences as comp
from app.domain import gates, money
from app.domain import template as tpl
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import Cancellation, Document, Message, MoneyEvent, Rejection, Template, Version
from app.schemas.money import CancelIn, FeeIn, PartIn, RejectIn, ServiceIn
from app.services import communication, credits, documents, invoices, legal, objects, offers, payments, sites, tasks
from app.services import visitor
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import line
from tests.test_korrigieren_mahnen import _deposit_paid, _invoiced, _lines, _ok, _order, _two_rates
from tests.test_offerte_schluss import _accept, _sent_offer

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


@pytest.fixture
def http(db, staff, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


# ---------------------------------------------------------------------------
# A1 – der Rechtsgrund der Stornogebühr (die Annullierungsentschädigung immer wählbar, Inhaber 20.12.2026)
# ---------------------------------------------------------------------------

#: Die AGB-Fassung mit der Klausel Ziff. 12.2 (Inhaber H1).
CLAUSE_FROM = date(2026, 12, 24)


def _agb(db, on: date):
    """Die Vorlage der AGB, die ``on`` gilt, als Dokument im Feld ``company.agb`` der Gesellschaft – die
    nächste Offerte hält sie fest."""
    company = sites.find_operator(db)
    doc = legal._file_template(db, company, "agb", legal.template("agb", on), on, None)
    documents.set_field(db, document_object_id=doc.object_id, object_id=company.object_id, part=None,
                        field="company.agb")
    return doc


def _deposit_with_clause(db, staff):
    _agb(db, CLAUSE_FROM)
    return _deposit_paid(db, staff)


def test_the_new_agb_carry_the_clause_and_the_old_ones_do_not(db):
    """Die Vorlage vom 24.12.2026 trägt Ziff. 12.2 (10 %), Ziff. 6 mit der Mahngebühr bleibt, die Ziffern 1 bis 13
    behalten ihre Nummer (der Code und die Papiere nennen sie); die Fassung vom 28.11.2026 trägt sie
    nicht (die Aufgabe ``legal.outdated`` führt sie nach)."""
    new, old = legal.template("agb", CLAUSE_FROM), legal.template("agb", date(2026, 12, 20))
    assert new[0] == CLAUSE_FROM and old[0] == date(2026, 11, 28)
    assert "12.2 Rücktritt vor Fertigstellung" in new[1] and "Annullierungsentschädigung von 10 %" in new[1]
    assert "Mahngebühr" in new[1] and all(f"\n## {n}. " in new[1] for n in range(1, 14))
    assert "Rücktritt vor Fertigstellung" not in old[1]


def test_damages_without_clause_allowed(db, staff):
    """Die Annullierungsentschädigung geht auch mit AGB ohne Ziff. 12.2 (Prüfung entfernt, Inhaber 20.12.2026):
    die Gebühr trägt den Code ``damages`` (ohne MWST, ohne Vermerk). Ohne Rechtsgrund bleibt die Abweisung am
    Feld ``fee.kind`` (Gegenprobe: die Pflichtwahl bleibt)."""
    _agb(db, date(2026, 12, 20))
    order, v = _deposit_paid(db, staff)
    assert "damages_why" not in credits.view(db, order, v, staff)
    found = credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(
        net="500.00", kind="damages")))
    assert len(found["papers"]) == 2
    with pytest.raises(Invalid) as e:
        credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(net="500.00")))
    assert e.value.field == "fee.kind"


def test_a_remuneration_takes_the_code_of_the_lines(db, staff):
    """Die Vergütung erbrachter Leistung trägt den Code der Leistung: wählbar sind die Codes der Positionen
    (``fee_codes``) – im Inland die Sätze; ein Code ohne Position am Auftrag (Reverse Charge) abgewiesen."""
    order, v = _deposit_paid(db, staff)
    assert "normal" in credits.view(db, order, v, staff)["fee_codes"]
    with pytest.raises(Invalid) as e:
        credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(
            net="500.00", kind="remuneration", tax_code="reverse")))
    assert e.value.field == "fee.tax_code"

def test_the_fee_needs_its_legal_ground_without_a_default(db, staff):
    """Ohne Rechtsgrund abgewiesen am Feld ``fee.kind``; Entgelt ohne Steuercode an ``fee.tax_code``;
    Schadenersatz mit Steuercode ebenso; ein fremder Betrag an ``fee.net``. Gegenprobe: mit Grund geht es."""
    order, _v = _deposit_with_clause(db, staff)
    cases = [(FeeIn(net="500.00"), "fee.kind"),
             (FeeIn(net="500.00", kind="remuneration"), "fee.tax_code"),
             (FeeIn(net="500.00", kind="damages", tax_code="normal"), "fee.tax_code"),
             (FeeIn(net="500.00", kind="remuneration", tax_code="damages"), "fee.tax_code"),
             (FeeIn(net="500.00", kind="gift"), "fee.kind"),
             (FeeIn(net="0", kind="damages"), "fee.net")]
    for fee, field in cases:
        with pytest.raises(Invalid) as e:
            credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg", fee=fee))
        assert e.value.field == field, (fee, e.value)
    seen = credits.cancel_preview(db, staff, order.object_id,
                                  CancelIn(reason="weg", fee=FeeIn(net="500.00", kind="damages")))
    assert len(seen["papers"]) == 2


def test_a_fee_as_damages_carries_no_vat(db, staff):
    """MWST-Soll ``storno_schadenersatz``: Gebühr 500.00 als Schadenersatz → Code ``damages``, Satz 0, Steuer
    0; das Papier ohne Zeile «MWST» und ohne Vermerk (G), die Zeile nennt die Klausel; der Storno hält den
    Grund fest; offen −2743.00, die Rückzahlung gleicht aus. Gegenprobe: als Vergütung trägt dieselbe Gebühr
    40.50 Steuer und eine Zeile MWST."""
    order, v = _deposit_with_clause(db, staff)
    docs = credits.cancel(db, staff, order.object_id,
                          CancelIn(reason="Kunde tritt zurück", fee=FeeIn(net="500.00", kind="damages")))
    fee = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == v.id, MoneyEvent.kind == "fee").one()
    assert _lines(db, fee) == {"damages": (D("500.00"), D("0.00"))}
    html = documents.raw_of(db, docs[-1]).decode()
    assert '<span class="k">MWST' not in html and '<span class="k">Netto' not in html
    assert "nicht der MWST unterliegend" not in html and "Annullierungsentschädigung" in html and "Ziff. 12.2" not in html
    row = db.query(Cancellation).filter(Cancellation.voucher_id == v.id).one()
    assert row.fee_kind == "damages" and row.fee_event_id == fee.id
    b = payments.balance_of(db, v)
    assert b.state == "overpaid" and b.open == D("-2743.00")
    payments.refund(db, staff, v, day=clock.today(), amount=D("2743.00"), method="bank")
    assert payments.balance_of(db, v).state == "settled"
    _ok(db, "I17", "I18", "I19", "I23", "I24", "I26", "I30", "I31", "I32")
    other, _w = _deposit_paid(db, staff)
    paper = credits.cancel_preview(db, staff, other.object_id, CancelIn(
        reason="x", fee=FeeIn(net="500.00", kind="remuneration", tax_code="normal")))["papers"][-1]["html"]
    assert '<span class="k">MWST' in paper


def test_damages_is_never_a_position_code(db, staff):
    """Der Code ``damages`` gibt es nur an der Stornogebühr – an einer Position abgewiesen. Gegenprobe:
    ``normal`` geht."""
    found = money.line_problem(kind="service", code="damages", price=D("1"), zero_reason=None,
                               allowed=("normal", "damages"))
    assert found and found[0] == "tax_code"
    assert money.line_problem(kind="service", code="normal", price=D("1"), zero_reason=None,
                              allowed=("normal",)) is None


def test_the_cancellation_row_names_its_ground_exactly_when_there_is_a_fee(db, staff):
    """Der Check der Datenbank: ``fee_kind`` genau dann, wenn eine Gebühr da ist. Gegenprobe: ohne Gebühr
    mit Grund scheitert das Schreiben."""
    order, v = _deposit_paid(db, staff)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="weg"))
    row = db.query(Cancellation).filter(Cancellation.voucher_id == v.id).one()
    assert row.fee_kind is None
    with pytest.raises(Exception):
        with db.begin_nested():
            db.execute(text("UPDATE cancellations SET fee_kind = 'damages' WHERE id = :i"), {"i": row.id})


# ---------------------------------------------------------------------------
# A2 – Gutschrift zur Quittung
# ---------------------------------------------------------------------------

def _prepaid(db, staff, *lines, amount="1037.76"):
    order = _order(db, staff, *lines)
    v = beleg.voucher_of(db, order)
    paid = payments.record(db, staff, v, day=clock.today(), amount=D(amount), method="bank")
    return order, v, paid


def test_cancel_with_a_prepayment_refunds_with_a_credit_to_the_receipt(db, staff):
    """Storno ohne Rechnung, die Vorauszahlung zurück: die Rückzahlung trägt das Papier «Gutschrift zur
    Quittung <Nr> vom <Datum>» (Feld ``money.credit``), Netto und Steuer je Satz wie die Quittung, zeigt auf
    die Zahlung und lässt sich nicht gegenbuchen. Gegenprobe I32: eine Rückzahlung ohne Papier an einem
    solchen Beleg macht sie rot."""
    order, v, paid = _prepaid(db, staff)
    receipt = db.get(Document, paid.document_id)
    assert credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde zieht zurück")) == []
    r = payments.refund(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert r.credits_id == paid.id and r.document_id is not None
    assert _lines(db, r) == {"normal": (D("960.00"), D("77.76"))}
    paper = db.get(Document, r.document_id)
    assert paper.art == "Gutschrift"
    html = documents.raw_of(db, paper).decode()
    lead = payments.receipt_credit_lead(f"{receipt.object_id:09d}", paid.doc_date)
    assert f'<p class="lead">{lead}</p>' in html and lead.startswith(f"Gutschrift zur Quittung {receipt.object_id:09d} vom ")
    assert '<span class="k">MWST' in html and '<span class="k">Netto' in html
    assert f'<span class="ref">Quittung</span><span class="ref num">{receipt.object_id:09d}</span>' in html
    assert payments.reverse_problem(db, r)
    assert not [e for e in payments.events_out(db, v, staff) if e["id"] == r.id][0]["can_reverse"]
    with pytest.raises(Conflict):
        payments.reverse(db, staff, r.id, reason="falsch")
    assert payments.balance_of(db, v).state == "settled"
    _ok(db, "I17", "I19", "I24", "I26", "I31", "I32")
    # Gegenprobe: dieselbe Rückzahlung ohne Papier (die alte Form) → I32 rot.
    other, w, _p = _prepaid(db, staff)
    credits.cancel(db, staff, other.object_id, CancelIn(reason="weg"))
    monkey = payments._receipt_portions
    payments._receipt_portions = lambda *a, **k: []                                     # Bug-Form
    try:
        payments.refund(db, staff, w, day=clock.today(), amount=D("1037.76"), method="bank")
    finally:
        payments._receipt_portions = monkey
    [i32] = invariants.run(db, only={"I32"})
    assert not i32.ok


def test_a_part_refund_spreads_like_the_receipt_and_the_final_invoice_counts_the_rest(db, staff):
    """Zwei Sätze, zu viel vorausbezahlt: die Rückzahlung des Zuviel verteilt sich je Satz wie die Quittung;
    die spätere Rechnung rechnet nur an, was von der Quittung noch steht. Gegenprobe I32: eine Rückzahlung
    über die Quittung hinaus macht sie rot."""
    order, v, paid = _prepaid(db, staff, *_two_rates(), amount="1200.00")
    # 1037.76 + 93.37 = 1131.13 gefordert, 68.87 zu viel.
    b = payments.balance_of(db, v)
    assert b.state == "overpaid" and b.open == D("-68.87")
    r = payments.refund(db, staff, v, day=clock.today(), amount=D("68.87"), method="bank")
    assert r.credits_id == paid.id and set(_lines(db, r)) == {"normal", "reduced"}
    left = payments.receipts(db, v)
    assert left[0]["gross"] == D("1131.13")
    preview = invoices.preview(db, order.object_id, ServiceIn())
    import re
    shown = re.sub(r"<[^>]+>", " ", preview["html"])
    assert "Bereits erhalten: Quittung" in shown and "−1&#x27;131.13" in shown
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert payments.balance_of(db, v).state == "settled"
    _ok(db, "I19", "I24", "I31", "I32")
    # Gegenprobe: eine Rückzahlung, die im Satz «reduced» mehr nimmt, als die Quittung trug (Bug-Form der
    # Verteilung: 200.00 netto statt höchstens 91.00).
    other, w, paid2 = _prepaid(db, staff, *_two_rates(), amount="1200.00")
    real = payments._receipt_portions
    payments._receipt_portions = lambda db_, voucher, amount, day: [
        (paid2, [{"code": "reduced", "rate": "2.60", "net": "200.00", "tax": "5.20", "gross": "205.20",
                  "word": "x", "note": None}])]
    try:
        payments.refund(db, staff, w, day=clock.today(), amount=D("68.87"), method="bank")
    finally:
        payments._receipt_portions = real
    [i32] = invariants.run(db, only={"I32"})
    assert not i32.ok


def test_after_an_invoice_a_refund_has_no_paper(db, staff):
    """Nach einer Rechnung (doppelt bezahlt) bleibt die Rückzahlung ohne Papier und gegenbuchbar.
    Gegenprobe: vor der Rechnung trägt sie eins (oben)."""
    order, v, doc = _invoiced(db, staff)
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank", sure=True)
    r = payments.refund(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert r.document_id is None and r.credits_id is None
    assert payments.reverse_problem(db, r) is None
    _ok(db, "I24", "I31", "I32")


# ===========================================================================
# D – Vorlage und Offerte (D1 Verrechnung, D2 Schlussrechnung fällig, D3 gültig bis, D4 Anzahlung,
# D5 ablehnen)
# ===========================================================================



def _keys(db) -> set[str]:
    return {t.key for t in tasks.collect(db)}


def _reject(db, staff, order, **kw):
    data = {"name": "Hans Muster", "via": "phone", **kw}
    return offers.reject_by_hand(db, staff, order.object_id, RejectIn(**data))


@pytest.fixture
def pub(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    visitor.reset()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[maybe_user] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(maybe_user, None)
    visitor.reset()


# ---------------------------------------------------------------------------
# D1 – die Verrechnung ist EINE Frage
# ---------------------------------------------------------------------------

def test_billing_is_one_question_and_the_old_switches_are_gone():
    """Vier Wahlen, ohne Vorbelegung (eine Lücke, T1); die alten Schalter «Geld vorher» und «Rechnung am
    Schluss» weist die Form ab – ein widersprüchliches Paar lässt sich nicht mehr sagen. Gegenprobe: mit
    Wahl ist die Fassung frei."""
    assert tpl.BILLING == ("none", "at_end", "offer", "deposit")
    assert tpl.empty()["billing"] is None and tpl.gaps(tpl.empty())
    for old in ({"money_before": "deposit", "deposit_percent": 30}, {"end": {"invoice": "none"}}):
        with pytest.raises(Invalid) as e:
            tpl.clean(old)
        assert e.value.field == "content" and "Unbekannter Teil" in e.value.detail
    with pytest.raises(Invalid) as e:
        tpl.clean({"billing": "later"})
    assert e.value.field == "content.billing"
    for choice in tpl.BILLING:
        body = {"billing": choice, **({"deposit_percent": 30} if choice == "deposit" else {})}
        assert tpl.release_problem(tpl.clean(body), "Grund") is None
    assert [tpl.money_before({"billing": c}) for c in tpl.BILLING] == ["nothing", "nothing", "offer", "deposit"]
    assert [tpl.invoices_at_end({"billing": c}) for c in tpl.BILLING] == [False, True, True, True]


def test_no_invoice_means_no_final_no_deposit_no_partial_and_no_main_button(db, staff):
    """«Keine Rechnung» (T7): weder Schluss- noch Teil- noch Anzahlungsrechnung (Code ``gate_T7``), kein
    Hauptknopf. Gegenprobe: mit ausgeschaltetem T7 ginge die Teilrechnung durch; «Rechnung am Schluss»
    zeigt den Knopf «Rechnung stellen»."""
    order = _order(db, staff, before="none")
    assert tpl.billing(beleg.content_of(db, order)) == "none"
    for kind in ("partial", "deposit"):
        with pytest.raises(Invalid) as e:
            invoices.part_preview(db, order.object_id, kind, PartIn(percent=10))
        assert e.value.code == "gate_T7"
    with pytest.raises(Invalid) as e:
        invoices.preview(db, order.object_id, ServiceIn())
    assert e.value.code == "gate_T7"
    view = beleg.view(db, order.object_id, staff)
    assert view["next"] is None and not view["may_partial"] and view["billing"] == "none"
    with gates.off("T7"):
        assert invoices.part_preview(db, order.object_id, "partial", PartIn(percent=10))["html"]
    plain = _order(db, staff)
    assert beleg.view(db, plain.object_id, staff)["next"] == "invoice"


def _migration():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "224_verrechnung_ablehnung.py"
    spec = importlib.util.spec_from_file_location("m224", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_migration_maps_every_old_pair_to_one_billing(db, staff):
    """Migration 224 bildet jede alte Fassung ab: Geld vorher bleibt (auch neben «keine Rechnung» – das
    widersprüchliche Paar), sonst die Wahl am Schluss; ohne Wahl bleibt die Lücke; ein Anteil ohne Anzahlung
    fällt weg. Gegenprobe: unabgebildet liest der Code die alte Form nicht (eine Lücke)."""
    cases = [({"money_before": "nothing", "end": {"invoice": "none"}}, "none"),
             ({"money_before": "nothing", "end": {"invoice": "at_end"}}, "at_end"),
             ({"end": {"invoice": "at_end"}}, "at_end"),
             ({"money_before": "offer", "end": {"invoice": "at_end"}}, "offer"),
             ({"money_before": "offer", "end": {"invoice": "none"}}, "offer"),
             ({"money_before": "deposit", "deposit_percent": 30, "end": {"invoice": "none"}}, "deposit"),
             ({"money_before": "nothing", "end": {"invoice": None}}, None)]
    t = Template(object_id=objects.next_object_id(db, "template"), name=None)
    db.add(t)
    db.flush()
    rows = []
    for n, (old, _want) in enumerate(cases, start=1):
        v = Version(thing_object_id=t.object_id, n=n, name="Alt", content={"start": {"pieces": "none"},
                    "steps": [], **old}, reason="alt", released_by=staff.id)
        db.add(v)
        rows.append(v)
    db.flush()
    assert tpl.billing(rows[1].content) is None and tpl.gaps(rows[1].content)     # Gegenprobe: alte Form
    db.execute(text(_migration().VERSIONS_SQL))
    for v, (_old, want) in zip(rows, cases):
        db.refresh(v)
        assert tpl.billing(v.content) == want, (v.content, want)
        assert "money_before" not in v.content and "end" not in v.content
    assert rows[5].content["deposit_percent"] == 30
    assert "deposit_percent" not in rows[4].content


# ---------------------------------------------------------------------------
# D2 – die Aufgabe «Schlussrechnung stellen»
# ---------------------------------------------------------------------------

def test_the_final_invoice_is_due_after_the_end_date_with_an_acceptance(db, staff):
    """«Fertig bis» vorbei, Zusage da, keine Schlussrechnung → Aufgabe am Auftrag (Büro, «geld»). Gegenproben:
    vor dem Termin keine, ohne Zusage keine, nach der Schlussrechnung keine."""
    order = _order(db, staff, before="offer")
    key = f"money-next:{order.object_id}:invoice"
    order.due = clock.today() - timedelta(days=1)
    db.flush()
    offers.release(db, staff, order.object_id, None)
    assert key not in _keys(db)                                            # ohne Zusage keine
    _accept(db, staff, order)
    [task] = [t for t in tasks.collect(db) if t.key == key]
    assert task.object_id == order.object_id and task.part == offers.PART and task.competence == comp.BUERO
    order.due = clock.today()
    db.flush()
    assert key not in _keys(db)                                            # «fertig bis» heute: noch nicht
    order.due = clock.today() - timedelta(days=3)
    db.flush()
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert key not in _keys(db)


def test_a_deposit_invoice_also_makes_the_final_invoice_due(db, staff):
    """Mit gestellter Anzahlungsrechnung ist die Schlussrechnung nach «Fertig bis» ebenso fällig."""
    order = _order(db, staff, line(quantity="1", price="1000.00"), before="deposit", percent=30)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn())
    order.due = clock.today() - timedelta(days=1)
    db.flush()
    assert f"money-next:{order.object_id}:invoice" in _keys(db)


# ---------------------------------------------------------------------------
# D3 – «gültig bis» steht nur einmal auf dem Papier
# ---------------------------------------------------------------------------

def test_valid_until_stands_once_on_the_paper(db, staff):
    """Das Datum steht in den Angaben – der Satz darunter wiederholt es nicht (OR 3). Gegenprobe: das
    ausgeschriebene Datum steht nirgends."""
    order = _order(db, staff)
    until = clock.today() + timedelta(days=14)
    html = offers.preview(db, order.object_id, until)["html"]
    assert html.count(clock.day(until)) == 1
    assert clock.written(until) not in html


# ---------------------------------------------------------------------------
# D4 – die Offerte trägt die Anzahlung
# ---------------------------------------------------------------------------

def test_the_offer_carries_the_deposit_from_the_template_or_as_an_amount(db, staff):
    """Vorbelegt mit dem Anteil der Fassung; wahlweise ein Betrag; festgehalten an der Offerte und auf dem
    Papier. Abgewiesen: beides, ein Betrag über dem Total, eine Anzahlung ohne Anzahlung in der Fassung."""
    order = _order(db, staff, line(quantity="1", price="1000.00"), before="deposit", percent=30)
    offer, _doc = offers.release(db, staff, order.object_id, None)
    assert (offer.deposit_percent, offer.deposit_amount) == (30, None)
    html = offers.preview(db, order.object_id, None, deposit_amount="500.00")["html"]
    assert "Anzahlung nach Zusage (CHF 500.00)" in html
    for kw, field in (({"deposit_percent": 20, "deposit_amount": "100"}, "deposit_percent"),
                      ({"deposit_amount": "5000.00"}, "deposit_amount"),
                      ({"deposit_amount": "0"}, "deposit_amount")):
        with pytest.raises(Invalid) as e:
            offers.preview(db, order.object_id, None, **kw)
        assert e.value.field == field, kw
    plain = _order(db, staff, before="offer")
    with pytest.raises(Invalid) as e:
        offers.preview(db, plain.object_id, None, deposit_percent=20)
    assert e.value.field == "deposit_percent"
    assert offers.release(db, staff, plain.object_id, None)[0].deposit_percent is None


def test_the_deposit_is_part_of_the_fingerprint(db, staff):
    """Dieselben Positionen mit anderer Anzahlung ergeben einen anderen Fingerabdruck; ohne Anzahlung bleibt
    der Abdruck so, wie ihn ältere Offerten tragen. Gegenprobe: die Offerte gilt mit ihrer Anzahlung."""
    order = _order(db, staff, line(quantity="1", price="1000.00"), before="deposit", percent=30)
    v = beleg.voucher_of(db, order)
    plain = offers.fingerprint_of(db, v)
    assert offers.fingerprint_of(db, v, (None, None)) == plain
    assert offers.fingerprint_of(db, v, (30, None)) != plain
    assert offers.fingerprint_of(db, v, (30, None)) != offers.fingerprint_of(db, v, (None, D("300.00")))
    offer, _ = offers.release(db, staff, order.object_id, None, deposit_amount="300.00")
    assert offer.fingerprint == offers.fingerprint_of(db, v, (None, D("300.00")))
    assert offers.state_of(db, offer) == "open"


def test_the_deposit_invoice_takes_the_offers_deposit_and_stays_changeable(db, staff):
    """Ohne Angabe übernimmt die Anzahlungsrechnung den Betrag der angenommenen Offerte; eine Angabe ändert
    ihn. Gegenprobe: ohne die Übernahme fehlte der Betrag (abgewiesen)."""
    order = _order(db, staff, line(quantity="1", price="1000.00"), before="deposit", percent=30)
    offers.release(db, staff, order.object_id, None, deposit_amount="250.00")
    _accept(db, staff, order)
    view = beleg.view(db, order.object_id, staff)
    assert view["deposit_amount"] == "250.00" and view["deposit_percent"] is None
    assert view["offer_deposit_percent"] == 30
    assert invoices.part_preview(db, order.object_id, "deposit", PartIn())["gross"] == "250.00"
    assert invoices.part_preview(db, order.object_id, "deposit", PartIn(percent=10))["gross"] == "108.10"
    real = offers.deposit_of
    offers.deposit_of = lambda db_, o, v: (None, None)                      # Bug-Form: nichts übernommen
    try:
        with pytest.raises(Invalid):
            invoices.part_preview(db, order.object_id, "deposit", PartIn())
    finally:
        offers.deposit_of = real


# ---------------------------------------------------------------------------
# D5 – Offerte ablehnen
# ---------------------------------------------------------------------------

def test_rejecting_by_link_is_once_blocks_the_acceptance_and_opens_a_message(db, staff, pub):
    """Auf ``/dokument``: ablehnen mit Name und freiwilligem Grund → «abgelehnt», eine offene Nachricht an
    uns (Betreff «Offerte <Nr>», eine Aufgabe), der Auftrag bleibt. Danach weder Zusage noch zweite
    Ablehnung (409)."""
    order = _order(db, staff, before="offer")
    offer, token = _sent_offer(db, staff, order)
    nr = db.get(Document, offer.document_id).object_id
    page = pub.get(f"/api/v1/public/document/{token}").json()
    [d] = [d for d in page["documents"] if d["object_id"] == nr]
    assert d["offer"]["may_reject"] and "price" in d["offer"]["reasons"]
    r = pub.post(f"/api/v1/public/document/{token}/{nr}/refuse",
                 json={"name": "Hans Muster", "reason": "price", "note": "zu teuer"})
    assert r.status_code == 200, r.text
    [d] = [d for d in r.json()["documents"] if d["object_id"] == nr]
    assert d["offer"]["state"] == "rejected" and d["offer"]["rejected_by"] == "Hans Muster"
    assert not d["offer"]["may_reject"]
    no = offers.rejection_of(db, offer)
    assert (no.via, no.reason, no.note) == ("link", "price", "zu teuer")
    msg = db.query(Message).filter(Message.subject == f"Offerte {objects.obj_nr(nr)}",
                                   Message.inbound.is_(True)).one()
    assert "Preis: zu teuer" in msg.body and msg.sender_object_id == order.party_object_id
    assert any(t.topic == msg.topic and t.place == order.party_object_id
               for t in communication.open_threads(db))
    assert beleg.cancellation_of(db, beleg.voucher_of(db, order)) is None          # der Auftrag bleibt
    r = pub.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": "Hans"})
    assert r.status_code == 409 and r.json()["code"] == "rejected"
    r = pub.post(f"/api/v1/public/document/{token}/{nr}/refuse", json={"name": "Hans"})
    assert r.status_code == 409 and r.json()["code"] == "rejected"


def test_after_the_acceptance_there_is_no_rejection(db, staff):
    """Umgekehrt: nach der Zusage weist die Ablehnung ab (409 ``accepted``); «Ablehnung erfassen» ist nicht
    angeboten. Gegenprobe: vor der Zusage geht sie."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    assert beleg.view(db, order.object_id, staff)["may_reject"]
    _accept(db, staff, order)
    with pytest.raises(Conflict) as e:
        _reject(db, staff, order)
    assert e.value.code == "accepted"
    assert not beleg.view(db, order.object_id, staff)["may_reject"]


def test_one_rejection_per_offer_by_service_and_by_index(db, staff):
    """Genau eine Ablehnung je Offerte: der Dienst weist die zweite ab, und der eindeutige Index hält sie
    auch ohne ihn. Gegenprobe: ohne den Index ginge eine zweite Zeile durch."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    first = _reject(db, staff, order, reason="date")
    with pytest.raises(Conflict):
        _reject(db, staff, order, name="Zweite")
    second = dict(voucher_id=first.voucher_id, offer_id=first.offer_id, name="Doppelt", via="mail",
                  at=clock.utcnow())
    with db.begin_nested():
        with pytest.raises(IntegrityError):
            db.add(Rejection(**second))
            db.flush()
    with db.begin_nested() as sp:
        db.execute(text("ALTER TABLE offer_rejections DROP CONSTRAINT offer_rejections_offer_id_key"))
        db.add(Rejection(**second))
        db.flush()                                                        # Bug-Form: geht durch
        assert db.query(Rejection).filter(Rejection.offer_id == first.offer_id).count() == 2
        sp.rollback()


def test_rejecting_by_hand_leaves_a_note_and_the_order_with_us(db, staff):
    """Von Hand: eine Notiz an der Partei (keine offene Nachricht), erfasst von jedem Personal, nie von aussen. Nach der Ablehnung
    liegt es an uns – neue Offerte oder Storno –, seit der Ablehnung; der Storno beendet es (Runde A)."""
    order = _order(db, staff, before="offer")
    offer, _ = offers.release(db, staff, order.object_id, clock.today())
    real = clock.today
    clock.today = lambda: real() + timedelta(days=2)
    try:
        assert f"money-next:{order.object_id}:offer" in _keys(db)
        with pytest.raises(Forbidden):
            _reject(db, new_person(db, "user", first_name="Von", last_name="Aussen"), order)
        _reject(db, staff, order, reason="postponed", note="nächstes Jahr")
        assert offers.state_of(db, offer) == "rejected"
        [task] = [t for t in tasks.collect(db) if t.key == f"money-next:{order.object_id}:offer"]
        assert task.since == offers.rejection_of(db, offer).at
        credits.cancel(db, staff, order.object_id, CancelIn(reason="Abgelehnt"))
        assert f"money-next:{order.object_id}:offer" not in _keys(db)
    finally:
        clock.today = real
    note = db.query(Message).filter(Message.subject.like("Offerte %"), Message.channel == "note").one()
    assert "verschoben: nächstes Jahr" in note.body
    out = beleg.view(db, order.object_id, staff)["offers"][0]
    assert out["state"] == "rejected" and out["rejection"]["reason"] == "postponed" \
        and out["rejection"]["note"] == "nächstes Jahr"
    # R1-Prüfung 1: Grund (Schlüssel) und Satz getrennt – kein zusammengesetzter Text, den jemand zerschneiden müsste.
    assert "words" not in out["rejection"]


def test_remuneration_and_damages_on_one_invoice(db, staff):
    """AGB 12.2 verlangt zwei Teile: die geleistete Arbeit (mit MWST) und 10 % vom Rest als Entschädigung (ohne MWST). Beide stehen auf
    EINER Rechnung, die Steuer nur auf der Arbeit. Gegenprobe: ohne Vergütung daneben ist das Feld abgewiesen, ein Betrag 0 auch."""
    order, v = _deposit_with_clause(db, staff)
    for fee in (FeeIn(net="500.00", kind="damages", damages="100.00"), FeeIn(net="500.00", kind="remuneration", tax_code="normal", damages="0")):
        with pytest.raises(Invalid) as e:
            credits.cancel_preview(db, staff, order.object_id, CancelIn(reason="weg", fee=fee))
        assert e.value.field == "fee.damages"
    docs = credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde tritt zurück", fee=FeeIn(
        net="500.00", kind="remuneration", tax_code="normal", damages="120.00")))
    fee = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == v.id, MoneyEvent.kind == "fee").one()
    assert _lines(db, fee) == {"normal": (D("500.00"), D("40.50")), "damages": (D("120.00"), D("0.00"))}
    html = documents.raw_of(db, docs[-1]).decode()
    assert "660.50" in html and "620.00" in html and "Annullierungsentschädigung" in html and html.count('<span class="k">MWST') == 1
