"""►►► **Der Prüfpunkt – rein** (Neubau E11; Zielbild Fassung 9 §5.1, R29–R35, R37). ◄◄◄

Ein Schritt einer Vorlage trägt seine Prüfpunkte (``content.steps.<i>.checks``) – je Prüfpunkt:

* ``ask`` – die Frage («Naht i. O.?», «Bohrung Ø»), Pflicht.
* ``form`` – wie geantwortet wird: ``yesno`` (Ja/Nein) · ``number`` (Zahl mit Einheit) · ``text`` · ``photo`` (ein
  Foto als Dokument) · ``signature`` (eine Unterschrift von Hand, mit Namen). Pflicht.
* **Das Soll** (freiwillig – ohne Soll wird nur festgehalten und nie «nicht gut», R31): bei Ja/Nein ``expect``
  (``true`` = Ja ist gut, ``false`` = Nein ist gut), bei der Zahl ``nominal`` mit ``minus`` und ``plus`` (die
  Toleranz, je ≥ 0) – die Einheit ``unit`` trägt jede Zahl.
* ``by`` – wer prüft: ``doer`` (wer es macht) · ``other`` (jemand anderes, R33). Pflichtwahl ohne Vorbelegung.
* ``photo_ok`` – nur bei ``other``: darf die zweite Person am Foto prüfen (R35)? Vorgabe ``false`` = nur vor Ort.
  Bei sicherheitsrelevanten Artikeln nie (``remote_problem``).
* ``if_bad`` – wenn nicht gut (nur mit Soll): ``rework`` (nacharbeiten, höchstens ``rework_max`` mal, dann ist das
  Stück gesperrt) · ``block`` (sofort sperren) – R32, Tor T4.
* ``sample`` – bei einem Los (Rückverfolgung «Los»): so viele Werte (Inhaber 21.12.2026, offener Punkt 1:
  «n Werte je Prüfpunkt»); einer nicht gut = der Prüfpunkt nicht gut. Nur Ja/Nein und Zahl; Vorgabe 1.
* ``paper_if`` – nur Ja/Nein (E13, R48): fällt die Antwort so aus (``true`` · ``false``), verlangt der Schluss für
  dieses Stück die Konformitätserklärung («Wesentliche Veränderung?» Ja → KE).
* ``meter`` – nur eine Zahl (E14, R55): der Zählerstand des Stücks (Betriebsstunden, Kilometer); aus den letzten zwei
  Ständen kommt der Vorschlag für die nächste Prüfung (``domain/deadline``).

Hier stehen die Form (``clean_checks``), die Lücken (``gap_fields``), wie viele Werte (``values_needed``), die
Beurteilung (``judge``) und was eine Fassung an Prüfungen ändert (``changed``, R22/T9). Keine Datenbank.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from . import number
from .errors import Invalid

#: Die Formen einer Antwort – Schlüssel → Wort (generiert für die Oberfläche).
FORMS: dict[str, str] = {"yesno": "Ja/Nein", "number": "Zahl", "text": "Text", "photo": "Foto",
                         "signature": "Unterschrift"}
#: Wer prüft.
BY: dict[str, str] = {"doer": "Wer es macht", "other": "Jemand anderes"}
#: Wenn nicht gut.
IF_BAD: dict[str, str] = {"rework": "Nacharbeiten", "block": "Sperren"}
#: Die Teile eines Prüfpunkts – nichts anderes wird angenommen (nie still verworfen).
KEYS = frozenset({"ask", "form", "expect", "nominal", "minus", "plus", "unit", "by", "photo_ok", "if_bad",
                  "rework_max", "sample", "paper_if", "meter"})
#: Grenzen: Prüfpunkte je Schritt, Zeichen der Frage und der Einheit, Nacharbeiten, Werte einer Stichprobe,
#: Zeichen eines Texts als Antwort.
CHECKS_MAX, ASK_MAX, UNIT_MAX, REWORK_MAX, SAMPLE_MAX, TEXT_MAX = 20, 120, 20, 9, 50, 500
#: Die Formen mit einem Soll und einer Stichprobe.
MEASURED = ("yesno", "number")


def _num(value: Any, field: str, what: str) -> Optional[str]:
    """Eine Zahl des Solls als Text in Normalform («12.5») – leer bleibt leer, nie still umgedeutet."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        raise Invalid(f"{what}: «{value}» ist keine Zahl.", field=field)
    try:
        found = number.decimal(value)
    except ValueError as exc:
        raise Invalid(f"{what}: {exc}", field=field) from exc
    return None if found is None else _plain(found)


def _plain(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    return "0" if text in ("-0", "") else text


def _int(value: Any, field: str, what: str, low: int, high: int) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise Invalid(f"{what}: eine ganze Zahl von {low} bis {high}.", field=field)
    return value


def _choice(value: Any, allowed: dict[str, str], field: str, what: str) -> Optional[str]:
    if value is None:
        return None
    if value not in allowed:
        raise Invalid(f"{what}: «{value}» geht nicht. Möglich: {', '.join(allowed)}.", field=field)
    return value


def clean_check(raw: Any, at: str, label: str) -> dict[str, Any]:
    """►► **Ein Prüfpunkt aus einer Eingabe** – genau die bekannten Teile; was nicht zur Form passt (ein Soll an
    einem Text, eine Toleranz ohne Soll), wird abgewiesen, nie still verworfen. Was fehlt, ist eine Lücke. ◄◄"""
    if not isinstance(raw, dict):
        raise Invalid(f"{label} ist ein Objekt.", field=at)
    unknown = set(raw) - KEYS
    if unknown:
        raise Invalid(f"{label}: unbekannter Teil {', '.join(sorted(unknown))}.", field=at)
    ask = str(raw.get("ask") or "").strip()
    if len(ask) > ASK_MAX:
        raise Invalid(f"{label}: die Frage hat höchstens {ASK_MAX} Zeichen.", field=f"{at}.ask")
    form = _choice(raw.get("form"), FORMS, f"{at}.form", label)
    expect = raw.get("expect")
    if expect is not None and (not isinstance(expect, bool) or form != "yesno"):
        raise Invalid(f"{label}: «gut ist Ja oder Nein» gibt es nur bei Ja/Nein.", field=f"{at}.expect")
    nominal = _num(raw.get("nominal"), f"{at}.nominal", label)
    minus = _num(raw.get("minus"), f"{at}.minus", label)
    plus = _num(raw.get("plus"), f"{at}.plus", label)
    unit = str(raw.get("unit") or "").strip()
    if form != "number" and (nominal or minus or plus or unit):
        raise Invalid(f"{label}: Soll, Toleranz und Einheit gibt es nur bei einer Zahl.", field=f"{at}.nominal")
    if nominal is None and (minus or plus):
        raise Invalid(f"{label}: eine Toleranz gibt es nur mit einem Soll.", field=f"{at}.nominal")
    for key, value in (("minus", minus), ("plus", plus)):
        if value is not None and Decimal(value) < 0:
            raise Invalid(f"{label}: die Toleranz ist 0 oder mehr (ohne Vorzeichen).", field=f"{at}.{key}")
    if len(unit) > UNIT_MAX:
        raise Invalid(f"{label}: die Einheit hat höchstens {UNIT_MAX} Zeichen.", field=f"{at}.unit")
    by = _choice(raw.get("by"), BY, f"{at}.by", label)
    photo_ok = raw.get("photo_ok", False)
    if not isinstance(photo_ok, bool) or (photo_ok and by != "other"):
        raise Invalid(f"{label}: «am Foto erlaubt» gibt es nur, wenn jemand anderes prüft.", field=f"{at}.photo_ok")
    paper_if = raw.get("paper_if")
    if paper_if is not None and (not isinstance(paper_if, bool) or form != "yesno"):
        raise Invalid(f"{label}: «verlangt die Konformitätserklärung» gibt es nur bei Ja/Nein.",
                      field=f"{at}.paper_if")
    meter = raw.get("meter")
    if meter is not None and (not isinstance(meter, bool) or (meter and form != "number")):
        raise Invalid(f"{label}: ein Zählerstand ist eine Zahl.", field=f"{at}.meter")
    out: dict[str, Any] = {"ask": ask, "form": form, "by": by, "photo_ok": photo_ok}
    if form == "yesno":
        out["expect"] = expect
        if paper_if is not None:
            out["paper_if"] = paper_if
    if form == "number":
        out.update(nominal=nominal, minus=minus, plus=plus, unit=unit)
        if meter:
            out["meter"] = True
    return _bad_part(raw, out, at, label)


def _bad_part(raw: dict[str, Any], out: dict[str, Any], at: str, label: str) -> dict[str, Any]:
    """«Wenn nicht gut» und die Stichprobe – nur, wo es sie gibt."""
    if_bad = _choice(raw.get("if_bad"), IF_BAD, f"{at}.if_bad", label)
    rework_max = _int(raw.get("rework_max"), f"{at}.rework_max", f"{label}: «höchstens so oft nacharbeiten»",
                      1, REWORK_MAX)
    if if_bad is not None and not has_soll(out):
        raise Invalid(f"{label}: «wenn nicht gut» gibt es nur mit einem Soll – ohne Soll wird nur festgehalten.",
                      field=f"{at}.if_bad")
    if rework_max is not None and if_bad != "rework":
        raise Invalid(f"{label}: «höchstens so oft» gibt es nur bei «Nacharbeiten».", field=f"{at}.rework_max")
    sample = _int(raw.get("sample"), f"{at}.sample", f"{label}: Werte bei einem Los", 1, SAMPLE_MAX)
    if sample is not None and out["form"] not in MEASURED:
        raise Invalid(f"{label}: mehrere Werte gibt es nur bei Ja/Nein und Zahl.", field=f"{at}.sample")
    if has_soll(out):
        out["if_bad"] = if_bad
        if if_bad == "rework":
            out["rework_max"] = rework_max
    if out["form"] in MEASURED:
        out["sample"] = sample or 1
    return out


def clean_checks(raw: Any, at: str, step_label: str) -> list[dict[str, Any]]:
    """Die Prüfpunkte eines Schritts – eine Liste, höchstens ``CHECKS_MAX``."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise Invalid(f"{step_label}: die Prüfpunkte sind eine Liste.", field=at)
    if len(raw) > CHECKS_MAX:
        raise Invalid(f"{step_label}: höchstens {CHECKS_MAX} Prüfpunkte.", field=at)
    return [clean_check(r, f"{at}.{j}", f"{step_label}, Prüfpunkt {j + 1}") for j, r in enumerate(raw)]


def has_soll(check: dict[str, Any]) -> bool:
    """Hat der Prüfpunkt ein Soll? Ohne Soll wird nur festgehalten – nie «nicht gut» (R31)."""
    if check.get("form") == "yesno":
        return isinstance(check.get("expect"), bool)
    if check.get("form") == "number":
        return check.get("nominal") is not None
    return False


def gap_fields(check: dict[str, Any], at: str, label: str) -> list[tuple[str, str]]:
    """►► **Die Lücken eines Prüfpunkts** – je Feld ein Satz (T1). ◄◄"""
    out: list[tuple[str, str]] = []
    if not check.get("ask"):
        out.append((f"{at}.ask", f"{label}: die Frage fehlt."))
    if not check.get("form"):
        out.append((f"{at}.form", f"{label}: wie wird geantwortet? {', '.join(FORMS.values())}."))
    if check.get("form") == "number" and not check.get("unit"):
        out.append((f"{at}.unit", f"{label}: die Einheit fehlt (z. B. mm)."))
    if check.get("nominal") is not None and (check.get("minus") is None or check.get("plus") is None):
        out.append((f"{at}.minus", f"{label}: die Toleranz fehlt – minus und plus (0 heisst genau)."))
    if not check.get("by"):
        out.append((f"{at}.by", f"{label}: wer prüft – wer es macht oder jemand anderes?"))
    if has_soll(check) and not check.get("if_bad"):
        out.append((f"{at}.if_bad", f"{label}: wenn nicht gut – nacharbeiten oder sperren?"))
    if check.get("if_bad") == "rework" and not check.get("rework_max"):
        out.append((f"{at}.rework_max", f"{label}: höchstens wie oft nacharbeiten (1–{REWORK_MAX})?"))
    return out


def values_needed(check: dict[str, Any], lot: bool) -> int:
    """Wie viele Werte eine Antwort trägt – bei einem Los die Stichprobe, sonst einer."""
    return int(check.get("sample") or 1) if lot and check.get("form") in MEASURED else 1


def soll_text(check: dict[str, Any]) -> Optional[str]:
    """Das Soll in Worten («12 mm −0.1 +0.2», «Ja») – ``None`` ohne Soll."""
    if check.get("form") == "yesno" and isinstance(check.get("expect"), bool):
        return "Ja" if check["expect"] else "Nein"
    if check.get("form") == "number" and check.get("nominal") is not None:
        return f"{check['nominal']} {check.get('unit') or ''} −{check.get('minus') or 0} +{check.get('plus') or 0}"\
            .replace("  ", " ")
    return None


def clean_values(check: dict[str, Any], raw: Any, need: int, label: str) -> list[Any]:
    """►► **Die Werte einer Antwort** – genau ``need`` Werte der Form, als JSON (Zahl als Text in Normalform). Foto
    und Unterschrift tragen keinen Wert hier (Dokument bzw. Name und Bild), ausser dem Namen der Unterschrift. ◄◄"""
    form = check.get("form")
    values = raw if isinstance(raw, list) else ([] if raw is None else [raw])
    if form == "photo":
        if values:
            raise Invalid(f"{label}: ein Foto ist ein Dokument (Feld «document»), kein Wert.", field="values")
        return []
    if len(values) != need:
        word = "einen Wert" if need == 1 else f"{need} Werte (Stichprobe am Los)"
        raise Invalid(f"{label}: es braucht {word}.", field="values")
    out: list[Any] = []
    for v in values:
        if form == "yesno":
            if not isinstance(v, bool):
                raise Invalid(f"{label}: Ja oder Nein.", field="values")
            out.append(v)
        elif form == "number":
            got = _num(v, "values", label)
            if got is None:
                raise Invalid(f"{label}: eine Zahl fehlt.", field="values")
            out.append(got)
        else:
            text = str(v or "").strip()
            if not text:
                raise Invalid(f"{label}: {'der Name, wer unterschreibt' if form == 'signature' else 'der Text'} fehlt.",
                              field="values")
            if len(text) > TEXT_MAX:
                raise Invalid(f"{label}: höchstens {TEXT_MAX} Zeichen.", field="values")
            out.append(text)
    return out


def bounds(check: dict[str, Any]) -> Optional[tuple[Decimal, Decimal]]:
    """Die Grenzen einer Zahl aus Nennmass und Toleranz – ``None`` ohne."""
    if check.get("form") != "number" or check.get("nominal") is None:
        return None
    nominal = Decimal(check["nominal"])
    return nominal - Decimal(check.get("minus") or 0), nominal + Decimal(check.get("plus") or 0)


def judge(check: dict[str, Any], values: list[Any]) -> Optional[bool]:
    """►►► **Gut oder nicht gut** – ``None`` ohne Soll (festgehalten, R31); bei einer Stichprobe ist ein Wert
    ausserhalb genug für «nicht gut». ◄◄◄"""
    if not has_soll(check):
        return None
    if check["form"] == "yesno":
        return all(v is check["expect"] for v in values)
    low, high = bounds(check)
    return all(low <= Decimal(v) <= high for v in values)


def remote_problem(check: dict[str, Any], safety: bool) -> Optional[str]:
    """►► **R35: darf am Foto geprüft werden?** – nur, wenn die Vorlage es erlaubt und der Artikel nicht
    sicherheitsrelevant ist; ``None`` = erlaubt. ◄◄"""
    if check.get("by") != "other" or not check.get("photo_ok"):
        return f"«{check.get('ask')}» wird vor Ort geprüft – am Foto ist es hier nicht erlaubt."
    if safety:
        return f"«{check.get('ask')}» an einem sicherheitsrelevanten Artikel wird vor Ort geprüft, nie am Foto."
    return None


def of_step(step: dict[str, Any]) -> list[dict[str, Any]]:
    """Die Prüfpunkte eines Schritts (ein Schritt aus E10a hat keine)."""
    return [c for c in step.get("checks") or [] if isinstance(c, dict)]


def changed(before: Optional[dict[str, Any]], after: dict[str, Any]) -> bool:
    """►► **Ändert diese Fassung eine Prüfung?** (R22, T9) – die Prüfpunkte je Schritt anders als in der
    vorherigen Fassung (neu, weg, geändert). Die erste Fassung ändert nichts. ◄◄"""
    if before is None:
        return False

    def of(content: dict[str, Any]) -> list[list[dict[str, Any]]]:
        # Nur Schritte mit Prüfpunkten: ein Schritt ohne Prüfung dazu oder weg ändert keine Prüfung.
        return [c for c in (of_step(s) for s in content.get("steps") or [] if isinstance(s, dict)) if c]
    return of(before) != of(after)
