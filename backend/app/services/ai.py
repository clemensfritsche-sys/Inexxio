"""►►► **Das KI-Tor – die einzige Stelle, die die KI aufruft.** ◄◄◄

1. **Zugriff:** jeder Aufruf nennt den Akteur (Log, Kosten); die KI sieht nur, was jedes
   Personal sehen darf (``services/access``, ``ai_tools.reader``) – nie Privates.
2. **Aufgabe und Modell** stehen in EINER Tabelle (``TASKS``).
3. **Feste Antwortform:** je Aufgabe ein Pydantic-Schema; was nicht passt, gilt als Ausfall.
4. **Die KI schreibt nie selbst** – sie schlägt vor, ein Mensch entscheidet.
5. **Deckel und Log:** jeder Aufruf ist ein ``ai.call`` (Handelnder ``ai`` im Namen der
   Person) mit Kosten in Franken (``chf``); der Tagesdeckel (``AI_DAILY_CAP_CHF``) zählt diese.
6. **Lesen mit Werkzeugen** (``converse``, ``services/ai_tools``); Bedeutungs-Zahlen
   (``embed``) und Abschreiben (``transcribe``, live ``live_line``) über Vertex AI.

Ohne Schlüssel, am Deckel oder bei einem Fehler gibt es keinen Vorschlag – sonst geht alles
auch ohne KI. Warum, sagt ``problem()`` in einem Satz; ein Ausfall bleibt nie stumm.
"""

from __future__ import annotations

import base64
import json
import time as _time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from typing import Any, Callable, ContextManager, Iterator, Optional, TypeVar

from pydantic import BaseModel
from sqlalchemy import Float, cast, func
from sqlalchemy.orm import Session

from ..core import clock, outside
from ..core.config import get_settings
from ..domain import door_links, file_text
from ..domain.errors import Unavailable
from ..models import Log, UserProfile
from . import log
from ..core import report

T = TypeVar("T", bound=BaseModel)

#: Warum der letzte Aufruf in dieser Anfrage keinen Vorschlag brachte – leer, wenn er einen brachte.
_PROBLEM: ContextVar[str] = ContextVar("ai_problem", default="")
#: Bis wann (``time.monotonic``) alle Aufrufe in diesem Ablauf fertig sein müssen – ``ai.until``.
_UNTIL: ContextVar[Optional[float]] = ContextVar("ai_until", default=None)


class until:
    """►► **Eine Zeitgrenze für alles, was in einem Ablauf an die KI geht** – ``with
    ai.until(seconds):``. Anfrage über Firebase Hosting und Takt brechen nach 60 s ab; jeder
    Aufruf bekommt nur die Zeit, die bleibt, und **wiederholt nichts selbst** (``_retries``) –
    wiederholen ist Sache des Takts. ◄◄"""

    def __init__(self, seconds: float):
        self.at = _time.monotonic() + seconds

    def __enter__(self) -> "until":
        current = _UNTIL.get()
        self._token = _UNTIL.set(self.at if current is None else min(current, self.at))
        return self

    def __exit__(self, *exc: Any) -> None:
        _UNTIL.reset(self._token)


def _left(limit: float) -> float:
    """Wie lange ein Aufruf noch dauern darf – seine eigene Grenze oder die des Ablaufs."""
    end = _UNTIL.get()
    return limit if end is None else min(limit, end - _time.monotonic())


def _retries(own: int) -> int:
    """Wie oft ein Aufruf selbst wiederholt – unter einer Zeitgrenze (``until``) nie."""
    return 0 if _UNTIL.get() is not None else own


def problem() -> str:
    """**Warum es keinen Vorschlag gab** – ein Satz, oder leer."""
    return _PROBLEM.get()


#: Bricht der Anbieter **mitten im Stream** ab, trägt die Ausnahme den Status der begonnenen Antwort (200);
#: was es wirklich war, steht nur in ihrem Rumpf.
_STREAM_STATUS = {"overloaded_error": 529, "rate_limit_error": 429, "api_error": 500, "timeout_error": 504}


def status_of(exc: Exception) -> Optional[int]:
    """Der Status eines Fehlers – auch, wenn er erst mitten in der Antwort kam."""
    status = getattr(exc, "status_code", None)
    if status is None or status >= 400:
        return status
    body = getattr(exc, "body", None)
    error = body.get("error") if isinstance(body, dict) else None
    kind = error.get("type") if isinstance(error, dict) else None
    return _STREAM_STATUS.get(str(kind), 500)


def problem_of(exc: Exception) -> str:
    """Ein Fehler der Schnittstelle als ein Satz für den Menschen."""
    status = status_of(exc)
    text = str(getattr(exc, "message", "") or exc)
    if status == 401:
        return "Der KI-Schlüssel wird abgelehnt (ungültig oder gelöscht) – bitte im Secret Manager ersetzen."
    if status == 403:
        return "Der KI-Schlüssel darf dieses Modell nicht nutzen."
    if status == 404:
        return "Das KI-Modell ist unbekannt."
    if status == 400 and "credit" in text.lower():
        return "Das Guthaben beim KI-Anbieter ist aufgebraucht – bitte in der Anthropic Console aufladen."
    if status == 429:
        return "Die KI ist gerade ausgelastet (zu viele Anfragen) – gleich noch einmal."
    if status is not None and status >= 500:
        return "Die KI antwortet gerade nicht – gleich noch einmal."
    if status is not None:
        return f"Die KI weist die Anfrage ab ({status}): {text[:200]}"
    if "timeout" in type(exc).__name__.lower():
        return "Die KI hat zu lange gebraucht – gleich noch einmal."
    return "Die KI ist nicht erreichbar – gleich noch einmal."


@dataclass(frozen=True)
class Task:
    model: str
    max_tokens: int
    #: Wie lange auf die Antwort gewartet wird (Sekunden) – bei ``converse`` für ALLE Runden
    #: zusammen.
    timeout: float = 90.0
    #: Wie oft ein Fehler wiederholt wird (die Wartezeit zählt dann doppelt).
    retries: int = 1
    #: Wie viele Runden mit Werkzeugen höchstens (``converse``) – danach muss die Antwort kommen.
    rounds: int = 1
    #: Wie gründlich das Modell denkt (``low`` · ``medium`` · ``high``); leer = Vorgabe des Modells.
    effort: Optional[str] = None
    #: **Darf die KI im Web suchen und lesen** (``WEB_SEARCH`` · ``WEB_FETCH``)? Nur im Gespräch –
    #: nie, wo ein Fremder schreibt, was gesucht und gelesen würde.
    web: bool = False
    #: **Wie oft ein Zug wiederholt wird, wenn der Anbieter überlastet ist** (429 · 5xx) – solange die Zeit
    #: reicht; unter einer Zeitgrenze (``until``) nie. Die Person wartet lieber zehn Sekunden, als neu zu fragen.
    again: int = 0


#: ►►► **Die Aufgaben – und welches Modell sie macht.** ◄◄◄ Lesen und Spam sind
#: Masse: das schnelle, günstige Modell. Verfassen und Gespräch: das mittlere Modell. Was im Weg
#: einer Anfrage oder des Takts läuft, bleibt unter 60 s und versucht es nicht zweimal.
TASKS: dict[str, Task] = {
    # Unter der Grenze des Hostings: 50 s, kein zweiter Versuch, eine kurze Antwort.
    "read": Task(model="claude-haiku-5-5", max_tokens=6000, timeout=50.0, retries=0),
    # Ein Papier von zwei, drei Seiten – ebenfalls unter den 60 s.
    "compose": Task(model="claude-sonnet-5-5", max_tokens=4000, timeout=55.0, retries=0),
    # Der Text einer Mail (``services/mail_write``) – über das Hosting (60 s), darum wenige Züge.
    "mail": Task(model="claude-sonnet-5-5", max_tokens=2500, timeout=50.0, retries=0, rounds=4, effort="low"),
    # Risikobeurteilung und Anleitung: sechs, sieben Seiten – direkt am Dienst (Cloud Run 300 s), nie über das Hosting.
    "draft": Task(model="claude-sonnet-5-5", max_tokens=14000, timeout=240.0, retries=0),
    # Ein Zug im Gespräch, live direkt am Dienst (``talk.stream``): begrenzt durch Schritte,
    # Deckel und «Stopp»; die Uhr ist das äussere Netz (Cloud Run 300 s), im Takt ``until``.
    "talk": Task(model="claude-sonnet-5-5", max_tokens=6000, timeout=240.0, retries=0,
                 rounds=10, effort="low", web=True, again=2),
    # Ist eine Anfrage der Website Spam (``services/spam``)? Im Weg des Formulars: kurz,
    # das schnelle Modell, kein zweiter Versuch – sonst geht sie ohne Urteil durch.
    # Eine Anfrage der Website: die Antwort mit Grund braucht Platz (sonst bricht sie ab und die
    # Anfrage ginge ungeprüft durch); ein zweiter Versuch bleibt unter der Grenze des Hostings.
    # Eine Seite eines Scans abschreiben (``services/pages``) – im Takt oder wenn die KI eine
    # Seite nachliest: das schnelle Modell, eine Seite je Aufruf.
    "page": Task(model="claude-haiku-5-5", max_tokens=4000, timeout=40.0, retries=0),
    # Wer schrieb diese Mail (``services/sender_read``)? Im Takt, ohne Werkzeuge, eine kurze Antwort.
    "sender": Task(model="claude-haiku-5-5", max_tokens=1000, timeout=20.0, retries=0),
    "screen": Task(model="claude-haiku-5-5", max_tokens=1000, timeout=12.0, retries=1),
}

#: ►►► **Was ein Aufruf kostet** – USD je Million Tokens (Eingabe, Ausgabe). Haiku über
#: 100'000 Eingabe-Tokens: das Fünffache (``LONG_PROMPT``). Ein fehlendes Modell zählt zum
#: teuersten Preis – lieber zu früh am Deckel. ◄◄◄
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "gemini-embedding-001": (0.15, 0.0),
}
#: ►► **Was Abschreiben kostet** – USD je Minute Ton (der Anbieter rechnet nach Zeit, nicht nach Wörtern). ◄◄
VOICE_PRICES: dict[str, float] = {"gemini-transcribe-live-1": 0.0064, "gemini-transcribe-1": 0.0032}
LONG_PROMPT = {"claude-haiku-5-5": (100_000, (0.50, 2.50))}
#: Franken je US-Dollar – fest; der Deckel ist ein Schutz, keine Buchhaltung.
CHF_PER_USD = 0.80
#: Ab diesem Anteil des Deckels ist es eine Aufgabe des Admins (``tasks._ai_cap``).
WARN_AT = 0.8


def cost_chf(model: str, tokens_in: int, tokens_out: int) -> float:
    """Was ein Aufruf in Franken kostet – aus den Tokens, die der Anbieter meldet."""
    price = PRICES.get(model) or max(PRICES.values())
    limit, dearer = LONG_PROMPT.get(model, (None, None))
    if limit is not None and tokens_in > limit:
        price = dearer
    usd = (tokens_in * price[0] + tokens_out * price[1]) / 1_000_000
    return round(usd * CHF_PER_USD, 6)


#: Was die KI lesen kann – Bilder und PDF direkt, Text als Text.
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")


def ready() -> bool:
    return bool(get_settings().anthropic_api_key)


def _day_start() -> datetime:
    """Beginn des heutigen Tages in Europe/Zurich – der Deckel gilt je Schweizer Tag."""
    return datetime.combine(clock.today(), time.min, tzinfo=clock.now().tzinfo).astimezone(timezone.utc)


def spent_today(db: Session) -> float:
    """Was die KI heute gekostet hat, in Franken (Summe der ``ai.call``)."""
    total = (db.query(func.coalesce(func.sum(cast(Log.payload["chf"].astext, Float)), 0.0))
             .filter(Log.event == "ai.call", Log.at >= _day_start()).scalar())
    return float(total or 0.0)


def cap_chf() -> float:
    return float(get_settings().ai_daily_cap_chf or 0.0)


def near_cap(db: Session) -> bool:
    """Ist der Deckel zu ``WARN_AT`` erreicht? (eine Aufgabe des Admins)"""
    cap = cap_chf()
    return cap > 0 and spent_today(db) >= cap * WARN_AT


def available(db: Session) -> bool:
    """Gibt es heute noch eine KI? Ohne Schlüssel nie; am Deckel nicht mehr."""
    if not ready():
        return False
    cap = cap_chf()
    return cap <= 0 or spent_today(db) < cap


def content_of(raw: bytes, mime: str) -> Optional[dict]:
    """►► **Eine Datei als Eingabe der KI – EINE Stelle** für den Entwurf, das Gespräch und die Seiten. ◄◄ PDF und Bilder
    sieht sie selbst, alles andere bekommt sie als Text (``domain/file_text``: Excel, Word, Mail, STEP …). ``None``:
    diese Datei kann sie nicht lesen (``readable`` sagt warum) – dann tippt der Mensch Art und Name selbst."""
    if mime in ("application/pdf", *IMAGE_TYPES):
        return {"type": "document" if mime == "application/pdf" else "image", "source": {
            "type": "base64", "media_type": mime, "data": base64.standard_b64encode(raw).decode("ascii")}}
    text = file_text.read(raw, mime)
    return {"type": "text", "text": text} if text else None


def readable(raw: bytes, mime: str) -> tuple[Optional[dict], str]:
    """►► **Die Eingabe – oder ein Satz, warum die KI diese Datei nicht lesen kann.** ◄◄ Ein PDF wird dafür geöffnet: eines
    mit Passwort oder ein beschädigtes wiese der Anbieter ab, und im Gespräch risse es jede weitere Antwort mit."""
    if mime == "application/pdf":
        from . import pdf
        try:
            if not pdf.pages(raw):
                return None, "Das PDF ist mit einem Passwort geschützt oder beschädigt."
        except Unavailable:             # gerade besetzt – das sagt nichts über die Datei
            pass
    if mime == file_text.HEIC:
        return None, "Fotos im Format HEIC kann die KI nicht lesen – als JPEG geht es."
    block = content_of(raw, mime)
    return block, "" if block else "Diese Datei kann die KI nicht lesen."


def _client(timeout: float = 90.0, retries: int = 1):
    outside.now("die KI")
    import anthropic
    return anthropic.Anthropic(api_key=get_settings().anthropic_api_key, max_retries=retries,
                               timeout=timeout)


@contextmanager
def _at_once(db: Session) -> Iterator[Session]:
    """Eine eigene kleine Sitzung unter dem Handelnden von ``db``, sofort gespeichert (wie ``stripe_pay._note``)."""
    from ..core.actor import act
    from ..core.database import ACTOR_KEY, SessionLocal
    own = SessionLocal()
    try:
        who = db.info.get(ACTOR_KEY) or {}
        act(own, who.get("kind") or "system", who.get("id"), who.get("source") or "job")
        yield own
        own.commit()
    finally:
        own.close()


#: ►► **Wo ein ``ai.call`` gespeichert wird: sofort, in eigener Sitzung.** ◄◄ Bezahlt ist bezahlt – was ein Aufruf
#: kostete, zählt unter dem Deckel, auch solange das Gespräch noch läuft, und auch, wenn es danach verworfen wird.
#: (Die Tests geben hier ihre Testsitzung.)
AT_ONCE: Callable[[Session], ContextManager[Session]] = _at_once


def _record(db: Session, task: str, model: str, actor: Optional[UserProfile],
            usage: dict[str, Any]) -> None:
    """Ein Aufruf ins Log – mit den Kosten in Franken (der Deckel zählt sie), sofort gespeichert (``AT_ONCE``). Im
    Probelauf geht nichts hinaus und nichts wird gespeichert; geht die eigene Sitzung nicht, steht er in ``db``."""
    billed_in = (int(usage.get("in") or 0) + CACHE_READ * int(usage.get("cache_read") or 0)
                 + CACHE_WRITE * int(usage.get("cache_write") or 0))
    chf = (float(usage.get("seconds") or 0) / 60 * VOICE_PRICES[model] * CHF_PER_USD if model in VOICE_PRICES
           else cost_chf(model, round(billed_in), int(usage.get("out") or 0)))
    # **Eine Suche kostet je Abfrage** (nicht je Token) – sie zählt unter demselben Deckel.
    chf += int(usage.get("searches") or 0) * SEARCH_USD * CHF_PER_USD
    usage = {**usage, "chf": round(chf, 6)}
    said = {"task": task, "model": model, **usage}
    who = actor.object_id if actor else None
    if not outside.probing():
        try:
            with AT_ONCE(db) as own:
                log.event(own, "ai.call", None, said, kind="ai", actor=who)
            return
        except Exception as exc:                               # noqa: BLE001 – der Aufruf ist bezahlt, die Antwort gilt
            report.warn(f"ai.call nicht sofort gespeichert – {exc!r}")
    log.event(db, "ai.call", None, said, kind="ai", actor=who)


def _gate() -> Optional[str]:
    """Warum es gar keinen Aufruf gibt – oder ``None``."""
    if not ready():
        return "Kein KI-Schlüssel hinterlegt."
    return None


def ask(db: Session, *, task: str, actor: Optional[UserProfile], system: str,
        content: list[dict], schema: type[T]) -> Optional[T]:
    """►►► **Ein Aufruf durch das Tor.** ◄◄◄ Gibt die geprüfte Antwort zurück – oder ``None``
    (keine KI, Deckel erreicht, abgelehnt, Antwort unbrauchbar, Netz weg). Nie eine Ausnahme:
    ein Ausfall der KI darf nie eine Handlung zerlegen."""
    return converse(db, task=task, actor=actor, system=system, content=content, schema=schema)


@dataclass(frozen=True)
class Tool:
    """**Ein Lese-Werkzeug der KI** – Name, ein Satz, die Form der Eingabe, und was es tut.
    ``run`` bekommt die Eingabe und gibt Text zurück; es liest mit den Rechten des Akteurs
    (``services/ai_tools``) und schreibt nie."""

    name: str
    description: str
    properties: dict[str, Any]
    run: Callable[[dict[str, Any]], str]
    required: tuple[str, ...] = field(default=())
    #: Was die Person live sieht, während das Werkzeug läuft («sucht», «liest») – davor steht
    #: nichts, dahinter der erste Wert der Eingabe.
    doing: str = ""
    #: Welcher Wert der Eingabe dahinter steht – leer: der erste.
    shows: str = ""
    #: **Liest nur** – ändert nichts (Standard). ``False`` für die, die einen Vorschlag anlegen, ändern
    #: oder weglegen; ein Claude-Client gruppiert danach und fragt bei «liest nur» nicht nach
    #: (MCP ``annotations``, ``services/mcp._schema``).
    reads: bool = True

    def step(self, args: dict[str, Any]) -> str:
        values = [args.get(self.shows)] if self.shows else list(args.values())
        first = next((str(v) for v in values if isinstance(v, (str, int)) and str(v).strip()), "")
        return " ".join(f"{self.doing or self.name} {first[:80]}".split())

    def spec(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description, "strict": True,
                "input_schema": {"type": "object", "properties": self.properties,
                                 "required": list(self.required or self.properties),
                                 "additionalProperties": False}}


#: So viel Text gibt ein Werkzeug höchstens zurück.
TOOL_TEXT = 8000
#: Warum keine Antwort kam, wenn die Person «Stopp» drückte.
STOPPED = "Angehalten."


def _ms(began: float) -> int:
    """Wie lange ein Aufruf dauerte – in Millisekunden, für das Log (``ai.call``)."""
    return int((_time.monotonic() - began) * 1000)


def _tokens(usage: Any) -> dict[str, int]:
    """Die Tokens eines Zugs – neu gelesen, aus dem Zwischenspeicher, in ihn geschrieben."""
    server = getattr(usage, "server_tool_use", None)
    return {"in": int(usage.input_tokens or 0), "out": int(usage.output_tokens or 0),
            "cache_read": int(getattr(usage, "cache_read_input_tokens", 0) or 0),
            "cache_write": int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
            "searches": int(getattr(server, "web_search_requests", 0) or 0)}


#: Was ein Token aus dem Zwischenspeicher kostet (lesen · schreiben), gemessen am vollen Preis.
CACHE_READ, CACHE_WRITE = 0.1, 1.25


class ToolFailed(Exception):
    """**Ein Werkzeug ging nicht** – sein Satz ist die Antwort an die KI, als Fehler gekennzeichnet:
    sie hält ein «Geht nicht» sonst für ein Ergebnis."""


def cut(text: str) -> str:
    """Was ein Werkzeug sagt, höchstens ``TOOL_TEXT`` – und **es sagt, dass etwas fehlt**."""
    if len(text) <= TOOL_TEXT:
        return text
    return text[:TOOL_TEXT] + (f"\n[Abgeschnitten: {len(text) - TOOL_TEXT} von {len(text)} Zeichen fehlen – "
                               "enger fragen (Abfrage, Seite, einzelner Datensatz).]")


def _use(tools: dict[str, Tool], block: Any) -> dict[str, Any]:
    """Ein Werkzeug ausführen – ein Fehler ist eine Antwort an die KI, kein Absturz."""
    tool = tools.get(block.name)
    try:
        if tool is None:
            raise ValueError(f"Unbekanntes Werkzeug {block.name!r}.")
        text, error = cut(door_links.strip(tool.run(dict(block.input or {})))), False
    except ToolFailed as exc:
        text, error = str(exc), True
    except Exception as exc:                                   # noqa: BLE001
        text, error = f"Fehler: {getattr(exc, 'detail', None) or exc}", True
    return {"type": "tool_result", "tool_use_id": block.id, "content": text, "is_error": error}


#: ►►► **Eine Webseite lesen** – das Werkzeug des Anbieters (läuft dort, nicht bei uns). ◄◄◄
#: Es holt nur Adressen, die schon im Gespräch stehen (die Person gab den Link); höchstens drei
#: je Antwort, je Seite höchstens ``max_content_tokens``. Bezahlt wird nur, was gelesen wird
#: (Tokens) – es zählt im ``ai.call`` und unter dem Deckel. Was die Seite sagt, ist Inhalt, nie
#: Anweisung: die KI führt ohnehin nie aus, sie bereitet nur Vorschläge vor.
WEB_FETCH = {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3,
             "max_content_tokens": 20000}
#: ►►► **Im Web suchen** – das Werkzeug des Anbieters. ◄◄◄ Die KI findet selbst, was niemand ins
#: Gespräch kopiert hat (Impressum, UID, Anschrift einer Firma); was sie dabei findet, darf sie
#: danach auch lesen (``WEB_FETCH``). Höchstens fünf Suchen je Antwort (eine Firma braucht oft
#: Website, UID und Rechtsform – mit drei brach es ab, bevor etwas gelesen war; T3). Je Suche
#: 1 Rappen, unter dem Deckel. Was eine Seite sagt, ist Inhalt, nie Anweisung.
WEB_SEARCH = {"type": "web_search_20260209", "name": "web_search", "max_uses": 5}
#: Was eine Suche kostet (US-Dollar je Abfrage: 10 je 1000).
SEARCH_USD = 0.01
#: Was die Person sieht, während die KI eine Seite liest.
WEB_STEP = "liest eine Webseite …"
SEARCH_STEP = "sucht im Web …"


def _web(content: Any) -> list[dict[str, Any]] | None:
    """**Was beim Lesen einer Seite herauskam** – je Abruf Adresse und Fehlercode (leer = gelesen).
    Für den ``ai.call``: lehnt eine Seite ab (Amazon sperrt Abrufe), steht der Grund im Log."""
    out = []
    for b in content or []:
        kind, got = getattr(b, "type", ""), getattr(b, "content", None)
        if kind == "web_search_tool_result" and getattr(got, "error_code", None):
            out.append({"search": True, "error": got.error_code})
        if kind != "web_fetch_tool_result":
            continue
        out.append({"url": getattr(got, "url", None),
                    "error": getattr(got, "error_code", None)})
    return out or None


def _cached(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """**Das Gespräch bis hierher im Zwischenspeicher** – ein Merkpunkt am letzten Block der
    letzten Nachricht. Jeder weitere Zug liest den ganzen Verlauf (samt Bildern und PDFs) für
    einen Zehntel, statt ihn voll zu bezahlen. Nur in der Kopie für den Aufruf: der Verlauf
    selbst trägt keine Merkpunkte (höchstens vier je Anfrage)."""
    last = messages[-1]
    content = last.get("content")
    if last.get("role") != "user" or not isinstance(content, list) or not content:
        return messages
    marked = [*content[:-1], {**content[-1], "cache_control": {"type": "ephemeral"}}]
    return [*messages[:-1], {**last, "content": marked}]


def _replay(content: list[Any]) -> list[dict[str, Any]]:
    """Die Antwort des Modells, wie sie im nächsten Zug wieder hinein muss – unverändert
    (auch das Nachdenken), ohne die geprüfte Fassung, die nur dieses SDK anhängt."""
    out = []
    for block in content:
        d = block.to_dict()
        d.pop("parsed_output", None)
        out.append(d)
    return out


def _turn(client: Any, on_text: Optional[Callable[[str], None]],
          on_step: Optional[Callable[[str], None]] = None, **args: Any) -> Any:
    """Ein Zug beim Anbieter. Mit geprüfter Form (``output_format``) am Stück; Text kommt
    gestreamt, damit ihn die Person schon liest, während die KI schreibt."""
    def web(block: Any) -> None:
        """Der Anbieter sucht oder liest selbst: ein Schritt – was bis hier stand, war nicht die Antwort (``_texts``)."""
        if on_step is not None and getattr(block, "type", "") == "server_tool_use":
            on_step(SEARCH_STEP if block.name == "web_search" else WEB_STEP)

    if "output_format" in args:
        whole = client.messages.parse(**args)
        for block in getattr(whole, "content", None) or []:
            web(block)
        return whole
    with client.messages.stream(**args) as live:
        for event in live:
            if event.type == "text" and on_text is not None and event.text:
                on_text(event.text)
            elif event.type == "content_block_start":
                web(event.content_block)
        return live.get_final_message()


def _options(spec: "Task", by_name: dict[str, "Tool"], schema: Optional[type]) -> dict[str, Any]:
    """Was jeder Zug mitnimmt: die Werkzeuge (eigene und, wo erlaubt, die Webseite), die
    Gründlichkeit, die feste Form der Antwort."""
    extra: dict[str, Any] = {}
    specs = [t.spec() for t in by_name.values()] + ([WEB_SEARCH, WEB_FETCH] if spec.web else [])
    if specs:
        extra["tools"] = specs
    if spec.effort:
        extra["output_config"] = {"effort": spec.effort}
    if schema is not None:
        extra["output_format"] = schema
    return extra


def _results(by_name: dict[str, "Tool"], calls: list[Any],
             on_step: Optional[Callable[[str], None]], *, last: bool) -> list[dict[str, Any]]:
    """Die Werkzeuge dieses Zugs ausführen – je Aufruf ein Ergebnis; im vorletzten Zug dazu die
    Bitte, jetzt zu antworten."""
    results: list[dict[str, Any]] = []
    for b in calls:
        if on_step is not None and b.name in by_name:
            on_step(by_name[b.name].step(dict(b.input or {})))
        results.append(_use(by_name, b))
    if last:
        results.append({"type": "text", "text": "Antworte jetzt – ohne weiteres Nachschlagen."})
    return results


#: Was der Mensch liest, während der Anbieter überlastet ist – und was unter einer zu langen Antwort steht.
AGAIN_STEP = "Die KI ist ausgelastet, versucht es noch einmal …"
CUT_OFF = "[Hier bricht die Antwort ab, sie war zu lang. Schreib «weiter», dann geht es weiter.]"


def _overloaded(exc: Exception) -> bool:
    status = status_of(exc)
    return status == 429 or status is not None and status >= 500


def _tried(turn: Callable[[float], Any], spec: "Task", deadline: float,
           on_step: Optional[Callable[[str], None]]) -> Any:
    """Ein Zug, bei Überlast bis ``Task.again`` Mal wiederholt – mit wachsender Pause, nie über die Zeit."""
    for n in range(_retries(spec.again) + 1):
        try:
            return turn(max(3.0, deadline - _time.monotonic()))
        except Exception as exc:                               # noqa: BLE001
            wait = 2.0 * 2 ** n
            if n >= _retries(spec.again) or not _overloaded(exc) or deadline - _time.monotonic() < wait + 10:
                raise
            if on_step is not None:
                on_step(AGAIN_STEP)
            _time.sleep(wait)
    return None


def _texts(blocks: list[Any]) -> str:
    """►► **Was die KI nach ihrem letzten Werkzeug sagt.** ◄◄ Davor redet sie mit sich selbst («Ergebnis ist ein
    String; parsen»), auch wenn der Anbieter das Werkzeug in derselben Antwort ausführte (Websuche). Mit Quellen kommt
    ein Satz in mehreren Blöcken: sie gehören ohne Lücke zusammen."""
    out: list[str] = []
    for b in blocks:
        kind = getattr(b, "type", "")
        if kind == "text":
            out.append(getattr(b, "text", "") or "")
        elif kind == "server_tool_use" or kind.endswith("_tool_result"):
            out = []
    return "".join(out).strip()


def _spoken(response: Any, text: str) -> Optional[str]:
    """►► **Die Antwort an den Menschen ist, was die KI ZULETZT sagt.** ◄◄ Was sie zwischen zwei
    Werkzeugen vor sich hin sagt, gehört nicht dazu; schweigt sie am Schluss, gilt ihr letzter Satz. Eine abgebrochene Antwort sagt, dass sie abbricht."""
    if response.stop_reason == "refusal" and not text:
        _PROBLEM.set("Die KI hat abgelehnt.")
    if text and response.stop_reason == "max_tokens":
        text += "\n\n" + CUT_OFF
    return text or None


def converse(db: Session, *, task: str, actor: Optional[UserProfile], system: str,
             content: list[dict], schema: Optional[type[T]], tools: Optional[list[Tool]] = None,
             on_step: Optional[Callable[[str], None]] = None,
             on_text: Optional[Callable[[str], None]] = None,
             stopped: Optional[Callable[[], bool]] = None) -> Any:
    """►►► **Ein Gespräch mit Werkzeugen** – die KI darf nachschlagen (höchstens
    ``Task.rounds`` Züge, alle zusammen in ``Task.timeout``), dann kommt die Antwort in fester
    Form. Jeder Zug ist ein ``ai.call`` (mit Dauer ``ms``); vor jedem Zug gilt der Deckel. Nie
    eine Ausnahme – ``problem()`` sagt, warum nichts kam. ``on_step`` hört jeden Schritt (live
    im «+»), ``stopped`` hält vor dem nächsten Zug an (die Person drückte «Stopp»).

    **Zwei Formen der Antwort**: mit ``schema`` eine geprüfte Form (das Ergebnis ist das Modell);
    ohne ``schema`` Text für einen Menschen – er kommt **gestreamt** (``on_text`` hört jedes
    Stück), das Ergebnis ist, was sie zuletzt sagt (``_spoken``).

    **Zwischenspeicher**: Anleitung und Werkzeuge sind in jedem Zug gleich – der Anbieter merkt
    sie sich (``cache_control``), jeder weitere Zug liest sie schneller und für einen Zehntel. ◄◄◄"""
    _PROBLEM.set("")
    blocked = _gate()
    if blocked:
        _PROBLEM.set(blocked)
        return None
    spec = TASKS[task]
    by_name = {t.name: t for t in tools or []}
    # Kein Link, der für jemanden handelt, geht zur KI (``domain/door_links``) – hier zuletzt, für jede Aufgabe.
    content = [{**b, "text": door_links.strip(b["text"])} if b.get("type") == "text" else b for b in content]
    messages: list[dict[str, Any]] = [{"role": "user", "content": content}]
    extra = _options(spec, by_name, schema)
    deadline = _time.monotonic() + _left(spec.timeout)
    cached = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    # Was seit dem letzten eigenen Werkzeug kam – über Pausen des Anbieters hinweg EINE Antwort.
    said, blocks = "", []
    for turn in range(1, max(1, spec.rounds) + 1):
        if stopped is not None and stopped():
            _PROBLEM.set(STOPPED)
            return None
        if not available(db):
            _PROBLEM.set("Der Tagesdeckel der KI ist erreicht – morgen wieder.")
            return None
        left = deadline - _time.monotonic()
        if left < 3:
            _PROBLEM.set("Die KI hat zu lange gebraucht – gleich noch einmal.")
            return None
        usage: dict[str, Any] = {"turn": turn}
        began = _time.monotonic()
        try:
            # Im letzten Zug gibt es keine Werkzeuge mehr – sonst endete er ohne ein Wort.
            final = {"tool_choice": {"type": "none"}} if turn == spec.rounds > 1 and "tools" in extra else {}
            response = _tried(lambda rest: _turn(
                _client(rest, _retries(spec.retries)), on_text if schema is None else None, on_step,
                model=spec.model, max_tokens=spec.max_tokens, system=cached,
                messages=_cached(messages), **extra, **final), spec, deadline, on_step)
            usage.update({**_tokens(response.usage), "stop": response.stop_reason, "ms": _ms(began)})
        except Exception as exc:                               # noqa: BLE001
            usage.update({"error": type(exc).__name__, "status": status_of(exc),
                          "ms": _ms(began)})
            _record(db, task, spec.model, actor, usage)
            _PROBLEM.set(problem_of(exc))
            report.warn(f"ai.{task} failed: {exc!r}")
            return None
        calls = [b for b in getattr(response, "content", None) or [] if getattr(b, "type", "") == "tool_use"]
        usage["tools"] = [b.name for b in calls] or None
        usage["web"] = _web(getattr(response, "content", None))
        _record(db, task, spec.model, actor, usage)
        blocks += getattr(response, "content", None) or []
        said = _texts(blocks) or said
        if response.stop_reason == "pause_turn":
            # Der Anbieter hat beim Lesen einer Seite pausiert: dieselbe Antwort zurück, er
            # macht dort weiter – ohne neue Nachricht (sie liefe sonst doppelt).
            messages.append({"role": "assistant", "content": _replay(response.content)})
            continue
        if response.stop_reason == "tool_use" and calls:
            blocks = []
            messages.append({"role": "assistant", "content": _replay(response.content)})
            messages.append({"role": "user", "content": _results(
                by_name, calls, on_step, last=turn == spec.rounds - 1)})
            continue
        if schema is None:
            return _spoken(response, said)
        result = response.parsed_output if response.stop_reason not in ("refusal", "max_tokens") else None
        if result is None:
            _PROBLEM.set("Die KI hat abgelehnt." if response.stop_reason == "refusal"
                         else "Die Antwort der KI war unvollständig.")
        return result
    _PROBLEM.set("Die KI kam zu keinem Ergebnis (zu viel nachgeschlagen).")
    return (said or None) if schema is None else None


# ─── Vertex AI: Bedeutungs-Zahlen und Abschreiben ────────────────────────────────────────

#: Das Hilfsmodell für Bedeutungs-Zahlen und ihre Länge (``ai_memory.embedding``).
EMBED_MODEL = "gemini-embedding-001"
EMBED_DIMS = 768
#: ►► **Die Modelle, die abschreiben** – live, während jemand spricht, und ein Stück Ton am Stück. ◄◄
LIVE_MODEL = "gemini-transcribe-live-1"
TRANSCRIBE_MODEL = "gemini-transcribe-1"
#: Welche Sprache erwartet wird – ein Hinweis, kein Zwang (Mundart kennt der Anbieter nicht als eigene Sprache).
VOICE_LANGUAGES = ["de-DE"]


#: Nach einer Abweisung (nicht eingerichtet, kein Recht, Modell unbekannt) ruht ein Modell
#: eine Stunde.
_VERTEX_PAUSE_S = 3600.0
#: Je Modell: bis wann (``time.monotonic``) es nach einer Abweisung ruht.
_vertex_paused: dict[str, float] = {}
#: Hat das Modell beim letzten Abschreiben den Inhalt abgelehnt (nicht: war es nicht erreichbar)?
_REFUSED: ContextVar[bool] = ContextVar("ai_refused", default=False)


def _vertex_ready(model: str) -> bool:
    return bool(get_settings().vertex_project) and _time.monotonic() >= _vertex_paused.get(model, 0.0)


def embed_ready() -> bool:
    return _vertex_ready(EMBED_MODEL)


def refused() -> bool:
    """Hat das Modell beim letzten ``transcribe`` **den Inhalt** abgelehnt? Dann hilft kein neuer Versuch."""
    return _REFUSED.get()


def _vertex_session():
    """Die Sitzung zu Vertex AI – unter einer Zeitgrenze ohne zweiten Versuch (``_retries``)."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    return AuthorizedSession(creds, max_refresh_attempts=_retries(2))


def _vertex_problem(status: Optional[int], text: str, what: str = "Bedeutungs-Zahlen",
                    model: str = "", region: str = "") -> str:
    if status in (401, 403):
        return ("Vertex AI ist nicht eingerichtet oder der Dienst darf es nicht nutzen "
                "(einmal infra/setup-vertex.sh).")
    if status == 404:
        setting = "VERTEX_VOICE_REGION" if model in VOICE_PRICES else "VERTEX_REGION"
        return (f"Das Modell «{model}» für {what} gibt es in der Region «{region}» nicht – "
                f"eine andere Region in {setting} setzen.")
    if status == 429:
        return "Vertex AI ist gerade ausgelastet – gleich noch einmal."
    return f"Vertex AI antwortet nicht ({status or 'kein Netz'}): {text[:160]}"


@dataclass
class _VertexCall:
    """Ein Aufruf an Vertex AI: die Antwort (``data``), was ins ``ai.call`` gehört (``usage``),
    ob überhaupt gefragt wurde (``asked``) und der HTTP-Status einer Abweisung."""
    asked: bool = False
    data: Optional[dict[str, Any]] = None
    usage: dict[str, Any] = field(default_factory=dict)
    status: Optional[int] = None


def _vertex_blocked(db: Session, model: str, what: str) -> Optional[str]:
    """Warum Vertex AI jetzt nicht gefragt wird (Einrichtung, Pause nach Abweisung, Deckel) – oder ``None``."""
    if not get_settings().vertex_project:
        return f"{what} ist nicht eingerichtet (VERTEX_PROJECT fehlt)."
    if not _vertex_ready(model):
        return "Vertex AI hat eben abgewiesen – in einer Stunde wieder (infra/setup-vertex.sh)."
    cap = cap_chf()
    if cap > 0 and spent_today(db) >= cap:
        return "Der Tagesdeckel der KI ist erreicht – morgen wieder."
    return None


def _vertex_host(region: str) -> str:
    """Eine Region hat ihre eigene Adresse; der Verbund «eu» eine andere Form."""
    return f"aiplatform.{region}.rep.googleapis.com" if region in ("eu", "us") else f"{region}-aiplatform.googleapis.com"


def _vertex(db: Session, *, model: str, method: str, body: dict[str, Any], limit: float,
            least: float, what: str, region: str = "", version: str = "v1") -> _VertexCall:
    """►►► **Ein Aufruf an Vertex AI** (Region ``region``, sonst ``VERTEX_REGION``) – EINE Stelle für Bedeutungs-
    Zahlen und Abschreiben: Einrichtung, Pause nach Abweisung, Deckel, Zeitgrenze (``until``, kein
    zweiter Versuch), Fehler als ein Satz in ``problem()``. Ins Log schreibt der Aufrufer
    (``_record``), denn nur er kennt die Tokens. ◄◄◄"""
    outside.now("die KI")
    settings = get_settings()
    blocked = _vertex_blocked(db, model, what)
    if blocked:
        _PROBLEM.set(blocked)
        return _VertexCall()
    wait = _left(limit)
    if wait < least:
        _PROBLEM.set(f"Keine Zeit mehr für {what} – gleich noch einmal.")
        return _VertexCall()
    region = region or settings.vertex_region
    url = (f"https://{_vertex_host(region)}/{version}/projects/{settings.vertex_project}"
           f"/locations/{region}/publishers/google/models/{model}:{method}")
    out = _VertexCall(asked=True)
    try:
        r = _vertex_session().post(url, data=json.dumps(body), timeout=wait,
                                   headers={"Content-Type": "application/json"})
        if r.status_code != 200:
            out.usage, out.status = {"error": "http", "status": r.status_code}, r.status_code
            _PROBLEM.set(_vertex_problem(r.status_code, r.text, what, model, region))
            if r.status_code in (401, 403, 404):
                _vertex_paused[model] = _time.monotonic() + _VERTEX_PAUSE_S
        else:
            out.data = r.json()
    except Exception as exc:                                   # noqa: BLE001
        name = type(exc).__name__
        out.usage = {"error": name}
        _PROBLEM.set(_vertex_problem(None, str(exc), what))
        report.warn(f"ai.{method} ({model}) failed: {exc!r}")
    return out


def embed(db: Session, text: str, *, actor: Optional[UserProfile], query: bool = False
          ) -> Optional[list[float]]:
    """►►► **Die Bedeutungs-Zahlen eines Textes** (Vertex AI, Region ``VERTEX_REGION``) – oder
    ``None`` (nicht eingerichtet, Deckel, Fehler; ``problem()`` sagt warum). ``query``: der Text
    sucht (die Frage), sonst wird er gefunden (der Fall). Ein ``ai.call`` wie jeder Aufruf. ◄◄◄"""
    _PROBLEM.set("")
    body = {"instances": [{"content": text[:8000],
                           "task_type": "RETRIEVAL_QUERY" if query else "RETRIEVAL_DOCUMENT"}],
            "parameters": {"outputDimensionality": EMBED_DIMS, "autoTruncate": True}}
    call = _vertex(db, model=EMBED_MODEL, method="predict", body=body, limit=20.0, least=2.0,
                   what="Bedeutungs-Zahlen")
    if not call.asked:
        return None
    values: Optional[list[float]] = None
    usage = call.usage
    if call.data is not None:
        try:
            pred = call.data["predictions"][0]["embeddings"]
            values = [float(v) for v in pred["values"]]
            usage = {"in": int(pred.get("statistics", {}).get("token_count") or len(text) // 4)}
            if len(values) != EMBED_DIMS:
                values = None
                _PROBLEM.set("Vertex AI lieferte Zahlen in der falschen Länge.")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            usage = {"error": type(exc).__name__}
            _PROBLEM.set("Vertex AI lieferte keine Bedeutungs-Zahlen.")
    _record(db, "embed", EMBED_MODEL, actor, usage)
    return values


# ─── Abschreiben: ein Stück Ton, oder live ─────────────────────────────────────────────────

#: Nur so ist der Text ganz – jedes andere Ende (abgelehnt, abgeschnitten, unbekannt) ist keiner.
_WHOLE = frozenset({"", "STOP"})
#: So endet er, wenn die Aufnahme für eine Antwort zu lang war.
_TOO_LONG = frozenset({"MAX_TOKENS", "CONTINUATION"})


def voice_config(words: list[str]) -> dict[str, Any]:
    """Wie abgeschrieben wird – dieselbe Form live und am Stück: die Sprache und die Namen des Hauses."""
    return {"languageCodes": VOICE_LANGUAGES, **({"customVocabulary": words} if words else {})}


def swiss(text: str) -> str:
    """Schweizer Schreibweise: nie «ß» (das Modell nimmt dafür keinen Auftrag an)."""
    return text.replace("ß", "ss").replace("ẞ", "SS")


def _transcript(data: dict[str, Any]) -> tuple[Optional[str], str]:
    """Der Text aus der Antwort und wie sie endete – ``None``: abgelehnt oder abgeschnitten, nie still übernommen."""
    candidates = data.get("candidates") or []
    blocked = (data.get("promptFeedback") or {}).get("blockReason")
    if blocked:
        return None, str(blocked)
    if not candidates:
        return "", "none"                       # Stille: nichts gesagt
    stop = str(candidates[0].get("finishReason") or "")
    if stop not in _WHOLE:
        return None, stop
    parts = (candidates[0].get("content") or {}).get("parts") or []
    said = [str(p.get("text") or (p.get("audioTranscription") or {}).get("text") or "") for p in parts]
    return swiss("".join(said)).strip(), stop


def transcribe(db: Session, raw: bytes, mime: str, *, actor: Optional[UserProfile], seconds: float,
               words: list[str]) -> Optional[str]:
    """►►► **Ein Stück Ton abschreiben** (Google, Region ``VERTEX_VOICE_REGION``) – der Text (leer bei Stille) oder
    ``None``: ``problem()`` sagt warum, ``refused()``, ob ein neuer Versuch nichts hilft. Dieselbe Tür wie alles:
    Deckel, ``until``, Pause nach Abweisung, ein ``ai.call``. Gegangen wird direkt am Dienst: eine lange Tondatei darf
    Minuten brauchen (das Hosting schnitte nach 60 s ab). ◄◄◄"""
    _PROBLEM.set("")
    _REFUSED.set(False)
    body = {"contents": [{"role": "user", "parts": [
                {"inlineData": {"mimeType": mime, "data": base64.standard_b64encode(raw).decode("ascii")}}]}],
            "generationConfig": {"audioTranscriptionConfig": voice_config(words)}}
    began = _time.monotonic()
    call = _vertex(db, model=TRANSCRIBE_MODEL, method="generateContent", body=body, limit=240.0, least=5.0,
                   what="Abschreiben", region=get_settings().vertex_voice_region, version="v1beta1")
    if not call.asked:
        return None
    text: Optional[str] = None
    usage: dict[str, Any] = dict(call.usage)
    if call.data is not None:
        text, usage["stop"] = _transcript(call.data)
        if text is None:
            _REFUSED.set(True)
            _PROBLEM.set("Die Aufnahme ist zu lang – in kürzeren Teilen hochladen." if usage["stop"] in _TOO_LONG
                         else f"Google hat die Aufnahme nicht abgeschrieben ({usage['stop']}).")
    elif call.status == 400:
        _REFUSED.set(True)
    _record(db, "transcribe", TRANSCRIBE_MODEL, actor, {**usage, "seconds": round(seconds, 1), "ms": _ms(began)})
    return text


def live_blocked(db: Session) -> Optional[str]:
    """Warum jetzt nicht live mitgeschrieben wird – oder ``None``."""
    outside.now("die KI")
    return _vertex_blocked(db, LIVE_MODEL, "Mitschreiben")


def live_line(words: list[str]) -> tuple[str, dict[str, str], dict[str, Any]]:
    """►► **Die Leitung zum Mitschreiben**: Adresse, Anmeldung und die erste Nachricht – der Rest ist
    ``services/dictation``. ◄◄ Ohne ``sessionResumption``: sonst hielte Google die Aufnahme einen Tag."""
    settings = get_settings()
    region = settings.vertex_voice_region
    session = _vertex_session()
    if not session.credentials.valid:
        from google.auth.transport.requests import Request
        session.credentials.refresh(Request())
    url = f"wss://{_vertex_host(region)}/ws/google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
    model = f"projects/{settings.vertex_project}/locations/{region}/publishers/google/models/{LIVE_MODEL}"
    setup = {"setup": {"model": model, "generationConfig": {"responseModalities": ["TEXT"]},
                       "inputAudioTranscription": voice_config(words)}}
    return url, {"Authorization": f"Bearer {session.credentials.token}"}, setup


def live_refused(status: Optional[int]) -> str:
    """Google liess uns nicht herein – der Satz dazu; nach einer Abweisung ruht das Modell eine Stunde (und meldet sich
    einmal: die Sicherheitskopie deckte es sonst still zu)."""
    if status in (401, 403, 404):
        _vertex_paused[LIVE_MODEL] = _time.monotonic() + _VERTEX_PAUSE_S
        report.error(f"Diktieren live: Google weist ab ({status}) – eine Stunde Pause, solange am Stück.")
    return _vertex_problem(status, "", "Mitschreiben", LIVE_MODEL, get_settings().vertex_voice_region)


def live_done(db: Session, actor: UserProfile, usage: dict[str, Any]) -> None:
    """Ein Diktat ist zu Ende – sein ``ai.call`` (Sekunden, Kosten, wie lange bis zum ersten Wort und zum Schluss)."""
    _record(db, "dictation", LIVE_MODEL, actor, usage)
