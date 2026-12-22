# Dokumente: Abstürze und Prüfung der Ablage (22.12.2026)

**Anlass:** Der Server in Produktion fiel seit dem 18.12. rund 25-mal ganz aus («Uncaught signal 11»), dazu zweimal «Speicher voll».

## Ursache (nachgestellt)
Jede Kachel holte ein Vorschaubild, das der Server bei jedem Abruf neu zeichnete, bis zu 40 zugleich. PDFium verträgt das nicht:
zwölf zugleich zerstörten in allen fünf Läufen etwas (dreimal Absturz, zweimal nur 57 bzw. 25 von 240 richtig), einzeln nie. Eine
Sperre allein hätte den Speicher nicht gelöst: 36 Scans über 40 Fäden brauchten 1127 MB, in EINEM Faden 90 MB, im eigenen Prozess 50 MB.

## Gebaut
- `services/pdf` ist die eine Stelle für PDFium: ein kleiner Prozess je Frage, einer zur Zeit, mit Zeit- und Speichergrenze. Stirbt er,
  zählt der Takt einen Fehlschlag; der Dienst lebt.
- Keine Vorschaubilder mehr. Ein Dokument zu öffnen lädt kein PDF mehr auf den Server; die Seitenzahl kommt aus dem gelesenen Text.
- Was etwas anlegt (`POST`), schickt der Browser nie von selbst zweimal; er sagt, dass man nachsehen soll. Ausnahme: der Wisch mit Schlüssel.
- Migration 259: Seiten, die deswegen als nicht lesbar oder leer galten, liest der Takt neu. Originale waren nie betroffen.

## Entschieden (Änderungsakte U51)
Kein fremdes Dokumentensystem, kein eigener Vorschau-Dienst, kein Umbau. Es folgt als zweite Runde (`docs/backlog.md`): Liste statt Kacheln,
Schloss am Datei-Link, Löschen ganz, lange Scans mit wenig Speicher, «Öffnen» am Handy, Index für die Suche, verwaiste Dateien.
