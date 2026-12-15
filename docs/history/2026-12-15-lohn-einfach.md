# Lohn einfacher – zehn Vereinfachungen (15.12.2026)

Entscheide des Inhabers nach Durchlauf 3; Branch `claude/lohn-einfach`. Ist-Stand in CLAUDE.md
(«Zeiterfassung», «Lohn»); die Soll-Dateien in `backend/tests/payroll_cases/` tragen je einen
Nachtrag.

| # | Was | Wie |
|---|---|---|
| 1 | Form der Kündigung | `form` · `NOTICE_FORMS` weg; Hinweis `lv.HINTS["proof"]` «Zugang der Kündigung beweisen – Schreiben ablegen.», wenn das Dokument `staff.notice` fehlt |
| 2 | Gestaffelte Verwaltungskosten | `admin_cost_tiered` und sein Halt weg |
| 3 | 42 h fest | Vorbelegung der Wochenstunden aus `Rates.normal_weekly_minutes` → `TimeView.normal_minutes` |
| 4 | Zulage «keine» | `Allowance.kind = "none"` weg – enden heisst «Beenden» |
| 5 | Nachweisfrist der Gesellschaft | fest je Absenzart (`tk.ARTS`), `time_rules` trägt nur den Kanton |
| 6 | QST-Anmeldung | ein Dokument im Feld `staff.registration`, Teil `staff:qst-in`; Route `…/qst-registered`, Ereignis `pay.qst_registered` und Sonderweg weg; EINE Lesart `payroll_time.registrations_open` |
| 7 | 60-s-Sperre beim Wisch | weg; Idempotenz und «Richtung gilt schon» bleiben |
| 8 | Austrittsvertrag (0 h) | weg samt `exit_kind`/`exit_reason`, `exit_contract_problem`, `contract_mismatch`, Aufgabe `pay-exit-contract`, Masken. Die Anstellung endet an A aus der Kündigung (`leaving.ends` → `Book.ends`, `contract_on` danach leer); ein Vertrag nach A ist ein Wiedereintritt mit «Dienstjahre ab». Tod und Aufhebung über `notice.by`. Die Aufgabe `pay-fixed-over` entfällt mit (nach A stempelt niemand; arbeitet eine befristet Angestellte weiter, berichtigt der Admin die Befristung) |
| 9 | Überzeit als eigene Lohnart | EINE Lohnart «Überstunden und Überzeit» zu 125 %; `overtime_arg`, `sums.overtime_arg_hours`, `OVERTIME_FREE_HOURS`, `arg_group`, `overtime_due` weg; die Anzeige «Überzeit je Jahr ≤ 170 h» bleibt für alle |
| 10 | Bundeswerte vom Admin | fest im Code (`domain/payroll_federal`, je Jahr mit Quelle, generiert als `lib/vocab.FEDERAL_RATES`); der Admin trägt nur Werte der Gesellschaft ein; fehlt das Jahr: Halt «Bundeswerte JJJJ fehlen im Code» |

**Gemessen/geprüft:** Eine amtliche Schnittstelle (API) für die Bundeswerte gibt es nicht (BSV, AHV-IV,
SECO, ESTV geprüft) – die Werte stehen in den Merkblättern 2.01/2.02, 6.01 und den Mitteilungen des BSV;
2026 und 2027 gegengeprüft (KPMG-Übersicht 2027, BDO). 2027: FAK-Mindestlohn 640, BVG-Eintrittsschwelle
23'040, sonst wie 2026.

**Zwei-Deploy-Regel:** `time_contracts.exit_kind`, `exit_reason`, `arg_group` in `PENDING_DROP` und
`docs/backlog.md`.
