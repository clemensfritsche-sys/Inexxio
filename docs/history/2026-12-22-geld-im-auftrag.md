# Geld im Auftrag: Analyse und Variante A (22.12.2026)

**Frage des Inhabers:** Gehört das Geld wirklich in den Auftrag? **Antwort der vier Experten:** ja, mit zwei Korrekturen vor dem
1.1.2027 (Änderungsakte U50).

## Gebaut
1. **Eine Zahlung für mehrere Rechnungen.** Vorher landete der ganze Betrag an einer Rechnung, die andere blieb offen und wäre gemahnt
   worden. Jetzt hält die Bankdatei an, wenn mehr kommt als offen ist, und eine Bankzeile verteilt sich auf mehrere Rechnungen.
2. **Eine Lieferantenrechnung für mehrere Aufträge.** Die Rechnung wird an einem Auftrag gebucht und bezahlt; jede Position kann zu
   einem anderen Auftrag gehören, auch nachträglich.

## Entschieden beim Bauen
- Genau der gedruckte Betrag gehört weiter zur Rechnung, auch wenn weniger offen ist (Kunde zahlt nach der Gutschrift den alten
  Zahlteil). Das hielt ein alter Test fest; die erste Fassung hätte es gebrochen.
- Keine Beträge je Rechnung zum Eintippen: der Reihe nach gefüllt, der Rest bleibt an der letzten. Das reicht und lässt keine Tippfehler zu.
- Mehrere zusammen nur in der Währung des Kontos.
- Buchhaltung und MWST ändern sich nicht: sie rechnen je Beleg, nicht je Auftrag.

## Nicht gebaut
Geldsicht je Kunde (erstes Quartal 2027), Sammelrechnung (Auslöser in `docs/backlog.md`).
