# Buchhaltung und Rechnungswesen: Pakete 1 bis 3 (24.12.2026)

**Anlass.** Der Inhaber verlangte dieselbe Rundum-Prüfung wie bei Zeiterfassung und Lohn: Recht, Rechnen, Geld herein,
Geld hinaus, Technik, Bedienung, mit Gegenprüfung. Ergebnis: 200 zufällige Firmenjahre stimmten mit einer unabhängigen
Rechnung auf den Rappen überein, ausser der Vorsteuer auf Spesen (Ziffer 405). Der Rest waren Ränder: 23 Punkte, gebaut in
drei Strängen.

## Gebaut
- **Geld herein:** eine ganz gutgeschriebene Anzahlung zählt nicht mehr; Doppelzahlung ist eine Aufgabe; Halt ohne Anschrift,
  MWST-Nummer oder IBAN; Kartenerstattung nie doppelt; Geld nach dem Ausbuchen; «Nicht mahnen bis» (Migration 265);
  **«Rechnung ersetzen»**; «Ihre Referenz» im Dialog jeder Rechnung.
- **Geld hinaus und Bank:** Belege vor dem 1.1.2027 ohne MWST (`vat_return.LIABLE_FROM`); «Zurückgekommen»; Bankvorschläge
  mit Namensvergleich; ein fester Schlüssel je Buchung (`camt.numbered`); Zeichen im QR-Code; Ansicht «Ausgaben» gebündelt.
- **Bücher, MWST, Abschluss:** Umbuchen mit Vorschau; Aufgabe «MWST bezahlen»; Rückfrage vor der Jahresrechnung, die Karte
  der KI nennt sie; Jahresrechnung nur auf Papier unterschrieben; Umsatzabstimmung ohne Fehlalarm.

## Expertenrunde «falsche Anschrift auf der Rechnung»
Zwei Runden, einstimmig. Verworfen: Anschrift auf der gestellten Rechnung ändern (ein ausgestelltes Papier ist eingefroren);
Gutschrift und danach neue Rechnung von Hand (zwei Mails, bezahltes Geld erscheint als Guthaben, eine Anzahlung geht
verloren). Gewählt: ein Handgriff, eine Buchung, eine Mail; Positionen, Preise, Steuer und Kurs bleiben. Preis, Menge oder
eine andere Firma sind keine Korrektur der Anschrift: dafür Gutschrift bzw. Storno und ein neuer Auftrag.
Ohne IBAN hält jede Rechnung mit offenem Rest an: sonst fehlte dem Kunden der Zahlteil, und es fiele erst beim Mahnen auf.

## Was die unabhängige Prüfung fand (vor dem Zusammenführen behoben)
- Zwei überlappende Auszüge in einer Datei buchten dieselbe Zahlung doppelt: durch die eigene Korrektur neu entstanden. Der
  Schlüssel hängt seither nur an der Buchung selbst, nie an Datei oder Reihenfolge.
- «MWST bezahlen» verschwand nicht, wenn die ESTV Schuld und Guthaben verrechnete.
- Nach «Ersetzen» liess sich eine Überzahlung nicht mehr behalten; Quittung vor 2027 mit MWST; Rechnung an Privat ohne Ort;
  Gutschrift an den falschen Empfänger.

## Nicht gebaut
Steuersatz Thurgau (Steuerfuss 2027 unbekannt; nötig für den ersten Abschluss Anfang 2028). Eine gebrochene Prüfsumme der
Bücher meldet sich erst mit dem nächsten abgeschlossenen Monat (`docs/backlog.md`).

**Rollback:** `develop` vor dieser Runde `0a4314b8`.
