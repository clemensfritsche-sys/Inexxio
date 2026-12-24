"""►► **«Vertrag widerrufen»** – Richtlinie 2011/83/EU Art. 9 bis 11a (``domain/withdrawal`` trägt das Soll). ◄◄"""

from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.core import clock
from app.core.auth import maybe_user
from app.domain import withdrawal as dw
from app.main import app
from app.models import Cancellation, Document, Message, MoneyEvent, Withdrawal
from app.schemas.money import CancelIn
from app.services import communication, credits, documents, offers, withdrawal
from tests.test_geld import line, make_order, party
from tests.test_offerte_schluss import _sent_offer, _voucher, beleg, content, db, http, staff  # noqa: F401


# ─── Die Frist ──────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("goods, concluded, sent, informed, until", [
    # Leistung: Mittwoch 6.1. (Tag 0) + 14 = Mittwoch 20.1.2027
    (False, date(2027, 1, 6), None, True, date(2027, 1, 20)),
    # fällt auf Samstag 23.1. → Montag 25.1.
    (False, date(2027, 1, 9), None, True, date(2027, 1, 25)),
    # fällt auf den 25.12.2026 (Freitag) → 26. und 27. frei → Montag 28.12.
    (False, date(2026, 12, 11), None, True, date(2026, 12, 28)),
    # Ostern 28.3.2027: Karfreitag 26.3. → Dienstag 30.3.
    (False, date(2027, 3, 12), None, True, date(2027, 3, 30)),
    # ohne den Knopf in den AGB: 12 Monate länger
    (False, date(2027, 1, 6), None, False, date(2028, 1, 20)),
    # Ware: nicht ausgeliefert → sie läuft; ausgeliefert, Erhalt unbekannt → höchstens 14 Tage + 12 Monate
    (True, date(2027, 1, 6), None, True, None),
    (True, date(2027, 1, 6), date(2027, 3, 1), True, date(2028, 3, 15)),
])
def test_the_period(goods, concluded, sent, informed, until):
    p = dw.period(goods=goods, concluded=concluded, sent=sent, informed=informed)
    assert p.until == until
    assert until is None or (p.open(until) and not p.open(until + timedelta(days=1)))


def test_switzerland_and_britain_are_not_in_the_list_liechtenstein_is():
    assert {"DE", "AT", "FR", "IT", "LI", "NO", "IS"} <= dw.COUNTRIES and not {"CH", "GB", "US"} & dw.COUNTRIES
    assert len(dw.COUNTRIES) == 30


# ─── Die Seite ──────────────────────────────────────────────────────────────────────────────────────

def _deal(db, staff, http, *, country="DE", accept=True, goods=False, firm=False):  # noqa: F811
    zips = {"DE": "80331", "AT": "1010", "CH": "8000"}
    kunde = party(db, "Kunde", country=country, zip_code=zips[country], firm=firm)
    order = make_order(db, staff, content=content("offer"), customer=kunde)
    beleg.add_line(db, order.object_id, line(kind="goods" if goods else "service", quantity="1", price="320.00",
                                             **({"tax_code": "normal"} if country == "CH" else {})))
    if goods:
        db.execute(text("UPDATE voucher_lines SET kind = 'goods' WHERE voucher_id = :v"),
                   {"v": _voucher(db, order).id})
    offer, token = _sent_offer(db, staff, order)
    nr = db.get(Document, offer.document_id).object_id
    base = f"/api/v1/public/document/{token}"
    if accept:
        assert http.post(f"{base}/{nr}/accept", json={"name": "Anna Muster"}).status_code == 200
    return order, offer, base, nr


def _shown(http, base, nr):  # noqa: F811
    return next(d for d in http.get(base).json()["documents"] if d["object_id"] == nr)["offer"]["withdrawal"]


def test_withdraw_on_the_page(db, staff, http):  # noqa: F811
    """Name und Erklärung, «Widerruf bestätigen» → Tatsache, Mail mit Inhalt, Datum und Uhrzeit, offene Nachricht."""
    order, offer, base, nr = _deal(db, staff, http)
    seen = _shown(http, base, nr)
    assert seen["may"] and str(nr) in seen["statement"]["de"] and seen["at"] is None
    assert "…@" in seen["mail_to"] and seen["mail_to"].count("@") == 1
    assert http.post(f"{base}/{nr}/withdraw", json={"name": " "}).status_code == 400
    r = http.post(f"{base}/{nr}/withdraw", json={"name": "Anna Muster", "lang": "en"})
    assert r.status_code == 200, r.text
    row = db.query(Withdrawal).filter(Withdrawal.voucher_id == offer.voucher_id).one()
    assert row.statement == seen["statement"]["en"] and not _shown(http, base, nr)["may"]
    day, _, time = clock.stamp(row.at).partition(" ")
    receipt = db.query(Message).filter(Message.subject == dw.SUBJECT["en"]).order_by(Message.id.desc()).first()
    assert receipt.outgoing and all(x in receipt.html for x in (day, time, str(nr), "Anna Muster"))
    # Beim Büro: offen, mit den Schritten – die Bestätigung beantwortet sie nicht.
    msg = db.query(Message).filter(Message.subject == f"Widerruf Offerte {nr}").one()
    assert order.party_object_id in {m.place for m in communication.open_threads(db) if m.topic == msg.topic}
    refund = clock.day(clock.local_day(row.at) + timedelta(days=14))
    assert "stornieren" in msg.body and refund in msg.body and "·" not in msg.body
    # Das ERP hat nichts selbst getan.
    v = _voucher(db, order).id
    assert not db.query(Cancellation).filter(Cancellation.voucher_id == v).count()
    assert not db.query(MoneyEvent).filter(MoneyEvent.voucher_id == v).count()
    assert offers._acceptance_out(db, _voucher(db, order))["withdrawn_by"] == "Anna Muster"
    # Genau einmal – am Tor und in der Datenbank.
    again = http.post(f"{base}/{nr}/withdraw", json={"name": "Anna Muster"})
    assert again.status_code == 409 and again.json()["code"] == "withdrawn"
    assert db.query(Withdrawal).filter(Withdrawal.voucher_id == v).count() == 1


@pytest.mark.parametrize("case", ["schweiz", "von hand", "nicht angenommen"])
def test_no_button_where_there_is_no_right(db, staff, http, case):  # noqa: F811
    order, offer, base, nr = _deal(db, staff, http, country="CH" if case == "schweiz" else "DE",
                                   accept=case == "schweiz")
    if case == "von hand":
        from app.schemas.money import AcceptIn
        offers.accept_by_hand(db, staff, order.object_id, AcceptIn(name="Anna", via="phone"))
    assert _shown(http, base, nr) is None
    r = http.post(f"{base}/{nr}/withdraw", json={"name": "Anna"})
    assert r.status_code == 409 and r.json()["code"] == "no_right"


def test_a_firm_has_no_right(db, staff, http):  # noqa: F811
    assert _shown(http, *_deal(db, staff, http, firm=True)[2:]) is None


def test_the_whole_period_and_not_longer(db, staff, http, monkeypatch):  # noqa: F811
    """Der letzte Tag gilt noch, der nächste nicht; storniert ändert nichts. Bei Ware ohne Versand läuft sie weiter."""
    order, offer, base, nr = _deal(db, staff, http)
    yes = offers.acceptance_of(db, _voucher(db, order))
    monkeypatch.setattr(withdrawal, "_informed", lambda *_: True)
    until = withdrawal.period_of(db, offer, yes).until
    assert until <= clock.local_day(yes.at) + timedelta(days=dw.DAYS + 5)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    monkeypatch.setattr(clock, "today", lambda: until)
    assert _shown(http, base, nr)["may"]
    monkeypatch.setattr(clock, "today", lambda: until + timedelta(days=1))
    assert _shown(http, base, nr) is None
    late = http.post(f"{base}/{nr}/withdraw", json={"name": "Anna"})
    assert late.status_code == 409 and late.json()["code"] == "too_late"
    db.execute(text("UPDATE voucher_lines SET kind = 'goods' WHERE voucher_id = :v"), {"v": offer.voucher_id})
    db.expire_all()
    monkeypatch.setattr(clock, "today", lambda: until + timedelta(days=900))
    assert _shown(http, base, nr)["may"]


def test_staff_never_withdraws_for_the_customer(db, staff, http):  # noqa: F811
    order, offer, base, nr = _deal(db, staff, http)
    app.dependency_overrides[maybe_user] = lambda: staff
    assert _shown(http, base, nr) is None
    r = http.post(f"{base}/{nr}/withdraw", json={"name": "Anna"})
    assert r.status_code == 403 and r.json()["code"] == "staff"
    app.dependency_overrides[maybe_user] = lambda: None
    assert _shown(http, base, nr)["may"]


def test_without_an_address_nobody_is_turned_away(db, staff, http):  # noqa: F811
    """Ohne E-Mail an der Person zählt der Widerruf trotzdem – das Büro bestätigt den Eingang selbst."""
    order, offer, base, nr = _deal(db, staff, http)
    who = offers.people.by_object_id(db, order.party_object_id)
    before = db.query(Message).filter(Message.subject == dw.SUBJECT["de"]).count()
    real = offers.people.by_object_id

    def bare(db_, n):
        from types import SimpleNamespace
        return SimpleNamespace(email=None, object_id=n) if n == who.object_id else real(db_, n)
    withdrawal_people, withdrawal.people = withdrawal.people, type("P", (), {"by_object_id": staticmethod(bare)})
    try:
        doc = db.get(Document, offer.document_id)
        withdrawal.withdraw(db, doc, name="Anna", lang=None)
    finally:
        withdrawal.people = withdrawal_people
    assert db.query(Message).filter(Message.subject == dw.SUBJECT["de"]).count() == before
    assert "Den Eingang sofort bestätigen" in db.query(Message).filter(Message.subject == f"Widerruf Offerte {nr}").one().body


def test_the_agb_must_name_the_button(db, staff, http):  # noqa: F811
    """Art. 6 Abs. 1 Bst. h: nennt die AGB «Vertrag widerrufen» nicht, läuft die Frist 12 Monate länger.
    Es zählen die AGB der Offerte: mit der Vorlage vom 28.11.2026 lang, mit der vom 24.12.2026 vierzehn Tage – auch
    nachdem die Gesellschaft die neue übernommen hat."""
    from tests.test_e5_runde2 import _agb
    _agb(db, date(2026, 11, 28))
    order, before, *_ = _deal(db, staff, http)
    _agb(db, date(2026, 12, 24))
    fresh, offer, *_ = _deal(db, staff, http)
    for o, given, longer in ((order, before, True), (fresh, offer, False)):
        yes = offers.acceptance_of(db, _voucher(db, o))
        days = (withdrawal.period_of(db, given, yes).until - clock.local_day(yes.at)).days
        assert days > 360 if longer else 14 <= days <= 21
    from types import SimpleNamespace
    doc = db.query(Document).order_by(Document.id.desc()).first()
    fake = SimpleNamespace(terms_document_id=doc.id)
    assert not withdrawal._informed(db, fake) and not withdrawal._informed(db, SimpleNamespace(terms_document_id=None))
    doc.text = "Online finden Sie dafür den Knopf «Vertrag widerrufen»."
    db.flush()
    assert withdrawal._informed(db, fake)
    # Aus der Vorlage übernommen ist die AGB Markdown und trägt keinen ``text`` – gelesen wird die Datei.
    md, _ = documents.file(db, raw="Knopf «Vertrag widerrufen»".encode(), filename="AGB.md", mime="text/markdown", art="AGB", name="Probe",
                           source="compose", refs=[], actor=staff)
    assert not md.text and withdrawal._informed(db, SimpleNamespace(terms_document_id=md.id))


def test_every_language_has_its_words():
    for words in (dw.STATEMENT, dw.SUBJECT, dw.RECEIPT):
        assert set(words) == set(dw.LANGUAGES)
        assert not any("·" in w or "ß" in w for w in words.values())
    for text_ in dw.RECEIPT.values():
        assert all(f"{{{k}}}" in text_ for k in ("name", "day", "time", "statement"))


def test_after_the_withdrawal_only_the_cancellation_is_next(db, staff, http):  # noqa: F811
    """«Als Nächstes» und die Aufgabe bieten keine Rechnung mehr an, sondern den Storno – auch wenn die Rechnung schon
    gestellt ist. Gegenprobe: vor dem Widerruf ist die Rechnung dran. Nach dem Storno ist nichts mehr zu tun."""
    from app.schemas.money import ServiceIn
    from app.services import fx, invoices, tasks
    fx.enter(db, staff, currency="EUR", month=clock.today().replace(day=1), rate="0.94")

    def said(order):
        keys = [t.key.rsplit(":", 1)[1] for t in tasks.collect(db) if t.key.startswith(f"money-next:{order.object_id}:")]
        return beleg.view(db, order.object_id, staff)["next"], keys

    order, _, base, nr = _deal(db, staff, http)
    billed, _, base2, nr2 = _deal(db, staff, http)
    assert said(order) == ("invoice", ["invoice"])
    invoices.release(db, staff, billed.object_id, ServiceIn())
    assert said(billed) == (None, [])
    for b, n in ((base, nr), (base2, nr2)):
        assert http.post(f"{b}/{n}/withdraw", json={"name": "Anna Muster"}).status_code == 200
    db.expire_all()
    assert said(order) == said(billed) == ("cancel", ["cancel"])
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Widerruf"))
    assert said(order) == (None, [])
