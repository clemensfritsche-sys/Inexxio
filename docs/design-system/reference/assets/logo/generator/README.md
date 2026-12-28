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

- `make_taglines.py` – dieselben Logos **je Sprache** (`…-light-fr` · `-en` · `-it`): liest das deutsche SVG und setzt die
  Unterzeile und «ehemals» neu (Inter aus dem Repo, Grösse, Laufweite und Lage am Original gemessen); schreibt auch die Kopien
  für Website und Papiere. Braucht `pip install fonttools brotli`, danach `make-assets.mjs` (Vorschaubilder) und `--mail`
  (Briefkopf), die neuen Dateinamen stehen in `mail_layout.HEAD`.

**Kopien** (nach einer Änderung nachziehen, dann `website/`: `node scripts/export-erp.mjs` und
`node scripts/make-assets.mjs` für die PNG):

| Kopie | Quelle |
|---|---|
| `website/public/logo/inexxio-horizontal-light.svg` · `-dark.svg` | `inexxio-horizontal-light.svg` · `-dark.svg` |
| `website/public/logo/inexxio-horizontal-tagline-ehemals-light[-<Sprache>].svg` | dieselbe Datei |
| `frontend/public/brand/inexxio-horizontal-light.svg` (Anmeldung) | `export-erp.mjs` aus `website/public/logo/` |
| `website/public/favicon.svg`, `frontend/src/app/icon.svg` | `inexxio-symbol-red.svg` |
| `website/src/assets/brand/schriftzug-fuss.svg` | `inexxio-horizontal-light.svg`, Ink → `#1E1F21`, ohne Titel und Masse |
| `backend/app/assets/logo-unterzeile.svg` (Papiere) | `inexxio-horizontal-tagline-light.svg` |
| `backend/app/assets/logo-unterzeile-<Sprache>.svg` (Papiere) | `…-tagline-light-<Sprache>.svg`, rechtsbündig in der deutschen Breite – `make_taglines.py` |
| `frontend/public/mail/logos-<Sprache>-<Prüfsumme>.png` (dreifach, in der Mail 254 × 65) | weisses Schild in der Schräge des Zeichens: `inexxio-horizontal-light` (24 px), Strich, «ehemals» über HS Steiner aus `inexxio-horizontal-tagline-ehemals-light` (viewBox `329.6 211.6 702.2 80.1`, 12 px), darunter die Tätigkeiten aus dem Titel von `inexxio-horizontal-tagline-light[-<Sprache>]` – `make-assets.mjs --mail` |
| `frontend/public/mail/uebergabe-<Nummer>-<Sprache>.png` (dreifach, in der Mail 250 × 50) | Foto `uebergabe-funk.jpg` in der Schräge des Zeichens, rotes Ende mit Doppelpfeil, Titel aus `inquiry.letter.promo` – ebenso |
| `frontend/public/mail/briefkopf-*` · `uebergabe-1…4-*` · `kopf*.png` · `ehemals.png` · `logo*.png` · `unterzeile-*` · `ehemals-*` · `nachfolge.jpg` | nicht mehr in Gebrauch – bleiben liegen, weil gesendete Mails sie zeigen |

Ändert sich das Seitenverhältnis: nichts in `Logo.astro` (es liest den viewBox), `Footer.astro`
(Masse und Anschnitt des Schriftzugs), `mailHead()` in `make-assets.mjs`.
