"""Personen – **EINE** Stelle für «wie heisst sie?», «gibt es sie?» und «leg sie an».

* Der Name: die Regel steht am Modell (``UserProfile.display_name``: «Vorname Nachname»
  → E-Mail → Nummer); hier steht die Stelle, die sie *anwendet*.
* Eine Person entsteht nur in ``ensure`` (Anmeldung, Personal, Mail, Anfrage, Newsletter);
  die E-Mail-Regel ist ``is_email``; gesucht wird mit ``search``.

Nachgeschlagen wird in ZWEI verschiedenen Schlüsseln – über die 9-stellige ``object_id``
oder über die interne ``id``. Beides sind Ganzzahlen; wer die falsche Variante erwischt,
bekommt lautlos den falschen (oder keinen) Namen. Darum tragen die Funktionen hier
den Schlüssel **im Namen**.
"""

import re
from typing import Any, Iterable, Optional

from sqlalchemy import and_, case, exists, func, or_, select, true
from sqlalchemy.orm import Session, selectinload

from ..models import Address, CompanySettings, UserProfile
from . import lookup, sites
from . import phone as tel
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound, Rejected
from ..domain import policy
from ..domain.words import joined

#: Wer im Haus arbeitet – und damit für **eine** unserer Gesellschaften.
#:
#: ►►► **Das ist die EINE Frage, die die Rolle beantwortet.** ◄◄◄
#: ``admin`` · ``employee`` · ``user``: *darf ins ERP* ↔ *darf es nicht*. Lieferant ↔
#: Kunde ist eine Aussage über **Vorgänge**, nicht über die Person.

#: ►►► **Pflicht ist, was das Haus wirklich braucht** – EINE Liste für Konto und ERP. ◄◄◄
#: Das Konto zeigt daraus den Fortschritt, das ERP die Zahl «zu tun» am Symbol; beide
#: spiegeln, entschieden wird hier. Das Geburtsdatum ist Pflicht für das **Personal**: es
#: bestimmt Jugendschutz und gesetzliche Ferien der Zeiterfassung.
_REQUIRED: tuple[tuple[str, str, str, bool], ...] = (
    # (Feld, Wort, Abschnitt, nur Personal)
    ("first_name", "Vorname", "person", False),
    ("last_name", "Nachname", "person", False),
    ("phone", "Telefon", "person", False),
    ("date_of_birth", "Geburtsdatum", "person", True),
    # Mindestens eine Anschrift – Strasse, PLZ und Ort prüft das Adressbuch beim Anlegen.
    ("addresses", "Adresse", "adressen", False),
)


def required_fields(u: UserProfile) -> list[tuple[str, str, str]]:
    """Die Pflichtangaben dieser Person (Feld, Wort, Abschnitt)."""
    staff = policy.is_staff(u)
    return [(k, label, sec) for k, label, sec, only_staff in _REQUIRED if staff or not only_staff]


def missing_fields(u: UserProfile) -> list[dict]:
    """Was davon fehlt – in der Reihenfolge der Seite."""
    out = []
    for key, label, section in required_fields(u):
        val = getattr(u, key, None)
        empty = val is None or (isinstance(val, str) and not val.strip()) or \
            (isinstance(val, list) and not val)
        if empty:
            out.append({"key": key, "label": label, "section": section})
    return out


def name(u: Optional[UserProfile]) -> Optional[str]:
    """Anzeigename einer bereits geladenen Person (``None`` bleibt ``None``)."""
    return u.display_name if u else None


def names(db: Session, ids: set[int]) -> dict[int, str]:
    """Anzeigenamen zu Personen-``id``s – **eine** Abfrage für alle (Log, Protokoll)."""
    if not ids:
        return {}
    return {u.id: u.display_name
            for u in db.query(UserProfile).filter(UserProfile.id.in_(ids)).all()}


def is_business(u: Optional[UserProfile]) -> bool:
    """**Tritt diese Person als FIRMA auf?** – genau dann, wenn sie einer Firma zugeordnet
    ist. Die Firma ist ein eigener Datensatz (CRM Schritt 1); ohne sie ist die Person
    privat."""
    return u is not None and u.company is not None


def buying_firm(u: Optional[UserProfile]) -> Optional[Any]:
    """►► **Für welche Firma bestellt diese Person?** – ihre Firma, aber nie eine unserer eigenen
    Gesellschaften: wer bei uns angestellt ist und einen Auftrag hat, bestellt privat (eine
    Gesellschaft stellt sich keine Rechnung). ``None`` = privat. ◄◄"""
    return u.company if is_business(u) and not u.company.is_own else None


#: Vor der Person unter der Firma – auf einem Papier in seiner Sprache (``money.addressee``).
ATTENTION = "z. H. "


def billing_name(u: Optional[UserProfile], *, firm: bool = True) -> list[str]:
    """►►► **Wie diese Partei auf einem BELEG steht** – Firma zuerst. ◄◄◄

    ``display_name`` ist bewusst **person-first**, und im ERP ist das richtig. Auf einer
    **Rechnung** ist Schuldner die *Muster AG*, nicht ihr Einkäufer: zurück kommen darum
    **Zeilen** – die Firma (mit Rechtsform, ``sites.legal_name``) und darunter die Person
    als «z. H.». Ohne Firma bleibt die Person – der B2C-Fall, und ebenso, wo der Beleg
    «an die Person» sagt (``firm=False``)."""
    if u is None:
        return []
    person = " ".join(p for p in (u.first_name, u.last_name) if p).strip()
    company = sites.legal_name(u.company) if (firm and is_business(u)) else ""
    if company and person:
        return [company, f"{ATTENTION}{person}"]
    return [company or person or u.display_name]


def name_by_id(db: Session, user_id: Optional[int]) -> Optional[str]:
    """Anzeigename über die **interne** Primärschlüssel-Id (Fremdschlüssel-Spalten
    wie ``created_by``, ``uploaded_by``)."""
    if not user_id:
        return None
    return name(db.query(UserProfile).filter(UserProfile.id == user_id).first())


def by_ids(db: Session, user_ids: Iterable[int]) -> dict[int, UserProfile]:
    """Die Personen zu **internen** Ids (``user_profiles.id``) – eine Abfrage für alle, im Lesedurchgang für alle
    erwarteten."""
    from ..core import reading
    return reading.each("user", "row", user_ids, lambda ids: {
        u.id: u for u in db.query(UserProfile).filter(UserProfile.id.in_(ids))})


#: Personal hat immer eine E-Mail – beim Anlegen, beim Rollenwechsel, beim Vertrag und beim Leeren derselbe Satz.
STAFF_EMAIL = "Personal braucht eine E-Mail, mit ihr meldet es sich an."


def employment_problem(db: Session, user: UserProfile, role: str, company: Optional[int], *,
                       contract: bool) -> Optional[Rejected]:
    """►►► **Personal und wer einen Arbeitsvertrag hat, gehört zu einer UNSERER Gesellschaften.** ◄◄◄

    Die Zuordnung «Firma der Person» ist eine für alle (CRM Schritt 1): ein Kunde zeigt
    auf seine Firma, ein Mitarbeiter auf unsere. **Sie ist zugleich die Gesellschaft der
    Anstellung** (``time_book.company_id``, Inhaber 16.12.2026 – der Vertrag trägt keine):
    Feiertage, Lohn-Sätze und Lohnlauf lesen sie. Für Personal und für jede Person mit Vertrag
    muss sie darum **eigen** sein – auf einem Beleg und einer Lohnabrechnung steht, wer sie
    stellt, und eine Kundenfirma stellt keine. **Und sie braucht eine E-Mail** (``STAFF_EMAIL``).
    ``None`` = in Ordnung; sonst die Abweisung am
    Feld, mit dem Namen der Person. Zweite Form: ``assert_employment``; der Vertrag fragt
    dieselbe Regel (``employment.contract_problem``)."""
    staff = role in policy.STAFF_ROLES
    if not staff and not contract:
        return None
    if not user.email:
        return Invalid(STAFF_EMAIL, field="email")
    name = user.display_name
    why = (f"um als {'Administrator' if role == policy.ADMIN_ROLE else 'Mitarbeiter'} zu "
           f"arbeiten" if staff else "solange sie einen Arbeitsvertrag hat")
    if company is None:
        return Invalid(f"«{name}» braucht eine unserer Gesellschaften als Firma, {why} – auf "
                       f"Beleg und Lohnabrechnung steht, wer sie stellt.",
                       field="company_object_id")
    own = sites.by_object_id(db, company)
    if own is None or not own.is_own or not own.is_active:
        return Invalid(f"«{company}» ist keine unserer Gesellschaften – «{name}» braucht eine, "
                       f"{why}.", field="company_object_id")
    return None


def has_contract(db: Session, user: UserProfile) -> bool:
    """Hat die Person einen Arbeitsvertrag (``time_contracts``, auch einen beendeten)?"""
    from ..models import TimeContract
    return user.object_id is not None and db.query(TimeContract.id).filter(
        TimeContract.person_object_id == user.object_id).first() is not None


def assert_employment(db: Session, user: UserProfile, fields: dict[str, Any]) -> None:
    """Die abweisende Form von ``employment_problem`` für die Stammdaten.

    **Geprüft wird der ÜBERGANG, nicht der Bestand**: wer Personal *wird*, als Personal oder
    mit Vertrag die Firma *wechselt*. Eine bestehende Zeile ohne Gesellschaft bleibt
    bearbeitbar – ihre Lücke meldet der Beleg. Den Wechsel der Gesellschaft einer angestellten
    Person verbietet nichts: von da an rechnet der Lohn mit der neuen, freigegebene
    Abrechnungen bleiben, wie sie sind."""
    role = fields.get("role", user.role)
    if role == user.role and "company_object_id" not in fields:
        return
    company = fields["company_object_id"] if "company_object_id" in fields \
        else user.company_object_id
    problem = employment_problem(db, user, role, company, contract=has_contract(db, user))
    if problem is not None:
        raise problem


def _company_fields(db: Session, fields: dict[str, Any], *, staff: bool) -> None:
    """►►► **Die Firma einer Person: genannt, nicht gesucht.** ◄◄◄

    Eine **genannte** Firma (``new_company`` – UID, sonst Name und Rechtsform) wird erkannt
    oder angelegt (``sites.resolve``) und wird zur gewählten. **Eine Nummer wählt nur das
    Personal**: eine Kundin, die eine beliebige Objektnummer schicken dürfte, könnte sich
    jeder Firma anhängen und deren Namen lesen – die Zuordnung über die UID ist die
    einzige, die sie selbst vornimmt. ``None`` (die Zuordnung lösen) darf jede Person.
    Schreibt in ``fields``."""
    new = fields.pop("new_company", None)
    if new and fields.get("company_object_id") is not None:
        raise Invalid("Entweder eine Firma wählen oder eine neue nennen, nicht beides.", field="new_company")
    if not staff and fields.get("company_object_id") is not None:
        raise Forbidden("Die eigene Firma nennt man über ihre UID – bzw. Firmenname und Rechtsform.")
    if new:
        fields["company_object_id"] = sites.resolve(db, new, allow_own=staff).object_id
    oid = fields.get("company_object_id")
    if oid is not None:
        company = sites.by_object_id(db, oid)
        if company is None or not company.is_active:
            raise Invalid(f"«{oid}» ist keine Firma.", field="company_object_id")


def apply_profile_update(db: Session, user: UserProfile, data, *, staff: bool) -> UserProfile:
    """Profil-Felder schreiben – **EIN** Pfad für beide Oberflächen.

    Denselben Datensatz beschreiben zwei Wege: der ERP-Benutzer-Datensatz (Personal)
    und die Selbstbedienung im Konto (die Person auf ihre eigenen Daten). Das ist so
    gewollt – beides ist derselbe Datensatz, keine zweite Wahrheit. Nur **protokolliert**
    hat es bisher allein der ERP-Weg: eine im Konto geänderte IBAN hinterliess keine
    Spur im Audit-Log, eine im ERP geänderte schon.

    Diese Stelle vereint beides: gleiche Zuweisung, gleiche Protokollierung, egal von
    welcher Oberfläche. Committet NICHT (der Aufrufer entscheidet).

    **Die Anstellungsregel steht hier und nicht im Router** (``assert_employment``): die
    Tür ist nicht der einzige Aufrufer, und zwei Oberflächen schreiben denselben
    Datensatz. **Dasselbe gilt für die Firma** (``_company_fields``)."""
    fields = data.model_dump(exclude_unset=True)
    if "competences" in fields:
        from . import tasks
        tasks.set_competences(db, user, fields.pop("competences"))
    address = fields.pop("new_address", None)
    _company_fields(db, fields, staff=staff)
    assert_employment(db, user, fields)
    if fields.get("phone"):
        fields["phone"] = tidy_phone(user, fields["phone"])
    for key, value in fields.items():
        setattr(user, key, value)
    if address:
        from . import address_book
        db.flush()
        db.expire(user, ["company"])        # die eben gewählte Firma – ein Geschäftskonto gibt es nur mit ihr
        address_book.add(db, user, address)
        db.expire(user, ["addresses"])
    return user


def tidy_phone(user: UserProfile, raw: str) -> str:
    """►►► **Die Telefonnummer so, wie man sie liest** – «+41 79 000 00 00». ◄◄◄

    Dieselbe Schreibweise wie auf der Website und unter jeder Mail (``services/phone``).
    Eine Landesnummer ohne Vorwahl («079 …») bekommt die Vorwahl aus dem Land der ersten
    Anschrift (ohne Anschrift die Schweiz, wie überall: ``address.iso2``); in einem Land
    ohne feste Gruppierung bleibt sie, wie getippt – eine geratene Gruppe wäre schlechter
    als keine."""
    from . import phone
    country = user.addresses[0].country if user.addresses else None
    return phone.tidy(raw, country) or ""


def email_problem(db: Session, user: UserProfile, email: Optional[str]) -> Optional[str]:
    """►►► **Darf diese Person ihre Anmelde-E-Mail auf diese Adresse ändern?** ◄◄◄
    ``None`` = ja, sonst der Grund in einem Satz.

    Gefragt **vor** dem Bestätigungslink (``POST /auth/me/email-check``) und noch einmal,
    wenn die bestätigte Adresse mit dem Token ankommt (``core/auth._sync_user_profile``) –
    dieselbe Regel, damit nie Firebase die neue Adresse hat und das Profil die alte."""
    key = normalize_email(email)
    if not is_email(key):
        return f"«{email}» ist keine E-Mail-Adresse."
    if key == normalize_email(user.email):
        return "Das ist bereits Ihre Anmelde-E-Mail."
    other = by_email(db, key)
    if other is not None and other.id != user.id:
        return f"«{key}» gehört bereits zu einem anderen Konto – bitte melden Sie sich bei uns."
    return None


#: ►►► **Die EINE E-Mail-Regel** – derselbe Ausdruck wie im Formular der Website
#: (``website/src/config/inquiry.mjs`` → ``patterns.email``; ``tests/test_contact`` hält
#: beide gleich). Eine Adresse, die der Browser annimmt, nimmt auch der Server an.
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def is_email(email: Optional[str]) -> bool:
    """Ist das eine E-Mail-Adresse (``EMAIL``, höchstens 160 Zeichen)?"""
    key = normalize_email(email)
    return len(key) <= 160 and EMAIL.match(key) is not None


def normalize_email(email: Optional[str]) -> str:
    """Eine E-Mail-Adresse, wie sie gespeichert und verglichen wird: **klein**, ohne Rand."""
    return (email or "").strip().lower()


def by_object_id(db: Session, object_id: Optional[int]) -> Optional[UserProfile]:
    """Die Person zu einer Objektnummer – oder ``None`` (im Lesedurchgang ``core/reading`` einmal)."""
    if object_id is None:
        return None
    from ..core import reading

    def many(ids: list[int]) -> dict[int, UserProfile]:
        q = db.query(UserProfile).filter(UserProfile.object_id.in_(ids))
        if len(ids) > 1:
            q = q.options(selectinload(UserProfile.company))
        rows = {u.object_id: u for u in q}
        reading.expect("user", (u.id for u in rows.values()))
        return rows

    return reading.one("person", "row", object_id, many)


def get(db: Session, object_id: int) -> UserProfile:
    """Die Person zu einer Objektnummer – sonst ``NotFound``."""
    person = by_object_id(db, object_id)
    if person is None:
        raise NotFound(f"Person «{object_id}» gibt es nicht.")
    return person


def has_admin(db: Session, besides: Optional[UserProfile] = None) -> bool:
    """Gibt es einen Admin (ausser ``besides``)? Die eine Frage für «der erste» und «der letzte»."""
    query = db.query(UserProfile.id).filter(UserProfile.role == policy.ADMIN_ROLE)
    if besides is not None:
        query = query.filter(UserProfile.id != besides.id)
    return query.first() is not None


def by_email(db: Session, email: Optional[str]) -> Optional[UserProfile]:
    """Die Person zu dieser E-Mail – ohne Rücksicht auf Gross-/Kleinschreibung."""
    key = normalize_email(email)
    if not key:
        return None
    return db.query(UserProfile).filter(func.lower(UserProfile.email) == key).first()


#: Was ausser Ziffern in einer getippten Telefonnummer stehen darf, und ab wie vielen Ziffern im Kern sie eine ist.
_PHONE, PHONE_DIGITS = re.compile(r"[0-9\s+/().-]+"), 6


#: Was an einer gespeicherten Nummer nicht gewählt wird: alles ausser Ziffern und die Null von «+41 (0)79».
_NOT_DIAL = r"\(0\)|[^0-9]"


def _digits(phone: str) -> str:
    """Die gewählten Ziffern einer gespeicherten Nummer – leer, wenn es keine Telefonnummer ist."""
    digits = re.sub(_NOT_DIAL, "", phone)
    return digits if len(digits) >= PHONE_DIGITS else ""


def phone_core(q: str) -> str:
    """►► **Die Ziffern einer getippten Telefonnummer ohne führende Nullen** ◄◄ – «079 123 45 67», «0041 79 …» und
    «+41 79 …» treffen dieselbe Nummer. Leer = keine: anderer Text, oder zu kurz («00787» meint eine Objektnummer).
    Spiegel im Browser: ``lib/ident.phoneCore``."""
    core = re.sub(_NOT_DIAL, "", q).lstrip("0") if _PHONE.fullmatch(q) else ""
    return core if len(core) >= PHONE_DIGITS else ""


def _named(q: str):
    """Nummer, Vorname, Nachname oder beides zusammen («Max Muster»)."""
    return lookup.matches(q, UserProfile.object_id, UserProfile.first_name, UserProfile.last_name,
                          func.concat_ws(" ", UserProfile.first_name, UserProfile.last_name))


def matching(q: str):
    """►►► **Wen meint die Eingabe?** – die EINE Bedingung auf ``UserProfile``, ein reiner Filter. ◄◄◄

    Nummer, Name, E-Mail, Firma (Name oder Nummer, B26), Ort einer gültigen Anschrift, Telefon (``phone_core``).
    Gelesen von der Personensuche (``search``) und von den Aufträgen (``orders.listing``)."""
    q = (q or "").strip()
    if not q:
        return true()
    firm = (select(CompanySettings.company_name)
            .where(CompanySettings.object_id == UserProfile.company_object_id)
            .correlate(UserProfile).scalar_subquery())
    town = exists().where(Address.owner_id == UserProfile.id, Address.is_active.is_(True),
                          lookup.holds(Address.city, q)).correlate(UserProfile)
    tests = [_named(q), lookup.matches(q, UserProfile.company_object_id, UserProfile.email, firm), town]
    core = phone_core(q)
    if core:
        tests.append(func.regexp_replace(UserProfile.phone, _NOT_DIAL, "", "g").contains(core))
    return or_(*tests)


def search(db: Session, q: str = "", *, staff: bool = False,
           limit: int = 20) -> list[UserProfile]:
    """►►► **Welche Person ist gemeint?** – die EINE Personensuche. ◄◄◄

    Wer sie trifft, sagt ``matching``: wer «Muster» oder die Nummer der Muster AG tippt, findet ihre Personen – in
    jedem Feld, das nach Personen fragt (Gegenpartei, Halter, Empfänger). **Treffer im Namen stehen zuerst**, sonst
    verdrängten neun Personen in Wil den Wilhelm. **Ohne Rollenfilter**; ``staff`` engt auf das Personal ein (die
    Empfänger einer internen Nachricht).
    """
    query = db.query(UserProfile).filter(UserProfile.object_id.isnot(None), matching(q))
    if staff:
        query = query.filter(UserProfile.role.in_(policy.STAFF_ROLES))
    if (q or "").strip():
        query = query.order_by(case((_named(q), 0), else_=1))
    return query.order_by(UserProfile.object_id.desc()).limit(limit).all()


def twin_question(db: Session, *, first: str, last: str, email: str, phone: str) -> Optional[str]:
    """►► **Gibt es diese Person schon?** ◄◄ – gleicher Name oder gleiches Telefon: die Rückfrage, sonst ``None``. Haben
    beide eine E-Mail, fragt niemand: dort ist die Adresse der Schlüssel. (Bauart ``payments.twin_question``.)"""
    same = [and_(func.lower(func.trim(UserProfile.first_name)) == first.lower(),
                 func.lower(func.trim(UserProfile.last_name)) == last.lower())]
    if _digits(phone):
        same.append(func.regexp_replace(UserProfile.phone, _NOT_DIAL, "", "g") == _digits(phone))
    query = db.query(UserProfile).filter(or_(*same))
    if email:
        query = query.filter(UserProfile.email.is_(None))
    found = query.order_by(UserProfile.object_id.desc()).limit(3).all()
    if not found:
        return None
    who = joined([", ".join([str(u.object_id), u.display_name, *(a.city for a in u.addresses[:1] if a.city)]) for u in found])
    return f"Vielleicht gibt es sie schon: {who}. Trotzdem neu anlegen?"


def _assert_new(db: Session, first: str, last: str, email: str) -> None:
    """Was eine neue Person mindestens hat: Vor- und Nachnamen; eine E-Mail, wenn genannt, richtig und frei."""
    missing = [label for label, v in (("Vorname", first), ("Nachname", last)) if not v]
    if missing:
        raise Invalid(f"Für eine neue Person fehlt: {', '.join(missing)}.")
    if email and not is_email(email):
        raise Invalid(f"«{email}» ist keine E-Mail-Adresse.", field="email")
    taken = by_email(db, email)
    if taken is not None:
        raise Conflict(f"«{email}» gehört bereits {taken.object_id} {taken.display_name}.", field="email")


def create_person(db: Session, data, actor: UserProfile) -> UserProfile:
    """►►► **Eine Person anlegen** – ohne dass sie sich je angemeldet hat. ◄◄◄

    Minimum: Vorname, Nachname, Rolle und **eine E-Mail – oder ein Telefon oder eine Anschrift**; dazu, was man schon
    weiss (Sprache, Geburtsdatum, die Firma – gewählt oder genannt, ``_company_fields``). Die Objektnummer entsteht
    **sofort**; ein Anmeldekonto nicht – es entsteht bei der ersten Anmeldung, die über die bestätigte E-Mail
    genau diesen Datensatz übernimmt (``core/auth._resolve_user``). So geht beim Anlegen nichts
    nach aussen. Die E-Mail ist klein geschrieben und einmalig; wo sie fehlt, schützt sie nicht vor einer
    Dublette – dann fragt ``twin_question`` nach (409 ``ask``, ausser mit ``sure``). Personal-Rollen vergibt nur ein
    Admin – wie an jeder anderen Stelle – und nur mit E-Mail (``employment_problem``)."""
    fields = data.model_dump(exclude_unset=True)
    first = (fields.pop("first_name", "") or "").strip()
    last = (fields.pop("last_name", "") or "").strip()
    email = normalize_email(fields.pop("email", ""))
    role = fields.pop("role", "user") or "user"
    if role in policy.STAFF_ROLES:
        policy.require(actor, "person.staff")
    _assert_new(db, first, last, email)
    probe = UserProfile(first_name=first, last_name=last, email=email or None, role="user")
    _company_fields(db, fields, staff=True)
    assert_employment(db, probe, {"role": role, **fields})
    phone = tel.tidy(fields.get("phone") or "") or ""
    if not (email or _digits(phone) or fields.get("addresses")):
        raise Invalid("Ohne E-Mail braucht es ein Telefon oder eine Anschrift.", field="phone")
    ask = None if fields.get("sure") else twin_question(db, first=first, last=last, email=email, phone=phone)
    if ask:
        raise Conflict(ask, code="ask", field="sure")
    # **Was man schon weiss, kommt gleich mit** (Telefon, Sprache, Geburtsdatum) – durch
    # dieselben Stellen wie jede neue Person (``ensure``: Telefon international).
    user = ensure(db, email, phone=phone, role=role, first=first, last=last,
                  language=fields.get("language"), without_email=not email)
    user.company_object_id = fields.get("company_object_id")
    user.date_of_birth = fields.get("date_of_birth")
    db.flush()
    from . import address_book
    for entry in fields.get("addresses") or []:      # dieselbe Stelle wie das Adressbuch
        address_book.add(db, user, entry)
    return user


#: ►►► **Die Anmelde-Kennung (``firebase_uid``) hat zwei Formen** – erklärt an dieser Stelle:
#: die **UID aus Firebase** (wer sich angemeldet hat, ``core/auth``) und ``mail:<adresse>``
#: (``contact_uid``; ohne E-Mail ``mail:<Objektnummer>``) für jede Person **ohne Anmeldekonto**
#: (vom Personal angelegt, Mail, Anfrage, Newsletter).
#: Meldet er sich später mit dieser – bestätigten – Adresse an, übernimmt er genau diesen
#: Datensatz (``core/auth._resolve_user``).
def contact_uid(email: Optional[str], object_id: Optional[int] = None) -> str:
    return f"mail:{normalize_email(email) or object_id}"[:128]


def has_login(user: UserProfile) -> bool:
    """Hat sich diese Person schon einmal angemeldet? Sonst trägt sie nur ``mail:<adresse>``."""
    return not user.firebase_uid.startswith("mail:")


def contact_email_problem(db: Session, user: UserProfile, email: Optional[str]) -> Optional[str]:
    """►► **Darf das ERP die E-Mail dieser Person ändern?** ``None`` = ja. ◄◄ Nur ohne Anmeldekonto: wer sich schon
    angemeldet hat, ändert sie selbst im Konto (bestätigt über einen Link an die neue Adresse) – sonst öffnete eine
    vertippte oder fremde Adresse jemandem sein Konto. Die Adresse muss frei sein. **Leeren** geht auch (nie bei
    Personal): so kommt eine Adresse von der doppelten Person weg und lässt sich an der richtigen eintragen. Wer darf,
    sagt ``email_rule``."""
    if has_login(user):
        return ("Diese Person hat sich schon angemeldet – ihre E-Mail ändert sie selbst im Konto, unter «Sicherheit».")
    key = normalize_email(email)
    if not key:
        if not user.email:
            return "Bitte eine E-Mail eingeben."
        return STAFF_EMAIL if policy.is_staff(user) or has_contract(db, user) else None
    if not is_email(key):
        return f"«{email}» ist keine E-Mail-Adresse."
    if key == normalize_email(user.email):
        return "Das ist bereits die E-Mail dieser Person."
    other = by_email(db, key) or db.query(UserProfile).filter(UserProfile.firebase_uid == contact_uid(key)).first()
    if other is not None:
        said = f"«{key}» gehört bereits zu {other.object_id:09d} {other.display_name}."
        return said if contact_email_problem(db, other, "") else (      # nur, wenn sie sich dort leeren lässt
            f"{said} Ist es dieselbe Person, leert der Admin die E-Mail dort. Danach lässt sie sich hier eintragen.")
    return None


def email_rule(user: UserProfile) -> str:
    """Welche Regel (``policy.RULES``) für die E-Mail dieses Kontakts gilt: die erste trägt das Personal ein, eine
    vorhandene ändert oder leert nur der Admin."""
    return "person.email" if user.email or policy.is_staff(user) else "person.edit"


def assert_contact_email(db: Session, user: UserProfile, email: Optional[str]) -> str:
    problem = contact_email_problem(db, user, email)
    if problem:
        raise Conflict(problem, code="login", field="email") if has_login(user) else Invalid(problem, field="email")
    return normalize_email(email)


def change_contact_email(db: Session, user: UserProfile, email: Optional[str]) -> None:
    """►►► **Die E-Mail eines Kontakts eintragen, berichtigen oder leeren** (vertippt, gewechselt) – Adresse und
    Kennung ``mail:<adresse>``
    zusammen, sonst fände die erste Anmeldung ihren Datensatz nicht. ◄◄◄ Eine Newsletter-Anmeldung galt der alten
    Adresse: sie endet, die neue hat niemand bestätigt."""
    from . import newsletter
    key, before = assert_contact_email(db, user, email), user.email
    user.email, user.firebase_uid = key or None, contact_uid(key, user.object_id)
    db.flush()
    if before:
        newsletter.set_state(db, user.object_id, False, "erp")


def split_name(name: str) -> Optional[tuple[str, str]]:
    """Vor- und Nachname aus einem Namen («Muster, Lea» ist «Nachname, Vorname» – das
    Komma dreht). Sonst: das erste Wort ist der Vorname. ``None`` = kein Name."""
    raw = re.sub(r"\s+", " ", (name or "").replace('"', "")).strip()
    if "," in raw:
        last, _, first = raw.partition(",")
        raw = f"{first.strip()} {last.strip()}".strip()
    parts = raw.split(" ") if raw else []
    return (parts[0][:100], " ".join(parts[1:])[:100]) if parts else None


def ensure(db: Session, email: str, name: str = "", phone: str = "", *,
           uid: Optional[str] = None, role: str = "user", first: Optional[str] = None,
           last: Optional[str] = None, photo_url: Optional[str] = None,
           language: Optional[str] = None, without_email: bool = False) -> UserProfile:
    """►►► **Die Person zu dieser E-Mail – angelegt, wenn es sie nicht gibt.** ◄◄◄ Die EINE
    Stelle, an der eine Person entsteht (Anmeldung, Personal, Mail, Anfrage, Newsletter).

    Eine gefundene Person bleibt, wie sie ist – auch ihr Telefon und ihre Sprache: was jemand in
    ein öffentliches Formular tippt, schreibt nie in einen bestehenden Datensatz. Eine neue Person
    bekommt die Sprache der Seite, von der sie kam (``language``). Ohne ``uid``
    ist es ein Kontakt (``contact_uid``); ohne Namen heisst ein Kontakt wie der Anfang
    seiner Adresse. **Eine leere Adresse ist ein Fehler** – ausser mit ``without_email``: das darf nur
    ``create_person``, wo ein Mensch die Person mit Namen anlegt. Committet nicht."""
    from .objects import next_object_id
    key = normalize_email(email)
    if not key and not without_email:
        raise Invalid("Ohne E-Mail lässt sich hier keine Person anlegen.", field="email")
    found = by_email(db, key) if key else None
    if found is not None and found.object_id:
        return found
    if first is None and last is None:
        fallback = (key.split("@")[0], "") if uid is None else (None, None)
        first, last = split_name(name) or fallback
    number = next_object_id(db, "user")
    user = UserProfile(firebase_uid=uid or contact_uid(key, number), email=key or None, role=role,
                       first_name=(first or "")[:100] or None,
                       last_name=(last or "")[:100] or None,
                       phone=(tel.tidy(phone) or "")[:50] or None, photo_url=photo_url,
                       object_id=number, language=language or "de")
    db.add(user)
    db.flush()
    return user
