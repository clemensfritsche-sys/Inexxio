# Die KI liest, wer schreibt (28.12.2026)

**Auslöser:** Der Abgleich legte «noreply» als Person an. Der Inhaber wollte, dass die KI jede Nachricht darauf prüft, wer schreibt,
und gleich Vorschläge macht (Name, Telefon, Firma, Adresse; nie das Geburtsdatum).

**Beurteilt von drei Seiten** (CRM, Sicherheit und Datenschutz, Architektur). Alle drei rieten zu einem Knopf statt zu einer
Automatik; der Inhaber entschied «lieber automatisch». Gebaut ist darum die Automatik mit den Bedingungen der Sicherheitsprüfung:
keine Werkzeuge, fester Datensatz, nur Wörtliches, nur Leeres, bestätigter Absender bei Personen, die es schon gab, bestehende Firma
nur mit derselben Domain, Sicht wie die Mail, keine eigene Aufgabe.

**Bewusst anders als empfohlen:** Persönliche Mails werden mitgelesen (der Auslöser war eine), ihre Vorschläge sehen nur ihre Personen.
Wer übernimmt, macht die Angaben für alle sichtbar.

**Verworfen:** ein Hinweis auf eine abweichende Angabe («neue Nummer») – er lädt zum Rückruf-Betrug ein; eine Notiz aus der Mail;
die UID (sie würde einer bestehenden Firma eingetragen).

**Dazu:** `new_address` an der Person (Firma und Geschäftsadresse in einem Schritt); eine «noreply»-Adresse, die einmal ein PDF
schickte, bringt ihre Werbung nicht mehr herein.

**Offen vor der Produktion:** ein Satz in der Datenschutzerklärung (Ziffer 4), in allen Sprachen, vom Inhaber freigegeben.
