# Lohn · Durchlauf 2a «Lohnlauf Kern» · Soll (Tor 1)

> Fachexperte Lohn, 15.12.2026. Grundlage: `docs/konzept/lohn-bauplan.md` (freigegeben) §2, §5, §6.5,
> §6.6, §7, §8.2–8.3, §8.10–8.11, §9.1, §10, §16; gebaut ist Durchlauf 1 (`d1_soll.md`,
> `domain/payroll.py`, `domain/staff_facts.py`, `services/timekeeping.py`). **Dieses Soll gilt vor dem
> Code**: widerspricht der Bau einem Satz hier, ist das ein Befund, keine Doku-Korrektur.
>
> Herkunft: **[Q]** an einer amtlichen Quelle geprüft · **[G]** Gesetz (OR, AHVG, AVIG, UVG, DBG, FamZG …)
> · **[P]** aus dem freigegebenen Bauplan · **[A]** Annahme/Festlegung des Fachexperten – darf der Inhaber
> ändern, der Bau folgt dem Text hier. **[Frage SG]** = bei der Steuerverwaltung St. Gallen zu klären,
> bis dahin gilt die [A]-Festlegung.
>
> Die Firma: GmbH im Kanton TG, ~10 Mitarbeitende, alle im Monatslohn, Zahltag 25. (Werktag davor), kein
> GAV, keine KTG, NBU trägt die Person, Pauschalspesen möglich, Überstunden nach Gesetz.
> **Quellensteuer: der erste Fall wohnt im Kanton SG** (Bewilligung B) → abgerechnet wird mit SG.
> Alle Personen und Beträge unten sind **Musterwerte**.
>
> **Nachtrag 15.12.2026 – Vereinfachung (Entscheide des Inhabers, gilt vor dem Text unten):** Vertragsabschnitte enden an A aus der Kündigung (kein Vertrag mit 0 h); `overtime_arg` gibt es nicht – EINE Lohnart `overtime` «Überstunden und Überzeit»; die Bundeswerte kommen aus `domain/payroll_federal`, nicht aus `pay_rates`; keine gestaffelten Verwaltungskosten; die QST-Anmeldung ist ein Dokument im Feld `staff.registration` (Teil `staff:qst-in`), kein Ereignis.

---

## 0 · Befunde an Plan und Durchlauf 1 (vor dem Bau zu entscheiden)

| # | Befund | Soll |
|---|---|---|
| B1 | `Rates.qst_debtor_number` und `qst_commission_pct` stehen **einmal je Gesellschaft** und beschreiben sich als «Steuerverwaltung TG». Abgerechnet wird aber mit dem **Wohnkanton** (Plan §7.5, Art. 107 DBG) – je Kanton eine Nummer und eine Provision. | Die Sätze tragen die Quellensteuer **je Kanton**: `qst: {"SG": {debtor_number, commission_pct, period}}`; Beschreibung ohne «TG». Fehlt der Eintrag für den Wohnkanton einer QST-Person → Halt «Quellensteuer SG: Abrechnungsnummer fehlt an den Sätzen». [P][A] |
| B2 | `staff_facts.tariff_warnings` warnt, wenn `qst_tariff.canton` ≠ **Kanton der Gesellschaft**; `d1_soll` A.13 Fall 6 hält dann an. Das ist seit dem Inhaber-Entscheid 15.12.2026 falsch. | Vergleich mit dem **Wohnkanton** (`payroll.canton_of`). `qst_tariff.canton` ≠ Wohnkanton → Warnung beim Speichern, **Halt** im Lauf. Wohnkanton ≠ SG → Halt «Quellensteuer <KT> ist nicht gebaut» (§5.2). [P] |
| B3 | Plan §7.5: «2 % elektronisch, 1 % sonst», «Frist 20. des Folgemonats». | **SG: 1 % immer** (seit 1.1.2022, auch in der Tarifdatei 2026: PEL = PPA = 1.00 %) und **Frist 15 Tage nach Ende der Abrechnungsperiode** (Zahlung erst auf Rechnung, innert 60 Tagen). [Q] Die Aufgabe «QST-Abrechnung» ist darum bis zum **15.** des Folgemonats fällig. |
| B4 | Der Auftrag nennt «Teilmonat 30/360 bei Ein-/Austritt»; Plan §7.3.1 und §7.4 (freigegeben) sagen: **Lohn nach Kalendertagen**, 30/360 nur für Höchstlöhne und QST-Teilmonat. | Es gilt der Plan (§1.2 unten). Will der Inhaber den Lohn auch nach 30/360 teilen, ändert sich nur `calendar_month` – die Fälle F3/F10 wären dann neu zu rechnen. [P] |
| B5 | Der Auftrag nennt «13. monatlich oder Dezember wie der Vertrag sagt». Entscheid 4 und `time_contracts.thirteenth` (Bool) kennen nur **Dezember** (anteilig bei Austritt). | 2a rechnet den 13. **nur im Dezember** (und in Durchlauf 3 bei Austritt). Monatliche Auszahlung ist nicht vorgesehen; braucht es sie, ist es ein neues Feld am Vertrag (eigener Soll-Fall). [P] |

---

## 1 · Rechenregeln

### 1.1 Lohnarten-Katalog (Tor 1, Plan §7.2)

Spalten: **Vz** Vorzeichen · **AHV/ALV/UVG** zählt zur Basis · **QST** P = periodisch, A = aperiodisch,
– = nicht · **13.** zählt zur Basis des 13. · **LA** Ziffer Lohnausweis · **R** vom System auf 0.05
gerundet. **2a** = in diesem Durchlauf gerechnet; sonst nur im Katalog (der Wächter «keine Lohnart ohne
alle Basen» gilt für alle Zeilen).

**[A2]** (Inhaber 16.12.2026): die Basis des 13. ist **EINE Quelle** – jede Zeile, deren Lohnart «13.» trägt
(`domain/payroll._base_13`). Der 13. ist ein Zwölftel der im Jahr bezahlten Monatslöhne (OR 322d, Vertrag
Ziffer 9): eine Nachzahlung im laufenden Jahr und eine Korrektur des Lohns ändern diese Löhne, also den 13.;
eine Nachzahlung für ein Vorjahr nicht (dessen 13. ist abgerechnet). Ferienentschädigung, Minusstunden und
Überstunden tragen ihn nicht – ihr Stundensatz enthält ihn schon (× 13 ÷ 12). Bonus, Zulagen, Taggeld und
Naturallohn sind keine Monatslöhne.

| Schlüssel | Wort auf dem Papier | Vz | AHV | ALV | UVG | QST | 13. | LA | R | 2a |
|---|---|---|---|---|---|---|---|---|---|---|
| `wage` | Monatslohn | + | ja | ja | ja | P | ja | 1 | ja | **ja** |
| `thirteenth` | 13. Monatslohn | + | ja | ja | ja | A | – | 1 | ja | **ja** |
| `bonus` | Bonus / Gratifikation | + | ja | ja | ja | A | nein | 3 [A] | nein (von Hand) | **ja** (Zeile von Hand) |
| `back_pay` | Nachzahlung laufendes Jahr | + | ja | ja | ja | A | **ja** [A2] | 1 | nein | **ja** |
| `back_pay_prior` | Nachzahlung Vorjahr | + | ja | ja | ja | A | nein | 3 [A] | nein | **ja** |
| `correction` | Korrektur (Lohn) | ± | ja | ja | ja | P | **ja** [A2] | 1 | nein | **ja** |
| `allowance_child` | Kinderzulage | + | nein | nein | nein | P | nein | 1 [A] | ja | **ja** |
| `allowance_education` | Ausbildungszulage | + | nein | nein | nein | P | nein | 1 [A] | ja | **ja** |
| `allowance_difference` | Differenzzahlung Familienzulage | + | nein | nein | nein | P | nein | 1 [A] | nein (Verfügung) | **ja** |
| `allowance_back_pay` | Nachzahlung Familienzulage | + | nein | nein | nein | A | nein | 1 [A] | nein | **ja** |
| `overtime` | Überstunden | + | ja | ja | ja | A | nein | 1 | ja | 2b |
| `overtime_arg` | Überzeit (ArG) | + | ja | ja | ja | A | nein | 1 | ja | 2b |
| `sick_pay` | Lohnfortzahlung Krankheit | + | ja | ja | ja | P | ja | 1 | ja | 2b |
| `no_pay` | Lohn entfällt | − | ja | ja | ja | P | ja | 1 | ja | 2b |
| `accident_allowance` | Unfalltaggeld | + | nein | nein | nein | P | nein | 1 | ja | 2b |
| `holiday_pay` | Ferienentschädigung | + | ja | ja | ja | A | nein | 1 [A] | ja | 3 |
| `benefit_car` | Privatanteil Geschäftsauto | + (Basis) / − (nach Netto) | ja | ja | ja | P | nein | 2.2 | ja | 2b |
| `expenses` | Spesen | + nach Netto | nein | nein | nein | – | nein | 13.1.1 | nein | 2b |
| `flat_expenses` | Pauschalspesen | + nach Netto | nein | nein | nein | – | nein | 13.2.x | nein | 2b |
| `advance` | Vorschuss / Rückzahlung | ± nach Netto | nein | nein | nein | – | nein | – | nein | **ja** |
| `ded_ahv` | AHV/IV/EO | − | – | – | – | – | – | 9 | ja | **ja** |
| `ded_alv` | ALV | − | – | – | – | – | – | 9 | ja | **ja** |
| `ded_nbu` | NBU | − | – | – | – | – | – | 9 | ja | **ja** |
| `ded_bvg` | Pensionskasse (BVG) | − | – | – | – | – | – | 10.1 | nein (Liste) | **ja** |
| `ded_qst` | Quellensteuer | − | – | – | – | – | – | 12 | ja | **ja** |

Die LA-Ziffern prüft der Fachexperte Feld für Feld in Durchlauf 3 (Lohnausweis); hier nur, damit jede
Lohnart alle Basen hat. Familienzulagen sind AHV-, ALV- und UVG-frei, aber **quellensteuerpflichtig** [G]
(Art. 84 DBG, KS 45: Familienzulagen gehören zum quellensteuerpflichtigen Bruttolohn).

### 1.2 Reihenfolge der Rechnung (je Person und Monat M)

1. **Vertragsabschnitte** im Monat aus `time_contracts` (Stichtage, Austritt = 0 h). Kein Lohnvertrag im
   Monat → keine Abrechnung.
2. **Grundlohn** je Abschnitt: `round5(monthly_wage × Kalendertage des Abschnitts ÷ Kalendertage von M)`
   (`calendar_month`) [P]. Ganzer Monat ohne Wechsel: genau `monthly_wage`, ohne Division.
3. **Familienzulagen** je bestätigter `allowance` (Kind/Ausbildung aus den Sätzen, Differenz aus der
   Angabe): **der Anspruch gilt je ganzer Monat** (A3, Inhaber 16.12.2026, FamZG Art. 3, FamZV Art. 1) –
   ab dem Monat, in dem er entsteht (Geburtsmonat), bis Ende des Monats, in dem er erlischt; die
   Kinderzulage endet von selbst im Monat des 16. Geburtstags (erwerbsunfähig: 20.), die
   Ausbildungszulage spätestens im Monat des 25. (`staff_facts.allowance_end`, aus dem Geburtsdatum);
   danach Ausbildungszulage nur, wenn sie gemeldet ist (`payroll_time.month_claim`). Voller
   Monatsbetrag, wenn die Anstellung den ganzen Monat deckt; nur bei Ein- oder Austritt anteilig
   `round5(Betrag × days_360 ÷ 30)` [A – Frage an die FAK TG]. Voraussetzung: Monatslohn bei Vertrag
   ≥ `allowance_min_wage_month` (640) [Q]. Massgebend sind die Sätze des **Arbeitgeberkantons TG**, auch
   für eine Person mit Wohnsitz SG [G] FamZG Art. 12 Abs. 2.
4. **Zeilen von Hand** (`pay_lines`) des Monats, nicht zurückgenommen.
5. **13. Monatslohn** – nur im **Dezember** und nur mit `thirteenth = true`:
   `round5(Summe der gerundeten Grundlöhne (Schritt 2) des Kalenderjahres bei dieser Gesellschaft ÷ 12)`
   [P]. Grundlöhne vor dem 1.1.2027 zählen nie (Entscheid 11). Gab es im Jahr Abschnitte mit und ohne
   `thirteenth`, zählen nur die Grundlöhne der Abschnitte mit `true` [A]. **[C1]** (24.12.2026): es entscheidet
   die **Basis des Jahres**, nicht der Vertrag im Dezember – wer am 1.7. auf «ohne 13.» wechselt, bekommt im
   Dezember 6/12 (`6 × 6'700 ÷ 12 = 3'350.00`, Zusatz «40200.00 ÷ 12»). Abgezogen wird, was im Jahr schon als 13.
   bezahlt ist (`sums.thirteenth`): Austritt 31.3., Wiedereintritt 1.7. → März 1'675.00, Dezember
   `9 × 6'700 ÷ 12 − 1'675.00 = 3'350.00`.
6. **Bruttolohn** = Summe aller Lohnarten mit Vorzeichen, die nicht «nach Netto» sind (inkl. Zulagen).
7. **Basen** (je Lohnart aus dem Katalog), dann **Altersregeln** (1.3), **Rentner-Freibetrag** (1.4),
   **Höchstlöhne kumuliert** (1.5).
8. **Abzüge der Person**: AHV/IV/EO, ALV, NBU, BVG, QST (1.6–1.8).
9. **Nettolohn** = Bruttolohn − Abzüge.
10. **Nach Netto**: Spesen, Pauschalspesen (2b), Vorschuss/Rückzahlung.
11. **Auszahlung** = Nettolohn + Nach-Netto-Zeilen. **< 0 → Halt** «Die Auszahlung wäre negativ, es fehlen CHF X …»
    mit dem Ausweg (§5.2, [L2]); = 0
    ist zulässig (keine Zahlung in der pain.001).
12. **Arbeitgeberbeiträge** (1.9) – stehen in `wage_slips.slip`, nicht als Abzug.

### 1.3 Altersregeln (`domain/payroll.ages`, EINE Stelle)

| Regel | Soll |
|---|---|
| AHV/IV/EO-Beginn | ab **1.1. des Jahres nach dem 17. Geburtstag** [G] AHVG Art. 3 Abs. 2 lit. a. Vorher: AHV-Basis 0, **auch ALV 0 und FAK 0** (ALV und FAK folgen der AHV-Pflicht) [G] AVIG Art. 2. UVG gilt ab dem ersten Tag. |
| Referenzalter | Männer 65; Frauen Jg. ≤ 1960: 64; 1961: 64 J. + 3 Mt.; 1962: + 6 Mt.; 1963: + 9 Mt.; ab 1964: 65 [G] AHVG Art. 21 (AHV 21). Erreicht am Tag des entsprechenden Geburtstags (bei + n Monaten: Geburtsdatum + Jahre + n Monate; gibt es den Tag nicht, der letzte des Monats). |
| ALV-Ende | ALV-Basis 0 **ab dem Monat nach** Erreichen des Referenzalters [P]. |
| Freibetrag | ab dem Monat nach Erreichen des Referenzalters (1.4) [P]. |
| BVG | endet nach dem Reglement der Kasse – das System rechnet nichts: es gilt die `bvg`-Angabe (0 = keine). Warnung, wenn ein Betrag > 0 nach dem Referenzalter steht [A]. |
| NBU/BU | altersunabhängig. |

| # | Person | Tag | Ergebnis |
|---|---|---|---|
| A1 | geb. 20.8.2010 | Jan–Dez 2027 | keine AHV/ALV/FAK; AHV ab **1.1.2028** |
| A2 | geb. 31.12.2009 | Jan 2027 | 17 am 31.12.2026 → AHV ab **1.1.2027** |
| A3 | Mann geb. 15.3.1961 | 2027 | Referenzalter 15.3.2026 → ganzes Jahr Freibetrag, keine ALV |
| A4 | Frau geb. 10.4.1962 | | Referenzalter 64 J. 6 Mt. = **10.10.2026** → Freibetrag/kein ALV ab Nov 2026 |
| A5 | Frau geb. 31.8.1963 | | 64 J. 9 Mt. = 31.5.2028 → ALV bis Mai 2028, ab Juni 2028 Freibetrag |

### 1.4 Rentner-Freibetrag

- `retiree_allowance_month` (1'400) **je Monat mit Anstellung** ab dem Monat nach dem Referenzalter;
  ein angebrochener Monat (Ein-/Austritt) zählt **ganz** [A – Frage an die Ausgleichskasse].
- **Kumuliert im Jahr, nur über die Monate mit Freibetrag** (Befund Review 15.12.2026, AHVV 6quater):
  `Basis kum (Freibetragsmonate) = max(0, AHV-pflichtig kum (Freibetragsmonate) − Freibetrag kum)`; Basis
  des Monats = `max(0, Basis kum − Basis kum bis Vormonat (Freibetragsmonate))` – **nie negativ**; die
  Monate vor dem Referenzalter zählen nicht mit (sonst minderte der Freibetrag rückwirkend Beiträge, die
  vor der Rente geschuldet waren). Ein Monat unter 1'400 gibt keinen Rest zurück; ein späterer Monat holt
  nach, was der Freibetrag kum nicht deckt. Kumuliert aus den gültigen `wage_slips` des Jahres [P].
- Verzicht (`ahv_allowance_waived`): kein Freibetrag, ab dem 1.1. des Jahres des Vertrags [P].
- FAK und VK folgen der AHV-Basis nach Freibetrag. **UVG nicht**: die NBU/BU-Basis ist der ganze Lohn [G].

### 1.5 Höchstlöhne ALV und UVG (kumuliert, 30/360)

- `days_360(von, bis)` im Monat: `min(bis.day, 30) − von.day + 1`, wobei **der letzte Tag des Monats als
  30** zählt (Februar inklusive) und ein Beginn am 31. als 30. Ganzer Monat = 30. [P][A] Mehrere Abschnitte im
  Monat zusammen **höchstens 30** (Vertragswechsel am 31.: 30 + 1 → 30) [C4].
- Plafond kum = `ceiling_year ÷ 360 × Beschäftigungstage_360 im Jahr bis Ende M` (ungerundet).
- `ALV-Basis kum = min(AHV-Basis kum, Plafond kum)`; ALV-Basis des Monats = kum − kum bis Vormonat
  (**darf negativ sein**, z. B. nach Pensumsreduktion → Rückerstattung). Ebenso UVG mit
  `UVG-pflichtig kum` und `uvg_ceiling_year`.
- Ein Jahr = ein Arbeitsverhältnis bei **dieser** Gesellschaft (Übernahme: der Januar beginnt bei 0,
  Steiner ist eine andere Arbeitgeberin – Entscheid 11) [G][P].
- Plafond ganz im Jahr = 148'200, je ganzer Monat 12'350.00.

### 1.6 Beiträge der Person

| Abzug | Basis | Betrag |
|---|---|---|
| AHV/IV/EO | AHV-Basis des Monats (1.3/1.4) | `round5(Basis × ahv_employee_pct)` |
| ALV | ALV-Basis des Monats (1.5) | `round5(Basis × alv_employee_pct)`; über dem Plafond nichts (Solidaritätsbeitrag seit 1.1.2023 abgeschafft) [G] AVIG Art. 3 |
| NBU | UVG-Basis des Monats (1.5) | `round5(Basis × uvg_nbu_pct)` – nur wenn die **vertraglichen Wochenstunden ≥ 8 h** (`weekly_minutes ≥ 480`) [G] UVV Art. 13; sonst 0 (nur BU) |
| BVG | – | `bvg.employee` der bestätigten Angabe am letzten Tag von M; **Teilmonat**: `Betrag × days_360 ÷ 30` auf **Rappen** (kaufmännisch) [A – Frage an die PK]; keine Angabe → 0 + Warnung, wenn AHV-Jahreslohn ≥ Eintrittsschwelle; dazu der **Nachtrag** (§1.6a) |
| QST | 2 | 2 |

### 1.6a Pensionskasse: der Nachtrag im Jahr [P1] (24.12.2026)

Die Kasse nennt den Betrag oft erst später. Darum gilt über das Kalenderjahr: **abgezogen ist am Ende, was die Angabe
für jeden abgerechneten Monat sagt.** Je schon abgerechnetem Monat p desselben Jahres bei derselben Gesellschaft:
`offen(p) = Betrag(p, Stand der Angabe heute am letzten Tag von p, × Tage_p ÷ 30) − schon für p abgezogen`, für Person
und Firma getrennt. Ist etwas offen, trägt die nächste Abrechnung es als **eigene Zeile** `ded_bvg` mit dem Zusatz
«Nachtrag Januar–März» (auch **negativ**, wenn der Betrag zu hoch war); die Firma in `employer.bvg`. Der Monat selbst
rechnet wie bisher. Was für welchen Monat abgezogen ist, steht in `sums.bvg_ee` · `sums.bvg_er` (Monat → Betrag, nur
≠ 0), summierbar über Abrechnungen. Ein anderes Jahr wird nie nachgetragen (sein Lohnausweis steht).

**P1-Fall**: Grundperson, Januar–März ohne Angabe; am 10.4. kommt 312.40 / 368.15 ab 1.1. → April: BVG 312.40, Nachtrag
Januar–März **937.20**, Firma 4 × 368.15 = **1'472.60**; Mai wieder 312.40. Danach auf 300.00 / 350.00 ab 1.3.
berichtigt → Juni: 300.00 und Nachtrag März–Mai **−37.20**, Firma 350.00 − 54.45 = **295.55**. Eintritt 15.1. (16 Tage),
Betrag im Februar erfasst → Nachtrag Januar 166.61.

### 1.7 Rundung

- `round5` (kaufmännisch auf 0.05) für **jede Zeile, die das System rechnet**: Grundlohn, Zulage anteilig,
  13., jeder Beitrag (Person und Firma), QST, Provision [P].
- **Nicht** gerundet: BVG (aus der Liste und anteilig auf Rappen), Zeilen von Hand, Differenzzahlung –
  darum ist der Nettolohn nicht immer ein Vielfaches von 0.05 (Fall F3). [P]
- Kumulierte Werte summieren die **gerundeten** Beträge bzw. Basen der freigegebenen Abrechnungen [P].
- Ein Satz × Basis wird **ungerundet** multipliziert und erst das Produkt gerundet.

### 1.8 Quellensteuer (Kanton SG, Monatsmodell)

Siehe §2 für die Quellenlage. Ablauf je QST-Person und Monat:

1. **Pflicht** `qst.liable` am letzten Tag von M (gebaut, `payroll.qst_liable`). Beginn: ab Monat des
   Eintritts; Ende: ab dem Monat **nach** C, Einbürgerung oder Heirat mit CH/C [G][Q].
2. **Wohnkanton** = `canton_of(private Standardanschrift)` am letzten Tag von M; ≠ SG → Halt (§5.2);
   Wechsel im Monat → Halt (§5.2).
3. **Tarifcode** = bestätigte `qst_tariff.code`; Änderungen gelten **ab Beginn des Folgemonats** [Q] SG.
4. **QST-Basis (Bruttolohn QST)** = Summe aller Lohnarten mit QST P oder A (inkl. Familienzulagen,
   ohne Spesen) – **keine** Sozialabzüge abgezogen [G] Art. 84 DBG.
5. **Satzbestimmendes Einkommen** [P]:
   - periodische Teile; im **Teilmonat** (Ein-/Austritt) `× 30 ÷ days_360` (hochgerechnet auf 30 Tage);
   - **nur mit weiterer Stelle** (`other_employment.pensum + replacement_pensum > 0`):
     `× Gesamtgrad ÷ eigenes Pensum` (Gesamtgrad = eigenes + andere, **auch über 100** [Q] FAQ zu KS 45, Ziffer 7.3.2 [R3b]);
   - der **13.** wird wie ein periodischer Teil auf den Gesamtgrad umgerechnet: Dezember 2'600 + 13. 2'600 bei 50 %
     hier und 40 % anderswo → `5'200 ÷ 50 × 90 =` **9'360**; am Austritt zuerst auf ein Jahr (d3 §1.7) [Q] KS 45
     Ziffer 6.6 Beispiele 2, 6, 7. **Offen**: Dezember nach einem Eintritt im Jahr ohne Austritt – kein Beispiel im
     Kreisschreiben; der 13. zählt unverändert (nicht auf das Jahr hochgerechnet), Frage an das Steueramt;
   - danach **+ aperiodische Teile unverändert** (Bonus, Nachzahlungen, Überstunden, Ferienentschädigung,
     Minusstunden) [Q] KS 45 Ziffer 6.6. Beispiele dort: Austritt 16.3., Lohn 3'500, Ferien 1'000, Abgang 5'000 →
     `3'500 ÷ 16 × 30 + 6'000 =` **12'562.50**; 40 % hier, 50 % anderswo, periodisch hochgerechnet 4'000 →
     `4'000 ÷ 40 × 90 =` **9'000**.
6. **Satz** aus der Tarifdatei SG: Zeile 06 mit diesem Code, `Einkommen ab ≤ E < Einkommen ab + Schritt`,
   wobei E = satzbestimmendes Einkommen **auf ganze Franken abgeschnitten** [A – Frage SG: die Stufen
   lauten «ab 5'151.00 bis 5'200.00», Rappen dazwischen sind nicht geregelt].
7. **Steuer** = `round5(QST-Basis × Satz)`; ist das kleiner als die **Mindeststeuer** der Zeile (SG 2026:
   5.00), dann die Mindeststeuer [Q] Recordformat §4.4. QST-Basis 0 → 0 (keine Mindeststeuer) [A].
8. **Warnung** (kein Halt), wenn der Code den Angaben widerspricht (gebaut: `tariff_warnings`); **Halt**,
   wenn Code-Kanton ≠ Wohnkanton (B2), Tarifdatei für SG und das Jahr fehlt, oder der Code nicht in der
   Datei steht.

### 1.9 Beiträge der Firma

| Beitrag | Basis | Betrag |
|---|---|---|
| AHV/IV/EO | AHV-Basis | `round5(Basis × ahv_employer_pct)` |
| Verwaltungskosten | **AHV-Beitrag Person + Firma** (die gerundeten Beträge) | `round5(Summe × admin_cost_pct)` [P][A] |
| ALV | ALV-Basis | `round5(Basis × alv_employer_pct)` |
| FAK | AHV-Basis | `round5(Basis × fak_pct)` |
| BU | UVG-Basis | `round5(Basis × uvg_bu_pct)` – auch unter 8 h |
| BVG | – | `bvg.employer` (Teilmonat wie bei der Person) |

### 1.10 Geringfügiger Lohn, Zahltag, Zeit

- **Geringfügig** [P §5.2]: Halt, wenn `monthly_wage × (13 ÷ 12, falls thirteenth) × Monate der Anstellung im
  Jahr ≤ low_wage_year` (2'500) – «Geringfügiger Lohn: AHV nur auf Verlangen – nicht gebaut» [A].
- **Zahltag** `payday(M)` = 25.; Samstag, Sonntag oder Feiertag der Gesellschaft → Werktag davor.
  **Ausführung** `execution_day` = Bankwerktag **vor** dem Zahltag (Bankkalender CH) [P].
  25.1.2027 Mo → Ausführung **Fr 22.1.2027**; 25.4.2027 So → Zahltag **Fr 23.4.**; 25.12.2027 Sa → Zahltag
  **Fr 24.12.**, Ausführung **Do 23.12.** [P].
- **Zeit**: 2a liest aus der Zeiterfassung **nichts** ausser den Verträgen. Fall «Januar 2027 mit Absenzen
  im Dezember 2026» → Abrechnung Januar = Monatslohn, keine Zeile aus der Zeit [P §7.6].
- Freigebbar ab dem **8.** des Monats [P].

---

## 2 · Quellensteuer St. Gallen – geprüft an der Quelle (15.12.2026)

| Punkt | Befund | Herkunft |
|---|---|---|
| Zuständig | Ansässige rechnen **direkt mit dem Wohnsitzkanton** ab (seit 1.1.2021), nach dessen Regeln – die TG-Firma rechnet für die SG-Person mit dem Kantonalen Steueramt SG, Abteilung Quellensteuer, ab. | [Q] SG FAQ; [G] Art. 107 DBG |
| Modell | **Monatsmodell** (SG ist kein Jahresmodell-Kanton; Jahresmodell nur FR, GE, TI, VD, VS). | [G] KS 45 ESTV; [A] SG nicht ausdrücklich geprüft |
| Tarifdatei – Name | `tarJJkt.zip` / `tarJJkt.txt`, für SG 2027: **`tar27sg.zip`** unter `https://www.estv2.admin.ch/qst/2027/loehne/`. **Stand 15.12.2026: SG 2027 noch nicht publiziert** (nur 2026, `tar26sg.zip` vom 11.12.2025). ESTV schaltet «in der Regel Anfang Dezember» auf. | [Q] ESTV |
| Tarifdatei – Format | Textdatei ASCII (Zeilenende CRLF), feste Breite **62 Zeichen**; Leerstellen als Leerzeichen. Recordarten: **00** Vorlauf (Kanton, Erstellungsdatum JJJJMMTT) · **06** progressive Tarife · **11** vordefinierte Kategorien (HE, ME, NO, SF) · **12** Bezugsprovision (PEL elektronisch, PPA Papier, PSP vereinfacht) · **13** Medianwert (MED, Höchstbetrag Ehegatteneinkommen Tarif C) · **99** Endrecord (Anzahl Records inkl. 00 und 99). Neu ab 2027 nur die TI-Codes W–Z. | [Q] Recordformat 2027 |
| Record 06 | Pos 1–2 `06` · 3–4 Transaktionsart (01 neu, 02 Mutation, 03 Löschung) · 5–6 Kanton · 7–16 Code (`A0N`, linksbündig) · 17–24 gültig ab JJJJMMTT · 25–33 Einkommen ab **in Rappen** · 34–42 Tarifschritt in Rappen · 43 Geschlecht (leer) · 44–45 Anzahl Kinder · 46–54 Mindeststeuer in Rappen · 55–59 Satz in **Hundertstelprozent** · 60–62 Status (leer). Immer **Monatseinkommen**; abgedeckt ab Fr. 1.00 (SG 2026: letzte Stufe ab 125'001 mit Schritt 875'000). | [Q] |
| Beispielzeile (SG 2026, echt) | `0601SGA0N       20260101000515100000005000 0000000050000887   ` = Tarif A0N, ab 1.1.2026, Einkommen 5'151.00–5'200.00, Mindeststeuer 5.00, **8.87 %** | [Q] tar26sg.txt |
| Prüfung beim Einlesen | Leser `domain/qst_tariff.parse` prüft: genau ein 00 und ein 99, Anzahl Records = Feld im 99, Kanton überall gleich, Stufen je Code lückenlos ab 1.00 (Ende = nächstes «ab»), Datum gültig ab = 1.1. des Jahres. Fehler → Dokument wird abgewiesen mit Zeilennummer. | [A] |
| Codes SG | A0–9, B0–9, C0–9 (je N/Y), H1–9, E0, G9N, L/M/N/P/Q (Grenzgänger DE) – gerechnet werden nur **A, B, C, H** (`QST_LETTERS`). | [Q] tar26sg.txt; [P] |
| Kirchensteuer | SG führt Y und N; Y ist höher (A0Y bei 6'700: 11.82 % gegen A0N 10.82 %). | [Q] |
| Bezugsprovision SG | **1 % des abzuliefernden Betrags, unabhängig von Papier oder elektronisch** (seit 1.1.2022); Tarifdatei 2026: PEL 1.00, PPA 1.00, PSP 10.00. Bedingung: rechtzeitige und vollständige Abrechnung [A – Frage SG: Kürzung bei verspäteter Abrechnung?]. Der Satz für 2027 wird aus Record 12 der Datei 2027 bestätigt; die Sätze der Gesellschaft tragen ihn trotzdem (Plan §6.3), weicht er ab → Warnung. | [Q] SG Brief 01/2022, Formular 51.2.11, tar26sg |
| Abrechnungsperiode | Formular «Abrechnungsperiode vom … bis …»; Plan rechnet **monatlich**. [Frage SG: monatlich Pflicht oder Quartal möglich bei < 10 QST-Personen?] | [A] |
| Frist | Abrechnung **bis zum 15. Tag nach Ende der Abrechnungsperiode** (Januar → 15.2.); Bezahlung **erst auf Rechnung**, innert **60 Tagen** nach Periodenende, sonst Verzugszins. Korrekturen bis Ende März des Folgejahres. | [Q] SG FAQ, Formular 51.2.11 |
| Form | (a) Papierformular **51.2.11**; (b) **eQuellensteuer** – Web-Zugang des Steueramts für KMU ohne zertifizierte Lohnsoftware (Anmeldeformular unterschrieben einreichen, Zugang per Mail); (c) ELM-QST (Swissdec) – **nicht** für uns (§5.3). **Soll 2a**: das ERP erzeugt das Dokument `pay.qst` mit den Spalten des Formulars 51.2.11; der Admin gibt es in eQuellensteuer ein oder reicht das Papier ein. [Frage SG: Datei-Upload in eQuellensteuer möglich, welches Format?] | [Q] SG eQuellensteuer, Brief 01/2022 |
| Spalten der Abrechnung | Pers.-Nr. · Geburtsdatum · Name, Vorname (alphabetisch) · BG/GBG in % (Beschäftigungsgrad / Gesamtbeschäftigungsgrad) · Gemeinde (Wohnort) · Mutation **E** Eintritt / **A** Austritt / **TW** Tarifwechsel mit Datum · Zahltagsperiode von–bis · Bruttolohn · Zulagen, Nebenleistungen · satzbestimmender Lohn · Tarif · Anzahl Kinder · Steuersatz % · Quellensteuer Fr. · Total · abzüglich 1 % Bezugsprovision · ablieferungspflichtiger Betrag. | [Q] Formular 51.2.11 |
| Anmeldung | Neue QST-Person **innert 8 Tagen ab Stellenantritt**, online-Formular oder Papier, mit Ausweis-Kopien; bei elektronischer Abrechnung auch mit der Monatsabrechnung. **Mutationen** (Zivilstand, Kinder, Wohnort, Tarif) innert **8 Tagen**. Für die Übernahme: Anmeldung **bis 8.1.2027** (neue Schuldnerin ab 1.1.2027). | [Q] SG FAQ, Mutationsformular |
| Abrechnungsnummer | SG nennt die **UID** des Arbeitgebers; ob es eine eigene SSL-Nummer gibt: [Frage SG]. Format im ERP: `CHE` + 9 Ziffern (gebaut). | [A] |
| Haftung | Arbeitgeber haftet verschuldensunabhängig (Art. 88 Abs. 3 DBG) → ohne bestätigten Tarif, Datei, `other_employment` und Wohnkanton **Halt** (Plan §18). | [G] |

**Fragen an das Kantonale Steueramt SG, Abteilung Quellensteuer** (ksta.quest@sg.ch, 058 229 48 22), vom
Inhaber bis 5.1.2027 zu klären (Plan §15.6):
1. Abrechnungsnummer: UID oder eigene Schuldnernummer?
2. Abrechnungsperiode für einen Arbeitgeber mit einer QST-Person: monatlich oder Quartal?
3. eQuellensteuer: Upload einer Datei möglich (welches Format) oder nur Eingabe?
4. Bezugsprovision 2027 weiterhin 1 % – wird sie bei verspäteter Abrechnung gestrichen?
5. Tarifstufe bei Rappen (z. B. satzbestimmend 5'200.50): abschneiden auf ganze Franken richtig?
6. Rundung der Quellensteuer je Person: auf 0.05 oder auf den Rappen?
7. Tarif 2027 für den ersten Fall (Code bestätigen; Verfügung oder eigene Einstufung genügt).

---

## 3 · Gemeinsame Annahmen der Fälle

Sätze ab 1.1.2027 (Gesellschaft TG): **AHV 5.30/5.30 % [Q]** · **ALV 1.10/1.10 % bis 148'200 [Q]** ·
**NBU 1.25 % Person [A, Suva-Verfügung]** · **BU 0.90 % Firma [A]** · **FAK 1.60 % Firma [A, FAK-Verfügung]**
· **VK 1.80 % der AHV-Beiträge [A]** · UVG-Höchstlohn 148'200 [Q] · Kinderzulage 215, Ausbildungszulage 280
[Q] · Mindestlohn Zulagen 640 · Freibetrag 1'400 [Q] · Normalarbeitszeit 42.5 h (2'550 Min.).
QST-Sätze aus **tar26sg.txt (2026)** als Platzhalter [A] – mit der Datei 2027 werden F9–F11 neu
eingesetzt (Rechenweg bleibt).

Kurzform in den Tabellen: Basis × Satz = Betrag (Betrag mit `round5`, Zwischenwert ungerundet in Klammern).

---

## 4 · Durchgerechnete Fälle

### F1 · Vollzeit, ganzer Monat (2a)
Januar 2027 · 100 % · 6'700.00 · 13. ja · CH, 30 J. · BVG 312.40 / 368.15.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| **Bruttolohn** | | | **6'700.00** |
| AHV/IV/EO | 6'700.00 | 5.30 % | −355.10 |
| ALV | 6'700.00 | 1.10 % | −73.70 |
| NBU | 6'700.00 | 1.25 % | −83.75 (83.75) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−824.95** |
| **Nettolohn = Auszahlung** | | | **5'875.05** |

Firma: AHV 355.10 · VK (710.20 × 1.8 % = 12.7836) 12.80 · ALV 73.70 · FAK (6'700 × 1.6 %) 107.20 · BU
(6'700 × 0.9 %) 60.30 · BVG 368.15 = **977.25**. Kumuliert: ALV-/UVG-Lohn 6'700.00 (Plafond 12'350.00).
Zahltag Mo 25.1.2027, Ausführung Fr 22.1.2027.

### F2 · Teilzeit 80 % (2a)
Januar 2027 · 2'040 Min. (80.0 %) · 5'360.00 · BVG 240.10 / 280.00.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 5'360.00 |
| **Bruttolohn** | | | **5'360.00** |
| AHV/IV/EO | 5'360.00 | 5.30 % | −284.10 (284.08) |
| ALV | 5'360.00 | 1.10 % | −58.95 (58.96) |
| NBU | 5'360.00 | 1.25 % | −67.00 |
| BVG | | | −240.10 |
| **Abzüge** | | | **−650.15** |
| **Auszahlung** | | | **4'709.85** |

Firma: AHV 284.10 · VK (568.20 × 1.8 % = 10.2276) 10.25 · ALV 58.95 · FAK (85.76) 85.75 · BU (48.24) 48.25 ·
BVG 280.00 = **767.30**. Papier: «80 % · 34 h · bei 100 % = 6'700.00».

### F3 · Eintritt am 15. mit Kind (2a)
Eintritt **15.1.2027** · 100 % · 6'700.00 · Kinderzulage verfügt ab 15.1. · BVG-Liste 312.40 / 368.15.
Tage: Kalender 17/31 · 30/360: 30 − 15 + 1 = **16**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn 15.–31.1. | 6'700.00 × 17/31 | | 3'674.20 (3'674.1935) |
| Kinderzulage 16/30 | 215.00 × 16/30 | | 114.65 (114.6667) |
| **Bruttolohn** | | | **3'788.85** |
| AHV/IV/EO | 3'674.20 | 5.30 % | −194.75 (194.7326) |
| ALV | 3'674.20 | 1.10 % | −40.40 (40.4162) |
| NBU | 3'674.20 | 1.25 % | −45.95 (45.9275) |
| BVG 16/30 | 312.40 × 16/30 | | −166.61 (166.6133, Rappen) |
| **Abzüge** | | | **−447.71** |
| **Auszahlung** | | | **3'341.14** |

Plafond kum ALV/UVG 148'200 ÷ 360 × 16 = 6'586.67 > 3'674.20 → kein Kappen. Firma: AHV 194.75 · VK
(389.50 × 1.8 % = 7.011) 7.00 · ALV 40.40 · FAK (58.787) 58.80 · BU (33.0678) 33.05 · BVG (196.3467) 196.35 =
**530.35**. Aufgaben: Anmeldung AHV · PK · FAK (Plan §10).

### F4 · Kinder- und Ausbildungszulage (2a)
Januar 2027 · wie F1 · Kind 1 geb. 4.5.2015 (`child`) · Kind 2 geb. 2.2.2009, in Ausbildung (`education`).

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Kinderzulage (Lea, 2015) | | | 215.00 |
| Ausbildungszulage (Noah, 2009) | | | 280.00 |
| **Bruttolohn** | | | **7'195.00** |
| AHV/IV/EO · ALV · NBU | 6'700.00 | wie F1 | −355.10 · −73.70 · −83.75 |
| BVG | | | −312.40 |
| **Abzüge** | | | **−824.95** |
| **Auszahlung** | | | **6'370.05** |

Zulagen gehen in keine Sozialversicherungsbasis; Firma wie F1 = **977.25**. Die Zulagen bekommt die Firma
von der FAK zurück (nicht Teil der Abrechnung).

### F5 · Jugendlicher unter dem AHV-Alter (2a)
Januar 2027 · geb. **20.8.2010** · 40 % (1'020 Min. = 17 h) · 2'400.00 · 13. ja · keine BVG-Angabe (unter der
Eintrittsschwelle und unter 18 – keine Warnung [A]).

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 2'400.00 |
| **Bruttolohn** | | | **2'400.00** |
| AHV/IV/EO | 0.00 (AHV ab 1.1.2028) | | 0.00 |
| ALV | 0.00 | | 0.00 |
| NBU | 2'400.00 (≥ 8 h) | 1.25 % | −30.00 |
| **Auszahlung** | | | **2'370.00** |

Firma: nur BU 2'400 × 0.9 % = **21.60**. Auf dem Papier steht die Zeile AHV mit «nicht pflichtig bis
31.12.2027» statt eines Betrags [A].

### F6 · Rentner mit Freibetrag (2a)
Januar 2027 · Mann geb. 15.3.1961 (Referenzalter 15.3.2026) · 50 % · 3'350.00 · BVG keine.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 3'350.00 |
| **Bruttolohn** | | | **3'350.00** |
| AHV/IV/EO | 3'350.00 − 1'400.00 = 1'950.00 | 5.30 % | −103.35 |
| ALV | 0.00 (nach Referenzalter) | | 0.00 |
| NBU | 3'350.00 (ganzer Lohn) | 1.25 % | −41.90 (41.875) |
| **Abzüge** | | | **−145.25** |
| **Auszahlung** | | | **3'204.75** |

Firma: AHV 103.35 · VK (206.70 × 1.8 % = 3.7206) 3.70 · ALV 0 · FAK (1'950 × 1.6 %) 31.20 · BU (30.15) 30.15 =
**168.40**. Kumuliert: Freibetrag 1'400, AHV-Basis 1'950.

**F6b – derselbe mit Verzicht** (`ahv_allowance_waived`): AHV 3'350.00 × 5.3 % = −177.55, NBU −41.90 → Abzüge
−219.45, **Auszahlung 3'130.55**; Firma AHV 177.55 · VK (355.10 × 1.8 % = 6.3918) 6.40 · FAK 53.60 · BU 30.15 =
**267.70**.

### F7 · Über dem ALV-Höchstlohn im Jahresverlauf (2a)
Ganzes Jahr 2027 · 100 % · **12'000.00** · 13. ja · BVG 640.00 / 760.00.

**Januar**: Plafond kum 12'350 > 12'000 → voll.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 12'000.00 |
| AHV/IV/EO · ALV · NBU | 12'000.00 | 5.3 · 1.1 · 1.25 % | −636.00 · −132.00 · −150.00 |
| BVG | | | −640.00 |
| **Auszahlung** | | | **10'442.00** |

Firma Januar: AHV 636.00 · VK (1'272 × 1.8 % = 22.896) 22.90 · ALV 132.00 · FAK 192.00 · BU 108.00 · BVG 760.00
= **1'850.90**. Februar bis November gleich (AHV kum Nov 132'000 < Plafond kum 135'850).

**Dezember**: 13. = (12 × 12'000) ÷ 12 = 12'000.00. AHV kum 156'000; Plafond kum 148'200; ALV-Basis kum bis Nov
132'000 → **ALV-/UVG-Basis Dezember = 148'200 − 132'000 = 16'200.00**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 12'000.00 |
| 13. Monatslohn | | | 12'000.00 |
| **Bruttolohn** | | | **24'000.00** |
| AHV/IV/EO | 24'000.00 | 5.30 % | −1'272.00 |
| ALV | 16'200.00 (Höchstlohn) | 1.10 % | −178.20 |
| NBU | 16'200.00 (Höchstlohn) | 1.25 % | −202.50 |
| BVG | | | −640.00 |
| **Abzüge** | | | **−2'292.70** |
| **Auszahlung** | | | **21'707.30** |

Firma Dezember: AHV 1'272.00 · VK (2'544 × 1.8 % = 45.792) 45.80 · ALV 178.20 · FAK 384.00 · BU (16'200 ×
0.9 %) 145.80 · BVG 760.00 = **2'785.80**. Jahr: ALV-Lohn 148'200.00, ALV Person 11 × 132.00 + 178.20 =
1'630.20 (= 148'200 × 1.1 %). Papier: «ALV-Lohn kumuliert 148'200.00 (Höchstlohn erreicht)».

### F8 · 13. im Dezember bei Eintritt im Juli (2a)
Eintritt **1.7.2027** · 100 % · 6'700.00 · 13. ja · BVG 312.40 / 368.15.
13. = (6 × 6'700.00) ÷ 12 = **3'350.00**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| 13. Monatslohn (Juli–Dezember) | 40'200.00 ÷ 12 | | 3'350.00 |
| **Bruttolohn** | | | **10'050.00** |
| AHV/IV/EO | 10'050.00 | 5.30 % | −532.65 (532.65) |
| ALV | 10'050.00 | 1.10 % | −110.55 |
| NBU | 10'050.00 | 1.25 % | −125.65 (125.625) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−1'081.25** |
| **Auszahlung** | | | **8'968.75** |

Plafond kum Dez (180 Tage) 74'100 > AHV kum 43'550 → kein Kappen. Firma: AHV 532.65 · VK (1'065.30 × 1.8 % =
19.1754) 19.20 · ALV 110.55 · FAK (160.80) 160.80 · BU (90.45) 90.45 · BVG 368.15 = **1'281.80**.

### F9 · Quellensteuer SG, ganzer Monat (2a)
Januar 2027 · Bewilligung B, ledig, keine Kinder, keine Landeskirche · `other_employment` 0/0 · Wohnkanton
**SG** · Tarif **A0N** · 100 % · 5'200.00 · 13. ja · BVG 225.00 / 260.00.
Satzbestimmend = 5'200 (periodisch, keine weitere Stelle, ganzer Monat) → Stufe **5'151–5'200: 8.87 %** [A:
Satz 2026].

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 5'200.00 |
| **Bruttolohn** | | | **5'200.00** |
| AHV/IV/EO | 5'200.00 | 5.30 % | −275.60 |
| ALV | 5'200.00 | 1.10 % | −57.20 |
| NBU | 5'200.00 | 1.25 % | −65.00 |
| BVG | | | −225.00 |
| Quellensteuer SG A0N | 5'200.00 (satzbest. 5'200.00) | 8.87 % | −461.25 (461.24) |
| **Abzüge** | | | **−1'084.05** |
| **Auszahlung** | | | **4'115.95** |

Firma: AHV 275.60 · VK (551.20 × 1.8 % = 9.9216) 9.90 · ALV 57.20 · FAK 83.20 · BU 46.80 · BVG 260.00 =
**732.70**.
**QST-Abrechnung SG Januar 2027** (einzige Person): Bruttolohn 5'200.00 · Zulagen 0.00 · satzbestimmend 5'200.00 ·
A0N · 0 Kinder · 8.87 % · 461.25 · BG 100 % / GBG 100 % · Mutation **E 1.1.2027** (neue Schuldnerin) ·
Zahltagsperiode 1.1.–31.1.2027. Total 461.25 · Bezugsprovision 1 % = round5(4.6125) **4.60** · abzuliefern
**456.65**. Frist **15.2.2027**; Zahlung auf Rechnung.

### F10 · Quellensteuer SG, Eintritt am 15. (2a)
Eintritt **15.3.2027** · sonst wie F9. Tage 17/31 (Lohn), 16 (30/360).

- Monatslohn = round5(5'200 × 17/31 = 2'851.6129) = **2'851.60**
- satzbestimmend = 2'851.60 × 30 ÷ 16 = **5'346.75** → abgeschnitten 5'346 → Stufe **5'301–5'350: 9.12 %**
- QST = round5(2'851.60 × 9.12 % = 260.0659) = **260.05**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn 15.–31.3. | 5'200.00 × 17/31 | | 2'851.60 |
| **Bruttolohn** | | | **2'851.60** |
| AHV/IV/EO | 2'851.60 | 5.30 % | −151.15 (151.1348) |
| ALV | 2'851.60 | 1.10 % | −31.35 (31.3676) |
| NBU | 2'851.60 | 1.25 % | −35.65 (35.645) |
| BVG 16/30 | 225.00 × 16/30 | | −120.00 |
| Quellensteuer SG A0N | 2'851.60 (satzbest. 5'346.75) | 9.12 % | −260.05 |
| **Abzüge** | | | **−598.20** |
| **Auszahlung** | | | **2'253.40** |

Firma: AHV 151.15 · VK (302.30 × 1.8 % = 5.4414) 5.45 · ALV 31.35 · FAK (45.6256) 45.65 · BU (25.6644) 25.65 ·
BVG (138.6667) 138.67 = **397.92**. Abrechnung: Mutation **E 15.3.2027**, Zahltagsperiode 15.3.–31.3.;
Aufgabe «QST-Anmeldung SG» fällig **23.3.2027** (8 Tage).

### F11 · Quellensteuer SG, 13. im Dezember (2a)
Dezember 2027 · wie F9, ganzes Jahr angestellt · 13. = 12 × 5'200 ÷ 12 = **5'200.00** (aperiodisch).
satzbestimmend = 5'200.00 (periodisch) + 5'200.00 (aperiodisch, unverändert) = **10'400.00** → Stufe
**10'351–10'400: 14.35 %**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 5'200.00 |
| 13. Monatslohn | | | 5'200.00 |
| **Bruttolohn** | | | **10'400.00** |
| AHV/IV/EO | 10'400.00 | 5.30 % | −551.20 |
| ALV | 10'400.00 | 1.10 % | −114.40 |
| NBU | 10'400.00 | 1.25 % | −130.00 |
| BVG | | | −225.00 |
| Quellensteuer SG A0N | 10'400.00 (satzbest. 10'400.00) | 14.35 % | −1'492.40 |
| **Abzüge** | | | **−2'513.00** |
| **Auszahlung** | | | **7'887.00** |

Firma: AHV 551.20 · VK (1'102.40 × 1.8 % = 19.8432) 19.85 · ALV 114.40 · FAK 166.40 · BU 93.60 · BVG 260.00 =
**1'205.45**. Abrechnung: Bruttolohn 10'400.00, davon aperiodisch 5'200.00 im Feld «Zulagen, Nebenleistungen»
[A – Frage SG, wohin der 13. gehört].

### F12 · NBU unter 8 Stunden (2a)
Januar 2027 · 15 % (383 Min. = 6.38 h) · 1'005.00 · 13. ja · keine BVG.
Geringfügig? 1'005 × 13/12 × 12 = 13'065 > 2'500 → nein.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 1'005.00 |
| AHV/IV/EO | 1'005.00 | 5.30 % | −53.25 (53.265) |
| ALV | 1'005.00 | 1.10 % | −11.05 (11.055) |
| NBU | – (unter 8 h) | | 0.00 |
| **Auszahlung** | | | **940.70** |

Firma: AHV 53.25 · VK (106.50 × 1.8 % = 1.917) 1.90 · ALV 11.05 · FAK (16.08) 16.10 · BU (9.045) 9.05 = **91.35**.
Hinweis in der Vorschau: «Unter 8 h je Woche – nicht gegen Nichtberufsunfall versichert» [A].

### F13 · Pauschalspesen (Soll für **2b**, nicht in 2a gebaut)
Januar 2027 · wie F1 · `flat_expenses` 200.00 `small` · Spesenreglement genehmigt.
Bruttolohn 6'700.00 · Abzüge −824.95 · Nettolohn 5'875.05 · **+ Pauschalspesen 200.00** (keine Basis, nach Netto)
· **Auszahlung 6'075.05**. Firma wie F1 = 977.25. Monat ganz ohne Arbeit (nur Ferien/Krankheit) → Pauschale 0 [P].

### F14 · Überstunden-Auszahlung (Soll für **2b**)
Februar 2027 · wie F1 · Buchung `payout` 10 h im Januar, kein Ausschluss, Gruppe `industry`.
Stundensatz = 6'700 × 13 ÷ (42.5 × 52) = 39.411765 · Zeile = round5(10 × 39.411765 × 1.25 = 492.6471) = **492.65**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Überstunden 10.00 h × 39.4118 × 125 % | | | 492.65 |
| **Bruttolohn** | | | **7'192.65** |
| AHV/IV/EO | 7'192.65 | 5.30 % | −381.20 (381.2105) |
| ALV | 7'192.65 | 1.10 % | −79.10 (79.1192) |
| NBU | 7'192.65 | 1.25 % | −89.90 (89.9081) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−862.60** |
| **Auszahlung** | | | **6'330.05** |

Firma: AHV 381.20 · VK (762.40 × 1.8 % = 13.7232) 13.70 · ALV 79.10 · FAK (115.0824) 115.10 · BU (64.7339) 64.75 ·
BVG 368.15 = **1'022.00**. Überstunden zählen nicht für den 13. (der Stundensatz enthält ihn schon).

### F15 · Austritt mit Ferienentschädigung (Soll für **Durchlauf 3**)
Austritt **31.3.2027** · wie F1 · Feriensaldo +42.5 h (5 Tage) · Schlussabrechnung (`final`).
Ferienentschädigung = 42.5 h × 6'700 × 13 ÷ (42.5 × 52) = **1'675.00** (exakt; ohne Zuschlag).
13. anteilig = 3 × 6'700 ÷ 12 = **1'675.00**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Ferienentschädigung 42.50 h | | | 1'675.00 |
| 13. Monatslohn (Jan–März) | 20'100.00 ÷ 12 | | 1'675.00 |
| **Bruttolohn** | | | **10'050.00** |
| AHV/IV/EO · ALV · NBU | 10'050.00 | | −532.65 · −110.55 · −125.65 |
| BVG | | | −312.40 |
| **Abzüge** | | | **−1'081.25** |
| **Auszahlung** | | | **8'968.75** |

Firma = **1'281.80** (wie F8). Plafond kum 37'050 > AHV kum 30'150. Zahlbar mit dem Austritt (OR 339).

### F16 · Januar mit Zeit aus Dezember (2a, ohne Zahlen)
Person mit Absenz «Krankheit» 15.–31.12.2026 und Überstundensaldo aus 2026. Abrechnung Januar 2027 = F1, **keine
Zeile aus der Zeit**, keine Warnung über Dezember [P §7.6, Entscheid 11].

### F17 · Halt-Fälle (2a) – je Person ein Satz, die übrigen laufen
| Lage | Satz |
|---|---|
| QST-Person, Wohnkanton ZH | «Quellensteuer ZH ist nicht gebaut – nur SG.» |
| QST-Person ohne private Anschrift | «Wohnkanton fehlt – private Anschrift über die Suche wählen.» |
| `qst_tariff.canton` = TG, Wohnkanton SG | «Der Tarif nennt TG, die Person wohnt in SG.» |
| Tarifdatei SG 2027 fehlt | «Die Quellensteuer-Tarifdatei SG 2027 fehlt an der Gesellschaft.» |
| Tarif C ohne `spouse` | «Tarif C: Angaben zum Ehegatten fehlen.» |
| `other_employment` fehlt | «Weitere Erwerbstätigkeit fehlt – 0 eintragen, wenn keine.» |
| Monatslohn 150.00, 12 Monate | «Geringfügiger Lohn – nicht gebaut.» |
| Vorschuss 7'000 > Netto (5'875.05) | «Die Auszahlung wäre negativ, es fehlen CHF 1124.95. Ausweg: eine Zeile von Hand «Vorschuss / Rückzahlung» mit +1124.95 – die Person schuldet diesen Betrag; ein späterer Monat zieht ihn mit Minus wieder ab.» – mit der Zeile ist die Auszahlung 0.00 [L2] |
| keine Sätze für den Monat | «Für Januar 2027 fehlen die Sätze der Gesellschaft.» |

---

## 5 · Lohnabrechnung (Papier, `pay.slip`)

Pflicht [G] **OR 323b Abs. 1**: «schriftliche Abrechnung» über Lohn und Abzüge, bei jeder Zahlung;
elektronisch im Konto mit Zustimmung im Vertrag (Entscheid 20). Praxis und Nachvollziehbarkeit (Plan §1):

**Kopf**: «Lohnabrechnung» · Monat («Januar 2027», bei Schlussabrechnung «Schlussabrechnung März 2027») ·
Nr. = Nummer des Dokuments · Datum = Zahltag · **Arbeitgeberin** (Name, Rechtsform, Anschrift, UID) ·
**Person** (Name, private Anschrift) · AHV-Nr. · Funktion · Pensum («80 % · 34 h») · Eintritt/Dienstjahre ab
· bei QST: **Tarif, Satz, satzbestimmendes Einkommen, Wohnkanton** (Bescheinigung für die Person, KS 45).

**Zeilen** (Lohnart · Basis · Satz · Betrag), in dieser Reihenfolge:
1. Lohn: Monatslohn (je Abschnitt mit Zeitraum) · 13. Monatslohn · Bonus/Nachzahlung/Korrektur
2. Familienzulagen (je Kind mit Vorname)
3. **Bruttolohn**
4. Abzüge: AHV/IV/EO · ALV · NBU · Pensionskasse · Quellensteuer
5. **Total Abzüge**
6. **Nettolohn**
7. Nach Netto: Spesen · Pauschalspesen · Vorschuss/Rückzahlung
8. **Auszahlung** – darunter «Zahlbar am 25.01.2027 auf CH93 •••• •••• •••• •529 57» (IBAN gekürzt, Plan §9.1)

**Fuss (klein)**: AHV-Lohn, ALV-Lohn, UVG-Lohn **kumuliert im Jahr**; bei Rentnern «Freibetrag kumuliert»;
Ferien- und Stundensaldo **nicht** (gehören zur Zeit, 2b). Keine Arbeitgeberbeiträge auf dem Papier der Person [A].

**Wörter**: «Monatslohn», «13. Monatslohn», «Kinderzulage», «Ausbildungszulage», «Bruttolohn», «AHV/IV/EO»,
«ALV», «NBU», «Pensionskasse», «Quellensteuer», «Total Abzüge», «Nettolohn», «Pauschalspesen», «Auszahlung».
Keine Abkürzung ohne Erklärung ausser AHV/IV/EO, ALV, NBU, IBAN. Prozentsätze mit zwei Stellen («5.30 %»), Beträge
mit Tausender-Apostroph, tabellarische Zahlen.

---

## 6 · Was 2a **nicht** enthält (ausdrücklich)

- **Zeit im Lohn** (2b): Krankheit/Zürcher Skala, Karenz, Unfalltaggeld, Militär-Zähler, Überstunden- und
  Überzeit-Auszahlung (F14), Spesen und Pauschalspesen (F13), Privatanteil Geschäftsauto, **Neu-Freigeben**
  vor der Datei.
- **Austritt und Jahresende** (3): Schlussabrechnung, Ferienentschädigung (F15), Fristen, Lohnausweis, AHV-/Suva-/
  FAK-/BVG-Listen, Ferienkürzung, QST-Tarifkorrektur/NOV.
- **13. monatlich** ausbezahlt (B5).
- **Quellensteuer** anderer Kantone als SG, Jahresmodell, Grenzgänger (L–Q), Tarife D/E/G, Ersatzeinkünfte über
  den Arbeitgeber, Wohnsitz im Ausland, Kantonswechsel im Monat.
- **ELM/Swissdec**, Upload in eQuellensteuer (Admin trägt ab), E-Banking-Anbindung (pain.001 ist ein Upload).
- Geringfügiger Lohn, Lohnpfändung, gestaffelte VK, Kurzarbeit, Fremdwährung, Mutterschaft, Stundenlohn,
  Lernende (alle: Halt mit Satz, §5.2).
- **Rechnen** der BVG-Beiträge (Betrag aus der Liste), Arbeitgeberbescheinigung ALV, Buchhaltung.

In 2a gebaut (zur Abgrenzung): `wage_slips`, `pay_lines`, Rechenkern §1, QST SG §1.8/§2, Vorschau/Freigabe, Papier
§5, pain.001 (Plan §8.11), QST-Abrechnung SG (Dokument `pay.qst`, Spalten §2), Zahlungen-Liste, Aufgaben
«Lohnlauf fällig», «Zahlungsdatei/bezahlt», «QST-Abrechnung (15.)», «QST-Anmeldung/Mutation (8 Tage)»,
«AHV-Akonto (10.)».

---

## 7 · Quellen (abgerufen 15.12.2026)

- ESTV, *Aufbau und Recordformate der Quellensteuer-Tarife für den Import in Lohnbuchhaltungssysteme, gültig ab
  1.1.2027* (Fassung 23.10.2026):
  https://www.estv.admin.ch/dam/de/sd-web/RstQtKFUkAUH/qst-tarife-recordformate-loehne-2027-de.pdf
- ESTV, *Quellensteuertarife – Import in Lohnbuchhaltungssysteme* (Liste der Dateien 2027; SG 2027 noch nicht
  aufgeschaltet): https://www.estv.admin.ch/de/quellensteuertarife-import-in-lohnbuchhaltungssysteme
- ESTV, Tarifdatei SG 2026 (Sätze der Fälle F9–F11, Bezugsprovision, Medianwert):
  https://www.estv2.admin.ch/qst/2026/loehne/tar26sg.zip
- Kanton St. Gallen, Quellensteuer – Häufig gestellte Fragen (Zuständigkeit Wohnsitzkanton, Frist 15 Tage,
  Anmeldung 8 Tage, Tarifwechsel ab Folgemonat, Haftung):
  https://www.sg.ch/steuern-finanzen/steuern/steuerarten/quellensteuer/haeufig-gestellte-fragen.html
- Kanton St. Gallen, eQuellensteuer:
  https://www.sg.ch/steuern-finanzen/steuern/steuerarten/quellensteuer/equellensteuer.html
- Kanton St. Gallen, Formular 51.2.11 «Abrechnung über die Quellensteuern» (Spalten, 1 % Provision, 60 Tage):
  https://www.sg.ch/content/dam/sgch/steuern-finanzen/steuern/formulare-und-wegleitungen/quellensteuer/abrechnungsformulare-quellensteuer/51.2.11_Abrechnung_Quellensteuer_blank.pdf
- Kanton St. Gallen, *Information zur Quellensteuer ab 1. Januar 2022* (Bezugsprovision generell 1 %):
  https://www.sg.ch/content/dam/sgch/steuern-finanzen/steuern/formulare-und-wegleitungen/quellensteuer/diverse-dokumente/Brief%20SSL-Schreiben%202022%20final.pdf
- Kanton St. Gallen, Mutationsformular quellensteuerpflichtige Arbeitnehmende:
  https://www.sg.ch/content/dam/sgch/steuern-finanzen/steuern/formulare-und-wegleitungen/quellensteuer/anmeldung-und-mutationen/SG_Mutationsformular_Quellensteuerpfichtige%20Arbeitnehmende_Final.pdf
- Werte 2027 AHV/ALV/UVG/FamZ, Merkblätter AHV 2.01/2.08/6.08, StP TG: wie im Plan §16 geprüft (nicht neu abgerufen).
- Gesetze: OR 323b, 339; AHVG Art. 3, 21; AVIG Art. 2–3; UVG/UVV Art. 13 (8 h); FamZG Art. 12; DBG Art. 83–88, 107;
  ESTV Kreisschreiben Nr. 45 (Quellensteuer, Monatsmodell, aperiodische Leistungen).
