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

**Schema:** Migration 210 `time_entries.event_day` (date, nullbar).

**Offen:** Oberfläche (Unfalltag, Mutter-/Vaterschaft, Buchungsart, Auszahlung, Überzeit je Jahr, Quittungen bestätigen, Anmeldung EO/Suva, Block «Zeit», mehrere Halt-Sätze); Mutterschaft; QST mit Zeit-Zeilen anderer Kantone; alles aus Soll §5.
