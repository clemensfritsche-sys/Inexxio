# Mail, Schritt 2 und 3: alle Mails an einem Ort (25.12.2026)

Auftrag des Inhabers (Änderungsakte U86): nur noch im ERP arbeiten, auch mit der persönlichen Adresse; auf einen Blick sehen, was
persönlich ist; Aussortiertes finden, ohne Müll zu erzeugen; Persönliches und Vertrauliches jederzeit wieder für alle öffnen können.

## Gebaut
- **Persönliches Postfach** je Person, von ihr selbst verbunden. Die Regel, wer eine Mail sieht, steht einmal (`mail_place`,
  `viewers.sees_message` ↔ `viewers.sql`).
- **Eine Mail, mehrere Orte**: `message_copies` statt `messages.gmail_id` · `thread_id` · `read_marked` (Migration 274; die alten
  Spalten fallen im Folge-Deploy).
- **Aufgabe, Antwort, Absender** folgen dem Kopf der Mail (wer im «An» steht, welche Adresse gefragt war).
- **«Für alle öffnen»**, **«Gehört nicht ins ERP»**, **«Übrige Mails»**, **«Original ansehen»**.

## Entscheide beim Bauen
- **Der Kopf entscheidet, nicht das Postfach**: sonst hinge die Sichtbarkeit davon ab, welches Postfach zuerst abgeholt wird. Nur eine
  Blindkopie kennt der Kopf nicht; kommt sie auch beim Haus an, wird die Mail nachträglich offen.
- **Es geht nur in eine Richtung von selbst**: persönlich → offen, nie zurück. Was einmal alle sahen, wird nicht still versteckt.
- **Was das ERP selbst schreibt, schreibt die Gesellschaft**: auch die Bestätigung einer Unterschrift, wenn die Mail mit dem Link
  persönlich hinausging.
- **Eine eigene Mail kommt aus dem Postfach herein, in dem sie unter «Gesendet» liegt**: sonst holte ein anderes sie ab, bevor das ERP seine eigene
  Sendung vermerkt hat, und sie stünde doppelt da.
- **Der Schlüssel einer Aufgabe folgt der Nachricht, nicht der Abwesenheit**: sonst endete eine genommene Aufgabe über Nacht.

## Die unabhängige Prüfung
Kein direktes Leck gefunden, aber Fehler, die behoben sind (je ein Test in `tests/test_mail_ein_ort.py`, jeder gegen seine Bug-Form
geprüft): «Senden als» ging still verloren · eine herausgenommene Mail kam durch das Postfach der Kollegin zurück, oder die Kollegin
bekam sie nie · die angezeigte Domain eines Links liess sich fälschen · zwei Läufe gleichzeitig konnten Geöffnetes wieder schliessen ·
eine Blindkopie stand allen Beteiligten da · ein Datenbankfehler übersprang eine Mail · Rückweg vor Migration 274 (`infra/README.md`).
Bewusst so gelassen: das Zeichen «Nur du und Mia» nennt Mia auch, wenn sie eine Blindkopie bekam – «Nur du» wäre falsch.

## Nicht gebaut
Eigenes Posteingangs-Modul, Farben je Postfach, Zähler für Ungelesenes, Sortieren durch die KI, Stellvertretung. Vor der zweiten
Person mit eigenem Postfach: Übernahme durch den Admin mit Grund, Übergabe beim Austritt, Personalreglement (`docs/backlog.md`).
