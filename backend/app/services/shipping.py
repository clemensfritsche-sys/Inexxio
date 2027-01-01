"""►►► **«Versendet» – ein Knopf statt fünf** (Produkte, Stufe 2). ◄◄◄

Für einen **schon bezahlten** Auftrag ab Lager: die Vorlage ohne Schritte, jede Ware mit ihrem Artikel. ``ship`` tut in einem Zug, was
sonst fünf Klicks sind – jedes gescannte Stück abschliessen (T5, T6, T10 gelten wie immer), auf seine Position setzen, den
Lieferschein erstellen, die Rechnung über offen 0.00 stellen und die Mail «Unterwegs» senden. Geht eines nicht, geschieht
nichts.

- **Der Scan entscheidet**: ein Stück eines anderen Artikels wird abgewiesen; ein anderes Stück desselben Artikels tritt an
  die Stelle des gegriffenen (``_swap``).
- **Die Rechnung gibt ein Mensch mit dem Recht frei** (``money.issue``): er sieht den Betrag am Knopf. Wer das Recht nicht
  hat, versendet trotzdem; die Rechnung bleibt die Aufgabe des Büros. Fordert sie noch Geld, gibt es diesen Knopf nicht.
- **Abholen**: zuerst «Bereit zum Abholen» (``ready``, nur eine Mail), bei der Übergabe dasselbe ``ship`` ohne Mail.
- **Ein «Schritt dazu, nur hier»** (R86) kommt vor dem Paket: solange er offen ist, geht nichts hinaus und niemand hört «bereit»;
  seine Aufgabe ist der Schritt (``open_work``). Danach ist es wieder derselbe Weg. Hat der Kunde «bereit» schon erhalten und
  wird danach etwas wieder offen oder gesperrt, gilt es nicht mehr (``told_ready``); solange der Schritt offen ist, steht am Auftrag, dass
  ihm jemand Bescheid geben soll.
- Die Sendungsnummer steht im Verlauf (``order.shipped``) und in der Mail, nirgends sonst.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from urllib.parse import quote

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import currency as cur
from ..domain import competences, gates, money, policy, tongue
from ..domain import finish as dfin
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..domain.task_order import Timing
from ..domain.tongue import say
from ..models import Document, Order, OrderFinish, Piece, UserProfile, Voucher, VoucherLine, WebOrder
from . import finish, finish_papers, invoices, log, objects, payments, people, pieces, record_labels, steps, tasks
from . import money as beleg

SHIPPED, READY = "order.shipped", "order.ready"
TOLD = "Der Kunde hat schon «bereit» erhalten. Bitte sagen Sie ihm, dass es noch dauert."
#: Eine Sendungsnummer: Ziffern und Buchstaben, auch mit Punkten, Strichen oder Abständen geschrieben (die Post druckt «99.00…»).
_TRACKING = re.compile(r"[A-Za-z0-9]{6,40}")


@dataclass(frozen=True)
class Wanted:
    """Eine verkaufte Ware: ihre Position, der Artikel, wie viele Stücke, und welche schon gegriffen sind."""
    line: VoucherLine
    article: int
    count: int
    gripped: list[Piece] = field(default_factory=list)


@dataclass(frozen=True)
class Scan:
    piece: int
    scanned: bool = True
    reason: Optional[str] = None
    risk: Optional[str] = None


@dataclass(frozen=True)
class View:
    """Was der Auftrag zum Versenden zeigt. ``problem``: warum (noch) nicht."""
    applies: bool
    wanted: list[Wanted] = field(default_factory=list)
    problem: Optional[str] = None
    gross: str = ""
    currency: str = "CHF"
    pickup: bool = False
    ready: bool = False
    told: Optional[str] = None
    working: bool = False


def _gross(db: Session, voucher: Voucher, rows: list[VoucherLine]) -> Decimal:
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency)) for ln in rows],
                        voucher.currency, clock.today())
    return Decimal(money.totals(split, voucher.currency)["gross"])


def _applies(db: Session, order: Order, voucher: Optional[Voucher], rows: list[VoucherLine]) -> bool:
    content = beleg.content_of(db, order)
    return (voucher is not None and not content.get("steps") and tpl.finish_good(content) == "customer"
            and any(ln.article_object_id for ln in rows) and not beleg.issued(db, voucher)
            and beleg.cancellation_of(db, voucher) is None and not finish.went_out(db, order))


def open_work(db: Session, order: Order) -> Optional[str]:
    """►► **Ein Schritt dazu ist noch offen** (R86) ◄◄ – der Satz, oder ``None``. Wer daran ist, hat seine eigene Aufgabe (der Schritt, die
    Prüfung, die Bestätigung); ein gesperrtes Stück wartet auf keinen Schritt mehr."""
    got = steps.load(db, order)
    if not got.steps or got.begin:
        return None
    for u in got.prog.units:
        n = got.prog.next_of(u)
        if u in got.prog.ended or got.prog.blocked(u):
            continue
        if said := dfin.open_step(got.steps, got.prog, u):
            return said if n is None else f"Zuerst «{got.steps.what(n)}» erledigen."
    return None


def _held(db: Session, order: Order) -> Optional[str]:
    """Was ein Schritt dazu sonst noch aufhält: noch kein Stück, an dem er zu machen wäre, oder eines, das er gesperrt hat."""
    got = steps.load(db, order)
    if not got.steps:
        return None
    barred = next((u for u in got.prog.units if u not in got.prog.ended and got.prog.blocked(u)), None)
    return got.begin or (barred and gates.check("T5", objects.obj_nr(db.get(Piece, barred).object_id), True)) or None


def wanted_of(db: Session, order: Order, rows: list[VoucherLine]) -> list[Wanted]:
    """Je Ware mit Artikel, was hinausgeht; die gegriffenen Stücke der Reihe nach auf die Positionen verteilt."""
    left = pieces.of_order(db, order)
    out = []
    for ln in rows:
        if ln.article_object_id is None:
            continue
        mine = [p for p in left if p.article_object_id == ln.article_object_id][:int(ln.quantity)]
        left = [p for p in left if p not in mine]
        out.append(Wanted(ln, ln.article_object_id, int(ln.quantity), mine))
    return out


def problem(db: Session, order: Order, voucher: Voucher, rows: list[VoucherLine]) -> Optional[str]:
    """►► **Warum «Versendet» (noch) nicht geht** – das Schloss, eine gebrochene Menge, oder es ist nicht alles bezahlt. ◄◄"""
    if any(ln.article_object_id and ln.quantity != int(ln.quantity) for ln in rows):
        return "Eine Position hat keine ganze Zahl Stücke – schliessen Sie die Stücke einzeln ab."
    lock = finish.lock_of(db, order) or open_work(db, order) or _held(db, order)
    if lock:
        return lock
    b = payments.balance_of(db, voucher)
    open_ = _gross(db, voucher, rows) - (b.paid - b.refunded)
    if open_ > money.TOLERANCE:
        return (f"Offen sind noch {voucher.currency} {cur.shown(open_, voucher.currency)}. «Versendet» gibt es für einen "
                "bezahlten Auftrag; sonst die Stücke einzeln abschliessen und die Rechnung stellen.")
    return None


def _is_pickup(db: Session, order: Order) -> bool:
    from . import web_orders
    note = web_orders.of_order(db, order)
    return note is not None and note.pickup


def last_event(db: Session, name: str, order: Order) -> Optional[Any]:
    """Das jüngste Ereignis dieses Namens am Auftrag (``at`` · ``payload``) – oder ``None``."""
    return db.execute(text("SELECT at, payload FROM log WHERE event = :n AND object_id = :o ORDER BY id DESC LIMIT 1"),
                      {"n": name, "o": order.object_id}).first()


#: Was «bereit» umstösst, jede Tatsache nach ``:since``: etwas an einem Schritt (zurückgenommen, neu gemacht), eine Antwort, die nicht gut ist,
#: ein Schritt dazu, ein gesperrtes Stück. «Verrechnen?» ist Geld und gehört nicht dazu.
_REOPENED = text("""
    SELECT EXISTS (SELECT 1 FROM step_facts WHERE order_id = :o AND created_at > :since)
        OR EXISTS (SELECT 1 FROM check_answers WHERE order_id = :o AND good IS FALSE AND created_at > :since)
        OR EXISTS (SELECT 1 FROM order_deviations WHERE order_id = :o AND kind = 'added' AND created_at > :since)
        OR EXISTS (SELECT 1 FROM piece_marks m JOIN order_pieces p ON p.piece_id = m.piece_id AND p.order_id = :o
                   WHERE m.kind = 'blocked' AND m.created_at > :since AND (p.released_at IS NULL OR p.released_at > m.created_at))""")


def told_ready(db: Session, order: Order) -> bool:
    """►► **Weiss der Kunde, dass es bereitliegt – und stimmt es noch?** ◄◄ Wurde seit der Meldung etwas wieder offen oder gesperrt, gilt sie
    nicht mehr, bis es jemand neu meldet – auch wenn es wieder erledigt ist."""
    said = last_event(db, READY, order)
    if said is None:
        return False
    since = datetime.fromisoformat(seen[0]) if (seen := (said.payload or {}).get("since")) else said.at
    return (not db.execute(_REOPENED, {"o": order.id, "since": since}).scalar()
            and open_work(db, order) is None and finish.barred(db, order, pieces.of_order(db, order)) is None)


def _none_left(db: Session, order: Order, what: str) -> Conflict:
    """Warum es den Knopf nicht (mehr) gibt: ein Teil ging schon einzeln hinaus, oder es ist nichts mehr da."""
    part = finish.went_out(db, order) and pieces.of_order(db, order)
    return Conflict("Ein Teil ist schon beim Kunden. Bitte schliessen Sie den Rest einzeln ab." if part
                    else f"An diesem Auftrag gibt es nichts (mehr) {what}.", code="shipping")


def view(db: Session, order: Order) -> View:
    voucher = beleg.voucher_of(db, order)
    rows = beleg.lines_of(db, voucher)
    if voucher is None or not _applies(db, order, voucher, rows):
        return View(applies=False)
    ready_, working = told_ready(db, order), open_work(db, order) is not None
    told = TOLD if working and not ready_ and last_event(db, READY, order) is not None else None
    return View(applies=True, wanted=wanted_of(db, order, rows), problem=problem(db, order, voucher, rows), told=told, working=working,
                gross=cur.money(_gross(db, voucher, rows), voucher.currency), currency=voucher.currency,
                pickup=_is_pickup(db, order), ready=ready_)


def tracking_of(raw: Any) -> Optional[str]:
    """Die Sendungsnummer in einer Form (nur Zeichen) – leer: keine."""
    plain = re.sub(r"[\s.\-]", "", str(raw or ""))
    if not plain:
        return None
    if not _TRACKING.fullmatch(plain):
        raise Invalid(f"«{str(raw).strip()}» ist keine Sendungsnummer (6 bis 40 Ziffern oder Buchstaben).", field="tracking")
    return plain


def tracking_url(number: str) -> str:
    """Die Seite der Post zu einer Sendung."""
    return f"https://service.post.ch/ekp-web/ui/entry/search/{quote(number)}"


def _placed(wanted: list[Wanted], scans: list[Scan], found: dict[int, Piece], db: Session) -> list[tuple[Wanted, Piece, Scan]]:
    """Welches Stück auf welche Position kommt – falsch, doppelt, zu viel oder zu wenig weist ab."""
    room = {w.line.id: w.count for w in wanted}
    out: list[tuple[Wanted, Piece, Scan]] = []
    for i, scan in enumerate(scans):
        nr, piece = objects.obj_nr(scan.piece), found.get(scan.piece)
        if piece is None:
            raise Invalid(f"Ein Stück {nr} gibt es nicht.", field=f"pieces.{i}.piece")
        if any(p.id == piece.id for _, p, _ in out):
            raise Invalid(f"Das Stück {nr} steht zweimal da.", field=f"pieces.{i}.piece")
        fits = [w for w in wanted if finish.other_article(db, w.line, piece) is None]
        if not fits:
            raise Invalid(f"Falsches Teil: das Stück {nr} gehört nicht zu dieser Bestellung.", field=f"pieces.{i}.piece")
        to = next((w for w in fits if room[w.line.id] > 0), None)
        if to is None:
            raise Invalid(f"Von diesem Teil sind schon genug da – das Stück {nr} ist zu viel.", field=f"pieces.{i}.piece")
        room[to.line.id] -= 1
        out.append((to, piece, scan))
    missing = sum(room.values())
    if missing:
        raise Invalid(f"Es fehlt noch {missing} Stück." if missing == 1 else f"Es fehlen noch {missing} Stücke.", field="pieces")
    return out


def _swap(db: Session, actor: UserProfile, order: Order, plan: list[tuple[Wanted, Piece, Scan]]) -> None:
    """Gescannt wurde ein anderes Stück desselben Artikels als das gegriffene: es tritt an seine Stelle."""
    held = pieces.of_order(db, order)
    going = {p.id for _, p, _ in plan}
    for p in held:
        if p.id not in going:
            pieces.let_go(db, actor, order, p)
    have = {p.id for p in held}
    for _, p, _ in plan:
        if p.id not in have:
            if not pieces.seen(db, p).free:
                raise Conflict(f"Das Stück {objects.obj_nr(p.object_id)} ist nicht frei bei uns.", code="piece", field="pieces")
            pieces.grip(db, actor, order, p)


def ship(db: Session, actor: UserProfile, order: Order, scans: list[Scan], *, tracking: Any = None,
         expected: Optional[str] = None) -> None:
    """►►► **«Versendet»** bzw. bei Abholung «Abgeholt» – alles in einem Zug (siehe oben). ``expected`` ist der Betrag, den der
    Mensch am Knopf sah: stimmt er nicht mehr, wird nichts gestellt. ◄◄◄"""
    from . import web_orders
    beleg.lock(db, order)
    voucher = beleg.voucher_of(db, order)
    rows = beleg.lines_of(db, voucher)
    if voucher is None or not _applies(db, order, voucher, rows):
        raise _none_left(db, order, "zu versenden")
    why = problem(db, order, voucher, rows)
    if why:
        raise Conflict(why, code="shipping")
    issues = policy.may(actor, "money.issue")
    if issues and expected is None:
        raise Invalid("Zu welchem Betrag gibst du die Rechnung frei?", field="expected")
    gross = cur.money(_gross(db, voucher, rows), voucher.currency)
    if issues and Decimal(expected) != Decimal(gross):
        raise Conflict(f"Der Betrag ist jetzt {voucher.currency} {gross}. Bitte noch einmal ansehen.", code="amount", field="expected")
    number = tracking_of(tracking)
    found = {p.object_id: p for p in db.query(Piece).filter(Piece.object_id.in_([s.piece for s in scans]))}
    plan = _placed(wanted_of(db, order, rows), scans, found, db)
    _swap(db, actor, order, plan)
    for wanted, piece, scan in plan:
        finish.finish(db, actor, order, piece.object_id, "customer", scanned=scan.scanned, reason=scan.reason, risk=scan.risk)
        finish.assign(db, actor, order, wanted.line.id, piece.object_id)
    papers = [finish_papers.make_delivery(db, actor, order)]
    note = web_orders.of_order(db, order)
    if issues:
        papers.insert(0, invoices.release(db, actor, order.object_id,
                                          invoices.ServiceIn(reference=(note.buyer or {}).get("reference") or None if note else None))[1])
    pickup = note is not None and note.pickup
    log.event(db, SHIPPED, order.object_id, {"pieces": [p.object_id for _, p, _ in plan], "tracking": number, "pickup": pickup})
    _tell(db, actor, order, voucher, papers, kind="picked" if pickup else "shipped", tracking=number)


def ready(db: Session, actor: UserProfile, order: Order) -> None:
    """**«Bereit zum Abholen»** – der Kunde erfährt es, genau einmal; noch einmal nur, wenn die Meldung nicht mehr gilt (``told_ready``).
    Was das Haus nicht verlassen darf (T5, T10), liegt nicht bereit."""
    beleg.lock(db, order)
    locks.xact(db, locks.STEP, order.object_id)
    if not _is_pickup(db, order):
        raise Conflict("Dieser Auftrag wird nicht abgeholt.", code="shipping")
    got = view(db, order)
    if not got.applies:
        raise _none_left(db, order, "bereitzulegen")
    if got.problem:
        raise Conflict(got.problem, code="shipping")
    if any(len(w.gripped) < w.count for w in got.wanted):
        raise Conflict("Es liegt noch nicht jedes Stück bereit.", code="shipping")
    if barred := finish.barred(db, order, [p for w in got.wanted for p in w.gripped]):
        raise Conflict(barred, code="shipping")
    if got.ready:
        raise Conflict("Der Kunde weiss es schon.", code="shipping")
    # Der Augenblick nach der Sperre, nicht der Anfang der Anfrage (``log.at``); als Liste, damit ihn der Verlauf nicht als Wert zeigt.
    log.event(db, READY, order.object_id, {"since": [clock.utcnow().isoformat()]})
    _tell(db, actor, order, beleg.voucher_of(db, order), [], kind="ready")


def _words(kind: str, nr: str) -> tuple[str, str]:
    """Betreff und erster Satz der Mail."""
    return {
        "shipped": lambda: (say("Unterwegs – Bestellung {nr}", nr=nr), say("Ihre Bestellung {nr} ist unterwegs.", nr=nr)),
        "ready": lambda: (say("Liegt bereit – Bestellung {nr}", nr=nr), say("Ihre Bestellung {nr} liegt für Sie bereit.", nr=nr)),
        "picked": lambda: (say("Übergeben – Bestellung {nr}", nr=nr),
                           say("Sie haben Ihre Bestellung {nr} abgeholt. Vielen Dank!", nr=nr)),
    }[kind]()


def _tell(db: Session, actor: UserProfile, order: Order, voucher: Optional[Voucher], papers: list[Document], *, kind: str,
          tracking: Optional[str] = None) -> None:
    """Die eine Mail dazu – ohne E-Mail oder ohne Postfach geht die Ware trotzdem hinaus (das Papier steht als «nicht
    gesendet» am Auftrag)."""
    from ..domain import communication as dc
    from . import inquiry, mailbox, outbox, web_orders
    note = web_orders.of_order(db, order)
    who = people.by_object_id(db, order.party_object_id)
    channel = dc.company(order.company_object_id)
    if note is None and (who is None or not people.is_email((who.email or "").strip()) or mailbox.usable(db, channel) is None):
        return
    lang = tongue.of(voucher.language if voucher is not None else None)
    nr = objects.obj_nr(order.object_id)
    with tongue.speaking(lang):
        title, lead = _words(kind, nr)
        parts = [lead]
        if tracking:
            parts.append(say("Sendungsnummer: {nr}", nr=tracking) + f"\n{tracking_url(tracking)}")
        if kind == "ready":
            parts.append(say("Bitte bringen Sie diese Nummer mit."))
    if note is not None:
        return web_orders.send(db, note, order, subject=title, lead=parts, papers=papers, author=actor)
    outbox.deliver(db, channel=channel, to=[who.object_id], subject=title,
                   lead="\n\n".join([inquiry.hello(who.display_name or "", lang), *parts]), lang=lang, author=actor,
                   about=[order.object_id], documents=papers, word="Rechnung" if len(papers) > 1 else "Lieferschein")


def gone(db: Session) -> Any:
    """Die Aufträge der Website, aus denen schon etwas beim Kunden ist (``finish.went_out`` für viele)."""
    undone = db.query(OrderFinish.undoes_id).filter(OrderFinish.undoes_id.isnot(None))
    return db.query(OrderFinish.order_id).join(WebOrder, WebOrder.order_id == OrderFinish.order_id).filter(
        OrderFinish.outcome == "good", OrderFinish.target == "customer", OrderFinish.id.notin_(undone))


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **Eine Bestellung der Website wartet** (Lager) – versenden, bereitstellen, oder: es fehlt ein Stück (Büro ruft an).
    Liegt sie zur Abholung bereit, wartet sie auf den Kunden und ist keine Aufgabe; ist ein Schritt dazu offen, ist er die Aufgabe. ◄◄"""
    rows = db.query(WebOrder, Order).join(Order, Order.id == WebOrder.order_id).filter(Order.id.notin_(gone(db))).all()
    beleg.expect(o for _, o in rows)
    out = []

    def task(key: str, skill: str, order: Order, due: Any) -> tasks.Task:
        return tasks.Task(key=key, object_id=order.object_id, part="versand", competence=skill, since=order.created_at,
                          timing=Timing(due=due, start=order.created_at.date()))
    for note, order in rows:
        if beleg.cancellation_of(db, beleg.voucher_of(db, order)) is not None or told_ready(db, order):
            continue
        if len(pieces.of_order(db, order)) < note.quantity:
            out.append(task(f"ship-short:{order.object_id}", competences.BUERO, order, clock.today()))
        elif open_work(db, order) is None:
            out.append(task(f"ship:{order.object_id}", competences.LAGER, order, order.due))
    return out


tasks.source(lambda db, staff, now: _tasks(db))


def names_of(db: Session, wanted: list[Wanted]) -> dict[int, str]:
    found = record_labels.labels(db, {w.article for w in wanted})
    return {i: r.name for i, r in found.items()}
