# Logo-Generator

Erzeugt die Wortmarke und das Symbol in `../` aus einer Konstruktion (Logo v5 «F1», Oktober 2026).
Nie eine Logo-Datei von Hand ändern – Parameter hier anpassen und neu erzeugen.

```bash
pip install shapely
python3 make_logos.py          # schreibt ../inexxio-horizontal-*.svg, ../inexxio-symbol-*.svg
```

- `logo.py` – die Konstruktion: Pfeil-E, Chevron-X, verschachteltes zweites X, roter Schwung,
  überall derselbe Abstand zwischen parallelen Strichen. Einheit: Versalhöhe = 100.
- `make_logos.py` – Proportionen von F1 (`F`), Symbol (kräftiger, bündig), alle Farbvarianten.

Die Fassungen **mit Unterzeile** (`inexxio-horizontal-tagline-*`, `…-tagline-ehemals-*`) kommen aus
dem Artefakt «INEXXIO Design System» (Gruppe «Logos») und liegen unverändert in `../`.

**Kopien** (nach einer Änderung nachziehen, dann `website/`: `node scripts/export-erp.mjs` und
`node scripts/make-assets.mjs` für die PNG):

| Kopie | Quelle |
|---|---|
| `website/public/logo/inexxio-horizontal-light.svg` · `-dark.svg` | `inexxio-horizontal-light.svg` · `-dark.svg` |
| `website/public/logo/inexxio-horizontal-tagline-ehemals-light.svg` | dieselbe Datei |
| `frontend/public/brand/inexxio-horizontal-light.svg` (Anmeldung) | `export-erp.mjs` aus `website/public/logo/` |
| `website/public/favicon.svg`, `frontend/src/app/icon.svg` | `inexxio-symbol-red.svg` |
| `website/src/assets/brand/schriftzug-fuss.svg` | `inexxio-horizontal-light.svg`, Ink → `#1E1F21`, ohne Titel und Masse |
| `backend/app/assets/logo-unterzeile.svg` (Papiere) | `inexxio-horizontal-tagline-light.svg` |
| `frontend/public/mail/unterzeile-<Prüfsumme>.png` · `-dark.png` (394 × 60, in der Mail 197 × 30) | `inexxio-horizontal-tagline-light` · `-dark`, durchsichtig, die helle mit hellem Rand – `make-assets.mjs --mail` |
| `frontend/public/mail/ehemals-<Prüfsumme>.png` · `-dark.png` (400 × 36, in der Mail 200 × 18) | untere Zeile von `inexxio-horizontal-tagline-ehemals-light` · `-dark` (viewBox `0 200 1040 93.4`) – ebenso |
| `frontend/public/mail/uebergabe-<Nummer>-<Sprache>.jpg` (1200 × 400) | Foto `uebergabe-funk.jpg` mit Stichwort und Titel aus `inquiry.letter.promo` – ebenso |
| `frontend/public/mail/kopf*.png` · `ehemals.png` · `logo*.png` · `unterzeile-43474396*` · `nachfolge.jpg` | nicht mehr in Gebrauch – bleiben liegen, weil gesendete Mails sie zeigen |

Ändert sich das Seitenverhältnis: nichts in `Logo.astro` (es liest den viewBox), `Footer.astro`
(Masse und Anschnitt des Schriftzugs), `mail_layout.LOGO_W/LOGO_H`.
