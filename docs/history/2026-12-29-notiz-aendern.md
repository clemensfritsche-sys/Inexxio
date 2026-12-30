# Eine Notiz aus einem Vorschlag lässt sich vor dem Ablegen ändern (U125, 29.12.2026)

**Befund.** Am Datensatz hatte die Karte einer Notiz nur «Ablegen»; aus dem Gespräch öffnete dieselbe Notiz schon in der
Eingabe. Seit 23.12.2026 bewusst «ein Klick», aber ohne Entscheid des Inhabers und gegen U52 («ganz sieht und ändern kann»).

**Varianten.** A: Text auf der Karte ändern · **B: öffnet wie eine Mail (gewählt)** · C: zusätzlicher Knopf «Bearbeiten».

**Gebaut.**
- `handgriff.opens` und `lib/proposal`: jede Nachricht ist `draft`. `run` weist weiterhin nur ab, was hinausgeht (E-Mail).
- Eine Eingabe an jedem Datensatz (`communication/record-composer` = `composer` mit `record`, nur intern); `note-line` ist weg.
  Neu dort: Betreff, «Jemanden fragen», Erinnerung, Schloss, drei Sekunden zum Zurückholen. Getipptes bleibt beim Wegklicken.
- Intern und Notiz öffnen dort, wo der Vorschlag steht; Mail und Anruf an einer beteiligten Person.
- `POST /erp/messages?proposal=`: Nachricht und «erledigt» in einer Transaktion. Vorher zwei Aufrufe, eine Doppelung war möglich.
- Ein neuer Entwurf ersetzt keinen selbst getippten Text mehr, auch nicht bei «Senden» an einem Dokument: ein Satz sagt es.

**Angesehen** (Handy und Computer, nachgestellt): zwei Notizen nacheinander an einer Person, ohne die drei Sekunden abzuwarten;
Artikel und Firma; angefangener eigener Text.
