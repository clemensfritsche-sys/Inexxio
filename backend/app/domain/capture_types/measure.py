"""Soll-Ist-Vergleich — Sollwert vorgeben, Istwert erfassen.

Der Sollwert wird beim Anlegen **verlangt**, nie mit 0 vorbelegt. **Die Einheit ist ein
freies, kurzes Wort** (°C, bar, Nm …), keine Liste: die Lagereinheiten des Artikels
(``schemas/article.ALLOWED_UNITS``) beantworten eine andere Frage, und gerechnet wird mit
Messeinheiten nie – sie werden angezeigt.
"""

from typing import Any, Optional

from .. import number
from .base import CaptureType, bad

#: Wie lang eine Einheit sein darf («mm», «°C», «N·m»); mehr gehört in die Beschriftung.
UNIT_MAX = 8
#: Wie lang die Kennung eines Masses aus dem CAD sein darf (Onshape: «AXIS_DISTANCE.JjWISi…»).
DIM_MAX = 200


def _number(value: Any) -> Optional[float]:
    """Zahl oder ``None`` – gelesen wie jede Zahl im ERP (``domain/number``: «1'250», «1,5»).
    Gespeichert wird sie als ``float`` (die Einstellung ist JSON)."""
    try:
        found = number.decimal(value)
    except ValueError:
        return None
    return None if found is None else float(found)


def _model(label: str, raw: Any) -> Optional[dict[str, Any]]:
    """Der Bezug aufs 3D-Modell – hier nur die Form; ob es Dokument und Mass gibt, prüft
    ``services/workstep.problems`` (dort ist die Datenbank)."""
    if not raw:
        return None
    if not isinstance(raw, dict):
        raise bad(f"«{label}»: der Bezug aufs Modell braucht «document» und «dim».")
    try:
        document = int(raw.get("document"))
    except (TypeError, ValueError):
        raise bad(f"«{label}»: der Bezug aufs Modell braucht die Nummer des Dokuments.") from None
    dim = str(raw.get("dim") or "").strip()
    if not dim or len(dim) > DIM_MAX:
        raise bad(f"«{label}»: der Bezug aufs Modell braucht die Kennung des Masses "
                  f"(höchstens {DIM_MAX} Zeichen).")
    return {"document": document, "dim": dim}


class Measure(CaptureType):
    key = "measure"
    label = "Soll-Ist-Vergleich"
    order = 50

    FIELDS = {
        "target": {"type": "number", "description": "Sollwert – Pflicht beim Soll-Ist-Vergleich"},
        "tolerance": {"type": "number", "minimum": 0,
                      "description": "Erlaubte Abweichung ± vom Sollwert; leer = 0"},
        "unit": {"type": "string", "maxLength": UNIT_MAX,
                 "description": "Einheit, ein kurzes Wort (mm, °C, bar …); leer = ohne"},
        "below": {"type": "number", "minimum": 0,
                  "description": "Erlaubte Abweichung nach unten, nur wenn sie anders ist als "
                                 "nach oben (z. B. +0.1/−0.05: tolerance 0.1, below 0.05); leer = "
                                 "gleich wie tolerance"},
        "model": {"type": "object", "additionalProperties": False,
                  "required": ["document", "dim"],
                  "properties": {
                      "document": {"type": "integer",
                                   "description": "Nummer des 3D-Modells (ein Dokument, das als "
                                                  "Unterlage am Schritt hängt)"},
                      "dim": {"type": "string", "maxLength": DIM_MAX,
                              "description": "Die Kennung des Masses im Modell "
                                             "(GET …/documents/{nr}/model, Feld id)"}},
                  "description": "Das Mass im 3D-Modell, das hier geprüft wird – es leuchtet "
                                 "beim Prüfen im Modell; leer = ohne Modell"},
    }
    REQUIRED = ("target",)
    EXAMPLE = {"target": 12.5, "tolerance": 0.1, "below": 0.05, "unit": "mm",
               "model": {"document": 100_000_001, "dim": "DIAMETER.gH9Vh6IU6xXwTcDv"}}

    def clean(self, point: dict[str, Any]) -> dict[str, Any]:
        label = str(point.get("label") or "").strip()
        target = _number(point.get("target"))
        if target is None:
            raise bad(
                f"«{label}»: ein Soll-Ist-Vergleich braucht einen Sollwert. "
                f"Ohne ihn gibt es nichts zu vergleichen."
            )
        tolerance = _number(point.get("tolerance"))
        if tolerance is None:
            tolerance = 0.0
        if tolerance < 0:
            raise bad(f"«{label}»: die Toleranz kann nicht negativ sein.")
        unit = str(point.get("unit") or "").strip()
        if len(unit) > UNIT_MAX:
            raise bad(f"«{label}»: die Einheit «{unit}» ist zu lang (höchstens {UNIT_MAX} Zeichen).")
        below = _number(point.get("below"))
        if below is not None and below < 0:
            raise bad(f"«{label}»: die Abweichung nach unten kann nicht negativ sein.")
        # Ohne Einheit erlaubt – es gibt Messungen ohne Einheit (Zählwert).
        out: dict[str, Any] = {"target": target, "tolerance": tolerance, "unit": unit}
        if below is not None and below != tolerance:
            out["below"] = below
        model = _model(label, point.get("model"))
        if model:
            out["model"] = model
        return out

    def missing(self, point: dict[str, Any], value: Any) -> bool:
        return _number(value) is None

    def verdict(self, point: dict[str, Any], value: Any) -> Optional[bool]:
        actual = _number(value)
        if actual is None:
            return False
        target = _number(point.get("target"))
        if target is None:
            # Kann nach ``clean`` nicht vorkommen; ohne Soll ist es eine Ablesung, kein Urteil.
            return None
        up = _number(point.get("tolerance")) or 0.0
        down = _number(point.get("below"))
        return target - (up if down is None else down) <= actual <= target + up


TYPE = Measure()
