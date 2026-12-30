"""►►► **Der Artikel und seine Fassung – EINE Form** (Zielbild Fassung 9 §3.1, §5.5; R9, R19–R23; Bauplan E8). ◄◄◄

Ein Artikel ist, was wir bauen, kaufen oder nutzen: eigene Objektnummer, Name – und seine Fassungen
(``services/versions``, dieselbe Tabelle wie die Vorlage). **Was der Artikel IST, trägt die Fassung**
(``content``, unten); wie wir mit ihm umgehen (Mindestbestand, Prüfintervall, Garantie, aktiviert in der
Buchhaltung), steht am Artikel selbst und ändert sich ohne Fassung (``models.Article``).

Der Inhalt einer Fassung – genau diese Teile:

- ``unit`` – die Einheit (``money.UNITS``, Vorgabe Stück).
- ``trace`` – die **Rückverfolgung** ``single`` · ``lot`` · ``none``: Pflichtwahl ohne Vorbelegung (R9).
- ``safety`` – **sicherheitsrelevant** ja/nein: Pflichtwahl ohne Vorbelegung (R9).
- ``asset`` – **Betriebsmittel** («wir nutzen oder vermieten es selbst – nie verkauft, nie verbraucht»).
- ``maturity`` – der **Reifegrad** ``sample`` (Muster) · ``series`` (Serie): Pflichtwahl ohne Vorbelegung.
- ``spec`` – die Spezifikation als **Merkmale**: eine Liste kurzer Angaben («S355», «verzinkt», «Blech 5 mm»),
  je Merkmal eines – nie ein Satz, der mit Kommas trennt (``tags``).
- ``hs_code`` · ``origin`` – Zolltarifnummer (``domain/hs``) und Ursprung (ISO-2), beide frei.
- ``onshape`` – woher die Geometrie kommt: Link, Version und Teil in Onshape (frei).
- ``step`` – **das 3D-Modell**: die Objektnummer einer STEP-Datei. Pflicht für alles in Stück (``BODY_UNITS``) und sobald
  ``onshape`` steht; die Masse stehen in ihm (PMI). Eine Stunde oder ein Liter hat keinen Körper.
- ``files`` – **die weiteren Unterlagen** dieser Fassung, alle freiwillig: je Datei Objektnummer, Rolle (``ROLES``) und
  Bezeichnung. Ein neues Modell macht sie fraglich, bis jede mit «gilt weiter» bestätigt oder ersetzt ist (``stale``).
- ``conformity`` – die **Konformität** (E13, R48): Richtlinien und Normen als Liste, je eine Zeile; leer = keine
  Konformitätserklärung möglich.

Dazu friert jede Fassung ab der zweiten **den Wechsel** ein (``change``, setzt nur der Dienst): «Passt das neue
Teil überall, wo das alte hinging?» (R20: ``yes`` → nächste Fassung, ``no`` → neue Nummer – im Zweifel Nein), was mit
der Vorfassung geschieht (``use_up`` – aufbrauchen, auf Wunsch spätestens bis zu einem Tag · ``blocked``) und ob eine zweite Person bestätigen muss (R22,
T9). Rein: keine Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Iterable, Optional

from . import hs
from .errors import Invalid
from . import money  # Modul, nicht Namen: money lädt das Gerüst der Tore, das lädt dieses Modul
from .words import either

#: ►► Die Wahlen und ihre Wörter – generiert für die Oberfläche (``dump_vocab``). ◄◄
TRACE = {"single": "Einzeln", "lot": "Los", "none": "Ohne"}
MATURITY = {"sample": "Muster", "series": "Serie"}
#: «Passt das neue Teil überall, wo das alte hinging?» (R20) – ohne Vorbelegung.
#: «Unsicher» gab es bis 21.12.2026 – es wirkte wie «Nein» und ist darin aufgegangen (alte Fassungen lesen es so).
INTERCHANGE = {"yes": "Ja", "no": "Nein"}
#: Was mit der Vorfassung geschieht, wenn die neue gilt.
#: Aufbrauchen heisst: bis kein Stück der alten Fassung mehr da ist (abgeleitet, sobald es Stücke gibt – E9);
#: ein Tag ist freiwillig «spätestens bis». «Ab Auftrag …» kommt mit der Stückliste (E10).
PREVIOUS = {"use_up": "Aufbrauchen", "blocked": "Gesperrt"}
#: Der Zustand einer Fassung (abgeleitet, ``states``).
STATES = {"valid": "gültig", "waiting": "wartet auf zweite Person", "use_up": "aufbrauchen",
          "used_up": "aufgebraucht", "blocked": "gesperrt", "skipped": "nie gültig"}

#: Einheiten mit einem Körper – hier ist das 3D-Modell Pflicht (Inhaber 30.12.2026).
BODY_UNITS: frozenset[str] = frozenset({"Stk"})
#: ►► Die Rollen der weiteren Unterlagen. Das 3D-Modell ist keine davon: es steht für sich in ``step``. ◄◄
#: ``other`` ist alles Übrige (Fräsprogramm, CAD-Quelldatei) – nur im Büro, nie in der Halle, nie im Paket nach aussen.
ROLES = {"drawing": "Zeichnung", "cut": "Zuschnitt", "other": "Weitere Datei"}
FILES_MAX, NOTE_MAX = 30, 120

#: Die Teile des Inhalts in der Reihenfolge der Oberfläche – mit ihrem Wort (Vergleich, Lücken).
FIELDS: dict[str, str] = {
    "unit": "Einheit", "trace": "Rückverfolgung", "safety": "Sicherheitsrelevant", "asset": "Betriebsmittel",
    "maturity": "Reifegrad", "spec": "Spezifikation", "hs_code": "Zolltarifnummer", "origin": "Ursprung",
    "onshape": "Onshape", "step": "3D-Modell", "files": "Weitere Unterlagen", "conformity": "Konformität",
}
#: Höchstens so viele Merkmale, je höchstens so lang – länger wird abgewiesen, nie gekürzt.
TAGS_MAX = 40
TAG_MAX = 120
#: Die Konformität (E13): höchstens so viele Zeilen, je höchstens so lang.
CONFORMITY_MAX, CONFORMITY_LINE_MAX = 20, 200
_ONSHAPE_KEYS = ("url", "version", "part", "document", "version_name", "part_name")


def empty() -> dict[str, Any]:
    """Der Inhalt eines neuen Artikels – die Pflichtwahlen offen (R9)."""
    return {"unit": money.DEFAULT_UNIT, "trace": None, "safety": None, "asset": False, "maturity": None,
            "spec": [], "hs_code": None, "origin": None, "onshape": None, "step": None,
            "files": [], "conformity": []}


def _pick(value: Any, allowed: Iterable[str], field: str) -> Optional[str]:
    if value is None:
        return None
    if value not in allowed:
        raise Invalid(f"«{value}» geht hier nicht. Möglich: {either(allowed)}.", field=field)
    return value


def _flag(value: Any, field: str, nullable: bool) -> Optional[bool]:
    if value is None and nullable:
        return None
    if not isinstance(value, bool):
        raise Invalid("Hier gilt Ja (true) oder Nein (false).", field=field)
    return value


def _onshape(raw: Any) -> Optional[dict[str, str]]:
    if raw in (None, {}):
        return None
    if not isinstance(raw, dict) or set(raw) - set(_ONSHAPE_KEYS):
        raise Invalid(f"Onshape ist ein Objekt mit {', '.join(_ONSHAPE_KEYS)}.", field="content.onshape")
    out = {k: str(raw[k]).strip() for k in _ONSHAPE_KEYS if raw.get(k)}
    for k, v in out.items():
        if len(v) > 500:
            raise Invalid(f"Onshape «{k}» ist zu lang (höchstens 500 Zeichen).", field=f"content.onshape.{k}")
    for k in ("url", "version", "part"):
        if not out.get(k):
            raise Invalid(f"Zu Onshape gehört «{k}» – das Teil in einer Version.", field=f"content.onshape.{k}")
    return out


def _files(raw: Any, step: Optional[int]) -> list[dict[str, Any]]:
    """Die weiteren Unterlagen aus einer Eingabe – unbekannte Rolle, doppeltes Dokument oder zu lange Bezeichnung wird am
    Eintrag abgewiesen (``content.files.<i>``)."""
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > FILES_MAX:
        raise Invalid(f"Die weiteren Unterlagen sind eine Liste, höchstens {FILES_MAX}.", field="content.files")
    out: list[dict[str, Any]] = []
    seen = {step}
    for i, item in enumerate(raw):
        at = f"content.files.{i}"
        if not isinstance(item, dict) or set(item) - {"doc", "role", "note"}:
            raise Invalid("Eine Unterlage ist ein Objekt mit doc, role und note.", field=at)
        doc = item.get("doc")
        if isinstance(doc, bool) or not isinstance(doc, int):
            raise Invalid("Zu einer Unterlage gehört die Objektnummer eines Dokuments.", field=f"{at}.doc")
        if doc in seen:
            raise Invalid(f"Das Dokument {doc} steht schon da.", field=f"{at}.doc")
        seen.add(doc)
        if item.get("role") not in ROLES:
            raise Invalid(f"Was ist diese Datei? Möglich: {either(ROLES)}.", field=f"{at}.role")
        note = " ".join(str(item.get("note") or "").split())
        if len(note) > NOTE_MAX:
            raise Invalid(f"Die Bezeichnung ist zu lang (höchstens {NOTE_MAX} Zeichen).", field=f"{at}.note")
        out.append({"doc": doc, "role": item["role"], "note": note or None})
    return out


def files(content: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """Die weiteren Unterlagen einer Fassung – eine von früher hat keine."""
    return list((content or {}).get("files") or [])


def clean(raw: Any) -> dict[str, Any]:
    """►► Der Inhalt aus einer Eingabe – genau die bekannten Teile, sonst abgewiesen (nie still). ◄◄"""
    if not isinstance(raw, dict):
        raise Invalid("Der Inhalt eines Artikels ist ein Objekt.", field="content")
    unknown = set(raw) - set(FIELDS)
    if unknown:
        raise Invalid(f"Unbekannter Teil: {', '.join(sorted(unknown))}.", field="content")
    unit = raw.get("unit") or money.DEFAULT_UNIT
    if unit not in money.UNITS:
        raise Invalid(f"«{unit}» ist keine Einheit. Möglich: {either(money.UNITS)}.", field="content.unit")
    spec = clean_tags(raw.get("spec"))
    code = str(raw.get("hs_code") or "").strip()
    if hs.problem(code):
        raise Invalid(hs.problem(code) or "", field="content.hs_code")
    origin = str(raw.get("origin") or "").strip().upper() or None
    from .countries import ISO2
    if origin is not None and origin not in ISO2:
        raise Invalid(f"«{origin}» ist kein Land – das Ursprungsland als ISO-2, z. B. CH, DE.", field="content.origin")
    step = raw.get("step")
    if step is not None and (isinstance(step, bool) or not isinstance(step, int)):
        raise Invalid("Das 3D-Modell ist die Objektnummer eines Dokuments (STEP).", field="content.step")
    return {
        "unit": unit,
        "trace": _pick(raw.get("trace"), TRACE, "content.trace"),
        "safety": _flag(raw.get("safety"), "content.safety", nullable=True),
        "asset": bool(_flag(raw.get("asset", False), "content.asset", nullable=False)),
        "maturity": _pick(raw.get("maturity"), MATURITY, "content.maturity"),
        "spec": spec, "hs_code": hs.tidy(code), "origin": origin,
        "onshape": _onshape(raw.get("onshape")), "step": step,
        "files": _files(raw.get("files"), step),
        "conformity": clean_lines(raw.get("conformity"), "content.conformity", "Konformität", CONFORMITY_MAX,
                                  CONFORMITY_LINE_MAX),
    }


def clean_tags(raw: Any) -> list[str]:
    """►► **Die Merkmale aus einer Eingabe** – eine Liste kurzer Texte; leer, doppelt, zu lang oder zu viele wird
    abgewiesen am Feld des Merkmals (``content.spec.<i>``), nie still geändert. ◄◄"""
    if raw not in (None, "") and not isinstance(raw, list):
        raise Invalid('Die Spezifikation ist eine Liste von Merkmalen, je Merkmal eines – z. B. ["S355", '
                      '"verzinkt"].', field="content.spec")
    return clean_lines(raw, "content.spec", "Merkmal", TAGS_MAX, TAG_MAX)


def clean_lines(raw: Any, at: str, word: str, most: int, longest: int) -> list[str]:
    """Eine Liste kurzer Zeilen (Merkmale, Konformität) – leer, doppelt, zu lang oder zu viele wird abgewiesen am
    Feld der Zeile (``<at>.<i>``), nie still geändert."""
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise Invalid(f"«{word}» ist eine Liste, je Zeile eine Angabe.", field=at)
    if len(raw) > most:
        raise Invalid(f"Höchstens {most} Zeilen «{word}».", field=at)
    out: list[str] = []
    seen: set[str] = set()
    for i, item in enumerate(raw):
        text = str(item if item is not None else "").strip()
        field = f"{at}.{i}"
        if not text:
            raise Invalid(f"Eine Zeile «{word}» ist leer.", field=field)
        if len(text) > longest:
            raise Invalid(f"«{text[:30]}…» ist zu lang (höchstens {longest} Zeichen).", field=field)
        if text.casefold() in seen:
            raise Invalid(f"«{text}» steht schon da.", field=field)
        seen.add(text.casefold())
        out.append(text)
    return out


def tags(value: Any) -> list[str]:
    """Die Merkmale einer gespeicherten Fassung. Vor dem 21.12.2026 war die Spezifikation ein Text (nur auf der
    Testumgebung): er liest sich als Merkmale, getrennt an seinen Kommas."""
    if isinstance(value, list):
        return [str(t) for t in value]
    return [t.strip() for t in str(value or "").split(",") if t.strip()]


def gaps(content: dict[str, Any]) -> list[tuple[str, str]]:
    """►► **Die Lücken einer Fassung** (``missing_for_release``) – je (Feld, Satz); leer = freigebbar (T1). ◄◄"""
    out: list[tuple[str, str]] = []
    if content.get("trace") not in TRACE:
        out.append(("content.trace", "Die Rückverfolgung fehlt: " + either(TRACE.values()) + "."))
    if content.get("safety") is None:
        out.append(("content.safety", "Sicherheitsrelevant fehlt: Ja oder Nein."))
    if content.get("maturity") not in MATURITY:
        out.append(("content.maturity", "Der Reifegrad fehlt: " + either(MATURITY.values()) + "."))
    if content.get("onshape") and not content.get("step"):
        out.append(("content.step", "Zum Teil aus Onshape fehlt das 3D-Modell – «STEP holen»."))
    elif content.get("unit") in BODY_UNITS and not content.get("step"):
        out.append(("content.step", "Das 3D-Modell fehlt: eine STEP-Datei, am besten mit den Massen darin."))
    cuts = sum(f["role"] == "cut" for f in files(content))
    for i, f in enumerate(files(content)):
        if not f.get("note") and (f["role"] == "other" or (f["role"] == "cut" and cuts > 1)):
            out.append((f"content.files.{i}.note", "Die Bezeichnung fehlt: " + (
                "welches Teil ist das, z. B. «S355, 8 mm, 2 Stk»?" if f["role"] == "cut"
                else "was ist das, z. B. «Fräsprogramm Seite 1»?")))
    return out


# ─── Der Wechsel zur nächsten Fassung (R20, R22) ───────────────────────────────────────────────────

@dataclass(frozen=True)
class Change:
    """Was eine neue Fassung über den Wechsel sagt – eingegeben beim Freigeben."""

    interchangeable: Optional[str] = None      # yes · no
    previous: Optional[str] = None             # use_up · blocked (nur bei yes)
    use_up_until: Optional[date] = None
    #: «Bis Auftrag … fertig ist» (E10b, U27): die Objektnummer eines laufenden Auftrags.
    use_up_order: Optional[int] = None
    #: «Gilt weiter»: die Unterlagen (Objektnummern), die auch zum neuen 3D-Modell passen (``stale``).
    kept: tuple[int, ...] = ()


def stale(content: dict[str, Any], last: Optional[dict[str, Any]]) -> list[int]:
    """►►► **Welche Unterlagen sind durch das neue Modell fraglich?** ◄◄◄ Das 3D-Modell ist ein anderes, die Datei noch die
    der jüngsten Fassung: eine alte Zeichnung oder ein altes Fräsprogramm zum neuen Teil ist der teuerste Fehler, den eine
    Ablage zulassen kann. Jede verlangt «gilt weiter» (``Change.kept``) oder eine neue Datei."""
    if last is None or not last.get("step") or content.get("step") == last.get("step"):
        return []
    before = {f["doc"] for f in files(last)}
    return [f["doc"] for f in files(content) if f["doc"] in before]


def stale_gaps(content: dict[str, Any], last: Optional[dict[str, Any]], change: Change) -> list[tuple[str, str]]:
    """Was von ``stale`` noch niemand bestätigt hat – auch bei «Nein», der neue Artikel erbt die Dateien ja."""
    open_ = [nr for nr in stale(content, last) if nr not in change.kept]
    if not open_:
        return []
    return [("kept", "Das 3D-Modell ist neu. Gilt die Unterlage " + ", ".join(str(n) for n in open_)
             + " weiter? Bestätigen oder ersetzen.")]


def change_gaps(change: Change, today: date) -> list[tuple[str, str]]:
    """Die Lücken des Wechsels – nur ab der zweiten Fassung gefragt."""
    if change.interchangeable not in INTERCHANGE:
        return [("interchangeable", "«Passt das neue Teil überall, wo das alte hinging?» fehlt: "
                 + either(INTERCHANGE.values()) + ".")]
    if change.interchangeable != "yes":
        return []
    if change.previous not in PREVIOUS:
        return [("previous", "Was mit der Vorfassung geschieht, fehlt: aufbrauchen oder gesperrt.")]
    if change.previous == "use_up" and change.use_up_until is not None and change.use_up_until < today:
        return [("use_up_until", "«Spätestens bis» ist schon vorbei – ein Tag ab heute, leer oder «Gesperrt».")]
    if change.previous != "use_up" and change.use_up_order is not None:
        return [("use_up_order", "«Bis Auftrag … fertig ist» gibt es nur beim Aufbrauchen.")]
    return []


def needs_new_number(change: Change) -> bool:
    """«Nein» → eine neue Artikelnummer (R20); «Ja» → die nächste Fassung."""
    return change.interchangeable == "no"


def needs_second(change: Change, safety_before: Optional[bool], safety_now: Optional[bool]) -> bool:
    """►► **Braucht diese Fassung eine zweite Person?** (R22, T9) – ein sicherheitsrelevanter Artikel «austauschbar:
    Ja». Sicherheitsrelevant vorher ODER jetzt: wer es mit der Änderung abwählt, kommt so nicht allein durch. ◄◄
    (Prüfpunkte, der andere Teil von R22, kommen mit E11.)"""
    return change.interchangeable == "yes" and bool(safety_before or safety_now)


def frozen_change(change: Change, second: bool) -> dict[str, Any]:
    """Der Wechsel, wie er in der Fassung steht (``content['change']``)."""
    out = {"interchangeable": change.interchangeable, "previous": change.previous,
           "use_up_until": change.use_up_until.isoformat() if change.use_up_until else None,
           "use_up_order": change.use_up_order, "second": second}
    return {**out, "kept": list(change.kept)} if change.kept else out


def spec_of(content: dict[str, Any]) -> dict[str, Any]:
    """Der Inhalt ohne den Wechsel – das, was man vergleicht (die Merkmale immer als Liste)."""
    out = {k: content.get(k) for k in FIELDS}
    out["spec"] = tags(out.get("spec"))
    out["conformity"] = list(out.get("conformity") or [])
    out["files"] = files(content)
    return out


# ─── Vergleich (§5.5: neu · weg · geändert) ───────────────────────────────────────────────────────

def _shown(key: str, value: Any) -> Optional[str]:
    if value in (None, "", False, []) and key != "safety":
        return None
    if key == "trace":
        return TRACE.get(value, str(value))
    if key == "maturity":
        return MATURITY.get(value, str(value))
    if key in ("safety", "asset"):
        return None if value is None else ("Ja" if value else "Nein")
    if key == "onshape":
        return " | ".join(x for x in (value.get("document"), value.get("version_name"),
                                     value.get("part_name") or value.get("part")) if x)
    if key == "spec":
        return " | ".join(tags(value))
    if key == "files":
        return " | ".join(f"{ROLES.get(f['role'], f['role'])} {f['doc']}" + (f" ({f['note']})" if f.get("note") else "")
                          for f in value)
    if key == "conformity":
        return " | ".join(str(x) for x in value)
    return str(value)


def diff(before: Optional[dict[str, Any]], after: dict[str, Any]) -> list[dict[str, Any]]:
    """►► **Was sich gegenüber der Vorfassung ändert** – je Teil Wort, alt, neu und Art (new · gone · changed). ◄◄"""
    out: list[dict[str, Any]] = []
    for key, word in FIELDS.items():
        old = _shown(key, (before or {}).get(key))
        new = _shown(key, after.get(key))
        if old == new:
            continue
        kind = "new" if old is None else "gone" if new is None else "changed"
        out.append({"field": key, "word": word, "old": old, "new": new, "kind": kind})
    return out


def same_problem(content: dict[str, Any], name: str, last: Optional[dict[str, Any]], last_name: Optional[str],
                 last_n: int) -> Optional[str]:
    """Warum diese Fassung nichts Neues ist – Inhalt und Name gleich wie Fassung ``last_n``. ↔ ``assert_changed``."""
    if last is None or spec_of(content) != spec_of(last) or name != last_name:
        return None
    return f"Nichts geändert – Fassung {last_n} gilt schon so."


def assert_changed(content: dict[str, Any], name: str, last: Optional[dict[str, Any]], last_name: Optional[str],
                   last_n: int) -> None:
    why = same_problem(content, name, last, last_name, last_n)
    if why:
        raise Invalid(why, field="content")


# ─── Welche Fassung gilt (R22: bis zur zweiten Person gilt die alte) ───────────────────────────────

@dataclass(frozen=True)
class Seen:
    """Eine Fassung, wie die Ableitung sie braucht."""

    id: int
    n: int
    content: dict[str, Any]
    confirmed: bool


@dataclass(frozen=True)
class State:
    state: str                         # valid · waiting · use_up · used_up · blocked · skipped
    until: Optional[date] = None       # bei use_up
    order: Optional[int] = None        # bei use_up: bis dieser Auftrag fertig ist (E10b)


def _second(v: Seen) -> bool:
    return bool((v.content.get("change") or {}).get("second"))


def counts(nr: str, v: Seen) -> bool:
    """Gilt diese Fassung schon – oder wartet sie auf die zweite Person (Tor T9)?"""
    return gates.check("T9", nr, _second(v), v.confirmed) is None


def use_up_orders(versions: Iterable[Seen]) -> set[int]:
    """Die Aufträge, bis zu deren Schluss eine Vorfassung aufgebraucht wird – die Ableitung fragt nur nach ihnen."""
    return {o for v in versions if (o := (v.content.get("change") or {}).get("use_up_order"))}


def states(nr: str, versions: list[Seen], today: date,
           free: Optional[dict[int, Any]] = None, finished: Optional[set[int]] = None) -> dict[int, State]:
    """►►► **Der Zustand jeder Fassung** – abgeleitet, nie gespeichert. ◄◄◄ Gültig ist die jüngste, die keine zweite
    Person braucht oder bestätigt ist (T9). Eine ältere gültige trägt, was ihre Nachfolgerin sagt: aufbrauchen bis
    (ohne Tag, bis kein Stück mehr da ist; mit Tag spätestens bis dahin, danach gesperrt) oder gesperrt. «Kein Stück
    mehr da» heisst: kein Stück dieser Fassung ist frei bei uns (``free``: Fassung → Inhalt, E9) – dann
    «aufgebraucht»; ohne ``free`` weiss die Ableitung nichts über Stücke. Mit einem Auftrag (E10b) ebenso
    «aufgebraucht», sobald er fertig ist (``finished``: die fertigen Aufträge unter ``use_up_orders``). Eine, die nie galt, ist «wartet» (jünger als die gültige) oder «nie
    gültig» (abgelöst, bevor jemand bestätigte)."""
    ordered = sorted(versions, key=lambda v: v.n)
    chain = [v for v in ordered if counts(f"{nr}-{v.n}", v)]
    current = chain[-1] if chain else None
    out: dict[int, State] = {}
    for v in ordered:
        if v is current:
            out[v.n] = State("valid")
        elif v not in chain:
            out[v.n] = State("waiting" if current is None or v.n > current.n else "skipped")
        else:
            nxt = chain[chain.index(v) + 1]
            ch = nxt.content.get("change") or {}
            until = date.fromisoformat(ch["use_up_until"]) if ch.get("use_up_until") else None
            order = ch.get("use_up_order")
            if ch.get("previous") == "use_up" and (until is None or until >= today):
                empty = free is not None and not free.get(v.n)
                done = order is not None and order in (finished or set())
                out[v.n] = State("used_up") if empty or done else State("use_up", until, order)
            else:
                out[v.n] = State("blocked")
    return out


# ─── Tor T1 «Freigabe» (R9, R21) und T9 «zweite Person» (R22) ──────────────────────────────────────

from . import gates  # noqa: E402 – das Gerüst lädt dieses Modul selbst (``gates._MODULES``)

NO_REASON = "Eine Freigabe braucht einen Grund."


def release_problem(content: dict[str, Any], reason: Any, change: Optional[Change], today: date,
                    last: Optional[dict[str, Any]] = None) -> Optional[gates.Problem]:
    """►► **Warum diese Artikel-Fassung nicht freigegeben werden kann** – die erste Lücke des Inhalts, dann des
    Wechsels, sonst der fehlende Grund; ``None`` = frei. Dasselbe Tor T1 wie bei der Vorlage. ◄◄"""
    missing = gaps(content) + (stale_gaps(content, last, change) + change_gaps(change, today)
                               if change is not None else [])
    if missing:
        return gates.Problem(missing[0][1], field=missing[0][0])
    if not str(reason or "").strip():
        return gates.Problem(NO_REASON, field="reason")
    return None


def assert_release(content: dict[str, Any], reason: Any, change: Optional[Change], today: date,
                   last: Optional[dict[str, Any]] = None) -> None:
    """Tor T1 für den Artikel – abgewiesen mit Code ``gate_T1`` (die Satz-Funktion der Vorlage ist das Tor; hier
    läuft dieselbe Abweisung, damit die Oberfläche dasselbe Schloss erkennt)."""
    if "T1" in gates.OFF:
        return
    why = release_problem(content, reason, change, today, last)
    if why is not None:
        raise Invalid(str(why), code="gate_T1", field=why.field)


@gates.gate("T9")
def pending_problem(nr: str, second: bool, confirmed: bool) -> Optional[str]:
    """►► **Gilt die Fassung ``nr`` noch nicht?** – sie braucht eine zweite Person (R22) und niemand hat bestätigt;
    bis dahin gilt die alte. ``None`` = sie gilt. ◄◄"""
    if second and not confirmed:
        return (f"Fassung {nr} gilt erst, wenn eine zweite Person sie bestätigt – bis dahin gilt die "
                "vorherige.")
    return None


def confirm_problem(nr: str, state: Optional[str], same_person: bool) -> Optional[str]:
    """Warum diese Person die Fassung ``nr`` nicht bestätigen kann – ``None`` = sie kann. ↔ ``assert_confirm``."""
    if state != "waiting":
        return f"Fassung {nr} wartet auf keine Bestätigung."
    if same_person:
        return f"Fassung {nr} bestätigt eine andere Person – nie, wer sie freigegeben hat."
    return None
