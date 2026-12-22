"""►►► **Die Anschriften einer Person – zwei Konten, eine Stelle.** ◄◄◄

Konto (die Person selbst) und ERP (das Personal) schreiben **denselben** Datensatz über
**dieselben** Funktionen – gleiche Prüfung, gleiches Audit-Log. Der Beleg liest hier, welche
Anschrift gilt (``pick``), und friert sie mit der Zusage ein.

**Zwei Konten, dieselbe Form** (``ACCOUNTS``): *privat* und das *Geschäftskonto*. Je Konto
gibt es eine **Hauptadresse** (Standard-Rechnungsadresse), optional eine **abweichende
Lieferadresse** und optional **weitere Lieferadressen**. Der einzige Unterschied: im
Geschäftskonto trägt die Rechnungsadresse eine **Rechnungs-E-Mail**; privat geht die
Rechnung an die E-Mail der Person (wie bei jedem Online-Konto).

**Zwei Standards je Konto, und es gibt sie immer, sobald es eine Anschrift gibt**: die
erste wird beides; eine entfernte Lieferadresse gibt ihren Titel an die Hauptadresse
zurück.
"""

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import reading
from ..models import Address, UserProfile
from . import address as fmt, people
from ..domain.errors import Invalid, NotFound

#: Die beiden Konten einer Person.
PRIVATE, BUSINESS = "private", "business"
ACCOUNTS = (PRIVATE, BUSINESS)
#: Was ein Eintrag trägt – Feldnamen = Spalten.
FIELDS = ("street1", "street2", "zip", "city", "region", "country", "email")
#: Die beiden Standards: ``delivery`` = wohin die Ware, ``billing`` = wohin die Rechnung.
KINDS = {"delivery": "is_default_delivery", "billing": "is_default_billing"}


def account_of(value: Optional[str]) -> str:
    """Das Konto aus einer Angabe – unbekannt ist ein Fehler, nicht «privat»."""
    acc = value or PRIVATE
    if acc not in ACCOUNTS:
        raise Invalid(f"Ein Konto «{acc}» gibt es nicht.")
    return acc


def of(db: Session, owner: UserProfile, account: Optional[str] = None) -> list[Address]:
    """Die aktiven Anschriften einer Person (eines Kontos), älteste zuerst."""
    q = db.query(Address).filter(Address.owner_id == owner.id, Address.is_active.is_(True))
    if account is not None:
        q = q.filter(Address.account == account)
    return q.order_by(Address.id).all()


def default(db: Session, owner_id: int, kind: str, account: str) -> Optional[Address]:
    """Die Standard-Anschrift dieser Art in diesem Konto – oder ``None``."""
    rows = reading.one("user", "addresses", owner_id, lambda ids: reading.grouped(
        db.query(Address).filter(Address.owner_id.in_(ids), Address.is_active.is_(True)).order_by(Address.id), "owner_id"))
    return next((a for a in rows or [] if a.account == account and getattr(a, KINDS[kind])), None)


def pick(db: Session, owner_id: Optional[int], address_id: Optional[int],
         kind: str, account: str) -> Optional[Address]:
    """►►► **Welche Anschrift gilt?** – die gewählte, wenn sie dieser Person und diesem
    Konto gehört, sonst der Standard des Kontos. ◄◄◄

    Eine fremde Anschrift auf einem Beleg wäre schlimmer als gar keine – und eine aus dem
    anderen Konto ebenso (die Firma bekäme die Rechnung an die Wohnung)."""
    if owner_id is None:
        return None
    if address_id is not None:
        found = (db.query(Address)
                 .filter(Address.id == address_id, Address.owner_id == owner_id,
                         Address.account == account, Address.is_active.is_(True)).first())
        if found is not None:
            return found
    return default(db, owner_id, kind, account)


def lines(a: Optional[Address]) -> list[str]:
    """Die Anschrift als Zeilen, wie sie auf einem Beleg steht (``address.lines``)."""
    if a is None:
        return []
    return fmt.lines(fmt.make(street1=a.street1, street2=a.street2 or "", zip=a.zip,
                              city=a.city, country=a.country))


def label(a: Address) -> str:
    """Eine Zeile, an der man die Anschrift in einer Auswahl wiedererkennt."""
    return ", ".join(p for p in (a.street1, " ".join(x for x in (a.zip, a.city) if x),
                                 a.country) if p)


def _clean(data: dict[str, Any], account: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in FIELDS:
        if key not in data:
            continue
        value = data[key]
        value = value.strip() if isinstance(value, str) else value
        if key == "country":
            value = fmt.iso2(value)
        elif key == "email":
            # **Privat gibt es keine Rechnungs-E-Mail** – die Rechnung geht an die Person.
            value = (value or "").lower() or None if account == BUSINESS else None
        elif key in ("street2", "region"):
            value = value or None
        else:
            value = value or ""
        out[key] = value
    return out


def _assert_complete(a: Address) -> None:
    """**Strasse, PLZ und Ort** – ohne sie ist es keine Anschrift, auf die man liefern
    oder eine Rechnung stellen kann (ein Beleg verlangt sie)."""
    missing = [name for name, v in (("Strasse", a.street1), ("PLZ", a.zip), ("Ort", a.city))
               if not (v or "").strip()]
    if missing:
        raise Invalid(f"Eine Anschrift braucht Strasse, PLZ und Ort – es fehlt: {', '.join(missing)}.")
    if a.email and not people.is_email(a.email):
        raise Invalid(f"«{a.email}» ist keine E-Mail-Adresse.", field="email")


def _set_default(db: Session, a: Address, kind: str) -> None:
    """Diese Anschrift wird **der** Standard dieser Art in ihrem Konto – die bisherige
    gibt ihn ab. Zuerst abgeben, dann setzen (``flush`` dazwischen): sonst stünden für
    einen Augenblick zwei Standards da, und der Unique-Index wiese den Wechsel ab."""
    col = KINDS[kind]
    for other in of(db, _owner(db, a.owner_id), a.account):
        if other.id != a.id and getattr(other, col):
            setattr(other, col, False)
    db.flush()
    setattr(a, col, True)


def _owner(db: Session, owner_id: int) -> UserProfile:
    return db.query(UserProfile).filter(UserProfile.id == owner_id).one()


def _same(db: Session, owner: UserProfile, new: Address) -> Optional[Address]:
    """►► **Dieselbe Anschrift gibt es je Konto einmal.** ◄◄ Wiederholt der Browser den Aufruf (die Antwort ging
    verloren, die Seite ging zu), gilt die bestehende – sonst stünde sie zweimal da."""
    def key(a: Address) -> tuple[Any, ...]:
        return tuple((getattr(a, f) or "").casefold() for f in FIELDS if f != "email")
    return next((a for a in of(db, owner, new.account) if key(a) == key(new)), None)


def add(db: Session, owner: UserProfile, data: dict[str, Any]) -> Address:
    """Eine Anschrift hinzufügen. **Die erste eines Kontos wird beides** – Liefer- und
    Rechnungsadresse –, sonst gilt, was ``is_default_*`` sagt. Committet nicht.

    **Ein Geschäftskonto gibt es nur mit Firma** – ohne sie wäre es ein zweites
    Privatkonto unter anderem Namen."""
    account = account_of(data.get("account"))
    if account == BUSINESS and owner.company is None:
        raise Invalid(f"«{owner.display_name}» hat kein Geschäftskonto – zuerst die Firma angeben.")
    a = Address(owner_id=owner.id, account=account, **_clean(data, account))
    a.country = a.country or "CH"
    _assert_complete(a)
    known = _same(db, owner, a)
    if known is not None:
        known.email = a.email or known.email
        a = known
    db.add(a)
    db.flush()
    for kind, col in KINDS.items():
        if data.get(col) or default(db, owner.id, kind, account) is None:
            _set_default(db, a, kind)
    db.flush()
    return a


def _own(db: Session, owner: UserProfile, address_id: int) -> Address:
    a = (db.query(Address)
         .filter(Address.id == address_id, Address.owner_id == owner.id,
                 Address.is_active.is_(True)).first())
    if a is None:
        raise NotFound(f"Anschrift {address_id} gibt es bei "
                                        f"«{owner.display_name}» nicht.")
    return a


def change(db: Session, owner: UserProfile, address_id: int, data: dict[str, Any]) -> Address:
    """Eine Anschrift ändern – oder zum Standard machen. **Einen Standard nimmt man nicht
    weg, man gibt ihn einer anderen**: ``is_default_*: false`` ist keine Handlung. Das
    **Konto** einer Anschrift ändert sich nie. Committet nicht."""
    a = _own(db, owner, address_id)
    for key, value in _clean(data, a.account).items():
        if getattr(a, key) != value:
            setattr(a, key, value)
    _assert_complete(a)
    for kind, col in KINDS.items():
        if data.get(col) and not getattr(a, col):
            _set_default(db, a, kind)
    db.flush()
    return a


def remove(db: Session, owner: UserProfile, address_id: int) -> None:
    """Eine Anschrift entfernen (Soft-Delete). **Ein Beleg, der sie trägt, behält sie** –
    er hat sie mit der Zusage eingefroren.

    War sie ein Standard, übernimmt ihn im selben Konto **die Hauptadresse** (der
    Standard der anderen Art) – so ist «abweichende Lieferadresse aus» genau das Entfernen
    der Lieferadresse –, sonst die älteste verbliebene. Committet nicht."""
    a = _own(db, owner, address_id)
    was = {kind: getattr(a, col) for kind, col in KINDS.items()}
    a.is_active = False
    a.is_default_delivery = False
    a.is_default_billing = False
    db.flush()
    rest = of(db, owner, a.account)
    for kind, held in was.items():
        if held and rest:
            other = "billing" if kind == "delivery" else "delivery"
            heir = default(db, owner.id, other, a.account) or rest[0]
            _set_default(db, heir, kind)
    db.flush()
