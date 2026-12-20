# 21.12.2026 – Neubau R1 Korrekturen

Branch `claude/neubau-r1-korrekturen` (Basis develop @ 40494776). Soll und Entscheide:
`docs/konzept/neubau/r1-korrekturen-entscheide.md`.

**Was:** Punkte 1, 2, 3, 4, 6, 7, 8, 9 der Expertenrunde E5 Runde 3 (ohne Trenner und Punkt 10).
- Vorlage: Freigabe nur mit Änderung, Server-Regel `template.same_problem` ↔ `assert_changed`.
- Positionsart Ware · Arbeit; Ort nur mit Auslandsbezug (`vat_place.where_problem`), Migration 226; drei neue
  Fälle im MWST-Soll, alte Ergebnisse unverändert.
- `/dokument`: Ablehnen leise, Gründe als Knöpfe mit gewähltem Zustand (Wächter `pressed.test.mjs`).
- Zeitlinie: Ablehnung in der Zeile der Offerte; Offertenmail mit dem Betrag der Anzahlung (`mail-draft.offerBody`).
- Betragsfelder: `Field currency` (Wächter `amount.test.mjs`, ESLint «Währung in Beschriftung»).
- Gutschrift mit QR-Zahlteil über den Rest, Satz auf `/dokument` der Rechnung (`credits.credit_note`).
- «Bestätigung senden» an jeder Zahlung/Rückzahlung (`payments.confirm`, `POST /erp/money/events/{id}/confirm`),
  die Karte über dieselbe Stelle.
- Prüfung der AGB-Klausel 12.2 entfernt.

**Gegenproben:** Prüfung «schon bestätigt» aus → 2 Tests rot; «MWST» im Bestätigungstext → rot; ESLint-Regel
und Wächter der Oberfläche je mit Bug-Form rot geprüft.

**Nicht geprüft:** Karte im Browser (Stripe), echte Zustellung über Gmail; der Satz zur Gutschrift auf
`/dokument` ist nur deutsch (der Server spricht dort noch deutsch).

## Prüfung

Eine unabhängige Prüfung fand neun Befunde; behoben je mit Test und Gegenprobe:

1. **Ablehnungsgrund**: der Server liefert `reason` (Schlüssel) und `note` getrennt, das Wort kommt aus dem
   Vokabular (`REJECT_REASONS`, generiert); `words` ist weg. Die Zeile heisst «abgelehnt | <Grund>», die Notiz
   steht nur aufgeklappt – die Oberfläche schneidet keine Zeichenketten mehr (`reasonOf` entfernt).
2. **Schwelle des Zahlteils**: `credits.carries_slip` (> `money.TOLERANCE`, wie die Mahnung) für Papier und Satz.
   Gegenprobe: mit `> 0` wird der Test mit 0.04 Rest rot.
3. **Betrag im Feld**: «1000» → «1'000.00» über `lib/utils.formatAmount` (EINE Stelle), `numericOnly` liest
   Apostroph und Komma.
4. **Kein zweites Auto-Save**: gelöst als «nur die Anzeige» – `useField` zeigt den Betrag formatiert, solange
   niemand tippt; das Verlassen ruft kein `onChange` mehr (`settleAmount` entfernt). Gegenprobe im Test: ein
   `onChange` beim Verlassen macht `amount.test.mjs` rot.
5. **Satz auf `/dokument`**: nur, wenn die jüngste Gutschrift einen Zahlteil trug (`reminders.open_then` – der
   offene Rest gleich nach ihr) und der Rest noch derselbe ist; sonst «Offen sind noch CHF …» bzw. kein Satz.
   Gegenprobe: ohne den Vergleich wird der Test mit Teilzahlung rot.
6. **Feld des Halts «Wo und woran?»**: `money.halt_field` – hält eine Position, ihr Feld `lines.{i}.work_place`;
   `invoices.common_field` für Rechnung, Offerte, Anzahlung, Teil (Schluss = Rechnung), `assert_place` für
   Quittung und Stornogebühr (dort jetzt vor der Wahl des Codes). Gegenprobe: ohne die Regel fällt die Quittung
   auf `amount` zurück → rot. Das Zahlungsformular zeigt eine Abweisung an einem fremden Feld als Satz.
7. `DocumentPage` unter 80 Zeilen (`CreditNote`).
8. **Bestätigung nennt die richtige Rechnung**: Referenz der Zahlung, sonst die älteste vor ihr offene
   (`money.open_per_invoice` über `reminders.states(until=…)`), bei Überzahlung die jüngste. Gegenprobe: die alte
   Regel (jüngste) macht den Test rot.
9. CLAUDE.md, PROCESS_CORE.md: der Zahlteil kommt aus `credits.paper` / `reminders.open_after_credit`,
   `credit_note` baut nur den Satz.

**Nicht geprüft:** die Anzeige der Beträge im Browser (nur im Test auf dem echten Modul); `/dokument` mit dem
neutralen Satz im Browser.
