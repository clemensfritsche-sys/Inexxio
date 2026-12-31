"""►►► **Wer darf was – EINE Stelle** (Änderungsakte U5). ◄◄◄

Jede Handlung, die nicht jedes Personal darf, steht hier **einmal**: wer sie darf, und der Satz,
der sagt, warum nicht. Dienste fragen nur noch hier – ``may`` (Auskunft, z. B. für einen Knopf)
oder ``require`` (Tor: wirft ``Forbidden`` mit dem Satz). Zwei Formen einer Regel, nie zwei
Regeln. Ein Wächter (``tests/test_policy.py``) verbietet Rollenvergleiche ausserhalb.

**Drei Arten von Regeln**

* ``STAFF`` – jedes Personal (Admin, Mitarbeitende).
* ``ADMIN`` – nur der Admin.
* ``SELF`` – die Person selbst (``owner`` = ihre Objektnummer) und der Admin.
* ``OWN`` – die Person selbst **in jeder Rolle** und der Admin: was ihr bleibt, wenn sie nicht mehr
  Personal ist (Lohnpapiere und -angaben nach dem Austritt, OR 330a/OR 328b, d3_recht §9.4).

Eine Regel kann dazu eine **Fähigkeit** verlangen (``skill``, ``domain/competences``): dann darf es
Personal, das sie hat (``competences``), und der Admin immer – z. B. eine Fassung freigeben (R23).

Die Rolle ist der Zugang (``ROLES``); ins ERP darf ``STAFF_ROLES``. Wer handelt, ist eine Person
(``role``, ``object_id``) – oder niemand (``None``: das System, z. B. der Takt). Das System ist
**innen** (``inside``), aber es hat keine Rechte einer Person.
"""

from dataclasses import dataclass
from typing import Any, Optional

from .competences import BUERO, RELEASE
from .errors import Forbidden

ADMIN_ROLE, EMPLOYEE_ROLE, USER_ROLE = "admin", "employee", "user"
ROLES = (ADMIN_ROLE, EMPLOYEE_ROLE, USER_ROLE)
#: Wer ins ERP darf – im Frontend gespiegelt (``lib/record-status.isStaff``).
STAFF_ROLES = (ADMIN_ROLE, EMPLOYEE_ROLE)

#: ►► **So viele Tage gilt eine Anmeldung** – gezählt in Kalendertagen (Europe/Zurich): sie endet immer um
#: Mitternacht, nie mitten in der Arbeit (``core/auth``). Der Zugang von Claude hat seine eigene Laufzeit. ◄◄
LOGIN_DAYS, LOGIN_DAYS_ADMIN = 90, 7

STAFF, ADMIN, SELF, OWN = "staff", "admin", "self", "own"


@dataclass(frozen=True)
class Rule:
    who: str
    why: str
    #: Die Fähigkeit, die es dazu braucht (``domain/competences``) – der Admin braucht sie nie.
    skill: Optional[str] = None


#: ►►► **Die Regeltabelle.** Handlung → wer darf, und der Satz, wenn nicht. ◄◄◄
RULES: dict[str, Rule] = {
    # Die Türen der Routen (``core/auth.require_employee`` · ``require_admin``)
    "erp": Rule(STAFF, "Dafür fehlt Ihnen die Berechtigung."),
    "admin": Rule(ADMIN, "Das darf nur der Admin."),
    # Personen und Firmen
    "person.edit": Rule(STAFF, "Personen ändern nur Mitarbeitende."),
    "person.staff": Rule(ADMIN, "Rollen und die Angaben von Mitarbeitenden ändert nur der Admin."),
    "company.own": Rule(ADMIN, "Unsere eigenen Gesellschaften pflegt nur der Admin."),
    "company.legal": Rule(ADMIN, "Rechtstexte setzt nur der Admin."),
    "mailbox.connect": Rule(ADMIN, "Ein Postfach verbindet oder trennt nur der Admin."),
    # Geld (Neubau E2): Perioden schliessen (R66)
    "money.period": Rule(ADMIN, "Perioden schliesst nur der Admin."),
    # E5b-1: der Kurs je Währung und Monat (ESTV-Monatsmittel) – eine Zahl, die jede Buchung in Fremdwährung trägt.
    "money.rate": Rule(ADMIN, "Kurse trägt nur der Admin ein."),
    # Geld (Neubau E3): Zahlung erfassen, Rest ausbuchen, Überzahlung behalten, gegenbuchen
    "money.payment": Rule(STAFF, f"Geld erfasst und bucht aus, wer «{BUERO}» kann – oder der Admin.",
                          skill=BUERO),
    # Papiere, die Geld fordern oder mindern (Inhaber 22.12.2026, G9): Offerte, jede Rechnung, Gutschrift, Storno,
    # Mahnung. Sehen und Positionen erfassen darf jedes Personal.
    "money.issue": Rule(STAFF, f"Offerten, Rechnungen, Gutschriften und Mahnungen stellt, wer «{BUERO}» kann – oder "
                               "der Admin.", skill=BUERO),
    # Rückruf (U137): dass ein Kunde informiert ist, hält fest, wer mit ihm redet
    "recall.inform": Rule(STAFF, f"Dass ein Kunde informiert ist, hält fest, wer «{BUERO}» kann – oder der Admin.", skill=BUERO),
    "recall.clear": Rule(STAFF, f"Noch nicht jeder, der etwas davon hat, ist informiert. Den Rückruf beendet nur, wer «{BUERO}» kann – oder der Admin.", skill=BUERO),
    # Zeiterfassung
    "time.see": Rule(SELF, "Die Zeiterfassung führt nur die Person selbst oder der Admin."),
    "time.contract": Rule(ADMIN, "Verträge pflegt nur der Admin."),
    "time.booking": Rule(ADMIN, "Buchungen macht nur der Admin."),
    "time.late": Rule(ADMIN, "Nach 7 Tagen trägt nur noch die Administration nach, bis zur Lohnabrechnung."),
    "time.company": Rule(ADMIN, "Feiertage und Regeln der Gesellschaft pflegt nur der Admin."),
    "pay.see": Rule(OWN, "Die Personalangaben sieht nur die Person selbst oder der Admin."),
    "pay.admin": Rule(ADMIN, "Lohnangaben bestätigt und pflegt nur der Admin."),
    # Der Zugang einer Person: Passkeys, Verbindungen mit Claude, überall abmelden (``routers/access``)
    "person.access": Rule(SELF, "Den Zugang einer Person sieht und ändert nur sie selbst oder der Admin."),
    "mail.dismiss": Rule(ADMIN, "Eine Mail des Hauses nimmt nur der Admin aus dem ERP."),
    "mail.rest": Rule(ADMIN, "Die übrigen Mails eines Postfachs der Gesellschaft sieht nur der Admin."),
    # Die E-Mail eines Kontakts, der sich noch nie angemeldet hat (``people.email_rule``: die erste trägt das Personal ein)
    "person.email": Rule(ADMIN, "Eine vorhandene E-Mail ändert nur der Admin."),
    # Privates: Gespräche, Handgriffe aus dem eigenen Claude, private Dokumentteile
    "private": Rule(SELF, "Das sieht nur die Person selbst und der Admin."),
    # Das Schloss an Dokument und Nachricht (``services/viewers``): wer es angelegt hat, und der Admin
    "lock": Rule(SELF, "Das Schloss ändert nur, wer es angelegt hat, und der Admin."),
    # Eine Notiz zurücknehmen (``services/communication.retract``): wer sie schrieb, und der Admin
    "note.retract": Rule(SELF, "Eine Notiz nimmt nur zurück, wer sie geschrieben hat, und der Admin."),
    # Überblick, den nur der Admin braucht
    "overview": Rule(ADMIN, "Diesen Überblick hat nur der Admin."),
    # E14: was ein Auftrag kostet und bringt, Anlagen und Abschreibung, das Ergebnis der Firma
    "costs": Rule(ADMIN, "Kosten, Marge und Anlagen sieht nur der Admin."),
    # Buchhaltung 2a: Kontostand und jede Zeile der Bank – darunter die Löhne. Einlesen darf, wer Zahlungen erfasst.
    "bank": Rule(ADMIN, "Die Bank sieht nur der Admin."),
    # Konten bei Anbietern (U117): die Liste nennt auch das schwächste.
    "logins": Rule(ADMIN, "Die Konten bei Anbietern sieht und pflegt nur der Admin."),
    # Der Kern (Neubau): eine Fassung einer Vorlage freigeben (R23) – wer «Konstruieren» kann
    "version.release": Rule(STAFF, f"Eine Fassung gibt frei, wer «{RELEASE}» kann – oder der Admin.",
                            skill=RELEASE),
}


@dataclass(frozen=True)
class SelfOnly:
    """Was nur die Person selbst kann – und der Satz, warum (kein Recht, eine Tatsache)."""
    why: str


_REC = "/api/v1/erp/records/{object_id}"

#: ►►► **Eine private Route** – sie liest oder schreibt, was nur die Person und der Admin sehen
#: (Personalangaben, Zeit und Anstellung, Lohn-Sätze). Die Route trägt die Marke
#: (``openapi_extra=PRIVATE_ROUTE``); gelesen wird sie an EINER Stelle (``handgriff.Operation.private``). ◄◄◄
PRIVATE_ROUTE: dict[str, Any] = {"x-private": True}


#: ►►► **ERP ist Master – was eine Person ausserhalb des ERP an sich selbst sieht oder tut.** ◄◄◄
#: Jede Route der Selbstbedienung (``/api/v1/auth/…``, angemeldet) → ihr Gegenstück am
#: ERP-Datensatz («METHODE /pfad»; mehrere als Tupel) – oder ``SelfOnly`` mit dem Grund. Der Wächter
#: ``tests/test_erp_master.py`` verlangt für jede solche Route einen Eintrag und dass jedes
#: Gegenstück eine echte Route ist. Die ganze Prüfung: ``docs/history/2026-11-11-erp-master-pruefung.md``.
SELF_SERVICE: dict[str, Any] = {
    "GET /api/v1/auth/me": f"GET {_REC}",
    "PATCH /api/v1/auth/me": f"PATCH {_REC}",
    "POST /api/v1/auth/me/email-check": SelfOnly(
        "Die Anmelde-E-Mail wechselt erst mit dem Klick auf den Link an die neue Adresse – nur die "
        "Person kann zeigen, dass sie ihr gehört. Das ERP zeigt die Adresse am Datensatz; hat sie sich noch "
        "nie angemeldet, ändert sie dort der Admin (POST …/email)."),
    "POST /api/v1/auth/me/addresses": f"POST {_REC}/addresses",
    "PATCH /api/v1/auth/me/addresses/{address_id}": f"PATCH {_REC}/addresses/{{address_id}}",
    "DELETE /api/v1/auth/me/addresses/{address_id}": f"DELETE {_REC}/addresses/{{address_id}}",
    "GET /api/v1/auth/me/staff-facts": f"GET {_REC}/staff-facts",
    "POST /api/v1/auth/me/staff-facts": f"POST {_REC}/staff-facts",
    "GET /api/v1/auth/me/pay": f"GET {_REC}/pay",
    "GET /api/v1/auth/me/newsletter": "GET /api/v1/erp/newsletter/{object_id}",
    # Anmelden ist eine Einwilligung: das ERP bittet darum (invite) oder meldet ab.
    "PUT /api/v1/auth/me/newsletter": ("POST /api/v1/erp/newsletter/{object_id}/invite",
                                       "POST /api/v1/erp/newsletter/{object_id}/unsubscribe"),
    "POST /api/v1/auth/me/sign-out": f"POST {_REC}/sign-out",
    "GET /api/v1/auth/passkeys": f"GET {_REC}/passkeys",
    "DELETE /api/v1/auth/passkeys/{passkey_id}": f"DELETE {_REC}/passkeys/{{passkey_id}}",
    "POST /api/v1/auth/passkeys/register/options": SelfOnly(
        "Einen Passkey richtet die Person auf ihrem eigenen Gerät ein – der Schlüssel verlässt es nie."),
    "POST /api/v1/auth/passkeys/register/verify": SelfOnly(
        "Einen Passkey richtet die Person auf ihrem eigenen Gerät ein – der Schlüssel verlässt es nie."),
    "POST /api/v1/auth/me/documents/{object_id}/sign": SelfOnly(
        "Unterschreiben kann nur die Person selbst – mit ihrem eigenen Zug, auf ihrem Block."),
    "GET /api/v1/auth/me/signature": SelfOnly(
        "Die Unterschrift hinterlegt, ersetzt und entfernt nur die Person selbst – niemand sonst "
        "soll mit ihr unterschreiben können. Ein Papier trägt ohnehin seine eigene Kopie."),
    "PUT /api/v1/auth/me/signature": SelfOnly(
        "Die Unterschrift hinterlegt, ersetzt und entfernt nur die Person selbst – niemand sonst "
        "soll mit ihr unterschreiben können. Ein Papier trägt ohnehin seine eigene Kopie."),
    "DELETE /api/v1/auth/me/signature": SelfOnly(
        "Die Unterschrift hinterlegt, ersetzt und entfernt nur die Person selbst – niemand sonst "
        "soll mit ihr unterschreiben können. Ein Papier trägt ohnehin seine eigene Kopie."),
}


def is_staff(who: Any) -> bool:
    """Gehört ``who`` zum Personal?"""
    return who is not None and getattr(who, "role", None) in STAFF_ROLES


def is_admin(who: Any) -> bool:
    return who is not None and getattr(who, "role", None) == ADMIN_ROLE


def login_days(who: Any) -> int:
    """So viele Tage gilt eine Anmeldung von ``who``."""
    return LOGIN_DAYS_ADMIN if is_admin(who) else LOGIN_DAYS


def inside(who: Any) -> bool:
    """Innen: das System (``None``) oder Personal – im Gegensatz zu einer Partei von aussen."""
    return who is None or is_staff(who)


def may(who: Any, action: str, owner: Optional[int] = None) -> bool:
    """►► **Darf ``who`` das?** – die Auskunft. ``owner`` = wessen Sache (bei ``SELF``). ◄◄"""
    rule = RULES[action]
    if rule.who == OWN and who is not None and owner is not None \
            and getattr(who, "object_id", None) == owner:
        return True                                  # auch nach dem Austritt (Rolle ``user``)
    if not is_staff(who):
        return False
    if is_admin(who):
        return True
    if rule.skill is not None and rule.skill not in (getattr(who, "competences", None) or ()):
        return False
    if rule.who == STAFF:
        return True
    if rule.who in (SELF, OWN):
        return owner is not None and getattr(who, "object_id", None) == owner
    return False


def problem(who: Any, action: str, owner: Optional[int] = None) -> Optional[str]:
    """Der Satz, warum nicht – oder ``None``."""
    return None if may(who, action, owner) else RULES[action].why


def require(who: Any, action: str, owner: Optional[int] = None) -> None:
    """►► **Das Tor** – wirft ``Forbidden`` mit dem Satz der Regel. ◄◄"""
    why = problem(who, action, owner)
    if why is not None:
        raise Forbidden(why)
