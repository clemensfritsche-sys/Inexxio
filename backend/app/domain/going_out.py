"""►►► **Eine Kontrolle, bevor etwas hinausgeht – rein** (U131, U89; T5, T6, T10). ◄◄◄

Hinaus ist jeder Halter ausserhalb unserer Gesellschaften, wer immer er ist. Zwei Antworten, mehr nicht: **nie** (Gesperrtes
als gut geliefert oder an seinen Käufer) oder **nur mit Grund** (alles Offene sonst). Wer hinausgibt, fragt
``services/going_out``; hier stehen die Sätze und was eine gute Prüfung ist. Rein: keine Datenbank."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional, Sequence

from . import checks as dc
from .errors import Conflict, Invalid

#: Womit der Grund am Auftrag und am Stück beginnt – daran erkennt ``services/going_out`` ihn wieder.
MARK = "Hinaus mit Grund: "
REASON_MAX = 500


@dataclass(frozen=True)
class Work:
    """Ein gültiges «erledigt» am Stück, oder ein Ausbau (``place`` 0). ``place``: der wievielte Schritt. ``good``: das Urteil seiner Prüfpunkte mit Soll
    (``None``: keines gegeben)."""

    order: int
    place: int
    at: datetime
    good: Optional[bool] = None


@dataclass(frozen=True)
class Stay:
    """Eine Zeit ausserhalb: von, bis (``None``: noch dort), bei wem (die Firma, sonst die Person), der Grund beim Hingeben."""

    start: datetime
    end: Optional[datetime]
    who: int
    reason: Optional[str] = None


@dataclass(frozen=True)
class Look:
    """Was die Kontrolle an einem Stück fand. ``never``: es geht nicht (``gate``: das Tor) · ``ask``: nur mit Grund ·
    ``unsafe``: was davon am Stück selbst liegt (gesperrt, nicht gut geprüft), ohne Arbeit und Geld des Auftrags."""

    never: Optional[str] = None
    gate: str = "T5"
    ask: Optional[str] = None
    unsafe: Optional[str] = None


def checked(work: Sequence[Work], certificate: Optional[datetime]) -> Optional[datetime]:
    """►►► **Seit wann ist es gut geprüft?** ◄◄◄ – ``None``: es ist nicht. Die Prüfung steht zuletzt: das Jüngste, was am Stück
    geschah, ist ein gutes Urteil, und kein späterer Prüfschritt desselben Auftrags wurde vorher gemacht (dann war es
    Nacharbeit davor). Jede Arbeit danach öffnet sie wieder. Oder ein Zeugnis, seit dem niemand daran arbeitete."""
    last = max(work, key=lambda w: w.at, default=None)
    if certificate is not None and (last is None or last.at <= certificate):
        return certificate
    if last is None or not last.good:
        return None
    return None if any(w.good is not None and w.order == last.order and w.place > last.place for w in work) else last.at


def been_out(stays: Sequence[Stay], since: datetime, to: frozenset[int]) -> bool:
    """War es seither ausserhalb und kam zurück, oder ist es noch bei jemand anderem als dem, der es bekommt?"""
    return any(s.end > since if s.end is not None else s.who not in to for s in stays)


def unchecked_text(work: Sequence[Work], out: bool, part: Optional[str] = None) -> str:
    """Was fehlt, als Satz. ``out``: geprüft, aber seither ausserhalb · ``part``: es ist darin (die Nummer des Teils)."""
    why = ("die gute Prüfung gilt nicht mehr: Seither war es ausser Haus" if out else
           "die gute Prüfung gilt nicht mehr: Danach wurde daran gearbeitet" if any(w.good for w in work) else
           "es fehlen eine gute Prüfung und ein Zeugnis")
    return f"Darin steckt {part}, sicherheitsrelevant, und {why}." if part else f"Es ist sicherheitsrelevant, und {why}."


def problem(look: Look, reason: Optional[str]) -> Optional[str]:
    """►► **Warum es (so) nicht hinausgeht** – oder ``None``. ◄◄"""
    if look.never:
        return look.never
    if look.ask is None or reason:
        return None
    return f"Das geht hinaus, obwohl etwas dagegen spricht: {look.ask} Warum trotzdem? Ein Satz genügt."


def assert_out(look: Look, reason: Optional[str], field: str) -> None:
    """Zweite Form von ``problem`` – weist ab: «nie» mit dem Code des Tors, sonst am Feld des Grunds."""
    why = problem(look, reason)
    if look.never and why:
        raise Conflict(why, code=f"gate_{look.gate}", field="piece")
    if why:
        raise Invalid(why, field=field)


def after_check(steps: Sequence[dict[str, Any]]) -> Optional[str]:
    """►► **Hinweis an der Vorlage**: nach der letzten Prüfung (mit Soll) kommt noch ein Schritt ◄◄ – dann ist keines ihrer
    sicherheitsrelevanten Stücke am Ende gut geprüft. ``None``: die Prüfung steht zuletzt, oder es gibt keine."""
    last = max((i for i, s in enumerate(steps) if any(dc.has_soll(c) for c in dc.of_step(s))), default=None)
    later = [] if last is None else [f"«{s.get('what')}»" for s in steps[last + 1:]]
    if not later:
        return None
    names = later[0] if len(later) == 1 else f"{', '.join(later[:-1])} und {later[-1]}"
    return (f"Nach der letzten Prüfung {'kommt' if len(later) == 1 else 'kommen'} noch {names}: "
            "Sicherheitsrelevantes geht dann nur mit Grund hinaus.")
