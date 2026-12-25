from datetime import date, datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, Date, DateTime, LargeBinary, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base
from .base import TimestampMixin

if TYPE_CHECKING:
    from .address_book import Address
    from .admin import CompanySettings


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    #: Leer = ``None`` (nie ein leerer Text): eine Person, die das Büro ohne E-Mail anlegte. Sie meldet sich nicht an und
    #: bekommt keine Mail (``sending.address_problem``). Personal hat immer eine (``people.employment_problem``).
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    photo_url: Mapped[Optional[str]] = mapped_column(Text)
    #: **Die hinterlegte Unterschrift** – ein kleines PNG, nur von der Person selbst gesetzt
    #: (``signing.keep``); an einem Papier liegt immer eine Kopie. Erst geladen, wenn man sie liest.
    signature: Mapped[Optional[bytes]] = mapped_column(LargeBinary, deferred=True)
    # Wie sich die Person zuletzt angemeldet hat (aus dem Firebase-ID-Token:
    # google.com | password | emailLink | custom = Passkey). Rein deskriptiv – die
    # Support-Frage «wie kommt der überhaupt rein?» war sonst nicht beantwortbar.
    last_sign_in_provider: Mapped[Optional[str]] = mapped_column(String(40))
    #: ►►► **Die Rolle beantwortet GENAU EINE Frage: darf diese Person ins ERP?** ◄◄◄
    #:
    #: ``admin`` · ``employee`` · ``user`` – mehr nicht. *Lieferant ↔ Kunde ist eine
    #: Eigenschaft des VORGANGS*, nicht der Person. Wer Partner einer Ausgabe ist, ist dort
    #: Lieferant; bei einer Einnahme Kunde – dieselbe Person kann beides sein, und zwar
    #: gleichzeitig. Eine Spalte am Datensatz muss sich für eines entscheiden und liegt
    #: damit in der Hälfte der Fälle falsch. Dieselbe Bauart wie
    #: ``order_units.return_to_order_id``: die **Verbindung** trägt es, nicht der Datensatz.
    #:
    #: Gelesen wird sie ausschliesslich als Zugang (``policy.STAFF_ROLES``).
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)

    # Personal identity
    first_name: Mapped[Optional[str]] = mapped_column(String(100))
    last_name: Mapped[Optional[str]] = mapped_column(String(100))
    phone: Mapped[Optional[str]] = mapped_column(String(50))

    # ►►► **Die Anschriften stehen im ADRESSBUCH** (``models/address_book.Address``). ◄◄◄
    # Eine Person hat beliebig viele Orte (Wohnung, Büro, Lager, Baustelle), und wohin Ware
    # und Rechnung gehen, entscheidet die Bestellung.
    #: Das Adressbuch – nur lesend und nur die aktiven, älteste zuerst.
    addresses: Mapped[list["Address"]] = relationship(
        "Address",
        primaryjoin="and_(Address.owner_id == UserProfile.id, Address.is_active == True)",
        viewonly=True, lazy="select", order_by="Address.id",
    )

    # Personal extras
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    #: ►► **Was diese Person kann** (Projektakte «Aufgaben» §3) – Wörter aus
    #: ``domain/competences``; gesetzt nur vom Admin, gelesen von den Aufgaben (``services/tasks.may``). ◄◄
    competences: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list, server_default=text("'{}'"))

    # ─── Firma ──────────────────────────────────────────────────────────────────
    # ►►► **Die Firma ist ein eigener DATENSATZ, nicht ein Satz Felder an der Person**
    # (CRM Schritt 1). ◄◄◄ Name, Rechtsform und UID leben am Unternehmen
    # (``company_settings``); die Person zeigt darauf: ``company_object_id`` weiter unten,
    # gelesen über ``company``. Eine Bankverbindung hat die Person nicht – eine IBAN gibt
    # es nur an einer EIGENEN Gesellschaft (Überweisung, QR-Rechnung).

    #: ►►► **Die Firma dieser Person** – eine eigene Gesellschaft (dann arbeitet sie
    #: bei uns) oder eine fremde (Kunde, Lieferant, Interessent). EINE Zuordnung für
    #: beide, die Unterscheidung trägt die Firma (``is_own``). ``NULL`` = Privatperson.
    #:
    #: **Keine Fremdschlüssel-Spalte**, sondern die Objektnummer – die Adresse, unter der
    #: im Haus auf einen Datensatz gezeigt wird. Personal braucht eine **eigene** Firma
    #: (``people.assert_employment``) – auf einem Beleg steht, wer ihn stellt.
    company_object_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    #: Die Firma als Datensatz – nur lesend; geschrieben wird ``company_object_id``.
    company: Mapped[Optional["CompanySettings"]] = relationship(
        "CompanySettings",
        primaryjoin="foreign(UserProfile.company_object_id) == CompanySettings.object_id",
        viewonly=True, lazy="select", uselist=False,
    )
    language: Mapped[str] = mapped_column(String(10), default="de")

    # Eintritt, Pensum und Austritt stehen im **Vertrag** der Zeiterfassung
    # (``models/timekeeping``), die Einwilligung zum Newsletter als Nachweis
    # (``models/newsletter``).

    # Auth / compliance
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    #: **«Überall abmelden»** (``services/sessions``): eine Anmeldung davor gilt nicht mehr
    #: (``core/auth``). Auf die ganze Sekunde – so genau nennt das Token seine Anmeldung.
    sessions_since: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def missing_fields(self) -> list[dict]:
        """Was im Profil noch fehlt – die Regel steht in ``people.missing_fields``."""
        from ..services.people import missing_fields
        return missing_fields(self)

    @property
    def required_fields(self) -> list[str]:
        from ..services.people import required_fields
        return [key for key, _, _ in required_fields(self)]

    @property
    def display_name(self) -> str:
        """Anzeigename – EINE Regel für alle Anzeigen und ALLE Rollen:
        **«Vorname Nachname» → E-Mail → Objektnummer** (Notiz #291). Es wird immer der **Name der
        Person** gezeigt; die Firma ist ein eigener Datensatz mit eigenem Namen."""
        name = " ".join(p for p in [self.first_name, self.last_name] if p).strip()
        return name or self.email or str(self.object_id or "")
