"""►►► **Direkt bestellen und «Versendet»** (Produkte, Stufe 2) – ``services/shop`` · ``web_orders`` · ``shipping``. ◄◄◄

Vom Knopf «Bestellen» bis zur Mail «Unterwegs», und jede Störung dazwischen: nichts davon darf Geld ohne Auftrag, zwei
Aufträge oder ein doppelt verkauftes Stück ergeben. Nie ins Netz – der Zahlungsdienst ist nachgebildet."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core import clock
from app.core.actor import act
from app.core.config import get_settings
from app.domain import article as art
from app.domain import communication as dc
from app.domain import parcel, vat_return
from app.domain.errors import Conflict, Forbidden, Invalid, Rejected
from app.models import MoneyEvent, Order, UserProfile, WebOrder
from app.schemas.step import AddIn, AnswerIn
from app.services import articles, checking, finish, payments, pieces, sales, shipping, shop, sites, step_added, steps, stripe_pay, tasks, web_orders
from app.services import money as beleg
from tests.factories import house, new_person
from tests.runner import session
from tests.test_karte import SECRET, _hook

DAY = date(2027, 3, 10)                      # ein Mittwoch
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Rinne"]}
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
    who.competences = ["Büro", "Lager", "Konstruieren"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


class Service:
    """Der nachgebildete Zahlungsdienst: Bezahlungen anlegen, lesen, schliessen."""

    def __init__(self):
        self.sessions: dict[str, dict] = {}
        self.closed: list[str] = []

    def create(self, **kw):
        sid = f"cs_test_{len(self.sessions) + 1}"
        self.sessions[sid] = {"id": sid, "status": "open", "payment_status": "unpaid", "currency": "chf", "asked": kw,
                              "metadata": kw["metadata"], "amount_total": sum(
                                  r["quantity"] * r["price_data"]["unit_amount"] for r in kw["line_items"])}
        return {"id": sid, "client_secret": f"{sid}_secret"}

    def pay(self, sid, *, email="kunde@example.com", company="Muster AG", country="CH", ship="CH", name="Rosa Muster"):
        home = {"line1": "Dorfstrasse 1", "postal_code": "8000", "city": "Zürich", "country": country}
        self.sessions[sid].update(
            status="complete", payment_status="paid", payment_intent=f"pi_{sid}",
            customer_details={"name": name, "email": email, "phone": "+41 44 111 22 33", "address": home},
            custom_fields=[{"key": "company", "text": {"value": company}}, {"key": "reference", "text": {"value": "B-77"}}])
        if "shipping_address_collection" in self.sessions[sid]["asked"]:
            self.sessions[sid]["collected_information"] = {"shipping_details": {
                "name": "Werkhof Muster", "address": {**home, "line1": "Lagerweg 9", "country": ship}}}
        return self.sessions[sid]


@pytest.fixture
def service(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "stripe_secret_key", "sk_test_x")
    monkeypatch.setattr(s, "stripe_publishable_key", "pk_test_x")
    monkeypatch.setattr(s, "stripe_webhook_secret", SECRET)
    made = Service()
    import stripe
    monkeypatch.setattr(stripe.checkout.Session, "create", staticmethod(made.create))
    monkeypatch.setattr(stripe.checkout.Session, "retrieve", staticmethod(lambda sid, **_kw: made.sessions[sid]))
    monkeypatch.setattr(stripe.checkout.Session, "expire", staticmethod(lambda sid, **_kw: made.closed.append(sid)))
    return made


@pytest.fixture
def mails(monkeypatch):
    """Jede Mail zur Bestellung – ohne Postfach."""
    out: list[dict] = []
    monkeypatch.setattr(web_orders, "send", lambda db, note, order, **kw: out.append(kw))
    return out


def _stock(db, staff, count=3, price="540.00", kg="12", sides=(90, 40, 30), content=PART, name="Rinne lang"):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, content, "Erste Fassung", None, art.Change())
    row = sales.update(db, found, {"place": "teile-fahrmischer", "price_from": D(price), "weight_kg": D(kg), "length_cm": sides[0],
                                   "width_cm": sides[1], "height_cm": sides[2]})
    made = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=count, reason="Anfangsbestand")) if count else []
    return found, row, made


@pytest.fixture
def open_shop(db, staff, service, mails, monkeypatch):
    monkeypatch.setattr(sales, "picture_of", lambda *a, **k: object())
    shop.update(db, staff, {"open": True, "parcel": D("22.50"), "bulky": D("32.50")})
    return service


def _buy(db, found, *, count=1, pickup=False, total=None, lang="de", before=None):
    row = sales.of(db, found)
    if total is None:
        total = row.price_from * count + (0 if pickup else shop.shipping(sites.operator(db), row, count))
    return web_orders.start(db, article=found.object_id, count=count, pickup=pickup, lang=lang, expected=D(total), before=before)[0]


def _bought(db, service, found, *, pay=None, **kw):
    note = _buy(db, found, **kw)
    assert _hook(db, _event(service.pay(note.session_id, **(pay or {})))) == "booked"
    return note, db.get(Order, note.order_id)


def _event(paid):
    data = {k: v for k, v in paid.items() if k != "asked"}
    return {"id": "evt", "object": "event", "type": "checkout.session.completed",
            "data": {"object": {**data, "object": "checkout.session"}}}


def _scans(got):
    return [shipping.Scan(p.object_id) for w in got.wanted for p in w.gripped]


# ── Der Versand folgt den Massen ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("kg, sides, want", [
    ("30", (100, 60, 60), "parcel"), ("30", (60, 100, 60), "parcel"), ("12", (145, 40, 30), "bulky"),
    ("31", (50, 50, 50), None), ("10", (201, 10, 10), None), ("10", (200, 60, 41), None), ("10", (200, 60, 40), "bulky")])
def test_the_size_decides_how_it_goes(kg, sides, want):
    assert parcel.kind(parcel.Size(D(kg), sides)) == want


def test_boxes_hold_what_weight_and_room_allow():
    assert parcel.boxes(parcel.Size(D(12), (50, 30, 30)), 2) == 1
    assert parcel.boxes(parcel.Size(D(12), (50, 30, 30)), 3) == 2          # 36 kg
    assert parcel.boxes(parcel.Size(D(1), (100, 60, 60)), 2) == 2          # kein Platz
    assert parcel.boxes(parcel.Size(D(5), (145, 40, 30)), 3) == 3          # Sperrgut je Stück


# ── Was direkt bestellbar ist ───────────────────────────────────────────────────────────────────────

def test_closed_until_the_admin_opens_it(db, staff, service, monkeypatch):
    monkeypatch.setattr(sales, "picture_of", lambda *a, **k: object())
    found, row, _ = _stock(db, staff)
    assert shop.offer(db, found, row) is None
    with pytest.raises(Conflict) as e:
        _buy(db, found, total="562.50")
    assert e.value.code == "closed"
    with pytest.raises(Invalid) as e:
        shop.update(db, staff, {"open": True})
    assert e.value.field == "parcel"
    with pytest.raises(Forbidden):
        shop.update(db, new_person(db, "staff"), {"open": True})


def test_never_before_our_papers_carry_vat(db, staff, open_shop, monkeypatch):
    found, row, _ = _stock(db, staff)
    assert shop.offer(db, found, row) == shop.Offer(3, "parcel", D("22.50"))
    monkeypatch.setattr(vat_return, "LIABLE_FROM", date(2027, 4, 1))
    assert shop.offer(db, found, row) is None


@pytest.mark.parametrize("change, word", [
    ({"content": {**PART, "safety": True}}, "sicherheitsrelevant"), ({"content": {**PART, "unit": "m"}}, "Stück")])
def test_what_is_never_sold_directly(db, staff, open_shop, change, word):
    found, row, _ = _stock(db, staff, **change)
    assert word in shop.part_problem(db, found, row) and shop.offer(db, found, row) is None


def test_missing_size_one_piece_or_a_pause_mean_ask_us(db, staff, open_shop):
    found, row, _ = _stock(db, staff, count=1)
    assert shop.offer(db, found, row) is None                     # nur eines frei
    found, row, _ = _stock(db, staff)
    row.weight_kg = None
    assert "Gewicht" in shop.part_problem(db, found, row)
    row.weight_kg = D(3)
    shop.update(db, staff, {"paused_until": date(2027, 3, 12)})
    assert shop.offer(db, found, row) is None and shop.paused_until(db) == date(2027, 3, 12)


def test_a_blocked_piece_is_not_free(db, staff, open_shop):
    found, row, made = _stock(db, staff)
    pieces.block(db, staff, made[0], "Riss")
    assert shop.offer(db, found, row).most == 2


# ── Bestellen und bezahlen ──────────────────────────────────────────────────────────────────────────

def test_the_note_is_no_order_and_the_payment_makes_exactly_one(db, staff, open_shop, mails):
    found, _, made = _stock(db, staff)
    before = db.query(Order).count()
    note = _buy(db, found)
    assert db.query(Order).count() == before and note.buyer is None and pieces.seen(db, made[0]).free
    paid = _event(open_shop.pay(note.session_id))
    assert _hook(db, paid) == "booked" and _hook(db, paid) == "known"
    assert web_orders.arrive(db, note) == "paid" and db.query(Order).count() == before + 1
    order = db.get(Order, note.order_id)
    voucher = beleg.voucher_of(db, order)
    b = payments.balance_of(db, voucher)
    assert b.paid == D("562.50") and pieces.of_order(db, order) == [made[0]] and order.due == date(2027, 3, 12)
    assert [ln.article_object_id for ln in beleg.lines_of(db, voucher)] == [found.object_id, None]
    assert len(mails) == 1 and mails[0]["papers"][0].art == "Quittung"


def test_the_papers_carry_what_the_customer_typed_and_never_change_a_record(db, staff, open_shop):
    known = new_person(db, "user", first_name="Rosa", last_name="Alt", email="kunde@example.com", phone="+41 71 000 00 00")
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    assert order.party_object_id == known.object_id and (known.last_name, known.phone) == ("Alt", "+41 71 000 00 00")
    bill = beleg.billing(db, order)
    assert bill["lines"] == ["Muster AG", "z. H. Rosa Muster"] and "Dorfstrasse 1" in bill["address"]
    assert bill["delivery_address"][:2] == ["Werkhof Muster", "Lagerweg 9"]


@pytest.mark.parametrize("price, count, pickup", [
    ("540.00", 1, False), ("19.95", 8, False), ("0.95", 8, True), ("333.35", 7, True), ("1234.55", 3, False)])
def test_the_invoice_is_what_was_paid(db, staff, open_shop, price, count, pickup):
    found, _, _ = _stock(db, staff, count=8, price=price, kg="1", sides=(20, 10, 10))
    _, order = _bought(db, open_shop, found, count=count, pickup=pickup)
    got = shipping.view(db, order)
    assert got.applies and got.problem is None
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    assert not payments.balance_of(db, beleg.voucher_of(db, order)).owed


STEP = {"what": "Kante entgraten", "who": ["Lager"]}


def _keys(db, order):
    """Die Aufgaben dieses Auftrags."""
    return sorted(t.key.split(":")[0] for src in tasks.SOURCES for t in src(db, tasks.staff_of(db), clock.utcnow()) if t.object_id == order.object_id)


def _step(db, staff, order, **more):
    return step_added.add(db, staff, order, AddIn(after=0, step={**STEP, **more}, reason="Grat an der Kante")).step


@pytest.mark.parametrize("then", ["done", "skip"])
@pytest.mark.parametrize("pickup", [False, True])
def test_a_step_added_here_comes_before_the_parcel(db, staff, open_shop, mails, pickup, then):
    """R86: solange er offen ist, geht nichts hinaus und niemand hört «bereit»; danach der gewohnte Weg, mit Aufgabe und Mail. Bug-Form:
    mit dem Schritt dazu verschwand «Versendet» für immer, und nach ihm blieb gar keine Aufgabe."""
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found, pickup=pickup)
    wanted = shipping.view(db, order)
    assert _keys(db, order) == ["ship"]
    n = _step(db, staff, order)
    got = shipping.view(db, order)
    assert got.applies and got.problem == "Zuerst «Kante entgraten» erledigen." and _keys(db, order) == ["step"]
    for call in (lambda: shipping.ship(db, staff, order, _scans(wanted), expected=wanted.gross), lambda: shipping.ready(db, staff, order)):
        with pytest.raises(Conflict) as e:
            call()
        assert e.value.code == "shipping"
    (piece,) = pieces.of_order(db, order)
    with pytest.raises(Rejected):
        finish.finish(db, staff, order, piece.object_id, "customer", scanned=True)
    steps.done(db, staff, order, n, piece.object_id, scanned=True) if then == "done" else steps.skip(db, staff, order, n, "Kein Grat")
    got = shipping.view(db, order)
    assert got.problem is None and _keys(db, order) == ["ship"]
    if pickup:
        shipping.ready(db, staff, order)
        assert web_orders.state_of(db, note, order) == "ready"
    mails.clear()
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    assert web_orders.state_of(db, note, order) == ("picked" if pickup else "shipped") and len(mails) == 1
    assert "ship" not in _keys(db, order)


def test_a_check_at_the_added_step_holds_the_parcel(db, staff, open_shop):
    """T3, T8 und T4 gelten auch hier: wartet die zweite Person, ist sie dran; ist das Stück gesperrt, geht es nicht hinaus."""
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    checks = [{"ask": "Kante gut?", "form": "yesno", "expect": True, "by": "other", "if_bad": "block"}]
    n = _step(db, staff, order, checks=checks)
    fact = steps.skip(db, staff, order, n, "Kein Grat")                         # mit Prüfpunkt: erst, wenn es jemand bestätigt
    assert "Bestätigung" in shipping.view(db, order).problem and _keys(db, order) == ["deviation"]
    steps.undo(db, staff, order, fact.id, "Doch")
    (piece,) = pieces.of_order(db, order)
    steps.done(db, staff, order, n, piece.object_id, scanned=True)
    assert "Prüfung" in shipping.view(db, order).problem and _keys(db, order) == ["check"]
    other = new_person(db, "staff")
    other.competences = ["Lager"]
    checking.second(db, other, order, n, piece.object_id, [AnswerIn(point=0, values=[False])])
    got = shipping.view(db, order)
    assert "gesperrt" in got.problem and _keys(db, order) == ["ship"]
    with pytest.raises(Conflict):
        shipping.ship(db, staff, order, _scans(got), expected=got.gross)


def test_another_piece_does_not_slip_past_the_added_step(db, staff, open_shop):
    """Gescannt wird ein anderes Stück desselben Artikels: an ihm ist der Schritt noch nicht gemacht (T6), und nichts geschieht."""
    found, _, made = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    (piece,) = pieces.of_order(db, order)
    steps.done(db, staff, order, _step(db, staff, order), piece.object_id, scanned=True)
    got = shipping.view(db, order)
    other = next(p for p in made if p.id != piece.id)
    with db.begin_nested() as sp:
        with pytest.raises(Rejected, match="Kante entgraten"):
            shipping.ship(db, staff, order, [shipping.Scan(other.object_id)], expected=got.gross)
        sp.rollback()
    assert pieces.of_order(db, order) == [piece]


def test_ready_was_said_and_then_a_step_came(db, staff, open_shop, mails):
    """Der Kunde hat «bereit» schon erhalten: seine Seite sagt es nicht mehr, am Auftrag steht, dass ihm jemand Bescheid geben soll – keine
    Mail von selbst. Danach meldet es ein Mensch neu."""
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found, pickup=True)
    shipping.ready(db, staff, order)
    assert _keys(db, order) == [] and shipping.view(db, order).told is None
    sent = len(mails)
    n = _step(db, staff, order)
    got = shipping.view(db, order)
    assert web_orders.state_of(db, note, order) == "ordered" and len(mails) == sent and not got.ready
    assert "schon" in got.told and "bereit" in got.told and _keys(db, order) == ["step"]
    (piece,) = pieces.of_order(db, order)
    steps.done(db, staff, order, n, piece.object_id, scanned=True)
    assert shipping.view(db, order).told is None and _keys(db, order) == ["ship"]
    shipping.ready(db, staff, order)
    assert web_orders.state_of(db, note, order) == "ready" and _keys(db, order) == [] and len(mails) == sent + 1
    with pytest.raises(Conflict, match="weiss es schon"):
        shipping.ready(db, staff, order)


def test_two_pieces_one_gone_by_hand_the_other_keeps_its_task(db, staff, open_shop):
    """Jemand schliesst ein Stück einzeln ab: das andere darf nicht ohne Aufgabe liegen bleiben."""
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found, count=2)
    n = _step(db, staff, order)
    a, b = pieces.of_order(db, order)
    steps.done(db, staff, order, n, a.object_id, scanned=True)
    finish.finish(db, staff, order, a.object_id, "customer", scanned=True)
    assert _keys(db, order) == ["step"]
    steps.done(db, staff, order, n, b.object_id, scanned=True)
    assert _keys(db, order) == ["finish"] and not shipping.view(db, order).applies


def _told(db, staff, shop_, *, checks=None, **kw):
    """Abholung, der Schritt dazu ist gemacht, und der Kunde hat «bereit» erhalten."""
    found, _, made = _stock(db, staff)
    note, order = _bought(db, shop_, found, pickup=True, **kw)
    n = _step(db, staff, order, **({"checks": checks} if checks else {}))
    (piece,) = pieces.of_order(db, order)
    steps.done(db, staff, order, n, piece.object_id, scanned=True, answers=[AnswerIn(point=0, values=[True])] if checks else [])
    shipping.ready(db, staff, order)
    assert _state(db, note, order) == ("ready", [])
    return note, order, n, piece, found, made


def _state(db, note, order):
    return web_orders.state_of(db, note, order), _keys(db, order)


def _last_fact(db, order):
    return max(f.id for f in steps.load(db, order).facts)


def test_a_step_undone_after_ready_makes_it_untrue_until_told_anew(db, staff, open_shop, mails):
    """Bug-Form: nur ein NEUER Schritt zählte; ein zurückgenommener liess «Liegt bereit» stehen. Auch nach dem Erledigen gilt die alte
    Meldung nicht wieder: dem Kunden wurde gesagt, dass es dauert."""
    note, order, n, piece, _, _ = _told(db, staff, open_shop)
    steps.undo(db, staff, order, _last_fact(db, order), "Grat vergessen")
    assert _state(db, note, order) == ("ordered", ["step"]) and shipping.view(db, order).told == shipping.TOLD
    steps.done(db, staff, order, n, piece.object_id, scanned=True)
    assert _state(db, note, order) == ("ordered", ["ship"]) and shipping.view(db, order).told is None
    sent = len(mails)
    shipping.ready(db, staff, order)
    assert _state(db, note, order) == ("ready", []) and len(mails) == sent + 1


@pytest.mark.parametrize("good", [True, False])
def test_a_corrected_answer_after_ready_counts_only_if_it_turns_bad(db, staff, open_shop, good):
    checks = [{"ask": "Kante gut?", "form": "yesno", "expect": True, "by": "doer", "if_bad": "rework", "rework_max": 2}]
    note, order, n, piece, _, _ = _told(db, staff, open_shop, checks=checks)
    (answer,) = steps.load(db, order).answers
    checking.correct(db, staff, order, answer.id, AnswerIn(point=0, values=[good]), "Vertippt")
    if good:
        assert _state(db, note, order) == ("ready", [])
        return
    assert _state(db, note, order) == ("ordered", ["step"]) and shipping.view(db, order).told == shipping.TOLD
    last = steps.load(db, order).answers[-1]                                    # und zurück, ohne den Schritt neu zu machen
    with db.begin_nested() as sp:
        checking.correct(db, staff, order, last.id, AnswerIn(point=0, values=[True]), "War doch gut")
        assert _state(db, note, order) == ("ordered", ["ship"])
        sp.rollback()
    steps.done(db, staff, order, n, piece.object_id, scanned=True, answers=[AnswerIn(point=0, values=[True])])
    assert _state(db, note, order) == ("ordered", ["ship"])


def test_the_answer_to_the_money_question_keeps_ready(db, staff, open_shop):
    """«Verrechnen?» ist Geld, kein Schritt."""
    from app.models import OrderDeviation
    note, order, _, _, _, _ = _told(db, staff, open_shop)
    added = db.query(OrderDeviation).filter_by(order_id=order.id, kind="added").one()
    line = beleg.lines_of(db, beleg.voucher_of(db, order))[0]
    db.add(OrderDeviation(order_id=order.id, kind="bill", step=added.step, refers_id=added.id, voucher_line_id=line.id))
    db.flush()
    assert _state(db, note, order) == ("ready", [])


def test_what_changed_hands_after_ready(db, staff, open_shop):
    """Ein Schritt dazu, während kein Stück da ist, stösst «bereit» um; ein anderes Stück, das früher einmal gesperrt war, nicht."""
    found, _, made = _stock(db, staff)
    note, order = _bought(db, open_shop, found, pickup=True)
    (piece,) = pieces.of_order(db, order)
    shipping.ready(db, staff, order)
    other = next(p for p in made if p.id != piece.id)
    pieces.let_go(db, staff, order, piece)
    pieces.block(db, staff, piece, "Riss")                                      # es gehört nicht mehr dazu
    pieces.grip(db, staff, order, other)
    assert _state(db, note, order) == ("ready", [])
    pieces.let_go(db, staff, order, other)
    _step(db, staff, order)
    assert _state(db, note, order)[0] == "ordered"


def test_another_piece_after_ready_still_needs_the_added_step(db, staff, open_shop):
    note, order, _, piece, _, made = _told(db, staff, open_shop)
    pieces.let_go(db, staff, order, piece)
    pieces.grip(db, staff, order, next(p for p in made if p.id != piece.id))
    assert _state(db, note, order) == ("ordered", ["step"])


def test_a_blocked_part_inside_is_not_ready(db, staff, open_shop, mails):
    """T5 gilt auch für ein Teil, das darin verbaut ist."""
    from app.schemas.step import UseIn
    from app.services import orders
    from tests.test_geld import make_order
    from tests.test_linie_stueck import _article, _flow
    hook = _article(db, staff, "Haken")
    part, = pieces.receive(db, staff, hook, pieces.Incoming(origin="found", reason="Bestand"))
    found, _, _ = _stock(db, staff, count=2)
    job = make_order(db, staff, content=_flow(womit=[{"article": hook.object_id, "quantity": "1"}], n=1))
    made, = orders.make(db, staff, job, found.object_id, 1)
    steps.done(db, staff, job, 1, made.object_id, scanned=True, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    finish.finish(db, staff, job, made.object_id, "stock", scanned=True)
    note, order = _bought(db, open_shop, found, pickup=True)
    (held,) = pieces.of_order(db, order)
    if held.id != made.id:
        pieces.let_go(db, staff, order, held)
        pieces.grip(db, staff, order, made)
    shipping.ready(db, staff, order)
    pieces.block(db, staff, part, "Riss")
    sent = len(mails)
    assert _state(db, note, order) == ("ordered", ["ship"])
    with pytest.raises(Conflict, match="gesperrt"):
        shipping.ready(db, staff, order)
    assert len(mails) == sent


def test_an_old_message_without_its_moment_still_counts(db, staff, open_shop):
    """Meldungen von früher tragen den Augenblick nicht: dann gilt der des Ereignisses."""
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found, pickup=True)
    shipping.log.event(db, shipping.READY, order.object_id, {})
    assert _state(db, note, order) == ("ready", [])


@pytest.mark.parametrize("step", [True, False])
def test_blocked_after_ready_is_no_longer_ready(db, staff, open_shop, mails, step):
    """T5: gesperrt, nachdem der Kunde «bereit» erhielt – wieder eine Aufgabe, auch ohne Schritt dazu; entsperrt gilt die alte Meldung
    nicht wieder."""
    if step:
        note, order, _, piece, _, _ = _told(db, staff, open_shop)
    else:
        found, _, _ = _stock(db, staff)
        note, order = _bought(db, open_shop, found, pickup=True)
        (piece,) = pieces.of_order(db, order)
        shipping.ready(db, staff, order)
    pieces.block(db, staff, piece, "Riss")
    assert _state(db, note, order) == ("ordered", ["ship"])
    sent = len(mails)
    with pytest.raises(Conflict, match="gesperrt"):
        shipping.ready(db, staff, order)
    assert len(mails) == sent
    pieces.unblock(db, staff, piece, "Doch gut")
    assert _state(db, note, order) == ("ordered", ["ship"])
    shipping.ready(db, staff, order)
    assert _state(db, note, order) == ("ready", [])


@pytest.mark.parametrize("before", [True, False])
def test_ready_never_for_a_blocked_version(db, staff, open_shop, mails, before):
    """T10: die Fassung ist gesperrt – vor der Meldung wird sie abgewiesen, danach gilt sie nicht mehr."""
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found, pickup=True)
    if not before:
        shipping.ready(db, staff, order)
    articles.release(db, staff, found, {**PART, "spec": ["Rinne 2"]}, "Zweite", None, art.Change(interchangeable="yes", previous="blocked"))
    sent = len(mails)
    assert _state(db, note, order) == ("ordered", ["ship"])
    with pytest.raises(Conflict, match="gesperrt"):
        shipping.ready(db, staff, order)
    assert len(mails) == sent


@pytest.mark.parametrize("pickup", [True, False])
def test_one_gone_by_hand_the_button_says_what_is_true(db, staff, open_shop, pickup):
    """Bug-Form: «Dieser Auftrag wird nicht abgeholt.» an einer Abholung, aus der ein Teil schon weg ist."""
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found, count=2, pickup=pickup)
    a, b = pieces.of_order(db, order)
    finish.finish(db, staff, order, a.object_id, "customer", scanned=True)

    def press():
        if pickup:
            shipping.ready(db, staff, order)
        else:
            shipping.ship(db, staff, order, [shipping.Scan(b.object_id)], expected="0")
    with pytest.raises(Conflict, match="schon beim Kunden.*einzeln"):
        press()
    finish.finish(db, staff, order, b.object_id, "customer", scanned=True)
    with pytest.raises(Conflict, match="nichts .mehr."):
        press()


def test_what_is_shipped_is_not_picked_up(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    with pytest.raises(Conflict, match="nicht abgeholt"):
        shipping.ready(db, staff, order)


def test_short_and_a_step_the_office_still_hears_of_it(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    (piece,) = pieces.of_order(db, order)
    pieces.let_go(db, staff, order, piece)
    _step(db, staff, order)
    assert "ship-short" in _keys(db, order) and shipping.view(db, order).problem == "Zuerst ein Stück greifen."


def test_sold_from_stock_without_the_website(db, staff, open_shop):
    """Ein bezahlter Auftrag ab Lager von Hand: derselbe Weg, die Aufgabe ist «Abschliessen»."""
    from app.domain import template as tpl
    from tests.test_geld import line, make_order
    found, _, made = _stock(db, staff)
    order = make_order(db, staff, content=tpl.clean({"billing": "at_end", "start": {"pieces": "existing"}, "steps": [],
                                                     "finish": {"good": "customer", "papers": []}}))
    beleg.add_line(db, order.object_id, line(kind="goods", quantity="1", price="100.00", article=found.object_id))
    beleg.set_ownership(db, order.object_id, "party")
    payments.record(db, staff, beleg.voucher_of(db, order), day=DAY, amount=D("108.10"), method="bank")
    pieces.grip(db, staff, order, made[0])
    n = _step(db, staff, order)
    assert "Kante entgraten" in shipping.view(db, order).problem and "step" in _keys(db, order) and "finish" not in _keys(db, order)
    steps.done(db, staff, order, n, made[0].object_id, scanned=True)
    got = shipping.view(db, order)
    assert got.problem is None and "finish" in _keys(db, order)
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    assert finish.went_out(db, order)


@pytest.mark.parametrize("country, ship, pickup", [("DE", "CH", False), ("CH", "LI", False), ("LI", "LI", False),
                                                   ("AT", "CH", True), ("US", "CH", False)])
def test_paid_always_means_an_order_wherever_the_card_lives(db, staff, open_shop, country, ship, pickup):
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found, pickup=pickup, pay={"country": country, "ship": ship, "company": ""})
    assert {ln.tax_code for ln in beleg.lines_of(db, beleg.voucher_of(db, order))} == {"normal"}
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)


def test_a_changed_price_is_said_before_the_note(db, staff, open_shop):
    found, row, _ = _stock(db, staff)
    row.price_from = D("600.00")
    with pytest.raises(Conflict) as e:
        _buy(db, found, total="562.50")
    assert e.value.code == "price" and "622.50" in e.value.detail and db.query(WebOrder).count() == 0


def test_the_price_of_the_note_holds_after_it(db, staff, open_shop):
    found, row, _ = _stock(db, staff)
    note = _buy(db, found)
    row.price_from = D("600.00")
    assert _hook(db, _event(open_shop.pay(note.session_id))) == "booked"
    assert payments.balance_of(db, beleg.voucher_of(db, db.get(Order, note.order_id))).paid == D("562.50")


def test_a_wrong_amount_is_never_booked_silently(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    note = _buy(db, found)
    paid = open_shop.pay(note.session_id)
    paid["amount_total"] -= 100
    assert _hook(db, _event(paid)) == stripe_pay.UNBOOKED and note.order_id is None


def test_the_last_piece_paid_twice_makes_two_orders_and_a_red_task(db, staff, open_shop, mails):
    found, _, _ = _stock(db, staff, count=2)
    first, second = _buy(db, found, count=2), _buy(db, found, count=2)
    assert _hook(db, _event(open_shop.pay(first.session_id))) == "booked"
    assert open_shop.closed == [second.session_id]                 # das zweite Zahlfeld geht zu
    assert _hook(db, _event(open_shop.pay(second.session_id, email="zwei@example.com"))) == "booked"
    late = db.get(Order, second.order_id)
    assert pieces.of_order(db, late) == [] and web_orders.view(db, second)["short"]
    assert "weg" in mails[-1]["lead"][2]
    keys = {t.key.split(":")[0]: t.object_id for t in shipping._tasks(db)}
    assert keys == {"ship": db.get(Order, first.order_id).object_id, "ship-short": late.object_id}


def test_a_new_field_closes_the_old_one(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    first = _buy(db, found)
    _buy(db, found, count=2, before=first.token)
    assert open_shop.closed == [first.session_id]


def test_the_clock_catches_what_the_webhook_missed(db, staff, open_shop, monkeypatch):
    from datetime import timedelta
    found, _, _ = _stock(db, staff)
    note = _buy(db, found)
    assert web_orders.waiting(db) == []                            # eben erst angelegt
    now = clock.utcnow()
    monkeypatch.setattr(clock, "utcnow", lambda: now + timedelta(minutes=5))
    assert web_orders.waiting(db) == [note.id] and web_orders.catch_up(db, note.id) is False
    open_shop.pay(note.session_id)
    assert web_orders.catch_up(db, note.id) is True and web_orders.waiting(db) == []


def test_an_expired_field_is_not_asked_again(db, staff, open_shop, monkeypatch):
    from datetime import timedelta
    found, _, _ = _stock(db, staff)
    note = _buy(db, found)
    open_shop.sessions[note.session_id]["status"] = "expired"
    now = clock.utcnow()
    monkeypatch.setattr(clock, "utcnow", lambda: now + timedelta(minutes=40))
    web_orders.catch_up(db, note.id)
    assert web_orders.waiting(db) == []


# ── «Versendet» ─────────────────────────────────────────────────────────────────────────────────────

def test_shipped_does_it_all_at_once(db, staff, open_shop, mails):
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found, count=2)
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), tracking="99.00.123456.12345678", expected=got.gross)
    assert not shipping.view(db, order).applies and len(beleg.issued(db, beleg.voucher_of(db, order))) == 1
    seen = web_orders.view(db, note)
    assert seen["state"] == "shipped" and seen["tracking"] == "990012345612345678" and not seen["may_cancel"]
    assert shipping._tasks(db) == [] and [d.art for d in mails[-1]["papers"]] == ["Rechnung", "Lieferschein"]
    invoice = mails[-1]["papers"][0]
    assert invoice.facts["Ihre Referenz"] == "B-77"


def test_a_shipment_with_an_unchecked_safety_part_inside_needs_a_person_and_a_reason(db, staff, open_shop):
    from app.models import OrderDeviation
    from app.schemas.step import UseIn
    from app.services import orders, steps
    from tests.test_geld import make_order
    from tests.test_linie_stueck import _article, _flow
    hook = _article(db, staff, "Haken", safety=True)
    part, = pieces.receive(db, staff, hook, pieces.Incoming(origin="found", reason="Bestand"))
    found, _, _ = _stock(db, staff, count=2)
    job = make_order(db, staff, content=_flow(womit=[{"article": hook.object_id, "quantity": "1"}], n=1))
    made, = orders.make(db, staff, job, found.object_id, 1)
    steps.done(db, staff, job, 1, made.object_id, scanned=True, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    finish.finish(db, staff, job, made.object_id, "stock", scanned=True)
    _, order = _bought(db, open_shop, found)
    # Die Website verkauft es nicht von selbst; scannt es jemand statt des gegriffenen, fragt der Versand.
    assert made.id not in {p.id for p in [*shop.free(db, found.object_id), *pieces.of_order(db, order)]}
    got = shipping.view(db, order)
    with pytest.raises(Invalid) as e:
        shipping.ship(db, staff, order, [shipping.Scan(made.object_id)], expected=got.gross)
    assert e.value.field == "risk"
    shipping.ship(db, staff, order, [shipping.Scan(made.object_id, risk="Von Hand geprüft")], expected=got.gross)
    assert db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id).one().reason.startswith("Hinaus mit Grund: Von Hand geprüft. Dagegen sprach: ")


def test_the_scan_refuses_the_wrong_part_and_swaps_the_same(db, staff, open_shop):
    found, _, made = _stock(db, staff)
    _, _, (other, *_) = _stock(db, staff, name="Trichter")
    _, order = _bought(db, open_shop, found)
    got = shipping.view(db, order)
    with pytest.raises(Invalid) as e:
        shipping.ship(db, staff, order, [shipping.Scan(other.object_id)], expected=got.gross)
    assert "Falsches Teil" in e.value.detail
    with pytest.raises(Invalid):                                   # zu viele
        shipping.ship(db, staff, order, [shipping.Scan(made[0].object_id), shipping.Scan(made[1].object_id)], expected=got.gross)
    shipping.ship(db, staff, order, [shipping.Scan(made[2].object_id)], expected=got.gross)
    assert finish.delivered(db, [p.id for p in made]).keys() == {made[2].id} and pieces.seen(db, made[0]).free


def test_who_may_not_issue_ships_and_leaves_the_invoice(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    packer = new_person(db, "staff")
    packer.competences = ["Lager"]
    shipping.ship(db, packer, order, _scans(shipping.view(db, order)))
    voucher = beleg.voucher_of(db, order)
    assert not beleg.issued(db, voucher) and finish.live_of(db, order)
    from app.schemas.money import ServiceIn
    from app.services import invoices
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert not payments.balance_of(db, voucher).owed


def test_the_amount_on_the_button_is_the_amount_released(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    with pytest.raises(Conflict) as e:
        shipping.ship(db, staff, order, _scans(shipping.view(db, order)), expected="1.00")
    assert e.value.code == "amount"


def test_unpaid_there_is_no_such_button(db, staff, open_shop):
    from tests.test_geld import line, make_order
    from app.domain import template as tpl
    found, _, made = _stock(db, staff)
    order = make_order(db, staff, content=tpl.clean({"billing": "at_end", "start": {"pieces": "existing"}, "steps": [],
                                                     "finish": {"good": "customer", "papers": []}}))
    beleg.add_line(db, order.object_id, line(kind="goods", quantity="1", price="100.00", article=found.object_id))
    got = shipping.view(db, order)
    assert got.applies and "Offen sind noch" in got.problem


def test_pickup_tells_once_and_hands_over(db, staff, open_shop, mails):
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found, pickup=True)
    shipping.ready(db, staff, order)
    assert web_orders.view(db, note)["state"] == "ready" and shipping._tasks(db) == []
    with pytest.raises(Conflict):
        shipping.ready(db, staff, order)
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    assert web_orders.view(db, note)["state"] == "picked"


# ── Storno ──────────────────────────────────────────────────────────────────────────────────────────

def test_the_customer_cancels_until_it_is_gone(db, staff, open_shop, mails):
    found, _, made = _stock(db, staff)
    note, order = _bought(db, open_shop, found)
    web_orders.cancel(db, note)
    web_orders.cancel(db, note)                                    # zweimal geklickt
    assert web_orders.view(db, note)["state"] == "cancelled" and pieces.seen(db, made[0]).free
    assert payments.balance_of(db, beleg.voucher_of(db, order)).open == D("-562.50")
    assert any(t.object_id == order.object_id for t in payments._refund_tasks(db))
    with pytest.raises(Conflict):                                  # wir scannen im selben Moment
        shipping.ship(db, staff, order, [shipping.Scan(made[0].object_id)], expected="562.50")


def test_no_cancel_once_shipped(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found)
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    with pytest.raises(Conflict) as e:
        web_orders.cancel(db, note)
    assert e.value.code == "shipped"


# ── Zurückgenommen ──────────────────────────────────────────────────────────────────────────────────

def test_a_returned_piece_can_be_sold_again(db, staff, open_shop):
    found, row, made = _stock(db, staff, count=2)
    _, order = _bought(db, open_shop, found)
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    piece = made[0]
    note = db.query(WebOrder).filter(WebOrder.order_id == order.id).one()
    assert shop.offer(db, found, row) is None
    finish.take_back(db, staff, piece, reason="Falsch geliefert", blocked=False, holder=None, scanned=True)
    assert pieces.seen(db, piece).free and shop.offer(db, found, row).most == 2
    seen = web_orders.view(db, note)                               # sie bleibt geliefert, stornieren geht nicht
    assert seen["state"] == "shipped" and not seen["may_cancel"] and shipping._tasks(db) == []
    _, again = _bought(db, open_shop, found, count=2, pay={"email": "zwei@example.com"})
    got = shipping.view(db, again)
    shipping.ship(db, staff, again, _scans(got), expected=got.gross)
    assert pieces.seen(db, piece).holder == again.party_object_id


def test_taken_back_blocked_stays_out_of_the_shop_and_only_once(db, staff, open_shop):
    found, _, made = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    with pytest.raises(Conflict):                                  # noch gar nicht draussen
        finish.take_back(db, staff, made[0], reason="Riss", blocked=True, holder=None, scanned=True)
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), expected=got.gross)
    finish.take_back(db, staff, made[0], reason="Riss", blocked=True, holder=None, scanned=True)
    assert made[0].id not in {p.id for p in shop.free(db, found.object_id)}
    with pytest.raises(Conflict):
        finish.take_back(db, staff, made[0], reason="noch einmal", blocked=False, holder=None, scanned=True)


# ── Artikel an der Position ─────────────────────────────────────────────────────────────────────────

def test_a_line_knows_its_article_and_work_has_none(db, staff):
    from tests.test_geld import line, make_order
    found = articles.create(db, staff, "Rinne")
    articles.release(db, staff, found, PART, "Erste Fassung", None, art.Change())
    order = make_order(db, staff)
    ln = beleg.add_line(db, order.object_id, line(kind="goods", price="10.00", article=found.object_id))
    assert ln.article_object_id == found.object_id
    with pytest.raises(Invalid) as e:
        beleg.add_line(db, order.object_id, line(kind="goods", price="10.00", article=999_999_998))
    assert e.value.field == "article"


# ── Aufgaben: jede wird gefunden ────────────────────────────────────────────────────────────────────

def test_the_order_is_one_task_not_two(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    _, order = _bought(db, open_shop, found)
    mine = [t.key for t in tasks.collect(db) if t.object_id == order.object_id]
    assert mine == [f"ship:{order.object_id}"]


def test_no_payment_leaves_no_personal_data(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    note = _buy(db, found)
    assert note.buyer is None and db.query(MoneyEvent).count() == 0
    assert db.query(UserProfile).filter(UserProfile.email == "kunde@example.com").count() == 0


# ── Die echten Mails ────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("lang, subject, page", [
    ("de", "Bestellung", "/bestellung?t="), ("fr", "Commande", "/fr/commande?t="),
    ("en", "Order", "/en/order?t="), ("it", "Ordine", "/it/ordine?t=")])
def test_the_real_mail_speaks_the_language_and_opens_the_page(db, staff, service, monkeypatch, lang, subject, page):
    from app.models import MailLink, Message, MessageParty
    from tests.factories import post_office
    monkeypatch.setattr(sales, "picture_of", lambda *a, **k: object())
    shop.update(db, staff, {"open": True, "parcel": D("22.50"), "bulky": D("32.50")})
    post_office(db, monkeypatch, dc.company(sites.operator(db).object_id))
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, service, found, lang=lang)
    got = shipping.view(db, order)
    shipping.ship(db, staff, order, _scans(got), tracking="990012345612345678", expected=got.gross)
    ids = [m for (m,) in db.query(MessageParty.message_id).filter(MessageParty.object_id == order.object_id,
                                                                  MessageParty.role == "about")]
    sent = db.query(Message).filter(Message.id.in_(ids)).order_by(Message.id).all()
    assert len(sent) == 2 and sent[0].subject.startswith(subject)
    assert db.query(MailLink).filter(MailLink.message_id.in_(ids)).count() == 2
    whole = "".join(str(getattr(sent[0], c.name) or "") for c in Message.__table__.columns)
    assert f"{page}{note.token}" in whole
    seen = web_orders.view(db, note)
    assert len(seen["papers"]) == 3 and all("/dokument?t=" in p["url"] for p in seen["papers"])
