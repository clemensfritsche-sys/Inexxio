"""►►► **Wo haben wir überall ein Konto?** (U117) ◄◄◄

Gepflegt wird ein Konto am Anbieter (einer fremden Firma), gelesen an ihm und als eine Liste an der eigenen
Gesellschaft. **Nie ein Geheimnis**: es gibt kein Feld dafür, und E-Mail und Telefonnummer werden geprüft. Nur der Admin
sieht sie (``policy`` «logins», im Verlauf ``history.ADMIN_ONLY``) – die Liste nennt auch das schwächste Konto.
"""

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import locks
from ..domain import logins as rules
from ..domain import policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import CompanySettings, Login, UserProfile
from ..schemas.login import LoginIn
from . import people, phone, sites


def view(db: Session, actor: UserProfile) -> list[dict[str, Any]]:
    """►► **Alle Konten**, nach Anbieter ◄◄ – auch die einer geschlossenen Firma: das Konto dort gibt es ja noch."""
    policy.require(actor, "logins")
    rows = (db.query(Login, CompanySettings)
            .join(CompanySettings, CompanySettings.object_id == Login.company_object_id)
            .filter(Login.is_active).all())
    return sorted((_out(row, company) for row, company in rows),
                  key=lambda r: (r["company"].lower(), r["email"] or "", r["id"]))


def add(db: Session, actor: UserProfile, object_id: int, body: LoginIn) -> dict[str, Any]:
    """Ein Konto beim Anbieter eintragen."""
    company = _company(db, actor, object_id)
    row = Login(company_object_id=company.object_id, created_by=actor.id)
    _write(db, row, company, body)
    db.add(row)
    db.flush()
    return _out(row, company)


def change(db: Session, actor: UserProfile, object_id: int, login_id: int, body: LoginIn) -> dict[str, Any]:
    """Ein Konto berichtigen – alle Angaben auf einmal."""
    company = _company(db, actor, object_id)
    row = _one(db, company.object_id, login_id)
    _write(db, row, company, body)
    db.flush()
    return _out(row, company)


def remove(db: Session, actor: UserProfile, object_id: int, login_id: int) -> None:
    """Ein Konto entfernen (ausgeblendet) – beim Anbieter löscht das nichts."""
    company = _company(db, actor, object_id)
    _one(db, company.object_id, login_id).is_active = False
    db.flush()


def exist(db: Session, object_id: Optional[int]) -> bool:
    """Hängen an dieser Firma Konten?"""
    return db.query(Login.id).filter(Login.company_object_id == object_id, Login.is_active).first() is not None


def _company(db: Session, actor: UserProfile, object_id: int) -> CompanySettings:
    """Der Anbieter – eine fremde Firma; bis zum Ende der Anfrage schreibt nur einer an seinen Konten."""
    policy.require(actor, "logins")
    locks.xact(db, locks.LOGINS, object_id)          # vor dem Lesen: ``sites.apply_update`` macht sie vielleicht gerade zu unserer
    company = sites.by_object_id(db, object_id)
    if company is None:
        raise NotFound(f"Die Firma «{object_id}» gibt es nicht.")
    if company.is_own:
        raise Invalid(f"«{sites.legal_name(company)}» ist eine unserer Gesellschaften – ein Konto steht am Anbieter.")
    return company


def _one(db: Session, company: int, login_id: int) -> Login:
    row = db.query(Login).filter(Login.id == login_id, Login.company_object_id == company, Login.is_active).one_or_none()
    if row is None:
        raise NotFound("Dieses Konto gibt es hier nicht mehr.")
    return row


def _write(db: Session, row: Login, company: CompanySettings, body: LoginIn) -> None:
    """►► **Prüfen, dann setzen** ◄◄ – eine Schreibstelle für Eintragen und Berichtigen."""
    email = people.normalize_email(body.email) or None
    if email and not people.is_email(email):
        raise Invalid("Hier gehört nur eine E-Mail-Adresse hin, nie ein Passwort.", field="email")
    number = phone.tidy(body.phone)
    if number and (why := phone.problem((body.phone or "").strip())):     # das Getippte: ``tidy`` liesse Buchstaben weg
        raise Invalid(why, field="phone")
    if wrong := rules.problem(body.via, body.second, number):
        raise Invalid(wrong[1], field=wrong[0])
    with db.no_autoflush:
        twin = db.query(Login.id).filter(Login.company_object_id == company.object_id, Login.is_active,
                                         Login.email.is_not_distinct_from(email), Login.id != (row.id or 0)).first()
    if twin:
        said = f"mit «{email}»" if email else "ohne E-Mail"
        raise Conflict(f"Bei «{sites.legal_name(company)}» ist schon ein Konto {said} eingetragen.", field="email")
    row.email, row.via, row.second, row.phone = email, body.via, body.second, number


def _out(row: Login, company: CompanySettings) -> dict[str, Any]:
    return {"id": row.id, "company_object_id": row.company_object_id, "company": sites.legal_name(company),
            "email": row.email, "via": row.via, "second": row.second, "phone": row.phone}
