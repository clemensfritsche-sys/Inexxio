"""►►► **Lohn im Journal und die zweite Person** (Bauplan E7, R69, Tor T11). ◄◄◄

* **Geldereignisse des Lohns** – im selben Journal wie Rechnung und Zahlung (lückenlose Journalnummer je
  Gesellschaft, Periode, Tor T13), aber **ohne Beträge**: die Beträge stehen nur in den Abrechnungen (``wage_slips``)
  und Zeilen (``pay_lines``), die das Log geheim hält; ein Geldereignis trägt keine ``money_lines``. So sieht der
  Verlauf der Gesellschaft, dass ein Lohnlauf stattfand, nie wie viel.
  ``payroll`` je Freigabe (die Abrechnungen zeigen darauf, ``wage_slips.money_event_id``) · ``payment_file`` je
  Zahlungsdatei (ihr Dokument) · ``expenses`` je bestätigte Quittung (ihr Dokument, die Person als Partei).
* **Die zweite Person** (``set_checker``, nur Admin): wer an der Gesellschaft steht, gibt jede Zahlungsdatei frei –
  mit der Unterschrift unter dem Papier **«Zahlungsauftrag»** (``make_order``: je Person Name, Konto, Betrag, das
  Total, der Tag der Ausführung; ein Block für sie, das Schloss für sie und wer ihn erstellt). Steht niemand da,
  entsteht die Datei allein (Inhaber 21.12.2026). Unterschrieben wird wie jedes Papier: im ERP, wer Personal ist,
  sonst über den Link einer Mail («Anfragen» an der Liste der Unterzeichner).
* **Tor T11** (``require_second`` → ``domain/pay_check``): die Datei entsteht nur aus dem jüngsten Auftrag des
  Monats, unterschrieben, für genau das, was die Datei jetzt zahlen würde: dieselben Abrechnungen, und je Zahlung
  derselbe Name, dasselbe Konto, derselbe Betrag, alles vom selben Konto der Gesellschaft (``pay_check.payouts``).
* **Die zweite Person braucht keine Rechte**: sie sieht allein dieses Papier (``access``, Schloss) und hat die Aufgabe
  «Zahlungsauftrag unterschreiben» (``waiting`` → ``services/tasks``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import gates, policy
from ..domain import iban as ib
from ..domain import pay_check as pc
from ..domain import payroll as pr
from ..domain.errors import Invalid, NotFound, Rejected
from ..models import CompanySettings, Document, MoneyEvent, PayLine, UserProfile
from . import journal, pay_slips, people, sites

#: Das Feld des Zahlungsauftrags an der Gesellschaft (Teil ``pay:<Monat>-order-<n>``).
ORDER_FIELD = "pay.order"
ORDER_ART = "Zahlungsauftrag"


# ---------------------------------------------------------------------------
# Geldereignisse – ohne Beträge
# ---------------------------------------------------------------------------

def _event(db: Session, actor: UserProfile, company: int, kind: str, day: date, *,
           document_id: Optional[int] = None, party: Optional[int] = None, booking_no: int = 1) -> MoneyEvent:
    return journal.event(db, actor, company, kind, day, document_id=document_id, party_object_id=party, booking_no=booking_no)


def payroll_event(db: Session, actor: UserProfile, company: int, month: date) -> MoneyEvent:
    """►► **Ein Lohnlauf** – am Zahltag des Monats (Belegdatum), gebucht in dessen Periode oder, ist sie zu, in
    der nächsten offenen (R66). ◄◄"""
    day = pr.payday(month, pay_slips.holidays_of(db, company, month.year))
    return _event(db, actor, company, "payroll", day)


def file_event(db: Session, actor: UserProfile, company: int, doc: Document, day: date) -> MoneyEvent:
    """►► **Eine Zahlungsdatei** – am Tag ihrer Ausführung, mit ihrem Dokument. ◄◄"""
    return _event(db, actor, company, "payment_file", day, document_id=doc.id)


def expense_event(db: Session, actor: UserProfile, company: int, person: int, doc: Document,
                  day: date, booking_no: int = 1) -> MoneyEvent:
    """►► **Bestätigte Spesen** – am Tag der Quittung, mit ihrem Dokument, die Person als Partei. ◄◄"""
    return _event(db, actor, company, "expenses", day, document_id=doc.id, party=person, booking_no=booking_no)


def void_expense(db: Session, actor: UserProfile, line: PayLine) -> None:
    """Eine zurückgenommene Spesenzeile: die Gegenbuchung zu ihrer Bestätigung – in der Periode von heute."""
    row = db.query(MoneyEvent).filter(MoneyEvent.kind == "expenses", MoneyEvent.document_id == line.document_id,
                                       MoneyEvent.booking_no == line.booking_no).first()
    if row is not None:
        journal.offset(db, actor, row, "Spesenzeile zurückgenommen")


# ---------------------------------------------------------------------------
# Die zweite Person
# ---------------------------------------------------------------------------

def checker_of(db: Session, firm: CompanySettings) -> Optional[UserProfile]:
    """Die zweite Person der Gesellschaft – oder ``None`` (die Datei entsteht allein)."""
    oid = firm.pay_checker_object_id
    return people.by_object_id(db, oid) if oid else None


def checker_problem(person: Optional[UserProfile]) -> Optional[str]:
    """Warum diese Person nicht die zweite sein kann – ohne E-Mail erreicht sie kein Auftrag."""
    if person is not None and not person.email:
        return (f"«{person.display_name}» hat keine E-Mail – ohne sie erreicht der Zahlungsauftrag die Person "
                f"nicht.")
    return None


def set_checker(db: Session, actor: UserProfile, company: int, person: Optional[int]) -> CompanySettings:
    """►►► **Wer Zahlungsdateien als zweite Person freigibt** – nur der Admin; leer heisst: allein. ◄◄◄"""
    policy.require(actor, "pay.admin")
    firm = sites.require_own(db, company)
    locks.xact(db, locks.PAYROLL, company)
    who = None
    if person is not None:
        who = people.by_object_id(db, person)
        if who is None:
            raise NotFound(f"Eine Person {person} gibt es nicht.")
        why = checker_problem(who)
        if why is not None:
            raise Invalid(why, field="person")
    firm.pay_checker_object_id = who.object_id if who else None
    db.flush()
    return firm


# ---------------------------------------------------------------------------
# Der Zahlungsauftrag
# ---------------------------------------------------------------------------

def order_part(month: date, n: int) -> str:
    return f"pay:{month:%Y-%m}-order-{n}"


def orders_of(db: Session, company: int, month: date) -> list:
    """Die Zahlungsaufträge des Monats (Ereignisse ``pay.order``) – der jüngste zuletzt."""
    return pay_slips.events(db, company, "pay.order", month)


def _payouts(firm: CompanySettings, payments: Iterable) -> str:
    return pc.payouts(((p.creditor.name, p.creditor.iban, p.amount) for p in payments), firm.iban or "")


def _latest(db: Session, company: int, month: date, checker: Optional[int]):
    """Der jüngste Auftrag des Monats: (was er zeigt, sein Dokument, die Unterschrift der zweiten Person) – oder ``None``."""
    from . import documents
    orders = orders_of(db, company, month)
    if not orders:
        return None
    last = orders[-1].payload
    doc = db.query(Document).filter(Document.object_id == last["document"]).first()
    if doc is None or doc.deleted_at is not None:
        return None
    sigs = documents.signatures_of(db, [doc.id])[doc.id]
    return last, doc, next((s for s in sigs if s.person_object_id == checker), None)


def order_state(db: Session, company: int, month: date, slip_ids: list[int], checker: Optional[int],
                payments: Optional[list] = None) -> tuple[pc.Order, Optional[Document]]:
    """►► **Der Stand des jüngsten Auftrags** für die offenen Auszahlungen – unterschrieben gilt nur, wenn die zweite Person
    von heute unterschrieben hat und der Auftrag genau diese Zahlungen zeigt: dieselben Abrechnungen, je Zahlung Name, Konto,
    Betrag, alle vom selben Konto der Gesellschaft. ◄◄ ``payments`` aus ``payroll.pending``; ohne sie fragt die Funktion dort selbst. Ein Auftrag ohne Prüfsumme (von
    früher) gilt als geändert – ein neuer, dann stimmt er."""
    from . import payroll
    found = _latest(db, company, month, checker)
    if found is None:
        return pc.Order("none"), None
    last, doc, mine = found
    if mine is not None and mine.declined_at is not None:
        return pc.Order("declined", doc.object_id), doc
    firm = sites.require_own(db, company)
    if payments is None:
        payments = payroll.pending(db, firm, month).payments
    if (sorted(last["slips"]) != sorted(slip_ids) or last.get("payouts") != _payouts(firm, payments)
            or last.get("checker") != checker):
        return pc.Order("changed", doc.object_id), doc
    if mine is not None and mine.signed_at is not None and mine.sha256 == doc.sha256:
        return pc.Order("signed", doc.object_id), doc
    return pc.Order("waiting", doc.object_id), doc


def require_second(db: Session, actor: UserProfile, firm: CompanySettings, month: date,
                   todo) -> Optional[int]:
    """►►► **Tor T11** – ohne zweite Person offen; sonst nur mit ihrem unterschriebenen Auftrag für genau diese
    Auszahlungen. Gibt die Nummer des Auftrags zurück (oder ``None``). ◄◄◄"""
    checker = checker_of(db, firm)
    if checker is None:
        gates.require("T11", None, False, pc.Order("none"))
        return None
    order, _ = order_state(db, firm.object_id, month, todo.slip_ids, checker.object_id, todo.payments)
    gates.require("T11", checker.display_name, actor.object_id == checker.object_id, order)
    return order.number


def make_order(db: Session, actor: UserProfile, company: int, month: date) -> Document:
    """►►► **Zahlungsauftrag erstellen** – das Papier für die zweite Person: je Auszahlung Name, Konto und Betrag,
    das Total und der Tag der Ausführung; ein Block für ihre Unterschrift. ◄◄◄ Nur mit zweiter Person; ein neuer
    Auftrag ersetzt den alten (der alte gilt nicht mehr – ``order_state`` liest den jüngsten). Committet nicht."""
    from . import documents, log, payroll
    firm = payroll.require_company(db, actor, company)
    locks.xact(db, locks.PAYROLL, company)
    checker = checker_of(db, firm)
    if checker is None:
        raise Invalid("An dieser Gesellschaft ist keine zweite Person gesetzt – die Zahlungsdatei entsteht allein.",
                      field="month")
    if checker.object_id == actor.object_id:
        raise Invalid(pc.second_problem(checker.display_name, True, pc.Order("none")) or "", field="month")
    todo = payroll.pending(db, firm, month)
    order, _ = order_state(db, company, month, todo.slip_ids, checker.object_id, todo.payments)
    if order.state in ("waiting", "signed"):
        raise Invalid(f"Für diese Auszahlungen gibt es schon den Zahlungsauftrag {order.number}.", field="month")
    n = len(orders_of(db, company, month)) + 1
    # Der n-te Auftrag trägt seine Zahl im Titel – sonst wäre ein neuer mit demselben Inhalt dieselbe Datei und damit
    # dasselbe (abgelehnte) Dokument.
    html = _order_html(db, firm, checker, month, todo, n)
    doc, _ = documents.file(db, raw=html.encode("utf-8"), filename=f"zahlungsauftrag-{month:%Y-%m}-{n}.html",
                            mime="text/html", art=ORDER_ART, name=f"Lohnzahlungen {_month(month)}"
                            + (f" ({n})" if n > 1 else ""), source="pay", refs=[], actor=actor,
                            viewers=[actor.object_id, checker.object_id],
                            facts={"month": f"{month:%Y-%m}", "n": n})
    documents.set_field(db, document_object_id=doc.object_id, object_id=company, part=order_part(month, n),
                        field=ORDER_FIELD)
    log.event(db, "pay.order", company, {"month": f"{month:%Y-%m}", "n": n, "document": doc.object_id,
                                         "slips": todo.slip_ids, "payouts": _payouts(firm, todo.payments),
                                         "checker": checker.object_id})
    return doc


@dataclass(frozen=True)
class Waiting:
    """Ein Zahlungsauftrag, der auf die Unterschrift der zweiten Person wartet."""
    company: int
    month: str
    document: int
    checker: int
    since: datetime
    execution: date
    viewers: tuple[int, ...]


def waiting(db: Session) -> list[Waiting]:
    """►►► **Welche Aufträge auf die zweite Person warten** – die Aufgabe, ohne Beträge. ◄◄◄ Je Monat der jüngste Auftrag an
    die Person, die heute gesetzt ist, nicht unterschrieben, nicht abgelehnt, und die offenen Auszahlungen sind noch die auf
    dem Papier: was nicht mehr gilt, unterschreibt niemand."""
    from . import payroll
    out = []
    for firm in db.query(CompanySettings).filter(CompanySettings.is_own.is_(True), CompanySettings.is_active.is_(True),
                                                 CompanySettings.pay_checker_object_id.isnot(None)).all():
        last = {e.payload["month"]: e for e in pay_slips.events(db, firm.object_id, "pay.order")}
        for month, event in sorted(last.items()):
            day = payroll.month_of(month)
            found = _latest(db, firm.object_id, day, firm.pay_checker_object_id)
            if found is None or (found[2] is not None and (found[2].signed_at or found[2].declined_at)):
                continue                                   # weg, unterschrieben oder abgelehnt
            try:
                todo = payroll.pending(db, firm, day)
            except Rejected:
                continue                                   # nichts mehr offen, oder es hält an
            state, doc = order_state(db, firm.object_id, day, todo.slip_ids, firm.pay_checker_object_id, todo.payments)
            if state.state == "waiting":
                out.append(Waiting(firm.object_id, month, doc.object_id, firm.pay_checker_object_id, event.at,
                                   todo.execution, tuple(doc.viewers or ())))
    return out


def _month(month: date) -> str:
    from . import payroll_docs
    return payroll_docs.month_word(month)


def _order_html(db: Session, firm: CompanySettings, checker: UserProfile, month: date, todo, n: int) -> str:
    """Das Papier «Zahlungsauftrag» – ein verfasstes Papier (dieselbe Vorlage), ein Block für die zweite Person. **Das Konto
    steht ganz da**: sie prüft genau das, was die Datei zahlt; das Papier sehen nur sie und der Admin."""
    from . import a4, legal, payroll_docs
    owner = sites.legal_name(firm) or ""
    total = sum((p.amount for p in todo.payments), Decimal("0"))
    rows = [("li", f"{p.creditor.name}, {ib.grouped(ib.compact(p.creditor.iban))}: CHF {payroll_docs.chf(p.amount)}")
            for p in todo.payments]
    kind = "Schlussabrechnung" if todo.final else "Lohn"
    w = a4.Writing(word=ORDER_ART, title=f"Lohnzahlungen {_month(month)}" + (f" ({n})" if n > 1 else ""), day=clock.day(clock.today()),
                   intro=[f"{owner} zahlt den {kind} {_month(month)} an {len(todo.payments)} "
                          f"{'Person' if len(todo.payments) == 1 else 'Personen'}, zusammen CHF "
                          f"{payroll_docs.chf(total)}, ausgeführt am {clock.written(todo.execution)}"
                          + (f", vom Konto {ib.grouped(firm.iban)}." if firm.iban else "."),
                          "Die Zahlungsdatei entsteht erst mit der Unterschrift unten und zahlt genau, was hier "
                          "steht."],
                   sections=[legal.Section(title="Auszahlungen", blocks=rows)])
    return a4.written(w, sender=legal.sender_line(legal.values_of(firm)), signers=[
        a4.Sign(object_id=checker.object_id, name=checker.display_name or checker.email or "",
                party="Freigegeben als zweite Person", firm=owner)])
