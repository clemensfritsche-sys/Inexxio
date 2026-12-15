# Vertrag, Ferien, Überstunden – nach dem Gesetz, so einfach wie möglich (15.12.2026)

Entscheid des Inhabers: rechtlich einwandfrei, ohne Wahl, wo das Gesetz entscheidet. Es gibt noch
keine echten Verträge – Rückwärtskompatibilität war nicht nötig.

## Was gebaut ist

**Vertragsmaske**
- Nur **Wochenstunden**: Umschalter h/% und das Feld `pensum` sind weg (Schema, Dienst, Maske). Unter
  dem Feld «= 80 % von 42.5 h» aus der Normalarbeitszeit der Lohn-Sätze (`TimeView.normal_minutes`).
  Das Pensum bleibt überall eine Ableitung (`pr.pensum`).
- **«Nur Zeit» ist weg**: jeder Vertrag ausser dem Austritt (0 h) trägt den Lohn – eine Regel in
  `timekeeping.contract_problem` (`_money_problem` weist ohne `monthly_wage` am Feld ab). Die Zweige
  «Vertrag ohne Lohn» in Dienst, Maske und Tests sind entfernt.
- **Ferien leer** zeigt den gesetzlichen Wert der Person («4 Wochen (Gesetz)» bzw. «5 Wochen (Gesetz,
  bis 20)»), vom Server: `domain/timekeeping.legal_weeks_label` → `TimeView.vacation_legal` ·
  `ContractOut.vacation_legal`, auch in der Zusammenfassung.
- **Probezeit** leer = 3 Monate (`PROBATION_DEFAULT`); die Frist darin fest 7 Tage
  (`PROBATION_NOTICE_DAYS`, OR 335b); **ohne abgelegten unterschriebenen Vertrag** gilt 1 Monat mit
  Hinweis (`payroll.probation_in_force`; im Austrittstag `domain/leaving.Employment.written`, gelesen
  aus `staff_facts.contract_papers`; an der Anstellung als Warnung).
- **Kündigungsfrist** immer nach dem Gesetz (`legal_notice_months`, `ContractOut.notice_months` ist
  abgeleitet).
- **AHV-Verzicht** nur, wenn die Person im laufenden Jahr das Referenzalter erreicht oder erreicht hat
  (`payroll.ahv_waiver_matters` → `TimeView.ahv_waiver`), oder der Vertrag ihn schon trägt.
- Spalten `notice_months`, `probation_notice_days`, `no_overtime_surcharge`: Mapping weg, in
  `PENDING_DROP` und `docs/backlog.md` (Zwei-Deploy-Regel).

**Überstunden – eine Regel**: ausgeglichen 1:1 in Freizeit, ausbezahlt **immer 125 %**.
`no_overtime_surcharge` ist überall weg (`PayoutIn`, `FinalIn`, Dienste, Maske). Fehler behoben: die
Schlussabrechnung (`payroll_final.final_in`) rechnete ohne `overtime_due` und zahlte Überzeit zu 100 %
– sie liest jetzt die offene Überzeit wie die Auszahlung (Test
`test_the_exit_pays_the_account_with_125_percent_without_any_overtime_arg`). Der Arbeitsvertrag
(`assets/ai/arbeitsvertrag.md`) trägt den festen Satz zu Überstunden und Überzeit, die gesetzlichen
Fristen, «Die Kündigung erfolgt schriftlich.», die Probezeit mit 7 Tagen und «Unbezahlter Urlaub kürzt
den Ferienanspruch anteilig»; verboten ist jeder Ausschluss eines Zuschlags.

**Ferien als Jahresanspruch**: am 1.1. bzw. am Eintritt steht der ganze Anspruch des Jahres da,
anteilig bis 31.12. bzw. zum bekannten Austritt, je Vertragsabschnitt (`timekeeping.entitlement`,
Teiler = Tage des Jahres, damit ein ganzes Jahr genau Wochen × Wochenstunden ergibt). Frei = Übertrag
(von selbst, verfällt nicht) + Anspruch ± Buchungen − bezogen − geplant (`vacation_year` →
`TimeView.vacation_year`). Am Austritt: Übertrag + Anspruch pro rata bis A − bezogen
(`vacation_until`, aus `payroll_final.closing`). Anzeige in Tagen, Stunden im Hover; der Block «Zeit»
der Abrechnung sagt «Ferien 17.5 Tage (148:45 h)».

**«Gilt ab heute · ändern»** (`components/form/valid-from.tsx`): an Vertrag, Personalangaben, Lohn-Sätzen
(Vorschlag `nextMonthFirst()`) und Austrittsvertrag (letzter Arbeitstag aus der Kündigung). Datum
ausgeschrieben über `when.dayWritten`.

## Bewusst nicht gebaut

- **Aufgabe «Überzeit älter als 12 Monate ausgleichen oder auszahlen»**: nicht sauber ableitbar. Das
  Stundenkonto kennt keine Zuordnung, welche Freizeit welche Überzeitwoche ausgeglichen hat
  (FIFO wäre eine Annahme, die weder ArGV 1 Art. 25 noch der Vertrag festlegt); eine Aufgabe aus einer
  Annahme wäre eine zweite Wahrheit. Offen, bis entschieden ist, wie Ausgleich zugeordnet wird.

## Gemessen

- Der Wächter W4 (Aufgaben lesen jede Person einmal) schlug lokal an, weil die gemeinsame
  Test-Datenbank 2'935 Personen aus anderen Läufen trug; auf einer frischen Datenbank grün.
