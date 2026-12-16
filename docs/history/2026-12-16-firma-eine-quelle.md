# Die Firma eine Quelle (16.12.2026)

## Auftrag
Der Inhaber (16.12.2026): Dieselbe Angabe stand zweimal – die Firma der Person
(`user_profiles.company_object_id`, jede Person hat das Feld) und die Gesellschaft an jedem Vertrag
(`time_contracts.company_object_id`). **Das Feld an der Person ist die Quelle, für jede Person**; der
Vertrag ist die Ausnahme und trägt keine Gesellschaft. Rückwärtskompatibilität der Daten ist nicht nötig.

## Was gebaut ist
- **EINE Lesestelle** `timekeeping.company_id(person)` – die Gesellschaft der Anstellung ist die Firma
  der Person. Dazu `timekeeping.wage_at(book, c, company)` (Vertrag mit Lohn bei dieser Gesellschaft) und
  `timekeeping.employer(db, book)` (die Gesellschaft, `None` ohne Vertrag).
- Gelesen wird sie überall, wo bisher der Vertrag gefragt wurde: Feiertage (`timekeeping._load`,
  `holiday`), Normalarbeitszeit und Pensum (`time_view`), Abschnitte und Personen des Lohnlaufs
  (`payroll.sections` · `employees` – jetzt über die Firma der Person), Sperre der Zeilen von Hand
  (`payroll._lock_person`: Firma der Person + Gesellschaften ihrer Abrechnungen), QST-Beginn
  (`payroll.qst_start`, `payroll_time._qst_start`), Zeit im Lohn (`payroll_time._wage`), Schlussabrechnung
  und Austritt (`payroll_final`), Jahresende (`payroll_year`), Feiertags-Aufgabe (`holidays.holiday_tasks`),
  Arbeitsvertrag und Arbeitszeugnis (`composing`).
- `sites.company_of_person`: die Firma der Person, wenn sie eine unserer offenen Gesellschaften ist,
  sonst der Betreiber (die Stufe «Anstellung» fällt weg – sie ist dieselbe Angabe).
- **Eine Regel, zwei Formen** `people.employment_problem` ↔ `assert_employment`: Personal **und jede
  Person mit Vertrag** (auch nach dem Austritt mit Rolle «user») zeigt auf eine unserer Gesellschaften;
  abgewiesen am Feld `company_object_id`, der Satz nennt die Person. Der Vertrag fragt dieselbe Regel
  (`timekeeping.contract_problem`), die Stammdaten den Übergang (Rolle oder Firma ändert sich).
- Schema: `ContractIn` ohne `company_object_id`, `ContractOut` ohne `company_object_id`/`company_name`;
  neu `TimeView.employers` (Firma der Person mit Vertrag + jede Gesellschaft ihrer Abrechnungen – für den
  Lohnausweis je Gesellschaft und die Lohn-Sätze im Austritt). Das Mapping
  `TimeContract.company_object_id` ist weg; die Spalte steht in `PENDING_DROP` und `docs/backlog.md`
  (Zwei-Deploy-Regel, nullbar – ein neuer Vertrag schreibt sie nicht).
- Oberfläche: die Vertragszeile zeigt keine Gesellschaft mehr (die Firma steht in den Stammdaten);
  Lohnausweis und Austritt lesen `TimeView.employers`.

## Was ein Wechsel der Firma für den Lohn heisst
Den Wechsel der Firma einer angestellten Person verbietet nichts (solange die neue eine unserer ist).
- **Freigegebene Abrechnungen bleiben**: sie sind Papiere mit eingefrorener Gesellschaft
  (`wage_slips.company_object_id`); Zahlungsdateien, QST-Abrechnung und Jahreslisten der alten
  Gesellschaft lesen weiter diese Abrechnungen.
- **Gerechnet wird ab dann mit der neuen** – für jeden Monat, auch einen noch nicht freigegebenen
  früheren: Vorschau und Freigabe erscheinen im Lohnlauf der neuen Gesellschaft, mit deren Sätzen und
  Feiertagen. Ein Monat, der bei der alten noch offen war, steht dort nicht mehr. Wer mitten im Jahr
  wechselt, bekommt deshalb je Gesellschaft mit Abrechnungen einen Lohnausweis (`employers`).
- Ein echter Wechsel des Arbeitgebers mitten im Monat (Abschnitte bei zwei Gesellschaften im selben
  Monat) ist so nicht abbildbar – das war mit der Gesellschaft am Vertrag möglich, kommt bei einem KMU
  aber nicht vor. Wenn doch: die Firma zum Monatsende wechseln, nachdem der Monat freigegeben ist.

## Tests
- Neu `tests/test_firma_eine_quelle.py`: Vertrag ohne Gesellschaft, `employer` = Firma der Person;
  Vertrag ohne bzw. mit fremder Firma abgewiesen am Feld mit Namen; Feiertage, Normalarbeitszeit und
  Lohnlauf folgen der Firma; mit Vertrag (Rolle «user») keine Kundenfirma, ohne Vertrag schon.
- Angepasst: die Lohn-Tests geben dem Vertrag keine Gesellschaft mehr; die Vorwahl einer Ausgabe
  (`test_zahlung_ablauf`) prüft jetzt «Firma, wenn eigen, sonst Betreiber».
