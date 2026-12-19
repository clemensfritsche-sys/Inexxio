"""►►► **Der Inhalt einer Vorlage – EINE Form** (Zielbild Fassung 9, Teil 5; Bauplan E2). ◄◄◄

Eine Vorlage hat Fassungen (``versions``, append-only); der Inhalt einer Fassung ist ein JSON-Objekt
mit genau diesen Teilen. Was E2 kann, steht hier – jede spätere Etappe fügt eine Wahl hinzu, nie
eine zweite Form:

- ``start.pieces`` – womit der Auftrag beginnt: ``none`` («ohne Stück»; Stücke kommen mit E4).
- ``money_before`` – Geld vor der Arbeit: ``nothing`` (Anzahlung kommt mit E5).
- ``steps`` – die Schritte (kommen mit E3; in E2 leer).
- ``end.invoice`` – die Rechnung am Schluss: ``none`` · ``at_end``. **Pflichtwahl ohne
  Vorbelegung**: fehlt sie, ist das eine Lücke, und die Fassung lässt sich nicht freigeben (T1).

Rein: keine Datenbank. ``gaps`` nennt die Lücken als Sätze, ``clean`` prüft die Form.
"""

from __future__ import annotations

from typing import Any, Optional

from .errors import Invalid

PIECES = ("none",)
MONEY_BEFORE = ("nothing",)
INVOICE = ("none", "at_end")

#: Die Wörter der Wahlen – generiert für die Oberfläche (``dump_vocab``).
WORDS: dict[str, dict[str, str]] = {
    "pieces": {"none": "Ohne Stück"},
    "money_before": {"nothing": "Nichts vorher"},
    "invoice": {"none": "Keine Rechnung", "at_end": "Rechnung am Schluss"},
}


def empty() -> dict[str, Any]:
    """Der Inhalt einer neuen Vorlage – mit der offenen Pflichtwahl «Rechnung»."""
    return {"start": {"pieces": "none"}, "money_before": "nothing", "steps": [],
            "end": {"invoice": None}}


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
    unknown = set(raw) - {"start", "money_before", "steps", "end"}
    if unknown:
        raise Invalid(f"Unbekannter Teil: {', '.join(sorted(unknown))}.", field="content")
    start = raw.get("start") or {}
    end = raw.get("end") or {}
    steps = raw.get("steps") or []
    if steps:
        raise Invalid("Schritte kommen mit einer späteren Etappe (E3).", field="content.steps")
    return {
        "start": {"pieces": _pick(start.get("pieces", "none"), PIECES, "content.start.pieces")},
        "money_before": _pick(raw.get("money_before", "nothing"), MONEY_BEFORE,
                              "content.money_before"),
        "steps": [],
        "end": {"invoice": _pick(end.get("invoice"), INVOICE, "content.end.invoice",
                                 nullable=True)},
    }


def gaps(content: dict[str, Any]) -> list[str]:
    """►► **Die Lücken einer Fassung** – je ein Satz; leer = freigebbar (T1). ◄◄"""
    out: list[str] = []
    if (content.get("end") or {}).get("invoice") is None:
        out.append("Am Schluss fehlt die Wahl: Rechnung am Schluss oder keine Rechnung.")
    return out


def invoices_at_end(content: dict[str, Any]) -> bool:
    """Stellt der Auftrag am Schluss eine Rechnung (R44: Hauptknopf «Rechnung stellen»)?"""
    return (content.get("end") or {}).get("invoice") == "at_end"


#: Wie der Inhalt aussieht – erzeugt aus den Wahlen oben, für das Feld (Mensch und KI lesen dasselbe).
DESCRIPTION = (
    "Der Inhalt der Fassung als Objekt mit genau diesen Teilen: "
    f"start.pieces ({' · '.join(f'{k} = {w}' for k, w in WORDS['pieces'].items())}; "
    "Vorgabe none), "
    f"money_before ({' · '.join(f'{k} = {w}' for k, w in WORDS['money_before'].items())}; "
    "Vorgabe nothing), steps (leere Liste – Schritte kommen mit E3), "
    f"end.invoice ({' · '.join(f'{k} = {w}' for k, w in WORDS['invoice'].items())}; "
    "Pflichtwahl ohne Vorbelegung – fehlt sie, lässt sich die Fassung nicht freigeben). "
    'Beispiel: {"start": {"pieces": "none"}, "money_before": "nothing", "steps": [], '
    '"end": {"invoice": "at_end"}}.')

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
