# Lohn

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

> An der Person ein Bereich mit den Kacheln Anstellung, Abrechnungen, Personalangaben (`pay/pay-card`).

## Lohn (Bauplan `docs/konzept/lohn-bauplan.md`; gebaut sind Durchlauf 1 «Anstellung und Angaben», 2a «Lohnlauf Kern», 2b «Zeit im Lohn», 3 A «Austritt» und 3 B «Jahresende», je mit Oberfläche)

- **Anstellung = der Vertrag der Zeiterfassung** (`time_contracts`, Migration 207, `replaces_id`;
  `monthly_wage` Pflicht seit Migration 215): Wochenstunden, Monatslohn × 12/13, Funktion, Probezeit, Pauschalspesen. **Die
  Gesellschaft der Anstellung ist die Firma der Person** (`user_profiles.company_object_id`, gelesen an EINER
  Stelle `time_book.company_id` – Feiertage, Lohn-Sätze, Lohnlauf, QST, Jahreslisten; Inhaber 16.12.2026);
  wer einen Vertrag hat oder Personal ist, zeigt auf eine unserer Gesellschaften (`people.employment_problem`
  ↔ `assert_employment`, am Feld `company_object_id`, auch für den Vertrag). Wechselt sie, rechnet der Lohn ab
  da mit der neuen; freigegebene Abrechnungen behalten ihre (`wage_slips.company_object_id`): der Monat bleibt bei ihr
  (`time_book.employer`), steht in ihrem Lauf und wird von ihr bezahlt, ebenso Schlussabrechnung und Nachlauf. **Jeder
  Vertrag trägt den Lohn** («nur Zeit» gibt es nicht); eingegeben werden nur Wochenstunden (das Pensum ist
  abgeleitet, «= 80 % von 42.5 h»; vorbelegt mit der Normalarbeitszeit der Gesellschaft,
  `Rates.normal_weekly_minutes` → `TimeView.normal_minutes`). **Einen Austrittsvertrag gibt es nicht**: die
  Anstellung endet an A aus der Kündigung von selbst (`time_book.ends` → `Book.ends`, `contract_on` danach
  leer); ein Vertrag nach A ist ein **Wiedereintritt** mit «Dienstjahre ab» (`time_book.starts_anew`).
  **Eine schon eingetragene Vertragsänderung nach dem Austritt fällt mit der Kündigung weg** (`time_book.lapsed`); alte
  Austrittsverträge (0 h) und Verträge ohne Lohn entfernte Migration 215. **Nach dem Gesetz, ohne Wahl**:
  Kündigungsfrist (OR 335c), Frist in der Probezeit 7 Tage (OR 335b), Probezeit leer = 3 Monate
  (`PROBATION_DEFAULT`) – ohne abgelegten unterschriebenen Vertrag gilt 1 Monat mit Hinweis
  (`payroll.probation_in_force`, auch im Austrittstag); Überstunden und Überzeit ausbezahlt immer mit 125 % in
  EINER Lohnart, ausgeglichen
  1:1 in Freizeit (fester Satz im Arbeitsvertrag). Den AHV-Verzicht zeigt die Maske nur, wenn die Person im
  Jahr das Referenzalter erreicht (`TimeView.ahv_waiver`).
  Abgeleitet (`domain/payroll`): Lohn bei 100 %, Stundensatz, Dienstbeginn, Probezeitende, Dienstjahr.
  **Berichtigen** (`replaces_id`), solange sein Stichtag nicht abgeschlossen ist (der Lohn seines Monats) – EINE Regel
  `employment.correction_problem` für Knopf und Tor; nach jeder Änderung muss die ganze Folge gelten.
- **Personalangaben** (`staff_facts`, append-only, Katalog `domain/staff_facts` – generiert nach
  `lib/vocab.ts`): die Person meldet (Konto, `/auth/me/staff-facts`), der Admin bestätigt; erst
  Bestätigtes zählt (`staff_facts.at`, EINE Lesefunktion). «Ändern ab» ↔ «Berichtigen» (`correction`:
  die ersetzte Zeile gilt nie) ↔ «Beenden»/«Entfernen» (`value=null`). AHV-Nr. EAN-13, IBAN `domain/iban`
  (EINE Prüfung, auch für Belege). Wohnkanton = `region` der privaten Anschrift (nur für QST).
- **Sätze der Gesellschaft** (`pay_rates`, append-only, je Stichtag der ganze Satz, `domain/payroll.Rates`;
  nur Admin) tragen nur, was die Gesellschaft wählt (Normalarbeitszeit, FAK, UVG/KTG, BVG, QST-Angaben …).
  **Die Bundeswerte stehen im Code** (`domain/payroll_federal`, je Jahr eine Tabelle mit Quelle: AHV/IV/EO, ALV,
  Plafonds, FAK-Mindestlohn, Freibetrag, geringer Lohn, BVG-Eintrittsschwelle; generiert als
  `lib/vocab.FEDERAL_RATES`, nur angezeigt) – fehlt das Jahr, hält der Lauf an («Bundeswerte JJJJ fehlen im
  Code», `payroll_federal.missing_problem`). Eine amtliche Schnittstelle dafür gibt es nicht – darum eine
  **Aufgabe «Bundeswerte JJJJ»** (`payroll_federal.due` → `payroll_qst._federal_due`, Schlüssel
  `pay-federal:<Gesellschaft>:<Jahr>`, an den Lohn-Sätzen jeder zahlenden Gesellschaft, nur Admin): wie die
  Feiertage – das laufende Jahr sofort, das nächste ab 1. Oktober (datiert 1. Dezember), wenn am 1.1. jemand
  mit Lohn angestellt ist.
- **Schloss**: Lohn sehen nur die Person und der Admin (`policy` `pay.see` · `pay.admin`); Dokumente der
  Anstellung (`staff.*`) tragen das Schloss der Person; private Routen tragen `policy.PRIVATE_ROUTE` –
  nie im Wissen; geheime Spalten im Log `domain/log.SECRET_BY_TABLE`,
  append-only aus EINER Liste `domain/log.APPEND_ONLY`. Die KI liest, was die Person sieht (`reader` nichts).
- **Arbeitsvertrag**: verfasst im gewöhnlichen Dokument-Entwurf mit den Fakten der Anstellung
  (`compose` `contract`, Regeln `assets/ai/arbeitsvertrag.md`); **unterschrieben erst, wenn das von
  Hand gezeichnete Papier abgelegt ist** (Scan löst das Original ab; Schriftform OR 321c/335b/335c),
  `staff_facts.contract_papers` – dieselbe Regel für Anzeige und Aufgabe.
- **Der Lohnlauf** (Durchlauf 2a, Soll `backend/tests/payroll_cases/d2a_soll.md`): **keine Lauf-Tabelle,
  kein Objekttyp**. Gerechnet wird rein in `domain/payroll.calc` (Lohnarten `WAGE_KINDS`, Teilmonat nach
  Kalendertagen, 13. im Dezember, bestimmt von der Basis des Jahres, nicht vom Vertrag im Dezember (was ein Austritt im selben Jahr schon zahlte, geht ab) – seine Basis jede Zeile, deren Lohnart ihn trägt (`_base_13`: Grundlohn, Lohn
  entfällt, Nachzahlung laufendes Jahr, Korrektur; nicht Vorjahr, Bonus, Ferienentschädigung) –, Plafonds kumuliert,
  QST über `domain/qst_tariff` – die ESTV-Tarifdatei
  als Dokument im Pflichtfeld `company.qst_tariff`, Teil `qst:<Kanton>-<Jahr>`, Bezugsprovision aus der
  Datei; aperiodisch sind auch Überstunden, Ferienentschädigung und Minusstunden (KS 45 Ziffer 6.6), der Gesamtgrad darf über
  100 % liegen; QST nach Wohnkanton, heute nur SG; Kantonsangaben in `Rates.qst`). Die **Vorschau** ist ein GET
  (`services/payroll.compute`, schreibt nichts; Halt = ein Satz je Person; wäre die Auszahlung negativ, nennt er den Betrag und die
  Zeile, die ihn löst). **Wer noch nicht mitgehen kann, bleibt allein zurück** (`early`: ein Vormonat fehlt, der Monat gehört
  einer anderen Gesellschaft, die Schlussabrechnung ist vor ihrem Zahltag), die übrigen gehen; fehlt Konto oder Anschrift der
  Gesellschaft, sagt es schon die Vorschau (`file_problem`); **Freigeben** ab dem 8. unter
  `locks.PAYROLL` mit der Prüfsumme der Vorschau (409 `stale` · `halt` · `filed`) schreibt `wage_slips`
  (append-only, Neu-Freigeben ersetzt über `replaces_id` und `documents.replace`) und das Papier
  «Lohnabrechnung» (`services/payroll_docs`, A4, Feld `pay.slip`, Schloss der Person, keine Beträge in den
  Angaben), Ereignis `pay.released`. Zeilen von Hand `pay_lines` (append-only, Rücknahme = Gegenzeile).
  **Eine Zeile, die nie ausbezahlt würde, wird abgewiesen** (abgeschlossener Monat, kein Vertrag; Feld `month`).
  Freigeben und Datei sperren nach dem Lohn auch jede Person
  (`_hold_people`): keine Absenz kommt zwischen Prüfung und Zahlung. **Sonntag, Feiertag, Nacht** stehen als Satz in der
  Abrechnung, ohne Betrag (`domain/payroll_time._special`): den Zuschlag bucht ein Mensch. **Ein Unfall in mehreren Absenzen**
  (100 %, dann 50 %) ist ein Fall (`time_book.case_of`): eine Suva-Meldung, kein Rückfall; gearbeitete Tage dazwischen machen
  einen neuen. **Zahlungsdatei** pain.001.001.09 (`domain/pain001`, Feld `pay.file` je Datei `pay:<Monat>-<n>`, je Datei
  eine neue MsgId, EndToEndId je Person und Monat fest) → `pay.file`: **nur Abrechnungen, die noch in keiner
  Datei stehen** (keine Doppelzahlung; eine verlorene Datei lädt man als Dokument neu), wessen Abrechnung inzwischen anhält oder wessen Konto oder Anschrift die Bank nicht
  nimmt, wird nicht bezahlt und mit Grund genannt (`RunView.left_out`), die übrigen schon; das Lohnkonto ist das vom Tag der Ausführung (409
  `halt` nur, wenn sonst niemand offen ist); 409 `stale`, solange
  eine freigegebene Abrechnung anders rechnet und sich noch neu freigeben lässt; ist ein späterer Monat schon freigegeben, gilt sie wie
  freigegeben, und der Unterschied steht als Hinweis (`drift`). Die Ausführung liegt nie in der Vergangenheit. **Bezahlt** nennt
  die Datei (`msg_id`) und geht erst ab ihrem Ausführungstag → `pay.paid`.
  Neu-Freigeben nach einem späteren Monat derselben Person: 409 `later`. Zeilen von Hand unter
  `locks.PAYROLL`; **jede wird genau einmal abgerechnet** – die Abrechnung nennt ihre Zeilen (`slip.lines`, `pay_slips.used_lines` ·
  `open_lines`; eine ältere ohne Liste: die ihres Monats), und zurücknehmen lässt sich eine, solange sich diese Abrechnung noch ändert. **QST-Abrechnung** je Kanton und Periode (`services/payroll_qst.report`, Feld `pay.qst`,
  Spalten 51.2.11, Gemeinde aus der Abrechnung, eingefroren bei der Freigabe; Provision unter CHF 10 = 0),
  **erst nach dem Ende der Periode** (`report_problem` ↔ `assert_report`).
  Zahlungsdatei und QST-Abrechnung tragen das Schloss (nur Admin, `payroll.admin_only`), auch abgelöst.
  QST-pflichtig im Monat = an irgendeinem Tag (`payroll.liable_days`); ein Wechsel des Wohnkantons im
  Monat hält an (`payroll.moved_in`), ein Umzug im selben Kanton nicht. **Familienzulage je ganzer Monat** (`payroll_time.month_claim`, über die ganze
  Kette; Ende aus dem Geburtsdatum `staff_facts.allowance_end`; anteilig nur bei Ein- oder Austritt). **AHV-Akonto**
  bezahlt → `pay.akonto`, **je Periode einmal** (`akonto_problem` ↔ `assert_akonto`, sonst 409 `reported`), ein falscher Betrag wird
  berichtigt (`correction`, eine neue Zeile);
  **QST-Anmeldung** = ein Dokument im Feld `staff.registration`, Teil `staff:qst-in` (wie EO und Suva; offen:
  `payroll_time.registrations_open`, EINE Lesart).
  Aufgaben an der Gesellschaft (nur Admin, ohne Beträge, `payroll_qst.due`): Lauf · Datei · bezahlt ·
  QST-Abrechnung · AHV-Akonto · Lohn-Sätze (ein Lohnvertrag, aber keine Sätze) – **12 Monate zurück, damit nichts vergessen geht**;
  die QST-Anmeldung (Beginn der Pflicht + 8 Tage) steht an der Person. Ansichten
  `services/payroll_view` (Lauf mit Zahlungsdateien, Tarifdatei und Abrechnung
  je Kanton, AHV-Akonto der Periode, offene Anmeldungen; Person mit zurückgenommenen Zeilen samt Grund; Lohnzahlungen);
  die Ereignisse `pay.*` zeigt der Verlauf nur dem Admin (`history.ADMIN_EVENT_PREFIX`).
- Oberfläche: Abschnitt «Lohnlauf» an der eigenen Gesellschaft (nur Admin), Lohnabrechnungen und Zeilen von
  Hand an der Person und im Konto (`components/erp/pay/`). Die Wörter der Lohnarten sind generiert
  (`lib/vocab.PAY_LINE_ARTS`).
- **Zeit im Lohn** (Durchlauf 2b, Soll `backend/tests/payroll_cases/d2b_soll.md`, Oberfläche in
  `components/erp/pay/pay-time` und `time/`): die Zeit des
  **Vormonats** (ab 2027) rechnet rein `domain/payroll_time` (`apply`, aus `calc`), zusammengetragen aus der
  Zeiterfassung von `services/payroll_time.time_in` – keine zweite Erfassung. Krankheit nach der Zürcher Skala
  (je Dienstjahr, Karenz 3 Monate – keine bei einer Befristung über drei Monate, `payroll_time.karenz_end` –, Rückfall
  < 7 Tage gleiche Kette), Unfall mit **Unfalltag** (`time_entries.event_day`,
  Migration 210, `time_entries.event_problem`): 2 Wartetage zu 80 %, dann Taggeld 80 % (VV ÷ 365) als
  Lohnart «Unfalltaggeld» – nie doppelt über den Monatswechsel; Militär und **Vaterschaft** (EO) bezahlt,
  **Mutterschaft** ein Halt (die alte Art `eltern` entfernte Migration 215); unbezahlter Urlaub mindert Lohn
  und 13. – um die Sollminuten × Stundensatz ohne 13. (`payroll_time._unpaid_line`), je Kalendermonat EINE
  Zeile. **Alle Zeilen «Lohn entfällt» eines Kalendermonats zusammen sind höchstens der verdiente Lohn dieses Monats** (ab
  Eintritt, bis Austritt); **Auszahlung von Stunden** = Buchung der Art `payout` (Arten `timekeeping.BOOKING_ARTS`: Übertrag ·
  Auszahlung · Korrektur, Pflicht an jeder Buchung), EINE Lohnart «Überstunden und Überzeit» mit 125 %, Ferien nie (OR
  329d, `payout_problem`: die ganze Folge – Buchungen desselben Tages mit, eine
  rückdatierte bringt keine spätere ins Minus; das Konto je Tag aus `ledger.opening` · `booked`); eine
  Auszahlung nimmt man über die gewöhnliche Rücknahme zurück (7-Tage-Regel, ihre Abrechnung in keiner Datei,
  `BookingOut.voidable`); Überzeit (über 45 h je Woche) je Jahr nur als Anzeige in `TimeView.overtime` (≤ 170 h). **Spesen**: Quittung im
  Feld `pay.expense` (Teil `pay:expense-…`, Person oder Admin), «Bestätigen» (`payroll_time.confirm_expense`,
  `POST …/pay/expenses/{nr}/confirm`, nur Admin, genau einmal – Index Migration 211) schreibt eine
  `pay_lines`-Zeile (LA 13.1.1 · 13.1.2) in den frühesten Monat ab dem Vormonat mit Lohnvertrag und ohne
  Zahlungsdatei (sonst den nächsten) und `pay.expense_ok` ohne Betrag; Pauschale voll oder anteilig, LA 13.2.x. **Familienzulage**
  endet nach Monat des
  Beginns + 3 bei voller Verhinderung oder unbezahltem Urlaub (FamZV 10 Abs. 1 · 1bis, Warnung). **Der
  Reihe nach freigeben**: Monat M erst nach M−1, wenn die Person in M−1 einen Lohnvertrag hatte (409 `order`,
  `payroll.order_problem`). Die Ereignisse `pay.*` zeigt der Verlauf nur dem Admin – eine Regel über das Präfix
  (`history.ADMIN_EVENT_PREFIX`). Halt mit mehreren Sätzen (`Halt.sentences`). Block
  «Zeit (Vormonat)» in der Abrechnung (`slip.time`, ohne Beträge; auch an `SlipOut.time`). Aufgaben (Admin): EO anmelden,
  Unfall melden, QST anmelden (Dokument im Feld `staff.registration`, Teil `staff:eo-<Id>` · `staff:suva-<Id>` ·
  `staff:qst-in`; EINE Lesart
  `payroll_time.registrations_open` für Aufgabe und Ansicht `PersonPayView.registrations` mit Art und Spanne), Quittung
  bestätigen. **Eine Quittung wird in fester Form gelesen** (Hinweis `pay.expense:<Person>` → `requirements.expense`,
  Gesamtbetrag und Datum in `facts`, `payroll_time.expense_read` → `ExpenseOut.read`), «Bestätigen» ist damit vorbelegt.
- **Austritt** (Durchlauf 3 A, Soll `backend/tests/payroll_cases/d3_soll.md` · `d3_recht.md`): **die Kündigung ist
  eine Personalangabe** `notice` (nur Admin: wer – auch Aufhebung und Tod –, fristlos, Termin, «Sperrgründe geprüft», Dokument
  `staff.notice`, «Abzug bestätigt»), geprüft von `leaving.notice_problem` ↔ `assert_notice` (nichtig in einer
  Sperrfrist → abgewiesen mit dem ersten Tag, an dem neu gekündigt werden kann); **Vorschau**
  `POST …/staff-facts/notice/preview`. Der Austrittstag A rechnet rein `domain/leaving.compute` Schritt für Schritt
  (Probezeit, Frist, Monatsende, Sperrfristen OR 336c – **jede Absenzkette eine eigene Verhinderung**, nie
  überbrückt –, Vaterschaft, befristet, Aufhebung, Tod; Hinweise statt Halt: fehlt das Schreiben «Zugang der
  Kündigung beweisen», Missbrauch, Freistellung). **A kommt nur aus der Kündigung** (`leaving.exit_day`): dort
  endet die Anstellung, danach gibt es keinen Vertrag, keinen Stempel und keine Abrechnung mehr (ein Wiedereintritt
  ausgenommen; er beginnt frühestens am 1. des Folgemonats, `employment._reentry_problem`, und seine erste Abrechnung liest den
  Austrittsmonat nicht noch einmal); arbeitet eine befristet Angestellte weiter, berichtigt der Admin die Befristung.
  **Schlussabrechnung** (`services/payroll_final`, `wage_slips.kind = final`): Abschnitte bis A, Zeit M−1 und M bis
  A (auch im Januar 2027), Ferien ± (Übertrag + Anspruch pro rata bis A − bezogen) und Stundenkonto ± am Ende von A (Überzeit
  darin wie jede Auszahlung, 125 %) (`pr.final_lines`: Ferienentschädigung, Minusstunden `time_debit`). Quellensteuer
  am Austritt: der 13. zählt auf ein Jahr umgerechnet (KS 45 Ziffer 6.6), Zeilen des Vormonats werden nicht hochgerechnet; mit
  weiterer Stelle wird auch der 13. auf den Gesamtgrad umgerechnet. Dazu
  13. anteilig; **ein Abzug nur, wenn die Person kündigt oder fristlos entlassen wird, und erst mit «Abzug
  bestätigt»** (sonst ein Vorschlag in den Warnungen, `pr.PROPOSE`); freigegeben ab dem Zahltag A (409 `early`,
  am Werktag davor), in **eigener Zahlungsdatei** am Tag der Datei; Halt, wenn die Ferienkürzung offen ist. Lohn unter der Hälfte vor A → Warnung, N = Tag 31 danach
  (`pr.nbu_until`). **Ferienkürzung** OR 329b als Aufgabe (Buchungsart `vacation_cut`, `payroll_final.cut`).
  **Nachlauf = die Nachzahlung nach dem Austritt** (`services/payroll_late`, `domain/payroll_late`, `kind = late`, Soll `d3_soll.md`
  §1.10): die Schlussabrechnung heute neu gerechnet (samt Zeilen von Hand nach A) **minus alles, was für den Austrittsmonat schon
  abgerechnet ist** – je Lohnart, auf den Rappen; auch gegen eine gewöhnliche Abrechnung, wenn jemand fristlos in einem schon
  bezahlten Monat geht. **Nie von selbst**: Aufgabe `pay-late`, Vorschau, Freigabe, eigene Datei am selben Tag. Monat = heute,
  höchstens Dezember des Austrittsjahrs (OR 339). Verglichen werden nur Beträge, nie Texte (`payroll_exit.correction_open`). Halt:
  Quellensteuer mit einer Lohnzeile (Spesen und Pensionskasse gehen), Tod, Rückforderung ohne Zeile «Vorschuss / Rückzahlung». Die
  ersten zwei zahlt das ERP nie: der Admin meldet sie im Lauf als **«Von Hand geregelt»** (`payroll_late.settle`, Ereignis
  `pay.late_settled` mit Grund und Prüfsumme genau dieses Unterschieds, ohne Beträge); ein neuer Unterschied macht den Nachlauf wieder
  offen. Nach einem Wiedereintritt korrigiert eine Zeile im laufenden Monat; was seit dem Austritt stand und nie abgerechnet wurde,
  kommt in die erste Abrechnung danach. **Austritt spät erfasst**: freigegebene Monate danach ohne Datei gelten nicht (nie bezahlt, in
  keiner Summe, `pay_slips._living`), schon bezahlte verrechnet der Nachlauf (`late.undone`). Aufgaben am Austritt (nur Admin,
  `payroll_exit.due`): Schlussabrechnung · PK-/FAK-/Suva-Abmeldung (`staff.registration`, Teile
  `staff:pk-out` …) · **Abredeversicherung** (Papier aus fester Vorlage, `POST …/pay/uvg`, Feld `staff.uvg`, ohne
  Betrag) · Rückgabe (ein Stück liegt bei der Person – `payroll_exit.HOLDS`, seit E9 meldet sich `pieces` dort an) ·
  Zugang entziehen (nur beim letzten Admin, sonst tut es der Takt) · Arbeitszeugnis ·
  Lohnnachgenuss beim Tod (`leaving.death_due`, an `PersonPayView.death_pay`). **Arbeitszeugnis**: verfasst wie
  der Vertrag (`compose` `reference`: Person + Sorte, Fakten `composing.reference_facts` ohne Lohn, Absenzen und
  Grund, Regeln `assets/ai/arbeitszeugnis.md`), Feld `staff.reference`, unterschrieben = der Scan löst ab.
  **Der Zugang zum ERP endet am Tag nach dem Austritt** (`leaving.end_access`, Takt `leave`): der letzte Tag gilt voll, dann wird die
  Rolle `user` – genau einmal je Austritt (Ereignis `pay.access_ended` mit dem Austrittstag, nur der Admin sieht es). Eine danach
  bewusst wieder vergebene Rolle bleibt; ein Wiedereintritt ist kein Austritt; der letzte Admin behält seine Rolle.
  **Nach dem Austritt** sieht die Person ihre Papiere weiter (`pay.see` ist `policy.OWN`: sie selbst in jeder
  Rolle; `SlipOut.url`) und meldet nur noch ihr Lohnkonto. Kassennamen optional in `Rates`.
- **Das Jahresende** (Durchlauf 3 B, Soll `backend/tests/payroll_cases/d3_soll.md` §3–§5): **Lohnausweis**
  (Formular 11, Wegleitung 2026) und **Jahreslisten** (AHV-Lohnbescheinigung mit FAK und Akonto-Abgleich,
  Suva-Lohnsummen mit erwarteter Lohnsumme des Folgejahres als Vorschlag, PK-Lohnmeldung) sind Ableitungen aus
  den gültigen Abrechnungen, gerechnet rein in `domain/payroll_year` (je Zeile entscheidet der LA-Schlüssel der
  Lohnart; Unfalltaggeld Ziffer 7, `back_pay_prior` und `death_pay` «Lohnnachgenuss» Ziffer 4, EO-Tage als
  Bemerkung; die Beiträge der Listen = Σ Abrechnungen, die Rechnung der Kasse nur als Hinweis). Vorschau (GET)
  → Freigeben mit Prüfsumme (`services/payroll_year`), erst wenn jede Abrechnung des Jahres in einer
  Zahlungsdatei steht (409 `not_filed` · `stale` · `released`); Papiere in den Feldern `pay.certificate` (an der
  Person, Teil `pay:<JJJJ>`, ihr Schloss, ein neuer ersetzt den alten als Rektifikat) und `pay.year` (an der
  Gesellschaft, `pay:<JJJJ>-ahv|suva|pk`, nur Admin); die Ereignisse `pay.certificate` · `pay.year` nennen nur
  die Nummern der Abrechnungen. Das AHV-Akonto trägt seinen Betrag (`pay_akontos`, Migration 212, geheim im Log,
  nicht im Ereignis). Aufgaben am Jahresende (Admin, ohne Beträge): Lohnausweis je Person (31.1.), AHV (30.1.),
  Suva (31.1.), ab 1.12. PK, Sätze und Tarifdatei des neuen Jahres. Der Lohnausweis wartet, solange ein
  Nachlauf offen ist (`payroll_exit.correction_open`). Invariante I16: Liste = Σ Abrechnungen.
- **Lohn im Journal** (E7, `services/pay_journal`, Migration 232): Freigeben schreibt je Gesellschaft und Freigabe EIN
  Geldereignis `payroll` (Zahltag, Journalnummer, Periode), die Zahlungsdatei `payment_file`, die bestätigte Quittung
  `expenses` – **ohne Beträge** (keine Geldzeilen; die Beträge bleiben in `wage_slips` · `pay_lines`), die Abrechnung
  zeigt auf ihr Ereignis (`wage_slips.money_event_id`). **Die zweite Person** (Tor T11, R69; Inhaber 21.12.2026: wählbar)
  hinterlegt der Admin an der Gesellschaft (`company_settings.pay_checker_object_id`, mit E-Mail, auch von aussen,
  `PUT /erp/pay/companies/{nr}/checker`); **hinterlegt = nie allein**: vor jeder Datei der Zahlungsauftrag (Papier mit
  jeder Auszahlung, Feld `pay.order`, `POST …/runs/{JJJJ-MM}/order`), unterschrieben von ihr – veraltet, sobald sich
  Abrechnungen, Name, Konto, Betrag, das Konto der Gesellschaft oder die Person ändern (Prüfsumme `pay_check.payouts`, der Tag der
  Ausführung gehört nicht dazu; ein Auftrag ohne gültige Prüfsumme gilt als geändert). Sie braucht keine Rechte: vom Lohn sieht sie nur dieses
  Papier (volle IBAN) und hat die Aufgabe `pay-order`; wer sie ist, macht die Datei nie selbst (`domain/pay_check.second_problem`, 409
  `gate_T11`); **niemand hinterlegt = allein** wie bisher. Oberfläche `pay/pay-second.tsx` im Lohnlauf.
- **Pensionskasse** (`Angabe bvg`): der Betrag je Monat gilt am Monatsende; kommt oder ändert er rückwirkend, holt die nächste
  Abrechnung jeden schon abgerechneten Monat **desselben Jahres** nach (eigene Zeile «Nachtrag Januar–März», auch negativ, Person
  und Firma); ein anderes Jahr nie. Fehlt der Betrag über der Eintrittsschwelle, steht die Aufgabe `pay-pk-in` (0 = nicht versichert).
  Nach einem Wiedereintritt gilt die Angabe von vor dem Austritt nicht mehr (`staff_facts.bvg_rows`).
- **Papiere** (Abrechnung, Lohnausweis, Quellensteuer, Jahreslisten) brechen über `services/a4_flow` um: Tabellenkopf je Seite, keine leere
  Seite, richtige Seitenzahl. Ein freigegebenes Papier bleibt, wie es war.
- Noch nicht gebaut: Mutterschaft, Quellensteuer im Nachlauf, QST anderer Kantone, ELM, Rentenbescheinigung «Besoldungsnachgenuss».
