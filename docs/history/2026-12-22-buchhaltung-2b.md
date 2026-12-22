# Buchhaltung 2b – Jede Bankzeile erklärt (22.12.2026)

**Ziel:** zu jeder Zeile der Bank steht, was sie ist. Erst dann lässt sich in 3a eine Bilanz rechnen, die stimmt.

## Gebaut
- `domain/bank_words` (rein): die 17 Wörter mit Richtung, Gebühr, Lohnlauf erkennen, Kaufpreis, fehlender Auszug.
- `services/bank_explain` (erklären, zurücknehmen, vorschlagen, abschliessen, Aufgaben) und `services/takeover`; Migration 253
  (`bank_explanations` · `takeovers`, nur anfügen; Beträge und Namen im Log geheim; Weg `private`; Geldereignisse `bank` · `takeover`).
- `journal.event`: die EINE Stelle für ein Geldereignis ohne Geldzeilen (vorher je eine im Lohn und bei den Anlagen).
- Oberfläche: `company-bank-line.tsx`, `company-takeover.tsx`; «Privat bezahlt» an der Zahlung eines Lieferanten.
- Soll C1–C7 in `tests/test_bankzeilen.py`; Invariante I40.

## Entschieden (vorgelegt mit dem Pull Request)
- **Ein Vorschlag, nie mehrere, und nie von selbst gebucht.** Betrag und Name genügen für einen Vorschlag, nicht für eine Buchung.
  Zwei offene Rechnungen über denselben Betrag: kein Vorschlag.
- **Die MWST wartet nicht auf die Bank.** Ihre Freigabe schliesst die Bücher auch mit offenen Bankzeilen; diese stehen dort als Hinweis. Später
  Erklärtes steht in der nächsten offenen Periode. Sonst hielte eine Gebühr von 15 Franken eine gesetzliche Frist auf.
- **Eröffnung:** keine eigene Buchung. Beginnt der erste Auszug nicht bei 0, bittet ein Satz um die früheren Auszüge.
- **Lohn:** in der Ansicht nie ein Name und kein Einzelbetrag, auch wenn die Bank je Person bucht – sobald der Lohnlauf erkannt ist.
- **Kauf des Betriebs nur im Meldeverfahren.** Mit MWST wäre es eine Lieferantenrechnung.
- **Eine Kartenzahlung in einer Auszahlung** lässt sich erst gegenbuchen, wenn die Bankzeile zurückgenommen ist.

## Grenzen
- Die Gebühr steht noch auf keinem Konto (821): Konten kommen mit 3a. In C4 geprüft ist der Betrag 15.97.
- Eine Bankzeile hat ein Wort. Wer in einem Betrag zwei Dinge bezahlt, erfasst die Zahlungen von Hand und verknüpft sie zusammen.
- Zahlt der Kartendienst mehr als eine Gebühr zurück (Anfechtung mit Strafgebühr), passt «Kartenauszahlung» nicht.
- Nicht geprüft: eine echte Datei der Bank, eine echte Auszahlung von Stripe.

Rollback-Punkt: `2a2a3e3e6311efd3ce932b745056858a2a8cb808`.
