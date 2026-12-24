"""Lohn (Durchlauf 1) – dünn: Personalangaben an der Person (ERP und Konto), Sätze der
Gesellschaft. Jede Schreib-Route antwortet mit der neuen Ansicht."""

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import get_current_user, require_admin, require_employee
from ..core import clock, reading
from ..core.database import DB
from ..domain import policy
from ..domain import staff_facts as sf_domain
from ..domain.errors import NotFound
from ..models import UserProfile
from ..schemas.payroll import (AkontoIn, CheckerIn, DocumentOut, PersonRefOut, ExpenseConfirmIn, LateSettleIn, NoticeIn, NoticePreviewOut, PaidIn, PayLineIn, PayPaymentsView, PersonPayView, QstReportIn, RatesIn, RatesView, ReleaseIn, RunView,
                               CertificateIn, YearListIn, YearPaperOut,
                               StaffFactIn, StaffFactsView, VoidIn)
from ..services import (leaving, pay_journal, pay_rates, payroll, payroll_exit, payroll_late, payroll_qst, payroll_time, payroll_view,
                        payroll_year, people, sites, staff_facts)

router = APIRouter(prefix="/api/v1/erp", tags=["pay"])
me_router = APIRouter(prefix="/api/v1/auth/me/staff-facts", tags=["pay"])
me_pay_router = APIRouter(prefix="/api/v1/auth/me/pay", tags=["pay"])


def _person(db: Session, actor: UserProfile, object_id: int) -> UserProfile:
    person = people.by_object_id(db, object_id)
    if person is None:
        raise NotFound(f"«{object_id}» ist keine Person.")
    staff_facts.require_see(actor, person)
    return person


def _write(db: Session, actor: UserProfile, person: UserProfile, data: StaffFactIn) -> dict:
    done = staff_facts.write(db, actor, person, kind=data.kind, value=data.value,
                             valid_from=data.valid_from, key=data.key,
                             replaces_id=data.replaces_id, correction=data.correction)
    db.flush()
    return staff_facts.view(db, actor, person, done.warnings)


@router.get("/records/{object_id}/staff-facts", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def read_staff_facts(object_id: int, db: Session = DB,
                     actor: UserProfile = Depends(require_employee)):
    """Die Personalangaben einer Person (AHV-Nummer, Zivilstand, Lohnkonto, Kinder …) – nur sie selbst und der Admin."""
    return staff_facts.view(db, actor, _person(db, actor, object_id))


@router.post("/records/{object_id}/staff-facts", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def write_staff_fact(object_id: int, data: StaffFactIn, db: Session = DB,
                     actor: UserProfile = Depends(require_employee)):
    """Eine Personalangabe melden (die Person) oder bestätigt eintragen (der Admin) – sie ersetzt die jüngste ihrer Art."""
    return _write(db, actor, _person(db, actor, object_id), data)


@router.post("/records/{object_id}/staff-facts/{fact_id}/confirm", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def confirm_staff_fact(object_id: int, fact_id: int, db: Session = DB,
                       actor: UserProfile = Depends(require_employee)):
    """Eine gemeldete Personalangabe bestätigen, wie sie ist (nur Admin) – erst dann gilt sie."""
    person = _person(db, actor, object_id)
    done = staff_facts.confirm(db, actor, person, fact_id)
    db.flush()
    return staff_facts.view(db, actor, person, done.warnings)


@router.post("/records/{object_id}/staff-facts/notice/preview", response_model=NoticePreviewOut,
             openapi_extra=policy.PRIVATE_ROUTE)
def preview_notice(object_id: int, data: NoticeIn, db: Session = DB,
                   actor: UserProfile = Depends(require_admin)):
    """Eine Kündigung prüfen, ohne sie zu speichern: Austrittstag Schritt für Schritt, Sperrfristen, Hinweise (nur Admin)."""
    person = _person(db, actor, object_id)
    value, day, _ = sf_domain.clean("notice", data.value, valid_from=data.valid_from, key="",
                                    ctx=staff_facts.context(db, person, staff_facts.rows_of(db, object_id)))
    return leaving.preview(db, person, value, day)


@me_router.get("", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def my_staff_facts(db: Session = DB, user: UserProfile = Depends(get_current_user)):
    """Meine Personalangaben (Konto)."""
    return staff_facts.view(db, user, user)


@me_router.post("", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def report_staff_fact(data: StaffFactIn, db: Session = DB,
                      user: UserProfile = Depends(get_current_user)):
    """Eine meiner Personalangaben melden (Konto) – sie gilt mit der Bestätigung des Admins."""
    return _write(db, user, user, data)


def _rates(db: Session, object_id: int) -> RatesView:
    sites.require_own(db, object_id)
    rows = pay_rates.rows_of(db, object_id)
    now = pay_rates.at(db, object_id, clock.today())
    who = people.names(db, {r.created_by for r in rows if r.created_by})
    return RatesView(
        company_object_id=object_id, current=now.model_dump(mode="json") if now else None,
        rows=[{"id": r.id, "valid_from": r.valid_from, "rates": r.rates,
               "created_by": who.get(r.created_by), "created_at": r.created_at}
              for r in reversed(rows)])


@router.get("/pay/companies/{object_id}/rates", response_model=RatesView, openapi_extra=policy.PRIVATE_ROUTE)
def read_rates(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Sätze einer eigenen Gesellschaft (Verwaltungskosten, FAK, Suva, Zulagen, Normalarbeitszeit …) – nur Admin."""
    return _rates(db, object_id)


@router.post("/pay/companies/{object_id}/rates", response_model=RatesView, openapi_extra=policy.PRIVATE_ROUTE)
def add_rates(object_id: int, data: RatesIn, db: Session = DB,
              actor: UserProfile = Depends(require_admin)):
    """Neue Sätze einer eigenen Gesellschaft ab dem 1. eines Monats (nur Admin) – der ganze Satz."""
    pay_rates.add(db, actor, object_id, data.valid_from, data.rates)
    db.flush()
    return _rates(db, object_id)


# ─── Durchlauf 2a: der Lohnlauf ─────────────────────────────────────────────────────────────

_PRIVATE = policy.PRIVATE_ROUTE
_RUN = "/pay/companies/{object_id}/runs/{month}"


@router.get(_RUN, response_model=RunView, openapi_extra=_PRIVATE)
def read_run(object_id: int, month: str, db: Session = DB,
             actor: UserProfile = Depends(require_admin)):
    """Der Lohnlauf eines Monats (JJJJ-MM): je Person die Abrechnung, wie sie jetzt wäre, oder warum sie anhält – speichert nichts, nur Admin."""
    with reading.once():
        return payroll_view.run(db, actor, object_id, payroll.month_of(month))


@router.post(_RUN + "/release", response_model=RunView, openapi_extra=_PRIVATE)
def release_run(object_id: int, month: str, data: ReleaseIn, db: Session = DB,
                actor: UserProfile = Depends(require_admin)):
    """Die gezeigten Abrechnungen eines Monats prüfen und freigeben (nur Admin) – je Person ein Papier mit ihrem Schloss; geändert seit der Vorschau → 409."""
    m = payroll.month_of(month)
    payroll.release(db, actor, object_id, m, data.people)
    db.flush()
    return payroll_view.run(db, actor, object_id, m)


@router.post(_RUN + "/late/{person}/settle", response_model=RunView, openapi_extra=_PRIVATE)
def settle_late(object_id: int, month: str, person: int, data: LateSettleIn, db: Session = DB,
                actor: UserProfile = Depends(require_admin)):
    """Einen Nachlauf, den das ERP nie auszahlt (Lohn mit Quellensteuer, Todesfall), als von Hand geregelt melden – mit Grund, nur Admin; ändert sich der Unterschied, ist er wieder offen."""
    m = payroll.month_of(month)
    payroll_late.settle(db, actor, object_id, m, _person(db, actor, person), data.digest, data.reason)
    db.flush()
    return payroll_view.run(db, actor, object_id, m)


@router.post(_RUN + "/file", response_model=DocumentOut, openapi_extra=_PRIVATE)
def make_pay_file(object_id: int, month: str, db: Session = DB,
                  actor: UserProfile = Depends(require_admin)):
    """Die Zahlungsdatei (pain.001) eines Monats erstellen – nur mit den Abrechnungen, die noch in keiner Datei stehen; ein Dokument an der Gesellschaft mit Schloss, das man im E-Banking hochlädt (nur Admin)."""
    doc, _ = payroll.make_file(db, actor, object_id, payroll.month_of(month))
    return DocumentOut(object_id=doc.object_id, name=doc.name)


@router.post(_RUN + "/order", response_model=DocumentOut, openapi_extra=_PRIVATE)
def make_pay_order(object_id: int, month: str, db: Session = DB,
                   actor: UserProfile = Depends(require_admin)):
    """Den Zahlungsauftrag eines Monats für die zweite Person erstellen – ein Papier mit je Auszahlung Name, Konto und Betrag und einem Block für ihre Unterschrift; die Zahlungsdatei entsteht erst, wenn sie unterschrieben hat (Tor T11, nur Admin)."""
    doc = pay_journal.make_order(db, actor, object_id, payroll.month_of(month))
    return DocumentOut(object_id=doc.object_id, name=doc.name)


@router.put("/pay/companies/{object_id}/checker", response_model=Optional[PersonRefOut], openapi_extra=_PRIVATE)
def set_pay_checker(object_id: int, data: CheckerIn, db: Session = DB,
                    actor: UserProfile = Depends(require_admin)):
    """Wer an einer eigenen Gesellschaft jede Zahlungsdatei als zweite Person freigibt – leer: die Datei entsteht allein (nur Admin)."""
    firm = pay_journal.set_checker(db, actor, object_id, data.person)
    who = pay_journal.checker_of(db, firm)
    return PersonRefOut(object_id=who.object_id, name=who.display_name or who.email or "") if who else None


@router.post(_RUN + "/paid", response_model=RunView, openapi_extra=_PRIVATE)
def mark_paid(object_id: int, month: str, data: PaidIn, db: Session = DB,
              actor: UserProfile = Depends(require_admin)):
    """Eine Zahlungsdatei eines Monats als ausgeführt melden – mit ihrer Nummer, sonst die älteste noch offene (nur Admin)."""
    m = payroll.month_of(month)
    payroll.paid(db, actor, object_id, m, data.day, data.msg_id)
    return payroll_view.run(db, actor, object_id, m)


@router.post("/pay/companies/{object_id}/qst", response_model=DocumentOut, openapi_extra=_PRIVATE)
def report_qst(object_id: int, data: QstReportIn, db: Session = DB,
               actor: UserProfile = Depends(require_admin)):
    """Die Abrechnung der Quellensteuer eines Kantons für eine Periode als Dokument erstellen – erst nach dem Ende der Periode; eine neue Fassung löst die vorige ab (nur Admin)."""
    doc = payroll_qst.report(db, actor, object_id, data.canton, payroll.month_of(data.month))
    return DocumentOut(object_id=doc.object_id, name=doc.name)


@router.post("/pay/companies/{object_id}/akonto", status_code=204, openapi_extra=_PRIVATE)
def akonto_paid(object_id: int, data: AkontoIn, db: Session = DB,
                actor: UserProfile = Depends(require_admin)):
    """Das AHV-Akonto einer Periode mit dem Betrag der Akontorechnung als bezahlt melden (nur Admin) – je Periode einmal, ein zweites Mal 409; ein falscher Betrag wird mit correction berichtigt."""
    payroll_qst.akonto(db, actor, object_id, data.period, Decimal(data.amount), data.correction)


# ─── Durchlauf 3: das Jahresende ────────────────────────────────────────────────────────────

def _paper(view, kind: str, object_id: int) -> YearPaperOut:
    released = view.released.payload.get("document") if view.released is not None else None
    return YearPaperOut(year=view.year, kind=kind, object_id=object_id, data=view.data,
                        checksum=view.checksum, problem=view.problem, released_document=released,
                        current=view.current)


_CERT = "/records/{object_id}/pay/certificates/{company}/{year}"
_YEAR = "/pay/companies/{object_id}/years/{year}/{kind}"


@router.get(_CERT, response_model=YearPaperOut, openapi_extra=_PRIVATE)
def read_certificate(object_id: int, company: int, year: str, db: Session = DB,
                     actor: UserProfile = Depends(require_admin)):
    """Der Lohnausweis einer Person für ein Jahr bei einer eigenen Gesellschaft, wie er jetzt wäre – Ziffern, Bemerkungen, Prüfsumme; speichert nichts, nur Admin."""
    person = _person(db, actor, object_id)
    view = payroll_year.certificate(db, person, company, payroll_year.year_of(year))
    return _paper(view, "certificate", object_id)


@router.post(_CERT + "/release", response_model=YearPaperOut, openapi_extra=_PRIVATE)
def release_certificate(object_id: int, company: int, year: str, data: CertificateIn,
                        db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Den Lohnausweis prüfen und freigeben (nur Admin) – ein Papier mit dem Schloss der Person, ein früheres wird abgelöst (Rektifikat); noch nicht alles in einer Zahlungsdatei oder geändert seit der Vorschau → 409."""
    person = _person(db, actor, object_id)
    y = payroll_year.year_of(year)
    payroll_year.release_certificate(db, actor, person, company, y, data.checksum)
    db.flush()
    return _paper(payroll_year.certificate(db, person, company, y), "certificate", object_id)


@router.get(_YEAR, response_model=YearPaperOut, openapi_extra=_PRIVATE)
def read_year_list(object_id: int, year: str, kind: str, db: Session = DB,
                   actor: UserProfile = Depends(require_admin)):
    """Eine Jahresliste (ahv = AHV-Lohnbescheinigung · suva = Suva-Lohnsummen · pk = PK-Lohnmeldung für das Jahr des neuen Jahreslohns), wie sie jetzt wäre; speichert nichts, nur Admin."""
    payroll.require_company(db, actor, object_id)
    return _paper(payroll_year.year_list(db, object_id, payroll_year.year_of(year), kind), kind,
                  object_id)


@router.post(_YEAR + "/release", response_model=YearPaperOut, openapi_extra=_PRIVATE)
def release_year_list(object_id: int, year: str, kind: str, data: YearListIn, db: Session = DB,
                      actor: UserProfile = Depends(require_admin)):
    """Eine Jahresliste prüfen und freigeben (nur Admin) – ein Dokument an der Gesellschaft mit Schloss, eine neue Fassung löst die vorige ab; bei der Suva auf Wunsch mit eigener erwarteter Lohnsumme des Folgejahres."""
    y = payroll_year.year_of(year)
    payroll_year.release_list(db, actor, object_id, y, kind, data.checksum,
                              Decimal(data.expected) if data.expected is not None else None)
    db.flush()
    return _paper(payroll_year.year_list(db, object_id, y, kind), kind, object_id)


@router.get("/pay/companies/{object_id}/payments", response_model=PayPaymentsView, openapi_extra=_PRIVATE)
def pay_payments(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Lohnzahlungen einer Gesellschaft je Monat – Zahl, Summe, Zustand (nur Admin)."""
    return payroll_view.payments(db, actor, object_id)


@router.get("/records/{object_id}/pay", response_model=PersonPayView, openapi_extra=_PRIVATE)
def person_pay(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Lohnabrechnungen und Zeilen von Hand einer Person – nur sie selbst und der Admin."""
    return payroll_view.person(db, actor, _person(db, actor, object_id))


@router.post("/records/{object_id}/pay/lines", response_model=PersonPayView, openapi_extra=_PRIVATE)
def add_pay_line(object_id: int, data: PayLineIn, db: Session = DB,
                 actor: UserProfile = Depends(require_admin)):
    """Eine Zeile von Hand (Bonus, Nachzahlung, Korrektur, Vorschuss …) für Person und Monat eintragen (nur Admin)."""
    person = _person(db, actor, object_id)
    payroll.add_line(db, actor, person, payroll.month_of(data.month), data.art,
                     Decimal(data.amount), data.reason)
    return payroll_view.person(db, actor, person)


@router.post("/records/{object_id}/pay/lines/{line_id}/void", response_model=PersonPayView, openapi_extra=_PRIVATE)
def void_pay_line(object_id: int, line_id: int, data: VoidIn, db: Session = DB,
                  actor: UserProfile = Depends(require_admin)):
    """Eine Zeile von Hand zurücknehmen, solange ihr Monat in keiner Zahlungsdatei steht (nur Admin)."""
    person = _person(db, actor, object_id)
    payroll.void_line(db, actor, person, line_id, data.reason)
    return payroll_view.person(db, actor, person)


@router.post("/records/{object_id}/pay/expenses/{document}/confirm", response_model=PersonPayView,
             openapi_extra=_PRIVATE)
def confirm_expense(object_id: int, document: int, data: ExpenseConfirmIn, db: Session = DB,
                    actor: UserProfile = Depends(require_admin)):
    """Eine Spesenquittung bestätigen – Betrag in CHF, Art, Datum; ausbezahlt mit der nächsten Abrechnung nach Netto (nur Admin)."""
    person = _person(db, actor, object_id)
    payroll_time.confirm_expense(db, actor, person, document, payroll_time.ExpenseIn(
        Decimal(data.amount), data.kind, data.day, data.word or "", Decimal(data.vat) if data.vat else None))
    return payroll_view.person(db, actor, person)


@router.post("/records/{object_id}/pay/uvg", response_model=DocumentOut, openapi_extra=_PRIVATE)
def uvg_paper(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Das Papier «Abredeversicherung» zum Austritt ablegen – fester Text, ohne Betrag, mit dem Schloss der Person (nur Admin)."""
    doc = payroll_exit.uvg_paper(db, actor, _person(db, actor, object_id))
    db.flush()
    return {"object_id": doc.object_id, "name": doc.name or ""}


@me_pay_router.get("", response_model=PersonPayView, openapi_extra=_PRIVATE)
def my_pay(db: Session = DB, user: UserProfile = Depends(get_current_user)):
    """Meine Lohnabrechnungen (Konto)."""
    return payroll_view.person(db, user, user)
