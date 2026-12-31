"""►►► **E13 «Schluss als Tor»** – R15, R26, R41–R43, R62; Tore T5, T6, T7, T10. ◄◄◄

Je Regel ein Test, je Tor die Gegenprobe – ein Tor, das nie anschlägt, ist von einem kaputten nicht zu
unterscheiden."""

from __future__ import annotations

from datetime import date, timedelta
from html import escape
from types import SimpleNamespace
from decimal import Decimal

import pytest

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain import finish as dfin
from app.domain import gates
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import Article, Attachment
from app.schemas.money import ServiceIn
from app.services import articles, attachments, deadlines, documents, finish, finish_papers, objects, people, proofs, signing, invoices, offers, pieces, steps, tasks
from app.services import money as beleg
from tests.factories import fill_conformity, house, new_person, party
from tests.runner import session
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept

DAY = date(2027, 3, 10)
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Konsole"]}
PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
       "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
BAR = {**PART, "unit": "m", "spec": ["Rohr 40x40"]}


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
    who.competences = ["Bauen", "Konstruieren", "Büro", "Lager"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _article(db, staff, content=PART, name="Konsole"):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, content, "Erste Fassung", None, art.Change())
    return found


def _flow(good="customer", billing="none", papers=()):
    return tpl.clean({"billing": billing, "start": {"pieces": "existing"},
                      "finish": {"good": good, "papers": list(papers)},
                      "steps": [{"what": "Montieren", "who": ["Bauen"], "where": "here", "sometimes": False}]})


def _order(db, staff, *, good="customer", billing="none", count=1, origin="found"):
    console = _article(db, staff)
    who = party(db, "Kunde")
    kw = {"party": who.object_id} if origin == "customer" else {"reason": "Anfangsbestand"}
    made = pieces.receive(db, staff, console, pieces.Incoming(origin=origin, count=count, **kw))
    order = make_order(db, staff, content=_flow(good, billing), customer=who)
    for p in made:
        pieces.grip(db, staff, order, p)
    return order, made


def _done(db, staff, order, p):
    return steps.done(db, staff, order, 1, p.object_id, scanned=True)


# ── Die Vorlage sagt, wohin ─────────────────────────────────────────────────────────────────────────

def test_the_template_finish_is_cleaned_and_names_its_field():
    assert tpl.clean_finish({"good": "stock", "papers": ["conformity", "protocol"]}) == {
        "good": "stock", "papers": ["protocol", "conformity"]}
    for raw, field in [({"good": "weg"}, "content.finish.good"), ({"papers": ["x"]}, "content.finish.papers"),
                       ({"wohin": 1}, "content.finish")]:
        with pytest.raises(Invalid) as e:
            tpl.clean_finish(raw)
        assert e.value.field == field


def test_targets_follow_the_template_and_the_owner():
    assert dfin.targets(False, "customer", False) == ["customer"]
    assert dfin.targets(True, "customer", False) == ["stay"]
    assert dfin.targets(True, "customer", True) == ["stay", "back"]


# ── T6 «hinaus» ─────────────────────────────────────────────────────────────────────────────────────

def test_t6_holds_the_finish_until_every_step_is_done(db, staff):
    order, (p,) = _order(db, staff)
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert e.value.code == "gate_T6" and "Montieren" in e.value.detail
    _done(db, staff, order, p)
    row = finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert row.outcome == "good" and pieces.seen(db, p).holder == order.party_object_id


def test_t6_counter_check_without_the_gate_it_goes_out(db, staff):
    order, (p,) = _order(db, staff)
    with gates.off("T6"):
        assert finish.finish(db, staff, order, p.object_id, "customer", scanned=True).outcome == "good"


# ── T5 «gesperrt» ───────────────────────────────────────────────────────────────────────────────────

def test_t5_a_blocked_piece_never_goes_out_but_may_stay(db, staff):
    order, (p,) = _order(db, staff)
    pieces.block(db, staff, p, "Riss")
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert e.value.code == "gate_T5"
    row = finish.finish(db, staff, order, p.object_id, "stay", scanned=True)
    assert row.outcome == "blocked"
    with gates.off("T5"):
        assert dfin.line_piece_problem(word="x", finished_here=True, to_customer=True, blocked=True, on_other=None,
                                       sample=False, line_price=Decimal(1), zero_reason=None, room=Decimal(1),
                                       amount=Decimal(1)) is None
    assert "gesperrt" in dfin.line_piece_problem(word="x", finished_here=True, to_customer=True, blocked=True,
                                                 on_other=None, sample=False, line_price=Decimal(1),
                                                 zero_reason=None, room=Decimal(1), amount=Decimal(1))


def test_a_blocked_customer_piece_can_go_back(db, staff):
    order, (p,) = _order(db, staff, origin="customer")
    pieces.block(db, staff, p, "nicht reparierbar")
    row = finish.finish(db, staff, order, p.object_id, "back", scanned=True)
    assert row.target == "back" and pieces.seen(db, p).holder == order.party_object_id


def test_a_wrong_target_is_refused_at_its_field(db, staff):
    order, (p,) = _order(db, staff)
    _done(db, staff, order, p)
    with pytest.raises(Invalid) as e:
        finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    assert e.value.field == "target"


def test_undo_brings_the_piece_back_into_the_order(db, staff):
    order, (p,) = _order(db, staff, good="stock")
    _done(db, staff, order, p)
    row = finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    with pytest.raises(Invalid):
        finish.undo(db, staff, order, row.id, "")
    finish.undo(db, staff, order, row.id, "falsch abgeschlossen")
    assert p.id not in finish.live_of(db, order)
    assert pieces.seen(db, p).order is not None


# ── Die Position trägt Stücke (S3) und T7 ───────────────────────────────────────────────────────────

def test_only_a_piece_finished_to_the_customer_goes_on_a_line(db, staff):
    order, (p,) = _order(db, staff, billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00"))
    with pytest.raises(Conflict):
        finish.assign(db, staff, order, ware.id, p.object_id)
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, p.object_id)
    assert [x.id for x in finish.line_pieces(db, [ware.id])[ware.id]] == [p.id]
    with pytest.raises(Conflict):
        finish.assign(db, staff, order, ware.id, p.object_id)


def test_t7_holds_the_final_invoice_until_every_piece_is_finished(db, staff):
    order, (p,) = _order(db, staff, billing="at_end")
    beleg.add_line(db, order.object_id, line())
    voucher = beleg.voucher_of(db, order)
    assert "nicht abgeschlossen" in finish.halt_problem(db, order, voucher)
    assert "nicht abgeschlossen" in (invoices.issue_problem(db, order, voucher, DAY) or "")
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert finish.halt_problem(db, order, voucher) is None
    assert "nicht abgeschlossen" not in (invoices.issue_problem(db, order, voucher, DAY) or "")


def test_t7_with_ownership_to_the_party_every_delivered_piece_is_on_a_line(db, staff):
    order, (p,) = _order(db, staff, billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00"))
    voucher = beleg.voucher_of(db, order)
    voucher.ownership = "party"
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert "auf keiner Position" in finish.halt_problem(db, order, voucher)
    finish.assign(db, staff, order, ware.id, p.object_id)
    assert finish.halt_problem(db, order, voucher) is None
    assert f"Stück {p.object_id}" in invoices.preview(db, order.object_id, ServiceIn())["html"]


def test_after_the_acceptance_a_delivered_piece_still_goes_on_its_line(db, staff):
    """Geliefert wird nach der Zusage – die Positionen sind fest, die Stücke noch nicht (Bug-Form: nur im Editor)."""
    order, (p,) = _order(db, staff, billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00"))
    beleg.set_ownership(db, order.object_id, "party")
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    seen = beleg.view(db, order.object_id, staff)
    assert not seen["may_edit"] and seen["stage"] == "accepted" and "auf keiner Position" in seen["why"]
    assert finish.view(db, staff, order).unbilled == [p.object_id]
    finish.assign(db, staff, order, ware.id, p.object_id)
    assert "auf keiner Position" not in (beleg.view(db, order.object_id, staff)["why"] or "")


def test_a_sample_with_a_price_is_said_before_the_offer(db, staff):
    """Gegenprobe: gratis, eine Arbeit oder ein Serienteil sagt nichts."""
    console = _article(db, staff, {**PART, "maturity": "sample"})
    [p] = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Anfangsbestand"))
    order = make_order(db, staff, content=_flow("customer", "at_end"), customer=party(db, "Kunde"))
    pieces.grip(db, staff, order, p)
    hint = lambda o: beleg.view(db, o.object_id, staff)["sample_hint"]  # noqa: E731
    beleg.add_line(db, order.object_id, line(price="500.00"))
    assert hint(order) is None
    beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", price="80.00"))
    assert str(p.object_id) in hint(order) and "«Serie»" in hint(order)
    series, _ = _order(db, staff, billing="at_end")
    beleg.add_line(db, series.object_id, line(kind="goods", text="Konsole", price="80.00"))
    assert hint(series) is None


def test_an_order_without_pieces_has_no_finish():
    assert not finish.applies({"start": {"pieces": "none"}})
    assert finish.applies({"start": {"pieces": "existing"}})


# ── R47 Nachweis an der Fähigkeit ───────────────────────────────────────────────────────────────────

def test_r47_without_proof_no_task_and_a_finding_holds_the_finish(db, staff):
    worker = new_person(db, "employee", first_name="Werner", last_name="Bauer")
    worker.competences = ["Bauen"]
    order, (p,) = _order(db, staff)
    proofs.set_rules(db, staff, order.company_object_id, [{"skill": "Bauen", "art": "Schweisszeugnis"}])
    assert worker.object_id in proofs.unfit(db, order, ("Bauen",), [worker, staff])
    act(db, "person", worker.object_id, "test")
    _done(db, worker, order, p)
    act(db, "person", staff.object_id, "test")
    got = steps.load(db, order)
    found = proofs.findings(db, order, got)
    assert [f.by for f in found] == [worker.id]
    # Die Aufgabe «bestätigen» bekommt nur, wer es auch kann: ein Kollege ohne Nachweis nicht, der Admin immer.
    mate = new_person(db, "employee", first_name="Moritz", last_name="Kollege")
    mate.competences, staff.competences = ["Bauen"], ["Lager"]
    [task] = [t for t in finish._tasks(db, [worker, mate, staff]) if t.key.startswith("proof:")]
    assert [tasks.may(w, task) for w in (worker, mate, staff)] == [False, False, True]
    with pytest.raises(Conflict):
        proofs.confirm(db, mate, order, found[0].fact, "ich auch nicht")
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert e.value.code == "gate_T6" and "Nachweis" in e.value.detail
    with pytest.raises(Conflict):
        proofs.confirm(db, worker, order, found[0].fact, "selbst")
    proofs.confirm(db, staff, order, found[0].fact, "Naht geprüft")
    assert finish.finish(db, staff, order, p.object_id, "customer", scanned=True).outcome == "good"


def test_a_proof_without_a_date_holds_from_the_day_it_is_filed(db, staff):
    """Ohne «gültig bis» gilt ein Nachweis unbefristet – ab der Ablage, nicht rückwirkend. Und wer die Frist des alten
    Ausweises ablöst, macht frühere Arbeit nicht zum Befund."""
    worker = new_person(db, "employee", first_name="Werner", last_name="Bauer")
    worker.competences = ["Bauen"]
    db.flush()
    file = lambda name: documents.file(db, raw=f"%PDF-1.4 {name}".encode(), filename="z.pdf", mime="application/pdf",  # noqa: E731
                                       art="Schweisszeugnis", name=name, source="file", actor=staff,
                                       refs=[documents.RefIn(object_id=worker.object_id)])[0]
    old, new = file("alt"), file("neu")
    old.created_at, old.valid_until = clock.utcnow() - timedelta(days=100), DAY + timedelta(days=1)
    db.flush()
    filed = clock.local_day(new.created_at)
    rules = {"Bauen": "Schweisszeugnis"}
    valid = lambda day: proofs.valid_skills(worker, rules, proofs.proofs_of(db, [worker.object_id], rules.values())[worker.object_id], day)  # noqa: E731
    assert valid(filed) == {"Bauen"} and valid(date(2090, 1, 1)) == {"Bauen"}
    assert valid(filed - timedelta(days=101)) == set()
    deadlines.drop(db, staff, worker.object_id, old.object_id, by=new.object_id)
    assert deadlines.view(db, staff, worker.object_id) == [] and valid(filed - timedelta(days=60)) == {"Bauen"}


# ── T10 «fassung_scan» ──────────────────────────────────────────────────────────────────────────────

def test_t10_a_piece_of_a_blocked_version_is_not_gripped_and_names_a_free_one(db, staff):
    console = _article(db, staff)
    old = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Bestand"))[0]
    articles.release(db, staff, console, {**PART, "spec": ["Konsole", "Bohrung 12"]}, "Neue Bohrung", None, art.Change("yes", "blocked"))
    new = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Bestand"))[0]
    order = make_order(db, staff, content=_flow())
    with pytest.raises(Conflict) as e:
        pieces.grip(db, staff, order, old)
    assert e.value.code == "gate_T10"
    assert objects.obj_nr(new.object_id) in e.value.detail
    with gates.off("T10"):
        pieces.grip(db, staff, order, old)


# ── Abteilen ────────────────────────────────────────────────────────────────────────────────────────

def test_split_makes_a_free_piece_and_leaves_the_rest(db, staff):
    bar = _article(db, staff, BAR, "Rohr 40x40")
    whole = pieces.receive(db, staff, bar, pieces.Incoming(origin="found", content="6", lot="L-1",
                                                           reason="Anfangsbestand"))[0]
    part = pieces.split(db, staff, whole, "2.5")
    assert part.parent_id == whole.id and part.lot == "L-1" and part.content == Decimal("2.5")
    assert pieces.seen(db, whole).rest == Decimal("3.5")
    assert pieces.seen(db, part).free and pieces.seen(db, part).holder == pieces.seen(db, whole).holder
    for bad in ("3.5", "0", "x"):
        with pytest.raises(Invalid) as e:
            pieces.split(db, staff, whole, bad)
        assert e.value.field == "quantity"


# ── Papiere am Schluss (R48, S6) ────────────────────────────────────────────────────────────────────

def test_r48_protocol_and_signed_conformity_before_the_piece_goes_to_the_customer(db, staff):
    console = _article(db, staff, {**PART, "conformity": ["EN ISO 12100:2010"]})
    who = party(db, "Kunde")
    (p,) = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    order = make_order(db, staff, content=_flow(papers=("protocol", "conformity")), customer=who)
    finish_papers.set_signer(db, staff, order.company_object_id, staff.object_id, "Geschäftsführung")
    pieces.grip(db, staff, order, p)
    _done(db, staff, order, p)
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert "Prüfprotokoll" in e.value.detail
    finish_papers.make_protocol(db, staff, order, [{"piece": p.object_id}])
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert "Zuerst einordnen" in e.value.detail
    fill_conformity(db, staff, p)
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert "Konformitätserklärung" in e.value.detail and "fehlt" in e.value.detail
    doc = finish_papers.make_conformity(db, staff, order, p.object_id)
    with pytest.raises(Invalid):
        finish_papers.make_conformity(db, staff, order, p.object_id)
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert "wartet auf die Unterschrift" in e.value.detail
    signing.sign_here(db, doc, staff, PNG)
    assert finish.finish(db, staff, order, p.object_id, "customer", scanned=True).outcome == "good"


def test_the_conformity_waits_as_a_task_for_the_one_who_signs(db, staff):
    """N5: genau die Person des Blocks bekommt die Aufgabe, am Dokument – mit der Unterschrift ist sie weg. Arbeitet
    sie nicht mehr hier, wird das Papier neu erstellt – nichts bleibt liegen."""
    signer = new_person(db, "employee", first_name="Urs", last_name="Prüfer")
    console = _article(db, staff, {**PART, "conformity": ["EN 1090-2"]})
    (p,) = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    order = make_order(db, staff, content=_flow(papers=("conformity",)), customer=party(db, "Kunde"))
    finish_papers.set_signer(db, staff, order.company_object_id, signer.object_id, "Produktion")
    pieces.grip(db, staff, order, p)
    _done(db, staff, order, p)

    def mine():
        return [t for t in tasks.collect(db) if t.key.startswith("conformity:")]

    fill_conformity(db, staff, p)
    assert mine() == []                                                    # noch kein Papier: nichts zu unterschreiben
    doc = finish_papers.make_conformity(db, staff, order, p.object_id)
    [task] = mine()
    assert (task.key, task.object_id, task.part) == (f"conformity:{doc.object_id}", doc.object_id, "unterschriften")
    assert tasks.may(signer, task) and not tasks.may(staff, task)
    signer.role = "user"
    db.flush()
    assert mine() == [] and finish_papers.conformity_of(db, p).state == "none"
    assert finish_papers.conformity_problem(db, order, steps.load(db, order), p) is None
    signer.role = "employee"
    db.flush()
    signing.sign_here(db, doc, signer, PNG)
    assert mine() == []


def test_a_sample_never_gets_a_conformity(db, staff):
    console = _article(db, staff, {**PART, "maturity": "sample", "conformity": ["EN 1090-2"]})
    (p,) = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    order = make_order(db, staff, content=_flow())
    pieces.grip(db, staff, order, p)
    _done(db, staff, order, p)
    assert "Muster" in finish_papers.conformity_problem(db, order, steps.load(db, order), p)


# ── Garantie am Stück ───────────────────────────────────────────────────────────────────────────────

def test_the_cover_starts_with_the_delivery(db, staff):
    order, (p,) = _order(db, staff)
    assert finish.cover(db, p).delivered is None
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    got = finish.cover(db, p)
    assert got.delivered == DAY and got.legal_until is not None and got.until > DAY


def _repair(db, staff, p, who, monkeypatch, day):
    """Das Gerät kommt zurück, wird repariert und geht wieder zum Kunden."""
    monkeypatch.setattr(clock, "today", lambda: day)
    order = make_order(db, staff, content=_flow(), customer=who)
    pieces.grip(db, staff, order, p, reason="Reparatur")
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    return order


def test_a_repaired_device_costs_the_order_that_sold_it(db, staff, monkeypatch):
    """Das Inventar rechnet das Gerät beim Verkauf, die Reparatur gab es nur zurück. Bug-Form: der jüngste Auftrag trug den Einstand."""
    from app.services import sites
    from app.services.inventory import Inventory
    from app.services.ledger import Book
    from tests.test_e9_stueck import _bill_line
    supplier, row = _bill_line(db, staff)
    who = party(db, "Kunde")
    p, = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="supplier", party=supplier.object_id, count=1, line=row.id))
    order = make_order(db, staff, content=_flow("customer", "at_end"), customer=who)
    pieces.grip(db, staff, order, p)
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    repair = _repair(db, staff, p, who, monkeypatch, date(2027, 9, 1))
    seen = Inventory(Book(db, sites.find_operator(db)), 2027)
    assert seen.cost(order.id)[0] == Decimal("6.00") and seen.cost(repair.id)[0] == 0


def test_a_repair_does_not_restart_the_cover_of_the_device(db, staff, monkeypatch):
    """Gerät ab der Übergabe, die Reparatur nur für ihre Arbeit. Bug-Form: der jüngste Schluss «zum Kunden» zählte, und
    jede Reparatur gab dem ganzen Gerät neue Fristen."""
    order, (p,) = _order(db, staff)
    db.query(Article).filter(Article.object_id == p.article_object_id).one().warranty_months = 36
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    first = finish.cover(db, p)
    assert first.work_from is None and first.warranty_until == date(2030, 3, 10)
    who = people.by_object_id(db, order.party_object_id)
    for day in (date(2028, 6, 1), date(2030, 6, 1)):
        _repair(db, staff, p, who, monkeypatch, day)
        got = finish.cover(db, p)
        assert (got.delivered, got.legal_until, got.warranty_until) == (first.delivered, first.legal_until, first.warranty_until)
        assert got.work_from == day and got.work_until == clock.add_months(day, 24)
    # Das Gerät ist abgelaufen, die Arbeit der Reparatur nicht: ein Garantiefall geht noch, eine Verlängerung nicht.
    assert got.device_until == date(2030, 3, 10) < date(2030, 6, 1) < got.until


def test_taken_back_after_a_repair_ends_the_sale(db, staff, monkeypatch):
    """Verkauft, repariert, wieder hinaus, dann zurückgenommen: der Verkauf ist zu Ende. Bug-Form: die Rücknahme stand am
    Reparaturauftrag, und das Stück galt weiter als verkauft, obwohl es bei uns liegt."""
    from app.schemas.money import CreditIn
    from app.services import costing, credits
    order, (p,) = _order(db, staff, billing="at_end")
    beleg.set_ownership(db, order.object_id, "party")
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00"))
    finish.assign(db, staff, order, ware.id, p.object_id)
    bill = invoices.release(db, staff, order.object_id, ServiceIn())[1]
    who = people.by_object_id(db, order.party_object_id)
    repair = _repair(db, staff, p, who, monkeypatch, date(2027, 9, 1))
    assert finish.sold_order(db, p) == order.object_id and not pieces.ours(db, [p], sale=True)[p.id]
    # Sein Einstand zählt im Verkauf, nicht noch einmal in der Reparatur.
    assert [costing._delivered(db, o) for o in (order, repair)] == [[p], []]

    row = finish.take_back(db, staff, p, reason="Passt nicht", blocked=False, scanned=True)
    assert row.order_id == order.id and finish.sold_order(db, p) == order.object_id
    assert pieces.ours(db, [p], sale=True)[p.id] and not finish.on_line(db, [p.id]) and pieces.seen(db, p).free
    assert finish.cover(db, p).delivered is None
    assert [costing._delivered(db, o) for o in (order, repair)] == [[], []]
    credits.release(db, staff, order.object_id, CreditIn(invoice=str(bill.object_id), reason="Zurückgenommen"))


def test_the_cover_starts_with_the_sale_not_with_a_loan(db, staff, monkeypatch):
    """Zuerst zur Ansicht beim Kunden, später verkauft: es zählt der Auftrag mit der Position."""
    order, (p,) = _order(db, staff)
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    who, day = people.by_object_id(db, order.party_object_id), date(2027, 9, 1)
    sale = _repair(db, staff, p, who, monkeypatch, day)
    ware = beleg.add_line(db, sale.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00"))
    finish.assign(db, staff, sale, ware.id, p.object_id)
    got = finish.cover(db, p)
    assert got.delivered == day and got.work_from is None


def test_a_foreign_device_is_covered_for_the_work_only(db, staff, monkeypatch):
    order, (p,) = _order(db, staff, origin="customer")
    db.query(Article).filter(Article.object_id == p.article_object_id).one().warranty_months = 36
    _done(db, staff, order, p)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    got = finish.cover(db, p)
    assert got.warranty_until is None and got.legal_until == clock.add_months(DAY, 24) == got.until


def test_the_delivery_note_lists_the_delivered_pieces_once(db, staff):
    order, (p, q) = _order(db, staff, count=2)
    assert finish_papers.delivery_due(db, order) == []
    pieces.describe(db, staff, p, "<b>Halle 2</b>")
    for x in (p, q):
        _done(db, staff, order, x)
        finish.finish(db, staff, order, x.object_id, "customer", scanned=True)
    assert {x.id for x in finish_papers.delivery_due(db, order)} == {p.id, q.id}
    assert [u.label.split(" | ")[0] for u in finish.view(db, staff, order).units][0] == "<b>Halle 2</b>"
    doc = finish_papers.make_delivery(db, staff, order)
    assert doc.art == finish_papers.DELIVERY_ART
    assert finish_papers.delivery_due(db, order) == []
    assert finish_papers.on_delivery(db, order) == {p.id, q.id}
    # Bug-Form (Klickprüfung 22.12.2026): der Lieferschein nannte nur «An <Name>.» – der Fahrer sah keine Anschrift.
    paper = db.get(Attachment, doc.file_id)
    html = attachments.bytes_of(paper).decode()
    for part in beleg.billing(db, order)["delivery_address"]:
        assert escape(part) in html or part in beleg.HOME_LINES, "im Inland steht das Land nicht auf dem Papier"
    # Punkt 6: die Bezeichnung steht drauf, entschärft; später umbenannt, bleibt das Papier, wie es ging
    assert escape("<b>Halle 2</b>") in html and "<b>Halle 2</b>" not in html
    pieces.describe(db, staff, p, "Halle 9")
    assert attachments.bytes_of(paper).decode() == html


@pytest.mark.parametrize("lang, note, report, piece", [
    ("de", "Lieferschein", "Prüfprotokoll", "Stück"), ("fr", "Bulletin de livraison", "Procès-verbal de contrôle", "Pièce"),
    ("en", "Delivery note", "Test report", "Item"), ("it", "Bollettino di consegna", "Verbale di controllo", "Pezzo")])
def test_the_papers_of_an_order_speak_its_language(db, staff, monkeypatch, lang, note, report, piece):
    """Bug-Formen: (a) das Papier bleibt deutsch; (b) die Art im ERP wechselt mit der Sprache – der Lieferschein gälte als fehlend;
    (c) das Dokument kennt seine Sprache nicht; (d) ohne Beleg oder Angabe bricht es statt deutsch zu sein."""
    order, (p,) = _order(db, staff)
    assert finish_papers.language_for(db, order) == "de", "(d)"
    monkeypatch.setattr(finish_papers, "language_for", lambda _db, _order: lang)
    _done(db, staff, order, p)
    (protocol,) = finish_papers.make_protocol(db, staff, order, [{"piece": p.object_id}])
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    delivery = finish_papers.make_delivery(db, staff, order)
    for doc, word, german in ((delivery, note, finish_papers.DELIVERY_ART), (protocol, report, finish_papers.PROTOCOL_ART)):
        html = attachments.bytes_of(db.get(Attachment, doc.file_id)).decode()
        assert f'<html lang="{lang}"' in html and escape(word) in html and f"{piece} {objects.obj_nr(p.object_id)}" in html, "(a)"
        assert doc.art == german and doc.name.startswith("Auftrag "), "(b)"
        assert doc.language == lang, "(c)"
    assert finish_papers.delivery_due(db, order) == [], "(b)"


def test_an_invoice_line_names_its_pieces():
    """R62: die Rechnung sagt je Position, welche Stücke sie verrechnet – höchstens fünf, der Rest steht auf dem
    Lieferschein. Bug-Form: nur Text und Menge."""
    ln = SimpleNamespace(zero_reason=None, tax_code="normal", hs_code=None, origin=None, warranty_months=None,
                         piece_object_id=None, kind="goods")
    held = [SimpleNamespace(object_id=100000001 + i) for i in range(7)]
    assert invoices.customs_sub(ln, held[:2]) == "Stück 100000001, 100000002"
    assert invoices.customs_sub(ln, held).endswith("100000005 und 2 weitere (Lieferschein)")
    assert invoices.customs_sub(ln) == ""
