"""Setzt die Unterzeile und «ehemals HS Steiner» je Sprache – siehe README.md.

Das deutsche Logo ist gegeben und bleibt unverändert: aus ihm kommen Wortmarke, Striche und das Zeichen «HS Steiner», aus
Inter (der Schrift im Repo) die Wörter – gemessen am Original: Schnitt 600, 33 Einheiten, 0.51 Abstand, ohne Unterschneidung.
"""
import re
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).resolve().parent
LOGOS, REPO = HERE.parent, HERE.parents[5]
PAPERS, WEBSITE = REPO / "backend/app/assets", REPO / "website/public/logo"
FONT = PAPERS / "fonts/inter-latin-wght-normal.woff2"

#: Je Sprache die drei Wörter der Unterzeile und «ehemals» (Glossar: ``website/src/i18n/README.md``).
WORDS = {
    "fr": (("Grues", "Véhicules", "Service"), "anciennement"),
    "en": (("Cranes", "Vehicles", "Service"), "formerly"),
    "it": (("Gru", "Veicoli", "Servizio"), "già"),
}
#: Masse des deutschen Originals (Einheiten seines viewBox).
K = 1.653                                   # Schrift → Zeichnung
SIZE, TRACK = 33 * K, .51 * K
LEFT, BASELINES = 684.05, (43.26, 104.76, 166.26)
WIDTH, HEIGHT = 1098.1, 167                 # das deutsche Logo mit Unterzeile
FORMER = {"x": 4, "baseline": 271.99, "gap": 66.0, "height": 293.4}
INK = "#0A0A0B"

font = instantiateVariableFont(TTFont(FONT), {"wght": 600})
glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
SCALE = SIZE / font["head"].unitsPerEm


def line(word: str, left: float, baseline: float) -> tuple[str, float]:
    """Ein Wort in Versalien, dessen erste Kante bei ``left`` steht – Pfad und rechte Kante."""
    out, edge, x = [], left, None
    for char in word.upper():
        glyph = glyphs[cmap[ord(char)]]
        box = BoundsPen(glyphs)
        glyph.draw(box)
        x = left - box.bounds[0] * SCALE if x is None else x
        pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        glyph.draw(TransformPen(pen, (SCALE, 0, 0, -SCALE, x, baseline)))
        out.append(pen.getCommands())
        edge = x + box.bounds[2] * SCALE
        x += glyph.width * SCALE + TRACK
    return f'<path fill="{INK}" d="{"".join(out)}"/>', edge


def head(title: str, width: float, height: float, x: float = 0) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x:g} 0 {width:g} {height:g}" width="{460 * width / WIDTH:.4g}" '
            f'height="{460 * height / WIDTH:.6g}"><title>{title}</title>')


def source() -> tuple[str, str]:
    """Aus dem deutschen Logo: Wortmarke mit Trennstrich, und die Zeichnung «HS Steiner»."""
    svg = (LOGOS / "inexxio-horizontal-tagline-ehemals-light.svg").read_text(encoding="utf-8")
    mark = re.search(r"</title>(<path.*?</path><path.*?</path><rect.*?</rect>)", svg).group(1)
    return mark, re.findall(r' d="([^"]*)"', svg)[-1]


def main() -> None:
    mark, steiner = source()
    for lang, (words, former) in WORDS.items():
        lines = [line(w, LEFT, y) for w, y in zip(words, BASELINES)]
        width = round(max(edge for _, edge in lines) + .2, 1)
        title, body = "INEXXIO – " + " | ".join(words), mark + "".join(path for path, _ in lines)
        (LOGOS / f"inexxio-horizontal-tagline-light-{lang}.svg").write_text(head(title, width, HEIGHT) + body + "</svg>")
        # Auf dem Papier steht das Logo rechts und immer 39 mm breit: gleich breit wie das deutsche, rechtsbündig.
        (PAPERS / f"logo-unterzeile-{lang}.svg").write_text(
            head(title, WIDTH, HEIGHT, round(width - WIDTH, 1)) + body + "</svg>")
        path, edge = line(former, FORMER["x"], FORMER["baseline"])
        # «HS Steiner» wie im Original: gleiche Grösse und Höhe, gleicher Abstand nach dem Wort davor.
        k = K * .82745
        shift = edge + FORMER["gap"] - k * 112.3
        end = shift + k * 624.1
        full = round(max(width, end + .2), 1)
        body += (f'<rect x="0" y="187" width="{full:g}" height="4" fill="{INK}"/>{path}'
                 f'<path fill="{INK}" transform="matrix({k:.5f} 0 0 {k:.5f} {shift:.2f} -89.56)" d="{steiner}"/>')
        for folder in (LOGOS, WEBSITE):
            (folder / f"inexxio-horizontal-tagline-ehemals-light-{lang}.svg").write_text(
                head(f"{title} – {former} HS Steiner", full, FORMER["height"]) + body + "</svg>")
        print(lang, f"Unterzeile {width}, mit «{former}» {full}, untere Zeile bis {end:.1f}")


if __name__ == "__main__":
    main()
