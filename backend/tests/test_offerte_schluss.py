"""►►► **Offerte, Zusage, Anzahlung, Schlussrechnung (E4)** – R15 (Wahl), R45, R61, Tor T2, I22 (Soll
``docs/konzept/neubau/e4-offerte-schluss.md``). ◄◄◄

Je Regel ein Test und eine Gegenprobe: ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden. Die Zahlen der Schlussrechnung (1000.00 zu 8.1 % und 512.35 zu 2.6 %, Anzahlung 33 %)
sind so gewählt, dass ein Abzug nur netto (Steuer neu gerechnet) um einen Rappen abweicht."""

from __future__ import annotations

from datetime import timedelta
from html import escape
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user, maybe_user
from app.core.database import get_db
from app.domain import competences as comp
from app.domain import currency as cur
from app.domain import gates, money
from app.domain import template as tpl
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import Acceptance, Document, MailLink, Message, MoneyEvent, MoneyLine, Offer
from app.schemas.communication import MessageIn
from app.schemas.money import AcceptIn, LinePatch, PartIn, ServiceIn
from app.services import communication, invoices, offers, payments, tasks, visitor
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import _channel, line, make_order

D = Decimal


def content(before: str = "nothing", percent: int | None = None) -> dict:
    out = {"start": {"pieces": "none"}, "money_before": before, "steps": [],
           "end": {"invoice": "at_end"}}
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
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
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
    ältere Fassungen ohne Angabe gelten als «Nichts vorher». Gegenprobe: mit Anteil frei."""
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
    assert tpl.money_before({"end": {"invoice": "at_end"}}) == "nothing"
    assert set(tpl.WORDS["money_before"]) == set(tpl.MONEY_BEFORE)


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
    monkeypatch.setattr(offers, "fingerprint_of", lambda db, v: offer.fingerprint)   # Bug-Form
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
    key = f"offer-due:{offer.voucher_id}"
    monkeypatch.setattr(clock, "today", lambda: offer.valid_until)
    assert key not in {t.key for t in offers._due_tasks(db)}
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
    assert key not in {t.key for t in offers._due_tasks(db)}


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


def test_only_office_or_admin_records_an_acceptance(db, staff, make_person):
    """Zusage von Hand: Büro oder Admin (wie eine Zahlung). Gegenprobe: Personal ohne Büro → 403."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    with pytest.raises(Forbidden):
        _accept(db, make_person("employee"), order)
    office = make_person("employee", competences=[comp.BUERO])
    assert _accept(db, office, order).created_by == office.id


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
    with pytest.raises(Invalid) as e:
        invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    assert "nach der Zusage" in e.value.detail
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    assert "noch nicht gestellt" in offers.order_lock(db, order)
    assert beleg.view(db, order.object_id, staff)["next"] == "deposit"
    event, doc = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    gross = sum(n + t for n, t in _rows(db, event).values())
    assert event.kind == "deposit" and gross == D("311.33")               # 30 % von 1037.76
    lock = offers.order_lock(db, order)
    assert lock == f"Wartet auf die Anzahlung von CHF 311.33 (Rechnung {doc.object_id:09d})."
    with pytest.raises(Invalid) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert e.value.code == "gate_T2"
    _pay(db, staff, v, "300.00")
    assert "11.33" in offers.order_lock(db, order)
    _pay(db, staff, v, "11.33")
    assert offers.order_lock(db, order) is None
    assert beleg.view(db, order.object_id, staff)["next"] == "invoice"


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
    «Offerte annehmen» mit Name → angenommen (Name, Datum), danach nicht mehr annehmbar. Ohne Name 422."""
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
    """An einer Rechnung gibt es kein «Offerte annehmen» (``offer`` leer, 409 ``not_offer``)."""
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
