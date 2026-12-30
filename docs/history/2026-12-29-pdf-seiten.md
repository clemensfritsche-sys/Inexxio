# Ein PDF aus der Mail: alle Seiten, richtiger Name (29.12.2026, U124)

**Anlass.** Der Inhaber öffnete den Link einer Mail: der Knopf hiess «scan.pdf», und er sah nur eine Seite. Der Browser des iPhones
zeigt ein eingebettetes PDF nur mit der ersten Seite.

**Gebaut.** PDF.js 6.5.438 (eigene Auslieferung unter `/vendor`, wie OpenCV) zeichnet alle Seiten untereinander; die Datei heisst auf
dieser Seite nach dem Dokument. Es gilt auch für schon verschickte Links. Im ERP nur am Handy und Tablet.

**Verworfen.** Bilder der Seiten vom Server (mehr Last, ein zweiter Weg) · nur den Knopf grösser machen (ein Klick mehr bleibt) ·
der Name in der Adresse (landet im Verlauf des Browsers und in Protokollen; jetzt eine Marke).

**Von drei Prüfern gefunden und behoben.** Jede angeschaute Scan-Seite hielt rund 26 MB (`page.cleanup`) · ein Fehler des alten PDF traf
das neue (`key`) · eine kaputte Seite nahm alle mit · eine fehlende Datei zeigte still die Antwort des Servers · das Vorladen wirkte
in der Spalte des ERP nicht (`root`) · der interne Name eines Rechtstexts stand in der Antwort.

**Geprüft.** Im Browser mit der Sicherheitsregel aus `firebase.json`, Handy und Computer: Scan, 25 Seiten, Plan im Querformat, JPEG 2000,
kaputt, Kennwort, abgelaufene Adresse, zwei Dokumente. **Nicht geprüft:** ein echtes iPhone.
