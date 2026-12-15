# Lohn – Durchlauf 3 «Austritt und Jahresende», Backend (15.12.2026)

Zwei Pakete, je in eigener Arbeit: **A «Austritt»** (dieser Bericht) und **B «Jahresende»** (Lohnausweis,
Jahreslisten, Akonto-Betrag), zusammengeführt am selben Tag.

## Paket A «Austritt»

**Ziel:** Kündigung erfassen, den Austrittstag A Schritt für Schritt vorschlagen (Sperrfristen OR 336c), den
Austritt danach prüfen, die Schlussabrechnung rechnen und zahlen, die Ferienkürzung (OR 329b) vorschlagen, die
Aufgaben des Austritts, das Arbeitszeugnis, und was die Person nachher noch sieht.

**Ablauf:** Soll `backend/tests/payroll_cases/d3_recht.md` (R1–R30) und `d3_soll.md` (H1–H12) → reiner Kern
`domain/leaving` (Austrittstag) und `domain/payroll` (`final_lines`, `vacation_cut`, `nbu_until`) → Dienste
`services/leaving` · `services/payroll_final` → Tests rein (`test_lohn_d3_austrittstag`, `test_lohn_d3_rechnung`)
und gegen die DB (`test_lohn_d3`).

**Berichtigt nach der Gegenrechnung (15.12.2026, im Soll vermerkt «Gegenrechnung 15.12.2026»)**
- Jede eigene Absenzkette (Wurzel) ist eine neue Verhinderung mit eigener Sperrfrist, nie überbrückt; zwei nahe
  Ketten ergeben einen Hinweis.
- Zitate: BGE 118 II 58; BGE 137 III 208 nur sinngemäss, dazu BGE 143 III 15 / 140 III 244.
- Freistellung nur als Hinweis (Ferien ¼–⅓, BGE 128 III 271; Überstunden nie ohne Einverständnis).
- Vaterschaft: die fehlenden Tage zählen als Arbeitstage, ohne Monatsende (R20 = 13.8.2027).
- Der Lohn liest A aus der Kündigung, darum ist die Schlussabrechnung am Tag A freigebbar und bezahlbar.
- Minus-Saldo: Abzug nur, wenn die Person kündigt oder nach einer fristlosen Entlassung, und erst mit der
  Bestätigung des Admins je Schlussabrechnung; sonst ein Vorschlag (H3b).
- H5/H7: die Art ist gegenseitig (Aufhebung).
- Tod: die Schlussabrechnung läuft gewöhnlich; der Lohnnachgenuss ist eine Aufgabe, kein Halt.
- H4: Lohn unter der Hälfte ab 26.6. → Warnung, NBU bis 26.7.
- QST: Ferienentschädigung, Überstunden und Minusstunden sind periodisch, der 13. aperiodisch (H5 = 7'178.875 →
  11.39 %, QST 605.45).

**Entscheide [A]**
- **Minus-Saldo-Abzug**: gerechnet nur bei `by = employee` oder `company` + fristlos **und** «Abzug bestätigt»
  (`notice.deduct_ok`, an der Kündigung, also je Schlussabrechnung); sonst Vorschlag (`pr.PROPOSE`) in den
  Warnungen. `deduct_ok` bei einer anderen Art weist die Angabe ab.
- **Tod**: Lohnnachgenuss (OR 338 Abs. 2) als Aufgabe `pay-death`, erledigt mit einem Dokument im Feld
  `staff.registration`, Teil `staff:death-pay` (Beleg der Zahlung oder Notiz «kein Anspruch»); Monate und Betrag
  zeigt `PersonPayView.death_pay` dem Admin. Die Kündigung «Tod» darf nach dem Todestag erfasst werden (A vor dem
  Zugang ist nur hier erlaubt). Ausbezahlt wird er als Zeile von Hand der Lohnart `death_pay` «Lohnnachgenuss (OR 338)» aus Paket B
  (Ziffer 4, aperiodisch, ohne AHV/ALV/UVG) – sie erledigt die Aufgabe; `death_due` nennt die Lohnart.
- **Austrittsvertrag** darf im Voraus erfasst werden; geprüft gegen A aus der Kündigung, ein anderer Tag nur mit
  `exit_reason`. Ohne Kündigung kein Austrittsvertrag.
- **Aufhebung** (`mutual`) verlangt das Dokument (`document_id`).
- **Vaterschaft** schiebt A nur bei Geschlecht «männlich».
- **Probezeit**: ein späterer genannter Termin gilt (A = T).
- **H4**: NBU-Ende als Warnung in der Abrechnung, kein Halt; N aus der Abrechnung (`slip.sums.nbu_until`).
- **Ferienkürzung**: Beginn = der Tag, an dem n ≥ 2 volle Monate erreicht sind; eine Buchung `vacation_cut` an
  oder nach diesem Tag entscheidet (auch mit 0).
- **Zahlungsdatei der Schlussabrechnung**: nur Schlussabrechnungen, ausgeführt am Tag der Datei.
- **Datum der Aufgaben** = Fälligkeit (Zahltag, A, A + 1).
- **Überstunden und Überzeit** sind jetzt auch periodisch für die QST (gilt auch für 2b); d2a/d2b bleiben grün.
- **Selbstbedienung nach A**: nur noch `iban` (Anschrift läuft über das Adressbuch, nicht über `staff_facts`).
- **`pay.see` ist `policy.OWN`**: die Person selbst in jeder Rolle (auch `user` nach dem Austritt) und der Admin.
  Der Wächter fand den Fehler: `policy.may` liess nur Personal zu.
- **Arbeitsvertrag Ziffer 15**: Verrechnung zu viel bezogener Ferien und Minusstunden mit dem letzten Lohn, soweit
  pfändbar, wenn die Person kündigt oder fristlos entlassen wird; dazu die Kürzung OR 329b je Kalenderjahr.
- **Nachlauf**: gebaut ist nur «offen» (`payroll_final.correction_open(db, person, year)`: eine abgelegte
  Schlussabrechnung rechnet heute anders), mit der Aufgabe `pay-late`; der Lohnausweis wartet darauf (409
  `correction`). Die Differenz als eigene Abrechnung (`kind = late`, H11, H12d/e) ist nicht gebaut.

**Prüfung:** H1 auf den Rappen aus der DB (Vorschau am 8.3. → 409 `early` «freigebbar ab 10.3.2027», Freigabe am
10.3., Datei mit Ausführung 10.3.); H3a/b, H4, H5, H10, H12a/c/g/h; Austrittstag R1–R30 rein. Jeder Halt und
Wächter gegen seine Bug-Form. Die volle Suite ist grün (die Zahl steht im Commit).

**Schema:** keine Migration (`wage_slips.kind` ist `varchar(12)` ohne Check – `final` passt). Neu in der API:
`POST …/records/{nr}/staff-facts/notice/preview`, `POST …/records/{nr}/pay/uvg`, `ComposeIn.reference`,
`SlipOut.url`, `PersonPayView.death_pay`, `Rates.ahv_fund_name` · `fak_fund_name` · `pk_name`; Felder
`staff.notice` · `staff.uvg` · `staff.reference`; Buchungsart `vacation_cut`; Lohnart `time_debit`.

**Offen (Oberfläche):** Kündigung erfassen mit Vorschau (Schritte, Hinweise, nichtig), Häkchen «Sperrgründe
geprüft» und «Abzug bestätigt»; Schlussabrechnung «freigebbar ab» im Lauf; Aufgaben des Austritts an der Person
(Abmeldungen, Abredeversicherung mit Knopf, Rückgabe, Zugang, Zeugnis, Lohnnachgenuss); Buchungsart
Ferienkürzung; Arbeitszeugnis im Entwurf (Person, Sorte); Kassennamen in den Sätzen (gesetzt); **das Konto zeigt
«Lohn» heute nur Personal** (`isStaff` in `account-shell`) – nach dem Austritt muss es die Abrechnungen weiter
zeigen und das Papier über `SlipOut.url` öffnen statt über `/erp`.

**Offen (Fachlich):** Nachlauf als Differenz; QST anderer Kantone; Zahlung des Lohnnachgenusses an wen
(OR 338 Abs. 2).

## Paket B «Jahresende» (Commit `d9818a05`)

- **Lohnausweis** (Formular 11, Wegleitung 2026) und **Jahreslisten** (AHV-Lohnbescheinigung mit FAK und
  Akonto-Abgleich, Suva-Lohnsummen mit der erwarteten Lohnsumme des Folgejahres als Vorschlag, PK-Lohnmeldung),
  rein in `domain/payroll_year`, Dienst `services/payroll_year`: Vorschau, Freigabe mit Prüfsumme (409
  `not_filed` · `stale` · `released`), Felder `pay.certificate` (Schloss der Person, Rektifikat über
  `documents.replace`) und `pay.year` (nur Admin), Ereignisse ohne Beträge, Aufgaben am Jahresende.
- **AHV-Akonto mit Betrag**: Tabelle `pay_akontos` (append-only, Betrag geheim im Log, nicht im Ereignis).
- Gegenrechnung 15.12.2026: Beiträge der Listen = Σ Abrechnungen (die Rechnung der Kasse nur als Hinweis),
  Unfalltaggeld Ziffer 7, EO-Tage als Bemerkung, Lohnart `death_pay` und `back_pay_prior` Ziffer 4,
  Pauschale 13.2.1 nur Kader/Aussendienst. Invariante I16.
- Oberfläche: das Akonto meldet den Betrag (`pay-qst`); sonst ist das Jahresende ohne Oberfläche.

## Zusammenführen A + B (15.12.2026)

- **Migration**: B hiess 213 und hängt jetzt als **212** (`212_akonto_betrag.py`, `down_revision = "211"`)
  lückenlos an – A brauchte keine.
- **Lohnausweis ↔ Nachlauf**: `certificate_problem` ↔ `assert_certificate` sagen zuerst «noch nicht in einer
  Datei», dann «Nachlauf offen» (`payroll_final.correction_open`, 409 `correction`, Satz
  `payroll_year.CORRECTION`). Getestet mit Gegenprobe.
- **Nach A gibt es keine Abrechnung mehr** – EINE Stelle `payroll.paid_until` (A aus `leaving.exit_day`, ein
  Wiedereintritt danach ausgenommen), gelesen von `payroll.sections(…, until)` in Lauf, Reihe und Jahresende.
  Vorher hätte der Lohnausweis nach einem Austritt ohne 0-h-Vertrag auf die Abrechnung April gewartet (und der
  Lauf sie angeboten). Gefunden beim Test des Tors.
- **`death_pay`** gibt es genau einmal (B, `WAGE_KINDS`); die Aufgabe `pay-death` ist mit einer Zeile von Hand
  dieser Lohnart erledigt, `PersonPayView.death_pay.art` nennt sie.
- Doku, Felder (`domain/documents` – die Teile beider Pakete), Route-Importe und `payroll_docs` (Abredeversicherung
  und Lohnausweis/Jahreslisten) vereint; `pay-rates.tsx` (Kassennamen, A) und `pay-qst.tsx` (Akonto, B) beide.

## Review (Prüfung des Stands `76e42684`, 15.12.2026)

Der unabhängige Prüfer fand zwei kritische, fünf wichtige und neun kleine Punkte. Die Entscheide traf der
Koordinator. Behoben ist alles im Backend; jeder Fall steht mit Gegenprobe in `tests/test_lohn_d3_pruefung.py`.

**Kritisch**
- **K1 – Kündigung zurücknehmen gab 500.** `staff_facts.write` prüfte `value is not None`, aber
  `sf.clean(…, None)` liefert `{}`; jetzt `if kind == "notice" and value:`.
- **K2 – A hat EINE Quelle.**
  - `leaving.exit_day` nimmt bei einer geltenden Kündigung immer ihr heute gerechnetes A (`None`, wenn sie
    nichtig ist), nie still den Austrittsvertrag. Ohne Kündigung gilt der 0-h-Vertrag (Daten vor Lohn 3).
  - Passt der Vertrag nicht mehr (A verschoben, Kündigung nichtig oder zurückgenommen), entsteht die Aufgabe
    `pay-exit-contract:<Person>` an seinem Stichtag (`leaving.contract_mismatch`). Ein späterer Tag mit
    `exit_reason` passt, denn der Lohn endet ohnehin an A.
  - Damit ist auch Klein 7 erledigt: eine berichtigte Kündigung wird so neu geprüft.
  - **Verworfen:** einen Austrittsvertrag mit Stichtag in der Zukunft abzuweisen, solange eine Kündigung gilt.
    Mit der 7-Tage-Regel liesse er sich nur in den 7 Tagen nach A erfassen. Danach ginge es nur noch mit Grund,
    und das ergäbe genau den Fall «passt nicht». Auch die Berichtigung auf einen späteren Tag stiesse daran.
    Die Aufgabe deckt jeden Fall ab; die Abweisung hätte eine zweite Regel neben sie gestellt.

**Wichtig**
- **W1 – nichtig geworden:** Eine nachgetragene Sperrfrist macht die Kündigung nichtig. Dann gibt es die
  Aufgabe `pay-void:<Person>`, datiert auf den ersten Tag, an dem neu gekündigt werden kann (`Exit.earliest`).
- **W2 – Wiedereintritt:**
  - Die Regel steht in `leaving.exit_day`: beginnt nach A eine Anstellung mit Lohn, gibt es keinen Austritt.
  - `payroll.paid_until` ruft nur noch sie. Damit stimmen auch `has_left`, `pay-access`, `reference_facts`,
    `_run_due`, `uvg_paper` und die Selbstbedienung.
- **W3 – wer meldet:** `staff_facts.report_problem` ist die EINE Regel für `write`, die Form wird mit
  Forbidden abgewiesen.
  - Melden darf nur, wer Personal ist oder einen Vertrag der Zeiterfassung hat bzw. hatte.
  - Nach A meldet die Person nur noch die IBAN.
- **W4 – Abfragen der Aufgaben:**
  - `core/reading.once()` ist ein Lesedurchgang um `tasks.collect` (ContextVar, nur dort).
  - Je Frage einmal gelesen werden darin: `timekeeping.load`, `staff_facts.rows_of`, `payroll.slips`,
    `payroll.events` (die Zahlungsdateien je Monat einmal), `people.by_object_id` und `payroll_year.staff_of`
    (je Gesellschaft und Jahr einmal).
  - `filed_months` braucht noch EINE Abfrage statt einer je Monat.
  - `cut_days` fragt nur noch ab der ersten Absenz, die kürzt; ohne eine solche Absenz gibt es keine 365 Tage
    einzeln.
  - `correction_open` blieb, wie es war: es rechnet nur Schlussabrechnungen, die in einer Datei stehen, und das
    ist mit dem Durchgang billig.
  - **Gemessen** mit dem Szenario des Prüfers (10 Personen, 10.12.2027, frische DB): **6'701 → 229 Abfragen,
    5.39 s → 0.27 s**; ohne die Lohn-3-Quellen 1'115 → 186. Der Wächter `test_w4_…` verlangt weniger als 600.
- **W5 – befristet und weitergearbeitet:** Eine Befristung (`fixed_end`) mit einem Stempel «Kommen» nach A
  ergibt die Aufgabe `pay-fixed-over:<Person>` (OR 334 Abs. 2). Sie ist klein gehalten.

**Klein**
1. **Vaterschaft:**
   - Die 6 Monate vor E rechnet `domain/leaving.six_months_before` am Monatsende sauber (31.8. → 28.2.).
   - Als anderer Elternteil gilt, wer als Mann erfasst ist **oder** seit der Geburt schon eine Absenz `vater`
     bezog.
   - Offen bleibt die andere Mutter, die noch keinen Tag bezog: sie lässt sich ohne eigene Angabe nicht
     erkennen.
2. **I16** meldet je Liste einmal und prüft die andere Liste weiter (`continue` statt `break`).
3. **`pay_akontos`** steht in `history.ADMIN_ONLY`.
4. **Ferienkürzung des Vorjahrs:** Am 1.1. bleibt sie offen, solange ihr letzter Tag (31.12. bzw. A) noch zu
   buchen ist (7 Tage). Danach lässt sie sich nicht mehr buchen, und die Aufgabe fällt weg.
5. **`release`:** Eine Schlussabrechnung vor ihrem Zahltag wird im Lauf übersprungen; nur wenn sie allein
   gewählt war, kommt 409 `early`. Die Vorschau zeigt sie weiter (`shown` enthielt sie). Neu trägt sie
   `RunPersonOut.early` mit dem Satz, so kann die Oberfläche sie aus der Wahl nehmen.
6. **`make_file`:** «Inzwischen anders» prüft nur die Art der Datei. Eine veraltete reguläre Abrechnung hält die
   Datei der Schlussabrechnung nicht mehr auf.
7. Mit K2 erledigt.
8. **`short()`** gibt es nur noch in `domain/leaving` (auch für `payroll` und `payroll_docs`).
9. **Soll-Dokumente:**
   - d3_recht §1.3 Schritt 7: Arbeitstage, und die Grenze am Monatsende.
   - d3_soll H9: Ausgleich −2'392.05.
   - H8 (Tabelle und Bemerkung) und §10: Unfalltaggeld in Ziffer 7.

**Rückmeldungen des UI-Agenten (15.12.2026)**
- **Vorschau der Kündigung gab immer 500**: `NoticePreviewOut.too_early` war `bool`, der Dienst liefert den
  Satz. Jetzt ist es `str | None`, mit einem Test über die Route.
- **`PersonPayView.vacation_cut`** (nur Admin): `[{year, months, minutes, day}]`, also der Rest des
  Vorschlags und bis wann er zu buchen ist. Er kommt aus derselben Lesart wie die Aufgabe `pay-cut`
  (`payroll_final.open_cuts`).
- **`PersonPayView.certificates`**: `[{year, company, document, url}]`, auch in `/auth/me/pay`. Je Jahr steht
  das Dokument im Feld `pay.certificate`; ein Rektifikat ersetzt den alten Ausweis, der dann nicht mehr
  erscheint (`payroll_year.certificates`).
- **`RunPersonOut.early`** trägt den Satz «freigebbar ab …»; den Tag gibt es schon in `slip.final.payday`.
- **`RunFileOut.final`** sagt, ob die Datei Schlussabrechnungen enthält.
- «Zugang beenden» bleibt ein Satz ohne eigene Route: die Rolle ändert man am Datensatz.
