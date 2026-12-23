# Handy, Felder, Nummern, Website-Menü (23.12.2026)

**Auftrag des Inhabers:** nach sieben Artefakten alles umsetzen, was entschieden ist (Akte U56 bis U62).

## Gebaut
- **Der Kern der Wölbung** (`frontend/src/lib/wave.ts`, ohne React): Form, Ziehen, Umfärben, Fokus. ERP und Website lesen dieselbe Datei.
- **ERP-Hülle:** Liste links, «+» unten, eine Scrollfläche, kompakter Kopf, Kacheln in der Liste, Zurück schliesst die oberste Ebene.
- **Gesten:** Zeile zur Seite, Liste neu laden, Blatt schliessen, Bahn mit Ziel. Jede hat einen Weg ohne Ziehen.
- **Felder:** eine Regel für ERP, Konto, Anmeldung und Website; «leer» an einer Stelle bestimmt.
- **Nummern und IBAN:** in Gruppen gezeigt, ohne Abstände gespeichert und kopiert; die Suche nimmt beide Formen, auch am Server.
- **Website:** ein Körper mit rotem Fuss statt der Leiste, Menü «Hineingleiten», auch ohne JavaScript.

## Verworfen
Bilder blättern und Vorher-nachher per Wischen · ein Untermenü mit nur einer Karte · Abstände als echte Zeichen in Nummern
(sie kämen beim Kopieren mit).

## Nicht geprüft
Echte Geräte (iPhone, Android). Gemessen wurde in Chromium mit echten Berührungen bei 390, 360×640, quer und am PC.
Auf dem iPhone schliesst die Zurück-Geste das Menü der **Website** nicht (Safari kennt `CloseWatcher` nicht); dort schliessen
Kreuz, Griff und der dunkle Rand.
