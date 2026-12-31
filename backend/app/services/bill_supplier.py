"""►►► **Von wem ist die Rechnung? – der Vorschlag, an EINER Stelle.** ◄◄◄

Aus dem Gelesenen einer Lieferantenrechnung (``reading.bill_checked``) die Firma oder Person, die es im ERP schon
gibt, mit dem Satz, woher (``why``). Der Reihe nach, der erste eindeutige Treffer gilt:

1. **die MWST-Nummer** (``sites.by_uid``),
2. **die IBAN** – eine frühere, gebuchte Rechnung mit demselben Konto (nur aus Papieren, die ``viewer`` sehen darf),
3. **der Name** – genau gleich, mit Rechtsform; steht keine auf dem Papier, nur wenn der Name einmal vorkommt.

Passen mehrere, gibt es keinen Vorschlag. Eine Firma mit einer anderen MWST-Nummer als der gelesenen ist es nie, eine
unserer Gesellschaften auch nicht. Nur ein Vorschlag: gebucht wird, was der Mensch in der Maske stehen lässt.

**Das Konto** (``account_note``): trägt die Rechnung ein Konto, das auf keiner gebuchten Rechnung dieses Lieferanten stand, sagt es
die Maske – mehrere Konten (IBAN und QR-IBAN) gelten alle. Nie eine Sperre; verglichen wird das gelesene Konto, den QR-Code
selbst liest das ERP nicht.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import and_
from sqlalchemy.orm import Session

from ..domain import cost_kinds as ck
from ..domain import money, uid
from ..models import CompanySettings, Document, MoneyEvent, UserProfile, Voucher
from . import access, reading, record_labels, sites


def suggest(db: Session, read: dict[str, str], viewer: Optional[UserProfile]) -> Optional[dict[str, Any]]:
    """►► **Der vorgeschlagene Lieferant** – ``object_id`` · ``name`` · ``why`` –, oder ``None``. ◄◄"""
    number, account, name = read.get("party_uid"), read.get("iban"), read.get("party_name")
    firm = sites.by_uid(db, number)
    if firm is not None and firm.is_own:                   # abgelesen ist unsere eigene Nummer: sie sagt nichts
        firm = number = None
    if firm is not None:
        return _out(db, firm.object_id, f"gleiche MWST-Nummer {uid.display(number)}")
    for found, why in ((_by_iban(db, account, viewer), "gleiche IBAN wie auf einer früheren Rechnung"),
                       (_by_name(db, name), "gleicher Name")):
        left = [nr for nr in found if _may_be(db, nr, number)]
        if len(left) == 1:
            return _out(db, left[0], why)
    return None


def _valid(db: Session) -> Any:
    """Nur gültige Lieferantenrechnungen: was gegengebucht ist, war falsch und lehrt nichts."""
    return and_(MoneyEvent.kind == money.SUPPLIER_INVOICE, MoneyEvent.id.notin_(
        db.query(MoneyEvent.reverses_id).filter(MoneyEvent.reverses_id.isnot(None))))


def cost_kind_before(db: Session, company: int, party: int) -> Optional[str]:
    """►► **Die Kostenart wie beim letzten Mal** – die der jüngsten Lieferantenrechnung dieses Lieferanten an dieser
    Gesellschaft; gibt es die Art nicht mehr, keine. ◄◄"""
    found = (db.query(Voucher.cost_kind).join(MoneyEvent, MoneyEvent.voucher_id == Voucher.id)
             .filter(Voucher.company_object_id == company, Voucher.party_object_id == party,
                     Voucher.order_id.is_(None), Voucher.cost_kind.isnot(None),
                     _valid(db))
             .order_by(MoneyEvent.id.desc()).limit(1).scalar())
    return found if found in ck.KINDS and not ck.KINDS[found].retired else None


#: Der Satz, wenn der Lieferant bisher andere Konten hatte – und der ruhige, wenn noch keines bekannt ist.
OTHER_ACCOUNT = "Anderes Konto als bisher | zuerst anrufen, Nummer aus dem Adressbuch, nicht von der Rechnung"
FIRST_ACCOUNT = "Von diesem Lieferanten ist noch kein Konto bekannt."


def account_note(db: Session, party: int, account: Optional[str]) -> Optional[dict[str, Any]]:
    """►►► **Ist das Konto auf dieser Rechnung neu?** ◄◄◄ – ``changed`` und der Satz; ``None``, wenn es auf einer gebuchten
    Rechnung dieses Lieferanten schon stand oder keines gelesen ist. Es zählt jede, auch eine verschlossene: der Satz nennt sie nicht."""
    if not account:
        return None
    known = {_read_account(said) for _, said in _accounts(db).filter(MoneyEvent.party_object_id == party)} - {None}
    if account in known:
        return None
    return {"changed": bool(known), "text": OTHER_ACCOUNT if known else FIRST_ACCOUNT}


def _out(db: Session, nr: int, why: str) -> dict[str, Any]:
    label = record_labels.labels(db, [nr]).get(nr)
    return {"object_id": nr, "name": label.name if label else str(nr), "why": why}


def _may_be(db: Session, nr: int, number: Optional[str]) -> bool:
    """Nie eine unserer Gesellschaften, nie eine Firma mit einer anderen MWST-Nummer als der gelesenen."""
    firm = sites.by_object_id(db, nr)
    if firm is None:
        return True
    return not firm.is_own and bool(firm.is_active) and not (number and firm.uid_key and firm.uid_key != sites.uid_key_of(number))


def _by_iban(db: Session, account: Optional[str], viewer: Optional[UserProfile]) -> list[int]:
    """Wessen gebuchte Rechnungen trugen dieses Konto?"""
    if not account:
        return []
    seen = access.visible(db.query(Document.id), viewer)
    return sorted({party for party, said in _accounts(db).filter(Document.id.in_(seen)) if _read_account(said) == account})


def _accounts(db: Session) -> Any:
    """Je gebuchte Lieferantenrechnung mit gelesenem Konto: (Lieferant, das Konto, wie es in den Angaben steht)."""
    said = Document.facts["IBAN"].astext
    return (db.query(MoneyEvent.party_object_id, said).join(Document, Document.id == MoneyEvent.document_id)
            .filter(_valid(db), said.isnot(None)).distinct())


def _read_account(said: str) -> Optional[str]:
    """Das Konto in der Form der Maske, geprüft (``reading.clean``)."""
    return reading.clean({"IBAN": said}).get("iban")


def _by_name(db: Session, name: Optional[str]) -> list[int]:
    """Firmen und Personen mit genau diesem Namen – die mit Rechtsform zuerst, sonst jede, die so heisst."""
    want = sites.plain_name(name)
    if not want:
        return []
    firms = (db.query(CompanySettings).filter(CompanySettings.is_active.is_(True), CompanySettings.is_own.is_(False),
                                              CompanySettings.object_id.isnot(None)).all())
    whole = [f.object_id for f in firms if sites.plain_name(sites.legal_name(f)) == want]
    if whole:
        return whole
    people = db.query(UserProfile.object_id, UserProfile.first_name, UserProfile.last_name)
    return ([f.object_id for f in firms if sites.plain_name(f.company_name) == want]
            + [nr for nr, first, last in people if sites.plain_name(f"{first or ''} {last or ''}") == want])
