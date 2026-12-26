# Produkte, Stufe 2: Direktkauf gebaut (26.12.2026)

Auftrag des Inhabers: die vier Grundlagen und danach der ganze Direktkauf. Akte U109, Migrationen 293 und 294. **Der Schalter steht auf Aus.**

## Was gebaut ist

1. **Artikel an der Position.** Ein falsches Stück lässt sich einer verkauften Position nicht mehr zuordnen.
2. **«Zurückgenommen» am Stück.** Ein verrechnetes Stück, das zurückkommt, ist wieder unseres: gut und frei, oder gesperrt. Garantie, Lagerwert und
   Verkaufszahl folgen daraus.
3. **Gescheiterte Kartenerstattung.** Scheitert sie nach der Buchung, hebt eine Gegenbuchung sie auf.
4. **«Versendet» als ein Knopf.** Stücke, Lieferschein, Rechnung und Mail in einem Schritt, an jedem bezahlten Auftrag ohne Schritte.
5. **Direktkauf.** Block «Bestellen» auf der Teileseite, Zahlfeld in derselben Spalte, Auftrag erst mit dem Geld, «Ihre Bestellung» mit Storno, Schalter
   mit Versandpreisen und Pause am Betreiber.

## Was dabei entschieden wurde

- **Bestellzettel statt Auftrag auf Vorrat.** Ein abgebrochener Kauf hinterlässt nichts, was jemand aufräumen muss. Der Zettel wird nach 30 Tagen geschwärzt.
- **Bezahlt heisst immer Auftrag.** Zahlen zwei gleichzeitig das letzte Stück, entstehen zwei Aufträge und eine rote Aufgabe «Kunden anrufen». Verworfen:
  automatisch erstatten (der Kunde will das Teil, oft gibt es in Tagen ein neues).
- **Der Server fragt selbst nach.** Die Meldung des Zahlungsdienstes, die Rückkehr des Kunden und der Takt führen auf dieselbe Stelle, genau einmal.
- **Name und Adresse kommen vom Zahlungsdienst** und stehen am Zettel. Verworfen: sie in die Person zu schreiben, denn die E-Mail ist nicht geprüft.
- **Die Rundung trägt der Versand.** Beim Abholen bleibt eine Abweichung von wenigen Rappen, sie liegt in der bestehenden Toleranz. Verworfen: eine
  Zeile «Rundung» auf dem Papier.
- **Erstattung nach Storno gibt ein Mensch frei.** Ein Klick, dafür fliesst nie von selbst Geld hinaus.
- **Sperrgut bis 200 cm.** Ob die Post 250 cm nimmt, war nicht zu belegen, darum die sichere Zahl.

## Geprüft

- 50 eigene Tests vom Knopf bis zur Mail «Unterwegs», mit nachgestelltem Zahlungsdienst: doppelte Meldung, zwei Käufer für das letzte Stück, fremdes Land,
  Storno, spätes Geld, falsches Stück am Scanner, Mails in vier Sprachen.
- Im Browser einmal ganz durchgespielt, mit echter Datenbank und nachgestellter Zahlung: einschalten, bestellen, bezahlen, versenden, «beglichen»; dazu Abholen und Storno.
- Gefunden und behoben: die Aufgabenliste stellte je Auftrag eine Abfrage mehr (jetzt gebündelt); am Handy verdeckte die Lasche am Rand die Beträge.

## Nicht geprüft

Eine echte Zahlung bei Stripe, TWINT, und ob die Post jedes Mass annimmt. Das gehört vor das Einschalten (`docs/konzept/produkte.md`, Kapitel 7).
