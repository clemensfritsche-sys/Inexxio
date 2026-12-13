# 13.12.2026 – Das echte Übergabe-Foto auf der Website, «AG» → «INEXXIO»

Entschieden vom Inhaber im Artefakt «Übergabe-Foto: wo es hinpasst» (Stellen 1–6).

## Was

- **Foto** `uebergabe-heiri-clemens` (Fotoliste): Heiri Steiner und Clemens Fritsche mit dem
  Geschenk zur Übergabe, **freigestellt** (Hintergrund und eine angeschnittene dritte Person
  entfernt, Licht leicht nachgezogen, Gesichter unverändert). Quelle: Handyfoto 864 × 1152 px.
- **Startseite** (`home/Handover`): das Foto in der Mitte der Collage, frei und an drei Seiten
  auslaufend; links Heiri, rechts Clemens als Fotos **davor**, ohne weissen Rand (Inhaber: «nicht
  wegrationalisieren», «Rand weg»). Das Funksender-Bild steht auf der Website nicht mehr.
- **«Über uns»** (#uebergabe): das Foto neben Heiris Zitat statt des Funksender-Bilds (zweispaltig,
  schmal untereinander).
- **Vorschaubild** `og/uebergabe.png` für «Über uns» (`make-assets.mjs --og`, neu: nur die
  Vorschaubilder). Name nicht `ueber-uns`: `check-site` liest «uns» auf fremdsprachigen Seiten als
  deutsches Wort.
- **Eine Regel** `.fade-out` (global.css) für eine freigestellte Figur, die unten und seitlich
  ausläuft – Startseite und «Über uns» teilen sie.
- **Fotoliste**: `clemens-heiri-quer` und `handschlag` gestrichen (nie verwendet, ihr Zweck ist
  erfüllt), mit ihren Übersetzungen. `uebergabe-funk` bleibt – es ist das Bild der Mail-Vorlage.
- **Mail-Streifen**: unverändert (Funksender) – das echte Foto passt nicht ins 4:1-Band mit Text.
- **«INEXXIO AG»**: die Website, die Rechtstexte und der Betreiber in Produktion sagten schon
  «INEXXIO GmbH». Kundensichtbar war «Inexxio AG» nur als **Name eines Passkeys**
  (`webauthn_rp_name`) → jetzt «INEXXIO» (Marke ohne Rechtsform, nicht ans ERP gekoppelt: eine
  Beschriftung, kein Rechtstext). Bestehende Passkeys behalten ihren gespeicherten Namen. Dazu der
  Betreiber einer leeren Datenbank (`sites.operator`), Platzhalter, Kommentare, README, Testdaten.

## Verworfen

- Das Foto im Mail-Streifen (Schrift läge über Heiris Gesicht).
- Das Paar statt Clemens' Einzelporträt in der Collage (erster Vorschlag – der Inhaber will beide
  Einzelfotos behalten).
- Den Passkey-Namen aus dem ERP lesen (Abfrage bei jeder Anlage für ein Wort, das sich nicht ändert).

## Offen

- Das Original des Fotos (≥ 2400 px): heute 864 px breit – in der Mitte der Collage und auf «Über
  uns» auf scharfen Bildschirmen etwas weich. Datei ersetzen, Freistellen wiederholen.
