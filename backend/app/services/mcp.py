"""►►► **MCP – das ERP für den eigenen Claude der Person** (Claude.ai, Desktop, Code, Mobile). ◄◄◄
(``docs/konzept/mcp.md``)

Ein Claude-Client verbindet sich mit ``/api/v1/mcp`` und arbeitet dort **als diese Person**: mit
ihren Rechten, durch dieselben Routen wie ein Klick (``services/handgriff``), mit denselben
Werkzeugen wie das «+» (``ai_tools.tools_for`` · ``erp_tools``). Er **liest** und **bereitet vor**;
ausgeführt wird ein Handgriff von der Person im ERP (Angeheftetes am Datensatz, privat wie ein
Gespräch). Ausführen über MCP ist ein Werkzeug mehr, wenn es so weit ist – sonst ändert sich nichts.

**Anmelden** ist OAuth 2.1 (was jeder Claude-Client spricht) über die Anmeldung, die es schon gibt:
die Person meldet sich im ERP an (Firebase: Magic Link, Google, Passkey) und erlaubt dort. Es gibt
**keine Tabelle** dafür:

* Ein **Client** registriert sich selbst (RFC 7591); seine Kennung IST seine signierte Beschreibung
  (Name, Rückkehr-Adressen, ``core/signed``).
* Der **Code** ist signiert, gilt zwei Minuten, verlangt PKCE (S256) und lässt sich genau einmal
  einlösen: das Einlösen schreibt das Ereignis ``mcp.grant`` – ein eindeutiger Index auf seiner
  Einmal-Nummer weist ein zweites ab.
* **Zurück** geht es nur zu Claude (``CLAUDE_CALLBACKS``) oder auf den eigenen Rechner.
* **Zugang** (eine Stunde) und **Erneuerung** (30 Tage, ``REFRESH_TTL``) sind signiert, nennen ihre Verbindung
  (``mcp.grant``) und ihren Empfänger (dieses ERP – ein Zugang aus dev gilt nicht in prod). Eine
  Erneuerung gilt **genau einmal** und nur für ihren Client (``mcp.refresh``, eindeutiger Index);
  kommt sie ein zweites Mal, wird die Verbindung getrennt. Getrennt ist sie mit ``mcp.revoked`` –
  das prüft jede Anfrage. Wer kein Personal mehr ist, kommt nicht mehr hinein.
* **Offen** ist eine Verbindung, solange sie nicht getrennt und zuletzt vor höchstens
  ``REFRESH_TTL`` benutzt ist (``_OPEN``) – trennt jemand in Claude selbst, erfährt das ERP es
  nie; nach 30 Tagen ohne Erneuerung verschwindet sie von selbst aus der Liste.

Das Protokoll ist JSON-RPC über einen einzigen ``POST`` (Streamable HTTP, Antwort als JSON, ohne
Sitzung): ``initialize``, ``ping``, ``tools/list``, ``tools/call``.

**Eine Datei hinein** (Inhaber 09.12.2026): über JSON-RPC reist nur Text – ein PDF müsste die KI
Zeichen für Zeichen abschreiben (teuer, an der Antwortgrenze zu Ende, ein falsches Zeichen und die
Datei ist kaputt). Darum gibt das Werkzeug ``datei_ablegen`` einen **Link zum Hochladen**: signiert,
für diese Person und diese Verbindung, 15 Minuten, genau einmal (``mcp.upload``, eindeutiger Index
auf seiner Einmal-Nummer). Der Client lädt die Datei mit einem Befehl unverändert hoch
(``PUT /api/v1/mcp/upload/{link}``); sie liegt dann im Korb wie eine Datei aus dem «+», und mit
ihrem Schlüssel bereitet die KI das Dokument vor. Angelegt wird nichts – freigegeben wird im Entwurf.
"""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import secrets
from datetime import timedelta
from typing import Any, Optional
from urllib.parse import urlencode, urlsplit

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock, signed
from ..core.actor import act
from ..core.config import get_settings
from ..models import UserProfile
from . import ai, ai_tools, attachments, handgriff, log, people, talk
from ..domain import door_links, policy
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26")
SCOPE = "erp"
CODE_TTL = 120
ASK_TTL = 600
ACCESS_TTL = 3600
REFRESH_TTL = 30 * 86400
UPLOAD_TTL = 900
NAME_MAX = 200

#: Wohin ein Client zurückkehren darf: genau zu Claude (Web, Desktop, Mobile) – oder auf den eigenen
#: Rechner (Claude Code).
CLAUDE_CALLBACKS = ("https://claude.ai/api/mcp/auth_callback", "https://claude.com/api/mcp/auth_callback")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")

INSTRUCTIONS = (
    "Das ERP von INEXXIO. Du arbeitest als die angemeldete Person, mit ihren Rechten. Suche "
    "Datensätze mit `find`, lies sie mit `record` und `history`, frage das Wissen mit `wissen`, "
    "frühere Gespräche der Person (im «+» des ERP) mit `gespraeche`. "
    "Was das ERP kann, findest du mit `handlungen` und `handlung`; lesende Routen rufst du mit "
    "`abrufen`. Etwas tun heisst: mit `vorbereiten` einen Vorschlag vorbereiten – die Person führt "
    "ihn im ERP aus; stimmt daran etwas nicht, ändere ihn mit `aendern`. Eine Datei (PDF, Bild …) bringst du mit `datei_ablegen` ins ERP – hochgeladen, "
    "nie als Text. Nenne Datensätze immer mit Nummer und Name.")


def production() -> bool:
    """Ist dies die Produktion (echte Daten) – oder eine Testumgebung (``APP_ENV``)?"""
    return get_settings().app_env.lower() == "production"


def title() -> str:
    """►► **Der Server sagt selbst, wo er läuft** – auch wenn der Connector in Claude anders heisst."""
    return "INEXXIO ERP" if production() else "INEXXIO ERP – Testumgebung"


def instructions() -> str:
    where = ("Produktion: echte Daten, echte Kunden." if production()
             else "TESTUMGEBUNG (Staging): Testdaten – nichts davon ist echt, nichts geht an Kunden.")
    return f"{where} {INSTRUCTIONS}"


class Problem(Exception):
    """Ein OAuth-Fehler: ``error`` (RFC 6749) und ein Satz."""

    def __init__(self, error: str, description: str, status: int = 400):
        super().__init__(description)
        self.error, self.description, self.status = error, description, status

    def body(self) -> dict[str, str]:
        return {"error": self.error, "error_description": self.description}


# ---------------------------------------------------------------------------
# Adressen und Metadaten
# ---------------------------------------------------------------------------

def base() -> str:
    return get_settings().frontend_base_url.rstrip("/")


def resource() -> str:
    return f"{base()}/api/v1/mcp"


def resource_metadata_url() -> str:
    return f"{base()}/.well-known/oauth-protected-resource"


def protected_resource() -> dict[str, Any]:
    """RFC 9728 – wo man sich für das ERP anmeldet."""
    return {"resource": resource(), "authorization_servers": [base()],
            "scopes_supported": [SCOPE], "bearer_methods_supported": ["header"],
            "resource_name": title()}


def authorization_server() -> dict[str, Any]:
    """RFC 8414 – wie man sich anmeldet."""
    oauth = f"{base()}/api/v1/mcp/oauth"
    return {"issuer": base(), "authorization_endpoint": f"{oauth}/authorize",
            "token_endpoint": f"{oauth}/token", "registration_endpoint": f"{oauth}/register",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"], "scopes_supported": [SCOPE]}


# ---------------------------------------------------------------------------
# Client, Anfrage, Code
# ---------------------------------------------------------------------------

def _redirect_ok(uri: Any) -> bool:
    """Eine Rückkehr-Adresse: eine von Claude, oder http nur auf diesem Rechner (Claude Code)."""
    if not isinstance(uri, str) or len(uri) > 500:
        return False
    if uri in CLAUDE_CALLBACKS:
        return True
    u = urlsplit(uri)
    return u.scheme == "http" and not u.fragment and (u.hostname or "").lower() in LOCAL_HOSTS


def register(data: dict[str, Any]) -> dict[str, Any]:
    """►► **Ein Client meldet sich an** (RFC 7591) – seine Kennung ist seine signierte
    Beschreibung; gespeichert wird nichts. ◄◄"""
    uris = data.get("redirect_uris")
    if not isinstance(uris, list) or not 0 < len(uris) <= 5 or not all(_redirect_ok(u) for u in uris):
        raise Problem("invalid_redirect_uri", "Zurück geht es nur zu Claude (claude.ai, claude.com) "
                      "oder auf den eigenen Rechner (localhost).")
    name = " ".join(str(data.get("client_name") or "Claude").split())[:80] or "Claude"
    client_id = signed.sign({"r": uris, "n": name}, "mcp.client")
    return {"client_id": client_id, "client_name": name, "redirect_uris": uris,
            "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]}


def client_of(client_id: str) -> dict[str, Any]:
    try:
        return signed.read(client_id, "mcp.client")
    except signed.BadLink:
        raise Problem("invalid_client", "Diesen Client kennt das ERP nicht.", 401)


def _fingerprint(client_id: str) -> str:
    return hashlib.sha256(client_id.encode()).hexdigest()[:24]


def ask(q: dict[str, str]) -> str:
    """►► **Die Anfrage eines Clients prüfen** – wer, wohin zurück, PKCE. Was hier nicht stimmt,
    geht nie zurück an eine Adresse (``Problem``); sonst die Seite im ERP, auf der die Person
    erlaubt. ◄◄"""
    client = client_of(q.get("client_id", ""))
    redirect = q.get("redirect_uri") or (client["r"][0] if len(client["r"]) == 1 else "")
    if redirect not in client["r"] or not _redirect_ok(redirect):
        raise Problem("invalid_request", "Diese Rückkehr-Adresse gehört nicht zum Client.")
    if q.get("response_type") != "code":
        raise Problem("unsupported_response_type", "Nur «code».")
    if q.get("code_challenge_method") != "S256" or not 43 <= len(q.get("code_challenge", "")) <= 128:
        raise Problem("invalid_request", "PKCE mit S256 ist Pflicht.")
    r = signed.sign({"c": q["client_id"], "ru": redirect, "ch": q["code_challenge"],
                     "s": q.get("state") or "", "n": client["n"]}, "mcp.ask", ASK_TTL)
    return f"{base()}/erp/verbinden?{urlencode({'r': r})}"


def _ask(r: str) -> dict[str, Any]:
    try:
        return signed.read(r, "mcp.ask")
    except signed.BadLink as e:
        raise Problem("invalid_request", f"{e} Bitte im Claude-Client neu verbinden.")


def describe(r: str) -> dict[str, Any]:
    """Was die Person erlaubt: welcher Client, zurück wohin – und an welchen Server."""
    a = _ask(r)
    return {"client": a["n"], "host": urlsplit(a["ru"]).hostname or "", "redirect": a["ru"],
            "server": title(), "production": production()}


def _back(a: dict[str, Any], **params: str) -> str:
    sep = "&" if "?" in a["ru"] else "?"
    return a["ru"] + sep + urlencode({**params, **({"state": a["s"]} if a["s"] else {}), "iss": base()})


def approve(person: UserProfile, r: str, allow: bool) -> str:
    """►► **Die Person erlaubt (oder nicht)** – zurück an den Client, mit Code oder Absage. ◄◄"""
    a = _ask(r)
    if not allow:
        return _back(a, error="access_denied")
    if not policy.is_staff(person):
        raise Problem("access_denied", "Das ERP ist nur für Mitarbeitende.", 403)
    code = signed.sign({"p": person.object_id, "c": _fingerprint(a["c"]), "ru": a["ru"],
                        "ch": a["ch"], "t": int(clock.utcnow().timestamp()), "k": secrets.token_urlsafe(12), "n": a["n"]},
                       "mcp.code", CODE_TTL)
    return _back(a, code=code)


# ---------------------------------------------------------------------------
# Zugang
# ---------------------------------------------------------------------------

def _tokens(person_id: int, grant: int, client: str) -> dict[str, Any]:
    """Zugang und Erneuerung – beide nennen ihren Empfänger (``a``: dieses ERP, also auch die
    Umgebung); die Erneuerung dazu ihren Client und eine Einmal-Nummer."""
    who = {"p": person_id, "g": grant, "a": resource()}
    return {"access_token": signed.sign(who, "mcp.access", ACCESS_TTL),
            "token_type": "Bearer", "expires_in": ACCESS_TTL, "scope": SCOPE,
            "refresh_token": signed.sign({**who, "c": client, "k": secrets.token_urlsafe(12)},
                                         "mcp.refresh", REFRESH_TTL)}


def _read(raw: str, purpose: str) -> dict[str, Any]:
    """Ein Zugang oder eine Erneuerung – nur, wenn sie für DIESES ERP ausgestellt wurde."""
    t = signed.read(raw, purpose)
    if t.get("a") != resource():
        raise signed.BadLink("Dieser Zugang gilt für ein anderes ERP.")
    return t


def _verifier_ok(verifier: str, challenge: str) -> bool:
    digest = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return secrets.compare_digest(digest, challenge)


def token(db: Session, form: dict[str, str]) -> dict[str, Any]:
    """►►► **Code oder Erneuerung gegen Zugang** (RFC 6749 §4.1.3, §6). ◄◄◄"""
    kind = form.get("grant_type")
    if kind == "authorization_code":
        try:
            c = signed.read(form.get("code", ""), "mcp.code")
        except signed.BadLink:
            raise Problem("invalid_grant", "Der Code ist ungültig oder abgelaufen.")
        if (c["c"] != _fingerprint(form.get("client_id", "")) or c["ru"] != form.get("redirect_uri")
                or not _verifier_ok(form.get("code_verifier", ""), c["ch"])):
            raise Problem("invalid_grant", "Code, Client, Rückkehr-Adresse oder PKCE passen nicht.")
        person = _person(db, c["p"])
        if person.sessions_since is not None and c.get("t", 0) < person.sessions_since.timestamp():
            raise Problem("invalid_grant", "Die Person hat sich überall abgemeldet. Bitte neu verbinden.")
        try:
            with db.begin_nested():
                grant = log.event(db, "mcp.grant", person.object_id, {"nonce": c["k"], "client": c["n"]},
                                  kind="person", actor=person.object_id)
        except IntegrityError:
            raise Problem("invalid_grant", "Dieser Code ist schon eingelöst.")
        return _tokens(person.object_id, grant, c["c"])
    if kind == "refresh_token":
        return _refresh(db, form)
    raise Problem("unsupported_grant_type", "Nur «authorization_code» und «refresh_token».")


def _refresh(db: Session, form: dict[str, str]) -> dict[str, Any]:
    """►► **Erneuern – jede Erneuerung genau einmal, nur durch ihren Client.** ◄◄ Kommt eine schon
    gebrauchte wieder, hat sie jemand abgefangen: die Verbindung wird getrennt (RFC 9700 §4.14)."""
    try:
        t = _read(form.get("refresh_token", ""), "mcp.refresh")
    except signed.BadLink:
        raise Problem("invalid_grant", "Die Erneuerung ist ungültig oder abgelaufen.")
    if t["c"] != _fingerprint(form.get("client_id", "")):
        raise Problem("invalid_grant", "Diese Erneuerung gehört einem anderen Client.")
    person = _grant_holder(db, t["g"], t["p"])
    try:
        with db.begin_nested():
            log.event(db, "mcp.refresh", person.object_id, {"grant": t["g"], "nonce": t["k"]},
                      kind="person", actor=person.object_id)
    except IntegrityError:
        log.event(db, "mcp.revoked", person.object_id, {"grant": t["g"], "why": "reused"})
        raise Problem("invalid_grant", "Diese Erneuerung wurde schon gebraucht – die Verbindung "
                                       "ist zur Sicherheit getrennt.")
    return _tokens(person.object_id, t["g"], t["c"])


def _person(db: Session, object_id: int) -> UserProfile:
    person = people.by_object_id(db, object_id)
    if person is None or not policy.is_staff(person):
        raise Problem("invalid_grant", "Das ERP ist nur für Mitarbeitende.")
    return person


#: ►►► **Eine Verbindung ist offen**, solange sie nicht getrennt ist UND ihre letzte Benutzung (das
#: Erlauben selbst oder die jüngste Erneuerung) jünger ist als ``REFRESH_TTL`` – älter liesse sie
#: sich nie mehr erneuern. Abgeleitet, keine Spalte; EINE Abfrage für die Liste und jede Anfrage. ◄◄◄
_OPEN = """
SELECT * FROM (
  SELECT g.id, g.at, g.payload ->> 'client' AS client,
         GREATEST(g.at, (SELECT max(r.at) FROM log r
                          WHERE r.event = 'mcp.refresh' AND r.at > :since
                            AND (r.payload ->> 'grant')::bigint = g.id)) AS used
    FROM log g
   WHERE g.event = 'mcp.grant' AND g.object_id = :p {only}
     AND NOT EXISTS (SELECT 1 FROM log x WHERE x.event = 'mcp.revoked'
                       AND (x.payload ->> 'grant')::bigint = g.id)) o
 WHERE o.used > :since
 ORDER BY o.used DESC, o.id DESC"""
_OPEN_GRANT = text(_OPEN.format(only="AND g.id = :g"))
_GRANTS = text(_OPEN.format(only=""))


def _since():
    return clock.utcnow() - timedelta(seconds=REFRESH_TTL)


def _grant_holder(db: Session, grant: int, person_id: int) -> UserProfile:
    """Die Person einer Verbindung – nur, wenn es die Verbindung gibt, sie IHR gehört, nicht
    getrennt ist und die Person noch Personal ist."""
    if db.execute(_OPEN_GRANT, {"g": grant, "p": person_id, "since": _since()}).first() is None:
        raise Problem("invalid_grant", "Diese Verbindung ist getrennt.")
    return _person(db, person_id)


def bearer(db: Session, header: Optional[str]) -> tuple[UserProfile, int]:
    """►► **Wer fragt** – aus dem Zugang: die Person (noch Personal) und ihre Verbindung (nicht
    getrennt). Sonst ``Problem`` (401). ◄◄"""
    scheme, _, raw = (header or "").partition(" ")
    if scheme.lower() != "bearer" or not raw:
        raise Problem("invalid_token", "Anmeldung fehlt.", 401)
    try:
        t = _read(raw.strip(), "mcp.access")
        return _grant_holder(db, t["g"], t["p"]), t["g"]
    except (signed.BadLink, Problem) as e:
        raise Problem("invalid_token", str(e), 401)


def grants(db: Session, person: UserProfile) -> list[dict[str, Any]]:
    """►► **Die offenen Verbindungen der Person** – je erlaubtem Client eine, die zuletzt benutzte
    zuoberst; was sich nicht mehr erneuern lässt, steht nicht mehr da (``_OPEN``). ◄◄"""
    return [{"id": r.id, "at": r.at, "used": r.used, "client": r.client or "Claude"}
            for r in db.execute(_GRANTS, {"p": person.object_id, "since": _since()})]


def revoke(db: Session, person: UserProfile, grant: int) -> None:
    """**Trennen** – ab sofort gilt kein Zugang und keine Erneuerung dieser Verbindung mehr. Wer
    trennt, steht im Log (die Person selbst oder der Admin am Datensatz)."""
    if grant not in {g["id"] for g in grants(db, person)}:
        raise NotFound(f"Die Verbindung «{grant}» gibt es nicht.")
    log.event(db, "mcp.revoked", person.object_id, {"grant": grant})


def revoke_all(db: Session, person: UserProfile) -> None:
    """**Jede offene Verbindung trennen** («Überall abmelden», ``services/sessions``)."""
    for g in grants(db, person):
        revoke(db, person, g["id"])


# ---------------------------------------------------------------------------
# Das Protokoll
# ---------------------------------------------------------------------------

def tools(db: Session, person: UserProfile, grant: int) -> list[ai.Tool]:
    """Dieselben Werkzeuge wie im «+» – gelesen als die Person (ihre Rechte, ihr Schloss); ein
    Handgriff gehört ihr allein (``mcp``) und steht am Datensatz, den er betrifft."""

    def where(hid: int) -> str:
        return f" Die Person öffnet ihn im ERP: {base()}{handgriff.link(handgriff.get(db, hid))}"

    return [*ai_tools.tools_for(db, person), talk.past_tool(db, person),
            *ai_tools.erp_tools(db, person, home=person.object_id, source=("mcp", grant), where=where), upload_tool(person, grant)]


# ---------------------------------------------------------------------------
# Eine Datei hinein – ein Link zum Hochladen, nie die Bytes als Text
# ---------------------------------------------------------------------------

def name_problem(name: str) -> Optional[str]:
    """Warum dieser Dateiname nicht geht – oder ``None``."""
    if not name.strip():
        return "Der Dateiname fehlt – mit Endung, z. B. «Offerte 2027.pdf»."
    if len(name) > NAME_MAX:
        return f"Der Dateiname ist {len(name)} Zeichen lang – höchstens {NAME_MAX}."
    if any(c in name for c in "/\\") or any(ord(c) < 32 for c in name):
        return "Der Dateiname ohne Pfad und ohne Steuerzeichen, z. B. «Offerte 2027.pdf»."
    return None


def upload_link(person: UserProfile, grant: int, name: str) -> str:
    """►►► **Der Link zum Hochladen** – für diese Person und Verbindung, ``UPLOAD_TTL``, einmal. ◄◄◄"""
    why = name_problem(name)
    if why:
        raise Invalid(why, field="name")
    link = signed.sign({"p": person.object_id, "g": grant, "k": secrets.token_urlsafe(16), "n": name},
                       "mcp.upload", ttl=UPLOAD_TTL)
    return f"{base()}/api/v1/mcp/upload/{link}"


def _mime(name: str, sent: str) -> str:
    """Die Sorte: was der Client sagt – sagt er nichts Bestimmtes (curl), die Endung des Namens."""
    sent = (sent or "").split(";")[0].strip().lower()
    if sent and sent not in ("application/octet-stream", "application/x-www-form-urlencoded"):
        return sent
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def receive(db: Session, link: str, raw: bytes, sent_mime: str) -> dict[str, Any]:
    """►►► **Die hochgeladene Datei in den Korb** – als die Person des Links, genau einmal. ◄◄◄
    Zurück der Schlüssel (``file``), wie bei einer Datei aus dem «+»."""
    try:
        t = signed.read(link, "mcp.upload")
    except signed.BadLink as e:
        raise Forbidden(f"{e} Hole mit «datei_ablegen» einen neuen.")
    try:
        person = _grant_holder(db, t["g"], t["p"])
    except Problem as p:
        raise Forbidden(p.description)
    act(db, "person", person.object_id, "mcp")
    try:
        with db.begin_nested():
            log.event(db, "mcp.upload", person.object_id, {"nonce": t["k"], "grant": t["g"],
                                                           "name": t["n"], "bytes": len(raw)},
                      kind="person", actor=person.object_id)
    except IntegrityError:
        raise Conflict("Dieser Link ist schon gebraucht – hole mit «datei_ablegen» einen neuen.")
    att = attachments.store_raw(db, raw, t["n"], _mime(t["n"], sent_mime))
    return {"file": att.token, "name": t["n"], "bytes": len(raw),
            "next": "Mit diesem Schlüssel als `file` bereitest du das Dokument vor (`vorbereiten`, "
                    "POST /api/v1/erp/documents, mit Art, Name und `refs`); die Person gibt es im Entwurf frei."}


def upload_tool(person: UserProfile, grant: int) -> ai.Tool:
    """Das Werkzeug dazu – nur über MCP: im «+» lädt die Person selbst hoch."""

    def run(args: dict[str, Any]) -> str:
        url = upload_link(person, grant, str(args.get("name") or ""))
        return (f"Lade die Datei innerhalb von {UPLOAD_TTL // 60} Minuten genau einmal hoch – unverändert, "
                f"als Rumpf eines PUT, z. B.:\n  curl -sS --fail-with-body -T '<Pfad der Datei>' '{url}'\n"
                "Die Antwort nennt den Schlüssel `file`. Damit bereitest du das Dokument vor "
                "(`vorbereiten`, POST /api/v1/erp/documents: `file`, Art, Name, `refs`). Erreicht deine "
                "Umgebung das ERP nicht (kein Netz), sag es der Person: sie lädt die Datei im «+» hoch.")

    return ai.Tool(
        "datei_ablegen",
        "Eine Datei, die du hast (erzeugt oder heruntergeladen: PDF, Bild, Tabelle …), ins ERP bringen: "
        "gibt einen Link, an den du sie mit einem Befehl hochlädst – nie die Datei als Text. Zurück kommt "
        "ihr Schlüssel; damit bereitest du ein Dokument vor. Angelegt wird nichts.",
        {"name": {"type": "string", "maxLength": NAME_MAX,
                  "description": f"Der Dateiname mit Endung, z. B. «Offerte Zurich 2027.pdf» "
                                 f"(höchstens {NAME_MAX} Zeichen, ohne Pfad)."}},
        run, required=("name",), doing="legt ab", reads=False)


def _schema(t: ai.Tool) -> dict[str, Any]:
    """Ein Werkzeug für den Client – mit **Hinweisen** (MCP ``annotations``): liest es nur, gruppiert
    der Client es so und fragt nicht bei jedem Aufruf nach. Keines ändert etwas unwiderruflich –
    ein Vorschlag wird erst am Datensatz übernommen, von der Person selbst."""
    return {"name": t.name, "description": t.description,
            "inputSchema": {"type": "object", "properties": t.properties, "required": list(t.required)},
            "annotations": {"readOnlyHint": t.reads, "destructiveHint": False,
                            "idempotentHint": t.reads, "openWorldHint": False}}


def _result(rid: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _error(rid: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def handle(db: Session, person: UserProfile, grant: int, msg: Any) -> Optional[dict[str, Any]]:
    """►►► **Eine Nachricht des Clients** – die Antwort, oder ``None`` für eine Mitteilung. ◄◄◄"""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _error(None, -32600, "Keine JSON-RPC-Anfrage.")
    method, rid, params = msg["method"], msg.get("id"), msg.get("params") or {}
    if "id" not in msg:
        return None
    if method == "initialize":
        asked = params.get("protocolVersion")
        return _result(rid, {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                             "capabilities": {"tools": {"listChanged": False}},
                             "serverInfo": {"name": "inexxio", "title": title(), "version": "1"},
                             "instructions": instructions()})
    if method == "ping":
        return _result(rid, {})
    if method == "tools/list":
        return _result(rid, {"tools": [_schema(t) for t in tools(db, person, grant)]})
    if method == "tools/call":
        found = {t.name: t for t in tools(db, person, grant)}.get(str(params.get("name")))
        if found is None:
            return _error(rid, -32602, f"Das Werkzeug «{params.get('name')}» gibt es nicht.")
        args = params.get("arguments") or {}
        try:
            with db.begin_nested():
                out = door_links.strip(found.run(args if isinstance(args, dict) else {}))
            failed = False
        except ai.ToolFailed as e:
            out, failed = str(e), True
        except Exception as e:      # ein Werkzeug scheitert als Antwort, nie als Absturz
            out, failed = f"Geht nicht: {getattr(e, 'detail', None) or e}", True
        return _result(rid, {"content": [{"type": "text", "text": out}], "isError": failed})
    return _error(rid, -32601, f"Die Methode «{method}» gibt es nicht.")
