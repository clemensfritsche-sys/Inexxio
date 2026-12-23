# Lohn · Bauplan

> **Kopfstatus:** **freigegeben** vom Inhaber am 14.12.2026 (Fassung 2, nach zwei unabhängigen
> Prüfungen – §17; Entscheide 17 und 18 vom Inhaber geändert). Durchlauf 1 **gebaut** (14.12.2026, auf Staging, `docs/history/2026-12-14-lohn-durchlauf-1.md`); Durchlauf 2a **gebaut** (15.12.2026, auf Staging, `docs/history/2026-12-15-lohn-durchlauf-2a.md`); Durchlauf 2b **gebaut** (15.12.2026, auf Staging, `docs/history/2026-12-15-lohn-durchlauf-2b.md`); Durchlauf 3 **gebaut** (15.12.2026, auf Staging, `docs/history/2026-12-15-lohn-durchlauf-3.md`); offen ist nur, was CLAUDE.md unter «Noch nicht gebaut» nennt. Inhaber 15.12.2026: kein GAV; Quellensteuer hat der Inhaber selbst, Wohnkanton SG. Konzept und klickbares Mockup: https://claude.ai/artifact/7r4RWZb4fomcb7nEhWggmu ·
> https://claude.ai/artifact/5HGtKt6C8mLXcHFnbTrfy6. **Wo Mockup oder Konzept diesem Plan
> widersprechen, gilt der Plan.** Gilt, bis es gebaut ist; danach gilt `docs/stand/lohn.md`, und dieser Plan
> bekommt «gebaut» in den Kopf.
>
> **Vereinfacht am 15.12.2026** (Entscheide des Inhabers, `docs/history/2026-12-15-lohn-einfach.md`): keine
> Form der Kündigung (fehlt das Schreiben: Hinweis «Zugang beweisen») · keine gestaffelten Verwaltungskosten ·
> Normalarbeitszeit als Vorbelegung der Wochenstunden · keine Zulage «keine» · Nachweisfrist fest je Absenzart ·
> QST-Anmeldung als Dokument (`staff.registration`, Teil `staff:qst-in`) · keine 60-s-Sperre beim Wisch · **kein
> Austrittsvertrag** (die Anstellung endet an A aus der Kündigung; `exit_kind` · `exit_reason` · `arg_group` weg) ·
> **eine** Lohnart «Überstunden und Überzeit» zu 125 % · **die Bundeswerte stehen im Code**
> (`domain/payroll_federal`). Wo dieser Plan anderes sagt, gilt `docs/stand/lohn.md`.

## 1 · Ziel

Das ERP rechnet den Lohn selbst – kein Treuhänder, kein zweites Programm. **Ein Vertrag ab
Stichtag**; alles andere leitet das System ab: Lohn, Abzüge, Zahlung, Meldungen, Lohnausweis und
was zu tun ist. Der erste echte Lohnlauf ist der **Januar 2027, Zahltag Montag 25.1.2027**.

Am Ende gilt:
- Jede Lohnabrechnung stimmt **auf den Rappen** mit einer unabhängigen Gegenrechnung überein.
- Jede Zahl auf einem Papier ist aus gespeicherten Eingaben abgeleitet und nachvollziehbar
  (Basis × Satz = Betrag, Satz mit Stichtag und Quelle).
- Was das System nicht sicher rechnen kann, **rechnet es nicht**: der Lauf hält für diese Person
  an und sagt mit einem Satz, was fehlt. Nie ein stiller Fehler.

## 2 · Entscheide

Massgebend ist, **was in der Schweiz üblich und richtig ist – nicht ein bestehender Vertrag**.

**Vom Inhaber (14.12.2026)**
1. **Lohn rechnen wir selbst im ERP.** Der Treuhänder kann einmal im Jahr prüfen.
2. **Alle im Monatslohn.** Kein Stundenlohn, keine Lernenden. Pensum in %, 100 % = 42.5 h je
   Woche (an der Gesellschaft).
3. **Zahltag am 25.**; fällt er auf ein Wochenende oder einen Feiertag, am Werktag davor.
4. **13. Monatslohn im Dezember**, bei Ein- und Austritt anteilig.
5. **Überstunden nach Gesetz** (OR 321c): Freizeit gleicher Dauer, wenn beide einverstanden sind,
   sonst ausbezahlt mit 25 % Zuschlag; den Zuschlag schriftlich ausschliessen ist eine Wahl am
   Vertrag, **Standard aus**. Überzeit (ArG 13) immer nach Gesetz.
6. **Keine Krankentaggeld-Versicherung.** Die Firma zahlt bei Krankheit 100 % weiter nach
   Art. 324a OR und **Zürcher Skala**; der Vertrag nennt sie.
7. **Die NBU-Prämie trägt die Person.**
8. **BVG wird nicht gerechnet**: fester Betrag aus der Beitragsliste der Pensionskasse.
9. **Pauschalspesen** sind ein freiwilliges Feld am Vertrag.
10. **Übernahme von Steiner per 1.1.2027** (Art. 333 OR): Dienstjahre ab dem Eintritt bei Steiner,
    keine neue Probezeit, Ferien- und Überstundensaldi **0** (zugesichert – Bestätigung §15.7).
11. **Lohnausweis 2026** stellt Steiner aus; **alles vor dem 1.1.2027 ist Sache von Steiner**.
12. **Löhne sehen nur die Person und der Admin.**
13. **Kein eigener Bereich «zu tun»**; Aufgaben wie überall im ERP.
14. **Die Person füllt ihre Angaben selbst** (Konto); lohnrelevante gelten erst nach Bestätigung
    durch den Admin.
15. **Kein Prozessmodul, nicht im Modul «Zahlung».**
16. **Papiere in gewöhnlicher Schrift** (gebaut 14.12.2026, Commit `396816a0`).

**Fachlich entschieden in diesem Plan (der Inhaber kann widersprechen)**
17. **Die KI liest, was die Person sieht – wie überall** (Inhaber 14.12.2026): Lohn-Routen stehen
    im Katalog wie jede Route; die KI im Gespräch des Admins sieht, was der Admin sieht, die einer
    Person nur ihren Lohn. Was ohne Person für alle gespeichert wird (Wissen, «Auf einen Blick»),
    liest nur Offenes – Lohn-Dokumente tragen immer ein Schloss und fallen dort von selbst heraus.
18. **Der Arbeitsvertrag entsteht wie bisher im Dokument-Entwurf** (Verfassen mit der KI, Inhaber
    14.12.2026); die Anstellung gibt ihre Fakten als Vorgabe ins Verfassen.
19. **Militär, Zivildienst, Zivilschutz: der Lohn läuft zu 100 % weiter**, die EO geht an die Firma
    (wie bei Krankheit – einfach und für alle gleich). Auf der Abrechnung ändert sich nichts.
20. **Die Lohnabrechnung ist elektronisch im Konto** (alle Mitarbeitenden haben eines); die
    Zustimmung steht in der Vertragsvorlage (OR 323b).

## 3 · Grundsätze (aus CLAUDE.md, hier angewandt)

1. **Gespeichert wird nur, was jemand eingibt.** Lohn, Abzüge, Aufgaben, Listen sind Ableitungen.
   Eingefroren wird mit **«Prüfen und freigeben»**.
2. **Append-only** für alles Lohnrelevante, per DB-Trigger. Eine Änderung ist eine neue Zeile;
   ein Fehler ist eine **Korrekturzeile**, nie eine Änderung. Die Liste der append-only-Tabellen
   steht an EINER Stelle (§6.8).
3. **Eine Sache, eine Stelle.** Der Rechenkern ist eine reine Funktion ohne Datenbank
   (`domain/payroll`); jede Lohnart steht einmal im Katalog mit ihren Basen; jede Tageszählung hat
   einen Namen; eine Rundungsregel.
4. **Lesen schreibt nie.** Die Vorschau ist ein reines `GET`; erst «Prüfen und freigeben» schreibt.
5. **`can` ist Auskunft und Tor.** «Prüfen und freigeben» steht nur da, wenn die Person vollständig
   ist; sonst sagt jede fehlende Angabe ihren Satz (`payroll.person_problems` ↔ `assert_person`).
6. **Nichts scheitert still.** Was nicht unterstützt ist (§5.2), hält die betroffene Person an.
7. **Das Schloss gilt überall** (§9.3) – Verlauf, Log, Aufgaben, Zahlungen-Liste, KI, MCP, Suche.
8. **Das Feld erklärt sich** (Länge, Muster, Bereich, Beispiel am Feld; Abweisung nennt ihr Feld).
9. **Freigegebene Monate sind zu.** Lohneingaben (Sätze, Personalangaben, Zeilen) dürfen
   zurückliegen – eine Verfügung kommt oft spät –, aber nichts ändert einen freigegebenen Monat:
   wirkt eine neue Angabe auf einen, hält der nächste Lauf dieser Person mit dem Satz an «wirkt auf
   den freigegebenen Januar – Korrekturzeile erfassen». Für die **Anstellung** gilt weiter die
   7-Tage-Regel der Zeiterfassung (sie ist zugleich ein Zeitvertrag).
10. **Nicht rückwärtskompatibel**: was der Plan ersetzt, wird entfernt.

## 4 · Begriffe

| Wort | Bedeutung |
|---|---|
| **Anstellung** | Der Vertrag der Zeiterfassung (`time_contracts`), erweitert um Lohn. Gilt ab Stichtag; jede Änderung ein neuer Vertrag; das Ende ist A aus der Kündigung. |
| **Personalangabe** | Eine lohnrelevante Angabe ab Stichtag (AHV-Nr., Zivilstand, Kind, Bewilligung, IBAN, BVG-Betrag, QST-Tarif …). Von der Person **gemeldet**, vom Admin **bestätigt**. |
| **Sätze** | Die Beitragssätze einer eigenen Gesellschaft ab Stichtag (aus Verfügungen und Policen). |
| **Lohnart** | Eine Zeile der Abrechnung mit festen Basen (AHV, ALV, UVG-Prämie, QST, 13., Ziffer Lohnausweis). |
| **Lohnlauf** | Gesellschaft + Monat (oder Schlussabrechnung einer Person). **Keine Tabelle, kein Datensatz**: er besteht aus seinen Abrechnungen und Ereignissen an der Gesellschaft. Zustand abgeleitet: Vorschau · freigegeben · Datei erstellt · bezahlt. |
| **Lohnabrechnung** | Eine Zeile in `wage_slips` (die eingefrorene Rechnung, geheim) + ihr Papier (Dokument an der Person). Die Wahrheit – kein Lohnjournal daneben. |
| **Zeile von Hand** | Bonus, Vorschuss, Nachzahlung, Korrektur, Naturalleistung: Lohnart, Betrag, Grund; append-only. |

## 5 · Umfang

### 5.1 Was gebaut wird
Eintritt (auch Übernahme) · Personalangaben mit Bestätigung · Sätze je Gesellschaft · Lohnlauf mit
Teilmonaten, 13. Monatslohn, Familienzulagen, Altersgrenzen, Rentner-Freibetrag, Höchstlöhne
kumuliert · Quellensteuer (Monatsmodell, Tarifdatei, nur Kanton der Gesellschaft) · Zahlungsdatei
pain.001 · QST-Abrechnung · Krankheit (Zürcher Skala) · Unfall (Taggeld) · Militär (Lohn läuft) ·
Spesen, Pauschalspesen · Überstunden-Auszahlung · Austritt mit Schlussabrechnung · Jahresende
(Lohnausweis, Listen) · Papiere: Lohnabrechnung, Lohnausweis, Arbeitsvertrag (Verfassen),
Abredeversicherung, Arbeitszeugnis (Verfassen).

### 5.2 Was die Person anhält (mit Satz – gebaut erst beim ersten echten Fall, mit eigenem Soll-Fall)
Kurzarbeit · Fremdwährung · Grenzgänger · Wohnsitz im Ausland · Quellensteuer in einem anderen
Kanton als dem der Gesellschaft · Kantonswechsel im Monat · Tarif C ohne Angaben zum Ehegatten ·
geringfügiger Lohn (≤ 2'500 im Jahr) · Lohnpfändung · negativer Auszahlungsbetrag · Mutterschaft · Leistungen nach dem Austritt · QST-Person ohne Wohnkanton an der Anschrift.

### 5.3 Bewusst nicht
Swissdec/ELM · E-Banking-Anbindung (pain.001 ist ein Upload) · Buchhaltung · Stundenlohn ·
Lernende · Kapitalleistungen, Beteiligungen, VR-Honorare · Arbeitgeberbescheinigung ALV als
Formular (eine Liste liefert die Zahlen) · Lohn-Export (Änderungsakte E11 bleibt) · Monatsabschluss
V6 (§8.9) · ein eigener Datensatz-Typ «Lohnlauf» (§4).

## 6 · Datenmodell (Migrationen ab 207)

### 6.1 Anstellung = `time_contracts` erweitert
Neue Spalten, **alle nullable** (bestehende Zeilen bleiben unverändert – der Trigger verbietet
UPDATE; Lohn gibt es erst ab dem ersten Vertrag mit `monthly_wage`). **Jeder neue Vertrag trägt den Lohn** – geprüft von `contract_problem`; «nur Zeit» gibt es nicht (15.12.2026).

| Spalte | Art | Regel |
|---|---|---|
| `monthly_wage` | Numeric(10,2) | effektiver Monatslohn brutto beim Pensum, > 0 ausser Austritt |
| `function` | Text ≤ 80 | Funktion |
| `thirteenth` | Bool | 13. Monatslohn (Standard ja) |
| `flat_expenses` · `flat_expenses_kind` | Numeric(8,2) · Text | Pauschale je Monat; Art `small` (Ziffer 13.2.1) · `car` (13.2.2) · `other` (13.2.3) |
| `probation_months` | SmallInt | 0–3, leer = 3 (`PROBATION_DEFAULT`); Übernahme 0; ohne abgelegten unterschriebenen Vertrag gilt 1 Monat (OR 335b Abs. 2); die Frist darin ist fest 7 Tage |
| `service_from` | Date null | «Dienstjahre ab», nur am ersten Vertrag |
| `ahv_allowance_waived` | Bool | Verzicht auf den Rentner-Freibetrag |
| `replaces_id` | FK null, unique | **Berichtigung** eines falsch erfassten Vertrags: innerhalb von 7 Tagen und solange kein Monat damit freigegeben ist |

- Wochenstunden sind die einzige Eingabe; das Pensum ist abgeleitet aus der Normalarbeitszeit der
  Gesellschaft (unter dem Feld «= 80 % von 42.5 h», angezeigt «80 % · 34 h · bei 100 % = 6'700»).
- Kündigungsfrist und Frist in der Probezeit gelten immer nach dem Gesetz (OR 335b, 335c); der
  Überstundenzuschlag ist nie ausgeschlossen (ausbezahlt immer 125 %). Die Spalten `notice_months`,
  `probation_notice_days`, `no_overtime_surcharge` warten auf ihren Drop (`docs/backlog.md`).
- Der AHV-Freibetrag-Verzicht steht nur in der Maske, wenn die Person im Jahr das Referenzalter
  erreicht oder erreicht hat (`TimeView.ahv_waiver`).
- **Arbeitgeber** = die Firma der Person (`user_profiles.company_object_id`, `time_book.company_id`;
  Inhaber 16.12.2026) – der Vertrag trägt keine Gesellschaft mehr; wer einen Vertrag hat, zeigt auf eine
  unserer (`people.employment_problem`). Wechselt sie, rechnet der Lohn ab da mit der neuen; freigegebene
  Abrechnungen behalten ihre (`wage_slips.company_object_id`).
- Abgeleitet: Pensum, Lohn bei 100 %, Stundensatz, Kündigungsfrist, Ende der Probezeit (verlängert
  um Krankheit/Unfall), Budget der Lohnfortzahlung.
- **Vor der Migration** auf dev und prod prüfen, welche Verträge es gibt (ein Vertrag ab 1.1.2027
  ohne Lohn bekommt per «Berichtigung» seinen Lohn).

### 6.2 Personalangaben – `staff_facts` (neu, append-only)
`id · person_object_id · kind · key · valid_from · value (JSONB) · confirmed_by null ·
replaces_id null (unique) · created_by · created_at`

- **`kind`** aus dem Katalog `domain/staff_facts.py` (je Art ein Pydantic-Modell = das Feld erklärt
  sich): `ahv_nr` (Prüfziffer EAN-13) · `sex` (Referenzalter) · `civil_status` · `nationality` ·
  `permit` (B/C/L/F/N/G/keine, gültig bis) · `church` (QST) · `iban` (Prüfziffer, keine QR-IBAN) ·
  `child` (`key` = laufend; Name, Geburtsdatum, Wohnland) · `spouse` (Schweizer Pass oder C;
  erwerbstätig) · `other_employment` (Pensum anderswo, **0 = keine weitere Stelle** – Pflicht für
  QST) · **nur Admin:** `allowance` (`key` = Kind; Kinder · Ausbildung · Differenz mit Betrag; ab ·
  bis) · `bvg` (Anteil Person, Anteil Firma je Monat; «vorläufig» ankreuzbar) · `qst_tariff` (Code
  «A0N») · `sick_days_taken` (Krankheitstage im laufenden Dienstjahr bei Steiner, einmal).
- **`valid_from` ist das Datum der Tatsache** (Heirat, Geburt, ab wann der Betrag gilt) – kein
  zweites Datum in `value`.
- **Jede neue Zeile ersetzt die vorige** derselben Art und desselben Schlüssels (`replaces_id`,
  eindeutig – zwei Admins gleichzeitig: einer bekommt 409). **Bestätigt** ist eine Zeile mit
  `confirmed_by`; der Admin bestätigt eine Meldung, indem er sie (ggf. berichtigt) neu schreibt.
  Was der Admin selbst einträgt, ist bestätigt.
- Lesen: `staff_facts.at(person, kind, day)` = jüngste bestätigte, nicht ersetzte Zeile mit
  `valid_from ≤ day`. **Eine** Funktion.
- Wohnkanton = `region` der privaten Standardanschrift (Kantonskürzel aus der Adress-Suche; keine
  PLZ-Tabelle – die PLZ ist für 24 Thurgauer Paare mehrdeutig, die Anschrift nicht). Gebraucht nur bei
  Quellensteuer; fehlt er dort → §5.2.
- Geburtsdatum bleibt `user_profiles.date_of_birth`.

### 6.3 Sätze der Gesellschaft – `pay_rates` (neu, append-only)
`id · company_object_id · valid_from · rates (JSONB) · created_by · created_at` – je Stichtag **der
ganze Satz**. Inhalt (`domain/payroll.Rates`, jedes Feld beschrieben): Normalarbeitszeit 100 % ·
Verwaltungskosten (% **aller** AHV/IV/EO-Beiträge) · FAK (% Firma, Basis AHV-Lohn) · UVG BU (Firma), NBU
(Person), Höchstlohn · Familienzulagen je Art · AHV-Akonto monatlich ja/nein · Quellensteuer (Kanton der Gesellschaft: Schuldnernummer,
Bezugsprovision) · Nummern (AHV-Abrechnung, Suva, PK) · Spesenreglement genehmigt am (mit Dokument).
**Die Bundeswerte stehen im Code** (`domain/payroll_federal`, je Jahr mit Quelle: AHV/IV/EO, ALV und
Höchstlohn, FAK-Mindestlohn, Rentner-Freibetrag, geringer Lohn, BVG-Eintrittsschwelle) – eine amtliche
Schnittstelle gibt es nicht; fehlt das Jahr, hält der Lauf an. Der Admin trägt nur die Werte der
Gesellschaft aus ihren Verfügungen ein. Fehlt ein Satz für den Monat, hält der Lauf an.

### 6.4 Quellensteuer-Tarif – ein Dokument
Die amtliche Tarifdatei (ESTV-Recordformat, je Kanton und Jahr) ist ein Dokument an der eigenen
Gesellschaft, Pflichtfeld `company.qst_tariff`, Teil `qst:<Kanton>-2027` (z. B. `qst:SG-2027`). Leser `domain/qst_tariff.parse`
(rein, getestet gegen die echte Datei), Ergebnis im Speicher je Instanz (Prüfsumme als Schlüssel,
keine Tabelle). Fehlt die Datei, hält die Person an. Kein Entwickler für den Jahreswechsel.

### 6.5 Abrechnungen – `wage_slips` (neu, append-only)
`id · person_object_id · company_object_id · month · kind (regular · final) · slip (JSONB, geheim) ·
checksum · document_id · replaces_id null (unique) · created_by · created_at`

- **Eine Zeile je Person und Monat**, die gilt (nicht ersetzt). Aus diesen Zeilen liest der
  Rechenkern die kumulierten Werte des Jahres (AHV-, ALV-, UVG-Lohn, Freibetrag) – keine zweite
  Quelle.
- Das Papier ist ein Dokument an der Person (Feld `pay.slip`, Teil `pay:2027-01`); in seinen
  Angaben (`facts`) nur Monat und Art – **keine Beträge** (`facts` steht im Log im Klartext).
- **Neu freigeben** (vor der Zahlungsdatei) ersetzt die Abrechnung: neue Zeile mit `replaces_id`,
  das neue Papier löst das alte ab (`documents.replace`, gibt es – «hängt an <Nr>»). Kein eigenes
  Storno.

### 6.6 Zeilen von Hand – `pay_lines` (neu, append-only)
`id · person_object_id · month · art · amount · reason · document_id null · voids_id null (unique)
· created_by · created_at`. Gehören zu **Person und Monat** (überstehen ein Neu-Freigeben); eine
falsche wird mit `voids_id` zurückgenommen.

### 6.7 Dokumente (neue Pflichtfelder; `PART` erlaubt `pay:` · `staff:` · `qst:`, je ein Doppelpunkt)

| Feld | Wo | Teil | Wer sieht |
|---|---|---|---|
| `pay.slip` | Person | `pay:<JJJJ-MM>` | Person + Admin |
| `pay.certificate` | Person | `pay:<JJJJ>` | Person + Admin |
| `pay.expense` | Person | `pay:expense-<n>` | Person + Admin |
| `pay.file` · `pay.qst` | eigene Gesellschaft | `pay:<JJJJ-MM>` | Admin |
| `staff.contract` | Person | `staff:<Vertrag>` | Person + Admin |
| `staff.permit` · `staff.allowance` | Person | `staff:<Zeile>` | Person + Admin |
| `staff.registration` | Person | `staff:ahv` · `staff:pk` · `staff:fak` · `staff:qst` | Admin |
| `company.qst_tariff` | eigene Gesellschaft | `qst:<KT>-<JJJJ>` | Admin |

`PRIVATE_PARTS` bekommt `pay` und `staff` (`access.visible`: nur Person + Admin). Das Pflichtfeld
setzt das Schloss beim Freigeben. Jedes Papier entsteht über `documents.file`, **nie löschbar**.

### 6.8 Querschnitt
- **Append-only an EINER Stelle**: `domain/log` (oder `domain/appendonly`) hält die Liste aller
  append-only-Tabellen (heute zwei, neu fünf), ein generierter Trigger je Tabelle; Wächter: UPDATE
  und DELETE scheitern je Tabelle.
- **Geheime Spalten je Tabelle**: `domain/log.SECRET_BY_TABLE` (`staff_facts.value`,
  `wage_slips.slip`, `pay_lines.amount`, `pay_rates.rates`, die Lohnspalten von `time_contracts`),
  vereinigt in `main._log_secrets`; im Log «[geheim]». Wächter: jede Lohnspalte steht dort.
- `domain/log.OBJECT` kennt jede neue Tabelle (sonst startet der Dienst nicht).
- Sperre `locks.PAYROLL` (neuer Raum, Schlüssel = Gesellschaft) für Freigabe und Datei.
- **`domain/iban.py`**: eine Stelle für Form, Prüfziffer, QR-IBAN – ersetzt
  `voucher_input.iban_of` und prüft auch die IBAN der Gesellschaft.
- Ferien unter 20: dieselbe Funktion wie die Zeiterfassung (`legal_weeks`) – eine Stelle.
- Startwerte Ferien und Stundenkonto: die **Buchung «Übertrag bei Einführung»** (gibt es) – kein
  zweiter Weg. Nur die Krankheitstage sind eine Personalangabe.
- Entfernt: `docs/zeiterfassung-spezifikation.md` §12.1 (Export).

## 7 · Der Rechenkern (`domain/payroll.py`, rein)

### 7.1 Eingabe und Ausgabe
`calc(PersonMonth) -> WageSlip` (nie `Payslip` – den Namen trägt der QR-Zahlteil). `PersonMonth`
sammelt `services/payroll.gather` (EINE Stelle): Verträge, bestätigte Personalangaben, Sätze,
Zeit-Ableitung (§7.6), Zeilen von Hand, bestätigte Spesen, kumulierte Werte aus `wage_slips`,
Tarif. `WageSlip` = Zeilen (Lohnart, Basis, Satz, Betrag, Quelle), Summen, Kumulierte, Warnungen,
Anhalte-Gründe.

### 7.2 Lohnarten
Katalog mit je Art: Wort · Vorzeichen · AHV · ALV · UVG-Prämie · QST (periodisch/aperiodisch) ·
zählt für den 13. · Ziffer Lohnausweis · gerundet ja/nein. **Der Fachexperte legt ihn vor dem Bau
fest** (Tor 1). Mindestens: Monatslohn · 13. · Überstunden · Überzeit · Bonus/Gratifikation ·
Nachzahlung (laufendes Jahr / Vorjahr) · Lohnfortzahlung Krankheit · Lohn entfällt (Unfall) ·
Unfalltaggeld · Kinder-/Ausbildungs-/Differenzzulage · Naturalleistung (Privatanteil Auto) ·
Ferienentschädigung · Spesen · Pauschalspesen · Vorschuss/Rückzahlung · Korrektur · Abzüge AHV/IV/EO,
ALV, NBU, BVG, QST. Wächter: keine Lohnart ohne alle Basen.

### 7.3 Reihenfolge
1. **Grundlohn je Vertragsabschnitt**: Monatslohn × Kalendertage ÷ Kalendertage des Monats.
2. **Familienzulagen** nach bestätigter Bewilligung, anteilig bei Ein-/Austritt im Monat; laufen
   über das Budget der Lohnfortzahlung hinaus im Monat des Ereignisses + 3 Monate.
3. **Krankheit**: Anspruch erst nach 3 Monaten Anstellung (ausser für länger als 3 Monate
   eingegangen); Budget je Dienstjahr (Zürcher Skala) ab «Dienstjahre ab», Verbrauch =
   Kalendertage × Grad, abzüglich `sick_days_taken`. Über dem Budget: «Lohn entfällt» für diese
   Tage – Warnung in der Vorschau, Hinweis «NBU-Deckung endet am …».
4. **Unfall**: Unfalltag voll bezahlt; zwei Wartetage 80 %; ab dem 3. Tag nach dem Unfalltag
   entfällt der Lohn dieser Kalendertage, dafür **Unfalltaggeld** = versicherter Verdienst (inkl.
   13. und Zulagen, ≤ 148'200) ÷ 365 × 80 % je Kalendertag (AHV/ALV nein, NBU nein, QST ja,
   Lohnausweis Ziffer 1). Das System rechnet es selbst – der Lauf wartet nie auf die Suva; die
   Firma bekommt das Taggeld von der Suva, eine Abweichung ihrer Abrechnung ist eine Korrekturzeile.
   Die genauen Regeln (Kalendertage im Monat, Taggeld über 80 % des Lohns) legt der Fachexperte im
   Soll-Fall fest.
5. **Militär**: nichts – der Lohn läuft (Entscheid 19); Zähler EO-Tage für den Lohnausweis.
6. **Basen** je Versicherung aus dem Katalog.
7. **Altersregeln** an EINER Stelle (`domain/payroll.ages`): AHV ab 1.1. nach dem 17. Geburtstag;
   Referenzalter (65; Frauen Jg. 1961–63: 64 J. + 3/6/9 Mt.); ALV endet ab dem Monat nach dem
   Referenzalter; Freibetrag 1'400 je Monat ab dem Folgemonat, kumuliert, ausser verzichtet.
8. **Höchstlöhne ALV und UVG kumuliert**: 148'200 ÷ 360 × Beschäftigungstage (30/360) bis heute;
   Abzug des Monats = Soll kumuliert − schon abgezogen (darf negativ sein).
9. **Beiträge**: AHV/IV/EO, ALV, NBU (nur ≥ 8 h je Woche), BVG (Betrag); Firma: AHV, ALV, VK, FAK,
   BU, BVG-Anteil.
10. **Quellensteuer** (§7.5).
11. **Netto** = Brutto − Abzüge; danach Spesen und Pauschalspesen (nach Netto, ohne Abzüge;
    Pauschale entfällt in einem Kalendermonat ganz ohne Arbeit), Vorschuss/Rückzahlung.
    **Negativer Auszahlungsbetrag** → die Person hält an (§5.2).
12. **Rundung** `money.round5` (auf 0.05) für alles, was das System rechnet; Fremdbeträge (BVG aus
    der Liste, Zeilen von Hand) bleiben auf den Rappen. Kumuliert wird mit den gerundeten Beträgen.
13. **Dezember**: 13. = 1/12 der Grundlöhne des Jahres; Tage ohne Lohn und mit Unfalltaggeld zählen
    nicht (das Taggeld enthält den 13. schon). Ausgleich der Höchstlöhne und des Freibetrags.

### 7.4 Tageszählungen (benannt, nie vermischt)
`calendar_month` (Lohn) · `days_360` (Höchstlohn, QST-Teilmonat) · `days_365` (Unfalltaggeld) ·
`service_year` (Zürcher Skala, Fristen, Sperrfristen) · `payday` (25., sonst Werktag davor nach
den Feiertagen der Gesellschaft) · `execution_day` (Bankwerktag davor nach dem **Bankkalender**:
Wochenende + Bankfeiertage der Schweiz, eine Liste im Code).

### 7.5 Quellensteuer
- **Pflicht** (`qst.liable`): ohne Schweizer Pass und ohne C; **nicht**, wenn verheiratet mit
  Schweizer Pass oder C. Ende ab dem Monat nach C, Einbürgerung oder Heirat.
- **Kanton = Wohnkanton der Person** (Art. 107 DBG: berechtigt ist der Wohnsitzkanton; die Firma rechnet
  direkt mit ihm ab, nach seinen Regeln). Erster Fall: **SG** (Inhaber 15.12.2026). Je Kanton eine
  Tarifdatei und eine Schuldnernummer; wohnt die Person im Ausland → §5.2.
- **Satzbestimmendes Einkommen**: periodische Teile im Teilmonat auf 30 Tage hochgerechnet;
  **nur mit weiterer Stelle** (`other_employment` > 0) auf den Gesamtbeschäftigungsgrad bzw. 100 %
  umgerechnet – wer nur hier arbeitet, wird mit seinem tatsächlichen Lohn eingestuft. Aperiodische
  Teile (Bonus, 13., Überstunden-Auszahlung, Ferienentschädigung) kommen **danach** dazu und werden
  selbst nie umgerechnet (StP 112 Nr. 2).
- **Satz** aus der Tarifdatei (Code, Stufe); Abzug = steuerbares Einkommen × Satz.
- **Warnung**, wenn der Tarifcode den bestätigten Angaben widerspricht (Kind geboren, Code noch
  «A0N»); Aufgabe «Änderung der Steuerverwaltung melden (8 Tage)».
- **Abrechnung je Monat** (Dokument `pay.qst`): je Person Bruttolohn, Tarif, Stufe,
  Beschäftigungsgrad, Steuer; Bezugsprovision aus den Sätzen (2 % elektronisch, 1 % sonst – nach
  Auskunft der Steuerverwaltung). Frist 20. des Folgemonats.

### 7.6 Was aus der Zeit kommt
Variable Teile (Krankheit, Unfall, Überstunden-Auszahlung) aus dem **Vormonat**, Absenzen ab dem
Stichtag des ersten Lohnvertrags – **nie vor dem 1.1.2027** (Entscheid 11; Soll-Fall «Januar mit Zeit
aus Dezember bleibt leer»). Der Lauf des Monats M ist erst ab dem 8. des Monats M freigebbar (der
Vormonat ist dann zu), ausser bei einer Schlussabrechnung (§8.12).

## 8 · Abläufe

### 8.1 Eintritt
1. Admin legt die Anstellung an (Formular «Vertrag», erweitert).
2. **Arbeitsvertrag im Dokument-Entwurf** (Verfassen, gibt es): «Vertrag verfassen» an der
   Anstellung öffnet den Entwurf mit den Fakten (Lohn, Pensum, Funktion, Überstunden-Regel, Zürcher
   Skala, Zahltag, Pauschale, elektronische Abrechnung, Dienstjahre ab); unterschrieben über
   `signing`, Feld `staff.contract`. Der Rechtsprüfer liefert die Punkte, die ein Vertrag nennen
   muss – sie gehen als Vorgabe ins Verfassen.
3. Aufgaben (§10): Angaben vollständig · Vertrag unterschreiben · Anmeldungen.

### 8.2 Monatlicher Lohnlauf
1. **Vorschau** (`GET`, schreibt nichts) je Person mit Warnungen und Anhalte-Gründen.
2. **«Prüfen und freigeben»** (Admin, je Gesellschaft und Monat, für alle Personen ohne
   Anhalte-Grund; unter `locks.PAYROLL`): rechnet noch einmal, vergleicht die Prüfsumme mit der
   gezeigten Vorschau (sonst 409 «inzwischen geändert»), schreibt je Person `wage_slips` + Papier,
   Ereignis `pay.released` an der Gesellschaft. Keine Mail – die Abrechnung steht im Konto.
   Angehaltene Personen werden später einzeln freigegeben.
3. **«Zahlungsdatei erstellen»** (§8.11) → Dokument `pay.file`, Ereignis `pay.file` (mit den
   enthaltenen Abrechnungen). Danach kein Neu-Freigeben mehr für diese Abrechnungen.
4. **«Bezahlt»** je Datei (Tag) → Ereignis `pay.paid`.
5. **Weist die Bank eine Zahlung ab**: «Datei neu erstellen» für die noch nicht bezahlten
   Abrechnungen (die neue Datei löst die alte ab). Die Abrechnung bleibt, wie sie ist.

### 8.3 Korrektur
Nach der Datei nur über eine **Zeile von Hand** im nächsten Lauf (Korrektur oder Nachzahlung,
Bezug Monat; Vorjahr mit Jahr). Eine Familienzulage, die spät bewilligt wird, ist eine
Nachzahlungszeile.

### 8.4 Krankheit · 8.5 Unfall
Absenzen gibt es (mit Grad über die Stunden). Abschnitt «Lohn» an der Person zeigt «Lohnfortzahlung
Krankheit: noch 65 von 70 Tagen (4. Dienstjahr)». Absenz «Unfall» → Aufgabe «Unfall der Suva
melden».

### 8.6 Militär, Zivildienst, Zivilschutz
Absenz «Militär» (gibt es); der Lohn läuft; die EO-Anmeldung ist eine Aufgabe des Admins, die EO
kommt an die Firma.

### 8.7 Überstunden und Überzeit
Bleiben im Stundenkonto. Auszahlung = **Buchung der Zeiterfassung** mit neuer Art `payout`
(Admin) → Lohnzeile: Stunden × Stundensatz (Monatslohn × 13 ÷ (Wochenstunden × 52); ohne 13. × 12)
× 1.25 (× 1.00 nur mit Ausschluss am Vertrag). **Überzeit** (ArG, Woche über 45 h) zählt die
Zeiterfassung als Hinweis mit Jahreszähler (Höchstmass 170 h); sie ist ein Teil der Überstunden –
nie doppelt ausbezahlt. Ihr Zuschlag 25 % gilt **trotz** Ausschluss am Vertrag (`industry` ab der
ersten, `office` ab der 61. Stunde im Jahr, `executive` nie); der Rechenkern teilt die ausbezahlten
Stunden selbst auf.

### 8.8 Spesen und Pauschalspesen
Spesen: Quittung im «+» → Dokument `pay.expense` (Betrag, Datum) → Admin bestätigt (Ereignis
`pay.expense_ok`) → nächster Lauf (ausbezahlt = steht in einer gültigen Abrechnung). Pauschale: vom
Vertrag, nur mit genehmigtem Spesenreglement an den Sätzen (sonst weist der Vertrag sie ab); im
Lohnausweis die Ziffer der Art + Bemerkung «Spesenreglement durch Kanton TG am … genehmigt».

### 8.9 Warum kein Monatsabschluss (V6)
Die 7-Tage-Regel macht den Vormonat am 8. unveränderlich; die Freigabe friert alle verwendeten
Zahlen in `wage_slips` ein; was danach auf einen freigegebenen Monat wirken würde, hält die Person
an (Grundsatz 9). Ein zweiter Abschluss wäre eine zweite Wahrheit.

### 8.10 Übernahme von Steiner per 1.1.2027
Je Person ein Vertrag ab 1.1.2027 (`service_from` = Eintritt bei Steiner, Probezeit 0) ·
Startwerte Ferien/Konto als Buchung «Übertrag bei Einführung» (0, ausser Steiner meldet anderes) ·
`sick_days_taken` je Person · Aufgaben: AHV, PK, QST (bis 8.1.), FAK-Anträge **neu**, Suva-Police.

### 8.11 Zahlungsdatei (pain.001.001.09, SPS 2026)
Ein B-Level für die Löhne: `CtgyPurp=SALA`, `BtchBookg=true`, `DbtrAcct/Tp/Prtry=CND` (vertraulich;
die Bank bestätigt, dass sie es kann). `MsgId`, `PmtInfId`, `EndToEndId` eindeutig. Empfänger:
Name ≤ 70, Adresse strukturiert aus dem Adressbuch (`StrtNm` = Strasse und Nr., `PstCd`, `TwnNm`,
`Ctry` – ohne Ort/Land hält die Person an), Mitteilung ≤ 140 («Lohn Januar 2027»).
`ReqdExctnDt` = `execution_day`. Ein deterministischer Bauer; das SPS-XSD prüft im Test (Wächter),
nicht zur Laufzeit (keine neue Abhängigkeit im Dienst).

### 8.12 Austritt
1. Kündigung erfassen: Datum, wer kündigt → Vorschlag des Austrittstags (vereinbarte Frist oder
   OR 335c ab «Dienstjahre ab»; Probezeit 7 Tage oder vereinbart); bei Kündigung durch die Firma
   Prüfung der **Sperrfristen** (OR 336c) gegen die Absenzen – Satz, wenn sie nichtig wäre.
2. Die Anstellung endet an A von selbst – kein Austrittsvertrag.
3. **Schlussabrechnung** (`kind = final`): Lohn bis zum Austritt, anteiliger 13., Ferien-
   entschädigung bzw. -abzug, Überstunden, Ausgleich Höchstlöhne/Freibetrag – fällig mit dem
   Austritt (OR 339), **freigebbar ab dem Austrittstag**; ändert sich danach die Zeit, wird es eine
   Aufgabe «Korrektur nötig» (Zeile von Hand im Nachlauf).
4. Aufgaben: Abmeldungen AHV, PK, QST, FAK · Lohnausweis · Brief Abredeversicherung (Nachdeckung
   endet am …) · Arbeitszeugnis · Rückgabe Hilfsmittel.

### 8.13 Jahresende
Lohnausweis je Person (§9.2) · Liste AHV-Lohnbescheinigung (bis 30.1.) · Suva-Lohnsummen · FAK-
Zulagen · BVG-Jahreslohn fürs neue Jahr · QST-Hinweis NOV (31.3., > 120'000) · Ferienkürzung
(OR 329b) als Vorschlag je Dienstjahr (erster Monat frei; nie bei Mutterschaft, Vaterschaft,
Betreuung) · Aufgaben «Sätze <Jahr>», «Tarifdatei <Jahr>», «Ausbildungsbestätigung».

## 9 · Papiere und Schloss

### 9.1 Lohnabrechnung (A4, `a4.Doc`)
Wort «Lohnabrechnung», Nr. = Nummer des Dokuments, Datum = Zahltag. Fakten: Monat · AHV-Nr. ·
Funktion · Pensum · (QST: Tarif, Satz). Zeilen: Lohnart · Basis · Satz · Betrag. Summen: Bruttolohn
· Abzüge · Nettolohn · Spesen/Pauschalen · **Auszahlung**, darunter «Zahlbar am 25.01.2027 auf
CH93 … 1» (IBAN gekürzt). Kumulierte ALV-/UVG-Löhne klein. Inhalt nach OR 323b.

### 9.2 Lohnausweis (Formular 11)
Eigene Vorlage im **amtlichen Layout** nach der Wegleitung des Jahres (2027 erscheint im Dezember
2026); Felder A–I und 1–15 aus den `wage_slips` des Jahres. Der Fachexperte prüft Feld für Feld.

### 9.3 Schloss, Log, KI
- Neue Tabellen in `history.PRIVATE`; Lohn-Teile in `PRIVATE_PARTS`; Schloss [Person] an jedem
  Lohn-Dokument.
- Log: geheime Spalten je Tabelle (§6.8); Beträge stehen nie in `documents.facts`.
- **KI** (Entscheid 17): liest wie die Person, für die sie arbeitet – Lohn-Routen gewöhnlich im
  Katalog (Rechte und Schloss gelten); `ai_tools.reader` (Wissen, «Auf einen Blick») sieht nichts
  davon, weil jedes Lohn-Dokument ein Schloss trägt. Wächter: `reader` liest keine Lohnzeile.
- **Zahlungen-Liste**: an der Gesellschaft eine Zeile je Lauf (Summe), nur für den Admin; an der
  Person ihre Auszahlungen, nur für sie und den Admin; eigene Zeilenart, nicht beleg-förmig.
- **Konto**: Route `GET /api/v1/auth/me/pay` (Abrechnungen, Angaben) mit Gegenstück am ERP-Datensatz
  in `policy.SELF_SERVICE`; Meldungen über `POST /api/v1/auth/me/staff-facts` (Gegenstück: der Admin
  schreibt dieselbe Art im ERP).
- Neue Regeln in `policy.RULES`: `pay.see` (SELF), `pay.admin` (ADMIN).

## 10 · Aufgaben (aus billigen Tatsachen – nie aus einer Lohnrechnung)

`tasks.collect` läuft bei jedem Feed: Aufgaben entstehen nur aus gespeicherten Tatsachen und Daten.
Schwellen (BVG-Eintritt, Budget erschöpft, Tarif widerspricht) stehen als Warnung in der Vorschau.
Fehlende Personalangaben laufen über den bestehenden Weg `people.missing_fields` (`field:`).

| Aufgabe | Wann | Für |
|---|---|---|
| Personalangaben vollständig | Anstellung mit Lohn, Pflichtangabe fehlt | Person, ab 5 Tagen Admin |
| Angabe bestätigen | gemeldet, nicht bestätigt | Admin |
| Arbeitsvertrag unterschreiben | Anstellung ohne unterschriebenes `staff.contract` – **unterschrieben heisst: ein von Hand gezeichnetes Papier ist abgelegt** («Unterschriebenes Papier ablegen», löst das Original ab; OR 321c Abs. 3, 335b, 335c, 327a verlangen Schriftform – die Unterschrift im ERP genügt nicht, Rechtsprüfer B1) | Admin |
| Anmeldung AHV · PK · FAK · QST | Eintritt ohne `staff.registration` des Teils (QST: 8 Tage) | Admin |
| BVG-Betrag | Anstellung mit Lohn ohne `bvg`; 25. Geburtstag; Jahreswechsel | Admin |
| Zulage endet · Ausbildung belegen | 16. Geburtstag des Kindes; `allowance.bis` erreicht; jährlich | Admin |
| Lohnlauf fällig | ab dem 8., noch nicht freigegeben | Admin |
| Zahlungsdatei · bezahlt | freigegeben ohne Datei · Zahltag vorbei ohne «bezahlt» | Admin |
| QST-Abrechnung | bis 20. des Folgemonats (Datei `pay.qst` noch nicht abgelegt) | Admin |
| QST-Änderung melden | Personalangabe einer QST-Person geändert (8 Tage) | Admin |
| AHV-Akonto | am 10., wenn an den Sätzen «monatlich» | Admin |
| Unfall melden · EO anmelden | Absenz Unfall · Militär | Admin |
| Probezeit endet | 14 Tage vorher | Admin |
| Austritt: Abmeldungen, Lohnausweis, Abredeversicherung, Rückgabe | nach A | Admin |
| Jahresende: Lohnausweis, Lohnbescheinigung, Suva, Sätze, Tarifdatei | Dezember/Januar | Admin |
| Spesen bestätigen | `pay.expense` ohne Bestätigung | Admin |
| Korrektur nötig | Zeit ändert sich nach einer freigegebenen Schlussabrechnung | Admin |

## 11 · Oberfläche
- **Person, Abschnitt «Lohn»** (nach «Zeit», nur Person + Admin, `components/erp/pay/`): Anstellung,
  Personalangaben (gemeldet/bestätigt), Lohnfortzahlung, Abrechnungen, Zeilen von Hand.
- **Konto, Abschnitt «Lohn»**: Angaben melden, Abrechnungen ansehen.
- **Eigene Gesellschaft, Abschnitt «Lohn»** (Admin): Sätze ab Stichtag, Tarifdatei, Läufe je Monat
  (Vorschau, Freigeben, Datei, Bezahlt, QST-Abrechnung), Spesenreglement.
- Design: Skill `inexxio-design-system`, Abschnitte wie das Konto; Beträge tabellarisch.

## 12 · Durchläufe (jeder auf develop lauffähig)

| Durchlauf | Inhalt | Fertig bis |
|---|---|---|
| **1 · Anstellung und Angaben** | Migration 207 (Anstellung, `staff_facts`, `pay_rates`), append-only und geheime Spalten an einer Stelle, `domain/iban`, Wohnkanton aus `addresses.region`, Formulare ERP/Konto, Bestätigen, Vertrag verfassen mit Fakten + Unterschrift, Übernahme, Aufgaben Eintritt, Schloss/`reader` | **23.12.2026** |
| **2a · Lohnlauf Kern** | `wage_slips`, `pay_lines`, Rechenkern (Grundlohn, Teilmonat, Zulagen, Alter, Höchstlöhne, Beiträge, BVG, Rundung), Quellensteuer (Wohnkanton, erst SG), Vorschau/Freigabe, Lohnabrechnung, pain.001, QST-Abrechnung, Zahlungen-Liste, Aufgaben Lauf/AHV-Akonto | **15.1.2027** |
| **Parallellauf Januar** | ERP-Lauf gegen die Gegenrechnung, Abweichung 0.00 | **20.1.2027** |
| **Erster echter Lauf** | Freigabe, Datei, Upload im E-Banking **21.1.** (Ausführung Fr 22.1.), Zahltag Mo 25.1. | **21.1.2027** |
| **2b · Zeit im Lohn** | Krankheit (Zürcher Skala), Unfalltaggeld, Militär-Zähler, Überstunden-Auszahlung/Überzeit, Spesen, Pauschalen, Neu-Freigeben | **5.2.2027** (vor dem Februar-Lauf; der Januar braucht nichts davon – der Dezember gehört Steiner) |
| **3 · Austritt und Jahresende** | Kündigung, Fristen, Sperrfristen, Schlussabrechnung, Lohnausweis, Listen AHV/Suva/FAK/BVG, Abredeversicherung, Zeugnis, Ferienkürzung | **31.3.2027**, spätestens vor dem ersten Austritt |

**Rückfallebene**: ist der Parallellauf am 20.1. nicht auf den Rappen gleich, zahlt der Januar mit
der Gegenrechnung – mit Lohnabrechnungen und QST-Abrechnung aus der Gegenrechnung (OR 323b) – und
das ERP läuft im Februar wieder parallel. Kein Lohn kommt zu spät.

## 13 · Agenten und Qualitätssicherung

Jeder Durchlauf geht durch sieben Tore. **Wer baut, prüft nicht sein eigenes Werk.**

| Rolle | Wer | Aufgabe | Tor |
|---|---|---|---|
| **Leitung** | Hauptsitzung | Plan, Pakete, Entscheide, Zusammenführen, Push, CI, Doku | alle |
| **Fachexperte Lohn** | Agent mit Websuche, ohne den Bau zu sehen | vor dem Bau: Lohnarten-Katalog und **Soll-Fälle** (Eingaben + Abrechnung auf den Rappen, mit Quelle); danach: Ergebnisse prüfen | 1, 5 |
| **Rechtsprüfer** | Agent | Vertragsvorlage, Kündigung/Sperrfristen, Abredeversicherung, Lohnausweis-Layout, DSG/Aufbewahrung | 1, 5 |
| **Bauer Backend** | Agent je Paket (Worktree) | Migration, Fachschicht, Dienste, Routen, Tests nach den Soll-Fällen | 2 |
| **Bauer Oberfläche** | Agent (Worktree) | Abschnitte ERP/Konto/Gesellschaft nach Mockup und Design-System | 2 |
| **Gegenrechner** | Agent, sieht den Code nicht | rechnet jeden Soll-Fall unabhängig (eigenes Skript aus den Regeln des Experten) | 4 |
| **Code-Prüfer** | `/code-review` (hoch) | Korrektheit, CLAUDE.md-Regeln | 5 |
| **Prüfer Schloss** | Agent | jede Tür: Verlauf, Log, Aufgaben, Zahlungen-Liste, KI, MCP, Suche, Dokumente | 5 |
| **Prüfer Oberfläche** | Agent | Screenshots 1440/390 gegen Mockup und Design-System, Papiere | 5 |
| **Tester Staging** | Agent (Playwright) | Ende-zu-Ende auf inexxio-dev mit Testpersonen – keine Mail hinaus | 6 |

**Die sieben Tore je Durchlauf**
1. **Soll vorher**: Fachexperte und Rechtsprüfer schreiben die Soll-Fälle
   (`backend/tests/payroll_cases/*.yaml`) und Vorlagen; die Leitung nimmt sie ab.
2. **Bau** in Paketen (Backend vor Oberfläche), jedes mit seinen Tests.
3. **Lokal grün** wie die CI (Schema aus den Migrationen, `INEXXIO_REQUIRE_DB=1`).
4. **Gegenrechnung**: jeder Soll-Fall unabhängig nachgerechnet – Abweichung 0.00.
5. **Prüfer parallel** (Code, Schloss, Oberfläche, Fach, Recht); jeder Befund behoben oder mit Grund
   verworfen.
6. **Staging**: Push auf develop, CI grün, Tester Ende-zu-Ende, Screenshots an den Inhaber.
7. **Inhaber testet** und gibt frei; Doku nachgezogen (CLAUDE.md, `docs/history/`, Änderungsakte,
   Kopf dieses Plans); erst dann der nächste Durchlauf. Produktion nur über den Release-PR mit
   Freigabe (Regel 7).

## 14 · Tests und Wächter

**Soll-Fälle** (Durchlauf in Klammern): Max 80 % Januar 2027 (2a) · Januar mit Zeit aus Dezember
2026 bleibt leer (2a) · Eintritt am 15. · Austritt am 10. (3) · Lohnerhöhung im Monat · Pensumwechsel
im Monat mit BVG und QST · 13. bei Eintritt im Juli · Zulagen: Teilmonat, Ende mit 16, Ausbildung,
Differenz, Weiterzahlung 3 Monate (2b) · Krankheit in den ersten 3 Monaten, über das Budget im 1.
und 4. Dienstjahr, 50 % (2b) · Unfall über den Monatswechsel ohne Doppelzahlung (2b) · Militär mit
vollem Lohn (2b) · Überstunden mit/ohne Ausschluss, Überzeit `industry`/`office` (2b) · Höchstlohn
überschritten, Pensum reduziert (negativer Ausgleich) · Rentner mit Freibetrag und Verzicht · Frau
Jg. 1962 (Referenzalter 64 J. 6 Mt.) · Jg. 2010 (AHV-frei bis 31.12.2027) · NBU unter 8 h ·
QST A0N 80 % ohne weitere Stelle, Teilmonat, Bonus, 13. im Dezember, Geburt eines Kindes (Warnung)
· Neu-Freigeben vor der Datei · Bank weist ab · Korrektur im Folgemonat, Nachzahlung Vorjahr ·
Übernahme mit `sick_days_taken` · Pauschale mit/ohne Reglement, Monat ohne Arbeit · Zahltag
25.4.2027 → Fr 23.4.; 25.12.2027 → Fr 24.12., Ausführung Do 23.12. · Austritt mit
Ferienentschädigung und negativem Feriensaldo, Kündigung in einer Sperrfrist (3) · jeder Fall aus
§5.2 hält mit seinem Satz an.

**Invarianten** (`tests/invariants.py`): Summe der Abrechnungen = Lohnbescheinigung · jede
Auszahlung in genau einer gültigen pain.001 · kein Lohnbetrag im Log und in `documents.facts` ·
keine Lohnzeile für Unbefugte in irgendeiner Route · jeder gerechnete Betrag ein Vielfaches von
0.05 (Fremdbeträge ausgenommen) · append-only per Trigger.

**Wächter** (je gegen seine Bug-Form gegengeprüft): Lohnart ohne alle Basen · neue Tabelle nicht in
`domain/log.OBJECT` · Lohnspalte nicht geheim · `reader` sieht eine Lohnzeile · pain.001 gegen das SPS-XSD · zwei Admins geben gleichzeitig frei (Sperre + 409) ·
UPDATE/DELETE auf jeder append-only-Tabelle scheitert.

## 15 · Was der Inhaber liefert

**Sofort (Dezember 2026)**
1. **FAK-Anträge** je Kind neu ab 1.1.2027 (sonst fehlt die Zulage im Januar und kommt als
   Nachzahlung im Februar – den Personen sagen).
2. **Pensionskasse**: Lohnmeldung 2027 jetzt; Beitragsliste 2027 – kommt sie nicht bis 15.1.,
   trägt der Admin den Betrag 2026 als «vorläufig» ein, die Differenz wird eine Korrekturzeile.
3. **Steiner, schriftlich**: Ferien bis 31.12.2026 bezogen, Überstunden ausbezahlt, Krankheitstage
   im laufenden Dienstjahr je Person, Eintrittsdaten.

**Bis 5.1.2027**
4. **Ausgleichskasse**: Verfügung 2027 (Abrechnungsnummer, Verwaltungskosten, Akonto monatlich?).
5. **FAK**: Beitragssatz 2027. **Suva**: Prämienverfügung 2027 (BU, NBU, Kundennummer).
6. **Quellensteuer SG** (Wohnkanton des ersten Falls): Schuldnernummer, Tarifdatei 2027 (ESTV), Auskunft 2 % oder 1 %; Anmeldung
   der QST-Personen **bis 8.1.2027**.
7. **Je Person**: AHV-Nr., IBAN, Zivilstand, Kinder, Bewilligung, Konfession (nur QST), weitere
   Stelle (nur QST), Wohnadresse – die Personen melden es im Konto, du bestätigst.
8. **Sonderfälle melden** (§5.2): wohnt jemand mit Quellensteuer im Ausland, ist
   jemand Grenzgänger, verheiratet mit Doppelverdienst (Tarif C), ist ein Lohn gepfändet?
9. **Bank**: unterstützt sie `CND` (vertrauliche Lohnzahlung) und pain.001.001.09?
10. **Spesenreglement**: nur wenn Pauschalspesen bezahlt werden.

## 16 · Werte 2027 (geprüft, aus der Fachprüfung)

AHV/IV/EO 5.3 % / 5.3 % · ALV 1.1 % / 1.1 % bis 148'200, darüber nichts · UVG-Höchstlohn 148'200 ·
Rentner-Freibetrag 1'400 je Monat · geringfügiger Lohn 2'500 · BVG 23'040 / 26'880 / 92'160 /
max. koordiniert 65'280 · Familienzulagen TG 215 / 280, Mindestlohn 640 je Monat · Einkommen des
Kindes für die Ausbildungszulage ≤ 30'720 · EO max. 220 je Tag · Privatanteil Auto 0.9 % je Monat,
mind. 150. Quellen: AHV-Merkblätter 2.01/2.08/6.xx, StP TG 112/122, Wegleitung Lohnausweis 2026,
SIX IG SPS 2026. Nicht öffentlich, aus den Verfügungen: FAK-Satz, Verwaltungskosten, Suva-Sätze,
Tarifdatei QST.

## 17 · Prüfungen dieses Plans (14.12.2026)

**Fachexperte Lohn** – eingearbeitet: QST ohne Umrechnung bei nur einer Stelle (§7.5) · aperiodisch
nie umgerechnet · Unfall ohne Doppelzahlung, Taggeld selbst gerechnet (§7.3.4) · EO nicht als
Zusatzzeile (Entscheid 19) · 13. ohne Taggeld-Tage · Karenz 3 Monate · Rundung mit Fremdbeträgen ·
VK auf allen Beiträgen · Überzeit ⊂ Überstunden, 61. Stunde, × 12 ohne 13. · Bankkalender · pain.001
Länge, CND bei der Bank · QST je Wohnkanton (erst SG) · Mutationen 8 Tage · vereinbarte Fristen ·
Zulagen anteilig, Ausbildungsbestätigung · Pauschale ohne Arbeit · Januar ohne Dezember (§7.6) ·
BVG-Liste spät, FAK-Anträge jetzt, Akonto in 2a, Upload 21.1., Sonderfälle bis 5.1. (§15) ·
Ferienkürzung (§8.13) · Soll-Fälle ergänzt (§14). Offen bei der Steuerverwaltung TG: bis wann der
Arbeitgeber einen Tarif korrigieren darf.

**Architekt gegen den Code** – eingearbeitet: kein Datensatz-Typ und keine Tabelle für den Lauf ·
Vorschau schreibt nicht · Beträge nicht in `documents.facts`, eigene Tabelle `wage_slips` mit
geheimer Spalte · Neu-Freigeben über `documents.replace` statt Storno · (KI ohne Lohn-Routen und Vertrag aus fester
Vorlage – vom Inhaber anders entschieden, Entscheide 17/18) · freigegebene Monate statt 7-Tage-Regel für Lohneingaben ·
`staff_facts` einfacher (`replaces_id` eindeutig) · `pay_lines` ohne Laufnummer · Durchlauf 2
geteilt · Pfändung, Kantonswechsel, gestaffelte VK nach §5.2 · Cache nur im Speicher · XSD nur im
Test · Vertrag berichtigen (`replaces_id`) · Spalten nullable, bestehende Verträge prüfen · Datei
neu erstellen · Schlussabrechnung am Austrittstag · Pflichtfeld `staff.contract`, Teile je Anmeldung
· Zahlungen-Liste nur Admin · Aufgaben nur aus Tatsachen · Konto-Route in `SELF_SERVICE` · keine
gesetzlichen Werte im Code · `PART`-Regex · Startwerte als bestehende Buchung · append-only und
geheime Spalten an einer Stelle · `locks.PAYROLL` · `WageSlip` statt `Payslip` · PLZ mehrdeutig (gelöst: Kanton aus der Anschrift).

## 18 · Risiken

| Risiko | Gegenmittel |
|---|---|
| Termin Januar zu knapp | 2a enthält nur, was der Januar braucht; Rückfallebene §12 |
| Falscher Satz aus einer Verfügung | Satz mit Dokument der Verfügung; Vorschau zeigt Satz + Quelle; Gegenrechnung |
| Quellensteuer zu wenig abgezogen (Arbeitgeber haftet) | ohne bestätigten Tarif, Tarifdatei und Angabe zur weiteren Stelle hält die Person an |
| Lohndaten sichtbar für Unbefugte | Schloss an jeder Tür, `reader` ohne Lohn, Prüfer Schloss, Invarianten |
| Regel ändert sich (2028) | Werte nur in `pay_rates` und in der Tarifdatei |
| Sonderfall taucht auf | §5.2: die Person hält mit Satz an; gebaut wird mit eigenem Soll-Fall |
