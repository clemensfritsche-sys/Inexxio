"""►►► **Der Inhalt einer Vorlage – EINE Form** (Zielbild Fassung 9, Teil 5; Bauplan E2). ◄◄◄

Eine Vorlage hat Fassungen (``versions``, append-only); der Inhalt einer Fassung ist ein JSON-Objekt
mit genau diesen Teilen. Was E2 kann, steht hier – jede spätere Etappe fügt eine Wahl hinzu, nie
eine zweite Form:

- ``start.pieces`` – womit der Auftrag beginnt: ``none`` («ohne Stück»; Stücke kommen mit E4).
- ``billing`` – **die Verrechnung, EINE Frage** (R45, E4; E5 Runde 2, D1): ``none`` (keine Rechnung) ·
  ``at_end`` (Rechnung am Schluss) · ``offer`` (Offerte → Schlussrechnung: die Arbeit beginnt mit der
  Zusage) · ``deposit`` (Offerte → Anzahlung x % → Schlussrechnung) mit ``deposit_percent`` (ganze Zahl
  1–100, Pflicht genau bei ``deposit``). **Pflichtwahl ohne Vorbelegung**: fehlt sie, ist das eine Lücke
  (T1). Früher zwei Schalter («Geld vorher» und «Rechnung am Schluss»); Migration 224 hat jede Fassung
  abgebildet – ein widersprüchliches Paar gibt es nicht mehr. ``money_before`` und ``invoices_at_end``
  sind nur noch Lesarten dieser einen Wahl.
- ``steps`` – die Schritte (kommen mit E3; in E2 leer).

Rein: keine Datenbank. ``gaps`` nennt die Lücken als Sätze, ``clean`` prüft die Form.
"""

from __future__ import annotations

from typing import Any, Optional

from .errors import Invalid
from .words import either

PIECES = ("none",)
#: ►► **Die Verrechnung – die eine Frage** (D1), in der Reihenfolge der Oberfläche. ◄◄
NONE, AT_END, OFFER, DEPOSIT = "none", "at_end", "offer", "deposit"
BILLING = (NONE, AT_END, OFFER, DEPOSIT)
#: Was die Wahl für «Geld vor der Arbeit» heisst (T2) – eine Lesart, keine zweite Angabe.
MONEY_BEFORE = {NONE: "nothing", AT_END: "nothing", OFFER: "offer", DEPOSIT: "deposit"}

#: Die Wörter der Wahlen – generiert für die Oberfläche (``dump_vocab``).
WORDS: dict[str, dict[str, str]] = {
    "pieces": {"none": "Ohne Stück"},
    "billing": {NONE: "Keine Rechnung", AT_END: "Rechnung am Schluss",
                OFFER: "Offerte → Schlussrechnung", DEPOSIT: "Offerte → Anzahlung → Schlussrechnung"},
}


def empty() -> dict[str, Any]:
    """Der Inhalt einer neuen Vorlage – mit der offenen Pflichtwahl «Verrechnung»."""
    return {"start": {"pieces": "none"}, "billing": None, "steps": []}


def _pick(value: Any, allowed: tuple[str, ...], field: str, nullable: bool = False) -> Any:
    if value is None and nullable:
        return None
    if value not in allowed:
        raise Invalid(f"«{value}» geht hier nicht. Möglich: {', '.join(allowed)}.", field=field)
    return value


def clean(raw: Any) -> dict[str, Any]:
    """Der Inhalt aus einer Eingabe – genau die bekannten Teile, sonst abgewiesen (nie still)."""
    if not isinstance(raw, dict):
        raise Invalid("Der Inhalt einer Vorlage ist ein Objekt.", field="content")
    unknown = set(raw) - {"start", "billing", "deposit_percent", "steps"}
    if unknown:
        raise Invalid(f"Unbekannter Teil: {', '.join(sorted(unknown))}.", field="content")
    start = raw.get("start") or {}
    steps = raw.get("steps") or []
    if steps:
        raise Invalid("Schritte kommen mit einer späteren Etappe (E3).", field="content.steps")
    choice = _pick(raw.get("billing"), BILLING, "content.billing", nullable=True)
    out = {
        "start": {"pieces": _pick(start.get("pieces", "none"), PIECES, "content.start.pieces")},
        "billing": choice,
        "steps": [],
    }
    percent = _percent(raw.get("deposit_percent"))
    if choice == DEPOSIT:
        out["deposit_percent"] = percent
    elif percent is not None:
        raise Invalid(f"Einen Anteil der Anzahlung gibt es nur bei «{WORDS['billing'][DEPOSIT]}».",
                      field="content.deposit_percent")
    return out


def _percent(value: Any) -> Optional[int]:
    """Der Anteil der Anzahlung – eine ganze Zahl 1–100 oder nichts (nie gerundet)."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise Invalid(f"«{value}» ist kein Anteil – eine ganze Zahl von 1 bis 100 (Prozent).",
                      field="content.deposit_percent")
    return value


def gaps(content: dict[str, Any]) -> list[str]:
    """►► **Die Lücken einer Fassung** – je ein Satz; leer = freigebbar (T1). ◄◄"""
    out: list[str] = []
    if billing(content) is None:
        out.append("Die Verrechnung fehlt: " + either(WORDS["billing"].values()) + ".")
    if billing(content) == DEPOSIT and deposit_percent(content) is None:
        out.append(f"Bei «{WORDS['billing'][DEPOSIT]}» fehlt der Anteil der Anzahlung (1–100 %).")
    return out


def billing(content: dict[str, Any]) -> Optional[str]:
    """►► **Die Verrechnung der Fassung** (D1) – ``None``: noch nicht gewählt (eine Lücke). ◄◄"""
    value = content.get("billing")
    return value if value in BILLING else None


def money_before(content: dict[str, Any]) -> str:
    """Geld vor der Arbeit (R45, T2) – gelesen aus der Verrechnung: ``nothing`` · ``offer`` ·
    ``deposit``."""
    return MONEY_BEFORE.get(billing(content) or NONE, "nothing")


def deposit_percent(content: dict[str, Any]) -> Optional[int]:
    """Der Anteil der Anzahlung in Prozent – nur bei ``deposit`` (die Regel des Betriebs)."""
    value = content.get("deposit_percent")
    return value if billing(content) == DEPOSIT and isinstance(value, int) else None


def invoices_at_end(content: dict[str, Any]) -> bool:
    """Stellt der Auftrag Rechnungen (Schluss, Anzahlung, Teil – R44, T7)? Jede Wahl ausser «keine
    Rechnung»."""
    return billing(content) in (AT_END, OFFER, DEPOSIT)


#: Wie der Inhalt aussieht – erzeugt aus den Wahlen oben, für das Feld (Mensch und KI lesen dasselbe).
DESCRIPTION = (
    "Der Inhalt der Fassung als Objekt mit genau diesen Teilen: "
    f"start.pieces ({', '.join(f'{k} = {w}' for k, w in WORDS['pieces'].items())}; "
    "Vorgabe none), "
    f"billing ({', '.join(f'{k} = {w}' for k, w in WORDS['billing'].items())}; "
    "die Verrechnung – Pflichtwahl ohne Vorbelegung, fehlt sie, lässt sich die Fassung nicht "
    "freigeben; T2: bei offer beginnt die Arbeit erst mit der Zusage, bei deposit erst mit der "
    "bezahlten Anzahlung; bei none gibt es keine Rechnung), deposit_percent (ganze Zahl 1–100, der "
    "Anteil der Anzahlung in Prozent – Pflicht genau bei deposit, sonst weglassen; vorbelegt in der "
    "Offerte), steps (leere Liste – Schritte kommen mit E3). "
    'Beispiel: {"start": {"pieces": "none"}, "billing": "at_end", "steps": []}.')

#: Der Satz, wenn der Grund fehlt (T1).
NO_REASON = "Eine Freigabe braucht einen Grund."


# ─── Tor T1 «Freigabe» (R21): eine Fassung mit Lücken oder ohne Grund lässt sich nicht freigeben ─

from . import gates  # noqa: E402 – das Gerüst lädt dieses Modul selbst (``gates._MODULES``)


@gates.gate("T1")
def release_problem(content: dict[str, Any], reason: Any) -> Optional[str]:
    """►► **Warum diese Fassung nicht freigegeben werden kann** – die erste Lücke, sonst der
    fehlende Grund; ``None`` = frei (Tor T1, R21). ◄◄"""
    missing = gaps(content)
    if missing:
        return gates.Problem(missing[0], field="content")
    if not str(reason or "").strip():
        return gates.Problem(NO_REASON, field="reason")
    return None


def assert_release(content: dict[str, Any], reason: Any) -> None:
    """Das Tor T1 – wirft ``Invalid`` mit dem Satz von ``release_problem`` (Code ``gate_T1``)."""
    gates.require("T1", content, reason)


# ─── Keine Fassung ohne Änderung (R1 Korrekturen, Inhaber 20.12.2026) ─────────────────────────────

def same_problem(content: dict[str, Any], name: str, last_content: Optional[dict[str, Any]],
                 last_name: Optional[str], last_n: int) -> Optional[str]:
    """►► **Warum diese Fassung nichts Neues ist** – Inhalt (``clean``) und Name gleich wie in der jüngsten
    Fassung ``last_n``; ``None`` = sie ändert etwas (oder es gibt noch keine). ↔ ``assert_changed``. ◄◄"""
    if last_content is None or content != last_content or name != last_name:
        return None
    return f"Nichts geändert – Fassung {last_n} gilt schon so."


def assert_changed(content: dict[str, Any], name: str, last_content: Optional[dict[str, Any]],
                   last_name: Optional[str], last_n: int) -> None:
    """``same_problem`` als Tor – abgewiesen am Feld ``content``."""
    why = same_problem(content, name, last_content, last_name, last_n)
    if why:
        raise Invalid(why, field="content")
