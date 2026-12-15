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
