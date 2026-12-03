# 03.12.2026 – Kopf der Website am iPhone: Logo 300 px breit

**Befund (Inhaber, iPhone, angemeldet):** rechts im Kopf war das Telefon abgeschnitten, das Menü
gar nicht mehr erreichbar.

**Grundursache:** das Logo (`Lockup`) bekam seine Breite nur indirekt – `height` + `aspect-ratio`,
darin ein SVG mit `width: 100%` und ohne eigene Masse. Im Kopf ist es ein Flex-Element
(`.hd__home`, `inline-flex`). Chromium rechnet die Breite aus dem Seitenverhältnis (76 px); WebKit
(Safari – und jeder Browser auf dem iPhone) nimmt für die Mindestbreite die Standardgrösse eines
SVG ohne Masse: **300 px**. Konto, Telefon und Menü rutschten um ~220 px nach rechts. Gemessen mit
WebKit von Playwright (iPhone 13): `.hd__home` 300 px vorher, 76 px nachher – wie in Chromium.
Das ERP trägt denselben Kopf (exportiert), dort galt dasselbe.

**Lösung, kein Umweg:** das Logo hat Höhe **und** Breite ausdrücklich: `--lk-h` setzt die Höhe,
`width: calc(var(--lk-h) * var(--lk-ratio))`, das Verhältnis kommt aus dem viewBox des Logos
(`Lockup.astro`). Jeder Ort (Kopf, Mobil-Menü, Fuss) setzt nur noch `--lk-h`. Wächter
`website/scripts/lockup.test.mjs` (gegengeprüft: schlägt bei der alten Form an).

**Nicht verändert:** das Menüblatt. In headless WebKit scheint die Seite durch das Blatt (95 %
deckend), weil dort kein `backdrop-filter` gezeichnet wird; am echten iPhone ist der Weichzeichner
aktiv – ein Test-Artefakt, kein Fehler.

**Warum es nicht früher auffiel:** alle Prüfungen mit Browser liefen in Chromium. Für Darstellung am
iPhone gehört künftig ein Blick mit WebKit dazu (Playwright `webkit`, im Container mit
`install-deps webkit`).
