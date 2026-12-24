"""►►► **Diktieren – der Text steht da, während jemand spricht.** ◄◄◄

Der Browser spricht mit uns (ein WebSocket am Dienst selbst), wir mit Google (``ai.live_line``). Wir reichen den Ton
durch und den Text zurück; gespeichert wird beides nicht – was bleibt, ist ein ``ai.call`` mit Dauer und Kosten.

* **Der Browser behält die Aufnahme**, bis der Text da ist. Reisst eine der zwei Leitungen, sagt der Schluss es
  (``problem`` · ``complete: false``), und der Browser schickt die Aufnahme einmal ganz (``whole``) – darum gibt es
  hier kein Wiederverbinden und keinen Zwischenspeicher.
* **Derselbe Weg für eine Tondatei** (``whole``).
* **Die Namen des Hauses** gehen als Wortliste mit (``words``): Personen, Firmen, Artikel – sonst hört das Modell
  «Fritsche» als «Fritzsche».

Nachrichten: der Browser schickt ``{"token"}``, dann Ton (PCM, 16 kHz, 16 Bit, mono), am Ende ``{"end": true}``;
wir ``{"ready"}``, ``{"now"}`` (vorläufig, ersetzt das vorige), ``{"text"}`` (fest, kommt dazu), zuletzt
``{"done", "complete"}`` oder ``{"problem"}``.
"""

from __future__ import annotations

import asyncio
import base64
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException

from ..core import report
from ..core.actor import act
from ..core.auth import person_of
from ..core.database import SessionLocal
from ..domain import audio, policy
from ..domain.errors import Invalid, Rejected, TooLarge, Unavailable
from ..models import Article, CompanySettings, UserProfile
from . import ai, articles

RATE = 16_000
BYTES_PER_S = RATE * 2
#: So lange dauert ein Diktat höchstens (Google trennt nach 10 Minuten; der Browser hält vorher an).
MAX_S = 9 * 60 + 40
#: Ein Stück Ton vom Browser – mehr als ein paar Sekunden schickt er nie auf einmal.
MAX_FRAME = 512 * 1024
#: Kommt so lange nichts vom Browser, ist er weg.
IDLE_S = 30.0
#: Nach dem Ende und nach jedem Wort danach: so lange still, dann war es das letzte. Google sagt nicht, welches das
#: letzte ist (die Reihenfolge ist nicht zugesichert) – ``turnComplete`` zählt darum nicht.
QUIET_S = 1.5
#: Kam der Ton schneller als gesprochen (die Leitung stand spät), arbeitet Google nach: so viel länger höchstens.
LAG_S = 4.0
#: … und so lange höchstens; dann fehlt etwas, und der Browser schickt die Aufnahme ganz.
TAIL_S = 8.0
#: Stille am Schluss, damit der Anbieter den Satz abschliesst.
SILENCE = b"\0" * int(BYTES_PER_S * 0.8)
MAX_WHOLE = audio.MAX_MB * 1024 * 1024
#: So viele Aufnahmen am Stück zugleich: jede hält eine Datenbankverbindung (von zehn) und viel Speicher.
_AT_ONCE = threading.BoundedSemaphore(2)
#: So viele Namen nimmt der Anbieter höchstens (1000) – je Art die neuesten.
WORDS_EACH = 300


def words(db: Session) -> list[str]:
    """Die Namen des Hauses – was das ERP jedem Personal zeigt."""
    people = db.query(UserProfile.first_name, UserProfile.last_name).order_by(UserProfile.id.desc()).limit(WORDS_EACH)
    firms = db.query(CompanySettings.company_name).filter(CompanySettings.is_active.is_(True)) \
        .order_by(CompanySettings.id.desc()).limit(WORDS_EACH)
    things = db.query(articles.NAME).select_from(Article).order_by(Article.id.desc()).limit(WORDS_EACH)
    names = [" ".join(p for p in row if p) for row in people] + [n for (n,) in firms] + [n for (n,) in things]
    return list(dict.fromkeys(n.strip()[:80] for n in names if n and n.strip()))


def whole(db: Session, raw: bytes, mime: str, name: str, seconds: float, person: UserProfile) -> str:
    """►► **Eine Aufnahme oder Tondatei am Stück** – der Text; geht es nicht, der Satz dazu. ◄◄"""
    kind = audio.kind_of(mime, name)
    if kind is None:
        raise Invalid(f"«{name}» ist keine Tondatei, die sich abschreiben lässt (m4a, mp3, wav, ogg, webm, aac, flac).",
                      field="file")
    if not raw:
        raise Invalid("Die Aufnahme ist leer.", field="file")
    if len(raw) > MAX_WHOLE:
        raise TooLarge(f"«{name}» ist zu gross ({len(raw) // 1024 // 1024} MB, höchstens {audio.MAX_MB} MB).",
                       field="file")
    if not _AT_ONCE.acquire(blocking=False):
        raise Unavailable("Es werden gerade schon zwei Aufnahmen abgeschrieben – gleich noch einmal.")
    try:
        text = ai.transcribe(db, raw, kind, actor=person, seconds=seconds or _seconds(raw, kind), words=words(db))
    finally:
        _AT_ONCE.release()
    if text is None:
        why = ai.problem() or "Die Aufnahme liess sich nicht abschreiben."
        raise Invalid(why, field="file") if ai.refused() else Unavailable(why)
    return text


def _seconds(raw: bytes, kind: str) -> float:
    """Die Dauer, wenn der Browser sie nicht kennt – aus der Grösse, eher zu lang (sie zählt nur für die Kosten)."""
    return len(raw) / (BYTES_PER_S if kind in ("audio/wav", "audio/flac") else 2_000)


@dataclass
class _Talk:
    """Ein Diktat: was hereinkam, was dasteht, wann zuletzt etwas geschah."""
    seconds: float = 0.0
    #: Vorläufiger Text, dem noch kein fester folgte.
    pending: bool = False
    began: float = field(default_factory=time.monotonic)
    first_ms: Optional[int] = None
    ended: Optional[float] = None
    heard: float = 0.0

    def settled(self) -> bool:
        """Ist nach dem Ende alles da?"""
        if self.pending or self.ended is None:
            return False
        lag = min(LAG_S, max(0.0, self.seconds - (self.ended - self.began)))
        return time.monotonic() - max(self.heard, self.ended) > QUIET_S + lag


def _open(token: str) -> tuple[int, str, dict[str, str], dict[str, Any]]:
    """Wer spricht, und die Leitung – in eigener, sofort wieder freier Sitzung."""
    db = SessionLocal()
    try:
        person = person_of(db, token)
        policy.require(person, "erp")
        blocked = ai.live_blocked(db)
        if blocked:
            raise Unavailable(blocked)
        line = ai.live_line(words(db))
        db.commit()
        return (person.id, *line)
    finally:
        db.close()


def _close(person_id: int, usage: dict[str, Any]) -> None:
    db = SessionLocal()
    try:
        person = db.get(UserProfile, person_id)
        act(db, "person", person.object_id, "ui")
        ai.live_done(db, person, usage)
        db.commit()
    finally:
        db.close()


def _said(raw: Optional[str]) -> dict[str, Any]:
    """Eine Nachricht des Browsers – was keine ist, ist leer (hier darf jeder anklopfen)."""
    try:
        got = json.loads(raw or "{}")
    except ValueError:
        return {}
    return got if isinstance(got, dict) else {}


async def _ready(google: Any, setup: dict[str, Any]) -> None:
    """Die erste Nachricht und Googles Antwort. Eine Abweisung kommt manchmal erst hier, als Schluss mit Grund."""
    try:
        await google.send(json.dumps(setup))
        answer = json.loads(await asyncio.wait_for(google.recv(), 10))
    except ConnectionClosed as e:
        code, why = (e.rcvd.code, e.rcvd.reason) if e.rcvd else (None, "")
        report.warn(f"Mitschreiben: Google schliesst nach der ersten Nachricht ({code}: {why})")
        raise Unavailable(ai.live_refused(404 if code in (1007, 1008) else None))
    if "setupComplete" not in answer:
        raise ValueError("Google hat nicht mit «setupComplete» geantwortet.")


async def _hear(ws: WebSocket, google: Any, t: _Talk) -> None:
    """Browser → Google, bis ``end`` oder die Zeit um ist."""
    while t.seconds < MAX_S:
        got = await asyncio.wait_for(ws.receive(), IDLE_S)
        if got["type"] == "websocket.disconnect":
            raise WebSocketDisconnect
        raw = got.get("bytes")
        if raw is None:
            if _said(got.get("text")).get("end"):
                break
            continue
        if len(raw) > MAX_FRAME:
            raise ValueError("Ein Stück Ton ist zu gross.")
        t.seconds += len(raw) / BYTES_PER_S
        await _send(google, raw)
    await _send(google, SILENCE)
    await google.send(json.dumps({"realtimeInput": {"audioStreamEnd": True}}))
    t.ended = time.monotonic()


async def _send(google: Any, raw: bytes) -> None:
    await google.send(json.dumps({"realtimeInput": {"audio": {
        "data": base64.standard_b64encode(raw).decode("ascii"), "mimeType": f"audio/pcm;rate={RATE}"}}}))


async def _write(ws: WebSocket, google: Any, t: _Talk) -> None:
    """Google → Browser, bis Google schliesst."""
    async for message in google:
        content = json.loads(message).get("serverContent") or {}
        now = str((content.get("interimInputTranscription") or {}).get("text") or "")
        final = str((content.get("inputTranscription") or {}).get("text") or "")
        if now or final:
            t.heard, t.pending = time.monotonic(), bool(now)
            if t.first_ms is None:
                t.first_ms = int((t.heard - t.began) * 1000)
            if final:
                await ws.send_json({"text": ai.swiss(final)})
            if now:
                await ws.send_json({"now": ai.swiss(now)})


async def _relay(ws: WebSocket, google: Any, t: _Talk) -> bool:
    """Beide Richtungen, bis alles dasteht – ``True``, wenn nichts fehlt."""
    hear, write = asyncio.create_task(_hear(ws, google, t)), asyncio.create_task(_write(ws, google, t))
    try:
        await asyncio.wait({hear, write}, return_when=asyncio.FIRST_COMPLETED)
        if not hear.done():                     # Google ging zuerst
            write.result()
            return False
        hear.result()
        while not write.done() and time.monotonic() - (t.ended or 0) < TAIL_S:
            if t.settled():
                return True
            await asyncio.sleep(0.05)
        return False                            # Google ging, oder es kam kein Ende
    finally:
        for task in (hear, write):
            task.cancel()
        await asyncio.gather(hear, write, return_exceptions=True)


async def live(ws: WebSocket) -> None:
    """►►► **Ein Diktat, vom ersten bis zum letzten Wort.** ◄◄◄ Nie eine Ausnahme nach aussen: was nicht geht, sagt
    ein Satz, und der Browser hat die Aufnahme noch."""
    await ws.accept()
    person: Optional[int] = None
    t, stop, problem = _Talk(), "done", ""
    try:
        first = _said((await asyncio.wait_for(ws.receive(), 10)).get("text"))
        person, url, headers, setup = await run_in_threadpool(_open, str(first.get("token") or ""))
        async with connect(url, additional_headers=headers, open_timeout=10, close_timeout=2,
                           max_size=1024 * 1024) as google:
            await _ready(google, setup)
            t.began = time.monotonic()
            await ws.send_json({"ready": True})
            complete = await _relay(ws, google, t)
        stop = "done" if complete else "cut"
        await ws.send_json({"done": True, "complete": complete})
    except (WebSocketDisconnect, RuntimeError):
        stop = "gone"                           # der Browser ist weg: niemand wartet mehr
    except Rejected as e:
        stop, problem = "refused", e.detail
    except InvalidStatus as e:
        stop, problem = "refused", ai.live_refused(e.response.status_code)
        report.warn(f"Mitschreiben: {problem}")
    except (WebSocketException, TimeoutError, OSError, ValueError) as e:
        stop, problem = "broken", "Das Mitschreiben ist abgebrochen."
        report.warn(f"Mitschreiben abgebrochen ({e!r})")
    except Exception as e:                      # noqa: BLE001 – z. B. die Anmeldung bei Google
        stop, problem = "broken", "Mitschreiben geht gerade nicht."
        report.error(f"Mitschreiben gescheitert ({e!r})")
    await _finish(ws, person, t, stop, problem)


async def _finish(ws: WebSocket, person: Optional[int], t: _Talk, stop: str, problem: str) -> None:
    """Der Satz an den Browser, die Leitung zu, der Aufruf ins Log."""
    if person is not None and t.seconds:
        tail = int((time.monotonic() - t.ended) * 1000) if t.ended else None
        await run_in_threadpool(_close, person, {"seconds": round(t.seconds, 1), "stop": stop,
                                                 "first_ms": t.first_ms, "tail_ms": tail})
    try:
        if problem:
            await ws.send_json({"problem": problem})
        await ws.close()
    except (WebSocketDisconnect, RuntimeError):
        pass
