"""►►► **Wie gross eine Anfrage sein darf – die eine Schicht davor.** ◄◄◄

Mitgezählt wird **beim Empfangen**, nicht nach der angekündigten Länge; darüber ist Schluss, mit 413 in der Form jeder
Abweisung. Höchstens ``DEFAULT`` – die grösste echte Anfrage ohne Datei (ein Gespräch mit 200'000 Zeichen, eine
Unterschrift) bleibt weit darunter (Wächter ``tests/test_body_limit.py``).

**Was mehr braucht, sagt die Route selbst**: hat sie ein Datei-Feld (``UploadFile``), gilt ``FILES``; liest sie den Rumpf
von Hand, trägt sie ``openapi_extra=body_max(…)``. Eine Liste, die jemand nachführen müsste, gibt es nicht.
WebSockets und die Antwort (auch ein Strom) gehen unberührt durch.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Iterable, Optional

from fastapi.params import File
from fastapi.responses import JSONResponse
from fastapi.routing import iter_route_contexts
from starlette.routing import compile_path
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..domain.errors import TooLarge

MB = 1024 * 1024
#: Eine Anfrage ohne Datei.
DEFAULT = 3 * MB
#: Eine Route mit Datei: Cloud Run nimmt 32 MB an, eine Datei darf 30 MB haben (``attachments.MAX_FILE_BYTES``).
FILES = 32 * MB
#: So sagt eine Route ihre eigene Grenze (in ihren Angaben zur Schnittstelle).
KEY = "x-body-max"


def body_max(size: int) -> dict[str, int]:
    """Die eigene Grenze einer Route, die ihren Rumpf von Hand liest – als ``openapi_extra``."""
    return {KEY: size}


def limits(routes: Iterable[Any]) -> list[tuple[re.Pattern[str], set[str], int]]:
    """►► Welche Route mehr annimmt als ``DEFAULT`` – Pfad, Methoden, Grenze; aus den Routen gelesen. ◄◄"""
    out = []
    for c in iter_route_contexts(routes):
        route = c.original_route
        fields = getattr(getattr(route, "dependant", None), "body_params", [])
        own = (getattr(route, "openapi_extra", None) or {}).get(KEY)
        size = own or (FILES if any(isinstance(f.field_info, File) for f in fields) else None)
        if size:
            out.append((compile_path(c.path)[0], set(c.methods or ()), size))
    return out


class BodyLimit:
    def __init__(self, app: ASGIApp, routes: Callable[[], Iterable[Any]]) -> None:
        self.app, self.routes = app, routes
        self.larger: Optional[list[tuple[re.Pattern[str], set[str], int]]] = None

    def _limit(self, scope: Scope) -> int:
        if self.larger is None:
            self.larger = limits(self.routes())
        return next((size for path, methods, size in self.larger
                     if scope["method"] in methods and path.match(scope["path"])), DEFAULT)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        got, limit, over, started = 0, DEFAULT, None, False

        async def counted() -> Message:
            nonlocal got, limit, over
            message = await receive()
            got += len(message.get("body") or b"")
            if got > limit:
                limit = self._limit(scope)      # erst jetzt nachsehen: fast jede Anfrage ist klein
                if got > limit:
                    over = TooLarge(f"Die Anfrage ist zu gross – höchstens {limit // MB} MB.")
                    raise over
            return message

        async def answer(message: Message) -> None:
            nonlocal started
            if over is None or started:
                started = started or message["type"] == "http.response.start"
                return await send(message)
            # Was die Route aus dem abgebrochenen Rumpf machte («nicht lesbar»), weicht dem wahren Grund – einmal.
            if message["type"] == "http.response.start":
                await JSONResponse(over.body(), status_code=over.status)(scope, receive, send)

        await self.app(scope, counted, answer)
