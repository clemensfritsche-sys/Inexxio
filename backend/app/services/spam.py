"""►►► **Spam aus dem Formular der Website – aussortiert, nicht gelöscht.** ◄◄◄

Jede Anfrage liest zuerst die KI (das schnelle Modell, ``ai.TASKS["screen"]``, Bruchteile eines
Rappens). Hält sie die Anfrage für Spam, entsteht **nichts**: keine Person, keine Nachricht,
keine Bestätigung (sie ginge an eine oft fremde Adresse und schadete dem Ruf des Postfachs). Die
Anfrage steht dann als Ereignis im Log (``inquiry.held``) an der Gesellschaft, die sie bekommen
hätte – dort, in ihrer Kommunikation, unter «Aussortiert», und als Aufgabe («zu tun»), bis ein
Mensch entscheidet:

* **Kein Spam** (``release``) – die Anfrage wird angelegt, als wäre sie eben gekommen
  (``inquiry.record``, dieselbe Stelle), samt Bestätigung → ``inquiry.released``;
* **Spam** (``discard``) → ``inquiry.discarded``.

**Wer schon aussortiert ist, bleibt aussortiert** (``seen``, vor der KI): dieselbe E-Mail oder
derselbe Name mit derselben Firma wie eine aussortierte Anfrage – bis zum nächsten «Kein Spam».
**Kommen gerade sehr viele Anfragen** (``crowded``), steht jede ungeprüft unter «Aussortiert».

**Ein Absender, ein Entscheid** (Inhaber 03.12.2026 – ein Bot schickte 170 am Tag): gezeigt und als
Aufgabe gezählt wird je **Absender** (``sender``: Name + Firma, ohne Firma und bei einer Person im ERP die E-Mail), nicht je
Anfrage. **«Spam» gilt für den Absender**: es schliesst alle seine offenen Anfragen, und was danach
von derselben E-Mail kommt, wird beim Eingang still verworfen (``inquiry.discarded`` mit ``auto`` – im Log,
nie zur Prüfung). **Still verworfen wird nie allein nach Name und Firma und nie, wer im ERP schon eine
Person ist** – gleich heissen können zwei; das steht unter «Aussortiert». **«Kein Spam» gilt ebenso
für den Absender** (Inhaber 06.12.2026): alle seine offenen Anfragen werden angelegt, mit Bestätigung,
und ``seen`` hält ihn danach nicht mehr fest – bis ein späteres «Spam».

Je aussortierter Anfrage genau ein Entscheid (Sperre + eindeutiger Index
``ix_log_inquiry_decided``). **Im Zweifel kein Spam**: fällt die KI aus, ist der Deckel erreicht
oder ist die Antwort unbrauchbar, geht die Anfrage normal durch – eine echte Anfrage geht nie
verloren. Offen ist abgeleitet (aussortiert, ohne Entscheid), nie gespeichert.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, locks, report
from ..domain.errors import Conflict, NotFound
from . import ai, inquiry, log, people, sites

HELD, RELEASED, DISCARDED = "inquiry.held", "inquiry.released", "inquiry.discarded"

#: ►►► **Die Anleitung der KI** – was Spam ist und was nicht. Im Zweifel: kein Spam. ◄◄◄
SYSTEM = """Du liest eine Anfrage aus dem Kontaktformular der Website von INEXXIO, einem
kleinen Schweizer Unternehmen für Kranbau, Fahrzeugbau, Speziallösungen und Service.

Beurteile als Ganzes – mit allen Angaben (Name, E-Mail, Firma, Telefon, Seite, Sprache,
Nachricht) –, ob hier ein Mensch mit einem echten Anliegen an uns schreibt, oder ob es Spam
ist: Werbung an uns, eine Massen- oder Bot-Nachricht ohne Bezug zu uns.

Im Zweifel ist es kein Spam – eine echte Anfrage zu verlieren ist schlimmer, als Spam
durchzulassen. Antworte in der verlangten Form; der Grund ist ein kurzer deutscher Satz."""


class Verdict(BaseModel):
    spam: bool = Field(description="Ist die Anfrage Spam? Im Zweifel false.")
    reason: str = Field(default="", description="Ein kurzer deutscher Satz, warum.")


def _prompt(inq: inquiry.Inquiry) -> str:
    lines = [f"Name: {inq.name}", f"E-Mail: {inq.email}", f"Firma: {inq.company or '–'}",
             f"Telefon: {inq.phone or '–'}", f"Seite: {inq.source}", f"Sprache der Seite: {inq.lang}",
             f"Fotos: {len(inq.photos)}", "", "Nachricht:", inq.message]
    return "\n".join(lines)


#: ►►► **Wer schon aussortiert ist, bleibt aussortiert** – dieselbe E-Mail oder (mit Firma)
#: derselbe Name mit derselben Firma wie eine aussortierte Anfrage, über die niemand «Kein Spam»
#: sagte. Eine feste Regel vor der KI: die KI urteilt nicht jedes Mal gleich, und ein Bot schickt
#: dasselbe dutzendfach. Verloren geht nichts – die Anfrage steht unter «Aussortiert».
#: **«Kein Spam» gilt für den Absender**: was vor dem jüngsten «Kein Spam» (``cleared``) aussortiert
#: oder als Spam entschieden war, zählt nicht mehr – erst ein späteres «Spam» oder eine neue
#: aussortierte Anfrage. ◄◄◄
_SEEN = f"""WITH m AS (
    SELECT h.id, h.at, coalesce(lower(btrim(h.payload ->> 'email')) = :email, false) AS same_email FROM log h
     WHERE h.event = '{HELD}'
       AND (lower(btrim(h.payload ->> 'email')) = :email
            OR (:firm <> '' AND lower(regexp_replace(btrim(h.payload ->> 'company'), '\\s+', ' ', 'g')) = :firm
                AND lower(regexp_replace(btrim(h.payload ->> 'name'), '\\s+', ' ', 'g')) = :name))
), d AS (
    SELECT x.id, x.event, (x.payload ->> 'held')::bigint AS held FROM log x
     WHERE x.event IN ('{RELEASED}', '{DISCARDED}')
       AND (x.payload ->> 'held')::bigint IN (SELECT id FROM m)
), cleared AS (
    SELECT coalesce(max(id), 0) AS id FROM d WHERE event = '{RELEASED}'
)
SELECT m.at, m.same_email AND EXISTS (SELECT 1 FROM d WHERE d.held = m.id AND d.event = '{DISCARDED}') FROM m
 WHERE NOT EXISTS (SELECT 1 FROM d WHERE d.held = m.id AND d.event = '{RELEASED}')
   AND (m.id > (SELECT id FROM cleared)
        OR EXISTS (SELECT 1 FROM d WHERE d.held = m.id AND d.event = '{DISCARDED}'
                     AND d.id > (SELECT id FROM cleared)))
 ORDER BY 2 DESC, m.at DESC LIMIT 1"""


def _key(value: Optional[str]) -> str:
    return " ".join((value or "").split()).lower()


@dataclass(frozen=True)
class Finding:
    """Was die Prüfung sagt: der Grund – und ob diese Adresse schon als Spam entschieden ist
    (dann wird die Anfrage beim Eingang still verworfen, ``auto``)."""
    reason: str
    auto: bool = False


def seen(db: Session, inq: inquiry.Inquiry) -> Optional[Finding]:
    """►► **Schon einmal aussortiert?** – der Grund (und ob als Spam entschieden), oder ``None``. ◄◄"""
    email = _key(inq.email)
    if not email:
        return None
    row = db.execute(text(_SEEN), {"email": email, "firm": _key(inq.company),
                                   "name": _key(inq.name)}).first()
    if row is None:
        return None
    if row[1] and people.by_email(db, email) is None:
        return Finding(f"Absender als Spam entschieden (Anfrage vom {clock.day(row[0])}).", auto=True)
    return Finding(f"Wie die aussortierte Anfrage vom {clock.day(row[0])} (gleicher Absender).")


def crowded(db: Session, inq: inquiry.Inquiry) -> Finding:
    """►► **Zu viele Anfragen auf einmal** – ohne KI: zur Prüfung, ausser die Adresse ist schon als Spam entschieden. ◄◄"""
    return seen(db, inq) or Finding("Ungeprüft: es kamen gerade sehr viele Anfragen.")


def screen(db: Session, inq: inquiry.Inquiry) -> Optional[Finding]:
    """►► **Ist das Spam?** – der Befund, oder ``None`` (kein Spam, oder die KI weiss es nicht). ◄◄
    Zuerst die feste Regel (``seen``), dann die KI. Nie eine Ausnahme: ohne KI geht jede Anfrage
    durch, ausser ihr Absender ist schon aussortiert."""
    again = seen(db, inq)
    if again:
        return again
    try:
        found = ai.ask(db, task="screen", actor=None, system=SYSTEM, schema=Verdict,
                       content=[{"type": "text", "text": _prompt(inq)}])
    except Exception:       # die Tür wirft nie – und wenn doch, entscheidet sie nicht über eine Anfrage
        return None
    if found is None or not found.spam:
        return None
    return Finding(" ".join((found.reason or "Spam").split())[:300])


def hold(db: Session, inq: inquiry.Inquiry, country: Optional[str], verdict: Finding) -> int:
    """Aussortieren: die Anfrage als Ereignis an der Gesellschaft, die sie bekommen hätte –
    mit allem, was «Kein Spam» braucht (die Fotos liegen schon im Korb). Ist der Absender schon
    als Spam entschieden (``auto``), ist sie gleich mit entschieden: im Log, nie zur Prüfung."""
    firm = inquiry.company_for(db, country)
    payload = {"name": inq.name, "email": inq.email, "message": inq.message, "phone": inq.phone,
               "company": inq.company, "source": inq.source, "newsletter": inq.newsletter,
               "lang": inq.lang, "wish": inq.wish,
               "known": people.by_email(db, _key(inq.email)) is not None, "files": [] if verdict.auto else inquiry.store_photos(db, inq),
               "reason": verdict.reason}
    held = log.event(db, HELD, firm.object_id, payload)
    if verdict.auto:
        log.event(db, DISCARDED, firm.object_id, {"held": held, "auto": True})
    return held


@dataclass(frozen=True)
class Held:
    id: int
    at: datetime
    company: int
    payload: dict[str, Any]


_OPEN = f"""SELECT h.id, h.at, h.object_id, h.payload FROM log h
 WHERE h.event = '{HELD}' {{where}}
   AND NOT EXISTS (SELECT 1 FROM log d WHERE d.event IN ('{RELEASED}', '{DISCARDED}')
                   AND (d.payload ->> 'held')::bigint = h.id)
 ORDER BY h.at DESC, h.id DESC"""


def sender(payload: dict[str, Any]) -> str:
    """►► **Wer ist der Absender?** – Name + Firma, ohne Firma die E-Mail (wie ``_SEEN``). Eine Person, die im ERP steht
    (``known``), ist immer sie selbst: ihre Anfrage steht nie in der Gruppe eines anderen. ◄◄"""
    firm = _key(payload.get("company"))
    if firm and not payload.get("known"):
        return f"n:{_key(payload.get('name'))}|{firm}"
    return f"e:{_key(payload.get('email'))}"


def by_sender(helds: list[Held]) -> list[list[Held]]:
    """Die offenen Anfragen je Absender und Gesellschaft – jüngste Gruppe zuerst, in der Gruppe
    die jüngste zuerst (die Reihenfolge von ``open_held``)."""
    groups: dict[tuple[int, str], list[Held]] = {}
    for h in helds:
        groups.setdefault((h.company, sender(h.payload)), []).append(h)
    return list(groups.values())


def open_held(db: Session, company: Optional[int] = None) -> list[Held]:
    """►► **Aussortiert, ohne Entscheid** – je Gesellschaft oder alle (für «zu tun»). ◄◄"""
    where = "AND h.object_id = :c" if company is not None else ""
    rows = db.execute(text(_OPEN.format(where=where)), {"c": company}).all()
    return [Held(id=r[0], at=r[1], company=r[2], payload=r[3] or {}) for r in rows]


def _one(db: Session, held_id: int) -> Held:
    locks.xact(db, locks.SPAM, locks.key(held_id))
    row = db.execute(text("SELECT id, at, object_id, payload FROM log WHERE id = :i AND event = :e"),
                     {"i": held_id, "e": HELD}).first()
    if row is None:
        raise NotFound(f"Eine aussortierte Anfrage «{held_id}» gibt es nicht.")
    decided = db.execute(text(
        "SELECT event FROM log WHERE event IN (:r, :d) AND (payload ->> 'held')::bigint = :i"),
        {"r": RELEASED, "d": DISCARDED, "i": held_id}).scalar()
    if decided is not None:
        word = "angelegt" if decided == RELEASED else "als Spam entschieden"
        raise Conflict(f"Die Anfrage «{held_id}» ist schon {word}.")
    return Held(id=row[0], at=row[1], company=row[2], payload=row[3] or {})


def release(db: Session, held_id: int) -> int:
    """►► **Kein Spam – für den Absender** – diese Anfrage und alle offenen desselben Absenders an
    derselben Gesellschaft werden angelegt wie eben gekommen, je samt Bestätigung; danach hält
    ``seen`` ihn nicht mehr fest. Gibt die Nummer der Nachricht dieser Anfrage zurück. ◄◄"""
    h = _one(db, held_id)
    who = sender(h.payload)
    others = [_one(db, o.id) for o in open_held(db, h.company)
              if o.id != h.id and sender(o.payload) == who]
    made = {g.id: _release_one(db, g) for g in sorted([h, *others], key=lambda g: (g.at, g.id))}
    return made[h.id]


def _release_one(db: Session, h: Held) -> int:
    """Eine aussortierte Anfrage anlegen wie eben gekommen, samt Bestätigung."""
    p = h.payload
    inq = inquiry.Inquiry(name=p.get("name", ""), email=p.get("email", ""),
                          message=p.get("message", ""), phone=p.get("phone", ""),
                          company=p.get("company", ""), source=p.get("source", "/kontakt"),
                          newsletter=bool(p.get("newsletter")), lang=inquiry.lang_of(p.get("lang")),
                          wish=dict(p.get("wish") or {}))
    firm = sites.by_object_id(db, h.company)
    if firm is None:
        raise Conflict(f"Die Gesellschaft «{h.company}» gibt es nicht mehr – die Anfrage lässt "
                       "sich nicht anlegen.")
    msg = inquiry.record(db, inq, None, files=list(p.get("files") or []), firm=firm)
    try:
        with db.begin_nested():     # die Bestätigung ist Kür: scheitert sie, steht die Anfrage
            inquiry.confirm(db, msg, inq, inquiry.words(inq.lang)["mail"])
    except Exception as exc:
        report.warn(f"INQUIRY released without confirmation held={h.id}: {type(exc).__name__}: {exc}")
    log.event(db, RELEASED, h.company, {"held": h.id, "message": msg.id})
    return msg.id


def discard(db: Session, held_id: int) -> int:
    """►► **Spam – für den Absender** – diese Anfrage und alle offenen desselben Absenders an
    derselben Gesellschaft sind entschieden; was danach von derselben E-Mail kommt, verwirft der Eingang still
    (``seen`` → ``auto``, je E-Mail). Alles bleibt im Log, sonst entsteht nichts. Gibt die Zahl zurück. ◄◄"""
    h = _one(db, held_id)
    who = sender(h.payload)
    others = [o for o in open_held(db, h.company) if o.id != h.id and sender(o.payload) == who]
    log.event(db, DISCARDED, h.company, {"held": h.id})
    for o in others:
        log.event(db, DISCARDED, o.company, {"held": o.id, "with": h.id})
    return 1 + len(others)
