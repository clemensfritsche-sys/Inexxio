"""►►► **Mahnen** (E5a; R70, R75; Soll ``docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`` M1–M6). ◄◄◄

Eine Mahnung ist ein **Papier zu einer Rechnung**, kein Geldereignis: Stufe 1–3 («Zahlungserinnerung» ·
«2. Mahnung» · «Letzte Mahnung»), gross die Rechnungsnummer, offen, neue Frist (Tag + ``REMIND_DAYS``),
Zahlteil über den offenen Betrag mit der Referenz der Rechnung. Keine Gebühr, kein Zins (Entscheid 8).
Die Stufe rechnet rein ``money.next_reminder``; ``remind_problem`` ↔ ``assert_remind``.

**Offen je Rechnung** (M6) ist abgeleitet (``money.open_per_invoice``): ihr Betrag minus Gutschriften minus
was ihr der Reihe nach angerechnet ist – die älteste zuerst. Nichts geht von selbst (R70): die Aufgabe
«mahnen» (``money-due:<Beleg>``) zeigt, wo eine Stufe ansteht; nach der dritten die Aufgabe «Betreibung»
(``money-collect:<Rechnungsnr>``), bis der Zahlungsbefehl als Dokument im Feld ``money.collection``
liegt. Ab der 2. Mahnung sagen die anderen Aufträge der Partei «… offen – vor einer Lieferung klären»
(Lieferstopp nur als Hinweis, Entscheid 9).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from html import escape
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import competences as comp
from ..domain import currency as cur
from ..domain import money, policy, tongue
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.papers import REMINDER_LEADS
from ..domain.tongue import say
from ..models import Document, DocumentRef, MoneyEvent, MoneyLine, Order, Reminder, ReminderPause, UserProfile, Voucher
from . import a4, documents, fields, invoices, log, objects, sites, tasks
from . import money as beleg

#: Das Pflichtfeld der Mahnung und der Betreibung am Auftrag.
FIELD = "money.reminder"
COLLECTION = "money.collection"
PART = "geld"


@dataclass
class InvoiceState:
    """Eine Rechnung, wie das Mahnen sie sieht – offen je Rechnung, gestellte Stufen, die nächste."""

    event: MoneyEvent
    number: str
    word: str
    doc_date: date
    due: date
    gross: Decimal
    credited: Decimal
    open: Decimal
    sent: list[Reminder] = field(default_factory=list)
    #: Die jüngste Zeile «Nicht mahnen bis» – ohne Tag aufgehoben.
    pause: Optional[ReminderPause] = None

    def paused(self, today: date) -> bool:
        """Wird sie heute nicht gemahnt? (bis und mit dem Tag)"""
        return self.pause is not None and self.pause.until is not None and today <= self.pause.until

    def since(self, day: date) -> date:
        """Ab wann eine Aufgabe zählt: ``day``, frühestens am Tag nach der Pause."""
        until = self.pause.until if self.pause is not None else None
        return max(day, until + timedelta(days=1)) if until is not None else day

    @property
    def owed(self) -> bool:
        return self.open > money.TOLERANCE

    @property
    def fristen(self) -> list[date]:
        return [r.pay_until for r in self.sent]

    @property
    def next(self) -> Optional[money.NextReminder]:
        return money.next_reminder(self.due, self.fristen) if self.owed else None

    def problem(self, today: date) -> Optional[str]:
        if self.owed and self.paused(today):
            return money.paused_words(self.number, self.pause.until, self.pause.reason)
        return money.remind_problem(number=self.number, owed=self.owed, due=self.due, sent=self.fristen,
                                    today=today)


def states(db: Session, vouchers: list[Voucher], credit: Optional[tuple[int, Decimal]] = None,
           until: Optional[int] = None) -> dict[int, list[InvoiceState]]:
    """►►► **Je Beleg seine Rechnungen mit «offen je Rechnung» und den Mahnungen** – drei Abfragen für
    alle Belege (Ereignisse mit Zeilen, Papiere, Mahnungen). ◄◄◄ ``credit`` = (Rechnung, Betrag brutto) einer
    Gutschrift, die erst entsteht: so stünde es danach – dieselbe Rechnung wie für die Mahnung, für den Zahlteil
    der Gutschrift (R1 Korrekturen, Punkt 7). ``until`` = nur Ereignisse bis zu dieser Id – so stand es damals
    (der Zahlteil einer freigegebenen Gutschrift, ``open_then``)."""
    by_id = {v.id: v for v in vouchers}
    if not by_id:
        return {}
    query = db.query(MoneyEvent).filter(MoneyEvent.voucher_id.in_(list(by_id)))
    if until is not None:
        query = query.filter(MoneyEvent.id <= until)
    events = query.order_by(MoneyEvent.id).all()
    lines: dict[int, list[MoneyLine]] = {e.id: [] for e in events}
    if events:
        for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(list(lines))):
            lines[ln.money_event_id].append(ln)
    bills = [e for e in events if e.kind in money.INVOICE_KINDS]
    papers = {d.id: d for d in db.query(Document).filter(
        Document.id.in_([e.document_id for e in bills if e.document_id]))} if bills else {}
    sent: dict[int, list[Reminder]] = {e.id: [] for e in bills}
    if bills:
        for r in (db.query(Reminder).filter(Reminder.money_event_id.in_(list(sent)))
                  .order_by(Reminder.level)):
            sent[r.money_event_id].append(r)
    pauses = {p.money_event_id: p for p in db.query(ReminderPause).filter(
        ReminderPause.money_event_id.in_(list(sent))).order_by(ReminderPause.id)} if bills else {}
    out: dict[int, list[InvoiceState]] = {}
    for vid, v in by_id.items():
        mine = [e for e in events if e.voucher_id == vid]
        extra = [money.Entry(money.CREDIT, credit[1])] if credit is not None else []
        b = money.balance(_entries(mine, lines) + extra)
        found = []
        for e in (x for x in mine if x.kind in money.INVOICE_KINDS):
            gross = sum((ln.net + ln.tax for ln in lines[e.id]), Decimal(0))
            credited = sum((ln.net + ln.tax for c in mine if c.kind == money.CREDIT and c.credits_id == e.id
                            for ln in lines[c.id]), Decimal(0))
            if credit is not None and credit[0] == e.id:
                credited += credit[1]
            doc = papers.get(e.document_id)
            found.append(InvoiceState(
                event=e, number=objects.obj_nr(doc.object_id) if doc is not None else "",
                word=doc.art if doc is not None else money.EVENT_WORDS.get(e.kind, "Rechnung"),
                doc_date=e.doc_date, due=e.doc_date + timedelta(days=v.due_days), gross=gross,
                credited=credited, open=Decimal(0), sent=sent[e.id], pause=pauses.get(e.id)))
        for s, rest in zip(found, money.open_per_invoice([s.gross - s.credited for s in found], b.open)):
            s.open = rest
        out[vid] = found
    return out


def open_after_credit(db: Session, voucher: Voucher, invoice_event_id: int, gross: Decimal) -> Decimal:
    """►► **Was an dieser Rechnung nach einer Gutschrift über ``gross`` noch offen wäre** – ``states`` mit der
    Gutschrift, die erst entsteht (dieselbe Zahl, die die Mahnung danach zeigte). ◄◄"""
    for s in states(db, [voucher], credit=(invoice_event_id, gross)).get(voucher.id, []):
        if s.event.id == invoice_event_id:
            return s.open
    return Decimal(0)


def open_then(db: Session, voucher: Voucher, invoice_event_id: int, until: int) -> Decimal:
    """Was an dieser Rechnung offen war, gleich nach dem Ereignis ``until`` (dieselbe Rechnung wie
    ``open_after_credit`` – für eine Gutschrift genau der Betrag ihres Zahlteils)."""
    for s in states(db, [voucher], until=until).get(voucher.id, []):
        if s.event.id == invoice_event_id:
            return s.open
    return Decimal(0)


def _entries(events: list[MoneyEvent], lines: dict[int, list[MoneyLine]]) -> list[money.Entry]:
    kinds = {e.id: e.kind for e in events}
    return [money.Entry(e.kind, sum((ln.net + ln.tax for ln in lines[e.id]), Decimal(0)),
                        reverses=kinds.get(e.reverses_id) if e.reverses_id else None) for e in events]


def of_voucher(db: Session, voucher: Optional[Voucher]) -> list[InvoiceState]:
    """Die Rechnungen eines Belegs, wie das Mahnen sie sieht."""
    if voucher is None or voucher.direction != money.IN:
        return []
    return states(db, [voucher]).get(voucher.id, [])


def _state(db: Session, order: Order, voucher: Optional[Voucher], value: Any) -> InvoiceState:
    from .credits import invoices_number
    nr = objects.obj_nr(invoices_number(value))
    for s in of_voucher(db, voucher):
        if s.number == nr:
            return s
    raise Invalid(f"«{value}» ist keine Rechnung des Auftrags {objects.obj_nr(order.object_id)} – "
                  f"gemahnt wird eine gestellte Rechnung desselben Auftrags.", field="invoice")


# ---------------------------------------------------------------------------
# Das Papier, Vorschau und Freigabe
# ---------------------------------------------------------------------------

@dataclass
class ReminderDraft:
    """Eine Mahnung – zusammengetragen (``invoices._payslip`` liest ``rest``, ``voucher``, ``bill``)."""

    order: Order
    voucher: Voucher
    bill: dict[str, Any]
    state: InvoiceState
    level: int
    word: str
    doc_date: date

    @property
    def rest(self) -> Decimal:
        return self.state.open

    @property
    def pay_until(self) -> date:
        return money.pay_until(self.doc_date)


def draft(db: Session, order_nr: int, data: Any) -> ReminderDraft:
    """►► **Alles, was die Mahnung braucht** – oder die Abweisung (409 ``remind`` mit dem Satz). ◄◄"""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    s = _state(db, order, voucher, data.invoice)
    assert voucher is not None
    today = clock.today()
    why = s.problem(today)
    if s.paused(today) and why:
        raise Conflict(why, code="remind", field="invoice")
    found = money.assert_remind(number=s.number, owed=s.owed, due=s.due, sent=s.fristen, today=today)
    return ReminderDraft(order=order, voucher=voucher, bill=beleg.billing(db, order), state=s,
                         level=found.level, word=found.word, doc_date=today)


def lead(r: ReminderDraft) -> str:
    """Der Satz der Stufe (``papers.REMINDER_LEADS``) – auf dem Papier und für die Mail."""
    return _lead(r.level, r.state, r.voucher)


def _lead(level: int, s: InvoiceState, voucher: Voucher) -> str:
    code = voucher.currency
    with tongue.speaking(voucher.language):
        return say(REMINDER_LEADS[level - 1], invoice=s.number, amount=f"{code} {cur.shown(s.open, code)}",
                   due=beleg.written(s.due))


@beleg.spoken
def paper(db: Session, r: ReminderDraft, number_: Optional[str]) -> str:
    """►► **Das Papier der Mahnung** – Wort der Stufe, Faden «Auftrag | Rechnung <Nr>», gross «Rechnung
    <Nr> vom <Datum>», Fällig seit, Offen, Neue Frist, der Satz der Stufe, Zahlteil über den offenen
    Betrag mit der Referenz der Rechnung. ◄◄"""
    company = sites.require_own(db, r.order.company_object_id)
    code = r.voucher.currency
    billed = say("Rechnung {number} vom {day}", number=r.state.number, day=beleg.written(r.state.doc_date))
    big = f'<p style="font:600 22px/1.3 var(--display);margin:0 0 6mm">{billed}</p>'
    text = "".join(f"<p>{escape(p)}</p>" for p in lead(r).split("\n\n"))
    facts = [(say("Fällig seit"), clock.day(r.state.due)), (say("Offen"), f"{code} {cur.shown(r.state.open, code)}"),
             (say("Neue Frist"), clock.day(r.pay_until))]
    doc = a4.Doc(word=say(r.word), number=number_ or say(invoices.NO_NUMBER), to=beleg.addressee(r.bill),
                 day=clock.day(r.doc_date),
                 refs=[(say("Auftrag"), objects.obj_nr(r.order.object_id)), (say("Rechnung"), r.state.number)],
                 facts=facts, letter=big + text, currency=code,
                 payslip=invoices._payslip(r, company, r.state.number), sender=invoices.sender_of(company))
    return a4.render(doc)


def preview(db: Session, order_nr: int, data: Any) -> dict[str, Any]:
    """Die Mahnung, wie sie entstünde – ohne Nummer; nichts gespeichert."""
    r = draft(db, order_nr, data)
    return {"word": r.word, "number": None, "html": paper(db, r, None),
            "gross": cur.money(r.state.open, r.voucher.currency), "period": r.doc_date,
            "document_object_id": None, "journal_no": None}


def release(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> tuple[Reminder, Document]:
    """►►► **Mahnung stellen** – Nummer, Papier (Feld ``money.reminder``, Teil
    ``money:reminder-<Rechnungsnr>-<Stufe>``), Zeile ``reminders`` mit offenem Betrag und Frist; kein
    Geldereignis. Geprüft unter der Sperre des Belegs; dieselbe Stufe zweimal hält die Datenbank ab. ◄◄◄"""
    if actor is not None:
        policy.require(actor, "money.issue")
    beleg.lock(db, beleg.order_of(db, order_nr))
    r = draft(db, order_nr, data)
    nr = objects.next_object_id(db, "document")
    number_ = objects.obj_nr(nr)
    party = r.order.party_object_id
    doc, _ = documents.file(
        db, raw=paper(db, r, number_).encode("utf-8"), filename=f"{r.word}-{number_}.html",
        mime="text/html", art=r.word, name=f"{r.word} {number_} {r.bill.get('name') or objects.obj_nr(party)}",
        source="invoice", actor=actor, object_id=nr,
        refs=[documents.RefIn(object_id=r.order.object_id, field=FIELD,
                              part=f"money:reminder-{r.state.number}-{r.level}"),
              documents.RefIn(object_id=party)],
        facts={r.word: number_, "Rechnung": r.state.number, "Auftrag": objects.obj_nr(r.order.object_id),
               "Offen": f"{r.voucher.currency} {cur.shown(r.state.open, r.voucher.currency)}",
               "Neue Frist": r.pay_until.isoformat()})
    row = Reminder(money_event_id=r.state.event.id, level=r.level, document_id=doc.id,
                   open_amount=r.state.open, currency=r.voucher.currency, pay_until=r.pay_until,
                   created_by=actor.id if actor is not None else None)
    db.add(row)
    db.flush()
    log.event(db, "money.reminder", r.order.object_id,
              {"document": nr, "invoice": r.state.number, "level": r.level})
    return row, doc


def pause(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> ReminderPause:
    """►► **«Nicht mahnen bis»** – ein Tag mit Grund an einer offenen Rechnung (Zahlungsvereinbarung, Reklamation,
    Konkurs); ohne Tag wird wieder gemahnt. Solange er gilt, ruhen Mahnung und Betreibung samt ihren Aufgaben; offen
    und fällig bleibt sie. ◄◄"""
    if actor is not None:
        policy.require(actor, "money.issue")
    order = beleg.order_of(db, order_nr)
    beleg.lock(db, order)
    s = _state(db, order, beleg.voucher_of(db, order), data.invoice)
    today = clock.today()
    why = money.pause_problem(data.until, data.reason, owed=s.owed, paused=s.paused(today), today=today)
    if why:
        raise Invalid(why[1], field=why[0])
    row = ReminderPause(money_event_id=s.event.id, until=data.until, reason=(data.reason or "").strip() or None,
                        created_by=actor.id if actor is not None else None)
    db.add(row)
    db.flush()
    return row


def paper_for_mail(db: Session, actor: UserProfile, order_nr: int, data: Any, preview_only: bool
                   ) -> Document:
    """«Freigeben und senden» für die Mahnung (``data.reminder``) – in der Vorschau nur ein Papier ohne
    Nummer."""
    if data.reminder is None:
        raise Invalid("Welche Rechnung gemahnt wird, fehlt (`reminder`).", field="reminder")
    if preview_only:
        r = draft(db, order_nr, data.reminder)
        return Document(object_id=None, art=r.word, name=invoices.NO_NUMBER, mime="text/html",
                        source="invoice", viewers=None)
    return release(db, actor, order_nr, data.reminder)[1]


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """M4: das Papier einer Mahnung ist ein Beleg (auch in einer Betreibung) – nie abgelöst, nie gelöscht."""
    if db.query(Reminder.id).filter(Reminder.document_id == doc.id).first() is None:
        return None
    return (f"Die {doc.art} {objects.obj_nr(doc.object_id)} ist gestellt – ihr Papier wird nie abgelöst "
            f"und nie gelöscht.")


# ---------------------------------------------------------------------------
# Was der Abschnitt zeigt
# ---------------------------------------------------------------------------

def collect_part(s: InvoiceState) -> str:
    """Der Teil des Zahlungsbefehls im Feld «Betreibung» – ``money:collect-<Rechnungsnr>``."""
    return f"money:collect-{s.number}"


def out(db: Session, s: InvoiceState, voucher: Voucher, today: date, viewer: Optional[UserProfile] = None
        ) -> dict[str, Any]:
    """Je Rechnung: ihr Stand (``money.invoice_state``), offen, gestellte Mahnungen, die nächste Stufe und ob
    sie geht (``may_remind`` / ``remind_why``), und ob der Zahlungsbefehl abzulegen ist (``may_collect`` mit
    ``collect_part`` – dieselbe Regel wie die Aufgabe «Betreibung», ``money.collect_due``)."""
    nxt = s.next
    docs = {d.id: d.object_id for d in db.query(Document).filter(
        Document.id.in_([r.document_id for r in s.sent]))} if s.sent else {}
    why = s.problem(today) or policy.problem(viewer, "money.issue")
    overdue = s.owed and today > s.due
    collect = False
    if policy.may(viewer, "money.payment") and not s.paused(today) and money.collect_due(owed=s.owed, sent=s.fristen, today=today):
        order = _orders(db, [voucher]).get(voucher.id)
        collect = order is not None and (order, collect_part(s)) not in _filed(db, [order])
    return {"open": cur.money(s.open, voucher.currency), "due": s.due,
            "overdue": overdue,
            "state": money.invoice_state(gross=s.gross, credited=s.credited, open_=s.open, overdue=overdue),
            "may_collect": collect, "collect_part": collect_part(s) if collect else None,
            "reminders": [{"level": r.level, "word": money.REMIND_LEVELS[r.level - 1], "pay_until": r.pay_until,
                           "document_object_id": docs.get(r.document_id)} for r in s.sent],
            "reminder": {"level": nxt.level, "word": nxt.word, "since": nxt.since,
                         "lead": _lead(nxt.level, s, voucher)} if nxt else None,
            "paused_until": s.pause.until if s.paused(today) else None,
            "pause_reason": s.pause.reason if s.paused(today) else None,
            "may_pause": s.owed and policy.problem(viewer, "money.issue") is None,
            "may_remind": why is None, "remind_why": why if s.owed else None}


def hint(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Lieferstopp als Hinweis** (Entscheid 9) – ab der 2. Mahnung an einer noch offenen Rechnung
    eines **anderen** Auftrags derselben Partei der Satz «2. Mahnung offen: Rechnung … – vor einer
    Lieferung klären»; sonst ``None``. ◄◄"""
    rows = (db.query(MoneyEvent.voucher_id).join(Reminder, Reminder.money_event_id == MoneyEvent.id)
            .filter(MoneyEvent.party_object_id == order.party_object_id, Reminder.level >= 2)
            .distinct().all())
    ids = [vid for (vid,) in rows if voucher is None or vid != voucher.id]
    if not ids:
        return None
    vouchers = db.query(Voucher).filter(Voucher.id.in_(ids), Voucher.direction == money.IN).all()
    worst = None
    for found in states(db, vouchers).values():
        for s in found:
            if s.owed and len(s.sent) >= 2 and (worst is None or len(s.sent) > len(worst.sent)):
                worst = s
    return money.delivery_hint(money.REMIND_LEVELS[len(worst.sent) - 1], worst.number) if worst else None


# ---------------------------------------------------------------------------
# Aufgaben: mahnen · Betreibung
# ---------------------------------------------------------------------------

def _orders(db: Session, vouchers: list[Voucher]) -> dict[int, int]:
    ids = [v.order_id for v in vouchers if v.order_id]
    if not ids:
        return {}
    by = {o.id: o.object_id for o in db.query(Order).filter(Order.id.in_(ids))}
    return {v.id: by[v.order_id] for v in vouchers if v.order_id in by}


def _filed(db: Session, order_ids: list[int]) -> set[tuple[int, str]]:
    """Wo der Zahlungsbefehl schon liegt – (Auftrag, Teil) im Feld ``money.collection``."""
    if not order_ids:
        return set()
    return {(r.object_id, r.part or "") for r in db.query(DocumentRef).filter(
        DocumentRef.object_id.in_(order_ids), DocumentRef.field == COLLECTION, DocumentRef.is_active.is_(True))}


def _tasks(db: Session) -> list[tasks.Task]:
    """Aufgabe «mahnen» (``money-due:<Beleg>``, Datum = ab wann die nächste Stufe geht – nur wenn sie
    heute geht) und «Betreibung» (``money-collect:<Rechnungsnr>``, Frist der Letzten Mahnung vorbei und
    noch offen, bis ein Dokument im Feld «Betreibung» liegt, Datum = Frist + 1). Kandidaten sind die Belege
    mit einer fälligen Rechnung (``payments._OPEN_SQL``, EINE Abfrage), dann drei Abfragen für alle."""
    from . import payments
    today = clock.today()
    ids = {r["voucher"] for r in payments._open_rows(db, due_before=today)}
    if not ids:
        return []
    vouchers = db.query(Voucher).filter(Voucher.id.in_(list(ids))).all()
    orders = _orders(db, vouchers)
    filed = _filed(db, list(orders.values()))
    out: list[tasks.Task] = []
    for vid, found in states(db, vouchers).items():
        order = orders.get(vid)
        if order is None:
            continue
        ready = [s.since(s.next.since) for s in found if s.next is not None and s.problem(today) is None]
        if ready:
            out.append(tasks.Task(key=f"money-due:{vid}", object_id=order, part=PART,
                                  competence=comp.BUERO, since=tasks.start_of(min(ready))))
        for s in found:
            if not s.paused(today) and money.collect_due(owed=s.owed, sent=s.fristen, today=today) \
                    and (order, collect_part(s)) not in filed:
                out.append(tasks.Task(key=f"money-collect:{s.number}", object_id=order, part=PART,
                                      competence=comp.BUERO,
                                      since=tasks.start_of(s.since(s.fristen[-1] + timedelta(days=1)))))
    return out


def _collection(db: Session, actor: UserProfile, doc: Document, object_id: int, part: Optional[str],
                extra: dict[str, Any]) -> str:
    """Das Feld «Betreibung» (der Zahlungsbefehl) – nur an einem Auftrag, Teil ``money:collect-<Rechnungsnr>``
    einer seiner Rechnungen; wer Geld bucht (``money.payment``)."""
    from ..domain import policy
    policy.require(actor, "money.payment")
    order = db.query(Order).filter(Order.object_id == object_id).first()
    if order is None:
        raise NotFound(f"{objects.obj_nr(object_id)} ist kein Auftrag – der Zahlungsbefehl gehört an den "
                       f"Auftrag der Rechnung.")
    nr = (part or "").removeprefix("money:collect-")
    if not any(s.number == nr for s in of_voucher(db, beleg.voucher_of(db, order))):
        raise Invalid(f"Der Zahlungsbefehl braucht die Rechnung (Teil «money:collect-<Rechnungsnr>») – «{part}» "
                      f"ist keine Rechnung des Auftrags {objects.obj_nr(object_id)}.", field="part")
    return f"money:collect-{nr}"


tasks.source(lambda db, staff, now: _tasks(db))
fields.handler(COLLECTION, _collection)
documents.FROZEN.append(_frozen)
