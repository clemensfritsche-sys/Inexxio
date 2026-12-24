# 24.12.2026 – Anmeldung, vertrauliche Dateien, Rückfragen beim Geld, Grenzen

Vier Pakete nach den Entscheiden des Inhabers, gleichzeitig gebaut, je einzeln gegengeprüft, dann zusammengeführt.
Der Stand steht in `docs/stand/`; hier nur, was entschieden wurde.

**Entscheide des Inhabers**
- Lieferantenrechnung mit einem anderen Konto als bisher: rot warnen, nicht sperren.
- Nach jeder Zusage und Unterschrift über den Link geht eine Bestätigung an die hinterlegte Adresse.
- Die Unterschrift unter der Lohnzahlung gilt nur für genau diese Zahlungen und dieses Konto.
- Rolle und Kontonummer bestehender Datensätze ändert ein Mensch, nie ein Vorschlag der KI.
- Anmeldung: Admin 7 Tage, übrige 90 Tage, dazu «Überall abmelden».
- Austritt: der Zugang endet von selbst, erst wenn der letzte Tag ganz vorbei ist. Das weicht bewusst von
  «automatisch geschieht nichts» ab, weil der Mensch den Austritt erfasst hat.
- Wer als erster Admin hinterlegt ist, wird es nur noch von selbst, solange es keinen Admin gibt.
- Kollegen sehen Geburtsdatum, Adresse und Telefon weiterhin; der Web-Zugriff der KI bleibt, wie er ist.

**Beim Bauen entschieden**
- Eine Anmeldung endet um Mitternacht, nie mitten am Tag – das schont angefangene Arbeit.
- Vertrauliche Dateien haben eine Adresse, die 8 bis 16 Stunden gilt; offene behalten ihre feste.
- Über der Gesamtgrenze wird eine Formular-Anfrage gespeichert und zur Prüfung gezeigt, nie abgewiesen.
- Automatische Mails zählt die Datenbank je Adresse als Prüfsumme (`auto_mails`), der Takt räumt sie nach einem Tag weg.

**Migrationen:** 267 (`sessions_since`), 268 (Wissen ohne erledigte Vorschläge), 269 (`auto_mails`).
