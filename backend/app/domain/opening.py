"""►►► **Der Auftritt einer Gesellschaft bei Google – Öffnungszeiten und Profil, EINE Lesart.** ◄◄◄

Gepflegt im ERP an der eigenen Gesellschaft, gezeigt auf der Website und in ihren Angaben für Suchmaschinen
(``routers/website``). Die Öffnungszeiten sind EIN Text in strenger Form: «Mo–Fr 07:30–17:00». Mehrere Teile trennt
ein Komma; ein Teil ohne Tage gilt für die Tage davor («Mo–Do 07:30–12:00, 13:00–17:00, Fr 07:30–12:00»).
"""

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlsplit

from .errors import Invalid
from .timekeeping import clock_minute

DAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
EXAMPLE = "«Mo–Fr 07:30–17:00» oder «Mo–Do 07:30–12:00, 13:00–17:00, Fr 07:30–12:00»"

_DAY = "|".join(DAYS)
_PART = re.compile(rf"(?:({_DAY})(?:\s*[–-]\s*({_DAY}))?\s+)?(\d[\d:.]*)\s*[–-]\s*(\d[\d:.]*)")


@dataclass(frozen=True)
class Span:
    """Offen an diesen Tagen (1 = Montag … 7 = Sonntag) von … bis («07:30»)."""

    days: tuple[int, ...]
    opens: str
    closes: str


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _part(text: str, before: tuple[int, ...]) -> Span:
    m = _PART.fullmatch(text)
    if m is None:
        raise ValueError(f"«{text}» ist keine Öffnungszeit")
    first, last, opens, closes = m.groups()
    days = before
    if first:
        a, b = DAYS.index(first), DAYS.index(last or first)
        if a > b:
            raise ValueError(f"«{text}»: die Tage laufen von Montag bis Sonntag")
        days = tuple(range(a + 1, b + 2))
    if not days:
        raise ValueError(f"«{text}»: die Tage fehlen")
    start, end = clock_minute(opens), clock_minute(closes)
    if start is None or end is None:
        raise ValueError(f"«{text}»: eine Uhrzeit stimmt nicht")
    if start >= end:
        raise ValueError(f"«{text}»: das Ende liegt nicht nach dem Beginn")
    return Span(days, _clock(start), _clock(end))


def spans(text: Optional[str]) -> list[Span]:
    """Die Zeiten aus dem Text – leer, wenn nichts dasteht; ``ValueError`` mit Satz, wenn es keine sind."""
    out: list[Span] = []
    for part in (text or "").split(",") if (text or "").strip() else []:
        span = _part(part.strip(), out[-1].days if out else ())
        for s in out:
            if set(s.days) & set(span.days) and span.opens < s.closes and s.opens < span.closes:
                raise ValueError(f"«{part.strip()}» überschneidet sich mit «{s.opens}–{s.closes}»")
        out.append(span)
    return out


def _days(days: tuple[int, ...]) -> str:
    first, last = DAYS[days[0] - 1], DAYS[days[-1] - 1]
    return first if first == last else f"{first}–{last}"


def tidy(text: Optional[str]) -> Optional[str]:
    """Der Text, wie er gespeichert wird – eine Schreibweise, Falsches abgewiesen mit Beispiel."""
    try:
        found = spans(text)
    except ValueError as exc:
        raise Invalid(f"{exc}. So geht es: {EXAMPLE}.", field="opening_hours") from exc
    parts = [("" if i and s.days == found[i - 1].days else f"{_days(s.days)} ") + f"{s.opens}–{s.closes}"
             for i, s in enumerate(found)]
    return ", ".join(parts) or None


#: Google Maps unter jeder Landesadresse, und die Kurzadressen seines «Teilen».
_GOOGLE = re.compile(r"(?:www\.|maps\.)?google\.(?:com|[a-z]{2}|com?\.[a-z]{2})")


def _is_maps(link: str) -> bool:
    try:
        at = urlsplit(link)
        plain = at.scheme == "https" and at.port is None and at.username is None
    except ValueError:
        return False
    host, path, more = at.hostname or "", at.path.strip("/"), bool(at.query)
    if not plain or re.search(r"\s", link):
        return False
    if host in ("maps.app.goo.gl", "g.page"):
        return bool(path)
    if host == "goo.gl":
        return path.startswith("maps/")
    if not _GOOGLE.fullmatch(host):
        return False
    if path.startswith("maps/") or (path == "maps" and more):
        return True
    return host.startswith("maps.") and (bool(path) or more)


def maps_link(link: Optional[str]) -> Optional[str]:
    """Der Link zum Google-Maps-Profil – nur eine https-Adresse von Google Maps."""
    link = (link or "").strip()
    if not link:
        return None
    if len(link) > 1000 or not _is_maps(link):
        raise Invalid("Das ist kein Link zu einem Profil auf Google Maps. In Google Maps das Profil öffnen, «Teilen», "
                      "«Link kopieren», z. B. «https://maps.app.goo.gl/AbC123».", field="maps_url")
    return link
