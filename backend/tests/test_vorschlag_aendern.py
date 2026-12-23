"""►►► **Ein Vorschlag, eine Nummer, eine Maske** (U52, zweite Runde, 23.12.2026). ◄◄◄

Ändern statt «neu und den alten weg», keine Ketten mehr: was zusammengehört (Person und Firma, Auftrag und Positionen),
entsteht in einer Maske, in einem Aufruf – ganz oder gar nicht. Jeder Test trägt seine Bug-Form."""

import random
import uuid
from decimal import Decimal

import pytest

from app.domain.errors import Conflict, Forbidden, Invalid, Unavailable
from app.models import CompanySettings, Order, UserProfile, Voucher, VoucherLine
from app.services import ai, ai_tools, handgriff, proposal_view, talk, templates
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
    out = handgriff.change(db, staff, hid, values={"body": "Kran 3 ist repariert"}, without=["subject"], line="Neuer Satz")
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
    out = handgriff.change(db, staff, hid, values={"betreff": "x"}, without=[])
    assert out.code == "unknown_field" and _card(db, hid, staff).rev == 0
    with pytest.raises(Invalid, match="kein Feld «nix»"):
        handgriff.change(db, staff, hid, values={}, without=["nix"])
    with pytest.raises(Exception, match="gibt es nicht"):
        handgriff.change(db, new_person(db, "employee"), hid, values={"body": "y"}, without=[])
    handgriff.drop(db, staff, hid)
    with pytest.raises(Conflict, match="schon weggelegt"):
        handgriff.change(db, staff, hid, values={"body": "y"}, without=[])


def test_the_ai_changes_only_its_own(db, house):  # noqa: F811
    """``aendern`` nimmt nur einen Vorschlag aus derselben Quelle – und sagt, was noch fehlt."""
    boss, staff, firm = house
    tools = {t.name: t for t in ai_tools.erp_tools(db, staff, home=firm.object_id, source=("mcp", 5))}
    mine, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id), mcp=5)
    other, _ = _prepare(db, staff, MESSAGES, _note(firm.object_id), mcp=6)
    said = tools["aendern"].run({"handgriff": mine, "werte_json": '{"body": "Neu"}'})
    assert said.startswith(f"Geändert als Vorschlag {mine}.")
    with pytest.raises(Forbidden, match="stammt nicht von hier"):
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
    body = {"first_name": "Jana", "last_name": "Ronner", "email": f"{uuid.uuid4().hex[:8]}@example.test",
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
    assert [t.id for t in talk.open_list(db, staff)] == [tid]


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
    said = seen["content"][0]["text"]
    assert "kommen am Montag" in said and "Wann kommt ihr?" in said and seen["actor"] is staff
    assert all(t.reads for t in seen["tools"]), "nur lesen"
    assert db.query(Message).count() == before
    monkeypatch.setattr(ai, "converse", lambda *a, **k: None)
    with pytest.raises(Unavailable):
        mail_write.write(db, staff, asked)
    assert handgriff.operation("POST /api/v1/erp/messages/write") is None, "nie ein Vorschlag"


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
