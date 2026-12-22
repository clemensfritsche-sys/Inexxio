"""►► **Das amtliche Schema eCH-0217 2.0.0 als Prüfer** – die Dateien daneben sind die von ech.ch, unverändert. ◄◄

Ein kleiner Leser für das, was dieses Schema benutzt (Folge, Auswahl, Häufigkeit, Text mit Grenzen) – ohne Bibliothek, ohne
Netz. ``problems`` nennt jede Verletzung; was der Leser am Schema nicht kennt, ist ein Fehler, nie ein stilles «passt»."""

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

XS = "{http://www.w3.org/2001/XMLSchema}"
HERE = Path(__file__).parent
FACETS = {"minLength", "maxLength", "pattern", "enumeration", "minInclusive", "maxInclusive", "fractionDigits", "totalDigits",
          "whiteSpace"}
_ROOTS = [ET.parse(p).getroot() for p in sorted(HERE.glob("*.xsd"))]
TYPES = {f"{r.get('targetNamespace')}#{t.get('name')}": (r, t) for r in _ROOTS for t in r
         if t.tag in (f"{XS}simpleType", f"{XS}complexType")}
#: Welches Kürzel im Schema welchen Namensraum meint (in allen dreien gleich).
PREFIX = {p: ns for f in HERE.glob("*.xsd") for p, ns in re.findall(r'xmlns:([\w-]+)="([^"]+)"', f.read_text("utf-8"))}


def _base(kind: str, text: str) -> str | None:
    try:
        {"decimal": Decimal, "int": int, "nonNegativeInteger": int, "date": date.fromisoformat,
         "dateTime": lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")), "token": str, "string": str}[kind](text)
    except (ValueError, ArithmeticError):
        return f"«{text}» ist kein {kind}"
    return f"«{text}» ist kein token" if kind == "token" and text != " ".join(text.split()) else None


def _facet(name: str, limit: str, text: str) -> bool:
    if name == "pattern":
        return re.fullmatch(limit, text) is not None
    if name.endswith("Length"):
        return len(text) >= int(limit) if name == "minLength" else len(text) <= int(limit)
    if name.endswith("Inclusive"):
        return Decimal(text) >= Decimal(limit) if name == "minInclusive" else Decimal(text) <= Decimal(limit)
    if name == "fractionDigits":
        return len(text.partition(".")[2]) <= int(limit)
    return name != "totalDigits" or len(re.sub(r"\D", "", text)) <= int(limit)


def _simple(node, text: str) -> list[str]:
    [rule] = [c for c in node if c.tag == f"{XS}restriction"]
    out = _typed(rule.get("base"), text)
    facets = [(c.tag.removeprefix(XS), c.get("value")) for c in rule]
    assert {n for n, _ in facets} <= FACETS, facets
    allowed = [v for n, v in facets if n == "enumeration"]
    if not out and allowed and text not in allowed:
        out.append(f"«{text}» ist nicht erlaubt")
    return out + [f"«{text}» verletzt {n} {v}" for n, v in facets if not out and n != "enumeration" and not _facet(n, v, text)]


def _typed(name: str, text: str) -> list[str]:
    prefix, _, local = name.partition(":")
    if prefix == "xs":
        return [why] if (why := _base(local, text)) else []
    return _simple(TYPES[f"{PREFIX[prefix]}#{local}"][1], text)


def _element(decl, el, ns: str) -> list[str]:
    inner = [c for c in decl if c.tag in (f"{XS}simpleType", f"{XS}complexType")]
    if not inner and not decl.get("type").startswith("xs:"):
        prefix, _, local = decl.get("type").partition(":")
        ns, inner = PREFIX[prefix], [TYPES[f"{PREFIX[prefix]}#{local}"][1]]
    if inner and inner[0].tag == f"{XS}complexType":
        [seq] = [c for c in inner[0] if c.tag == f"{XS}sequence"]
        rest, out = _sequence(seq, list(el), ns)
        return [f"{el.tag.split('}')[1]}: {w}" for w in out + [f"{x.tag} steht falsch" for x in rest]]
    text = el.text or ""
    return [f"{el.tag.split('}')[1]}: {w}" for w in (_simple(inner[0], text) if inner else _typed(decl.get("type"), text))]


def _sequence(seq, rest: list, ns: str) -> tuple[list, list[str]]:
    out: list[str] = []
    for part in seq:
        if part.tag == f"{XS}choice":
            names = [f"{{{ns}}}{c.get('name')}" for c in part]
            if not rest or rest[0].tag not in names:
                out.append(f"eines von {names} fehlt")
                continue
            out += _element(part[names.index(rest[0].tag)], rest.pop(0), ns)
            continue
        assert part.tag == f"{XS}element", part.tag
        tag, low, high = f"{{{ns}}}{part.get('name')}", int(part.get("minOccurs", 1)), int(part.get("maxOccurs", 1))
        n = 0
        while rest and rest[0].tag == tag and n < high:
            out += _element(part, rest.pop(0), ns)
            n += 1
        if n < low:
            out.append(f"{part.get('name')} fehlt")
    return rest, out


def problems(raw: bytes) -> list[str]:
    """Warum diese Datei das Schema verletzt – leer heisst: sie besteht."""
    root, ns = ET.fromstring(raw), "http://www.ech.ch/xmlns/eCH-0217/2"
    [schema] = [r for r in _ROOTS if r.get("targetNamespace") == ns]
    [decl] = [c for c in schema if c.tag == f"{XS}element"]
    return _element(decl, root, ns) if root.tag == f"{{{ns}}}{decl.get('name')}" else [f"{root.tag} ist kein Anfang"]
