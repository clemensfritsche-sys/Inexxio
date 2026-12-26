"""►►► **«Gehört» am Stichtag** (U114, Soll ``docs/history/2026-12-26-gehoert-am-stichtag.md``). ◄◄◄ Das Inventar per 31.12. nennt, wem ein
Stück an jenem Tag gehörte. Fehlerform überall: es nimmt den Besitzer von heute."""

# ruff: noqa: F811
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.domain import year as dy
from app.domain.errors import Conflict, Invalid
from app.models import DocumentRef, PieceOwner
from app.services import assets, documents, piece_owner, pieces, year_close
from app.services.inventory import Inventory
from tests.factories import new_firm
from tests.test_e12_womit import PART, _article
from tests.test_jahresabschluss import ANSWERS, NOTES, book, decide, signed, view, written, year  # noqa: F401
from tests.test_buchhaltung_befunde import firm, on, rate  # noqa: F401
from tests.test_lohn_d2a import clock, office  # noqa: F401
from tests.test_zahlungen import db, staff  # noqa: F401

DEC, NYE, JAN = date(2027, 12, 15), date(2027, 12, 31), date(2028, 1, 10)


@pytest.fixture
def w(db, staff, firm, on):
    """Ein Stück seit dem 1. Dezember 2027 im Regal; die Uhr steht am 20. Januar 2028."""
    on(date(2027, 12, 1))
    p, = pieces.receive(db, staff, _article(db, staff, PART, "Pumpe"), pieces.Incoming(origin="found", count=1, reason="Regal", company=firm.object_id))
    on(date(2028, 1, 20))
    return SimpleNamespace(p=p, firm=firm, heiri=new_firm(db, "Heiri AG").object_id, peter=new_firm(db, "Peter AG").object_id,
                           set=lambda who, since=None, **k: piece_owner.change(db, staff, p, who, since, **k),
                           on_nye=lambda: _who(db, firm, p))


def _who(db, firm, p, y=2027):
    """Im Inventar: «uns», der Besitzer, oder gar nicht."""
    inv = Inventory(book(db, firm), y)
    ours, theirs = {i.object_id for i in inv.stock}, {i.object_id: i.owner_nr for i in inv.foreign}
    assert not ours & set(theirs)
    return "uns" if p.object_id in ours else theirs.get(p.object_id)


def test_a_change_after_new_year_leaves_the_day_alone(w):
    w.set(w.heiri, JAN)
    assert w.on_nye() == "uns"
    w.set(None, date(2028, 1, 15))
    assert w.on_nye() == "uns"


def test_from_another_to_us_and_from_one_to_the_next(w):
    w.set(w.heiri, DEC)
    w.set(None, JAN)
    assert w.on_nye() == w.heiri
    w.set(w.peter, date(2028, 1, 12))
    assert w.on_nye() == w.heiri


def test_noticed_in_january_dated_in_december(w):
    w.set(w.heiri, DEC)
    assert w.on_nye() == w.heiri


def test_the_last_day_counts_with_the_new_owner(w):
    w.set(w.heiri, NYE)
    assert w.on_nye() == w.heiri


def test_since_moves_back_and_forth(db, w):
    w.set(w.heiri, DEC)
    w.set(w.heiri, JAN)                                                    # davor wieder wir
    assert w.on_nye() == "uns" and piece_owner.now(db, w.p) == (w.heiri, JAN)
    w.set(w.heiri, DEC)
    assert w.on_nye() == w.heiri and piece_owner.now(db, w.p) == (w.heiri, DEC)
    w.set(w.peter, JAN)
    w.set(w.peter, date(2028, 1, 15))                                      # davor wieder Heiri
    assert piece_owner.at(db, [w.p.id], date(2028, 1, 14)) == {w.p.id: w.heiri} and w.on_nye() == w.heiri


def test_it_never_belonged_to_another(db, w):
    w.set(w.heiri, DEC)
    w.set(None)                                                            # wie am Bildschirm: zuerst «Uns», dann der Tag
    w.set(None, DEC)
    assert w.on_nye() == "uns" and piece_owner.now(db, w.p) == (None, None)


def test_the_last_word_of_a_day_counts_and_the_same_writes_nothing(db, w):
    w.set(w.heiri, JAN)
    w.set(w.peter, JAN)
    assert piece_owner.now(db, w.p) == (w.peter, JAN)
    n = db.query(PieceOwner).filter(PieceOwner.piece_id == w.p.id).count()
    w.set(w.peter)
    assert db.query(PieceOwner).filter(PieceOwner.piece_id == w.p.id).count() == n
    with pytest.raises(Invalid) as e:
        w.set(w.peter, date(2028, 1, 21))
    assert e.value.field == "since"


def test_a_part_has_its_own_story_from_the_split_on(db, staff, w):
    from tests.test_e12_womit import BAR
    rod, = pieces.receive(db, staff, _article(db, staff, BAR, "Stange"), pieces.Incoming(origin="found", count=1, content="6", reason="Regal"))
    before = pieces.split(db, staff, rod, "1")
    piece_owner.change(db, staff, rod, w.heiri)
    after = pieces.split(db, staff, rod, "1")
    assert piece_owner.at(db, [before.id, rod.id, after.id]) == {rod.id: w.heiri, after.id: w.heiri}


def test_a_scrapped_piece_only_takes_an_earlier_day(db, staff, w):
    pieces.scrap(db, staff, w.p, "Defekt")
    with pytest.raises(Conflict) as e:
        w.set(w.heiri)
    assert e.value.field == "since"
    w.set(w.heiri, DEC)
    assert piece_owner.at(db, [w.p.id], NYE) == {w.p.id: w.heiri}


def test_a_machine_is_theirs_or_our_asset_never_both(db, staff, firm, on, w):
    on(date(2027, 12, 1))
    press, = pieces.receive(db, staff, _article(db, staff, {**PART, "asset": True}, "Presse"),
                            pieces.Incoming(origin="found", count=1, reason="Bestand", company=firm.object_id))
    on(date(2028, 1, 20))
    own = {"asset_class": next(iter(assets.da.CLASSES)), "value": "1000", "reason": "Kauf"}
    piece_owner.change(db, staff, press, w.heiri, DEC)
    piece_owner.change(db, staff, press, None, JAN)
    with pytest.raises(Conflict):
        assets.enter(db, staff, press, {**own, "day": NYE})
    assets.enter(db, staff, press, {**own, "day": JAN})
    assert _who(db, firm, press) == w.heiri
    with pytest.raises(Conflict) as e:
        piece_owner.change(db, staff, press, w.peter)
    assert "Abgang" in e.value.detail
    assets.retire(db, staff, press, date(2028, 1, 18), "900")               # Fehlerform: auch danach gesperrt
    piece_owner.change(db, staff, press, w.peter)
    assert piece_owner.now(db, press)[0] == w.peter


def test_a_row_is_never_changed(db, w):
    w.set(w.heiri, DEC)
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text("UPDATE piece_owners SET day = day"))


def _in_year(db, staff, year, on):
    """Ein Stück im Jahr 2027, das Heiri gehört."""
    on(date(2027, 12, 1))
    p, = pieces.receive(db, staff, _article(db, staff, PART, "Pumpe"), pieces.Incoming(origin="found", count=1, reason="Regal", company=year.object_id))
    on(date(2028, 1, 10))
    heiri, peter = new_firm(db, "Heiri AG"), new_firm(db, "Peter AG")
    piece_owner.change(db, staff, p, heiri.object_id, DEC)
    return p, heiri, peter


def test_another_owner_makes_the_waiting_paper_invalid(db, staff, year, on):
    """Fehlerform: der Betrag bleibt, also gilt das Papier mit dem falschen Namen weiter."""
    p, heiri, peter = _in_year(db, staff, year, on)
    decide(db, staff, year)
    year_close.make_paper(db, staff, year.object_id, 2027)
    assert view(db, staff, year).paper.state == "waiting"
    piece_owner.change(db, staff, p, peter.object_id, DEC)
    y = year_close.Year(db, year, 2027)
    assert y.state_of(dy.STOCK) == "again"
    year_close.decide(db, staff, year.object_id, 2027, dy.STOCK)
    decide(db, staff, year)
    assert view(db, staff, year).paper.state == "changed"
    year_close.make_paper(db, staff, year.object_id, 2027)


def test_a_signed_inventory_asks_and_stays(db, staff, year, on):
    p, heiri, peter = _in_year(db, staff, year, on)
    decide(db, staff, year)
    signed(db, staff, year)
    piece_owner.change(db, staff, p, peter.object_id, date(2028, 1, 5))     # nach dem Stichtag: keine Frage
    with pytest.raises(Conflict) as e:
        piece_owner.change(db, staff, p, peter.object_id, DEC)
    assert (e.value.code, e.value.field) == ("ask", "sure") and "2027" in e.value.detail
    piece_owner.change(db, staff, p, peter.object_id, DEC, sure=True)
    assert view(db, staff, year).paper.state == "signed"
    ref = db.query(DocumentRef).filter(DocumentRef.object_id == year.object_id, DocumentRef.field == year_close.STOCK_FIELD).first()
    doc = db.get(documents.Document, ref.document_id)
    assert "Heiri" in written(db, doc) and "unterschrieben" in (year_close._frozen(db, doc) or "")
