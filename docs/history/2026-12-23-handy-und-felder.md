# Handy, Felder, Nummern, Website-Menü (23.12.2026)

**Auftrag des Inhabers:** nach sieben Artefakten alles umsetzen, was entschieden ist (Akte U56 bis U62).

## Gebaut
- **Der Kern der Wölbung** (`frontend/src/lib/wave.ts`, ohne React): Form, Ziehen, Umfärben, Fokus. ERP und Website lesen dieselbe Datei.
- **ERP-Hülle:** Liste links, «+» unten, eine Scrollfläche, kompakter Kopf, Kacheln in der Liste, Zurück schliesst die oberste Ebene.
- **Gesten:** Zeile zur Seite, Liste neu laden, Blatt schliessen, Bahn mit Ziel. Jede hat einen Weg ohne Ziehen.
- **Felder:** eine Regel für ERP, Konto, Anmeldung und Website; «leer» an einer Stelle bestimmt.
- **Nummern und IBAN:** in Gruppen gezeigt, ohne Abstände gespeichert und kopiert; die Suche nimmt beide Formen, auch am Server.
- **Website:** ein Körper mit rotem Fuss statt der Leiste, Menü «Hineingleiten», auch ohne JavaScript.

## Nach der Prüfung (Code und Bedienung)
- **«Zurück», ✕ oder ein Tipp in die Liste verwarf eine angefangene Anlage ohne Frage.** Jetzt fragt eine Stelle (`erp/page.leave`).
- Der Griff der Liste nahm der Bahn und «Kommen» die Berührung weg: er fängt ruhend nur noch, wo man ihn sieht.
- Die Sprungleiste läuft mit (`lib/use-follow`), gewählt ist überall schwarz, kleine Zeichen haben am Handy 44 px, graue Schrift ist dunkler.
- Drehen des Handys schloss das «+» samt Aufnahme; die Suche «10 000» fand nichts: beides behoben.

## Verworfen
Bilder blättern und Vorher-nachher per Wischen · ein Untermenü mit nur einer Karte · Abstände als echte Zeichen in Nummern
(sie kämen beim Kopieren mit).

## Nicht geprüft
Echte Geräte (iPhone, Android). Gemessen wurde in Chromium mit echten Berührungen bei 390, 360×640, quer und am PC.
Auf dem iPhone schliesst die Zurück-Geste das Menü der **Website** nicht (Safari kennt `CloseWatcher` nicht); dort schliessen
Kreuz, Griff und der dunkle Rand.

## Zweite Runde (Akte U65), nach dem Test des Inhabers
- **Ruckeln:** der Körper stand auf 52 % der Fensterhöhe; änderte die Adresszeile die Höhe, wurde er neu gesetzt. Jetzt `52svh` im Stylesheet.
- **«+» der Website** war ein eigener, älterer Knopf und bei der ersten Runde übersehen; jetzt `lib/wave.hump`.
- **Liste im ERP** offen statt in Kacheln; Zahl am Symbol, Haus-Zeichen und Etiketten des Normalfalls fielen weg.
- **Verworfen:** ein Körper unten mit Liste und «+» (Empfehlung, vom Inhaber nicht gewählt) · «Zurück» öffnet die Liste.
- **Nicht geprüft:** die Zurück-Geste und die Adresszeile auf echten Geräten – der Browser im Test hat beides nicht.
