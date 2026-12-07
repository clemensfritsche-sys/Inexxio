"""Erzeugt den Logo-Satz INEXXIO (F1) nach ../ – siehe README.md."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from logo import build, d_of
from shapely.ops import unary_union
from shapely import affinity

INK, RED, W = '#0A0A0B', '#E51A14', '#FFFFFF'
# Proportionen von F1 (Logo-Studie Oktober 2026), Einheit: Versalhoehe = 100
F = {"s": 22.5, "k": 0.85, "G": 13, "g": 13, "a": 20, "wN": 125, "wE": 100, "mid": 0.85, "gO": 12, "wO": 150, "ro": 40, "so": 23.6, "b": 11, "R": 22, "soft": 3.5}
ink, red, _, _ = build(dict(F))
x0, y0, x1, y1 = unary_union([ink, red]).bounds
ink = affinity.translate(ink, -x0, -y0); red = affinity.translate(red, -x0, -y0)
WW, WH = x1 - x0, y1 - y0
cap_top = -y0  # Oberkante der Buchstaben im Zeichen

# Symbol S1: das verschachtelte XX, buendig, kraeftiger gezeichnet
S = dict(F); S.update({'symext': 0, 's': 27, 'G': 16, 'soft': 2.5})
_, _, si, sr = build(S)
sx0, sy0, sx1, sy1 = unary_union([si, sr]).bounds

def f(v): return f'{v:.2f}'.rstrip('0').rstrip('.')

def head(w, h, title, px=None):
    pw = px or w
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w)} {f(h)}" '
            f'width="{f(pw)}" height="{f(h * pw / w)}"><title>{title}</title>')

def wordmark_paths(ic, rc, dx=0, dy=0, cls=''):
    return (f'<path fill="{ic}" fill-rule="evenodd" d="{d_of(ink, dx, dy)}"/>'
            f'<path fill="{rc}" d="{d_of(red, dx, dy)}"/>')

def horizontal(ic, rc):
    return head(WW, WH, 'INEXXIO', 460) + wordmark_paths(ic, rc) + '</svg>'

def square(ic, rc, frac=0.92):
    w, h = sx1 - sx0, sy1 - sy0; k = 100 * frac / max(w, h)
    dx, dy = (100 - w * k) / 2 - sx0 * k, (100 - h * k) / 2 - sy0 * k
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="512" height="512">'
            f'<title>INEXXIO</title><g transform="translate({f(dx)} {f(dy)}) scale({k:.4f})">'
            f'<path fill="{ic}" fill-rule="evenodd" d="{d_of(si)}"/><path fill="{rc}" d="{d_of(sr)}"/></g></svg>')

OUT = {
 'inexxio-horizontal-light.svg': horizontal(INK, RED),
 'inexxio-horizontal-dark.svg': horizontal(W, RED),
 'inexxio-horizontal-red.svg': horizontal(W, W),
 'inexxio-horizontal-mono.svg': horizontal(INK, INK),
 'inexxio-symbol-red.svg': square(RED, RED),
 'inexxio-symbol-on-red.svg': square(W, W),
 'inexxio-symbol-mono.svg': square(INK, INK),
}
OUTDIR = os.path.dirname(HERE)
for k, v in OUT.items():
    open(os.path.join(OUTDIR, k), 'w').write(v)
print(f'{len(OUT)} Dateien nach {OUTDIR} · Wortmarke {WW:.1f} x {WH:.1f}')
