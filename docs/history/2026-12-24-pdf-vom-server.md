# Echtes PDF vom Server (24.12.2026)

**Anlass.** Eine Rechnung, am iPhone gespeichert, zerriss: zwei Seiten statt einer, der QR-Code abgeschnitten und nicht
lesbar. «Als PDF speichern» war der Druck des Browsers; Safari auf dem iPhone setzt eigene Ränder (rund 14 mm) und eine
eigene Fusszeile, die sich nicht abschalten lassen. Mit erzwungenen Rändern liess sich der Fehler nachstellen.

**Entscheid** (U85): Variante A. Damit fällt «kein PDF-Generator» aus `2026-10-25-zahlungsmodul-umbau.md`.

**Verworfen**
- Druckstil fürs iPhone anpassen: die Ränder bestimmt Apple, und die QR-Norm verbietet, den Zahlteil zu verkleinern (46 × 46 mm).
- WeasyPrint 70: die Beträge lagen übereinander, die AGB brauchten 34 s.
- Playwright im Dienst: unnötig, der Aufruf `--print-to-pdf` genügt.
- Das PDF ablegen: eine zweite Datei je Papier, die mit jeder Unterschrift veraltet. Das HTML bleibt der Beleg.

**Gelernt**
- `--blink-settings=scriptEnabled=false` verhindert das PDF, und Chromium endet trotzdem mit 0. Skripte sperrt darum eine
  Richtlinie im Papier, und geprüft wird die Datei, nie der Rückgabewert.
- Der Aufruf im Debian-Paket ist ein Shell-Skript: bei Zeitüberschreitung muss die ganze Prozessgruppe enden.
- Ohne die Schrift Liberation Sans im Image setzte Chromium den Zahlteil in einer breiteren Ersatzschrift («WährungBetrag»); die
  QR-Norm erlaubt nur Arial, Helvetica, Frutiger und Liberation Sans. Der Build prüft, dass sie da ist.
- Befunde der unabhängigen Prüfung, alle behoben: ☐ und ☒ des Lohnausweises waren im PDF nicht zu unterscheiden (Schrift
  DejaVu fehlte) · eine abgelegte fremde HTML-Datei bekam den Knopf und scheiterte, jetzt gibt es ein PDF nur für Papiere aus
  der Vorlage (`paper_pdf.is_paper`), und die Sperre steht vor allem Inhalt · der Merker fasste weniger als alle Rechtstexte ·
  Hosting ersetzte `no-store` durch `no-cache` (`firebase.json`) · der Klick wechselte die Seite, jetzt ist er ein Download.
- Je PDF blieben zwei beendete Chromium-Prozesse liegen, weil uvicorn als Prozess 1 fremde Kinder nicht wegräumt; nach
  Tausenden wäre kein Prozess mehr gestartet. Darum `tini` als Startprozess (gemessen: danach keiner mehr).
- Solange ein PDF entsteht, darf die Anfrage keine Verbindung zur Datenbank halten (10 je Instanz).

**Gemessen** im Container (python:3.12-slim, Chromium 156, 1 Kern, ohne Netz): Rechnung 0,57 s, Schlussrechnung 0,61 s, AGB
(9 Seiten) 0,66 s; Spitze 221 bis 236 MB neben dem Dienst. Das Image wird unkomprimiert rund 200 MB grösser. Darum 2 GiB je Dienst.

**Geprüft**: jede Papierart hat so viele A4-Seiten wie Blätter; QR-Codes maschinell gelesen, 46 mm breit, de und fr; sieben
Abrufe zugleich: fünf fertig in 0,5 bis 2,3 s, zwei sofort abgewiesen, das ERP antwortete währenddessen in 6 bis 85 ms.
Nicht geprüft: ein echtes iPhone.
