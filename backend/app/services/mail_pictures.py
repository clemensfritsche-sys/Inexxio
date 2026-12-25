"""►►► **Die Bilder einer fremden Mail – in die Mail hineingelegt, nie vom Browser geholt.** ◄◄◄ (U98)

«Original ansehen» zeigt fremdes HTML in einem Rahmen, der nichts nachlädt (``frontend/src/lib/mail-original.ts``). Was darin
zu sehen sein soll, steht darum als ``data:`` im HTML:

* **was in der Mail selbst steckt** (``cid:``) immer (``inline``) – das verrät niemandem etwas;
* **was draussen liegt** nur, wenn die Person es verlangt (``embed``). Der Server holt es: der Absender sieht, dass die Mail
  geöffnet wurde, nicht von wem und von wo.

►► **Die Adressen schrieb jemand von aussen.** ◄◄ Der Server ruft darum nur öffentliche Adressen: https auf 443, ohne
Anmeldung in der Adresse; er löst den Namen selbst auf, prüft **jede** Adresse und verbindet mit genau der geprüften (ein
zweites Auflösen könnte ins eigene Netz zeigen). Jede Umleitung geht durch dieselbe Prüfung. Er schickt nichts mit und
speichert nichts. Was kein Bild ist, zeigt er nicht.
"""

from __future__ import annotations

import base64
import html as h
import ipaddress
import re
import socket
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Callable, Optional
from urllib.parse import urljoin, urlsplit

import httpx

from ..core import outside
from ..core.config import get_settings
from . import attachments

#: Grenzen: je Bild von aussen und je Bild in der Mail (Bytes), Anzahl, Umleitungen, Sekunden. ``MAX_ALL``: so lang darf das
#: HTML mit allen Bildern werden – gezählt wird jede Fundstelle, ein Bild kann hundertmal in der Mail stehen.
MAX_ONE, MAX_INSIDE, MAX_COUNT, HOPS = 2_000_000, 6_000_000, 40, 3
MAX_ALL = 12_000_000
CONNECT, READ, WITHIN = 3.0, 4.0, 10.0
KINDS = {"JPEG": "image/jpeg", "PNG": "image/png", "GIF": "image/gif", "WEBP": "image/webp"}

#: Wo in einer Mail ein Bild steht: ``src`` und ``background`` eines Elements, ``url(…)`` in einem Stil. Was die Muster
#: nicht erkennen, bleibt einfach leer – der Rahmen lädt es nicht.
_AT = re.compile(r"""(?P<pre>(?<![\w?&;=/.-])(?:src|background)\s*=\s*)(?:"(?P<a>[^"<>]{1,4000})"|'(?P<b>[^'<>]{1,4000})'|(?P<c>[^\s"'<>]{1,4000}))""", re.I)
_CSS = re.compile(r"""(?P<pre>url\(\s{0,9})(?P<q>&quot;|&\#39;|["']|)(?P<u>[^"'()<>\s]{1,4000}?)(?P=q)(?P<post>\s{0,9}\))""", re.I)
#: Beides wählte statt unseres Bildes wieder eine Adresse von aussen.
_OTHER = re.compile(r"""<source\b[^>]{0,8000}>|(?<![\w-])srcset\s*=\s*(?:"[^"]{0,8000}"|'[^']{0,8000}')""", re.I)


def _swap(html: str, new: Callable[[str], Optional[str]]) -> str:
    """Jede Bildadresse durch ``new(Adresse)`` ersetzen; ``None`` lässt sie stehen."""
    def attr(m: re.Match) -> str:
        got = new(h.unescape(m["a"] or m["b"] or m["c"]).strip())
        return m[0] if got is None else f'{m["pre"]}"{got}"'

    def css(m: re.Match) -> str:
        got = new(h.unescape(m["u"]).strip())
        return m[0] if got is None else f'{m["pre"]}{got}{m["post"]}'
    return _CSS.sub(css, _AT.sub(attr, html))


def _own(url: str) -> bool:
    return url.startswith(get_settings().frontend_base_url.rstrip("/") + "/")


def _count(html: str, wanted: Callable[[str], bool]) -> Counter[str]:
    """Jede gesuchte Adresse, und wie oft sie dasteht – in der Reihenfolge der Mail."""
    found: Counter[str] = Counter()

    def see(url: str) -> None:
        if wanted(url):
            found[url] += 1
    _swap(html, see)
    return found


def _is_outside(url: str) -> bool:
    return url.lower().startswith(("https://", "http://")) and not _own(url)


def outside_of(html: str) -> list[str]:
    """Die Bilder von aussen, jede Adresse einmal – unsere eigenen zeigt der Rahmen ohnehin."""
    return list(_count(html, _is_outside))


def _data(raw: bytes) -> Optional[str]:
    """Die Bytes als ``data:`` – die Sorte sagen sie selbst, nicht der Absender; kein Bild: ``None``."""
    try:
        kind = KINDS.get(attachments.open_picture(raw).format or "")
    except Exception:            # noqa: BLE001 – was sich nicht öffnen lässt, ist kein Bild
        return None
    return f"data:{kind};base64,{base64.b64encode(raw).decode()}" if kind else None


def _put(html: str, found: Counter[str], raws: list[Optional[bytes]]) -> tuple[str, int]:
    """Diese Adressen ersetzen, soweit ein Bild da ist und Platz bleibt – ``(HTML, wie viele fehlen)``."""
    ready: dict[str, str] = {}
    room = MAX_ALL - len(html)
    for (url, times), raw in zip(found.items(), raws):
        shown = _data(raw) if raw and len(raw) * times <= room else None
        if shown and len(shown) * times <= room:
            ready[url] = shown
            room -= len(shown) * times
    return _swap(html, ready.get) if ready else html, len(found) - len(ready)


def inline(html: str, part: Callable[[str], Optional[bytes]]) -> tuple[str, int]:
    """Was in der Mail selbst steckt: ``cid:<Kennung>`` → ``part(Kennung)`` – ``(HTML, wie viele fehlen)``."""
    found = _count(html, lambda url: url.lower().startswith("cid:"))
    if not found:
        return html, 0
    with ThreadPoolExecutor(6) as pool:
        return _put(html, found, list(pool.map(lambda url: part(url[4:]), list(found)[:MAX_COUNT])))


def embed(html: str) -> tuple[str, int]:
    """Die Bilder von aussen holen und hineinlegen – ``(HTML, wie viele sich nicht laden liessen)``."""
    html = _OTHER.sub("", html)
    found = _count(html, _is_outside)
    if not found:
        return html, 0
    outside.now("Bilder")
    return _put(html, found, _fetch_all(list(found)[:MAX_COUNT]))


def _fetch_all(urls: list[str]) -> list[Optional[bytes]]:
    """Alle zusammen in höchstens ``WITHIN`` Sekunden. ►► Die Frist gilt von aussen: ein Server, der tröpfelt, hält sonst
    jede Zeitgrenze je Lesevorgang ein und die Anfrage fest. ◄◄ Was dann noch offen ist, wird abgeschnitten."""
    until = time.monotonic() + WITHIN
    clients: list[httpx.Client] = []
    pool = ThreadPoolExecutor(6)
    jobs = [pool.submit(fetch, url, until, clients) for url in urls]
    done = wait(jobs, timeout=WITHIN).done
    pool.shutdown(wait=False, cancel_futures=True)
    got = [job.result() if job in done and job.exception() is None else None for job in jobs]
    for client in list(clients):
        client.close()
    return got


# ---------------------------------------------------------------------------
# Holen
# ---------------------------------------------------------------------------

def _checked(url: str) -> Optional[tuple[str, str, str]]:
    """``(geprüfte IP, Name, Pfad)`` – ``None``: dorthin ruft der Server nicht."""
    try:
        at = urlsplit(url)
        port = at.port
        host = (at.hostname or "").encode("idna").decode("ascii")
    except ValueError:
        return None
    if at.scheme != "https" or port not in (None, 443) or "@" in at.netloc or not re.fullmatch(r"[a-z0-9.-]{1,253}", host):
        return None
    try:
        found = {str(x[4][0]) for x in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)}
    except OSError:
        return None
    if not found or not all(_public(ip) for ip in found):
        return None
    return sorted(found)[0], host, (at.path or "/") + (f"?{at.query}" if at.query else "")


def _public(ip: str) -> bool:
    address = ipaddress.ip_address(ip)
    return address.is_global and not address.is_multicast


def _client() -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(READ, connect=CONNECT), follow_redirects=False, trust_env=False)


def fetch(url: str, until: float, clients: Optional[list[httpx.Client]] = None) -> Optional[bytes]:
    """Ein Bild – ``None``, wenn es sich nicht (sicher, rechtzeitig, klein genug) holen lässt. Je Aufruf eine eigene
    Verbindung: eine offene gälte sonst auch für einen anderen Namen auf derselben IP. ``clients``: damit sie jemand schliessen kann."""
    url = re.sub(r"^http://", "https://", url, flags=re.I)
    try:
        for _ in range(HOPS + 1):
            to = _checked(url) if time.monotonic() < until else None
            if to is None:
                return None
            with _client() as client:
                if clients is not None:
                    clients.append(client)
                got = _once(client, *to, until)
            if not isinstance(got, str):
                return got
            url = urljoin(url, got)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, UnicodeError):
        pass
    return None


def _once(client: httpx.Client, ip: str, host: str, path: str, until: float) -> bytes | str | None:
    """Ein Aufruf an die geprüfte IP; das Zertifikat muss zum Namen passen. Ein Text ist die Adresse einer Umleitung."""
    request = client.build_request("GET", f"https://{ip}{path}", extensions={"sni_hostname": host},
                                   headers={"Host": host, "User-Agent": "Mozilla/5.0", "Accept": "image/*",
                                            "Accept-Encoding": "identity"})
    res = client.send(request, stream=True)
    try:
        if res.is_redirect:
            return res.headers.get("location") or None
        if res.status_code != 200:
            return None
        out = bytearray()
        for part in res.iter_raw():        # nie entpacken: ein kleiner Brocken könnte riesig werden
            out += part
            if len(out) > MAX_ONE or time.monotonic() > until:
                return None
        return bytes(out)
    finally:
        res.close()
