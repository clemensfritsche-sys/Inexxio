"""►►► **Der Newsletter – Einwilligung, Bestätigung, Abmeldung** (``domain/newsletter``). ◄◄◄

* **Zustand** (``latest`` · ``subscribed``): die jüngste Zeile je Person – eine Ableitung,
  keine Spalte. Geschrieben wird nur über ``set_state`` (eine Zeile, wenn sich etwas
  ändert).
* **Bestätigen** (``invite``): eine Mail mit dem einen Knopf, über das Postfach einer
  eigenen Gesellschaft, als Nachricht im Verlauf der Person. Angemeldet ist erst, wer
  klickt (``confirm_url`` → ``routers/newsletter``).
* **Abmelden** (``unsubscribe_url``): ein Link ohne Ablauf, unerratbar (HMAC), in jedem
  Newsletter im Fuss und als ``List-Unsubscribe``-Kopf.

**Die Links tragen ihre Aussage selbst** (Person, Zweck, Quelle, Ablauf), signiert an der einen
Stelle ``core/signed`` – es gibt keine Tabelle offener Bitten. Jede Bitte geht an eine Person;
die frühere Anmeldeseite der Website (eine Bitte an eine blosse Adresse) ist entfernt
(16.12.2026, Bots – ``docs/attic.md``), ihre Links sagen nur noch «abgelaufen».

Die Wörter kommen von der Website (``website/src/config/newsletter.mjs`` →
``assets/website_contact.json``), damit Häkchen, Mail und Nachweis denselben Satz tragen.
"""

from dataclasses import dataclass
from typing import Iterable, Optional
from urllib.parse import quote

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import signed
from ..core.config import get_settings
from ..domain import communication as dc
from ..domain import newsletter as dn
from ..models import Message, NewsletterConsent
from . import mail_layout
from .inquiry import VOCAB as _SITE, hello, lang_of, words
from .people import by_object_id
from ..domain.errors import Conflict, NotFound, Unavailable
from ..core import clock

WORDS: dict[str, str] = _SITE["newsletter"]
#: Der Satz, dem zugestimmt wird – gespeichert mit jeder Anmeldung. Kam die Anmeldung von einer
#: Seite in einer anderen Sprache, ist es der Satz dieser Seite (``said(lang)["consent"]``).
WORDING: str = WORDS["consent"]


def said(lang: str = "de") -> dict[str, str]:
    """Die Wörter des Newsletters in einer Sprache (WEBSITE_PLAN Entscheid 136)."""
    return words(lang)["newsletter"]
API = "/api/v1/newsletter"



# ---------------------------------------------------------------------------
# Zustand
# ---------------------------------------------------------------------------

def latest(db: Session, oids: Iterable[int]) -> dict[int, NewsletterConsent]:
    """Je Person die jüngste Zeile – ihr heutiger Zustand. Keine Zeile = nie angemeldet."""
    ids = {i for i in oids if i}
    if not ids:
        return {}
    last = (db.query(NewsletterConsent.person_object_id,
                     func.max(NewsletterConsent.id).label("id"))
            .filter(NewsletterConsent.person_object_id.in_(ids))
            .group_by(NewsletterConsent.person_object_id).subquery())
    rows = db.query(NewsletterConsent).join(last, NewsletterConsent.id == last.c.id).all()
    return {r.person_object_id: r for r in rows}


def subscribed(db: Session, oids: Iterable[int]) -> set[int]:
    """Wer von diesen heute angemeldet ist."""
    return {oid for oid, r in latest(db, oids).items() if r.subscribed}


def history(db: Session, oid: int) -> list[NewsletterConsent]:
    return (db.query(NewsletterConsent)
            .filter(NewsletterConsent.person_object_id == oid)
            .order_by(NewsletterConsent.id.desc()).all())


def set_state(db: Session, oid: int, on: bool, source: str,
              actor_id: Optional[int] = None, lang: str = "de") -> bool:
    """**Die eine Schreibstelle.** Eine neue Zeile, wenn sich der Zustand ändert – sonst
    nichts (zweimal anmelden ist einmal angemeldet). Der Nachweis trägt den Satz in der
    Sprache, in der zugestimmt wurde. Committet nicht."""
    if source not in dn.SOURCES:
        raise ValueError(f"Quelle «{source}» gibt es nicht.")
    now = latest(db, [oid]).get(oid)
    if (now.subscribed if now else False) == on:
        return False
    db.add(NewsletterConsent(person_object_id=oid, subscribed=on, source=source,
                             wording=said(lang)["consent"] if on else None, at=clock.utcnow(),
                             created_by=actor_id))
    db.flush()
    return True


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------

@dataclass
class Link:
    """Was ein Newsletter-Link sagt: die Person und die Quelle."""
    person: int
    source: str
    #: Die Sprache, in der gefragt wurde – in ihr antworten Seite und Nachweis.
    lang: str = "de"


def sign(purpose: str, *, person: int, source: str = "", days: Optional[int] = None,
         lang: str = "de") -> str:
    payload: dict = {"p": person, "s": source}
    if lang_of(lang) != "de":
        payload["l"] = lang_of(lang)
    return signed.sign(payload, purpose, days * 86400 if days else None, legacy=True)


def read(token: str, purpose: str) -> Link:
    """Was ein Link sagt – oder ``ValueError`` mit dem Satz für die Seite. Ein Link ohne Person
    (eine Bitte der früheren Anmeldeseite an eine blosse Adresse) sagt nichts mehr."""
    try:
        data = signed.read(token, purpose, legacy=True)
        person = int(data["p"]) if data.get("p") else None
    except (signed.BadLink, TypeError, ValueError):
        raise ValueError(WORDS["invalid"])
    if person is None:
        raise ValueError(WORDS["invalid"])
    return Link(person=person, source=str(data.get("s") or ""), lang=lang_of(data.get("l")))


def _url(path: str, token: str) -> str:
    return f"{get_settings().frontend_base_url.rstrip('/')}{API}/{path}?t={quote(token)}"


def confirm_url(source: str, *, person: int, lang: str = "de") -> str:
    return _url("confirm", sign("confirm", person=person, source=source,
                                days=dn.CONFIRM_DAYS, lang=lang))


def unsubscribe_url(oid: int) -> str:
    return _url("unsubscribe", sign("unsubscribe", person=oid))


def confirm(db: Session, link: Link) -> int:
    """**Der Klick in der Bitte um Bestätigung** – angemeldet, mit Quelle und Wortlaut. Gibt die
    Objektnummer zurück; committet nicht. ``ValueError``, wenn die Person inzwischen keine E-Mail mehr hat."""
    person = by_object_id(db, link.person)
    if person is not None and not person.email:
        raise ValueError(WORDS["invalid"])
    set_state(db, link.person, True, link.source if link.source in dn.SOURCES else "invitation",
              lang=link.lang)
    return link.person


def footer(oid: int, lang: str = "de") -> mail_layout.Unsubscribe:
    """Der Abmeldelink im Fuss eines Newsletters an diese Person – in der Sprache der Mail."""
    w = said(lang)
    return mail_layout.Unsubscribe(text=w["footer"], label=w["unsubscribe"],
                                   url=unsubscribe_url(oid))


# ---------------------------------------------------------------------------
# Einladen
# ---------------------------------------------------------------------------

def offer(db: Session, oid: int, asked: bool, lang: str = "de") -> Optional[mail_layout.Action]:
    """►►► **Der Knopf in der Eingangsbestätigung einer Anfrage.** ◄◄◄ Nur wer das Häkchen
    gesetzt hat, bekommt ihn – als Bitte um Bestätigung. Ohne Häkchen keine Einladung:
    Werbung in einer automatischen Antwort ohne Einwilligung ist in der EU unzulässig
    (BGH VI ZR 134/15, Rechtsprüfung November 2026). Nie an Angemeldete."""
    now = latest(db, [oid]).get(oid)
    if not asked or (now is not None and now.subscribed):
        return None
    w = said(lang)
    return mail_layout.Action(title=w["inviteTitle"], text=w["inviteAsked"],
                              label=w["confirmButton"],
                              url=confirm_url("inquiry", person=oid, lang=lang))


def sending_channel(db: Session, country: Optional[str] = None) -> Optional[str]:
    """Das Postfach, über das eine Mail an einen Besucher hinausgeht (heute der Anmeldelink,
    ``login_link``) bzw. eine Bitte aus dem ERP ohne eigenes – die Gesellschaft zum Land (wie
    auf der Website), sonst der Betreiber. ``None`` = keines verbunden."""
    from . import mailbox, sites
    firm = sites.company_for_country(db, country)          # fällt selbst auf den Betreiber
    if firm is None or not firm.object_id:
        return None
    key = dc.company(firm.object_id)
    return key if mailbox.usable(db, key) is not None else None


def _box(db: Session):
    """Das Postfach, über das die Bitte hinausgeht – 503 ohne (eine Bitte, die nie
    hinausgeht, stünde als Lüge im Verlauf)."""
    from . import mailbox
    channel = sending_channel(db)
    if channel is None or mailbox.usable(db, channel) is None:
        raise Unavailable("Kein Postfach verbunden – die Bitte um Bestätigung "
                          "kann nicht hinausgehen.")
    return channel


def _lead(name: str, lang: str = "de") -> str:
    return f"{hello(name, lang).strip()}\n\n{said(lang)['confirmLead']}"


def _ask(url: str, lang: str = "de") -> mail_layout.Extra:
    """Der eine Knopf der Bitte um Bestätigung."""
    w = said(lang)
    return mail_layout.Extra(action=mail_layout.Action(
        title="", text="", label=w["confirmButton"], url=url))


def invite(db: Session, oid: int, source: str) -> Message:
    """**Die Bitte um Bestätigung** – eine Mail an die Person, als Nachricht in ihrem
    Verlauf, unterschrieben vom Unternehmen. Committet und sendet. 409, wenn sie schon
    angemeldet ist; 503 ohne verbundenes Postfach. In der Sprache der Person."""
    from . import outbox
    if oid in subscribed(db, [oid]):
        raise Conflict("Diese Person ist schon angemeldet.")
    channel = _box(db)
    person = by_object_id(db, oid)
    if person is None:
        raise NotFound(f"Person «{oid}» gibt es nicht.")
    lang = person.language or "de"
    w = said(lang)
    return outbox.deliver(db, channel=channel, to=[oid], subject=w["confirmSubject"],
                          lead=_lead(person.display_name, lang),
                          extra=_ask(confirm_url(source, person=oid, lang=lang), lang), lang=lang)
