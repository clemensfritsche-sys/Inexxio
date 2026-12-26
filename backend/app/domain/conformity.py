"""►►► **Konformität – die Mappe hinter der Erklärung** (Vorschlag und Quellen: ``docs/konzept/konformitaet.md``). ◄◄◄

Recht ab dem 20.1.2027: Maschinenverordnung (MaschV, SR 819.14), sie verweist auf die Verordnung (EU) 2023/1230. Hier
steht, was ohne Datenbank gilt:

* **Einordnen** (``paper_for``) – braucht dieses Stück eine Erklärung von uns, und dürfen wir sie allein ausstellen?
* **Die Punkte der Mappe** (``points_for``) – je Punkt ein Dokument, oder ein Satz, warum es ihn nicht braucht.
* **Was der Code vergleicht** – Prüflasten, Traglast auf dem Schild, Normen mit Ausgabe.
* **Die Sperren gegen Fehler der KI** (``review``): eine Norm ausserhalb unserer Liste und eine Zahl ohne Quelle werden
  zu «[prüfen: …]»; ein Papier mit so einer Marke kommt nicht in die Mappe (``gap_problem``).

Vollständig heisst nie richtig: ob eine Rechnung stimmt, sagt das ERP nicht.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Iterable, Optional

from .errors import Invalid
from .tongue import say
from .words import either

#: Ab diesem Tag gilt das neue Recht (MaschV Art. 14). Vorher erstellt das ERP keine Erklärung.
LAW_FROM = date(2027, 1, 20)

# ─── Einordnen ──────────────────────────────────────────────────────────────────────────────────────

KINDS = {"built": "Selbst gebaut", "change": "Umgebaut", "foreign": "Fertige Maschine eines anderen montiert",
         "service": "Repariert, gleiches Teil oder Service", "partly": "Baugruppe zum Einbau", "no": "Keine Maschine"}
#: Was wir nicht allein erklären: Anhang I der Verordnung (EU) 2023/1230.
EXCLUDED = ("eine Hebebühne für Fahrzeuge, eine Maschine, die Personen hebt, eine Presse mit Handbeschickung, eine Säge für Holz, ein "
            "Müllsammelwagen, eine abnehmbare Gelenkwelle, ein Überrollschutz oder ein Bauteil für die Sicherheitssteuerung")
#: Der Umbau (Art. 3 Nr. 16): wesentlich nur, wenn alle drei zutreffen.
CHANGE = {
    "unforeseen": "Der Hersteller hat diesen Umbau nicht vorgesehen",
    "risk": "Es entsteht eine neue Gefahr oder ein höheres Risiko",
    "measure": "Darum braucht es eine Schutzeinrichtung mit Eingriff in die Sicherheitssteuerung oder eine Massnahme für "
               "Festigkeit oder Standsicherheit",
}


def _bool(raw: Any, at: str) -> Optional[bool]:
    if raw is not None and not isinstance(raw, bool):
        raise Invalid("Hier gilt Ja, Nein oder «weiss nicht» (leer).", field=at)
    return raw


def _words(raw: Any, at: str, longest: int) -> str:
    said = " ".join(str(raw or "").split())
    if len(said) > longest:
        raise Invalid(f"Zu lang (höchstens {longest} Zeichen).", field=at)
    return said


def clean_case(raw: dict[str, Any]) -> dict[str, Any]:
    """Die Einordnung aus einer Eingabe – mit Grund, ausser bei «Selbst gebaut»."""
    kind = raw.get("kind")
    if kind not in KINDS:
        raise Invalid(f"Was ist es? Möglich: {either(KINDS.values())}.", field="kind")
    out: dict[str, Any] = {"kind": kind, "excluded": _bool(raw.get("excluded"), "excluded"), "before": _bool(raw.get("before"), "before"),
                           "reason": _words(raw.get("reason"), "reason", 1000)}
    if kind == "change":
        out |= {k: _bool(raw.get(k), k) for k in CHANGE}
    if kind != "built" and not out["reason"]:
        raise Invalid("Der Grund fehlt: ein Satz, warum es so eingeordnet ist.", field="reason")
    return out


@dataclass(frozen=True)
class Paper:
    """Was die Einordnung ergibt: ``own`` (unsere Erklärung) · ``maker`` (die des Herstellers) · ``outside`` (unsere, aber
    ausserhalb des ERP erstellt) · ``none`` · ``open`` (eine Frage ist offen)."""
    kind: str
    sentence: str


def paper_for(case: Optional[dict[str, Any]], day: date, delivered: bool = False) -> Paper:
    """►► **Welches Papier?** ◄◄ «Weiss nicht» hält an, nie rät das ERP. Welches Recht gilt, sagt der Tag der Lieferung
    (Art. 52), nicht der Tag des Papiers: ``day`` = geliefert am, sonst heute."""
    if not case:
        return Paper("open", "Zuerst einordnen: Was ist es?")
    kind = case["kind"]
    if kind == "service":
        return Paper("none", "Keine Konformitätserklärung. Ein Bericht genügt.")
    if kind == "no":
        return Paper("none", "Keine Maschine, also keine Konformitätserklärung.")
    if kind == "partly":
        return Paper("outside", "Dafür braucht es eine Einbauerklärung und eine Montageanleitung. Bitte ausserhalb des ERP erstellen und "
                     "ablegen.")
    if kind == "foreign":
        return Paper("maker", "Die Konformitätserklärung kommt vom Hersteller der Maschine. Sie gehört in die Mappe.")
    if kind == "change":
        said = [case.get(k) for k in CHANGE]
        if False in said:
            return Paper("none", "Keine wesentliche Veränderung, also keine neue Konformitätserklärung. Der Grund steht in der Mappe.")
        if None in said:
            return Paper("open", f"Offen: {CHANGE[list(CHANGE)[said.index(None)]]}. Ja oder Nein?")
    if case.get("excluded") is None:
        return Paper("open", f"Offen: Ist es {EXCLUDED}?")
    if case["excluded"]:
        return Paper("outside", "Diese Art Maschine erklären wir nicht allein, in der Regel prüft eine Prüfstelle. Die "
                     "Konformitätserklärung entsteht ausserhalb des ERP und gehört in die Mappe.")
    if day < LAW_FROM and not delivered and case.get("before") is None:
        return Paper("open", "Offen: Wird sie vor dem 20.1.2027 geliefert? Ja oder Nein?")
    if day < LAW_FROM and (delivered or case["before"]):
        return Paper("outside", "Vor dem 20.1.2027 geliefert: Es gilt das alte Recht. Die Konformitätserklärung bitte ausserhalb des ERP "
                     "erstellen und ablegen.")
    if kind == "change":
        return Paper("own", "Eine wesentliche Veränderung: Wir gelten als Hersteller und stellen die Konformitätserklärung aus.")
    return Paper("own", "Wir sind Hersteller und stellen die Konformitätserklärung aus.")


# ─── Die Angaben der Maschine ───────────────────────────────────────────────────────────────────────

#: Weitere Erlasse auf derselben Erklärung (Art. 21 Abs. 3): Wort, EU, Schweiz.
_UNION = "Verordnung (EU) 2023/1230 über Maschinen (ABl. L 165 vom 29.6.2023, S. 1, berichtigt in ABl. L 169 vom 4.7.2023, S. 35)"
#: Das Maschinenrecht: der Union, und der Schweiz (es verweist auf das der Union).
MACHINES = (_UNION, f"Maschinenverordnung (MaschV) vom 4. Dezember 2026, SR 819.14, in Verbindung mit der {_UNION}")
ACTS = {
    "emc": ("Elektromagnetische Verträglichkeit", "Richtlinie 2014/30/EU (ABl. L 96 vom 29.3.2014, S. 79)",
            "Verordnung über die elektromagnetische Verträglichkeit (VEMV), SR 734.5"),
    "radio": ("Funkanlage", "Richtlinie 2014/53/EU (ABl. L 153 vom 22.5.2014, S. 62)",
              "Verordnung über Fernmeldeanlagen (FAV), SR 784.101.2"),
    "rohs": ("Gefährliche Stoffe in Elektrogeräten", "Richtlinie 2011/65/EU (ABl. L 174 vom 1.7.2011, S. 88)",
             "Chemikalien-Risikoreduktions-Verordnung (ChemRRV), SR 814.81"),
}
LINES_MAX, LINE_MAX = 30, 200
#: Ab hier: Überlastsicherung (Anhang III 4.2.2) und Kranbuch (Kranverordnung, SR 832.312.15, Art. 2 und 3).
HEAVY_KG, HEAVY_NM = Decimal(1000), Decimal(40000)


def number(raw: Any, at: str) -> Optional[Decimal]:
    """Eine Zahl über 0, höchstens drei Stellen nach dem Punkt – leer bleibt leer."""
    said = str(raw if raw is not None else "").strip().replace("'", "").replace("’", "").replace(",", ".")
    if not said:
        return None
    try:
        got = Decimal(said)
    except InvalidOperation:
        raise Invalid(f"«{said}» ist keine Zahl.", field=at)
    if not got.is_finite() or got <= 0 or got > Decimal(10**9) or got != round(got, 3):
        raise Invalid("Eine Zahl über 0 mit höchstens drei Stellen nach dem Punkt.", field=at)
    return got


def plain(n: Decimal) -> str:
    """Eine Zahl, wie sie auf dem Papier steht: «1'250», «0.5»."""
    return f"{n.normalize():,f}".replace(",", "'")


def _lines(raw: Any, at: str) -> list[str]:
    from .article import clean_lines
    return clean_lines(raw, at, "Zeile", LINES_MAX, LINE_MAX)


def clean_data(raw: dict[str, Any]) -> dict[str, Any]:
    """Die Angaben der Maschine – was auf der Erklärung steht und woran die Punkte hängen."""
    out: dict[str, Any] = {"product": _words(raw.get("product"), "product", 200),
                           "description": _words(raw.get("description"), "description", 2000),
                           "year": raw.get("year")}
    if not out["product"]:
        raise Invalid("Die Bezeichnung der Maschine fehlt.", field="product")
    if len(out["description"]) < 20:
        raise Invalid("Beschreiben Sie in ein, zwei Sätzen, was die Maschine tut und wofür sie gedacht ist.", field="description")
    if isinstance(out["year"], bool) or not isinstance(out["year"], int) or not 1900 <= out["year"] <= 2100:
        raise Invalid("Das Baujahr fehlt, z. B. 2027.", field="year")
    for k in ("lifts", "hand", "mobile", "eu"):
        said = raw.get(k, False)
        if not isinstance(said, bool):
            raise Invalid("Hier gilt Ja oder Nein.", field=k)
        out[k] = said
    if raw.get("lifts") is None:
        raise Invalid("Hebt die Maschine Lasten? Ja oder Nein.", field="lifts")
    fixed = _bool(raw.get("fixed"), "fixed")
    if fixed is None:
        raise Invalid("Wird sie fest in ein Gebäude eingebaut? Ja oder Nein.", field="fixed")
    out |= {"fixed": fixed, "site": _words(raw.get("site"), "site", 300) if fixed else ""}
    if fixed and not out["site"]:
        raise Invalid("Die Anschrift fehlt, wo sie fest eingebaut wird.", field="site")
    cap, nm = number(raw.get("capacity_kg"), "capacity_kg"), number(raw.get("moment_nm"), "moment_nm")
    if out["lifts"] and cap is None:
        raise Invalid("Die Tragfähigkeit fehlt.", field="capacity_kg")
    if out["lifts"] and not out["hand"] and cap < HEAVY_KG and nm is None:
        raise Invalid("Das Kippmoment fehlt: ab 40'000 Nm braucht es eine Überlastsicherung.", field="moment_nm")
    out |= {"capacity_kg": str(cap) if out["lifts"] else None, "moment_nm": str(nm) if out["lifts"] and nm else None}
    if (mass := number(raw.get("mass_kg"), "mass_kg")) is not None:
        out["mass_kg"] = str(mass)
    acts = raw.get("acts") or []
    if not isinstance(acts, list) or any(a not in ACTS for a in acts):
        raise Invalid(f"Weitere Vorschriften sind: {either(ACTS)}.", field="acts")
    out["acts"] = [a for a in ACTS if a in acts]
    out["more_acts"] = _lines(raw.get("more_acts"), "more_acts")
    out["norms"] = _lines(raw.get("norms"), "norms")
    for i, line in enumerate(out["norms"]):
        if (why := norm_problem(line)) is not None:
            raise Invalid(why, field=f"norms.{i}")
    for i, line in enumerate(out["more_acts"]):
        if "2006/42" in line or "2023/1230" in line:
            raise Invalid("Das Maschinenrecht setzt das ERP selbst auf die Erklärung.", field=f"more_acts.{i}")
        if "2014/35" in line:
            raise Invalid("Die Niederspannungsrichtlinie gehört nicht auf die Erklärung einer Maschine (Anhang III 1.5.1).",
                          field=f"more_acts.{i}")
    return out


def heavy(data: dict[str, Any]) -> bool:
    """Kraftbetrieben und ab 1000 kg oder 40'000 Nm (``hand``: von Hand betrieben, oder nur ein Greifer, eine Traverse)."""
    if not data.get("lifts") or data.get("hand"):
        return False
    return Decimal(data["capacity_kg"]) >= HEAVY_KG or Decimal(data.get("moment_nm") or 0) >= HEAVY_NM


def acts_of(data: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Die Zeilen unter Nummer 6: das Recht der EU (nur, wenn die Maschine dorthin geht) und das der Schweiz (immer; es
    verweist auf die Verordnung der EU). Was von Hand dazukommt, steht beim Recht, das gilt."""
    acts, more = [ACTS[a] for a in data.get("acts") or []], list(data.get("more_acts") or [])
    swiss = [say(MACHINES[1]), *(say(a[2]) for a in acts)]
    if not data.get("eu"):
        return [], [*swiss, *more]
    return [say(MACHINES[0]), *(say(a[1]) for a in acts), *more], swiss


# ─── Normen ─────────────────────────────────────────────────────────────────────────────────────────

_NORM = re.compile(r"\b(?:(?:SN|DIN|ÖNORM|NF|VDI|VDE|FEM)\s+)*(?:pr)?(?:EN|ISO|IEC|SIA|DIN|VDI|FEM|CEN)(?:[\s/]+(?:ISO|IEC|TS|TR))*"
                   r"\s*(\d[\d.]*(?:[-/]\d+)*(?:\s+(?:Blatt|Teil)\s+\d+)?)(?:\s*:\s*(\d{4})((?:[+/]A\d+(?::\d{4})?)*))?")


def norm_problem(line: str) -> Optional[str]:
    """Warum eine Zeile so nicht als Norm dasteht: sie nennt keine, oder die Ausgabe fehlt."""
    found = _NORM.search(line)
    if found is None:
        return f"«{line}» nennt keine Norm. Schreiben Sie sie so: EN 16851:2017+A1:2020."
    if found.group(2) is None:
        return f"Bei «{line}» fehlt die Ausgabe, z. B. EN 16851:2017+A1:2020."
    return None


# ─── Die Punkte der Mappe ───────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Point:
    """Ein Punkt der Mappe: ``must`` = ein Dokument ist Pflicht, sonst genügt ein Satz."""
    key: str
    word: str
    hint: str
    must: bool = False
    #: Welches Papier die KI dafür entwirft (``composing``), wenn sie es kann.
    draft: Optional[str] = None
    when: Callable[[dict[str, Any]], bool] = field(default=lambda d: True, compare=False)


POINTS: tuple[Point, ...] = (
    Point("drawings", "Zeichnungen und Schema", "Zusammenstellung, Teile und Schaltplan, so wie gebaut.", must=True),
    Point("calculation", "Berechnung", "Festigkeit, Ermüdung, Standsicherheit und Prüflast. Die Lastprobe zeigt Ermüdung nicht."),
    Point("risk", "Risikobeurteilung", "Jede Anforderung nach Anhang III: trifft zu oder nicht, Gefahr, Massnahme, Restrisiko.",
          must=True, draft="risk"),
    Point("norms", "Ohne Norm", "In den Angaben steht keine Norm: wie die Anforderungen sonst erfüllt sind.",
          when=lambda d: not d.get("norms")),
    Point("bought", "Papiere der Zukaufteile", "Erklärungen und Anleitungen, z. B. Kettenzug, Funk, Antrieb."),
    Point("weld", "Material und Schweissen", "Zeugnisse, Schweisser, Sichtprüfung der Nähte."),
    Point("electric", "Messungen", "Elektrisch: Schutzleiter, Isolation, Not-Halt. Lärm: gemessen, oder höchstens 70 dB(A). Bei fahrenden "
          "Maschinen auch Vibrationen."),
    Point("site", "Tragfähigkeit am Einbauort", "Die Bestätigung des Bauherrn für Fundament, Wand oder Dach.",
          when=lambda d: bool(d.get("site"))),
    Point("overload", "Überlastsicherung", "Wie sie eingestellt und geprüft ist (Pflicht ab 1000 kg oder 40'000 Nm).", must=True,
          when=heavy),
    Point("load", "Lastprobe", "Protokoll mit den gehobenen Lasten, nach der Montage.", must=True, when=lambda d: bool(d.get("lifts"))),
    Point("manual", "Betriebsanleitung", "In der Amtssprache am Einsatzort, in der EU in der Sprache, die der Staat verlangt. In der Schweiz "
          "stehen ihre Warnhinweise auf Deutsch, Französisch und Italienisch, oder als klare Symbole. Mit Wartung und Restrisiken.", must=True,
          draft="manual"),
    Point("plate", "Typenschild", "Ein Foto des montierten Schilds: Firma, Anschrift, Website, E-Mail, Typ, Seriennummer, Baujahr, "
          "Tragfähigkeit; bei fahrenden Maschinen Gewicht und Leistung.", must=True),
    Point("book", "Kranbuch", "Pflicht ab 1000 kg oder 40'000 Nm mit motorischem Hubwerk, wenn der Haken seitlich fährt. Liegt es beim "
          "Kran, oder braucht es keines: ein Satz.",
          when=heavy),
)
#: Bei der fertigen Maschine eines anderen: seine Erklärung und unsere Montage.
MAKER_POINTS = (Point("maker", "Konformitätserklärung des Herstellers", "Das Papier, das mit der Maschine kam.", must=True),
                Point("mounting", "Montageprotokoll", "Nach der Anleitung des Herstellers montiert und geprüft. Hebt sie Lasten: mit der "
          "Lastprobe nach der Montage.", must=True))
OUTSIDE_POINTS = (Point("outside", "Erklärung, ausserhalb erstellt", "Das unterschriebene Papier.", must=True),)
ALL = {p.key: p for p in (*POINTS, *MAKER_POINTS, *OUTSIDE_POINTS)}
#: Was sich von einem gleichen Stück übernehmen lässt – was dieses Stück selbst betrifft (Probe, Schild …), nie.
SHARED = ("case", "data", "drawings", "calculation", "risk", "norms", "bought", "manual")
#: Was an den Angaben hängt: ändern sich diese, sieht ein Mensch diese Punkte noch einmal an.
DEPENDS = ("drawings", "calculation", "risk", "manual")
_BASIS = ("lifts", "capacity_kg", "moment_nm", "hand", "mobile", "fixed", "norms")


def basis(data: dict[str, Any]) -> str:
    """Die Prüfsumme der Angaben, auf denen Zeichnung, Rechnung, Risikobeurteilung und Anleitung beruhen."""
    plain_ = json.dumps({k: data.get(k) for k in _BASIS}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(plain_.encode("utf-8")).hexdigest()[:12]


def points_for(paper: Paper, data: Optional[dict[str, Any]]) -> tuple[Point, ...]:
    """Die Punkte, die dieses Stück braucht."""
    if paper.kind in ("maker", "outside"):
        return MAKER_POINTS if paper.kind == "maker" else OUTSIDE_POINTS
    return tuple(p for p in POINTS if p.when(data)) if paper.kind == "own" and data else ()


def clean_point(key: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Was an einem Punkt eingegeben ist – die Dokumente prüft der Dienst."""
    if key not in ALL:
        raise Invalid(f"Einen Punkt «{key}» gibt es in der Mappe nicht.", field="point")
    docs = list(dict.fromkeys(raw.get("documents") or []))
    out: dict[str, Any] = {"documents": docs, "note": _words(raw.get("note"), "note", 1000)}
    point = ALL[key]
    if point.must and not docs:
        raise Invalid(f"«{point.word}» braucht ein Dokument.", field="documents")
    if not docs and not out["note"]:
        raise Invalid("Ein Dokument oder ein Satz, warum es keines braucht.", field="note")
    if key == "load":
        static, dynamic = number(raw.get("static_kg"), "static_kg"), number(raw.get("dynamic_kg"), "dynamic_kg")
        if static is None:
            raise Invalid("Die Last der statischen Probe fehlt.", field="static_kg")
        out |= {"static_kg": str(static), "dynamic_kg": str(dynamic) if dynamic else None}
    if key == "plate":
        cap = number(raw.get("capacity_kg"), "capacity_kg")
        out |= {"capacity_kg": str(cap) if cap else None, "ce": raw.get("ce") is True}
    return out


def load_factors(data: dict[str, Any]) -> tuple[Decimal, Decimal]:
    """Statisch und dynamisch (Anhang III 4.1.2.3): in der Regel 1.25, von Hand betrieben und bei Greifer oder Traverse 1.5; dazu 1.1."""
    return (Decimal("1.5") if data.get("hand") else Decimal("1.25")), Decimal("1.1")


def point_problem(point: Point, value: Optional[dict[str, Any]], data: dict[str, Any]) -> Optional[str]:
    """►► **Was an diesem Punkt fehlt oder nicht zusammenpasst** ◄◄ – ``None``: er ist beantwortet."""
    if value is None:
        return "fehlt"
    if point.key == "load":
        return _load_problem(value, data)
    if point.key == "plate":
        want, got = data.get("capacity_kg"), value.get("capacity_kg")
        if data.get("lifts") and (got is None or Decimal(got) != Decimal(want)):
            return (f"Auf dem Schild steht {plain(Decimal(got)) + ' kg' if got else 'keine Tragfähigkeit'}, "
                    f"in den Angaben {plain(Decimal(want))} kg.")
        if data.get("eu") and not value.get("ce"):
            return "Die Maschine geht in die EU: das CE-Zeichen fehlt auf dem Schild."
    return None


def _load_problem(value: dict[str, Any], data: dict[str, Any]) -> Optional[str]:
    """Zu kleine Prüflasten halten an – ausser mit einem Satz, denn die Werte gelten «in der Regel»."""
    cap = Decimal(data["capacity_kg"])
    for key, word, factor in zip(("static_kg", "dynamic_kg"), ("Statisch", "Dynamisch"), load_factors(data)):
        need, got = cap * factor, Decimal(value.get(key) or 0)
        if got < need and not value.get("note"):
            return (f"{word} geprüft mit {plain(got) if got else '0'} kg, nötig sind in der Regel {plain(need)} kg "
                    f"({factor} mal {plain(cap)} kg). Stimmt es trotzdem, schreiben Sie dazu, warum.")
    return None


# ─── Die Risikobeurteilung: jede Anforderung einmal ─────────────────────────────────────────────────

#: Anhang III der Verordnung (EU) 2023/1230, die Überschriften gekürzt. Teil 3 nur für fahrende
#: Maschinen, Teil 4 nur zum Heben von Lasten. Die Teile 2, 5 und 6 (Lebensmittel, Holz, unter Tage, Personen) bauen wir nicht.
GROUPS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Allgemeines", (("1.1.2", "Grundsätze für die Integration der Sicherheit"), ("1.1.3", "Materialien und Produkte"),
                     ("1.1.4", "Beleuchtung"), ("1.1.5", "Handhabung"), ("1.1.6", "Ergonomie"),
                     ("1.1.7", "Bedienungsplätze und Sitze"), ("1.1.9", "Schutz gegen Korrumpierung"))),
    ("Steuerung", (("1.2.1", "Sicherheit und Zuverlässigkeit von Steuerungen"), ("1.2.2", "Stellteile"),
                   ("1.2.3", "Ingangsetzen"), ("1.2.4", "Stillsetzen, auch im Notfall"),
                   ("1.2.5", "Wahl der Steuerungs- oder Betriebsarten"),
                   ("1.2.6", "Störung der Energieversorgung oder der Funkverbindung"))),
    ("Mechanische Gefahren", (("1.3.1", "Verlust der Standsicherheit"), ("1.3.2", "Bruch beim Betrieb"),
                              ("1.3.3", "Herabfallende oder herausgeschleuderte Gegenstände"),
                              ("1.3.4", "Oberflächen, Kanten und Ecken"), ("1.3.5", "Mehrfach kombinierte Maschinen"),
                              ("1.3.6", "Änderung der Verwendungsbedingungen"),
                              ("1.3.7", "Bewegliche Teile"), ("1.3.8", "Wahl der Schutzeinrichtungen"),
                              ("1.3.9", "Unkontrollierte Bewegungen"), ("1.4", "Anforderungen an Schutzeinrichtungen"))),
    ("Sonstige Gefahren", (("1.5.1", "Elektrische Energieversorgung"), ("1.5.2", "Statische Elektrizität"),
                           ("1.5.3", "Nichtelektrische Energieversorgung"), ("1.5.4", "Montagefehler"),
                           ("1.5.5", "Extreme Temperaturen"), ("1.5.6", "Brand"), ("1.5.7", "Explosion"), ("1.5.8", "Lärm"),
                           ("1.5.9", "Vibrationen"), ("1.5.10", "Strahlung, auch von aussen und Laser"),
                           ("1.5.13", "Emission gefährlicher Stoffe"), ("1.5.14", "Eingeschlossen werden"),
                           ("1.5.15", "Ausrutschen, Stolpern, Stürzen"), ("1.5.16", "Blitzschlag"))),
    ("Wartung und Information", (("1.6", "Wartung, Zugang und Trennung von der Energie"),
                                 ("1.7.1", "Informationen und Warnhinweise an der Maschine"),
                                 ("1.7.2", "Warnung vor Restrisiken"), ("1.7.3", "Kennzeichnung"),
                                 ("1.7.4", "Betriebsanleitung"))),
)
MOBILE = ("Fahrende Maschine", (("3.2", "Bedienerplätze"), ("3.3", "Steuerung, Verfahren und Bremsen"),
                                ("3.4.1", "Unkontrollierte Bewegungen beim Fahren"), ("3.4.3", "Überrollen und Umkippen"),
                                ("3.4.4", "Herabfallende Gegenstände"), ("3.4.5", "Zugänge"),
                                ("3.4.6", "Anhängevorrichtungen"),
                                ("3.4.7", "Kraftübertragung zu einer angetriebenen Maschine"), ("3.5", "Batterien, Brand, Stoffe, Freileitungen"),
                                ("3.6", "Zeichen, Kennzeichnung und Anleitung")))
LIFTING = ("Heben von Lasten", (("4.1.2.1", "Mangelnde Standsicherheit"), ("4.1.2.2", "Führungen und Laufbahnen"),
                                ("4.1.2.3", "Festigkeit, auch Ermüdung und Verschleiss"),
                                ("4.1.2.4", "Rollen, Trommeln, Scheiben, Seile und Ketten"),
                                ("4.1.2.5", "Lastaufnahmemittel"), ("4.1.2.6", "Bewegungssteuerung und Endschalter"),
                                ("4.1.2.7", "Bewegungen von Lasten während der Benutzung"),
                                ("4.1.2.8", "Feste Ladestellen"), ("4.1.3", "Zwecktauglichkeit: Prüfung vor der Übergabe"),
                                ("4.2.1", "Steuerung der Bewegungen (kraftbetrieben)"), ("4.2.2", "Belastungsbegrenzung"),
                                ("4.2.3", "Seilgeführte Einrichtungen"), ("4.3", "Kennzeichnung und Tragfähigkeit"),
                                ("4.4", "Betriebsanleitung für das Heben")))

#: Die Abschnitte einer Betriebsanleitung (Anhang III 1.7.4.2) – an ihrer Nummer erkannt, in jeder Sprache.
MANUAL = ("Hersteller und Maschine", "Verwendung, für die sie gebaut ist", "Falsche Verwendung, mit der zu rechnen ist",
          "Aufbau und Funktion", "Transport, Montage und Anschluss", "Bedienung", "Restrisiken und Schutzausrüstung",
          "Störung, Unfall und Befreien", "Wartung und Prüfung", "Ersatzteile", "Ausser Betrieb nehmen und entsorgen",
          "Technische Daten")


#: Was in welchen Abschnitt gehört, damit nichts aus Anhang III 1.7.4.2, 3.6.3 und 4.4.2 fehlt – als Vorgabe für die KI.
MANUAL_WHAT = ("Firma und Anschrift, Bezeichnung, Hinweis auf die Konformitätserklärung (liegt bei)", "", "",
               "auch Arbeitsplätze der Bedienung", "Masse, Standsicherheit bei Transport, Montage und Demontage, Auflagerlasten, Verankerung", "",
               "", "", "Wartungsheft; Bericht der Lastproben liegt bei", "", "", "Lärm (auch höchstens 70 dB(A)), bei fahrenden Maschinen Vibrationen")


def groups_for(data: dict[str, Any]) -> tuple[tuple[str, tuple[tuple[str, str], ...]], ...]:
    return GROUPS + ((MOBILE,) if data.get("mobile") else ()) + ((LIFTING,) if data.get("lifts") else ())


def missing_parts(kind: str, numbers: str, data: dict[str, Any]) -> list[str]:
    """►► **Was in einer Risikobeurteilung oder Anleitung gar nicht vorkommt** ◄◄ – an der Nummer erkannt: jede Anforderung
    des Anhangs III, die für diese Maschine gilt, bzw. jeder Abschnitt der Anleitung."""
    if kind == "manual":
        return [f"{i}. {t}" for i, t in enumerate(MANUAL, start=1) if not re.search(rf"(?m)^\s*{i}\.\s", numbers)]
    return [f"{nr} {t}" for _, rows in groups_for(data) for nr, t in rows
            if not re.search(rf"(?<![\d.]){re.escape(nr)}(?![\d]|\.\d)", numbers)]


# ─── Die Sperren gegen Fehler der KI ────────────────────────────────────────────────────────────────

MARK = "[prüfen: {}]"
_MARKED = re.compile(r"\[prüfen: ([^\]]*)\]")
_GAP = re.compile(r"\[prüfen|\[…|\[\.\.\.|\[fehlt", re.I)

#: Einheiten: geschrieben → (gemeinsame Einheit, Faktor). Zeichen genau so, Wörter in jeder Schreibweise.
_SIGNS: dict[str, tuple[str, Any]] = {
    "kg": ("kg", 1), "t": ("kg", 1000), "g": ("kg", Decimal("0.001")), "N": ("N", 1), "daN": ("N", 10), "kN": ("N", 1000),
    "MN": ("N", 10**6), "Nm": ("Nm", 1), "kNm": ("Nm", 1000), "mm": ("mm", 1), "cm": ("mm", 10), "m": ("mm", 1000), "km": ("mm", 10**6),
    "mm²": ("mm²", 1), "cm²": ("mm²", 100), "m²": ("mm²", 10**6), "V": ("V", 1), "VAC": ("V", 1), "VDC": ("V", 1), "kV": ("V", 1000),
    "A": ("A", 1), "mA": ("A", Decimal("0.001")), "W": ("W", 1), "kW": ("W", 1000), "VA": ("VA", 1), "kVA": ("VA", 1000),
    "bar": ("bar", 1), "MPa": ("MPa", 1), "°C": ("°C", 1), "°": ("°", 1), "%": ("%", 1), "dB": ("dB", 1), "dB(A)": ("dB", 1),
    "Hz": ("Hz", 1), "m/s": ("m/s", 1), "m/min": ("m/min", 1), "km/h": ("km/h", 1), "l": ("l", 1), "s": ("s", 1), "min": ("min", 1),
    "h": ("h", 1)}
_NAMES: dict[str, str] = {w: unit for unit, words in {
    "kg": "kilogramm kilogrammes chilogrammi kilograms", "t": "tonne tonnen tonnes tonnellate tons", "mm": "millimeter", "cm": "zentimeter",
    "m": "meter mètre mètres metri metro metres", "V": "volt", "°": "grad", "l": "liter litre litres litri", "%": "prozent",
    "s": "sekunde sekunden sec secondes secondi seconds", "min": "minute minuten minutes minuti",
    "h": "stunde stunden betriebsstunde betriebsstunden heure heures ora ore hour hours",
    "Tag": "tag tage tagen jour jours giorno giorni day days", "Woche": "woche wochen semaine semaines settimana settimane week weeks",
    "Monat": "monat monate monaten mois mese mesi month months", "Jahr": "jahr jahre jahren ans année années anno anni year years",
}.items() for w in words.split()}
_LONGEST: Callable[[Iterable[str]], str] = lambda ws: "|".join(re.escape(w) for w in sorted(ws, key=len, reverse=True))  # noqa: E731
_UNIT = re.compile(rf"\s*(?:({_LONGEST(_SIGNS)})(?![\w²³/])|({_LONGEST(_NAMES)})(?!\w))".replace(f"({_LONGEST(_NAMES)})", f"((?i:{_LONGEST(_NAMES)}))"))
#: Eine Zahl («1'250», «1 500», «0,5», «2023/1230», «1.3.2») oder eine Bezeichnung mit Zahl («M12», «S355J2»).
_TOKEN = re.compile(r"(?P<code>[A-Za-zÄÖÜäöüß]+\d[A-Za-z0-9]*)|(?P<num>\d{1,3}(?:[ \u00a0\u202f'’]\d{3})+(?!\d)(?:[.,]\d+)?|\d+(?:[.,/]\d+)*)")
#: Eine kleine Nummer nach diesen Wörtern (oder allein am Satzende) ist ein Verweis, kein Wert.
_REFERS = re.compile(r"(?:Schritt|Abschnitt|Ziffer|Nummer|Nr\.|Punkt|Bild|Kapitel|Teil|Anhang|Stufe|Tabelle|étape|chapitre|figure|step|section|"
                     r"passo|capitolo|figura)\s*$", re.I)
_LAW = {"2023/1230", "1.7.4"}


def _plain(raw: str) -> Optional[Decimal]:
    try:
        return Decimal(re.sub(r"[ \u00a0\u202f'’]", "", raw).replace(",", ".")).normalize()
    except InvalidOperation:
        return None                                              # «1.3.2», «2023/1230», ein Datum


def _unit_at(text: str, at: int) -> tuple[Optional[str], Any, int]:
    """Die Einheit direkt nach einer Zahl: (gemeinsame Einheit, Faktor, Ende) – ``None``: keine."""
    m = _UNIT.match(text, at)
    if m is None:
        return None, 1, at
    word = m.group(1) or _NAMES[m.group(2).lower()]
    base, factor = _SIGNS.get(word, (word, 1))
    return base, factor, m.end()


@dataclass(frozen=True)
class Known:
    """Was die Quellen sagen: Werte mit Einheit, Zahlen, Bezeichnungen und Normen (Nummer → Ausgabe, Änderungen)."""
    values: frozenset[tuple[Decimal, str]]
    numbers: frozenset[Decimal]
    words: frozenset[str]
    norms: dict[str, set[tuple[Optional[str], str]]]


def known(norms: Iterable[str], sources: str) -> Known:
    values: set[tuple[Decimal, str]] = set()
    numbers: set[Decimal] = set()
    words: set[str] = set()
    listed: dict[str, set[tuple[Optional[str], str]]] = {}
    for line in (*norms, sources):
        for m in _NORM.finditer(line):
            listed.setdefault(_nr(m), set()).add((m.group(2), m.group(3) or ""))
    for m in _TOKEN.finditer(sources):
        words.add(m.group(0).lower())
        n = _plain(m.group("num")) if m.group("num") else None
        if n is not None:
            unit, factor, _ = _unit_at(sources, m.end())
            numbers.add(n)
            if unit:
                values.add(((n * factor).normalize(), unit))
    return Known(frozenset(values), frozenset(numbers), frozenset(words), listed)


def _nr(m: re.Match[str]) -> str:
    return " ".join(m.group(1).rstrip(".").split())


def _sections() -> set[str]:
    every = [nr for _, rows in (*GROUPS, MOBILE, LIFTING) for nr, _ in rows]
    return {".".join(nr.split(".")[:k]) for nr in every for k in range(2, nr.count(".") + 2)}


SECTIONS = _sections()


def _number_ok(text: str, m: re.Match[str], said: Known) -> tuple[bool, int]:
    """Ist diese Zahl belegt? Dazu, wo die Stelle endet (mit ihrer Einheit)."""
    raw = m.group(0)
    if m.group("code"):
        return raw.lower() in said.words or raw in ("CO2", "H2O"), m.end()
    n = _plain(m.group("num"))
    unit, factor, end = _unit_at(text, m.end())
    if n is not None and unit:
        return ((n * factor).normalize(), unit) in said.values, end
    before, after = text[:m.start()], text[m.end():]
    refers = not before.strip() or _REFERS.search(before) is not None
    if raw in SECTIONS and (raw.count(".") > 1 or refers):          # «1.3.2» überall, «3.5» nur als Nummer, nie als Faktor
        return True, m.end()
    if raw in _LAW or raw.lower() in said.words or (n is not None and n in said.numbers):
        return True, m.end()
    if not before.strip() and re.match(r"[.)]\s", after):          # «3. Bedienung»
        return True, m.end()
    small = n is not None and n == n.to_integral_value() and n <= 20
    return small and (_REFERS.search(before) is not None or not re.match(r"\s*[\w°%²³]", after)), m.end()


def _numbers(text: str, said: Known) -> str:
    out, at = "", 0
    for m in _TOKEN.finditer(text):
        if m.start() < at:
            continue
        ok, end = _number_ok(text, m, said)
        out += text[at:m.start()] + (text[m.start():end] if ok else MARK.format(text[m.start():end]))
        at = end
    return out + text[at:]


def unmarked(text: str) -> str:
    return _MARKED.sub(r"\1", text)


def review(text: str, said: Known) -> str:
    """►►► **Was die KI nicht belegen kann, wird sichtbar** ◄◄◄ – jede Norm (auch in anderer Ausgabe), jede Zahl und jede
    Bezeichnung mit Zahl, die in keiner Quelle steht (Angaben, Dokumente der Mappe, was der Mensch schrieb), wird zu
    «[prüfen: …]». Gleiche Werte in anderer Einheit gelten (0.5 t = 500 kg). Frei sind nur Nummern von Abschnitten und Schritten."""
    text = unmarked(text)
    out, at = "", 0
    for m in _NORM.finditer(text):
        ok = any(m.group(2) is None or (m.group(2) == year and (m.group(3) or "") in ("", more))
                 for year, more in said.norms.get(_nr(m), ()))
        # Vor der Norm bleibt der Anfang der Zeile sichtbar – nur dort ist «3.» eine Nummer.
        out += _numbers(text[at:m.start()], said) + (m.group(0) if ok else MARK.format(m.group(0)))
        at = m.end()
    return out + _numbers(text[at:], said)


def review_all(texts: list[str], norms: Iterable[str], sources: str) -> list[str]:
    """``review`` über jede Zeile eines Papiers."""
    said = known(norms, sources)
    return [review(t, said) for t in texts]


def gaps(text: str) -> int:
    """Wie viele Stellen in einem Papier noch offen sind."""
    return len(_GAP.findall(text))


def gap_problem(text: str) -> Optional[str]:
    """Warum ein Papier (noch) nicht in die Mappe kommt – es trägt eine offene Stelle."""
    found = _GAP.search(text)
    if found is None:
        return None
    near = " ".join(text[found.start():found.start() + 80].split())
    return f"Das Papier hat noch offene Stellen, z. B. «{near}». Beantworten Sie sie beim Verfassen, dann kommt es in die Mappe."
