# Lohn – Durchlauf 2b «Zeit im Lohn», Backend (15.12.2026)

**Ziel:** Die Zeit des Vormonats kommt in den Lohn: Krankheit (Zürcher Skala), Unfall (Wartetage, Taggeld), Militär und EO-Fälle, unbezahlter Urlaub, Auszahlung von Stunden mit Überzeit, Spesen effektiv und pauschal, Familienzulage bei Ausfall, Block «Zeit (Vormonat)», Halte mit ihrem Satz.

**Ablauf:** Soll `backend/tests/payroll_cases/d2b_soll.md` (G1–G17) → reiner Kern `domain/payroll_time` → Zusammentragen aus der Zeiterfassung `services/payroll_time` → Tests rein und gegen die DB. Eine unabhängige Gegenrechnung bestätigte G1–G16 auf den Rappen.

**Berichtigt nach der Gegenrechnung**
- §1.7 Familienzulage (FamZV 10): die drei Monate zählen ab dem ersten Tag der Absenz-Kette – Monat des Beginns + 3; Wiederaufnahme ab dem 1. des Monats (Nachzahlung von Hand, Warnung).
- §1.2 Wartetage beim Unfall immer zu 80 %, auch in der Karenz [E].

**Entscheide [A]**
- Unfalltag bei der Eingabe nie nach dem Beginn, aber beliebig früher (Rückfall); mehr als 7 Tage Abstand hält den Lohn an.
- Abweisungen als `Invalid` (400) mit `field` statt «422» im Soll – Hauskonvention; 422 ist nur das Schema.
- Teil der Anmeldung `staff:eo-<Wurzel>` · `staff:suva-<Wurzel>` im Feld `staff.registration` (die Teil-Regel kennt kein `eo:`).
- Spesen-Bestätigung schreibt eine `pay_lines`-Zeile (Betrag geheim) und `pay.expense_ok` ohne Betrag; Monat = Vormonat, solange er in keiner Zahlungsdatei steht, sonst der laufende.
- Buchungsart in der bestehenden Spalte `art`, Pflicht für neue Buchungen; alte ohne Art bleiben gültig.
- `eltern` nur noch lesbar; neu `mutter` (Halt) und `vater` (wie Militär, EO).
- Pauschalspesen ohne Reglement weist schon der Vertrag ab; der Halt im Kern bleibt für alte Verträge.

**Prüfung (15.12.):** Rechnung bestätigt, G6 aus der DB mit Kind (196.55 · 2'751.70). Befunde und Behebung:
- K1 Spesen in einem Monat ohne Zahlung (laufender Monat schon in einer Datei; Neueintritt ohne Vertrag im Vormonat) → frühester Monat ab dem Vormonat mit Lohnvertrag und ohne Datei, sonst der nächste; Tor `_not_filed`; Index je Quittung (Migration 211), Sperre auch ohne Vertrag.
- W1 Auszahlung prüfte nur den Vortag → die ganze Folge (gleicher Tag, rückdatiert); das Konto je Tag kommt aus `ledger` (`opening` · `booked`), der zweite Rechenweg ist weg; kein Tag in der Zukunft.
- W2 `pay.expense_ok` war im Verlauf für jedes Personal sichtbar → alle `pay.*` nur dem Admin, eine Regel über das Präfix.
- W3 Auszahlung zurücknehmen über die gewöhnliche Rücknahme (7 Tage, ihre Abrechnung in keiner Datei), `BookingOut.voidable`.
- W5 unbezahlter Urlaub: FamZV 10 Abs. 1bis erfasst ihn ausdrücklich (BSV-Mitteilung FamZ Nr. 2, 26.10.2011) – bleibt in der Kette, vermerkt im Soll §1.7.
- Freigabe der Reihe nach (409 `order`), Skala ohne Vertrag am Ende von M−1, `claim_on`/`allowance_amount` und `grade` über `daily_soll` als je eine Stelle, unbenutzte Parameter weg, Soll §1.4 auf `staff:eo-`/`staff:suva-`.

**Schema:** Migration 210 `time_entries.event_day` (date, nullbar); Migration 211 eindeutiger Index `uq_pay_lines_expense_document` (pay_lines.document_id bei `expenses`). API: `BookingOut.voidable`.

**Offen:** Oberfläche (Unfalltag, Mutter-/Vaterschaft, Buchungsart, Auszahlung, Überzeit je Jahr, Quittungen bestätigen, Anmeldung EO/Suva, Block «Zeit», mehrere Halt-Sätze); Mutterschaft; QST mit Zeit-Zeilen anderer Kantone; alles aus Soll §5.
