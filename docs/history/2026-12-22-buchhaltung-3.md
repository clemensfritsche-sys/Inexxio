# Buchhaltung 3a und 3b – Bilanz und Gewinn, Festschreiben (22.12.2026)

**Ziel:** jederzeit sehen, was verdient ist, was auf der Bank liegt und was der Firma gehört, ohne dass jemand bucht.
Beide Etappen in einer Runde (Inhaber).

## Gebaut
- **Übersetzung** rein: `domain/accounts` (63 Konten, Tabellen), `domain/ledger` (Ereignis → Buchungen), `domain/ledger_plan`
  (Beispielfirma, acht Fragen, Prüfsumme). `services/ledger.Book` trägt alles zusammen.
- **Ansicht**, Umbuchen, Export: `services/ledger_view`, `routers/ledger`, `company-ledger.tsx`.
- **Festschreiben**, Kontenplan auf Papier, Aufgabe: `services/ledger_close`; Migration 254.
- MWST-Freigabe als Geldereignis `vat`; Handeintrag der MWST mit Kostenart; Rücknahme einer Spesenzeile als Gegenbuchung.
- **Weg:** die Rechnung «Jahr» (E14). Zwei Gewinnzahlen nebeneinander widersprechen sich früher oder später.

## Behoben nebenbei
MWST: Blieb nach der Rechnung ein Teil der Vorauszahlung übrig, zählte er falsch (Commit `9ca3df02`).

## Entschieden (Buchhalterin, Revisor, Skeptiker, UX)
- **Bankzeilen über 190.** So ist 101 immer der Auszug, auch wenn eine Zahlung von Hand erfasst und erst später verknüpft wird.
- **Kein Soll und Haben auf dem Bildschirm**, nur im Export.
- **Kein Schalter fürs Festschreiben:** die Unterschrift auf dem Kontenplan ist der Schalter.
- **Festschreiben hält nie eine Frist auf.** Es wartet und sagt warum.
- **Beginnt der erste Auszug nicht bei 0**, wird nicht festgeschrieben: das Geld davor fehlte in der Bilanz.
- **Eigenkapital:** unter dem Jahr eine Warnung, keine Aufgabe (OR 725a gilt für die Jahresrechnung).

## Geprüft
- Soll D1–D6, E1–E4 (`tests/test_buchhaltung_rechnen.py`, `tests/test_buchhaltung.py`); Beispielfirma auf den Rappen (Ergebnis 10'979.03).
- Einmalig nach jedem vorhandenen Test mit Geldereignissen (rund 350 Szenarien): Soll = Haben, offene Posten gleich, Bank gleich Auszug.
- **Buchhalterin (E5, unabhängig, eigene Fälle):** Verkauf, MWST, Lohn, Karte, Kauf des Betriebs und Festschreiben auf den Rappen gleich.
- **Revisor:** suchte Wege, das Festschreiben zu brechen oder zu blockieren.

## Von den beiden gefunden und behoben (`tests/test_buchhaltung_befunde.py`)
| Befund | Lösung |
|---|---|
| Migration scheiterte, sobald eine zurückgenommene Spese da war | Zeitstempel ergänzt, Test mit Bestand |
| Ein EUR-Konto auf 0 behielt einen Rest in Franken | Bewertung zum Kurs am Monatsende |
| Kurs nach dem Festschreiben berichtigt: alles hielt an | Kurs eines festgeschriebenen Monats bleibt |
| Maschine als Ware gekauft und als Anlage eingetragen: doppelter Aufwand | Satz, und das Festschreiben wartet auf die Umbuchung |
| Aufgelöstes Bankkonto sperrte «Abschliessen» für immer | auflösen statt entfernen |
| Fehler im Festschreiben hätte Abschluss und MWST mitgerissen | Sicherungspunkt, Fehler wird gemeldet |
| Falsch bestätigte Spesen liessen sich nicht richtig buchen | neu bestätigen |
| Rückzahlung eines Lieferanten und Lohnvorschuss hatten keinen Weg | über die Bankzeile |
| Grund einer zurückgenommenen Umbuchung für alle sichtbar | nur noch für den Admin |

Nicht übernommen: automatisch von Aufwand auf Anlage umbuchen (selten, und das ERP müsste raten, welcher Kauf gemeint ist); die
Kursdifferenz einer Teilzahlung sofort buchen (Frage an den Treuhänder).

## Grenzen
- Kein Lager, keine Ferien, kein 13. Lohn, keine Steuern: der Gewinn ist vorläufig, der Bildschirm sagt es.
- Der Kontenplan ist von keinem Menschen vom Fach gelesen. Keine echte Bankdatei.
- Offene Sonderfälle: `docs/backlog.md`.

Rollback-Punkt: `707829a45f6cf087739df3a37d59afa3b0bae58a`.
