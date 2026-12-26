# Auftrag an die zweite Runde «Produkte» (25.12.2026)

**Ziel:** Das Konzept `docs/konzept/produkte.md` auf Herz und Nieren prüfen: vereinfachen, zusammenlegen, robuster machen, jede Reibung entfernen.
Am Schluss soll der Kunde ein gutes Produkt auf dem einfachsten Weg bekommen. Auf Standards bauen, den innovativen Schritt trotzdem nicht auslassen.

**Drei Grundsätze des Inhabers, immer alle zusammen:** 1. Es funktioniert, extrem stabil, auch im Alltag und wenn etwas schiefgeht. 2. So einfach wie
möglich: weniger Teile, Schritte, Abhängigkeiten. 3. So günstig wie möglich, so teuer wie nötig. Zielkonflikte offen nennen.

**Neu entschieden vom Inhaber (25.12.2026), nicht mehr in Frage stellen:**
- Der Plan sind die **fünf Stufen** (Zeigen, Kaufen, Schild, Teile finden, Kanäle). Keine künstliche Grenze «acht Teile».
- Betreuen dürfen es **alle mit Zugriff aufs ERP**.
- **Rückgabe: 14 Tage, unbenutzte Lagerware.**
- Wann der Auftrag entsteht: «wie es gang und gäbe ist, wie es sich gehört», **die Fachleute entscheiden**.
- Was auf dem Schild steht: **die Fachleute entscheiden**, sehr langfristig gedacht (Jahrzehnte).
- Vorbilder für das Gefühl: Tesla (komplexes Produkt in wenigen Klicks), Porsche (stimmig, ruhig, hochwertig; muss nicht, kann).
  Texte, Bilder und Angaben so, wie es jemand macht, der versteht, wie dieser Kunde tickt.

**Lesen:** `docs/konzept/produkte.md`, die Papiere der ersten Runde, soweit dein Thema es braucht (`docs/history/2026-12-23-produkte-expertenrunde/`),
`docs/stand/<modul>.md`, `docs/aenderungsakte.md` ab U70 (viel ist seit dem 23.12. neu), Code. Im Zweifel gilt der Code.
Das klickbare Muster läuft auf http://localhost:4200/index.html#1 bis #16; `web.html#uebersicht|bereich|teil|bestellen|bestellt|heukran|fuersie|geraet|ersatzteil|konto|bildsprache|anfrage`
und `erp.html#artikel|bilder|demo|teileliste|stueck` gehen einzeln auf (demo = Auftrag). Playwright: `require('playwright')`, Chromium mit `--use-gl=swiftshader --enable-unsafe-swiftshader`.
Das ERP-Bild im Muster ist veraltet (das neue Kachel-Design kommt), das ist bekannt.

**Regeln:** Nur dein Papier schreiben, sonst nichts am Repo ändern, nichts committen, nichts an Produktion ändern. Eigene Skripte in
`<Arbeitsordner>/r2-<nummer>/`. Keine Angaben über den Inhaber, das Projekt oder Kunden in Suchanfragen.
Quellen mit Adresse und Abrufdatum. Unbelegtes heisst «Annahme». Nicht raten. Deutsch, Schweizer Schreibweise (kein ß), kurze Sätze, kein «·»,
kein «Fixpreis», keine «Werkstatt». **Höchstens 110 Zeilen.** Aufbau: 1 Urteil in fünf Sätzen | 2 Befunde, nach Gewicht | 3 Was wegfällt oder
zusammenfällt | 4 Konkreter Vorschlag (so genau, dass man ihn zeichnen und bauen kann) | 5 Was am Muster zu ändern ist (Station, vorher, nachher) |
6 Unsicher oder Annahme.
