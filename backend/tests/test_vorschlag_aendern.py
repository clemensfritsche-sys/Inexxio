"""►►► **Ein Vorschlag, eine Nummer, eine Maske** (U52, zweite Runde, 23.12.2026). ◄◄◄

Ändern statt «neu und den alten weg», keine Ketten mehr: was zusammengehört (Person und Firma, Auftrag und Positionen),
entsteht in einer Maske, in einem Aufruf – ganz oder gar nicht. Jeder Test trägt seine Bug-Form."""

import random
import uuid
from decimal import Decimal

import pytest

from app.core import locks
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound, Unavailable
from app.models import CompanySettings, ObjectRef, Order, UserProfile, Voucher, VoucherLine
from app.services import address_book, ai, ai_tools, handgriff, proposal_view, talk, templates
from tests.factories import new_person
from tests.test_assistant import house  # noqa: F401 – die Fixture

MESSAGES = "/api/v1/erp/messages"
RECORDS = "/api/v1/erp/records"


def _note(about, body="Kran 3 quietscht", subject="Kran 3"):
    return {"channel": "note", "about": [about], "subject": subject, "body": body}


def _prepare(db, person, path, body, **kw):
    kw.setdefault("mcp", 1)
    return handgriff.prepare(db, person, method="POST", path=path, body=body, line="Probe", home=person.object_id, **kw)


def _card(db, hid, person):
    return proposal_view.view(db, handgriff.load(db, [hid]), person)[0]


# ─── Ändern ────────────────────────────────────────────────────────────────────────────

def test_a_change_keeps_the_number_and_the_rest(db, house):  # noqa: F811
    """Bug-Formen: (a) eine Korrektur war ein zweiter Vorschlag neben dem ersten; (b) sie verlor, was nicht genannt war;
    (c) übernommen wurde die erste Fassung; (d) jemand übernahm eine Fassung, die er nicht sah."""
    _boss, staff, firm = house
    hid, out = _prepare(db, staff, MESSAGES, _note(firm.object_id))
    assert hid, out.detail
    _ok, out = handgriff.change(db, staff, hid, values={"body": "Kran 3 ist repariert"}, without=["subject"], line="Neuer Satz")
    assert out.ok, out.detail
    assert [h.id for h in handgriff.open_at(db, firm.object_id, staff)] == [hid], "(a)"
    card = _card(db, hid, staff)
    assert card.line == "Neuer Satz" and card.rev and card.body["about"] == [firm.object_id], "(b)"
    assert "subject" not in card.body and card.body["body"] == "Kran 3 ist repariert"
    with pytest.raises(Conflict) as no:
        handgriff.run(db, staff, hid, 0)
    assert no.value.code == "stale", "(d)"
    _h, out = handgriff.run(db, staff, hid, card.rev)
    assert out.ok and out.data["body"] == "Kran 3 ist repariert", f"(c) {out.detail}"


def test_a_change_that_does_not_work_leaves_it_as_it_was(db, house):  # noqa: F811
    """Bug-Form: ein falsches Feld machte den Vorschlag kaputt. Ein fremder, ein erledigter und ein Feld, das es nicht
    hat, werden abgewiesen."""
    boss, staff, firm = house
    hid, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id))
    wrote, out = handgriff.change(db, staff, hid, values={"betreff": "x"}, without=[])
    assert not wrote and out.code == "unknown_field" and _card(db, hid, staff).rev == 0
    with pytest.raises(Invalid, match="kein Feld «nix»"):
        handgriff.change(db, staff, hid, values={}, without=["nix"])
    with pytest.raises(Exception, match="gibt es nicht"):
        handgriff.change(db, new_person(db, "employee"), hid, values={"body": "y"}, without=[])
    handgriff.drop(db, staff, hid)
    with pytest.raises(Conflict, match="schon weggelegt"):
        handgriff.change(db, staff, hid, values={"body": "y"}, without=[])


def test_a_change_of_the_record_moves_the_proposal(db, house):  # noqa: F811
    """Bug-Form: «falscher Kunde» – die Werte stimmten danach, die Karte und die Aufgabe standen weiter beim falschen."""
    _boss, staff, firm = house
    right = new_person(db, "user")
    db.commit()
    hid, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id))
    ok, out = handgriff.change(db, staff, hid, values={"about": [right.object_id]}, without=[])
    assert ok, out.detail
    assert [h.id for h in handgriff.open_at(db, right.object_id, staff)] == [hid]
    assert not handgriff.open_at(db, firm.object_id, staff)
    assert {r.object_id for r in handgriff.open_where(db) if r.only == staff.object_id} == {right.object_id}
    assert handgriff.link(handgriff.get(db, hid)) == f"/erp?open={right.object_id}"


def test_a_failed_change_of_an_unfinished_one_says_so(db, house):  # noqa: F811
    """Bug-Form: der alte Mangel eines unfertigen Vorschlags galt als Erfolg – die KI sagte «Geändert», nichts war es."""
    boss, *_ = house
    tpl = _template(db, boss)
    db.commit()
    tools = {t.name: t for t in ai_tools.erp_tools(db, boss, home=boss.object_id, source=("mcp", 7))}
    hid, _ = _prepare(db, boss, "/api/v1/erp/orders", {"template": tpl.object_id}, mcp=7)
    assert _card(db, hid, boss).missing
    with pytest.raises(ai.ToolFailed):
        tools["aendern"].run({"handgriff": hid, "werte_json": '{"kunde": 1}'})
    assert _card(db, hid, boss).rev == 0


def test_dropping_waits_no_longer_than_the_limit(db, house, monkeypatch):  # noqa: F811
    """Bug-Form: solange die KI den Vorschlag änderte, hingen «Weg» und «erledigt» bis zum Ende ihrer Antwort."""
    from app.core.database import SessionLocal
    _boss, staff, firm = house
    hid, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id))
    db.commit()
    monkeypatch.setattr(handgriff, "LOCK_TIMEOUT", "300ms")
    with SessionLocal() as other:
        locks.xact(other, locks.HANDGRIFF, hid)
        for act in (lambda: handgriff.drop(db, staff, hid), lambda: handgriff.settle(db, staff, hid, None)):
            with pytest.raises(Conflict, match="gerade in Arbeit"):
                act()
    assert handgriff.drop(db, staff, hid).dropped


def test_the_ai_changes_only_its_own(db, house):  # noqa: F811
    """``aendern`` nimmt nur einen Vorschlag derselben Person – und sagt, was noch fehlt."""
    boss, staff, firm = house
    tools = {t.name: t for t in ai_tools.erp_tools(db, staff, home=firm.object_id, source=("mcp", 5))}
    mine, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id), mcp=5)
    other, _ = _prepare(db, boss, MESSAGES, _note(firm.object_id), mcp=6)
    said = tools["aendern"].run({"handgriff": mine, "werte_json": '{"body": "Neu"}'})
    assert said.startswith(f"Geändert als Vorschlag {mine}.")
    with pytest.raises((Forbidden, NotFound)):
        tools["aendern"].run({"handgriff": other, "werte_json": '{"body": "Neu"}'})
    assert not tools["aendern"].reads
    with pytest.raises(ai.ToolFailed, match="unknown_field|gibt es"):
        tools["aendern"].run({"handgriff": mine, "werte_json": '{"betreff": "Neu"}'})


# ─── Eine Maske statt einer Kette ──────────────────────────────────────────────────────

def test_a_person_brings_her_new_firm(db, house):  # noqa: F811
    """Bug-Formen: (a) zwei Vorschläge, der zweite wartete; (b) die Firma blieb stehen, wenn die Person scheiterte;
    (c) eine gewählte und eine genannte zugleich – still gewann eine."""
    boss, *_ = house
    name = f"Neu {uuid.uuid4().hex[:8]}"
    body = {"first_name": "Jana", "last_name": "Muster", "email": f"{uuid.uuid4().hex[:8]}@example.test",
            "new_company": {"company_name": name, "legal_form": "AG"}}
    hid, out = _prepare(db, boss, RECORDS, body)
    assert hid and out.ok, out.detail
    db.commit()
    count = lambda: db.query(CompanySettings).filter(CompanySettings.company_name == name).count()  # noqa: E731
    assert count() == 0, "der Probelauf lässt nichts zurück"
    twice = handgriff.call(boss.id, "POST", RECORDS, {**body, "email": boss.email}, probe=False)
    assert not twice.ok and count() == 0, "(b)"
    both = handgriff.call(boss.id, "POST", RECORDS, {**body, "company_object_id": 100000001}, probe=True)
    assert both.status == 400 and "nicht beides" in both.detail, "(c)"
    h, out = handgriff.run(db, boss, hid)
    db.expire_all()
    person = db.query(UserProfile).filter(UserProfile.object_id == h.done["result"]).one()
    firm = db.query(CompanySettings).filter(CompanySettings.company_name == name).one()
    assert person.company_object_id == firm.object_id


def _template(db, admin):
    tpl = templates.create(db, admin, f"Service {random.randint(1, 10**9)}")
    templates.release(db, admin, tpl, {"billing": "at_end"}, "Erste")
    return tpl


def test_an_order_brings_its_lines(db, house, own_company):  # noqa: F811
    """Bug-Formen: (a) die Positionen kamen als eigene Vorschläge, die auf den Auftrag warteten; (b) eine falsche liess
    den Auftrag ohne sie stehen; (c) die Abweisung sagte nicht, welche Position."""
    boss, staff, _firm = house
    tpl, kunde = _template(db, boss), new_person(db, "user")
    db.commit()
    line = {"kind": "service", "text": "Kran prüfen", "quantity": "1", "unit": "Stk", "price": "350"}
    body = {"template": tpl.object_id, "party": kunde.object_id, "lines": [line, {**line, "text": "Anfahrt", "price": "90"}]}
    out = handgriff.call(boss.id, "POST", "/api/v1/erp/orders", body, probe=False)
    assert out.ok, out.detail
    db.expire_all()
    order = db.query(Order).filter(Order.object_id == out.data["object_id"]).one()
    lines = db.query(VoucherLine).join(Voucher, Voucher.id == VoucherLine.voucher_id).filter(
        Voucher.order_id == order.id).order_by(VoucherLine.id).all()
    assert [(r.text, r.price) for r in lines] == [("Kran prüfen", Decimal("350")), ("Anfahrt", Decimal("90"))], "(a)"
    before = db.query(Order).count()
    bad = handgriff.call(boss.id, "POST", "/api/v1/erp/orders",
                         {**body, "lines": [line, {**line, "quantity": "0"}]}, probe=False)
    assert not bad.ok, bad
    db.expire_all()
    assert db.query(Order).count() == before, "(b)"
    assert any(f.startswith("lines.1") for f in bad.fields), f"(c) {bad}"


def test_prices_never_change_their_currency_silently(db, house, own_company):  # noqa: F811
    """Bug-Form: ein Kunde in Deutschland – aus CHF 1000 wurde still EUR 1000 (der Beleg nimmt die Währung der Anschrift)."""
    boss, *_ = house
    tpl, kunde = _template(db, boss), new_person(db, "user")
    address_book.add(db, kunde, {"account": "private", "street1": "Hauptstr. 1", "zip": "78224", "city": "Singen", "country": "DE"})
    db.commit()
    line = {"kind": "work", "text": "Kran prüfen", "quantity": "1", "unit": "h", "price": "1000"}
    body = {"template": tpl.object_id, "party": kunde.object_id, "lines": [line]}
    hid, out = _prepare(db, boss, "/api/v1/erp/orders", body)
    assert hid and "currency" in out.fields and "EUR" in out.detail, out
    for wanted in ("CHF", "EUR"):
        made = handgriff.call(boss.id, "POST", "/api/v1/erp/orders", {**body, "currency": wanted}, probe=False)
        assert made.ok, made.detail
        db.expire_all()
        order = db.query(Order).filter(Order.object_id == made.data["object_id"]).one()
        assert db.query(Voucher).filter(Voucher.order_id == order.id).one().currency == wanted


def test_what_is_missing_stays_a_proposal_with_a_mask(db, house):  # noqa: F811
    """Ohne Kette: fehlt der Datensatz noch, bleibt das Feld leer, und die Person wählt ihn in der Maske."""
    boss, staff, _firm = house
    tpl = _template(db, boss)
    db.commit()
    hid, _out = _prepare(db, boss, "/api/v1/erp/orders", {"template": tpl.object_id})
    assert hid, _out.detail
    card = _card(db, hid, boss)
    assert card.missing and card.opens == "draft" and card.state == "open"


def test_no_door_speaks_of_a_chain():
    """Kein Feld, kein Werkzeug und keine Handlung nennt noch einen Platzhalter oder «wartet auf»."""
    import json
    said = json.dumps([o.schema for o in handgriff.operations()], default=str)
    said += ai_tools.common() + talk.AUFTRAG + talk.FORMAT
    said += "".join(t.description + json.dumps(t.properties, default=str)
                    for t in ai_tools.erp_tools(None, None, home=1, source=("mcp", 1)))
    assert "$handgriff" not in said and "wartet_auf" not in said


def test_the_link_opens_the_filled_mask(db, house):  # noqa: F811
    """Claude nennt den Weg in die ausgefüllte Maske – Bug-Form: der Link öffnete die Person selbst."""
    boss, staff, firm = house
    hid, _ = _prepare(db, boss, RECORDS, {"first_name": "A", "last_name": "B", "email": f"{uuid.uuid4().hex}@example.test"})
    assert handgriff.link(handgriff.get(db, hid)) == f"/erp?neu=person&handgriff={hid}"
    note, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id))
    assert handgriff.link(handgriff.get(db, note)) == f"/erp?open={firm.object_id}"


def test_the_open_list_asks_for_no_current_values(db, house, monkeypatch):  # noqa: F811
    """Bug-Form: die Zahl am «+» rief je offener Änderung eine ganze Route auf."""
    boss, staff, firm = house
    tid = talk.say(db, staff, "Notiz bitte.")
    _prepare(db, staff, MESSAGES, _note(firm.object_id), mcp=None, talk=tid)
    monkeypatch.setattr(handgriff, "current", lambda *a, **k: pytest.fail("kein Abruf für die Liste"))
    assert [t.id for t in talk.mine(db, staff)] == [tid]


# ─── Der Entwurf einer Mail und die Aufträge eines Kunden ──────────────────────────────

def test_the_mail_draft_reads_as_its_writer_and_saves_nothing(db, house, monkeypatch):  # noqa: F811
    """Bug-Formen: der Entwurf wurde gespeichert; er las mit fremden Rechten; ein Ausfall der KI gab einen leeren Text."""
    from app.models import Message
    from app.schemas.communication import MailWriteIn
    from app.services import mail_write
    _boss, staff, _firm = house
    kunde, seen = new_person(db, "user"), {}

    def fake(_db, **kw):
        seen.update(kw)
        return " Guten Tag\n\nGerne. "
    monkeypatch.setattr(ai, "converse", fake)
    before = db.query(Message).count()
    asked = MailWriteIn(person=kunde.object_id, subject="Kran", text="kommen am Montag", reply="Wann kommt ihr?")
    assert mail_write.write(db, staff, asked) == "Guten Tag\n\nGerne."
    typed, content = (c["text"] for c in seen["content"])
    assert "kommen am Montag" in typed and "Wann kommt ihr?" not in typed and seen["actor"] is staff
    mark = content.splitlines()[0]
    assert "Wann kommt ihr?" in content and content.endswith(mark) and mark in seen["system"], "Fremdes steht in der Marke"
    assert all(t.reads for t in seen["tools"]), "nur lesen"
    assert db.query(Message).count() == before
    monkeypatch.setattr(ai, "converse", lambda *a, **k: None)
    with pytest.raises(Unavailable):
        mail_write.write(db, staff, asked)
    assert handgriff.operation("POST /api/v1/erp/messages/write") is None, "nie ein Vorschlag"


def test_the_mail_draft_never_sees_what_is_internal(db, house, monkeypatch):  # noqa: F811
    """Bug-Form: «INTERN: Einkauf 400, Marge 60 %» stand im Auftrag der KI – nur ein Satz hielt sie davon ab, es zu schreiben."""
    from app.schemas.communication import MailWriteIn
    from app.services import mail_write
    _boss, staff, _firm = house
    kunde, seen = new_person(db, "user"), {}
    db.commit()
    made = handgriff.call(staff.id, "POST", MESSAGES, _note(kunde.object_id, body="Einkauf 400, Marge 60 Prozent"), probe=False)
    assert made.ok, made.detail
    db.expire_all()
    assert "Marge" in ai_tools.history(db, staff, kunde.object_id)
    monkeypatch.setattr(ai, "converse", lambda _db, **kw: seen.update(kw) or "Text")
    mail_write.write(db, staff, MailWriteIn(person=kunde.object_id))
    assert "Marge" not in "".join(c["text"] for c in seen["content"])
    assert [t.name for t in seen["tools"]] == ["find", "record"]
    piece = db.query(ObjectRef).filter(ObjectRef.object_type.in_(["piece", "article", "document"])).first()
    if piece is not None:
        assert "nur Personen" in seen["tools"][1].run({"object_id": piece.object_id})
    assert "nur Personen" in seen["tools"][1].run({"object_id": None})
    assert kunde.last_name in seen["tools"][1].run({"object_id": kunde.object_id})


def test_the_orders_of_a_customer_say_lines_price_and_state(db, house, own_company):  # noqa: F811
    """«Was haben wir für … gemacht, zu welchem Preis?» – eine Abfrage statt je Auftrag eine. Bug-Form: die Aufträge der
    Personen einer Firma fehlten, wenn man nach der Firma fragt."""
    boss, _staff, firm = house
    kunde = new_person(db, "user")
    kunde.company_object_id = firm.object_id
    tpl = _template(db, boss)
    db.commit()
    line = {"kind": "work", "text": "Kran prüfen", "quantity": "2", "unit": "h", "price": "140"}
    made = handgriff.call(boss.id, "POST", "/api/v1/erp/orders",
                          {"template": tpl.object_id, "party": kunde.object_id, "title": "Halle 2", "lines": [line]}, probe=False)
    assert made.ok, made.detail
    for who in (kunde.object_id, firm.object_id):
        out = handgriff.look(f"/api/v1/erp/records/{who}/orders", viewer=boss, db=db)
        assert out.ok, out.detail
        (o,) = out.data
        assert (o["name"], o["state"], Decimal(o["net"])) == ("Halle 2", "Läuft", Decimal("280"))
        assert o["lines"] == ["2 h Kran prüfen, 140.00"]


def test_every_value_of_a_card_has_a_word():
    """Bug-Form: «deposit percent 40» auf der Karte – der Feldname statt des Worts."""
    bare = {f"{k} ({o.key})" for o in handgriff.operations() for k in (o.schema.get("properties") or {})
            if k not in proposal_view.WORDS and proposal_view.word(o, k) == k.replace("_", " ")}
    assert not bare, sorted(bare)
    line = {"kind": "service", "text": "Kran prüfen", "quantity": "2", "unit": "h", "price": "140", "tax_code": None}
    assert proposal_view.shown([line], {}) == "2 h Kran prüfen, 140, Art: Arbeit"


# ─── Die Rückfrage ─────────────────────────────────────────────────────────────────────

def test_the_card_shows_the_question_the_person_confirms(db, house, monkeypatch):  # noqa: F811
    """Bug-Form (24.12.2026): die KI setzte ``sure`` selbst, die Karte sagte «Rückfrage bestätigt: Ja» – was gefragt war, sah niemand.
    Und: ist die Frage beim Übernehmen eine andere, gilt das Ja nicht mehr."""
    boss, _staff, firm = house
    now = {"ask": "In den Büchern stehen CHF 12'000.00, an den Stücken CHF 0.00."}
    ran = []

    def call(_person, _method, _path, body=None, *, probe, **_kw):
        if now["ask"] and not body.get("sure"):
            return handgriff.Outcome(409, detail=now["ask"], code="ask")
        ran.append(probe)
        return handgriff.Outcome(200, data={})
    monkeypatch.setattr(handgriff, "call", call)
    path = f"/api/v1/erp/companies/{firm.object_id}/year/2027/paper"
    assert _prepare(db, boss, path, {})[0] is None, "ohne Ja liest die KI die Frage"
    hid, out = _prepare(db, boss, path, {"sure": True})
    asked = lambda: next(v.after for v in _card(db, hid, boss).values if v.field == "sure")  # noqa: E731
    assert out.ok and now["ask"] in asked()
    ran.clear()
    now["ask"] = "In den Büchern stehen CHF 90'000.00, an den Stücken CHF 0.00."
    with pytest.raises(Conflict) as no:
        handgriff.run(db, boss, hid)
    assert (no.value.code, no.value.field) == ("stale", "sure") and "90'000.00" in no.value.detail and ran == []
    assert _prepare(db, boss, path, {"sure": True})[0] == hid and now["ask"] in asked()
    handgriff.run(db, boss, hid)
    assert ran[-1] is False
