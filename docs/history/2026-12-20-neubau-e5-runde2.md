# E5 Runde 2 – Bericht (20.12.2026)

Grundlage: Test von E3/E4/E5a auf Dev durch den Inhaber, vier Expertenrunden (Bericht
`2026-12-20-e5-runde2-experten.md`), ein Treuhand-Gremium (`docs/konzept/neubau/mwst-ort-und-codes.md`) und die
Entscheide `docs/konzept/neubau/e5-runde2-entscheide.md` (A–H). Branch `claude/neubau-e5-runde2` ab develop
`a0a4dc79`.

## Gebaut (je ein Commit)

| Teil | Commit | Inhalt |
|---|---|---|
| Entscheide | 3d965de7 · a86749a2 | A–G, Expertenbericht; MWST-Soll des Gremiums, H (AGB 12.2 mit 10 %, Mahngebühr nur in den AGB, Privat DE/AT anhalten) |
| A+B | bd45028e | Rechtsgrund der Stornogebühr Pflicht (Entgelt/Schadenersatz), «Gutschrift zur Quittung», Papierkopf U24, jede Rechnung heisst «Rechnung»; Migration 223 |
| E | 5f6ea3d0 | «Mit Karte erstatten» (Refund API, Idempotenz, gebucht nur durch den Webhook), Zahlungsbestätigung nach Kartenzahlung, «Quittung senden», eingeschränkter Schlüssel `rk_` in der Doku |
| D | 6d65beb0 | Verrechnung als eine Frage, Aufgabe «Schlussrechnung stellen», «gültig bis» 14/30/60, Anzahlung an der Offerte, Offerte ablehnen; Migration 224 |
| C | 10d08644 | Abschnitt «Geld»: Stand · Als Nächstes · Zeitlinie · Positionen · Bedingungen |
| G | 6944f363 | Positionsart Ware/Arbeit/Dienstleistung, Codes `abroad` und `damages`, `domain/vat_place.decide` (Entscheidungstabelle, 24 Fälle im MWST-Soll), Montage-Wahl, Halt `money-register`, Ausfuhrnachweis, Quittung «Für:», AGB 2027-01-01 mit 12.2; Migration 225 |
| Prüfung | 32be266f | 10 Befunde behoben (siehe unten) |

## Prüfung

Unabhängige Prüfung ohne Vorwissen, sieben Befunde (fünf per Probe bestätigt), dazu drei aus dem Bau:
1. Gegenbuchen einer Zahlung mit «Gutschrift zur Quittung» ging durch (Saldo falsch, Steuer doppelt korrigiert).
2. Der Halt DE/AT hielt Stornogebühr und Vorauszahlung nicht → `money.assert_place` an einer Stelle.
3. DDP hielt nur bei `export`.
4. Benutzertext roh im Papier-HTML → Angaben werden in `a4` an einer Stelle maskiert.
5. Aufgabe «Ausfuhrnachweis» blieb nach Storno stehen.
6. Obergrenze je Kartenzahlung ohne gebuchte Erstattungen.
7. Fenster vor dem Speichern bei der Kartenerstattung → `money.refund_requested` in eigener Sitzung vor Stripe.
8. Quittung druckte den (internen) Auftragstitel → erste Position der Offerte.
9. «MWST 0.0 %»-Zeilen auf der Gutschrift zur Quittung.
10. Doppelte Hauptknopf-Handlung und Vorzeichen in der Zeitlinie.

Gemessen: Backend 1359 Tests auf frischer DB, Frontend 158; Typen, Lint, Build grün.

## Bemerkt

- Der Abfragen-Zähltest `test_lohn_d3_pruefung::test_w4_tasks_read_each_person_once` wird auf einer wieder
  benutzten Test-DB rot (Reste früherer Läufe, 630 statt 216). Auf frischer DB wie in der CI grün.
- Abweichungen vom Gremium: Beherbergung 3.8 % bleibt wählbar (bestehende Tests); Privatkunden FR/IT halten
  nicht (H3 nennt nur DE/AT); Annullierungsentschädigung hält beim Halt DE/AT nicht (Schadenersatz, kein Ort).
- Geschenke über 500 nicht gebaut (Einstand erst mit E8, `docs/backlog.md`).
- Für einen menschlichen Treuhänder: Ziffern 910/221, Grenze «aufstellen» ↔ «Einbau», 48-h-Regel, Privat FR/IT,
  Wortlaut der Pflichtsätze und der Klausel 12.2.

## Nicht geprüft

Echte Stripe-Erstattung und der `rk_`-Schlüssel, die Oberfläche auf Dev im Browser nach den letzten Korrekturen,
Mails in Gmail, Migrationen 223–225 auf den Daten von Dev.
