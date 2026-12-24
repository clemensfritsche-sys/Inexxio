"""►►► **Der Lohnlauf** (Lohn-Bauplan §8.2, Soll ``tests/payroll_cases/d2a_soll.md``). ◄◄◄

Kein Lauf als Tabelle und kein Objekt: die **Vorschau** rechnet und speichert nichts (``preview``);
die **Freigabe** (``release``, unter ``locks.PAYROLL``) schreibt je Person eine Abrechnung
(``wage_slips``, eingefroren) und ihr Papier (Dokument im Feld ``pay.slip``, Schloss der Person),
dazu das Ereignis ``pay.released`` an der Gesellschaft. Neu freigeben vor der Zahlungsdatei ersetzt
die Abrechnung (``replaces_id``, das neue Papier löst das alte ab – ``documents.replace``). Die
**Zahlungsdatei** (``make_file``, pain.001) und **«bezahlt»** (``paid``) sind Ereignisse
(``pay.file`` · ``pay.paid``) mit ihrem Dokument (``pay.file``). Die Abrechnung der Quellensteuer
je Kanton und Periode ist ein Dokument (``pay.qst``, ``services/payroll_qst``).

Die Zahlen rechnet allein ``domain/payroll.calc``; hier wird nur zusammengetragen, was sie braucht
(Verträge, Angaben, Sätze, Tarifdatei, das Jahr aus den gültigen Abrechnungen). Lohn sehen nur die
Person und der Admin (``policy`` «pay.see» · «pay.admin»).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import payroll as pr
from ..domain import payroll_federal, payroll_late
from ..domain.words import SEP
from ..domain import policy
from ..domain import qst_tariff as qt
from ..domain import staff_facts as sf
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.leaving import short
from ..models import Address, CompanySettings, Log, PayLine, TimeContract, UserProfile, WageSlip
from . import (pay_rates, pay_slips, payroll_final, payroll_time, people, sites, staff_facts,
               time_book)

#: Wo am Personendatensatz und an der Gesellschaft (``data-todo``).
SECTION = "lohn"
#: Die Stelle der Lohn-Sätze an der Gesellschaft (``data-todo``) – dort stehen auch die Werte des Bundes.
RATES_SECTION = "lohn-saetze"
#: Gebaut ist die Quellensteuer nur für diese Kantone (Soll §5.2).
QST_CANTONS = ("SG",)
#: Freigebbar ab diesem Tag des Monats (Plan §8.2, 7-Tage-Regel).
RELEASE_FROM_DAY = 8


def slip_part(month: date) -> str:
    return f"pay:{month:%Y-%m}"


def month_of(text: str) -> date:
    """«2027-01» → 1.1.2027 – sonst abgewiesen."""
    try:
        y, m = (int(x) for x in text.split("-"))
        return date(y, m, 1)
    except (ValueError, TypeError):
        raise Invalid(f"«{text}» ist kein Monat (JJJJ-MM).", field="month") from None


# ─── Wer und welche Abschnitte ───────────────────────────────────────────────────────────────

def sections(book: time_book.Book, company: int, month: date) -> list[pr.Section]:
    """►► **Die Vertragsabschnitte im Monat** bei dieser Gesellschaft (``time_book.employer``) – je Vertrag
    mit Lohn die zusammenhängenden Tage; nach dem Austrittstag A gilt kein Vertrag (``time_book.contract_on``
    liest das Ende aus der Kündigung), nach A gibt es also keine Abrechnung. ◄◄"""
    return _sections(book, month) if time_book.employer(book, month) == company else []


def _sections(book: time_book.Book, month: date) -> list[pr.Section]:
    out: list[pr.Section] = []
    current, start, day = None, None, month
    end = clock.month_end(month)
    while day <= end + timedelta(days=1):
        c = time_book.contract_on(book, day) if day <= end else None
        if c is not current:
            if current is not None:
                out.append(pr.Section(start, day - timedelta(days=1), Decimal(current.monthly_wage),
                                      current.weekly_minutes, bool(current.thirteenth),
                                      bool(current.ahv_allowance_waived),
                                      Decimal(current.flat_expenses or 0),
                                      current.flat_expenses_kind))
            current, start = c, day
        day += timedelta(days=1)
    return out


def employees(db: Session, company: int, month: date) -> list[UserProfile]:
    """►► **Wer im Lauf der Gesellschaft steht** ◄◄ – wer dort angestellt ist (``time_book.company_id``) und im Monat einen
    Lohnvertrag hat, und jede Person, deren Monat dort schon abgerechnet ist: wechselt sie die Gesellschaft, bleibt ihre
    Abrechnung sichtbar und wird bezahlt."""
    here = {s.person_object_id for s in pay_slips.slips(db, company=company, month=month) if s.kind != pay_slips.LATE}
    hired = reading.cached(("hired", company), lambda: db.query(
        TimeContract.person_object_id, TimeContract.valid_from).join(
        UserProfile, UserProfile.object_id == TimeContract.person_object_id).filter(
        UserProfile.company_object_id == company).all())
    oids = {o for o, since in hired if since <= clock.month_end(month)}
    found = []
    for oid in sorted(oids | here):
        person = people.by_object_id(db, oid)
        if person is not None and (oid in here or _sections(time_book.load(db, person), month)):
            found.append(person)
    return found


# ─── Abrechnungen lesen (die gültigen) ──────────────────────────────────────────────────────

def _before(db: Session, person: int, company: int, month: date) -> list[WageSlip]:
    """Die gültigen Abrechnungen des Jahres vor ``month`` – ein Nachlauf zählt zu seinem Austrittsmonat (``from``)."""
    return [s for s in pay_slips.slips(db, company=company, person=person, year=month.year)
            if date.fromisoformat(s.slip["from"]).replace(day=1) < month]


def year_of(db: Session, person: int, company: int, month: date) -> pr.Year:
    """Das Jahr bis zum Vormonat – aus den gültigen Abrechnungen bei dieser Gesellschaft."""
    y = pr.Year()
    for s in _before(db, person, company, month):
        y.add(pr.sums_of(s.slip))
    return y


# ─── Die Tarifdatei ─────────────────────────────────────────────────────────────────────────

TARIFF_FIELD = "company.qst_tariff"


def tariff_part(canton: str, year: int) -> str:
    return f"qst:{canton}-{year}"


def tariff_of(db: Session, company: int, canton: str, year: int) -> Optional[qt.Tariff]:
    """Die gelesene Tarifdatei im Pflichtfeld der Gesellschaft – ``None``: keine."""
    from . import documents
    doc = documents.field_document(db, company, TARIFF_FIELD, tariff_part(canton, year))
    raw = documents.raw_of(db, doc)
    return qt.cached(raw) if raw else None


# ─── Eine Person im Monat ───────────────────────────────────────────────────────────────────

@dataclass
class PersonMonth:
    """Was die Vorschau je Person zeigt – Abrechnung oder die Gründe, warum sie anhält."""
    person: UserProfile
    slip: Optional[dict] = None
    checksum: Optional[str] = None
    halts: list[str] = field(default_factory=list)
    released: Optional[WageSlip] = None
    filed: bool = False
    #: Die Schlussabrechnung (Lohn 3): der Austritt und ihr Zahltag – freigebbar ab dem Zahltag.
    leave: Optional[object] = None
    payday: Optional[date] = None
    #: Warum der Monat noch nicht an der Reihe ist (``order_problem``) und was eine abgeschlossene
    #: Abrechnung heute anders rechnete – nur in der Vorschau (``_look``).
    gap: Optional[str] = None
    closed: bool = False
    drift: Optional[str] = None
    #: Ein Nachlauf (``services/payroll_late``) – nur der Unterschied, jederzeit freigebbar.
    late: bool = False
    #: Ein Nachlauf, den das ERP nie auszahlt: die Prüfsumme des Unterschieds für «Von Hand geregelt».
    settle: Optional[str] = None

    def wait(self, today: date) -> Optional[str]:
        """Warum diese Person jetzt nicht mit dem Lauf geht – die übrigen gehen."""
        return None if self.closed else self.release_problem(today) or self.gap

    @property
    def kind(self) -> str:
        if self.late:
            return pay_slips.LATE
        return "final" if self.leave is not None else "regular"

    def release_problem(self, today: date) -> Optional[str]:
        """Eine Schlussabrechnung ist freigebbar ab ihrem Zahltag (Soll §1.9)."""
        if self.payday is not None and today < self.payday:
            return f"Schlussabrechnung freigebbar ab {short(self.payday)}."
        return None


def _required_halts(person: UserProfile, rows, day: date) -> list[str]:
    """Bestätigte Pflichtangaben (Soll §0.1) – Gemeldetes zählt erst mit der Bestätigung."""
    wanted = list(sf.REQUIRED)
    nationality = staff_facts.value_at(rows, "nationality", day)
    if nationality is not None and not pr.is_swiss(nationality):
        wanted.append("permit")
    missing = [sf.CATALOG[k].label for k in wanted if staff_facts.value_at(rows, k, day) is None]
    out = [f"Personalangaben fehlen oder sind nicht bestätigt: {', '.join(missing)}."] if missing else []
    if person.date_of_birth is None:
        out.insert(0, "Geburtsdatum fehlt.")
    return out


def _qst_in(db: Session, person: UserProfile, rows, company: int, month: date,
            rates: pr.Rates) -> tuple[Optional[pr.QstIn], list[str]]:
    """►► **Die Quellensteuer der Person** – oder die Sätze, warum sie anhält (Soll F17). ◄◄"""
    last = clock.month_end(month)
    liable = liable_days(rows, month)
    if not liable:
        return None, []
    canton, why = staff_facts.residence(db, person)
    # Steht der Monat schon in einer Datei, bleibt sein Kanton: ein Umzug danach (nach dem Austritt) ändert ihn nicht.
    fixed = next((s.slip["qst"]["canton"] for s in pay_slips.slips(db, company=company, person=person.object_id, month=month)
                  if s.slip.get("qst") and pay_slips.is_filed(db, s)), None)
    canton = fixed or canton
    if canton is None:
        return None, [why]
    if canton not in QST_CANTONS:
        return None, [f"Quellensteuer {canton} ist nicht gebaut – nur {', '.join(QST_CANTONS)}."]
    moved = None if fixed else moved_in(db, person, month)
    if moved:
        return None, [moved]
    tariff_fact = staff_facts.value_at(rows, "qst_tariff", liable[0]) or staff_facts.value_at(rows, "qst_tariff", last)
    other = staff_facts.value_at(rows, "other_employment", last)
    halts = []
    if tariff_fact is None:
        halts.append("Der Quellensteuer-Tarif fehlt oder ist nicht bestätigt.")
    elif tariff_fact["canton"] != canton:
        halts.append(sf.canton_mismatch(tariff_fact["canton"], canton))
    elif tariff_fact["code"][0] == "C" and staff_facts.value_at(rows, "spouse", last) is None:
        halts.append("Tarif C: Angaben zum Ehegatten fehlen.")
    if other is None:
        halts.append("Weitere Erwerbstätigkeit fehlt – 0 eintragen, wenn keine.")
    if rates.qst_of(canton) is None:
        halts.append(f"Der Kanton {canton} fehlt in den Sätzen der Gesellschaft (Quellensteuer: "
                     f"Abrechnungsnummer, Periode, Frist).")
    tariff = tariff_of(db, company, canton, month.year)
    if tariff is None:
        halts.append(f"Die Quellensteuer-Tarifdatei {canton} {month.year} fehlt an der Gesellschaft.")
    elif tariff.canton != canton:
        halts.append(f"Tarifdatei passt nicht zum Wohnkanton {canton}.")
    if halts:
        return None, halts
    total = int(other["pensum"]) + int(other["replacement_pensum"])
    return pr.QstIn(tariff, tariff_fact["code"], canton, total), []


def days_of(month: date) -> list[date]:
    return [month + timedelta(days=i) for i in range(clock.month_end(month).day)]


def liable_days(rows, month: date) -> list[date]:
    """►► **Quellensteuer-pflichtig im Monat** ist, wer an irgendeinem Tag des Monats pflichtig ist
    (Soll §1.8): die Pflicht beginnt mit dem Monat des Beginns und endet erst nach dem Monat, in dem
    C, Einbürgerung oder Heirat eintritt. ◄◄ Die pflichtigen Tage, ältester zuerst."""
    return [d for d in days_of(month) if staff_facts.qst_liable(rows, d)]


def moved_in(db: Session, person: UserProfile, month: date) -> Optional[str]:
    """►► **Ein Wechsel des Wohnkantons seit Monatsbeginn** – der Satz, oder ``None``. ◄◄ Gilt nur,
    wenn die Person schon vor dem Monat eine private Anschrift hatte (ein Eintritt mit neuer
    Anschrift ist kein Wechsel). Ein Umzug im selben Kanton ändert die Quellensteuer nicht und hält
    nichts auf. Gezählt wird bis heute, nicht bis Monatsende: gerechnet wird mit der Anschrift von
    heute – zog die Person danach in einen anderen Kanton, wäre es für den Monat der falsche. Verglichen
    werden die Kantone jeder Standardanschrift seit Monatsbeginn (die Anschriften und ihre Änderungen im Log)."""
    since = datetime.combine(month, datetime.min.time(), tzinfo=clock.ZONE)
    mine = db.query(Address).filter(Address.owner_id == person.id,
                                    Address.account == "private").all()
    if not any(a.created_at < since for a in mine):
        return None
    if len(_cantons_since(db, mine, since)) < 2:
        return None
    return (f"Der Wohnkanton änderte sich seit dem 1. {clock.MONTHS[month.month - 1]} {month.year} – "
            f"die Quellensteuer gilt für den ganzen Monat in einem Kanton; ein Wechsel ist nicht gebaut.")


def _cantons_since(db: Session, mine: list[Address], since: datetime) -> set[str]:
    """Die Kantone jeder Anschrift, die seit ``since`` irgendwann Standard war – aus dem Stand von heute,
    rückwärts mit den Änderungen im Log (``changes``: Feld → [alt, neu])."""
    rows = db.query(Log.row_key, Log.changes).filter(
        Log.table_name == "addresses", Log.action.in_(["update", "delete"]), Log.row_key.in_([str(a.id) for a in mine]),
        Log.at >= since).order_by(Log.id.desc()).all()
    out: set[str] = set()
    for a in mine:
        state = {"region": a.region, "country": a.country, "is_default_delivery": a.is_default_delivery,
                 "is_active": a.is_active, "account": a.account}
        for change in [{}] + [c or {} for key, c in rows if key == str(a.id)]:
            state.update({k: v[0] for k, v in change.items() if k in state})
            if state["is_active"] and state["is_default_delivery"] and state["account"] == "private":
                out.add(pr.canton_of(SimpleNamespace(**state))[0] or "")
    return out


def _allowances(rows, month: date) -> list[pr.AllowanceIn]:
    """►► **Die bestätigten Familienzulagen im Monat** – je Kind der Anspruch für den ganzen Monat
    (``payroll_time.month_claim``: über die ganze Kette – Ändern ab, Beenden, «keine» –, Ende aus dem
    Geburtsdatum), mit dem Vornamen des Kindes. Anteilig rechnet ``pr._allowances`` nur bei Ein- oder
    Austritt. ◄◄"""
    out = []
    for key in payroll_time.allowance_keys(rows):
        claim = payroll_time.month_claim(rows, key, month)
        if claim is None:
            continue
        child = staff_facts.value_at(rows, "child", clock.month_end(month), key) or {}
        out.append(pr.AllowanceIn(claim[0], child.get("first_name", ""), month, clock.month_end(month),
                                  Decimal(claim[1]) if claim[1] else None))
    return out


def _months_employed(book: time_book.Book, company: int, year: int) -> int:
    return sum(1 for m in range(1, 13) if sections(book, company, date(year, m, 1)))


def _bvg_amount(book, rows, day: date) -> Optional[tuple[Decimal, Decimal]]:
    bvg = staff_facts.value_at(staff_facts.bvg_rows(book, rows, day), "bvg", day)
    return (Decimal(bvg["employee"]), Decimal(bvg["employer"])) if bvg else None


def _bvg_past(db: Session, person: UserProfile, book, rows, company: int, month: date) -> list[pr.BvgMonth]:
    """►► **Die schon abgerechneten Monate des Jahres mit dem PK-Betrag von heute** – gab ihn die Kasse erst später
    bekannt, holt diese Abrechnung die Monate davor nach (``pr._bvg_open``). ◄◄ Der Monat, seine Tage und sein letzter
    Tag aus den eingefrorenen Abrechnungen (``from`` · ``to``): was denselben Monat berichtigt, zählt zu ihm."""
    days: dict[date, int] = {}
    last: dict[date, date] = {}
    for s in _before(db, person.object_id, company, month):
        m = date.fromisoformat(s.slip["from"]).replace(day=1)
        days[m] = days.get(m, 0) + int(s.slip["sums"]["days"])
        last[m] = date.fromisoformat(s.slip["to"])
    return [pr.BvgMonth(m, n, _bvg_amount(book, rows, last[m])) for m, n in sorted(days.items())]


def _month_in(db: Session, person: UserProfile, rows, book, company: int, month: date,
              rates: pr.Rates, secs: list[pr.Section], lines: list[PayLine], leave=None
              ) -> tuple[Optional[pr.MonthIn], list[str]]:
    halts = _required_halts(person, rows, clock.month_end(month))
    if leave is not None:
        halts += _final_halts(book, leave)
    last = secs[-1]
    if pr.low_wage(last.wage, last.thirteenth, _months_employed(book, company, month.year),
                   payroll_federal.of(month.year).low_wage_year):
        halts.append("Geringfügiger Lohn – nicht gebaut.")
    qst, why = _qst_in(db, person, rows, company, month, rates)
    halts += why
    if halts:
        return None, halts
    car = staff_facts.value_at(rows, "company_car", last.end)
    sex = (staff_facts.value_at(rows, "sex", last.end) or {}).get("sex")
    la = payroll_time.la_of_lines(db, person.object_id)
    hand = [pr.HandIn(h.art, Decimal(h.amount), h.reason, la=la.get(h.id))
            for h in lines]
    time = payroll_time.time_in(db, book, rows, company, month, rates)
    final = None
    if leave is not None:
        time = payroll_final.time_until(book, company, month, leave.day, time)
        final = payroll_final.final_in(book, leave)
    allowances = [a for a in _allowances(rows, month) if leave is None or a.start <= leave.day]
    if leave is not None:
        allowances = [dataclasses.replace(a, end=min(a.end, leave.day)) for a in allowances]
    return pr.MonthIn(month=month, rates=rates, sections=secs, born=person.date_of_birth,
                      sex=sex, allowances=allowances, hand=hand,
                      bvg=_bvg_amount(book, rows, last.end), bvg_past=_bvg_past(db, person, book, rows, company, month),
                      qst=qst, year=year_of(db, person.object_id, company, month),
                      time=time, final=final, car=Decimal(str(car["price"])) if car else None), []


def _hand(db: Session, person: UserProfile, book, month: date, leave) -> list[PayLine]:
    """►►► **Die Zeilen von Hand einer Abrechnung** – jede genau einmal (``pay_slips.open_lines``). ◄◄◄ Die des Monats; am
    Austritt auch alle danach (bis zu einem Wiedereintritt): fällig ist mit dem Austritt alles (OR 339). Was dazwischen
    stand und nie abgerechnet wurde, kommt in die erste Abrechnung nach dem Wiedereintritt."""
    from . import payroll_late
    if leave is None:
        own = [s for s in pay_slips.slips(db, person=person.object_id, month=month) if s.kind != pay_slips.LATE]
        return pay_slips.open_lines(db, person.object_id, payroll_late.lines_since(db, person, book, month), month, own)
    again = payroll_late.rejoined(book, leave.day)
    until = clock.prev_month(again.replace(day=1)) if again is not None else date.max
    own = payroll_late.slips_of(db, person, leave.day, again)
    return pay_slips.open_lines(db, person.object_id, month, max(month, until), own)


def _final_halts(book, leave) -> list[str]:
    """►► **Halt der Schlussabrechnung** (Soll §6): die Ferienkürzung ist nicht entschieden. ◄◄"""
    c = payroll_final.cut(book, leave.day.year, leave.day)
    return [c.sentence()] if c is not None and c.open else []


def compute(db: Session, person: UserProfile, company: int, month: date) -> PersonMonth:
    """►►► **Eine Person im Monat** – die Abrechnung, wie sie jetzt wäre, oder die Gründe, warum
    sie anhält. Schreibt nichts. ◄◄◄"""
    out = PersonMonth(person)
    current = [s for s in pay_slips.slips(db, company=company, person=person.object_id, month=month)
               if s.kind != pay_slips.LATE]
    out.released = current[-1] if current else None
    out.filed = out.released is not None and out.released.id in pay_slips.filed_slips(db, company, month)
    if out.released is None and (why := _elsewhere(db, person, company, month)) is not None:
        out.halts = [why]
        return out
    rates = pay_rates.at(db, company, month)
    if rates is None:
        out.halts = [f"Für {clock.MONTHS[month.month - 1]} {month.year} fehlen die Sätze der "
                     f"Gesellschaft."]
        return out
    federal = payroll_federal.missing_problem(month.year)
    if federal is not None:
        out.halts = [federal]
        return out
    book = time_book.load(db, person)
    secs = sections(book, company, month)
    if not secs:
        out.halts = ["Kein Lohnvertrag im Monat."]
        return out
    rows = staff_facts.rows_of(db, person.object_id)
    leave = payroll_final.leave_in(db, person, book, rows, company, month)
    if leave is not None:
        secs = payroll_final.clip(secs, leave.day)
        out.leave = leave
        out.payday = leave.payday(pay_slips.holidays_of(db, company, month.year))
    lines = _hand(db, person, book, month, leave)
    m, out.halts = _month_in(db, person, rows, book, company, month, rates, secs, lines, leave)
    if m is None:
        return out
    try:
        out.slip = pr.calc(m)
    except pr.Halt as h:
        out.halts = list(h.sentences)
        return out
    # Welche Zeilen von Hand drin stehen (``pay_slips.used_lines``) – auch «keine», wenn eine des Monats schon in einer
    # anderen Abrechnung steht. Ein gewöhnlicher Monat ohne Zeile sagt nichts dazu.
    if lines or leave is not None or pay_slips.hand_lines(db, person.object_id, month):
        out.slip["lines"] = [h.id for h in lines]
    if out.slip.get("qst"):
        out.slip["qst"]["town"] = _town(db, person)
    if leave is not None:
        out.slip["final"] = {"exit_day": leave.day.isoformat(), "by": leave.by,
                             "payday": out.payday.isoformat()}
    out.halts = _payout_halts(db, person, rows, out.slip, max(clock.today(), out.payday) if leave is not None
                              else execution_day(db, company, month))
    out.checksum = pr.checksum(out.slip)
    return out


def _elsewhere(db: Session, person: UserProfile, company: int, month: date) -> Optional[str]:
    """►► **Schon bei einer anderen eigenen Gesellschaft abgerechnet?** ◄◄ Der ganze Monat gehört der
    Gesellschaft, die ihn abrechnete – nach einem Wechsel bezahlte sonst jede ihn einmal."""
    other = next((s for s in pay_slips.slips(db, person=person.object_id, month=month)
                  if s.company_object_id != company and s.kind != pay_slips.LATE), None)
    if other is None:
        return None
    firm = sites.by_object_id(db, other.company_object_id)
    return (f"{clock.MONTHS[month.month - 1]} {month.year} ist schon bei «{sites.legal_name(firm)}» "
            f"abgerechnet – hier beginnt der Lohn mit dem nächsten Monat.")


def _town(db: Session, person: UserProfile) -> str:
    """Die Gemeinde der privaten Anschrift – eingefroren in der Abrechnung (mit dem Kanton in
    ``qst``); die QST-Abrechnung liest sie dort, nie die Anschrift von heute."""
    from . import address_book
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    return (a.city or "") if a else ""


def execution_day(db: Session, company: int, month: date, now: bool = False) -> date:
    """►► **Wann die Bank zahlt** – der Bankwerktag vor dem Zahltag, nie ein Tag in der Vergangenheit. ◄◄ ``now``:
    Schlussabrechnung und Nachlauf, am Tag der Datei."""
    planned = pr.execution_day(pr.payday(month, pay_slips.holidays_of(db, company, month.year)))
    return pr.bank_day(clock.today() if now else max(planned, clock.today()))


def _payout_halts(db: Session, person: UserProfile, rows, slip: dict, day: date) -> list[str]:
    """Eine Auszahlung braucht ein Lohnkonto und eine Anschrift, die die Bank nimmt (pain.001)."""
    if Decimal(slip["payout"]) <= 0:
        return []
    why = creditor(db, person, rows, day)[1]
    return [why] if why else []


def creditor(db: Session, person: UserProfile, rows, day: date) -> tuple[Any, Optional[str]]:
    """►► **An wen die Bank zahlt** – Name, private Anschrift und das Lohnkonto, das am Tag der Zahlung (``day``) gilt;
    dazu der Satz, wenn die Bank das nicht nähme. ◄◄"""
    from ..domain import pain001
    from . import address_book
    account = staff_facts.value_at(rows, "iban", day)
    if account is None:
        return None, "Das Lohnkonto fehlt."
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    party = pain001.Party(name=account.get("holder") or person.display_name,
                          street=(a.street1 or None) if a else None, zip=(a.zip or None) if a else None,
                          town=(a.city or None) if a else None, country=(a.country or None) if a else None,
                          iban=account["iban"])
    return party, pain001.address_problem(party)


# ─── Vorschau ───────────────────────────────────────────────────────────────────────────────

def require_company(db: Session, actor: UserProfile, company: int) -> CompanySettings:
    policy.require(actor, "pay.admin")
    return sites.require_own(db, company)


def preview(db: Session, actor: UserProfile, company: int, month: date) -> list[PersonMonth]:
    """►► **Die Vorschau** – je Person mit Lohnvertrag im Monat, dann die Nachläufe; schreibt nichts. ◄◄"""
    from . import payroll_late
    require_company(db, actor, company)
    return [_look(db, compute(db, p, company, month), company, month)
            for p in employees(db, company, month)] + payroll_late.rows(db, company, month)


def _look(db: Session, pm: PersonMonth, company: int, month: date) -> PersonMonth:
    """Die Vorschau einer Person: eine abgeschlossene Abrechnung steht da, wie sie freigegeben ist – was sie
    heute anders rechnete, ist ein Hinweis; eine offene sagt, ob sie an der Reihe ist."""
    if pm.released is None:
        if not pm.halts:
            pm.gap = order_problem(db, pm.person, company, month)
        return pm
    pm.closed = pay_slips.closed(db, pm.released)
    if pm.closed:
        # Was sich am Austrittsmonat änderte, rechnet der Nachlauf – kein Hinweis daneben.
        if pm.slip is not None and pm.leave is None and pm.kind == pm.released.kind:
            pm.drift = payroll_late.drift(pm.slip, pm.released.slip)
        pm.slip, pm.checksum, pm.halts = pm.released.slip, pm.released.checksum, []
    return pm


# ─── Ereignisse lesen ───────────────────────────────────────────────────────────────────────

# ─── Freigeben ──────────────────────────────────────────────────────────────────────────────

def release_problem(month: date, today: date) -> Optional[str]:
    """►► **Ab wann ein Monat freigegeben wird** – ab dem 8. (Plan §8.2); ein Monat vor der
    Übernahme nie (Entscheid 11). ◄◄ Zweite Form: ``release`` weist damit ab."""
    if month < pr.TAKEOVER:
        return f"Löhne vor dem {pr.TAKEOVER:%d.%m.%Y} rechnet das ERP nicht."
    if today < month.replace(day=RELEASE_FROM_DAY):
        return (f"{clock.MONTHS[month.month - 1]} {month.year} lässt sich ab dem "
                f"{month.replace(day=RELEASE_FROM_DAY):%d.%m.%Y} freigeben.")
    return None


def _head(db: Session, person: UserProfile, company: CompanySettings, rows, month: date,
          slip: dict, pay: date):
    """Der Kopf der Lohnabrechnung aus Stammdaten, Anstellung und Angaben."""
    from . import address_book, payroll_docs
    book = time_book.load(db, person)
    secs = sections(book, company.object_id, month)
    c = time_book.contract_on(book, secs[-1].end)
    first = time_book.first_of(book, c) if c is not None else None
    since = (first.service_from or first.valid_from) if first is not None else secs[0].start
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    lines = [person.display_name] + ([a.street1, f"{a.zip} {a.city}".strip()] if a else [])
    rates = pay_rates.at(db, company.object_id, month)
    pct = pr.pensum(secs[-1].minutes, rates.normal_weekly_minutes)
    ahv = staff_facts.value_at(rows, "ahv_nr", clock.month_end(month)) or {}
    iban = (staff_facts.value_at(rows, "iban", pay) or {}).get("iban", "")
    owner = sites.legal_name(company)
    return payroll_docs.Head(
        person=[x for x in lines if x], employer=owner,
        sender=[owner or "", f"{company.street or ''} {company.street_nr or ''}, "
                f"{company.zip_code or ''} {company.city or ''}".replace(" ,", ",").strip(" ,")],
        ahv_nr=ahv.get("number", ""), function=(c.function if c is not None else "") or "",
        pensum=f"{pct:.0f} %{SEP}{Decimal(secs[-1].minutes) / 60:.1f} h".replace(".0 h", " h"),
        since=f"{since:%d.%m.%Y}", iban=iban)


def _paper(db: Session, actor: UserProfile, person: UserProfile, company: CompanySettings,
           month: date, slip: dict, old: Optional[WageSlip] = None):
    """Das Papier der Abrechnung – ein Dokument im Feld ``pay.slip`` mit dem Schloss der Person;
    in seinen Angaben nur Monat und Art (keine Beträge, ``facts`` steht im Log)."""
    from . import documents, payroll_docs, payroll_late
    rows = staff_facts.rows_of(db, person.object_id)
    final, late = slip.get("final"), slip.get("late")
    pay = (date.fromisoformat(final["payday"]) if final else clock.today() if late else
           pr.payday(month, pay_slips.holidays_of(db, company.object_id, month.year)))
    head = _head(db, person, company, rows, date.fromisoformat(slip["from"]).replace(day=1), slip,
                 max(pay, clock.today()))
    html = payroll_docs.slip_html(slip, head, month=month, pay=pay)
    word = payroll_docs.slip_word(slip)
    kind = "final" if final else pay_slips.LATE if late else "regular"
    part = payroll_late.part_of(db, person.object_id, slip, old) if late else slip_part(month)
    doc, _ = documents.file(
        db, raw=html.encode("utf-8"), filename=f"{word.split()[0].lower()}-{month:%Y-%m}.html",
        mime="text/html", art=word,
        name=f"{word} {payroll_docs.month_word(month)}", source="pay", refs=[], actor=actor,
        facts={"month": f"{month:%Y-%m}", "kind": kind},
        viewers=[person.object_id])
    staff_facts.lock(db, doc, person)
    documents.set_field(db, document_object_id=doc.object_id, object_id=person.object_id,
                        part=part, field="pay.slip")
    return doc


def _write(db: Session, actor: UserProfile, pm: PersonMonth, company: CompanySettings,
           month: date, event_id: Optional[int] = None) -> WageSlip:
    from . import documents
    old = pm.released
    doc = _paper(db, actor, pm.person, company, month, pm.slip, old)
    row = WageSlip(person_object_id=pm.person.object_id, company_object_id=company.object_id,
                   month=month, kind=pm.kind, slip=pm.slip, checksum=pm.checksum,
                   document_id=doc.id, replaces_id=old.id if old else None, created_by=actor.id,
                   money_event_id=event_id)
    db.add(row)
    db.flush()
    if old is not None and old.document_id is not None:
        from ..models import Document
        before = db.get(Document, old.document_id)
        if before is not None and before.id != doc.id:
            documents.replace(db, doc, before.object_id, actor)
    return row


def order_problem(db: Session, person: UserProfile, company: int, month: date) -> Optional[str]:
    """►► **Der Reihe nach freigeben** – Monat M erst, wenn M−1 der Person bei dieser Gesellschaft
    freigegeben ist, sofern sie in M−1 einen Lohnvertrag hatte; der erste Monat (vor der Übernahme
    oder ohne Vertrag im Vormonat) ist frei. Die Zeit von M−1 und die Jahressummen hängen daran. ◄◄
    Zweite Form: ``release`` weist damit ab (409 ``order``)."""
    prev = clock.prev_month(month)
    book = time_book.load(db, person)
    if prev < pr.TAKEOVER or not sections(book, company, prev):
        return None
    if any(s.kind != pay_slips.LATE for s in pay_slips.slips(db, person=person.object_id, month=prev)):
        return None                         # auch bei der Gesellschaft davor (``_elsewhere``)
    return (f"«{person.display_name}»: zuerst {clock.MONTHS[prev.month - 1]} {prev.year} "
            f"freigeben – die Monate gehen der Reihe nach.")


def _chosen(db: Session, person: UserProfile, company: int, month: date, checksum: str) -> PersonMonth:
    """►► **Was mit dieser Person gemeint ist** – die Abrechnung des Monats oder ihr Nachlauf. ◄◄ Beides zugleich steht nur
    da, wo die eine schon abgeschlossen ist; sonst entscheidet die Prüfsumme der Vorschau."""
    from . import payroll_late
    pm = compute(db, person, company, month)
    late = payroll_late.current(db, person, company, month)
    shut = pm.released is not None and pay_slips.closed(db, pm.released)
    if late is None or (shut and pm.released.checksum == checksum):
        return pm
    return late if shut or pm.slip is None or late.checksum == checksum else pm


def release(db: Session, actor: UserProfile, company: int, month: date,
            shown: dict[int, str]) -> list[WageSlip]:
    """►►► **Prüfen und freigeben** – je Person, die die Vorschau zeigte (``shown``: Objektnummer
    → Prüfsumme). ◄◄◄ Unter ``locks.PAYROLL``: rechnet noch einmal; weicht die Prüfsumme ab → 409
    «inzwischen geändert»; hält die Person an → 409 mit dem Satz; steht sie schon in einer
    Zahlungsdatei → 409. Wer warten muss (Schlussabrechnung vor dem Zahltag, Vormonat fehlt), wartet allein;
    abgewiesen wird nur, wenn alle Gewählten warten. Gleiche Abrechnung wie freigegeben: nichts. Committet nicht."""
    firm = require_company(db, actor, company)
    why = release_problem(month, clock.today())
    if month < pr.TAKEOVER:
        raise Invalid(why, field="month")
    locks.xact(db, locks.PAYROLL, company)
    if not shown:
        raise Invalid("Niemand zum Freigeben gewählt.", field="people")
    _hold_people(db, shown)
    written: list[WageSlip] = []
    ready: list[PersonMonth] = []
    waiting: dict[str, str] = {}
    for oid, checksum in shown.items():
        person = people.by_object_id(db, oid)
        if person is None:
            raise NotFound(f"Eine Person {oid} gibt es nicht.")
        pm = _chosen(db, person, company, month, checksum)
        if pm.released is not None and pm.released.checksum == checksum and pay_slips.closed(db, pm.released):
            continue                        # abgeschlossen und unverändert gewählt: nichts zu tun
        if pm.halts or pm.slip is None:
            raise Conflict(f"«{person.display_name}»: {' '.join(pm.halts)}", code="halt")
        early = pm.release_problem(clock.today()) if pm.leave is not None or pm.late else why
        if early is not None:
            if pm.leave is None:
                raise Invalid(early, field="month")
            # Eine Schlussabrechnung vor ihrem Zahltag wartet – der übrige Lauf geht.
            waiting[f"«{person.display_name}»: {early}"] = "early"
            continue
        if pm.released is None and not pm.late and (gap := order_problem(db, person, company, month)) is not None:
            waiting[gap] = "order"          # wer noch nicht an der Reihe ist, hält die übrigen nicht auf
            continue
        if pm.checksum != checksum:
            raise Conflict(f"Die Abrechnung von «{person.display_name}» hat sich inzwischen "
                           f"geändert – bitte die Vorschau neu laden.", code="stale")
        if pm.released is not None and pm.released.checksum == pm.checksum:
            continue
        later = pay_slips.later_released(db, oid, company, month)
        if pm.released is not None and later is not None:
            raise Conflict(f"«{person.display_name}» ist für {clock.MONTHS[later.month - 1]} "
                           f"{later.year} schon freigegeben – {clock.MONTHS[month.month - 1]} "
                           f"neu freigeben ginge an deren Jahressummen vorbei; korrigiert wird im "
                           f"nächsten offenen Monat mit einer Zeile.", code="later")
        if pm.filed:
            raise Conflict(f"Die Abrechnung von «{person.display_name}» steht schon in einer "
                           f"Zahlungsdatei – korrigiert wird im nächsten Monat mit einer Zeile.",
                           code="filed")
        ready.append(pm)
    if waiting and len(waiting) == len(shown):
        raise Conflict(" ".join(waiting), code="order" if "order" in waiting.values() else "early")
    if ready:
        from . import log, pay_journal
        # E7: EIN Geldereignis «Lohnlauf» je Freigabe – ohne Beträge (sie stehen in den Abrechnungen).
        event = pay_journal.payroll_event(db, actor, company, month)
        written = [_write(db, actor, pm, firm, month, event.id) for pm in ready]
        log.event(db, "pay.released", company, {"month": f"{month:%Y-%m}", "journal_no": event.journal_no,
                                                "slips": [w.id for w in written]})
    return written


# ─── Zeilen von Hand (Plan §6.6, §8.3) ─────────────────────────────────────────────────────

REASON_MAX = 300


def add_line(db: Session, actor: UserProfile, person: UserProfile, month: date, art: str,
             amount: Decimal, reason: str) -> PayLine:
    """►► **Eine Zeile von Hand** – Bonus, Nachzahlung, Korrektur, Vorschuss … für Person und
    Monat; sie übersteht ein Neu-Freigeben. Nur der Admin. ◄◄"""
    policy.require(actor, "pay.admin")
    kind = pr.WAGE_KINDS.get(art)
    if kind is None or not kind.by_hand:
        raise Invalid(f"«{art}» ist keine Lohnart für eine Zeile von Hand – erlaubt: "
                      f"{', '.join(pr.BY_HAND)}.", field="art")
    amount = Decimal(amount)
    if amount == 0 or (kind.sign == "+" and amount < 0):
        raise Invalid(f"«{kind.word}» braucht einen Betrag über 0." if kind.sign == "+"
                      else f"«{kind.word}» braucht einen Betrag (plus oder minus).", field="amount")
    reason = (reason or "").strip()
    if not reason or len(reason) > REASON_MAX:
        raise Invalid(f"Der Grund ist Pflicht (höchstens {REASON_MAX} Zeichen).", field="reason")
    if month < pr.TAKEOVER:
        raise Invalid(f"Löhne vor dem {pr.TAKEOVER:%d.%m.%Y} rechnet das ERP nicht.", field="month")
    pay_slips.lock_lines(db, person, time_book.company_id(person))
    assert_line(db, person, month)
    row = PayLine(person_object_id=person.object_id, month=month, art=art, amount=amount,
                  reason=reason, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def line_problem(db: Session, person: UserProfile, month: date) -> Optional[str]:
    """►► **Würde eine Zeile von Hand in diesem Monat je ausbezahlt?** ◄◄ Nur, wo es eine Abrechnung gibt: ein
    Monat mit Lohnvertrag. Der Satz, sonst ``None``; zweite Form: ``assert_line``."""
    if _sections(time_book.load(db, person), month):
        return None
    return (f"«{person.display_name}» hat im {clock.MONTHS[month.month - 1]} {month.year} keinen Lohnvertrag – "
            f"diese Zeile würde nie ausbezahlt.")


def assert_line(db: Session, person: UserProfile, month: date) -> None:
    """Weist ab, was nie ausbezahlt würde – kein Vertrag im Monat, oder er ist abgeschlossen. Nach dem Austritt gehört
    eine Zeile in den Nachlauf (``payroll_late.assert_line``)."""
    from . import payroll_late
    if payroll_late.assert_line(db, person, month):
        return
    pay_slips.not_filed(db, person, month)
    why = line_problem(db, person, month)
    if why is not None:
        raise Invalid(why, field="month")


def void_line(db: Session, actor: UserProfile, person: UserProfile, line_id: int,
              reason: str) -> PayLine:
    """Eine falsche Zeile zurücknehmen – eine neue Zeile mit ``voids_id`` (append-only)."""
    policy.require(actor, "pay.admin")
    line = db.get(PayLine, line_id)
    if line is None or line.person_object_id != person.object_id or line.voids_id is not None:
        raise NotFound(f"Die Zeile «{line_id}» gibt es bei «{person.display_name}» nicht.")
    pay_slips.lock_lines(db, person, time_book.company_id(person))
    if all(x.id != line.id for x in pay_slips.hand_lines(db, person.object_id, line.month)):
        raise Conflict("Diese Zeile ist schon zurückgenommen.", code="voided")
    from . import payroll_late
    payroll_late.assert_void(db, person, pay_slips.holder(db, line))
    reason = (reason or "").strip()
    if not reason or len(reason) > REASON_MAX:
        raise Invalid(f"Der Grund ist Pflicht (höchstens {REASON_MAX} Zeichen).", field="reason")
    row = PayLine(person_object_id=person.object_id, month=line.month, art=line.art,
                  amount=line.amount, reason=reason, voids_id=line.id, created_by=actor.id)
    db.add(row)
    db.flush()
    if line.art == "expenses":
        from . import pay_journal
        pay_journal.void_expense(db, actor, line)
    return row


# ─── Zahlungsdatei und «bezahlt» (Plan §8.2 Schritte 3–5, §8.11) ──────────────────────────────

def _debtor_party(company: CompanySettings):
    from ..domain import iban as ib
    from ..domain import pain001
    from . import address
    return pain001.Party(name=sites.legal_name(company),
                         street=" ".join(x for x in (company.street, company.street_nr) if x) or None,
                         zip=company.zip_code or None, town=company.city or None,
                         country=address.iso2(company.country), iban=ib.compact(company.iban or ""))


def debtor_problem(company: CompanySettings) -> Optional[tuple[str, str]]:
    """►► **Kann diese Gesellschaft Löhne zahlen?** – (Feld, Satz), wenn Lohnkonto oder Anschrift fehlt. ◄◄ Der
    Lauf sagt es schon in der Vorschau; zweite Form: ``_debtor`` weist die Datei damit ab."""
    from ..domain import iban as ib
    from ..domain import pain001
    why = ib.problem(company.iban, wage=True) if company.iban else "Das Lohnkonto der Gesellschaft fehlt."
    if why is not None:
        return "iban", f"Zahlungsdatei: {why}"
    why = pain001.address_problem(_debtor_party(company), "in der Anschrift der Gesellschaft")
    return ("company", f"Zahlungsdatei: {why}") if why is not None else None


def _debtor(company: CompanySettings):
    why = debtor_problem(company)
    if why is not None:
        raise Invalid(why[1], field=why[0])
    return _debtor_party(company)


def file_part(month: date, n: int) -> str:
    """Der Teil der n-ten Zahlungsdatei eines Monats im Feld ``pay.file`` – jede Datei bleibt."""
    return f"pay:{month:%Y-%m}-{n}"


@dataclass
class Pending:
    """►► **Was eine Zahlungsdatei jetzt zahlen würde** – die gültigen Abrechnungen mit Auszahlung, die noch in
    keiner Datei stehen, und je eine Zahlung; ``final``: eine Schlussabrechnung (eigene Datei, am Tag der Datei).
    Der Zahlungsauftrag (T11) und die Datei lesen dieselbe Liste. Wessen Abrechnung inzwischen anhält, steht nicht
    darin (``held``): sie wird nicht bezahlt, die übrigen schon. ◄◄"""

    slips: list[WageSlip]
    payments: list
    final: bool
    execution: date
    #: Wer freigegeben ist, aber nicht mitgeht, und warum – je ein Satz.
    held: list[str] = field(default_factory=list)

    @property
    def slip_ids(self) -> list[int]:
        return sorted(s.id for s in self.slips)


def pending(db: Session, firm: CompanySettings, month: date) -> Pending:
    """Die Auszahlungen der nächsten Zahlungsdatei des Monats – 409 ``stale``, solange eine freigegebene
    Abrechnung heute anders rechnet; 422, wenn nichts offen ist; 409 ``halt``, wenn jede offene Abrechnung
    anhält. Wer anhält (``held_back``), geht nicht mit – die übrigen schon. Ist ein späterer Monat schon freigegeben,
    ändert sich eine Abrechnung nicht mehr (``pay_slips.closed``): sie wird bezahlt, wie sie freigegeben ist."""
    from ..domain import pain001
    company = firm.object_id
    filed = pay_slips.filed_slips(db, company, month)
    valid = [s for s in pay_slips.slips(db, company=company, month=month) if s.id not in filed]
    now = {s.id: _now(db, s) for s in valid}
    why = {s.id: x for s in valid if (x := held_back(db, s, now[s.id])) is not None}
    held = list(why.values())
    valid = [s for s in valid if s.id not in why and now[s.id].checksum is not None]
    todo = [s for s in valid if Decimal(s.slip["payout"]) > 0]
    # Lohn 3: eine Schlussabrechnung geht in eine eigene Datei, ausgeführt am Tag der Datei – und
    # nur ihre Art zählt für «inzwischen anders» (eine reguläre hält die Schlussabrechnung nicht auf).
    finals = [s for s in todo if s.kind != "regular"]
    todo = finals or todo
    _no_stale([(s, now[s.id]) for s in valid if (s.kind != "regular") == bool(finals)])
    if not todo and held:
        raise Conflict(" ".join(held), code="halt")
    if not todo:
        raise Invalid("Für diesen Monat ist keine Auszahlung freigegeben, die noch in keiner "
                      "Zahlungsdatei steht.", field="month")
    execution = execution_day(db, company, month, now=bool(finals))
    payments = []
    for s in todo:
        person = people.by_object_id(db, s.person_object_id)
        party, _ = creditor(db, person, staff_facts.rows_of(db, person.object_id), execution)
        # Je Nachlauf eine eigene Nummer: im selben Monat kann die Schlussabrechnung schon bezahlt sein.
        nr = f"LOHN-{month:%Y-%m}-{person.object_id}" + (f"-N{s.id}" if s.kind == pay_slips.LATE else "")
        payments.append(pain001.Payment(nr, party, Decimal(s.slip["payout"])))
    return Pending(slips=todo, payments=payments, final=bool(finals), execution=execution, held=held)


def held_back(db: Session, s: WageSlip, now: PersonMonth) -> Optional[str]:
    """►► **Warum eine freigegebene Auszahlung nicht in die Datei geht** – der Satz mit dem Namen, ``None``: sie geht. ◄◄
    Sie hält inzwischen an (eine Absenz kam dazu, die der Lohn nicht rechnet: niemand gäbe den Betrag so noch frei), oder
    die Bank nähme Konto oder Anschrift nicht. Die übrigen hält das nicht auf."""
    if Decimal(s.slip["payout"]) <= 0:
        return None
    name = now.person.display_name
    if now.checksum is None:
        return f"Die Abrechnung von «{name}» hält inzwischen an: {' '.join(now.halts)}"
    day = execution_day(db, s.company_object_id, s.month, now=s.kind != "regular")
    why = creditor(db, now.person, staff_facts.rows_of(db, s.person_object_id), day)[1]
    return f"«{name}»: {why}" if why else None


def left_out(db: Session, company: int, month: date) -> list[str]:
    """►► **Wer freigegeben ist, aber in keine Datei kommt** – je ein Satz, für den Lauf. ◄◄"""
    filed = pay_slips.filed_slips(db, company, month)
    rows = [s for s in pay_slips.slips(db, company=company, month=month) if s.id not in filed]
    return [x for s in rows if (x := held_back(db, s, _now(db, s))) is not None]


def _now(db: Session, s: WageSlip) -> PersonMonth:
    """Eine freigegebene Abrechnung, wie sie heute wäre – ändert sie sich nicht mehr, wie sie ist."""
    from . import payroll_late
    person = people.by_object_id(db, s.person_object_id)
    if pay_slips.closed(db, s):
        return payroll_late.frozen(person, s)
    if s.kind == pay_slips.LATE:
        return payroll_late.again(db, s)
    return compute(db, person, s.company_object_id, s.month)


def make_file(db: Session, actor: UserProfile, company: int, month: date):
    """►►► **Zahlungsdatei erstellen** – pain.001 aus den gültigen Abrechnungen des Monats mit
    Auszahlung, **die noch in keiner Datei stehen** (``pending``). ◄◄◄ Eine Abrechnung steht so in genau einer
    Datei – eine Doppelzahlung ist ausgeschlossen; eine verlorene Datei lädt man als Dokument neu
    herunter. Ist eine freigegebene Abrechnung heute anders (``changed``) → 409 ``stale``: erst neu
    freigeben. **Tor T11** (E7): ist an der Gesellschaft eine zweite Person gesetzt, entsteht die Datei nur aus
    einem Zahlungsauftrag, den sie unterschrieben hat – für genau diese Auszahlungen. Je Datei eine neue
    ``MsgId``, die ``EndToEndId`` bleibt je Person und Monat gleich; das Dokument trägt das Schloss (nur Admin)
    und ein Geldereignis «Zahlungsdatei» im Journal. Committet nicht."""
    from ..domain import pain001
    from . import documents, log, pay_journal, payroll_docs
    firm = require_company(db, actor, company)
    locks.xact(db, locks.PAYROLL, company)
    _hold_people(db, {s.person_object_id for s in pay_slips.slips(db, company=company, month=month)})
    todo = pending(db, firm, month)
    order = pay_journal.require_second(db, actor, firm, month, todo)
    debtor = _debtor(firm)
    n = len(pay_slips.events(db, company, "pay.file", month)) + 1
    msg_id = f"LOHN-{month:%Y-%m}-{company}-{n}"
    created = clock.utcnow().astimezone(clock.ZONE).replace(microsecond=0)
    raw = pain001.build(msg_id=msg_id, created=created, prefix=f"LOHN-{month:%Y-%m}",
                        execution=todo.execution, debtor=debtor, payments=todo.payments,
                        remittance=f"Lohn {payroll_docs.month_word(month)}")
    doc, _ = documents.file(db, raw=raw, filename=f"{msg_id}.xml", mime="application/xml",
                            art="Zahlungsdatei", name=f"Lohnzahlungen {payroll_docs.month_word(month)}"
                            + (f" ({n})" if n > 1 else ""),
                            source="pay", refs=[], actor=actor, viewers=[],
                            facts={"month": f"{month:%Y-%m}", "msg_id": msg_id})
    admin_only(db, doc)
    documents.set_field(db, document_object_id=doc.object_id, object_id=company,
                        part=file_part(month, n), field="pay.file")
    event = pay_journal.file_event(db, actor, company, doc, todo.execution)
    log.event(db, "pay.file", company, {"month": f"{month:%Y-%m}", "n": n, "msg_id": msg_id,
                                        "slips": [s.id for s in todo.slips], "document": doc.object_id,
                                        "execution": todo.execution.isoformat(),
                                        "created": created.isoformat(), "journal_no": event.journal_no,
                                        **({"order": order} if order else {})})
    return doc, msg_id


def admin_only(db: Session, doc) -> None:
    """►► **Das Schloss eines Papiers der Gesellschaft** (Zahlungsdatei, QST-Abrechnung): niemand
    ausser dem Admin und wer es anlegte. ◄◄ Auch ein schon vorhandenes Dokument mit derselben
    Datei (``documents.file`` erkennt es) bekommt es – ein offenes bleibt nie offen."""
    if doc.viewers is None:
        doc.viewers = []
        db.flush()


def _hold_people(db: Session, oids: Iterable[int]) -> None:
    """►► **Niemand ändert Zeit, Vertrag oder Angaben, während freigegeben oder bezahlt wird** – die Sperre
    jeder Person (``locks.person``), nach ``locks.PAYROLL`` und der Reihe nach (wie
    ``pay_slips.lock_lines``: so wartet nie einer auf den anderen im Kreis). ◄◄"""
    for (pid,) in db.query(UserProfile.id).filter(UserProfile.object_id.in_(set(oids))).order_by(UserProfile.id).all():
        locks.person(db, pid)


def _no_stale(rows: list[tuple[WageSlip, PersonMonth]]) -> None:
    """409 ``stale``, solange eine freigegebene Abrechnung heute anders rechnet – neu freigeben hilft."""
    for s, pm in rows:
        if pm.checksum != s.checksum:
            raise Conflict(f"Die Abrechnung von «{pm.person.display_name}» rechnet inzwischen anders "
                           f"– erst neu freigeben, dann die Zahlungsdatei.", code="stale")


def unpaid_files(db: Session, company: int, month: date) -> list[Log]:
    """Die Zahlungsdateien des Monats, die noch nicht als bezahlt gemeldet sind – älteste zuerst."""
    paid_ids = {e.payload["msg_id"] for e in pay_slips.events(db, company, "pay.paid", month)}
    return [e for e in pay_slips.events(db, company, "pay.file", month) if e.payload["msg_id"] not in paid_ids]


def execution_of(db: Session, company: int, event: Log) -> date:
    """►► **Der Ausführungstag einer Zahlungsdatei** – aus ihrem Ereignis. ◄◄ Ein älteres nennt ihn nicht: eine
    Schlussabrechnung ging am Tag der Datei, die übrigen am Bankwerktag vor dem Zahltag – nie vor dem Tag der Datei."""
    if event.payload.get("execution"):
        return date.fromisoformat(event.payload["execution"])
    month = month_of(event.payload["month"])
    made = clock.local_day(datetime.fromisoformat(event.payload["created"]))
    ids = [int(i) for i in event.payload["slips"]]
    if db.query(WageSlip.id).filter(WageSlip.id.in_(ids), WageSlip.kind != "regular").first() is not None:
        return made
    return max(made, pr.execution_day(pr.payday(month, pay_slips.holidays_of(db, company, month.year))))


def paid(db: Session, actor: UserProfile, company: int, month: date, day: date,
         msg_id: Optional[str] = None) -> str:
    """►► **Bezahlt** – eine Zahlungsdatei des Monats ist ausgeführt (Ereignis ``pay.paid``): die mit
    der Nummer ``msg_id``, ohne Nummer die älteste noch offene. ◄◄ Eine Datei nur einmal; der Tag nie in
    der Zukunft und nie vor ihrem Ausführungstag."""
    from . import log
    require_company(db, actor, company)
    locks.xact(db, locks.PAYROLL, company)
    if not pay_slips.events(db, company, "pay.file", month):
        raise Invalid("Für diesen Monat gibt es keine Zahlungsdatei.", field="month")
    if msg_id and all(e.payload["msg_id"] != msg_id for e in pay_slips.events(db, company, "pay.file", month)):
        raise NotFound(f"Eine Zahlungsdatei «{msg_id}» gibt es in diesem Monat nicht.")
    files = [e for e in unpaid_files(db, company, month) if msg_id in (None, e.payload["msg_id"])]
    if not files:
        raise Conflict(f"Die Zahlungsdatei «{msg_id}» ist schon als bezahlt gemeldet." if msg_id else
                       "Jede Zahlungsdatei dieses Monats ist schon als bezahlt gemeldet.", code="paid")
    msg_id = files[0].payload["msg_id"]
    if day > clock.today():
        raise Invalid("Bezahlt wird nicht in der Zukunft.", field="day")
    first = execution_of(db, company, files[0])
    if day < first:
        raise Invalid(f"Die Bank zahlt diese Datei erst am {clock.day(first)} – vorher ist sie nicht bezahlt.",
                      field="day")
    log.event(db, "pay.paid", company, {"month": f"{month:%Y-%m}", "msg_id": msg_id,
                                        "day": day.isoformat()})
    return msg_id
