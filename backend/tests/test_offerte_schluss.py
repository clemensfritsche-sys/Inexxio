"""►►► **Offerte, Zusage, Anzahlung, Schlussrechnung (E4)** – R15 (Wahl), R45, R61, Tor T2, I22 (Soll
``docs/konzept/neubau/e4-offerte-schluss.md``). ◄◄◄

Je Regel ein Test und eine Gegenprobe: ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden. Die Zahlen der Schlussrechnung (1000.00 zu 8.1 % und 512.35 zu 2.6 %, Anzahlung 33 %)
sind so gewählt, dass ein Abzug nur netto (Steuer neu gerechnet) um einen Rappen abweicht."""

from __future__ import annotations

import random
import threading
from datetime import date, timedelta
from html import escape
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core import clock, locks
from app.core.actor import act
from app.core.auth import get_current_user, maybe_user
from app.core.database import get_db
from app.domain import competences as comp
from app.domain import currency as cur
from app.domain import gates, money
from app.domain import template as tpl
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import (Acceptance, Document, MailLink, Message, MessageParty, MoneyEvent, MoneyLine, Offer,
                        UserProfile)
from app.schemas.communication import MessageIn
from app.schemas.money import AcceptIn, CancelIn, LinePatch, PartIn, RejectIn, ServiceIn
from app.services import (address, communication, credits, invoices, mail_link, offers, order_next, payments, people, reminders, tasks,
                          visitor)
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import _channel, line, make_order

D = Decimal


def content(before: str = "nothing", percent: int | None = None) -> dict:
    """Der Inhalt einer Fassung – ``before`` nach der früheren Wahl «Geld vorher»: ``nothing`` heisst
    heute «Rechnung am Schluss»."""
    out = {"start": {"pieces": "none"}, "billing": "at_end" if before == "nothing" else before,
           "steps": []}
    if percent is not None:
        out["deposit_percent"] = percent
    return out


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
def as_who(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    who = {}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: who["p"]

    def client(person):
        who["p"] = person
        act(db, "person", person.object_id, "test")
        return TestClient(app)
    yield client
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def http(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    visitor.reset()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[maybe_user] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(maybe_user, None)
    visitor.reset()


def _two_rates():
    return (line(quantity="1", price="1000.00"),
            line(text="Buch", quantity="1", price="512.35", tax_code="reduced"))


def _order(db, staff, *lines, before="nothing", percent=None):
    order = make_order(db, staff, content=content(before, percent))
    for ln in lines or (line(quantity="3", price="320.00"),):
        beleg.add_line(db, order.object_id, ln)
    return order


def _voucher(db, order):
    return beleg.voucher_of(db, order)


def _accept(db, staff, order, name="Hans Muster", via="phone"):
    return offers.accept_by_hand(db, staff, order.object_id, AcceptIn(name=name, via=via))


def _pay(db, staff, voucher, amount):
    return payments.record(db, staff, voucher, day=clock.today(), amount=D(amount), method="bank")


def _rows(db, event) -> dict[str, tuple[Decimal, Decimal]]:
    return {ln.tax_code: (ln.net, ln.tax) for ln in
            db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)}


# ---------------------------------------------------------------------------
# Die Vorlage: «Geld vorher» (R45)
# ---------------------------------------------------------------------------

def test_money_before_is_one_form_and_deposit_without_percent_is_a_gap():
    """``deposit`` ohne Anteil ist eine Lücke (T1); ein Anteil bei einer anderen Wahl wird abgewiesen;
    «Geld vorher» ist nur eine Lesart der Verrechnung (D1). Gegenprobe: mit Anteil frei."""
    assert tpl.release_problem(content("deposit"), "Grund") \
        and "Anteil der Anzahlung" in tpl.release_problem(content("deposit"), "Grund")
    assert tpl.release_problem(content("deposit", 30), "Grund") is None
    assert tpl.clean(content("deposit", 30))["deposit_percent"] == 30
    with pytest.raises(Invalid) as e:
        tpl.clean(content("offer", 30))
    assert e.value.field == "content.deposit_percent"
    for bad in (0, 101, 33.5, True, "30"):
        with pytest.raises(Invalid):
            tpl.clean(content("deposit", bad))
    assert tpl.money_before({"billing": "at_end"}) == "nothing"
    assert set(tpl.WORDS["billing"]) == set(tpl.BILLING) == set(tpl.MONEY_BEFORE)


# ---------------------------------------------------------------------------
# Eigentum (R15)
# ---------------------------------------------------------------------------

def test_goods_need_the_ownership_choice_before_offer_and_invoice(db, staff):
    """Mit Ware: ohne Wahl keine Offerte und keine Rechnung (Satz am Feld ``ownership``); mit Wahl
    geht beides. Gegenprobe: ohne Ware braucht es keine Wahl."""
    order = _order(db, staff, line(kind="goods", text="Seilwinde", quantity="1", price="900.00"))
    for call in (lambda: offers.preview(db, order.object_id, None),
                 lambda: invoices.preview(db, order.object_id, ServiceIn())):
        with pytest.raises(Invalid) as e:
            call()
        assert e.value.field == "ownership" and "Eigentum" in e.value.detail
    view = beleg.view(db, order.object_id, staff)
    assert view["needs_ownership"] and not view["may_offer"] and view["ownership"] is None
    beleg.set_ownership(db, order.object_id, "party")
    assert offers.preview(db, order.object_id, None)["html"]
    paper = offers.preview(db, order.object_id, None)["html"]
    assert not any(w in paper for w in money.OWNERSHIP.values())            # nicht auf dem Papier
    plain = _order(db, staff)
    assert not beleg.view(db, plain.object_id, staff)["needs_ownership"]
    assert offers.preview(db, plain.object_id, None)["html"]


def test_ownership_freezes_with_the_acceptance(db, staff):
    """Bis zur Zusage änderbar, danach eingefroren (409 ``issued``)."""
    order = _order(db, staff, line(kind="goods", text="Seilwinde", quantity="1", price="900.00"),
                   before="offer")
    beleg.set_ownership(db, order.object_id, "party")
    beleg.set_ownership(db, order.object_id, "us")
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    with pytest.raises(Conflict) as e:
        beleg.set_ownership(db, order.object_id, "party")
    assert e.value.code == "issued"
    assert _voucher(db, order).ownership == "us"


# ---------------------------------------------------------------------------
# Offerte
# ---------------------------------------------------------------------------

def test_an_offer_is_a_paper_without_booking(db, staff):
    """Vorschau ohne Nummer; Freigeben legt das Papier «Offerte» im Feld ``money.offer`` am Auftrag
    an (Objektnummer = Offertnummer), gültig bis heute + 30, ohne Geldereignis und Journalnummer."""
    order = _order(db, staff, before="deposit", percent=30)
    seq = db.execute(text("SELECT last_value FROM object_id_seq")).scalar()
    pre = offers.preview(db, order.object_id, None)
    assert pre["number"] is None and "Offerte" in pre["html"] and "Anzahlung 30 %" in pre["html"]
    assert db.execute(text("SELECT last_value FROM object_id_seq")).scalar() == seq
    offer, doc = offers.release(db, staff, order.object_id, None)
    assert doc.art == "Offerte" and offer.valid_until == clock.today() + timedelta(days=30)
    assert db.query(MoneyEvent).filter(MoneyEvent.voucher_id == offer.voucher_id).count() == 0
    ref = db.execute(text("SELECT 1 FROM document_refs WHERE document_id = :d AND object_id = :o "
                          "AND field = 'money.offer'"), {"d": doc.id, "o": order.object_id}).scalar()
    assert ref == 1
    view = beleg.view(db, order.object_id, staff)
    assert view["stage"] == "offered" and view["offers"][0]["state"] == "open"
    # Ihr Tag in der Zeitlinie «Papiere und Zahlungen» (E5 Runde 2, C3): der Schweizer Tag der Freigabe.
    assert view["offers"][0]["doc_date"] == clock.today()
    assert view["next"] == "accept"
    with pytest.raises(Invalid) as e:
        offers.release(db, staff, order.object_id, clock.today() - timedelta(days=1))
    assert e.value.field == "valid_until"


def test_a_changed_offer_can_not_be_accepted(db, staff, monkeypatch):
    """Fingerabdruck: nach einer Änderung an den Positionen gilt die Offerte nicht mehr («changed»),
    die Zusage wird abgewiesen. Gegenprobe: ohne die Prüfung (gleicher Abdruck) ginge sie durch."""
    order = _order(db, staff, before="offer")
    offer, _doc = offers.release(db, staff, order.object_id, None)
    [ln] = beleg.lines_of(db, _voucher(db, order))
    beleg.change_line(db, order.object_id, ln.id, LinePatch(price="330.00"))
    assert offers.state_of(db, offer) == "changed"
    with pytest.raises(Conflict) as e:
        _accept(db, staff, order)
    assert "gilt nicht mehr" in e.value.detail or "geändert" in e.value.detail
    assert beleg.view(db, order.object_id, staff)["stage"] == "draft"
    monkeypatch.setattr(offers, "fingerprint_of", lambda db, v, deposit=None: offer.fingerprint)   # Bug-Form
    assert _accept(db, staff, order).offer_id == offer.id


def test_a_new_offer_replaces_the_old_one(db, staff, http):
    """Eine neue Offerte löst die alte ab (``documents.replace``): die alte hängt an der neuen, ist
    «superseded» und nennt die neue; nur die neue lässt sich annehmen."""
    order = _order(db, staff, before="offer")
    old, old_doc = offers.release(db, staff, order.object_id, None)
    new, new_doc = offers.release(db, staff, order.object_id, None)
    assert offers.state_of(db, old) == "superseded" and offers.state_of(db, new) == "open"
    seen = offers.public(db, old_doc)
    assert seen["state"] == "superseded" and seen["replaced_by"] == f"{new_doc.object_id:09d}"
    assert seen["why"]
    with pytest.raises(Conflict):
        offers.accept_by_link(db, old_doc, name="Hans", person=None)
    assert offers.accept_by_link(db, new_doc, name="Hans", person=None).offer_id == new.id


def test_an_expired_offer_is_a_task_and_can_not_be_accepted(db, staff, monkeypatch):
    """Nach «gültig bis» ohne Zusage: Aufgabe «Offerte nachfassen» am Auftrag (Büro, Datum = gültig bis),
    annehmen geht nicht mehr. Gegenproben: am letzten Tag keine Aufgabe; mit Zusage keine."""
    order = _order(db, staff, before="offer")
    offer, doc = offers.release(db, staff, order.object_id, clock.today() + timedelta(days=3))
    key = f"money-next:{order.object_id}:offer"
    monkeypatch.setattr(clock, "today", lambda: offer.valid_until)
    assert key not in {t.key for t in order_next._tasks(db)}
    assert offers.state_of(db, offer) == "open"
    monkeypatch.setattr(clock, "today", lambda: offer.valid_until + timedelta(days=1))
    [task] = [t for t in tasks.collect(db) if t.key == key]
    assert task.object_id == order.object_id and task.part == "geld"
    assert task.competence == comp.BUERO and task.since == tasks.start_of(offer.valid_until)
    assert offers.public(db, doc)["state"] == "expired"
    with pytest.raises(Conflict):
        offers.accept_by_link(db, doc, name="Hans", person=None)
    monkeypatch.setattr(clock, "today", lambda: offer.valid_until)
    _accept(db, staff, order)
    monkeypatch.setattr(clock, "today", lambda: offer.valid_until + timedelta(days=1))
    assert key not in {t.key for t in order_next._tasks(db)}


# ---------------------------------------------------------------------------
# Zusage
# ---------------------------------------------------------------------------

def test_one_acceptance_per_voucher_by_service_and_by_index(db, staff):
    """Genau eine Zusage je Beleg: der Dienst weist die zweite ab, und der eindeutige Index hält sie
    auch ohne ihn. Gegenprobe: ohne den Index ginge eine zweite Zeile durch."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    first = _accept(db, staff, order)
    with pytest.raises(Conflict):
        _accept(db, staff, order, name="Zweite")
    second = dict(voucher_id=first.voucher_id, offer_id=first.offer_id, name="Doppelt", via="mail",
                  at=clock.utcnow())
    with db.begin_nested():
        with pytest.raises(IntegrityError):
            db.add(Acceptance(**second))
            db.flush()
    with db.begin_nested() as sp:
        db.execute(text("ALTER TABLE acceptances DROP CONSTRAINT acceptances_voucher_id_key"))
        db.execute(text("ALTER TABLE acceptances DROP CONSTRAINT acceptances_offer_id_key"))
        db.add(Acceptance(**second))
        db.flush()                                                        # Bug-Form: geht durch
        assert db.query(Acceptance).filter(Acceptance.voucher_id == first.voucher_id).count() == 2
        sp.rollback()


def test_the_acceptance_freezes_the_lines_and_leaves_a_note(db, staff):
    """Nach der Zusage: Positionen nicht mehr änderbar (409 ``issued``), Ereignis ``money.accepted``,
    eine Notiz «Offerte … angenommen von …» an der Partei; Stufe «zugesagt»."""
    order = _order(db, staff, before="offer")
    _o, doc = offers.release(db, staff, order.object_id, None)
    [ln] = beleg.lines_of(db, _voucher(db, order))
    beleg.change_line(db, order.object_id, ln.id, LinePatch(price="330.00"))     # vorher geht es
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order, name="Hans Muster", via="phone")
    for call in (lambda: beleg.add_line(db, order.object_id, line()),
                 lambda: beleg.change_line(db, order.object_id, ln.id, LinePatch(price="1.00")),
                 lambda: beleg.drop_line(db, order.object_id, ln.id)):
        with pytest.raises(Conflict) as e:
            call()
        assert e.value.code == "issued" and "zugesagt" in e.value.detail
    event = db.execute(text("SELECT payload FROM log WHERE event = 'money.accepted' AND object_id = :o"),
                       {"o": order.object_id}).scalar()
    assert event["via"] == "phone" and event["name"] == "Hans Muster"
    note = (db.query(Message).filter(Message.subject.like("Offerte %"))
            .order_by(Message.id.desc()).first())
    assert note is not None and "angenommen von Hans Muster" in (note.body or "")
    view = beleg.view(db, order.object_id, staff)
    assert view["stage"] == "accepted" and view["acceptance"]["via_word"] == "am Telefon"
    assert not view["may_edit"] and not view["may_offer"]


def test_who_hears_the_yes_records_it(db, staff, make_person):
    """Ein mündliches Ja oder Nein erfasst jedes Personal (Entscheid 4, 31.12.2026); wer es erfasste und über welchen
    Betrag, bleibt sichtbar. Gegenprobe: eine Kundin → 403; stellen darf die Halle weiterhin nicht."""
    hall, order = make_person("employee"), _order(db, staff, before="offer")
    with pytest.raises(Forbidden):
        offers.release(db, hall, order.object_id, None)
    offers.release(db, staff, order.object_id, None)
    seen = beleg.view(db, order.object_id, hall)
    assert seen["may_accept"] and seen["may_reject"] and not seen["may_offer"]
    with pytest.raises(Forbidden):
        _accept(db, make_person("user"), order)
    assert _accept(db, hall, order).created_by == hall.id
    yes = beleg.view(db, order.object_id, hall)["acceptance"]
    assert yes["recorded_by"] == people.name(hall) and yes["name"] == "Hans Muster" and yes["at"]
    note = db.query(Message).filter(Message.sender_object_id == hall.object_id).one()
    assert "Hans Muster (am Telefon)" in note.body and "CHF" in note.body

    other = _order(db, staff, before="offer")
    offers.release(db, staff, other.object_id, None)
    offers.reject_by_hand(db, hall, other.object_id, RejectIn(name="Hans Muster", via="phone"))
    assert beleg.view(db, other.object_id, hall)["offers"][0]["rejection"]["recorded_by"] == people.name(hall)


# ---------------------------------------------------------------------------
# Tor T2 «Geld vorher» (R45)
# ---------------------------------------------------------------------------

def test_t2_holds_the_final_invoice_until_the_acceptance(db, staff, monkeypatch):
    """Bei «Offerte und Zusage» keine Schlussrechnung ohne Zusage (Code ``gate_T2``); das Schloss am
    Auftrag sagt «Wartet auf die Zusage.». Gegenprobe: Tor aus → sie ginge durch; nach der Zusage geht sie."""
    order = _order(db, staff, before="offer")
    with pytest.raises(Invalid) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert e.value.code == "gate_T2" and e.value.detail == "Wartet auf die Zusage."
    assert offers.order_lock(db, order) == "Wartet auf die Zusage."
    assert beleg.view(db, order.object_id, staff)["work"] == "Wartet auf die Zusage."
    with gates.off("T2"):
        assert invoices.issue_problem(db, order, _voucher(db, order), clock.today()) is None
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    assert offers.order_lock(db, order) is None
    event, _doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert event.kind == "invoice"
    assert beleg.view(db, order.object_id, staff)["stage"] == "invoiced"


def test_t2_with_deposit_waits_for_the_paid_deposit(db, staff):
    """Bei «… und Anzahlung»: nach der Zusage wartet die Arbeit auf die Anzahlungsrechnung, dann auf
    ihre Zahlung (Satz mit Betrag und Nummer); bezahlt → offen. Die Anzahlung kommt erst nach der Zusage."""
    order = _order(db, staff, before="deposit", percent=30)
    v = _voucher(db, order)
    turn = lambda: beleg.view(db, order.object_id, staff)["turn"]              # noqa: E731 – was jetzt dran ist
    assert turn() == "offer"
    with pytest.raises(Invalid) as e:
        invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    assert "nach der Zusage" in e.value.detail
    offers.release(db, staff, order.object_id, None)
    assert turn() == "accept"
    _accept(db, staff, order)
    assert "noch nicht gestellt" in offers.order_lock(db, order)
    assert beleg.view(db, order.object_id, staff)["next"] == "deposit" and turn() == "deposit"
    event, doc = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    gross = sum(n + t for n, t in _rows(db, event).values())
    assert event.kind == "deposit" and gross == D("311.33")               # 30 % von 1037.76
    lock = offers.order_lock(db, order)
    assert lock == f"Wartet auf die Anzahlung von CHF 311.33 (Rechnung {doc.object_id:09d})."
    with pytest.raises(Invalid) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert e.value.code == "gate_T2"
    assert turn() == "pay"                    # die Rechnung wäre die nächste Stufe, dran ist die Zahlung
    _pay(db, staff, v, "300.00")
    assert "11.33" in offers.order_lock(db, order)
    _pay(db, staff, v, "11.33")
    assert offers.order_lock(db, order) is None
    assert beleg.view(db, order.object_id, staff)["next"] == "invoice" and turn() == "invoice"


def test_t2_free_work_never_waits_for_a_deposit(db, staff):
    """►► Ist alles gratis (Garantie), gibt es nichts anzuzahlen: nach der Zusage beginnt die Arbeit. ◄◄ Bug-Form: sie
    wartete auf eine Anzahlungsrechnung über 0, die niemand stellen kann. Gegenproben: ohne Zusage wartet sie weiter;
    kommt eine Position mit Preis dazu, ist die Anzahlung wieder nötig."""
    order = _order(db, staff, line(quantity="1", price="0", zero_reason="garantie"), before="deposit", percent=30)
    assert offers.order_lock(db, order) == "Wartet auf die Zusage."
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    assert offers.order_lock(db, order) is None
    # Nichts zu verrechnen: weder Knopf noch Aufgabe – derselbe Satz wie der Zustand (``money.gratis``).
    assert beleg.view(db, order.object_id, staff)["next"] is None
    paid = _order(db, staff, line(quantity="1", price="0", zero_reason="garantie"), line(price="10.00"),
                  before="deposit", percent=30)
    offers.release(db, staff, paid.object_id, None)
    _accept(db, staff, paid)
    assert "noch nicht gestellt" in offers.order_lock(db, paid)


# ---------------------------------------------------------------------------
# Rechnungsarten (R61) und I22
# ---------------------------------------------------------------------------

def test_deposit_and_partial_together_at_most_the_total(db, staff):
    """Anzahlung + Teilrechnungen ≤ Total: mehr wird abgewiesen, der Satz nennt den Rest. Genau eins
    von Prozent und Betrag."""
    order = _order(db, staff)                                             # 1037.76, nichts vorher
    invoices.part_release(db, staff, order.object_id, "partial",
                          PartIn(amount="600.00", service_from=clock.today()))
    with pytest.raises(Invalid) as e:
        invoices.part_preview(db, order.object_id, "partial", PartIn(amount="437.77"))
    assert e.value.field == "amount" and "437.76" in e.value.detail
    with pytest.raises(Invalid) as e:
        invoices.part_preview(db, order.object_id, "partial", PartIn(amount="10", percent=10))
    assert e.value.field == "amount"
    invoices.part_release(db, staff, order.object_id, "partial", PartIn(amount="437.76"))
    assert invoices.part_problem(db, order, _voucher(db, order), "partial", clock.today())


def _final_case(db, staff):
    order = _order(db, staff, *_two_rates())
    dep, _ = invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=33))
    final, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    return order, dep, final, doc


def test_the_final_invoice_deducts_per_rate_and_the_tax_adds_up(db, staff):
    """Schlussrechnung: Geldzeilen je Satz = ganz − Σ frühere (Netto und Steuer je für sich), Σ Steuer
    aller Rechnungen = Steuer der Gesamtleistung (I22); das Papier heisst «Schlussrechnung» und zeigt
    «Abzüglich» je frühere Rechnung. Gegenprobe: ohne frühere Rechnung heisst es «Rechnung»."""
    order, dep, final, doc = _final_case(db, staff)
    whole = {r["code"]: (D(r["net"]), D(r["tax"])) for r in money.split(
        [("normal", D("1000.00")), ("reduced", D("512.35"))], "CHF", final.tax_point)}
    got_dep, got_fin = _rows(db, dep), _rows(db, final)
    for code, (net, tax) in whole.items():
        assert got_dep[code][0] + got_fin[code][0] == net
        assert got_dep[code][1] + got_fin[code][1] == tax
    assert doc.art == "Schlussrechnung"
    paper = invoices.issued_out(db, final)
    assert paper["kind"] == "invoice" and paper["word"] == "Schlussrechnung"
    [i22] = invariants.run(db, only={"I22"})
    assert i22.ok, i22.violations
    found = {f.check.key: f for f in invariants.run(db, only={"I17", "I18", "I19"})}
    assert all(f.ok for f in found.values()), {k: f.violations for k, f in found.items()}
    single = _order(db, staff)
    _e, plain = invoices.release(db, staff, single.object_id, ServiceIn())
    assert plain.art == "Rechnung"


def test_the_final_paper_shows_the_deduction(db, staff):
    """Das Papier: alle Positionen, «Abzüglich Teilrechnung <Nr> vom <Tag>» mit Netto und MWST je Satz,
    «Noch zu bezahlen» = Rest; QR-Zahlteil über den Rest."""
    order = _order(db, staff, *_two_rates())
    dep, dep_doc = invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=33))
    pre = invoices.preview(db, order.object_id, ServiceIn())
    html = pre["html"]
    assert "Schlussrechnung" in html and f"Abzüglich Teilrechnung {dep_doc.object_id:09d}" in html
    assert "Buch" in html and "Monteur" in html
    rest = D(pre["gross"]) - sum(n + t for n, t in _rows(db, dep).values())
    assert escape(cur.shown(rest, "CHF")) in html and "Noch zu bezahlen" in html


def test_i22_turns_red_when_the_deduction_is_net_only(db, staff, monkeypatch):
    """Gegenprobe zu I22: zieht die Schlussrechnung nur netto ab und rechnet die Steuer neu, fehlt ein
    Rappen – die Invariante wird rot."""
    real = money.final_rows

    def net_only(whole, earlier, currency="CHF"):
        rows = real(whole, earlier, currency)
        return [{**r, "tax": cur.money(money.tax_on(D(r["net"]), D(r["rate"]), currency), currency)}
                for r in rows]
    monkeypatch.setattr(money, "final_rows", net_only)
    _final_case(db, staff)
    [i22] = invariants.run(db, only={"I22"})
    assert not i22.ok and "reduced" in i22.violations[0]


def test_the_new_kinds_count_in_balance_and_a_payment_after_a_deposit_is_ordinary(db, staff):
    """Der Saldo zählt Anzahlungs- und Teilrechnungen; nach einer Anzahlungsrechnung ist eine Zahlung
    eine gewöhnliche Zahlung (keine Quittung). Gegenprobe: vor jeder Rechnung bleibt sie eine Quittung."""
    order = _order(db, staff, before="deposit", percent=30)
    v = _voucher(db, order)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    b = payments.balance_of(db, v)
    assert b.claimed == D("311.33") and b.open == D("311.33")
    pay = _pay(db, staff, v, "100.00")
    assert pay.document_id is None                                         # keine Quittung
    early = _order(db, staff)
    receipt = _pay(db, staff, _voucher(db, early), "100.00")
    assert receipt.document_id is not None


# ---------------------------------------------------------------------------
# Mail, /dokument, Routen
# ---------------------------------------------------------------------------

def _sent_offer(db, staff, order):
    msg = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="Offerte",
        body="Anbei unsere Offerte.", invoice={"order": order.object_id, "paper": "offer"}), staff)
    token = db.query(MailLink).filter(MailLink.message_id == msg.id).one().token
    return offers.current(db, _voucher(db, order)), token


def test_the_offer_goes_by_mail_and_is_accepted_on_its_page(db, staff, http):
    """Die Mail stellt die Offerte und trägt ihr Papier; ``/dokument`` zeigt ``offer.state = open``;
    «Zahlungspflichtig annehmen» mit Name → angenommen (Name, Datum), danach nicht mehr annehmbar. Ohne Name 422."""
    order = _order(db, staff, before="offer")
    offer, token = _sent_offer(db, staff, order)
    nr = db.get(Document, offer.document_id).object_id
    page = http.get(f"/api/v1/public/document/{token}").json()
    [d] = [d for d in page["documents"] if d["object_id"] == nr]
    assert d["offer"]["state"] == "open" and d["offer"]["gross"] == "1037.76" and d["pay"] is None
    r = http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": " "})
    assert r.status_code in (400, 422), r.text
    r = http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": "Hans Muster"})
    assert r.status_code == 200, r.text
    [d] = [d for d in r.json()["documents"] if d["object_id"] == nr]
    assert d["offer"]["state"] == "accepted" and d["offer"]["accepted_by"] == "Hans Muster"
    yes = offers.acceptance_of(db, _voucher(db, order))
    assert yes.via == "link" and yes.person_object_id == order.party_object_id
    r = http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": "Nochmal"})
    assert r.status_code == 409


def test_accepting_by_link_is_limited_per_link(db, staff, http):
    """Höchstens 10 Versuche je Link und Stunde – der elfte ist 429."""
    order = _order(db, staff, before="offer")
    offer, token = _sent_offer(db, staff, order)
    nr = db.get(Document, offer.document_id).object_id
    for _ in range(10):
        assert http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": " "}
                         ).status_code != 429
    r = http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": "Hans"})
    assert r.status_code == 429
    assert db.query(Acceptance).filter(Acceptance.offer_id == offer.id).count() == 0


def test_an_invoice_is_not_an_offer(db, staff, http):
    """An einer Rechnung gibt es kein «Zahlungspflichtig annehmen» (``offer`` leer, 409 ``not_offer``)."""
    from tests.test_karte import _sent_invoice
    paper, _v, token = _sent_invoice(db, staff)
    page = http.get(f"/api/v1/public/document/{token}").json()
    assert all(d["offer"] is None for d in page["documents"])
    r = http.post(f"/api/v1/public/document/{token}/{paper.object_id}/accept", json={"name": "Hans"})
    assert r.status_code == 409 and r.json()["code"] == "not_offer"


def test_the_routes(db, staff, as_who):
    """Eigentum, Offerte (Vorschau, Freigeben), Zusage, Anzahlung (Vorschau, Freigeben) über die Routen;
    der Auftrag trägt das Schloss. Gegenprobe: ``/money/payments`` bleibt erreichbar."""
    order = _order(db, staff, line(kind="goods", text="Seilwinde", quantity="1", price="1000.00"),
                   before="deposit", percent=30)
    base = f"/api/v1/erp/orders/{order.object_id}/money"
    c = as_who(staff)
    r = c.post(base + "/offer/preview", json={})
    assert r.status_code == 400 and r.json()["field"] == "ownership", r.text
    assert c.put(base + "/ownership", json={"ownership": "party"}).json()["ownership"] == "party"
    r = c.post(base + "/offer/preview", json={})
    assert r.status_code == 200 and r.json()["number"] is None
    body = c.post(base + "/offer", json={}).json()
    assert body["stage"] == "offered" and body["next"] == "accept" and body["may_accept"]
    assert c.get(f"/api/v1/erp/orders/{order.object_id}").json()["lock"] == "Wartet auf die Zusage."
    body = c.post(base + "/accept", json={"name": "Hans Muster", "via": "mail"}).json()
    assert body["stage"] == "accepted" and body["acceptance"]["name"] == "Hans Muster"
    assert body["may_deposit"] and body["deposit_percent"] == 30
    assert c.post(base + "/deposit/preview", json={"percent": 30}).json()["word"] == "Anzahlungsrechnung"
    r = c.post(base + "/deposit", json={"percent": 30})
    assert r.status_code == 200 and r.json()["kind"] == "deposit", r.text
    assert c.post(base + "/other", json={}).status_code == 422
    r = c.post(base + "/payments", json={"amount": "10", "method": "bank"})
    assert r.status_code == 200, r.text
    assert "Wartet auf die Anzahlung" in c.get(f"/api/v1/erp/orders/{order.object_id}").json()["lock"]
    assert c.get("/api/v1/erp/orders").json()[0]["lock"] is None          # in der Liste nie


def test_an_accepted_offer_paper_is_frozen(db, staff):
    """Das Papier einer angenommenen Offerte wird nie abgelöst und nie gelöscht."""
    order = _order(db, staff, before="offer")
    offer, doc = offers.release(db, staff, order.object_id, None)
    assert offers._frozen(db, doc) is None
    _accept(db, staff, order)
    assert "angenommen" in offers._frozen(db, doc)
    assert db.query(Offer).count() >= 1


def test_the_mail_preview_of_an_offer_draws_no_number(db, staff):
    """Die Vorschau der Mail mit ``paper`` 'offer' zieht keine Nummer und legt keine Offerte an;
    die Mail selbst stellt sie (Gegenprobe)."""
    order = _order(db, staff, before="offer")
    data = MessageIn(channel=_channel(db, staff), to=[order.party_object_id], subject="Offerte",
                     body="Anbei unsere Offerte.", invoice={"order": order.object_id, "paper": "offer"})
    seq = db.execute(text("SELECT last_value FROM object_id_seq")).scalar()
    communication.preview(db, data, staff)
    assert db.execute(text("SELECT last_value FROM object_id_seq")).scalar() == seq
    assert offers.current(db, _voucher(db, order)) is None
    communication.create(db, data, staff)
    assert offers.current(db, _voucher(db, order)) is not None


# ===========================================================================
# Befunde der Prüfung an E4 (19.12.2026) – je Regel ein Test und eine Gegenprobe:
# Teilrechnung erst nach der Zusage, kein Zustand ohne Weg zur Schlussrechnung, gleichzeitige
# Rechnungen, Quittungen nie doppelt, Satzwechsel, kumulative Verteilung, Fingerabdruck, fällig,
# globale Grenze, Sperre an den Positionen, kein Saldo vor der Rechnung, Sprache im Link.
# ===========================================================================


# ---------------------------------------------------------------------------
# 1 · Teilrechnung erst nach der Zusage; bei «… und Anzahlung» zuerst die Anzahlung
# ---------------------------------------------------------------------------

def test_partial_waits_for_the_acceptance_and_deposit_comes_first(db, staff):
    """Bei «Offerte und Zusage» keine Teilrechnung vor der Zusage (sonst gäbe es keine Offerte mehr und
    T2 hielte die Schlussrechnung für immer); bei «… und Anzahlung» ist die erste Rechnung nach der Zusage
    die Anzahlung. Gegenprobe: bei «Nichts vorher» geht die Teilrechnung von Hand wie bisher."""
    order = _order(db, staff, before="offer")
    with pytest.raises(Invalid) as e:
        invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=50))
    assert "nach der Zusage" in e.value.detail
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    assert invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=50))[0]

    dep = _order(db, staff, before="deposit", percent=30)
    offers.release(db, staff, dep.object_id, None)
    _accept(db, staff, dep)
    why = invoices.part_problem(db, dep, _voucher(db, dep), "partial", clock.today())
    assert why and "zuerst die Anzahlungsrechnung" in why
    assert beleg.view(db, dep.object_id, staff)["next"] == "deposit"
    invoices.part_release(db, staff, dep.object_id, "deposit", PartIn(percent=30))
    assert invoices.part_problem(db, dep, _voucher(db, dep), "partial", clock.today()) is None

    free = _order(db, staff)
    assert invoices.part_release(db, staff, free.object_id, "partial", PartIn(percent=50))[0]


def _do(db, staff, order, step: str) -> bool:
    """Eine Handlung am Auftrag – ``True``, wenn sie ging."""
    v = _voucher(db, order)
    calls = {
        "offer": lambda: offers.release(db, staff, order.object_id, None),
        "accept": lambda: _accept(db, staff, order),
        "deposit": lambda: invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30)),
        "partial": lambda: invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=50)),
        "all": lambda: invoices.part_release(db, staff, order.object_id, "partial", PartIn(
            amount=str(invoices.billable(db, v)))),
        "pay": lambda: _pay(db, staff, v, str(max(payments.balance_of(db, v).open, D("0.01")))),
    }
    try:
        with db.begin_nested():
            calls[step]()
        return True
    except (Invalid, Conflict):
        return False


def _finishes(db, staff, order) -> bool:
    """Dem Hauptknopf (``next``) folgen, wo nötig zahlen – kommt man zur Schlussrechnung?"""
    for _ in range(8):
        view = beleg.view(db, order.object_id, staff)
        if view["stage"] == "invoiced":
            return True
        step = view["next"]
        if step == "invoice":
            if view["may_issue"]:
                invoices.release(db, staff, order.object_id, ServiceIn())
                continue
            step = "pay" if view["may_pay"] else None
        if step is None or not _do(db, staff, order, step):
            return False
    return False


def _explore(db, staff, order, depth: int, seen: list[str], path: tuple[str, ...] = ()) -> None:
    sp = db.begin_nested()
    try:
        if not _finishes(db, staff, order):
            seen.append(" → ".join(path) or "(Anfang)")
    finally:
        sp.rollback()
    if depth == 0:
        return
    for step in ("offer", "accept", "deposit", "partial", "all", "pay"):
        outer = db.begin_nested()
        try:
            if _do(db, staff, order, step):
                _explore(db, staff, order, depth - 1, seen, (*path, step))
        finally:
            outer.rollback()


@pytest.mark.parametrize("before", ["nothing", "offer", "deposit"])
def test_no_state_ends_without_a_way_to_the_final_invoice(db, staff, before):
    """Von jedem Zustand, der über die Handlungen erreichbar ist (bis drei Schritte), führt der
    Hauptknopf – mit «Zahlung erfassen», wo die Anzahlung wartet – zur Schlussrechnung. Gegenprobe: mit
    der alten Regel (Teilrechnung vor der Zusage) bleibt «Teilrechnung» ohne Weg stehen."""
    order = _order(db, staff, before=before, percent=30 if before == "deposit" else None)
    stuck: list[str] = []
    _explore(db, staff, order, 3, stuck)
    assert not stuck, stuck


def test_the_old_rule_had_a_dead_end(db, staff, monkeypatch):
    """Gegenprobe: mit der alten Regel (die Teilrechnung fragt nicht nach «Geld vorher») endet
    «Teilrechnung» vor der Zusage ohne Weg – keine Offerte mehr, T2 hält die Schlussrechnung."""
    from app.domain import template
    order = _order(db, staff, before="offer")
    with monkeypatch.context() as m:
        m.setattr(template, "money_before", lambda content: "nothing")          # Bug-Form
        assert _do(db, staff, order, "partial")
    assert not _finishes(db, staff, order)


# ---------------------------------------------------------------------------
# 2 · Gleichzeitige Rechnungen sehen einander (dieselbe Sperre wie das Journal)
# ---------------------------------------------------------------------------

def _race(order_nr: int, staff_id: int, monkeypatch, wait: float = 2) -> list[str]:
    """Zwei Sitzungen stellen gleichzeitig je 100 % als Teilrechnung; die erste wartet nach ihrer Prüfung
    (höchstens ``wait`` s) auf die zweite – ohne Sperre prüfen beide, bevor eine schreibt. Mit Sperre kommt
    die zweite nie an die Schranke (sie wartet auf die Sperre); ohne Sperre braucht die Gegenprobe mehr
    Zeit, damit sie auch unter Last beide zusammenbringt."""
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
            invoices.part_release(s, who, order_nr, "partial", PartIn(percent=100))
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


def _committed_order():
    s = session()
    house(s)
    who = new_person(s, "admin", first_name="Rita", last_name="Rennen")
    act(s, "person", who.object_id, "test")
    order = _order(s, who)
    s.commit()
    out = order.object_id, who.id
    s.close()
    return out


def _purge(order_nr: int, staff_id: int) -> None:
    """Was ein Test mit echtem Commit angelegt hat, wieder weg (Auftrag, Beleg, Rechnungen, Papiere, die
    Person des Personals) – sonst zählten andere Tests es mit (Aufgaben, Journal des Hauses)."""
    s = session()
    s.execute(text("SET LOCAL session_replication_role = replica"))
    p = {"o": order_nr, "s": staff_id}
    s.execute(text("""CREATE TEMP TABLE purge_docs ON COMMIT DROP AS
        SELECT e.document_id AS id FROM money_events e JOIN vouchers v ON v.id = e.voucher_id
          JOIN orders o ON o.id = v.order_id WHERE o.object_id = :o AND e.document_id IS NOT NULL
        UNION SELECT document_id FROM document_refs WHERE object_id = :o"""), p)
    for sql in (
        "DELETE FROM credit_lines WHERE money_event_id IN (SELECT e.id FROM money_events e JOIN vouchers v "
        "ON v.id = e.voucher_id JOIN orders o ON o.id = v.order_id WHERE o.object_id = :o)",
        "DELETE FROM reminders WHERE money_event_id IN (SELECT e.id FROM money_events e JOIN vouchers v "
        "ON v.id = e.voucher_id JOIN orders o ON o.id = v.order_id WHERE o.object_id = :o)",
        "DELETE FROM cancellations WHERE voucher_id IN (SELECT v.id FROM vouchers v JOIN orders o "
        "ON o.id = v.order_id WHERE o.object_id = :o)",
        "DELETE FROM money_lines WHERE money_event_id IN (SELECT e.id FROM money_events e JOIN vouchers v "
        "ON v.id = e.voucher_id JOIN orders o ON o.id = v.order_id WHERE o.object_id = :o)",
        "DELETE FROM money_events WHERE voucher_id IN (SELECT v.id FROM vouchers v JOIN orders o "
        "ON o.id = v.order_id WHERE o.object_id = :o)",
        "DELETE FROM voucher_lines WHERE voucher_id IN (SELECT v.id FROM vouchers v JOIN orders o "
        "ON o.id = v.order_id WHERE o.object_id = :o)",
        "DELETE FROM vouchers WHERE order_id IN (SELECT id FROM orders WHERE object_id = :o)",
        "DELETE FROM document_refs WHERE document_id IN (SELECT id FROM purge_docs)",
        "DELETE FROM documents WHERE id IN (SELECT id FROM purge_docs)",
        "DELETE FROM orders WHERE object_id = :o",
        "DELETE FROM user_profiles WHERE id = :s",
    ):
        s.execute(text(sql), p)
    s.commit()
    s.close()


def _billed_total(order_nr: int) -> Decimal:
    s = session()
    v = beleg.voucher_of(s, beleg.order_of(s, order_nr))
    total = sum((Decimal(invoices.issued_out(s, e)["gross"]) for e in beleg.billed(s, v)), D(0))
    s.close()
    return total


def test_two_partials_at_once_never_exceed_the_total(monkeypatch):
    """Zwei gleichzeitige Teilrechnungen über je 100 %: eine geht durch, die andere wird abgewiesen
    («ganze Total schon gestellt»). Gegenprobe ohne die Sperre vor dem Prüfen: beide gehen durch –
    zusammen das doppelte Total."""
    order_nr, staff_id = _committed_order()
    try:
        assert sorted(_race(order_nr, staff_id, monkeypatch)) == ["Invalid", "ok"]
        assert _billed_total(order_nr) == D("1037.76")
    finally:
        _purge(order_nr, staff_id)
    monkeypatch.undo()
    order_nr, staff_id = _committed_order()
    try:
        monkeypatch.setattr(beleg, "lock", lambda db, order: None)               # Bug-Form
        assert _race(order_nr, staff_id, monkeypatch, wait=20) == ["ok", "ok"]
        assert _billed_total(order_nr) == D("2075.52")
    finally:
        _purge(order_nr, staff_id)


# ---------------------------------------------------------------------------
# 3 · Quittungen der Reihe nach angerechnet – nie doppelt
# ---------------------------------------------------------------------------

def _receipt_case(db, staff):
    order = _order(db, staff, line(quantity="1", price="10000.00"), before="deposit", percent=30)
    v = _voucher(db, order)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    receipt = _pay(db, staff, v, "1000.00")
    return order, v, receipt


def test_a_receipt_is_credited_once(db, staff):
    """Total 10'810, Quittung 1'000, Anzahlung 30 % (3'243): die Anzahlung rechnet die Quittung an
    (Zahlteil 2'243); bezahlt; die Schlussrechnung rechnet sie nicht noch einmal an – ihr Zahlteil ist der
    Saldo nach ihr (7'567). Gegenprobe: jede Rechnung mit allen Quittungen → Zahlteil 6'567 ≠ Saldo."""
    order, v, receipt = _receipt_case(db, staff)
    assert receipt.document_id is not None
    part = invoices._part_draft(db, order.object_id, "deposit", PartIn(percent=30))
    assert part.gross == D("3243.00") and part.rest == D("2243.00")
    assert "Bereits erhalten" in invoices.part_paper(db, part, None)
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    _pay(db, staff, v, "2243.00")
    assert offers.order_lock(db, order) is None
    d = invoices._draft(db, order.object_id, ServiceIn())
    assert d.received == [] and d.rest == D("7567.00")
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert payments.balance_of(db, v).open == d.rest


def test_a_receipt_bigger_than_the_deposit_goes_on_to_the_next(db, staff, monkeypatch):
    """Quittung 5'000 > Anzahlung 3'243: die Anzahlung nimmt 3'243 (Zahlteil 0), die Schlussrechnung
    den Rest 1'757 – zusammen genau die Quittung. Gegenprobe (Bug-Form: jede mit allen) → doppelt."""
    order = _order(db, staff, line(quantity="1", price="10000.00"), before="deposit", percent=30)
    v = _voucher(db, order)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _pay(db, staff, v, "5000.00")
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    d = invoices._draft(db, order.object_id, ServiceIn())
    [r] = d.received
    assert r["gross"] == D("1757.00") and d.rest == D("7567.00") - D("1757.00")
    assert sum((x["tax"] for x in r["rows"]), D(0)) > 0
    monkeypatch.setattr(invoices, "credited", lambda db_, v_, own: payments.receipts(db_, v_))
    assert invoices._draft(db, order.object_id, ServiceIn()).rest == D("2567.00")      # doppelt


# ---------------------------------------------------------------------------
# 4 · Satzwechsel
# ---------------------------------------------------------------------------

def test_a_partial_checks_its_span_and_the_final_refuses_a_rate_switch(db, staff):
    """Eine Teilrechnung über den Satzwechsel 2023/2024 wird abgewiesen (Feld ``service_to``); rechnet eine
    frühere 7.7 %, die Schlussrechnung 8.1 %, wird die Schlussrechnung abgewiesen, und der Satz sagt, was zu tun
    ist. Gegenprobe: mit Leistung im selben Satz geht sie."""
    order = _order(db, staff, line(quantity="1", price="1000.00"))
    with pytest.raises(Invalid) as e:
        invoices.part_release(db, staff, order.object_id, "partial", PartIn(
            percent=50, service_from=date(2023, 12, 1), service_to=date(2024, 1, 31)))
    assert "Wechsel des Satzes" in e.value.detail
    invoices.part_release(db, staff, order.object_id, "partial", PartIn(
        percent=10, service_from=date(2023, 6, 1), service_to=date(2023, 6, 30)))
    with pytest.raises(Invalid) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert "Satz am Tag der Leistung" in e.value.detail and e.value.field == "service_to"
    with pytest.raises(Invalid) as e:
        invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=10))
    assert "stornieren" in e.value.detail
    event, _doc = invoices.release(db, staff, order.object_id, ServiceIn(
        service_from=date(2023, 7, 1), service_to=date(2023, 12, 31)))
    assert {ln.rate for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)} \
        == {D("7.70")}


def test_the_way_out_of_a_rate_switch_works(db, staff):
    """Was der Satz verspricht, geht: der Storno schreibt die frühere Rechnung mit ihrem Satz gut, ein neuer Auftrag
    rechnet mit dem Satz des Leistungstags. Nur gutschreiben genügt nicht – der Auftrag zieht sie weiter ab."""
    order = _order(db, staff, line(quantity="1", price="1000.00"))
    part, _doc = invoices.part_release(db, staff, order.object_id, "partial", PartIn(
        percent=10, service_from=date(2023, 6, 1), service_to=date(2023, 6, 30)))
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Satzwechsel"))
    back = db.query(MoneyEvent).filter(MoneyEvent.credits_id == part.id).one()
    assert {ln.rate for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == back.id)} == {D("7.70")}
    event, _doc = invoices.release(db, staff, _order(db, staff, line(quantity="1", price="1000.00")).object_id,
                                   ServiceIn())
    assert {ln.rate for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)} == {D("8.10")}


# ---------------------------------------------------------------------------
# 5 · Kumulativ verteilt: keine negative Zeile, I22, Schluss über 0 mit Papier
# ---------------------------------------------------------------------------

def _whole(prices: dict[str, str]):
    return money.split([(c, D(p)) for c, p in prices.items()], "CHF", date(2026, 12, 1))


def _check_parts(whole, amounts, allocate) -> list[str]:
    before: dict[str, tuple[Decimal, Decimal]] = {}
    earlier = []
    bad = []
    for amount in amounts:
        rows = allocate(amount, whole, before)
        bad += [f"Teil {r['code']} {r['net']}/{r['tax']}" for r in rows
                if D(r["net"]) < 0 or D(r["tax"]) < 0]
        assert sum((D(r["net"]) + D(r["tax"]) for r in rows), D(0)) == amount
        for r in rows:
            g, t = before.get(r["code"], (D(0), D(0)))
            before[r["code"]] = (g + D(r["net"]) + D(r["tax"]), t + D(r["tax"]))
        earlier.append(rows)
    final = money.final_rows(whole, earlier)
    bad += [f"Schluss {r['code']} {r['net']}/{r['tax']}" for r in final
            if D(r["net"]) < 0 or D(r["tax"]) < 0]
    for w in whole:                                                  # I22 – per Bau
        got = [r for r in final if r["code"] == w["code"]]
        tax = sum((D(r["tax"]) for e in earlier for r in e if r["code"] == w["code"]), D(0)) \
            + (D(got[0]["tax"]) if got else 0)
        assert tax == D(w["tax"])
    return bad


def _old_allocate(amount, whole, before):
    return money.allocate(amount, {r["code"]: D(r["net"]) + D(r["tax"]) for r in whole}, "CHF",
                          date(2026, 12, 1), {r["code"]: D(r["rate"]) for r in whole})


def test_many_parts_never_make_a_negative_row():
    """Eigenschaft über 400 zufällige Fälle (Beträge, Sätze, auch 0 %): jede Teilrechnung und die
    Schlussrechnung je Code ≥ 0, Σ Steuer = Steuer der ganzen Leistung (I22). Gegenprobe: die alte
    Verteilung (jeder Teil für sich) macht eine negative Zeile."""
    rnd = random.Random(4)
    codes = ["normal", "reduced", "lodging", "reverse"]
    for _ in range(400):
        prices = {c: f"{rnd.choice([rnd.randint(1, 30), rnd.randint(1, 200000)]) / 100:.2f}"
                  for c in rnd.sample(codes, rnd.randint(1, 4))}
        whole = _whole(prices)
        total = sum((D(r["net"]) + D(r["tax"]) for r in whole), D(0))
        amounts, left = [], total
        while left > 0 and len(amounts) < 12:
            a = min(left, D(rnd.randint(1, max(1, int(total * 100 // 3)))) / 100)
            amounts.append(a)
            left -= a
        assert not _check_parts(whole, amounts, lambda a, w, b: money.allocate_part(a, w, b)), prices
    whole = _whole({"normal": "0.07", "reduced": "0.07", "lodging": "0.05"})
    assert _check_parts(whole, [D("0.05")] * 4, _old_allocate)                    # Bug-Form


def test_a_final_invoice_over_zero_has_its_paper(db, staff):
    """Alles in Teilen gestellt (0.20 in Rappen-Teilen über drei Sätze): die Schlussrechnung über 0 geht,
    bekommt Papier und Nummer, keine negative Zeile; I22 grün."""
    order = _order(db, staff, line(quantity="1", price="0.07"),
                   line(text="B", quantity="1", price="0.07", tax_code="reduced"),
                   line(text="C", quantity="1", price="0.05", tax_code="lodging"))
    v = _voucher(db, order)
    while invoices.billable(db, v) > 0:
        invoices.part_release(db, staff, order.object_id, "partial",
                              PartIn(amount=str(min(D("0.05"), invoices.billable(db, v))), sure=True))
    for e in beleg.billed(db, v):
        assert all(n >= 0 and t >= 0 for n, t in _rows(db, e).values())
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert doc.art == "Schlussrechnung" and doc.object_id
    assert all(n >= 0 and t >= 0 for n, t in _rows(db, event).values())
    [i22] = invariants.run(db, only={"I22"})
    assert i22.ok, i22.violations


# ---------------------------------------------------------------------------
# 6 · Fingerabdruck: Frist, Anschrift, Steuercodes
# ---------------------------------------------------------------------------

def test_the_fingerprint_covers_terms_address_and_codes(db, staff, monkeypatch):
    """Nach der Offerte: eine andere Zahlungsfrist oder eine andere Anschrift auf dem Papier → «changed».
    Gegenprobe: ohne Änderung bleibt sie «open»."""
    order = _order(db, staff, before="offer")
    offer, _doc = offers.release(db, staff, order.object_id, None)
    assert offers.state_of(db, offer) == "open"
    beleg.set_terms(db, order.object_id, 10)
    assert offers.state_of(db, offer) == "changed"
    beleg.set_terms(db, order.object_id, beleg.DUE_DAYS)
    assert offers.state_of(db, offer) == "open"
    real = beleg.billing
    monkeypatch.setattr(beleg, "billing", lambda db_, p: {**real(db_, p), "address": ["Neue Gasse 1"]})
    assert offers.state_of(db, offer) == "changed"
    monkeypatch.setattr(money, "RATES", {**money.RATES, clock.today(): {
        **money.RATES[max(money.RATES)], "normal": D("9.00")}})
    monkeypatch.setattr(beleg, "billing", real)
    assert offers.state_of(db, offer) == "changed"


def test_the_street_is_on_the_paper_and_an_offer_sent_before_stays_open(db, staff, monkeypatch):
    """Bug-Form (Klickprüfung 22.12.2026): ``addressee`` liess die erste Zeile der Anschrift weg – die Strasse fehlte
    auf Offerte, Rechnung und Quittung. Eine Offerte aus der Zeit davor (alter Fingerabdruck) gilt weiter, solange
    sich nichts änderte; gegen die alte Form allein hiesse sie «Der Beleg hat sich geändert»."""
    order = _order(db, staff, before="offer")
    voucher = _voucher(db, order)
    bill = beleg.billing_of(db, voucher)
    street, town = bill["address"][0], bill["address"][1]
    assert beleg.addressee(bill)[-2:] == [street, town]
    assert escape(street) in offers.preview(db, order.object_id, None)["html"]
    real = offers.fingerprint_of
    with monkeypatch.context() as m:                    # so hielt sie die Fassung davor fest
        m.setattr(offers, "fingerprint_of", lambda d, v, p=None, **_kw: real(d, v, p, before=True))
        offer, _doc = offers.release(db, staff, order.object_id, None)
    assert offer.fingerprint != real(db, voucher, offers.deposit_pair(offer))
    assert offers.state_of(db, offer) == "open"
    beleg.set_terms(db, order.object_id, 10)
    assert offers.state_of(db, offer) == "changed"


def test_the_country_has_its_name_and_an_older_offer_stays_open(db, staff, monkeypatch):
    """Bug-Form (Kundensicht 24.12.2026): auf dem Brief stand «DE» statt «Deutschland». Eine Offerte von davor gilt weiter."""
    order = _order(db, staff, before="offer")
    voucher, real = _voucher(db, order), beleg.billing
    monkeypatch.setattr(beleg, "billing", lambda db_, p: {**real(db_, p), "address": ["Hauptstr. 1", "78224 Singen", "DE"]})
    before = offers.fingerprint_of(db, voucher)
    shown = address.lines(address.make(street1="Hauptstr. 1", street2="", zip="78224", city="Singen", country="DE"))
    assert shown == ["Hauptstr. 1", "78224 Singen", "Deutschland"]
    monkeypatch.setattr(beleg, "billing", lambda db_, p: {**real(db_, p), "address": shown})
    assert offers.fingerprint_of(db, voucher) == before
    assert "Deutschland" in offers.preview(db, order.object_id, None)["html"]


def test_papers_that_ask_for_money_need_the_office(db, staff, make_person):
    """G9 (Inhaber 22.12.2026): Offerte, Rechnung, Anzahlung, Gutschrift, Storno, Mahnung stellt «Büro» oder der
    Admin – auch über die Mail; sehen und Positionen erfassen darf jedes Personal, und «Als Nächstes» nennt, wer
    es tut. Bug-Form: jedes Personal stellte Rechnungen, eine Zahlung erfassen durfte es nicht."""
    from app.services import credits
    hall, office = make_person("employee"), make_person("employee", competences=[comp.BUERO])
    order = _order(db, staff, before="offer")
    nr = order.object_id
    seen = beleg.view(db, nr, hall)
    assert seen["next"] == "offer" and not seen["may_offer"] and "«Büro»" in seen["why_offer"]
    assert seen["may_edit"] and seen["lines"]
    calls = [lambda who: offers.release(db, who, nr, None), lambda who: invoices.release(db, who, nr, ServiceIn()),
             lambda who: invoices.part_release(db, who, nr, "partial", PartIn(percent=10)),
             lambda who: credits.assert_credit(db, who, None, None, "full"), lambda who: credits.assert_cancel(db, who, order, None),
             lambda who: reminders.release(db, who, nr, None),
             lambda who: communication.create(db, MessageIn(
                 channel=_channel(db, staff), to=[order.party_object_id], subject="Offerte", body="x",
                 invoice={"order": nr, "paper": "offer"}), who)]
    for call in calls:
        with pytest.raises(Forbidden):
            call(hall)
    assert beleg.view(db, nr, office)["may_offer"]
    assert offers.release(db, office, nr, None)


# ---------------------------------------------------------------------------
# 7 · Fällig ist die älteste nicht gedeckte Rechnung
# ---------------------------------------------------------------------------

def test_due_is_the_oldest_invoice_not_covered(db, staff, monkeypatch):
    """Anzahlung (heute − 40) und Teilrechnung (heute − 5): offen ist zuerst die Anzahlung – offene
    Posten, Aufgabe und «Zahlbar bis» nennen sie; bezahlt → die Teilrechnung. Gegenprobe: die jüngste
    Rechnung zu nennen (alte Abfrage) hiesse, die fällige Anzahlung nicht zu sehen."""
    order = _order(db, staff, line(quantity="1", price="10000.00"), before="deposit", percent=30)
    v = _voucher(db, order)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    today = clock.today()
    monkeypatch.setattr(clock, "today", lambda: today - timedelta(days=40))
    _dep, dep_doc = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    monkeypatch.setattr(clock, "today", lambda: today - timedelta(days=5))
    _part, part_doc = invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=20))
    monkeypatch.setattr(clock, "today", lambda: today)
    [row] = payments._open_rows(db, voucher=v.id)
    assert row["invoice"] == dep_doc.object_id and row["due"] == today - timedelta(days=10)
    assert payments.due_of(db, v) == row["due"]
    assert f"money-due:{v.id}" in {t.key for t in reminders._tasks(db)}
    items = payments.open_items(db, v.company_object_id)["items"]
    assert any(i["invoice_object_id"] == dep_doc.object_id for i in items)
    _pay(db, staff, v, "3243.00")
    [row] = payments._open_rows(db, voucher=v.id)
    assert row["invoice"] == part_doc.object_id and row["due"] == today + timedelta(days=25)
    assert f"money-due:{v.id}" not in {t.key for t in reminders._tasks(db)}


# ---------------------------------------------------------------------------
# 8 · Öffentliches Annehmen: die globale Grenze zählt nur gültige Links
# ---------------------------------------------------------------------------

def test_made_up_links_do_not_use_up_the_global_limit(db, staff, http, monkeypatch):
    """Mit einer globalen Grenze von 3: zehn erfundene Links (404) zählen nicht – der echte Link nimmt
    danach an. Gegenprobe: echte Versuche zählen sehr wohl (der vierte gültige ist 429)."""
    monkeypatch.setattr(visitor, "GLOBAL_LIMIT", 3)
    order = _order(db, staff, before="offer")
    offer, token = _sent_offer(db, staff, order)
    nr = db.get(Document, offer.document_id).object_id
    for i in range(10):
        r = http.post(f"/api/v1/public/document/erfunden{i}/{nr}/accept", json={"name": "X"})
        assert r.status_code == 404
    for _ in range(3):
        assert http.post(f"/api/v1/public/document/{token}/{nr}/accept",
                         json={"name": " "}).status_code in (400, 422)
    assert http.post(f"/api/v1/public/document/{token}/{nr}/accept",
                     json={"name": "Hans"}).status_code == 429


# ---------------------------------------------------------------------------
# 9 · Positionen und Eigentum unter derselben Sperre wie Zusage und Rechnung
# ---------------------------------------------------------------------------

def test_lines_and_ownership_wait_for_the_lock_of_the_voucher():
    """Hält eine Sitzung die Sperre des Belegs (eine Zusage, eine Rechnung …), wartet Ändern, Anlegen,
    Entfernen und die Eigentumswahl – mit kurzer Wartezeit abgebrochen. Gegenprobe: ohne die Sperre geht
    es sofort."""
    s = session()
    house(s)
    who = new_person(s, "admin", first_name="Sara", last_name="Sperre")
    act(s, "person", who.object_id, "test")
    order = _order(s, who)
    s.commit()
    nr, company = order.object_id, order.company_object_id
    [ln] = beleg.lines_of(s, beleg.voucher_of(s, order))
    calls = [lambda t: beleg.change_line(t, nr, ln.id, LinePatch(price="1.00")),
             lambda t: beleg.add_line(t, nr, line()),
             lambda t: beleg.drop_line(t, nr, ln.id),
             lambda t: beleg.set_ownership(t, nr, "party"),
             lambda t: beleg.set_terms(t, nr, 10)]
    holder = session()
    locks.xact(holder, locks.JOURNAL, company)
    try:
        for call in calls:
            t = session()
            act(t, "person", who.object_id, "test")
            t.execute(text("SET LOCAL lock_timeout = '200ms'"))
            with pytest.raises(OperationalError):
                call(t)
            t.rollback()
            t.close()
    finally:
        holder.rollback()
        holder.close()
    t = session()
    act(t, "person", who.object_id, "test")
    t.execute(text("SET LOCAL lock_timeout = '200ms'"))
    calls[0](t)                                                             # Gegenprobe: frei
    t.rollback()
    t.close()
    s.close()
    _purge(nr, who.id)


# ---------------------------------------------------------------------------
# A · B · C aus dem Bau der Oberfläche
# ---------------------------------------------------------------------------

def test_nothing_is_open_before_the_first_invoice_or_receipt(db, staff):
    """Mit Positionen und Offerte, ohne Rechnung und Quittung: Saldo 0.00, kein Zustand – «Zahlung erfassen»
    (die Quittung) geht. Gegenprobe: nach der Quittung zählt der Saldo (offen = Total − Quittung)."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    view = beleg.view(db, order.object_id, staff)
    assert view["open"] == "0.00" and view["state"] is None and view["may_pay"]
    _pay(db, staff, _voucher(db, order), "100.00")
    view = beleg.view(db, order.object_id, staff)
    assert view["open"] == "937.76" and view["state"] == "partial"


def test_a_settled_deposit_still_takes_a_payment(db, staff):
    """Entscheid B: auch beglichen bleibt «Zahlung erfassen» – Geld, das eingeht (bar, Bank), muss sich
    buchen lassen; es ist dann eine Überzahlung (behalten oder zurück, E5), keine Quittung."""
    order = _order(db, staff, before="deposit", percent=30)
    v = _voucher(db, order)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    _pay(db, staff, v, "311.33")
    view = beleg.view(db, order.object_id, staff)
    assert view["state"] == "settled" and view["may_pay"]
    assert _pay(db, staff, v, "50.00").document_id is None
    assert payments.balance_of(db, v).state == "overpaid"


def test_the_mail_link_speaks_the_language_of_its_paper(db, staff):
    """Der Link der Mail trägt ``&lang=`` des Papiers, das sie stellt, der Knopf ihr Wort – auch wenn die Person selbst
    Deutsch spricht. Gegenprobe: ein deutscher Beleg an eine Person mit Französisch → kein ``lang``."""
    def sent(paper: str, person: str) -> tuple[str, str]:
        order = _order(db, staff, before="offer")
        party = db.query(UserProfile).filter(UserProfile.object_id == order.party_object_id).one()
        beleg.set_language(db, order.object_id, paper)
        party.language = person
        db.flush()
        assert mail_link.language_of(db, [party.object_id]) == person
        _offer, token = _sent_offer(db, staff, order)
        link = db.query(MailLink).filter(MailLink.token == token).one()
        return token, (db.get(Message, link.message_id).html or "").replace("&amp;", "&")

    assert "lang=" not in mail_link.url("abc", None)
    token, html = sent("fr", "de")
    assert f"dokument?t={token}&lang=fr" in html and "Voir l’offre" in html and "ansehen" not in html
    token, html = sent("de", "fr")
    assert f"dokument?t={token}" in html and "&lang=" not in html and "Offerte ansehen" in html


def test_two_receipts_before_the_invoice_each_have_their_paper(db, staff):
    """Zwei Vorauszahlungen vor der Rechnung: zwei Quittungen, je im Feld ``money.receipt`` mit eigenem
    Teil (vorher brach die zweite am eindeutigen Pflichtfeld ab); die Rechnung rechnet beide an."""
    order = _order(db, staff)
    v = _voucher(db, order)
    first, second = _pay(db, staff, v, "100.00"), _pay(db, staff, v, "200.00")
    assert first.document_id and second.document_id and first.document_id != second.document_id
    d = invoices._draft(db, order.object_id, ServiceIn())
    assert [r["gross"] for r in d.received] == [D("100.00"), D("200.00")]
    assert d.rest == D("737.76")


def test_offer_mail_keeps_deposit_amount(db, staff):
    """R1 Punkt 4 (Befund F2): «Freigeben und senden» einer Offerte mit dem Betrag der Anzahlung – die Offerte trägt
    genau diesen Betrag, nicht den Anteil der Fassung. Gegenprobe: ohne Angabe gilt der Anteil der Fassung."""
    order = _order(db, staff, before="deposit", percent=30)
    communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="Offerte", body="Anbei unsere Offerte.",
        invoice={"order": order.object_id, "paper": "offer", "amount": "1000.00"}), staff)
    offer = offers.current(db, _voucher(db, order))
    assert (offer.deposit_percent, offer.deposit_amount) == (None, D("1000.00"))
    other = _order(db, staff, before="deposit", percent=30)
    _sent_offer(db, staff, other)
    assert offers.current(db, _voucher(db, other)).deposit_percent == 30


# ---------------------------------------------------------------------------
# Die Bestätigung an die Partei
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("language, words", [("de", ("Offerte", "angenommen", "melden Sie sich")), ("fr", ("offre", "acceptée", "contactez-nous")),
                                             ("en", ("Quotation", "accepted", "contact us")), ("it", ("offerta", "accettata", "ci contatti"))])
def test_the_party_gets_one_receipt_at_her_known_address(db, staff, http, language, words):
    """Wer auch immer den Link hat und welchen Namen er nennt: die Partei des Auftrags bekommt eine Mail mit Nummer, Name, Tag und
    Uhrzeit, in ihrer Sprache und ohne Link – genau einmal."""
    order = _order(db, staff, before="offer")
    party = db.query(UserProfile).filter(UserProfile.object_id == order.party_object_id).one()
    party.language = language
    offer, token = _sent_offer(db, staff, order)
    nr = db.get(Document, offer.document_id).object_id
    before = {i for (i,) in db.query(Message.id)}
    for _ in range(2):
        http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": "Petra Beispiel"})
    [mail] = db.query(Message).filter(Message.id.notin_(before), Message.outgoing.is_(True)).all()
    to = db.query(MessageParty.object_id).filter(MessageParty.message_id == mail.id, MessageParty.role == "to").all()
    yes = offers.acceptance_of(db, _voucher(db, order))
    assert to == [(party.object_id,)] and str(nr) in mail.subject and "Petra Beispiel" in mail.body
    assert clock.day(yes.at) in mail.body and all(w in mail.body for w in words) and "/dokument" not in mail.html
    assert not db.query(MailLink).filter(MailLink.message_id == mail.id).count()


def test_the_acceptance_holds_without_the_receipt(db, staff, http, monkeypatch):
    """Scheitert die Bestätigung oder fehlt die E-Mail: die Zusage gilt, und das Scheitern ist gemeldet."""
    said = []
    monkeypatch.setattr("app.services.acknowledge.report.error", said.append)

    def broken(db, **_kw):
        db.execute(text("SELECT 1 / 0"))
    for email in ("bleibt", None):
        order = _order(db, staff, before="offer")
        offer, token = _sent_offer(db, staff, order)
        nr = db.get(Document, offer.document_id).object_id
        with monkeypatch.context() as m:
            m.setattr("app.services.outbox.deliver", broken)
            if email is None:
                db.query(UserProfile).filter(UserProfile.object_id == order.party_object_id).one().email = ""
                db.flush()
            r = http.post(f"/api/v1/public/document/{token}/{nr}/accept", json={"name": "Petra Beispiel"})
        assert r.status_code == 200 and offers.acceptance_of(db, _voucher(db, order)) is not None
    assert len(said) == 1 and "nicht gesendet" in said[0]


def test_the_name_of_an_acceptance_is_no_address(db, staff, http):
    """Der Name steht in der Bestätigung: eine Internetadresse ist keiner, am Feld gesagt und nichts angenommen."""
    order = _order(db, staff, before="offer")
    offer, token = _sent_offer(db, staff, order)
    url = f"/api/v1/public/document/{token}/{db.get(Document, offer.document_id).object_id}/accept"
    r = http.post(url, json={"name": "Petra https://example.com"})
    assert (r.status_code, r.json()["field"]) == (400, "name") and offers.acceptance_of(db, _voucher(db, order)) is None
    assert http.post(url, json={"name": "Petra Beispiel, c/o Muster AG"}).status_code == 200
