# 24.12.2026 – Der Kern: Rundum-Prüfung und Pakete

**Auftrag des Inhabers:** Website und ERP im Kern anschauen (Aufbau, Datenbank, Sprachen, Verknüpfungen, Tempo, Codemüll, Doku,
Kosten), aus verschiedenen Blickwinkeln. Sechs prüften unabhängig, zwei versuchten die Befunde zu widerlegen.

**Ergebnis:** Das Fundament passt und bleibt (ein Backend, eine PostgreSQL, statische Oberflächen). Fast kein Codemüll. Zu tun
waren kleine Dinge an den Rändern.

## Paket 1
- **Papiere in HTML öffnen sich wieder, ohne Skripte.** Seit dem Morgen wurden sie heruntergeladen: die Seite `/agb` und die
  Lohnabrechnung im Konto waren leer. `firebase.json` hat für abgelegte Dateien eine eigene Richtlinie, weil Hosting die des
  Dienstes ersetzt. Im Browser geprüft: AGB und PDF im Rahmen, Bild als SVG, kein Skript läuft.
- **Kurze Wartezeiten.** Speicher rund 10 Sekunden (vorher 121), Stripe rund 30 (vorher 242): solange hielt die Handlung die
  Sperre der Gesellschaft, und Hosting bricht nach 60 ab.
- **Produktion startet von Hand** (`workflow_dispatch`, nur `main`). Der Merge allein rollt nichts aus. Grund: das Repository soll
  privat werden, und die Pflicht-Freigabe eines Environments gibt es bei GitHub Free, Pro und Team nur öffentlich.

## Verworfen
Dauernd laufende Instanz (rund CHF 16 im Monat; der Takt hält den Dienst meist warm), grössere Datenbank, JIT ausschalten (gibt
es bei Cloud SQL laut Google nicht) · Zukauf beim Lohn · Umbau der Doku · Papiere als Download statt als Seite.
