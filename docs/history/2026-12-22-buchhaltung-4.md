# Buchhaltung 4 – Jahresabschluss (22.12.2026)

**Ziel:** Einmal im Jahr eine Liste abarbeiten, unterschreiben, fertig. Das ERP rechnet, der Mensch entscheidet, der Treuhänder prüft.

## Gebaut
- **Rein:** `domain/year` (Punkte, Zeilen über Neujahr, Steuer, Reserve, Bilanz und Erfolgsrechnung nach OR 959a und 959b, Anhang).
- **Dienste:** `inventory` (Lager und angefangene Aufträge am Stichtag), `year_close` (Vorschläge, Entscheide, Unterschrift, Genehmigung,
  Aufgabe), `year_paper` (Jahresrechnung, Inventar). `routers/year`, Migration 255 (`year_entries`, erstes Geschäftsjahr).
- **Oberfläche:** `company-year-end.tsx`, `company-year-notes.tsx` im Abschnitt «Bilanz und Gewinn». Invariante I43. Export je Jahr erweitert.

## Soll 2027 (`tests/test_jahresabschluss_rechnen.py`)
Gewinn vor den Entscheiden 10'540.00. Entscheide: Lager 17'250, angefangene Aufträge 8'700, noch nicht verrechnet 9'000 (davon
Anzahlung 6'000), schon verrechnet 400, Kosten ohne Rechnung 150, 1'000, 2'500 und 100, schon bezahlt 600, Ferien 1'637.06,
Sozialversicherungen 2'650, Garantie 1'800, Kurs 0.92, unsichere Kunden 3'000.

| | CHF |
|---|---|
| Steuern (16.676 % auf dem Gewinn nach Steuern) | 2'868.37 |
| Jahresgewinn | 17'200.57 |
| Bilanzsumme | 140'189.00 |
| Gesetzliche Reserve (5 %) | 860.03 |
| Rückbuchungen am 1. Januar auf Aufwand und Ertrag | 5'266.00 |

## Entschieden
- **Eigene Schicht neben den Monaten.** Der Januar ist längst festgeschrieben, wenn das alte Jahr abgeschlossen wird.
- **Unterschrift ist ein geprüftes Ereignis** (`books.year_signed`), keine Referenz am Dokument.
- **Von Hand unterschrieben** (OR 958 Abs. 3). Der Scan löst das Papier ab.
- **Kein Vorschlag, wo das ERP nichts weiss** (Garantie, Sozialversicherungen, unsichere Kunden): Es zeigt den Stand in den Büchern.
- **Steuer nur als Schätzung**, nur für den Kanton St. Gallen. Massgebend ist die Veranlagung.

## Geprüft
Buchhalterin (sechs eigene Fälle, alle auf den Rappen gleich) und Revisor (Angriffe), unabhängig. I41 bis I43 liefen einmalig nach jedem
vorhandenen Test mit Geldereignissen (419): Abweichungen nur dort, wo ein Test den Fehler absichtlich herstellt.

## Gefunden und behoben (`tests/test_jahresabschluss.py`)
| Befund | Lösung |
|---|---|
| Ein altes Papier galt als Unterschrift unter geänderte Zahlen | Beim Ablegen des Scans: gültiges Papier, nichts offen, Vorjahr fertig |
| Eine beliebige Referenz galt als Unterschrift, das Lösen nahm sie weg | Ereignis statt Referenz |
| Unterschriebenes liess sich nach dem Neuöffnen löschen | Einmal unterschrieben, für immer eingefroren |
| Zwei Jahre über Kreuz: Sackgasse | Unterschreiben und Genehmigen nur der Reihe nach |
| Betrag 0 löschte eine Schuld ohne Grund | Stand in den Büchern steht da, eine Abweichung braucht einen Grund |
| Genehmigt vor dem Druck, Jahresrechnung als Revisorenbericht, Reserve zurücknehmbar | alle drei abgewiesen |
| Aufgabe des alten Jahres verstummte im Dezember | je Jahr eine Aufgabe |
| Erstes Geschäftsjahr liess Buchungen verschwinden, 24 Monate möglich | Beginn gegen die erste Buchung, höchstens 23 Monate |
| Guthaben von Kunden mit Forderungen verrechnet | getrennt gezeigt (OR 958c) |
| Anhang: Pensionskasse fehlte, Einmaliges und Darlehen nicht mehr geprüft | Frage dazu, geprüft gegen die Zahlen von heute |
| Im Dezember ausbezahlte Stunden fehlten als Schuld | im Vorschlag der Ferien und Stunden |
| Abgrenzung über mehrere Jahre verschwand nach einem Jahr | kommt als Vorschlag wieder |
| Rest früherer Steuern blieb unbemerkt liegen | Satz beim Punkt «Steuern» |
| Überschuldung hiess Kapitalverlust | eigener Satz (OR 725b) |
| Lieferung im Dezember, erfasst im Januar | der Tag der Lieferung zählt |
| Kleine Rechnungen über Neujahr fehlten still | Satz mit Anzahl und Summe |
| Kursgewinn als Aufwand mit Plus, Vorjahr ohne Überschrift | Finanzertrag, Spalten mit Zeitraum |
| Export: Abschlusszeilen als «festgeschrieben», ersetzte Entscheide und Anhang fehlten | eigene Angabe, alles dabei |

## Grenzen
- Keine Zwischenabschlüsse nach OR 725b, keine Geldflussrechnung und kein Lagebericht (nur grössere Unternehmen).
- Nicht erkannt: Unfall und unbezahlter Urlaub im Dezember (wirkt erst im Januarlohn). Von Hand über «Vom Treuhänder».
- Verluste älter als sieben Jahre fallen weg; das ist nicht mit eigenen Fällen geprüft.
- Offenes steht in `docs/backlog.md`.

## Kurz testen (Dev)
1. ERP → eigene Gesellschaft → «Bilanz und Gewinn» → «Jahresabschluss». Seit Dezember steht dort das Jahr 2026.
2. Einen Punkt mit «Stimmt» übernehmen, bei «Garantie und Verluste» 300 ohne Grund eingeben: Es braucht einen Grund.
3. «Zählliste» herunterladen.
4. Unterschreiben geht erst, wenn das Jahr vorbei und jeder Monat festgeschrieben ist. Bis dahin sagt die Liste, was fehlt.

Rückweg: `ac7ed81f09bcca0c7b4039dbf35c88bc34922069`.
