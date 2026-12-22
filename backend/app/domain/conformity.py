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

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Iterable, Optional

from .errors import Invalid
from .words import either

#: Ab diesem Tag gilt das neue Recht (MaschV Art. 14). Vorher erstellt das ERP keine Erklärung.
LAW_FROM = date(2027, 1, 20)

# ─── Einordnen ──────────────────────────────────────────────────────────────────────────────────────

KINDS = {"built": "Selbst gebaut", "change": "Umgebaut", "foreign": "Fertige Maschine eines anderen montiert",
         "service": "Repariert, gleiches Teil oder Service", "partly": "Baugruppe zum Einbau"}
#: Was wir nicht allein erklären: Anhang I der Verordnung (EU) 2023/1230.
EXCLUDED = ("eine Hebebühne für Fahrzeuge, eine Maschine, die Personen hebt, eine Presse mit Handbeschickung oder eine "
            "selbstlernende Sicherheitsfunktion")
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
    out: dict[str, Any] = {"kind": kind, "excluded": _bool(raw.get("excluded"), "excluded"),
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


def paper_for(case: Optional[dict[str, Any]], today: date) -> Paper:
    """►► **Welches Papier?** ◄◄ «Weiss nicht» hält an, nie rät das ERP."""
    if not case:
        return Paper("open", "Zuerst einordnen: Was ist es?")
    kind = case["kind"]
    if kind == "service":
        return Paper("none", "Keine Konformitätserklärung. Ein Bericht genügt.")
    if kind == "partly":
        return Paper("outside", "Dafür braucht es eine Einbauerklärung. Bitte ausserhalb des ERP erstellen und ablegen.")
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
    if today < LAW_FROM:
        return Paper("outside", "Bis zum 19.1.2027 gilt das alte Recht. Die Konformitätserklärung bitte ausserhalb des ERP erstellen "
                     "und ablegen.")
    if kind == "change":
        return Paper("own", "Eine wesentliche Veränderung: Wir gelten als Hersteller und stellen die Konformitätserklärung aus.")
    return Paper("own", "Wir sind Hersteller und stellen die Konformitätserklärung aus.")


# ─── Die Angaben der Maschine ───────────────────────────────────────────────────────────────────────

#: Weitere Erlasse auf derselben Erklärung (Art. 21 Abs. 3): Wort, EU, Schweiz.
MACHINES = ("Verordnung (EU) 2023/1230 über Maschinen (ABl. L 165 vom 29.6.2023, S. 1, berichtigt in ABl. L 169 vom 4.7.2023, S. 35)",
            "Maschinenverordnung (MaschV) vom 4. Dezember 2026, SR 819.14")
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
                           "year": raw.get("year"), "site": _words(raw.get("site"), "site", 300)}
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
    cap, nm = number(raw.get("capacity_kg"), "capacity_kg"), number(raw.get("moment_nm"), "moment_nm")
    if out["lifts"] and cap is None:
        raise Invalid("Die Tragfähigkeit fehlt.", field="capacity_kg")
    if out["lifts"] and not out["hand"] and cap < HEAVY_KG and nm is None:
        raise Invalid("Das Kippmoment fehlt: ab 40'000 Nm braucht es eine Überlastsicherung.", field="moment_nm")
    out |= {"capacity_kg": str(cap) if out["lifts"] else None, "moment_nm": str(nm) if out["lifts"] and nm else None}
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
    return out


def heavy(data: dict[str, Any]) -> bool:
    """Kraftbetrieben und ab 1000 kg oder 40'000 Nm."""
    if not data.get("lifts") or data.get("hand"):
        return False
    return Decimal(data["capacity_kg"]) >= HEAVY_KG or Decimal(data.get("moment_nm") or 0) >= HEAVY_NM


def acts_of(data: dict[str, Any]) -> list[str]:
    """Die Zeilen unter Nummer 6: EU-Recht nur, wenn die Maschine dorthin geht; das Schweizer Recht steht immer."""
    pairs = [MACHINES] + [ACTS[a][1:] for a in data.get("acts") or []]
    out = [ch for _, ch in pairs]
    # Die Schweizer Verordnung verweist auf die EU-Verordnung: diese steht darum immer dabei.
    out = [MACHINES[0], *out] if not data.get("eu") else [x for pair in pairs for x in pair]
    return [*out, *(data.get("more_acts") or [])]


# ─── Normen ─────────────────────────────────────────────────────────────────────────────────────────

_NORM = re.compile(r"\b(?:(?:SN|DIN|ÖNORM|NF|VDI|VDE|FEM)\s+)*(?:EN|ISO|IEC|SIA|DIN|VDI|FEM|CEN)(?:[\s/]+(?:ISO|IEC|TS|TR))*"
                   r"\s+(\d[\d.]*(?:-\d+)*)(?:\s*:\s*(\d{4}))?")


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
    Point("norms", "Normtexte", "Wo die Texte der genannten Normen liegen. Ohne Norm: wie die Anforderungen sonst erfüllt sind."),
    Point("bought", "Papiere der Zukaufteile", "Erklärungen und Anleitungen, z. B. Kettenzug, Funk, Antrieb."),
    Point("weld", "Material und Schweissen", "Zeugnisse, Schweisser, Sichtprüfung der Nähte."),
    Point("electric", "Elektroprüfung", "Schutzleiter, Isolation, Funktion, Not-Halt."),
    Point("site", "Tragfähigkeit am Einbauort", "Die Bestätigung des Bauherrn für Fundament, Wand oder Dach.",
          when=lambda d: bool(d.get("site"))),
    Point("overload", "Überlastsicherung", "Wie sie eingestellt und geprüft ist (Pflicht ab 1000 kg oder 40'000 Nm).", when=heavy),
    Point("load", "Lastprobe", "Protokoll mit den gehobenen Lasten, nach der Montage.", must=True, when=lambda d: bool(d.get("lifts"))),
    Point("manual", "Betriebsanleitung", "In der Sprache des Kunden, mit Wartung und Restrisiken.", must=True, draft="manual"),
    Point("plate", "Typenschild", "Ein Foto des montierten Schilds.", must=True),
    Point("book", "Kranbuch", "Pflicht nach der Kranverordnung ab 1000 kg oder 40'000 Nm. Liegt es beim Kran, genügt dieser Satz.",
          when=heavy),
)
#: Bei der fertigen Maschine eines anderen: seine Erklärung und unsere Montage.
MAKER_POINTS = (Point("maker", "Konformitätserklärung des Herstellers", "Das Papier, das mit der Maschine kam.", must=True),
                Point("mounting", "Montageprotokoll", "Nach der Anleitung des Herstellers montiert und geprüft.", must=True))
OUTSIDE_POINTS = (Point("outside", "Erklärung, ausserhalb erstellt", "Das unterschriebene Papier.", must=True),)
ALL = {p.key: p for p in (*POINTS, *MAKER_POINTS, *OUTSIDE_POINTS)}
#: Was sich von einem gleichen Stück übernehmen lässt – was dieses Stück selbst betrifft (Probe, Schild …), nie.
SHARED = ("case", "data", "drawings", "calculation", "risk", "norms", "bought", "manual")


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
    """Statisch und dynamisch (Anhang III 4.1.2.3): in der Regel 1.25 bzw. von Hand betrieben 1.5, und 1.1."""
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
    if point.key == "norms" and not data.get("norms") and not value.get("note"):
        return "Keine Norm genannt: Ein Satz fehlt, wie die Anforderungen sonst erfüllt sind."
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

#: Anhang III der Verordnung (EU) 2023/1230, die Überschriften wörtlich (Schweizer Schreibweise). Teil 3 nur für fahrende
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
                                ("3.4.6", "Anhängevorrichtungen"), ("3.5", "Batterien, Brand, Stoffe, Freileitungen"),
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
_VALUE = re.compile(r"(?<![\w.:/-])(\d[\d'’]*(?:[.,]\d+)?)\s*(kg|t|kNm|kN|Nm|N|mm|cm|m/min|m/s|m|kVA|kV|V|A|kW|W|°C|bar|MPa|dB\(A\)|dB|Hz|"
                    r"km/h|%|Stunden?|Tagen?|Wochen?|Monaten?|Jahren?|Tage|Monate|Jahre)(?![\w²³])")
_BASE = {"t": ("kg", 1000), "kNm": ("Nm", 1000), "kN": ("N", 1000), "cm": ("mm", 10), "m": ("mm", 1000), "kV": ("V", 1000),
         "kW": ("W", 1000), "dB(A)": ("dB", 1)}


def _value(m: re.Match[str]) -> tuple[Decimal, str]:
    n = Decimal(m.group(1).replace("'", "").replace("’", "").replace(",", "."))
    unit, factor = _BASE.get(m.group(2), (m.group(2), 1))
    return (n * factor).normalize(), re.sub(r"(?<=[a-z])(en|n|e)$", "", unit) if unit[0].isupper() and len(unit) > 3 else unit


def _norm_key(m: re.Match[str]) -> tuple[str, Optional[str]]:
    return m.group(1).rstrip("."), m.group(2)


def unmarked(text: str) -> str:
    return _MARKED.sub(r"\1", text)


def review(text: str, norms: Iterable[str], sources: str) -> str:
    """►►► **Was die KI nicht belegen kann, wird sichtbar** ◄◄◄ – eine Norm, die nicht (oder in anderer Ausgabe) in unserer
    Liste steht, und jeder Wert mit Einheit, der in keiner Quelle steht (Angaben, Dokumente der Mappe, was der Mensch
    schrieb), wird zu «[prüfen: …]». Gleiche Werte in anderer Einheit gelten (0.5 t = 500 kg)."""
    known: dict[str, set[Optional[str]]] = {}
    for line in norms:
        for m in _NORM.finditer(line):
            known.setdefault(_norm_key(m)[0], set()).add(_norm_key(m)[1])
    said = {_value(m) for m in _VALUE.finditer(sources)}

    def norm(m: re.Match[str]) -> str:
        nr, edition = _norm_key(m)
        ok = nr in known and (edition is None or edition in known[nr])
        return m.group(0) if ok else MARK.format(m.group(0))

    parts = re.split(r"(\[prüfen: [^\]]*\])", _NORM.sub(norm, unmarked(text)))
    return "".join(p if p.startswith("[prüfen: ") else
                   _VALUE.sub(lambda m: m.group(0) if _value(m) in said else MARK.format(m.group(0)), p) for p in parts)


def review_all(texts: list[str], norms: Iterable[str], sources: str) -> list[str]:
    """``review`` über jede Zeile eines Papiers."""
    known = list(norms)
    return [review(t, known, sources) for t in texts]


def strange_norm(text: str, norms: Iterable[str]) -> Optional[str]:
    """Die erste Norm in ``text``, die nicht in unserer Liste steht – ``None``: alle bekannt."""
    seen = review(re.sub(_VALUE, "", unmarked(text)), norms, "")
    found = _MARKED.search(seen)
    return found.group(1) if found else None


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
