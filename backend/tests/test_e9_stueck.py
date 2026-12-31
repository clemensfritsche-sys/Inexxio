"""►►► **E9 «Stück, Ort, Lager»** – R2, R6–R8, R12–R15, R17, R18, R25, R27, Tor T12; Wächter «Mietgerät beim Kunden ist
nie Bestand», «kein Stück in zwei laufenden Aufträgen», «kein Suffix-Feld», Halter-Kette ohne N+1. ◄◄◄

Je Regel ein Test, je Wächter die Gegenprobe – ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain import gates
from app.domain import piece as dp
from app.domain import warranty as w
from app.domain.errors import Conflict, Invalid
from app.models import OrderPiece, Piece, PieceMove, Voucher
from app.routers.pieces import list_pieces
from app.schemas.expenses import BillLineIn
from app.schemas.piece import PieceNameIn
from app.services import articles, expenses, finish_papers, objects, pay_journal, payroll_exit, pieces, plates, record_labels, signing, tasks
from tests.factories import house, new_firm, new_person
from tests.runner import session
from tests.test_ausgaben import _bill, _paper
from tests.test_e7_lohn_journal import _png
from tests.test_geld import make_order

D = Decimal
DAY = date(2027, 3, 10)
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Schraube"]}
LOT = {**PART, "trace": "lot"}
SHELF = {**PART, "asset": True, "spec": ["Lagerfach"]}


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


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _article(db, staff, content=PART, name="Sechskantschraube M12"):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, content, "Erste Fassung", None, art.Change())
    return found


def _found(db, staff, found, count=1, **kw):
    return pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=count,
                                                             reason=kw.pop("reason", "Anfangsbestand"), **kw))


def _free(db, found) -> Decimal:
    return pieces.stock(db, [found.object_id])[found.object_id]


# ── Entstehen (R2, R12, R25, R27) ───────────────────────────────────────────────────────────────────

def test_each_piece_has_its_own_number_and_its_version(db, staff):
    """R2 · R25: je Stück eine eigene Nummer, die Fassung als Tatsache; Anfangsbestand «gefunden» zählt frei."""
    found = _article(db, staff)
    made = _found(db, staff, found, count=3)
    assert len({p.object_id for p in made}) == 3 and all(p.version_n == 1 for p in made)
    assert _free(db, found) == 3
    name = record_labels.labels(db, [made[0].object_id])[made[0].object_id]
    assert name.type == "piece" and name.name.startswith(f"{found.object_id:09d}-1")


def test_a_piece_is_found_by_a_part_of_its_number(db, staff):
    """Umlagern und Greifen wählen ein Stück über die Referenzsuche: ein Teil der Nummer («00250») genügt – wie bei
    jedem anderen Datensatz (`lookup.matches`); die volle Nummer findet es ebenso. Gegenprobe: eine fremde Zahl nicht."""
    found = _article(db, staff)
    piece = _found(db, staff, found)[0]
    tail = str(piece.object_id)[-5:]
    assert piece.object_id in record_labels.numbers(db, tail)
    assert record_labels.numbers(db, str(piece.object_id))[0] == piece.object_id
    assert piece.object_id not in record_labels.numbers(db, "99999999")


def test_a_piece_is_found_by_its_article_number_or_name(db, staff):
    """Frage 2 a: «Lagerfach» oder die Nummer des Artikels findet seine Stücke – in jeder Referenz gleich
    (`record_labels.pieces_query`). Gegenprobe: ein anderer Name nicht."""
    shelf = _article(db, staff, SHELF, name="Regal A Lagerfach 3")
    [place] = _found(db, staff, shelf)
    assert place.object_id in record_labels.numbers(db, "Lagerfach")
    assert place.object_id in record_labels.numbers(db, str(shelf.object_id)[-5:])
    assert place.object_id not in record_labels.numbers(db, "Kranbahn")


def test_the_piece_search_puts_free_first_shows_the_state_and_drops_scrapped(db, staff):
    """Frage 2 b, c; B16: beim Greifen die freien zuerst, ein gesperrtes mit seinem Zustand dahinter, ein verschrottetes
    gar nicht – in der Referenzsuche bleibt es (ein Papier hängt man auch an ein verschrottetes)."""
    found = _article(db, staff)
    blocked, free, gone = _found(db, staff, found, count=3)
    pieces.block(db, staff, blocked, "Riss")
    pieces.scrap(db, staff, gone, "Rost")
    hits = pieces.search(db, "Sechskantschraube", "grip")
    assert [h.piece.object_id for h in hits] == [free.object_id, blocked.object_id]
    assert [h.state for h in hits] == ["free", "blocked"]
    assert gone.object_id in record_labels.numbers(db, str(gone.object_id))
    assert pieces.search(db, str(blocked.object_id), "grip")[0].piece.object_id == blocked.object_id


def test_the_list_pages_every_piece_newest_first(db, staff):
    """Der Filter «Stücke»: jedes genau einmal, das jüngste zuerst, auch das verschrottete mit seinem Zustand. Bug-Form:
    nach dem Blättern ausgesiebt – die Seite wäre kürzer, und der Feed hielte sie für die letzte."""
    found = _article(db, staff, name="Listenschraube Zebra")
    made = _found(db, staff, found, count=5)
    pieces.scrap(db, staff, made[3], "Rost")
    pages = [list_pieces(q="Listenschraube Zebra", limit=2, offset=at, db=db, _=staff) for at in (0, 2, 4)]
    assert [len(p) for p in pages] == [2, 2, 1]
    rows = [r for p in pages for r in p]
    assert [r.object_id for r in rows] == [p.object_id for p in reversed(made)]
    assert [r.state for r in rows] == ["free", "scrapped", "free", "free", "free"]
    assert all("Listenschraube Zebra" in r.name for r in rows)
    assert list_pieces(q="", limit=1, offset=0, db=db, _=staff)[0].object_id == made[-1].object_id


def test_the_list_asks_the_same_number_of_questions_for_more_pieces(db, staff):
    """Wächter N+1: 20 Stücke kosten nicht mehr Abfragen als 2."""
    found = _article(db, staff, name="Zählschraube")
    _found(db, staff, found, count=20)
    count = [0]

    def listen(*_):
        count[0] += 1
    engine, seen = db.get_bind(), []
    event.listen(engine, "before_cursor_execute", listen)
    try:
        for n in (2, 20):
            count[0] = 0
            assert len(list_pieces(q="Zählschraube", limit=n, offset=0, db=db, _=staff)) == n
            seen.append(count[0])
    finally:
        event.remove(engine, "before_cursor_execute", listen)
    assert seen[1] <= seen[0], seen


def test_relocating_offers_the_places_first(db, staff):
    """Frage 2 b: beim Umlagern die Lagerplätze (Stücke eines Betriebsmittels) zuerst; ein Zweck, den es nicht gibt,
    wird abgewiesen."""
    shelf = _article(db, staff, SHELF, name="Regal Halle")
    part = _article(db, staff, name="Regal Halle Schraube")
    [place] = _found(db, staff, shelf)
    [screw] = _found(db, staff, part)
    assert screw.id > place.id   # das Jüngste käme ohne Ordnung zuerst
    assert pieces.search(db, "Regal Halle", "place")[0].piece.object_id == place.object_id
    assert pieces.search(db, "Regal Halle", "grip")[0].piece.object_id == screw.object_id
    with pytest.raises(Invalid) as exc:
        pieces.search(db, "Regal", "build")
    assert exc.value.field == "for"


def test_no_suffix_field():
    """Wächter: ein Stück trägt keine Nummer mit Strich daneben (R2: eine Nummer ist eine Nummer)."""
    cols = {c.name for c in inspect(Piece).columns}
    assert not {c for c in cols if "suffix" in c or c in ("nr", "number", "label")}


def test_found_needs_a_reason(db, staff):
    found = _article(db, staff)
    with pytest.raises(Invalid) as exc:
        _found(db, staff, found, reason=" ")
    assert exc.value.field == "reason"


def test_r27_only_after_a_released_version(db, staff):
    """R27: ohne freigegebene Fassung entsteht kein Stück – der Satz am Feld ``n``."""
    found = articles.create(db, staff, "Ohne Fassung")
    with pytest.raises(Invalid) as exc:
        _found(db, staff, found)
    assert exc.value.field == "n"


def test_r12_lot_and_certificate_by_trace(db, staff):
    """R12: vom Lieferanten verlangt Rückverfolgung «Los» das Los und ein Zeugnis. Gegenprobe: ohne Rückverfolgung
    geht derselbe Eingang ohne beides."""
    supplier = new_firm(db, "Stahl AG")
    lotted = _article(db, staff, LOT, "Blech S355")
    inc = pieces.Incoming(origin="supplier", party=supplier.object_id)
    with pytest.raises(Invalid) as exc:
        pieces.receive(db, staff, lotted, inc)
    assert exc.value.field == "lot"
    with pytest.raises(Invalid) as exc:
        pieces.receive(db, staff, lotted, pieces.Incoming(origin="supplier", party=supplier.object_id, lot="L-77"))
    assert exc.value.field == "certificate"
    cert = _paper(db, lotted.object_id, art="Zeugnis", name="3.1")
    [p] = pieces.receive(db, staff, lotted, pieces.Incoming(origin="supplier", party=supplier.object_id, lot="L-77",
                                                            certificate=cert.object_id))
    assert p.lot == "L-77"
    plain = _article(db, staff, PART, "Mutter")
    assert pieces.receive(db, staff, plain, inc)


# ── Einstand aus der Belegzeile (E6-2) ─────────────────────────────────────────────────────────────

def _bill_line(db, staff, quantity="10"):
    order = make_order(db, staff)
    supplier = new_firm(db, "Schrauben AG")
    goods = BillLineIn(kind="goods", text="Schraube M12", quantity=quantity, unit="Stk", price="6.00",
                       tax_code="normal")
    ev = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), supplier.object_id,
                                                         lines=[goods], taxes=[("normal", "4.86")]), at_order=True)
    line = db.get(Voucher, ev.voucher_id)
    from app.models import VoucherLine
    return supplier, db.query(VoucherLine).filter(VoucherLine.voucher_id == line.id).one()


def test_cost_comes_from_the_line_and_never_more_than_it_counts(db, staff):
    """Einstand je Stück aus der Ware-Zeile; ohne Zeile «ohne Preis»; nie mehr eingegangen, als die Zeile zählt."""
    found = _article(db, staff)
    supplier, line = _bill_line(db, staff)
    made = pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", party=supplier.object_id, count=8,
                                                            line=line.id))
    assert set(pieces.costs(db, made).values()) == {D("6.00")}
    with pytest.raises(Invalid) as exc:
        pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", party=supplier.object_id, count=3,
                                                         line=line.id))
    assert exc.value.field == "count" and "noch 2 Stk offen" in exc.value.detail   # nie «2.000» (B5)
    [loose] = _found(db, staff, found)
    assert pieces.costs(db, [loose])[loose.id] is None


def test_a_piece_names_the_supplier_invoice_it_came_from(db, staff):
    """B4: das Stück aus einer Ware-Zeile nennt das Dokument seiner Lieferantenrechnung mit deren Nummer; ein
    gefundenes nennt keine."""
    from app.models import Document, MoneyEvent
    from app.routers.pieces import view
    found = _article(db, staff)
    supplier, line = _bill_line(db, staff)
    [p] = pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", party=supplier.object_id, line=line.id))
    ev = db.get(MoneyEvent, line.money_event_id)
    out = view(db, p, staff)
    assert out.bill is not None and out.bill.object_id == db.get(Document, ev.document_id).object_id
    assert out.bill.name == f"Lieferantenrechnung {ev.supplier_number}"
    [loose] = _found(db, staff, found)
    assert view(db, loose, staff).bill is None


def test_the_bill_comes_after_the_goods(db, staff):
    """Punkt 5: die Rechnung kommt nach der Ware – die Belegzeile wird am Stück nachgetragen, der Einstand steht, auch wenn es
    schon verschrottet ist. Eine gültige wird nie ersetzt, ein fremder Lieferant und ein Stück von jemand anderem abgewiesen."""
    from app.routers.pieces import name_piece, view
    found = _article(db, staff)
    supplier, line = _bill_line(db, staff, "2")
    came = pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", party=supplier.object_id, count=4))
    assert pieces.costs(db, came[:1])[came[0].id] is None and view(db, came[0], staff).may_line
    out = name_piece(came[0].object_id, PieceNameIn(line=line.id), db, staff)
    assert out.cost == D("6.00") and out.bill is not None and not out.may_line
    with pytest.raises(Conflict) as twice:
        pieces.set_line(db, staff, came[0], line.id)
    assert twice.value.field == "line" and "schon" in twice.value.detail
    pieces.scrap(db, staff, came[1], "verbogen")
    pieces.set_line(db, staff, came[1], line.id)
    assert pieces.costs(db, [came[1]])[came[1].id] == D("6.00")
    with pytest.raises(Invalid):                                    # die Zeile zählt nur zwei
        pieces.set_line(db, staff, came[2], line.id)
    _, foreign = _bill_line(db, staff)
    with pytest.raises(Invalid) as wrong:
        pieces.set_line(db, staff, came[2], foreign.id)
    assert "anderen Lieferanten" in wrong.value.detail
    from app.services import piece_owner
    piece_owner.change(db, staff, came[3], new_firm(db, "Leih AG").object_id)
    with pytest.raises(Conflict) as theirs:
        pieces.set_line(db, staff, came[3], line.id)
    assert "Leih AG" in theirs.value.detail
    [loose] = _found(db, staff, found)
    assert not view(db, loose, staff).may_line


def test_open_lines_offer_what_is_left_and_drop_a_full_line(db, staff):
    """Zur Wahl beim Eingang steht eine Ware-Zeile mit dem, was noch offen ist – dieselbe Zählung wie die Abweisung;
    eine volle fällt weg."""
    found = _article(db, staff)
    supplier, line = _bill_line(db, staff)
    [offered] = [x for x in pieces.open_lines(db, found, None, supplier.object_id) if x.id == line.id]
    pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", party=supplier.object_id, count=3, line=line.id))
    [after] = [x for x in pieces.open_lines(db, found, None, supplier.object_id) if x.id == line.id]
    assert after.left == offered.left - 3
    pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", party=supplier.object_id,
                                                     count=int(after.left), line=line.id))
    assert line.id not in {x.id for x in pieces.open_lines(db, found, None, supplier.object_id)}
    other = new_firm(db, "Fremd AG")
    assert not pieces.open_lines(db, found, None, other.object_id)


# ── Ort und «frei bei uns» (R13, R14, R15, R18) ────────────────────────────────────────────────────

def test_a_rental_at_the_customer_is_never_stock(db, staff):
    """Wächter «Mietgerät beim Kunden ist nie Bestand» (R14). Gegenprobe: ein Filter nur auf den gespeicherten
    Zuständen (nicht gesperrt, nicht verschrottet, in keinem Auftrag) zählte es mit."""
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    customer = new_person(db, "user", first_name="Kurt", last_name="Kunde")
    pieces.move(db, staff, p, customer.object_id)
    assert _free(db, found) == 0
    marks_only = [x for x in db.query(Piece).filter(Piece.article_object_id == found.object_id)
                  if not db.query(OrderPiece).filter(OrderPiece.piece_id == x.id).count()]
    assert len(marks_only) == 1          # die falsche Form zählte es – der Wächter hat etwas zu fangen


def test_a_customer_piece_with_us_is_not_ours(db, staff):
    """R15: vom Kunden bleibt es seins – auch bei uns ist es kein Bestand."""
    found = _article(db, staff)
    customer = new_person(db, "user", first_name="Kurt", last_name="Kunde")
    [p] = pieces.receive(db, staff, found, pieces.Incoming(origin="customer", party=customer.object_id))
    assert pieces.seen(db, p).state == "elsewhere" and _free(db, found) == 0


def test_a_shelf_is_a_place_and_never_stock(db, staff):
    """R18: ein Lagerfach (Betriebsmittel) ist nie Bestand; ein Stück darin ist frei bei uns. In einem anderen Stück
    (kein Betriebsmittel) ist es verbaut."""
    shelf_art = _article(db, staff, SHELF, "Lagerfach")
    [shelf] = _found(db, staff, shelf_art)
    found = _article(db, staff)
    [p, q] = _found(db, staff, found, count=2)
    pieces.move(db, staff, p, shelf.object_id, scanned=True)
    assert _free(db, shelf_art) == 0 and pieces.seen(db, p).state == "free"
    pieces.move(db, staff, q, p.object_id)
    assert pieces.seen(db, q).state == "built_in" and _free(db, found) == 1


def test_r13_no_cycle(db, staff):
    """R13: ein Stück liegt nie in sich selbst, auch nicht über andere."""
    shelf_art = _article(db, staff, SHELF, "Gestell")
    [a, b] = _found(db, staff, shelf_art, count=2)
    pieces.move(db, staff, b, a.object_id)
    with pytest.raises(Conflict):
        pieces.move(db, staff, a, b.object_id)
    with pytest.raises(Conflict):
        pieces.move(db, staff, a, a.object_id)


def test_the_chain_reads_without_n_plus_one(db, staff):
    """Risiko des Bauplans: die Halter-Kette bei vielen Stücken – die Zahl der Abfragen wächst nicht mit ihnen."""
    shelf_art = _article(db, staff, SHELF, "Fach")
    [shelf] = _found(db, staff, shelf_art)
    found = _article(db, staff)
    few = _found(db, staff, found, count=3, holder=shelf.object_id)
    many = few + _found(db, staff, found, count=40, holder=shelf.object_id)

    def count(rows):
        n = [0]
        conn = db.connection()

        def on(*_):
            n[0] += 1
        event.listen(conn, "before_cursor_execute", on)
        try:
            pieces.facts_of(db, rows)
        finally:
            event.remove(conn, "before_cursor_execute", on)
        return n[0]
    assert count(many) == count(few)


def test_one_reading_equals_reading_each(db, staff):
    """Projektion = Neuberechnung: der Zustand aus der Lesestelle für alle zusammen ist derselbe wie einzeln."""
    found = _article(db, staff)
    made = _found(db, staff, found, count=4)
    customer = new_person(db, "user", first_name="Kurt", last_name="Kunde")
    pieces.move(db, staff, made[0], customer.object_id)
    pieces.block(db, staff, made[1], "Riss")
    together = {k: v.state for k, v in pieces.facts_of(db, made).items()}
    assert together == {p.id: pieces.seen(db, p).state for p in made}
    assert sorted(together.values()) == ["blocked", "customer", "free", "free"]


# ── Sperre, Auftrag, Verschrotten (R6, R7, R8, R17, T12) ───────────────────────────────────────────

def test_r17_gripping_a_blocked_piece_needs_a_reason(db, staff):
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    pieces.block(db, staff, p, "Masse prüfen")
    assert _free(db, found) == 0
    order = make_order(db, staff)
    with pytest.raises(Invalid) as exc:
        pieces.grip(db, staff, order, p)
    assert exc.value.field == "reason"
    pieces.grip(db, staff, order, p, "Masse geprüft, passt")
    assert pieces.seen(db, p).state == "in_order"


def test_r8_never_in_two_running_orders(db, staff):
    """R8: höchstens ein laufender Auftrag – der Dienst sagt es; die Datenbank hält es auch ohne ihn (Gegenprobe)."""
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    one, two = make_order(db, staff), make_order(db, staff)
    pieces.grip(db, staff, one, p)
    with pytest.raises(Conflict):
        pieces.grip(db, staff, two, p)
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(OrderPiece(order_id=two.id, piece_id=p.id))
            db.flush()
    pieces.let_go(db, staff, one, p)
    pieces.grip(db, staff, two, p)


def test_the_search_opens_the_running_order(db, staff):
    from app.routers.erp import resolve_object
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    assert resolve_object(p.object_id, db, staff).opens is None
    order = make_order(db, staff)
    pieces.grip(db, staff, order, p)
    hit = resolve_object(p.object_id, db, staff)
    assert (hit.object_type, hit.opens, hit.opens_type) == ("piece", order.object_id, "order")


def test_r7_scrapped_is_final_also_in_the_database(db, staff):
    """R7: verschrottet ist endgültig – der Dienst weist ab, und die Datenbank auch ohne ihn (Trigger)."""
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    pieces.scrap(db, staff, p, "Rost")
    with pytest.raises(Conflict):
        pieces.move(db, staff, p, staff.object_id)
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.add(PieceMove(piece_id=p.id, holder_object_id=staff.object_id))
            db.flush()
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(text("UPDATE pieces SET lot = 'x' WHERE id = :i"), {"i": p.id})


def _checker(db, staff):
    from app.services import sites
    t = new_person(db, "user", first_name="Tina", last_name="Treu", email="treu@treuhand.ch")
    db.flush()
    pay_journal.set_checker(db, staff, sites.find_operator(db).object_id, t.object_id)
    db.flush()
    return t


def test_t12_without_price_scrapping_needs_the_second_person(db, staff, monkeypatch):
    """T12: ohne Preis (oder ab CHF 500) und mit zweiter Person geht Verschrotten erst mit ihrer Unterschrift unter
    dem Auftrag. Gegenprobe: Tor aus → es ginge allein."""
    found = _article(db, staff)
    [p, q] = _found(db, staff, found, count=2)
    treu = _checker(db, staff)
    with pytest.raises(Conflict) as exc:
        pieces.scrap(db, staff, p, "Rost")
    assert exc.value.code == "gate_T12"
    doc = pieces.scrap_paper(db, staff, p, "Rost")
    assert pieces.paper_state(db, p, treu.object_id).state == "waiting"
    signing.ask(db, doc, [treu.object_id])
    signing.sign(db, doc, treu.object_id, _png())
    db.flush()
    pieces.scrap(db, staff, p, "Rost")
    assert pieces.seen(db, p).state == "scrapped"
    monkeypatch.setattr(gates, "OFF", {"T12"})
    pieces.scrap(db, staff, q, "Rost")


def test_t12_below_500_or_without_second_person_alone(db, staff):
    """Unter CHF 500 geht es allein; ohne zweite Person ebenso (wie beim Lohn)."""
    assert dp.loss_problem(D("499.99"), "Tina", False, dp.Paper("none")) is None
    assert dp.loss_problem(None, None, False, dp.Paper("none")) is None
    assert dp.loss_problem(D("500"), "Tina", False, dp.Paper("none"))
    assert dp.loss_problem(D("900"), "Tina", True, dp.Paper("signed"))       # nie die zweite selbst


# ── Angemeldet: Aufgabe, Rückgabe, Aufbrauchen ─────────────────────────────────────────────────────

def test_reorder_is_a_task_while_below_min_stock(db, staff):
    """Inhaber 21.12.2026: «Nachbestellen» als Aufgabe (Büro), solange frei unter dem Mindestbestand."""
    found = _article(db, staff)
    articles.update(db, found, {"min_stock": "3"})
    _found(db, staff, found, count=2)
    key = f"article-stock:{found.object_id}"
    assert key in {t.key for t in tasks.collect(db)}
    _found(db, staff, found)
    assert key not in {t.key for t in tasks.collect(db)}


def test_reorder_dates_from_the_day_the_stock_fell_short(db, staff):
    """Runde A: das Datum ist die Entnahme, mit der es knapp wurde – nie das Anlegedatum des Artikels, und eine
    weitere Entnahme schiebt es nicht hinaus."""
    found = _article(db, staff)
    db.execute(text("UPDATE articles SET created_at = now() - interval '2 years' WHERE object_id = :a"),
               {"a": found.object_id})
    db.expire(found)
    articles.update(db, found, {"min_stock": "3"})
    made = _found(db, staff, found, count=5)
    order = make_order(db, staff)
    key, start = f"article-stock:{found.object_id}", made[0].created_at

    def since():
        return next((t.since for t in tasks.collect(db) if t.key == key), None)

    for day, p in enumerate(made[:4], start=1):                            # 5 → 4 → 3 → 2 (knapp) → 1
        pieces.grip(db, staff, order, p).created_at = start + timedelta(days=day)
        db.flush()
        assert since() == (None if day < 3 else start + timedelta(days=3))
    # Gegenprobe: nie ein Stück gehabt → seit der Mindestbestand gilt, nicht seit es den Artikel gibt.
    bare = _article(db, staff)
    articles.update(db, bare, {"min_stock": "1"})
    [task] = [t for t in tasks.collect(db) if t.key == f"article-stock:{bare.object_id}"]
    assert abs(task.since - start) < timedelta(minutes=5)


def test_return_on_leaving_reads_the_place(db, staff):
    """«Rückgabe» beim Austritt: ein Stück liegt bei der Person (``payroll_exit.HOLDS``)."""
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    anna = new_person(db, "employee", first_name="Anna")
    assert not payroll_exit._held_by(db, anna.object_id)
    pieces.move(db, staff, p, anna.object_id)
    assert payroll_exit._held_by(db, anna.object_id)


def test_use_up_ends_when_no_piece_of_the_old_version_is_free(db, staff):
    """Nachtrag E8: «aufbrauchen» ohne Tag endet, wenn kein Stück der Vorfassung mehr frei ist – «aufgebraucht»."""
    found = _article(db, staff)
    [p] = _found(db, staff, found)
    articles.release(db, staff, found, {**PART, "spec": ["Schraube verzinkt"]}, "Verzinkt", None,
                     art.Change("yes", "use_up", None))
    assert articles.states(db, found)[1].state == "use_up"
    pieces.block(db, staff, p, "Rost")
    assert articles.states(db, found)[1].state == "used_up"


# ── Gewährleistung: das Land des Kunden (Änderungsakte U31) ───────────────────────────────────────

@pytest.mark.parametrize("country,agreed,work,months", [
    ("DE", False, False, 24), ("AT", False, False, 24), ("LI", False, False, 24),
    ("DE", True, False, 12), ("CH", False, False, 12), ("CH", False, True, 24)])
def test_used_to_private_in_de_at_li(country, agreed, work, months):
    assert w.legal_months(True, True, True, country, work, agreed) == months


def test_the_ai_reads_a_piece_through_its_route(db, staff):
    """Was ``find`` findet, öffnet ``record`` – auch ein Stück (über ``GET /erp/pieces/{nr}``, dieselbe Route wie
    für den Menschen)."""
    from app.services import ai_tools
    made = _found(db, staff, _article(db, staff))[0]
    shown = ai_tools.record(db, ai_tools.reader(), made.object_id)
    assert "nicht gefunden" not in shown and str(made.object_id) in shown and '"state":"free"' in shown


@pytest.mark.parametrize("raw, shown", [("2.000", "2"), ("100", "100"), ("0.50", "0.5"), ("1250.250", "1250.25")])
def test_a_quantity_has_one_text_form(raw, shown):
    """EINE Form für eine Menge als Text – ohne Nullen hinten, nie «1E+2» (B5)."""
    from app.domain import money
    assert money.qty_text(D(raw)) == shown


# ── Die Bezeichnung (Punkt 6) ───────────────────────────────────────────────────────────────────────

def _name(db, piece) -> str:
    return record_labels.labels(db, [piece.object_id])[piece.object_id].name


def test_a_designation_leads_the_name_and_finds_the_piece(db, staff):
    """«4711» und «Halle 2» finden genau dieses Stück – in der Suche oben und beim Greifen. Ohne Bezeichnung heisst es
    zeichengleich wie bisher. Gegenprobe: geleert findet es
    niemand mehr."""
    found = _article(db, staff, name="Hallenkran")
    crane, other = _found(db, staff, found, count=2)
    plain = f"{objects.version_nr(found.object_id, 1)} Hallenkran"
    assert _name(db, crane) == _name(db, other) == plain
    pieces.describe(db, staff, crane, "  Halle 2 Nr. 4711 ")
    assert _name(db, crane) == f"Halle 2 Nr. 4711 | {plain}" and _name(db, other) == plain
    for q in ("4711 ", "halle 2"):
        assert [n for n in record_labels.numbers(db, q) if n in (crane.object_id, other.object_id)] == [crane.object_id]
        assert [h.piece.object_id for h in pieces.search(db, q, "grip")] == [crane.object_id]
    pieces.describe(db, staff, crane, "")
    assert crane.designation is None and _name(db, crane) == plain
    assert crane.object_id not in record_labels.numbers(db, "halle 2")


def test_a_designation_is_never_cut_and_names_exactly_one_piece(db, staff):
    found = _article(db, staff)
    crane = _found(db, staff, found, designation="Halle 2")[0]
    assert crane.designation == "Halle 2"
    with pytest.raises(Invalid) as exc:
        pieces.describe(db, staff, crane, "x" * 121)
    assert exc.value.field == "designation" and crane.designation == "Halle 2"
    assert pieces.describe(db, staff, crane, "x" * 120).designation == "x" * 120
    with pytest.raises(Invalid) as exc:
        _found(db, staff, found, count=2, designation="Halle 3")
    assert exc.value.field == "designation"
    with pytest.raises(ValidationError):
        PieceNameIn(designation="x" * 121)
    pieces.scrap(db, staff, crane, "Riss")
    with pytest.raises(Conflict):
        pieces.describe(db, staff, crane, "Neu")


def test_a_split_piece_does_not_inherit_the_designation(db, staff):
    bar = _found(db, staff, _article(db, staff, {**PART, "unit": "m"}), content="6", designation="Stange Halle 2")[0]
    assert pieces.split(db, staff, bar, "2").designation is None


def test_only_designation_and_owner_of_a_piece_change(db, staff):
    """`log.CHANGEABLE`: Bezeichnung, Belegzeile und «Gehört» gehen, jede andere Spalte (auch die sechs Zeichen vom Schild) und das Löschen weist die Datenbank weiter ab."""
    crane = _found(db, staff, _article(db, staff), designation="A")[0]
    db.execute(text("UPDATE pieces SET designation = 'B' WHERE id = :i"), {"i": crane.id})
    for sql in ("UPDATE pieces SET lot = 'L' WHERE id = :i", "UPDATE pieces SET designation = 'C', content = 9 WHERE id = :i",
                "UPDATE pieces SET tag_code = 'KKKKKK' WHERE id = :i",
                "DELETE FROM pieces WHERE id = :i"):
        with pytest.raises(DBAPIError), db.begin_nested():
            db.execute(text(sql), {"i": crane.id})
    db.refresh(crane)
    assert crane.designation == "B"


def test_a_designation_is_text_on_label_and_paper(db, staff):
    crane = _found(db, staff, _article(db, staff), designation="<b>Halle</b>")[0]
    assert "&lt;b&gt;Halle" in plates.label_html(db, crane) and "<b>Halle" not in plates.label_html(db, crane)
    assert finish_papers._piece_line(db, crane).split(" | ")[1] == "<b>Halle</b>"   # roh – das Papier maskiert (e13)
