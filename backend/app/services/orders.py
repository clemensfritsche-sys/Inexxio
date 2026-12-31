"""►►► **Der Auftrag – EINE Stelle** (Zielbild Fassung 9: R24, R46, R52; Bauplan E2). ◄◄◄

Ein Auftrag läuft nach einer **freigegebenen Fassung einer Vorlage**; **Anlegen ist Freigeben**
(R24): die Fassung, die beim Anlegen galt, bleibt – die Datenbank hält sie fest
(``trg_orders_version_fixed``), der Dienst bietet nichts an, um sie zu ändern.

* **Für wen**: eine Person – es bestellt immer eine Person, nie eine Firma (``party_object_id``);
  **für ihre Firma oder privat** (``business``, vorbelegt mit «Firma», wenn sie einer zugeordnet ist).
* **Welche Gesellschaft ihn führt**: eine unserer offenen (``sites.require_own``); ohne Wahl die
  Gesellschaft der handelnden Person (``sites.company_of_person``: ihre Firma, sonst der Betreiber).
* **Termine** (R52): «nicht vor» am Start, «fertig bis» am Schluss – sie gehören dem Auftrag.
* **Gehört zu** (R46): ein anderer Auftrag; beim Anlegen kann kein Zyklus entstehen (der neue hat
  noch keine Kinder); danach jederzeit änderbar (Inhaber 21.12.2026), unter einer Sperre und nie im Kreis
  (``set_parent``). ``below`` sind alle Aufträge darunter.
* **Zweimal gesendet** (schlechtes Netz, Doppeltipp): von Hand angelegt fragt er nach (``create_by_hand``, 409 ``ask``).
* **Aus einer Anfrage** der Website (``inquiry``): sie betrifft ihn dann (``services/wishes``).
* **Frist** (R54, E14): ein Auftrag, der für ein Dokument mit «gültig bis» gestartet wurde, merkt es sich.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import words
from ..domain.money import HOME_CURRENCY
from ..domain.errors import Conflict, Invalid, NotFound, Rejected
from ..models import Document, Order, OrderPiece, Piece, Template, UserProfile, Version
from ..schemas.money import LineIn
from . import access, lookup, objects, offers, people, sites, templates, versions, wishes
from . import money as beleg


def get(db: Session, object_id: int) -> Order:
    """Der Auftrag zu einer Nummer – sonst ``NotFound``."""
    found = db.query(Order).filter(Order.object_id == object_id).one_or_none()
    if found is None:
        raise NotFound(f"Auftrag «{objects.obj_nr(object_id)}» gibt es nicht.")
    return found


def listing(db: Session, q: str = "", limit: int = 200, offset: int = 0) -> list[Order]:
    """Die Aufträge, der jüngste zuerst – mit ``q`` nur, was die Nummer, den Titel oder die Person trifft
    (``people.matching``: Name, Firma, Ort, Telefon). **Treffer in Nummer oder Titel stehen zuerst**: ein Referenzfeld
    zeigt nur acht, und die Aufträge der Leute in Wil verdrängten sonst die «Halle Wil». Eine Unterabfrage, kein Join: zwei Anschriften machten aus einem
    Auftrag sonst zwei Zeilen, und die nächste Seite wiederholte sie."""
    query = db.query(Order)
    if (q or "").strip():
        whose = select(UserProfile.object_id).where(people.matching(q))
        direct = lookup.matches(q, Order.object_id, Order.title)
        query = query.filter(or_(direct, Order.party_object_id.in_(whose))).order_by(case((direct, 0), else_=1))
    return query.order_by(Order.id.desc()).offset(offset).limit(limit).all()


def of_party(db: Session, object_id: int, limit: int = 50) -> list[Order]:
    """Die Aufträge einer Person – oder aller Personen einer Firma –, der jüngste zuerst."""
    if people.by_object_id(db, object_id) is None and sites.by_object_id(db, object_id) is None:
        raise NotFound(f"«{object_id}» ist weder eine Person noch eine Firma.")
    at_firm = db.query(UserProfile.object_id).filter(UserProfile.company_object_id == object_id)
    return (db.query(Order).filter((Order.party_object_id == object_id) | Order.party_object_id.in_(at_firm))
            .order_by(Order.id.desc()).limit(limit).all())


def version_of(db: Session, order: Order) -> tuple[Version, Template]:
    """Die Fassung, nach der der Auftrag läuft, und ihre Vorlage."""
    version = db.get(Version, order.version_id)
    return version, templates.get(db, version.thing_object_id)


def _version(db: Session, template_object_id: int, n: Optional[int]) -> tuple[Template, Version]:
    found = templates.get(db, template_object_id)
    version = (versions.by_n(db, found.object_id, n) if n is not None
               else templates.valid(db, found.object_id))
    if version is not None and n is not None:
        why = templates.usable_problem(db, found.object_id, n)
        if why:
            raise Conflict(why, code="gate_T9", field="version")
    if version is None:
        if n is None and versions.latest(db, found.object_id) is not None:
            raise Invalid(f"Die Vorlage «{templates.name_of(db, found)}» hat noch keine gültige Fassung – die "
                          "erste wartet auf die zweite Person.", field="template")
        if n is not None:
            raise Invalid(f"«{objects.version_nr(found.object_id, n)}» gibt es nicht.",
                          field="version")
        raise Invalid(f"Die Vorlage «{templates.name_of(db, found)}» hat noch keine freigegebene "
                      "Fassung.", field="template")
    return found, version


def _party(db: Session, object_id: int) -> UserProfile:
    person = people.by_object_id(db, object_id)
    if person is not None:
        return person
    if sites.by_object_id(db, object_id) is not None:
        raise Invalid(f"«{objects.obj_nr(object_id)}» ist eine Firma – es bestellt immer eine "
                      "Person (die Firma steht an ihr).", field="party")
    raise Invalid(f"Person «{objects.obj_nr(object_id)}» gibt es nicht.", field="party")


def _company(db: Session, actor: UserProfile, object_id: Optional[int]) -> int:
    if object_id is not None:
        try:
            return sites.require_own(db, object_id).object_id
        except Invalid as exc:
            raise Invalid(exc.detail, field="company") from exc
    found = sites.company_of_person(db, actor.object_id)
    if found is None:
        raise Invalid("Es gibt noch keine Gesellschaft, die den Auftrag führen kann.",
                      field="company")
    return found.object_id


def _dates(not_before: Optional[date], due: Optional[date]) -> None:
    if not_before is not None and due is not None and due < not_before:
        raise Invalid("«Fertig bis» liegt vor «nicht vor».", field="due")


def _belongs_to(db: Session, object_id: Optional[int]) -> Optional[int]:
    if object_id is None:
        return None
    if db.query(Order.id).filter(Order.object_id == object_id).first() is None:
        raise Invalid(f"Auftrag «{objects.obj_nr(object_id)}» gibt es nicht.", field="belongs_to")
    return object_id


def parents_problem(db: Session, order: Order, parent: int) -> Optional[str]:
    """►► **Warum dieser Auftrag nicht dazugehören kann** – er selbst oder einer, der schon zu ihm gehört (R46: ohne
    Kreis); ``None`` = es geht. ◄◄"""
    if parent == order.object_id:
        return "Ein Auftrag gehört nicht zu sich selbst."
    if parent in below(db, order.object_id):
        return f"{objects.obj_nr(parent)} gehört schon zu diesem Auftrag – im Kreis geht es nicht."
    return None


def set_parent(db: Session, order: Order, parent: Optional[int]) -> None:
    """«Gehört zu» setzen, ändern oder entfernen – einer nach dem anderen (``locks.BELONGS``)."""
    locks.xact(db, locks.BELONGS)
    wanted = _belongs_to(db, parent)
    why = parents_problem(db, order, wanted) if wanted is not None else None
    if why:
        raise Invalid(why, field="belongs_to")
    order.belongs_to = wanted
    db.flush()


def children(db: Session, object_id: int) -> list[Order]:
    """Die Aufträge, die direkt zu diesem gehören, der älteste zuerst."""
    return db.query(Order).filter(Order.belongs_to == object_id).order_by(Order.id).all()


def below(db: Session, object_id: int) -> set[int]:
    """►► **Alle Aufträge darunter** (Nummern, jede Ebene) – Stunden und Kosten rollen darüber auf (R46). ◄◄"""
    out: set[int] = set()
    level = {object_id}
    while level:
        level = {i for (i,) in db.query(Order.object_id).filter(Order.belongs_to.in_(level))} - out - {object_id}
        out |= level
    return out


def _deadline(db: Session, actor: UserProfile, number: Optional[int]) -> Optional[int]:
    """Das Dokument, dessen Frist der Auftrag erledigt – nur eines, das ``actor`` sehen darf."""
    if number is None:
        return None
    doc = access.visible(db.query(Document).filter(Document.object_id == number, Document.deleted_at.is_(None)), actor).one_or_none()
    if doc is None or doc.valid_until is None:
        raise Invalid(f"«{objects.obj_nr(number)}» ist kein Dokument mit «gültig bis».", field="deadline")
    return doc.id


def _business(party: UserProfile, wanted: Optional[bool]) -> bool:
    """Für die Firma oder privat – ohne Wahl «Firma», wenn die Person einer fremden Firma
    zugeordnet ist (`people.buying_firm`)."""
    firm = people.buying_firm(party) is not None
    if wanted is None:
        return firm
    if wanted and not firm:
        raise Invalid(f"«{people.name(party)}» bestellt privat – sie ist keiner fremden Firma zugeordnet.",
                      field="business")
    return bool(wanted)


def _text(raw: Any) -> Optional[str]:
    return (str(raw).strip() or None) if raw is not None else None


#: So lange fragt derselbe Auftrag noch einmal nach (Minuten) – eine Wiederholung kommt gleich, nicht morgen.
TWIN_MINUTES = 10


def create_by_hand(db: Session, actor: UserProfile, data: dict[str, Any]) -> Order:
    """►► **Von Hand anlegen** – die Tür der Route: je Person einer nach dem anderen (``locks.ORDER``), und derselbe noch
    einmal fragt nach (``twin_question``, 409 ``ask``) – ausser mit ``sure``. Gefragt wird, wenn er dasteht: die
    Abweisung nimmt ihn ganz zurück. ◄◄"""
    locks.xact(db, locks.ORDER, actor.object_id)
    order = create(db, actor, data)
    ask = None if data.get("sure") else twin_question(db, order)
    if ask:
        raise Conflict(ask, code="ask", field="sure")
    return order


def twin_question(db: Session, order: Order) -> Optional[str]:
    """►► **Ist das derselbe Auftrag noch einmal?** ◄◄ – dieselbe Person hat eben (``TWIN_MINUTES``) einen mit denselben
    Angaben, Artikeln und Positionen angelegt: die Rückfrage, sonst ``None``. (Bauart ``payments.twin_question``.)"""
    same = ("created_by", "version_id", "party_object_id", "company_object_id", "title", "business", "not_before", "due",
            "belongs_to", "deadline_document_id")
    recent = (db.query(Order).filter(Order.id != order.id, Order.created_at > clock.utcnow() - timedelta(minutes=TWIN_MINUTES),
                                     *(getattr(Order, k).is_not_distinct_from(getattr(order, k)) for k in same))
              .order_by(Order.id.desc()).limit(20).all())
    mine = _content(db, order) if recent else None
    twin = next((o for o in recent if _content(db, o) == mine), None)
    if twin is None:
        return None
    return (f"Vielleicht schon angelegt: der Auftrag {objects.obj_nr(twin.object_id)} mit denselben Angaben entstand vor "
            "wenigen Minuten. Trotzdem noch einen anlegen?")


def _content(db: Session, order: Order) -> tuple[Any, ...]:
    """Womit ein Auftrag begann: das Gerät, die Artikel seiner Stücke, die Positionen."""
    from . import removals
    device = removals.device_of(db, order)
    held = db.query(Piece.article_object_id).join(OrderPiece, OrderPiece.piece_id == Piece.id).filter(OrderPiece.order_id == order.id)
    voucher = beleg.voucher_of(db, order)
    return (device.object_id if device else None, sorted(a for (a,) in held), voucher.currency if voucher else None,
            [(ln.kind, ln.text, ln.quantity, ln.unit, ln.price) for ln in beleg.lines_of(db, voucher)])


def create(db: Session, actor: UserProfile, data: dict[str, Any]) -> Order:
    """►► **Einen Auftrag anlegen = freigeben** (R24): nach der gewählten Fassung (ohne Wahl die
    jüngste) der Vorlage, für eine Person, geführt von einer unserer Gesellschaften. ◄◄"""
    found, version = _version(db, data["template"], data.get("version"))
    party = _party(db, data["party"])
    company = _company(db, actor, data.get("company"))
    _dates(data.get("not_before"), data.get("due"))
    belongs = _belongs_to(db, data.get("belongs_to"))
    business = _business(party, data.get("business"))
    order = Order(object_id=objects.next_object_id(db, "order"), version_id=version.id,
                  party_object_id=party.object_id, company_object_id=company,
                  title=_text(data.get("title")), business=business,
                  not_before=data.get("not_before"), due=data.get("due"),
                  belongs_to=belongs, deadline_document_id=_deadline(db, actor, data.get("deadline")),
                  created_by=actor.id)
    db.add(order)
    db.flush()
    _start(db, actor, order, version, data)
    _lines(db, order, data.get("lines") or [], data.get("currency"))
    if data.get("inquiry") is not None:
        wishes.take(db, actor, order, data["inquiry"])
    return order


def _lines(db: Session, order: Order, lines: list[dict[str, Any]], currency: Optional[str]) -> None:
    """Die Positionen, die gleich mitkommen – jede über die eine Stelle; eine Abweisung nennt ihre Position. Die
    Währung wechselt nie still: wäre der Beleg nach der Anschrift nicht in Franken, muss sie genannt sein."""
    if currency:
        beleg.set_currency(db, order.object_id, currency)
    elif lines and (own := beleg.voucher_of(db, order, create=True).currency) != HOME_CURRENCY:
        raise Invalid(f"Die Rechnungsanschrift steht im Ausland, der Beleg wäre in {own}. In welcher Währung sind die "
                      "Preise – CHF oder EUR?", field="currency")
    for i, line in enumerate(lines):
        try:
            beleg.add_line(db, order.object_id, LineIn(**line))
        except Rejected as e:
            e.field = f"lines.{i}.{e.field}" if e.field else f"lines.{i}"
            raise


@dataclass(frozen=True)
class System:
    """Kein Mensch: der Takt legt an (E15) – im Log steht das System, an den Zeilen niemand."""

    id: None = None
    object_id: None = None


def successor(db: Session, actor: UserProfile | System, root: Order, version: Version, *, on: date,
              to: Optional[date]) -> Order:
    """►► **Der nächste Auftrag einer Wiederholung** (E15, R74) – für dieselbe Person, von derselben Gesellschaft, nach
    ``version``; mit «neuen Stücken» entstehen gleich viele desselben Artikels wie an der Wurzel. ``to`` nur bei einer
    Mietperiode: sie hat keinen Start. Vorhandene Stücke greift erst, wer sie holt. ◄◄"""
    order = Order(object_id=objects.next_object_id(db, "order"), version_id=version.id,
                  party_object_id=root.party_object_id, company_object_id=root.company_object_id,
                  title=_loop_title(root, on), business=root.business, due=on if to is None else None,
                  loop_order_id=root.id, loop_on=on, loop_to=to, created_by=actor.id)
    db.add(order)
    db.flush()
    if to is None:
        same = _same_start(db, root, version)
        # Ohne Zusage oder ohne Vorbild an der Wurzel legt sie der Mensch an («Stücke anlegen», ``make``).
        if same and not offers.order_lock(db, order):
            make(db, actor, order, **same)
    return order


def _loop_title(root: Order, on: date) -> Optional[str]:
    """«Miete Funkfernsteuerung | 01.05.2027» – sonst hiessen in der Liste alle Aufträge einer Kette gleich."""
    if not (root.title or "").strip():
        return None
    tail = words.SEP + clock.day(on)
    return root.title.strip()[:200 - len(tail)] + tail


def _same_start(db: Session, root: Order, version: Version) -> dict[str, Any]:
    """Womit die Wurzel begann – Artikel und Anzahl, wenn sie mit neuen Stücken begann."""
    from ..domain import piece as dp
    from ..domain import template as tpl
    if tpl.start_pieces(dict(version.content or {})) != "new":
        return {}
    made = (db.query(Piece).join(OrderPiece, OrderPiece.piece_id == Piece.id)
            .filter(OrderPiece.order_id == root.id, Piece.origin == dp.MADE).distinct().all())
    from . import pieces
    marks = pieces._latest_marks(db, [p.id for p in made])
    made = [p for p in made if marks.get(p.id) != "void"]
    return {"article": made[0].article_object_id, "count": len(made)} if made else {}


#: So viele neue Stücke entstehen höchstens mit einem Auftrag (wie ein Eingang, ``pieces``).
NEW_MAX = 500


def _start(db: Session, actor: UserProfile | System, order: Order, version: Version, data: dict[str, Any]) -> None:
    """►► **Der Start der Vorlage** (E10a, R25): «Neue Stücke» – sie entstehen mit dem Auftrag am Artikel
    (Herkunft «Im Auftrag entstanden», ``pieces.receive(made=True)``) und stecken gleich darin, bei «Geld vorher» erst
    nach der Zusage (``make``); sonst nimmt der Auftrag weder Artikel noch Anzahl. ◄◄"""
    from ..domain import template as tpl
    from . import pieces, removals
    article, count = data.get("article"), data.get("count")
    begin = tpl.start_pieces(dict(version.content or {}))
    if begin == "from":
        removals.start(db, actor, order, data.get("device"), data.get("removals"))
    elif data.get("device") is not None or data.get("removals"):
        raise Invalid("Diese Vorlage beginnt nicht mit «Aus einem Stück» – ein Gerät gibt es hier nicht.",
                      field="device" if data.get("device") is not None else "removals")
    if data.get("piece") is not None:
        if begin != "existing":
            raise Invalid("Diese Vorlage beginnt nicht mit vorhandenen Stücken – ein Stück greift sie nicht.",
                          field="piece")
        pieces.grip(db, actor, order, pieces.get(db, data["piece"]))
    if begin != "new":
        if article is not None or count is not None:
            raise Invalid("Diese Vorlage beginnt nicht mit neuen Stücken – Artikel und Anzahl gibt es hier nicht.",
                          field="article" if article is not None else "count")
        return
    if tpl.money_before(dict(version.content or {})) != "nothing":
        if article is not None or count is not None:
            raise Invalid("Die Stücke entstehen hier erst nach der Zusage: am Auftrag mit «Stücke anlegen». Bis dahin "
                          "braucht es weder Artikel noch Anzahl.", field="article" if article is not None else "count")
        return
    make(db, actor, order, article, count)


def make_problem(db: Session, order: Order, got: Any) -> Optional[Rejected]:
    """Warum sich in diesem Auftrag (noch) keine neuen Stücke anlegen lassen – ``None``: jetzt."""
    from ..domain import template as tpl
    if got.bare or got.version is None or tpl.start_pieces(dict(got.version.content or {})) != "new":
        return Invalid("Dieser Auftrag beginnt nicht mit neuen Stücken.", field="article")
    lock = offers.order_lock(db, order)
    if lock:
        return Conflict(lock, code="gate_T2")
    # Losgelassen ist nicht «nie angelegt» – und wer eines aus dem Bestand griff, braucht kein neues. Gab es alle nie
    # (vertippt), beginnt der Auftrag von vorn.
    from . import pieces
    had = [i for (i,) in db.query(OrderPiece.piece_id).filter(OrderPiece.order_id == order.id)]
    marks = pieces._latest_marks(db, had)
    if any(marks.get(i) != "void" for i in had):
        return Conflict("Dieser Auftrag hat seine Stücke schon.", code="pieces", field="article")
    return None


def make(db: Session, actor: UserProfile | System, order: Order, article: Optional[int], count: Optional[int]) -> list[Piece]:
    """►►► **«Stücke anlegen»** – die neuen Stücke eines Auftrags, der mit ihnen beginnt. ◄◄◄ Gleich mit dem Auftrag,
    oder bei «Geld vorher» erst danach (T2): so gibt es nie einen Kran, den niemand bestellt hat. Einmal je Auftrag."""
    from ..domain import piece as dp
    from . import articles, pieces, steps
    locks.xact(db, locks.STEP, order.object_id)
    why = make_problem(db, order, steps.load(db, order))
    if why:
        raise why
    if article is None:
        raise Invalid("Welcher Artikel? Die Vorlage beginnt mit neuen Stücken.", field="article")
    if count is None or not 1 <= int(count) <= NEW_MAX:
        raise Invalid(f"Wie viele Stücke? 1 bis {NEW_MAX}.", field="count")
    found = articles.get(db, article)
    made = pieces.receive(db, actor, found, pieces.Incoming(origin=dp.MADE, count=int(count),
                                                            company=order.company_object_id), made=True)
    for p in made:
        pieces.grip(db, actor, order, p)
    return made


#: Was sich an einem Auftrag ändern lässt – die Fassung nie (R24), Partei und Gesellschaft nicht; «gehört zu» jederzeit;
#: «für die Firma · privat» nur bis zum ersten Papier (``money.buyer_problem``).
EDITABLE = ("title", "not_before", "due", "business", "belongs_to")


def update(db: Session, order: Order, fields: dict[str, Any]) -> Order:
    """Titel, Termine, «gehört zu» und «für die Firma · privat» ändern – nichts sonst (``EDITABLE``)."""
    unknown = set(fields) - set(EDITABLE)
    if unknown:
        raise Invalid(f"Das lässt sich an einem Auftrag nicht ändern: {', '.join(sorted(unknown))}.",
                      field=sorted(unknown)[0])
    not_before = fields.get("not_before", order.not_before)
    due = fields.get("due", order.due)
    _dates(not_before, due)
    if "title" in fields:
        order.title = _text(fields["title"])
    order.not_before, order.due = not_before, due
    if fields.get("business") is not None:
        beleg.set_buyer(db, order, bool(fields["business"]))
    if "belongs_to" in fields:
        set_parent(db, order, fields["belongs_to"])
    db.flush()
    return order
