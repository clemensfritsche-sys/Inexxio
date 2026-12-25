"""►►► **Das Postfach – Gmail ist der Speicher, das ERP der Verlauf.** ◄◄◄

Drei Dinge, und jedes an genau einer Stelle:

* **Verbinden** (``connect_url`` → Google → ``callback``): je Kanal ein Postfach, OAuth
  mit dauerhaftem Zugang. **Jede eigene Gesellschaft hat eines** (``c<Objektnummer>``),
  und ►►► **ihre Kontakt-E-Mail IST seine Adresse** ◄◄◄ – gesetzt allein durch das
  Verbinden, geleert allein durch das Trennen. Verbunden am **Firmen-Datensatz** (nur ein
  Admin). **Persönliche Postfächer gibt es nicht.**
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
from email.utils import formataddr, getaddresses, parseaddr
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.actor import act
from ..core import outside, signed
from ..core.config import get_settings
from ..domain import communication as dc
from ..models import Mailbox, Message, MessageParty, UserProfile
from .people import by_email, by_object_id, ensure, normalize_email
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound, Unavailable
from ..domain import policy
from . import login_link
from .mail_parse import (MAX_BODY, NEVER, Bounce, _attachments, _parts, answered_ids, belongs, bounce,
                         text_and_quote)
from ..core import report
from ..core import clock

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
#: ``gmail.modify`` statt ``readonly``: erledigt im ERP heisst gelesen im Postfach
#: (``_mark_read``) – dafür muss das ERP das Label «UNREAD» entfernen dürfen.
#: ``userinfo.profile`` braucht heute nichts mehr (das Bild der Unterschrift ist fest, ``mail_layout.SIGNET``);
#: bestehende Verbindungen tragen es.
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
    return channel


def _ours(db: Session) -> dict[str, Optional[int]]:
    """Eigene Adresse → die Gesellschaft, die dahinter schreibt (Objektnummer). **Was von
    einer eigenen Adresse hinausgeht, schreibt die Gesellschaft** – nicht der Mensch, der
    das Postfach verbunden hat; wer es in Gmail tippte, weiss das ERP nicht."""
    out: dict[str, Optional[int]] = dict(_company_addresses(db))
    for mb in db.query(Mailbox).filter(Mailbox.is_active.is_(True)).all():
        out[mb.address] = dc.company_of(mb.channel)
    return out


# ---------------------------------------------------------------------------
# Verbinden
# ---------------------------------------------------------------------------

def may_connect(actor: UserProfile, channel: str) -> bool:
    """Ein Postfach gibt es nur je eigener Gesellschaft – und verbinden darf es ein Admin."""
    return dc.company_of(channel) is not None and policy.may(actor, "mailbox.connect")


def _assert_may(db: Session, actor: UserProfile, channel: str) -> None:
    if not dc.is_mail(channel):
        raise Invalid(f"«{channel}» ist kein Postfach.")
    if dc.company_of(channel) is not None and company(db, channel) is None:
        raise NotFound(f"«{dc.company_of(channel)}» ist keine eigene "
                                        f"Gesellschaft – nur sie hat ein Postfach.")
    if not may_connect(actor, channel):
        raise Forbidden("Das Postfach einer Gesellschaft verbindet ein Admin.")


def _redirect_uri() -> str:
    return get_settings().frontend_base_url.rstrip("/") + CALLBACK


def connect_url(db: Session, channel: str, actor: UserProfile) -> str:
    if not ready():
        raise NotFound("Es ist keine Postfach-Anbindung eingerichtet.")
    _assert_may(db, actor, channel)
    hint = company_address(db, channel)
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
    if mb is None:
        return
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
    """Alle verbundenen Postfächer abgleichen und Fälliges senden. Gibt die Zahl neuer
    und die Zahl versendeter Nachrichten zurück. Ein Postfach, das gerade ein anderer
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
    boxes = (db.query(Mailbox)
             .filter(Mailbox.is_active.is_(True), Mailbox.problem.is_(None))
             .with_for_update(skip_locked=True).all())
    new = 0
    ours = _ours(db)
    tokens: dict[int, Optional[str]] = {}
    for mb in boxes:
        if _over(deadline):
            break
        watch(db, mb, tokens)
        try:        # ein gestörtes Postfach hält die übrigen und den Versand nicht auf
            with db.begin_nested():
                new += _sync_one(db, mb, ours, tokens, deadline)
                if not _over(deadline):     # sonst holt es der nächste Lauf nach
                    _mark_read(db, mb, tokens)
        except Exception as exc:
            report.warn(f"MAILBOX sync {mb.channel} failed: {exc!r}")
    sent = send_due(db, tokens, deadline)
    db.commit()
    return new, sent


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
    tokens: dict[int, Optional[str]] = {}
    new = _sync_one(db, mb, _ours(db), tokens)
    _mark_read(db, mb, tokens)
    db.commit()
    return new


def _sync_one(db: Session, mb: Mailbox, ours: dict[str, Optional[int]],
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
        if db.query(Message.id).filter(Message.channel == mb.channel,
                                       Message.gmail_id == gid).first():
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
                ours: dict[str, Optional[int]]) -> int:
    """Eine Mail in eigenem Savepoint – 1 = übernommen, 0 = übersprungen oder kaputt."""
    try:
        with db.begin_nested():
            return int(ingest(db, mb, raw, ours))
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
    msgs = db.query(Message).filter(
        Message.channel == mb.channel, Message.gmail_id.isnot(None),
        Message.read_marked.is_(False), Message.is_active.is_(True),
        Message.at >= since).all()
    if not msgs:
        return
    replied = answered(db, [m.id for m in msgs])     # einmal gefragt, nicht je Nachricht
    done = [m for m in msgs if m.id in replied]
    token = _token(mb, tokens) if done else None
    if not token:
        return
    try:
        r = httpx.post(f"{API}/messages/batchModify", timeout=20,
                       headers={"Authorization": f"Bearer {token}"},
                       json={"ids": [m.gmail_id for m in done], "removeLabelIds": ["UNREAD"]})
    except httpx.HTTPError:
        return
    if r.status_code in (200, 204):
        for m in done:
            m.read_marked = True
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
        params: dict[str, Any] = {"startHistoryId": start, "historyTypes": "messageAdded"}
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
        page = data.get("nextPageToken")
        if not page:
            return list(dict.fromkeys(ids)), latest


def ingest(db: Session, mb: Mailbox, raw: dict[str, Any],
           ours: Optional[dict[str, Optional[int]]] = None) -> bool:
    """**Eine Gmail-Nachricht wird eine Nachricht.** ``False`` = übersprungen. Ein
    unbekannter Absender oder Empfänger wird Person (``people.ensure``)."""
    from .communication import write
    labels = set(raw.get("labelIds") or [])
    payload = raw.get("payload") or {}
    head = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    ours = _ours(db) if ours is None else ours
    name, sender_addr = parseaddr(head.get("from", ""))
    sender_addr = normalize_email(sender_addr)
    inbound = sender_addr not in ours
    back = bounce(payload, head) if inbound and not labels & NEVER else None
    if back is not None and _bounced(db, back):
        return False        # der Rückläufer selbst wird keine Nachricht – er steht an der Mail
    refs = answered_ids(head)
    if labels & NEVER or not sender_addr or (inbound and not belongs(
            labels, head, sender_addr, payload, answer=_answers_us(db, refs),
            known=by_email(db, sender_addr) is not None)):
        return False
    rfc = (head.get("message-id") or "").strip()[:255] or None
    if rfc and db.query(Message.id).filter(Message.rfc_id == rfc).first():
        return False
    if not inbound and _sent_by_us(db, mb.channel, raw.get("id")):
        return False        # das ERP hat sie geschickt (``SENT``) – sie steht schon da oder soll nicht
    text, quote = text_and_quote(payload)
    if not inbound and login_link.carries_code(text):
        return False        # ein Anmeldelink, dessen Notiz ``SENT`` fehlt: er meldet jeden an, der ihn liest
    text, quote = login_link.without_code(text), login_link.without_code(quote)
    sender = (ensure(db, sender_addr, name).object_id if inbound
              else ours.get(sender_addr) or dc.company_of(mb.channel))
    roles = _recipients(db, head, ours)
    msg = Message(
        sender_object_id=sender, channel=mb.channel,
        subject=dc.subject_line(head.get("subject")) or dc.NO_SUBJECT,
        body=text[:MAX_BODY], quote=quote[:MAX_BODY] or None,
        at=datetime.fromtimestamp(int(raw.get("internalDate", 0)) / 1000, timezone.utc),
        created_by=None, gmail_id=raw.get("id"), thread_id=raw.get("threadId"),
        rfc_id=rfc, attachments=_attachments(payload) or None, inbound=inbound)
    try:
        with db.begin_nested():
            write(db, msg, roles, refs=refs)
    except IntegrityError:
        return False        # ein paralleler Abgleich war schneller – dieselbe Mail
    return True


def _answers_us(db: Session, refs: list[str]) -> bool:
    """Antwortet eine Mail mit diesen Kennungen auf eine, die von uns hinausging?"""
    return bool(refs) and db.query(Message.id).filter(
        Message.rfc_id.in_(refs), Message.inbound.is_(False)).first() is not None


#: Eine Mail an mehr Empfänger legt keine Personen an – verknüpft werden die, die es schon gibt.
MANY = 20


def _recipients(db: Session, head: dict[str, str], ours: dict[str, Optional[int]]) -> dict[str, list[int]]:
    """An und Cc als Personen – ohne unsere eigenen Adressen; eine unbekannte wird Person, ausser es sind mehr als
    ``MANY``."""
    found = {role: [(normalize_email(a), n) for n, a in getaddresses([head.get(role, "")])] for role in ("to", "cc")}
    found = {role: [(a, n) for a, n in pairs if a and "@" in a and a not in ours] for role, pairs in found.items()}
    count = len({a for pairs in found.values() for a, _ in pairs})
    roles: dict[str, list[int]] = {"to": [], "cc": [], "bcc": [], "about": []}
    for role, pairs in found.items():
        for addr, name in pairs:
            person = ensure(db, addr, name) if count <= MANY else by_email(db, addr)
            if person is not None and person.object_id:
                roles[role].append(person.object_id)
    if count > MANY:
        report.info(f"MAILBOX mail to {count} addresses: only known people linked")
    return roles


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
    log.event(db, "mail.bounced", msg.sender_object_id,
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
    mb = usable(db, msg.channel)
    token = _access(mb) if mb is not None and msg.gmail_id else None
    if token is None:
        raise Conflict(f"Der Anhang «{name}» liegt in Gmail – das Postfach ist gerade nicht verbunden.")
    try:
        full = _get(token, f"messages/{msg.gmail_id}", format="full").json()
        part = next((p for p in _parts(full.get("payload") or {}) if p.get("filename") and (
            p.get("partId") == item.get("part") if item.get("part") else p.get("filename") == name)),
            None)
        if part is None:
            raise NotFound(f"Den Anhang «{name}» gibt es in Gmail nicht mehr.")
        body = part.get("body") or {}
        data = body.get("data") or (_get(token, f"messages/{msg.gmail_id}/attachments/"
                                            f"{body.get('attachmentId')}").json().get("data") or "")
    except httpx.HTTPError:
        raise Unavailable(f"Gmail antwortet gerade nicht – «{name}» später öffnen.")
    raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    return raw, str(part.get("mimeType") or item.get("mime") or "application/octet-stream"), name


# ---------------------------------------------------------------------------
# Senden
# ---------------------------------------------------------------------------

def assert_may_send(db: Session, channel: str, sender: UserProfile) -> None:
    """Hinaus geht nur, was ein verbundenes Postfach hat."""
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
        .order_by(Message.at, Message.id).limit(20)]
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
    log.event(db, "mail.send_failed", msg.sender_object_id, {"reason": reason[:500]},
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
    log.event(db, "mail.gave_up", msg.sender_object_id, {"reason": reason[:500]},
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
                   at=clock.utcnow(), created_by=None, viewers=msg.viewers)
    write(db, note, {"to": [to], "cc": [], "bcc": [], "about": about})


def send(db: Session, msg: Message,
         tokens: Optional[dict[int, Optional[str]]] = None) -> bool:
    """Eine Mail über das Postfach ihres Kanals hinausschicken – im Faden, auf den sie
    antwortet. Scheitert es, bleibt ``outgoing`` stehen, und der nächste Abgleich versucht
    es wieder; nichts geht still verloren.

    ►►► **Ein Newsletter fragt die Einwilligung beim Senden noch einmal** ◄◄◄ – wer sich
    zwischen Schreiben und Senden abgemeldet hat, bekommt ihn nicht: die Nachricht wird
    zurückgezogen (Soft-Delete), sie ging ja nie hinaus."""
    if msg.newsletter and not _consents(db, msg):
        msg.outgoing, msg.is_active = False, False
        db.flush()
        return False
    mb = usable(db, msg.channel)
    token = _token(mb, tokens) if mb is not None else None
    if not token:
        return False
    if (gone := _went_out(db, msg)) is not None:
        msg.outgoing, msg.gmail_id = False, gone     # draussen ist sie schon – nur das Speichern danach scheiterte
        db.flush()
        return False
    parent = _parent(db, msg)
    mime = _mime(db, mb, msg, parent)
    body: dict[str, Any] = {"raw": base64.urlsafe_b64encode(mime.as_bytes()).decode()}
    if parent is not None and parent.channel == msg.channel and parent.thread_id:
        body["threadId"] = parent.thread_id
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
    msg.gmail_id, msg.thread_id = sent.get("id"), sent.get("threadId")
    msg.subject = msg.subject or mime["Subject"] or None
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
    return (db.query(Message).filter(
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
    if msg.newsletter:
        _unsubscribe(mime, parties)
    if parent is not None:
        # Der ganze Faden (RFC 5322): so zeigt auch Outlook beim Kunden den Verlauf.
        mime["In-Reply-To"] = parent.rfc_id
        mime["References"] = " ".join(m.rfc_id for m in _thread(db, msg) if m.rfc_id)
    # Gebaut beim Anlegen (``outbox.build``): ``html`` geht hinaus, ``body`` ist sein Inhalt.
    mime.set_content(layout.text(msg.subject or "", msg.body or "",
                                 outbox.firm(db, msg.channel), signer, lang=layout.language_of(msg.html)))
    mime.add_alternative(msg.html or "", subtype="html")
    return mime


def _unsubscribe(mime: EmailMessage, parties: list[MessageParty]):
    """Der Abmeldelink eines Newsletters: im Fuss **und** als Kopf, damit das Mailprogramm
    selbst «Abbestellen» anbietet (RFC 2369/8058, von Gmail und Yahoo verlangt)."""
    from .newsletter import footer
    to = next(p.object_id for p in parties if p.role == "to")
    off = footer(to)
    mime["List-Unsubscribe"] = f"<{off.url}>"
    mime["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    return off


# ---------------------------------------------------------------------------
# Auskunft
# ---------------------------------------------------------------------------

def status(db: Session, actor: UserProfile, company_id: Optional[int] = None
           ) -> list[dict[str, Any]]:
    """Das Postfach einer Gesellschaft (nur eine eigene hat eines) – mit Adresse, Zustand
    und ob dieser Betrachter verbinden darf. Ohne Gesellschaft: keines."""
    keys = [dc.company(company_id)] if (
        company_id is not None and company(db, dc.company(company_id))) else []
    out = []
    for key in keys:
        mb = active(db, key)
        out.append({"channel": key, "address": address_of(db, key),
                    "connected": mb is not None and not mb.problem,
                    "problem": mb.problem if mb is not None else None,
                    "may_connect": ready() and may_connect(actor, key)})
    return out


def gmail_url(address: str, msg: Message) -> Optional[str]:
    ref = msg.thread_id or msg.gmail_id
    if not ref:
        return None
    return f"https://mail.google.com/mail/?authuser={address}#all/{ref}"
