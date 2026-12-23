"""►►► **Das Jahresende im Lohn** – Lohnausweis und Jahreslisten (Soll
``tests/payroll_cases/d3_soll.md`` §3–§5). ◄◄◄

Beides ist **eine Ableitung aus den gültigen Abrechnungen des Jahres** (``pay_slips.slips``, auch
Schlussabrechnungen und Nachläufe); gerechnet wird allein in ``domain/payroll_year``. Hier wird nur
zusammengetragen, was die Rechnung braucht, und das Papier abgelegt:

* **Lohnausweis** – Feld ``pay.certificate`` an der Person, Teil ``pay:<JJJJ>``, Schloss der Person,
  keine Beträge in den Angaben; ein neues ersetzt das alte (``documents.replace``, Rektifikat).
* **Jahreslisten** – Feld ``pay.year`` an der Gesellschaft, Teil ``pay:<JJJJ>-ahv`` · ``-suva`` ·
  ``-pk``, Schloss ``admin_only``.
* **Freigebbar** erst, wenn jede Abrechnung des Jahres in einer Zahlungsdatei steht
  (``certificate_problem`` ↔ ``assert_certificate``, ``year_problem`` ↔ ``assert_year``); die
  Vorschau ist ein GET, die Freigabe prüft deren Prüfsumme (409 ``stale``).
* Die Ereignisse ``pay.certificate`` (an der Person) und ``pay.year`` (an der Gesellschaft) nennen
  nur Jahr, Dokument und die **Nummern** der Abrechnungen, die darin stehen – keinen Betrag. Weichen
  die gültigen Abrechnungen davon ab (ein Nachlauf, ein Neu-Freigeben), ist die Aufgabe wieder offen.
* Die Aufgaben am Jahresende (``due``) – nur der Admin, ohne Beträge.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import payroll as pr
from ..domain import payroll_federal
from ..domain import payroll_year as py
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import CompanySettings, Log, UserProfile, WageSlip
from . import pay_rates, pay_slips, payroll, payroll_exit, people, sites, staff_facts, time_book

CERT_FIELD = "pay.certificate"
YEAR_FIELD = "pay.year"
#: Die Jahreslisten – Schlüssel → (Wort, Fälligkeit im Folgejahr als (Monat, Tag)).
LISTS = {"ahv": ("AHV-Lohnbescheinigung", (1, 30)), "suva": ("Suva-Lohnsummen", (1, 31)),
         "pk": ("PK-Lohnmeldung", None)}
#: Der Lohnausweis ist fällig am 31.1. des Folgejahres (Soll §3.6).
CERT_DUE = (1, 31)
#: Ab diesem Tag des Dezembers stehen die Aufgaben für das neue Jahr an (Sätze, Tarifdatei, PK).
DECEMBER_FROM = 1


def cert_part(year: int) -> str:
    return f"pay:{year}"


def list_part(year: int, kind: str) -> str:
    return f"pay:{year}-{kind}"


def _month_word(m: date) -> str:
    return f"{clock.MONTHS[m.month - 1]} {m.year}"


def year_of(text: str) -> int:
    """«2027» → 2027 – sonst abgewiesen; vor der Übernahme rechnet das ERP nichts."""
    try:
        year = int(text)
    except (TypeError, ValueError):
        raise Invalid(f"«{text}» ist kein Jahr (JJJJ).", field="year") from None
    if year < pr.TAKEOVER.year or year > 2100:
        raise Invalid(f"Ein Jahr vor {pr.TAKEOVER.year} rechnet das ERP nicht.", field="year")
    return year


# ─── Ist das Jahr abgeschlossen? (Soll §3.6, §4) ──────────────────────────────────────────────

def _months(year: int) -> list[date]:
    return [date(year, m, 1) for m in range(1, 13) if date(year, m, 1) >= pr.TAKEOVER]


def open_month(db: Session, person: UserProfile, company: int, year: int) -> Optional[date]:
    """►► **Der erste Monat des Jahres, dessen Abrechnung noch in keiner Zahlungsdatei steht** –
    ein Monat mit Lohnvertrag ohne gültige Abrechnung, oder eine Abrechnung mit Auszahlung ohne
    Datei. ◄◄ Eine Abrechnung ohne Auszahlung braucht keine Datei. ``None``: alles bezahlt."""
    book = time_book.load(db, person)
    valid = pay_slips.slips(db, company=company, person=person.object_id, year=year)
    have = {s.month for s in valid}
    gaps = [m for m in _months(year) if payroll.sections(book, company, m) and m not in have]
    filed = {s.id for m in have for s in valid if s.id in pay_slips.filed_slips(db, company, m)}
    gaps += [s.month for s in valid if Decimal(s.slip["payout"]) > 0 and s.id not in filed]
    return min(gaps) if gaps else None


def _not_filed(m: date) -> str:
    return f"Die Abrechnung {_month_word(m)} steht noch in keiner Zahlungsdatei."


#: Der Satz, wenn ein Nachlauf offen ist – der Lohnausweis zeigte sonst ein falsches Jahr.
CORRECTION = ("Die Schlussabrechnung {year} von «{name}» rechnet heute anders als abgelegt – zuerst den "
              "Nachlauf richtigstellen, dann den Lohnausweis.")


def _certificate_why(db: Session, person: UserProfile, company: int, year: int
                     ) -> Optional[tuple[str, str]]:
    if not pay_slips.slips(db, company=company, person=person.object_id, year=year):
        return f"«{person.display_name}» hat {year} keine Lohnabrechnung.", "not_filed"
    m = open_month(db, person, company, year)
    if m is not None:
        return _not_filed(m), "not_filed"
    if payroll_exit.correction_open(db, person, year):
        return CORRECTION.format(year=year, name=person.display_name), "correction"
    return None


def certificate_problem(db: Session, person: UserProfile, company: int, year: int) -> Optional[str]:
    """►► **Ob sich der Lohnausweis freigeben lässt** – jede Abrechnung der Person mit Zahltag im
    Jahr steht in einer Zahlungsdatei (Soll §3.6), es gibt eine, und kein Nachlauf ist offen
    (``payroll_exit.correction_open``). ◄◄ Zweite Form: ``assert_certificate`` (409 ``not_filed`` ·
    ``correction``)."""
    why = _certificate_why(db, person, company, year)
    return why[0] if why else None


def assert_certificate(db: Session, person: UserProfile, company: int, year: int) -> None:
    why = _certificate_why(db, person, company, year)
    if why is not None:
        raise Conflict(why[0], code=why[1], field="year")


def staff_of(db: Session, company: int, year: int) -> list[UserProfile]:
    """Wer im Jahr bei der Gesellschaft Lohn hatte – ein Vertrag in einem Monat oder eine
    Abrechnung. Im Lesedurchgang (``core/reading``) einmal je Gesellschaft und Jahr."""
    from ..core import reading
    return reading.cached(("staff_of", company, year), lambda: _staff_of(db, company, year))


def _staff_of(db: Session, company: int, year: int) -> list[UserProfile]:
    oids = {s.person_object_id for s in pay_slips.slips(db, company=company, year=year)}
    for m in _months(year):
        oids |= {p.object_id for p in payroll.employees(db, company, m)}
    return [p for p in (people.by_object_id(db, o) for o in sorted(oids)) if p is not None]


def year_problem(db: Session, company: int, year: int) -> Optional[str]:
    """►► **Ob sich die Jahreslisten freigeben lassen** – jede Abrechnung des Jahres aller Personen
    steht in einer Zahlungsdatei (Soll §4). ◄◄ Zweite Form: ``assert_year``."""
    staff = staff_of(db, company, year)
    if not pay_slips.slips(db, company=company, year=year):
        return f"{year} gibt es keine Lohnabrechnung."
    gaps = [m for m in (open_month(db, p, company, year) for p in staff) if m is not None]
    return _not_filed(min(gaps)) if gaps else None


def assert_year(db: Session, company: int, year: int) -> None:
    why = year_problem(db, company, year)
    if why is not None:
        raise Conflict(why, code="not_filed", field="year")


# ─── Was die Rechnung über die Person weiss ─────────────────────────────────────────────────

def _name(person: UserProfile) -> str:
    return ", ".join(x for x in (person.last_name, person.first_name) if x) or person.display_name


def _rules(db: Session, company: CompanySettings, year: int) -> Optional[py.Rules]:
    """Das genehmigte Spesenreglement an den Sätzen des Jahresendes; Kanton = Sitz (Feiertage)."""
    rates = pay_rates.at(db, company.object_id, date(year, 12, 1))
    if rates is None or rates.expense_rules_approved_on is None:
        return None
    return py.Rules(rates.expense_rules_approved_on, (company.time_rules or {}).get("canton"))


def _part_time(db: Session, person: UserProfile, company: int, year: int, normal: int) -> bool:
    book = time_book.load(db, person)
    return any(s.minutes < normal for m in _months(year)
               for s in payroll.sections(book, company, m))


def eo_days(db: Session, person: UserProfile, company: int, year: int) -> int:
    """►► **Tage mit Erwerbsausfallentschädigung im Jahr** (Rz 64) – Kalendertage einer Absenz
    der EO (Militär, Vaterschaft) mit Lohnvertrag bei der Gesellschaft. ◄◄ Die EO ging an die Firma,
    der Lohn lief weiter: ihr Betrag ist im Lohn nicht bekannt, die Tage stehen in Ziffer 15."""
    from ..domain import payroll_time as pt
    book = time_book.load(db, person)
    days = set()
    for a in time_book.absences(book):
        if a.art not in pt.EO_ARTS:
            continue
        d, last = max(a.day, date(year, 1, 1)), min(a.until or a.day, date(year, 12, 31))
        while d <= last:
            c = time_book.contract_on(book, d)
            if time_book.covering(book, d) is a and time_book.wage_at(book, c, company):
                days.add(d)
            d = date.fromordinal(d.toordinal() + 1)
    return len(days)


def person_year(db: Session, person: UserProfile, company: int, year: int,
                slips: list[WageSlip]) -> py.PersonYear:
    """►► **Eine Person im Jahr** für die Listen – Abrechnungen, Angaben, Wohnkanton und für die
    PK den Vertrag am 1.1. des Folgejahres. ◄◄"""
    rows = staff_facts.rows_of(db, person.object_id)
    data = [s.slip for s in slips]
    end = max(date.fromisoformat(d["to"]) for d in data) if data else date(year, 12, 31)
    fact = staff_facts.at(None, 0, "ahv_nr", end, rows=rows)
    sex = staff_facts.at(None, 0, "sex", end, rows=rows)
    bvg = staff_facts.at(None, 0, "bvg", end, rows=rows)
    canton, _ = staff_facts.residence(db, person)
    out = py.PersonYear(person.object_id, _name(person), person.date_of_birth,
                        (fact.value or {}).get("number", "") if fact else "", canton or "", data,
                        sex=(sex.value or {}).get("sex") if sex else None,
                        waived=any(s.waived for m in _months(year) for s in payroll.sections(
                            time_book.load(db, person), company, m)),
                        bvg=bvg is not None and Decimal((bvg.value or {}).get("employee", 0)) > 0)
    _pk(db, out, person, company, year)
    return out


def _pk(db: Session, out: py.PersonYear, person: UserProfile, company: int, year: int) -> None:
    """Der massgebende Jahreslohn am 1.1. ``year + 1`` (Monatslohn × 13 bzw. × 12) – oder der
    Austritt (letzter Tag mit Lohnvertrag im Jahr)."""
    book = time_book.load(db, person)
    nxt = date(year + 1, 1, 1)
    c = time_book.contract_on(book, nxt)
    if time_book.wage_at(book, c, company):
        rates = pay_rates.at(db, company, nxt) or pay_rates.at(db, company, date(year, 12, 1))
        out.pensum = pr.pensum(c.weekly_minutes, rates.normal_weekly_minutes) if rates else None
        out.yearly = Decimal(c.monthly_wage) * (13 if c.thirteenth else 12)
    elif out.slips:
        out.left_on = max(date.fromisoformat(s["to"]) for s in out.slips)


def _by_person(db: Session, company: int, year: int) -> list[tuple[UserProfile, list[WageSlip]]]:
    valid = pay_slips.slips(db, company=company, year=year)
    out: dict[int, list[WageSlip]] = {}
    for s in valid:
        out.setdefault(s.person_object_id, []).append(s)
    return [(people.by_object_id(db, oid), rows) for oid, rows in sorted(out.items())]


def _stamp(slips: list[WageSlip], head: dict) -> dict:
    """Was ein Ereignis über das Freigegebene sagt – die Nummern der Abrechnungen und eine Prüfsumme
    der Stammdaten (Name, Anschrift, AHV-Nr.), **keine Beträge**."""
    raw = json.dumps(head, sort_keys=True, ensure_ascii=False, default=str)
    return {"slips": sorted(s.id for s in slips), "head": hashlib.sha256(raw.encode()).hexdigest()}


def _all_released(db: Session, event: str, object_id: int, **match) -> list[Log]:
    """Die Freigaben (Ereignisse) dieses Papiers, älteste zuerst."""
    return [e for e in pay_slips.events(db, object_id, event)
            if all(str(e.payload.get(k)) == str(v) for k, v in match.items())]


def _released(db: Session, event: str, object_id: int, **match) -> Optional[Log]:
    hits = _all_released(db, event, object_id, **match)
    return hits[-1] if hits else None


def _same(e: Log, stamp: dict) -> bool:
    return {k: e.payload.get(k) for k in ("slips", "head")} == stamp


def _replaces(done: list[Log], stamp: dict) -> Optional[date]:
    """►► **Welchen Lohnausweis dieser ersetzt** (Rektifikat, Rz 66a) – den zuletzt freigegebenen;
    ist der schon genau dieser, den davor. ◄◄"""
    if done and _same(done[-1], stamp):
        done = done[:-1]
    return clock.local_day(done[-1].at) if done else None


# ─── Der Lohnausweis ────────────────────────────────────────────────────────────────────────

@dataclass
class CertificateView:
    person: UserProfile
    year: int
    slips: list[WageSlip]
    data: Optional[dict]
    checksum: Optional[str]
    problem: Optional[str]
    released: Optional[Log]
    head: dict

    @property
    def current(self) -> bool:
        """Freigegeben mit genau diesen Abrechnungen und Stammdaten."""
        return self.released is not None and _same(self.released, _stamp(self.slips, self.head))


def _cert_head(db: Session, person: UserProfile, end: date) -> dict:
    from . import address_book
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    fact = staff_facts.at(db, person.object_id, "ahv_nr", end)
    return {"person": [person.display_name] + ([a.street1, f"{a.zip} {a.city}".strip()] if a else []),
            "ahv_nr": (fact.value or {}).get("number", "") if fact else "",
            "born": person.date_of_birth.isoformat() if person.date_of_birth else None}


def certificate(db: Session, person: UserProfile, company: int, year: int) -> CertificateView:
    """►►► **Der Lohnausweis, wie er jetzt wäre** – mit Prüfsumme und dem Grund, warum er (noch)
    nicht geht. Schreibt nichts. ◄◄◄"""
    firm = sites.require_own(db, company)
    slips = pay_slips.slips(db, company=company, person=person.object_id, year=year)
    done = _all_released(db, "pay.certificate", person.object_id, year=year, company=company)
    released = done[-1] if done else None
    if not slips:
        return CertificateView(person, year, [], None, None,
                               certificate_problem(db, person, company, year), released, {})
    data = [s.slip for s in slips]
    start = min(date.fromisoformat(d["from"]) for d in data)
    end = max(date.fromisoformat(d["to"]) for d in data)
    head = _cert_head(db, person, end)
    rates = pay_rates.at(db, company, date(year, 12, 1)) or pay_rates.at(db, company, end)
    replaces = _replaces(done, _stamp(slips, head))
    cert = py.certificate(data, year=year, start=start, end=end, rules=_rules(db, firm, year),
                          part_time=_part_time(db, person, company, year,
                                               rates.normal_weekly_minutes), replaces=replaces,
                          eo_days=eo_days(db, person, company, year))
    out = cert.json()
    return CertificateView(person, year, slips, out, pr.checksum({"cert": out, "head": head}),
                           certificate_problem(db, person, company, year), released, head)


def _certificate_paper(db: Session, actor: UserProfile, view: CertificateView,
                       firm: CompanySettings):
    from . import documents, payroll_docs
    head = view.head
    owner = sites.legal_name(firm)
    address = [owner, " ".join(x for x in (firm.street, firm.street_nr) if x),
               " ".join(x for x in (firm.zip_code, firm.city) if x)]
    html = payroll_docs.certificate_html(view.data, payroll_docs.CertificateHead(
        person=[x for x in head["person"] if x], ahv_nr=head["ahv_nr"],
        born=view.person.date_of_birth, employer=[x for x in address if x],
        place=firm.city or "", day=clock.today(), contact=actor.display_name,
        phone=firm.phone or "", sender=owner))
    doc, _ = documents.file(
        db, raw=html.encode("utf-8"), filename=f"lohnausweis-{view.year}.html", mime="text/html",
        art="Lohnausweis", name=f"Lohnausweis {view.year}", source="pay", refs=[], actor=actor,
        facts={"year": str(view.year), "kind": "certificate"}, viewers=[view.person.object_id])
    staff_facts.lock(db, doc, view.person)
    return doc


def release_certificate(db: Session, actor: UserProfile, person: UserProfile, company: int,
                        year: int, checksum: str):
    """►►► **Lohnausweis prüfen und freigeben** – das Papier im Feld ``pay.certificate`` mit dem
    Schloss der Person; ein freigegebener wird abgelöst (Rektifikat, ``documents.replace``). ◄◄◄
    409: noch nicht jede Abrechnung in einer Datei (``not_filed``) · inzwischen geändert
    (``stale``) · mit genau diesen Abrechnungen schon freigegeben (``released``)."""
    from . import documents, log
    firm = payroll.require_company(db, actor, company)
    locks.xact(db, locks.PAYROLL, company)
    assert_certificate(db, person, company, year)
    view = certificate(db, person, company, year)
    if view.checksum != checksum:
        raise Conflict(f"Der Lohnausweis {year} von «{person.display_name}» hat sich inzwischen "
                       f"geändert – bitte die Vorschau neu laden.", code="stale", field="checksum")
    if view.current:
        raise Conflict(f"Der Lohnausweis {year} von «{person.display_name}» ist mit diesen "
                       f"Abrechnungen schon freigegeben.", code="released")
    old = documents.field_document(db, person.object_id, CERT_FIELD, cert_part(year))
    doc = _certificate_paper(db, actor, view, firm)
    documents.set_field(db, document_object_id=doc.object_id, object_id=person.object_id,
                        part=cert_part(year), field=CERT_FIELD)
    if old is not None and old.id != doc.id:
        documents.replace(db, doc, old.object_id, actor)
    log.event(db, "pay.certificate", person.object_id, {
        "year": year, "company": company, "document": doc.object_id,
        **_stamp(view.slips, view.head)})
    return doc


def certificates(db: Session, person: UserProfile) -> list[dict]:
    """►► **Die gültigen Lohnausweise einer Person** – je Jahr das Dokument im Feld (ein Rektifikat
    ersetzte den alten, der steht nicht da), mit der Gesellschaft aus seiner Freigabe. ◄◄"""
    from . import documents
    events = db.query(Log).filter(Log.event == "pay.certificate",
                                  Log.object_id == person.object_id).order_by(Log.id).all()
    out = []
    for year in sorted({int(e.payload["year"]) for e in events}, reverse=True):
        doc = documents.field_document(db, person.object_id, CERT_FIELD, cert_part(year))
        if doc is None:
            continue
        mine = [e for e in events if e.payload.get("document") == doc.object_id] or \
            [e for e in events if int(e.payload["year"]) == year]
        out.append({"year": year, "company": int(mine[-1].payload["company"]),
                    "document": doc.object_id, "url": documents.file_url(db, doc)})
    return out


# ─── Die Jahreslisten ───────────────────────────────────────────────────────────────────────

@dataclass
class ListView:
    kind: str
    year: int
    slips: list[WageSlip]
    data: Optional[dict]
    checksum: Optional[str]
    problem: Optional[str]
    released: Optional[Log]
    head: dict

    @property
    def current(self) -> bool:
        return self.released is not None and _same(self.released, _stamp(self.slips, self.head))


def _source_year(kind: str, year: int) -> int:
    """Die PK-Lohnmeldung ``year`` meldet den Lohn am 1.1. ``year`` und kontrolliert das Vorjahr."""
    return year - 1 if kind == "pk" else year


def year_list(db: Session, company: int, year: int, kind: str) -> ListView:
    """►►► **Eine Jahresliste, wie sie jetzt wäre** – ``ahv`` · ``suva`` · ``pk`` (für das Jahr des
    neuen Jahreslohns). Schreibt nichts. ◄◄◄"""
    from . import payroll_qst
    if kind not in LISTS:
        raise NotFound(f"Eine Jahresliste «{kind}» gibt es nicht (ahv, suva oder pk).")
    sites.require_own(db, company)
    src = _source_year(kind, year)
    released = _released(db, "pay.year", company, year=year, list=kind)
    pairs = _by_person(db, company, src)
    slips = [s for _, rows in pairs for s in rows]
    problem = year_problem(db, company, src)
    rates = pay_rates.at(db, company, date(src, 12, 1))
    fed = payroll_federal.YEARS.get(src)
    if not slips or rates is None or fed is None:
        return ListView(kind, year, slips, None, None,
                        problem or payroll_federal.missing_problem(src), released, {})
    group = [person_year(db, p, company, src, rows) for p, rows in pairs if p is not None]
    if kind == "ahv":
        data = py.ahv_list(group, rates, fed, payroll_qst.akonto_amounts(db, company, src))
    elif kind == "suva":
        data = py.suva_list(group, rates, fed)
    else:
        data = py.pk_list(group, year)
    head = {"people": [[g.number, g.name, g.ahv_nr, g.canton,
                         g.born.isoformat() if g.born else None] for g in group],
            "numbers": [rates.ahv_account_number, rates.suva_customer_number,
                        rates.pk_contract_number]}
    return ListView(kind, year, slips, data, pr.checksum({"list": data, "head": head}), problem,
                    released, head)


def release_list(db: Session, actor: UserProfile, company: int, year: int, kind: str,
                 checksum: str, expected: Optional[Decimal] = None):
    """►►► **Eine Jahresliste prüfen und freigeben** – das Papier im Feld ``pay.year`` an der
    Gesellschaft (nur Admin); eine neue Fassung löst die vorige ab. ◄◄◄ 409 wie der Lohnausweis.
    ``expected`` (nur Suva): die erwartete Lohnsumme des Folgejahres statt des Vorschlags – sie
    steht auf dem Papier, nicht im Ereignis."""
    from . import documents, log, payroll_docs
    firm = payroll.require_company(db, actor, company)
    if kind not in LISTS:
        raise NotFound(f"Eine Jahresliste «{kind}» gibt es nicht (ahv, suva oder pk).")
    locks.xact(db, locks.PAYROLL, company)
    assert_year(db, company, _source_year(kind, year))
    view = year_list(db, company, year, kind)
    if view.checksum is None or view.checksum != checksum:
        raise Conflict(f"Die {LISTS[kind][0]} {year} hat sich inzwischen geändert – bitte die "
                       f"Vorschau neu laden.", code="stale", field="checksum")
    if view.current:
        raise Conflict(f"Die {LISTS[kind][0]} {year} ist mit diesen Abrechnungen schon "
                       f"freigegeben.", code="released")
    if expected is not None:
        if kind != "suva":
            raise Invalid("Eine erwartete Lohnsumme gibt es nur bei den Suva-Lohnsummen.",
                          field="expected")
        view.data = py.with_expected(view.data, expected)
    word = LISTS[kind][0]
    numbers = {"ahv": [("Abrechnungsnummer", view.head["numbers"][0])],
               "suva": [("Kundennummer", view.head["numbers"][1])],
               "pk": [("Vertragsnummer", view.head["numbers"][2] or "")]}[kind]
    html = payroll_docs.list_html(kind, view.data, year=year, employer=sites.legal_name(firm),
                                  numbers=numbers, day=clock.today(), sender=sites.legal_name(firm))
    old = documents.field_document(db, company, YEAR_FIELD, list_part(year, kind))
    doc, _ = documents.file(db, raw=html.encode("utf-8"), filename=f"{kind}-{year}.html",
                            mime="text/html", art=word, name=f"{word} {year}", source="pay",
                            refs=[], actor=actor, viewers=[],
                            facts={"year": str(year), "list": kind})
    payroll.admin_only(db, doc)
    documents.set_field(db, document_object_id=doc.object_id, object_id=company,
                        part=list_part(year, kind), field=YEAR_FIELD)
    if old is not None and old.id != doc.id:
        documents.replace(db, doc, old.object_id, actor)
    log.event(db, "pay.year", company, {"year": year, "list": kind, "document": doc.object_id,
                                        **_stamp(view.slips, view.head)})
    return doc


# ─── Die Aufgaben am Jahresende (Soll §5 – nur Admin, ohne Beträge) ──────────────────────────

def _cert_due(db: Session, c: int, year: int) -> list:
    """Je Person mit Lohn im Jahr: der Lohnausweis, sobald er freigebbar und nicht mit genau diesen
    Abrechnungen freigegeben ist – bei einem Austritt sofort, sonst ab der Datei Dezember; ein
    Nachlauf oder ein Neu-Freigeben macht ihn wieder offen (Rz 66a)."""
    from .payroll_qst import Due
    out = []
    for person in staff_of(db, c, year):
        if certificate_problem(db, person, c, year) is not None:
            continue
        slips = pay_slips.slips(db, company=c, person=person.object_id, year=year)
        end = max(date.fromisoformat(s.slip["to"]) for s in slips)
        last = _released(db, "pay.certificate", person.object_id, year=year, company=c)
        if last is not None and _same(last, _stamp(slips, _cert_head(db, person, end))):
            continue
        out.append(Due(f"pay-cert:{c}:{person.object_id}:{year}", person.object_id, _ready(slips),
                       due=date(year + 1, *CERT_DUE)))
    return out


def _ready(slips: list[WageSlip]) -> date:
    """Seit wann ein Jahrespapier geht: seit der letzten Abrechnung, die darauf steht."""
    return max(clock.local_day(s.created_at) for s in slips)


def _list_due(db: Session, c: int, year: int, kind: str, day: date) -> list:
    """Eine Jahresliste, bis sie freigegeben ist – ``day`` ist die Frist."""
    from .payroll_qst import Due
    view = year_list(db, c, year, kind)
    if view.problem is not None or view.data is None or view.current:
        return []
    if kind == "pk" and not view.data["rows"]:
        return []
    since = date(year - 1, 12, DECEMBER_FROM) if kind == "pk" else _ready(view.slips)
    return [Due(f"pay-year:{c}:{year}-{kind}", c, since, due=day)]


def employed_on(db: Session, c: int, day: date) -> list[UserProfile]:
    return [p for p in staff_of(db, c, day.year - 1)
            if (lambda b: time_book.wage_at(b, time_book.contract_on(b, day), c))(
                time_book.load(db, p))]


def _new_year_due(db: Session, c: int, year: int) -> list:
    """Für das neue Jahr ``year`` ab dem 1.12. davor: die Sätze der Gesellschaft mit Stichtag 1.1.
    (Verwaltungskosten, UVG, FAK, Akonto – die Werte des Bundes stehen im Code,
    ``domain/payroll_federal``), wenn eine Anstellung über den 31.12. läuft, und die Tarifdatei je Kanton, wenn am 1.1. eine
    Quellensteuer-Person angestellt ist – fällig am 31.12."""
    from ..models import PayRate
    from . import documents
    from .payroll_qst import Due
    jan, eve, since = date(year, 1, 1), date(year - 1, 12, 31), date(year - 1, 12, DECEMBER_FROM)
    staff = employed_on(db, c, jan)
    if not staff:
        return []
    out = []
    if db.query(PayRate.id).filter(PayRate.company_object_id == c,
                                   PayRate.valid_from == jan).first() is None:
        out.append(Due(f"pay-rates:{c}:{year}", c, since, due=eve))
    cantons = set()
    for p in staff:
        canton, _ = staff_facts.residence(db, p)
        if canton in payroll.QST_CANTONS and staff_facts.qst_liable(
                staff_facts.rows_of(db, p.object_id), jan):
            cantons.add(canton)
    for canton in sorted(cantons):
        if documents.field_document(db, c, payroll.TARIFF_FIELD,
                                    payroll.tariff_part(canton, year)) is None:
            out.append(Due(f"pay-tariff:{c}:{canton}-{year}", c, since, due=eve))
    return out


def due(db: Session, c: int, today: date) -> list:
    """►►► **Was am Jahresende fällig ist** an einer Gesellschaft – Lohnausweise (an der Person),
    AHV-Lohnbescheinigung, Suva-Lohnsummen, PK-Lohnmeldung, Sätze und Tarifdatei des neuen
    Jahres. ◄◄◄ Für das laufende und das vergangene Jahr; nichts davor."""
    out = []
    for year in (today.year - 1, today.year):
        if year < pr.TAKEOVER.year:
            continue
        out += _cert_due(db, c, year)
        out += _list_due(db, c, year, "ahv", date(year + 1, *LISTS["ahv"][1]))
        out += _list_due(db, c, year, "suva", date(year + 1, *LISTS["suva"][1]))
    for year in (today.year, today.year + 1):
        if today < date(year - 1, 12, DECEMBER_FROM) or year - 1 < pr.TAKEOVER.year:
            continue
        out += _list_due(db, c, year, "pk", date(year - 1, 12, 31))
        out += _new_year_due(db, c, year)
    return out
