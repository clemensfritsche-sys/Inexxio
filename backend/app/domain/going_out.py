"""►►► **Eine Kontrolle, bevor etwas hinausgeht – rein** (U131, U89; T5, T6, T10). ◄◄◄

Zwei Antworten, mehr nicht: **nie** (gesperrt, ein gesperrtes Teil darin, eine gesperrte Fassung) oder **nur mit Grund**
(Tragendes ohne gute Prüfung; beim Umlagern auch offene Arbeit und fehlendes Geld). Wer hinausgibt, fragt
``services/going_out``; hier stehen die Sätze und was eine gute Prüfung ist. Rein: keine Datenbank."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence

from .errors import Conflict, Invalid

#: Womit der Grund am Auftrag und am Stück beginnt – daran erkennt ``services/going_out.noted`` ihn wieder.
MARK = "Ohne gute Prüfung hinaus: "
REASON_MAX = 500


@dataclass(frozen=True)
class Work:
    """Ein gültiges «erledigt» am Stück. ``good``: das Urteil seiner Prüfpunkte mit Soll (``None``: keines gegeben)."""

    order: int
    step: int
    at: datetime
    good: Optional[bool] = None


@dataclass(frozen=True)
class Look:
    """Was die Kontrolle an einem Stück fand. ``never``: es geht nicht (``gate``: das Tor) · ``ask``: nur mit Grund –
    ``unchecked``: darunter Tragendes ohne gute Prüfung."""

    never: Optional[str] = None
    gate: str = "T5"
    ask: Optional[str] = None
    unchecked: bool = False


def checked(work: Sequence[Work], certificate: Optional[datetime]) -> bool:
    """►►► **Ist es gut geprüft?** ◄◄◄ Das jüngste Urteil am Stück ist gut, und danach geschah nichts mehr daran: kein Schritt
    eines anderen Auftrags, und im selben keiner, der vor der Prüfung kommt (Nacharbeit). Was die Vorlage nach der Prüfung
    vorsieht (Lackieren, Verpacken), hebt sie nicht auf. Oder ein Zeugnis, seit dem niemand daran arbeitete."""
    if certificate is not None and all(w.at <= certificate for w in work):
        return True
    last = max((w for w in work if w.good is not None), key=lambda w: w.at, default=None)
    return last is not None and bool(last.good) and not any(
        w.at > last.at and (w.order != last.order or w.step < last.step) for w in work)


def unchecked_text(work: Sequence[Work], part: Optional[str] = None) -> str:
    """Was fehlt, als Satz. ``part``: es steckt darin (die Nummer des Teils)."""
    judged = any(w.good for w in work)
    why = "die gute Prüfung gilt nicht mehr, danach wurde daran gearbeitet" if judged else "es fehlen eine gute Prüfung und ein Zeugnis"
    return f"Darin steckt {part}, sicherheitsrelevant, und {why}." if part else f"Es ist sicherheitsrelevant, und {why}."


def problem(look: Look, reason: Optional[str]) -> Optional[str]:
    """►► **Warum es (so) nicht hinausgeht** – oder ``None``. ◄◄"""
    if look.never:
        return look.never
    if look.ask is None or reason:
        return None
    return f"Das geht hinaus, obwohl: {look.ask.rstrip('.')}. Warum? Ein Satz genügt."


def assert_out(look: Look, reason: Optional[str], field: str) -> None:
    """Zweite Form von ``problem`` – weist ab: «nie» mit dem Code des Tors, sonst am Feld des Grunds."""
    why = problem(look, reason)
    if look.never and why:
        raise Conflict(why, code=f"gate_{look.gate}", field="piece")
    if why:
        raise Invalid(why, field=field)
