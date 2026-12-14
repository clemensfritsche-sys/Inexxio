# Lohn · Bauplan

> **Kopfstatus:** Entwurf vom 14.12.2026, wartet auf die Freigabe des Inhabers. Nichts davon ist
> gebaut. Konzept und klickbares Mockup:
> https://claude.ai/artifact/7r4RWZb4fomcb7nEhWggmu (Konzept) ·
> https://claude.ai/artifact/5HGtKt6C8mLXcHFnbTrfy6 (Mockup). **Wo Mockup oder Konzept diesem Plan
> widersprechen, gilt der Plan** – er hat die Fachprüfung vom 14.12.2026 eingearbeitet (§16).
> Gilt, bis es gebaut ist; danach gilt CLAUDE.md, und dieser Plan bekommt «gebaut» in den Kopf.

## 1 · Ziel

Das ERP rechnet den Lohn selbst – kein Treuhänder, kein zweites Programm. **Ein Vertrag ab
Stichtag**; alles andere leitet das System ab: Lohn, Abzüge, Zahlung, Meldungen, Lohnausweis und
was zu tun ist. Der erste echte Lohnlauf ist der **Januar 2027, Zahltag Montag 25.1.2027**.

Am Ende gilt:
- Jede Lohnabrechnung stimmt **auf den Rappen** mit einer unabhängigen Gegenrechnung überein.
- Jede Zahl auf einem Papier ist aus gespeicherten Eingaben abgeleitet und nachvollziehbar
  (Basis × Satz = Betrag, Quelle des Satzes mit Stichtag).
- Was das System nicht sicher rechnen kann, **rechnet es nicht**: der Lauf hält an und sagt, was
  fehlt oder was von Hand einzutragen ist. Nie ein stiller Fehler.

## 2 · Entscheide des Inhabers

Massgebend ist, **was in der Schweiz üblich und richtig ist – nicht ein bestehender Vertrag**.

1. **Lohn rechnen wir selbst im ERP.** Der Treuhänder kann einmal im Jahr prüfen.
2. **Alle im Monatslohn.** Kein Stundenlohn, keine Lernenden. Pensum in %, 100 % = 42.5 h je
   Woche (an der Gesellschaft).
3. **Zahltag am 25.**; fällt er auf ein Wochenende oder einen Feiertag, am Werktag davor.
4. **13. Monatslohn im Dezember**, bei Ein- und Austritt anteilig (beim Austritt mit dem letzten
   Lohn).
5. **Überstunden nach Gesetz** (OR 321c): Freizeit gleicher Dauer, wenn beide einverstanden sind,
   sonst ausbezahlt mit 25 % Zuschlag. Den Zuschlag schriftlich ausschliessen ist eine Wahl am
   Vertrag, **Standard aus**. Überzeit über 45 h je Woche (ArG 13) immer mit 25 %, ausser mit
   Freizeit ausgeglichen.
6. **Keine Krankentaggeld-Versicherung.** Die Firma zahlt bei Krankheit 100 % weiter nach
   Art. 324a OR und **Zürcher Skala**; der Vertrag nennt sie.
7. **Die NBU-Prämie trägt die Person** (Abzug vom Lohn).
8. **BVG wird nicht gerechnet**: fester Betrag aus der Beitragsliste der Pensionskasse, vom Admin
   eingetragen.
9. **Pauschalspesen** sind ein freiwilliges Feld am Vertrag.
10. **Übernahme von Steiner per 1.1.2027** (Art. 333 OR): Dienstjahre ab dem Eintritt bei Steiner,
    keine neue Probezeit, Ferien- und Überstundensaldi **mit 0** (zugesichert; siehe §16 B1 – das
    System nimmt trotzdem einen Startwert, falls er nicht 0 ist).
11. **Lohnausweis 2026** stellt Steiner aus.
12. **Löhne sehen nur die Person und der Admin.** Die KI liest sie nur, wenn sie für genau diese
    Person arbeitet.
13. **Kein eigener Bereich «zu tun»**; Aufgaben wie überall im ERP.
14. **Die Person füllt ihre Angaben selbst** (Konto), lohnrelevante gelten erst nach Bestätigung
    durch den Admin.
15. **Kein Prozessmodul für den Lohn** und **nicht im Modul «Zahlung»**; die Zahlungen-Liste der
    Gesellschaft zeigt die Löhne mit.
16. **Papiere in gewöhnlicher Schrift** (Etiketten ohne Grossbuchstaben, gebaut 14.12.2026,
    Commit `396816a0`).

## 3 · Grundsätze (verbindlich, aus CLAUDE.md – hier angewandt)

1. **Gespeichert wird nur, was jemand eingibt.** Lohn, Abzüge, Saldi, Aufgaben, Listen sind
   Ableitungen. Eingefroren wird erst mit **«Prüfen und freigeben»** – dann ist die Abrechnung ein
   Dokument, das sich nie ändert.
2. **Append-only** für alles Lohnrelevante (DB-Trigger wie `time_contracts`). Eine Änderung ist
   eine neue Zeile ab Stichtag; ein Fehler ist eine **Korrekturzeile im nächsten Lauf**, nie eine
   Änderung.
3. **Eine Sache, eine Stelle.** Der Rechenkern ist **eine reine Funktion ohne Datenbank**
   (`domain/payroll`). Jede Lohnart steht **einmal** im Katalog mit ihren Basen (§7.2). Jede
   Tageszählung hat einen Namen und wird nie vermischt (§7.4). Eine Rundungsregel.
4. **`can` ist Auskunft und Tor.** «Prüfen und freigeben» steht nur da, wenn der Lauf vollständig
   ist; sonst sagt jede fehlende Angabe ihren Satz an ihrer Stelle (`payroll.run_problems` ↔
   `assert_run`).
5. **Nichts scheitert still.** Was nicht unterstützt ist (§5.2), hält den Lauf der betroffenen
   Person an, mit einem Satz.
6. **Das Schloss gilt überall**: Verlauf, Zahlungen-Liste, Aufgaben, «Auf einen Blick», Wissen der
   KI, MCP, Log (§9).
7. **Das Feld erklärt sich** (Länge, Muster, Bereich, Beispiel am Feld; Abweisung nennt ihr Feld).
8. **7-Tage-Regel** wie in der Zeiterfassung: kein Vertrag, kein Satz, keine Angabe älter als
   7 Tage – ausser durch eine Korrektur (Nachzahlungs- bzw. Korrekturzeile).
9. **Nicht rückwärtskompatibel**: was der Plan ersetzt, wird entfernt, nicht mitgeschleppt.

## 4 · Begriffe

| Wort | Bedeutung |
|---|---|
| **Anstellung** | Der heutige Vertrag der Zeiterfassung (`time_contracts`), erweitert um Lohn. Gilt ab Stichtag; jede Änderung ein neuer Vertrag; Austritt = 0 h. |
| **Personalangabe** | Eine lohnrelevante Angabe zu einer Person ab Stichtag (AHV-Nr., Zivilstand, Kind, Bewilligung, IBAN, BVG-Betrag, QST-Tarif …). Von der Person **gemeldet**, vom Admin **bestätigt**. |
| **Sätze** | Die Beitragssätze einer eigenen Gesellschaft ab Stichtag (aus Verfügungen und Policen). |
| **Lohnart** | Eine Zeile der Abrechnung mit festen Basen: zählt sie für AHV, ALV, UVG, QST, BVG, 13.? In welche Ziffer des Lohnausweises? |
| **Lohnlauf** | Ein Monat einer eigenen Gesellschaft (oder eine Schlussabrechnung), mit Objektnummer. Zustand abgeleitet: Vorschau · freigegeben · Datei erstellt · bezahlt · storniert. |
| **Lohnabrechnung** | Dokument an der Person, eingefroren mit der Freigabe. Die Wahrheit – es gibt kein Lohnjournal daneben. |
| **Zeile von Hand** | Bonus, Vorschuss, Nachzahlung, Korrektur, Taggeld Suva, EO, Pfändung, Naturalleistung: eine Zeile mit Lohnart, Betrag, Grund; append-only. |

## 5 · Umfang

### 5.1 Was gebaut wird

Eintritt (auch Übernahme) · Personalangaben mit Bestätigung · Sätze je Gesellschaft · monatlicher
Lohnlauf mit Teilmonaten, 13. Monatslohn, Überstunden-Auszahlung, Spesen, Pauschalspesen,
Familienzulagen, Krankheit (Zürcher Skala), Unfall (Suva-Taggeld), EO/Mutterschaft als Zeile von
Hand, Rentner-Freibetrag, Altersgrenzen, Höchstlöhne kumuliert · Quellensteuer (Monatsmodell,
Tarifdatei) · Zahlungsdatei pain.001 · Quellensteuer-Abrechnung · Austritt mit Schlussabrechnung ·
Jahresende (Lohnausweis, Lohnbescheinigung AHV, Suva-Lohnsummen, Listen) · Papiere: Lohnabrechnung,
Lohnausweis, Arbeitsvertrag (Verfassen gibt es), Abredeversicherung, Arbeitszeugnis.

### 5.2 Was der Lauf abweist (mit Satz, die Person hält an – kein Rechnen von Hand im Code)

Kurzarbeit · Lohn in Fremdwährung · Grenzgänger DE (Tarife L–Q) · Wohnsitz im Ausland · mehr als
ein Quellensteuer-Kanton je Person und Monat · Tarif C ohne Angaben zum Ehegatten · geringfügiger
Lohn ohne Wahl «Beiträge verlangt». Jedes davon wird gebaut, **sobald es eine Person betrifft** –
dann mit eigenem Soll-Fall des Fachexperten (§12).

### 5.3 Bewusst nicht (vorerst)

Swissdec/ELM · E-Banking-Anbindung (pain.001 ist ein Upload) · Buchung in eine Buchhaltung ·
Stundenlohn · Lernende · Kapitalleistungen, Beteiligungen, VR-Honorare · Arbeitgeberbescheinigung
ALV als Formular (die Zahlen liefert eine Liste) · Lohn-Export (Änderungsakte E11 bleibt) ·
Monatsabschluss V6 als eigener Schritt (§8.9: die Freigabe friert ein, das genügt).

## 6 · Datenmodell (Migrationen ab 207)

### 6.1 Anstellung = `time_contracts` erweitert

Neue Spalten (alle append-only wie bisher, eine Zeile je Stichtag):

| Spalte | Art | Regel |
|---|---|---|
| `monthly_wage` | Numeric(10,2) | effektiver Monatslohn brutto (beim Pensum), > 0 ausser Austritt |
| `function` | Text ≤ 80 | Funktion, Pflicht |
| `thirteenth` | Bool | 13. Monatslohn ja/nein (Standard ja) |
| `no_overtime_surcharge` | Bool | Zuschlag OR 321c schriftlich ausgeschlossen (Standard nein) |
| `flat_expenses` | Numeric(8,2) null | Pauschalspesen je Monat, leer = keine |
| `flat_expenses_kind` | Text null | `small` (13.2.1) · `car` (13.2.2) · `other` (13.2.3) – nur mit Betrag |
| `probation_months` | SmallInt | 0–3; bei Übernahme 0 |
| `service_from` | Date null | «Dienstjahre ab», nur am ersten Vertrag, sonst leer |
| `contributions_wanted` | Bool | nur bei geringfügigem Lohn relevant (§5.2) |
| `ahv_allowance_waived` | Bool | Verzicht auf den Rentner-Freibetrag (gilt ab Kalenderjahr des Stichtags) |
| `exit_kind` · `exit_reason` | Text null | nur am Austritt (0 h): `employee` · `company` · `mutual` · `fixed_end` · `death`; Grund freiwillig |

- **Wochenstunden** bleiben die Wahrheit (`weekly_minutes`); das Pensum ist abgeleitet aus der
  Normalarbeitszeit der Gesellschaft (`pay_rates.normal_weekly_minutes`). Eingabe im Formular als
  %, gespeichert Minuten. Angezeigt: «80 % · 34 h · bei 100 % = 6'700».
- **Arbeitgeber** = die Gesellschaft am Vertrag (`company_object_id`, gibt es). Das Formular
  belegt sie mit der Firma der Person vor und zeigt die Wahl nur, wenn es mehrere eigene
  Gesellschaften gibt.
- Abgeleitet (nie gespeichert): Pensum, Lohn bei 100 %, Stundensatz, Kündigungsfrist (OR 335c),
  Ende der Probezeit (verlängert um Krankheit/Unfall, OR 335b), Budget der Lohnfortzahlung.

### 6.2 Personalangaben – `staff_facts` (neu)

Eine Tabelle für jede lohnrelevante Angabe ab Stichtag, **append-only**:

`id · person_object_id · kind · key · valid_from · value (JSONB) · entered_by · confirmed_by ·
confirmed_at · replaces_id · created_at`

- **`kind`** aus einem Katalog in `domain/staff_facts.py` (EIN Ort, je Art ein Pydantic-Modell =
  das Feld erklärt sich): `ahv_nr` (756.xxxx.xxxx.xx, Prüfziffer EAN-13) · `sex` (für das
  Referenzalter) · `civil_status` (mit Datum) · `nationality` · `permit` (Art B/C/L/F/N/G/keine,
  gültig bis, Dokument) · `church` (QST: Y/N) · `iban` (Prüfziffer mod 97, keine QR-IBAN) ·
  `child` (`key` = laufend; Name, Geburtsdatum, Wohnland) · `spouse` (für Tarif C: erwerbstätig,
  Kanton/Land, Pensum; für die QST-Pflicht: Schweizer Pass oder C) · `other_employment` (Pensum
  anderswo, für den Gesamtbeschäftigungsgrad) · **nur Admin:** `allowance` (`key` = Kind; Art
  Kinder · Ausbildung · Differenz, Betrag nur bei Differenz, ab · bis, Verfügung der FAK als
  Dokument) · `bvg` (Anteil Person, Anteil Firma je Monat, aus der Beitragsliste) · `qst_tariff`
  (Code z. B. «A0N», Kanton) · `takeover` (Startwerte: Ferien, Stundenkonto, Krankheitstage im
  laufenden Dienstjahr – §8.10).
- **Gemeldet ↔ bestätigt**: was die Person meldet, steht mit `confirmed_by = NULL` und gilt **nicht**
  für den Lohn, bis der Admin bestätigt (rotes Zeichen beim Admin). Bestätigen = eine neue Zeile mit
  `replaces_id` und `confirmed_by` (append-only bleibt wahr). Was der Admin selbst einträgt, ist
  gleich bestätigt.
- Lesen: `staff_facts.at(person, kind, day)` = jüngste bestätigte Zeile mit `valid_from ≤ day`.
  **Eine** Funktion.
- Wohnort und Wohnkanton = die private Standardanschrift im Adressbuch (gibt es) – kein zweites Feld.
  Kanton aus PLZ: `domain/swiss_zip` (Tabelle PLZ → Kanton, amtliche Liste, im Repo).
- Geburtsdatum bleibt `user_profiles.date_of_birth` (gibt es, Pflicht für Personal).

### 6.3 Sätze der Gesellschaft – `pay_rates` (neu)

`id · company_object_id · valid_from · rates (JSONB) · entered_by · created_at`, append-only, je
Stichtag eine Zeile mit **dem ganzen Satz** (kein Flickwerk über mehrere Zeilen). Inhalt
(Pydantic-Modell `domain/payroll.Rates`, jedes Feld beschrieben):

Normalarbeitszeit 100 % (Minuten) · AHV/IV/EO Person/Firma · Verwaltungskosten (% der Beiträge;
gestaffelt: Stufen nach Jahreslohnsumme) · ALV Person/Firma + Höchstlohn · FAK (% Firma) · UVG BU
(% Firma), NBU (% Person, ggf. je Geschlecht), Höchstlohn · Familienzulagen je Art (Kanton der
Gesellschaft) · Mindestlohn für Familienzulagen · Rentner-Freibetrag · Grenze geringfügiger Lohn ·
BVG-Grenzwerte (nur zur Warnung) · QST-Bezugsprovision (% je Einreichungsart) · Nummern: AHV-
Abrechnungsnummer, Suva-Kundennummer, PK-Vertragsnummer, QST-Nummer (ID SSL) · Lohnkonto (IBAN der
Gesellschaft, gibt es in `company_settings.iban`).

Die gesetzlichen Werte (AHV, ALV, Höchstlöhne, Freibetrag, BVG-Grenzen) schlägt das System je Jahr
**vor** (`domain/payroll.LEGAL[2027]`, mit Quelle); der Admin übernimmt sie mit seinen Werten aus
den Verfügungen in einem Klick. Fehlt für ein Jahr der Satz, hält der Lauf an.

### 6.4 Quellensteuer-Tarife – ein Dokument

Die amtliche Tarifdatei (ESTV-Recordformat, je Kanton und Jahr, z. B. `tar27tg.txt`) ist ein
**Dokument an der eigenen Gesellschaft** im neuen Pflichtfeld `company.qst_tariff` (Angaben:
Kanton, Jahr). Ein Leser `domain/qst_tariff.parse` (rein, getestet gegen die echte Datei);
Ergebnis zwischengespeichert je Dokument (Prüfsumme). Fehlt die Datei für Kanton und Jahr einer
Person, hält ihr Lauf an («Tarif TG 2027 fehlt – Datei der ESTV ablegen»). Kein Entwickler nötig
für den Jahreswechsel.

### 6.5 Lohnlauf – `pay_runs`, Zeilen von Hand – `pay_lines` (neu)

- **`pay_runs`**: `object_id` (Objektnummer, Typ «Lohnlauf» in `objects.TYPES`) ·
  `company_object_id` · `month` (Date, 1. des Monats) · `kind` (`regular` · `final`) ·
  `person_object_id` (nur bei `final`) · `created_by` · `created_at`. Eindeutig: je Gesellschaft
  und Monat ein regulärer Lauf, der nicht storniert ist (partieller Unique-Index über eine
  abgeleitete Spalte ist nicht möglich → Prüfung unter Sperre `locks.PAYROLL` + Ereignis).
  Ein Lauf entsteht mit dem ersten Öffnen der Vorschau eines Monats (Anlegen = Öffnen), nie im Takt.
- **Zustand nur aus Ereignissen im Log** (`services/log.event`): `pay.released` (mit Prüfsumme der
  Vorschau), `pay.cancelled` (Grund), `pay.file` (Dokument der Datei), `pay.paid` (Tag). Abgeleitet:
  Vorschau → freigegeben → Datei erstellt → bezahlt; storniert nur vor `pay.file`.
- **`pay_lines`**: `id · run_object_id null · person_object_id · month · art · amount · basis_days
  null · reason · document_id null · created_by · created_at · voids_id null`. Append-only; eine
  falsche Zeile wird mit `voids_id` zurückgenommen (wie `void` in der Zeiterfassung). Zeilen gehören
  zu **Person und Monat**, nicht zum Lauf – so übersteht eine Zeile ein Storno.
- **Spesen**: Dokument an der Person im neuen Feld `pay.expense` (Angaben: Betrag, Datum; die KI
  liest sie vor). Der Admin bestätigt am Dokument («Für den Lohn bestätigen», Ereignis
  `pay.expense_ok`); der nächste Lauf nimmt jede bestätigte, noch nicht ausbezahlte. Ausbezahlt =
  steht in einer freigegebenen, nicht stornierten Abrechnung.
- **Überstunden-Auszahlung**: eine Buchung der Zeiterfassung mit neuer Art `payout` (Minuten aus dem
  Stundenkonto, Admin, 7-Tage-Regel gilt) – daraus die Lohnzeile. Überzeit (ArG) als eigene Art
  `payout_ot` (Zuschlag immer).

### 6.6 Dokumente (neue Pflichtfelder in `domain/documents.FIELDS`)

| Feld | Wo | Teil | Wer sieht |
|---|---|---|---|
| `pay.slip` | Person | `pay:<Lauf>` | Person + Admin (Schloss = [Person]) |
| `pay.certificate` | Person | `pay:<Jahr>` | Person + Admin |
| `pay.expense` | Person | – | Person + Admin |
| `pay.file` | Lohnlauf | – | Admin |
| `pay.qst` | Lohnlauf | `qst:<Kanton>` | Admin |
| `staff.permit` · `staff.allowance` · `staff.registration` | Person | `staff:<Zeile>` | Person + Admin |
| `company.qst_tariff` | eigene Gesellschaft | `qst:<Kanton>:<Jahr>` | Admin |

`PRIVATE_PARTS` bekommt `pay` und `staff`. Jedes Papier entsteht über `documents.file`, Quelle
`payroll`, Schloss gesetzt, **nie löschbar** (10 Jahre).

### 6.7 Was entfernt bzw. geändert wird

- `services/voucher_input.iban_of` und die ungeprüfte IBAN der Gesellschaft → **eine** Stelle
  `domain/iban.py` (Form, Prüfziffer mod 97, QR-IBAN erkennen), überall benutzt.
- `time_contracts.vacation_weeks = 0` («gesetzlich») rechnet ab sofort 5 Wochen bis zum Ende des
  Jahres des 20. Geburtstags (gibt es: `legal_weeks`) – prüfen, dass es der Lohn genauso liest.
- `docs/zeiterfassung-spezifikation.md` §12.1 (Export für die Lohnbuchhaltung) wird gestrichen.

## 7 · Der Rechenkern (`domain/payroll.py`, rein)

### 7.1 Eingabe und Ausgabe

`calc(person_month: PersonMonth) -> Slip` – keine Datenbank, keine Uhr. `PersonMonth` sammelt
`services/payroll.gather` (EINE Stelle): Verträge, bestätigte Personalangaben, Sätze, Zeit-Ableitung
des **Vormonats** (Krankheit, Unfall, Auszahlungen, Absenzen) und des laufenden Monats (Lohn),
Zeilen von Hand, bestätigte Spesen, **kumulierte Werte des Jahres aus den freigegebenen
Abrechnungen** (AHV-, ALV-, UVG-Lohn, Freibetrag, QST), Tarif. `Slip` = Zeilen (Lohnart, Basis,
Satz, Betrag, Quelle), Summen, Kumulierte, Warnungen, Abweisungen.

### 7.2 Lohnarten (Katalog, je Art EINE Zeile)

Je Lohnart: Wort · Vorzeichen · AHV · ALV · UVG-Prämie · QST · 13.-Basis · BVG-Info · Ziffer
Lohnausweis · Rundung. Der Fachexperte legt den Katalog in Durchlauf 2 **vor dem Bau** fest (§12);
mindestens:

Monatslohn · Teilmonat · 13. Monatslohn · Überstunden (mit/ohne Zuschlag) · Überzeit · Bonus/
Gratifikation (Ziffer 3) · Nachzahlung (laufendes Jahr / Vorjahr) · Lohnfortzahlung Krankheit
(massgebender Lohn) · Kürzung Unfall 20 % · Taggeld Suva (AHV/ALV nein, NBU nein, QST ja, Ziffer 1)
· EO/Mutterschaft (AHV/ALV ja, QST ja; über den Arbeitgeber) · Kinder-/Ausbildungs-/Differenzzulage
(AHV nein, QST ja, Ziffer 1) · Naturalleistung/Privatanteil Geschäftsauto (Brutto + Abzug, kein
Geld) · Ferienentschädigung (Austritt) · Spesen effektiv (keine Basis) · Pauschalspesen (keine
Basis, nach Netto, Ziffer 13.2.x) · Vorschuss/Rückzahlung (keine Basis) · Korrektur (Basen wie die
korrigierte Art) · Pfändung (nach Netto, eigene Zahlung) · Abzüge: AHV/IV/EO, ALV, NBU, BVG, QST.

### 7.3 Reihenfolge

1. **Grundlohn je Vertragsabschnitt** des Monats: Monatslohn × Kalendertage des Abschnitts ÷
   Kalendertage des Monats.
2. Variable Teile des Vormonats (Zeit) und Zeilen von Hand.
3. **Krankheit**: Verbrauch des Budgets je Dienstjahr (Zürcher Skala, Kalendertage × Grad der
   Arbeitsunfähigkeit, Übernahmewert §8.10). Über dem Budget: Lohn 0 für diese Tage – als Zeile
   «Lohnfortzahlung erschöpft», **nie still** (Warnung in der Vorschau, Hinweis NBU-Nachdeckung).
4. **Unfall**: Unfalltag voll; zwei Wartetage 80 %; ab dem 3. Tag nach dem Unfalltag «Kürzung
   20 %» und «Taggeld Suva» (Betrag von Hand aus der Suva-Abrechnung; das System rechnet ihn zur
   Kontrolle vor: versicherter Verdienst inkl. 13. und Zulagen ÷ 365 × 80 %, Abweichung > 1 % →
   Warnung).
5. **Basen** je Versicherung aus dem Katalog.
6. **Altersregeln** an EINER Stelle (`domain/payroll.ages`): AHV ab 1.1. nach dem 17. Geburtstag;
   Referenzalter (65; Frauen Jg. 1961–63 mit 64 J. + 3/6/9 Mt.); ALV endet ab dem Monat nach dem
   Referenzalter; Freibetrag 1'400 je Monat ab dem Folgemonat, kumuliert, ausser verzichtet.
7. **Höchstlöhne ALV und UVG kumuliert**: Höchstlohn bis heute = 148'200 ÷ 360 × Beschäftigungstage
   (30/360) des Jahres; Abzug des Monats = Soll kumuliert − schon abgezogen (darf negativ sein).
8. **Beiträge**: AHV/IV/EO, ALV, NBU (nur ≥ 8 h je Woche), BVG (Betrag aus der Personalangabe),
   Firma: AHV, ALV, VK (% der AHV-Beiträge), FAK, BU, BVG-Anteil.
9. **Quellensteuer** (§7.5).
10. **Netto** = Brutto − Abzüge; danach Spesen, Pauschalspesen, Vorschuss; dann Pfändung.
11. **Rundung**: jeder Betrag auf 0.05 (ROUND_HALF_UP) – **eine** Funktion `money.round5`;
    kumulierte Werte rechnen mit den gerundeten Beträgen, damit Summe der Abrechnungen = Lohnbescheinigung.
12. **Negativer Auszahlungsbetrag**: wird nie ausbezahlt; Auszahlung 0 und Rest als Zeile
    «Verrechnung aus <Monat>» im Folgemonat, höchstens bis zum Existenzminimum (Art. 323b) – die
    Vorschau sagt es.
13. **Dezember**: 13. Monatslohn = 1/12 der Grundlöhne des Jahres (Zeiten ohne Lohn zählen nicht –
    so im Vertragstext), Ausgleich der Höchstlöhne und des Freibetrags.

### 7.4 Tageszählungen (benannt, nie vermischt)

`calendar_month` (Lohn im Teilmonat) · `days_360` (ALV-/UVG-Höchstlohn, QST-Teilmonat auf 30 Tage)
· `days_365` (Suva-Taggeld) · `service_year` (Zürcher Skala, Kündigungsfrist, Sperrfristen ab
«Dienstjahre ab») · Zahltag (25., sonst Werktag davor nach Feiertagen der Gesellschaft) ↔
Ausführungstag der Zahlung (Bankwerktag davor).

### 7.5 Quellensteuer

- **Pflicht** (`qst.liable`): ohne Schweizer Pass und ohne C, oder Wohnsitz im Ausland; **nicht**,
  wenn verheiratet mit Schweizer Pass oder C. Ende ab dem Monat nach C, Einbürgerung oder Heirat.
- **Kanton** = Wohnkanton am letzten Tag des Monats (Wechsel wirkt ab dem 1. des Folgemonats).
- **Satzbestimmendes Einkommen**: periodische Teile im Teilmonat auf 30 Tage hochgerechnet,
  aperiodische (Bonus, 13., Überstunden-Auszahlung, Ferienentschädigung) danach dazu; bei Teilzeit
  mit weiterer Stelle der Gesamtbeschäftigungsgrad, sonst auf 100 % umgerechnet (StP 112 Nr. 2).
- **Satz** aus der Tarifdatei (Kanton, Jahr, Code, Stufe). Abzug = steuerbares Einkommen × Satz.
- **Abrechnung je Kanton und Monat** (Dokument `pay.qst`, Liste je Person: Bruttolohn, Tarif,
  Stufe, Beschäftigungsgrad, Steuer), Bezugsprovision nach Einreichungsart (2 % elektronisch, 1 %
  sonst – Wert an den Sätzen, nach Auskunft der Steuerverwaltung TG). Frist 20. des Folgemonats
  (Aufgabe).
- **Korrektur** eines falschen Tarifs: Korrekturzeile mit Bezug auf Monat und Tarif, bis Ende März
  des Folgejahres.

## 8 · Abläufe

### 8.1 Eintritt
1. Admin legt die Anstellung an (Formular «Vertrag», gibt es – erweitert, §6.1).
2. Aufgaben entstehen (§10): Personalangaben vollständig · Arbeitsvertrag unterschreiben ·
   Anmeldung AHV, PK, (QST innert 8 Tagen), FAK-Anträge, BVG-Betrag eintragen.
3. Arbeitsvertrag: Verfassen (gibt es) aus der Anstellung – die Fakten (Lohn, Pensum, Überstunden-
   Regel, Zürcher Skala, Zahltag 25., Pauschalspesen) gehen als Vorgabe ins Verfassen; Unterschreiben
   (gibt es).

### 8.2 Monatlicher Lohnlauf
1. **Ab dem 8. des Monats** ist der Vormonat in der Zeiterfassung abgeschlossen (7-Tage-Regel) –
   vorher zeigt die Vorschau «vorläufig» und lässt nicht freigeben.
2. Vorschau je Person (`payroll.preview`, rechnet, schreibt nichts) mit Warnungen.
3. **«Prüfen und freigeben»** (Admin, `can`): rechnet noch einmal, vergleicht die Prüfsumme mit
   der gezeigten Vorschau (sonst 409 «inzwischen geändert»), schreibt je Person das Dokument
   `pay.slip` (Angaben = die ganze `Slip`), das Ereignis `pay.released`. **Keine Mail** – die Person
   sieht die Abrechnung im Konto; Senden ist eine gewöhnliche Mail aus der Eingabe (U20).
4. **«Zahlungsdatei erstellen»**: pain.001.001.09 (§8.11) als Dokument `pay.file`; ab jetzt kein
   Storno mehr.
5. **«Bezahlt»** am Lauf (Tag) → Ereignis `pay.paid`; die Zahlungen-Liste zeigt es.
6. **Stornieren** (vor der Datei): Ereignis `pay.cancelled`, die Abrechnungen bekommen den Zustand
   «storniert» (abgeleitet), ein neuer Lauf für denselben Monat ist möglich.

### 8.3 Korrektur
Nach der Datei nur über eine **Zeile von Hand** im nächsten Lauf (Art «Korrektur» oder
«Nachzahlung», Bezug Monat). Rückwirkende Vertragsänderung: der Vertrag bleibt unter der
7-Tage-Regel; die Differenz ist eine Nachzahlungszeile.

### 8.4 Krankheit
Absenz «krank» (gibt es, mit Grad über `minutes`). Abschnitt «Lohn» an der Person zeigt «Lohnfort-
zahlung Krankheit: noch 65 von 70 Tagen (4. Dienstjahr)». Familienzulagen laufen über das Budget
hinaus noch im Monat des Ereignisses + 3 Monate.

### 8.5 Unfall
Absenz «unfall» (gibt es) → Aufgabe «Unfall der Suva melden» (sofort). Taggeld als Zeile von Hand
aus der Suva-Abrechnung (§7.3 Nr. 4).

### 8.6 Militär, Zivildienst, Mutterschaft, Vaterschaft
Absenzen gibt es. Die EO-Abrechnung trägt der Admin als Zeile von Hand ein (Lohnart EO); der Lohn
läuft nach Vertrag. Zähler EO-Tage für den Lohnausweis.

### 8.7 Überstunden und Überzeit
Bleiben im Stundenkonto. Auszahlung = Buchung `payout` (Admin) → Lohnzeile: Stunden ×
Stundensatz (Monatslohn × 13 ÷ (Wochenstunden × 52)) × 1.25 (× 1.00 nur mit Ausschluss am Vertrag).
Überzeit (Woche > 45 h) zählt die Zeiterfassung als Hinweis mit Jahreszähler (170 h); ihre
Auszahlung `payout_ot` immer × 1.25.

### 8.8 Spesen und Pauschalspesen
Spesen: Quittung im «+» → Dokument `pay.expense` → Admin bestätigt → nächster Lauf. Pauschale:
vom Vertrag, nach dem Netto, ohne Abzüge, nur mit genehmigtem Spesenreglement (Feld an den Sätzen:
«Spesenreglement genehmigt am …», Dokument); ohne Genehmigung weist der Vertrag die Pauschale ab
(sonst wäre sie Lohn).

### 8.9 Warum kein Monatsabschluss (V6)
Die 7-Tage-Regel macht den Vormonat am 8. unveränderlich; die Freigabe friert alle verwendeten
Zahlen in die Abrechnung ein. Ändert sich danach etwas rückwirkend (Geburtsdatum, Vertrag), zeigt
die nächste Vorschau die Differenz als Vorschlag einer Korrekturzeile – ein zweiter Abschluss wäre
eine zweite Wahrheit.

### 8.10 Übernahme von Steiner per 1.1.2027
- Je Person ein Vertrag ab 1.1.2027 mit `service_from` = Eintritt bei Steiner, Probezeit 0.
- **Startwerte** als Personalangabe `takeover` (Admin, einmal): Ferien-Resttage, Stundenkonto,
  Krankheitstage im laufenden Dienstjahr. Standard 0. Die Zeiterfassung liest Ferien und Konto
  daraus als Buchung am 1.1.2027 (abgeleitet, keine zweite Buchung).
- Aufgaben: AHV, PK, QST, **FAK-Anträge neu** (auch bei gleicher Kasse), Suva-Police.

### 8.11 Zahlungsdatei (pain.001.001.09, SPS 2026)
Ein B-Level je Kategorie: **Löhne** mit `CtgyPurp=SALA`, `BtchBookg=true`, Anzeige `CND`
(vertraulich) · **Pfändungen** und übrige in einem eigenen B-Level. `MsgId`, `PmtInfId`,
`EndToEndId` eindeutig (aus Lauf und Person). Strukturierte Adresse aus dem Adressbuch (`StrtNm`,
`PstCd`, `TwnNm`, `Ctry` – ohne Ort/Land kein Export). `ReqdExctnDt` = Bankwerktag vor dem
Zahltag. Geprüft gegen das XSD vor dem Ablegen (Test und Laufzeit).

### 8.12 Austritt
1. Kündigung erfassen: Datum, wer kündigt → Vorschlag des Austrittstags (OR 335c ab
   «Dienstjahre ab»; in der Probezeit 7 Tage); bei Kündigung durch die Firma Prüfung der
   **Sperrfristen** (OR 336c) gegen die Absenzen – Satz, wenn die Kündigung nichtig wäre.
2. Austrittsvertrag (0 h) mit Art und Grund.
3. **Schlussabrechnung** als eigener Lauf: Lohn bis zum Austritt, anteiliger 13., Ferienentschädigung
   bzw. Abzug, Überstunden, Ausgleich Höchstlöhne/Freibetrag – fällig mit dem Austritt (OR 339).
4. Aufgaben: Abmeldung AHV, PK, QST, FAK · Lohnausweis · Brief Abredeversicherung (Nachdeckung
   endet am …) · Arbeitszeugnis · Rückgabe Hilfsmittel.

### 8.13 Jahresende
Lohnausweis je Person (Formular 11, §9.2) · Liste AHV-Lohnbescheinigung (bis 30.1.) ·
Suva-Lohnsummen · FAK-Zulagen · BVG-Jahreslohn fürs neue Jahr · QST-Hinweis NOV (31.3., > 120'000) ·
Aufgabe «Sätze <Jahr> eintragen» und «Tarifdatei <Jahr>» ab 1.12.

## 9 · Papiere und Schloss

### 9.1 Lohnabrechnung (A4, `a4.Doc`, wie jedes Papier)
Wort «Lohnabrechnung», Nr. = Lohnlauf-Nummer, Datum = Zahltag. Fakten: Monat · AHV-Nr. · Funktion ·
Pensum · (QST: Tarif, Satz). Zeilen: Lohnart · Menge/Satz · Basis · Betrag. Summen: Bruttolohn ·
Abzüge · Nettolohn · Spesen/Pauschalen · **Auszahlung** (fett), darunter «Zahlbar am 25.01.2027 auf
CH93 … 1» (IBAN gekürzt). Kumulierte ALV-/UVG-Löhne klein. Inhalt nach OR 323b.

### 9.2 Lohnausweis (Formular 11)
Eigene Vorlage **im amtlichen Layout** (Wegleitung des Jahres; die für 2027 erscheint
voraussichtlich im Dezember 2026), Felder A–I und 1–15 nach §16 (Checkliste §8). Der Fachexperte
prüft Feld für Feld gegen die Wegleitung; die Darstellung muss der amtlichen Vorlage entsprechen.

### 9.3 Schloss und Log
- Alle neuen Tabellen in `history.PRIVATE` (nur Person + Admin sehen ihre Zeilen im Verlauf).
- **Log**: `staff_facts.value`, `pay_lines.amount`, die Lohnspalten von `time_contracts` und
  `pay_rates.rates` sind **geheime Spalten** (im Log «[geheim]»; die Tabelle selbst ist append-only
  und die Geschichte) – `domain/log.SECRET_COLUMNS` wird je Tabelle erweitert. AHV-Nr. erscheint nie
  im Log.
- Lohn-Dokumente mit Schloss [Person]; Zahlungen-Liste: Lohnzeilen nur für Admin bzw. die Person.
- KI: `ai_tools.reader` sieht nichts davon; im «+» liest sie nur die Person, für die sie arbeitet
  (gibt es). Wächter in `test_schloss` erweitern.

## 10 · Aufgaben (abgeleitet, `services/tasks`)

Schlüssel `pay:` und `staff:`; Ort = Abschnitt «Lohn» der Person bzw. der Lauf; Recht Admin, ausser
was die Person selbst tun muss (Angaben melden).

| Aufgabe | Wann | Für |
|---|---|---|
| Personalangaben vollständig | Anstellung ohne AHV-Nr., IBAN, Zivilstand, Bewilligung … | Person, ab 5 Tagen Admin |
| Angabe bestätigen | gemeldet, nicht bestätigt | Admin |
| Arbeitsvertrag unterschreiben | Anstellung ohne unterschriebenen Vertrag | Admin |
| Anmeldung AHV / PK / FAK / QST (8 Tage) | Eintritt ohne Bestätigung (Dokument `staff.registration`) | Admin |
| BVG-Betrag fehlt / prüfen | AHV-Jahreslohn ≥ Eintrittsschwelle ohne Betrag; 25. Geburtstag, Referenzalter, Lohnänderung, Jahreswechsel | Admin |
| Zulage endet / Ausbildung belegen | 16. Geburtstag, Ende Ausbildung | Admin |
| Lohnlauf fällig | ab dem 8., Zahltag in ≤ 10 Tagen | Admin |
| Zahlungsdatei / bezahlt | freigegeben ohne Datei / Zahltag vorbei ohne «bezahlt» | Admin |
| QST-Abrechnung | bis 20. des Folgemonats | Admin |
| AHV-Akonto | am 10. (nur wenn an den Sätzen «monatlich») | Admin |
| Unfall melden | Absenz «unfall» | Admin |
| Probezeit endet | 14 Tage vorher (Datum am Vertrag; ein Zeichen, kein Wecker) | Admin |
| Austritt: Abmeldungen, Lohnausweis, Abredeversicherung, Rückgabe | nach dem Austrittsvertrag | Admin |
| Jahresende: Lohnausweis, Lohnbescheinigung, Suva, Sätze, Tarifdatei | Dezember/Januar | Admin |
| Spesen bestätigen | Dokument `pay.expense` ohne Bestätigung | Admin |

## 11 · Oberfläche

- **Person, Abschnitt «Lohn»** (nach «Zeit», nur Person + Admin, `components/erp/pay/`): Anstellung
  (die Verträge, erweitert), Personalangaben (gemeldet/bestätigt), Lohnfortzahlung, Abrechnungen
  (Dokumente), Zeilen von Hand. Wie im Mockup.
- **Konto, Abschnitt «Lohn»**: Personalangaben melden (derselbe Weg wie Adressen –
  `SELF_SERVICE` mit Gegenstück im ERP), Abrechnungen ansehen.
- **Eigene Gesellschaft, Abschnitt «Lohn»** (Admin): Sätze ab Stichtag, Tarifdateien, Lohnläufe
  (Liste), Spesenreglement.
- **Lohnlauf** = Datensatz mit eigener Seite (Objektnummer, Verlauf): Vorschau je Person,
  Warnungen, «Prüfen und freigeben», Datei, bezahlt, QST-Abrechnungen.
- Design: Skill `inexxio-design-system`, Abschnitte wie das Konto; Beträge tabellarisch.

## 12 · Durchläufe (jeder auf develop lauffähig)

| Durchlauf | Inhalt | Fertig bis |
|---|---|---|
| **1 · Anstellung und Angaben** | Migration 207 (Anstellung, `staff_facts`, `pay_rates`), `domain/iban`, `domain/swiss_zip`, Formulare ERP/Konto, Bestätigen, Aufgaben Eintritt, Übernahme-Startwerte, Vertrag verfassen mit Fakten, Schloss/Log | **23.12.2026** |
| **2 · Lohnlauf** | Rechenkern + Lohnarten + Tageszählungen, Quellensteuer (Tarifdatei), Lauf (Vorschau, Freigabe, Storno), Lohnabrechnung, pain.001, QST-Abrechnung, Krankheit, Unfall, Spesen, Überstunden-Auszahlung, Zahlungen-Liste | **15.1.2027** |
| **Parallellauf Januar** | ERP-Lauf Januar 2027 gegen die unabhängige Gegenrechnung (§13), Abweichung = 0.00 | **20.1.2027** |
| **Erster echter Lauf** | Freigabe, Datei, Upload im E-Banking (Ausführung Fr 22.1.), Zahltag Mo 25.1.2027 | **22.1.2027** |
| **3 · Austritt und Jahresende** | Kündigung mit Fristen/Sperrfristen, Schlussabrechnung, Lohnausweis Formular 11, Listen AHV/Suva/FAK/BVG, Abredeversicherung, Zeugnis, Akonto | **31.3.2027** (spätestens vor dem ersten Austritt) |

**Rückfallebene**: ist der Parallellauf am 20.1. nicht auf den Rappen gleich, zahlt der Januar mit
der Gegenrechnung (von Hand im E-Banking), und das ERP läuft im Februar wieder parallel. Kein Lohn
kommt zu spät.

## 13 · Agenten und Qualitätssicherung

Jeder Durchlauf geht durch dieselben sieben Tore. **Wer baut, prüft nicht sein eigenes Werk.**

| Rolle | Wer | Aufgabe | Wann |
|---|---|---|---|
| **Leitung (Architekt)** | Hauptsitzung | Plan, Schnitt der Aufgaben, Entscheide, Zusammenführen, Push, CI | immer |
| **Fachexperte Lohn** | eigener Agent, mit Websuche, **ohne Code-Zugriff auf den Bau** | schreibt **vor dem Bau** die Soll-Fälle (Eingaben + erwartete Abrechnung auf den Rappen, mit Quelle) und den Lohnarten-Katalog; prüft nach dem Bau die Ergebnisse | Tor 1 und 5 |
| **Rechtsprüfer** | eigener Agent | Vertragstexte, Kündigung/Sperrfristen, Abredeversicherung, Lohnausweis-Layout, DSG/Aufbewahrung | Tor 1 und 5 |
| **Bauer Backend** | Agent je Paket (Worktree) | Migration, Fachschicht, Dienste, Routen, Tests nach den Soll-Fällen | Tor 2 |
| **Bauer Oberfläche** | Agent (Worktree) | Abschnitte ERP/Konto/Gesellschaft/Lauf nach Mockup und Design-System | Tor 2 |
| **Gegenrechner** | eigener Agent, **sieht den Code nicht** | rechnet dieselben Fälle unabhängig (eigenes Skript aus den Regeln des Experten) – Abweichung = Befund | Tor 4 |
| **Code-Prüfer** | `/code-review` (hoch) | Korrektheit, CLAUDE.md-Regeln (eine Stelle, append-only, can=Tor, Felder erklärt, kein still) | Tor 5 |
| **Prüfer Schloss/Datenschutz** | eigener Agent | jede Tür: Verlauf, Log, Aufgaben, Zahlungen-Liste, KI, MCP, Suche, Dokumente – nur Person + Admin | Tor 5 |
| **Prüfer Oberfläche** | eigener Agent | Screenshots 1440/390 gegen Mockup, Design-System, Lesbarkeit der Papiere | Tor 5 |
| **Tester Staging** | eigener Agent (Playwright) | Ablauf Ende-zu-Ende auf inexxio-dev mit Testpersonen (Max, Anna, Lukas) – keine Mail hinaus | Tor 6 |
| **Doku** | Hauptsitzung | CLAUDE.md (Ist-Stand), `docs/history/…`, Änderungsakte, Kopfstatus dieses Plans | Tor 7 |

**Die sieben Tore je Durchlauf**
1. **Soll vorher**: Fachexperte und Rechtsprüfer schreiben die Soll-Fälle (`backend/tests/payroll_cases/*.yaml`) – Leitung nimmt sie ab.
2. **Bau** in Paketen (Backend vor Oberfläche), jedes Paket mit seinen Tests.
3. **Lokal grün** wie die CI (Schema aus den Migrationen, `INEXXIO_REQUIRE_DB=1`).
4. **Gegenrechnung**: jeder Soll-Fall unabhängig nachgerechnet – Abweichung 0.00.
5. **Prüfer parallel** (Code, Schloss, Oberfläche, Fach, Recht); jeder Befund wird behoben oder mit Grund verworfen.
6. **Staging**: Push auf develop, CI grün, Tester Ende-zu-Ende, Screenshots an den Inhaber.
7. **Inhaber testet** auf Staging und gibt frei; Doku nachgezogen; erst dann der nächste Durchlauf.
   Produktion nur über den Release-PR mit Freigabe (Regel 7).

## 14 · Tests und Wächter

- **Soll-Fälle** (mindestens): Max 80 % Dez + Jan · Eintritt am 15. · Austritt am 10. · Lohnerhöhung
  im Monat · 13. bei Eintritt im Juli · Kinder- und Ausbildungszulage, Zulage endet · Krankheit über
  das Budget (1. und 4. Dienstjahr, 50 %) · Unfall über den Monatswechsel · Überstunden mit/ohne
  Zuschlag, Überzeit · Höchstlohn ALV/UVG überschritten, Pensum reduziert (negativer Ausgleich) ·
  Rentner mit Freibetrag und mit Verzicht · Person unter 18 · QST A0N Teilmonat, Bonus (aperiodisch),
  13. im Dezember, Kantonswechsel · Pfändung · negativer Netto · Storno und neuer Lauf · Korrektur
  im Folgemonat · Übernahme mit Startwerten · Pauschalspesen mit/ohne Reglement.
- **Invarianten** (`tests/invariants.py`): Summe der Abrechnungen = Lohnbescheinigung · jede
  Auszahlung = Zeile in genau einer pain.001 · kein Lohnbetrag im Log im Klartext · keine Lohnzeile
  für Unbefugte in irgendeiner Route · jeder Betrag ein Vielfaches von 0.05 · append-only per Trigger.
- **Wächter** je gegen seine Bug-Form gegengeprüft: Lohnart ohne vollständige Basen · Route mit
  Lohndaten ohne Schloss · Tageszählung ohne Namen · pain.001 gegen XSD.
- **`tests/matrix.py`** bekommt die Lohnfälle; `scripts.scenario_report` zeigt sie.

## 15 · Was der Inhaber liefert (bis 5.1.2027)

1. **Ausgleichskasse**: Verfügung 2027 (Abrechnungsnummer, Verwaltungskosten-Satz, Akonto monatlich?).
2. **FAK**: Beitragssatz 2027; **Anträge Familienzulagen** je Kind neu ab 1.1.2027.
3. **Suva**: Prämienverfügung 2027 (BU, NBU, Kundennummer).
4. **Pensionskasse**: Beitragsliste 2027 je Person (Anteil Person/Firma), Vertragsnummer.
5. **Quellensteuer TG**: Anmeldung als Schuldner (ID SSL-Nr.), Tarifdatei TG 2027 (ESTV), Auskunft:
   gilt das Portal eQuest als elektronisch (2 % oder 1 %)?
6. **Je Person**: AHV-Nr., IBAN, Zivilstand, Kinder, Bewilligung, Konfession (nur QST), Wohnadresse –
   die Personen melden es im Konto, du bestätigst.
7. **Steiner, schriftlich**: Ferien bis 31.12.2026 bezogen (sonst Resttage), Überstunden ausbezahlt
   (sonst Saldo), Krankheitstage im laufenden Dienstjahr je Person, Eintrittsdaten.
8. **Spesenreglement**: nur wenn Pauschalspesen bezahlt werden – genehmigt durch die
   Steuerverwaltung TG.
9. **Unterschriebene Arbeitsverträge** ab 1.1.2027 (aus dem ERP verfasst).

## 16 · Fachprüfung 14.12.2026 – eingearbeitet

Geprüft gegen AHV-Merkblätter 2.01/2.08/6.xx, StP TG 112/122, Wegleitung Lohnausweis 2026, SIX IG
SPS 2026; Werte 2027 bestätigt: AHV 5.3/5.3 · ALV 1.1/1.1 bis 148'200 · UVG 148'200 · Freibetrag
1'400 · geringfügig 2'500 · BVG 23'040/26'880/92'160/65'280 · Zulagen TG 215/280 · EO max. 220.
Korrigiert gegenüber dem Konzept:

| # | Befund | Im Plan |
|---|---|---|
| B1 | Ferien gehen bei Art. 333 OR mit über und dürfen nicht ausbezahlt werden (329d) | Startwert §8.10, Bestätigung Steiner §15.7 |
| B2 | Krankheitstage des laufenden Dienstjahrs bei Steiner zählen | Startwert §8.10 |
| B3 | Höchstlohn unterjährig 148'200 ÷ 360 × Tage, nicht 12'350 je Monat | §7.3 Nr. 7 |
| B4 | Bezugsprovision 2 % nur elektronisch, sonst 1 % | §7.5, §15.5 |
| B5 | QST-Pflicht breiter als «B»; Kanton = Wohnkanton | §7.5 |
| B6 | QST-Satz aus der Tarifdatei, nicht fest je Person | §6.4, §7.5 |
| B7 | pain.001 vertraulich: SALA + BtchBookg + CND; Adresse strukturiert | §8.11 |
| B8 | Suva-Taggeld: QST ja, Lohnausweis Ziffer 1, keine NBU | §7.2 |
| B9 | Ferien unter 20: 5 Wochen | §6.7 |
| B10 | Referenzalter AHV 21 | §7.3 Nr. 6, `sex` §6.2 |
| B11 | Familienzulagen beim Übergang neu beantragen | §8.10, §15.2 |
| B12 | AHV-Akonto am 10., Lohnbescheinigung bis 30.1. | §10, §8.13 |
| – | Pauschalspesen: Ziffer 13.2.1/.2/.3 je Art, Bemerkung Reglement | §6.1, §8.8 |
| – | Schlussabrechnung mit dem Austritt fällig, nicht erst nach dem 7. | §8.12 |
| – | Unfall: Unfalltag voll, 2 Wartetage 80 %, Taggeld ab 3. Tag nach dem Unfalltag | §7.3 Nr. 4 |

Noch einzuholen (nicht aus öffentlichen Quellen): FAK-Satz TG 2027, Verwaltungskosten der Kasse,
Suva-Sätze 2027, Tarifdatei QST TG 2027, eQuest = elektronisch?, Wegleitung Lohnausweis 2027
(§15). Die volle Prüfliste mit Quellen liegt bei den Soll-Fällen von Durchlauf 2.

## 17 · Risiken

| Risiko | Gegenmittel |
|---|---|
| Termin Januar zu knapp | Rückfallebene §12; Durchlauf 1 ist ohne Lohnlauf nützlich |
| Falscher Satz aus einer Verfügung | Sätze mit Dokument der Verfügung; Vorschau zeigt Satz + Quelle; Gegenrechnung |
| Quellensteuer zu wenig abgezogen (Arbeitgeber haftet) | Lauf hält ohne bestätigten Tarif und Tarifdatei an |
| Lohndaten sichtbar für Unbefugte | Schloss an jeder Tür, Prüfer Schloss, Invariante |
| Regel ändert sich (2028) | Werte nur in `pay_rates` / `LEGAL[Jahr]` / Tarifdatei, nie im Code verstreut |
| Sonderfall taucht auf | §5.2: der Lauf hält mit Satz an; gebaut wird mit eigenem Soll-Fall |
