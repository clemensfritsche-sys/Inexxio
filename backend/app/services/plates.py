"""►►► **Etikett und Schilder eines Stücks** (Produkte, Stufe 3). ◄◄◄

Ein Blatt in wahrer Grösse, zum Drucken oder als PDF für die Gravur. Auf allen steht derselbe QR (``pieces.tag_url``), darunter
Nummer und sechs Zeichen von Hand lesbar: ist der QR zerkratzt, hilft das Feld auf der Geräteseite.

- **Ein Typenschild trägt nur, was in der Mappe steht** (``plate_problem``): Baujahr, Tragfähigkeit, Eigengewicht. Fehlt etwas,
  gibt es kein Schild, nie ein Schild mit einer Lücke oder einer Annahme.
- **Als Hersteller treten wir nur bei dem auf, was wir gebaut haben.** Ein fremdes Gerät bekommt «Betreut durch», ohne
  Baujahr, Typ und CE; sein altes Typenschild bleibt dran.
"""

from __future__ import annotations

import html
from decimal import Decimal
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from ..domain import conformity as dk
from ..domain import piece as dp
from ..domain.errors import Conflict, NotFound
from ..models import Piece
from . import articles, conformity, legal, objects, pieces, qrbill, record_labels, sites


class Plate(NamedTuple):
    name: str
    use: str
    width: int
    height: int
    #: Die Seite des QR in mm, mit seinem weissen Rand.
    code: int


PLATES = {
    "machine": Plate("Typenschild Maschine", "Eine Maschine, die wir gebaut haben. Edelstahl, graviert.", 120, 80, 41),
    "gripper": Plate("Typenschild Greifer", "Greifer und Lastaufnahmemittel, die wir gebaut haben. Edelstahl, graviert.", 90, 50, 33),
    "component": Plate("Bauteil", "Was einzeln getauscht wird: Motor, Getriebe, Steuerung. Folie, neben das Schild des Herstellers.", 50, 25, 21),
    "service": Plate("Betreut durch uns", "Fremde und bestehende Geräte. Das alte Typenschild bleibt dran.", 70, 40, 30),
}
_OURS = ("machine", "gripper")


def _data(db: Session, found: Piece) -> dict[str, Any]:
    entry = conformity.entries_of(db, found).get("data")
    return entry.value if entry is not None and entry.confirmed else {}


def plate_problem(db: Session, found: Piece, kind: str) -> Optional[str]:
    """Warum es dieses Schild (noch) nicht gibt – ``None``: es geht."""
    if kind not in _OURS:
        return None
    if found.origin != dp.MADE:
        return "Ein Typenschild setzt nur, wer das Gerät gebaut hat. Für ein fremdes Gerät gibt es «Betreut durch uns»."
    data = _data(db, found)
    if not data:
        return "Es fehlen die Angaben der Maschine in der Mappe (Baujahr, Tragfähigkeit)."
    if kind == "gripper" and not (data.get("mass_kg") and data.get("capacity_kg")):
        return "Es fehlen Eigengewicht oder Tragfähigkeit in der Mappe."
    return None


def _code(db: Session, found: Piece) -> str:
    # Die Domain bleibt klein geschrieben: Android vergleicht sie buchstabengenau. Nummer und Zeichen sind eigene Teile, so
    # bleibt der Code gleich klein wie ganz in Grossbuchstaben.
    number = objects.obj_nr(found.object_id)
    host, _, code = pieces.tag_url(found).partition(number)
    return qrbill.plain_svg(host, number, code, error="q")


def _mark(found: Piece) -> str:
    return f"{objects.obj_nr(found.object_id)} / {found.tag_code}"


#: Das CE-Zeichen aus zwei Kreisen, wie die Verordnung (EG) 765/2008 es zeichnet.
_CE = ('<svg viewBox="0 0 28 20" role="img" aria-label="CE"><path d="M11.5 1.5H10a8.5 8.5 0 0 0 0 17h1.5M26.5 1.5H25a8.5 8.5 0 0 0 0 17h1.5'
       'M17 10h8" fill="none" stroke="#000" stroke-width="3"/></svg>')
_FONT = "font-family:Inter,Arial,sans-serif;color:#000"


def _page(title: str, width: int, height: int, css: str, body: str) -> str:
    return (f'<!DOCTYPE html><html lang="de-CH"><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>'
            f'@page{{size:{width}mm {height}mm;margin:0}}html,body{{margin:0;padding:0}}'
            f'body{{width:{width}mm;height:{height}mm;box-sizing:border-box;overflow:hidden;{_FONT}}}{css}</style></head><body>{body}</body></html>')


def label_html(db: Session, found: Piece) -> str:
    """►► **Das Etikett eines Stücks** – 62 × 29 mm: derselbe QR wie auf dem Schild. Im ERP öffnet er das Stück. ◄◄"""
    nr = objects.obj_nr(found.object_id)
    name = record_labels.labels(db, [found.object_id]).get(found.object_id)
    lot = f"Los {found.lot}" if found.lot else ""
    css = ("body{display:flex;align-items:center;gap:2mm;padding:1.5mm}.q{width:26mm;height:26mm;flex:none}.t{min-width:0;flex:1}"
           ".n{font-weight:700;font-size:13pt;line-height:1.1;font-variant-numeric:tabular-nums;white-space:nowrap}"
           ".m{font-size:7.5pt;line-height:1.2;margin-top:1mm;overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}")
    return _page(nr, 62, 29, css, (
        f'<div class="q">{_code(db, found)}</div><div class="t"><div class="n">{html.escape(nr)}</div><div class="m">{found.tag_code}</div>'
        f'<div class="m">{html.escape(name.name if name else "")}</div><div class="m">{html.escape(lot)}</div></div>'))


def _facts(db: Session, found: Piece, kind: str) -> list[tuple[str, str]]:
    data = _data(db, found)
    out = [("Bezeichnung", data["product"]), ("Typ", objects.version_nr(found.article_object_id, found.version_n)),
           ("Serien-Nr.", objects.obj_nr(found.object_id)), ("Baujahr", str(data["year"]))]
    if data.get("mass_kg"):
        out.append(("Eigengewicht", f"{dk.plain(Decimal(data['mass_kg']))} kg"))
    if data.get("capacity_kg"):
        out.append(("Tragfähigkeit", f"{dk.plain(Decimal(data['capacity_kg']))} kg"))
    return out


_BIG = ("body{display:flex;gap:3mm;justify-content:space-between}.l{flex:1;min-width:0;display:flex;flex-direction:column}.r{flex:none}"
        ".f{font-weight:700;letter-spacing:.02em}.a{line-height:1.25}.d{margin-top:auto;display:grid;grid-template-columns:auto 1fr;align-items:baseline}"
        ".d b{overflow-wrap:anywhere;line-height:1.15}.n{font-weight:700;white-space:nowrap;font-variant-numeric:tabular-nums}.ce svg{display:block}")
#: Je Schild die Schrift in mm: Firma, Anschrift, Angaben, Tragfähigkeit, Nummer.
_TYPE = {"machine": (6, 2.5, 3.2, 5, 3.4), "gripper": (4, 2, 2.4, 3.6, 2.7)}


def _own(db: Session, found: Piece, kind: str) -> str:
    """Das Typenschild: links, was das Gesetz verlangt, rechts der Weg zu Anleitung und Teilen."""
    plate, (firm, small, line, load, mark) = PLATES[kind], _TYPE[kind]
    us = legal.values_of(sites.by_object_id(db, found.company_object_id))
    site = sites.website_url().split("//")[-1]
    data = _data(db, found)
    css = (f"{_BIG}body{{padding:{4 if kind == 'machine' else 2.5}mm}}.f{{font-size:{firm}mm}}.a,.s{{font-size:{small}mm}}.d{{font-size:{line}mm;"
           f"gap:{line * .35:.2f}mm 2mm}}.d .load{{font-size:{load}mm}}.n{{font-size:{mark}mm}}.r{{width:{plate.code}mm}}.q{{width:{plate.code}mm;"
           f"height:{plate.code}mm}}.s{{line-height:1.3;margin-top:.8mm}}.ce svg{{height:{'7' if kind == 'machine' else '5'}mm;margin-top:1mm}}")
    rows = "".join(f'<span>{html.escape(k)}</span><b{" class=load" if k == "Tragfähigkeit" else ""}>{html.escape(v)}</b>'
                   for k, v in _facts(db, found, kind))
    seat = ", ".join(x for x in (us["strasse"], f"{us['plz']} {us['ort']}".strip(), "Schweiz") if x)
    ce = f'<div class="ce">{_CE}</div>' if data.get("eu") else ""
    return _page(f"{plate.name} {objects.obj_nr(found.object_id)}", plate.width, plate.height, css, (
        f'<div class="l"><div class="f">{html.escape(us["firma"])}</div><div class="a">{html.escape(seat)}<br>'
        f'{html.escape(site)} | {html.escape(us["email"])}</div><div class="d">{rows}</div></div>'
        f'<div class="r"><div class="q">{_code(db, found)}</div><div class="n">{_mark(found)}</div>'
        f'<div class="s">Anleitung | Notice | Istruzioni | Manual<br>Tel. {html.escape(us["telefon"])}</div>{ce}</div>'))


def _small(db: Session, found: Piece, kind: str) -> str:
    """Bauteil und Betreuung: Name bzw. «Betreut durch», Nummer, Zeichen, QR."""
    plate = PLATES[kind]
    us = legal.values_of(sites.by_object_id(db, found.company_object_id))
    head = articles.name_of(db, articles.get(db, found.article_object_id)) if kind == "component" else f"Betreut durch {us['firma']}"
    size = 2.4 if kind == "component" else 3.4
    css = (f"body{{display:flex;align-items:center;gap:1.5mm;padding:{(plate.height - plate.code) / 2}mm}}.q{{width:{plate.code}mm;height:{plate.code}mm;flex:none}}"
           f".t{{min-width:0;font-size:{size}mm;line-height:1.25}}.h{{font-weight:700;overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}}"
           ".n{font-weight:700;font-variant-numeric:tabular-nums;margin-top:1mm}")
    tel = f"<div>Tel. {html.escape(us['telefon'])}</div>" if kind == "service" else ""
    return _page(f"{plate.name} {objects.obj_nr(found.object_id)}", plate.width, plate.height, css, (
        f'<div class="q">{_code(db, found)}</div><div class="t"><div class="h">{html.escape(head)}</div>'
        f'<div class="n">{objects.obj_nr(found.object_id)}<br>{found.tag_code}</div>{tel}</div>'))


def plate_html(db: Session, found: Piece, kind: str) -> str:
    """►► **Ein Schild in wahrer Grösse** ◄◄ – oder der Satz, was noch fehlt."""
    if kind not in PLATES:
        raise NotFound("Dieses Schild gibt es nicht.")
    why = plate_problem(db, found, kind)
    if why is not None:
        raise Conflict(why)
    return _own(db, found, kind) if kind in _OURS else _small(db, found, kind)
