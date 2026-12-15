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
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import payroll as pr
from ..domain import policy
from ..domain import qst_tariff as qt
from ..domain import staff_facts as sf
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.leaving import short
from ..models import Address, CompanySettings, Log, PayLine, TimeContract, UserProfile, WageSlip
from . import pay_rates, people, sites, staff_facts, timekeeping

#: Wo am Personendatensatz und an der Gesellschaft (``data-todo``).
SECTION = "lohn"
#: Gebaut ist die Quellensteuer nur für diese Kantone (Soll §5.2).
QST_CANTONS = ("SG",)
#: Freigebbar ab diesem Tag des Monats (Plan §8.2, 7-Tage-Regel).
RELEASE_FROM_DAY = 8


def slip_part(month: date) -> str:
    return f"pay:{month:%Y-%m}"


def first_of(month: date) -> date:
    return month.replace(day=1)


def month_of(text: str) -> date:
    """«2027-01» → 1.1.2027 – sonst abgewiesen."""
    try:
        y, m = (int(x) for x in text.split("-"))
        return date(y, m, 1)
    except (ValueError, TypeError):
        raise Invalid(f"«{text}» ist kein Monat (JJJJ-MM).", field="month") from None


# ─── Wer und welche Abschnitte ───────────────────────────────────────────────────────────────

def sections(book: timekeeping.Book, company: int, month: date,
             until: Optional[date] = None) -> list[pr.Section]:
    """►► **Die Vertragsabschnitte im Monat** bei dieser Gesellschaft – je Vertrag mit Lohn die
    zusammenhängenden Tage (Austritt = 0 h beendet; ``until`` = der Austrittstag A aus der Kündigung,
    auch wenn der 0-h-Vertrag noch fehlt – ``paid_until``). ◄◄"""
    out: list[pr.Section] = []
    current, start, day = None, None, month
    end = pr.month_end(month) if until is None else min(pr.month_end(month), until)
    while day <= end + timedelta(days=1):
        c = timekeeping.contract_on(book, day) if day <= end else None
        if c is not None and not (timekeeping.has_wage(c) and c.company_object_id == company):
            c = None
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


def paid_until(db: Session, person: UserProfile, book: timekeeping.Book) -> Optional[date]:
    """►► **Bis wann Lohn läuft** – der Austrittstag A (``leaving.exit_day``, mit dem
    Wiedereintritt), sonst ``None``. ◄◄ Nach A gibt es keine Abrechnung mehr."""
    from . import leaving
    return leaving.exit_day(db, person, book)


def employees(db: Session, company: int, month: date) -> list[UserProfile]:
    """Die Personen mit einem Lohnvertrag bei der Gesellschaft, der den Monat berührt."""
    oids = {o for (o,) in db.query(TimeContract.person_object_id).filter(
        TimeContract.company_object_id == company, TimeContract.monthly_wage.isnot(None),
        TimeContract.valid_from <= pr.month_end(month)).distinct().all()}
    found = []
    for oid in sorted(oids):
        person = people.by_object_id(db, oid)
        book = timekeeping.load(db, person) if person is not None else None
        if person is not None and sections(book, company, month, paid_until(db, person, book)):
            found.append(person)
    return found


# ─── Abrechnungen lesen (die gültigen) ──────────────────────────────────────────────────────

def slips(db: Session, *, company: Optional[int] = None, person: Optional[int] = None,
          month: Optional[date] = None, year: Optional[int] = None) -> list[WageSlip]:
    """►► **Die gültigen Abrechnungen** – keine ersetzte (``replaces_id``). ◄◄ Im Lesedurchgang
    (``core/reading``) je Frage einmal."""
    from ..core import reading
    return reading.cached(("slips", company, person, month, year),
                          lambda: _slips(db, company, person, month, year))


def _slips(db: Session, company: Optional[int], person: Optional[int], month: Optional[date],
           year: Optional[int]) -> list[WageSlip]:
    q = db.query(WageSlip)
    if company is not None:
        q = q.filter(WageSlip.company_object_id == company)
    if person is not None:
        q = q.filter(WageSlip.person_object_id == person)
    if month is not None:
        q = q.filter(WageSlip.month == month)
    if year is not None:
        q = q.filter(WageSlip.month >= date(year, 1, 1), WageSlip.month <= date(year, 12, 1))
    rows = q.order_by(WageSlip.month, WageSlip.id).all()
    gone = {r.replaces_id for r in db.query(WageSlip.replaces_id).filter(
        WageSlip.replaces_id.in_([r.id for r in rows])).all()} if rows else set()
    return [r for r in rows if r.id not in gone]


def year_of(db: Session, person: int, company: int, month: date) -> pr.Year:
    """Das Jahr bis zum Vormonat – aus den gültigen Abrechnungen bei dieser Gesellschaft."""
    y = pr.Year()
    for s in slips(db, company=company, person=person, year=month.year):
        if s.month < month:
            y.add(s.slip["sums"])
    return y


def hand_lines(db: Session, person: int, month: date) -> list[PayLine]:
    """Die Zeilen von Hand des Monats, die gelten (nicht zurückgenommen, keine Rücknahme)."""
    rows = (db.query(PayLine).filter(PayLine.person_object_id == person, PayLine.month == month)
            .order_by(PayLine.id).all())
    voided = {r.voids_id for r in rows if r.voids_id}
    return [r for r in rows if r.voids_id is None and r.id not in voided]


def lines_with_voids(db: Session, person: int) -> list[tuple[PayLine, Optional[PayLine]]]:
    """►► **Jede Zeile von Hand einer Person mit ihrer Rücknahme** – (Zeile, Gegenzeile oder
    ``None``). ◄◄ Was gilt, sagt ``hand_lines``; hier bleibt eine zurückgenommene Zeile sichtbar,
    mit dem Grund der Rücknahme (append-only: nichts verschwindet)."""
    rows = (db.query(PayLine).filter(PayLine.person_object_id == person)
            .order_by(PayLine.month, PayLine.id).all())
    voids = {r.voids_id: r for r in rows if r.voids_id}
    return [(r, voids.get(r.id)) for r in rows if r.voids_id is None]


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

    @property
    def kind(self) -> str:
        return "final" if self.leave is not None else "regular"

    def release_problem(self, today: date) -> Optional[str]:
        """Eine Schlussabrechnung ist freigebbar ab ihrem Zahltag (Soll §1.9)."""
        if self.payday is not None and today < self.payday:
            return f"Schlussabrechnung freigebbar ab {short(self.payday)}."
        return None


def _fact(rows, kind: str, day: date, key: str = "") -> Optional[dict]:
    found = staff_facts.at(None, 0, kind, day, key, rows=rows)
    return found.value if found is not None else None


def _required_halts(person: UserProfile, rows, day: date) -> list[str]:
    """Bestätigte Pflichtangaben (Soll §0.1) – Gemeldetes zählt erst mit der Bestätigung."""
    wanted = list(sf.REQUIRED)
    nationality = _fact(rows, "nationality", day)
    if nationality is not None and not pr.is_swiss(nationality):
        wanted.append("permit")
    missing = [sf.CATALOG[k].label for k in wanted if _fact(rows, k, day) is None]
    out = [f"Personalangaben fehlen oder sind nicht bestätigt: {', '.join(missing)}."] if missing else []
    if person.date_of_birth is None:
        out.insert(0, "Geburtsdatum fehlt.")
    return out


def _qst_in(db: Session, person: UserProfile, rows, company: int, month: date,
            rates: pr.Rates) -> tuple[Optional[pr.QstIn], list[str]]:
    """►► **Die Quellensteuer der Person** – oder die Sätze, warum sie anhält (Soll F17). ◄◄"""
    last = pr.month_end(month)
    liable = liable_days(rows, month)
    if not liable:
        return None, []
    canton, why = staff_facts.residence(db, person)
    if canton is None:
        return None, [why]
    if canton not in QST_CANTONS:
        return None, [f"Quellensteuer {canton} ist nicht gebaut – nur {', '.join(QST_CANTONS)}."]
    moved = moved_in(db, person, month)
    if moved:
        return None, [moved]
    tariff_fact = _fact(rows, "qst_tariff", liable[0]) or _fact(rows, "qst_tariff", last)
    other = _fact(rows, "other_employment", last)
    halts = []
    if tariff_fact is None:
        halts.append("Der Quellensteuer-Tarif fehlt oder ist nicht bestätigt.")
    elif tariff_fact["canton"] != canton:
        halts.append(sf.canton_mismatch(tariff_fact["canton"], canton))
    elif tariff_fact["code"][0] == "C" and _fact(rows, "spouse", last) is None:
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
    return [month + timedelta(days=i) for i in range(pr.month_end(month).day)]


def liable_days(rows, month: date) -> list[date]:
    """►► **Quellensteuer-pflichtig im Monat** ist, wer an irgendeinem Tag des Monats pflichtig ist
    (Soll §1.8): die Pflicht beginnt mit dem Monat des Beginns und endet erst nach dem Monat, in dem
    C, Einbürgerung oder Heirat eintritt. ◄◄ Die pflichtigen Tage, ältester zuerst."""
    return [d for d in days_of(month) if staff_facts.qst_liable(rows, d)]


_ADDRESS_KEYS = ("region", "zip", "city", "country", "is_default_delivery", "is_active", "account")


def moved_in(db: Session, person: UserProfile, month: date) -> Optional[str]:
    """►► **Ein Wechsel der privaten Anschrift im Monat** – der Satz, oder ``None``. ◄◄ Gilt nur,
    wenn die Person schon vor dem Monat eine private Anschrift hatte (ein Eintritt mit neuer
    Anschrift ist kein Wechsel); geändert heisst: eine neue private Standardanschrift seit
    Monatsbeginn oder eine Änderung an Ort, PLZ, Kanton, Land oder Standard (aus dem Log). Die Abrechnung des
    Monats friert Kanton und Gemeinde ein; ein Kantonswechsel im Monat ist nicht gebaut."""
    since = datetime.combine(month, datetime.min.time(), tzinfo=clock.ZONE)
    mine = db.query(Address).filter(Address.owner_id == person.id,
                                    Address.account == "private").all()
    if not any(a.created_at < since for a in mine):
        return None
    changed = any(a.created_at >= since and a.is_active and a.is_default_delivery for a in mine)
    if not changed:
        rows = db.query(Log.changes).filter(
            Log.table_name == "addresses", Log.row_key.in_([str(a.id) for a in mine]),
            Log.at >= since).all()
        changed = any(set(c or {}) & set(_ADDRESS_KEYS) for (c,) in rows)
    if not changed:
        return None
    return (f"Die private Anschrift änderte sich im {clock.MONTHS[month.month - 1]} {month.year} – "
            f"Wohnort und Kanton gelten für den ganzen Monat; ein Wechsel im Monat ist nicht "
            f"gebaut.")


def claim_on(rows, key: str, day: date) -> Optional[tuple[str, Optional[str]]]:
    """►► **Der Anspruch auf eine Familienzulage an einem Tag** – (Art, Betrag) aus der bestätigten
    Angabe ``allowance`` des Kindes ``key``; ``None`` ohne Anspruch («keine», beendet, abgelaufen).
    EINE Lesart für den Monat (``_allowances``) und für den Unfalltag (``payroll_time``). ◄◄"""
    v = _fact(rows, "allowance", day, key)
    if v is None or v.get("kind") in (None, "none"):
        return None
    if v.get("until") and date.fromisoformat(v["until"]) < day:
        return None
    return v["kind"], v.get("amount")


def allowance_keys(rows) -> list[str]:
    return list(dict.fromkeys(r.key for r in rows if r.kind == "allowance"))


def _allowances(rows, month: date) -> list[pr.AllowanceIn]:
    """►► **Die bestätigten Familienzulagen im Monat** – je Kind der Anspruch Tag für Tag über die
    ganze Kette (Ändern ab, Beenden, «keine» ab Mitte Monat): je gleicher Art und gleichem Betrag
    ein Abschnitt, mit dem Vornamen des Kindes. ◄◄"""
    out = []
    for key in allowance_keys(rows):
        child = _fact(rows, "child", pr.month_end(month), key) or {}
        current, start, prev = None, None, None
        for day in days_of(month) + [None]:
            claim = claim_on(rows, key, day) if day is not None else None
            if claim != current:
                if current is not None:
                    out.append(pr.AllowanceIn(current[0], child.get("first_name", ""), start, prev,
                                              Decimal(current[1]) if current[1] else None))
                current, start = claim, day
            prev = day
    return out


def _months_employed(book: timekeeping.Book, company: int, year: int) -> int:
    return sum(1 for m in range(1, 13) if sections(book, company, date(year, m, 1)))


def _month_in(db: Session, person: UserProfile, rows, book, company: int, month: date,
              rates: pr.Rates, secs: list[pr.Section], leave=None
              ) -> tuple[Optional[pr.MonthIn], list[str]]:
    halts = _required_halts(person, rows, pr.month_end(month))
    if leave is not None:
        halts += _final_halts(db, person, book, company, month, leave)
    last = secs[-1]
    if pr.low_wage(last.wage, last.thirteenth, _months_employed(book, company, month.year),
                   rates.low_wage_year):
        halts.append("Geringfügiger Lohn – nicht gebaut.")
    if rates.admin_cost_tiered:
        halts.append("Gestaffelte Verwaltungskosten – nicht gebaut.")
    qst, why = _qst_in(db, person, rows, company, month, rates)
    halts += why
    if halts:
        return None, halts
    bvg = _fact(rows, "bvg", last.end)
    sex = (_fact(rows, "sex", last.end) or {}).get("sex")
    from . import payroll_time
    la = payroll_time.la_of_lines(db, person.object_id)
    hand = [pr.HandIn(h.art, Decimal(h.amount), h.reason, la=la.get(h.id))
            for h in hand_lines(db, person.object_id, month)]
    time = payroll_time.time_in(db, book, rows, company, month, rates)
    final = None
    if leave is not None:
        from . import payroll_final
        time = payroll_final.time_until(book, company, month, leave.day, time)
        final = payroll_final.final_in(book, leave)
    allowances = [a for a in _allowances(rows, month) if leave is None or a.start <= leave.day]
    if leave is not None:
        allowances = [dataclasses.replace(a, end=min(a.end, leave.day)) for a in allowances]
    return pr.MonthIn(month=month, rates=rates, sections=secs, born=person.date_of_birth,
                      sex=sex, allowances=allowances, hand=hand,
                      bvg=(Decimal(bvg["employee"]), Decimal(bvg["employer"])) if bvg else None,
                      qst=qst, year=year_of(db, person.object_id, company, month),
                      time=time, final=final), []


def _final_halts(db: Session, person: UserProfile, book, company: int, month: date,
                 leave) -> list[str]:
    """►► **Halt der Schlussabrechnung** (Soll §6): die Abrechnung des Monats steht schon in einer
    Zahlungsdatei (ein echter Spätfall) · die Ferienkürzung ist nicht entschieden. ◄◄"""
    from . import payroll_final
    out = []
    regular = [s for s in slips(db, company=company, person=person.object_id, month=month)
               if s.kind == "regular"]
    if regular and regular[-1].id in filed_slips(db, company, month):
        out.append(f"Die Abrechnung {clock.MONTHS[month.month - 1]} {month.year} steht schon in "
                   f"einer Zahlungsdatei; der Austritt am {short(leave.day)} kam danach – nicht "
                   f"gebaut.")
    c = payroll_final.cut(book, leave.day.year, leave.day)
    if c is not None and c.open:
        out.append(c.sentence())
    return out


def compute(db: Session, person: UserProfile, company: int, month: date) -> PersonMonth:
    """►►► **Eine Person im Monat** – die Abrechnung, wie sie jetzt wäre, oder die Gründe, warum
    sie anhält. Schreibt nichts. ◄◄◄"""
    out = PersonMonth(person)
    current = slips(db, company=company, person=person.object_id, month=month)
    out.released = current[-1] if current else None
    out.filed = out.released is not None and out.released.id in filed_slips(db, company, month)
    rates = pay_rates.at(db, company, month)
    if rates is None:
        out.halts = [f"Für {clock.MONTHS[month.month - 1]} {month.year} fehlen die Sätze der "
                     f"Gesellschaft."]
        return out
    book = timekeeping.load(db, person)
    secs = sections(book, company, month, paid_until(db, person, book))
    if not secs:
        out.halts = ["Kein Lohnvertrag im Monat."]
        return out
    rows = staff_facts.rows_of(db, person.object_id)
    from . import payroll_final
    leave = payroll_final.leave_in(db, person, book, rows, company, month)
    if leave is not None:
        secs = payroll_final.clip(secs, leave.day)
        out.leave = leave
        out.payday = leave.payday(holidays_of(db, company, month.year))
    m, out.halts = _month_in(db, person, rows, book, company, month, rates, secs, leave)
    if m is None:
        return out
    try:
        out.slip = pr.calc(m)
    except pr.Halt as h:
        out.halts = list(h.sentences)
        return out
    if out.slip.get("qst"):
        out.slip["qst"]["town"] = _town(db, person)
    if leave is not None:
        out.slip["final"] = {"exit_day": leave.day.isoformat(), "by": leave.by,
                             "payday": out.payday.isoformat()}
    out.halts = _payout_halts(db, person, rows, out.slip)
    out.checksum = pr.checksum(out.slip)
    return out


def _town(db: Session, person: UserProfile) -> str:
    """Die Gemeinde der privaten Anschrift – eingefroren in der Abrechnung (mit dem Kanton in
    ``qst``); die QST-Abrechnung liest sie dort, nie die Anschrift von heute."""
    from . import address_book
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    return (a.city or "") if a else ""


def _payout_halts(db: Session, person: UserProfile, rows, slip: dict) -> list[str]:
    """Eine Auszahlung braucht ein Lohnkonto und eine Anschrift, die die Bank nimmt (pain.001)."""
    if Decimal(slip["payout"]) <= 0:
        return []
    from ..domain import pain001
    party = creditor(db, person, rows, date.fromisoformat(slip["month"]))
    why = pain001.address_problem(party) if party is not None else "Das Lohnkonto fehlt."
    return [why] if why else []


def creditor(db: Session, person: UserProfile, rows, month: date):
    """Name, private Anschrift und Lohnkonto der Person – wie sie in die Zahlungsdatei gehen."""
    from ..domain import pain001
    from . import address_book
    account = _fact(rows, "iban", pr.month_end(month))
    if account is None:
        return None
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    return pain001.Party(name=account.get("holder") or person.display_name,
                         street=(a.street1 or None) if a else None, zip=(a.zip or None) if a else None,
                         town=(a.city or None) if a else None, country=(a.country or None) if a else None,
                         iban=account["iban"])


# ─── Vorschau ───────────────────────────────────────────────────────────────────────────────

def require_company(db: Session, actor: UserProfile, company: int) -> CompanySettings:
    policy.require(actor, "pay.admin")
    return sites.require_own(db, company)


def preview(db: Session, actor: UserProfile, company: int, month: date) -> list[PersonMonth]:
    """►► **Die Vorschau** – je Person mit Lohnvertrag im Monat; schreibt nichts. ◄◄"""
    require_company(db, actor, company)
    return [compute(db, p, company, month) for p in employees(db, company, month)]


# ─── Ereignisse lesen ───────────────────────────────────────────────────────────────────────

def events(db: Session, company: int, name: str, month: Optional[date] = None) -> list[Log]:
    """Die Ereignisse ``pay.*`` einer Gesellschaft (je Monat) – im Lesedurchgang einmal."""
    from ..core import reading
    return reading.cached(("events", company, name, month),
                          lambda: _events(db, company, name, month))


def _events(db: Session, company: int, name: str, month: Optional[date]) -> list[Log]:
    q = db.query(Log).filter(Log.event == name, Log.object_id == company)
    if month is not None:
        q = q.filter(Log.payload["month"].astext == f"{month:%Y-%m}")
    return q.order_by(Log.id).all()


def filed_slips(db: Session, company: int, month: date) -> set[int]:
    """Die Abrechnungen, die in einer Zahlungsdatei stehen – sie gibt man nicht neu frei."""
    return {int(i) for e in events(db, company, "pay.file", month) for i in e.payload["slips"]}


def filed_months(db: Session, person: int) -> set[date]:
    """►► **Die Monate einer Person, deren Abrechnung in einer Zahlungsdatei steht.** ◄◄"""
    valid = slips(db, person=person)
    if not valid:
        return set()
    filed = {int(i) for e in db.query(Log).filter(
        Log.event == "pay.file", Log.object_id.in_({s.company_object_id for s in valid}))
        for i in e.payload["slips"]}                   # EINE Abfrage, nicht je Monat
    return {s.month for s in valid if s.id in filed}


def paid_slips(db: Session, company: int, month: date) -> set[int]:
    """Die Abrechnungen einer Datei, die als bezahlt gemeldet ist."""
    files = {e.payload["msg_id"]: e.payload["slips"] for e in events(db, company, "pay.file", month)}
    return {int(i) for e in events(db, company, "pay.paid", month)
            for i in files.get(e.payload["msg_id"], [])}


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
          slip: dict):
    """Der Kopf der Lohnabrechnung aus Stammdaten, Anstellung und Angaben."""
    from . import address_book, payroll_docs
    book = timekeeping.load(db, person)
    secs = sections(book, company.object_id, month)
    c = timekeeping.contract_on(book, secs[-1].end)
    first = timekeeping.first_of(book, c) if c is not None else None
    since = (first.service_from or first.valid_from) if first is not None else secs[0].start
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    lines = [person.display_name] + ([a.street1, f"{a.zip} {a.city}".strip()] if a else [])
    rates = pay_rates.at(db, company.object_id, month)
    pct = pr.pensum(secs[-1].minutes, rates.normal_weekly_minutes)
    ahv = _fact(rows, "ahv_nr", pr.month_end(month)) or {}
    iban = (_fact(rows, "iban", pr.month_end(month)) or {}).get("iban", "")
    owner = sites.legal_name(company)
    return payroll_docs.Head(
        person=[x for x in lines if x], employer=owner,
        sender=f"{owner} · {company.street or ''} {company.street_nr or ''}, "
               f"{company.zip_code or ''} {company.city or ''}".replace(" ,", ","),
        ahv_nr=ahv.get("number", ""), function=(c.function if c is not None else "") or "",
        pensum=f"{pct:.0f} % · {Decimal(secs[-1].minutes) / 60:.1f} h".replace(".0 h", " h"),
        since=f"{since:%d.%m.%Y}", iban=iban)


def _paper(db: Session, actor: UserProfile, person: UserProfile, company: CompanySettings,
           month: date, slip: dict):
    """Das Papier der Abrechnung – ein Dokument im Feld ``pay.slip`` mit dem Schloss der Person;
    in seinen Angaben nur Monat und Art (keine Beträge, ``facts`` steht im Log)."""
    from . import documents, payroll_docs
    rows = staff_facts.rows_of(db, person.object_id)
    head = _head(db, person, company, rows, month, slip)
    final = slip.get("final")
    pay = (date.fromisoformat(final["payday"]) if final else
           pr.payday(month, holidays_of(db, company.object_id, month.year)))
    html = payroll_docs.slip_html(slip, head, month=month, pay=pay)
    word = "Schlussabrechnung" if final else "Lohnabrechnung"
    doc, _ = documents.file(
        db, raw=html.encode("utf-8"), filename=f"{word.lower()}-{month:%Y-%m}.html",
        mime="text/html", art=word,
        name=f"{word} {payroll_docs.month_word(month)}", source="pay", refs=[], actor=actor,
        facts={"month": f"{month:%Y-%m}", "kind": "final" if final else "regular"},
        viewers=[person.object_id])
    staff_facts.lock(db, doc, person)
    documents.set_field(db, document_object_id=doc.object_id, object_id=person.object_id,
                        part=slip_part(month), field="pay.slip")
    return doc


def holidays_of(db: Session, company: int, year: int) -> set[date]:
    from ..models import Holiday
    return {h.day for h in db.query(Holiday).filter(
        Holiday.company_object_id == company, Holiday.is_active.is_(True),
        Holiday.day >= date(year, 1, 1), Holiday.day <= date(year, 12, 31)).all()}


def _write(db: Session, actor: UserProfile, pm: PersonMonth, company: CompanySettings,
           month: date) -> WageSlip:
    from . import documents
    old = pm.released
    doc = _paper(db, actor, pm.person, company, month, pm.slip)
    row = WageSlip(person_object_id=pm.person.object_id, company_object_id=company.object_id,
                   month=month, kind=pm.kind, slip=pm.slip, checksum=pm.checksum,
                   document_id=doc.id, replaces_id=old.id if old else None, created_by=actor.id)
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
    prev = pr.prev_month(month)
    book = timekeeping.load(db, person)
    if prev < pr.TAKEOVER or not sections(book, company, prev, paid_until(db, person, book)):
        return None
    if slips(db, company=company, person=person.object_id, month=prev):
        return None
    return (f"«{person.display_name}»: zuerst {clock.MONTHS[prev.month - 1]} {prev.year} "
            f"freigeben – die Monate gehen der Reihe nach.")


def release(db: Session, actor: UserProfile, company: int, month: date,
            shown: dict[int, str]) -> list[WageSlip]:
    """►►► **Prüfen und freigeben** – je Person, die die Vorschau zeigte (``shown``: Objektnummer
    → Prüfsumme). ◄◄◄ Unter ``locks.PAYROLL``: rechnet noch einmal; weicht die Prüfsumme ab → 409
    «inzwischen geändert»; hält die Person an → 409 mit dem Satz; steht sie schon in einer
    Zahlungsdatei → 409. Gleiche Abrechnung wie freigegeben: nichts. Committet nicht."""
    firm = require_company(db, actor, company)
    why = release_problem(month, clock.today())
    if month < pr.TAKEOVER:
        raise Invalid(why, field="month")
    locks.xact(db, locks.PAYROLL, company)
    if not shown:
        raise Invalid("Niemand zum Freigeben gewählt.", field="people")
    written: list[WageSlip] = []
    waiting: list[str] = []
    for oid, checksum in shown.items():
        person = people.by_object_id(db, oid)
        if person is None:
            raise NotFound(f"Eine Person {oid} gibt es nicht.")
        pm = compute(db, person, company, month)
        if pm.halts or pm.slip is None:
            raise Conflict(f"«{person.display_name}»: {' '.join(pm.halts)}", code="halt")
        early = pm.release_problem(clock.today()) if pm.leave is not None else why
        if early is not None:
            if pm.leave is None:
                raise Invalid(early, field="month")
            # Eine Schlussabrechnung vor ihrem Zahltag wartet – der übrige Lauf geht.
            waiting.append(f"«{person.display_name}»: {early}")
            continue
        if pm.checksum != checksum:
            raise Conflict(f"Die Abrechnung von «{person.display_name}» hat sich inzwischen "
                           f"geändert – bitte die Vorschau neu laden.", code="stale")
        if pm.released is not None and pm.released.checksum == pm.checksum:
            continue
        later = [x for x in slips(db, company=company, person=oid) if x.month > month]
        if pm.released is not None and later:
            raise Conflict(f"«{person.display_name}» ist für {clock.MONTHS[later[0].month.month - 1]} "
                           f"{later[0].month.year} schon freigegeben – {clock.MONTHS[month.month - 1]} "
                           f"neu freigeben ginge an deren Jahressummen vorbei; korrigiert wird im "
                           f"nächsten offenen Monat mit einer Zeile.", code="later")
        if pm.filed:
            raise Conflict(f"Die Abrechnung von «{person.display_name}» steht schon in einer "
                           f"Zahlungsdatei – korrigiert wird im nächsten Monat mit einer Zeile.",
                           code="filed")
        gap = order_problem(db, person, company, month)
        if gap is not None:
            raise Conflict(gap, code="order")
        written.append(_write(db, actor, pm, firm, month))
    if waiting and len(waiting) == len(shown):
        raise Conflict(" ".join(waiting), code="early")
    if written:
        from . import log
        log.event(db, "pay.released", company, {"month": f"{month:%Y-%m}",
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
    _lock_person(db, person)
    _not_filed(db, person, month)
    row = PayLine(person_object_id=person.object_id, month=month, art=art, amount=amount,
                  reason=reason, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def _lock_person(db: Session, person: UserProfile) -> None:
    """Eine Zeile von Hand ändert die Rechnung – sie läuft unter ``locks.PAYROLL`` jeder
    Gesellschaft, mit der die Person einen Vertrag hat (wie Freigeben und Zahlungsdatei)."""
    firms = {c for (c,) in db.query(TimeContract.company_object_id).filter(
        TimeContract.person_object_id == person.object_id).distinct().all() if c is not None}
    for c in sorted(firms):
        locks.xact(db, locks.PAYROLL, c)
    # Auch ohne Vertrag läuft eine Person nach der anderen (Spesen einer Person ohne Lohn).
    db.query(UserProfile.id).filter(UserProfile.id == person.id).with_for_update().one()


def _not_filed(db: Session, person: UserProfile, month: date) -> None:
    for s in slips(db, person=person.object_id, month=month):
        if s.id in filed_slips(db, s.company_object_id, month):
            raise Conflict(f"{clock.MONTHS[month.month - 1]} {month.year} steht schon in einer "
                           f"Zahlungsdatei – die Zeile gehört in einen späteren Monat.",
                           code="filed", field="month")


def void_line(db: Session, actor: UserProfile, person: UserProfile, line_id: int,
              reason: str) -> PayLine:
    """Eine falsche Zeile zurücknehmen – eine neue Zeile mit ``voids_id`` (append-only)."""
    policy.require(actor, "pay.admin")
    line = db.get(PayLine, line_id)
    if line is None or line.person_object_id != person.object_id or line.voids_id is not None:
        raise NotFound(f"Die Zeile «{line_id}» gibt es bei «{person.display_name}» nicht.")
    _lock_person(db, person)
    if all(x.id != line.id for x in hand_lines(db, person.object_id, line.month)):
        raise Conflict("Diese Zeile ist schon zurückgenommen.", code="voided")
    _not_filed(db, person, line.month)
    reason = (reason or "").strip()
    if not reason or len(reason) > REASON_MAX:
        raise Invalid(f"Der Grund ist Pflicht (höchstens {REASON_MAX} Zeichen).", field="reason")
    row = PayLine(person_object_id=person.object_id, month=line.month, art=line.art,
                  amount=line.amount, reason=reason, voids_id=line.id, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


# ─── Zahlungsdatei und «bezahlt» (Plan §8.2 Schritte 3–5, §8.11) ──────────────────────────────

def _debtor(company: CompanySettings):
    from ..domain import iban as ib
    from ..domain import pain001
    from . import address
    why = ib.problem(company.iban, wage=True) if company.iban else "Das Lohnkonto der Gesellschaft fehlt."
    if why is not None:
        raise Invalid(f"Zahlungsdatei: {why}", field="iban")
    party = pain001.Party(name=sites.legal_name(company),
                          street=" ".join(x for x in (company.street, company.street_nr) if x) or None,
                          zip=company.zip_code or None, town=company.city or None,
                          country=address.iso2(company.country), iban=ib.compact(company.iban))
    why = pain001.address_problem(party)
    if why is not None:
        raise Invalid(f"Zahlungsdatei, Anschrift der Gesellschaft: {why}", field="company")
    return party


def file_part(month: date, n: int) -> str:
    """Der Teil der n-ten Zahlungsdatei eines Monats im Feld ``pay.file`` – jede Datei bleibt."""
    return f"pay:{month:%Y-%m}-{n}"


def make_file(db: Session, actor: UserProfile, company: int, month: date):
    """►►► **Zahlungsdatei erstellen** – pain.001 aus den gültigen Abrechnungen des Monats mit
    Auszahlung, **die noch in keiner Datei stehen**. ◄◄◄ Eine Abrechnung steht so in genau einer
    Datei – eine Doppelzahlung ist ausgeschlossen; eine verlorene Datei lädt man als Dokument neu
    herunter. Ist eine freigegebene Abrechnung heute anders (``changed``) → 409 ``stale``: erst neu
    freigeben. Je Datei eine neue ``MsgId``, die ``EndToEndId`` bleibt je Person und Monat gleich;
    das Dokument trägt das Schloss (nur Admin). Committet nicht."""
    from ..domain import pain001
    from . import documents, log, payroll_docs
    firm = require_company(db, actor, company)
    locks.xact(db, locks.PAYROLL, company)
    filed = filed_slips(db, company, month)
    valid = [s for s in slips(db, company=company, month=month) if s.id not in filed]
    todo = [s for s in valid if Decimal(s.slip["payout"]) > 0]
    # Lohn 3: eine Schlussabrechnung geht in eine eigene Datei, ausgeführt am Tag der Datei – und
    # nur ihre Art zählt für «inzwischen anders» (eine reguläre hält die Schlussabrechnung nicht auf).
    finals = [s for s in todo if s.kind != "regular"]
    todo = finals or todo
    _no_stale(db, company, month, [s for s in valid if (s.kind != "regular") == bool(finals)])
    if not todo:
        raise Invalid("Für diesen Monat ist keine Auszahlung freigegeben, die noch in keiner "
                      "Zahlungsdatei steht.", field="month")
    debtor = _debtor(firm)
    payments = []
    for s in todo:
        person = people.by_object_id(db, s.person_object_id)
        party = creditor(db, person, staff_facts.rows_of(db, person.object_id), month)
        why = pain001.address_problem(party) if party is not None else "Das Lohnkonto fehlt."
        if why is not None:
            raise Conflict(f"«{person.display_name}»: {why}", code="halt")
        payments.append(pain001.Payment(f"LOHN-{month:%Y-%m}-{person.object_id}", party,
                                        Decimal(s.slip["payout"])))
    n = len(events(db, company, "pay.file", month)) + 1
    msg_id = f"LOHN-{month:%Y-%m}-{company}-{n}"
    created = clock.utcnow().astimezone(clock.ZONE).replace(microsecond=0)
    pay = pr.payday(month, holidays_of(db, company, month.year))
    execution = clock.today() if finals else pr.execution_day(pay)
    raw = pain001.build(msg_id=msg_id, created=created, prefix=f"LOHN-{month:%Y-%m}",
                        execution=execution, debtor=debtor, payments=payments,
                        remittance=f"Lohn {payroll_docs.month_word(month)}")
    doc, _ = documents.file(db, raw=raw, filename=f"{msg_id}.xml", mime="application/xml",
                            art="Zahlungsdatei", name=f"Lohnzahlungen {payroll_docs.month_word(month)}"
                            + (f" ({n})" if n > 1 else ""),
                            source="pay", refs=[], actor=actor, viewers=[],
                            facts={"month": f"{month:%Y-%m}", "msg_id": msg_id})
    admin_only(db, doc)
    documents.set_field(db, document_object_id=doc.object_id, object_id=company,
                        part=file_part(month, n), field="pay.file")
    log.event(db, "pay.file", company, {"month": f"{month:%Y-%m}", "n": n, "msg_id": msg_id,
                                        "slips": [s.id for s in todo], "document": doc.object_id,
                                        "created": created.isoformat()})
    return doc, msg_id


def admin_only(db: Session, doc) -> None:
    """►► **Das Schloss eines Papiers der Gesellschaft** (Zahlungsdatei, QST-Abrechnung): niemand
    ausser dem Admin und wer es anlegte. ◄◄ Auch ein schon vorhandenes Dokument mit derselben
    Datei (``documents.file`` erkennt es) bekommt es – ein offenes bleibt nie offen."""
    if doc.viewers is None:
        doc.viewers = []
        db.flush()


def _no_stale(db: Session, company: int, month: date, open_slips: list[WageSlip]) -> None:
    """409 ``stale``, solange eine freigegebene Abrechnung heute anders rechnet – die Datei
    zahlte sonst einen Betrag, den niemand mehr so freigeben würde."""
    for s in open_slips:
        person = people.by_object_id(db, s.person_object_id)
        pm = compute(db, person, company, month)
        if pm.checksum is not None and pm.checksum != s.checksum:
            raise Conflict(f"Die Abrechnung von «{person.display_name}» rechnet inzwischen anders "
                           f"– erst neu freigeben, dann die Zahlungsdatei.", code="stale")


def unpaid_files(db: Session, company: int, month: date) -> list[Log]:
    """Die Zahlungsdateien des Monats, die noch nicht als bezahlt gemeldet sind – älteste zuerst."""
    paid_ids = {e.payload["msg_id"] for e in events(db, company, "pay.paid", month)}
    return [e for e in events(db, company, "pay.file", month) if e.payload["msg_id"] not in paid_ids]


def paid(db: Session, actor: UserProfile, company: int, month: date, day: date) -> str:
    """►► **Bezahlt** – die älteste noch offene Zahlungsdatei des Monats ist ausgeführt (Ereignis
    ``pay.paid``). ◄◄ Eine Datei nur einmal; der Tag nie in der Zukunft."""
    from . import log
    require_company(db, actor, company)
    locks.xact(db, locks.PAYROLL, company)
    if not events(db, company, "pay.file", month):
        raise Invalid("Für diesen Monat gibt es keine Zahlungsdatei.", field="month")
    files = unpaid_files(db, company, month)
    if not files:
        raise Conflict("Jede Zahlungsdatei dieses Monats ist schon als bezahlt gemeldet.",
                       code="paid")
    msg_id = files[0].payload["msg_id"]
    if day > clock.today():
        raise Invalid("Bezahlt wird nicht in der Zukunft.", field="day")
    log.event(db, "pay.paid", company, {"month": f"{month:%Y-%m}", "msg_id": msg_id,
                                        "day": day.isoformat()})
    return msg_id


# ─── Quellensteuer: Anmeldung beim Kanton (Plan §10, Soll F10) ───────────────────────────────

QST_REGISTER_DAYS = 8


def qst_start(db: Session, person: UserProfile, company: int, today: date) -> Optional[date]:
    """►► **Der erste Tag der Quellensteuer-Pflicht bei der Gesellschaft** – ``None``: bis heute
    keiner. ◄◄ Der Eintritt (erster Lohnvertrag) oder der Tag, ab dem eine Angabe die Person
    pflichtig macht (Bewilligung, Zivilstand …), was später kommt."""
    book = timekeeping.load(db, person)
    begins = [c.valid_from for c in book.contracts
              if c.company_object_id == company and c.monthly_wage is not None]
    if not begins:
        return None
    entry = max(min(begins), pr.TAKEOVER)
    rows = staff_facts.rows_of(db, person.object_id)
    days = sorted({entry} | {r.valid_from for r in rows if entry < r.valid_from <= today})
    return next((d for d in days if d <= today and staff_facts.qst_liable(rows, d)), None)


def qst_registered(db: Session, actor: UserProfile, person: UserProfile, company: int) -> None:
    """►► **Bei der Quellensteuer angemeldet** – die Person ist beim Kanton gemeldet (Ereignis
    ``pay.qst_registered`` an der Person); ohne diese Tatsache bliebe die Aufgabe. ◄◄ Nur der
    Admin; zweimal ist einmal."""
    from . import log
    require_company(db, actor, company)
    if is_registered(db, person.object_id, company):
        return
    log.event(db, "pay.qst_registered", person.object_id, {"company": company})


def is_registered(db: Session, person: int, company: int) -> bool:
    return db.query(Log.id).filter(
        Log.event == "pay.qst_registered", Log.object_id == person,
        Log.payload["company"].astext == str(company)).first() is not None
