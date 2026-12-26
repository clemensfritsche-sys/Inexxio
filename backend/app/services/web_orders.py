"""►►► **Die Bestellung auf der Website – vom Zettel zum Auftrag** (Produkte, Stufe 2). ◄◄◄

* **«Bestellen» schreibt einen Zettel** (``start``): Teil, Menge, Preis und Versand, eingefroren – kein Auftrag, kein Griff,
  keine Personendaten. Name, Adresse und Referenz tippt der Kunde ins Zahlfeld.
* **Der Auftrag entsteht mit der Zahlung, genau einer** (``fulfil``, Sperre am Zettel): Person, Auftrag, Position, Griff,
  Zahlung mit Quittung und Mail 1 in einem Zug. Drei rufen dieselbe Funktion: der Webhook, die Rückkehr auf die Seite und
  der Takt (``catch_up``).
* **Bezahlt heisst immer: es gibt einen Auftrag** – auch wenn das letzte Stück eben wegging (rote Aufgabe). Nur ein Fehler
  rollt alles zurück; dann versuchen es Dienst und Takt noch einmal.
* **Die Papiere tragen, was der Kunde tippte** (``typed``, gelesen von ``money.billing``) – ein bestehender Datensatz
  ändert sich dadurch nie.
* **Seine Seite** (``view``) öffnet der Schlüssel des Zettels; stornieren kann er, bis das Stück gescannt ist (``cancel``).
  Das Geld gibt ein Mensch zurück («Mit Karte erstatten»).
"""

from __future__ import annotations

import secrets
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading, report
from ..domain import communication as dc
from ..domain import currency as cur
from ..domain import money, tongue
from ..domain.errors import Conflict, NotFound, Rejected
from ..domain.tongue import say
from ..domain.words import SEP
from ..models import Address, Document, Order, UserProfile, WebOrder
from ..schemas.money import LineIn
from . import address_book, articles, finish, legal, mail_layout, mail_link, objects, orders, payments, people, pieces, sales, shop
from . import money as beleg

SYSTEM = orders.System()
#: So lange fragt der Takt nach einer Bezahlung, deren Geld noch unterwegs ist.
WAIT_DAYS = 14


# ─── Der Zettel ───────────────────────────────────────────────────────────────────────────────────────

def total(note: WebOrder) -> Decimal:
    return note.price * note.quantity + note.shipping


def of_order(db: Session, order: Order) -> Optional[WebOrder]:
    """Der Bestellzettel hinter einem Auftrag (im Lesedurchgang alle erwarteten zusammen)."""
    return reading.one("order", "web", order.id, lambda ids: {
        n.order_id: n for n in db.query(WebOrder).filter(WebOrder.order_id.in_(ids))})


def by_token(db: Session, token: str) -> WebOrder:
    note = db.query(WebOrder).filter(WebOrder.token == token).first() if token and len(token) <= 64 else None
    if note is None:
        raise NotFound("Diese Bestellung gibt es nicht.")
    return note


def page_url(note: WebOrder) -> str:
    """«Ihre Bestellung» auf der Website, in der Sprache der Bestellung."""
    from . import inquiry, sites
    return f"{sites.website_url()}{inquiry.words(note.language)['pages']['order']}?t={note.token}"


def start(db: Session, *, article: int, count: int, pickup: bool, lang: str, expected: Decimal,
          before: Optional[str] = None, device: Optional[str] = None) -> tuple[WebOrder, dict[str, str]]:
    """►► **«Bestellen»**: geprüft, geschrieben, Zahlfeld geöffnet. ◄◄ ``expected`` ist das Total, das der Kunde sah – stimmt
    es nicht mehr, sagt ein Satz das neue; ``before`` ist sein voriger Zettel: dessen Zahlfeld geht zu. ``device`` ist das
    Gerät, dessen Schild er scannte («Nummer-Code»); passt beides nicht zusammen, bestellt er einfach ohne Gerät."""
    from . import device as devices
    from . import stripe_pay
    unit = devices.match_ref(db, device)
    seller, found, row, cost = shop.assert_open(db, article, count, pickup)
    note = WebOrder(token=secrets.token_urlsafe(24), article_object_id=article, company_object_id=seller.object_id,
                    device_object_id=unit.object_id if unit is not None else None, quantity=count, price=row.price_from, shipping=cost, pickup=pickup, language=tongue.of(lang))
    if total(note) != expected:
        raise Conflict(f"Der Preis ist neu: CHF {cur.shown(total(note), 'CHF')}.", code="price")
    terms = legal.document_of(db, seller, legal.AGB)
    note.terms_object_id = terms.object_id if terms is not None else None
    db.add(note)
    db.flush()
    if before:
        close(db, db.query(WebOrder).filter(WebOrder.token == before, WebOrder.order_id.is_(None)).all())
    note.session_id, out = stripe_pay.shop_checkout(note, name=name_of(db, note), back=f"{page_url(note)}&danke=1")
    db.flush()
    return note, out


def name_of(db: Session, note: WebOrder) -> str:
    """Wie das Teil in der Sprache der Bestellung heisst."""
    found = articles.get(db, note.article_object_id)
    row, name = sales.of(db, found), articles.name_of(db, found)
    said = sales.translation(name, row, note.language) if row is not None else None
    return said["name"] if said else name


def close(db: Session, notes: list[WebOrder]) -> None:
    """Zahlfelder schliessen, in denen niemand mehr bezahlen soll."""
    from . import stripe_pay
    for note in notes:
        if note.session_id:
            stripe_pay.close(note.session_id)


# ─── Bezahlt ──────────────────────────────────────────────────────────────────────────────────────────

def _line(value: Any, most: int) -> str:
    """Eine getippte Angabe in einer Zeile, ohne Steuerzeichen."""
    return " ".join(dc.without_controls(str(value or "")).split())[:most]


def _address(raw: Any) -> dict[str, str]:
    raw = raw or {}
    return {"street1": _line(raw.get("line1"), 200), "street2": _line(raw.get("line2"), 200),
            "zip": _line(raw.get("postal_code"), 20), "city": _line(raw.get("city"), 100),
            "country": _line(raw.get("country"), 2).upper() or "CH"}


def buyer_of(session: dict[str, Any], pickup: bool) -> dict[str, Any]:
    """Was der Kunde ins Zahlfeld tippte, in unserer Form."""
    who = session.get("customer_details") or {}
    fields = {f.get("key"): (f.get("text") or {}).get("value") for f in session.get("custom_fields") or []}
    ship = (session.get("collected_information") or {}).get("shipping_details") or session.get("shipping_details") or {}
    billing = _address(who.get("address"))
    out = {"name": _line(who.get("name") or ship.get("name"), 200), "email": people.normalize_email(who.get("email")),
           "phone": _line(who.get("phone"), 50), "company": _line(fields.get("company"), 200),
           "reference": _line(fields.get("reference"), 60), "billing": billing}
    if not pickup and ship.get("address"):
        out["delivery"] = {"name": _line(ship.get("name"), 200), **_address(ship["address"])}
    return out


def _lines(a: dict[str, str]) -> list[str]:
    return address_book.lines(Address(street1=a["street1"], street2=a["street2"], zip=a["zip"], city=a["city"],
                                      country=a["country"]))


def typed(db: Session, order: Order) -> Optional[dict[str, Any]]:
    """►► **Der Leistungsempfänger, wie der Kunde ihn beim Bestellen tippte** – nur an einem Auftrag der Website. ◄◄ Abgeholt
    wird bei uns: der Ort der Lieferung ist die Schweiz."""
    note = of_order(db, order)
    if note is None or not note.buyer:
        return None
    b = note.buyer
    billing, delivery = b["billing"], b.get("delivery") or b["billing"]
    to = _lines(delivery)
    other = (b.get("delivery") or {}).get("name")
    if other and other != b["name"]:
        to = [other, *to]
    names = [b["company"], f"{people.ATTENTION}{b['name']}"] if b["company"] and b["name"] else [b["company"] or b["name"]]
    return {"lines": names, "name": b["company"] or b["name"], "address": _lines(billing), "street": billing["street1"],
            "zip": billing["zip"], "city": billing["city"], "country": billing["country"],
            "delivery_country": "CH" if note.pickup else delivery["country"], "delivery_zip": delivery["zip"],
            "delivery_address": to, "business": bool(b["company"]), "uid": None}


def paid(db: Session, session: dict[str, Any]) -> str:
    """►► **Der Dienst meldet eine bezahlte Bestellung** – ``booked`` · ``known`` · ``unknown`` (kein Zettel von uns) ·
    ``UNBOOKED`` (nicht geklappt: der Dienst stellt noch einmal zu, der Takt holt nach). ◄◄"""
    from . import stripe_pay
    raw = str((session.get("metadata") or {}).get("web_order") or "")
    note = db.get(WebOrder, int(raw)) if raw.isdigit() else None
    if note is None:
        report.error(f"Zahlungsdienst: bezahlte Bestellung {session.get('id')} gehört zu keinem Zettel")
        return "unknown"
    try:
        with db.begin_nested():
            return "booked" if fulfil(db, note, session) else "known"
    except Rejected as exc:
        report.error(f"Website: bezahlte Bestellung {note.id} ergab keinen Auftrag – {exc.detail}")
        return stripe_pay.UNBOOKED


def fulfil(db: Session, note: WebOrder, session: dict[str, Any]) -> bool:
    """►►► **Aus dem bezahlten Zettel wird der Auftrag** – genau einer, in einem Zug. ``False``: es gab ihn schon. ◄◄◄"""
    db.refresh(note, with_for_update=True)
    if note.order_id is not None:
        return False
    amount = Decimal(int(session.get("amount_total") or 0)) / 100
    reference = str(session.get("payment_intent") or session.get("id") or "")
    if amount != total(note) or str(session.get("currency") or "").upper() != "CHF":
        raise Conflict(f"bezahlt sind {amount} {session.get('currency')}, bestellt CHF {total(note)}")
    note.buyer = buyer_of(session, note.pickup)
    who = _person(db, note)
    order = _order(db, note, who)
    held = _grip(db, note, order)
    voucher = beleg.voucher_of(db, order)
    event = payments.record(db, None, voucher, day=clock.today(), amount=amount, method=money.ONLINE,
                            reference=reference, source=payments.STRIPE)
    receipt = db.get(Document, event.document_id) if event.document_id else None
    _confirm(db, note, order, receipt, short=held < note.quantity)
    if held < note.quantity:
        report.warn(f"Website: Auftrag {objects.obj_nr(order.object_id)} ist bezahlt, aber es fehlt ein Stück – Kunden anrufen")
    _close_sold_out(db, note)
    return True


def _person(db: Session, note: WebOrder) -> UserProfile:
    """Die Person zu dieser E-Mail; nur eine neue bekommt die getippte Adresse ins Adressbuch."""
    b = note.buyer or {}
    known = people.by_email(db, b["email"]) is not None
    who = people.ensure(db, b["email"], b["name"], b["phone"], language=note.language)
    if not known:
        try:
            with db.begin_nested():
                address_book.add(db, who, {**b["billing"], "is_default_billing": True})
                if b.get("delivery"):
                    address_book.add(db, who, {k: v for k, v in b["delivery"].items() if k != "name"}
                                     | {"is_default_delivery": True})
        except Rejected as exc:
            report.info(f"Website: Adresse der neuen Person {who.object_id} nicht übernommen – {exc.detail}")
    return who


def _order(db: Session, note: WebOrder, who: UserProfile) -> Order:
    """Der Auftrag mit seinen Positionen – Preis inkl. MWST wie auf der Website, auf dem Beleg netto."""
    from . import sites
    seller = sites.require_own(db, note.company_object_id)
    name = name_of(db, note)
    order = orders.create(db, SYSTEM, {
        "template": seller.shop_template_object_id, "party": who.object_id, "company": note.company_object_id,
        "title": f"Website{SEP}{articles.name_of(db, articles.get(db, note.article_object_id))}"[:200],
        "due": shop.ready_on(db, note.company_object_id, clock.today())})
    note.order_id = order.id
    db.flush()
    voucher = beleg.voucher_of(db, order, create=True)
    voucher.language, voucher.currency, voucher.ownership = note.language, "CHF", "party"
    rate = 1 + money.rate_of("normal", clock.today()) / 100
    each = cur.round_to(note.price / rate, "CHF")
    beleg.add_line(db, order.object_id, LineIn(
        kind="goods", text=_text(note, name), quantity=str(note.quantity),
        price=str(each), article=note.article_object_id))
    if note.shipping:
        # Der Versand trägt die Rundung: so ergibt die Rechnung genau, was bezahlt ist.
        rest = cur.round_to(total(note) / rate, "CHF") - each * note.quantity
        with tongue.speaking(note.language):
            beleg.add_line(db, order.object_id, LineIn(kind="goods", text=say("Versand"), quantity="1", price=str(rest)))
    return order


def _text(note: WebOrder, name: str) -> str:
    """Die Position auf jedem Papier: Name, Artikelnummer und, wenn er vom Schild kam, für welches Gerät."""
    text = f"{name}, {objects.obj_nr(note.article_object_id)}"
    if note.device_object_id is None:
        return text
    with tongue.speaking(note.language):
        return text + ", " + say("für Gerät {nr}", nr=objects.obj_nr(note.device_object_id))


def _grip(db: Session, note: WebOrder, order: Order) -> int:
    """Die Stücke greifen – so viele, wie noch frei sind; was fehlt, sagt die Aufgabe."""
    locks.xact(db, locks.PIECE, note.article_object_id)
    held = 0
    for piece in shop.free(db, note.article_object_id)[:note.quantity]:
        try:
            with db.begin_nested():
                pieces.grip(db, SYSTEM, order, piece)
            held += 1
        except Rejected as exc:
            report.info(f"Website: Stück {piece.object_id} liess sich nicht greifen – {exc.detail}")
    return held


def _close_sold_out(db: Session, note: WebOrder) -> None:
    """Offene Zahlfelder schliessen, für die der Bestand nicht mehr reicht: der Zweite soll nicht vergeblich bezahlen."""
    left = len(shop.free(db, note.article_object_id))
    since = clock.utcnow() - timedelta(minutes=40)
    close(db, [n for n in db.query(WebOrder).filter(
        WebOrder.article_object_id == note.article_object_id, WebOrder.order_id.is_(None), WebOrder.id != note.id,
        WebOrder.created_at > since) if n.quantity > left])


# ─── Die Mails ────────────────────────────────────────────────────────────────────────────────────────

def mail_button(note: WebOrder, lang: str) -> mail_layout.Extra:
    """Der eine Knopf jeder Mail zur Bestellung: seine Seite."""
    with tongue.speaking(lang):
        return mail_layout.Extra(action=mail_layout.Action(title="", text="", label=say("Bestellung ansehen"), url=page_url(note)))


def send(db: Session, note: WebOrder, order: Order, *, subject: str, lead: list[str], papers: list[Document],
         author: Optional[UserProfile] = None) -> None:
    """►► **Eine Mail zur Bestellung** – in ihrer Sprache, mit dem Knopf zur Seite; die Papiere öffnet er dort. ◄◄ Ohne
    verbundenes Postfach geht keine: eine Mail, die nie hinausgeht, stünde als Lüge im Verlauf."""
    from . import inquiry, mailbox, outbox
    channel = dc.company(order.company_object_id)
    if mailbox.usable(db, channel) is None:
        report.warn(f"Website: keine Mail zum Auftrag {objects.obj_nr(order.object_id)} – das Postfach ist nicht verbunden")
        return
    msg = outbox.deliver(db, channel=channel, to=[order.party_object_id], subject=subject, lang=note.language, author=author,
                         lead="\n\n".join([inquiry.hello((note.buyer or {}).get("name", ""), note.language), *lead]),
                         about=[order.object_id, *(d.object_id for d in papers)], extra=mail_button(note, note.language))
    if papers:
        mail_link.attach(db, msg, mail_link.new_token())


def _confirm(db: Session, note: WebOrder, order: Order, receipt: Optional[Document], *, short: bool) -> None:
    """Mail 1: die Bestätigung mit Quittung – scheitert sie, bleibt die Bestellung."""
    with tongue.speaking(note.language):
        nr = objects.obj_nr(order.object_id)
        rows = [f"{note.quantity} × {name_of(db, note)}: CHF {cur.shown(note.price * note.quantity, 'CHF')}"]
        if note.shipping:
            rows.append(say("Versand") + f": CHF {cur.shown(note.shipping, 'CHF')}")
        rows.append(say("Bezahlt, inkl. MWST: CHF {amount}", amount=cur.shown(total(note), "CHF")))
        when = clock.written(order.due, note.language)
        if short:
            then = say("Das letzte Stück ging gerade weg. Wir melden uns so rasch wie möglich bei Ihnen.")
        elif note.pickup:
            then = say("Die Ware liegt spätestens am {day} für Sie bereit. Wir schreiben Ihnen, sobald es so weit ist.", day=when)
        else:
            then = say("Die Ware geht spätestens am {day} hinaus.", day=when)
        lead = [say("vielen Dank für Ihre Bestellung {nr}.", nr=nr), "\n".join(rows), then,
                say("Es gelten unsere AGB: {url}", url=legal.page_url(legal.AGB))]
        subject = say("Bestellung {nr}", nr=nr)
    try:
        with db.begin_nested():
            send(db, note, order, subject=subject, lead=lead, papers=[receipt] if receipt is not None else [])
    except Exception as exc:  # noqa: BLE001 – der Auftrag steht, die Mail darf ihn nicht zurückrollen
        report.error(f"Website: Bestätigung zum Auftrag {nr} nicht angelegt – {exc!r}")


# ─── Die Seite des Kunden ─────────────────────────────────────────────────────────────────────────────

def state_of(db: Session, note: WebOrder, order: Optional[Order]) -> str:
    """``open`` (nicht bezahlt) · ``ordered`` · ``ready`` · ``shipped`` · ``picked`` · ``cancelled``."""
    from . import shipping
    if order is None:
        return "open"
    if beleg.cancellation_of(db, beleg.voucher_of(db, order)) is not None:
        return "cancelled"
    if finish.went_out(db, order):
        return "picked" if note.pickup else "shipped"
    return "ready" if shipping.last_event(db, shipping.READY, order) is not None else "ordered"


def _papers(db: Session, order: Order) -> list[dict[str, str]]:
    """Die Papiere der Mails zu dieser Bestellung, je mit ihrer Seite ohne Anmeldung."""
    return [{"word": say(d.art), "number": objects.obj_nr(d.object_id), "url": mail_link.url(token, tongue.current())}
            for token, d in mail_link.papers_about(db, order.object_id, order.party_object_id)]


def view(db: Session, note: WebOrder) -> dict[str, Any]:
    from . import shipping
    order = db.get(Order, note.order_id) if note.order_id is not None else None
    state = state_of(db, note, order)
    out = {"state": state, "name": name_of(db, note), "article": note.article_object_id, "count": note.quantity,
           "price": note.price, "shipping": note.shipping, "total": total(note), "pickup": note.pickup, "number": None,
           "day": None, "short": False, "tracking": None, "tracking_url": None, "may_cancel": False, "papers": []}
    if order is None:
        return out
    gone = shipping.last_event(db, shipping.SHIPPED, order)
    tracking = (gone.payload or {}).get("tracking") if gone is not None else None
    with tongue.speaking(note.language):
        papers = _papers(db, order)
    return {**out, "number": objects.obj_nr(order.object_id), "day": order.due if state == "ordered" else None,
            "short": state == "ordered" and len(pieces.of_order(db, order)) < note.quantity, "tracking": tracking,
            "tracking_url": shipping.tracking_url(tracking) if tracking else None,
            "may_cancel": state in ("ordered", "ready"), "papers": papers}


def arrive(db: Session, note: WebOrder) -> str:
    """►► **Zurück vom Zahlfeld**: wie steht die Bezahlung? ◄◄ ``paid``: der Auftrag steht jetzt sicher;
    ``pending``: das Geld ist unterwegs; ``open``: nicht bezahlt."""
    from . import stripe_pay
    if note.order_id is not None:
        return "paid"
    if not note.session_id:
        return "open"
    session = stripe_pay.shop_session(note.session_id)
    if session.get("status") == "complete" and session.get("payment_status") == "paid":
        return "paid" if paid(db, session) != stripe_pay.UNBOOKED else "pending"
    return "pending" if session.get("status") == "complete" else "open"


def cancel(db: Session, note: WebOrder) -> None:
    """►►► **Der Kunde storniert** – bis das Stück gescannt ist, ohne Gebühr. ◄◄◄ Das Stück ist sofort wieder frei; das Geld
    gibt ein Mensch zurück (Aufgabe «Zu viel bezahlt klären», ein Klick)."""
    from . import credits
    order = db.get(Order, note.order_id) if note.order_id is not None else None
    if order is None:
        raise NotFound("Diese Bestellung gibt es nicht.")
    beleg.lock(db, order)
    state = state_of(db, note, order)
    if state == "cancelled":
        return
    if state not in ("ordered", "ready"):
        raise Conflict("Ihre Bestellung ist schon unterwegs und lässt sich nicht mehr stornieren.", code="shipped")
    for piece in pieces.of_order(db, order):
        pieces.let_go(db, SYSTEM, order, piece)
    credits.cancel(db, None, order.object_id, SimpleNamespace(reason="Auf der Website storniert", fee=None))
    with tongue.speaking(note.language):
        nr = objects.obj_nr(order.object_id)
        subject = say("Storniert – Bestellung {nr}", nr=nr)
        lead = [say("Ihre Bestellung {nr} ist storniert.", nr=nr),
                say("Wir erstatten CHF {amount} auf demselben Weg, wie Sie bezahlt haben.", amount=cur.shown(total(note), "CHF"))]
    send(db, note, order, subject=subject, lead=lead, papers=[])


# ─── Der Takt ─────────────────────────────────────────────────────────────────────────────────────────

def waiting(db: Session) -> list[int]:
    """Die Zettel, deren Bezahlung noch offen sein kann."""
    now = clock.utcnow()
    return [i for (i,) in db.query(WebOrder.id).filter(
        WebOrder.order_id.is_(None), WebOrder.session_id.isnot(None), WebOrder.created_at < now - timedelta(minutes=2),
        WebOrder.created_at > now - timedelta(days=WAIT_DAYS)).order_by(WebOrder.id)]


def catch_up(db: Session, note_id: int) -> bool:
    """Eine Bestellung nachholen, deren Meldung nie ankam – ``True``: es gibt jetzt einen Auftrag."""
    from . import stripe_pay
    note = db.get(WebOrder, note_id)
    if note is None or note.order_id is not None or not note.session_id:
        return False
    session = stripe_pay.shop_session(note.session_id)
    if session.get("status") == "complete" and session.get("payment_status") == "paid":
        return fulfil(db, note, session)         # scheitert es, zählt es der Takt als Fehlschlag und meldet es
    if session.get("status") == "expired":
        note.session_id = None
        db.flush()
    return False
