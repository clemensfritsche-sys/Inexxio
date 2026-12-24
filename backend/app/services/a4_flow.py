"""►►► **Tabellen auf A4, über so viele Seiten, wie es braucht** – die Papiere des Lohns (Abrechnung, Lohnausweis, Quellensteuer,
Jahreslisten). ◄◄◄

Dieselbe Vorlage wie jedes Papier (``services/a4``: Kopf, Anschrift, Fakten, Fuss). Ein Beleg des Verkaufs passt auf eine Seite;
eine Liste mit zehn Personen nicht. Darum hier **gerechnet, nicht geschätzt** – jede Zeile mit den Breiten der Schrift
(``a4._lines``), wie die Seiten eines Rechtstexts:

* **Spalten** (``widths``): was nicht umbricht (Beträge, Daten), ist so breit wie sein breitester Wert; der Rest gehört dem Text.
  Reicht die Seite nicht, wird die Schrift kleiner (``_size``) – nie wird eine Spalte abgeschnitten.
* **Seiten** (``render``): eine Zeile wird nie geteilt, der Kopf der Tabelle steht auf jeder Seite, eine Überschrift nie allein
  unten. Von den Fassungen (``FITS``: Schrift und Luft) gilt die luftigste mit den wenigsten Seiten.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

from . import a4

#: Schriftgrösse und Luft über und unter jeder Zeile, von luftig bis eng.
FITS = ((13, 9), (12.5, 6.5), (12, 5), (11.5, 3))


@dataclass
class Col:
    """Eine Spalte: der Kopf (``\\n`` bricht um), rechtsbündig, und ob ihr Text umbrechen darf (``wrap``) – sonst ist sie so breit
    wie ihr breitester Wert."""
    head: str
    right: bool = False
    wrap: bool = False


@dataclass
class Row:
    """Eine Zeile: je Spalte der Text oder (Text, klein darunter)."""
    cells: list[str | tuple[str, str]]
    strong: bool = False


@dataclass
class Table:
    """Eine Tabelle, die über Seiten läuft: der Kopf steht auf jeder Seite, eine Zeile wird nie geteilt. ``size``: höchstens so gross."""
    cols: list[Col]
    rows: list[Row]
    size: float = 13
    gap: int = 12


@dataclass
class Block:
    """Ein Absatz, der beisammen bleibt – fertiges HTML und seine Höhe (px); ``keep``: nicht ohne das Nächste unten auf der Seite."""
    html: str
    height: float
    keep: bool = False


def paragraph(text: str, *, size: float = 12, weight: int = 400, before: float = 12, after: float = 0, color: str = "--fg-1",
              keep: bool = False, html: str = "") -> Block:
    """Ein Absatz aus Text (maskiert); ``html`` = derselbe Text mit Auszeichnung, ``text`` misst ihn dann (``\\n`` bricht um)."""
    lines = text.split("\n")
    body = html or "<br>".join(escape(x) for x in lines)
    return Block(f'<div style="margin:{before}px 0 {after}px;font-size:{size}px;font-weight:{weight};color:var({color})">{body}</div>',
                 before + after + sum(a4._lines(x, size, weight, a4._TEXT_W) for x in lines) * size * 1.45, keep)


_DIGIT = 0.65             # Ziffern gleich breit (``tabular-nums``), im Browser gemessen


def _cell_width(text: str, size: float, weight: int) -> float:
    digits = sum(ch.isdigit() for ch in text)
    return digits * _DIGIT * size + a4._width("".join(ch for ch in text if not ch.isdigit()), size, weight)


def _rows(text: str, size: float, weight: int, room: float) -> int:
    """Wie viele Zeilen ein Text in seiner Spalte braucht – in einer schmalen Spalte bricht der Browser auch nach einem Bindestrich."""
    return a4._lines(text.replace("-", "- "), size, weight, room)


def widths(t: Table, size: float) -> list[float]:
    """►► **Wie breit jede Spalte ist** (ohne den Abstand) ◄◄ – was nicht umbricht, so breit wie sein breitester Wert; der Rest gehört
    zu gleichen Teilen den Spalten, die umbrechen. Reicht er dort nicht, ist die Schrift zu gross (``_size``)."""
    fixed = []
    for i, c in enumerate(t.cols):
        need = [a4._width(h, min(size, 10.5), 600) for h in c.head.split("\n")]
        for r in t.rows:
            cell, w = r.cells[i], 600 if r.strong else 400
            text, sub = cell if isinstance(cell, tuple) else (cell, "")
            need += [_cell_width(text, size, w)] * (not c.wrap) + [_cell_width(sub, size * .9, 400)] * (not c.wrap)
        fixed.append(max(need) + 1)
    left = a4._TEXT_W - t.gap * (len(t.cols) - 1) - sum(fixed)
    grow = [i for i, c in enumerate(t.cols) if c.wrap] or [0]
    return [w + (left / len(grow) if i in grow else 0) for i, w in enumerate(fixed)]


def _least(t: Table, i: int, size: float) -> float:
    """So breit ist eine Spalte mit Text mindestens: ein paar Wörter, und was klein darunter steht (Nummer, Datum) in einer Zeile."""
    if not t.cols[i].wrap:
        return 0
    subs = [r.cells[i][1] for r in t.rows if isinstance(r.cells[i], tuple)]
    return max([7.5 * size, *(w for x in subs if (w := a4._width(x, size * .9, 400)) < 14 * size)])


def _size(t: Table, size: float) -> float:
    """Die Schriftgrösse, in der alles nebeneinander steht: ab ``size`` kleiner, bis keine Spalte schmaler ist als ihr Inhalt."""
    size = min(size, t.size)
    while size > 7:
        w = widths(t, size)
        if all(x >= _least(t, i, size) for i, x in enumerate(w)):
            break
        size -= 0.25
    return size


def _table_parts(t: Table, size: float, pad: float) -> tuple[str, float, list[tuple[str, float]], str]:
    """Anfang der Tabelle mit Kopf, dessen Höhe, je Zeile HTML und Höhe, Ende."""
    size = _size(t, size)
    room = widths(t, size)
    last = len(t.cols) - 1
    cols = "".join(f'<col style="width:{w + (t.gap if i < last else 0):.1f}px">' for i, w in enumerate(room))
    head = min(size, 10.5)
    th = "".join(f'<th class="lbl{" r" if c.right else ""}" style="font-size:{head}px;padding-right:{0 if i == last else t.gap}px">'
                 f'{"<br>".join(escape(h) for h in c.head.split(chr(10)))}</th>' for i, c in enumerate(t.cols))
    top = f'<table class="pos fit" style="font-size:{size}px"><colgroup>{cols}</colgroup><thead><tr>{th}</tr></thead><tbody>'
    rows = []
    for r in t.rows:
        tds, high, w = [], 1.0, 600 if r.strong else 400
        for i, (c, cell) in enumerate(zip(t.cols, r.cells)):
            text, sub = cell if isinstance(cell, tuple) else (cell, "")
            n = _rows(text, size, w, room[i]) if c.wrap else 1
            m = (_rows(sub, size * .9, 400, room[i]) if c.wrap else 1) if sub else 0
            high = max(high, n + m * .9)
            tds.append(f'<td class="{"r " if c.right else ""}{"t" if c.wrap else "num"}" style="padding:{pad}px '
                       f'{0 if i == last else t.gap}px {pad}px 0">{escape(text)}'
                       + (f'<div class="sub">{escape(sub)}</div>' if sub else "") + "</td>")
        style = ' style="font-weight:600"' if r.strong else ""
        rows.append((f'<tr{style}>{"".join(tds)}</tr>', high * size * 1.45 + 2 * pad + 1))
    return top, max(c.head.count("\n") + 1 for c in t.cols) * head * 1.25 + 5, rows, "</tbody></table>"


#: Bis hierher darf der Inhalt einer Seite reichen (px ab Oberkante des Blatts): darunter stehen nur Abstand und Fusszeile.
_END = 1008
_TOP = 185           # wo der Inhalt einer Folgeseite beginnt (unter Kopf und Linie)
_GAP = 28            # Abstand unter Anschrift und Fakten


def _pages(doc: a4.Doc, flow: list[Table | Block], size: float, pad: float) -> list[str]:
    """Tabellen und Absätze auf Seiten verteilt – je Seite ihr HTML."""
    room = a4._fact_room(doc)
    facts = sum(6 + 18.2 * a4._lines(b, 12.5, 400, room) for _, b in doc.facts)
    y = a4._HEAD_TOP + max(sum(1 for x in doc.to if x) * 21, facts) + _GAP
    pages = [""]
    parts = [*flow, *([_sum_block(doc)] if doc.total else [])]
    for i, p in enumerate(parts):
        if isinstance(p, Block):
            after = parts[i + 1] if p.keep and i + 1 < len(parts) else None
            need = p.height + (_first_height(after, size, pad) if after is not None else 0)
            if y + need > _END and pages[-1]:
                pages.append("")
                y = _TOP
            pages[-1] += p.html
            y += p.height
            continue
        top, head, rows, end = _table_parts(p, size, pad)
        open_ = False
        for row, high in rows or [("", 0.0)]:
            if y + high + (0 if open_ else head) > _END and (open_ or pages[-1]):
                pages[-1] += end if open_ else ""
                pages.append("")
                y, open_ = _TOP, False
            if not open_:
                pages[-1] += top
                y, open_ = y + head, True
            pages[-1] += row
            y += high
        pages[-1] += end
    return pages


def _first_height(p: Table | Block, size: float, pad: float) -> float:
    """Was vom Nächsten mindestens dabei stehen muss: ein Absatz ganz, eine Tabelle mit Kopf und erster Zeile."""
    if isinstance(p, Block):
        return p.height
    _, head, rows, _ = _table_parts(p, size, pad)
    return head + (rows[0][1] if rows else 0)


def _sum_block(doc: a4.Doc) -> Block:
    return Block(a4._sums(doc), 4 + 12 + (len(doc.sums) + len(doc.received)) * 24.85 + 37.25)


def render(doc: a4.Doc, flow: list[Table | Block], *, fits: tuple[tuple[float, float], ...] = FITS) -> str:
    """►►► **Ein Papier aus Tabellen auf A4-Seiten** ◄◄◄ – «Seite x von n» stimmt mit dem Druck überein: gerechnet wie die Seiten eines
    Rechtstexts. Kopf, Anschrift, Fakten und Summen kommen aus ``doc``; jede Folgeseite trägt denselben Kopf und den Namen."""
    pages = min((_pages(doc, flow, size, pad) for size, pad in fits), key=len)
    meta = f"{a4.NR_MARK}{escape(doc.day)}" if doc.numbered else a4._nr_day(doc.number, doc.day)
    of = len(pages)
    out = [a4._first_page(doc, of, body=f'<div style="margin-top:{_GAP}px">{pages[0]}</div>')]
    for i, html in enumerate(pages[1:], 2):
        name = a4.SEP + escape(doc.to[0]) if doc.to else ""
        out.append(f'<section class="sheet">{a4._head(doc.word, meta + name)}<div style="margin-top:{_GAP}px">{html}</div>'
                   f'{a4._foot(doc.sender, i, of)}</section>')
    return a4._html(f"{doc.word} {doc.number}".strip(), "".join(out))
