"""►►► **Ein 3D-Modell lesen – STEP (ISO 10303-21), ohne Bibliothek.** ◄◄◄

Die Geometrie (B-Rep) zeichnet der Browser (OpenCascade, `components/erp/model-view`). Hier
steht nur, was das ERP **aus** dem Modell braucht:

- **die Masse** (semantische PMI nach AP242): je Mass eine **feste Kennung** aus dem CAD
  (Onshape: «AXIS_DISTANCE.JjWISi…» – sie bleibt, solange das Mass im Modell bleibt), die Art,
  der Wert und die Toleranz, alles in **mm** (die Einheit steht am Wert, nicht geraten);
- **die Grafik der Bemassung** (Linien, Textflächen) je Mass, damit das Mass im Modell
  anklickbar ist und beim Prüfen leuchtet; Grafik ohne Mass (Schweisssymbol) steht für sich;
- **Teile** (Namen aus `PRODUCT`) und **die Zusammenfassung**, die die KI liest
  (`summary`) – nie die rohe Datei: Tausende Zeilen Koordinaten sagen ihr nichts und kosten.

Ein STEP ohne PMI (AP203/AP214) liefert leere Masse – kein Fehler.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

MIME = "model/step"
MAGIC = b"ISO-10303-21"

_ENTITY = re.compile(r"#(\d+)\s*=\s*(.*?);\s*(?=#\d+\s*=|ENDSEC)", re.S)
_TYPE = re.compile(r"^([A-Z_0-9]+)\s*\(")
_NUM = r"[-+]?\d*\.?\d*(?:[EeDd][-+]?\d+)?"
_MEASURE = re.compile(r"LENGTH_MEASURE\(\s*(" + _NUM + r")\s*\)(?:\s*,\s*(#\d+))?")
_PREFIX = {"$": 1.0, ".MILLI.": 1e-3, ".CENTI.": 1e-2, ".DECI.": 1e-1, ".KILO.": 1e3,
           ".MICRO.": 1e-6}
_CONVERTED = {"INCH": 25.4, "FOOT": 304.8, "MILLIMETRE": 1.0, "METRE": 1000.0}


def is_step(raw: bytes) -> bool:
    return raw.lstrip()[:len(MAGIC)] == MAGIC


@dataclass
class Dim:
    """Ein Mass aus dem Modell – Werte in mm."""

    id: str
    kind: str
    value: Optional[float]
    lo: Optional[float] = None
    hi: Optional[float] = None
    lines: list[float] = field(default_factory=list)   # je 6 Zahlen eine Strecke
    tris: list[float] = field(default_factory=list)    # je 9 Zahlen ein Dreieck


@dataclass
class Model:
    product: str = ""
    parts: list[str] = field(default_factory=list)
    dims: list[Dim] = field(default_factory=list)
    marks: list[Dim] = field(default_factory=list)     # Grafik ohne Mass (Schweisssymbol …)
    #: Woraus eine Baugruppe besteht: (Baugruppe, Teil, Anzahl).
    uses: list[tuple[str, str, int]] = field(default_factory=list)


def _args(body: str) -> list[str]:
    """Die obersten Argumente eines einfachen Eintrags."""
    inner = body[body.index("(") + 1: body.rindex(")")]
    out, depth, cur, quoted = [], 0, [], False
    for ch in inner:
        if ch == "'":
            quoted = not quoted
        if not quoted and ch == "(":
            depth += 1
        if not quoted and ch == ")":
            depth -= 1
        if not quoted and depth == 0 and ch == ",":
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return out


def _str(s: str) -> str:
    return _unescape(s[1:-1]) if len(s) >= 2 and s[0] == s[-1] == "'" else ""


_ESC = re.compile(r"\\X2\\((?:[0-9A-Fa-f]{4})+)\\X0\\|\\X4\\((?:[0-9A-Fa-f]{8})+)\\X0\\"
                  r"|\\X\\([0-9A-Fa-f]{2})|\\S\\(.)|\\P[A-I]\\|\\\\|''")


def _unescape(s: str) -> str:
    """Zeichen ausserhalb von ASCII, wie STEP sie schreibt (ISO 10303-21 §6.4.3): ``\\X2\\00FC\\X0\\``
    = «ü» (Onshape, Creo …), ``\\X\\FC`` (Latin-1), ``\\S\\|`` (+128), ``''`` = ein Apostroph."""
    def one(m: re.Match) -> str:
        if m.group(1):
            return "".join(chr(int(m.group(1)[i:i + 4], 16)) for i in range(0, len(m.group(1)), 4))
        if m.group(2):
            return "".join(chr(int(m.group(2)[i:i + 8], 16)) for i in range(0, len(m.group(2)), 8))
        if m.group(3):
            return chr(int(m.group(3), 16))
        if m.group(4):
            return chr(ord(m.group(4)) + 128)
        t = m.group(0)
        return "\\" if t == "\\\\" else "'" if t == "''" else ""
    return _ESC.sub(one, s)


_MARKS = {"weld symbol": "Schweisssymbol", "surface texture": "Oberfläche",
          "geometric tolerance": "Form- und Lagetoleranz", "datum": "Bezug", "note": "Notiz"}


def _num(s: str) -> Optional[float]:
    try:
        return float(s.replace("D", "E").replace("d", "e"))
    except ValueError:
        return None


class _File:
    def __init__(self, text: str):
        start = text.find("DATA;")
        data = text[start:] if start >= 0 else text
        # Mit sicherem Ende: ohne suchte jeder unvollständige Eintrag bis zum Schluss, bei einer kaputten Datei minutenlang.
        data = data[:data.rfind(";") + 1] + "ENDSEC"
        self.ents: dict[str, str] = {
            "#" + m.group(1): " ".join(m.group(2).split()) for m in _ENTITY.finditer(data)}
        self.types: dict[str, str] = {}
        for ref, body in self.ents.items():
            t = _TYPE.match(body)
            self.types[ref] = t.group(1) if t else "COMPLEX"

    def of(self, kind: str) -> list[tuple[str, str]]:
        return [(r, self.ents[r]) for r, t in self.types.items() if t == kind]

    def mm(self, unit_ref: Optional[str]) -> float:
        """Wie viele mm eine Einheit ist – am Eintrag gelesen, nie geraten."""
        body = self.ents.get(unit_ref or "", "")
        si = re.search(r"SI_UNIT\(\s*([^,]+?)\s*,\s*\.METRE\.\s*\)", body)
        if si:
            return _PREFIX.get(si.group(1), 1.0) * 1000.0
        conv = re.search(r"CONVERSION_BASED_UNIT\(\s*'([^']*)'", body)
        if conv:
            return _CONVERTED.get(conv.group(1).strip().upper(), 1.0)
        return 1.0

    def global_mm(self) -> float:
        """Die Einheit der Geometrie: die Länge im ersten Kontext mit Einheiten."""
        for body in self.ents.values():
            g = re.search(r"GLOBAL_UNIT_ASSIGNED_CONTEXT\(\(([^)]*)\)\)", body)
            if not g:
                continue
            for ref in re.findall(r"#\d+", g.group(1)):
                if "LENGTH_UNIT" in self.ents.get(ref, ""):
                    return self.mm(ref)
        return 1.0

    def measure(self, ref: str) -> Optional[float]:
        m = _MEASURE.search(self.ents.get(ref, ""))
        if not m:
            return None
        v = _num(m.group(1))
        return None if v is None else round(v * self.mm(m.group(2)), 6)


def _kind(f: _File, ref: str) -> tuple[str, str]:
    """Art und feste Kennung eines Masses."""
    a = _args(f.ents[ref])
    if f.types[ref] == "DIMENSIONAL_SIZE":
        what = _str(a[1])
        aspect = f.ents.get(a[0], "")
        key = _str(_args(aspect)[0]) if aspect.startswith("SHAPE_ASPECT") else ""
        kind = {"diameter": "Durchmesser", "radius": "Radius", "thickness": "Dicke",
                "length": "Länge", "width": "Breite", "height": "Höhe"}.get(what, what or "Grösse")
        return kind, key or ref
    word = _str(a[0])
    kind = "Achsabstand" if "centre" in word or "center" in word else (
        "Winkel" if "angle" in word else "Abstand")
    return kind, _str(a[1]) or ref


def _graphics(f: _File, scale: float) -> tuple[dict[str, tuple[list, list]], dict[str, str]]:
    """Je Hinweis (DRAUGHTING_CALLOUT) seine Linien und Dreiecke; dazu, welches Ding auf
    welchen Hinweis zeigt."""
    def coords(ref: str) -> list[tuple[float, float, float]]:
        body = f.ents.get(ref, "")
        return [(round(float(x) * scale, 4), round(float(y) * scale, 4), round(float(z) * scale, 4))
                for x, y, z in re.findall(
            r"\(\s*(" + _NUM + r")\s*,\s*(" + _NUM + r")\s*,\s*(" + _NUM + r")\s*\)", body)]

    def lists(s: str) -> list[list[int]]:
        return [[int(n) - 1 for n in grp.split(",") if n.strip()]
                for grp in re.findall(r"\(([\d,\s]+)\)", s or "")]

    def geometry(set_ref: str) -> tuple[list, list]:
        lines: list[float] = []
        tris: list[float] = []
        body = f.ents.get(set_ref, "")
        for item in re.findall(r"#\d+", body[body.find("("):]):
            t = f.types.get(item)
            if t == "TESSELLATED_CURVE_SET":
                _, c, strips = _args(f.ents[item])[:3]
                pts = coords(c)
                for s in lists(strips):
                    for i in range(len(s) - 1):
                        if s[i] < len(pts) and s[i + 1] < len(pts):
                            lines += [*pts[s[i]], *pts[s[i + 1]]]
            elif t == "COMPLEX_TRIANGULATED_SURFACE_SET":
                a = _args(f.ents[item])
                pts = coords(a[1])
                index = [int(n) - 1 for n in re.findall(r"\d+", a[4] if len(a) > 4 else "")]
                if index:       # die Streifen zeigen dann über «pnindex» auf die Punkte
                    pts = [pts[i] if 0 <= i < len(pts) else pts[0] for i in index]
                for s in lists(a[5] if len(a) > 5 else ""):
                    for i in range(len(s) - 2):
                        k = (s[i + 1], s[i], s[i + 2]) if i % 2 else (s[i], s[i + 1], s[i + 2])
                        if max(k) < len(pts):
                            tris += [c for j in k for c in pts[j]]
                for s in lists(a[6] if len(a) > 6 else ""):
                    for i in range(1, len(s) - 1):
                        k = (s[0], s[i], s[i + 1])
                        if max(k) < len(pts):
                            tris += [c for j in k for c in pts[j]]
        return lines, tris

    out: dict[str, tuple[list, list]] = {}
    for ref, body in f.of("DRAUGHTING_CALLOUT"):
        lines: list[float] = []
        tris: list[float] = []
        for occ in re.findall(r"#\d+", body[body.find("("):]):
            a = _args(f.ents.get(occ, "X()")) if f.types.get(occ) else []
            if a:
                ln, tr = geometry(a[-1])
                lines += ln
                tris += tr
        out[ref] = (lines, tris)
    points: dict[str, str] = {}
    for _, body in f.of("DRAUGHTING_MODEL_ITEM_ASSOCIATION"):
        a = _args(body)
        if len(a) >= 5:
            points[a[2]] = a[4]
    return out, points


def _uses(f: _File) -> list[tuple[str, str, int]]:
    """Die Stückliste – welche Baugruppe welches Teil wie oft enthält (je Einbau ein Eintrag in der Datei)."""
    def name(definition: str) -> str:
        """Von der Definition über ihre Fassung zum Namen des Teils."""
        ref = definition
        for at in (2, 2):
            args = _args(f.ents[ref]) if ref in f.ents else []
            ref = args[at] if len(args) > at else ""
        return _str(_args(f.ents[ref])[0]) if ref in f.ents else ""
    found: dict[tuple[str, str], int] = {}
    for _, body in f.of("NEXT_ASSEMBLY_USAGE_OCCURRENCE"):
        args = _args(body)
        if len(args) > 4 and (part := name(args[4])):
            pair = (name(args[3]), part)
            found[pair] = found.get(pair, 0) + 1
    return [(whole, part, n) for (whole, part), n in found.items()]


def parse(text: str) -> Model:
    """►►► **Das Modell aus einer STEP-Datei** – Teile, Masse mit Toleranz, Grafik. ◄◄◄"""
    f = _File(text)
    model = Model()
    names = [_str(_args(b)[0]) for _, b in f.of("PRODUCT")]
    model.parts = list(dict.fromkeys(n for n in names if n))
    model.product = model.parts[0] if model.parts else ""
    model.uses = _uses(f)
    tol: dict[str, tuple[Optional[float], Optional[float]]] = {}
    for _, body in f.of("PLUS_MINUS_TOLERANCE"):
        tv, dim = _args(body)[:2]
        if f.types.get(tv) == "TOLERANCE_VALUE":
            lo, hi = _args(f.ents[tv])[:2]
            tol[dim] = (f.measure(lo), f.measure(hi))
    graphics, points = _graphics(f, f.global_mm())
    used: set[str] = set()
    for _, body in f.of("DIMENSIONAL_CHARACTERISTIC_REPRESENTATION"):
        dim_ref, sdr = _args(body)[:2]
        if dim_ref not in f.ents:
            continue
        sdr_body = f.ents.get(sdr, "")
        item = re.search(r"#\d+", _args(sdr_body)[1]) if sdr_body.count(",") >= 1 else None
        kind, key = _kind(f, dim_ref)
        lo, hi = tol.get(dim_ref, (None, None))
        callout = points.get(dim_ref)
        lines, tris = graphics.get(callout, ([], [])) if callout else ([], [])
        if callout:
            used.add(callout)
        model.dims.append(Dim(key, kind, f.measure(item.group(0)) if item else None, lo, hi,
                              lines, tris))
    for ref, body in f.of("DRAUGHTING_CALLOUT"):
        if ref not in used and (graphics[ref][0] or graphics[ref][1]):
            word = _str(_args(body)[0])
            model.marks.append(Dim(ref, _MARKS.get(word, word or "Hinweis"), None,
                                   lines=graphics[ref][0], tris=graphics[ref][1]))
    return model


def fmt(v: Optional[float]) -> str:
    if v is None:
        return "?"
    return f"{v:.3f}".rstrip("0").rstrip(".")


def label(d: Dim) -> str:
    """«Achsabstand 90 ±0.2 mm» – so steht ein Mass überall (KI, Liste, Prüfpunkt)."""
    sign = "Ø" if d.kind == "Durchmesser" else ("R" if d.kind == "Radius" else "")
    text = f"{d.kind} {sign}{fmt(d.value)}"
    if d.lo is not None and d.hi is not None:
        text += f" ±{fmt(d.hi)}" if d.lo == -d.hi else f" {fmt(d.lo)}/+{fmt(d.hi)}"
    return text + " mm"


def summary(m: Model) -> str:
    """Was die KI aus einem 3D-Modell liest – ein paar Zeilen statt der rohen Datei."""
    rows = ["3D-Modell (STEP).", f"Teil: {m.product or 'ohne Namen'}"]
    if m.uses:
        rows.append("Stückliste: " + "; ".join(f"{n} × {part}" + (f" in {whole}" if whole else "")
                                               for whole, part, n in m.uses[:80]))
    elif len(m.parts) > 1:
        rows.append("Teile: " + ", ".join(m.parts[:60]))
    rows.append("Masse im Modell: " + ("; ".join(label(d) for d in m.dims[:80]) or "keine"))
    if m.marks:
        rows.append("Weitere Angaben: " + ", ".join(dict.fromkeys(d.kind for d in m.marks)))
    return "\n".join(rows)
