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
