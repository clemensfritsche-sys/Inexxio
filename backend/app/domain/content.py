"""►►► **Inhalt je Stück** – Material, dessen einzelne Einheit keine Geschichte hat. ◄◄◄

Bauplan «Material mit Inhalt» (Inhaber 03.12.2026). Eine Rolle Kordel ist **ein Stück** mit
Nummer, Ort und Geschichte; die 50'000 mm darauf sind ihr **Inhalt** (``articles.content``). In
der Stückliste steht eine **Menge** daraus (540 mm), der Verbrauch entnimmt sie aus genau einer
Rolle, die Rolle bleibt im Lager. Ihr **Rest** ist eine Ableitung aus dem Log, keine Spalte.

**Charge oder Inhalt?** Hat jedes Teil eine eigene Geschichte (prüfen, sperren, verkaufen), ist
es eine Charge. Hat das einzelne Teil keine (Schraube, Millimeter Kordel), ist die Schachtel
bzw. Rolle das Stück und das hier ihr Inhalt.

Hier stehen die Regeln ohne Datenbank, je als Grund und als Prüfung (``…_problem`` ↔
``assert_…``).
"""

from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from .errors import Invalid
from .number import grouped

#: Die Einheit eines gewöhnlichen Teils – ein Stück ist ein Stück.
PIECE = "Stk"
#: So fein darf eine Menge sein (0.375 m², 0.25 l).
DECIMALS = 3
#: **Wie ein Rest gezeigt wird** – gerechnet wird immer in der Einheit des Artikels, gezeigt ab
#: der Schwelle in der grösseren (23'000 mm → 23 m). Generiert für die Oberfläche (``lib/vocab``).
SHOWN: dict[str, tuple[str, int]] = {"mm": ("m", 1000)}
#: **Mehr neue Stücke je Auftragszeile nicht** – darüber dauerte die Freigabe zu lange (gemessen:
#: 1'000 → 3 s, 50'000 → 114 s). Wer mehr braucht, nimmt einen Artikel mit Inhalt (Schachtel, Rolle).
MAX_NEW = 1000


def number(value: Any) -> Optional[Decimal]:
    """Eine Menge aus einer Eingabe – ``None``, wenn es keine Zahl ist."""
    if value is None or isinstance(value, bool):
        return None
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def amount_problem(value: Any) -> Optional[str]:
    """Warum diese Menge keine ist – oder ``None``."""
    d = number(value)
    if d is None:
        return f"«{value}» ist keine Zahl."
    if d <= 0:
        return "Die Menge muss grösser als 0 sein."
    if d.as_tuple().exponent < -DECIMALS:
        return f"Die Menge hat höchstens {DECIMALS} Nachkommastellen."
    return None


def assert_amount(value: Any, what: str = "Menge") -> Decimal:
    """Die Prüfung dazu – gibt die Menge zurück."""
    problem = amount_problem(value)
    if problem:
        raise Invalid(f"{what}: {problem}")
    return number(value)  # type: ignore[return-value]


def article_problem(unit: Optional[str], content: Any,
                    serialization: Optional[str]) -> Optional[str]:
    """►► **Passt der Inhalt zum Artikel?** Eine Einheit ausser «Stk» verlangt einen Inhalt –
    ein Stück «mm» gibt es nicht; und ein Artikel mit Inhalt ist einzeln serialisiert, damit der
    Scan genau die eine Rolle meint. ◄◄"""
    unit = unit or PIECE
    if content is None or content == "":
        if unit != PIECE:
            return (f"Einheit «{unit}» heisst: ein Stück hat einen Inhalt – «Inhalt je Stück» "
                    f"fehlt (z. B. 50000 für eine Rolle à 50 m in mm).")
        return None
    problem = amount_problem(content)
    if problem:
        return f"Inhalt je Stück: {problem}"
    if serialization == "batch":
        return ("Ein Artikel mit Inhalt ist einzeln serialisiert – jede Rolle, Tafel oder "
                "Schachtel hat ihr eigenes Etikett, damit der Scan genau sie meint.")
    return None


def assert_article(unit: Optional[str], content: Any, serialization: Optional[str]) -> None:
    """Die Prüfung zu ``article_problem``."""
    problem = article_problem(unit, content, serialization)
    if problem:
        raise Invalid(problem)


def show(value: Decimal, unit: str) -> str:
    """**Eine Menge, wie ein Mensch sie liest** – «23 m» statt «23000 mm», Tausender mit «'»."""
    big = SHOWN.get(unit)
    if big and abs(value) >= big[1]:
        value, unit = value / big[1], big[0]
    text = grouped(value.normalize())
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{text} {unit}"
