# Produkte, Stufe 1: Teile aus dem ERP (25.12.2026)

**Auslöser.** Der Inhaber: «Ich dachte, was auf der Webseite dargestellt wird, wird im ERP definiert und nicht über Code.» Für den Preis stimmte das, für die Teile nicht. Sie kommen jetzt ganz aus dem ERP.

## Was gebaut ist
- Migration 291: `article_sales` mit Satz, «Passt zu», Übersetzungen; ein Regal (`teile-…`) trägt viele Artikel.
- Kachel «Verkauf» für ein Teil mit drei Bildfeldern und «Übersetzen» / «Übernehmen».
- `GET /api/v1/public/parts` und die Bilder dazu; Katalog, Kranservice und die Seite `/produkte/<name>-<nummer>` je Sprache.
- Anfrage mit Artikelnummer; Name und Preis schreibt der Server.
- Konfigurator: Trommelgrösse statt Ladung, Farbe als zweite Frage, Kranpreis «hängt ab von».

## Entscheide mit Abwägung
- **Browser liest das ERP, statt dass das Backend Seiten baut** (die Fachleute P2 hatten das Backend empfohlen). Grund: Cloud Run schläft (min 0), eine Seite käme erst nach dem Aufwachen. So steht der Rahmen sofort, und fällt das ERP aus, bleibt der feste Katalog. Preis dafür: kein eigener Treffer je Teil bei Google. Bei vier Teilen ist das die Katalogseite wert, bei fünfzig nicht mehr.
- **Übersetzungen einzeln übernehmen** statt automatisch: Die KI führt nie aus, und eine falsche Fachbezeichnung stünde öffentlich.
- **Farbe als Filter** statt fünf Bildreihen: eine Farbmatrix verschiebt nur den Abstand Rot minus Grün. Graues bleibt grau, auch bei Weiss. `hue-rotate` mit `brightness` löschte das Fahrgestell aus.
- **`firebase.json` überschrieb den Zwischenspeicher**: `**` setzte auch auf `/api/v1/public/**` `no-cache`. Jede Seite weckte so das Backend. Jetzt gelten dort 60 Sekunden im Browser und 5 Minuten im Hosting.

## Trommelgrenzen (Fachrecherche)
Belegt: Gewichte nach VRV Art. 67; Trommeln bei Stetter und Liebherr mit 6 bis 15 m³. Gerechnet: ein Vierachser mit 32 t lädt rund 7,2 bis 7,9 m³, trägt aber oft eine 9er-Trommel. Darum fragt die Seite nach der Trommel und nennt ganze Zahlen. Nicht belegt: ob die Nennfüllung auf dem Typenschild steht; die Seite behauptet es darum nicht.

## Geprüft
Labor-ERP mit eigener Datenbank, davor die gebaute Website mit den Weiterleitungen aus `firebase.json`: Teil anlegen, Katalog, Seite, zweites Bild, Sprachwechsel, Anfrage bis zur Nachricht im ERP, unbekannte Nummer, Breiten 320 bis 1920.
