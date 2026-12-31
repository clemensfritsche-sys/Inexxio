"""►►► **Das Postfach – Gmail ist der Speicher, das ERP der Verlauf.** ◄◄◄

Drei Dinge, und jedes an genau einer Stelle:

* **Verbinden** (``connect_url`` → Google → ``callback``): je Kanal ein Postfach, OAuth
  mit dauerhaftem Zugang. **Jede eigene Gesellschaft hat eines** (``c<Objektnummer>``),
  und ►►► **ihre Kontakt-E-Mail IST seine Adresse** ◄◄◄ – gesetzt allein durch das
  Verbinden, geleert allein durch das Trennen. Verbunden am **Firmen-Datensatz** (nur ein
  Admin). **Jede Person im ERP** verbindet dazu ihr eigenes (``u<Objektnummer>``), nur sie selbst und nur
  unter ihrer E-Mail. Wer eine Mail sieht, sagt ``services/mail_place``.
* **Abgleichen** (``sync_all``): neue Mails seit dem letzten Stand (Gmail ``history``)
  werden zu Nachrichten. Der Absender wird einer Person zugeordnet – **unbekannte werden
  angelegt** (ohne Anmeldekonto: meldet sie sich später mit dieser Adresse an, übernimmt
  sie den Datensatz). Was zusammengehört, sagt der **Betreff** (``domain.topic``) – wie
  bei E-Mail; ein «Antwort auf» gibt es nicht.
* **Senden** (``send``): eine Mail, die im ERP an aussen geschrieben wird, geht über das
  Postfach ihres Kanals hinaus – im Faden ihres Betreffs (``_parent``).

**Eine eigene Adresse ist nie eine Person** («wir», ``_ours``).

**Abgeglichen wird ohne Browser**: Gmail meldet jede neue Mail (``watch`` → Pub/Sub → ``push``),
der Takt holt alle 5 Minuten als Netz ab und sendet Fälliges (``sync_all``, ``services/tick``). Die
Oberfläche fragt nur, ob etwas Neues da ist (``GET /erp/messages/latest``).
"""

import base64
import hashlib
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import any_, func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from ..core.actor import act
from ..core import outside, signed
from ..core.config import get_settings
from ..domain import communication as dc, file_text
from ..models import Mailbox, Message, MessageCopy, MessageParty, UserProfile
from .people import by_email, by_object_id, ensure, has_login, normalize_email
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound, Unavailable
from ..domain import policy
from . import login_link, mail_parse, mail_place
from .mail_place import MANY as MANY
from .mail_parse import (MAX_BODY, NEVER, Bounce, _attachments, _parts, answered_ids, auto_reply, belongs, bounce,
                         text_and_quote)
from ..core import report
from ..core import clock

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
USERINFO = "https://www.googleapis.com/oauth2/v2/userinfo"
#: ``gmail.modify`` statt ``readonly``: erledigt im ERP heisst gelesen im Postfach
#: (``_mark_read``) – dafür muss das ERP das Label «UNREAD» entfernen dürfen.
#: ``userinfo.profile``: welches Profilbild gerade gilt (``picture_url`` für ``services/portrait``) – nur lesen, setzen
#: lässt Google es von aussen nicht.
SCOPES = ("https://www.googleapis.com/auth/gmail.modify "
          "https://www.googleapis.com/auth/gmail.send "
          "https://www.googleapis.com/auth/userinfo.profile")
#: Nachrichten, die älter sind, markiert niemand mehr nach – sie sind längst gelesen.
MARK_WITHIN = timedelta(days=30)
CALLBACK = "/api/v1/mail/callback"
#: Gmail meldet höchstens sieben Tage lang (``users.watch``); erneuert wird, was in weniger
#: als einem Tag abläuft.
WATCH_RENEW = timedelta(days=1)
STATE_TTL = 600
#: Der Zweck des signierten ``state`` (``core/signed``).
STATE_PURPOSE = "mailbox"
EXPIRED = "Die Verbindung ist abgelaufen – bitte das Postfach neu verbinden."


def ready() -> bool:
    """Gibt es eine Anbindung an Gmail (OAuth-Client)? Ohne sie lässt sich kein Postfach
    verbinden und nichts abholen oder senden – eine Mail wartet dann, wie an jedem nicht
    verbundenen Postfach."""
    s = get_settings()
    return bool(s.google_client_id and s.google_client_secret)



# ---------------------------------------------------------------------------
# Adressen: welche sind «wir»?
# ---------------------------------------------------------------------------

def company(db: Session, channel: str):
    """Die **eigene** Gesellschaft hinter einem Unternehmens-Postfach – sonst ``None``."""
    from .sites import by_object_id
    oid = dc.company_of(channel)
    c = by_object_id(db, oid) if oid else None
    return c if c is not None and c.is_own else None


def firm_of(db: Session, channel: str):
    """Die Gesellschaft, in deren Namen aus diesem Postfach geschrieben wird – hinter einem persönlichen die eigene
    der Person, sonst der Betreiber."""
    if dc.person_of(channel) is None:
        return company(db, channel)
    from .sites import by_object_id as firm, find_operator
    who = by_object_id(db, dc.person_of(channel))
    own = firm(db, who.company_object_id) if who is not None and who.company_object_id else None
    return own if own is not None and own.is_own else find_operator(db)


def company_address(db: Session, channel: str) -> str:
    """Die Adresse eines Unternehmens-Postfachs = die Kontakt-E-Mail seiner Gesellschaft."""
    c = company(db, channel)
    return normalize_email(c.email if c else "")


def _company_addresses(db: Session) -> dict[str, int]:
    """Die Kontakt-E-Mail jeder eigenen Gesellschaft → ihre Objektnummer."""
    from .sites import selectable_companies
    return {a: c.object_id for c in selectable_companies(db)
            if (a := normalize_email(c.email))}


def active(db: Session, channel: str) -> Optional[Mailbox]:
    return db.query(Mailbox).filter(Mailbox.channel == channel,
                                    Mailbox.is_active.is_(True)).first()


def usable(db: Session, channel: str) -> Optional[Mailbox]:
    """►► **Das Postfach kann senden und abholen** – verbunden und ohne Problem (sonst ``None``):
    die EINE Regel dafür. ◄◄"""
    mb = active(db, channel)
    return mb if mb is not None and not mb.problem else None


def address_of(db: Session, channel: str) -> str:
    """Die Adresse hinter einem Mail-Kanal – angezeigt als sein Name."""
    if dc.company_of(channel) is not None:
        return company_address(db, channel)     # leer = (noch) kein Postfach verbunden
    if (person := dc.person_of(channel)) is not None:
        box = active(db, channel)
        who = by_object_id(db, person)
        return box.address if box is not None else normalize_email(who.email if who else "")
    return channel


def _ours(db: Session) -> mail_place.Own:
    """Unsere Adressen (``mail_place.own``). **Was von der Adresse einer Gesellschaft hinausgeht, schreibt die
    Gesellschaft** – wer es in Gmail tippte, weiss das ERP nicht; was von einer persönlichen, schreibt die Person."""
    return mail_place.own(db, _company_addresses(db))


# ---------------------------------------------------------------------------
# Verbinden
# ---------------------------------------------------------------------------

def may_connect(actor: UserProfile, channel: str) -> bool:
    """Das einer Gesellschaft verbindet ein Admin, das persönliche nur die Person selbst."""
    person = dc.person_of(channel)
    if person is not None:
        return policy.is_staff(actor) and actor.object_id == person
    return dc.company_of(channel) is not None and policy.may(actor, "mailbox.connect")


def _assert_may(db: Session, actor: UserProfile, channel: str) -> None:
    if not dc.is_mail(channel):
        raise Invalid(f"«{channel}» ist kein Postfach.")
    if dc.company_of(channel) is not None and company(db, channel) is None:
        raise NotFound(f"«{dc.company_of(channel)}» ist keine eigene "
                                        f"Gesellschaft – nur sie hat ein Postfach.")
    if not may_connect(actor, channel):
        raise Forbidden("Ein persönliches Postfach verbindet nur die Person selbst."
                        if dc.person_of(channel) is not None else "Das Postfach einer Gesellschaft verbindet ein Admin.")


def _redirect_uri() -> str:
    return get_settings().frontend_base_url.rstrip("/") + CALLBACK


def connect_url(db: Session, channel: str, actor: UserProfile) -> str:
    if not ready():
        raise NotFound("Es ist keine Postfach-Anbindung eingerichtet.")
    _assert_may(db, actor, channel)
    hint = address_of(db, channel)
    state = signed.sign({"c": channel, "a": actor.object_id}, STATE_PURPOSE, STATE_TTL)
    return AUTH_URL + "?" + urlencode({
        "client_id": get_settings().google_client_id, "redirect_uri": _redirect_uri(),
        "response_type": "code", "scope": SCOPES, "access_type": "offline",
        "prompt": "consent", "include_granted_scopes": "true",
        "login_hint": hint, "state": state,
    })


def _fernet() -> Fernet:
    digest = hashlib.sha256(b"inexxio-mailbox:" + get_settings().google_client_secret.encode())
    return Fernet(base64.urlsafe_b64encode(digest.digest()))


def _seal(token: str) -> str:
    return _fernet().encrypt(token.encode()).decode()


def _open(sealed: str) -> Optional[str]:
    try:
        return _fernet().decrypt(sealed.encode()).decode()
    except InvalidToken:
        return None


def callback(db: Session, code: str, state: str) -> str:
    """Google kommt zurück. Gibt den Satz zurück, den die Oberfläche zeigt (leer = gut)."""
    try:
        data = signed.read(state, STATE_PURPOSE)
        channel, actor_oid = str(data["c"]), int(data["a"])
    except (signed.BadLink, KeyError, TypeError, ValueError) as exc:
        return f"{exc} Bitte erneut verbinden." if isinstance(exc, signed.BadLink) else \
            "Die Anfrage ist ungültig – bitte erneut verbinden."
    actor = by_object_id(db, actor_oid)
    if actor is None or not may_connect(actor, channel):
        return "Dieses Postfach darfst du nicht verbinden."
    act(db, "person", actor.object_id, "link")      # der signierte Link nennt, wer verbindet
    with httpx.Client(timeout=20) as http:
        r = http.post(TOKEN_URL, data={
            "code": code, "client_id": get_settings().google_client_id,
            "client_secret": get_settings().google_client_secret,
            "redirect_uri": _redirect_uri(), "grant_type": "authorization_code"})
        if r.status_code != 200:
            return "Google hat den Zugang nicht erteilt – bitte erneut verbinden."
        tokens = r.json()
        refresh = tokens.get("refresh_token")
        if not refresh:
            return "Google hat keinen dauerhaften Zugang erteilt – bitte erneut verbinden."
        auth = {"Authorization": f"Bearer {tokens['access_token']}"}
        prof = http.get(f"{API}/profile", headers=auth).json()
    return _store(db, channel, actor, normalize_email(prof.get("emailAddress")),
                  refresh, str(prof.get("historyId") or ""))


def _store(db: Session, channel: str, actor: UserProfile, address: str, refresh: str,
           history: str) -> str:
    """Das Postfach festhalten. **Eine Adresse gehört genau einem Postfach** – auch nicht
    der Kontakt-E-Mail einer anderen Gesellschaft. Am Unternehmens-Postfach wird sie
    zugleich **die Kontakt-E-Mail der Gesellschaft** (die eine Schreibstelle dafür)."""
    if not address:
        return "Google hat keine Adresse genannt – bitte erneut verbinden."
    if dc.person_of(channel) is not None and address != (mine := normalize_email(actor.email)):
        return (f"Bei Google angemeldet war «{address}», Ihre Adresse im ERP ist «{mine}» – bitte mit dieser Adresse "
                f"verbinden.")
    other = db.query(Mailbox).filter(Mailbox.address == address, Mailbox.channel != channel,
                                     Mailbox.is_active.is_(True)).first()
    firm = company(db, channel)
    taken = set(_company_addresses(db)) - ({normalize_email(firm.email)} if firm else set())
    if other is not None or address in taken:
        return f"«{address}» ist bereits als anderes Postfach verbunden."
    old = active(db, channel)
    if old is not None:
        old.is_active = False
        db.flush()
    # **Nichts geht verloren beim Neu-Verbinden**: dasselbe Postfach macht weiter, wo es
    # aufhörte (Mails aus der Lücke kommen nach), ein anderes beginnt ab jetzt.
    last = (db.query(Mailbox).filter(Mailbox.channel == channel, Mailbox.address == address)
            .order_by(Mailbox.id.desc()).first())
    if last is not None and last.history_id:
        history = last.history_id
    db.add(Mailbox(channel=channel, address=address, owner_object_id=actor.object_id,
                   token=_seal(refresh), history_id=history or None))
    if firm is not None:
        _contact(db, firm, address, actor)
    db.flush()
    return ""


def _contact(db: Session, firm: Any, address: str, actor: UserProfile) -> None:
    """Die Kontakt-E-Mail einer eigenen Gesellschaft – geschrieben NUR von hier."""
    if normalize_email(firm.email) != address:
        firm.email = address


def disconnect(db: Session, channel: str, actor: UserProfile) -> None:
    """Trennen – und am Unternehmens-Postfach verschwindet damit seine Kontakt-E-Mail:
    eine Adresse, über die nichts mehr hereinkommt, zeigt die Website nicht."""
    _assert_may(db, actor, channel)
    mb = active(db, channel)
    firm = company(db, channel)
    if firm is not None:
        _contact(db, firm, "", actor)
    if mb is not None:
        _drop(db, mb)


def _drop(db: Session, mb: Mailbox) -> None:
    """Die Verbindung kappen – bei uns sofort, bei Google nach dem Speichern."""
    mb.is_active = False
    token = _open(mb.token)
    db.flush()
    if token:
        def _revoke() -> None:
            try:
                httpx.post(REVOKE_URL, data={"token": token}, timeout=10)
            except httpx.HTTPError:
                pass    # zurückgezogen ist es bei uns; Google räumt abgelaufene selbst
        outside.after(db, _revoke)


# ---------------------------------------------------------------------------
# Zugriff
# ---------------------------------------------------------------------------

def _access(mb: Mailbox) -> Optional[str]:
    """Ein frisches Zugangs-Token – oder ``None``, und dann steht der Grund am Postfach."""
    outside.now("Gmail")
    refresh = _open(mb.token)
    if refresh is None:
        mb.problem = EXPIRED
        return None
    try:
        r = httpx.post(TOKEN_URL, timeout=20, data={
            "client_id": get_settings().google_client_id,
            "client_secret": get_settings().google_client_secret,
            "refresh_token": refresh, "grant_type": "refresh_token"})
    except httpx.HTTPError:
        return None     # Netz weg – beim nächsten Mal; kein Grund, die Verbindung zu kappen
    if r.status_code == 200:
        return r.json().get("access_token")
    if r.status_code in (400, 401) and "invalid_grant" in r.text:
        mb.problem = EXPIRED
    return None


def picture_url(mb: Mailbox) -> Optional[str]:
    """Die Adresse des Profilbilds, das dieses Google-Konto gerade trägt; ``None``: keine Antwort."""
    token = _access(mb)
    if token is None:
        return None         # der Grund steht am Postfach, der Abgleich meldet ihn
    try:
        r = httpx.get(USERINFO, timeout=20, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 200:
            report.info(f"Profilbild von {mb.channel}: Google antwortet {r.status_code}")
            return None
        return r.json().get("picture") or None
    except (httpx.HTTPError, ValueError):
        return None


def _get(token: str, path: str, **params: Any) -> httpx.Response:
    return httpx.get(f"{API}/{path}", params=params, timeout=20,
                     headers={"Authorization": f"Bearer {token}"})


# ---------------------------------------------------------------------------
# Abgleichen
# ---------------------------------------------------------------------------

def _token(mb: Mailbox, tokens: Optional[dict[int, Optional[str]]] = None) -> Optional[str]:
    """Das Zugangs-Token eines Postfachs – innerhalb eines Laufs (``tokens``) einmal geholt."""
    if tokens is None:
        return _access(mb)
    if mb.id not in tokens:
        tokens[mb.id] = _access(mb)
    return tokens[mb.id]


def _over(deadline: Optional[float]) -> bool:
    """Ist die Zeit des Laufs um? (``deadline`` in ``time.monotonic()``; ``None`` = offen)."""
    return deadline is not None and time.monotonic() >= deadline


def sync_all(db: Session, *, deadline: Optional[float] = None) -> tuple[int, int]:
    """Alle verbundenen Postfächer abgleichen und Fälliges senden – das am längsten nicht abgeglichene zuerst,
    gespeichert je Postfach. Gibt die Zahl neuer und die Zahl versendeter Nachrichten zurück. Ein Postfach, das gerade ein anderer
    abgleicht, wird übersprungen (``SKIP LOCKED``) – zwei Instanzen holen dieselbe Mail nie
    gleichzeitig. «Wir» (``_ours``) und die Zugangs-Tokens gelten für den ganzen Lauf.

    ``deadline`` (der Takt, ``services/tick``): danach beginnt der Lauf **keinen neuen
    Schritt** mehr (kein Postfach, keine Mail, kein Abruf) – was fehlt, holt der nächste
    Lauf; ein angefangener Schritt ist durch die Zeitgrenzen der Abrufe begrenzt.

    ►►► **Push** (``watch``): meldet Gmail ein Postfach selbst, holt es die Meldung sofort ab
    (``push``); der Takt holt trotzdem nach, als Netz. Die Anmeldung bei Gmail erneuert jeder
    Lauf, bevor sie abläuft. ◄◄◄"""
    if not ready():
        return 0, 0
    new = 0
    ours = _ours(db)
    tokens: dict[int, Optional[str]] = {}
    ids = [i for (i,) in db.query(Mailbox.id).filter(Mailbox.is_active.is_(True), Mailbox.problem.is_(None))
           .order_by(Mailbox.synced_at.asc().nullsfirst(), Mailbox.id)]
    for box_id in ids:
        if _over(deadline):
            break
        new += _sync_box(db, box_id, ours, tokens, deadline)
        db.commit()         # je Postfach: was geholt ist, steht – auch wenn das nächste scheitert
    sent = send_due(db, tokens, deadline)
    db.commit()
    return new, sent


def _sync_box(db: Session, box_id: int, ours: mail_place.Own, tokens: dict[int, Optional[str]],
              deadline: Optional[float]) -> int:
    """Ein Postfach abgleichen – gesperrt, solange es läuft; ein gestörtes hält die übrigen nicht auf."""
    mb = (db.query(Mailbox).filter(Mailbox.id == box_id, Mailbox.is_active.is_(True), Mailbox.problem.is_(None))
          .with_for_update(skip_locked=True).first())
    if mb is None or _left(db, mb):
        return 0
    watch(db, mb, tokens)
    new = 0
    try:
        with db.begin_nested():
            new = _sync_one(db, mb, ours, tokens, deadline)
            if not _over(deadline):     # sonst holt es der nächste Lauf nach
                _mark_read(db, mb, tokens)
    except Exception as exc:
        report.warn(f"MAILBOX sync {mb.channel} failed: {exc!r}")
        return 0
    return new


def _left(db: Session, mb: Mailbox) -> bool:
    """►► **Wer nicht mehr im ERP arbeitet, dessen Postfach holt nichts mehr ab** – es wird getrennt. ◄◄ An dieser einen
    Stelle, gleich, ob der Austritt oder der Admin den Zugang nahm."""
    person = dc.person_of(mb.channel)
    if person is None or policy.is_staff(by_object_id(db, person)):
        return False
    _drop(db, mb)
    return True


def watch(db: Session, mb: Mailbox,
          tokens: Optional[dict[int, Optional[str]]] = None) -> None:
    """►►► **Gmail bitten, neue Mails selbst zu melden** (``users.watch`` → Pub/Sub →
    ``push``). ◄◄◄ Nur mit Thema (``GMAIL_TOPIC``) und nur, wenn die Anmeldung fehlt oder in
    weniger als einem Tag abläuft. Scheitert sie, steht es im Betriebslog, und der Takt holt
    ab wie ohne Push."""
    topic = get_settings().gmail_topic
    now = clock.utcnow()
    if not topic or (mb.watch_until is not None and mb.watch_until > now + WATCH_RENEW):
        return
    token = _token(mb, tokens)
    if not token:
        return
    try:
        r = httpx.post(f"{API}/watch", timeout=15, headers={"Authorization": f"Bearer {token}"},
                       json={"topicName": topic, "labelIds": ["INBOX", "SENT"],
                             "labelFilterBehavior": "INCLUDE"})
        until = int(r.json().get("expiration", 0)) if r.status_code == 200 else 0
    except (httpx.HTTPError, ValueError):
        until = 0
    if until:
        mb.watch_until = datetime.fromtimestamp(until / 1000, timezone.utc)
    else:
        report.warn(f"MAILBOX watch {mb.channel} failed – der Takt holt ab")
        mb.watch_until = None           # der nächste Versuch folgt im Takt
    db.flush()


def push(db: Session, address: str) -> int:
    """►►► **Gmail meldet: in diesem Postfach ist etwas Neues** – es wird jetzt abgeholt,
    ohne auf den Takt zu warten. ◄◄◄ Unbekannte Adresse oder ein Postfach, das gerade ein
    anderer abgleicht: nichts (die Meldung ist ein Anstoss, kein Inhalt). Gibt die Zahl
    neuer Nachrichten zurück."""
    if not ready():
        return 0
    mb = (db.query(Mailbox).filter(Mailbox.address == normalize_email(address),
                                   Mailbox.is_active.is_(True), Mailbox.problem.is_(None))
          .with_for_update(skip_locked=True).first())
    if mb is None:
        return 0
    if _left(db, mb):
        db.commit()
        return 0
    tokens: dict[int, Optional[str]] = {}
    new = _sync_one(db, mb, _ours(db), tokens)
    _mark_read(db, mb, tokens)
    db.commit()
    return new


def _sync_one(db: Session, mb: Mailbox, ours: mail_place.Own,
              tokens: Optional[dict[int, Optional[str]]] = None,
              deadline: Optional[float] = None) -> int:
    """Die neuen Mails eines Postfachs. **Eine Mail, die sich nicht verarbeiten lässt, hält
    den Abgleich nicht auf**: sie steht im Log, wird übersprungen, und der Stand rückt vor.
    Scheitert dagegen das **Holen** (Netz, Gmail), bleibt der Stand stehen – der nächste Lauf
    holt nach, was fehlt (schon Übernommenes erkennt er an der Gmail-Nummer)."""
    token = _token(mb, tokens)
    if not token:
        return 0
    ids, latest = _new_ids(token, mb.history_id, mb.synced_at)
    count = 0
    for gid in ids:
        if _over(deadline):
            latest = None       # der Stand bleibt stehen – der nächste Lauf holt den Rest
            break
        if mail_place.at(db, mb.channel, gid) is not None:
            continue
        r = _get(token, f"messages/{gid}", format="full")
        if r.status_code == 404:
            continue        # inzwischen gelöscht
        if r.status_code != 200:
            report.warn(f"MAILBOX fetch {mb.channel}/{gid}: {r.status_code}")
            latest = None
            break
        count += _ingest_one(db, mb, r.json(), ours)
    if latest:
        mb.history_id = latest
    mb.synced_at = clock.utcnow()
    return count


def _ingest_one(db: Session, mb: Mailbox, raw: dict[str, Any],
                ours: mail_place.Own) -> int:
    """Eine Mail in eigenem Savepoint – 1 = übernommen, 0 = übersprungen oder kaputt."""
    try:
        with db.begin_nested():
            return int(ingest(db, mb, raw, ours))
    except OperationalError:        # die Datenbank, nicht die Mail (Sperre, Verbindung): der Stand bleibt, der nächste Lauf holt sie
        raise
    except Exception as exc:        # eine kaputte Mail hält die übrigen nicht auf
        report.warn(f"MAILBOX skipped {mb.channel}/{raw.get('id')}: {exc!r}")
        return 0


def _mark_read(db: Session, mb: Mailbox,
               tokens: Optional[dict[int, Optional[str]]] = None) -> None:
    """►►► **Erledigt im ERP = gelesen in Gmail** – in diese eine Richtung. ◄◄◄

    Was hier beantwortet ist (dieselbe Ableitung wie im Verlauf, ``communication.answered``),
    verliert in Gmail sein «UNREAD», genau einmal (``read_marked``). Umgekehrt nicht:
    gelesen heisst nicht erledigt. Fehlt dem Postfach die Freigabe (vor dem Umstellen
    verbunden), bleibt alles, wie es ist – bis es neu verbunden wird."""
    from .communication import answered
    since = clock.utcnow() - MARK_WITHIN
    places = (db.query(MessageCopy).join(Message, Message.id == MessageCopy.message_id)
              .filter(MessageCopy.channel == mb.channel, MessageCopy.read_marked.is_(False),
                      Message.is_active.is_(True), Message.at >= since).all())
    if not places:
        return
    replied = answered(db, [c.message_id for c in places])     # einmal gefragt, nicht je Nachricht
    done = [c for c in places if c.message_id in replied]
    token = _token(mb, tokens) if done else None
    if not token:
        return
    try:
        r = httpx.post(f"{API}/messages/batchModify", timeout=20,
                       headers={"Authorization": f"Bearer {token}"},
                       json={"ids": [c.gmail_id for c in done], "removeLabelIds": ["UNREAD"]})
    except httpx.HTTPError:
        return
    if r.status_code in (200, 204):
        for c in done:
            c.read_marked = True
        db.flush()
    else:
        report.warn(f"MAILBOX mark-read {mb.channel} failed: {r.status_code}")


#: Wie viele Mails ein Nachholen höchstens bringt (Seiten zu 500) – was darüber liegt, holt
#: der nächste Lauf nicht mehr nach; das steht im Log.
CATCH_UP_MAX = 2000


def _catch_up(token: str, since: Optional[datetime]) -> tuple[list[str], Optional[str]]:
    """Gmail kennt den alten Stand nicht mehr: die Mails seit dem letzten Abgleich (ohne ihn: die
    letzten zwei Tage), seitenweise. Schon Übernommenes erkennt der Abgleich selbst."""
    query = f"after:{int(since.timestamp()) - 3600}" if since else "newer_than:2d"
    ids: list[str] = []
    page: Optional[str] = None
    while len(ids) < CATCH_UP_MAX:
        params: dict[str, Any] = {"q": query, "maxResults": 500}
        if page:
            params["pageToken"] = page
        listed = _get(token, "messages", **params)
        if listed.status_code != 200:
            return [], None
        data = listed.json()
        ids += [m["id"] for m in data.get("messages", [])]
        page = data.get("nextPageToken")
        if not page:
            break
    if page:
        report.warn(f"MAILBOX catch-up stopped at {len(ids)} mails")
    prof = _get(token, "profile")
    return list(reversed(ids)), (str(prof.json().get("historyId")) if prof.status_code == 200 else None)


def _new_ids(token: str, start: Optional[str], since: Optional[datetime] = None
             ) -> tuple[list[str], Optional[str]]:
    """Die neuen Mail-Ids seit ``start`` – beim ersten Mal keine (es zählt ab Verbinden)."""
    if not start:
        prof = _get(token, "profile")
        return [], str(prof.json().get("historyId")) if prof.status_code == 200 else None
    ids: list[str] = []
    page: Optional[str] = None
    latest = start
    while True:
        params: dict[str, Any] = {"startHistoryId": start, "historyTypes": ["messageAdded", "labelRemoved"]}
        if page:
            params["pageToken"] = page
        r = _get(token, "history", **params)
        if r.status_code == 404:        # Stand zu alt: alles seit dem letzten Abgleich nachholen
            return _catch_up(token, since)
        if r.status_code != 200:
            return [], None
        data = r.json()
        latest = str(data.get("historyId") or latest)
        for h in data.get("history", []):
            ids += [a["message"]["id"] for a in h.get("messagesAdded", [])]
            # Aus dem Spam geholt: beim Eintreffen übergangen, jetzt gehört sie dazu.
            ids += [a["message"]["id"] for a in h.get("labelsRemoved", []) if "SPAM" in a.get("labelIds", [])]
        page = data.get("nextPageToken")
        if not page:
            return list(dict.fromkeys(ids)), latest


def ingest(db: Session, mb: Mailbox, raw: dict[str, Any], ours: Optional[mail_place.Own] = None, *,
           wanted: bool = False) -> bool:
    """**Eine Gmail-Nachricht wird eine Nachricht.** ``False`` = keine neue: übersprungen, oder sie steht schon da (dann
    merkt sie sich auch dieses Postfach). Ein unbekannter Absender oder Empfänger wird Person (``people.ensure``).
    ``wanted``: ein Mensch holt sie selbst («Ins ERP holen») – dann fragt niemand den Filter."""
    labels = set(raw.get("labelIds") or [])
    payload = raw.get("payload") or {}
    head = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    ours = _ours(db) if ours is None else ours
    name, sender_addr = parseaddr(head.get("from", ""))
    sender_addr = normalize_email(sender_addr)
    if not sender_addr or labels & NEVER and not wanted:
        return False
    # Unser Postfach, das sie schrieb – was unter «Gesendet» liegt, ist von uns, gleich mit welcher Adresse («Senden als»).
    writer = ours.channel_of(sender_addr) or (mb.channel if "SENT" in labels else None)
    if writer is None and (back := bounce(payload, head)) is not None and _bounced(db, back):
        return False        # der Rückläufer selbst wird keine Nachricht – er steht an der Mail
    refs = answered_ids(head)
    rfc = (head.get("message-id") or "").strip()[:255] or None
    known = db.query(Message).filter(Message.rfc_id == rfc).first() if rfc else None
    box = dc.person_of(mb.channel)
    gone: set[int] = set()
    if known is not None and not known.is_active and not known.outgoing and (
            wanted or (known.personal and box not in known.personal)):
        # Geleert, und jetzt geholt, oder sie liegt auch beim Haus oder bei jemand anderem: die Kennung ist frei für die
        # neue Zeile – ohne die, die sie herausnahmen.
        gone = set(known.personal or []) - {box}
        known.rfc_id = None
        db.flush()
    elif known is not None:
        if wanted or known.personal is None or box not in mail_place.unwilling(db, sender_addr, [box] if box else []):
            _known(db, known, mb, raw, head, ours, writer)
        return False
    if writer is None and not wanted and not _wanted(db, mb, labels, head, sender_addr, payload, refs):
        return False
    if writer is not None and not _ours_to_tell(db, mb, writer, raw, head, labels, wanted):
        return False
    text, quote = text_and_quote(payload)
    if writer is not None and login_link.carries_code(text):
        return False        # ein Anmeldelink, dessen Notiz ``SENT`` fehlt: er meldet jeden an, der ihn liest
    text, quote = login_link.without_code(text), login_link.without_code(quote)
    who = mail_place.addressed(db, mb.channel, head, ours, sent=writer is not None)
    if writer is not None:
        who.house = who.house or (writer if dc.company_of(writer) is not None else None)
        who.ours |= {p for p in (dc.person_of(writer),) if p}
    else:
        gone |= mail_place.unwilling(db, sender_addr, who.ours - {box})
    who.ours -= gone
    # An uns: was von aussen kam, und was eine Person von uns nur an uns schreibt (weitergeleitet, an eine Kollegin).
    inbound = writer is None or (dc.person_of(writer) is not None and not who.to_outside
                                 and bool(who.to_house or who.roles["to"]))
    sender = (ensure(db, sender_addr, name).object_id if writer is None
              else dc.person_of(writer) or dc.company_of(writer) or dc.company_of(mb.channel))
    msg = Message(
        sender_object_id=sender, channel=who.house or mb.channel,
        subject=dc.subject_line(head.get("subject")) or dc.NO_SUBJECT,
        body=text[:MAX_BODY], quote=quote[:MAX_BODY] or None,
        at=datetime.fromtimestamp(int(raw.get("internalDate", 0)) / 1000, timezone.utc),
        created_by=None, rfc_id=rfc, attachments=_attachments(payload) or None, inbound=inbound,
        personal=who.personal, to_house=who.to_house)
    return _take(db, mb, msg, who, raw, refs)


def _take(db: Session, mb: Mailbox, msg: Message, who: mail_place.Addressed, raw: dict[str, Any],
          refs: list[str]) -> bool:
    """Schreiben, mit ihrem Ort – war ein paralleler Abgleich schneller, merkt sich seine Nachricht dieses Postfach."""
    from .communication import write
    rfc = msg.rfc_id
    try:
        with db.begin_nested():
            write(db, msg, who.roles, refs=refs, thread=(mb.channel, raw.get("threadId")))
            mail_place.place(db, msg.id, mb.channel, raw.get("id"), raw.get("threadId"))
    except IntegrityError:
        there = db.query(Message).filter(Message.rfc_id == rfc).first() if rfc else None
        if there is not None:
            mail_place.also_here(db, there, mb.channel, raw, who)
        return False
    return True


def _known(db: Session, msg: Message, mb: Mailbox, raw: dict[str, Any], head: dict[str, str], ours: mail_place.Own,
           writer: Optional[str]) -> None:
    """Dieselbe Mail in einem weiteren Postfach (oder im selben noch einmal)."""
    if msg.is_active:
        mail_place.also_here(db, msg, mb.channel, raw,
                             mail_place.addressed(db, mb.channel, head, ours, sent=writer is not None))


def _wanted(db: Session, mb: Mailbox, labels: set[str], head: dict[str, str], addr: str, payload: dict[str, Any],
            refs: list[str]) -> bool:
    """Gehört eine Mail von aussen ins ERP? Zuerst, was über den Absender entschieden ist, dann die Regel."""
    decided = mail_place.decision(db, mb.channel, addr)
    if decided is not None:
        return decided
    return belongs(labels, head, addr, payload, answer=_answers_us(db, refs), known=by_email(db, addr) is not None)


def _ours_to_tell(db: Session, mb: Mailbox, writer: str, raw: dict[str, Any], head: dict[str, str], labels: set[str],
                  wanted: bool) -> bool:
    """Eine Mail von uns kommt aus dem Postfach herein, in dem sie unter «Gesendet» liegt («Senden als»: nicht immer das
    ihrer Adresse) – aus einem anderen nur, wenn jenes gerade nicht abholt oder ein Mensch sie holt. Nie: was das ERP
    selbst schickte (steht schon da), und eine selbsttätige Antwort."""
    if _sent_by_us(db, mb.channel, raw.get("id")):
        return False
    if wanted:
        return True
    return not auto_reply(head) and ("SENT" in labels or writer == mb.channel or usable(db, writer) is None)


def _answers_us(db: Session, refs: list[str]) -> bool:
    """Antwortet eine Mail mit diesen Kennungen auf eine, die von uns hinausging?"""
    return bool(refs) and db.query(Message.id).filter(
        Message.rfc_id.in_(refs), Message.inbound.is_(False)).first() is not None


def _bounced(db: Session, back: Bounce) -> bool:
    """►►► **Ein Rückläufer steht an der Mail, die nicht ankam** (``mail.bounced``). ◄◄◄
    Einmal je Mail; im Verlauf dazu eine interne Nachricht an den, der sie geschrieben hat
    (sonst an den Inhaber des Postfachs) – wie beim Aufgeben des Versands (``_tell_writer``).
    Eine Mail ohne Nachricht im ERP (Anmeldelink, Newsletter-Bitte an eine blosse Adresse) bleibt still.
    ``False`` = er gilt keiner Mail im ERP – dann ist er eine gewöhnliche Mail."""
    from ..models import Log
    from . import log
    msg = db.query(Message).filter(Message.rfc_id.in_(back.ids),
                                   Message.inbound.is_(False)).first()
    if msg is None:
        return False
    if db.query(Log.id).filter(
            Log.event == "mail.bounced", Log.table_name == "messages",
            Log.row_key == str(msg.id)).first() is not None:
        return True
    log.event(db, "mail.bounced", None if msg.personal else msg.sender_object_id,
              {"recipients": back.recipients, "reason": back.reason},
              table="messages", row=msg.id)
    whom = f" an {back.recipients}" if back.recipients else ""
    why = f" Grund: {back.reason}" if back.reason else ""
    _tell_writer(db, msg, f"Diese Mail kam{whom} nicht an.{why} Bitte die Adresse prüfen.")
    report.warn(f"MAILBOX bounced {msg.id}: {back.reason}")
    return True


def attachment(db: Session, msg: Message, index: int) -> tuple[bytes, str, str]:
    """►►► **Ein Anhang, wie er gekommen ist** – ``(Bytes, Sorte, Name)``. ◄◄◄

    Ein Foto des Kontaktformulars liegt im Korb; ein Anhang einer Mail wird aus Gmail geholt
    (über das Postfach, in dem die Mail steht) – gesucht über seine Stelle in der Mail, bei
    einer älteren Nachricht über den Namen. Er wird ein Dokument erst mit der Freigabe."""
    items = msg.attachments or []
    if not 0 <= index < len(items):
        raise NotFound("Diesen Anhang gibt es nicht.")
    item = items[index]
    name = str(item.get("name") or "Anhang")
    if item.get("url"):
        from . import attachments as korb
        token = str(item["url"]).rsplit("/", 1)[-1]
        att = korb.get_by_token(db, token)
        return korb.bytes_of(att), att.mime, name
    token, gid = _where(db, msg)
    if token is None:
        raise Conflict(f"Der Anhang «{name}» liegt in Gmail – das Postfach ist gerade nicht verbunden.")
    raw, mime = _file(token, gid, item)
    return raw, mime, name


def proven(db: Session, msg: Message, addr: str) -> bool:
    """Ist der Absender dieser Mail bestätigt (``mail_parse.proven``)? Ohne Mail in Gmail (Formular) nie."""
    token, gid = _where(db, msg)
    if token is None:
        return False
    got = _get(token, f"messages/{gid}", format="metadata", metadataHeaders="Authentication-Results")
    got.raise_for_status()
    return mail_parse.proven((got.json().get("payload") or {}).get("headers") or [], addr)


def _where(db: Session, msg: Message) -> tuple[Optional[str], str]:
    """Ein Ort, an dem die Mail gerade zu lesen ist: ``(Zugang, Gmail-Nummer)`` – zuerst das Postfach ihres Kanals."""
    for c in sorted(mail_place.copies(db, [msg.id]).get(msg.id, []), key=lambda c: c.channel != msg.channel):
        mb = usable(db, c.channel)
        token = _access(mb) if mb is not None else None
        if token:
            return token, c.gmail_id
    return None, ""


def _file(token: str, gid: str, item: dict[str, Any]) -> tuple[bytes, str]:
    """Die Bytes eines Anhangs und seine Sorte (am Inhalt, ``file_text.sniff``) – ``item`` wie in ``messages.attachments``."""
    name = str(item.get("name") or "Anhang")
    try:
        full = _get(token, f"messages/{gid}", format="full").json()
        part = next((p for p in _parts(full.get("payload") or {}) if p.get("filename") and (
            p.get("partId") == item.get("part") if item.get("part") else p.get("filename") == name)),
            None)
        if part is None:
            raise NotFound(f"Den Anhang «{name}» gibt es in Gmail nicht mehr.")
        body = part.get("body") or {}
        data = body.get("data") or (_get(token, f"messages/{gid}/attachments/"
                                            f"{body.get('attachmentId')}").json().get("data") or "")
    except httpx.HTTPError:
        raise Unavailable(f"Gmail antwortet gerade nicht – «{name}» später öffnen.")
    raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    return raw, file_text.sniff(raw, str(part.get("mimeType") or item.get("mime") or ""))


# ---------------------------------------------------------------------------
# Senden
# ---------------------------------------------------------------------------

def assert_may_send(db: Session, channel: str, sender: UserProfile) -> None:
    """Hinaus geht nur, was ein verbundenes Postfach hat – und aus einem persönlichen schreibt nur die Person selbst."""
    person = dc.person_of(channel)
    if person is not None and (sender is None or sender.object_id != person or not policy.is_staff(sender)):
        raise Forbidden("Von einer persönlichen Adresse schreibt nur die Person selbst.")
    if usable(db, channel) is None:
        raise Invalid(f"Das Postfach «{address_of(db, channel)}» ist nicht "
                                        f"verbunden – erst verbinden, dann senden.")


#: So oft wird eine Mail versucht, die Gmail abweist; danach bleibt sie liegen, und der Grund
#: steht als interne Nachricht im Verlauf (``_give_up``).
MAX_ATTEMPTS = 3


def send_after(db: Session) -> None:
    """►►► **Was diese Handlung an Mails hinausgibt, geht nach dem Speichern hinaus** ◄◄◄
    (``core/outside.after``) – über den gewöhnlichen Versand (``send_due``) in eigener Sitzung.
    Wird die Handlung verworfen, geht nichts hinaus; scheitert der Versand, bleibt die Mail
    ``outgoing`` und der Abgleich holt nach. Jede Stelle, die eine Mail ``outgoing`` schreibt,
    ruft das."""
    if ready():
        outside.after(db, _send_due_alone)


def _send_due_alone() -> None:
    from ..core.actor import system_session
    s = system_session("job")
    try:
        send_due(s)
        s.commit()
    finally:
        s.close()


def send_due(db: Session, tokens: Optional[dict[int, Optional[str]]] = None,
             deadline: Optional[float] = None) -> int:
    """Was hinaus muss und dessen Zeitpunkt da ist (auch ein früher gescheiterter Versand) –
    **nur über ein verbundenes Postfach ohne Störung**: eine Mail an einem getrennten oder
    abgelaufenen Postfach wartet, ohne die übrigen aufzuhalten.

    **Jede Mail geht genau einmal hinaus.** Sie wird einzeln gesperrt (``SKIP LOCKED`` –
    ein zweiter Abgleich aus einem anderen Tab überspringt sie), gesendet und **sofort**
    festgeschrieben. Gibt zurück, wie viele hinausgingen."""
    db.commit()     # was der Abgleich bis hier geschrieben hat, steht – unabhängig vom Versand
    ready_boxes = select(Mailbox.channel).where(Mailbox.is_active.is_(True),
                                                Mailbox.problem.is_(None))
    ids = [i for (i,) in db.query(Message.id).filter(
        Message.outgoing.is_(True), Message.is_active.is_(True),
        Message.at <= clock.utcnow(), Message.channel.in_(ready_boxes))
        .order_by(Message.group_id.isnot(None), Message.at, Message.id).limit(20)]     # Rundschreiben zuletzt
    sent = 0
    for mid in ids:
        if _over(deadline):
            break       # die übrigen gehen mit dem nächsten Lauf
        msg = (db.query(Message).filter(Message.id == mid, Message.outgoing.is_(True))
               .with_for_update(skip_locked=True).first())
        if msg is None:
            continue    # versendet oder gerade in Arbeit bei einem anderen Abgleich
        try:
            sent += bool(send(db, msg, tokens))
            db.commit()
        except Exception as exc:    # eine kaputte Mail hält die übrigen nicht auf
            db.rollback()
            report.warn(f"MAILBOX send {mid} failed: {exc!r}")
            _failed_after_error(db, mid, exc)
    return sent


def _failed_after_error(db: Session, mid: int, exc: Exception) -> None:
    broken = db.query(Message).filter(Message.id == mid, Message.outgoing.is_(True)).first()
    if broken is None:
        return
    try:
        _failed(db, broken, f"Die Mail liess sich nicht bauen ({type(exc).__name__}).")
        db.commit()
    except Exception as again:      # noqa: BLE001 – steht im Log, der Lauf geht weiter
        db.rollback()
        report.warn(f"MAILBOX send {mid} not recorded: {again!r}")


def _failed(db: Session, msg: Message, reason: str) -> None:
    """Ein Fehlversuch – gezählt im Log (Ereignis ``mail.send_failed``, eines je Versuch).
    Nach ``MAX_ATTEMPTS`` gibt der Versand auf (``_give_up``)."""
    from ..models import Log
    from . import log
    log.event(db, "mail.send_failed", None if msg.personal else msg.sender_object_id, {"reason": reason[:500]},
              table="messages", row=msg.id)
    mine = (Log.table_name == "messages", Log.row_key == str(msg.id))
    since = db.query(func.max(Log.id)).filter(Log.event == "mail.resend", *mine).scalar() or 0
    tries = db.query(Log.id).filter(Log.event == "mail.send_failed", Log.id > since,
                                    *mine).count()
    if tries >= MAX_ATTEMPTS:
        _give_up(db, msg, reason)


def _give_up(db: Session, msg: Message, reason: str) -> None:
    """**Nichts scheitert still**: die Mail wartet nicht mehr (``outgoing`` aus), und im
    Verlauf steht unter ihrem Betreff eine interne Nachricht mit dem Grund (``_tell_writer``)."""
    from . import log
    msg.outgoing = False
    log.event(db, "mail.gave_up", None if msg.personal else msg.sender_object_id, {"reason": reason[:500]},
              table="messages", row=msg.id)
    _tell_writer(db, msg, f"Diese Mail ging nach {MAX_ATTEMPTS} Versuchen nicht hinaus: {reason} "
                          f"Bitte prüfen und neu senden.")
    report.warn(f"MAILBOX gave up on {msg.id}: {reason}")


def _tell_writer(db: Session, msg: Message, body: str) -> None:
    """►►► **Eine Mail kam nicht an – das steht im Verlauf** (Rückläufer und Aufgeben, EINE
    Stelle). ◄◄◄ Eine interne Nachricht unter ihrem Betreff an den, der sie geschrieben hat
    (sonst an den Inhaber des Postfachs, sonst an ihre Absenderin), betreffend ihre Empfänger."""
    from .communication import write
    mb = active(db, msg.channel)
    writer = db.query(UserProfile.object_id).filter(
        UserProfile.id == msg.created_by).scalar() if msg.created_by else None
    to = writer or (mb.owner_object_id if mb is not None else msg.sender_object_id)
    about = [p.object_id for p in db.query(MessageParty).filter(
        MessageParty.message_id == msg.id, MessageParty.role.in_(("to", "cc", "bcc"))).all()]
    note = Message(sender_object_id=to, channel="intern", subject=msg.subject, body=body,
                   at=clock.utcnow(), created_by=None, viewers=msg.viewers, personal=msg.personal)
    write(db, note, {"to": [to], "cc": [], "bcc": [], "about": about})


def may_reach(person: UserProfile) -> bool:
    """►►► **Darf eine Mail von hier an diese Person hinaus?** ◄◄◄ In der Produktion immer. Eine Testumgebung trägt den Inhalt
    der Produktion (``scripts/copy-prod-to-dev.sh``), also echte Kunden: sie schreibt nur, wer sich hier selbst angemeldet hat."""
    return get_settings().app_env.lower() == "production" or has_login(person)


def _held_back(db: Session, msg: Message, roles: dict[str, list[int]]) -> bool:
    """Eine Mail der Testumgebung an jemanden, den sie nicht erreichen darf, geht nicht hinaus – sofort und sichtbar im Verlauf."""
    ids = {i for role in ("to", "cc", "bcc") for i in roles.get(role) or []}
    closed = [u.display_name for u in db.query(UserProfile).filter(UserProfile.object_id.in_(ids)).order_by(UserProfile.id)
              if not may_reach(u)]
    if not closed:
        return False
    from . import log
    msg.outgoing = False
    log.event(db, "mail.gave_up", None if msg.personal else msg.sender_object_id, {"reason": "Testumgebung"},
              table="messages", row=msg.id)
    _tell_writer(db, msg, f"Testumgebung: Diese Mail ging absichtlich nicht hinaus. «{', '.join(closed)}» hat sich hier nie "
                          f"angemeldet und könnte ein echter Kunde sein.")
    return True


def send(db: Session, msg: Message,
         tokens: Optional[dict[int, Optional[str]]] = None) -> bool:
    """Eine Mail über das Postfach ihres Kanals hinausschicken – im Faden, auf den sie
    antwortet. Scheitert es, bleibt ``outgoing`` stehen, und der nächste Abgleich versucht
    es wieder; nichts geht still verloren.

    ►►► **Ein Newsletter fragt die Einwilligung beim Senden noch einmal** ◄◄◄ – wer sich
    zwischen Schreiben und Senden abgemeldet hat, bekommt ihn nicht: die Nachricht wird
    zurückgezogen (Soft-Delete), sie ging ja nie hinaus."""
    from . import communication, sending
    if msg.newsletter and not _consents(db, msg):
        msg.outgoing, msg.is_active = False, False
        db.flush()
        return False
    mb = usable(db, msg.channel)
    token = _token(mb, tokens) if mb is not None else None
    if not token:
        return False
    if (gone := _went_out(db, msg)) is not None:
        msg.outgoing = False        # draussen ist sie schon – nur das Speichern danach scheiterte
        mail_place.place(db, msg.id, msg.channel, gone)
        return False
    roles = communication._roles(db, [msg.id])[msg.id]
    if _held_back(db, msg, roles):
        return False
    lost = sending.address_problem(db, roles)
    if lost:                    # die Adresse wurde seit dem Schreiben geleert
        _failed(db, msg, lost[1])
        return False
    parent = _parent(db, msg)
    mime = _mime(db, mb, msg, parent)
    body: dict[str, Any] = {"raw": base64.urlsafe_b64encode(mime.as_bytes()).decode()}
    if parent is not None and (thread := next((c.thread_id for c in mail_place.copies(db, [parent.id]).get(parent.id, [])
                                               if c.channel == msg.channel and c.thread_id), None)):
        body["threadId"] = thread
    # Doppelt ginge sie nur, stürbe der Dienst zwischen Gmails Antwort und ``_note_sent`` (wenige
    # Millisekunden). Nachfragen kann man Gmail nicht: es kennt die Mail erst unter seiner eigenen
    # Kennung (das frühere ``rfc822msgid:`` fand nie etwas).
    sent, reason = _post(token, body, str(msg.id))
    if sent is None:
        _failed(db, msg, reason)
        return False
    # Ab hier IST die Mail draussen: nichts darf mehr werfen, sonst bliebe ``outgoing``
    # stehen und der nächste Abgleich schickte sie ein zweites Mal.
    _note_sent(db, msg.channel, sent.get("id"), msg.id)
    msg.outgoing = False
    msg.subject = msg.subject or mime["Subject"] or None
    mail_place.place(db, msg.id, msg.channel, sent.get("id"), sent.get("threadId"))
    db.flush()
    _keep_rfc(db, msg, _gmail_message_id(token, sent.get("id")))
    return True


def _keep_rfc(db: Session, msg: Message, rfc: Optional[str]) -> None:
    """Gmails Kennung an die gesendete Mail – im eigenen Savepoint: trägt sie schon eine andere Nachricht (dieselbe Mail,
    aus einem zweiten Postfach abgeholt), bleibt der Versand trotzdem gespeichert."""
    if rfc is None:
        return
    try:
        with db.begin_nested():
            msg.rfc_id = rfc
            db.flush()
    except IntegrityError:
        db.refresh(msg)
        report.warn(f"MAILBOX Message-ID of {msg.id} is already known")


def _went_out(db: Session, msg: Message) -> Optional[str]:
    """►► **Ging diese Mail schon hinaus?** – Gmails Nummer aus der Notiz ``SENT``, sonst ``None``. ◄◄ Die Notiz steht in
    eigener Sitzung; scheitert danach das Speichern der Nachricht, wartet sie zwar noch, geht aber nie ein zweites Mal."""
    from ..models import Log
    return db.query(Log.payload["gmail_id"].astext).filter(
        Log.event == SENT, Log.payload["message"].astext == str(msg.id)).limit(1).scalar()


def _post(token: str, body: dict[str, Any], what: str
          ) -> tuple[Optional[dict[str, Any]], str]:
    """Eine Mail an Gmail übergeben – ``(Antwort, "")`` mit ``id``/``threadId``, oder
    ``(None, Grund)``: nicht hinausgegangen (steht im Log)."""
    try:
        r = httpx.post(f"{API}/messages/send", json=body, timeout=30,
                       headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as exc:
        report.warn(f"MAILBOX send {what} failed: {exc!r}")
        return None, "Gmail war nicht erreichbar."
    if r.status_code != 200:
        report.warn(f"MAILBOX send {what} failed: {r.status_code} {r.text[:200]}")
        return None, f"Gmail hat sie abgewiesen ({r.status_code})."
    try:
        return r.json(), ""
    except ValueError:
        return {}, ""


def send_direct(db: Session, channel: str, to: str, subject: str, mail: Any) -> bool:
    """Eine fertige Mail (``mail_layout.Mail``) an eine **Adresse ohne Person** – nur für den
    Anmeldelink (``login_link``). Ohne Person gibt es keinen Verlauf; ``False`` = nicht
    hinausgegangen."""
    mb = usable(db, channel)
    token = _access(mb) if mb is not None else None
    if not token:
        return False
    from . import mail_layout as layout
    mime = EmailMessage()
    mime["From"] = formataddr((layout.sender_name(None), mb.address))
    mime["To"] = to
    mime["Subject"] = subject
    mime.set_content(mail.text)     # die Kennung vergibt Gmail selbst (``SENT``)
    mime.add_alternative(mail.html, subtype="html")
    raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()
    sent = _post(token, {"raw": raw}, f"an «{to}»")[0]
    if sent is None:
        return False
    _note_sent(db, channel, sent.get("id"))
    return True


#: ►►► **Was das ERP über Gmail schickt, erkennt es an Gmails eigener Nummer.** ◄◄◄ Eine eigene
#: ``Message-ID`` mitzugeben nützt nichts: Gmail ersetzt sie beim Senden (gemessen 14.12.2026,
#: aus ``<…@mail.inexxio>`` wurde ``<CA…@mail.gmail.com>``). Ohne diese Notiz holte der Abgleich
#: die gesendete Mail aus «Gesendet» herein – eine zweite Zeile, und bei einer Mail an eine
#: blosse Adresse eine Person für den Empfänger (Bots auf dem Newsletter-Feld, 14.12.2026).
SENT = "mail.sent"


def _note_sent(db: Session, channel: str, gmail_id: Optional[str], message: Optional[int] = None) -> None:
    """Gmails Nummer **sofort** festhalten – in eigener Sitzung, gespeichert, bevor Gmail den
    Abgleich anstösst (Push kommt nach 1–2 s, die eigene Sitzung speichert erst danach).
    Scheitert es, ist die Mail trotzdem hinaus – gemeldet als Warnung; der Abgleich erkennt
    sie dann an der Gmail-Nummer der Nachricht, sobald diese gespeichert ist; eine Mail an eine
    blosse Adresse käme dann herein wie eine, die jemand direkt in Gmail schrieb."""
    if not gmail_id:
        return
    from ..core.database import ACTOR_KEY, SessionLocal
    from . import log
    s = SessionLocal()
    try:
        who = db.info.get(ACTOR_KEY) or {}
        act(s, who.get("kind") or "system", who.get("id"), who.get("source") or "job")
        log.event(s, SENT, None, {"channel": channel, "gmail_id": gmail_id,
                                  **({"message": message} if message else {})})
        s.commit()
    except Exception as exc:        # die Mail ist draussen – das darf hier nicht mehr werfen
        s.rollback()
        report.warn(f"MAILBOX sent not noted {channel}/{gmail_id}: {exc!r}")
    finally:
        s.close()


def _sent_by_us(db: Session, channel: str, gmail_id: Optional[str]) -> bool:
    """Hat das ERP diese Mail geschickt (``_note_sent``)?"""
    from ..models import Log
    return bool(gmail_id) and db.query(Log.id).filter(
        Log.event == SENT, Log.payload["channel"].astext == channel,
        Log.payload["gmail_id"].astext == gmail_id).first() is not None


def _consents(db: Session, msg: Message) -> bool:
    from .newsletter import subscribed
    to = [p.object_id for p in db.query(MessageParty).filter(
        MessageParty.message_id == msg.id, MessageParty.role == "to").all()]
    return bool(to) and subscribed(db, to) == set(to)


def _gmail_message_id(token: str, gmail_id: Optional[str]) -> Optional[str]:
    """**Die ``Message-ID``, die Gmail der Mail gab** – sie trägt den Faden (``In-Reply-To``,
    ``References``) und ordnet Rückläufer zu. Gmail vergibt sie selbst; geht das Lesen nicht,
    ``None`` – die Mail ist trotzdem draussen, nur ohne Faden (gemeldet)."""
    if not gmail_id:
        return None
    try:
        r = _get(token, f"messages/{gmail_id}", format="metadata", metadataHeaders="Message-ID")
        head = {h["name"].lower(): h["value"] for h in
                (r.json().get("payload") or {}).get("headers", [])} if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        head = {}
    rfc = (head.get("message-id") or "").strip()[:255] or None
    if rfc is None:
        report.warn(f"MAILBOX no Message-ID for {gmail_id}")
    return rfc


def _parent(db: Session, msg: Message) -> Optional[Message]:
    found = _thread(db, msg)
    return found[-1] if found else None


#: So viele frühere Mails nennt eine Antwort in ``References`` – genug für jeden Faden.
THREAD_MAX = 20


def _thread(db: Session, msg: Message) -> list[Message]:
    """**Der Faden, in dem eine Mail hinausgeht** – wie bei Gmail über den Betreff: die
    jüngste frühere Mail mit **demselben Anliegen** (``domain.topic``), die eine
    ``Message-ID`` trägt und an der einer der Empfänger beteiligt ist. Ohne Betreff gibt
    es keinen Faden – eine neue Mail beginnt einen. Die älteste zuerst, die jüngste ist die,
    auf die sie antwortet (``_parent``)."""
    key = dc.topic(msg.subject)
    if not key:
        return []
    people = {p.object_id for p in db.query(MessageParty).filter(
        MessageParty.message_id == msg.id, MessageParty.role.in_(("to", "cc"))).all()}
    if not people:
        return []
    involved = select(MessageParty.message_id).where(MessageParty.object_id.in_(people))
    # Eine Mail des Hauses nennt nie eine persönliche; eine persönliche nur, was ihre Schreiberin sieht.
    seen = (Message.personal.is_(None) if msg.personal is None
            else or_(Message.personal.is_(None), any_(Message.personal) == msg.sender_object_id))
    return (db.query(Message).filter(seen,
        Message.id != msg.id, Message.is_active.is_(True), Message.rfc_id.isnot(None),
        Message.at <= msg.at, Message.topic == key,
        or_(Message.sender_object_id.in_(people), Message.id.in_(involved)))
        .order_by(Message.at.desc()).limit(THREAD_MAX).all())[::-1]


def _mime(db: Session, mb: Mailbox, msg: Message, parent: Optional[Message]) -> EmailMessage:
    """Die Mail – **in der einen Vorlage des Hauses** (``mail_layout``): als Text und als
    HTML, unterschrieben mit dem Menschen im Namen der Gesellschaft."""
    from . import mail_layout as layout, outbox
    if not msg.html:        # wartete schon, bevor jede Mail beim Anlegen gebaut wurde
        outbox.build(db, msg)
    parties = db.query(MessageParty).filter(MessageParty.message_id == msg.id).all()
    people = {u.object_id: u for u in db.query(UserProfile).filter(
        UserProfile.object_id.in_({p.object_id for p in parties})).all()}
    signer = outbox.signer(db, msg)
    mime = EmailMessage()
    mime["From"] = formataddr((layout.sender_name(signer), mb.address))
    for role, header in (("to", "To"), ("cc", "Cc"), ("bcc", "Bcc")):
        addrs = [formataddr((people[p.object_id].display_name,
                             people[p.object_id].email))
                 for p in parties if p.role == role and p.object_id in people]
        if addrs:
            mime[header] = ", ".join(addrs)
    mime["Subject"] = msg.subject or ""
    if parent is not None:
        # Der ganze Faden (RFC 5322): so zeigt auch Outlook beim Kunden den Verlauf.
        mime["In-Reply-To"] = parent.rfc_id
        mime["References"] = " ".join(m.rfc_id for m in _thread(db, msg) if m.rfc_id)
    # Gebaut beim Anlegen (``outbox.build``): ``html`` geht hinaus, ``body`` ist sein Inhalt.
    # Der Textteil sagt dasselbe wie das HTML: Abmeldelink und der Gruss, wie der Mensch ihn liess.
    lang = layout.language_of(msg.html)
    off = _unsubscribe(mime, parties, lang) if msg.newsletter else None
    mime.set_content(layout.text(msg.subject or "", msg.body or "", outbox.firm(db, msg.channel), signer, off, lang,
                                 layout.Extra(closing=layout.closing_of(msg.html))))
    html, pictures = layout.carried(msg.html or "")
    mime.add_alternative(html, subtype="html")
    for name, raw in pictures.items():
        mime.get_payload()[-1].add_related(raw, "image", "jpeg", cid=f"<{name}>", filename=name, disposition="inline")
    return mime


def _unsubscribe(mime: EmailMessage, parties: list[MessageParty], lang: str):
    """Der Abmeldelink eines Newsletters: im Fuss **und** als Kopf, damit das Mailprogramm
    selbst «Abbestellen» anbietet (RFC 2369/8058, von Gmail und Yahoo verlangt)."""
    from .newsletter import footer
    to = next(p.object_id for p in parties if p.role == "to")
    off = footer(to, lang)
    mime["List-Unsubscribe"] = f"<{off.url}>"
    mime["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    return off


# ---------------------------------------------------------------------------
# Auskunft
# ---------------------------------------------------------------------------

def status(db: Session, actor: UserProfile, company_id: Optional[int] = None, person_id: Optional[int] = None
           ) -> list[dict[str, Any]]:
    """Das Postfach einer eigenen Gesellschaft (``company_id``) oder das persönliche (``person_id``, nur die Person
    selbst sieht es) – mit Adresse, Zustand und ob dieser Betrachter verbinden darf. Sonst: keines."""
    keys = [dc.company(company_id)] if (
        company_id is not None and company(db, dc.company(company_id))) else []
    if person_id is not None and policy.is_staff(actor) and actor.object_id == person_id:
        keys.append(dc.person(person_id))
    out = []
    for key in keys:
        mb = active(db, key)
        out.append({"channel": key, "address": address_of(db, key),
                    "connected": mb is not None and not mb.problem,
                    "problem": mb.problem if mb is not None else None,
                    "may_connect": ready() and may_connect(actor, key),
                    "may_read": mb is not None and not mb.problem and may_connect(actor, key)})
    return out


def gmail_url(address: str, copy: MessageCopy) -> str:
    return f"https://mail.google.com/mail/?authuser={address}#all/{copy.thread_id or copy.gmail_id}"
