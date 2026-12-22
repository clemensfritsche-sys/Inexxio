# Buchhaltung 2a – Der Kontoauszug vollständig (22.12.2026)

**Ziel:** jede Zeile der Bank steht im ERP, und der Stand stimmt auf den Rappen. Erst darauf lässt sich in 2b jede Zeile erklären.

## Gebaut
- `domain/bank` (rein): Auszug camt.053 mit Ständen, Seiten, Sammelbuchungen, Stornos; geht er nicht auf, wird er abgewiesen.
- `services/bank`, Migration 252 (`bank_accounts` · `bank_statements` · `bank_lines`, die letzten zwei nur anfügen), `routers/bank` (nur Admin).
- `services/bank_file`: dieselbe Handlung «Bankdatei einlesen» übernimmt den Auszug und bucht die zugeordneten Zahlungen.
- Oberfläche: Teil «Bank» im Abschnitt «Geld» (Konten, Stand, Lücken, Zeilen je Monat); die Vorschau zeigt den Auszug.
- Soll B1–B10 in `tests/test_bankauszug.py`, Testdateien gegen das amtliche Schema (`tests/iso20022`); Invariante I39.

## Entschieden (vorgelegt mit dem Pull Request)
- **Kasse (103), Kartengeld (105) und Kreditkarte (216) kommen mit 2b.** Sie haben keinen Bankauszug; ohne Buchungen wären es leere Hüllen.
- **Das Konto mit der IBAN der Gesellschaft legt niemand an** – es entsteht mit dem ersten Auszug. Weitere (z. B. EUR) fügt der Admin hinzu.
- **Eine Lücke hält nicht an**, sie steht als Satz da: der fehlende Auszug lässt sich nachreichen. Tage ohne Bewegung sind keine Lücke.
- **Was nicht zu den früheren Zeilen passt, wird abgewiesen.** Die Zeilen sind nur anfügbar; eine doppelte bliebe für immer.
  Ausweg: das Konto entfernen und die Auszüge neu einlesen.
- **Ein Storno der Bank** wird gemeldet, nie von selbst gegengebucht.

## Gefundener Fehler (seit E3, behoben)
Fehlte die Referenz der Bank (`AcctSvcrRef`), galt `NtryRef` als Schlüssel einer Zahlung. Bei Sammelgutschriften steht dort die QR-IBAN,
jeden Tag dieselbe: die Zahlung des zweiten Tages hätte als «schon erfasst» gegolten. Jetzt eine Prüfsumme aus Tag, Betrag, Referenz und Zahler.
Praktisch betroffen war nichts: laut Handbuch liefern Schweizer Banken die Referenz immer, und es wurde noch keine Bankdatei eingelesen.

## Noch nicht geprüft
Eine echte Datei der Bank. Alle Testdateien sind selbst gebaut, nach dem Handbuch der SIX (Version 2.3).

Rollback-Punkt: `8bcc08a137fbdfc4acf9c3eba9d894c785f712d4`.
