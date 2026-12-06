"""**Material mit Inhalt** (Bauplan 03.12.2026, ``domain/content``): im Lager liegt die Rolle, in
der Stückliste steht eine Menge daraus. Je Regel des Bauplans ein Test, jeder gegen seine
Fehlerform geprüft (Kommentar «Bug-Form»)."""

from decimal import Decimal

import pytest

from app.domain import content
from app.domain.errors import Conflict, Invalid
from tests.runner import session
from tests.scenarios import World


def _rolls(w: World, count: int, inhalt: str = "50000"):
    """Ein Artikel mit Inhalt (Kordel in mm, Rolle à 50 m) und ``count`` freie Rollen."""
    roll = w.article(serialization="unit")
    roll.unit, roll.content = "mm", Decimal(inhalt)
    w.db.flush()
    return roll, w.stock(roll, count)


def _gift(w: World, roll, amount: str):
    """Ein Produkt, das je Stück ``amount`` aus einer Rolle entnimmt."""
    return w.article(serialization="unit", template=[{
        "module_type": "verbrauch",
        "config": {"lines": [{"article": roll.object_id, "amount": amount}]}}])


def _rest(w: World, number: str) -> Decimal:
    from app.services import consumption
    unit = w.unit(number)
    return consumption.rests(w.db, [unit.id])[unit.id]


@pytest.fixture
def w():
    world = World(session())
    try:
        yield world
    finally:
        world.db.rollback()
        world.db.close()


def test_the_roll_stays_and_gets_shorter(w):
    """Regeln 5, 7, 8. Bug-Form: die Rolle wird «Verbaut» (ganze Rolle weg) oder wandert an
    das Produkt; der Rest wird gespeichert statt abgeleitet."""
    from app.services import genealogy
    roll, numbers = _rolls(w, 2)
    order = w.produce(_gift(w, roll, "540"), 3)
    w.run_all(order)
    assert [w.unit_status(n) for n in numbers] == ["freigegeben", "freigegeben"]
    assert _rest(w, numbers[0]) == Decimal(50000 - 3 * 540), "Angebrochen wird zuerst."
    assert _rest(w, numbers[1]) == Decimal(50000)
    first = w.unit(numbers[0])
    assert first.place_object_id is None and first.place_unit_id is None, (
        "Die Rolle hängt am Produkt – sie gehört ins Regal.")
    product = w.unit([n for n in w.numbers(order) if n not in numbers][0])
    parts = genealogy.parts_of(w.db, product)
    assert [(p["number"], p["amount"], p["still_in"]) for p in parts] == [
        (numbers[0], "540 mm", False)]
    hosts = genealogy.built_into(w.db, first)
    assert sum(len(h["products"]) for h in hosts) == 3


def test_one_draw_comes_from_one_roll_and_too_little_is_refused(w):
    """Regeln 5 und 6. Bug-Form: 30 m werden aus zwei Resten zusammengestückelt, oder eine
    Rolle mit zu wenig Rest wird trotzdem genommen."""
    roll, numbers = _rolls(w, 2)
    gift = _gift(w, roll, "30000")
    w.run_all(w.produce(gift, 2))
    assert _rest(w, numbers[0]) == Decimal(20000)
    assert _rest(w, numbers[1]) == Decimal(20000), "Die zweite Entnahme stückelte."
    order = w.produce(gift, 1)
    step = w.steps(order)[0]
    instance = w.work(order, step)[0]["instance_object_id"]
    with pytest.raises(Conflict, match="20 m"):
        w.confirm(order, step, instance=instance)
    assert _rest(w, numbers[0]) == Decimal(20000), "Abgewiesen, aber doch entnommen."


def test_the_need_counts_the_rests(w):
    """Bedarf in der Einheit: gebraucht = Menge × Produkte, verfügbar = Summe der Reste."""
    roll, _ = _rolls(w, 2)
    order = w.produce(_gift(w, roll, "540"), 4)
    need = w.needs(order, w.steps(order)[0])[0]
    assert need["gebraucht"] == Decimal(2160) and need["verfügbar"] == Decimal(100000)


def test_the_parts_list_fits_its_articles(w):
    """Regel 4. Bug-Form: ganze Stück aus einer Rolle, eine Menge aus einem gewöhnlichen Teil
    oder mehr als eine Rolle enthält – je still angenommen."""
    from app.services import consumption
    roll, _ = _rolls(w, 1)
    plain = w.article()

    def steps(line):
        return [{"module_type": "verbrauch", "config": {"lines": [line]}}]

    assert consumption.line_problems(w.db, steps({"article": roll.object_id, "amount": "540"})) == []
    assert consumption.line_problems(w.db, steps({"article": roll.object_id, "quantity": 2}))
    assert consumption.line_problems(w.db, steps({"article": plain.object_id, "amount": "5"}))
    assert consumption.line_problems(w.db, steps({"article": roll.object_id, "amount": "60000"}))
    with pytest.raises(Invalid):
        _gift(w, roll, "60000")


def test_an_article_with_content_follows_the_rules():
    """Regeln 1–3. Bug-Form: ein Stück «mm» ohne Inhalt, eine Rolle in einer Charge."""
    assert content.article_problem("Stk", None, "unit") is None
    assert content.article_problem("Stk", "1000", "unit") is None
    assert content.article_problem("mm", None, "unit")
    assert content.article_problem("mm", "50000", "batch")
    assert content.article_problem("mm", "0", "unit")
    assert content.amount_problem("0.3755")
    assert content.show(Decimal("23000"), "mm") == "23 m"


def test_more_than_a_thousand_new_pieces_in_one_line_are_refused():
    """Schutz. Bug-Form: 50'000 Stück einer Charge – 114 s, dann der Abbruch durch das Hosting."""
    from app.services import materialize
    assert materialize.plan("batch", content.MAX_NEW) == (1, content.MAX_NEW)
    with pytest.raises(Invalid, match="Inhalt je Stück"):
        materialize.plan("batch", content.MAX_NEW + 1)


def test_the_bom_gives_the_weight_with_the_share_of_a_roll(db):
    """B22: das Gewicht einer Baugruppe ist die Summe ihrer Stückliste – eine Rolle zählt mit
    dem Anteil, der verbaut wird, eine Dienstleistung wiegt nichts; fehlt einem Teil das
    Gewicht, gibt es keine Summe (eine halbe wäre falsch).

    Bug-Form: die Rolle zählt ganz (0.5 kg statt 5.4 g)."""
    from app.models import Article
    from app.services import articles, objects
    def art(name, weight, content=None, service=False):
        a = Article(object_id=objects.next_object_id(db, "article"), name=name,
                    unit="mm" if content else "stk", serialization="unit",
                    weight_kg=Decimal(weight) if weight is not None else None,
                    content=Decimal(content) if content else None, is_service=service)
        db.add(a)
        db.flush()
        return a.object_id
    cord, card = art("Kordel", "0.5", "50000"), art("Karte", "0.02")
    tax, bare = art("Paketsteuer", None, service=True), art("Ohne Gewicht", None)
    step = lambda *lines: [{"module_type": "verbrauch", "config": {"lines": list(lines)}}]  # noqa: E731
    got = articles.bom_weight(db, step({"article": cord, "amount": "540"},
                                       {"article": card, "quantity": 2}, {"article": tax, "quantity": 1}))
    assert got == Decimal("0.045")       # 0.0054 + 2 × 0.02, gerundet auf Gramm
    assert articles.bom_weight(db, step({"article": card, "quantity": 1},
                                        {"article": bare, "quantity": 1})) is None
    assert articles.bom_weight(db, []) is None


def test_the_record_says_how_much_came_out_of_the_roll(w):
    """T3 Nr. 28: das Protokoll am Verbrauch nennt, was aus der Rolle ging – umgerechnet. Bug-Form:
    nur «Freigegeben» an der Rolle, die Menge fehlt."""
    from app.services import record
    roll, _ = _rolls(w, 1)
    order = w.produce(_gift(w, roll, "540"), 2)
    w.run_all(order)
    step = w.steps(order)[0]
    entries, _ = record.step_record(w.db, order, step)
    drawn = [e for e in entries if e.amount]
    assert [e.amount for e in drawn] == ["540 mm", "540 mm"]
    assert {e.name for e in drawn} == {roll.name}
