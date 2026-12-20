"""►►► **E5 Runde 2 – Rechtsgrund der Stornogebühr und Gutschrift zur Quittung** (Entscheide
``docs/konzept/neubau/e5-runde2-entscheide.md`` A1, A2; Invarianten I24, I32). ◄◄◄

* **A1**: die Stornogebühr verlangt ihren Rechtsgrund ohne Vorbelegung – Entgelt mit Steuercode, oder
  Schadenersatz ohne MWST (MWSTG Art. 18 Abs. 2 Bst. i): Satz 0, keine Zeile MWST auf dem Papier, der
  Grund steht am Storno (``cancellations.fee_kind``). Jede Abweisung nennt ihren Pfad.
* **A2**: eine Rückzahlung vor jeder Rechnung korrigiert die Quittung – Papier «Gutschrift zur Quittung <Nr>
  vom <Datum>» mit Netto und Steuer je Satz; danach rechnet keine Rechnung die zurückbezahlte Quittung an.
  Nach einer Rechnung (Gutschrift, doppelte Zahlung) bleibt die Rückzahlung ohne Papier.

Je Regel die Gegenprobe."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import money
from app.domain.errors import Conflict, Invalid
from app.main import app
from app.models import Cancellation, Document, MoneyEvent
from app.schemas.money import CancelIn, FeeIn, ServiceIn
from app.services import credits, documents, invoices, payments
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person
from tests.runner import session
from tests.test_korrigieren_mahnen import _deposit_paid, _invoiced, _lines, _ok, _order, _two_rates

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
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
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
# A1 – der Rechtsgrund der Stornogebühr
# ---------------------------------------------------------------------------

def test_the_fee_needs_its_legal_ground_without_a_default(db, staff):
    """Ohne Rechtsgrund abgewiesen am Feld ``fee.kind``; Entgelt ohne Steuercode an ``fee.tax_code``;
    Schadenersatz mit Steuercode ebenso; ein fremder Betrag an ``fee.net``. Gegenprobe: mit Grund geht es."""
    order, _v = _deposit_paid(db, staff)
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
    0; das Papier ohne Zeile «MWST», mit dem Satz «nicht der MWST unterliegend»; der Storno hält den Grund
    fest; offen −2743.00, die Rückzahlung gleicht aus. Gegenprobe: als Entgelt trägt dieselbe Gebühr 40.50
    Steuer und eine Zeile MWST."""
    order, v = _deposit_paid(db, staff)
    docs = credits.cancel(db, staff, order.object_id,
                          CancelIn(reason="Kunde tritt zurück", fee=FeeIn(net="500.00", kind="damages")))
    fee = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == v.id, MoneyEvent.kind == "fee").one()
    assert _lines(db, fee) == {"damages": (D("500.00"), D("0.00"))}
    html = documents.raw_of(db, docs[-1]).decode()
    assert '<span class="k">MWST' not in html and '<span class="k">Netto' not in html
    assert "nicht der MWST unterliegend" in html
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
    payments.record(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    r = payments.refund(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert r.document_id is None and r.credits_id is None
    assert payments.reverse_problem(db, r) is None
    _ok(db, "I24", "I31", "I32")
