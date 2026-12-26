"""►►► **Der Besucher einer öffentlichen Tür** – wer sendet, wie oft, aus welchem Land. ◄◄◄

EINE Stelle für alle Türen ohne Anmeldung (Anfrage, Newsletter, Passkey-Anmeldung):

* ``sender_key`` – wer sendet, so weit man es weiss (die letzten ``TRUSTED_HOPS`` Adressen
  von ``X-Forwarded-For``, von IPv6 das Netz des Anschlusses).
* ``allow_sender`` – höchstens ``limit`` je Absender und Stunde: darüber wird abgewiesen.
* ``allow_all`` – ``GLOBAL_LIMIT`` insgesamt je Tür und Instanz. **Diese Grenze sperrt nie jemanden
  aus**: darüber fällt nur das Teure weg (Anfrage: ohne KI und Bestätigung; Anmeldelink: über Firebase),
  oder sie liegt so hoch, dass sie nur die Datenbank schützt (Passkey).
* ``allow_send`` – beides zusammen. Gezählt wird nur im Arbeitsspeicher dieser Instanz.
* ``allow_link`` – höchstens ``limit`` je Link und Stunde (eine Tür hinter einem Link, z. B. «Zahlungspflichtig
  annehmen»), dazu ``allow_all`` – das erst, wenn der Link gilt.
* ``tried`` · ``count`` – zählen, ohne zugleich abzuweisen: eine Tür, bei der nur falsche Versuche zählen (``services/device``).
* ``country`` – das Land des Besuchers (``geoip``), für die Gesellschaft, die ihm antwortet.
"""

from __future__ import annotations

import ipaddress
import time
from collections import deque
from threading import Lock
from typing import Optional

from starlette.requests import Request

from . import geoip

WINDOW_SECONDS = 3600
#: Sendungen **insgesamt** je Tür, Stunde und Instanz.
GLOBAL_LIMIT = 60
#: So viele Einträge hängen die Proxys vor uns an ``X-Forwarded-For`` an (Firebase Hosting
#: zwei, dazu Cloud Run). Weniger zu lesen, machte womöglich alle Besucher zu einem Absender.
TRUSTED_HOPS = 3
#: So viele Absender merkt sich eine Instanz.
MAX_KEYS = 10_000

_hits: dict[str, deque[float]] = {}
_hits_lock = Lock()


def reset() -> None:
    """Für Tests: Zähler leeren."""
    with _hits_lock:
        _hits.clear()


def _allow(key: str, limit: int) -> bool:
    now = time.monotonic()
    with _hits_lock:
        q = _hits.setdefault(key, deque())
        while q and now - q[0] > WINDOW_SECONDS:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        if len(_hits) > MAX_KEYS:
            _forget(now)
        return True


def tried(key: str) -> int:
    """Wie oft in der letzten Stunde schon gezählt wurde – ohne mitzuzählen (``count``)."""
    now = time.monotonic()
    with _hits_lock:
        return sum(1 for at in _hits.get(key, ()) if now - at <= WINDOW_SECONDS)


def count(key: str, limit: int) -> None:
    """Einen Versuch zählen, etwa nur die falschen."""
    _allow(key, limit)


def _forget(now: float) -> None:
    """Speicher begrenzen: was abgelaufen ist, geht weg – genügt das nicht, die ältere Hälfte der Absender. Die Zähler
    über alles (``…:all``) bleiben."""
    for k in [k for k, v in _hits.items() if not v or now - v[-1] > WINDOW_SECONDS]:
        del _hits[k]
    if len(_hits) > MAX_KEYS:
        for k in [k for k in _hits if not k.endswith(":all")][:MAX_KEYS // 2]:
            del _hits[k]


def _peer(request: Request) -> Optional[str]:
    return request.client.host if request.client else None


def _address(entry: str) -> Optional[str]:
    """Ein Eintrag der Kette als Adresse – von IPv6 das Netz (/64: ein Anschluss hat Milliarden Adressen);
    ``None``, wenn es keine ist."""
    try:
        ip = ipaddress.ip_address(entry.strip().strip("[]"))
    except ValueError:
        return None
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return str(ip) if ip.version == 4 else str(ipaddress.ip_network((ip, 64), strict=False).network_address)


def sender_key(request: Request) -> str:
    """Wer sendet – ohne Proxy (lokal) die Gegenstelle. Ist kein Eintrag eine Adresse, zählen sie, wie sie
    dastehen: die Gegenstelle wäre dann der Proxy, für alle derselbe."""
    entries = [e.strip() for e in ",".join(request.headers.getlist("x-forwarded-for")).split(",") if e.strip()]
    chain = [a for a in map(_address, entries) if a] or entries
    return ",".join(chain[-TRUSTED_HOPS:]) if chain else (_peer(request) or "unbekannt")


def allow_sender(kind: str, request: Request, limit: int) -> bool:
    """Je Absender ``limit`` je Stunde."""
    return _allow(f"{kind}:{sender_key(request)}", limit)


def allow_send(kind: str, request: Request, limit: int, total: Optional[int] = None) -> bool:
    """Je Absender ``limit`` je Stunde **und** insgesamt ``total`` (sonst ``GLOBAL_LIMIT``) –
    beides muss passen."""
    return allow_sender(kind, request, limit) and allow_all(kind, total)


def allow_link(kind: str, token: str, limit: int) -> bool:
    """Je Link höchstens ``limit`` je Stunde. Die Grenze über alle Links (``allow_all``) zählt erst,
    wer einen gültigen Link hat – sonst brächten erfundene Links alle anderen zum Stehen."""
    return _allow(f"{kind}:{token}", limit)


def allow_all(kind: str, total: Optional[int] = None) -> bool:
    """Insgesamt ``total`` (sonst ``GLOBAL_LIMIT``) je Tür und Stunde – hinter einem Link gezählt erst, wenn er gilt."""
    return _allow(f"{kind}:all", GLOBAL_LIMIT if total is None else total)


def country(request: Request) -> Optional[str]:
    """Das Land des Besuchers (ISO-2) – ``None``, wenn unbekannt."""
    return geoip.country_of(geoip.client_ip(request.headers, _peer(request)))
