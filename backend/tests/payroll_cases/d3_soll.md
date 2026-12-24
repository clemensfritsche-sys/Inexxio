# Lohn · Durchlauf 3 «Austritt und Jahresende» · Soll (Tor 1)

> Fachexperte Lohn, 15.12.2026. Grundlage: `docs/konzept/lohn-bauplan.md` (freigegeben) §5.2, §6.7, §8.12,
> §8.13, §9.2, §10, §14; die Sätze, das Muster und die Fälle aus `d2a_soll.md` und `d2b_soll.md`; die
> Vertragsvorlage `d1_vertrag.md` (Ziffern 9, 15, 17–19); die Zeiterfassung (`docs/zeiterfassung-spezifikation.md`
> §4, `services/time_ledger.ledger`); gebaut sind 1, 2a und 2b (`domain/payroll.calc`, `domain/payroll_time`).
> **Dieses Soll gilt vor dem Code**: widerspricht der Bau einem Satz hier, ist das ein Befund, keine Doku-Korrektur.
>
> **Nicht hier**, sondern im Soll des Rechtsprüfers **`d3_recht.md`**: Kündigung und Fristen, der Austrittstag
> selbst (Vorschlag, Probezeit, Sperrfristen OR 336c), Abredeversicherung (Brief, Nachdeckung), Arbeitszeugnis,
> Rückgabe, Aufbewahrung und das Layout des Lohnausweises im Einzelnen. Dieses Soll nimmt den **Austrittstag A**
> als gegeben und rechnet ab da.
>
> Herkunft: **[Q]** an einer amtlichen oder fachlichen Quelle geprüft · **[G]** Gesetz (OR, AHVG/AHVV, AVIG,
> UVG/UVV, FamZG, DBG) · **[P]** aus dem freigegebenen Bauplan, der Vertragsvorlage oder 2a/2b · **[E]** Entscheid
> des Fachexperten mit einer Standardlösung – darf der Inhaber ändern, der Bau folgt dem Text hier.
> **[Frage n]** = offene Frage an den Inhaber (§9), bis zur Antwort gilt der Vorschlag.
>
> Entscheide des Inhabers, die hier gelten: keine KTG, Lohnfortzahlung bei Krankheit nach der Zürcher Skala ·
> NBU trägt die Person · Militär/Vaterschaft: Lohn 100 %, EO an die Firma · kein GAV · Zahltag am 25. ·
> Ferien- und Überstundensaldi aus der Übernahme = 0. Alle Personen und Beträge sind **Musterwerte**.
>
> **Nachtrag 15.12.2026 – Vereinfachung (Entscheide des Inhabers, gilt vor dem Text unten):** A kommt nur aus der Kündigung (`notice.by` auch für Aufhebung und Tod); einen Austrittsvertrag (0 h), `exit_kind`, `exit_reason` und die Aufgabe «Austritt erfassen» gibt es nicht – die Anstellung endet an A von selbst, ein Vertrag danach ist ein Wiedereintritt. Wo unten `exit_kind` steht, gilt `notice.by`. Das Stundenkonto geht in EINE Lohnart `overtime` zu 125 % (kein `overtime_arg`).

---

## 0 · Befunde an Plan, Katalog und 2a/2b (vor dem Bau zu wissen)

| # | Befund | Soll |
|---|---|---|
| B1 | Katalog: `holiday_pay` «Ferienentschädigung» Vorzeichen «+». Am Austritt kann der Feriensaldo auch **negativ** sein (zu viel bezogen). Eine zweite Lohnart für dieselbe Sache wäre ein zweiter Weg. | `holiday_pay` bekommt das Vorzeichen **±**; negativ heisst die Zeile «Ferien zu viel bezogen» [E]. |
| B2 | Ein negatives Stundenkonto am Austritt hat keine Lohnart (`overtime` ist eine Vergütung mit Zuschlag). | Neue Lohnart **`time_debit` «Minusstunden»** (−, AHV/ALV/UVG ja, QST A, 13. nein, LA 1, gerundet, built 3) [E]. |
| B3 | Katalog: `back_pay_prior` «Nachzahlung Vorjahr» LA **3**. Die Wegleitung führt Lohnnachzahlungen unter **Ziffer 4 Kapitalleistungen** (Rz 28), unregelmässige Leistungen (Bonus) unter Ziffer 3 (Rz 27). | `back_pay_prior` LA **4** [Q]. `bonus` bleibt 3. |
| B4 | Ereignis `pay.akonto` trägt nur die Periode, **keinen Betrag**; `Rates.ahv_akonto_monthly` ist nur ein Schalter (monatlich ↔ vierteljährlich). Der Ausgleich «definitive Beiträge − Akonto» lässt sich so nicht ableiten. | `pay.akonto` bekommt **`amount`** (CHF, Pflicht, aus der Akontorechnung der Kasse) [E]. Bestehende Ereignisse ohne Betrag zählen 0 und werden im Abgleich genannt. |
| B5 | Plan §8.12: Korrektur nach der Schlussabrechnung «Zeile von Hand im Nachlauf». Von Hand müsste der Admin die Differenz selbst rechnen – Fehlerquelle und ein zweiter Weg zur Rechnung. | Der **Nachlauf rechnet die Differenz selbst**: Schlussabrechnung mit der heutigen Zeit neu gerechnet minus das schon Freigegebene, je Lohnart (§1.10). Eine Zeile von Hand bleibt daneben möglich [E]. |
| B6 | Plan §5.2 nennt «Leistungen nach dem Austritt» als Halt, §8.12 erlaubt den Nachlauf. | Beides gilt, abgegrenzt: der Nachlauf ist gebaut, ausser mit einer QST-pflichtigen Zeile oder nach einem Todesfall – dann Halt (§6) [E]. |
| B7 | Die Zeiterfassung baut Ferien auch während Krankheit und Unfall auf (richtig – die Kürzung ist eine Kann-Vorschrift, OR 329b). Für die Kürzung gibt es keine Buchungsart. | Neue Buchungsart **`vacation_cut`** «Ferienkürzung OR 329b» (nur `vacation_minutes` ≤ 0, `minutes` = 0, Admin) neben `transfer` · `payout` · `correction` [E]. |
| B8 | Zahltag am 25. (Vertrag) ↔ Schlussabrechnung «freigebbar ab dem Austrittstag» (Plan). Bei einem Austritt am Monatsende käme der letzte Lohn 3–6 Tage nach dem vertraglichen Zahltag. | [Frage 2]; bis zur Antwort: **Zahltag der Schlussabrechnung = Austrittstag** (bzw. Werktag davor), OR 339 [P]. |
| B9 | Die Wegleitung zum Lohnausweis **gültig ab 1.1.2027** ist am 15.12.2026 noch nicht publiziert; gebaut wird gegen die Ausgabe **2026** (Formular 11, «Form. 11 dfi 605.040.18N»). | Vor der ersten Freigabe eines Lohnausweises 2027 (Januar 2028) die neue Wegleitung gegenlesen – Aufgabe nicht nötig, Vermerk im Rundenbericht [Q]. |
| B10 | Plan §8.13 «Ausbildungsbestätigung» als Aufgabe am Jahresende. Die Bestätigung folgt dem **Ausbildungsjahr** (meist August), nicht dem Kalenderjahr. | Nicht in 3 (§11) [E]. |

---

## 1 · Schlussabrechnung

### 1.1 Grundlagen

| Punkt | Soll | Herkunft |
|---|---|---|
| Austrittstag A | letzter Tag der Anstellung = Stichtag S des Vertrags mit 0 h **minus 1 Tag** (`time_contracts`, `exit_kind` Pflicht). Wie A zustande kommt (Frist, Sperrfrist, Probezeit): `d3_recht.md`. | [P] D1 C.1 |
| Art der Beendigung | `exit_kind`: `employee` (Person kündigt) · `company` · `mutual` · `fixed_end` · `death`. Sie entscheidet **nur** über den Abzug zu viel bezogener Ferien und Minusstunden (§1.3, §1.4) (nur `employee`, oder fristlos durch die Firma, und erst mit Bestätigung des Admins) *(Gegenrechnung 15.12.2026)*. | [P][E] |
| Welche Abrechnung | Die Abrechnung des **Monats von A** ist die Schlussabrechnung (`kind = final`); es gibt keine zweite Abrechnung dieses Monats daneben. Danach gibt es für die Person nur noch Nachläufe (§1.10). | [P §8.12] |
| Welche Zeit | Wie jede Abrechnung die Zeit von **M−1** (2b §1.0.1) **und dazu die Zeit von M bis und mit A**. So wird jeder Kalendertag genau einmal abgerechnet – der letzte Monat gleich mit. | [P §7.6][E] |
| Schlussstand | Stundenkonto **am Ende von A** (alle Buchungen bis A eingeschlossen). Ferien = **Übertrag aus dem Vorjahr + Anspruch pro rata bis A − bezogen bis A** ± Buchungen des Jahres bis A (`time_ledger.vacation_until`, aus `payroll_final.closing`) – der Anspruch des Jahres steht am 1.1. ganz auf dem Konto, am Austritt zählt nur der Teil bis A. | [G] OR 329a Abs. 3; [P] Zeiterfassung §4 |

### 1.2 Die Rechnung (Reihenfolge wie `calc`, nur die neuen Schritte)

| Schritt | Regel | Herkunft |
|---|---|---|
| 1 Lohn | Monatslohn für die Kalendertage 1. bis A: `round5(Monatslohn × Tage ÷ Kalendertage des Monats)`; A am Monatsende = ganzer Monatslohn. | [P] 2a §1.2 |
| 2 Zeit M−1 und M bis A | Krankheit, Unfall, unbezahlter Urlaub, Überstunden-Auszahlung, Pauschale wie 2b – für die Tage von M nur bis A. | [P] 2b |
| 3 Ferien am Austritt | §1.3 | |
| 4 Stundenkonto am Austritt | §1.4 | |
| 5 13. anteilig | Wenn `thirteenth`: `round5(base_13 des Jahres inkl. Schritt 1 und `no_pay` dieses Monats ÷ 12)` – **in der Schlussabrechnung, auch wenn A nicht im Dezember liegt** (Vertrag Ziffer 9: «anteilig beim Austritt mit der Schlussabrechnung»). Ferienentschädigung, Überstunden und Minusstunden mindern oder mehren ihn nicht (13. nein; der Stundensatz enthält ihn schon). | [P] d1_vertrag Z. 9; Katalog |
| 6 Familienzulagen | bis A, im Teilmonat `× days_360 ÷ 30` (gebaut). Nach A nichts. | [G] FamZG Art. 13; [P] |
| 7 Basen, Abzüge | wie 2a; Höchstlöhne ALV/UVG kumuliert mit den Beschäftigungstagen 30/360 **bis A** (§1.8); BVG `× days_360 ÷ 30`. | [P] |
| 8 QST | §1.7 | |
| 9 nach Netto | bestätigte Spesen (§1.5), Pauschale anteilig, Vorschuss/Rückzahlung von Hand. | [P] 2b §1.6 |
| 10 Auszahlung | `< 0` → Halt «Die Auszahlung wäre negativ, es fehlen CHF X. Ausweg: …» (2a §5.2). Ein Abzug nach §1.3/§1.4 ist eine **Verrechnung** mit der Lohnforderung: Warnung **«Abzug nur bis zum pfändbaren Betrag (OR 323b Abs. 2) – Existenzminimum prüfen.»**, wenn ein solcher Abzug in der Abrechnung steht. | [G] OR 323b; [E] |

**Zeile auf dem Papier** (Beispiele): «Monatslohn 1.–10.3.2027 · 6'700.00 × 10/31» · «13. Monatslohn anteilig Jan–März
· 15'561.30 ÷ 12» · «Ferienentschädigung 34:00 h × 39.4118» · «Ferien zu viel bezogen −17:00 h × 39.4118» ·
«Minusstunden −5:00 h × 39.4118» · Kopf «Schlussabrechnung – Austritt 10.3.2027».

### 1.3 Ferien am Austritt (OR 329d)

| Lage | Soll | Herkunft |
|---|---|---|
| Saldo > 0 | **Ferienentschädigung** `holiday_pay` = `round5(Saldo in Stunden × Stundensatz)`, Stundensatz = `hourly_rate` (Monatslohn × 13 ÷ (Wochenstunden × 52), ohne 13. × 12) des Vertrags am Tag A. Kein Zuschlag. Nur am Ende – während der Anstellung weist die Zeiterfassung die Auszahlung ab (gebaut). | [G] OR 329d Abs. 1–2; [P] d2a F15 |
| Saldo < 0, `exit_kind = employee` | **Abzug** `holiday_pay` negativ, gleiche Rechnung («Ferien zu viel bezogen»). | [Q] Swissmem (Rückforderung nur bei Kündigung durch die Person bzw. Vorbezug auf ihren Wunsch); [Frage 1] |
| Saldo < 0, sonst | **kein Abzug**; die Vorschau sagt: «Ferien 17:00 h zu viel bezogen – kein Abzug (Beendigung durch die Firma).» | [Q] Swissmem (Kündigung durch die Firma, Betriebsferien: keine Rückforderung); [E] |
| Ferienkürzung offen | Hat das Ferienjahr eine Kürzung nach §2 erreicht, über die noch nicht entschieden ist → **Halt** (§6): ausbezahlte Ferien holt niemand zurück. | [E] |
| Basen | AHV, ALV, UVG ja · QST **A** · 13. nein · LA **1** (Lohn, keine Austrittsentschädigung). | [P] Katalog; [Q] Wegleitung Rz 27 |

Freistellung während der Kündigungsfrist und ob Ferien darin als bezogen gelten: `d3_recht.md`. Das Lohnsystem
liest nur den Saldo am Ende von A.

### 1.4 Stundenkonto am Austritt (OR 321c)

| Lage | Soll | Herkunft |
|---|---|---|
| Konto > 0 | **ausbezahlt** wie eine 2b-Auszahlung über den ganzen Saldo: `overtime_arg` zuerst (offene Überzeit, immer 125 %), der Rest `overtime` (ebenfalls 125 % – ausbezahlt wird immer mit Zuschlag; die Schlussabrechnung rechnet die Überzeit wie die Auszahlung, `pt.overtime_due`). Keine Buchung nötig – die Schlussabrechnung liest den Schlussstand. | [G] OR 321c Abs. 3, ArG 13; [P] 2b §1.5 |
| Konto < 0, `exit_kind = employee` | **Abzug** `time_debit` = `round5(Saldo h × Stundensatz)` (ohne Zuschlag). | [Frage 1]; [E] |
| Konto < 0, sonst | kein Abzug, Satz in der Vorschau wie bei den Ferien. Was die Firma nicht zur Arbeit abrief, ist Annahmeverzug. | [G] OR 324; [E] |

### 1.5 Spesen und Pauschale

- **Spesen**: was bis zur Vorschau bestätigt ist, steht in der Schlussabrechnung (wie 2b). Eine Quittung, die erst
  danach bestätigt wird, geht in einen **Nachlauf** (§1.10) – Spesen tragen keine Basis und keine QST, darum auch für
  eine QST-Person [E].
- **Pauschale**: anteilig für 1.–A (`round5`, 2b B4); die Rücknahme «Monat ohne Arbeit» gilt auch für M−1 [P].

### 1.5a Die Zeit im Austrittsmonat

- Die Schlussabrechnung liest M−1 **und** 1.–A, **auch im Januar 2027** (vor der Übernahme gibt es nur kein M−1):
  Austritt 31.1.2027, unbezahlt 11.–15.1. → −1'546.15 (42.5 h × 36.3801), Auszahlung 10 h → 492.65.
- Ein Unfall, der erst im Austrittsmonat beginnt, trägt Lohn und Wochenstunden des Unfalltags wie jeder andere:
  Unfall 5.3., Austritt 25.3. → Wartetage 6./7.3. zu 20 %, Taggeld 8.–25.3. = 18 × 190.90; kein Halt «unter 8 h».

### 1.6 Lohnfortzahlung über den Austritt hinaus

- **Keine.** Ohne KTG endet die Lohnfortzahlung (OR 324a) mit der Anstellung; nach A rechnet das System nichts
  [G][P]. Ob die Kündigung wegen der Krankheit nichtig ist oder sich A verschiebt: `d3_recht.md` – das Lohnsystem
  liest nur den Vertrag.
- **Unfall über A hinaus**: das Taggeld zahlt ab A+1 die **Suva direkt** an die Person [G] UVG Art. 16, ATSG
  Art. 19 Abs. 2. Aufgabe «Austritt der Suva melden» (§5), Warnung in der Vorschau «Unfall dauert über den Austritt –
  ab 1.7.2027 zahlt die Suva direkt.»
- **Familienzulagen** enden mit A [G] FamZG Art. 13 (keine Weiterzahlung nach FamZV Art. 10 über die Anstellung hinaus).

### 1.7 Quellensteuer im Austrittsmonat (KS 45, SG)

- Satzbestimmend wie 2a §1.8 Schritt 5: **periodische** Teile × 30 ÷ `days_360(1., A)`, der **13. × 360 ÷ die Tage,
  für die er bezahlt ist** (Beginn der Anstellung im Jahr bis A, 30/360), dann die **aperiodischen**
  (Ferienentschädigung, Überstunden, Minusstunden) **unverändert** dazu. Austritt 15.6., 6'000 → 3'000 × 2 +
  2'750 ÷ 165 × 360 = **12'000**, A0N 2027 15.54 % → **893.55** [Q] KS 45 Ziffer 6.6 Beispiele 6 und 7
- **Was zum Vormonat gehört** (Lohn entfällt, Unfalltaggeld aus M−1) wird nicht hochgerechnet: 6'000 ohne 13.,
  Austritt 10.6., unbezahlt 24.–28.5. (−1'384.60) → 2'000 × 3 − 1'384.60 = **4'615.40**, nicht 1'846.20 [E]
- Aperiodisch [Q] KS 45 Ziffer 6.6: «Überzeit-
  entschädigungen» und «Entschädigungen von nicht bezogenen Ferienguthaben» stehen dort **namentlich** als aperiodisch
  *(R2, 24.12.2026 – die Gegenrechnung vom 15.12. las die allgemeine Regel der FAQ nach Ziffern des Lohnausweises)*. Die Periode der QST-Abrechnung richtet sich nach den Sätzen (SG vierteljährlich).
  Familienzulagen sind periodisch und werden mitgerechnet [Q].
- QST-Abrechnung der Periode: Mutation **A** mit Datum A, Zahltagsperiode 1.–A (gebaut: Spalten 51.2.11). Das ist
  zugleich die Abmeldung beim Steueramt – **keine eigene Aufgabe** [E].
- Leistungen nach A (Nachlauf mit QST-pflichtiger Zeile) → Halt (§6) [P §5.2].

### 1.8 Höchstlöhne, Freibetrag, BVG am Austritt

- Plafond kum = 148'200 ÷ 360 × Beschäftigungstage 30/360 **bis A** (gebaut über `days`); ein Austritt am 10. gibt
  10 Tage [P]. Weil die Rechnung kumuliert, gleicht die Schlussabrechnung von selbst aus – es gibt keine eigene
  «Ausgleichs»-Zeile [P §8.12 «Ausgleich Höchstlöhne/Freibetrag»].
- Rentner-Freibetrag: der angebrochene Monat zählt ganz (2a §1.4) [P].
- BVG: `Betrag × days_360 ÷ 30` auf Rappen (gebaut); ab S keine Angabe mehr. Die Freizügigkeit rechnet die PK [P].

### 1.9 Freigabe, Zahltag, Datei

| Punkt | Soll | Herkunft |
|---|---|---|
| Zahltag | = A; ist A Samstag, Sonntag oder Feiertag der Gesellschaft, der Werktag davor (`payday`-Regel auf A angewendet). | [P] OR 339; [Frage 2] |
| Freigebbar | **ab dem Zahltag** (nicht ab dem 8.), unter `locks.PAYROLL` mit der Prüfsumme wie jede Abrechnung. Davor zeigt die Vorschau sie mit «freigebbar ab 10.3.2027». | [P §8.12] |
| Zahlungsdatei | eine eigene Datei nur mit dieser Abrechnung ist erlaubt (gebaut: Datei = Abrechnungen ohne Datei); `ReqdExctnDt` = **Tag der Datei** (nie in der Vergangenheit). | [E] |
| Gewöhnlicher Lauf | Die übrigen Personen des Monats laufen wie immer ab dem 8.; die Schlussabrechnung hält den Lauf nicht auf und wird von ihm nicht mitgenommen, bevor sie freigebbar ist. | [E] |
| Lohnabrechnung (Papier) | dasselbe Papier `pay.slip`, Teil `pay:<JJJJ-MM>`, Titel «Schlussabrechnung». | [P] |

### 1.10 Korrektur nach der Schlussabrechnung – der Nachlauf

| Punkt | Soll | Herkunft |
|---|---|---|
| Vor der Datei | Neu-Freigeben (gebaut) – die Schlussabrechnung wird ersetzt. | [P] 2a |
| Nach der Datei | Aufgabe **«Nachlauf freigeben»**, sobald die heute neu gerechnete Schlussabrechnung in einem **Betrag** von dem abweicht, was schon abgerechnet ist (ein anderer Text zählt nicht). Auslöser: eine Zeile von Hand, eine Buchung, eine bestätigte Quittung nach der Datei. | [P §8.12][E] |
| Nachlauf | eine Abrechnung `kind = late` mit **den Differenzen je Lohnart**: Schlussabrechnung, wie sie heute wäre (samt allen Zeilen von Hand nach A), minus die Abrechnung in der Datei und alle früheren Nachläufe – auch Abzüge, Beiträge der Firma (samt BVG), Jahressummen und Tage. Es gibt keine zweite Rechnung; darum gilt **auf den Rappen: bisherige Abrechnungen + Nachläufe = heutige Schlussabrechnung**. Tage in der Regel 0. | [E] |
| Austritt nach der Datei des Monats | Ist der Monat schon als gewöhnliche Abrechnung bezahlt (fristlos, spät erfasst), ist diese die Grundlage: der Nachlauf trägt den Unterschied, die Tage werden negativ, der Lohn endet auf Lohnausweis und Listen am Austrittstag. | [E] |
| Monat | der **laufende Monat** (auch der Austrittsmonat selbst), höchstens **Dezember des Austrittsjahrs**: jede Forderung ist mit dem Austritt fällig (OR 339) – eine Korrektur im Januar gehört in das alte Jahr, sein Lohnausweis und seine Listen. Mehrere je Monat sind möglich; solange einer in keiner Datei steht, wird er ersetzt. Freigebbar jederzeit, Zahltag = Tag der Datei. *(Früher: frühestens der Monat nach A, einer je Monat, nicht über das Jahr.)* | [E] OR 339 |
| Zeilen von Hand | nach A nur im Monat des Nachlaufs (bzw. in der noch offenen Schlussabrechnung); jeder andere Monat wird abgewiesen und nennt den richtigen. | [E] |
| Jede Zeile einmal | Jede Abrechnung hält fest, welche Zeilen von Hand sie abrechnete; was in einer gültigen steht, kommt in keine andere. Zurücknehmen geht, solange sich diese Abrechnung noch ändert oder der Nachlauf ausgleicht. *(Prüfung 24.12.2026)* | [E] |
| Wiedereintritt | **frühestens am 1. des Folgemonats** (Abweisung am Feld `valid_from`): der Monat des Austritts gehört der Schlussabrechnung, die Tage danach würden nie bezahlt. Der erste Monat danach liest den Austrittsmonat **nicht** noch einmal: seine Absenzen und Auszahlungen stehen in der Schlussabrechnung. Ab dem ersten neuen Arbeitstag kein Nachlauf mehr: eine Korrektur ist eine Zeile im laufenden Monat. Eine Zeile aus der Zeit dazwischen, die nie abgerechnet wurde, kommt in die erste Abrechnung danach. Ein freigegebener Nachlauf ohne Datei wird bezahlt, wie er ist. | [E] |
| Austritt spät erfasst | Freigegebene Monate nach A, die in keiner Datei stehen, gelten nicht: nie bezahlt, in keiner Summe, auf keinem Ausweis. Schon bezahlte verrechnet der Nachlauf; der Lohn endet auf Lohnausweis und Listen trotzdem an A, und sie zählen nicht als Monate einer Kinderzulage. Fall: Jan–März bezahlt, April und Mai nur freigegeben, A = 31.3., erfasst 24.5. → Nachlauf **+3'072.45**. | [E] |
| Gesellschaft | die, die den Austrittsmonat abrechnete – auch wenn die Person heute bei einer anderen steht. | [E] |
| Lohnkonto | das am Tag der Zahlung gilt (für jede Abrechnung). | [E] |
| Von Hand geregelt | Was das ERP nie auszahlt (Lohn mit Quellensteuer, Tod), meldet der Admin mit Grund als geregelt: genau dieser Unterschied ist erledigt, der Lohnausweis geht mit dem, was abgerechnet ist. Ein neuer Unterschied macht ihn wieder offen. Was sich auszahlen oder mit einer Zeile ausgleichen lässt, geht diesen Weg nicht. | [E] |
| Grenzen | Halt (§6): Bruttolohn oder QST einer Person mit Quellensteuer (Spesen und Pensionskasse gehen: sie ändern die QST nicht) · Rückforderung (Auszahlung < 0) ohne ausgleichende Zeile · Austritt durch Tod (Nachlauf; die Schlussabrechnung selbst läuft gewöhnlich bis zum Todestag *(Gegenrechnung 15.12.2026)*). | [P §5.2][E] |
| Lohnausweis | Ist er schon freigegeben, macht ein Nachlauf die Aufgabe «Lohnausweis» wieder offen; Neu-Freigeben ist das **Rektifikat** (§3.6). | [Q] Rz 66a |

### 1.11 Katalog – Stand nach 3 (nur die Änderungen)

| Lohnart | Wort | ± | AHV | ALV | UVG | QST | 13. | LA | R | Bau |
|---|---|---|---|---|---|---|---|---|---|---|
| `holiday_pay` | Ferienentschädigung / Ferien zu viel bezogen | **±** | ja | ja | ja | **A** | nein | 1 | ja | 3 |
| `time_debit` | Minusstunden | − | ja | ja | ja | **A** | nein | 1 | ja | 3 (neu) |
| `back_pay_prior` | Nachzahlung Vorjahr | + | ja | ja | ja | A | nein | **4** | nein | 2a |

`kinds_problem` bleibt: jede Lohnart mit `built` ∈ {2a, 2b, 3}.

---

## 2 · Ferienkürzung (OR 329b)

| Punkt | Soll | Herkunft |
|---|---|---|
| Ferienjahr | das **Kalenderjahr** (Vertrag Ziffer 15 «je Kalenderjahr»), ab 1.1.2027 (Entscheid 11). | [P] d1_vertrag; [E] |
| Was zählt | Kalendertage der Absenzen **`krank` · `unfall` · `militaer`** × Grad (2b §1.0.3/4, dieselbe Zählung) im Ferienjahr, zusammengezählt. **Nie**: `mutter`, `vater`, `eltern`, Betreuung, `bezahlt`, `ferien`. `unbezahlt` mindert den Anspruch schon anteilig – nicht noch einmal kürzen. | [G] OR 329b Abs. 2 und 3; [E] |
| Volle Monate | `n = ⌊Tage ÷ 30⌋`. | [Q] Praxis; [E] |
| Kürzung | `max(0, n − 1) ÷ 12 × Jahresanspruch`, Jahresanspruch = Ferienwochen × Wochenminuten des Vertrags am 31.12. bzw. am Tag A; auf **ganze Minuten abgerundet** (zu Gunsten der Person). Der erste volle Monat ist frei. | [G] OR 329b Abs. 2 |
| Verschuldet (Abs. 1) | nicht gebaut – die Zeiterfassung kennt keine verschuldete Absenz (§11). | [E] |
| Vorschlag | Aufgabe «Ferienkürzung 2027 prüfen» (Admin), sobald die berechnete Kürzung **grösser** ist als die Summe der `vacation_cut` des Ferienjahres; fällig am 31.12. bzw. am Tag A, wenn früher. Der Satz nennt Tage, Monate und Minuten. | [P §8.13][E] |
| Entscheid | Der Admin bucht `vacation_cut` (`vacation_minutes` = −Differenz) **oder** eine `vacation_cut` mit 0 und Grund «nicht gekürzt» – beides erledigt die Stufe. Gekürzt ist eine Kann-Vorschrift; das System kürzt nie selbst. | [G] «kann»; [E] |
| Wirkung | Die Buchung senkt den Feriensaldo ab ihrem Tag (gebaut für Buchungen); 7-Tage-Regel gilt. | [P] |

---

## 3 · Lohnausweis (Formular 11, Wegleitung gültig ab 1.1.2026)

### 3.1 Format – Entscheid [E]

**Ein A4-Papier im amtlichen Aufbau von Formular 11**, gesetzt mit der Vorlage `services/a4.py` (Felder A–I und
Ziffern 1–15 in derselben Nummer, Reihenfolge und Wortlaut wie das Formular, weisses Papier, ganze Franken). **Kein
ELM/Swissdec, kein Ausfüllen der PDF-Vorlage der ESTV.**

Gründe:
1. **Zehn Personen**: ein Papier je Person und Jahr; ELM verlangt ein von Swissdec **zertifiziertes** Lohnprogramm –
   Zertifizierung und Pflege kosten ein Vielfaches dessen, was zehn Papiere im Jahr kosten (Plan §5.3: Swissdec/ELM
   bewusst nicht).
2. **TG und SG** verlangen keine direkte Einreichung durch den Arbeitgeber (Rz 74 nennt BS, BE, FR, JU, NE, SO, VD,
   VS); die Person legt den Ausweis ihrer Steuererklärung bei [Q].
3. Die Wegleitung erlaubt ausdrücklich den **Ausdruck aus der Lohnsoftware** auf weissem Papier (Rz 75) und den
   **Verzicht auf die Unterschrift** bei vollautomatisch erstellten Lohnausweisen (Rz 12) [Q].
4. Dieselbe Vorlage wie jedes Papier des Hauses (eine Stelle), kein PDF-Formular-Werkzeug (heute nur `pypdfium2`).
   Die Treue zum amtlichen Layout prüft `d3_recht.md`.

### 3.2 Die Felder A–I

| Feld | Inhalt | Quelle | Herkunft |
|---|---|---|---|
| A | «Lohnausweis» angekreuzt (nie Rentenbescheinigung) | fest | [Q] |
| C | AHV-Nr. (756.xxxx.xxxx.xx) · Geburtsdatum | `staff_facts.at` `ahv_number`, Person `date_of_birth` | [Q] Rz 6 |
| D | Kalenderjahr | Jahr | [Q] Rz 7 |
| E | Lohnperiode **von – bis**: genaues Ein- und Austrittsdatum, sonst 1.1./31.12. | erster Vertrag mit Lohn im Jahr bzw. 1.1. · A bzw. 31.12. | [Q] Rz 8 |
| F | Unentgeltliche Beförderung Wohn–Arbeitsort: Kreuz | angekreuzt, sobald Ziffer 2.2 einen Betrag trägt (Geschäftsauto, seit Buchhaltung 1a) | [Q] Rz 9; [Frage 5] |
| G | Kantine/Lunch-Checks: Kreuz | heute **nie** | [Q] Rz 10; [Frage 5] |
| H | Name, Vorname, Adresse der Person | private Standardanschrift am Tag der Freigabe | [Q] Rz 11 |
| I | Ort und Datum, Arbeitgeber (Name, genaue Anschrift), zuständige Person und Telefon; **keine Unterschrift** (vollautomatisch) | eigene Gesellschaft der Anstellung; zuständige Person = wer freigibt; Telefon der Gesellschaft | [Q] Rz 12; [E] |

### 3.3 Die Ziffern 1–15 – woher jede kommt

Gelesen werden **die gültigen `wage_slips` der Person, deren Zahltag im Jahr liegt** (Zuflussprinzip, Rz 7),
inklusive Schlussabrechnung und Nachläufe; je Zeile entscheidet der **LA-Schlüssel des Katalogs**.

| Ziffer | Inhalt | Summe aus | Herkunft |
|---|---|---|---|
| 1 | Lohn | alle Zeilen LA 1: `wage`, `thirteenth`, `back_pay`, `correction`, `allowance_*`, `overtime`, `overtime_arg`, `no_pay`, `holiday_pay`, `time_debit` | [Q] Rz 13–15 (alle Zulagen, 13. in Ziffer 1); Taggeld siehe Ziffer 7 |
| 2.1 · 2.2 · 2.3 | Gehaltsnebenleistungen | 2.2 = `benefit_car`; 2.1 und 2.3 nicht gebaut (0) | [Q] Rz 19–26 |
| 3 | Unregelmässige Leistungen, mit Art | `bonus` («Bonus») | [Q] Rz 27; **immer** separat, auch bei ganzjähriger Anstellung [E] |
| 4 | Kapitalleistungen, mit Art | `back_pay_prior` («Lohnnachzahlung Vorjahr», B3) · `death_pay` («Lohnnachgenuss») | [Q] Rz 28 «Lohnnachzahlungen (inkl. Lohnnachgenuss)» |
| 5 · 6 | Beteiligungen · VR-Entschädigung | nicht gebaut (leer) | |
| 7 | Andere Leistungen, mit Art | `accident_allowance` («Unfalltaggeld UVG») [A] | [Q] Rz 33, 64 |
| 8 | Bruttolohn total | Ziffern 1–7 | [Q] |
| 9 | Beiträge AHV/IV/EO/ALV/NBUV | `ded_ahv` + `ded_alv` + `ded_nbu` | [Q] Rz 42 |
| 10.1 | BVG ordentlich | `ded_bvg` | [Q] Rz 44 |
| 10.2 | BVG Einkauf | nicht gebaut (leer) | [Q] Rz 45 |
| 11 | Nettolohn | 8 − 9 − 10.1 − 10.2 | [Q] Rz 47 |
| 12 | Quellensteuerabzug | `ded_qst` (brutto, vor Provision) | [Q] Rz 48 |
| 13.1.1 | Effektive Reise-, Verpflegungs-, Übernachtungsspesen | mit genehmigtem Reglement: **leer, kein Kreuz** (Rz 65); ohne: Betrag `expenses` Unterziffer 13.1.1 – das Kreuz nach Rz 52 setzt das System nie, weil es die Bedingungen nicht prüfen kann | [Q] Rz 52–53, 59, 65; [E] |
| 13.1.2 | Übrige effektive Spesen, mit Art | ohne Reglement: Betrag und Art `expenses` 13.1.2; mit Reglement leer | [Q] Rz 54, 59 |
| 13.2.1 · 13.2.2 · 13.2.3 | Pauschalspesen | `flat_expenses` je Unterziffer (aus `flat_expenses_kind`), **immer mit Betrag**, auch mit Reglement; 13.2.3 mit Art | [Q] Rz 55–58 |
| 13.3 | Weiterbildung | nicht gebaut (leer) | [Q] Rz 61 |
| 14 | Weitere Gehaltsnebenleistungen | leer | [Q] Rz 62 |
| 15 | Bemerkungen | §3.4 | |

`advance` (Vorschuss/Rückzahlung) steht **nirgends** – er ist kein Lohn [E].

### 3.4 Bemerkungen (Ziffer 15) – je eine Zeile, in dieser Reihenfolge

| Wenn | Satz | Herkunft |
|---|---|---|
| Rektifikat | «Dieser Lohnausweis ersetzt den Lohnausweis vom 11.3.2027.» | [Q] Rz 66a |
| ein Vertrag des Jahres < 100 % | «Teilzeitbeschäftigung» | [Q] Rz 67 |
| `expense_rules_approved_on` an den Sätzen | «Spesenreglement durch Kanton TG am 20.11.2026 genehmigt.» (Kanton = Sitz der Gesellschaft) | [Q] Rz 60, 65 |
| Tage mit EO (Militär, Vaterschaft) mit Lohnvertrag | «Ziffer 1 enthält Erwerbsausfallentschädigungen (EO) für 5 Tage, durch den Arbeitgeber ausbezahlt (Lohn weiterbezahlt).» | [Q] Rz 64; [A] |
| `allowance_*` ≠ 0 | «In Ziffer 1 enthaltene Familienzulagen: CHF 2'580.» | [Q] Rz 63 (freiwillig, dienlich); [E] |

**Gegenrechnung 15.12.2026 – Taggeld und EO** [A]. Wortlaut Wegleitung 2026: Rz 14 zählt zu Ziffer 1 «die Taggelder
aus Versicherungen, die durch den Arbeitgeber ausbezahlt werden»; Rz 33 nennt dieselben Taggelder in Ziffer 7,
«sofern sie nicht unter Ziffer 1 deklariert sind»; Rz 64 entscheidet: «Erhält der Arbeitnehmer die
Erwerbsausfallentschädigungen durch den Arbeitgeber, ist dieser Betrag **stets** im Lohnausweis (Ziffer 7, resp.
sofern nicht möglich in Ziffer 1 mit entsprechender Bemerkung in Ziffer 15) zu bescheinigen.» Für unser Modell:

* **Unfalltaggeld**: eine eigene Zeile `accident_allowance` mit Betrag – Ziffer 7 ist möglich, also **Ziffer 7** mit
  Art «Unfalltaggeld UVG», ohne Bemerkung (die frühere Bemerkung «Ziffer 1 enthält Unfalltaggeld …» entfällt). Die
  Lohnart trägt LA 7 (`payroll.WAGE_KINDS`); periodisch für die QST wie bisher (KS 45: Ziffer 7 periodisch).
* **EO** (Militär, Vaterschaft): der Lohn läuft zu 100 % weiter, die EO geht an die Firma – ihr Betrag ist im Lohn
  nicht bekannt, Ziffer 7 also **nicht möglich**: der Lohn bleibt in Ziffer 1, die Bemerkung nennt die Tage (Kalendertage
  der Absenz mit Lohnvertrag bei der Gesellschaft, aus der Zeiterfassung).

**Lohnnachgenuss** (OR 338 Abs. 2, Gegenrechnung 15.12.2026): eine Zeile von Hand der Lohnart **`death_pay`**
«Lohnnachgenuss (OR 338)» – Ziffer 4 mit Art «Lohnnachgenuss», aperiodisch, ohne AHV/ALV/UVG (lohnähnliche Leistung,
nicht sozialversicherungspflichtig – TG Steuerpraxis StP 19 Nr. 4) [A]. Die Praxis TG verlangt dafür zusätzlich eine
eigene Rentenbescheinigung «Besoldungsnachgenuss»; die ist **nicht gebaut** (Wegleitung Rz 28 führt ihn im
Lohnausweis, so steht er dort).

**Pauschalspesen** (Gegenrechnung 15.12.2026): 13.2.1 nur für **leitende Angestellte und Aussendienst** (Rz 56);
eine Pauschale, die alle bekommen (z. B. Homeoffice), ist 13.2.3 «übrige» (Rz 58). Die Unterziffer wählt der Admin
am Vertrag (`flat_expenses_kind`, das Feld sagt es); H8 nimmt an, die Grundperson sei im Aussendienst. Werte H8 nach
dieser Gegenrechnung: Ziffer 1 = **85'723** (85'723.00), Ziffer 7 = **2'948** (2'948.25), 8 = 88'671, 9 = 6'360,
10.1 = 3'749, 11 = 78'562, 13.2.1 = 2'400; Bemerkungen nur Reglement und Familienzulagen.

### 3.5 Rundung

Jede Ziffer **kaufmännisch auf ganze Franken** («Nur ganze Frankenbeträge»); **Ziffer 8 = Summe der gerundeten
Ziffern 1–7**, **Ziffer 11 = 8 − 9 − 10.1 − 10.2** aus den gerundeten Werten. Der Unterschied zur Summe der
Auszahlungen (Rappen) ist gewollt [Q] Formular; [E].

### 3.6 Wann, wo, wer

| Punkt | Soll | Herkunft |
|---|---|---|
| Dokument | Feld `pay.certificate` an der Person, Teil `pay:<JJJJ>`, Schloss der Person, keine Beträge in den Angaben (wie `pay.slip`), nie löschbar. | [P §6.7] |
| Freigebbar | «Prüfen und freigeben» (Vorschau → Freigeben mit Prüfsumme), wenn **jede gültige Abrechnung der Person mit Zahltag im Jahr in einer Zahlungsdatei** steht und keine «Korrektur nötig» offen ist; sonst 409 mit dem Satz «Die Abrechnung Dezember 2027 steht noch in keiner Zahlungsdatei.» | [E] |
| Austritt | freigebbar mit der Datei der Schlussabrechnung; die Aufgabe kommt sofort (Wegzug, Tod: Rz 7 «sofort»), fällig 31.1. des Folgejahres. | [Q] Rz 7; [E] |
| Alle anderen | Aufgabe ab der Datei Dezember, fällig **31.1.** des Folgejahres. | [P] |
| Rektifikat | Neu-Freigeben über `documents.replace`; die Bemerkung nennt das Datum des ersetzten. | [Q] Rz 66a; [P] |
| QST-Personen | bekommen einen Lohnausweis wie alle (Ziffer 12). Hinweis an der Person (nicht im Papier): Bruttolohn **über 120'000** im Jahr → «Nachträgliche ordentliche Veranlagung: Steuererklärung bis 31.3. beim Kanton SG.» | [G] DBG Art. 89; [P §8.13] |
| Senden | wie jedes Dokument (Mail an die Person, U20). | [P] |

---

## 4 · Jahreslisten

Alle Listen sind **Ableitungen aus den gültigen `wage_slips` des Kalenderjahres** (inkl. Schlussabrechnungen und
Nachläufe), je eigene Gesellschaft; jede wird ein Dokument im **Feld `pay.year`** der Gesellschaft (Schloss
`admin_only`, wie `pay.file`) mit dem Teil `pay:<JJJJ>-ahv` · `pay:<JJJJ>-suva` · `pay:<JJJJ>-pk` [E]. Freigebbar
wie der Lohnausweis (alle Abrechnungen des Jahres in einer Datei, keine Korrektur offen).

### 4.1 AHV-Lohnbescheinigung mit FAK (bis 30. Januar)

**Zeile je Person mit AHV-Basis ≠ 0 oder Freibetrag** (Jugendliche vor dem AHV-Beginn stehen nicht darin – sie
haben keinen beitragspflichtigen Lohn) [Q] Merkblatt 2.01; SVA SG Formular 1075.

| Spalte | Quelle |
|---|---|
| AHV-Nr. · Name, Vorname · Geburtsdatum · Wohnkanton | Personalangaben, Anschrift am 31.12. bzw. A |
| Beitragsdauer von–bis | erster und letzter Tag mit Lohnvertrag im Jahr (Monat/Tag) |
| AHV-pflichtiger Lohn | Σ `sums.ahv_due` |
| Freibetrag Rentner | Σ `sums.allowance`; Spalte «Verzicht» = `ahv_allowance_waived` |
| AHV-Lohn (beitragspflichtig) | Σ `sums.ahv_base` |
| ALV-Lohn | Σ `sums.alv_base` |
| FAK-Lohn | = AHV-Lohn (FAK folgt der AHV-Basis, 2a §1.4) |

Summenzeile: AHV-Lohn · ALV-Lohn · FAK-Lohn. Darunter die **Beiträge als Summe der Monatsabrechnungen** (Person +
Firma) – **Gegenrechnung 15.12.2026**: die Liste meldet Lohnsummen; die definitiven Beiträge rechnet die Kasse selbst
auf dem Jahr. Daneben **nur als Hinweis** die Rechnung der Kasse auf der Jahressumme (AHV/IV/EO = AHV-Lohn × (Person +
Firma) · VK = Satz × AHV/IV/EO-Beitrag · ALV = ALV-Lohn × (Person + Firma) · FAK = FAK-Lohn × Satz, je `round5`) und
der Unterschied, mit dem Satz: «… ein Unterschied von wenigen Rappen ist Rundung (je Monat auf 5 Rappen).» H9 nach
dieser Rundungsbasis: AHV/IV/EO 11'713.00 · VK **210.75** (Kasse 210.85, +0.10) · ALV 1'916.20 · FAK 1'768.00 →
**15'607.95** (Kasse 15'608.05). Zweiter Block **«Ausbezahlte Familienzulagen»**: je Person und Kind Art, Monate, Betrag (Σ `allowance_*`) –
die FAK verrechnet sie [E]. Nachträgliche Lohnzahlungen nach dem Austrittsjahr gibt es nicht (Halt), darum keine
getrennte Beitragsdauer (Merkblatt Ziffer 23) [E].

**Abgleich Akonto**: Σ der Akonto-Beträge der Perioden des Jahres (`pay_akontos.amount`, geheim im Log, nicht im
Ereignis `pay.akonto` [A]) → «Ausgleich = Summe der Abrechnungen − Akonto» (positiv: Rechnung der Kasse, 30 Tage;
negativ: Gutschrift; ein gemeldetes Akonto ohne Betrag zählt 0 und wird genannt) [Q] Merkblatt 2.01 Ziffer 4/5; B4.
H9: 15'607.95 − 18'000.00 = **−2'392.05**.

### 4.2 Suva-Lohnsummen (bis 31. Januar)

| Spalte | Quelle |
|---|---|
| UVG-pflichtiger Lohn total | Σ `sums.uvg_due` aller Personen (auch Junge und Rentner) |
| davon über dem Höchstbetrag | Σ (`uvg_due` − `uvg_base`) |
| BU-Lohnsumme | Σ `sums.uvg_base` |
| NBU-Lohnsumme | Σ `uvg_base` der Abrechnungen **mit** NBU-Abzug (≥ 8 h) |
| getrennt nach Frauen und Männern | nur wenn die Sätze einen eigenen NBU-Satz Frauen tragen |

[Q] Suva Lohndeklaration; [P]. Daneben Σ NBU-Abzüge und Σ BU der Abrechnungen – **sie sind die gemeldeten
Prämien**, die Rechnung der Suva auf der Lohnsumme steht als Hinweis mit dem Unterschied (Gegenrechnung 15.12.2026,
wie 4.1). H9: BU 1'426.50 (Suva 1'426.50) · NBU **1'981.55** (Suva 1'981.25, −0.30).

**Erwartete Lohnsumme des Folgejahres** (Lohndeklaration bis 31.1., Gegenrechnung 15.12.2026): ein **Vorschlag** aus
den Verträgen am 1.1. J+1 – je Person mit Lohnvertrag bei der Gesellschaft ihr Jahreslohn (Monatslohn × 13 bzw. × 12),
höchstens der versicherte Verdienst (`uvg_ceiling_year`); der Admin kann ihn bei der Freigabe ändern (`expected`),
der Wert steht auf dem Papier, nicht im Ereignis. Ein schon bekannter Austritt im Folgejahr kürzt ihn nicht (der
Admin ändert). H9: **87'100.00** (nur P1 hat am 1.1.2028 einen Vertrag).

### 4.3 PK-Lohnmeldung (Jahreslohn des neuen Jahres)

Je Person mit BVG-Angabe: AHV-Nr., Name, Geburtsdatum, Pensum und **massgebender Jahreslohn am 1.1. J+1** =
Monatslohn × 13 (bzw. × 12) des Vertrags an diesem Tag; ausgetretene Personen mit Datum A; dazu zur Kontrolle der
Beitragsrechnung der PK Σ `ded_bvg` und Σ BVG Firma des Jahres. Den koordinierten Lohn rechnet die PK [P][E]. Frist
und Form: [Frage 3].

### 4.4 Invarianten (`tests/invariants.py`)

1. **Σ Abrechnungen = Liste**, exakt auf den Rappen, je Person und Spalte: `ahv_due`, `allowance`, `ahv_base`,
   `alv_base`, `uvg_due`, `uvg_base` (Plan §14).
2. Lohnausweis: Ziffer 1 = Σ LA-1-Zeilen, 9 = Σ der drei Abzüge, 10.1 = Σ `ded_bvg`, 12 = Σ `ded_qst` – je vor der
   Rundung auf Franken gleich der Summe der Abrechnungen.
3. ALV-Lohn einer Person ≤ 148'200 ÷ 360 × Beschäftigungstage; UVG ebenso.
4. Beiträge: die Liste **ist** Σ Abrechnungen (Gegenrechnung 15.12.2026); |Rechnung der Kasse − Σ Abrechnungen| je
   Beitragsart ≤ 0.05 × Anzahl Abrechnungen (nur Rundung).

**QST periodisch/aperiodisch** (Gegenrechnung 15.12.2026): an den Ziffern ändert sich nur `back_pay_prior` (3 → 4,
aperiodisch wie bisher) und `accident_allowance` (1 → 7, periodisch wie bisher) – beides folgt KS 45 FAQ (1, 2, 7
periodisch; 3, 4, 5 aperiodisch); neu `death_pay` (4, aperiodisch). Die Rechnung selbst ändert sich nicht.

---

## 5 · Aufgaben (an der Gesellschaft nur Admin, ohne Beträge)

| Aufgabe | ab | fällig | erledigt durch | Herkunft |
|---|---|---|---|---|
| Schlussabrechnung | Austrittsvertrag | Zahltag (§1.9) | freigegeben und in einer Datei | [P] |
| Austritt der PK melden | Austrittsvertrag, wenn im Jahr eine BVG-Angabe > 0 | A | Dokument `staff.registration` Teil `staff:pk-out` | [P][Q] WEKA |
| Austritt der FAK melden | Austrittsvertrag, wenn im Jahr Familienzulagen | A | Teil `staff:fak-out` | [P] |
| Austritt der Suva melden (Unfall läuft) | Absenz `unfall`, die A enthält | A | Teil `staff:suva-<Wurzel>-out` | [G] ATSG 19; [E] |
| AHV-Abmeldung | **keine eigene** – der Austritt steht in der Lohnbescheinigung | – | – | [E]; [Frage 3] |
| QST-Abmeldung | **keine eigene** – Mutation A in der QST-Abrechnung | – | – | [E] |
| Ferienkürzung <Jahr> prüfen | §2 | 31.12. bzw. A | Buchung `vacation_cut` | [P §8.13] |
| Nachlauf freigeben | §1.10 | sofort | Nachlauf freigegeben (danach die Aufgabe «Zahlungsdatei»); eine Zeile zurückgenommen, wenn kein Betrag mehr abweicht; «Von Hand geregelt» | [P] |
| Lohnausweis <Person> <Jahr> | §3.6 | 31.1. J+1 | `pay.certificate` freigegeben | [P][Q] |
| AHV-Lohnbescheinigung <Jahr> | Datei Dezember | **30.1.** J+1 | `pay.year` `pay:<JJJJ>-ahv` | [Q] Merkblatt 2.01 |
| Suva-Lohnsummen <Jahr> | Datei Dezember | **31.1.** J+1 | `pay:<JJJJ>-suva` | [Q] Suva |
| PK-Lohnmeldung <J+1> | 1.12. | [Frage 3], bis dahin 31.12. | `pay:<J+1>-pk` | [P] |
| Sätze <J+1> | 1.12., wenn eine Anstellung über den 31.12. läuft | 31.12. | `pay_rates` mit Stichtag 1.1. J+1 | [P] |
| Tarifdatei SG <J+1> | 1.12., wenn am 1.1. J+1 eine QST-Person angestellt ist | 31.12. | `company.qst_tariff` Teil `qst:SG-<J+1>` | [P] |

Lauf-, Datei-, Bezahlt-, QST- und Akonto-Aufgaben sind gebaut (2a) und gelten auch für Schlussabrechnung und
Nachlauf.

---

## 6 · Halt-Fälle (die Person hält an, die übrigen laufen)

| Lage | Satz |
|---|---|
| Ferienkürzung nicht entschieden | «Ferienkürzung 2027 nicht entschieden (Vorschlag 17:42 h) – vor der Schlussabrechnung buchen oder mit 0 abschliessen.» |
| Nachlauf mit QST-pflichtiger Zeile | «Der Nachlauf ändert den Lohn einer Person mit Quellensteuer – das rechnet das ERP nicht. Den Unterschied mit dem Steueramt klären; Spesen allein gehen.» |
| Nachlauf nach einem Todesfall | «Nach einem Todesfall zahlt das ERP keinen Nachlauf – den Unterschied mit den Hinterbliebenen von Hand regeln.» |
| Nachlauf mit Rückforderung | «Der Nachlauf ergibt eine Rückforderung von CHF 120.35. Eine Zeile «Vorschuss / Rückzahlung» über +120.35 erfassen: dann ist die Auszahlung 0, und die Person schuldet der Firma diesen Betrag.» |
| Auszahlung < 0 (gebaut) | «Die Auszahlung wäre negativ, es fehlen CHF X. Ausweg: …» (2a §5.2) |
| Mutterschaft im Austrittsmonat (gebaut, 2b) | wie 2b |

---

## 7 · Gemeinsame Annahmen der Fälle

Sätze ab 1.1.2027 wie d2a §3: **AHV 5.30/5.30 %** · **ALV 1.10/1.10 %** bis 148'200 · **NBU 1.25 %** Person ·
**BU 0.90 %** · **FAK 1.60 %** · **VK 1.80 %** der AHV-Beiträge · Kinderzulage 215 · Freibetrag 1'400 ·
Normalarbeitszeit 42.5 h. QST-Sätze aus **tar26sg.txt (2026)** als Platzhalter (wie d2a F9–F11).

**Grundperson**: 100 % · 6'700.00 · 13. ja · CH · 30 J. · `industry` · BVG 312.40 / 368.15 · 5 Wochen Ferien
(Jahresanspruch 212:30 h = 12'750 Min.) · ab 1.1.2027 angestellt · kein Kind · keine Pauschale. Grundabrechnung
(d2a F1): Brutto 6'700.00 · Abzüge 824.95 · Netto 5'875.05 · Firma 977.25. **Stundensatz** 6'700 × 13 ÷ (42.5 × 52)
= **39.411765**. Ohne Angabe: keine Woche über 45 h (kein `overtime_arg`), Salden am Tag A wie genannt.

Kurzform: Basis × Satz = Betrag (`round5`, ungerundet in Klammern). Firma: AHV · VK · ALV · FAK · BU · BVG.
Gerechnet mit einem eigenen Skript (Decimal, unabhängig vom Code).

---

## 8 · Durchgerechnete Fälle

### H1 · Austritt am 10.
Grundperson, Austritt **Mi 10.3.2027** (`mutual`), Ferien und Stundenkonto am Ende von A = 0, Februar ohne Absenz.
Januar und Februar je Grundabrechnung. Tage 10/31 (Lohn), 10 (30/360).
- Lohn = 6'700 × 10/31 = 2'161.2903 → **2'161.30**
- 13. = (6'700 + 6'700 + 2'161.30) ÷ 12 = 15'561.30 ÷ 12 = 1'296.775 → **1'296.80**
- BVG 312.40 × 10/30 = **104.13**; Firma 368.15 × 10/30 = 122.7167 → **122.72**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn 1.–10.3. | 6'700.00 × 10/31 | | 2'161.30 |
| 13. Monatslohn anteilig Jan–März | 15'561.30 ÷ 12 | | 1'296.80 |
| **Bruttolohn** | | | **3'458.10** |
| AHV/IV/EO | 3'458.10 | 5.30 % | −183.30 (183.2793) |
| ALV | 3'458.10 | 1.10 % | −38.05 (38.0391) |
| NBU | 3'458.10 | 1.25 % | −43.25 (43.2262) |
| BVG 10/30 | 312.40 × 10/30 | | −104.13 |
| **Abzüge** | | | **−368.73** |
| **Auszahlung** | | | **3'089.37** |

Firma: AHV 183.30 · VK 6.60 · ALV 38.05 · FAK 55.35 · BU 31.10 · BVG 122.72 = **437.12**. Plafond kum (70 Tage)
28'816.67 > AHV kum 16'858.10. Freigebbar und Zahltag **10.3.2027**, Datei am selben Tag. Aufgaben: «Austritt der PK
melden» fällig 10.3.; «Lohnausweis» ab der Datei.

**Lohnausweis 2027 (H1)**: E 01.01.2027–10.03.2027 · Ziffer 1 = 13'400.00 + 3'458.10 = 16'858.10 → **16'858** ·
8 **16'858** · 9 = 2 × 512.55 + 264.60 = 1'289.70 → **1'290** · 10.1 = 2 × 312.40 + 104.13 = 728.93 → **729** ·
11 = **14'839** · 15 leer.

### H2 · Austritt mit Ferienentschädigung und Überstunden
Grundperson, Austritt **Fr 30.4.2027** (`employee`), Ende von A: **Ferien +34:00 h**, **Stundenkonto +10:00 h**
(keine Überzeit). Januar–März Grundabrechnung.
- Ferienentschädigung = 34 × 39.411765 = **1'340.00** (exakt)
- Überstunden = 10 × 39.411765 × 125 % = 492.6471 → **492.65**
- 13. = 4 × 6'700 ÷ 12 = 2'233.3333 → **2'233.35**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Ferienentschädigung 34:00 h | × 39.4118 | | 1'340.00 |
| Überstunden 10:00 h | × 39.4118 × 125 % | | 492.65 |
| 13. Monatslohn anteilig Jan–April | 26'800.00 ÷ 12 | | 2'233.35 |
| **Bruttolohn** | | | **10'766.00** |
| AHV/IV/EO | 10'766.00 | 5.30 % | −570.60 (570.598) |
| ALV | 10'766.00 | 1.10 % | −118.45 (118.426) |
| NBU | 10'766.00 | 1.25 % | −134.60 (134.575) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−1'136.05** |
| **Auszahlung** | | | **9'629.95** |

Firma: AHV 570.60 · VK 20.55 · ALV 118.45 · FAK 172.25 · BU 96.90 · BVG 368.15 = **1'346.90**. Plafond kum 49'400 >
30'866. Zahltag **30.4.2027**. (d2a F15 – Austritt 31.3., +42.5 h, Auszahlung 8'968.75, Firma 1'281.80 – gilt
unverändert als bestätigt.)

### H3 · Negativer Ferien- und Stundensaldo
Grundperson, Austritt **Mo 31.5.2027**, Ende von A: **Ferien −17:00 h** (Vorbezug auf Wunsch), **Stundenkonto
−5:00 h**. Januar–April Grundabrechnung. 13. = 5 × 6'700 ÷ 12 = 2'791.6667 → **2'791.65**.

**H3a · `exit_kind = employee`** (die Person kündigt) – Abzug, **gerechnet erst, wenn der Admin für diese
Schlussabrechnung bestätigt**: «Der Vertrag enthält die Klausel, der Betrag lässt das Existenzminimum.» Ohne
Bestätigung rechnet sie wie H3b und schlägt den Abzug je Saldo nur vor («Vorschlag: Ferien 17:00 h zu viel
bezogen abziehen (670.00) – nur, wenn …»). Dasselbe nach einer fristlosen Entlassung (`company`, fristlos). *(Gegenrechnung 15.12.2026)*:
- Ferien zu viel bezogen = −17 × 39.411765 = **−670.00** (exakt)
- Minusstunden = −5 × 39.411765 = −197.0588 → **−197.05**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Ferien zu viel bezogen −17:00 h | × 39.4118 | | −670.00 |
| Minusstunden −5:00 h | × 39.4118 | | −197.05 |
| 13. Monatslohn anteilig Jan–Mai | 33'500.00 ÷ 12 | | 2'791.65 |
| **Bruttolohn** | | | **8'624.60** |
| AHV/IV/EO | 8'624.60 | 5.30 % | −457.10 (457.1038) |
| ALV | 8'624.60 | 1.10 % | −94.85 (94.8706) |
| NBU | 8'624.60 | 1.25 % | −107.80 (107.8075) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−972.15** |
| **Auszahlung** | | | **7'652.45** |

Firma: AHV 457.10 · VK 16.45 · ALV 94.85 · FAK 138.00 · BU 77.60 · BVG 368.15 = **1'152.15**. Warnung «Abzug nur bis
zum pfändbaren Betrag (OR 323b Abs. 2) – Existenzminimum prüfen.»

**H3b · `exit_kind = company`** – kein Abzug, zwei Sätze in der Vorschau («Ferien 17:00 h zu viel bezogen – kein
Abzug (Beendigung durch die Firma).» · «Stundenkonto −5:00 h – kein Abzug (Beendigung durch die Firma).»):
Monatslohn 6'700.00 · 13. 2'791.65 · **Brutto 9'491.65** · AHV −503.05 (503.0574) · ALV −104.40 (104.4082) · NBU
−118.65 (118.6456) · BVG −312.40 · Abzüge −1'038.50 · **Auszahlung 8'453.15**. Firma: AHV 503.05 · VK 18.10 · ALV
104.40 · FAK 151.85 · BU 85.40 · BVG 368.15 = **1'230.95**.

### H4 · Austritt während Krankheit
Grundperson mit Dienstbeginn **1.1.2026** (2. Dienstjahr 2027: Skala 8 Wochen = **56 Tage**), Kündigung durch die
Person auf **Mi 30.6.2027** (Sperrfristen gelten nur bei Kündigung durch die Firma – `d3_recht.md`). Krank 100 %
**1.5.–31.7.2027** (Zeugnis über A hinaus). Januar–Mai Grundabrechnung (Mai liest April: nichts).
Ferien am Ende von A **vor der Kürzung +25:30 h**.
- Skala: Mai 31 Tage bezahlt (Rest 25), Juni 25 Tage bezahlt, **26.–30.6. entfallen** (5 Tage). Nach A: nichts.
- Lohn entfällt = 5 × 6'700 ÷ 30 = 1'116.6667 → **−1'116.65**
- Ferienkürzung (§2): 31 + 30 = 61 Tage → 2 volle Monate → (2 − 1)/12 × 12'750 = 1'062.5 → **1'062 Min. (17:42 h)**;
  vom Admin vor der Schlussabrechnung als `vacation_cut` gebucht (sonst Halt). Rest 25:30 − 17:42 = **7:48 h**
- Ferienentschädigung = 7.8 × 39.411765 = 307.4118 → **307.40**
- 13. = (5 × 6'700 + 6'700 − 1'116.65) ÷ 12 = 39'083.35 ÷ 12 = 3'256.9458 → **3'256.95**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – Krankheit 26.–30.6.2027 (Skala erschöpft) | 5.00 Tage × 6'700.00 ÷ 30 | | −1'116.65 |
| Ferienentschädigung 7:48 h | × 39.4118 | | 307.40 |
| 13. Monatslohn anteilig Jan–Juni | 39'083.35 ÷ 12 | | 3'256.95 |
| **Bruttolohn** | | | **9'147.70** |
| AHV/IV/EO | 9'147.70 | 5.30 % | −484.85 (484.8281) |
| ALV | 9'147.70 | 1.10 % | −100.60 (100.6247) |
| NBU | 9'147.70 | 1.25 % | −114.35 (114.3462) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−1'012.20** |
| **Auszahlung** | | | **8'135.50** |

Firma: AHV 484.85 · VK 17.45 · ALV 100.60 · FAK 146.35 · BU 82.35 · BVG 368.15 = **1'199.75**. Block «Zeit»:
«Krankheit Mai 31 Tage bezahlt, Juni 25 von 30 bezahlt · Lohnfortzahlung 2. Dienstjahr: 0 von 56 Tagen übrig».
Keine Zeile für Juli. Ab 26.6. liegt der Lohn unter der Hälfte → Warnung «Lohnanspruch endete vor dem Austritt:
ab 26.06.2027 weniger als der halbe Lohn – die Nichtberufsunfall-Versicherung deckt nur bis 26.07.2027 (UVG 3
Abs. 2) …»; das Papier «Abredeversicherung» nennt N = 26.7.2027 (31. Tag nach dem letzten Tag mit halbem Lohn) *(Gegenrechnung 15.12.2026)*.
**H4b** (gleich, aber Unfall statt Krankheit): Taggeld bis 30.6. in der Abrechnung wie 2b,
ab 1.7. zahlt die Suva direkt; Warnung und Aufgabe «Austritt der Suva melden» fällig 30.6.

### H5 · Austritt einer QST-Person (SG)
Person wie d2a F9 (B, ledig, A0N, Wohnkanton SG, 5'200.00, 13. ja, BVG 225.00 / 260.00), Austritt **Di 20.4.2027**
(`mutual`, Aufhebungsvertrag – ein Austritt am 20.4. passt zu keiner Kündigungsfrist *(Gegenrechnung 15.12.2026)*), Ferien am Ende von A **+8:30 h**, Stundenkonto 0. Januar–März je F9 (QST 461.25, Auszahlung 4'115.95).
Tage 20/30 (Lohn), 20 (30/360). Stundensatz 5'200 × 13 ÷ 2'210 = **30.588235**.
- Lohn = 5'200 × 20/30 = 3'466.6667 → **3'466.65**
- Ferienentschädigung = 8.5 × 30.588235 = **260.00** (exakt)
- 13. = (3 × 5'200 + 3'466.65) ÷ 12 = 19'066.65 ÷ 12 = 1'588.8875 → **1'588.90**
- satzbestimmend = periodisch 3'466.65 × 30 ÷ 20 = 5'199.975 + 13. 1'588.90 ÷ 110 × 360 = 5'200.036 + Ferien 260.00
  = **10'660.01** → Stufe ab 10'651: **14.59 %** (KS 45 Ziffer 6.6, Beispiele 6 und 7)
- QST = 5'315.55 × 14.59 % = 775.5387 → **775.55**
- BVG 225 × 20/30 = **150.00**; Firma 260 × 20/30 = 173.3333 → **173.33**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn 1.–20.4. | 5'200.00 × 20/30 | | 3'466.65 |
| Ferienentschädigung 8:30 h | × 30.5882 | | 260.00 |
| 13. Monatslohn anteilig Jan–April | 19'066.65 ÷ 12 | | 1'588.90 |
| **Bruttolohn** | | | **5'315.55** |
| AHV/IV/EO | 5'315.55 | 5.30 % | −281.70 (281.7242) |
| ALV | 5'315.55 | 1.10 % | −58.45 (58.471) |
| NBU | 5'315.55 | 1.25 % | −66.45 (66.4444) |
| BVG 20/30 | 225.00 × 20/30 | | −150.00 |
| Quellensteuer SG A0N | 5'315.55 (satzbest. 10'660.01) | 14.59 % | −775.55 (775.5387) |
| **Abzüge** | | | **−1'332.15** |
| **Auszahlung** | | | **3'983.40** |

Firma: AHV 281.70 · VK 10.15 · ALV 58.45 · FAK 85.05 · BU 47.85 · BVG 173.33 = **656.53**.
**QST-Abrechnung SG 2. Quartal 2027** (Zeile der Person): Bruttolohn 5'315.55 · Zulagen 0.00 · satzbestimmend
10'660.01 · A0N · 0 Kinder · 14.59 % · 775.55 · Mutation **A 20.4.2027** · Zahltagsperiode 1.4.–20.4.2027;
Provision 1 % = round5(7.7555) 7.75 → abzuliefern 767.80 (wenn sie die einzige Person der Periode ist).
**Lohnausweis 2027**: E 01.01.–20.04.2027 · Ziffer 1 = 15'600.00 + 5'315.55 = 20'915.55 → **20'916** · 9 = 3 × 397.80
+ 406.60 = 1'600.00 → **1'600** · 10.1 = 3 × 225 + 150 = **825** · 11 = **18'491** · 12 = 3 × 461.25 + 775.55 =
2'159.30 → **2'159**.

### H6 · Lohnausweis, ganzes Jahr
Grundperson, ganzes Jahr 2027, keine Absenz. Januar–November Grundabrechnung; Dezember: Monatslohn 6'700.00 + 13.
6'700.00 = 13'400.00 · AHV −710.20 · ALV −147.40 · NBU −167.50 · BVG −312.40 · **Auszahlung 12'062.50** · Firma
1'586.30.

| Feld/Ziffer | Exakt | Ausweis |
|---|---|---|
| D · E | | 2027 · 01.01.2027–31.12.2027 |
| F · G | | leer |
| 1 Lohn | 12 × 6'700.00 + 6'700.00 = 87'100.00 | **87'100** |
| 8 Bruttolohn total | | **87'100** |
| 9 AHV/IV/EO/ALV/NBUV | 11 × 512.55 + 1'025.10 = 6'663.15 | **6'663** |
| 10.1 BVG | 12 × 312.40 = 3'748.80 | **3'749** |
| 11 Nettolohn | 87'100 − 6'663 − 3'749 (exakt 76'688.05 = Σ Auszahlungen) | **76'688** |
| 15 | | leer |

### H7 · Lohnausweis bei Ein- und Austritt im selben Jahr
Neu angestellt **Mo 15.3.2027**, Grundbedingungen sonst wie die Grundperson, Austritt **Fr 10.9.2027** (`mutual` *(Gegenrechnung 15.12.2026)*),
Ferien am Ende von A **+12:45 h**, Stundenkonto 0.
- März: 6'700 × 17/31 = **3'674.20**, BVG 16/30 = 166.61 (Auszahlung 3'226.49, wie 2b G12b ohne Pauschale)
- April–August: Grundabrechnung
- September (Schlussabrechnung): Lohn 6'700 × 10/30 = 2'233.3333 → **2'233.35** · Ferien 12.75 × 39.411765 =
  **502.50** · 13. = (3'674.20 + 5 × 6'700 + 2'233.35) ÷ 12 = 39'407.55 ÷ 12 = 3'283.9625 → **3'283.95**

| Zeile (September) | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn 1.–10.9. | 6'700.00 × 10/30 | | 2'233.35 |
| Ferienentschädigung 12:45 h | × 39.4118 | | 502.50 |
| 13. Monatslohn anteilig März–Sept. | 39'407.55 ÷ 12 | | 3'283.95 |
| **Bruttolohn** | | | **6'019.80** |
| AHV/IV/EO · ALV · NBU | 6'019.80 | 5.3 · 1.1 · 1.25 % | −319.05 · −66.20 · −75.25 |
| BVG 10/30 | | | −104.13 |
| **Abzüge** | | | **−564.63** |
| **Auszahlung** | | | **5'455.17** |

Firma September: AHV 319.05 · VK 11.50 · ALV 66.20 · FAK 96.30 · BU 54.20 · BVG 122.72 = **669.97**. Plafond kum
(176 Tage) 72'453.33 > AHV kum 43'194.00.

**Lohnausweis 2027**: E **15.03.2027–10.09.2027** · Ziffer 1 = 3'674.20 + 33'500.00 + 2'233.35 + 502.50 + 3'283.95 =
43'194.00 → **43'194** · 8 **43'194** · 9 = 3'304.35 → **3'304** · 10.1 = 166.61 + 5 × 312.40 + 104.13 = 1'832.74 →
**1'833** · 11 = **38'057** (exakt 38'056.91) · 15 leer.

### H8 · Lohnausweis mit Pauschale, Kinderzulage und Unfalltaggeld
Grundperson, ganzes Jahr, **Kinderzulage 215** je Monat, **Pauschale 200.00 `small`** (13.2.1), Spesenreglement
genehmigt am 20.11.2026 (Musterdatum), **Unfall** wie 2b G6 (Februar und März). Übrige Monate: Brutto 6'915.00 ·
Abzüge −824.95 · Netto 6'090.05 · Pauschale +200.00 · Auszahlung 6'290.05.
- Februar (G6a): Brutto 6'808.95 · Abzüge −801.75 · Netto 6'007.20 · Auszahlung 6'207.20
- März (G6b): Brutto 6'316.70 · Abzüge −568.70 · Netto 5'748.00 · Auszahlung 5'948.00
- Dezember: 13. = (12 × 6'700 − 302.60 − 3'350.00) ÷ 12 = 76'747.40 ÷ 12 = 6'395.6167 → **6'395.60**; Brutto
  6'700 + 215 + 6'395.60 = 13'310.60 · AHV/ALV/NBU auf 13'095.60: −694.05 (694.0668) · −144.05 (144.0516) · −163.70
  (163.695) · BVG −312.40 · Abzüge −1'314.20 · Netto 11'996.40 · Auszahlung 12'196.40 · Firma 1'558.65

| Ziffer | Exakt | Ausweis |
|---|---|---|
| 1 Lohn | Löhne 80'400.00 − Lohn entfällt 3'652.60 + Zulagen 2'580.00 + 13. 6'395.60 = 85'723.00 | **85'723** |
| 7 Andere Leistungen «Unfalltaggeld UVG» | 2'948.25 | **2'948** |
| 8 | 85'723 + 2'948 | **88'671** |
| 9 | 6'360.40 | **6'360** |
| 10.1 | 3'748.80 | **3'749** |
| 11 | 88'671 − 6'360 − 3'749 | **78'562** |
| 13.1.1 | mit Reglement: leer, kein Kreuz | – |
| 13.2.1 Pauschale Repräsentation/Kleinspesen | 12 × 200.00 | **2'400** |
| 15 | «Spesenreglement durch Kanton TG am 20.11.2026 genehmigt.» · «In Ziffer 1 enthaltene Familienzulagen: CHF 2'580.» (das Unfalltaggeld steht in Ziffer 7, ohne Bemerkung – §3, Gegenrechnung 15.12.2026) | |

Kontrolle: Σ Auszahlungen 80'962.05 = Netto 78'562.05 + Pauschale 2'400.00. AHV-Lohn des Jahres 83'143.00 (ohne
Zulagen und Taggeld).

### H9 · AHV-Lohnbescheinigung, Suva und Akonto mit drei Personen
Jahr 2027, eine Gesellschaft: **P1** Grundperson (H6) · **P2** Rentner wie d2a F6 (Mann, geb. 15.3.1961, 50 %,
3'350.00, ohne 13., keine BVG, Freibetrag) · **P3** Jugendlicher wie d2a F5 (geb. 20.8.2010, 40 %, 2'400.00, 13. ja,
AHV erst ab 1.1.2028).

**AHV-Lohnbescheinigung 2027**

| Person | Beitragsdauer | AHV-pflichtig | Freibetrag | AHV-Lohn | ALV-Lohn | FAK-Lohn |
|---|---|---|---|---|---|---|
| P1 | 01.01.–31.12. | 87'100.00 | – | 87'100.00 | 87'100.00 | 87'100.00 |
| P2 | 01.01.–31.12. | 40'200.00 | 16'800.00 | 23'400.00 | 0.00 | 23'400.00 |
| **Summe** | | **127'300.00** | **16'800.00** | **110'500.00** | **87'100.00** | **110'500.00** |

P3 steht nicht darin (kein beitragspflichtiger Lohn 2027).

| Beitrag (Kasse auf der Summe) | definitiv | Σ Abrechnungen (Person + Firma) | Unterschied |
|---|---|---|---|
| AHV/IV/EO 110'500 × 10.60 % | 11'713.00 | P1 9'232.60 + P2 2'480.40 = 11'713.00 | 0.00 |
| VK 11'713.00 × 1.80 % | 210.85 (210.834) | 166.35 + 44.40 = 210.75 | 0.10 |
| ALV 87'100 × 2.20 % | 1'916.20 | 1'916.20 | 0.00 |
| FAK 110'500 × 1.60 % | 1'768.00 | 1'393.60 + 374.40 = 1'768.00 | 0.00 |
| **Total** | **15'608.05** | | |

**Akonto**: 4 Quartale × 4'500.00 (Musterwert, `pay.akonto.amount`) = 18'000.00 → **Ausgleich −2'392.05**
(Gutschrift der Kasse; Σ Abrechnungen 15'607.95, §3 – nicht die Rechnung der Kasse 15'608.05, Prüfung 15.12.2026).

**Suva-Lohnsummen 2027**: UVG-pflichtig P1 87'100.00 + P2 40'200.00 + P3 31'200.00 = **158'500.00** · über dem
Höchstbetrag **0.00** · BU-Lohnsumme **158'500.00** · NBU-Lohnsumme **158'500.00** (alle ≥ 8 h). Kontrolle: BU
158'500 × 0.90 % = 1'426.50 = Σ Abrechnungen 783.90 + 361.80 + 280.80; NBU 158'500 × 1.25 % = 1'981.25 gegen Σ
Abzüge 1'088.75 + 502.80 + 390.00 = 1'981.55 (Unterschied 0.30, Rundung je Monat).

**PK-Lohnmeldung 2028**: nur P1, Jahreslohn 6'700 × 13 = 87'100.00, Pensum 100 %; Kontrolle 2027: Person 3'748.80 ·
Firma 4'417.80.

### H10 · Ferienkürzung
Grundperson, 2027: krank **50 %** 1.3.–31.5. (92 Tage × 0.5 = **46**), Unfall **100 %** 1.10.–14.11. (**45** Tage),
dazu Militär 0, Vaterschaft 10 Tage (zählt nie).
- Tage 46 + 45 = **91** → n = ⌊91 ÷ 30⌋ = **3** volle Monate
- Kürzung = (3 − 1)/12 × 12'750 = **2'125 Min. = 35:25 h**
- Aufgabe «Ferienkürzung 2027 prüfen» zum ersten Mal ab **Do 14.10.2027** (46 + 14 = 60 Tage, n = 2: Vorschlag
  1'062 Min.), zum zweiten Mal ab **Sa 13.11.2027** (46 + 44 = 90 Tage, n = 3: Vorschlag 2'125 Min.; wer im Oktober
  1'062 Min. buchte, bekommt jetzt den Rest **1'063 Min.**), fällig 31.12.2027. Der Admin bucht `vacation_cut`
  −2'125 Min. (bzw. den Rest) oder schliesst mit 0 ab.

### H11 · Korrektur nach der Schlussabrechnung (Nachlauf)
H1, Datei am 10.3.2027. Am **15.3.2027** trägt die Person einen vergessenen Stempel für den 10.3. nach: das
Stundenkonto am Ende von A wird **+2:00 h**. → Aufgabe «Nachlauf freigeben». Neu gerechnet enthielte die Schlussabrechnung
Überstunden 2 × 39.411765 × 125 % = 98.5294 → **98.55**; alles andere gleich.

**Nachlauf April 2027** (`kind = late`, Tage 0)

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Überstunden 2:00 h | × 39.4118 × 125 % | | 98.55 |
| **Bruttolohn** | | | **98.55** |
| AHV/IV/EO | 98.55 | 5.30 % | −5.20 (188.50 − 183.30) |
| ALV | 98.55 | 1.10 % | −1.05 (39.10 − 38.05) |
| NBU | 98.55 | 1.25 % | −1.20 (44.45 − 43.25) |
| **Abzüge** | | | **−7.45** |
| **Auszahlung** | | | **91.10** |

Jeder Abzug ist der Unterschied der **gerundeten** Beträge auf 3'556.65 und 3'458.10 – nicht 98.55 × Satz: nur so ergeben
beide Papiere zusammen genau die neu gerechnete Schlussabrechnung.

Firma: AHV 5.20 · VK 0.20 (6.80 − 6.60) · ALV 1.05 · FAK 1.55 (56.90 − 55.35) · BU 0.90 (32.00 − 31.10) = **8.90**.
Plafond kum unverändert 28'816.67 (Tage 70).
War der Lohnausweis schon am 11.3.2027 freigegeben: **Rektifikat** Ziffer 1 16'956.65 → **16'957** · 9 1'297.15 →
**1'297** · 10.1 **729** · 11 **14'931** · 15 «Dieser Lohnausweis ersetzt den Lohnausweis vom 11.3.2027.»

### H12 · Was ohne Rappen geprüft wird
| # | Lage | Soll |
|---|---|---|
| a | Austritt am 31.10.2027 (Sonntag) | Zahltag und freigebbar Fr 29.10.2027 |
| b | Schlussabrechnung am 8.3. in der Vorschau, A = 10.3. | Vorschau zeigt sie, «freigebbar ab 10.3.2027»; Freigeben 409 |
| c | Lauf März ab 8.3. mit H1 und vier anderen | die vier laufen, H1 nicht dabei |
| d | Nachlauf nur mit einer Quittung für eine QST-Person | gebaut (Spesen ohne QST) |
| e | Nachlauf mit Überstunden für H5 | Halt (§6) |
| f | Lohnausweis vor der Datei Dezember | 409 mit Satz |
| g | Ferien −17 h, `exit_kind = fixed_end` | kein Abzug, Satz |
| h | Krank 20 Tage im Jahr | keine Aufgabe Ferienkürzung |

---

## 9 · Offene Fragen an den Inhaber (mit Vorschlag)

1. **Zu viel bezogene Ferien und Minusstunden am Austritt**: abziehen nur, wenn die Person kündigt? **Vorschlag:
   ja** (H3a/H3b), und die Vertragsvorlage Ziffer 15 bekommt den Satz «Zu viel bezogene Ferien und Minusstunden
   werden bei Kündigung durch die Mitarbeiterin mit dem letzten Lohn verrechnet» (Wortlaut: Rechtsprüfer). Ohne
   Klausel ist die Rückforderung umstritten.
2. **Zahltag der Schlussabrechnung**: am Austrittstag (Stand fest, nichts zu korrigieren) oder wie immer am 25.
   (mit dem geplanten Stand bis zum Monatsende, Korrektur im Nachlauf)? **Vorschlag: am Austrittstag** – OR 339 macht
   alles mit dem Ende fällig; die Vorlage nennt es («Der letzte Lohn wird am letzten Arbeitstag ausbezahlt»).
3. **Kassen**: Welche Ausgleichskasse/FAK (kantonal TG oder Verband) und welche Pensionskasse – verlangen sie eine
   **eigene Austrittsmeldung** und bis wann die **PK-Lohnmeldung**? **Vorschlag**: AHV ohne eigene Abmeldung (über die
   Lohnbescheinigung), PK und FAK mit Abmeldung am Austrittstag, PK-Lohnmeldung bis 31.12.; die Antwort setzt nur
   Aufgaben und Fristen, nichts an der Rechnung.
4. **AHV-Akonto-Betrag**: Der Admin trägt beim «AHV-Akonto bezahlt» den Betrag der Rechnung ein (B4). **Vorschlag:
   ja**, Pflicht – sonst kann das ERP den Ausgleich der Lohnbescheinigung nicht sagen.
5. **Lohnausweis Feld F und G**: Gibt es Gratis-Transport zur Arbeit (Geschäftsauto für den Arbeitsweg,
   Sammeltransport) oder eine Kantine/Lunch-Checks? **Vorschlag: nein** → F und G bleiben leer; kommt eines dazu, ein
   Schalter an den Sätzen der Gesellschaft (G) bzw. am Vertrag (F).

---

## 10 · Die wichtigsten Entscheide des Fachexperten [E]

- **Eine Schlussabrechnung = die Abrechnung des Austrittsmonats**, mit der Zeit von M−1 und von M bis A; der 13.
  anteilig darin, jeder Tag genau einmal abgerechnet.
- **Ferien- und Stundensaldo am Austritt mit dem Stundensatz inkl. 13.**, ohne Zuschlag; negativ nur bei Kündigung
  durch die Person ([Frage 1]), dann mit Warnung OR 323b; `holiday_pay` ± und neu `time_debit`.
- **Positives Stundenkonto am Austritt** wie eine 2b-Auszahlung (Überzeit zuerst, 125 %).
- **Freigebbar ab dem Zahltag = A**, eigene Datei, Ausführung am Tag der Datei ([Frage 2]).
- **Nachlauf rechnet die Differenz selbst** (neu − abgerechnet, auf den Rappen), im laufenden Monat und höchstens im
  Dezember des Austrittsjahrs; mit QST-Zeile oder nach einem Todesfall Halt.
- **Ferienkürzung** als Vorschlag mit eigener Buchungsart `vacation_cut`, Kalenderjahr, Tage × Grad ÷ 30, erster
  Monat frei, abgerundet auf Minuten; offen bei der Schlussabrechnung → Halt.
- **Lohnausweis als A4-Papier im Aufbau von Formular 11**, kein ELM; ganze Franken je Ziffer, 8 und 11 aus den
  gerundeten; Unfalltaggeld in Ziffer 7 «Unfalltaggeld UVG» ohne Bemerkung (Gegenrechnung 15.12.2026), Bonus immer in Ziffer 3, Nachzahlung Vorjahr in Ziffer 4;
  Kreuz 13.1.1 nie; keine Unterschrift; Rektifikat über `documents.replace`.
- **Jahreslisten als Ableitung**, ein Feld `pay.year` mit Teilen; FAK in der AHV-Lohnbescheinigung; Jugendliche
  ohne AHV-Pflicht nicht darin, aber in der Suva-Liste; Invariante Σ Abrechnungen = Liste auf den Rappen.
- **Keine eigenen Abmelde-Aufgaben für AHV und QST** (Lohnbescheinigung bzw. Mutation A); PK, FAK und Suva (Unfall
  läuft) mit Aufgabe am Austrittstag.

---

## 11 · Was in 3 **nicht** gebaut wird

- Lohnnachgenuss bei Tod (OR 338), Abgangsentschädigung (OR 339b), Lohn nach fristloser Entlassung (OR 337c) –
  Halt bzw. von Hand mit der Treuhand.
- Nachlauf für QST-Personen mit QST-pflichtiger Zeile und nach einem Todesfall – Halt. Eine Rückforderung bucht das ERP
  (Vorschuss), die Rechnung an die Person schreibt der Admin.
- Verschuldete Absenz (OR 329b Abs. 1) – keine Absenzart.
- ELM/Swissdec, Einreichung an Kassen oder Steuerämter (der Admin reicht die Dokumente ein), Rentenbescheinigung,
  Lohnausweis für Kantone mit direkter Einreichung.
- Ziffern 2.1, 2.3, 5, 6, 10.2, 13.3, 14 des Lohnausweises (keine Eingaben); Feld F und G ([Frage 5]).
- Ausbildungsbestätigung der Familienzulage (B10), Quellensteuer anderer Kantone, Tarifwechsel unter dem Jahr,
  Jahresmodell.
- Kündigung, Fristen, Sperrfristen, Abredeversicherung, Zeugnis, Rückgabe, Aufbewahrung – `d3_recht.md`.

---

## 12 · Quellen (abgerufen 15.12.2026)

- ESTV, *Wegleitung zum Ausfüllen des Lohnausweises bzw. der Rentenbescheinigung*, gültig ab 1.1.2026 (Rz 6–12
  Felder, 13–15 Ziffer 1, 27 Ziffer 3, 28 Ziffer 4, 33/35 Ziffer 7, 42–48, 52–60 Spesen, 63–67 Bemerkungen, 74–75):
  https://www.estv.admin.ch/dam/de/sd-web/afP1GDFr8gE3/dbst-form-lohna-wegleitung-2026-de.pdf
- Informationsstelle AHV/IV, *Merkblatt 2.01 Lohnbeiträge an die AHV, die IV und die EO* (Lohndeklaration bis 30.1.,
  Akonto, Freibetrag unterjährig, nachträgliche Lohnzahlungen Ziffern 20–23): https://www.ahv-iv.ch/p/2.01.d
- SVA St. Gallen, Formular 1075 «Lohnbescheinigung vereinfachtes Verfahren» (Spalten).
- Suva, *Lohndeklaration* (bis 31.1., Höchstbetrag, BU/NBU getrennt): https://www.suva.ch
- Swissmem, *Rückforderung zu viel bezogener Ferien* (herrschende Lehre, Arbeitnehmerkündigung, Betriebsferien,
  Minusstunden).
- WEKA, *Austritt eines Mitarbeitenden: Sozialversicherungen* (Abmeldung PK/FAK, UVG-Nachdeckung).
- OR Art. 329b (Kürzung), Wortlaut über https://www.droit-bilingue.ch
- ESTV, Kreisschreiben Nr. 45 Quellensteuer (satzbestimmendes Einkommen bei Ein- und Austritt, aperiodische
  Leistungen, Familienzulagen periodisch) und FAQ der Kantone.
- ESTV, Tarifdatei `tar26sg.txt` (Stand 10.12.2025) – Platzhalter, bis `tar27sg` publiziert ist.
- Gesetze: OR 321c, 323b, 324, 324a, 329b, 329d, 335c, 338, 339; ArG 13; AHVG 3, AHVV 6quater; AVIG 3; UVG 16;
  ATSG 19; FamZG 13; FamZV 10; DBG 84, 89.

## Entscheide 15.12.2026 (Inhaber und Leitung) – gelten vor den offenen Fragen oben und in d3_recht.md

1. **Minus-Saldo** (zu viel bezogene Ferien, Minusstunden): abgezogen **nur, wenn die Person selbst kündigt** (Inhaber), gerechnet wie H3a, nur bis zum pfändbaren Teil (OR 323b Abs. 2); kündigt die Firma: nie (H3b). Die Vertragsvorlage bekommt die Klausel (Ziffer 15).
2. **Zahltag der Schlussabrechnung** = Austrittstag A (OR 339; Leitung).
3. **AHV-Akonto bezahlt** trägt den Betrag als Pflicht (Leitung).
4. **Lohnausweis F/G**: gibt es nicht, leer (Inhaber).
5. **Kassen** sind noch offen (Inhaber): Name der AHV-/FAK-Kasse und der Pensionskasse werden Angaben in den Lohn-Sätzen der Gesellschaft; Abmeldung PK und FAK als Aufgabe am Austrittstag, AHV über die Lohnbescheinigung.
6. **Lohnnachgenuss beim Tod** (d3_recht Frage 2): eine Aufgabe mit dem Betrag nach Regel, bezahlt von Hand; ein eigener Empfänger erst beim ersten Fall (Leitung).
7. **Arbeitszeugnis** (d3_recht Frage 3): von Hand unterschrieben, Scan abgelegt (löst das Original ab), PDF im Konto (Leitung).
8. **Freistellung** (d3_recht Frage 4): die Faustregel nur als Vorschlag in der Vorschau, der Admin entscheidet (Leitung).
   Gegenrechnung 15.12.2026: der Hinweis gilt nur für Ferien (höchstens ¼–⅓ der Freistellung, BGE 128 III 271);
   Überstunden gelten nie als bezogen ohne Einverständnis (OR 321c Abs. 2, BGE 123 III 84).
9. **Austrittstag aus der Kündigung** (Gegenrechnung 15.12.2026): der Lohn liest A aus der angekündigten
   Kündigung (`notice`), nicht erst aus dem 0-h-Vertrag – die Schlussabrechnung lässt sich am Tag A freigeben
   und bezahlen (OR 339). Der Halt «Austritt nach der Datei des Monats» betrifft nur echte Spätfälle.
