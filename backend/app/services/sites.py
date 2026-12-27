"""Unternehmen (Gesellschaften) – die EINE Auflösung «welche gibt es, wer vertritt sie».

Ein Datensatztyp (``company_settings``, Feed-Typ ``organization``); jede Zeile ist eine
vollständige juristische Einheit mit eigener Objektnummer, keine ist einer anderen
untergeordnet. Genau eine Rolle braucht **eine** Antwort: der **Betreiber** der Website
(``is_operator``, partieller Unique-Index); ist keiner markiert, gilt tolerant die älteste.

Nie ein blosses ``.first()`` – die Auflösung läuft nur hier:

  * ``operator(db)`` → der Betreiber; legt ihn an, falls die DB leer ist.
  * ``find_operator(db)`` → dieselbe Rolle, rein lesend (in fremden Transaktionen Pflicht).
  * ``all_companies(db)`` → alle Unternehmen, Betreiber zuerst.
  * ``by_object_id(db, oid)`` → genau dieses Unternehmen («wohin geht die Ware» ↔
    ``operator`` «wer schickt sie»).
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import false, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import CompanySettings, CompanyTerritory
from . import geography
from .objects import next_object_id
from ..core import locks
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound
from ..domain import countries, opening
from ..domain import uid as uid_fmt

# Was JEDE Gesellschaft selbst trägt (eine juristische Einheit, auch EIN/Steuer/Bank der
# US-Gesellschaft). Feldnamen = DB-Spalten. Nur, was ein Beleg, das Impressum oder eine
# Regel nennt – darum dürfen alle **Pflicht** sein (ausser den zwei letzten: sie zeigt nur die Website); Zahlungsfrist und Skonto gehören in
# die Offerte. ``website`` ist abgeleitet (``website_url``).
ENTITY_FIELDS = (
    "company_name", "legal_form",
    "street", "street_nr", "zip_code", "city", "country",
    "currency",
    "uid_number", "vat_number",
    "phone", "opening_hours", "maps_url",
)
# ``email`` fehlt bewusst: die Kontakt-E-Mail einer eigenen Gesellschaft IST ihr Postfach
# (gesetzt beim Verbinden, geleert beim Trennen, ``services/mailbox``).

# Land (ISO-2, ``address.iso2``) → Funktionswährung (Vorbelegung, editierbar); sonst CHF.
_COUNTRY_CURRENCY = countries.CURRENCY   # EINE Tabelle in der Fachschicht


def currency_for_country(country: str | None) -> str:
    """Funktionswährung aus dem Land ableiten (Vorbelegung). Unbekannt → CHF."""
    from . import address
    return _COUNTRY_CURRENCY.get((address.iso2(country) or "").upper(), "CHF")


def website_url() -> str:
    """Die Adresse der Website – **abgeleitet, nicht gepflegt** (``FRONTEND_BASE_URL`` des
    Deployments); Impressum, Briefkopf und Anzeige lesen diese eine Stelle."""
    from ..core.config import get_settings
    return get_settings().frontend_base_url.rstrip("/")

# Eine Plattform-Konfiguration in der Datenbank gibt es nicht: der Google-Maps-Schlüssel
# kommt aus dem Deploy (``config.google_maps_api_key``).


def legal_name(company: Any) -> str:
    """►►► **Der Name der Rechtsperson** – so, wie er auf einen Beleg gehört. ◄◄◄

    Name + Rechtsform, für eine Gesellschaft wie für ein Geschäftskonto (jeder Träger von
    ``company_name`` + ``legal_form``). Die Rechtsform steht **genau einmal** da: ergänzt
    nur, wo sie im Namen fehlt (als ganzes Wort, ohne Gross-/Kleinschreibung) – nie
    «Muster AG AG».
    """
    name = (getattr(company, "company_name", "") or "").strip()
    form = (getattr(company, "legal_form", "") or "").strip()
    if not form or form.casefold() in [w.casefold() for w in name.split()]:
        return name
    return f"{name} {form}".strip()


def uid_of(company: Any) -> str | None:
    """►►► **Die Nummer einer Firma, wie sie auf dem Beleg steht** – auf BEIDEN Seiten. ◄◄◄

    Eine Angabe der Gesellschaft bzw. Firma, darum hier und nicht im Beleg-Kopf (Befund 7).
    Die MWST-Nummer zuerst (eine Schweizer heisst «CHE-123.456.789 MWST»), sonst die UID;
    gegliedert über ``domain/uid.display``. Vorher stand unsere Seite roh, die des
    Partners gegliedert und ohne Zusatz – dieselbe Angabe zweimal anders auf einem Papier.
    """
    if company is None:
        return None
    vat = uid_fmt.display(company.vat_number)
    if vat:
        return f"{vat} MWST" if vat.startswith("CHE-") else vat
    return uid_fmt.display(company.uid_number) or None


def find_operator(db: Session) -> CompanySettings | None:
    """Der **Betreiber** als reines Lesen – ``None``, wenn es (noch) keine Gesellschaft gibt.

    Die gewählte (``is_operator``), sonst die **älteste** eigene. Schreibt nie."""
    chosen = (
        db.query(CompanySettings)
        .filter(CompanySettings.is_operator == True, CompanySettings.is_active == True,
                CompanySettings.is_own == True)
        .first()
    )
    if chosen is not None:
        return chosen
    return (
        db.query(CompanySettings)
        .filter(CompanySettings.is_active == True, CompanySettings.is_own == True)
        .order_by(CompanySettings.id)
        .first()
    )


def operator(db: Session) -> CompanySettings:
    """Der **Betreiber** – Schreib-Form: legt ihn an, falls die DB leer ist (gespeichert mit der
    Anfrage bzw. vom Start). Wer nur lesen will, nimmt ``find_operator``."""
    company = find_operator(db)
    if company is None:
        # Die erste Gesellschaft ist ausdrücklich Betreiber (der Alters-Fallback ist nur das
        # Netz); die Id kommt aus der Sequenz.
        company = CompanySettings(is_operator=True, is_own=True,
                                  company_name="INEXXIO", legal_form="GmbH",
                                  object_id=next_object_id(db, "organization"))
        _rekey(company)
        db.add(company)
        db.flush()
        db.refresh(company)
    return company


def all_companies(db: Session) -> list[CompanySettings]:
    """**Alle** Unternehmen – auch geschlossene –, Betreiber zuerst, dann nach Alter
    (``id``). Für den **Feed**: «geschlossen» ist ein Zustand, kein Verschwinden. Eine
    Auswahl nimmt ``selectable_companies``. Rein lesend (den Betreiber legt der Start an)."""
    return (
        db.query(CompanySettings)
        .order_by(CompanySettings.id)
        .all()
    )


def selectable_companies(db: Session) -> list[CompanySettings]:
    """Die **wählbaren** (aktiven) Unternehmen – wem lässt sich ein Gebiet zuweisen, wer
    kann fakturieren?"""
    return [c for c in all_companies(db) if c.is_active and c.is_own]


def by_object_id(db: Session, object_id: int | None) -> CompanySettings | None:
    """**Genau dieses** Unternehmen, oder ``None`` – ob das ein Fehler ist, entscheidet der
    Aufrufer."""
    if object_id is None:
        return None
    return db.query(CompanySettings).filter(CompanySettings.object_id == object_id).first()


def require(db: Session, object_id: int) -> CompanySettings:
    """Wie ``by_object_id``, aber 404 statt ``None`` – für Schreibpfade."""
    company = by_object_id(db, object_id)
    if company is None:
        raise NotFound("Unternehmen nicht gefunden")
    return company


def require_own(db: Session, object_id: int | None, *, what: str = "") -> CompanySettings:
    """►►► **Genau diese Gesellschaft – und sie muss eine UNSERER sein.** ◄◄◄

    Wer einen Beleg stellt, Personal beschäftigt, ein Gebiet besitzt oder die Website
    betreibt, ist eine **eigene, offene** Gesellschaft. Der Satz nennt die Nummer."""
    company = by_object_id(db, object_id)
    if company is None or not company.is_own or not company.is_active:
        raise Invalid(f"«{object_id}» ist keine unserer Gesellschaften{what}.")
    return company


def company_of_person(db: Session, person_object_id: int | None) -> CompanySettings | None:
    """►►► **Die Gesellschaft einer Person** – für wen sie bei uns handelt. ◄◄◄

    Ihre **Zuordnung** (``user_profiles.company_object_id`` – dieselbe Angabe ist die
    Gesellschaft ihrer Anstellung, ``time_book.company_id``), wenn sie eine unserer offenen
    Gesellschaften ist; sonst der **Betreiber** (``find_operator``, die Gesellschaft mit dem
    Stern). Ohne Person der Betreiber. Rein lesend."""
    from ..models import UserProfile
    person = (db.query(UserProfile).filter(UserProfile.object_id == person_object_id).first()
              if person_object_id is not None else None)
    if person is not None:
        assigned = by_object_id(db, person.company_object_id)
        if _open_own(assigned):
            return assigned
    return find_operator(db)


def _open_own(company: CompanySettings | None) -> bool:
    return company is not None and bool(company.is_own) and bool(company.is_active)


def is_operator(db: Session, company: CompanySettings) -> bool:
    """Ist diese Gesellschaft der Betreiber? Die **effektive** Rolle, wie ``find_operator``."""
    op = find_operator(db)
    return bool(op and op.id == company.id)


def set_operator(db: Session, company: CompanySettings) -> CompanySettings:
    """Diese Gesellschaft zum **Betreiber** machen – genau EINE trägt den Titel (alle
    anderen werden ausdrücklich false, der Wechsel ist atomar)."""
    require_own(db, company.object_id)
    db.query(CompanySettings).filter(CompanySettings.id != company.id).update(
        {CompanySettings.is_operator: False})
    company.is_operator = True
    db.flush()
    db.refresh(company)
    return company


def deactivate(db: Session, company: CompanySettings) -> CompanySettings:
    """Ein Unternehmen **schliessen** – Soft-Delete, **umkehrbar** (``reopen``).

    Die Objektnummer bleibt auflösbar; geschlossen heisst: in keiner Auswahl mehr. Nie
    der Betreiber (erst ``set_operator``) und nie die letzte eigene Gesellschaft. Ihre
    Gebiete fallen zurück und kommen beim Wiederöffnen nicht von selbst. Gespeichert wird mit
    der Anfrage."""
    from ..models import CompanyTerritory
    if company.is_operator:
        raise Conflict("Der Betreiber der Website kann nicht geschlossen werden – bitte zuerst "
                        "eine andere Gesellschaft zum Betreiber machen.")
    others = (
        db.query(CompanySettings.id)
        .filter(CompanySettings.id != company.id, CompanySettings.is_active == True,
                CompanySettings.is_own == True)
        .count()
    )
    if others == 0 and company.is_own:
        raise Conflict("Das letzte Unternehmen kann nicht geschlossen werden")
    db.query(CompanyTerritory).filter(CompanyTerritory.company_id == company.id).delete()
    company.is_active = False
    db.flush()
    db.refresh(company)
    return company



def reopen(db: Session, company: CompanySettings) -> CompanySettings:
    """Ein geschlossenes Unternehmen **wieder öffnen** – die Gegenhandlung zu
    ``deactivate``. Ist inzwischen eine andere Firma mit demselben Schlüssel offen, wird
    sie genannt."""
    _rekey(company)
    _assert_unique(db, company)
    company.is_active = True
    db.flush()
    db.refresh(company)
    return company

# ─── Gebiete: welche Gesellschaft fakturiert welches Kundenland (ADR 006) ─────────

@dataclass(frozen=True)
class Owners:
    """►►► **Wem gehört welches Gebiet – EINE Regel: Land ≻ Region ≻ Betreiber.** ◄◄◄

    ``claims`` sind nur die Abweichungen (``company_territories``: Gebiets-Code → Gesellschaft),
    ``operator`` besitzt alles Übrige. Einmal geladen (``owners``), von jedem Leser gefragt:
    Rechnungssteller zum Land, Weltkarte (Regionen und Länder), Aufräum-Regel beim Zuweisen."""

    claims: dict[str, CompanySettings]
    operator: CompanySettings | None

    def of(self, area: str | None) -> CompanySettings | None:
        """Der Besitzer eines Gebiets (Land oder Region) – mit eigenem Anspruch oder ohne."""
        code = (area or "").upper()
        return self.claims.get(code) or self.fallback(code)

    def fallback(self, area: str) -> CompanySettings | None:
        """Wem gehört es **ohne** eigenen Anspruch? Ein Land dem Besitzer seiner Region, eine
        Region (und ein unbekanntes Land) dem Betreiber."""
        region = geography.region_of_country(area) if geography.is_country_code(area) else None
        return (self.claims.get(region) if region else None) or self.operator


def owners(db: Session) -> Owners:
    """Die Gebiete, einmal geladen – rein lesend (der Betreiber über ``find_operator``)."""
    rows = (db.query(CompanyTerritory.region, CompanySettings)
            .join(CompanySettings, CompanySettings.id == CompanyTerritory.company_id).all())
    return Owners(claims={region: company for region, company in rows},
                  operator=find_operator(db))


def company_for_country(db: Session, country: str | None) -> CompanySettings | None:
    """Die **fakturierende Gesellschaft** (Seller of Record) für ein Kundenland – ``owners``.

    Massgebend ist die Rechnungsadresse des Kunden; ohne Land oder bei einem unbekannten der
    Betreiber. Rein lesend."""
    from . import address
    # Klarname → ISO-2 (``address.iso2`` toleriert «Schweiz»/«USA» wie «CH»/«US»).
    code = (address.iso2(country) or "").upper() if (country or "").strip() else ""
    return owners(db).of(code) if code else find_operator(db)


def _object_id(company: CompanySettings | None) -> int | None:
    return company.object_id if company is not None else None


def territory_map(db: Session) -> dict[str, int | None]:
    """``{region_code: company_object_id}`` für ALLE Regionen (``owners``). Für die Weltkarte."""
    found = owners(db)
    return {code: _object_id(found.of(code)) for code in geography.REGION_CODES}


def country_map(db: Session) -> dict[str, int | None]:
    """``{iso2: company_object_id}`` für **jedes bekannte Land** – der effektive Besitzer
    (``owners``). Eine Ausnahme leitet die Oberfläche ab (Besitzer ≠ Besitzer der Region)."""
    found = owners(db)
    return {code: _object_id(found.of(code)) for code in geography.COUNTRY_REGION}


def set_territory(db: Session, area: str, company_object_id: int | None) -> None:
    """Ein **Gebiet** (Region «EUR» oder als Ausnahme ein Land «LI») einer Gesellschaft
    zuweisen. Die Tabelle hält **nur Abweichungen**: fiele es ihr ohnehin zu, wird die
    Zeile entfernt; sonst upsert, genau eine Gesellschaft je Gebiet."""
    code = geography.normalize_area(area)
    if code is None:
        raise Invalid("Unbekanntes Gebiet")
    company = require_own(db, company_object_id) if company_object_id else None
    row = db.query(CompanyTerritory).filter(CompanyTerritory.region == code).first()
    fallback = owners(db).fallback(code)
    if company is None or (fallback is not None and company.id == fallback.id):
        if row is not None:
            db.delete(row)
        db.flush()
        return
    if row is None:
        db.add(CompanyTerritory(region=code, company_id=company.id))
    else:
        row.company_id = company.id
    db.flush()


# ─── Anlegen / Ändern – EIN Feldsatz für JEDE Gesellschaft ────────────────────────

# Spalten, die die DB als NOT NULL führt: ein leeres Formularfeld (``None``) wird ``""``
# («noch nicht ausgefüllt»); erzwungen wird nur der Name (das Halter-Label).
_NOT_NULL_TEXT = ("company_name", "legal_form", "country", "email")
# Ausnahme Währung: leer wäre eine kaputte Angabe – ``None`` lässt den bisherigen Wert stehen.
_KEEP_IF_NONE = ("currency",)


def _apply_entity_fields(company: CompanySettings, data: dict, db: Session) -> None:
    """Entitäts-Felder (inkl. IBAN) auf die Gesellschaft schreiben + auditieren; was nicht in
    ``ENTITY_FIELDS`` steht, schreibt diese Stelle nicht."""
    for key, value in data.items():
        if key == "uid_number":
            # Gespeichert wird die Schreibweise des Belegs (``CHE-123.456.789``); verglichen
            # wird über den Schlüssel.
            value = uid_fmt.display(value) or None
        if key == "phone":
            # International, wie überall (``services/phone.tidy``) – mit dem Land der Gesellschaft.
            from . import phone as tel
            value = tel.tidy(value, data.get("country") or company.country)
        if key == "opening_hours":
            value = opening.tidy(value)
        if key == "maps_url":
            value = opening.maps_link(value)
        if key == "iban":
            # Eine Stelle für jede IBAN (``domain/iban``): Form und Prüfziffer. Eine QR-IBAN nimmt
            # sie an, der Einzahlungsschein aber nicht (``qrbill.problem``: er trägt die Creditor
            # Reference, die eine QR-IBAN abweist).
            from ..domain import iban
            company.iban = iban.of(value)
        elif key in ENTITY_FIELDS:
            if value is None and key in _KEEP_IF_NONE:
                continue
            if value is None and key in _NOT_NULL_TEXT:
                value = ""
            setattr(company, key, value)
    _rekey(company)


#: Angaben, die nur eine **eigene** Gesellschaft trägt (Bank, Funktionswährung).
OWN_FIELDS = ("iban", "currency")

#: ►►► **Was eine FREMDE Firma bei uns ist: ihre Identität, sonst nichts.** ◄◄◄ Name,
#: Rechtsform, UID – die Anschriften gehören den Personen, die für sie bestellen.
EXTERNAL_FIELDS = ("company_name", "legal_form", "uid_number")


# ─── Identität: woran eine Firma erkannt wird ─────────────────────────────────────

def identity_problem(data: dict, *, own: bool, partial: bool = False,
                     label: str = "") -> str | None:
    """►►► **Ist das die Identität einer Firma?** ◄◄◄ ``None`` = ja. Name und Rechtsform sind
    Pflicht, eine UID muss stimmen (``domain/uid``), eine **fremde** Firma trägt nur ihre
    Identität (``EXTERNAL_FIELDS``) – keine Bank, keine Währung, keine Anschrift.
    ``partial`` (Ändern): geprüft wird nur, was in ``data`` steht; ``label`` nennt die Firma,
    wenn ``data`` keinen Namen trägt. Zwei Formen derselben Regel: ``assert_identity``."""
    from ..domain import uid
    name = (data.get("company_name") or "").strip()
    if (not partial or "company_name" in data) and not name:
        return "Name des Unternehmens fehlt"
    if (not partial or "legal_form" in data) and not (data.get("legal_form") or "").strip():
        return (f"«{name or label}» braucht eine Rechtsform – auf einem Beleg steht die "
                f"Rechtsperson, nicht ihr Name allein.")
    if not partial or "uid_number" in data:
        trouble = uid.problem(data.get("uid_number"))
        if trouble:
            return trouble
    if own:
        return None
    if any(data.get(k) for k in OWN_FIELDS):
        return "Bankverbindung und Währung gibt es nur bei einer unserer Gesellschaften."
    if [k for k, v in data.items() if k not in (*EXTERNAL_FIELDS, "is_own") and v not in (None, "")]:
        return ("Eine fremde Firma trägt bei uns nur Name, Rechtsform und UID – Anschriften "
                "gehören den Personen, die für sie bestellen.")
    return None


def assert_identity(data: dict, *, own: bool, partial: bool = False, label: str = "") -> None:
    """Wie ``identity_problem`` – nur weist sie ab."""
    problem = identity_problem(data, own=own, partial=partial, label=label)
    if problem:
        raise Invalid(problem)


def uid_key_of(raw: str | None) -> str | None:
    """Die UID als Schlüssel – ``None``, wo keine steht (``domain/uid.normalize``)."""
    from ..domain import uid
    return uid.normalize(raw) or None


def plain_name(value: str | None) -> str:
    """Ein Name zum Vergleichen: klein, ohne Satzzeichen – Punkte fallen ersatzlos weg («A.G.» = «AG»)."""
    text = (value or "").replace(".", "")
    kept = "".join(ch if (ch.isalnum() or ch == "&") else " " for ch in text)
    return " ".join(kept.casefold().split())


def name_key_of(name: str | None, form: str | None) -> str | None:
    """**Name und Rechtsform als Schlüssel** – ohne Gross-/Kleinschreibung, Satzzeichen
    und doppelte Leerzeichen, die Rechtsform nur einmal. Unscharfes («AG» ↔
    «Aktiengesellschaft») bleibt getrennt; die UID führt zusammen."""
    f = "".join(plain_name(form).split())
    # Die Rechtsform zählt einmal (wie in ``legal_name``).
    n = " ".join(w for w in plain_name(name).split() if w != f)
    return f"{n}|{f}" if n and f else None


def _rekey(company: CompanySettings) -> None:
    """Die beiden Schlüssel nachziehen – **die eine Schreibstelle** dafür."""
    company.uid_key = uid_key_of(company.uid_number)
    company.name_key = name_key_of(company.company_name, company.legal_form)


def _active(db: Session):
    return db.query(CompanySettings).filter(CompanySettings.is_active == True)  # noqa: E712


def by_uid(db: Session, raw: str | None) -> CompanySettings | None:
    """Die Firma zu dieser UID – oder ``None``. **Gleiche Nummer, gleiche Firma.**"""
    key = uid_key_of(raw)
    return _active(db).filter(CompanySettings.uid_key == key).first() if key else None


def by_name(db: Session, name: str | None, form: str | None) -> CompanySettings | None:
    """Die Firma zu Name und Rechtsform – die ohne UID zuerst, sonst die älteste."""
    key = name_key_of(name, form)
    if key is None:
        return None
    return (_active(db).filter(CompanySettings.name_key == key)
            .order_by(CompanySettings.uid_key.isnot(None), CompanySettings.id).first())


def _assert_unique(db: Session, company: CompanySettings,
                   changes: dict | None = None) -> None:
    """Gibt es **eine andere** Firma mit diesem Schlüssel? – dann mit Nummer und Namen, damit
    die Abweisung sagt, **wo** sie schon steht."""
    changes = changes or {}
    uid_key = uid_key_of(changes.get("uid_number", company.uid_number))
    name_key = name_key_of(changes.get("company_name", company.company_name),
                           changes.get("legal_form", company.legal_form))
    query = _active(db).filter(CompanySettings.id != company.id) if company.id \
        else _active(db)
    # Ohne Autoflush – sonst wiese der Index die geänderte Zeile ab, bevor der Satz entsteht.
    with db.no_autoflush:
        if uid_key:
            other = query.filter(CompanySettings.uid_key == uid_key).first()
        elif name_key:
            other = query.filter(CompanySettings.uid_key.is_(None),
                                 CompanySettings.name_key == name_key).first()
        else:
            other = None
    if other is not None:
        raise Conflict(f"Diese Firma gibt es schon: {other.object_id} «{legal_name(other)}»"
            + (f" mit der UID {other.uid_number}." if uid_key else
               " – gleicher Name und gleiche Rechtsform."))


def search(db: Session, query: str, limit: int = 8) -> list[CompanySettings]:
    """Firmen für die Vorschlagsliste – Nummer, Name **oder** UID, nur offene. **Nur für das
    Personal** (Router); eine Person nennt ihre Firma (``resolve``)."""
    from . import lookup
    key = uid_key_of(query)
    return (
        _active(db)
        .filter(CompanySettings.object_id.isnot(None),
                or_(lookup.matches(query, CompanySettings.object_id,
                                   CompanySettings.company_name, CompanySettings.uid_number),
                    CompanySettings.uid_key == key if key else false()))
        .order_by(CompanySettings.is_own.desc(), CompanySettings.company_name)
        .limit(limit)
        .all()
    )


def _new(db: Session, data: dict, *, own: bool) -> CompanySettings:
    """Eine Firma anlegen – gespeichert wird mit der Anfrage. Die Identität prüft
    ``assert_identity`` (Name und Rechtsform Pflicht; eine fremde Firma ist nur ihre Identität)."""
    assert_identity(data, own=own)
    name = data["company_name"].strip()
    form = data["legal_form"].strip()
    company = CompanySettings(company_name=name, legal_form=form, is_own=own,
                              email="", country="")
    _apply_entity_fields(company, {k: v for k, v in data.items()
                                   if k not in ("company_name", "legal_form")}, db)
    if own:
        op = find_operator(db)
        if not company.country and op is not None:
            company.country = op.country
        if not (data.get("currency") or "").strip():
            company.currency = currency_for_country(company.country)
    _assert_unique(db, company)
    company.object_id = next_object_id(db, "organization")
    db.add(company)
    db.flush()
    return company


def create(db: Session, data: dict, *, own: bool = False) -> CompanySettings:
    """Neue Firma anlegen (gespeichert mit der Anfrage). ``own`` setzt nur ein Admin (Router).
    Die Id kommt aus der Sequenz, nie ``max(id) + 1``."""
    op = operator(db)
    db.query(CompanySettings).filter(CompanySettings.id == op.id).with_for_update().first()
    company = _new(db, data, own=own)
    db.flush()
    db.refresh(company)
    return company


def resolve(db: Session, data: dict, *, allow_own: bool) -> CompanySettings:
    """►►► **Die Firma, die eine Person nennt** – erkannt oder neu angelegt. ◄◄◄

    Jeder darf eine Firma anlegen; **der Schlüssel entscheidet**, nie ein Mensch:

    * **mit UID**: gleiche UID → dieselbe Firma (der getippte Name zählt nicht); sonst
      bekommt eine Firma ohne UID mit gleichem Namen + Rechtsform die UID; sonst neu.
    * **ohne UID**: gleicher Name **und** gleiche Rechtsform → dieselbe Firma; sonst neu.

    Eine **eigene** Gesellschaft nennt nur das Personal (``allow_own``). Gleichzeitiges
    Anlegen löst der Unique-Index. Gespeichert wird mit der Anfrage."""
    assert_identity({"uid_number": data.get("uid_number")}, own=True, partial=True)
    name = (data.get("company_name") or "").strip()
    form = (data.get("legal_form") or "").strip()
    for attempt in (1, 2):
        found = _recognize(db, data.get("uid_number"), name, form)
        if found is not None:
            if found.is_own and not allow_own:
                raise Invalid(f"«{legal_name(found)}» ist eine unserer Gesellschaften – die "
                    f"Zuordnung dazu nimmt das Personal vor.")
            return found
        if uid_key_of(data.get("uid_number")) and not (name and form):
            raise Invalid(f"Die UID «{data.get('uid_number')}» kennen wir noch nicht – bitte "
                f"Firmenname und Rechtsform dazu angeben.")
        try:
            with db.begin_nested():
                return _new(db, {"company_name": name, "legal_form": form,
                                 "uid_number": data.get("uid_number") or None},
                            own=False)
        except IntegrityError:
            if attempt == 2:
                raise
    raise Conflict("Die Firma liess sich nicht anlegen.")


def _recognize(db: Session, raw_uid: str | None, name: str, form: str) -> CompanySettings | None:
    """Die bekannte Firma zu dieser Angabe – UID zuerst, dann Name und Rechtsform."""
    from ..domain import uid
    if uid_key_of(raw_uid):
        hit = by_uid(db, raw_uid)
        if hit is not None:
            return hit
        same = by_name(db, name, form)
        if same is not None and same.uid_key is None:
            same.uid_number = uid.display(raw_uid)
            _rekey(same)
            db.flush()
            return same
        return None
    return by_name(db, name, form)


def apply_update(db: Session, company: CompanySettings, data: dict, *, admin: bool) -> CompanySettings:
    """Felder einer Firma ändern – **derselbe Pfad für jede**.

    * Eine eigene Gesellschaft ändert nur ein Admin; eine fremde jeder Mitarbeiter (nur
      ``EXTERNAL_FIELDS``).
    * «Eigenes Unternehmen» setzt nur ein Admin und nimmt es nur weg, wo nichts daran
      hängt (Betreiber, Personal); die Gebiete fallen an den Betreiber zurück.
    * Der Name ist Pflicht (das Halter-Label); die Schlüssel ziehen nach, eine Dublette
      wird mit Nummer genannt."""
    if (company.is_own or "is_own" in data) and not admin:
        raise Forbidden(f"«{legal_name(company)}» ist eine unserer "
                                        f"Gesellschaften – ändern darf sie nur ein Admin.")
    from . import logins
    own = bool(data.get("is_own", company.is_own))
    assert_identity(data, own=own, partial=True, label=legal_name(company))
    if company.is_own and not own:
        _assert_may_leave(db, company)
    if own and not company.is_own:
        locks.xact(db, locks.LOGINS, company.object_id)          # es trägt gerade niemand eines ein
    if own and not company.is_own and logins.exist(db, company.object_id):
        raise Conflict(f"Bei «{legal_name(company)}» sind Konten eingetragen – zuerst dort entfernen.", field="is_own")
    # Geprüft, bevor etwas geschrieben ist.
    _assert_unique(db, company, data)
    if own != company.is_own:
        company.is_own = own
    _apply_entity_fields(company, data, db)
    db.flush()
    db.refresh(company)
    return company


def _assert_may_leave(db: Session, company: CompanySettings) -> None:
    """Eine Gesellschaft hört auf, unsere zu sein – nur, wenn nichts daran hängt."""
    from ..models import UserProfile
    from ..domain.policy import STAFF_ROLES
    if is_operator(db, company):
        raise Conflict(f"«{legal_name(company)}» betreibt die Website – "
                                        f"zuerst eine andere Gesellschaft zum Betreiber machen.")
    staff = (db.query(UserProfile)
             .filter(UserProfile.company_object_id == company.object_id,
                     UserProfile.role.in_(STAFF_ROLES))
             .count())
    if staff:
        raise Conflict(f"Bei «{legal_name(company)}» arbeiten {staff} "
                                        f"Personen – sie brauchen zuerst eine andere "
                                        f"unserer Gesellschaften.")
    db.query(CompanyTerritory).filter(CompanyTerritory.company_id == company.id).delete()
    company.iban = None
