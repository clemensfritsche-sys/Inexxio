"""►►► **Kommunikation – alles ist eine Nachricht** (CRM Schritt 2). ◄◄◄

Drei Regeln, eine Logik, keine Sonderfälle:

1. **Alles ist eine Nachricht.** E-Mail, Anruf, Notiz, interne Frage, Rundmail,
   Erinnerung und «erledigt ohne Antwort» sind dasselbe Objekt – sie unterscheiden sich
   allein darin, welche Angaben gesetzt sind (Kanal · An/Cc/Bcc · Betrifft · Zeitpunkt ·
   Betreff). Kein Typfeld und keine Fallunterscheidung nach der Art.
2. **Der Verlauf einer Person** = jede Nachricht, an der sie beteiligt ist (Absender,
   An, Cc, Bcc, Betrifft), chronologisch. Der Verlauf einer **Firma** ist der ihrer
   Personen – sie spiegelt, sie schreibt nicht.
3. **Offen** = eine Nachricht **an uns**, deren Zeitpunkt erreicht ist und die noch
   keine **spätere Nachricht von uns mit demselben Betreff** (``topic``) erreicht hat,
   an der ihr Absender beteiligt ist. **Überfällig** nach ``OVERDUE_AFTER``, rund um die
   Uhr, intern wie extern gleich.

**Das Anliegen ist der Betreff – wie bei E-Mail.** Es gibt kein «Antwort auf»: was
denselben Betreff trägt (ohne «Re:», «AW:», «Fwd:» …), gehört zusammen, und eine Antwort
erledigt **alle** offenen Nachrichten dieses Betreffs. «Erledigt ohne Antwort» ist eine
stille interne Nachricht mit demselben Betreff – dieselbe Regel, kein Sonderfall.

**Ein Kanal ist ein Katalogeintrag, kein Datensatz**: ein neuer Kanal ist eine Zeile
hier. Postfächer haben eine **Form** statt einer Zeile: jede **eigene Gesellschaft** hat
eines (``c<Objektnummer>``, seine Adresse ist ihre Kontakt-E-Mail – dieselbe, die die
Website je Besucherland zeigt), und **jede Person im ERP** kann ihr eigenes verbinden (``u<Objektnummer>``, seine
Adresse ist ihre E-Mail). Ist das Haus an einer Mail beteiligt, sehen sie alle; sonst nur, an wen sie ging.
Zwei Eigenschaften tragen die ganze Unterscheidung:

* ``outside`` – verlässt die Nachricht das Haus? (Intern: nie.)
* ``live`` – beantwortet sich das Gespräch selbst? Ein Anruf ist ein Gespräch, beide
  waren dabei; danach wartet niemand auf eine Antwort. Wer zurückrufen muss, setzt eine
  Erinnerung – ebenfalls eine Nachricht.
* ``asks`` – kann eine Nachricht auf diesem Kanal auf eine Antwort warten? Eine **Notiz**
  nie: sie hält Wissen an einem Datensatz fest (``about`` = jeder Datensatz) und ist keine
  Bitte – nie offen, nie hinaus.
"""

import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

#: Ab wann eine offene Nachricht als überfällig gilt – rund um die Uhr.
OVERDUE_AFTER = timedelta(hours=2)

#: ►►► **Die drei Versandarten einer E-Mail** – eine Eigenschaft der Angaben, kein Typ. ◄◄◄
#:
#: * ``mail`` – wie gewohnt: wer im An und Cc steht, sieht einander; Bcc bleibt Bcc.
#: * ``circular`` (Rundschreiben) – Information an mehrere: **jede Person bekommt ihre
#:   eigene Mail** mit Anrede, im «An» nur sie. Keine Einwilligung nötig – es ist keine
#:   Werbung.
#: * ``newsletter`` – Werbung: ebenso einzeln, aber **nur an Angemeldete** und mit
#:   Abmeldelink (``services/newsletter``).
#:
#: Rundschreiben und Newsletter sind **je Empfänger eine Nachricht** (``group_id`` zeigt
#: auf die erste): so steht im Verlauf jeder Person, was hinausging – Wort für Wort, samt
#: Anrede –, und ihre Antwort ist ein Anliegen bei ihr, wie bei jeder Mail.
DELIVERIES = {"mail": "Mail", "circular": "Rundschreiben", "newsletter": "Newsletter"}


def delivery_of(group_id: Optional[int], newsletter: bool) -> str:
    """Die Versandart einer Nachricht – abgeleitet aus ihren Angaben."""
    return "newsletter" if newsletter else "circular" if group_id else "mail"


#: Das Wort der Anrede – im Rundschreiben und in der Eingabe einer Mail (``lib/vocab.GREETING``).
GREETING = "Guten Tag"


def greeting(name: str) -> str:
    """Die Anrede eines Rundschreibens – dieselbe wie in der Eingangsbestätigung."""
    return f"{GREETING} {name}"


#: Die Rollen eines Beteiligten. ``about`` («betrifft») macht eine Nachricht im Verlauf
#: einer Person sichtbar, an der sie weder schreibt noch liest – die Notiz über sie, die
#: interne Frage zu ihr.
ROLES = ("to", "cc", "bcc", "about")


@dataclass(frozen=True)
class Channel:
    key: str
    label: str
    #: ``email`` · ``phone`` · ``internal`` – bestimmt allein das Symbol.
    kind: str
    address: Optional[str]
    outside: bool
    live: bool
    #: Wartet eine Nachricht hier je auf eine Antwort? (Notiz: nie.)
    asks: bool = True


#: Die Notiz – Wissen an einem Datensatz, keine Bitte (``docs/konzept/lernende-firma.md`` §4.2).
NOTE = "note"
#: Die interne Nachricht – an Mitarbeitende; **ohne Empfänger, mit Text, ist sie eine Notiz**
#: (``services/communication.write``); ohne Text «Erledigt ohne Antwort».
INTERN = "intern"

CHANNELS: dict[str, Channel] = {
    c.key: c for c in (
        Channel("phone", "Telefon", "phone", None, outside=True, live=True),
        Channel(INTERN, "Intern", "internal", None, outside=False, live=False),
        Channel(NOTE, "Notiz", "note", None, outside=False, live=False, asks=False),
    )
}


def is_note(channel_key: str, body: str, *recipients: object) -> bool:
    """**Ist es eine Notiz?** – der Kanal «Notiz», oder intern mit Text an niemanden. EINE Regel für die
    Eingabe (``communication.create``: sie braucht keinen Betreff) und das Speichern (``write``)."""
    return channel_key == NOTE or (channel_key == INTERN and bool(body.strip()) and not any(recipients))


def quiet(key: str) -> bool:
    """**Wartet auf diesem Kanal nie jemand?** – ein Gespräch (``live``) beantwortet sich
    selbst, eine Notiz (``asks`` aus) bittet um nichts."""
    c = channel(key)
    return c.live or not c.asks

#: Ein **Postfach** ist ein Kanal einer festen Form – kein Katalogeintrag je Gesellschaft:
#: die Form ist die Regel. ``c`` = eigene Gesellschaft, ``u`` = eine Person im ERP.
COMPANY_PREFIX, PERSON_PREFIX = "c", "u"


def company(object_id: int) -> str:
    return f"{COMPANY_PREFIX}{object_id}"


def person(object_id: int) -> str:
    return f"{PERSON_PREFIX}{object_id}"


def _number(key: str, prefix: str) -> Optional[int]:
    rest = key[len(prefix):] if key.startswith(prefix) else ""
    return int(rest) if rest.isdigit() else None


def company_of(key: str) -> Optional[int]:
    """Die Gesellschaft hinter einem Unternehmens-Postfach – sonst ``None``."""
    return _number(key, COMPANY_PREFIX)


def person_of(key: str) -> Optional[int]:
    """Die Person hinter einem persönlichen Postfach – sonst ``None``."""
    return _number(key, PERSON_PREFIX)


def channel(key: str) -> Channel:
    """Der Kanal zu einem Schlüssel – ein unbekannter ist ein Fehler, kein Rückfall."""
    if key in CHANNELS:
        return CHANNELS[key]
    if company_of(key) is not None:
        return Channel(key, "Unternehmen", "email", None, outside=True, live=False)
    if person_of(key) is not None:
        return Channel(key, "Persönlich", "email", None, outside=True, live=False)
    raise ValueError(f"Kanal «{key}» gibt es nicht.")


def is_mail(key: str) -> bool:
    """Geht dieser Kanal über ein Postfach? (das einer eigenen Gesellschaft oder ein persönliches)"""
    return company_of(key) is not None or person_of(key) is not None


#: Vorsilben einer Antwort oder Weiterleitung – sie ändern das Anliegen nicht.
#: Als Muster ohne Schalter – die Oberfläche liest dasselbe (``lib/vocab.REPLY_PREFIX``, ``i``).
REPLY_PREFIX = r"^\s*((re|aw|antw|fw|fwd|wg|sv|vs|tr)\s*(\[\d+\])?\s*:\s*)+"
_PREFIX = re.compile(REPLY_PREFIX, re.I)


def topic(subject: Optional[str]) -> str:
    """**Das Anliegen einer Nachricht** – ihr Betreff ohne «Re:», «AW:», «Fwd:» und
    ohne Unterschied in Gross-/Kleinschreibung und Leerraum. Jede neue Nachricht hat einen
    (``communication.create``); ohne Betreff (Altbestand, eine Mail ohne Betreffzeile):
    ``""`` – auch das ist ein Anliegen, und es gilt dieselbe Regel."""
    return re.sub(r"\s+", " ", _PREFIX.sub("", subject or "")).strip().casefold()


def is_reply(subject: Optional[str]) -> bool:
    """Trägt der Betreff eine Vorsilbe («Re:», «AW:», «Fwd:»)?"""
    return _PREFIX.match(subject or "") is not None


def subject_line(raw: Optional[str]) -> Optional[str]:
    """**Ein Betreff ist eine Zeile** – Umbrüche und Leerraum werden ein Leerzeichen, gekappt
    auf die Spalte (255). In einem Mail-Kopf brächte ein Umbruch den Versand zu Fall."""
    return " ".join((raw or "").split())[:255] or None


#: Der Betreff einer Mail, die ohne einen kam – auch sie ist ein Anliegen, und eine Antwort
#: muss es erledigen können (``reply_subject``).
NO_SUBJECT = "(ohne Betreff)"


def title(subject: Optional[str]) -> str:
    """Wie das Anliegen dasteht – der Betreff ohne Vorsilben, Schreibweise wie gesendet."""
    return re.sub(r"\s+", " ", _PREFIX.sub("", subject or "")).strip()


def reply_subject(subject: Optional[str]) -> str:
    """Der Betreff einer Antwort – **«Re: »** davor, wie Gmail; nie ein zweites."""
    t = title(subject)
    return f"Re: {t}" if t else ""


def to_us(*, channel_key: str, inbound: bool, to_staff: bool) -> bool:
    """**Ist diese Nachricht an UNS gerichtet?** – die eine Frage hinter «offen».

    Uns = jeder Kanal der eigenen Gesellschaft und jeder Mitarbeiter. Also: was von aussen
    kam (``inbound`` – die Richtung der Nachricht, nicht die Rolle des Absenders), ist an
    uns; und wer **intern** einen Mitarbeiter im «An» nennt (auch sich selbst – das ist die
    Erinnerung), ebenso. Was hinausgeht, ist nie an uns – auch nicht die Mail an die
    private Adresse eines Mitarbeiters. Ein Gespräch (``live``) und eine Notiz warten auf
    niemanden (``quiet``)."""
    if quiet(channel_key):
        return False
    return inbound or (to_staff and not channel(channel_key).outside)


# ---------------------------------------------------------------------------
# Die Signatur einer Mail
# ---------------------------------------------------------------------------

#: ►►► **Die Grussformel – EINE Erkennung** für die Signatur einer eingegangenen Mail
#: (``split_signature``) und den Gruss der eigenen Vorlage (``mail_layout.greeted``). ◄◄◄
#: Nur die Formel selbst: «Danke für Ihre Nachricht» ist Inhalt, kein Gruss.
_GREETING = re.compile(
    r"^(mit )?(freundlichen|herzlichen|besten|lieben|liebe|beste|viele|schöne|"
    r"freundliche|herzliche)?\s*(grüsse|grüße|gruss|gruß|grüssen|grüßen)\b|"
    r"^(best|kind|warm) (regards|wishes)\b|^regards\b|"
    r"^((meilleures|cordiales|sincères) )?salutations\b|^(bien )?cordialement\b|"
    r"^((cordiali|distinti|migliori) )?saluti\b", re.I)
#: Was eine fremde Mail sonst noch abschliesst – nur für die Signatur, nie für den Gruss.
_THANKS = re.compile(r"^(best|cheers|thanks|danke|merci)\b", re.I)


def is_greeting(line: str) -> bool:
    """Ist diese Zeile eine Grussformel («Freundliche Grüsse», «Best regards»)?"""
    line = line.strip()
    return len(line) <= 40 and bool(_GREETING.match(line))
#: Mehr Zeilen hat keine Signatur – darüber ist es Inhalt, der nicht verschwinden darf.
SIGNATURE_MAX = 16


#: Steuerzeichen, die PostgreSQL nicht aufnimmt (NUL) oder die nur stören – Tab und
#: Zeilenumbruch bleiben.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def without_controls(text: str) -> str:
    """Der Text ohne Steuerzeichen – Tab, Zeilenumbruch und Wagenrücklauf bleiben (die eine
    Stelle für das Formular der Website und das Gespräch)."""
    return _CONTROL.sub("", text or "")


def _lines(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.replace("\r", "").replace("\xa0", " ").split("\n")]


def tidy(text: str) -> str:
    """Leerzeilen zusammenfassen: höchstens eine zwischen zwei Absätzen."""
    return re.sub(r"\n[ \t]*(?:\n[ \t]*)+\n", "\n\n", "\n".join(_lines(text))).strip()


def split_signature(text: str, sender: str = "") -> tuple[str, Optional[str]]:
    """►►► **Text und Signatur – getrennt, damit die Signatur einklappen kann.** ◄◄◄

    Drei Merkmale, in dieser Reihenfolge, und jedes nur im Schluss der Mail
    (``SIGNATURE_MAX`` Zeilen): der Trenner ``--`` (RFC 3676), eine Grussformel mit dem
    Namen darunter, oder der Name des Absenders allein auf einer Zeile. **Gruss und Name
    bleiben stehen** – sie gehören zur Nachricht; eingeklappt wird, was danach kommt
    (Firma, Anschrift, Telefon, Links). Findet sich nichts, bleibt der Text, wie er ist:
    lieber eine Signatur zu viel zeigen als einen Satz verschlucken."""
    lines = _lines(tidy(text))
    filled = [i for i, ln in enumerate(lines) if ln.strip()]
    tail = filled[-SIGNATURE_MAX:] if len(filled) > 2 else []
    cut = _cut(lines, tail, sender)
    if cut is None:
        return "\n".join(lines), None
    body, sig = "\n".join(lines[:cut]).strip(), "\n".join(
        ln for ln in lines[cut:] if ln.strip() and ln.strip() not in ("--", "-- "))
    if not body or not sig or len(sig.split("\n")) < 2:
        return "\n".join(lines), None
    return body, sig


def _cut(lines: list[str], tail: list[int], sender: str) -> Optional[int]:
    """Die erste Zeile der Signatur – oder ``None``."""
    for i in tail:
        if lines[i].strip() == "--":
            return i
    name = re.sub(r"\s+", " ", sender).strip().lower()
    for i in reversed(tail):
        line = lines[i].strip()
        if is_greeting(line) or (len(line) <= 40 and _THANKS.match(line)):
            after = [j for j in tail if j > i]
            # Gruss + Name bleiben; was danach kommt, ist die Signatur.
            return after[1] if len(after) > 2 else None
    for i in tail[:-1]:
        if name and len(name) > 3 and lines[i].strip().lower() == name:
            return i + 1
    return None
