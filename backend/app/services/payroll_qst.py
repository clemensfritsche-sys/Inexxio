"""►►► **Die Abrechnung der Quellensteuer und die Fristen des Lohns** (Soll 2a §2, Schnittstellen
§2.4, §3; Plan §10). ◄◄◄

* ``report`` – das Dokument ``pay.qst`` je Kanton und Periode (Spalten von Formular 51.2.11),
  aus den gültigen Abrechnungen; die Bezugsprovision aus der Tarifdatei (``12 PEL``).
* ``period_of`` – Monat oder Quartal laut den Sätzen der Gesellschaft (je Kanton), Frist in Tagen.
* ``akonto`` – «AHV-Akonto bezahlt» (Ereignis ``pay.akonto``): ohne diese Tatsache bliebe die
  Aufgabe für immer.
* ``tasks`` – die Aufgaben des Lohnlaufs an der Gesellschaft (nur Admin, **ohne Beträge**).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import payroll as pr
from ..domain.errors import Conflict, Invalid
from ..models import CompanySettings, PayRate, TimeContract, UserProfile
from . import pay_rates, pay_slips, payroll, people, sites, time_book


@dataclass(frozen=True)
class Period:
    label: str
    start: date
    end: date

    def months(self) -> list[date]:
        out, m = [], self.start
        while m <= self.end:
            out.append(m)
            m = clock.next_month(m)
        return out

    @property
    def last_day(self) -> date:
        return clock.month_end(self.end)

    @property
    def word(self) -> str:
        """Wie die Periode heisst – «Januar 2027» oder «1. Quartal 2027»."""
        if self.start == self.end:
            return f"{clock.MONTHS[self.start.month - 1]} {self.start.year}"
        return f"{(self.start.month - 1) // 3 + 1}. Quartal {self.start.year}"


def period_of(month: date, kind: str) -> Period:
    """Die Periode, in die ``month`` fällt – ``monthly`` («2027-01») oder ``quarterly`` («2027-Q1»)."""
    month = month.replace(day=1)
    if kind == "monthly":
        return Period(f"{month:%Y-%m}", month, month)
    q = (month.month - 1) // 3
    start = date(month.year, 3 * q + 1, 1)
    return Period(f"{month.year}-Q{q + 1}", start, date(month.year, 3 * q + 3, 1))


def qst_part(canton: str, period: Period) -> str:
    return f"pay:qst-{canton}-{period.label}"


def _rows(db: Session, company: int, canton: str, period: Period,
          year: Optional[list] = None) -> list:
    """Die Zeilen der Abrechnung – aus den gültigen Abrechnungen der Periode, Kanton und Gemeinde
    so, wie die Abrechnung sie einfror. ``year``: die gültigen Abrechnungen des Jahres, schon
    geladen (eine Abfrage für alle Perioden)."""
    from . import payroll_docs
    if year is None:
        year = pay_slips.slips(db, company=company, year=period.start.year)
    months = set(period.months())
    by_person: dict[int, list] = {}
    for s in year:
        by_person.setdefault(s.person_object_id, []).append(s)
    out = []
    for s in year:
        q = s.slip.get("qst")
        if q is None or q["canton"] != canton or s.month not in months:
            continue
        person = people.by_object_id(db, s.person_object_id)
        earlier = [x for x in by_person[s.person_object_id] if x.month < s.month]
        start, end = date.fromisoformat(s.slip["from"]), date.fromisoformat(s.slip["to"])
        mutation = [f"E {start:%d.%m.%Y}"] if not earlier else []
        before = earlier[-1].slip.get("qst") if earlier else None
        if before and before["code"] != q["code"]:
            mutation.append(f"TW {s.month:%d.%m.%Y}")
        if end < clock.month_end(s.month):
            mutation.append(f"A {end:%d.%m.%Y}")
        out.append(payroll_docs.QstRow(
            number=person.object_id, born=person.date_of_birth,
            name=", ".join(x for x in (person.last_name, person.first_name) if x) or person.display_name,
            bg=f"{q['own_pct']} / {q['total_pct']}", town=q.get("town", ""),
            mutation=" ".join(mutation), start=start, end=end, gross=Decimal(q["base"]),
            allowances=Decimal(q["allowances"]) + Decimal(q["aperiodic"]),
            income=Decimal(q["income"]), code=q["code"], kids=q["kids"], rate=q["rate"],
            tax=Decimal(q["tax"])))
    return sorted(out, key=lambda r: (r.name, r.start))


def _report_why(db: Session, company: int, canton: str, month: date,
                today: date) -> Optional[tuple[str, str]]:
    """Warum die Abrechnung jetzt nicht geht – (Feld, Satz); ``None``: sie geht."""
    rates = pay_rates.at(db, company, month)
    setting = rates.qst_of(canton) if rates is not None else None
    if setting is None:
        return "canton", f"Der Kanton {canton} fehlt in den Sätzen der Gesellschaft (Quellensteuer)."
    period = period_of(month, setting.period)
    if today <= period.last_day:
        return "month", (f"Die Abrechnung {canton} für {period.word} geht erst nach dem Ende der "
                         f"Periode, ab dem {clock.day(period.last_day + timedelta(days=1))}.")
    tariff = payroll.tariff_of(db, company, canton, period.start.year)
    if tariff is None or tariff.commission_pct("PEL") is None:
        return "canton", (f"Die Quellensteuer-Tarifdatei {canton} {period.start.year} fehlt an der "
                          f"Gesellschaft.")
    return None


def report_problem(db: Session, company: int, canton: str, month: date,
                   today: date) -> Optional[str]:
    """►► **Ob die Abrechnung der Quellensteuer jetzt geht** – erst nach dem Ende der Periode,
    mit dem Kanton in den Sätzen und der Tarifdatei des Jahres. ◄◄ Zweite Form:
    ``assert_report`` (``report`` weist damit ab); die Ansicht des Laufs zeigt den Satz am Knopf."""
    why = _report_why(db, company, canton, month, today)
    return why[1] if why else None


def assert_report(db: Session, company: int, canton: str, month: date, today: date) -> None:
    why = _report_why(db, company, canton, month, today)
    if why is not None:
        raise Invalid(why[1], field=why[0])


def report(db: Session, actor: UserProfile, company: int, canton: str, month: date):
    """►►► **Die Abrechnung der Quellensteuer** eines Kantons für die Periode, in die ``month``
    fällt – ein Dokument im Feld ``pay.qst`` an der Gesellschaft, mit Schloss (nur Admin). ◄◄◄
    Eine neue Fassung derselben Periode löst die vorige ab (beide abgeschlossen). Committet
    nicht."""
    from . import documents, payroll_docs
    firm = payroll.require_company(db, actor, company)
    assert_report(db, company, canton, month, clock.today())
    setting = pay_rates.at(db, company, month).qst_of(canton)
    period = period_of(month, setting.period)
    rows = _rows(db, company, canton, period)
    if not rows:
        raise Invalid(f"In {period.label} hat niemand Quellensteuer {canton}.", field="month")
    tariff = payroll.tariff_of(db, company, canton, period.start.year)
    html = payroll_docs.qst_html(canton=canton, label=period.label, start=period.start,
                                 end=period.last_day, employer=sites.legal_name(firm),
                                 sender=sites.legal_name(firm), debtor=setting.debtor_number,
                                 rows=rows, commission_pct=tariff.commission_pct("PEL"))
    part = qst_part(canton, period)
    old = documents.field_document(db, company, "pay.qst", part)
    doc, _ = documents.file(db, raw=html.encode("utf-8"), filename=f"quellensteuer-{canton}-"
                            f"{period.label}.html", mime="text/html", art="Quellensteuer-Abrechnung",
                            name=f"Quellensteuer {canton} {period.label}", source="pay", refs=[],
                            actor=actor, viewers=[], facts={"canton": canton, "period": period.label})
    payroll.admin_only(db, doc)
    documents.set_field(db, document_object_id=doc.object_id, object_id=company, part=part,
                        field="pay.qst")
    if old is not None and old.id != doc.id:
        documents.replace(db, doc, old.object_id, actor)
    return doc


# ─── AHV-Akonto (Schnittstellen §3) ─────────────────────────────────────────────────────────

AKONTO_DAY = 10


def akonto_period(month: date, monthly: bool) -> Period:
    return period_of(month, "monthly" if monthly else "quarterly")


def akonto_due(period: Period) -> date:
    """Fällig am 10. nach dem Ende der Periode (Merkblatt AHV 2.01)."""
    return clock.next_month(period.end).replace(day=AKONTO_DAY)


def akonto_reported(db: Session, company: int, label: str) -> Optional[datetime]:
    """Wann das AHV-Akonto der Periode ``label`` als bezahlt gemeldet wurde – ``None``: nie."""
    hit = next((e for e in pay_slips.events(db, company, "pay.akonto")
                if e.payload.get("period") == label), None)
    return hit.at if hit is not None else None


def akonto_problem(db: Session, company: int, label: str) -> Optional[str]:
    """►► **Ob sich das AHV-Akonto melden lässt** – je Periode genau einmal. ◄◄ Zweite Form:
    ``assert_akonto`` (``akonto`` weist damit ab, 409 ``reported``)."""
    if not _akonto_label_ok(label):
        return f"«{label}» ist keine Periode (JJJJ-MM oder JJJJ-Qn)."
    at = akonto_reported(db, company, label)
    if at is not None:
        return f"Das AHV-Akonto {label} ist schon als bezahlt gemeldet ({clock.day(at)})."
    return None


def assert_akonto(db: Session, company: int, label: str) -> None:
    why = akonto_problem(db, company, label)
    if why is None:
        return
    if not _akonto_label_ok(label):
        raise Invalid(why, field="period")
    raise Conflict(why, code="reported", field="period")


def assert_period(db: Session, company: int, label: str) -> None:
    """►► **Gibt es diese Periode?** – nicht vor der Übernahme, nicht in der Zukunft, und so lang, wie die
    Gesellschaft abrechnet (Monat oder Quartal) – sonst bliebe die Aufgabe der richtigen offen. ◄◄"""
    if not _akonto_label_ok(label):
        raise Invalid(akonto_problem(db, company, label), field="period")
    year, part = label.split("-")
    start = date(int(year), 3 * int(part[1]) - 2 if part[0] == "Q" else int(part), 1)
    if start < pr.TAKEOVER or start > clock.today():
        raise Invalid(f"Ein AHV-Akonto {label} gibt es (noch) nicht.", field="period")
    rates = pay_rates.at(db, company, start)
    right = akonto_period(start, rates.ahv_akonto_monthly) if rates is not None else None
    if right is not None and right.label != label:
        raise Invalid(f"Diese Gesellschaft rechnet das AHV-Akonto für {right.word} ab ({right.label}), "
                      f"nicht für {label}.", field="period")


#: Höchster Betrag einer Akontorechnung – darüber ist es ein Tippfehler.
AKONTO_MAX = Decimal("10000000")


def amount_problem(amount: Optional[Decimal]) -> Optional[str]:
    """►► **Der Betrag des Akontos** – Pflicht, über 0, auf Rappen (Soll d3 B4, Entscheid 3). ◄◄
    Zweite Form: ``akonto`` weist damit ab (400, Feld ``amount``)."""
    if amount is None:
        return "Der Betrag der Akontorechnung fehlt."
    if amount <= 0 or amount > AKONTO_MAX or amount != amount.quantize(Decimal("0.01")):
        return (f"Der Betrag der Akontorechnung ist ein Betrag in CHF über 0 und höchstens "
                f"{AKONTO_MAX:,.0f}".replace(",", "'") + ", auf Rappen – z. B. 4500.00.")
    return None


def akonto(db: Session, actor: UserProfile, company: int, label: str,
           amount: Optional[Decimal], correction: bool = False) -> None:
    """►► **AHV-Akonto bezahlt** – für die Periode ``label`` («2027-Q1», «2027-01») mit dem Betrag
    der Akontorechnung (Pflicht); ein zweites Mal weist ab. ◄◄ War der Betrag falsch, ersetzt ihn eine neue
    Zeile (``correction``): es gilt die jüngste (``akonto_amounts``). Der Betrag steht in ``pay_akontos``
    (geheim im Log), das Ereignis ``pay.akonto`` nennt nur Periode und Zeile."""
    from ..models import PayAkonto
    from . import log
    payroll.require_company(db, actor, company)
    why = amount_problem(amount)
    if why is not None:
        raise Invalid(why, field="amount")
    locks.xact(db, locks.PAYROLL, company)
    assert_period(db, company, label)
    if not correction:
        assert_akonto(db, company, label)
    elif akonto_reported(db, company, label) is None:
        raise Conflict(f"Das AHV-Akonto {label} ist noch nicht gemeldet – es gibt nichts zu berichtigen.",
                       code="not_reported", field="period")
    row = PayAkonto(company_object_id=company, period=label, amount=amount, created_by=actor.id)
    db.add(row)
    db.flush()
    log.event(db, "pay.akonto", company, {"period": label, "row": row.id})


def akonto_amounts(db: Session, company: int, year: int) -> dict[str, Optional[Decimal]]:
    """►► **Die gemeldeten Akontos eines Jahres** – Periode → Betrag; ``None``: gemeldet vor dem
    Betrag (Ereignis ohne Zeile, Soll d3 B4: zählt 0 und wird im Abgleich genannt). ◄◄"""
    from ..models import PayAkonto
    rows = {r.period: Decimal(r.amount) for r in db.query(PayAkonto).filter(
        PayAkonto.company_object_id == company, PayAkonto.period.like(f"{year}-%")).order_by(PayAkonto.id).all()}
    out: dict[str, Optional[Decimal]] = {}
    for e in pay_slips.events(db, company, "pay.akonto"):
        label = e.payload.get("period") or ""
        if label.startswith(f"{year}-"):
            out[label] = rows.get(label)
    return dict(sorted(out.items()))


def _akonto_label_ok(label: str) -> bool:
    import re
    return bool(re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2]|Q[1-4])", label or ""))


# ─── Aufgaben (Plan §10 – aus billigen Tatsachen, ohne Beträge) ──────────────────────────────

@dataclass(frozen=True)
class Due:
    """Eine fällige Sache des Lohns an der Gesellschaft – der Schlüssel, ab wann es geht und die Frist."""
    key: str
    company: int
    #: Der erste Tag, an dem es geht.
    day: date
    #: Die Stelle am Abschnitt «Lohn» (``data-todo``) – sonst der Abschnitt selbst.
    part: str = payroll.SECTION
    #: Bis wann es sein muss – ``None``: keine Frist (``task_order.deadline``).
    due: Optional[date] = None


def _paying(db: Session) -> list[CompanySettings]:
    """Die eigenen Gesellschaften, die Lohn zahlen – mit Sätzen oder mit jemandem im Lohnvertrag."""
    oids = {o for (o,) in db.query(PayRate.company_object_id).distinct().all()}
    oids |= {o for (o,) in db.query(UserProfile.company_object_id).join(
        TimeContract, TimeContract.person_object_id == UserProfile.object_id).filter(
        TimeContract.monthly_wage.isnot(None)).distinct().all()}
    return [c for c in sites.selectable_companies(db) if c.object_id in oids]


def due(db: Session, today: Optional[date] = None) -> list[Due]:
    """►►► **Was im Lohn fällig ist** – Lauf, Datei, bezahlt, Quellensteuer, AHV-Akonto und das
    Jahresende (``payroll_year.due``: Lohnausweise, Jahreslisten, Sätze und Tarifdatei). ◄◄◄"""
    from . import payroll_year
    today = today or clock.today()
    out: list[Due] = []
    for firm in _paying(db):
        c = firm.object_id
        for m in _open_months(today):
            out += _run_due(db, c, m, today)
        out += _rates_due(db, c, today) + _qst_due(db, c, today) + _akonto_due(db, c, today)
        out += payroll_year.due(db, c, today) + _federal_due(db, c, today)
    return out


#: So weit zurück fragt der Lohn nach Vergessenem – jeder Monat, der offen blieb.
MONTHS_BACK = 12


def _open_months(today: date) -> list[date]:
    """►► **Der laufende Monat und die davor** (höchstens ``MONTHS_BACK``, nie vor der Übernahme), älteste zuerst –
    was vergessen ging, bleibt eine Aufgabe, bis es getan ist. ◄◄"""
    out, m = [], today.replace(day=1)
    while m >= pr.TAKEOVER and len(out) <= MONTHS_BACK:
        out.append(m)
        m = clock.prev_month(m)
    return out[::-1]


def _rates_due(db: Session, c: int, today: date) -> list[Due]:
    """►► **Jemand hat einen Lohnvertrag, aber die Gesellschaft keine Lohn-Sätze** – ohne sie hält jede Person an.
    ◄◄ Fällig, bevor der Monat freigegeben wird."""
    m = max(today.replace(day=1), pr.TAKEOVER)
    if pay_rates.at(db, c, m) is not None:
        return []
    signed = [clock.local_day(x.created_at) for p in payroll.employees(db, c, m)
              for x in time_book.load(db, p).contracts if x.monthly_wage is not None]
    if not signed:
        return []
    return [Due(f"pay-rates:{c}:{m.year}", c, min(signed), part=payroll.RATES_SECTION,
                due=m.replace(day=payroll.RELEASE_FROM_DAY))]


def _federal_due(db: Session, c: int, today: date) -> list[Due]:
    """►► **Bundeswerte eintragen** (``payroll_federal.due``) – an jeder zahlenden Gesellschaft, bei
    den Lohn-Sätzen, wo die Werte stehen; das nächste Jahr nur, wenn am 1.1. jemand mit Lohn angestellt
    ist (wie die Sätze des neuen Jahres). Eine Schnittstelle des Bundes gibt es nicht. ◄◄"""
    from ..domain import payroll_federal
    from .payroll_year import employed_on
    return [Due(f"pay-federal:{c}:{year}", c, day, part=payroll.RATES_SECTION)
            for year, day in payroll_federal.due(today)
            if year == today.year or employed_on(db, c, date(year, 1, 1))]


def _run_due(db: Session, c: int, m: date, today: date) -> list[Due]:
    out: list[Due] = []
    # Eine Schlussabrechnung hat ihre eigene Aufgabe (``payroll_exit.due``) – nicht im Lauf.
    staff = [p for p in payroll.employees(db, c, m)
             if not any(a.replace(day=1) == m for a in time_book.load(db, p).ends)]
    elsewhere = {s.person_object_id for s in pay_slips.slips(db, month=m) if s.kind != pay_slips.LATE}    # vor einem Wechsel der Gesellschaft
    if today >= m.replace(day=payroll.RELEASE_FROM_DAY) and any(
            p.object_id not in elsewhere for p in staff):
        out.append(Due(f"pay-run:{c}:{m:%Y-%m}", c, m.replace(day=payroll.RELEASE_FROM_DAY)))
    pay = pr.payday(m, pay_slips.holidays_of(db, c, m.year))
    filed = pay_slips.filed_slips(db, c, m)
    open_ = [s for s in pay_slips.slips(db, company=c, month=m)
             if s.id not in filed and Decimal(s.slip["payout"]) > 0]
    if open_:
        since = min(clock.local_day(s.created_at) for s in open_)
        # Schlussabrechnung und Nachlauf sind mit dem Austritt fällig – nicht erst am Zahltag.
        out.append(Due(f"pay-file:{c}:{m:%Y-%m}", c, since,
                       due=since if any(s.kind != "regular" for s in open_) else pr.execution_day(pay)))
    # Die Datei allein zahlt nichts: herunterladen, bei der Bank hochladen und freigeben – offen, bis sie als
    # bezahlt gemeldet ist (ab dem Ausführungstag).
    waiting = payroll.unpaid_files(db, c, m)
    if waiting:
        out.append(Due(f"pay-paid:{c}:{m:%Y-%m}", c, min(clock.local_day(e.at) for e in waiting),
                       due=min(payroll.execution_of(db, c, e) for e in waiting)))
    return out


def _qst_due(db: Session, c: int, today: date) -> list[Due]:
    """Jede vergangene Periode, deren Abrechnung fehlt (Frist: Ende + Tage laut Sätzen)."""
    from . import documents
    out: list[Due] = []
    years: dict[int, list] = {}
    seen: set[str] = set()
    for m in _open_months(today):
        rates = pay_rates.at(db, c, m)
        if rates is None:
            continue
        for setting in rates.qst:
            period = period_of(m, setting.period)
            part = qst_part(setting.canton, period)
            if part in seen or period.last_day >= today:
                continue
            seen.add(part)
            if period.start.year not in years:
                years[period.start.year] = pay_slips.slips(db, company=c, year=period.start.year)
            if not any((s.slip.get("qst") or {}).get("canton") == setting.canton
                       and period.start <= s.month <= period.end for s in years[period.start.year]):
                continue
            if documents.field_document(db, c, "pay.qst", part) is None:
                out.append(Due(f"pay-qst:{c}:{part}", c, period.last_day + timedelta(days=1),
                               due=period.last_day + timedelta(days=setting.deadline_days)))
    return list({d.key: d for d in out}.values())


def _akonto_due(db: Session, c: int, today: date) -> list[Due]:
    """Jede vergangene Periode mit Lohn, deren AHV-Akonto noch nicht gemeldet ist."""
    done = {e.payload.get("period") for e in pay_slips.events(db, c, "pay.akonto")}
    out: dict[str, Due] = {}
    for m in _open_months(today):
        rates = pay_rates.at(db, c, m)
        if rates is None:
            continue
        period = akonto_period(m, rates.ahv_akonto_monthly)
        if period.last_day >= today or period.label in done or period.label in out:
            continue
        if any(payroll.employees(db, c, x) for x in period.months()):
            out[period.label] = Due(f"pay-akonto:{c}:{period.label}", c, period.last_day + timedelta(days=1),
                                    due=akonto_due(period))
    return list(out.values())


