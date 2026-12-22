"""►►► **Womit – rein** (Neubau E12; Zielbild Fassung 9 §5.1, R11, R16, R18, R39, R40). ◄◄◄

Ein Schritt einer Vorlage nennt, womit er gemacht wird (``content.steps.<i>.uses``) – je Eintrag:

* ``article`` – die Nummer des Artikels, Pflicht.
* ``quantity`` – **Material**: die Menge je Stück in der Einheit des Artikels («0.6» Meter aus einer Stange,
  «4» Schrauben aus der Schachtel) – verbraucht, der Rest bleibt im Stück (R11). **Leer**: ein Betriebsmittel –
  belegt, nie verbraucht (R18). Welches von beiden, sagt der Artikel; die Freigabe prüft, dass es passt.

Beim «erledigt» wird die Quelle gescannt (Inhaber 21.12.2026: immer Scan, ohne Scan nur mit Grund); reicht der Rest
der gescannten Stücke nicht, geht «erledigt» nicht (R39 – fehlendes Material ist eine Zeile, kein Zustand).

**Verrechnen** (R16, Expertenrunde 21.12.2026): Verbautes gehört dem Eigentümer des Trägers. Geht unser Material in
ein Stück des Kunden, fragt nur «Rechnung am Schluss» – die Schlussrechnung hält, bis jede Entnahme entschieden ist
(verrechnen oder im Preis enthalten); bei einer Offerte steckt das geplante Material im Preis, Mehr ist eine
Abweichung (E11). Geht Material des Kunden in unser Stück, ist das immer eine Aufgabe (angerechnet oder beigestellt).

Rein: keine Datenbank.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Optional

from .errors import Invalid
from .words import joined

#: Höchstens so viele Einträge «Womit» je Schritt; die grösste Menge.
USES_MAX = 20
QUANTITY_MAX = Decimal("1000000")

#: Richtung eines Eigentumswechsels durch Verbauen (R16).
TO_CUSTOMER, FROM_CUSTOMER = "to_customer", "from_customer"
#: Die Entscheide über eine Entnahme – Wort je Richtung (Verrechnen | im Preis).
DECISIONS = {TO_CUSTOMER: ("Verrechnen", "Im Preis enthalten"), FROM_CUSTOMER: ("Anrechnen", "Beigestellt")}


def amount(value: Decimal) -> str:
    """Eine Menge ohne überflüssige Nullen – «0.6», «4», «12.25»."""
    text = format(value.normalize(), "f")
    return text if "." not in text else text.rstrip("0").rstrip(".")


def quantity_of(raw: Any, field: str, label: str) -> Optional[Decimal]:
    """Die Menge aus einer Eingabe – leer, sonst über 0, höchstens drei Stellen nach dem Punkt, nie still gerundet."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool):
        raise Invalid(f"{label}: die Menge ist eine Zahl.", field=field)
    try:
        value = Decimal(str(raw).strip().replace("'", "").replace("’", ""))
    except InvalidOperation as exc:
        raise Invalid(f"{label}: «{raw}» ist keine Menge – z. B. «0.6».", field=field) from exc
    if not value.is_finite() or value <= 0 or value > QUANTITY_MAX:
        raise Invalid(f"{label}: die Menge ist grösser als 0 und höchstens {amount(QUANTITY_MAX)}.", field=field)
    if value != value.quantize(Decimal("0.001")):
        raise Invalid(f"{label}: höchstens drei Stellen nach dem Punkt.", field=field)
    return value


def clean_use(raw: Any, at: str, label: str) -> dict[str, Any]:
    """►► **Ein Eintrag «Womit»** – genau Artikel und Menge, nie still gekürzt. ◄◄"""
    if not isinstance(raw, dict):
        raise Invalid(f"{label} ist ein Objekt.", field=at)
    unknown = set(raw) - {"article", "quantity"}
    if unknown:
        raise Invalid(f"{label}: unbekannter Teil {', '.join(sorted(unknown))}.", field=at)
    article = raw.get("article")
    if isinstance(article, bool) or not isinstance(article, int) or not 100_000_001 <= article <= 999_999_999:
        raise Invalid(f"{label}: der Artikel ist eine 9-stellige Nummer.", field=f"{at}.article")
    value = quantity_of(raw.get("quantity"), f"{at}.quantity", label)
    return {"article": article, "quantity": amount(value) if value is not None else None}


def clean_uses(raw: Any, at: str, step_label: str) -> list[dict[str, Any]]:
    """«Womit» eines Schritts – eine Liste, höchstens ``USES_MAX``, jeder Artikel einmal."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise Invalid(f"{step_label}: «Womit» ist eine Liste.", field=at)
    if len(raw) > USES_MAX:
        raise Invalid(f"{step_label}: höchstens {USES_MAX} Einträge «Womit».", field=at)
    out = [clean_use(r, f"{at}.{j}", f"{step_label}, Womit {j + 1}") for j, r in enumerate(raw)]
    seen: set[int] = set()
    for j, u in enumerate(out):
        if u["article"] in seen:
            raise Invalid(f"{step_label}: der Artikel {u['article']} steht schon unter «Womit».",
                          field=f"{at}.{j}.article")
        seen.add(u["article"])
    return out


def kind_problem(asset: Optional[bool], quantity: Optional[str], nr: int) -> Optional[str]:
    """►► **Passt der Eintrag zum Artikel?** ◄◄ ``asset`` = der Artikel ist ein Betriebsmittel (``None``: es gibt ihn
    nicht oder er hat keine Fassung). Ein Betriebsmittel wird belegt (ohne Menge), Material verbraucht (mit Menge)."""
    if asset is None:
        return f"Den Artikel {nr} gibt es nicht oder er hat noch keine freigegebene Fassung."
    if asset and quantity is not None:
        return f"Der Artikel {nr} ist ein Betriebsmittel – er wird belegt, nie verbraucht: ohne Menge."
    if not asset and quantity is None:
        return f"Der Artikel {nr} ist Material – er braucht eine Menge je Stück."
    return None


def release_problem(steps: list[dict[str, Any]], assets: dict[int, Optional[bool]]) -> Optional[tuple[str, str]]:
    """Das erste «Womit», das nicht zu seinem Artikel passt – als (Feld, Satz); ``None``, wenn alle passen."""
    for i, step in enumerate(steps):
        for j, u in enumerate(step.get("uses") or []):
            why = kind_problem(assets.get(u["article"]), u.get("quantity"), u["article"])
            if why:
                field = "article" if assets.get(u["article"]) is None else "quantity"
                return f"content.steps.{i}.uses.{j}.{field}", f"Schritt {i + 1}: {why}"
    return None


def assert_release(steps: list[dict[str, Any]], assets: dict[int, Optional[bool]]) -> None:
    why = release_problem(steps, assets)
    if why:
        raise Invalid(why[1], field=why[0])


def rest(content: Decimal, taken: Iterable[Decimal]) -> Decimal:
    """►►► **Der Rest eines Stücks** = Inhalt − Σ entnommen (R11, die Invariante). ◄◄◄"""
    return content - sum(taken, Decimal(0))


def allocate(need: Decimal, sources: list[tuple[int, Decimal]]) -> tuple[list[tuple[int, Decimal]], Decimal]:
    """►► **Aus den gescannten Stücken nehmen** – der Reihe nach, jedes höchstens bis zu seinem Rest (R11). ◄◄
    Gibt die Entnahmen (Stück, Menge) und was fehlt (0, wenn es reicht). Ein Stück, das nichts mehr beiträgt, nimmt
    nichts – das meldet der Dienst als «nicht gebraucht»."""
    left = need
    out: list[tuple[int, Decimal]] = []
    for piece, available in sources:
        if left <= 0:
            break
        take = min(left, available)
        if take > 0:
            out.append((piece, take))
            left -= take
    return out, max(left, Decimal(0))


def need_line(need: Decimal, free: Decimal, unit: str) -> str:
    """Die Zeile statt eines Zustands (R39): «gebraucht 1.2 m | frei 0.8 m | fehlt 0.4 m»."""
    missing = max(need - free, Decimal(0))
    parts = [f"gebraucht {amount(need)} {unit}", f"frei {amount(free)} {unit}"]
    if missing > 0:
        parts.append(f"fehlt {amount(missing)} {unit}")
    return joined(parts)


def direction(source_ours: bool, carrier_ours: bool) -> Optional[str]:
    """►► **Wechselt durch Verbauen das Eigentum?** (R16) ◄◄ Verbautes gehört dem Eigentümer des Trägers."""
    if source_ours and not carrier_ours:
        return TO_CUSTOMER
    if not source_ours and carrier_ours:
        return FROM_CUSTOMER
    return None


def asks(way: Optional[str], billing: Optional[str]) -> bool:
    """►►► **Wird über die Entnahme entschieden?** (Expertenrunde 21.12.2026) ◄◄◄ Kundenmaterial in unser Stück immer;
    unser Material beim Kunden nur bei «Rechnung am Schluss» – bei einer Offerte steckt es im Preis, ohne Rechnung
    gibt es nichts zu verrechnen."""
    if way == FROM_CUSTOMER:
        return True
    return way == TO_CUSTOMER and billing == "at_end"
