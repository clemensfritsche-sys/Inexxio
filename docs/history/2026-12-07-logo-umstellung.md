# Logo-Umstellung – 07.12.2026

**Auftrag:** der neue Logo-Satz des Design Systems ersetzt den alten. Der Inhaber wählte je Fläche im
Artefakt «Logo-Umstellung INEXXIO – Übersicht» (gespeichert in `auswahl/logo`); dazu: Kopf der
Website (auch Handy und über dem Bild) etwas grösser, «in Richtung 30 px».

| Fläche | Vorher | Jetzt |
|---|---|---|
| Kopf Website (Desktop, Handy, über Foto) | gestapelt mit «ehemals HS Steiner» | Wortmarke, 30 px (über Foto weiss) |
| Mobil-Menü | gestapelt | Wortmarke, 30 px |
| Fuss Website | gestapelt, weiss | Wortmarke + Unterzeile + «ehemals HS Steiner», 56 px |
| Anmeldung (Rückkehr vom Link) | gestapelt, 40 px | Wortmarke, 28 px |
| E-Mail | Unterzeile links 176 px + «ehemals» rechts | Wortmarke mit Unterzeile, 200 px, ein Bild |
| Vorschaubild (OG) | gestapelt | Wortmarke mit Unterzeile, 60 px |
| Suchmaschinen (JSON-LD) | gestapelt PNG | Wortmarke PNG |
| Papiere | Wortmarke PNG 26 mm | Wortmarke mit Unterzeile, SVG 39 mm |

**Bau:** `website/src/components/Logo.astro` ersetzt `Lockup.astro` (zwei Zeichnungen `wordmark` ·
`ehemals`, Ton `light` · `dark`, Grösse nur `--logo-h`); Wächter `logo.test.mjs` (gegen seine
Bug-Form geprüft: ein zusätzliches `height:` im Kopf schlägt an). Mail: `/mail/unterzeile*.png`
(400 × 60, durchsichtig); die alten Mail-Bilder bleiben, gesendete Mails zeigen sie. Papier:
`backend/app/assets/logo-unterzeile.svg` eingebettet; «Auftragsbestätigung» (56 px) passt daneben
(gemessen: Wort endet 20 px vor dem Logo).

**Entfernt:** `stacked-*`, `symbol.svg`, `symbol-light/-dark`, `app-icon`, `hs-steiner-quelle.svg`
(liest niemand mehr), `Lockup.astro`, `inexxio-ehemals-hs-steiner*`, `backend/app/assets/logo.png`,
`img/inexxio-logo.png`. Der Generator erzeugt nur noch Wortmarke und Symbol.

**Geprüft:** Backend 1036 grün, Website- und Frontend-Wächter grün, Website-Build mit `check-site`,
Kopf/Fuss/Papier im Browser angesehen. Rückfallpunkt: `b7017d89`.
