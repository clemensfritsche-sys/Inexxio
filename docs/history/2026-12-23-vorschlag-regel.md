# 23.12.2026 – Vorschläge, die hängen bleiben (U54)

**Auslöser.** Auf Produktion standen eine neue Firma und eine neue Person nach zwei Vorschlägen unverbunden da, und ein
Dokument-Vorschlag mit einer Excel-Datei blieb hängen: die KI konnte sie nicht lesen, «Freigeben» war gesperrt, am Handy ohne Grund.

**Ursachen.**
- Der Text der Werkzeuge sagte «Braucht er einen Datensatz, den es noch nicht gibt: lass das Feld weg» – die KI machte aus Firma
  und Person zwei Vorschläge, obwohl die Maske beides kann.
- Eine Handlung mit Datei wurde nie geprobt; ein falscher Wert galt als «unvollständig» und landete beim Menschen.
- Ein Vorschlag an einer Nummer, die es nicht gibt, stand nirgends.
- «Diese Datei gibt es schon» führte zum Dokument, der Vorschlag blieb offen. ✕ sagte nicht, was es tut.

**Gebaut.** Eine Regel im Backend (`handgriff._wrong`): trägt das abgewiesene Feld einen Wert, ist er falsch, und es entsteht
kein Vorschlag. Dazu der Probelauf mit Datei, derselbe Vorschlag nur einmal, das Werkzeug `vorschlaege`, die Auswege in der Oberfläche
und `domain/file_text` (nur Standardbibliothek). Keine Migration, keine laufenden Kosten.

**STEP.** Gelesen wird, was als Text darin steht: Teil, Stückliste mit Anzahl, Masse und Toleranzen. Die Form (Hüllmass, Gewicht)
nicht: ohne CAD-Kern wäre sie geraten, und das ERP zeigt das Modell ohnehin in 3D.

**Geprüft.** Zwölf Fälle im Browser (Computer und 390 px) gegen einen ganzen Dienst. Dabei gefunden und behoben: der Entwurf stürzte
bei einem Vorschlag ohne Datei ab (`files[0].name`), das Feld hiess für die KI `files` statt `file`.

**Unabhängige Prüfung.** Zehn Befunde, alle behoben und mit Test: beschädigte ZIP-Dateien brachen das Gespräch ab, kleine
bösartige Dateien banden den Dienst für Minuten, Text mit NUL liess sich nicht ablegen, leere Zellen verloren ihren Platz (Haben
stand im Soll), LibreOffice klebte Werte zusammen, DXF verlor lange Texte und Toleranzen, ein ZIP oder eine CSV aus Windows blieb
unerkannt, ein veralteter Vorschlag kam bei der Wiederholung veraltet zurück, und mehrere Abweisungen nannten ihr Feld nicht.

**Verworfen.** Eine Bibliothek für Office (openpyxl, python-docx): mehr Abhängigkeiten für Text, den 200 Zeilen lesen. HEIC: braucht
Maschinencode im Dienst – genau das liess ihn im Dezember abstürzen (PDFium). «Von Hand erledigt» in «Nicht mehr nötig» aufgehen
lassen: dann stünde Erledigtes als weggelegt im Log, und die Zählung aus U52 stimmte nicht.
