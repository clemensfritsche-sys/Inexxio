"""**Das Zahlungsmodul – jeder entschiedene Fall einmal von vorn bis hinten.**

Die Entscheide stehen im Entscheid-Dokument «Zahlungsmodul – Ziel, Muster, Plan» und im
Mockup; hier wird jeder über die **echten** Dienstpfade gegen PostgreSQL gespielt:
Verkauf mit Dokumenten und Eigentum, Storno in jeder Stufe, Stücke weg, zu wenig / zu viel
bezahlt, falsch erfasst, Mahnung, abgelaufen und überholt, alle abgesagt, Export mit
Nachweis, Dienstleistung ins Ausland, Lieferantenrechnung mit Abweichung, Vorauszahlung,
Teilbetrag, Gutschrift, die Seite der Partei – und die Regel, dass es keine Sackgasse gibt.
"""

from datetime import timedelta
from decimal import Decimal

import pytest

from tests.runner import acting, session
from app.core import clock
from app.services import voucher_docs
from app.services import release as release_svc
from tests.factories import new_person
from tests.scenes import voucher as scene
from tests.scenes.voucher import do as _do, house as _house, document as _file, mail as _mail
from app.services import voucher_rules


# ═══════════════════════════════════════════════════════════════════════════════
# ►► DIE SZENE
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def db():
    s = session()
    _house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()








def _person(db, name="Muster AG", **kw):
    return scene.party(db, name, **kw)


def _article(db, **kw):
    return scene.article(db, **kw)


def _scene(db, *, direction="in", party=None, quantity=3, service=False, config=None,
           first=False, after=False, creator=None):
    """Ein Auftrag mit einem Zahlungsmodul nach einer Datenerfassung (oder am Anfang);
    ``creator``: die Person, die den Auftrag anlegt (sonst das System)."""
    from app.core.actor import act
    from app.models import ProcessStep
    from app.services import voucher as svc
    who = party if party is not None else _person(db)
    # Eigentum ist Pflicht – im Modul vorgegeben, ausser der Test wählt es selbst (``None``).
    cfg = {"direction": direction, "parties": [{"party": who.object_id, "ref": "Art. 1"}],
           "ownership": "party" if direction == "in" else "us", **(config or {})}
    if cfg.get("ownership") is None:
        cfg.pop("ownership")
    beleg = {"module_type": "beleg", "config": cfg}
    # ``first``: das Zahlungsmodul steht vorne – die Stücke stehen gleich davor.
    tail = [{"module_type": "datenerfassung",
             "config": {"points": [{"label": "OK", "type": "bool"}]}}] if after else []
    art = _article(db, service=service, steps=[beleg, *tail], capture=not first)
    if creator is not None:
        act(db, "person", creator.object_id, "test")
    order = release_svc.release(db, lines=[{"article_object_id": art.object_id,
                                     "quantity": quantity, "origin": "neu", "units": []}],
                         steps=[], actor_id=None)
    db.flush()
    act(db, "system", None, "test")
    steps = (db.query(ProcessStep).filter(ProcessStep.order_id == order.id)
             .order_by(ProcessStep.position).all())
    step = next(s for s in steps if s.module_type == "beleg")
    row = svc.of_step(db, step.id)
    return order, step, row, who




def _ready(db, order, step, row, *, price="320.00", incoterm="FCA", payment_days=30,
           lead_days=5):
    from app.services import voucher_head
    lines = voucher_head.lines_of(db, row)
    _do(db, order, step, "price", lines=[{"article_id": ln.article_id, "price": price} for ln in lines])
    if incoterm:
        _do(db, order, step, "incoterm", incoterm=incoterm)
    _do(db, order, step, "terms", payment_days=payment_days, lead_days=lead_days)


def _sold(db, **kw):
    """Angeboten und angenommen – der Normalfall vor der Rechnung."""
    order, step, row, who = _scene(db, first=True, **kw)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "release", kind="confirmation")
    return order, step, row, who


def _billed(db, **kw):
    order, step, row, who = _sold(db, **kw)
    _do(db, order, step, "bill")
    return order, step, row, who


def _staff(db):
    return new_person(db, "admin", first_name="Clemens", last_name="Fritsche")


# ═══════════════════════════════════════════════════════════════════════════════
# ►► VERKAUF
# ═══════════════════════════════════════════════════════════════════════════════

def test_sale_from_offer_to_done(db):
    """Anbieten → Annehmen → Rechnung → Zahlung: Dokumente, Stücke, Eigentum, erledigt."""
    from app.models import InstanceUnit, OrderUnit, ProcessEvent
    from app.domain import voucher as vo
    from app.services import voucher as svc, voucher_actions, voucher_head, voucher_money, voucher_view
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    assert voucher_view.situation(db, row, order=order, step=step)["label"] == "Entwurf"
    _do(db, order, step, "ask")
    assert row.unit_ids and len(row.unit_ids) == 3, "Mit dem Anbieten frieren die Stücke ein."
    offers = svc.documents_of(db, row, vo.OFFER_DOC)
    paper = voucher_docs.paper_of(db, offers[0])
    assert len(offers) == 1 and "Offerte" in paper and "AGB" in paper
    from app.services import legal
    adopted = legal.text_of(db, voucher_head.issuer_company(db, row), legal.AGB)
    assert adopted is not None and f"vom {adopted.day}" in paper, \
        "Das Dokument nennt das Datum der AGB, die die Gesellschaft übernommen hat."
    assert voucher_view.situation(db, row, order=order, step=step)["key"] == "sent"
    _do(db, order, step, "agree", party=who.object_id)
    assert row.stage == vo.AGREED and row.head, "Mit der Zusage friert der Kopf ein."
    assert row.incoterm_place == _house(db).city, "FCA: der Ort ist unsere Versandadresse."
    assert not svc.documents_of(db, row, vo.CONFIRM_DOC), "Kein Papier ohne Freigabe."
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] == "release"
    assert voucher_money.papers_due(db, row) == [vo.CONFIRM_DOC] and "release" in voucher_actions.can(db, row, None)
    shown = voucher_docs.preview(db, order=order, step=step, action="release",
                                 payload={"kind": "confirmation"}, actor=None)
    assert [p["word"] for p in shown] == ["Auftragsbestätigung"] and "AGB" in shown[0]["html"]
    assert not svc.documents_of(db, svc.of_step(db, step.id), vo.CONFIRM_DOC), (
        "Die Vorschau gibt nichts hinaus.")
    row = svc.of_step(db, step.id)
    _do(db, order, step, "release", kind="confirmation")
    assert svc.documents_of(db, row, vo.CONFIRM_DOC), "Mit der Freigabe ging sie hinaus."
    assert "release" not in voucher_actions.can(db, row, None), "Ein Papier geht einmal hinaus."
    passed = db.query(ProcessEvent).filter(ProcessEvent.step_id == step.id,
                                           ProcessEvent.kind == "step").count()
    assert passed == 3, "Mit der Zusage ziehen die Stücke von selbst weiter."
    units = db.query(InstanceUnit).filter(InstanceUnit.id.in_(row.unit_ids)).all()
    from app.domain import statuses as st
    db.expire_all()
    assert all(u.status == st.VERKAUFT for u in units), (
        "Am Ziel wird, was an die Partei ging, «Verkauft» – auch noch unbezahlt.")
    _do(db, order, step, "bill")
    assert row.number == f"{order.object_id}-1" and row.amount == Decimal("1037.76")
    inv = svc.documents_of(db, row, vo.INVOICE_DOC)
    assert inv and "Zahlteil" in voucher_docs.paper_of(db, inv[0]), "Die Rechnung trägt den Schweizer Zahlteil."
    _do(db, order, step, "pay", amount="1037.76", method="transfer")
    assert voucher_head.is_done(db, row), "Saldo null ist erledigt – ohne Knopf."
    assert voucher_view.situation(db, row, order=order, step=step)["key"] == "paper"
    assert not svc.documents_of(db, row, vo.RECEIPT_DOC), "Die Quittung wartet auf die Freigabe."
    _do(db, order, step, "release", kind="receipt")
    assert svc.documents_of(db, row, vo.RECEIPT_DOC), "Die Quittung ging hinaus."
    assert voucher_view.situation(db, row, order=order, step=step)["key"] == "done"
    assert not db.query(OrderUnit).filter(OrderUnit.order_id == order.id,
                                          OrderUnit.current_step_id == step.id,
                                          OrderUnit.released_at.is_(None)).count()


def test_documents_are_mailed_into_the_history(db):
    """Ein Papier geht als Mail aus der Eingabe an der Person hinaus – mit dem Link der Mail."""
    from app.models import MessageParty
    from app.domain import voucher as vo
    from app.services import voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    msg = _mail(db, order, step, "ask", _staff(db), who.object_id)
    doc = svc.documents_of(db, row, vo.OFFER_DOC)[0]
    assert doc.message_id == msg.id
    assert f"/dokument?t={doc.token}" in msg.html, "Die Mail trägt den Link zur Seite des Papiers."
    assert db.query(MessageParty).filter(MessageParty.message_id == msg.id,
                                         MessageParty.object_id == who.object_id
                                         ).count()


def test_a_paper_goes_out_only_in_a_mail_from_the_input(db):
    """Senden U20 – **ein Weg**: jedes Verb, das ein Papier ausgibt (Offerte, AB, Rechnung,
    Mahnung, Gutschrift aus dem Storno), legt es über die Tür des Belegs nur ab – als Dokument,
    ohne Mail und ohne Link; hinaus geht es allein in einer Mail aus der Eingabe.

    Bug-Form: ein Verb (aus der KI, der API) schickte das Papier still selbst hinaus."""
    from app.domain import voucher as vo
    from app.services import voucher as svc, voucher_actions
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask", mail=True)
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "release", kind=vo.CONFIRM_DOC)
    _do(db, order, step, "bill")
    row.due_on = clock.today() - timedelta(days=15)
    db.flush()
    _do(db, order, step, "remind")
    _do(db, order, step, "revoke")
    papers = svc.documents_of(db, row)
    kinds = {p.kind for p in papers}
    assert {vo.OFFER_DOC, vo.CONFIRM_DOC, vo.INVOICE_DOC, vo.REMINDER_DOC, vo.CREDIT_DOC} <= kinds
    assert all(p.message_id is None and p.token is None for p in papers), \
        [p.kind for p in papers if p.message_id]
    assert set(voucher_actions.PAPER_VERBS) == {"ask", "release", "bill", "remind", "revoke"}


# ═══════════════════════════════════════════════════════════════════════════════
# ►► STORNO
# ═══════════════════════════════════════════════════════════════════════════════

def test_frozen_head_takes_todays_labels(db):
    """Eingefroren ist die Anschrift, nicht ihre Beschriftung: ein bestätigter Beleg zeigt
    die heutigen Wörter, auch wenn der Kopf andere gespeichert hat."""
    from sqlalchemy.orm.attributes import flag_modified
    from app.domain import voucher as vo
    from app.services import voucher_head
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    head = dict(row.head)
    head["ours"] = {**head["ours"], "address_label": "Alt", "shipping_label": "Alt"}
    row.head = head
    flag_modified(row, "head")
    seen = voucher_head.document_head(db, row, won=True)
    assert (seen["supplier"]["address_label"], seen["supplier"]["shipping_label"]) == (
        vo.BILLING_LABEL, vo.SHIPPING_FROM_LABEL)
    assert seen["customer"]["shipping_label"] == vo.SHIPPING_LABEL


def test_storno_after_the_invoice_credits_it_fully(db):
    """Nach der Rechnung entsteht die Gutschrift über die ganze Rechnung von selbst; was
    schon bezahlt ist, geht zurück."""
    from app.domain import voucher as vo
    from app.services import voucher as svc, voucher_actions, voucher_view
    order, step, row, who = _billed(db)
    _do(db, order, step, "pay", amount="500.00", method="cash")
    _do(db, order, step, "revoke", note="Kulanz")
    assert row.stage == vo.CANCELLED and row.credit_number == f"{order.object_id}-2"
    assert svc.balance_of(db, row).open == Decimal("-500.00")
    assert svc.documents_of(db, row, vo.CREDIT_DOC), "Die Partei bekommt die Gutschrift."
    assert "refund" in voucher_actions.can(db, row, None)
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] == "refund"
    _do(db, order, step, "refund", method="cash")
    assert svc.balance_of(db, row).open == 0
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] is None


def test_storno_before_the_offer_went_out_is_not_offered(db):
    from app.services import voucher_actions
    order, step, row, who = _scene(db, first=True)
    assert "revoke" not in voucher_actions.can(db, row, None), "Vor dem ersten Hinausgehen: nichts zu stornieren."


def test_when_units_leave_only_storno_remains(db):
    """Variante C: passt der Beleg nicht mehr zu den Stücken, bleibt nur «Stornieren»."""
    from datetime import datetime, timezone
    from app.models import OrderUnit
    from app.services import voucher_actions, voucher_view
    order, step, row, who = _scene(db)       # Datenerfassung davor: Stücke noch nicht da
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    gone = db.query(OrderUnit).filter(OrderUnit.order_id == order.id).first()
    gone.released_at = datetime.now(timezone.utc)
    db.flush()
    assert voucher_actions.can(db, row, None) == ["revoke"]
    state = voucher_view.situation(db, row, order=order, step=step)
    assert state["key"] == "locked" and "1 der 3" in state["text"]


# ═══════════════════════════════════════════════════════════════════════════════
# ►► ZU WENIG, ZU VIEL, FALSCH ERFASST
# ═══════════════════════════════════════════════════════════════════════════════

def test_write_off_settles_the_rest_not_doubles_it(db):
    """Der alte Fehler: aus 0.42 offen wurden 0.84. Jetzt: Rest ausgleichen mit Grund → null."""
    from app.services import voucher as svc, voucher_head, voucher_view
    order, step, row, who = _billed(db)
    _do(db, order, step, "pay", amount="1037.34", method="transfer")
    assert svc.balance_of(db, row).open == Decimal("0.42")
    assert voucher_view.situation(db, row, order=order, step=step)["key"] == "short"
    with pytest.raises(Exception):
        _do(db, order, step, "settle")                        # ohne Grund
    _do(db, order, step, "settle", reason="rounding")
    from app.domain import voucher as vo
    assert svc.entries_of(db, row)[-1].kind == vo.WRITEOFF, "Zu wenig bezahlt = Ausbuchung (Art. 41)."
    assert svc.balance_of(db, row).open == 0 and voucher_head.is_done(db, row)
    _do(db, order, step, "release", kind="receipt")
    assert "ausgebucht (Rundung)" in voucher_view.situation(db, row, order=order, step=step)["text"]


def test_overpaid_refund_or_keep(db):
    from app.domain import voucher as vo
    from app.services import voucher as svc, voucher_actions, voucher_head
    order, step, row, who = _billed(db)
    _do(db, order, step, "pay", amount="1091.84", method="cash")
    assert svc.balance_of(db, row).open == Decimal("-54.08")
    assert {"refund", "settle"} <= set(voucher_actions.can(db, row, None))
    _do(db, order, step, "settle")                        # zu viel: kein Grund nötig
    assert voucher_head.is_done(db, row)
    tip = svc.entries_of(db, row)[-1]
    assert tip.kind == vo.TIP and tip.amount == Decimal("54.08")



def _own(db, name, country="DE"):
    from tests.factories import new_firm
    firm = new_firm(db, name, "GmbH", own=True, street="Hauptstrasse", street_nr="1",
                    zip_code="80331", city="München", country=country,
                    vat_number="DE123456789", email=f"{country.lower()}@inexxio.test",
                    iban="DE89370400440532013000")
    scene.legal_documents(db, firm)
    return firm


def test_the_issuing_company_follows_the_country_of_the_address(db):
    """Einnahme: die Vorwahl ist dieselbe Regel wie die Website (``sites.company_for_country``):
    das Land der Anschrift entscheidet, sonst der Betreiber; mit der Zusage eingefroren – eine
    spätere Zuteilung ändert sie nicht mehr.

    Bug-Formen: (a) der Beleg nimmt den Betreiber bzw. die Gesellschaft des Anlegenden statt
    der des Landes; (c) nach der Zusage folgt sie einer neuen Zuteilung."""
    from app.services import sites, voucher_head
    op = sites.find_operator(db)
    de = _own(db, "Inexxio Deutschland")
    staff = _staff(db)
    staff.company_object_id = op.object_id
    order, step, row, who = _scene(db, party=_person(db, country="DE"), first=True, creator=staff)
    assert voucher_head.issuer_company(db, row).id == op.id, "Ohne Gebiet: der Betreiber."
    sites.set_territory(db, "DE", de.object_id)
    db.flush()
    assert voucher_head.issuer_company(db, row).id == de.id, "(a) das Land entscheidet"
    assert _embed(db, order, step)["issuer"] == de.object_id, "Die Vorwahl steht als gewählt da."
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    assert row.issuer_company_id == de.object_id, "Mit der Zusage eingefroren."
    sites.set_territory(db, "DE", op.object_id)
    db.flush()
    assert voucher_head.issuer_company(db, row).id == de.id, "(c)"


def _embed(db, order, step):
    from app.services import voucher_view
    return voucher_view.embed_data(db, order=order, step=step, viewer=_staff(db))


def test_a_purchase_is_made_by_the_company_of_whoever_created_the_order(db):
    """Ausgabe: die Vorwahl ist die Gesellschaft der Person, die den Auftrag anlegte –
    ihre Zuordnung, wenn sie eine eigene ist; sonst die ihres Vertrags; sonst der Betreiber.

    Bug-Formen: (a) die Ausgabe folgt dem Land des Lieferanten; (b) die Zuordnung einer
    fremden Firma zählt; (c) ohne Zuordnung fehlt der Vertrag; (d) ohne beides keine
    Gesellschaft."""
    from app.models import TimeContract
    from app.services import sites, voucher_head
    from tests.factories import new_firm
    op = sites.find_operator(db)
    de, at = _own(db, "Inexxio Deutschland"), _own(db, "Inexxio Österreich", "AT")
    sites.set_territory(db, "DE", at.object_id)          # das Land des Lieferanten zählt nicht
    db.flush()
    buyer = _staff(db)
    buyer.company_object_id = de.object_id
    supplier = _person(db, country="DE")
    _, _, row, _ = _scene(db, direction="out", party=supplier, first=True, creator=buyer)
    assert voucher_head.issuer_company(db, row).id == de.id, "(a) die Zuordnung der Person"

    clerk = _staff(db)
    clerk.company_object_id = new_firm(db, "Fremd", "AG").object_id
    db.add(TimeContract(person_object_id=clerk.object_id, valid_from=clock.today(),
                        weekly_minutes=2520, workdays=31, vacation_weeks=5,
                        company_object_id=at.object_id))
    db.flush()
    _, _, row2, _ = _scene(db, direction="out", party=_person(db), first=True, creator=clerk)
    assert voucher_head.issuer_company(db, row2).id == at.id, "(b)(c) die Anstellung"

    nobody = _staff(db)
    _, _, row3, _ = _scene(db, direction="out", party=_person(db), first=True, creator=nobody)
    assert voucher_head.issuer_company(db, row3).id == op.id, "(d) der Betreiber"
    _, _, row4, _ = _scene(db, direction="out", party=_person(db), first=True)
    assert voucher_head.issuer_company(db, row4).id == op.id, "Das System allein: der Betreiber"


def test_a_choice_wins_until_the_agreement_and_only_own_companies(db):
    """Die Wahl von Hand (Verb ``issuer``) schlägt die Vorwahl, in beiden Richtungen; leer ist
    wieder die Vorwahl; nur eine eigene, offene Gesellschaft (abgewiesen am Feld); mit der
    Zusage eingefroren, danach gibt es das Verb nicht mehr.

    Bug-Formen: (a) die Wahl gilt nicht; (b) eine fremde Firma wird angenommen oder still
    übergangen; (c) nach der Zusage lässt sie sich noch ändern."""
    from app.domain.errors import Invalid, Rejected
    from app.services import sites, voucher_actions, voucher_head
    from tests.factories import new_firm
    op = sites.find_operator(db)
    de = _own(db, "Inexxio Deutschland")
    for direction in ("out", "in"):
        order, step, row, who = _scene(db, direction=direction, first=True)
        assert "issuer" in voucher_actions.can(db, row, None)
        assert voucher_head.issuer_company(db, row).id == op.id
        _do(db, order, step, "issuer", issuer=de.object_id)
        assert voucher_head.issuer_company(db, row).id == de.id, "(a)"
        assert {"object_id": de.object_id, "name": sites.legal_name(de)} in [
            dict(i) for i in _embed(db, order, step)["issuers"]]
        _do(db, order, step, "issuer", issuer=None)
        assert voucher_head.issuer_company(db, row).id == op.id, "Leer ist die Vorwahl."
        with pytest.raises(Invalid) as e:
            _do(db, order, step, "issuer", issuer=new_firm(db, "Fremd", "AG").object_id)
        assert e.value.field == "issuer", "(b)"
        _do(db, order, step, "issuer", issuer=de.object_id)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    assert row.issuer_company_id == de.object_id, "Die Wahl ist eingefroren."
    assert "issuer" not in voucher_actions.can(db, row, None), "(c)"
    with pytest.raises(Rejected):
        _do(db, order, step, "issuer", issuer=op.object_id)


def test_the_same_reference_is_booked_only_once(db):
    from app.domain.errors import Rejected
    order, step, row, who = _billed(db)
    _do(db, order, step, "pay", amount="10.00", method="transfer", reference="RF18 0000")
    with pytest.raises(Rejected):
        _do(db, order, step, "pay", amount="10.00", method="transfer", reference="RF18 0000")


# ═══════════════════════════════════════════════════════════════════════════════
# ►► MAHNUNG
# ═══════════════════════════════════════════════════════════════════════════════

def test_reminders_three_steps_ten_days_apart(db):
    from app.domain import voucher as vo
    from app.services import voucher as svc, voucher_actions, voucher_view
    order, step, row, who = _billed(db)
    assert "remind" not in voucher_actions.can(db, row, None), "Vor der Fälligkeit wird nicht gemahnt."
    row.due_on = clock.today() - timedelta(days=15)
    db.flush()
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] == "remind"
    _do(db, order, step, "remind")
    assert svc.documents_of(db, row, vo.REMINDER_DOC)[0].level == 1
    assert "remind" not in voucher_actions.can(db, row, None), "Die nächste Stufe erst nach zehn Tagen."
    state = voucher_view.situation(db, row, order=order, step=step)
    assert state["date"] == clock.today() + timedelta(days=10)


def test_only_our_invoice_is_reminded(db):
    """Gemahnt wird nur eine Rechnung, die WIR stellen. Bug-Form: eine überfällige
    Lieferantenrechnung sagte «Letzte Mahnung gesendet» – an ihr mahnt niemand, wir zahlen."""
    from app.domain import voucher as vo
    from app.services import voucher_actions, voucher_view
    order, step, row, who = _scene(db, direction="out", first=True)
    _do(db, order, step, "incoterm", incoterm="EXW")
    _do(db, order, step, "ask")
    _do(db, order, step, "quote", party=who.object_id, amount="427.00", lead_days=5,
        payment_days=30)
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "bill", amount="427.00", reference="R-9", original=_file(db).object_id,
        party_uid="CHE-111.222.333 MWST", vat="normal")
    row.due_on = clock.today() - timedelta(days=40)
    db.flush()
    state = voucher_view.situation(db, row, order=order, step=step)
    assert state["key"] == "overdue" and state["primary"] == "pay", state
    assert not any(word in state["text"] for word in vo.REMIND_LEVELS), (
        f"Eine Lieferantenrechnung nennt eine Mahnstufe: «{state['text']}».")
    assert "remind" not in voucher_actions.can(db, row, None)


# ═══════════════════════════════════════════════════════════════════════════════
# ►► ANGEBOT: ABGELAUFEN, ÜBERHOLT, ALLE ABGESAGT
# ═══════════════════════════════════════════════════════════════════════════════

def test_expired_offer_blocks_accepting_and_offers_again(db):
    from app.services import voucher as svc, voucher_actions, voucher_view
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    for q in svc.quotes_of(db, row):
        q.sent_on = clock.today() - timedelta(days=31)
    db.flush()
    assert svc.expired(db, row) and "agree" not in voucher_actions.can(db, row, None)
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] == "ask"
    _do(db, order, step, "ask")
    assert not svc.expired(db, row) and "agree" in voucher_actions.can(db, row, None)


def test_a_changed_offer_must_go_out_again(db):
    from app.services import voucher as svc, voucher_actions
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    lines = svc.lines_of(db, row)
    _do(db, order, step, "price", lines=[{"article_id": lines[0].article_id, "price": "300.00"}])
    assert svc.changed_since_offer(db, row) and "agree" not in voucher_actions.can(db, row, None)
    _do(db, order, step, "ask")
    assert "agree" in voucher_actions.can(db, row, None)


def test_all_declined_offers_choosing_another_partner(db):
    from app.services import voucher_view
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "decline", party=who.object_id)
    state = voucher_view.situation(db, row, order=order, step=step)
    assert state["key"] == "declined" and state["primary"] == "party"


# ═══════════════════════════════════════════════════════════════════════════════
# ►► ADRESSE: STEUER, ORT, ZOLL, WÄHRUNG
# ═══════════════════════════════════════════════════════════════════════════════

def test_export_fixes_the_rate_and_waits_for_the_proof(db):
    from app.services import voucher as svc, voucher_actions, voucher_head, voucher_view
    order, step, row, who = _scene(db, first=True, party=_person(db, country="DE"))
    _ready(db, order, step, row, incoterm="DAP")
    assert all(ln.vat == "export" for ln in svc.lines_of(db, row)), "Ausland: 0 % Export, fest."
    assert "currency" in voucher_actions.can(db, row, None), "Fremdwährung nur ins Ausland."
    assert voucher_head.incoterm_place_of(db, row) == "München", "DAP: der Ort ist die Lieferadresse."
    _do(db, order, step, "currency", currency="EUR")
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "bill")
    _do(db, order, step, "pay", amount=str(row.amount), method="transfer")
    assert not voucher_head.is_done(db, row), "Erledigt erst mit dem Ausfuhrnachweis."
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] == "export"
    _do(db, order, step, "export", reference="26CH12345", original=_file(db).object_id)
    assert voucher_head.is_done(db, row)


def test_the_export_proof_is_number_and_document(db):
    """Ausfuhrnachweis = Nummer der Veranlagungsverfügung UND ihr Dokument – eine Regel
    (``voucher_head.proof_missing``) für erledigt, Verb, Ansicht und «zu tun».

    Bug-Form: eine Nummer ohne Dokument gilt als Nachweis (erledigt, kein «export» mehr,
    keine Anforderung)."""
    from app.services import requirements, voucher_actions, voucher_head, voucher_view
    order, step, row, who = _scene(db, first=True, party=_person(db, country="DE"))
    _ready(db, order, step, row, incoterm="DAP")
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "bill")
    _do(db, order, step, "pay", amount=str(row.amount), method="transfer")
    row.export_number = "26CH12345"          # nur die Nummer, ohne Dokument
    db.flush()
    assert voucher_head.proof_missing(db, row)
    assert not voucher_head.is_done(db, row)
    assert "export" in voucher_actions.can(db, row, None)
    assert voucher_view.situation(db, row, order=order, step=step)["primary"] == "export"
    keys = {r.key for r in requirements.of_vouchers(db)}
    assert f"voucher.export:{step.id}" in keys
    _do(db, order, step, "export", reference="26CH12345", original=_file(db).object_id)
    assert not voucher_head.proof_missing(db, row) and voucher_head.is_done(db, row)
    assert f"voucher.export:{step.id}" not in {r.key for r in requirements.of_vouchers(db)}


def test_domestic_has_no_customs_and_no_foreign_currency(db):
    from app.services import voucher_actions
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    assert "currency" not in voucher_actions.can(db, row, None)
    assert voucher_rules.ask_problem(db, row, step) is None


def test_service_abroad_is_reverse_charge_without_incoterm(db):
    from app.services import voucher as svc, voucher_head
    order, step, row, who = _scene(db, first=True, party=_person(db, country="DE"),
                                   service=True)
    _ready(db, order, step, row, incoterm=None)
    assert all(ln.vat == "reverse" for ln in svc.lines_of(db, row))
    assert not voucher_head.has_goods(db, row) and voucher_rules.ask_problem(db, row, step) is None


def test_a_service_to_a_private_person_abroad_is_not_taxable_here_and_billable(db):
    """Änderungsakte V1 – Bug-Form: auch eine Privatperson im Ausland bekam «Reverse Charge», und
    die Rechnung verlangte eine MWST-Nr., die sie nicht hat – sie liess sich nie stellen."""
    from app.domain import voucher as vo
    from app.services import voucher as svc
    order, step, row, who = _scene(db, first=True, party=_person(db, country="DE", firm=False),
                                   service=True)
    _ready(db, order, step, row, incoterm=None)
    assert all(ln.vat == vo.OUTSIDE_VAT for ln in svc.lines_of(db, row))
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "release", kind="confirmation")
    _do(db, order, step, "bill")
    db.refresh(row)
    assert row.stage == vo.BILLED
    assert "nicht im Inland steuerbar" in (vo.vat_entry(vo.OUTSIDE_VAT).note or "")


def test_our_own_company_is_never_the_counterparty(db):
    from app.domain.errors import Rejected
    from app.services import voucher_head
    worker = _person(db, own=True)
    order, step, row, who = _scene(db, first=True, party=worker)
    assert not voucher_head.business_possible(worker)
    with pytest.raises(Rejected):
        _do(db, order, step, "address", bill_to_company=True)


# ═══════════════════════════════════════════════════════════════════════════════
# ►► EINKAUF: LIEFERANTENRECHNUNG MIT ABWEICHUNG
# ═══════════════════════════════════════════════════════════════════════════════

def test_supplier_invoice_needs_photo_and_a_reason_for_its_deviation(db):
    """Weicht die Lieferantenrechnung von der Zusage ab, verlangt die Erfassung den Grund in
    derselben Anfrage (422 am Feld ``note``) – kein Zwischenzustand, danach wird bezahlt.

    Bug-Form: die Rechnung wird ohne Grund gebucht, oder das Bezahlen wartet auf ein zweites
    Verb."""
    from app.domain.errors import Invalid, Rejected
    from app.services import voucher as svc, voucher_actions, voucher_head
    order, step, row, who = _scene(db, direction="out", first=True)
    _do(db, order, step, "incoterm", incoterm="EXW")
    _do(db, order, step, "ask")
    _do(db, order, step, "quote", party=who.object_id, amount="427.00", lead_days=5,
        payment_days=30, reference="AMZ-1", link="https://example.test/o/1")
    _do(db, order, step, "agree", party=who.object_id)
    with pytest.raises(Rejected):
        _do(db, order, step, "bill", amount="450.00", reference="R-77")
    original = _file(db).object_id
    with pytest.raises(Invalid) as no_reason:
        _do(db, order, step, "bill", amount="450.00", reference="R-77", original=original,
            party_uid="CHE-111.222.333 MWST", vat="normal")
    assert no_reason.value.field == "note"
    _do(db, order, step, "bill", amount="450.00", reference="R-77", original=original,
        party_uid="CHE-111.222.333 MWST", vat="normal", note="Fracht nachträglich")
    assert svc.deviation(db, row) == Decimal("23.00")
    assert row.deviation_note == "Fracht nachträglich", "Der Grund bleibt als Nachweis."
    assert "pay" in voucher_actions.can(db, row, None), "Kein Zwischenzustand: jetzt wird bezahlt."
    _do(db, order, step, "pay", amount="450.00", method="card")
    assert voucher_head.is_done(db, row)


# ═══════════════════════════════════════════════════════════════════════════════
# ►► VORAUSZAHLUNG, TEILBETRAG, EIGENTUM, VORGABEN
# ═══════════════════════════════════════════════════════════════════════════════

def test_prepaid_units_wait_for_the_money(db):
    from app.models import ProcessEvent
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row, payment_days=0)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    count = lambda: db.query(ProcessEvent).filter(ProcessEvent.step_id == step.id,  # noqa: E731
                                                  ProcessEvent.kind == "step").count()
    assert count() == 0, "Vorauszahlung: die Stücke warten auf das Geld."
    _do(db, order, step, "bill")
    _do(db, order, step, "pay", amount=str(row.amount), method="transfer")
    assert count() == 3


def test_prepaid_purchase_counts_the_accepted_invoice_not_the_quote(db):
    """Befund B47: Vorauszahlung im Einkauf, Rechnung tiefer als die Zusage, Abweichung
    angenommen, Rechnungsbetrag bezahlt → die Stücke ziehen weiter.

    Bug-Form: gemessen an der Zusage (34.44) statt an der Rechnung (32.04) – die Stücke
    bleiben trotz bezahlter Rechnung im Zahlungsschritt hängen."""
    from app.models import ProcessEvent
    from app.services import voucher as svc
    order, step, row, who = _scene(db, direction="out", first=True)
    _do(db, order, step, "incoterm", incoterm="EXW")
    _do(db, order, step, "ask")
    _do(db, order, step, "quote", party=who.object_id, amount="34.44", lead_days=3,
        payment_days=0, reference="AMZ-B47", link="https://example.test/o/b47")
    _do(db, order, step, "agree", party=who.object_id)
    count = lambda: db.query(ProcessEvent).filter(ProcessEvent.step_id == step.id,  # noqa: E731
                                                  ProcessEvent.kind == "step").count()
    assert count() == 0, "Vorauszahlung: die Stücke warten auf das Geld."
    _do(db, order, step, "bill", amount="32.04", reference="R-B47", original=_file(db).object_id,
        party_uid="CHE-111.222.333 MWST", vat="normal", note="Rabatt")
    assert svc.pass_problem(db, step=step), "Vor der Zahlung zieht nichts weiter."
    _do(db, order, step, "pay", amount="32.04", method="card")
    assert svc.pass_problem(db, step=step) is None, "Bezahlt ist die angenommene Rechnung, nicht die Zusage."
    assert count() > 0, "Die Stücke ziehen mit dem Geld weiter."


def test_partial_amount_and_zero_lines(db):
    from app.services import voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    line = svc.lines_of(db, row)[0]
    _do(db, order, step, "price", lines=[{"article_id": line.article_id, "part": "500.00"}])
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "bill")
    assert row.amount == Decimal("540.50"), "Nur der Teilbetrag wird verrechnet."


# ═══════════════════════════════════════════════════════════════════════════════
# ►► EIGENTUM: bewusst gewählt, abgeleitet, am Ziel «Verkauft» oder «Freigegeben»
# ═══════════════════════════════════════════════════════════════════════════════

def _units(db, ids):
    from app.models import InstanceUnit
    db.expire_all()
    return db.query(InstanceUnit).filter(InstanceUnit.id.in_(ids)).all()


def _again(db, units, steps):
    """Ein neuer Auftrag, der genau diese Stücke greift (Retoure, Reparatur)."""
    from app.models import Article, Instance
    from app.services import instances as inst_svc
    inst = db.query(Instance).filter(Instance.id == units[0].instance_id).first()
    art = db.query(Article).filter(Article.id == inst.article_id).first()
    picks = [{"number": inst_svc.unit_number(inst, u), "from_order": None} for u in units]
    order = release_svc.release(db, lines=[{"article_object_id": art.object_id,
                                     "quantity": len(units), "origin": "lager",
                                     "units": picks}], steps=steps, actor_id=None)
    db.flush()
    return order


def _run_capture(db, order):
    """Die Endkontrolle bestätigen – die Stücke gehen ans Ziel."""
    from app.models import Instance, OrderUnit, ProcessStep
    from app.services import process as proc
    step = (db.query(ProcessStep).filter(ProcessStep.order_id == order.id,
                                         ProcessStep.module_type == "datenerfassung")
            .order_by(ProcessStep.position.desc()).first())
    members = db.query(OrderUnit).filter(OrderUnit.order_id == order.id,
                                         OrderUnit.released_at.is_(None)).all()
    from app.models import InstanceUnit
    units = db.query(InstanceUnit).filter(
        InstanceUnit.id.in_([m.instance_unit_id for m in members])).all()
    from tests.support import per_unit
    for iid in {u.instance_id for u in units}:
        inst = db.query(Instance).filter(Instance.id == iid).first()
        proc.confirm_step(db, order=order, step_id=step.id,
                          values=per_unit(db, order=order, step=step,
                                          instance_object_id=inst.object_id),
                          instance_object_id=inst.object_id, verification="manual",
                          actor_id=None)
    db.flush()


def test_ownership_must_be_chosen_and_has_two_options(db):
    """Ohne Wahl kein Anbieten und keine Zusage; «bleibt» gibt es nicht mehr."""
    from app.domain.errors import Rejected
    from app.domain import voucher as vo
    order, step, row, who = _scene(db, first=True, config={"ownership": None})
    _ready(db, order, step, row)
    assert "Eigentum" in (voucher_rules.ask_problem(db, row, step) or "")
    with pytest.raises(Rejected):
        _do(db, order, step, "ask")
    with pytest.raises(Rejected):
        _do(db, order, step, "ownership", ownership="keep")
    assert [k for k, _ in vo.OWNERSHIP] == [vo.TO_PARTY, vo.TO_US]
    _do(db, order, step, "ownership", ownership=vo.TO_PARTY)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    with pytest.raises(Rejected):
        _do(db, order, step, "ownership", ownership=vo.TO_US)  # eingefroren mit der Zusage


def test_storno_while_the_pieces_still_run_leaves_them_ours(db):
    """Storno, bevor die Stücke am Ziel sind: kein Zurücksetzen nötig – sie werden frei."""
    from app.domain import statuses as st
    order, step, row, who = _scene(db, first=True, after=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "revoke")
    _run_capture(db, order)
    assert {u.status for u in _units(db, row.unit_ids)} == {st.FREIGEGEBEN}


def test_sold_keeps_its_place_and_a_purchase_stays_ours(db):
    from app.domain import statuses as st
    from app.models import InstanceUnit
    from app.services import places
    order, step, row, who = _scene(db, first=True, after=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    units = _units(db, row.unit_ids)
    places.place(db, units=units, target=who.object_id)
    db.flush()
    _run_capture(db, order)
    units = _units(db, row.unit_ids)
    assert {u.status for u in units} == {st.VERKAUFT}
    assert all(u.place_object_id == who.object_id for u in units), (
        "«Verkauft» behält seinen Ort – nur Verschrottet verliert ihn.")
    o2, s2, r2, w2 = _scene(db, direction="out", first=True)
    _do(db, o2, s2, "incoterm", incoterm="EXW")
    _do(db, o2, s2, "ask")
    _do(db, o2, s2, "quote", party=w2.object_id, amount="100.00", lead_days=5, payment_days=30)
    _do(db, o2, s2, "agree", party=w2.object_id)
    assert {u.status for u in db.query(InstanceUnit).filter(
        InstanceUnit.id.in_(r2.unit_ids))} == {st.FREIGEGEBEN}, "Einkauf «an uns» bleibt Bestand."


def test_return_repair_and_cancelled_return(db):
    """Reparatur ohne Zahlung: bleibt verkauft. Retoure «an uns»: wieder Bestand. Wird die
    Retoure storniert, gilt wieder der Verkauf – alles aus derselben Ableitung."""
    from app.domain import statuses as st
    from app.models import ProcessStep
    from app.services import voucher as svc
    order, step, row, who = _sold(db)
    units = _units(db, row.unit_ids)
    assert {u.status for u in units} == {st.VERKAUFT}
    fix = _again(db, units, [{"module_type": "datenerfassung",
                              "config": {"points": [{"label": "OK", "type": "bool"}]}}])
    from app.services import order_state
    assert order_state.deviation_flags(db, [fix.id])[fix.id] is False, (
        "Ein Service am verkauften Stück ist ein regulärer Start (statuses.REGULAR_STARTS) – "
        "das Stück ruht beim Kunden, niemandem wird etwas entzogen.")
    _run_capture(db, fix)
    assert {u.status for u in _units(db, row.unit_ids)} == {st.VERKAUFT}, (
        "Eine Reparatur ohne Zahlungsmodul ändert nichts am Eigentum.")
    back = _again(db, _units(db, row.unit_ids), [
        {"module_type": "beleg", "config": {"direction": "out", "ownership": "us",
                                            "parties": [{"party": who.object_id, "ref": "Retoure"}]}},
        {"module_type": "datenerfassung",
         "config": {"points": [{"label": "OK", "type": "bool"}]}}])
    bstep = db.query(ProcessStep).filter(ProcessStep.order_id == back.id,
                                         ProcessStep.module_type == "beleg").first()
    _do(db, back, bstep, "incoterm", incoterm="EXW")
    _do(db, back, bstep, "ask")
    _do(db, back, bstep, "quote", party=who.object_id, amount="900.00", lead_days=1,
        payment_days=30)
    _do(db, back, bstep, "agree", party=who.object_id)
    assert svc.sold_units(db, row.unit_ids) == set(), "Die Retoure «an uns» hebt den Verkauf auf."
    assert order_state.deviation_flags(db, [back.id])[back.id] is False, (
        "Eine Retoure ist keine Abweichung – belegt ist sie durch ihre Zahlung «geht an uns».")
    _do(db, back, bstep, "revoke")
    assert svc.sold_units(db, row.unit_ids) == set(row.unit_ids), (
        "Eine stornierte Retoure zählt nicht – es gilt wieder der Verkauf.")
    _run_capture(db, back)
    assert {u.status for u in _units(db, row.unit_ids)} == {st.VERKAUFT}


def test_sold_units_are_never_offered_or_consumed(db):
    """**Regulär starten heisst nicht «frei bei uns».** Ein verkauftes Stück darf ein Auftrag
    greifen (Service, Retoure), aber FIFO schlägt es nie vor, und kein Verbrauch nimmt es.

    Bug-Form, gegen die das prüft: ``statuses.START_BEFORE`` (oder die Bestandsfrage) auf die
    Menge ``REGULAR_STARTS`` umgestellt – dann verbaute ein Auftrag den Kran des Kunden.
    """
    from app.domain import statuses as st
    from app.models import Article, Instance
    from app.services import consumption
    order, step, row, who = _sold(db)
    units = _units(db, row.unit_ids)
    assert {u.status for u in units} == {st.VERKAUFT}
    inst = db.query(Instance).filter(Instance.id == units[0].instance_id).first()
    art = db.query(Article).filter(Article.id == inst.article_id).first()
    assert st.VERKAUFT in st.REGULAR_STARTS
    assert st.VERKAUFT not in st.IN_STOCK_UNIT_STATUSES, "FIFO schlägt nur vor, was im Regal liegt."
    free = {u.id for u, *_ in consumption._free(db, art.object_id).all()}
    assert not free & {u.id for u in units}, "Ein verkauftes Stück wird nie verbaut."


def test_module_presets_are_fixed(db):
    from app.domain.errors import Rejected
    order, step, row, who = _scene(db, first=True, config={"payment_days": 10})
    assert row.payment_days == 10
    with pytest.raises(Rejected):
        _do(db, order, step, "terms", payment_days=30)


def _with_prices(db, step, order, price="890.00"):
    """Dem eingefrorenen Modul einen Preis je Artikel vorgeben – wie es der Editor täte."""
    from app.models import Article, OrderLine
    line = db.query(OrderLine).filter(OrderLine.order_id == order.id).first()
    art = db.query(Article).filter(Article.id == line.article_id).first()
    step.config = {**step.config, "prices": [{"article": art.object_id, "price": price}]}
    db.flush()
    return art


def test_module_price_is_fixed_on_the_voucher(db):
    """**Ein vorgegebener Preis steht im Beleg fest** – an der Zeile, in der Ansicht und gegen
    das Verb ``price``. Ohne Vorgabe bleibt alles wie heute."""
    from decimal import Decimal
    from app.domain.errors import Rejected
    from app.services import voucher_head
    order, step, row, who = _scene(db, first=True)
    _with_prices(db, step, order)
    lines = voucher_head.lines_of(db, row)
    assert [ln.price for ln in lines] == [Decimal("890.00")]
    assert [x["fixed_price"] for x in voucher_head.embed_lines(db, row)] == [True]
    with pytest.raises(Rejected) as exc:
        _do(db, order, step, "price", lines=[{"article_id": lines[0].article_id, "price": "100.00"}])
    assert "im Modul vorgegeben" in exc.value.detail
    # Derselbe Preis (die Oberfläche schickt ihn mit, wenn sie den Satz ändert) ist kein Fehler.
    _do(db, order, step, "price", lines=[{"article_id": lines[0].article_id, "price": "890.00"}])


def test_without_a_preset_the_price_is_typed(db):
    from app.services import voucher_head
    order, step, row, who = _scene(db, first=True)
    lines = voucher_head.lines_of(db, row)
    assert [ln.price for ln in lines] == [None]
    assert [x["fixed_price"] for x in voucher_head.embed_lines(db, row)] == [False]
    _do(db, order, step, "price", lines=[{"article_id": lines[0].article_id, "price": "100.00"}])


def test_price_presets_are_checked_strictly():
    """Nur bei einer Einnahme, je Artikel einmal, mit einem Preis; gespeichert normalisiert."""
    from app.domain.errors import Rejected
    from app.domain import modules
    beleg = modules.get("beleg")
    ok = beleg.clean_config({"direction": "in",
                             "prices": [{"article": 100000123, "price": "890,5"}]})
    assert ok["prices"] == [{"article": 100000123, "price": "890.50"}]
    assert modules.Beleg.prices_of(ok) == {100000123: __import__("decimal").Decimal("890.50")}
    assert beleg.clean_config({"direction": "in"})["prices"] == []
    for bad in ({"direction": "out", "prices": [{"article": 1, "price": "1"}]},
                {"direction": "in", "prices": [{"article": 1, "price": "1"},
                                               {"article": 1, "price": "2"}]},
                {"direction": "in", "prices": [{"article": 1, "price": ""}]},
                {"direction": "in", "prices": [{"article": None, "price": "1"}]},
                {"direction": "in", "prices": [{"article": 1, "price": "-5"}]},
                {"direction": "in", "prices": "890"}):
        with pytest.raises(Rejected):
            beleg.clean_config(bad)


def test_the_template_names_this_article_and_the_order_gets_its_number(db):
    """Befund T3 29: im Prozess eines Artikels heisst die Zeile «dieser Artikel» – vor der
    Freigabe hat er keine Nummer; der Auftrag bekommt sie mit der Kopie der Vorlage."""
    from app.domain import modules
    beleg = {"module_type": "beleg", "config": {"direction": "in", "prices": [
        {"article": modules.Beleg.THIS, "price": "120"}]}}
    art = scene.article(db, steps=[beleg])
    order, steps = scene.release(db, art, quantity=1)
    pay = [s for s in steps if s.module_type == "beleg"][0]
    assert modules.Beleg.prices_of(pay.config) == {art.object_id: Decimal("120.00")}
    # Fehlerform: ohne Kopie stünde «self» im Auftrag – kein Preis, still
    assert modules.Beleg.prices_of(beleg["config"]) == {}


# ═══════════════════════════════════════════════════════════════════════════════
# ►► DIE SEITE DER PARTEI
# ═══════════════════════════════════════════════════════════════════════════════

def test_public_page_accepts_only_the_current_offer(db):
    from app.domain import voucher as vo
    from app.services import voucher_docs as docs, voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    old = svc.documents_of(db, row, vo.OFFER_DOC)[-1]
    view = docs.public_view(db, row, old, old.party_id)
    assert view["actions"] == ["agree", "reject"] and view["word"] == "Offerte"
    lines = svc.lines_of(db, row)
    _do(db, order, step, "price", lines=[{"article_id": lines[0].article_id, "price": "300.00"}])
    _do(db, order, step, "ask")
    stale = docs.public_view(db, row, old, old.party_id)
    assert stale["note"]["kind"] == "outdated" and not stale["actions"]
    new = svc.documents_of(db, row, vo.OFFER_DOC)[-1]
    docs.public_act(db, row, new, "agree", new.party_id)
    assert row.stage == vo.AGREED
    after = docs.public_view(db, row, new, new.party_id)
    assert after["stations"][1]["state"] == "active" and not after["actions"]
    _do(db, order, step, "release", kind="confirmation")
    after = docs.public_view(db, row, new, new.party_id)
    assert after["word"] == "Auftragsbestätigung", "Ein alter Link zeigt das neueste Papier."
    # Der Empfänger steht wie im ERP: Firma, darunter genau ein «z. H.».
    paper = voucher_docs.paper_of(db, svc.documents_of(db, row, vo.CONFIRM_DOC)[-1])
    assert "z. H. " in paper
    assert "z. H. z. H." not in paper


def test_the_other_party_sees_the_offer_closed_like_a_storno(db):
    """#1227: Geht der Zuschlag an eine andere Partei, ist der Vorgang für diese zu Ende –
    dieselbe Anzeige wie ein Storno, kein Fortschritt der anderen, keine Handlung."""
    from app.domain import voucher as vo
    from app.services import voucher_docs as docs, voucher as svc
    a, b = _person(db, "Alpha"), _person(db, "Beta")
    order, step, row, _ = _scene(db, first=True, party=a, config={
        "parties": [{"party": a.object_id}, {"party": b.object_id}]})
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    offers = {d.party_id: d for d in svc.documents_of(db, row, vo.OFFER_DOC)}
    assert set(offers) == {a.object_id, b.object_id}
    docs.public_act(db, row, offers[a.object_id], "agree", offers[a.object_id].party_id)
    lost = docs.public_view(db, row, offers[b.object_id], offers[b.object_id].party_id)
    assert lost["note"]["kind"] == "cancelled" and not lost["actions"]
    assert all(s["state"] != "active" for s in lost["stations"]), "Kein Fortschritt der anderen."
    _do(db, order, step, "release", kind="confirmation")
    won = docs.public_view(db, row, svc.documents_of(db, row, vo.CONFIRM_DOC)[-1], svc.documents_of(db, row, vo.CONFIRM_DOC)[-1].party_id)
    assert won["note"] is None and won["stations"][1]["state"] == "active"


def test_public_page_says_when_the_offer_expired(db):
    from app.domain import voucher as vo
    from app.services import voucher_docs as docs, voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    for q in svc.quotes_of(db, row):
        q.sent_on = clock.today() - timedelta(days=40)
    db.flush()
    view = docs.public_view(db, row, svc.documents_of(db, row, vo.OFFER_DOC)[-1], svc.documents_of(db, row, vo.OFFER_DOC)[-1].party_id)
    assert view["note"]["kind"] == "expired" and "agree" not in view["actions"]


# ═══════════════════════════════════════════════════════════════════════════════
# ►► KEINE SACKGASSE
# ═══════════════════════════════════════════════════════════════════════════════

def test_every_state_has_a_next_step_or_is_an_end(db):
    """Die Leiste ist nie leer: jeder Zustand hat eine nächste Handlung (oder «Stornieren»)
    – leer nur bei Erledigt und Storniert ohne offenen Betrag."""
    from app.schemas.voucher import VoucherState
    from app.services import voucher_actions, voucher_view

    def check(order, step, row):
        state = voucher_view.situation(db, row, order=order, step=step)
        allowed = voucher_actions.can(db, row, None)
        # Die Leiste geht so über die API, wie sie gerechnet ist – auch mit Datum.
        assert VoucherState.model_validate(state).date == state.get("date")
        if state["key"] in ("done", "cancelled") and state["primary"] is None:
            return
        assert state["primary"] in allowed or "revoke" in allowed or (
            state["key"] == "sent"), f"Sackgasse: {state}"

    o, s, r, w = _scene(db, first=True)
    check(o, s, r)
    _ready(db, o, s, r)
    check(o, s, r)
    _do(db, o, s, "ask")
    check(o, s, r)
    _do(db, o, s, "agree", party=w.object_id)
    check(o, s, r)
    _do(db, o, s, "bill")
    check(o, s, r)
    _do(db, o, s, "pay", amount="1000.00", method="cash")
    check(o, s, r)
    _do(db, o, s, "revoke")
    check(o, s, r)


# ═══════════════════════════════════════════════════════════════════════════════
# ►► CHROME-TEST (Oktober 2026)
# ═══════════════════════════════════════════════════════════════════════════════

def test_the_offer_button_names_everything_that_is_missing(db):
    """Der Hover nennt ALLES, was fehlt – nicht nur den ersten Punkt.

    Bug-Form: der Satz endet beim ersten Fund (Preis), Fristen und Eigentum fehlen."""
    from app.services import voucher_head
    order, step, row, _who = _scene(db, first=True, config={"ownership": None})
    voucher_head.lines_of(db, row)
    problem = voucher_rules.ask_problem(db, row, step) or ""
    for word in ("Preis", "Lieferbedingung", "Lieferfrist", "Eigentum"):
        assert word in problem, f"«{word}» fehlt im Grund: {problem!r}"
    assert problem.count("\n") >= 3, "Die Gründe stehen nicht untereinander."


def test_documents_name_the_serial_number(db):
    """Jedes Dokument nennt die Seriennummer (Instanznummer) der Stücke einer Position.

    Bug-Form: nur Artikel und Artikelnummer stehen darauf."""
    from app.domain import voucher as vo
    from app.models import Instance, InstanceUnit
    from app.services import voucher as svc
    order, step, row, _who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    numbers = sorted({i.object_id for i in db.query(Instance).join(
        InstanceUnit, InstanceUnit.instance_id == Instance.id).filter(
        InstanceUnit.id.in_(row.unit_ids)).all()})
    assert numbers, "Ohne Stücke gibt es nichts zu prüfen."
    html = voucher_docs.paper_of(db, svc.documents_of(db, row, vo.OFFER_DOC)[0])
    assert "Seriennummer" in html and all(str(n) in html for n in numbers), (
        "Die Offerte nennt die Seriennummer nicht.")


def test_a_quote_names_the_party_as_the_head_does(db):
    """Vor und nach dem Anbieten derselbe Name: Firma zuerst, die Person als «z. H.».

    Bug-Form: vor dem Anbieten «Muster AG», danach «Anna Keller»."""
    from app.services import voucher_view
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    staff = _staff(db)
    seen = voucher_view.embed_data(db, order=order, step=step, viewer=staff)
    quote = seen["quotes"][0]
    assert quote["party_name"].startswith("Muster AG"), quote
    assert quote["party_attn"] == "z. H. Anna Keller", quote


def test_the_export_proof_takes_a_pdf(db):
    """Der Ausfuhrnachweis ist ein Dokument – ein PDF bleibt ein PDF.

    Bug-Formen: (a) ein PDF wird als «kein Bild» abgewiesen; (b) es wird umkodiert;
    (c) der Nachweis steht nicht im Pflichtfeld des Moduls."""
    from app.services import documents, voucher_head
    order, step, row, who = _scene(db, first=True, party=_person(db, country="DE"))
    _ready(db, order, step, row, incoterm="DAP")
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "bill")
    _do(db, order, step, "pay", amount=str(row.amount), method="transfer")
    doc = _file(db, raw=b"%PDF-1.7\n%test\n", mime="application/pdf", filename="v.pdf")
    assert doc.mime == "application/pdf", "(a)"
    assert documents.raw_of(db, doc).startswith(b"%PDF-1.7\n%test\n"), "(b)"
    _do(db, order, step, "export", reference="26CH12345", original=doc.object_id)
    assert voucher_head.is_done(db, row)
    found = documents.field_document(db, order.object_id, "voucher.export", f"step:{step.id}")
    assert found is not None and found.object_id == doc.object_id, "(c)"


# ═══════════════════════════════════════════════════════════════════════════════
# ►► NUMMERN, SPERREN, TORE – die Tiefenanalyse vom Oktober 2026
# ═══════════════════════════════════════════════════════════════════════════════

def _two_sales(db):
    """Ein Auftrag mit ZWEI Einnahme-Modulen hintereinander – dieselbe Partei."""
    from app.models import ProcessStep
    from app.services import release, voucher as svc
    who = _person(db)
    cfg = {"direction": "in", "parties": [{"party": who.object_id}], "ownership": "party"}
    art = _article(db, steps=[{"module_type": "beleg", "config": dict(cfg)},
                              {"module_type": "beleg", "config": dict(cfg)}], capture=False)
    order = release.release(db, lines=[{"article_object_id": art.object_id, "quantity": 2,
                                     "origin": "neu", "units": []}], steps=[], actor_id=None)
    db.flush()
    steps = [s for s in db.query(ProcessStep).filter(ProcessStep.order_id == order.id)
             .order_by(ProcessStep.position).all() if s.module_type == "beleg"]
    return order, steps, [svc.of_step(db, s.id) for s in steps], who


def test_invoice_and_credit_never_share_a_number(db):
    """Rechnung und Gutschrift sind je ein eigenes Dokument mit eigener Nummer
    (MWSTG Art. 26): A stellen, A stornieren (Gutschrift), B stellen → drei Nummern. Jeder Beleg
    zieht seine Nummer mit dem ersten Papier (A -1, B -2 mit ihrer AB), die Gutschrift die nächste.

    Bug-Form: die Gutschrift zählt nicht mit – B bekommt die Nummer der Gutschrift."""
    from app.domain import voucher as vo
    from app.services import voucher_docs as docs, voucher as svc
    order, (sa, sb), (a, b), who = _two_sales(db)
    for step, row in ((sa, a), (sb, b)):
        _ready(db, order, step, row)
        _do(db, order, step, "ask")
        _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, sa, "bill")
    _do(db, order, sa, "revoke")
    _do(db, order, sb, "bill")
    numbers = [a.number, a.credit_number, b.number]
    assert numbers == [f"{order.object_id}-{n}" for n in (1, 3, 2)], numbers
    credit = docs.paper_of(db, svc.documents_of(db, a, vo.CREDIT_DOC)[-1])
    assert a.credit_number in credit, "Die Gutschrift trägt ihre eigene Nummer."
    assert f"{a.number} vom {a.billed_on:%d.%m.%Y}" in credit, (
        "Die Gutschrift nennt die Originalrechnung mit Nummer und Datum.")


def test_a_second_bill_waits_for_the_first_and_is_refused():
    """Zweimal «Rechnung stellen» gleichzeitig ist EINE Rechnung und ein 409 – die zweite
    Sitzung wartet an der Sperre des Belegs (``hold``) und sieht danach die Rechnung.

    Gefahren mit zwei echten Sitzungen; die Szene muss dafür festgeschrieben sein.
    Bug-Form: ohne Sperre prüfen beide denselben alten Stand – zwei Rechnungen."""
    import threading
    import time
    from app.domain.errors import Rejected
    from app.core.database import SessionLocal
    from app.domain import voucher as vo
    from app.models import Order, ProcessStep, Voucher
    from app.services import voucher as svc, voucher_actions
    s = session()
    _house(s)
    order, step, row, _who = _sold(s)
    s.commit()
    oid, sid, vid = order.id, step.id, row.id
    s.close()

    first, second = acting(SessionLocal()), acting(SessionLocal())
    seen: list[object] = []

    def bill(db):
        return voucher_actions.apply(db, order=db.get(Order, oid), step=db.get(ProcessStep, sid),
                         action="bill", payload={})

    def other():
        try:
            bill(second)
            second.commit()
            seen.append("billed")
        except Rejected as exc:
            seen.append(exc.status)
            second.rollback()
        except Exception as exc:                      # noqa: BLE001 – genau das prüfen wir
            seen.append(f"{type(exc).__name__}: {exc}")
            second.rollback()

    try:
        bill(first)
        runner = threading.Thread(target=other)
        runner.start()
        time.sleep(0.5)                               # die zweite wartet jetzt an der Sperre
        first.commit()
        runner.join(timeout=30)
        papers = svc.documents_of(first, first.get(Voucher, vid), vo.INVOICE_DOC)
    finally:
        first.close()
        second.close()
    assert seen == [409], f"Die zweite Rechnung ging durch oder scheiterte anders: {seen}"
    assert len(papers) == 1, f"{len(papers)} Rechnungen stehen am Beleg."


def test_a_racing_reference_is_a_sentence_not_a_crash(db, monkeypatch):
    """Trifft eine gleichzeitige Buchung den Unique-Index der Referenz, kommt ein 409 mit
    Satz – kein ``IntegrityError`` (an der Tür ein 500). Das Rennen wird nachgestellt,
    indem die Vorab-Prüfung nichts sieht."""
    from app.domain.errors import Rejected
    from app.services import voucher as svc, voucher_money
    order, step, row, who = _billed(db)
    _do(db, order, step, "pay", amount="100.00", method="transfer", reference="ZW-1")
    monkeypatch.setattr(voucher_money, "reference_problem", lambda *a, **k: None)
    with pytest.raises(Rejected) as exc:
        _do(db, order, step, "pay", amount="100.00", method="transfer", reference="ZW-1")
    assert exc.value.status == 409 and "ZW-1" in exc.value.detail
    assert svc.balance_of(db, row).paid == Decimal("100.00"), "Die Sitzung bleibt brauchbar."


def test_a_supplier_invoice_over_zero_is_refused(db):
    """«0» ist ein Betrag, kein leeres Feld: eine Lieferantenrechnung über null wird
    abgewiesen, statt still die Zusage zu verrechnen."""
    from app.domain.errors import Rejected
    from app.services import voucher as svc
    order, step, row, who = _scene(db, direction="out", first=True)
    _do(db, order, step, "incoterm", incoterm="EXW")
    _do(db, order, step, "ask")
    _do(db, order, step, "quote", party=who.object_id, amount="427.00", lead_days=5,
        payment_days=30)
    _do(db, order, step, "agree", party=who.object_id)
    with pytest.raises(Rejected) as exc:
        _do(db, order, step, "bill", amount="0", reference="R-0",
            original=_file(db).object_id, vat="normal")
    assert exc.value.status == 400 and "null" in exc.value.detail
    assert not svc.is_billed(row)


def test_a_storno_reaches_every_party_that_got_an_offer(db):
    """Vor der Zusage an mehrere angeboten, dann storniert: jede Partei, die ein Papier
    bekam, bekommt die Stornierung – nicht keine, weil es «den einen» Adressaten nicht gibt."""
    from app.domain import voucher as vo
    from app.services import voucher as svc
    a, b = _person(db, "Alpha"), _person(db, "Beta")
    order, step, row, _ = _scene(db, first=True, party=a, config={
        "parties": [{"party": a.object_id}, {"party": b.object_id}]})
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    _do(db, order, step, "revoke")
    told = sorted(d.party_id for d in svc.documents_of(db, row, vo.STORNO_DOC))
    assert told == sorted([a.object_id, b.object_id]), told


def test_the_qr_bill_names_the_issuer_and_only_complete_addresses(db):
    """Der Zahlteil: der Zahlende nur mit Name, PLZ, Ort und Land; fehlt dem Aussteller
    die Anschrift, nennt der Satz ihn; eine Ausgabe hat keine Überweisung an uns."""
    from app.domain.errors import Rejected
    from app.services import qrbill, voucher_money
    creditor = {"name": "INEXXIO GmbH", "street": "Weg 1", "zip": "9430", "city": "St. M.",
                "country": "CH"}
    half = {"name": "Anna", "street": "Feld 8", "zip": "", "city": "Altstätten",
            "country": "CH"}
    text = qrbill.payload(iban="CH9300762011623852957", creditor=creditor,
                          amount=Decimal("10.00"), currency="CHF", debtor=half, number="1-1")
    assert "Anna" not in text, "Eine halbe Anschrift des Zahlenden steht im Code."
    trouble = qrbill.problem(iban="CH9300762011623852957", currency="CHF",
                             amount=Decimal("10.00"), creditor={**creditor, "city": ""})
    assert trouble and "«INEXXIO GmbH»" in trouble, trouble
    order, step, row, who = _scene(db, direction="out", first=True)
    _do(db, order, step, "incoterm", incoterm="EXW")
    _do(db, order, step, "ask")
    _do(db, order, step, "quote", party=who.object_id, amount="50.00", lead_days=5,
        payment_days=30)
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "bill", amount="50.00", reference="R-9",
        original=_file(db).object_id, party_uid="CHE-111.222.333 MWST", vat="normal")
    with pytest.raises(Rejected) as exc:
        voucher_money.transfer_info(db, row)
    assert exc.value.status == 404, "Eine Lieferantenrechnung zeigt unser Konto."


def test_the_party_cannot_accept_what_we_could_not_confirm(db):
    """Die Lücken gelten für jede Rolle: fehlt UNSERE UID, sieht die Partei auf ihrer Seite
    kein «Annehmen», und die Tür weist sie mit dem Feldnamen ab (400)."""
    from app.domain.errors import Rejected
    from app.domain import voucher as vo
    from app.services import voucher_docs as docs, voucher as svc
    house = _house(db)
    house.vat_number, house.uid_number = None, None
    db.flush()
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    offer = svc.documents_of(db, row, vo.OFFER_DOC)[-1]
    assert "agree" not in docs.public_view(db, row, offer, offer.party_id)["actions"]
    with pytest.raises(Rejected) as exc:
        _do(db, order, step, "agree", actor=docs.party_user(db, offer), party=who.object_id)
    assert exc.value.status == 400 and "UID" in exc.value.detail
    assert row.stage == vo.OFFER


def test_a_refund_the_service_did_not_make_is_not_booked(db):
    """Gelesen wird je Erstattung, wie der Dienst sie führt, mit ihrem Status – gebucht wird
    nur «unterwegs» oder «angekommen» (``BOOKED_REFUNDS``), eine gescheiterte nie."""
    from app.services import stripe_pay

    class _Refund:
        @staticmethod
        def list(**kw):
            class _L:
                def auto_paging_iter(self):
                    return iter([{"id": "re_a", "amount": 500, "status": "failed"},
                                 {"id": "re_b", "amount": 700, "status": "succeeded",
                                  "metadata": {"voucher_id": "7"}}])
            assert kw.get("payment_intent") == "pi_x"
            return _L()

    class _Api:
        Refund = _Refund

    rows = stripe_pay._refunds(_Api, "pi_x", "CHF")
    assert rows == [("pi_x:refund:re_a", Decimal("5.00"), {}, "failed"),
                    ("pi_x:refund:re_b", Decimal("7.00"), {"voucher_id": "7"}, "succeeded")], rows
    assert [r[3] in stripe_pay.BOOKED_REFUNDS for r in rows] == [False, True]


def _queries(db, run) -> int:
    """Wie viele Abfragen ``run`` an die Datenbank schickt."""
    from sqlalchemy import event
    seen = [0]

    def hit(*_a, **_k):
        seen[0] += 1
    conn = db.connection()
    event.listen(conn, "before_cursor_execute", hit)
    try:
        run()
    finally:
        event.remove(conn, "before_cursor_execute", hit)
    return seen[0]


def test_the_card_reads_each_row_once(db):
    """Die Antwort an die Karte liest Angebotsspiegel, Geld-Zeilen, Positionen und Kopf
    einmal (``reading``) – gemessen an einem gestellten Beleg: 68 Abfragen vorher, 21
    danach. Die Grenze hält den Stand fest, mit etwas Luft."""
    from app.services import voucher_view
    order, step, row, who = _billed(db)
    staff = _staff(db)
    db.flush()
    db.expire_all()
    n = _queries(db, lambda: voucher_view.embed_data(db, order=order, step=step, viewer=staff))
    assert n <= 30, f"Die Karte braucht {n} Abfragen."


def test_a_read_that_writes_never_sees_an_old_state(db):
    """Jedes Schreiben verwirft, was der Lesevorgang sich gemerkt hat – auch ein Schreiben
    mitten in ihm."""
    from app.domain import voucher as vo
    from app.models import VoucherQuote
    from app.services import voucher as svc
    order, step, row, who = _scene(db, first=True)
    other = _person(db, "Gamma")
    with svc.reading(db):
        before = len(svc.quotes_of(db, row))
        db.add(VoucherQuote(voucher_id=row.id, party_id=other.object_id, state=vo.ASKED))
        db.flush()
        assert len(svc.quotes_of(db, row)) == before + 1


def test_the_card_gets_its_sums_from_the_server(db):
    """**Geld rechnet der Server** – die Karte zeigt Netto und Total nur an.

    Bug-Form: ``total`` fehlt, und die Karte summiert Gleitkommazahlen selbst."""
    from decimal import Decimal
    from app.services import voucher_view
    order, step, row, _who = _scene(db, first=True)
    _ready(db, order, step, row)
    seen = voucher_view.embed_data(db, order=order, step=step, viewer=_staff(db))
    split = seen["vat_split"]
    assert split and seen["total"] is not None
    assert Decimal(seen["total"]) == sum(Decimal(v["net"]) + Decimal(v["tax"]) for v in split)
    assert Decimal(seen["total"]) == Decimal(seen["net"]) + Decimal(seen["tax"])


def test_a_paper_is_an_ordinary_document_with_one_link_and_one_page(db):
    """Stufe 4b, Senden U20 – **ein Link je Mail**: die Offerte ist ein gewöhnliches Dokument, die
    Mail trägt den Link (``mail_links``) und nennt das Papier als «Betrifft»; dieselbe Seite
    (``/public/document``) zeigt den Vorgang und nimmt an. Bug-Formen: eine zweite Linkart; die
    Seite kennt den Vorgang nicht; ein gesendetes Dokument ohne Beleg bekommt einen Vorgang
    angedichtet."""
    from app.core.actor import act
    from app.domain import voucher as vo
    from app.models import Document, MailLink
    from app.routers import public_documents as page
    from app.services import mail_link, voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _mail(db, order, step, "ask", _staff(db), who.object_id)
    offer = svc.documents_of(db, row, vo.OFFER_DOC)[-1]
    link = db.query(MailLink).filter(MailLink.token == offer.token).one()
    doc = db.query(Document).filter(Document.id == offer.document_id).one()
    assert link.message_id == offer.message_id and mail_link.person(db, link) == who.object_id
    assert mail_link.documents(db, link) == [doc] and offer.party_id == who.object_id
    act(db, "external", None, "link")
    (shown,) = page.view(offer.token, db=db)["documents"]
    assert shown["deal"]["word"] == "Offerte" and shown["deal"]["actions"] == ["agree", "reject"]
    assert "Offerte" in shown["html"]
    page.agree(offer.token, doc.object_id, db=db)
    assert row.stage == vo.AGREED, "Angenommen über dieselbe Seite wie jedes Dokument."
    plain = _plain_link(db, who)
    act(db, "external", None, "link")
    (one,) = page.view(plain, db=db)["documents"]
    assert one.get("deal") is None, "Ein gesendetes Dokument ist kein Vorgang."


def _token(db, msg) -> str:
    """Der Link einer Mail (``mail_links``)."""
    from app.models import MailLink
    return db.query(MailLink.token).filter(MailLink.message_id == msg.id).scalar()


def _send(db, doc, people, staff):
    """**Senden, wie die Eingabe an der Person** – je Empfänger eine Mail mit dem Dokument
    (``communication.create`` mit ``documents``, ``services/sending``)."""
    from app.domain import communication as dc
    from app.schemas.communication import MessageIn
    from app.models import Mailbox
    from app.services import communication, mailbox, sites
    channel = dc.company(sites.find_operator(db).object_id)
    if mailbox.usable(db, channel) is None:     # die Eingabe sendet nur über ein verbundenes Postfach
        db.add(Mailbox(channel=channel, address=f"info+{channel}@example.ch",
                       owner_object_id=staff.object_id, token="x"))
        db.flush()
    return [communication.create(db, MessageIn(channel=channel, to=[p.object_id],
                                               subject=doc.name or doc.art, body="Gerne.",
                                               documents=[doc.object_id]), staff)
            for p in people]


def _plain_link(db, who) -> str:
    """Ein gewöhnliches Dokument, gesendet an ``who`` – ohne Beleg."""
    import uuid
    from app.core.actor import act
    from app.services import documents
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    doc, _ = documents.file(db, raw=b"<p>Hallo</p>" + uuid.uuid4().hex.encode(), filename="h.html",
                            mime="text/html", art="Brief", name="Hallo", source="file", refs=[],
                            actor=staff)
    return _token(db, _send(db, doc, [who], staff)[0])


def test_our_invoice_is_dated_the_day_it_is_issued(db):
    """Änderungsakte F9 – Bug-Form: ein mitgeschicktes Datum stellte unsere Rechnung in eine
    vergangene (vielleicht schon abgerechnete) MWST-Periode."""
    from app.core import clock
    order, step, row, _who = _sold(db)
    _do(db, order, step, "bill", billed_on="01.01.2020")
    db.refresh(row)
    assert row.billed_on == clock.today()


# ═══════════════════════════════════════════════════════════════════════════════
# ►► AUSSTELLEN IST NICHT TEILEN
# ═══════════════════════════════════════════════════════════════════════════════

def _share(db, paper, *people):
    """Ein Papier über «Senden» weitergeben – eine Mail an der Person mit dem Dokument."""
    from app.core.actor import act
    from app.models import Document
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    doc = db.query(Document).filter(Document.id == paper.document_id).one()
    return _send(db, doc, people, staff)


def test_a_reminder_sent_again_is_not_the_next_stage(db):
    """Bug-Form: eine Mahnung, über «Senden» noch einmal hinaus, zählte als zweite Mahnung –
    die Mahnstufe sprang."""
    from app.services import voucher as svc
    order, step, row, who = _billed(db)
    row.due_on = clock.today() - timedelta(days=15)
    db.flush()
    _do(db, order, step, "remind")
    _share(db, svc.reminders(db, row)[0], who)
    assert [d.level for d in svc.reminders(db, row)] == [1]


def test_an_offer_sent_again_stays_the_current_one(db):
    """Bug-Form: dieselbe Offerte, über «Senden» noch einmal an die Partei, machte ihren ersten
    Link zu «Diese Fassung ist nicht mehr gültig»."""
    from app.domain import voucher as vo
    from app.services import voucher_docs as docs, voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    offer = svc.documents_of(db, row, vo.OFFER_DOC)[-1]
    _share(db, offer, who)
    view = docs.public_view(db, row, offer, who.object_id)
    assert view["note"] is None and view["actions"] == ["agree", "reject"]
    assert len(svc.documents_of(db, row, vo.OFFER_DOC)) == 1


def _shared_offer(db):
    """Eine Offerte an ``who``, über «Senden» auch an eine Dritte (die Treuhänderin)."""
    from app.domain import voucher as vo
    from app.services import voucher as svc
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    _do(db, order, step, "ask")
    offer = svc.documents_of(db, row, vo.OFFER_DOC)[-1]
    token = _token(db, _share(db, offer, _person(db, "Treuhand Muster"))[0])
    return order, step, row, who, token, offer


def test_who_gets_a_paper_shared_cannot_agree_for_the_party(db):
    """Senden U20: zustimmen und ablehnen nur die Partei des Papiers (``facts.party``), nicht wer
    den Link hat. Bug-Form: wer ein Papier über «Senden» bekam, wurde Partei – er sah «Annehmen»
    und konnte für die Partei annehmen."""
    from app.core.actor import act
    from app.domain import voucher as vo
    from app.domain.errors import Conflict
    from app.models import Document
    from app.routers import public_documents as page
    _order, _step, row, _who, token, offer = _shared_offer(db)
    nr = db.query(Document.object_id).filter(Document.id == offer.document_id).scalar()
    act(db, "external", None, "link")
    (shown,) = page.view(token, db=db)["documents"]
    assert "Offerte" in shown["html"] and shown["deal"]["actions"] == [], "Kein Annehmen für Dritte."
    with pytest.raises(Conflict):
        page.agree(token, nr, db=db)
    assert row.stage == vo.OFFER


def test_who_gets_a_paper_shared_is_not_told_of_the_storno(db):
    """Bug-Form: die Dritte, der eine Offerte über «Senden» gezeigt wurde, bekam die
    Stornierung wie eine Partei (``voucher_billing._told``)."""
    from app.domain import voucher as vo
    from app.services import voucher as svc
    order, step, row, who, _t, _o = _shared_offer(db)
    _do(db, order, step, "revoke")
    told = [d.party_id for d in svc.documents_of(db, row, vo.STORNO_DOC)]
    assert told == [who.object_id], told


def test_a_supplier_abroad_bills_without_swiss_vat(db):
    """B31: abgeschrieben wird die Rechnung des Lieferanten – sein Sitz entscheidet, nicht unsere
    Adresse. Ein Lieferant in Deutschland stellt keine Schweizer MWST; die Sätze unseres
    Verkaufs (Export, Reverse Charge) gehören nicht auf seine Rechnung.

    Bug-Form: angeboten wird der ganze Katalog, vorbelegt der Normalsatz – 8.1 % zu viel."""
    from app.domain.errors import Invalid
    from app.services import voucher_view
    supplier = scene.party(db, "Xometry", form="GmbH", country="DE")
    order, step, row, who = _scene(db, direction="out", first=True, party=supplier)
    _do(db, order, step, "incoterm", incoterm="EXW")
    _do(db, order, step, "ask")
    _do(db, order, step, "quote", party=who.object_id, amount="100.00", lead_days=5,
        payment_days=30, reference="XO-1", link="https://example.test/o/1")
    _do(db, order, step, "agree", party=who.object_id)
    seen = voucher_view.embed_data(db, order=order, step=step, viewer=None)
    assert [r["key"] for r in seen["vat_rates"]] == ["none"] and seen["vat_rate"] == "none"
    with pytest.raises(Invalid) as exc:
        _do(db, order, step, "bill", amount="100.00", reference="R-1",
            original=_file(db).object_id, vat="normal")
    assert exc.value.field == "vat"
    _do(db, order, step, "bill", amount="100.00", reference="R-1", original=_file(db).object_id)
    assert row.vat and row.vat[0]["tax"] == "0.00"


def test_a_swiss_supplier_may_bill_without_vat_but_ours_never():
    """«Ohne MWST» gibt es nur auf der Rechnung eines Lieferanten (unter der Umsatzgrenze),
    nie auf unserer."""
    from app.domain import voucher as vo
    assert vo.purchase_vat_choices("CH") == ("normal", "reduced", "lodging", "none")
    for country in ("CH", "DE"):
        for service in (True, False):
            assert "none" not in vo.vat_choices(service=service, delivery_country=country,
                                                seat_country=country)


def test_a_gift_line_stands_on_the_paper_with_its_customs_facts(db):
    """B53: eine Position mit Preis 0 (Geschenk) steht auf dem Papier – Artikel, Menge,
    Seriennummer; bei einer Ausfuhr dazu Zolltarif, Ursprung, Gewicht. Weg bleibt nur der
    Teilbetrag null (die Position steht auf einer anderen Rechnung).

    Bug-Form: jede Position mit Betrag null fällt weg – die Offerte ist leer."""
    from app.domain import voucher as vo
    from app.services import voucher as svc
    monika = scene.party(db, "Privat", country="AT", firm=False)
    order, step, row, who = _scene(db, first=True, party=monika)
    _ready(db, order, step, row, price="0.00")
    paper = voucher_docs.build(db, row=row, kind=vo.OFFER_DOC, party=who.object_id)
    assert len(paper.lines) == 1 and paper.lines[0].amount.startswith("0.00")
    assert "Zolltarif 8482.10" in paper.lines[0].sub and "Ursprung CH" in paper.lines[0].sub
    line = svc.lines_of(db, row)[0]
    _do(db, order, step, "price", lines=[{"article_id": line.article_id, "price": "10.00", "part": "0.00"}])
    paper = voucher_docs.build(db, row=row, kind=vo.OFFER_DOC, party=who.object_id)
    assert paper.lines == [], "Ein Teilbetrag null steht auf einer anderen Rechnung."


def _papers(db, row):
    from app.services import voucher as svc
    return [p.kind for p in svc.documents_of(db, row)]


def test_a_voucher_over_zero_in_the_country_closes_without_an_invoice(db):
    """T3 Nr. 34 (Garantie, Ersatz, Muster im Inland): eine Rechnung über null ist eine Rechnung
    wie jede andere – dasselbe Wort, dieselbe Handlung –, aber im Inland entsteht kein Papier und
    keine Nummer; danach ist der Beleg erledigt (Saldo null).

    Bug-Form: «Rechnung stellen» über null steht gesperrt da, und der Beleg hängt für immer –
    oder es ginge eine Rechnung über null hinaus bzw. sie verbrauchte eine Rechnungsnummer."""
    from app.domain import voucher as vo
    from app.services import voucher_actions, voucher_head, voucher_view
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row, price="0.00")
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "release", kind=vo.CONFIRM_DOC)   # die AB steht zuerst an
    number = row.number   # die Nummer des Belegs kam mit dem ersten Papier (der AB)
    assert "bill" in voucher_actions.can(db, row, None)
    state = voucher_view.situation(db, row, order=order, step=step)
    word = vo.charge_word(collects=True, minus=False)
    assert state["ours"] and state["primary"] == "bill" and word in state["text"]
    assert voucher_view.embed_data(db, order=order, step=step)["charge_word"] == word
    _do(db, order, step, "bill")
    assert row.stage == vo.BILLED and row.amount == 0 and row.number == number, \
        "Über null im Inland wird keine weitere Nummer verbraucht."
    assert row.due_on is None, "Über null ist nichts fällig."
    assert voucher_head.is_done(db, row)
    assert not [d for d in _papers(db, row) if d == vo.INVOICE_DOC], "Keine Rechnung über null."


def test_a_voucher_over_zero_abroad_needs_a_customs_value_and_issues_a_proforma(db):
    """T3 Nr. 34: Ware ohne Preis ins Ausland – der Zoll braucht einen Wert. Ohne «Wert für den
    Zoll» keine Anfrage; mit ihm geht das gewöhnliche Rechnungspapier hinaus, das sich
    «Proforma-Rechnung» nennt (Rechnungsbetrag null, unten der Wert für Zollzwecke, keine
    Zahlungsfrist, kein Einzahlungsschein), und erledigt ist der Beleg erst mit dem
    Ausfuhrnachweis.

    Bug-Form: eine Ausfuhr über null ginge ohne Zollwert hinaus, oder als «Rechnung» mit
    Zahlungsfrist und Total 0.00."""
    from app.domain import voucher as vo
    from app.domain.errors import Invalid
    from app.services import voucher as svc, voucher_docs, voucher_head, voucher_view
    order, step, row, who = _scene(db, first=True, party=_person(db, country="DE"))
    _ready(db, order, step, row, price="0.00")
    with pytest.raises(Invalid) as exc:
        _do(db, order, step, "ask")
    assert vo.CUSTOMS_LABEL in str(exc.value)
    line = svc.lines_of(db, row)[0]
    _do(db, order, step, "price", lines=[{"article_id": line.article_id, "price": "0.00", "customs_value": "150.00"}])
    _do(db, order, step, "ask")
    _do(db, order, step, "agree", party=who.object_id)
    _do(db, order, step, "release", kind=vo.CONFIRM_DOC)
    _do(db, order, step, "bill")
    assert row.stage == vo.BILLED and row.amount == 0 and row.number
    assert _papers(db, row).count(vo.INVOICE_DOC) == 1
    paper = voucher_docs.build(db, row=row, kind=vo.INVOICE_DOC, party=who.object_id)
    assert paper.word == vo.PROFORMA_WORD
    assert any(vo.CUSTOMS_LABEL in (ln.sub or "") for ln in paper.lines)
    assert vo.FREE_NOTE in paper.notes
    qty = svc.lines_of(db, row)[0].quantity
    assert paper.total_label == vo.PROFORMA_TOTAL and paper.total.startswith(f"{150 * qty:.2f}")
    assert [k for k, _v in paper.sums] == [vo.PROFORMA_DUE] and paper.sums[0][1].startswith("0.00")
    assert not any(k == "Zahlungsfrist" for k, _v in paper.terms)
    assert paper.payslip is None
    from app.models import Document
    sent = svc.documents_of(db, row, vo.INVOICE_DOC)[0]
    mail = voucher_docs.letter(db, row=row, paper=db.get(Document, sent.document_id))
    assert mail is not None and mail.subject.startswith("Ihre Proforma-Rechnung")
    docs = voucher_view.embed_data(db, order=order, step=step)["documents"]
    assert [d["label"] for d in docs if d["kind"] == vo.INVOICE_DOC] == [vo.PROFORMA_WORD]
    assert not voucher_head.is_done(db, row), "Erledigt erst mit dem Ausfuhrnachweis."
    _do(db, order, step, "export", reference="26CH12345", original=_file(db).object_id)
    assert voucher_head.is_done(db, row)


def test_only_a_free_line_abroad_asks_for_a_customs_value(db):
    """T3 Nr. 34: «Wert für den Zoll» fragt nur eine Warenzeile über null, die ins Ausland geht –
    eine Zeile mit Preis hat ihren Wert schon, im Inland braucht es keinen.

    Bug-Form: jede Exportzeile verlangte einen Zollwert, oder eine Inlandzeile über null."""
    from app.services import voucher_head
    for country, price, needs in (("DE", "0.00", True), ("DE", "100.00", False),
                                  ("CH", "0.00", False)):
        order, step, row, who = _scene(db, first=True, party=_person(db, country=country))
        _ready(db, order, step, row, price=price)
        line = voucher_head.embed_lines(db, row)[0]
        assert line["needs_customs"] is needs, (country, price)
