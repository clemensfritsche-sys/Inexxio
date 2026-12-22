"""►►► **Kontenplan gegenlesen lassen und Monate festschreiben – EINE Stelle** (Buchhaltung 3b). ◄◄◄

**Der Kontenplan** (``make_plan``): ein Papier mit den offenen Fragen, den Konten, der Übersetzung und der Beispielfirma, für eine
Person von aussen. Gegengelesen ist er mit ihrer Unterschrift, und nur solange er genau so im Code steht (``ledger_plan.checksum``)
– das ist der ganze Schalter: ohne sie bleibt alles eine Ansicht.

**Festschreiben** (``post_due``): Monat für Monat ohne Lücke werden die Buchungen gespeichert (``ledger_posts``, append-only), je Monat
eine Prüfsumme über seine Buchungen und den Monat davor. Es geschieht mit «Abschliessen» und mit der Freigabe der MWST; was fehlt,
hält es an und steht als Satz da – **das Abschliessen und die MWST hält es nie auf**. Danach ändert kein Code und keine Eingabe den
Monat mehr: was später dazukommt, steht im nächsten.

Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, report
from ..domain import accounts as ac
from ..domain import currency as cur
from ..domain import errors, policy
from ..domain import ledger as lg
from ..domain import ledger_plan as plan
from ..domain.errors import Conflict, Invalid
from ..models import (BankAccount, BankLine, CompanySettings, Document, LedgerClosing, LedgerPost, Log, MoneyEvent,
                      UserProfile)
from . import a4, assets, bank, bank_explain, documents, legal, log, people, periods, sites, tasks
from .ledger import About, Book

FIELD = "books.plan"
ART = "Kontenplan"
#: Der Abschnitt an der Gesellschaft (``data-todo``).
PART = "bilanz"
PLAN, POSTED = "books.plan", "books.posted"
#: Bis dann soll der Kontenplan gegengelesen sein (Etappen 1 bis 3 vor dem 31.5.2027).
PLAN_DUE = date(2027, 2, 1)


# ---------------------------------------------------------------------------
# Der Kontenplan auf Papier
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Plan:
    """Der Stand des jüngsten Papiers: ``none`` · ``waiting`` · ``declined`` · ``changed`` · ``signed``."""

    state: str
    person: Optional[str] = None
    number: Optional[int] = None
    document_id: Optional[int] = None


def plans(db: Session, companies: Iterable[int]) -> dict[int, Plan]:
    """►► **Wo der Kontenplan je Gesellschaft steht** – eine feste Zahl Abfragen. ◄◄ Unterschrieben gilt nur, was die gewählte
    Person genau so unterschrieb (oder ein abgelegtes, von Hand unterschriebenes Papier) und der Code heute noch sagt."""
    ids = list(companies)
    last = {nr: p for nr, p in db.query(Log.object_id, Log.payload).filter(
        Log.event == PLAN, Log.object_id.in_(ids)).order_by(Log.id)}
    docs = {d.object_id: d for d in db.query(Document).filter(
        Document.object_id.in_([p["document"] for p in last.values()]))} if last else {}
    sigs = documents.signatures_of(db, [d.id for d in docs.values()]) if docs else {}
    at = documents.hanging_at(db, [d.id for d in docs.values()]) if docs else {}
    out = {}
    for nr in ids:
        p = last.get(nr)
        doc = docs.get(p["document"]) if p else None
        if p is None or doc is None or doc.deleted_at is not None:
            out[nr] = Plan("none")
            continue
        mine = next((s for s in sigs[doc.id] if s.person_object_id == p["person"]), None)
        signed = at[doc.id] is not None or (mine is not None and mine.signed_at is not None and mine.sha256 == doc.sha256)
        state = ("declined" if mine is not None and mine.declined_at is not None else "changed" if p["plan"] != plan.checksum()
                 else "signed" if signed else "waiting")
        out[nr] = Plan(state, p["name"], doc.object_id, doc.id)
    return out


def make_plan(db: Session, actor: UserProfile, object_id: int, person: int) -> Document:
    """►►► **Das Papier zum Gegenlesen erstellen** – für eine Person von aussen mit E-Mail. ◄◄◄ Gebeten wird sie wie bei jedem
    Papier: am Dokument mit «Anfragen»."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    nr = company.object_id
    locks.xact(db, locks.JOURNAL, nr)
    who = people.by_object_id(db, person)
    if who is None:
        raise Invalid(f"Eine Person {person} gibt es nicht.", field="person")
    if policy.is_staff(who):
        raise Invalid(f"«{who.display_name}» gehört zu uns – gegenlesen soll jemand von aussen, der Buchhaltung kennt.", field="person")
    if not who.email:
        raise Invalid(f"«{who.display_name}» hat keine E-Mail – ohne sie erreicht das Papier die Person nicht.", field="person")
    found = plans(db, [nr])[nr]
    if found.state == "signed":
        raise Conflict("Der Kontenplan ist genau so schon gegengelesen.", code="signed")
    n = db.query(Log.id).filter(Log.event == PLAN, Log.object_id == nr).count() + 1
    name = f"Kontenplan {sites.legal_name(company)}" + (f" ({n})" if n > 1 else "")
    doc, _ = documents.file(db, raw=_html(company, who, name).encode("utf-8"), filename=f"kontenplan-{nr}-{n}.html", mime="text/html",
                            art=ART, name=name, source="books", refs=[], actor=actor, viewers=[actor.object_id, who.object_id],
                            facts={"plan": plan.checksum()})
    documents.set_field(db, document_object_id=doc.object_id, object_id=nr, part=f"books:plan-{n}", field=FIELD)
    log.event(db, PLAN, nr, {"document": doc.object_id, "person": who.object_id, "name": who.display_name or who.email,
                             "plan": plan.checksum()})
    return doc


def _money(chf: Any) -> str:
    return f"{chf:,.2f}".replace(",", "'")


def _html(company: CompanySettings, who: UserProfile, name: str) -> str:
    """Das Papier: zuerst die Fragen, dann Konten, Übersetzung und die Beispielfirma, zuletzt der Block."""
    groups = []
    for key, g in ac.GROUPS.items():
        rows = []
        for nr, a in ac.ACCOUNTS.items():
            if a.group == key:
                more = ". ".join(x for x in (a.hint, f"Daher: {plan.used_for(nr)}" if plan.used_for(nr) else "") if x)
                rows.append(("li", f"{nr} {a.name}" + (f" ({more})" if more else "")))
        groups.append(legal.Section(title=f"{g.word} – {g.law}", blocks=rows))
    story = [("li", f"{text}: " + ", ".join(f"{'Soll' if chf > 0 else 'Haben'} {a} {_money(abs(chf))}" for a, chf in sorted(moves, key=lambda m: m[1] < 0)))
             for text, moves in plan.example()]
    ends = [("li", f"{a} {ac.ACCOUNTS[a].name}: {'Soll' if chf > 0 else 'Haben'} {_money(abs(chf))}")
            for a, chf in plan.totals(plan.example()).items()]
    w = a4.Writing(
        word=ART, title=name, day=clock.day(clock.today()),
        intro=[f"Das ERP von {sites.legal_name(company)} übersetzt jeden Geschäftsfall selbst in Buchungen. Bevor es Monate "
               f"festschreibt, liest eine Person von aussen Konten und Übersetzung gegen.",
               "Mit der Unterschrift bestätigen Sie: Der Plan ist für einen Abschluss nach OR 957 bis 960 brauchbar, und die "
               "Beispielfirma ist richtig gebucht. Es ist keine Prüfung der Bücher.",
               f"Prüfsumme dieses Plans: {plan.checksum()[:16]}. Ändert sich der Plan, wird er neu vorgelegt."],
        sections=[legal.Section(title="Offene Fragen", blocks=[("li", q) for q in plan.QUESTIONS]), *groups,
                  legal.Section(title="Beispielfirma: ein Quartal, Vorgang für Vorgang", blocks=story),
                  legal.Section(title="Beispielfirma: Salden danach", blocks=ends)])
    return a4.written(w, sender=legal.sender_line(legal.values_of(company)), signers=[
        a4.Sign(object_id=who.object_id, name=who.display_name or who.email or "", party="Kontenplan gegengelesen", firm="")])


def _frozen(db: Session, doc: Document) -> Optional[str]:
    held = db.query(LedgerClosing.id).filter(LedgerClosing.document_id == doc.id).first()
    return "Nach diesem Kontenplan sind Monate festgeschrieben – das Papier bleibt, wie es ist." if held else None


documents.FROZEN.append(_frozen)


# ---------------------------------------------------------------------------
# Festschreiben
# ---------------------------------------------------------------------------

def end_of(month: date) -> date:
    return lg.next_month(month) - timedelta(days=1)


def due(book: Book) -> list[date]:
    """Die abgeschlossenen Monate, die noch nicht festgeschrieben sind – ab dem ersten mit einer Buchung, ohne Lücke."""
    start = lg.next_month(book.last) if book.last else min((p.period for p in book.derived), default=None)
    out = []
    while start is not None and book.closed is not None and end_of(start) <= book.closed:
        out.append(start)
        start = lg.next_month(start)
    return out


def _digest(previous: Optional[str], month: date, checksum: str, rows: Iterable[tuple[lg.Posting, About]]) -> str:
    body = sorted([p.source, p.account, f"{p.chf:.2f}", a.day.isoformat(), a.journal_no, a.text, a.object_id] for p, a in rows)
    raw = json.dumps([previous, month.isoformat(), checksum, body], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def broken(book: Book) -> Optional[str]:
    """►► **Stimmt die Kette der Prüfsummen?** ◄◄ Sonst der Monat, ab dem sie nicht mehr stimmt."""
    of: dict[date, list[lg.Posting]] = {}
    for p in book.written:
        of.setdefault(p.period, []).append(p)
    previous = None
    for c in book.closings:
        rows = [(p, book.about[p.source]) for p in of.get(c.month, [])]
        if c.previous != previous or c.posts != len(rows) or c.sha256 != _digest(previous, c.month, c.plan, rows):
            return f"Die Prüfsumme von {c.month:%m.%Y} stimmt nicht mehr – Festgeschriebenes ist verändert. Bitte sofort klären."
        previous = c.sha256
    return None


def differs(book: Book) -> Optional[str]:
    """Rechnet der Code von heute einen festgeschriebenen Monat anders – mit demselben Kontenplan –, stimmt etwas nicht."""
    same = {c.month for c in book.closings if c.plan == plan.checksum()}
    found = lg.deviations(book.derived, [p for p in book.written if p.period in same])
    if not found:
        return None
    about = book.about[found[0]]
    return (f"{len(found)} festgeschriebene Buchung{'en rechnen' if len(found) > 1 else ' rechnet'} heute anders, zuerst vom "
            f"{clock.day(about.day)} «{about.text}» – das muss geklärt sein, bevor der nächste Monat festgeschrieben wird.")


def unopened(db: Session, company: int) -> Optional[str]:
    """Beginnt der erste Auszug eines Kontos nicht bei 0, fehlt das Geld davor in der Buchhaltung."""
    for a in bank.accounts_of(db, company):
        chain = bank.chain_of(db, a)
        if chain is not None and chain.opening:
            return (f"Der erste Auszug beginnt am {clock.day(chain.first)} mit {a.currency} {cur.shown(chain.opening, a.currency)}. "
                    f"Zuerst die Auszüge ab der Eröffnung des Kontos einlesen – sonst fehlt dieses Geld in der Bilanz.")
    return None


def assets_gap(db: Session, book: Book) -> tuple[Optional[str], bool]:
    """►► **Stimmt das Konto «Anlagen» mit den Anlagen an den Stücken?** ◄◄ Der Satz, und ob er das
    Festschreiben anhält: steht dort weniger, ist ein Kauf als Aufwand gebucht und zählte doppelt – das hält; steht dort mehr (das
    Gerät ist noch unterwegs, oder niemand schreibt es ab), nicht."""
    listed = assets.book_value(db, book.nr)
    has = lg.balances(book.postings, date.max.replace(day=1)).get(ac.FIXED, Decimal(0))
    if listed == has:
        return None, False
    seen = f"Anlagen: gebucht {cur.shown(has, 'CHF')}, an den Stücken {cur.shown(listed, 'CHF')}."
    if has < listed:
        return f"{seen} Unter «Umbuchen» den Kauf auf «{ac.ACCOUNTS[ac.FIXED].name}» buchen, sonst zählt er doppelt als Aufwand.", True
    return f"{seen} Das Gerät an seinem Stück als Anlage eintragen, sonst wird es nicht abgeschrieben.", False


def halt(db: Session, book: Book, month: date, found: Plan) -> Optional[str]:
    """►►► **Warum dieser Monat noch nicht festgeschrieben werden kann** – oder ``None``. ◄◄◄"""
    if found.state != "signed":
        return "Zuerst liest eine Person von aussen den Kontenplan gegen."
    wrong = lg.unbalanced(book.derived)
    if wrong:
        return f"Soll und Haben sind nicht gleich ({len(wrong)} Buchungen) – die Übersetzung ist falsch."
    gap, holds = assets_gap(db, book)
    return (broken(book) or differs(book) or unopened(db, book.nr) or (gap if holds else None)
            or bank_explain.close_problem(db, book.nr, end_of(month)))


def post_due(db: Session, actor: UserProfile, company: CompanySettings) -> Optional[str]:
    """►►► **Jeden fälligen Monat festschreiben**, einen nach dem anderen – ``None``, sonst der Satz, der anhält. ◄◄◄ Wirft nie,
    und auch nicht wegen eines Fehlers im Code: Abschliessen und MWST gehen weiter, der Abschnitt «Bilanz und Gewinn» zeigt,
    was fehlt; ein Fehler meldet sich beim Betreiber."""
    locks.xact(db, locks.JOURNAL, company.object_id)
    try:
        with db.begin_nested():
            return _post_all(db, actor, company)
    except errors.Rejected as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 – hier darf nichts eine Frist aufhalten
        report.error("Festschreiben gescheitert", company=company.object_id, reason=f"{type(e).__name__}: {e}"[:300])
        return "Das Festschreiben ist an einem Fehler gescheitert – er ist gemeldet. Die Bücher sind trotzdem abgeschlossen."


def _post_all(db: Session, actor: UserProfile, company: CompanySettings) -> Optional[str]:
    book = Book(db, company)
    found = plans(db, [book.nr])[book.nr]
    for month in due(book):
        why = halt(db, book, month, found)
        if why is not None:
            return why
        _write(db, actor, book, month, found)
        book.refresh()
    return None


def _write(db: Session, actor: UserProfile, book: Book, month: date, found: Plan) -> None:
    rows = [(p, book.about[p.source]) for p in book.postings if p.period == month]
    previous = book.closings[-1].sha256 if book.closings else None
    sha = _digest(previous, month, plan.checksum(), rows)
    closing = LedgerClosing(company_object_id=book.nr, month=month, plan=plan.checksum(), document_id=found.document_id,
                            posts=len(rows), sha256=sha, previous=previous, created_by=actor.id)
    db.add(closing)
    db.flush()
    db.add_all(LedgerPost(closing_id=closing.id, source=p.source, account=p.account, chf=p.chf, day=a.day, journal_no=a.journal_no,
                          text=a.text, object_id=a.object_id) for p, a in rows)
    db.flush()
    log.event(db, POSTED, book.nr, {"month": f"{month:%Y-%m}", "posts": len(rows), "sha256": sha, "document": found.number})


def catch_up(db: Session, actor: UserProfile, object_id: int) -> None:
    """«Festschreiben» von Hand – nach dem Gegenlesen oder wenn die Bank nachgezogen ist."""
    policy.require(actor, "costs")
    why = post_due(db, actor, sites.require_own(db, object_id))
    if why is not None:
        raise Conflict(why, code="halt")


def close(db: Session, actor: UserProfile, object_id: int, until: date) -> None:
    """►► **Abschliessen** – die Bücher zu, dann festschreiben, was geht. ◄◄"""
    periods.close(db, actor, object_id, until)
    post_due(db, actor, sites.require_own(db, object_id))


def _kept(db: Session, account: BankAccount) -> bool:
    """Die Zeilen dieses Bankkontos sind festgeschrieben: entfernen geht nicht mehr, nur auflösen."""
    sources = [f"l{i}" for (i,) in db.query(BankLine.id).filter(BankLine.account_id == account.id)]
    return bool(sources) and db.query(LedgerPost.id).filter(LedgerPost.source.in_(sources)).first() is not None


bank.KEPT.append(_kept)


# ---------------------------------------------------------------------------
# Die Aufgabe
# ---------------------------------------------------------------------------

def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«Kontenplan gegenlesen lassen»** – je Gesellschaft mit Geldereignissen, bis er unterschrieben ist. ◄◄"""
    if clock.today() < PLAN_DUE:
        return []
    active = [c.object_id for c in sites.selectable_companies(db)]
    firms = [nr for (nr,) in db.query(MoneyEvent.company_object_id).filter(MoneyEvent.company_object_id.in_(active)).distinct()]
    return [tasks.Task(key=f"books-plan:{nr}", object_id=nr, part=PART, competence=None, since=tasks.start_of(PLAN_DUE), rule="costs")
            for nr, p in plans(db, firms).items() if p.state != "signed"] if firms else []


tasks.source(lambda db, staff, now: _tasks(db))
