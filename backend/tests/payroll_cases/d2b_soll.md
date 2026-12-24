# Lohn · Durchlauf 2b «Zeit im Lohn» · Soll (Tor 1)

> Fachexperte Lohn, 15.12.2026. Grundlage: `docs/konzept/lohn-bauplan.md` (freigegeben) §2 (Entscheide 5–7,
> 9–11, 19), §6.1, §7.3–7.6, §8.4–8.8, §10, §14; das Muster und die Sätze aus `d2a_soll.md`; die
> Vertragsvorlage `d1_vertrag.md` (Ziffern 17–19, 22–23); die Zeiterfassung (`docs/zeiterfassung-spezifikation.md`,
> `domain/timekeeping.py`, `services/time_ledger.ledger`); gebaut ist 2a (`domain/payroll.calc`,
> `services/payroll`). **Dieses Soll gilt vor dem Code**: widerspricht der Bau einem Satz hier, ist das ein
> Befund, keine Doku-Korrektur.
>
> Herkunft: **[Q]** an einer amtlichen oder fachlichen Quelle geprüft · **[G]** Gesetz (OR, ArG, UVG/UVV,
> FamZG/FamZV, EOG, AHVV) · **[P]** aus dem freigegebenen Bauplan oder der Vertragsvorlage · **[E]**
> Entscheid des Fachexperten mit einer Standardlösung – darf der Inhaber ändern, der Bau folgt dem Text hier.
> **[Frage n]** = offene Frage an den Inhaber (§6), bis zur Antwort gilt der Vorschlag.
>
> Entscheide des Inhabers, die hier gelten: keine KTG, Lohnfortzahlung bei Krankheit nach der Zürcher Skala ·
> NBU trägt die Person · Pauschalspesen freiwillig · Militär: Lohn 100 %, die EO an die Firma · Ferien- und
> Überstundensaldi aus der Übernahme = 0 · kein GAV · Zahltag am 25. Alle Personen und Beträge sind
> **Musterwerte**.
>
> **Nachtrag 15.12.2026 – Vereinfachung (Entscheide des Inhabers, gilt vor dem Text unten):** EINE Lohnart `overtime` «Überstunden und Überzeit» zu 125 % – keine Aufteilung in `overtime_arg`, kein `sums.overtime_arg_hours`; die Überzeit (über 45 h je Woche) ist nur noch Anzeige im Jahr (≤ 170 h, `TimeView.overtime`) für alle; `arg_group` gibt es nicht. Die Nachweisfrist gilt fest je Absenzart.

---

## 0 · Befunde an Auftrag, Plan und 2a (vor dem Bau zu wissen)

| # | Befund | Soll |
|---|---|---|
| B1 | Der Auftrag nennt «Überzeit ab 45 h industry bzw. 50 h office». **Das Arbeitsgesetz sagt es anders**: 45 h gelten für Arbeitnehmende in industriellen Betrieben **und** für Büropersonal, technische und andere Angestellte; 50 h gelten für **alle übrigen** (z. B. gewerbliche Werkstatt in einem nicht industriellen Betrieb) [G] ArG Art. 9 Abs. 1. `office` unterscheidet sich von `industry` nur beim Zuschlag: erst **ab der 61. Überzeitstunde im Kalenderjahr** [G] ArG Art. 13 Abs. 1. | Höchstarbeitszeit **45 h für `industry` und `office`** (wie die Zeiterfassung, `tk.WEEK_MAX`); ob die Werkstatt unter 50 h fällt, ist [Frage 2]. |
| B2 | Katalog 2a: `sick_pay` «Lohnfortzahlung Krankheit» als eigene Lohnart. Ohne KTG gibt es nichts aufzuteilen: innerhalb der Skala läuft der Monatslohn einfach weiter. Eine zweite Zeile wäre ein zweiter Weg zum selben Franken. | `sick_pay` **entfällt** aus dem Katalog [E]. Was die Krankheit kostet, zeigt allein «Lohn entfällt»; was sie verbraucht, steht im Block «Zeit» der Abrechnung (§1.9). |
| B3 | Katalog 2a: `expenses` LA «13.1.1» und `flat_expenses` LA «13.2» fest. Die Ziffer hängt aber an der Sache: Reisespesen 13.1.1, übrige 13.1.2; Pauschale 13.2.1/13.2.2/13.2.3 nach der Art am Vertrag [Q] Wegleitung Rz 52–58. | Der Katalog nennt den **Stamm** («13.1», «13.2»), die Zeile ergänzt die Unterziffer aus ihrer Quelle (Spesen: Art der Quittung; Pauschale: `flat_expenses_kind`) [E]. |
| B4 | Katalog 2a: `flat_expenses` R = nein. Im Teilmonat rechnet das System die Pauschale anteilig. | R = **ja, nur anteilig** (`round5`); der volle Vertragsbetrag bleibt, wie er ist [E]. |
| B5 | Katalog 2a: `accident_allowance` nicht «von Hand». Weicht die Taggeld-Abrechnung der Suva ab, braucht es eine Gegenzeile **ohne** AHV-Basis – `correction` trägt AHV. | `accident_allowance` darf eine **Zeile von Hand** tragen (± , Grund Pflicht) [E]. |
| B6 | Plan §7.3.5 «Zähler EO-Tage für den Lohnausweis». Der Lohnausweis hat kein Feld für Diensttage; EO-Leistungen gehören nur dann in Ziffer 7, wenn sie **als EO ausgerichtet** werden (Rz 35). Hier zahlt die Firma Lohn, die EO bekommt sie selbst – das ist Lohn in Ziffer 1 (Rz 14). Die EO-Anmeldung füllt der Admin aus der Dienstbescheinigung. | **Kein Zähler, kein Ausweis** [E]. Militär bleibt eine Absenz mit Aufgabe «EO anmelden» (§1.4). |
| B7 | Plan §12 nennt «Neu-Freigeben» für 2b. | **In 2a gebaut** (`wage_slips.replaces_id`, `documents.replace`) – 2b fügt nichts hinzu. |
| B8 | Die Zeiterfassung kennt **eine** Art «Mutter-/Vaterschaft». Mutterschaft (14 Wochen, EO 80 %, Plan §5.2: Halt) und Vaterschaft (2 Wochen) sind lohnmässig verschieden. | Bis [Frage 1] beantwortet ist: jede Absenz `eltern` im Vormonat **hält an** (§2). Wird Frage 1 wie vorgeschlagen beantwortet, teilt sich die Art in `mutter` und `vater` (je eine Wirkung «Erfüllt»). |
| B9 | Für Unfall und Überstunden-Auszahlung fehlen der Zeiterfassung zwei Eingaben: der **Unfalltag** (ein Unfall am Samstag beginnt als Absenz erst am Montag) und die **Art einer Buchung** (Übertrag · Auszahlung · Korrektur). | Zwei neue Felder an `time_entries` (§1.2, §1.5) [E]. |

---

## 1 · Regeln je Thema

### 1.0 Was für alle Themen gilt

1. **Zeit aus dem Vormonat** [P §7.6]: die Abrechnung des Monats M liest die Zeit von **M−1** – Absenzen,
   Auszahlungs-Buchungen, Stempel. Freigegeben wird M ab dem 8.; Stempel und Buchungen von M−1 sind dann
   nach der 7-Tage-Regel zu. **Absenzen, Verträge und Feiertage schliesst der Lohn** (Inhaber 16.12.2026,
   A1): offen, bis die Abrechnung, die den Tag rechnet, sich nicht mehr ändert – sie steht in einer
   Zahlungsdatei oder ein späterer Monat ist freigegeben (`pay_slips.settled` → `timekeeping.paid_until`;
   die Zeit von M−1 rechnet M, den Lohn aus dem Vertrag M selbst, die Schlussabrechnung ihren Monat bis
   A). Ein Nachtrag macht eine freigegebene, nicht bezahlte Abrechnung «veraltet»: die Datei weist ab
   (409 `stale`), Neu-Freigeben nimmt ihn mit. So zählt ein spätes Arztzeugnis in Skala, Unfalltaggeld,
   Familienzulage und Sperrfrist. **Jeder Kalendertag wird genau einmal abgerechnet**, in der Abrechnung des Folgemonats – das schliesst
   eine Doppelzahlung über den Monatswechsel aus. Zeit vor dem 1.1.2027 zählt nie (Entscheid 11); der
   Januar 2027 liest also nichts (2a, F16).
2. **Kalendertage, nicht Arbeitstage** [P §7.3, §7.4 `calendar_month`]: was entfällt, entfällt je
   Kalendertag zu `Monatslohn ÷ Kalendertage des Monats`, in dem der Tag liegt. Gilt für Krankheit,
   Unfall und unbezahlten Urlaub – **eine** Zählung.
3. **Die Tage einer Absenz** [E]: alle Kalendertage von `day` bis `until` (auch Wochenende und Feiertag
   dazwischen). Liegt zwischen zwei Absenzen **derselben Art** nur arbeitsfreie Zeit (Wochenende,
   Feiertag), zählt sie mit, mit dem Grad der früheren. Wochenende am Rand zählt nur, wenn es in der
   Spanne steht – der Dialog «Erfassen» sagt bei Krankheit, Unfall und unbezahltem Urlaub: «Bis zum
   letzten Tag laut Arztzeugnis bzw. Abmachung, auch wenn es ein Sonntag ist.»
4. **Grad** eines Tages = `minutes ÷ Tagessoll` der Absenz (ganzer Tag = 1, höchstens 1). Es gilt an jedem
   Kalendertag die **jüngste** Absenz, deren Spanne ihn enthält (dieselbe Regel wie in der Zeiterfassung,
   auf Kalendertage ausgedehnt).
5. **Rundung** wie 2a: jede Zeile `round5` **einmal** – je Absenz eine Zeile «Lohn entfällt», je Absenz eine
   Zeile «Unfalltaggeld»; Zwischenwerte ungerundet.
6. **«Lohn entfällt»** (`no_pay`) ist **eine** Lohnart für alle Ursachen (Karenz, Skala erschöpft,
   Unfall, unbezahlt) mit der Ursache und Spanne im Zusatz. Sie trägt AHV, ALV, UVG, QST (P) und den
   13. (mindert seine Basis) [P Katalog 2a].
7. **Der 13.** = ein Zwölftel der im Kalenderjahr **ausbezahlten** Monatslöhne (Vertrag Ziffer 9): Basis
   = `wage` + `no_pay` der Abrechnungen des Jahres [P][E]. Ein Ausfall im Dezember mindert darum den 13.
   nicht mehr (er steht in der Januar-Abrechnung des Folgejahres) – das entspricht dem Wortlaut
   «bezahlte Monatslöhne» und braucht keine Nachrechnung.

### 1.1 Krankheit (OR 324a, Zürcher Skala, Entscheid 6)

| Schritt | Regel | Herkunft |
|---|---|---|
| Eingabe | Absenz `krank` (Zeiterfassung) mit Spanne und Grad; (`sick_days_taken` entfällt, 16.12.2026). | [P] |
| Dienstjahr | `service_year` ab `service_from` (gebaut, `payroll.service_year`); das Dienstjahr eines Tages bestimmt sein Budget. | [P] |
| Karenz | Anspruch erst, wenn das Arbeitsverhältnis **mehr als drei Monate gedauert hat**: ab `service_from` + 3 Monate (Tag gleicher Zahl; gibt es ihn nicht, der 1. des Folgemonats). Krankheitstage davor: **Lohn entfällt**, sie verbrauchen kein Budget. Eine Krankheit, die in der Karenz beginnt, ist ab dem ersten Tag nach der Karenz bezahlt. Übernahme: `service_from` = Eintritt bei Steiner (OR 333) – keine Karenz. **Befristet für mehr als drei Monate** (Kündigung `fixed_end`, vereinbarter letzter Tag ≥ `service_from` + 3 Monate): **keine Karenz**, Anspruch ab dem ersten Tag [A5]; befristet bis drei Monate: Karenz wie unbefristet. | [G] OR 324a Abs. 1 («gedauert hat oder für mehr als drei Monate eingegangen ist»); [Q] gerichte-zh.ch |
| Budget | Zürcher Skala in **Wochen × 7 Kalendertagen** je Dienstjahr: 1. DJ 3 Wochen, 2. DJ 8, ab dem 2. DJ **n + 6 Wochen** (3. DJ 9, 4. DJ 10, 10. DJ 16, 20. DJ 26). | [Q] Zürcher Skala; [P] Vertrag Ziffer 17 |
| Neues Dienstjahr | Mit dem Jahrestag beginnt ein **neues, volles** Budget – auch mitten in einer Krankheit. | [Q] herrschende Praxis ZH; [E] |
| Verbrauch | Tag für Tag in der Reihenfolge: `verbraucht += min(Grad, Rest)`; was nicht gedeckt ist (`Grad − gedeckt`), entfällt. 50 % krank = halber Tag Verbrauch, die Skala reicht doppelt so lang. | [P §7.3.3] |
| Bisheriger Verbrauch | aus den gültigen Abrechnungen (`slip.sums.sick` = {Beginn des Dienstjahrs: verbrauchte Tage}) – **keine zweite Quelle** (`sick_days_taken` entfällt, 16.12.2026). | [P §6.5] |
| Lohnart | innerhalb des Budgets: **keine Zeile** (Monatslohn läuft). Karenz und über dem Budget: `no_pay` = `round5(Σ Tage × Grad × Monatslohn ÷ Kalendertage)` je Absenz. | [E] B2 |
| Militär | verbraucht **kein** Budget (Vertrag Ziffer 19); Unfall ebenfalls nicht (Suva). | [P] |
| Basen | `no_pay`: AHV, ALV, UVG, QST P, 13. (mindert) | [P] |
| NBU-Hinweis | Fällt der Lohnanspruch unter die Hälfte, endet die NBU-Deckung **mit dem 31. Tag nach dem letzten Tag mit mindestens halbem Lohn** (Unfalltaggeld zählt als Lohn). Warnung in der Vorschau: «Nichtberufsunfall-Deckung endet am 21.8.2027, wenn die Arbeitsunfähigkeit andauert – Abredeversicherung anbieten.» | [G] UVG Art. 3 Abs. 2, UVV Art. 7 Abs. 1 lit. b |
| Abrechnung zeigt | Zeile «Lohn entfällt – Krankheit 23.–31.3.2027 (Skala erschöpft) · 9.00 Tage × 6'700.00 ÷ 31»; im Block «Zeit»: «Krankheit März: 31 Tage, davon 22 bezahlt · Lohnfortzahlung 4. Dienstjahr: 0 von 70 Tagen übrig». | [E] |

### 1.2 Unfall (UVG, Vertrag Ziffer 18)

| Schritt | Regel | Herkunft |
|---|---|---|
| Eingabe | Absenz `unfall` mit Spanne und Grad; **neu: `event_day` = Unfalltag**, Pflicht bei `unfall`, `day − 7 ≤ event_day ≤ day`, vorbelegt mit `day` (B9). | [E] |
| Unfalltag | voll bezahlt – keine Zeile. | [P] Vertrag |
| Wartetage | die **zwei Kalendertage** nach dem Unfalltag: Lohn 80 % → `no_pay` 20 % je Tag (× Grad). **Auch in den ersten drei Monaten (Karenz)**: die Wartetage zahlen wir immer zu 80 % – zu Gunsten der Person und einfach (Gegenrechnung 15.12.2026). | [G] OR 324b Abs. 3; UVG Art. 16 Abs. 2; [E] Karenz |
| Taggeld-Tage | ab dem **3. Kalendertag nach dem Unfalltag** bis Ende der Spanne: `no_pay` 100 % × Grad **und** `accident_allowance` = Tagessatz × Grad. | [G] UVG Art. 16 Abs. 2, 17 Abs. 1; [P] Vertrag «ein Lohnanspruch besteht für diese Tage nicht» |
| Entscheid: wer zahlt | **Die Firma zahlt das Taggeld mit dem Lohn aus, die Suva vergütet es der Firma** (ATSG Art. 19 Abs. 2). Der Lauf wartet nie auf die Suva. Weicht ihre Abrechnung ab, erfasst der Admin eine Zeile von Hand `accident_allowance` ± mit Grund (B5). | [P §7.3.4] |
| Versicherter Verdienst | am Unfalltag: `Monatslohn × 12` + (bei `thirteenth`) `Monatslohn` + **Familienzulagen × 12** (der bestätigten Zulagen am Unfalltag), höchstens `uvg_ceiling_year` (148'200). Bonus nur, wenn er vertraglich zugesichert ist – heute nie. | [G] UVV Art. 22 Abs. 2 lit. b, Abs. 3; [Q] WEKA (Familienzulagen im Taggeld, nicht prämienpflichtig) |
| Tagessatz | `round5(versicherter Verdienst ÷ 365 × 80 %)` – für **jeden** Kalendertag. Kein weiterer Deckel (das Taggeld darf über 80 % des Monatslohns je Kalendertag liegen, weil die Zulagen darin stecken). | [Q] Suva-Praxis (Rundung auf 5 Rappen); [E] kaufmännisch |
| Über den Monatswechsel | Wartetage zählen ab dem Unfalltag über die Monatsgrenze; jeder Tag erscheint in der Abrechnung **seines Folgemonats** (§1.0.1). | [E] |
| Rückfall | `event_day` mehr als 7 Tage vor `day` → Halt (§2). | [E] |
| unter 8 h je Woche | Nur Berufsunfall versichert; ob es einer war, weiss das System nicht → Halt (§2). | [G] UVV Art. 13 |
| Basen | `no_pay` wie 1.1. `accident_allowance`: AHV/ALV/UVG **nein**, QST **P**, 13. nein, LA **1** (durch den Arbeitgeber ausbezahlt). | [G] AHVV Art. 6 Abs. 2 lit. b; DBG Art. 84 Abs. 2; [Q] Wegleitung Rz 14 |
| Familienzulagen | laufen weiter (§1.7). BVG: Betrag der Liste läuft weiter. | [G] FamZV Art. 10; [P] |
| Aufgabe | Absenz `unfall` → «Unfall der Suva melden» (Admin, am Tag der Erfassung), erledigt mit einem Dokument im Feld `staff.registration` Teil `staff:suva-<Id der Absenz>`. | [P §10] |
| Abrechnung zeigt | «Lohn entfällt – Unfall vom 28.1.2027 · 29.–31.1.: 2 Wartetage × 20 % + 1 Tag = 1.40 Tage × 6'700.00 ÷ 31» und «Unfalltaggeld 31.1.2027 · 1.00 Tag × 196.55 (80 % von 89'680.00 ÷ 365)». | [E] |

### 1.3 Unbezahlter Urlaub

Absenz `unbezahlt` (Wirkung «Entfällt») → `no_pay` = **was an Arbeit ausfällt**: die Sollminuten der Absenz je
Tag (Zeiterfassung: an freien Tagen und Feiertagen 0, eine Teilabsenz mit ihren Minuten) × Stundensatz
`payroll.hourly(Lohn, Wochenstunden, ohne 13.)`, ungerundet, einmal `round5` [A4] [E] – ohne Rechnung würde die
Firma den Urlaub bezahlen. **× 12, nicht × 13**: «Lohn entfällt» trägt den 13. (Katalog), der 13. sinkt also von
selbst um seinen Anteil; mit × 13 fiele er doppelt weg. **Ein ganzer Kalendermonat** ganz unbezahlt = genau der
Monatslohn (wie 1.0.2), und **nie mehr als der Monatslohn** (ein Monat mit 23 Arbeitstagen hätte sonst 7'112.30). **[C2]** (24.12.2026): Deckel und ganzer Monat
gelten **je Kalendermonat, nicht je Eintrag** – alle Einträge eines Monats geben **eine** Zeile (mehrere Spannen mit
Komma). Zwei Einträge 1.–15.3. und 16.–31.3. = −6'700.00 (nicht −7'112.30); in der Schlussabrechnung per 30.6. mit
Urlaub 1.5.–30.6. zwei Zeilen zu −6'700.00 (nicht eine). Im Austrittsmonat ist der Deckel der Lohn bis A: Austritt
20.6., 1.–20.6. unbezahlt = −4'466.65, genau der Lohn. **[C3]**: der Deckel ist der **verdiente** Lohn des Monats –
auch ab dem Eintritt (16.3., unbezahlt 16.–31.3. = −3'458.05, nicht −3'710.75) – und gilt für **alle** Zeilen «Lohn
entfällt» des Kalendermonats zusammen, ob Krankheit, Unfall oder unbezahlt: in der Karenz krank 1.–14.3. (−3'025.80)
und unbezahlt 15.–31.3. = −3'674.20 (nicht −4'020.00). Ist kein angestellter Tag bezahlt, entfällt genau der Rest.
Wirkung auf 13. und Ferien wie bisher (die Tage ohne Lohn zählen je Kalendertag, §1.0.3). Über 31 Tage:
NBU-Hinweis wie 1.1 [G] UVG Art. 3 Abs. 2. Abrechnung: «Lohn entfällt – unbezahlter Urlaub 12.04.–18.04.2027 ·
42:30 h × 36.3801».

### 1.4 Militär, Zivildienst, Zivilschutz (Entscheid 19)

| Punkt | Regel | Herkunft |
|---|---|---|
| Eingabe | Absenz `militaer` (gibt es), Nachweis Dienstbescheinigung immer. | [P] |
| Lohn | läuft zu **100 %** – keine Zeile, kein Budget der Skala. | [P] Entscheid 19, Vertrag Ziffer 19 |
| EO | steht der Firma zu (sie zahlt den Lohn); die Ausgleichskasse zahlt sie samt Arbeitgeberbeiträgen an die Firma – das ist Buchhaltung, nicht Lohn. Beiträge rechnet der Lohnlauf auf dem ganzen Lohn wie immer. | [G] EOG Art. 19 Abs. 2, 19a |
| Zähler / Ausweis | **keiner** (B6). | [E] |
| Aufgabe | Absenz `militaer` → «EO anmelden» (Admin), erledigt, wenn ein Dokument im Feld `staff.registration` Teil `staff:eo-<Id der Absenz>` liegt (Id = Wurzel der Ersatzkette; gebaut so, weil die Teil-Regel `eo:` nicht kennt) [E]. Ebenso Vaterschaft (`vater`); ein Unfall `staff:suva-<Id>`. | [P §10] |
| Abrechnung zeigt | nur im Block «Zeit»: «Militär 1.–19.2.2027 (19 Tage) – Lohn läuft, EO an die Firma». | [E] |

### 1.5 Überstunden (OR 321c) und Überzeit (ArG 9, 12, 13)

| Schritt | Regel | Herkunft |
|---|---|---|
| Was bleibt | Überstunden bleiben im **Stundenkonto** (Freizeit gleicher Dauer, OR 321c Abs. 2) – nichts im Lohn. | [P §8.7] |
| Eingabe | **Buchung** der Zeiterfassung mit neuem Feld `art` = `payout` (Admin; die anderen Arten `transfer` «Übertrag bei Einführung» · `correction`): `minutes` < 0 (das Konto sinkt), `vacation_minutes` = 0. **Ferien werden nie ausbezahlt** (422 «Ferien dürfen während des Arbeitsverhältnisses nicht durch Geld abgegolten werden») [G] OR 329d Abs. 2. Höchstens das Konto am Vortag (422 «Das Stundenkonto am … beträgt nur …»). | [P][E] |
| Welche Abrechnung | Auszahlungen mit `day` in M−1 → Abrechnung M (§1.0.1). | [P §7.6] |
| Stundensatz | `hourly_rate` (gebaut): `Monatslohn × 13 ÷ (Wochenstunden × 52)`, ohne 13. × 12 – Vertrag am Buchungstag. | [P §8.7] |
| Überzeit je Woche | `ÜZ_w = max(0, Ist_w − 45 h)`; `Ist_w` = gestempelte Arbeit Mo–So (keine Absenz-Gutschrift – ArG zählt geleistete Arbeit). Die Woche gehört zum Jahr ihres Sonntags. `executive`: nie Überzeit. | [G] ArG Art. 9, 3 lit. d; [E] |
| Zuschlagspflichtig | je Kalenderjahr `max(0, Σ ÜZ_w − T)` mit **T = 0 (`industry`) · 60 h (`office`)**; zusammen über alle Jahre seit 1.1.2027 = `ÜZ_pflichtig`. | [G] ArG Art. 13 Abs. 1 |
| Offen | `ÜZ_offen = min(ÜZ_pflichtig (Wochen bis zum Buchungstag) − schon als Überzeit ausbezahlte Stunden, max(0, Stundenkonto am Vortag))` – was nicht mehr im Konto steht, ist durch Freizeit ausgeglichen (ArG Art. 13 Abs. 2). | [E] |
| Aufteilung | Auszahlung H h: `overtime_arg` = `min(H, ÜZ_offen)` **zuerst**, der Rest `overtime`. Immer beide Zeilen getrennt (der Zähler der ausbezahlten Überzeit liest `overtime_arg`), eine Zeile mit 0 h entfällt. | [P §8.7][E] |
| Zuschlag | **immer 125 %**, `overtime_arg` wie `overtime` – ein Ausschluss am Vertrag gibt es nicht (Entscheid des Inhabers 15.12.2026: ausgeglichen wird 1:1 in Freizeit, ausbezahlt immer mit Zuschlag). Betrag `round5(h × Stundensatz × Faktor)`. | [G] OR 321c Abs. 3, ArG 13 Abs. 1 |
| Basen | beide: AHV, ALV, UVG ja · QST **A** · 13. **nein** (der Stundensatz enthält ihn) · LA 1. | [P Katalog 2a] |
| Hinweis | Zeiterfassung zeigt je Jahr «Überzeit 2027: 42 h von höchstens 170 h» (ArG Art. 12 Abs. 2). | [G] |
| Abrechnung zeigt | «Überzeit (ArG) 8.00 h × 39.4118 × 125 %» · «Überstunden 12.00 h × 39.4118 × 125 %»; Block «Zeit»: Stundenkonto am Monatsende des Vormonats. | [E] |

### 1.6 Spesen und Pauschalspesen (OR 327a, Wegleitung Lohnausweis)

**Spesen (effektiv)** [P §8.8]
- Eingabe: Quittung im «+» → Dokument im Feld `pay.expense` an der Person, Angaben **Betrag CHF, Datum,
  Art** (`travel` = Reise, Verpflegung, Übernachtung → 13.1.1 · `other` mit Wort → 13.1.2); der Admin
  bestätigt (Ereignis `pay.expense_ok`, Betrag in CHF – eine Fremdwährung rechnet er beim Bestätigen um) [E].
- Lohnart `expenses` nach Netto: keine Basis, keine QST, nicht für den 13., nicht gerundet. In der
  **nächsten** Abrechnung, die gerechnet wird, nachdem bestätigt ist; «ausbezahlt» = steht in einer
  gültigen Abrechnung (Neu-Freigeben nimmt sie wieder mit) [P].
- Lohnausweis (Vermerk für Durchlauf 3): **mit** genehmigtem Reglement keine Beträge, nur die Bemerkung in
  Ziffer 15 [Q] Rz 59–60; **ohne**: Reisespesen 13.1.1 als Betrag oder Kreuz, wenn die Vorgaben Rz 52
  eingehalten sind; übrige 13.1.2 immer mit Betrag und Art [Q] Rz 52–54.

**Pauschalspesen** [P][G] OR 327a Abs. 2 (schriftlich), AHVV Art. 9
- Eingabe: `flat_expenses` + `flat_expenses_kind` am Vertrag (gebaut, nur mit genehmigtem Reglement).
- **Mit Reglement** (an den Sätzen des Monats `expense_rules_approved_on` gesetzt): Lohnart `flat_expenses`
  nach Netto im **laufenden** Monat M (wie 2a F13), voller Betrag; Teilmonat `round5(Betrag × Kalendertage
  ÷ Kalendertage des Monats)` (B4).
- **Ohne Reglement** im Monat (die Sätze wurden ohne Datum neu erfasst): **Halt** (§2) – nie still als
  Lohn und nie still weggelassen [P §8.8][E].
- **Monat ohne Arbeit**: entfällt die Pauschale für M−1 (Vertrag Ziffer 23: «in einem Kalendermonat ganz
  ohne Arbeit»), zieht die Abrechnung M sie ab: `flat_expenses` **negativ** mit Zusatz «Februar 2027 ohne
  Arbeit», nur wenn die Abrechnung M−1 eine Pauschale enthielt, höchstens deren Betrag [E]. «Ganz ohne
  Arbeit» = an keinem Tag von M−1 mit Lohnvertrag ein gestempelter Block (Ferien, Krankheit, Militär
  usw. sind keine Arbeit).
- Lohnausweis: 13.2.1 · 13.2.2 · 13.2.3 nach der Art, **immer mit Betrag** (Rz 55), Bemerkung «Spesenreglement
  durch Kanton TG am … genehmigt» in Ziffer 15 (Rz 60).

### 1.7 Familienzulagen während eines Ausfalls (Plan §7.3.2, §14 «Weiterzahlung 3 Monate»)

> **Berichtigt – Gegenrechnung 15.12.2026, FamZV 10.** Die drei Monate zählen ab dem **Beginn der
> Verhinderung** (dem ersten Tag der Absenz-Kette), nicht ab dem ersten Tag, an dem der Lohn entfällt.

Die Zulage läuft nach 2a weiter, auch wenn der Lohn entfällt – **im Monat, in dem die Verhinderung
beginnt, und in den drei folgenden Monaten**, auch wenn der gesetzliche Lohnanspruch erloschen ist
[G] FamZV Art. 10 Abs. 1. Danach ist sie nicht mehr geschuldet; nimmt die Person die Arbeit wieder auf,
beginnt sie ab dem 1. dieses Monats wieder (Abs. 1ter).
Regel im Lauf des Monats M [E]: **die Absenz-Kette** ist die ununterbrochene Folge von Kalendertagen mit
einer Absenz `krank`, `unfall`, `unbezahlt`, `militaer` oder `vater` (arbeitsfreie Tage zwischen zwei
Absenzen zählen mit, §1.0.3); ihr erster Tag ist der Beginn der Verhinderung. Deckt die Kette den
**letzten Tag von M−1**, ist dieser Tag **ohne Lohnanspruch** (`no_pay` mit Grad 1 – Taggeld-Tage zählen
als ohne Lohnanspruch, FamZV meint den Lohn) **und** liegt M **nach** dem Monat des Beginns + 3, entfällt
die Zulage in M mit der Warnung «Familienzulage für Lea: seit Februar 2027 an der Arbeit verhindert –
Anspruch endet nach 3 Monaten (FamZV Art. 10). Bei Wiederaufnahme der Arbeit im Juni: Nachzahlung von
Hand.» Beispiel: Verhinderung ab 15.1. → Zulage bis April, im Mai nicht (wenn dann kein Lohnanspruch mehr
besteht); Verhinderung ab 1.2. → bis Mai, im Juni nicht. Krank ab 15.1., Lohn bis 4.2., danach ohne Lohn
→ ebenfalls bis April (gezählt ab 15.1., nicht ab 5.2.). Kein Halt: die Richtung «nicht zahlen, nachzahlen»
kann nichts verlieren.

> **Geprüft 15.12.2026 (Prüfung W5) – unbezahlter Urlaub gehört dazu.** Wortlaut FamZV Art. 10
> **Abs. 1bis** (in Kraft seit 1.1.2012): «Bezieht der Arbeitnehmer oder die Arbeitnehmerin einen
> unbezahlten Urlaub, so werden die Familienzulagen nach Antritt des Urlaubs noch während des laufenden
> Monats und der drei darauf folgenden Monate ausgerichtet.» **Abs. 1ter**: «Nach einem Unterbruch nach
> Absatz 1 oder 1bis besteht der Anspruch auf Familienzulagen ab dem ersten Tag des Monats, in dem die
> Arbeit wieder aufgenommen wird.» Quelle: BSV, Mitteilung über die Durchführung der Familienzulagen
> Nr. 2 vom 26.10.2011 (koordination.ch/fileadmin/files/famzul/mitteilungen/Fam-2.pdf), die den Text der
> Änderung wiedergibt; Anlass BGer 8C_713/2010. **Entscheid:** `unbezahlt` bleibt in der Kette, gezählt
> ab Antritt des Urlaubs – wie gebaut. Abs. 1 (Verhinderung) und 1bis (Urlaub) haben dieselbe Frist; eine
> Kette aus beiden zählt ab ihrem ersten Tag [E].

### 1.8 Die Eingaben, die `gather` für 2b zusätzlich liefert (EINE Stelle, aus `services/time_book` · `time_ledger`)

| Eingabe | Quelle | Für |
|---|---|---|
| Absenz-Tage von M−1 je Absenz: Art, Kalendertage mit Grad, `event_day` | `Book` (lebende Absenzen, jüngste je Tag, §1.0.3–4) | 1.1–1.4 |
| Verbrauch der Skala je Dienstjahr | gültige `wage_slips` (`sums.sick`) | 1.1 |
| Auszahlungs-Buchungen mit `day` in M−1 | `Book` (`booking`, `art = payout`) | 1.5 |
| `Ist_w` je Woche seit 1.1.2027 und Stundenkonto am Vortag jeder Auszahlung | `ledger` | 1.5 |
| bisher ausbezahlte Überzeit-Stunden | gültige `wage_slips` (`sums.overtime_arg_hours`) | 1.5 |
| bestätigte Spesen ohne gültige Abrechnung | `pay.expense` + `pay.expense_ok` | 1.6 |
| «M−1 ohne Arbeit», Pauschale in M−1 | `ledger` + gültige Abrechnung M−1 | 1.6 |
| Beginn der Absenz-Kette, die den letzten Tag von M−1 deckt | `Book` (lebende Absenzen) | 1.7 |
| Stand am Ende M−1: Stundenkonto, Ferien, Skala-Rest | `ledger` + oben | Block «Zeit» |

Der Rechenkern bleibt rein: `MonthIn` bekommt diese Zahlen, `calc` liest keine Datenbank.

### 1.9 Was die Abrechnung zusätzlich zeigt

Unter den Zeilen, vor dem Fuss, ein Block **«Zeit (Vormonat)»** [E] – ersetzt den Satz in d2a §5 «Ferien- und
Stundensaldo nicht (gehören zur Zeit, 2b)»:
«Stand 31.1.2027: Stundenkonto +12:30 h · Ferien 17.5 Tage (148:45 h) · Lohnfortzahlung Krankheit
(12. Dienstjahr): noch 113.5 von 126 Tagen» und je Absenz des Vormonats eine Zeile (Art, Spanne, Tage,
bezahlt/entfällt). Keine Beträge darin, die nicht oben als Zeile stehen.

### 1.10 Katalog – Stand nach 2b

| Schlüssel | Vz | AHV | ALV | UVG | QST | 13. | LA | R | von Hand | Änderung |
|---|---|---|---|---|---|---|---|---|---|---|
| `no_pay` | − | ja | ja | ja | P | ja (mindert) | 1 | ja | nein | – |
| `accident_allowance` | ± | nein | nein | nein | P | nein | 1 | ja | **ja** | B5 |
| `overtime` | + | ja | ja | ja | A | nein | 1 | ja | nein | – |
| `overtime_arg` | + | ja | ja | ja | A | nein | 1 | ja | nein | – |
| `expenses` | + nach Netto | nein | nein | nein | – | nein | **13.1** + Unterziffer | nein | nein | B3 |
| `flat_expenses` | ± nach Netto | nein | nein | nein | – | nein | **13.2** + Unterziffer | **ja (anteilig)** | nein | B3, B4, Vz ± (§1.6) |
| `sick_pay` | – | – | – | – | – | – | – | – | – | **entfällt** (B2) |
| `benefit_car` | gebaut mit Buchhaltung 1a: 0.9 % des Kaufpreises ohne MWST, mindestens 150.00, aus der Personalangabe `company_car`; Gegenzeile `benefit_back` nach dem Netto | | | | | | | | | §5 |

---

## 2 · Halt-Fälle (die Person hält an, die übrigen laufen)

| Lage | Satz |
|---|---|
| ~~Absenz `eltern` im Vormonat~~ | entfällt – die Art gibt es nicht mehr (Migration 215) |
| Pauschale am Vertrag, die Sätze des Monats ohne genehmigtes Spesenreglement | «Pauschalspesen ohne genehmigtes Spesenreglement im März 2027 – Genehmigung an den Sätzen eintragen oder einen Vertrag ohne Pauschale erfassen.» |
| Unfalltag mehr als 7 Tage vor Beginn der Absenz | «Unfall vom 2.1.2027, Absenz ab 20.1.2027: Rückfall oder Spätfolge – im Lohn nicht gebaut.» |
| Absenz `unfall` bei weniger als 8 h je Woche | «Unfall bei weniger als 8 h je Woche: nur ein Berufsunfall ist versichert – im Lohn nicht gebaut.» |
| ~~Krankheit im Dienstjahr, das den 1.1.2027 enthält, Übernahme ohne `sick_days_taken`~~ | entfällt (16.12.2026, Migration 215) |
| Auszahlung negativ (z. B. ganzer Monat ohne Lohn, BVG-Abzug läuft) | «Die Auszahlung wäre negativ, es fehlen CHF 312.40. Ausweg: …» (2a §5.2) |

**Abweisungen beim Eingeben** (kein Halt, 422 mit Feld): Auszahlung über dem Stundenkonto · Auszahlung
von Ferien · `event_day` nach `day` oder ohne Unfall · Spesen ohne Betrag oder Art.

---

## 3 · Gemeinsame Annahmen der Fälle

Sätze wie d2a §3 (TG, ab 1.1.2027): **AHV 5.30/5.30 %** · **ALV 1.10/1.10 %** bis 148'200 · **NBU 1.25 %**
Person · **BU 0.90 %** Firma · **FAK 1.60 %** Firma · **VK 1.80 %** der AHV-Beiträge · UVG-Höchstlohn 148'200 ·
Kinderzulage 215 · Normalarbeitszeit 42.5 h (2'550 Min.). Keine Quellensteuer (siehe §1.2 Basen für QST;
QST-Fälle mit Zeit folgen mit der Tarifdatei SG 2027).

**Grundperson** (wenn nicht anders gesagt): 100 % · 6'700.00 · 13. ja · CH · 30 J. · `industry` · BVG 312.40 /
368.15 · ganzes Jahr angestellt · kein Kind · keine Pauschale. **Grundabrechnung** = d2a F1: Brutto 6'700.00,
AHV 355.10, ALV 73.70, NBU 83.75, BVG 312.40, Abzüge 824.95, **Netto 5'875.05**, Firma **977.25**.
Höchstlöhne binden in keinem Fall (Plafond je Monat 12'350).

Kurzform: Basis × Satz = Betrag (Betrag `round5`, ungerundet in Klammern). Die Firma: AHV · VK · ALV · FAK ·
BU · BVG.

---

## 4 · Durchgerechnete Fälle

### G1 · Krankheit in den ersten 3 Monaten (Karenz)
Eintritt **1.3.2027** (neu, nicht Übernahme), sonst Grundperson. Karenz bis 31.5.2027, Anspruch ab **1.6.2027**.
Krank (100 %) **Mi 26.5.–Fr 4.6.2027**.
- Mai 26.–31.: 6 Tage in der Karenz → entfällt, kein Verbrauch. `6 × 6'700 ÷ 31 = 1'296.7742` → **1'296.75**
- Juni 1.–4.: 4 Tage bezahlt, Verbrauch 4 von 21 (1. DJ) – erscheint in der Juli-Abrechnung **ohne Zeile**,
  Block «Zeit»: «noch 17 von 21 Tagen».

**Abrechnung Juni 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – Krankheit 26.–31.5.2027 (Karenz, OR 324a) | 6.00 Tage × 6'700.00 ÷ 31 | | −1'296.75 |
| **Bruttolohn** | | | **5'403.25** |
| AHV/IV/EO | 5'403.25 | 5.30 % | −286.35 (286.3723) |
| ALV | 5'403.25 | 1.10 % | −59.45 (59.4358) |
| NBU | 5'403.25 | 1.25 % | −67.55 (67.5406) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−725.75** |
| **Auszahlung** | | | **4'677.50** |

Firma: AHV 286.35 · VK (572.70 × 1.8 % = 10.3086) 10.30 · ALV 59.45 · FAK (86.452) 86.45 · BU (48.6293) 48.65 ·
BVG 368.15 = **859.35**. Basis des 13.: 6'700.00 − 1'296.75 = 5'403.25 für Juni.

### G2 · Über das Budget im 1. Dienstjahr
Eintritt **1.3.2027**, keine frühere Krankheit. Krank (100 %) **Do 1.7.–Sa 31.7.2027** = 31 Tage. Budget 1. DJ 21.
- 1.–21.7.: bezahlt (Verbrauch 21, Rest 0). 22.–31.7.: 10 Tage entfallen.
- `10 × 6'700 ÷ 31 = 2'161.2903` → **2'161.30**

**Abrechnung August 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – Krankheit 22.–31.7.2027 (Lohnfortzahlung 1. DJ erschöpft) | 10.00 Tage × 6'700.00 ÷ 31 | | −2'161.30 |
| **Bruttolohn** | | | **4'538.70** |
| AHV/IV/EO | 4'538.70 | 5.30 % | −240.55 (240.5511) |
| ALV | 4'538.70 | 1.10 % | −49.95 (49.9257) |
| NBU | 4'538.70 | 1.25 % | −56.75 (56.7338) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−659.65** |
| **Auszahlung** | | | **3'879.05** |

Firma: AHV 240.55 · VK (481.10 × 1.8 % = 8.6598) 8.65 · ALV 49.95 · FAK (72.6192) 72.60 · BU (40.8483) 40.85 ·
BVG 368.15 = **780.75**.
Warnung: «Nichtberufsunfall-Deckung endet am **21.8.2027**, wenn die Arbeitsunfähigkeit andauert –
Abredeversicherung anbieten.» (letzter Tag mit Lohn 21.7. + 31 Tage). Block «Zeit»: «noch 0 von 21 Tagen
(bis 29.2.2028)».

### G3 · Verbrauch aus früheren Abrechnungen, über das Budget im 4. Dienstjahr

> 16.12.2026: `sick_days_taken` entfällt (Migration 215) – der Verbrauch davor kommt allein aus den
> gültigen Abrechnungen (`used`); die Zahlen unten gelten mit `used` statt `sick_days_taken`.
Übernahme, `service_from` **1.6.2023** → 4. DJ = 1.6.2026–31.5.2027, Budget 10 Wochen = **70 Tage**.
`sick_days_taken` = **20** (bei Steiner, Juni–Dezember 2026) → Rest am 1.1.2027 **50**.
Krank (100 %) **Mo 1.2.–Mi 31.3.2027**.
- Februar 28 Tage: bezahlt, Rest 22 → **Abrechnung März**: keine Zeile, = Grundabrechnung **5'875.05**,
  Firma **977.25**; Block «Zeit»: «Krankheit Februar: 28 Tage bezahlt · noch 22 von 70 Tagen (4. DJ)».
- März 1.–22.: bezahlt (Rest 0); 23.–31.: 9 Tage entfallen. `9 × 6'700 ÷ 31 = 1'945.1613` → **1'945.15**

**Abrechnung April 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – Krankheit 23.–31.3.2027 (Lohnfortzahlung 4. DJ erschöpft) | 9.00 Tage × 6'700.00 ÷ 31 | | −1'945.15 |
| **Bruttolohn** | | | **4'754.85** |
| AHV/IV/EO | 4'754.85 | 5.30 % | −252.00 (252.0071) |
| ALV | 4'754.85 | 1.10 % | −52.30 (52.3034) |
| NBU | 4'754.85 | 1.25 % | −59.45 (59.4356) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−676.15** |
| **Auszahlung** | | | **4'078.70** |

Firma: AHV 252.00 · VK (504.00 × 1.8 % = 9.072) 9.05 · ALV 52.30 · FAK (76.0776) 76.10 · BU (42.7937) 42.80 ·
BVG 368.15 = **800.40**. Warnung NBU-Deckung endet am **22.4.2027**.

### G4 · Neues Dienstjahr mitten in der Krankheit
Übernahme, `service_from` **20.4.2020** → 7. DJ bis 19.4.2027 (13 Wochen = 91 Tage), 8. DJ ab 20.4.2027 (14 Wochen
= 98 Tage). `sick_days_taken` = **85** → Rest 7. DJ = 6. Krank (100 %) **Mo 5.4.–So 25.4.2027**.
- 5.–10.4.: 6 Tage bezahlt (Rest 0) · 11.–19.4.: **9 Tage entfallen** · 20.–25.4.: neues Budget, 6 Tage bezahlt
  (Rest 92).
- `9 × 6'700 ÷ 30 = 2'010.00` → **2'010.00**

**Abrechnung Mai 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – Krankheit 11.–19.4.2027 (Lohnfortzahlung 7. DJ erschöpft) | 9.00 Tage × 6'700.00 ÷ 30 | | −2'010.00 |
| **Bruttolohn** | | | **4'690.00** |
| AHV/IV/EO | 4'690.00 | 5.30 % | −248.55 (248.57) |
| ALV | 4'690.00 | 1.10 % | −51.60 (51.59) |
| NBU | 4'690.00 | 1.25 % | −58.65 (58.625) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−671.20** |
| **Auszahlung** | | | **4'018.80** |

Firma: AHV 248.55 · VK (497.10 × 1.8 % = 8.9478) 8.95 · ALV 51.60 · FAK (75.04) 75.05 · BU (42.21) 42.20 · BVG
368.15 = **794.50**. Block «Zeit»: «8. Dienstjahr: noch 92 von 98 Tagen». Keine NBU-Warnung (ab 20.4. wieder Lohn).

### G5 · Krankheit zu 50 %, über das Budget
Eintritt **1.1.2027** (neu), Karenz bis 31.3. Im April 10 Tage krank (bezahlt, Abrechnung Mai) → Rest 11.
Krank **50 %** (Absenz mit `minutes` 255 je Tag, Tagessoll 510 → Grad **0.5**) **Di 1.6.–Mi 30.6.2027**, die
anderen 50 % arbeitet die Person.
- 1.–22.6.: 22 Tage × 0.5 = 11 verbraucht (Rest 0) · 23.–30.6.: 8 Tage × 0.5 = **4.00 Tage entfallen**.
- `4 × 6'700 ÷ 30 = 893.3333` → **893.35**

**Abrechnung Juli 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – Krankheit 50 % 23.–30.6.2027 (Lohnfortzahlung 1. DJ erschöpft) | 8 Tage × 50 % = 4.00 Tage × 6'700.00 ÷ 30 | | −893.35 |
| **Bruttolohn** | | | **5'806.65** |
| AHV/IV/EO | 5'806.65 | 5.30 % | −307.75 (307.7525) |
| ALV | 5'806.65 | 1.10 % | −63.85 (63.8732) |
| NBU | 5'806.65 | 1.25 % | −72.60 (72.5831) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−756.60** |
| **Auszahlung** | | | **5'050.05** |

Firma: AHV 307.75 · VK (615.50 × 1.8 % = 11.079) 11.10 · ALV 63.85 · FAK (92.9064) 92.90 · BU (52.2599) 52.25 ·
BVG 368.15 = **896.00**. **Keine** NBU-Warnung: der Lohnanspruch bleibt bei mindestens der Hälfte.

### G6 · Unfall über den Monatswechsel, ohne Doppelzahlung
Grundperson (Übernahme), **mit Kind** (Kinderzulage 215, bestätigt). Nichtberufsunfall **Do 28.1.2027**
(`event_day`), Absenz `unfall` 100 % **28.1.–So 14.2.2027**.
- Versicherter Verdienst = 6'700 × 12 + 6'700 + 215 × 12 = **89'680.00** (< 148'200).
  Tagessatz = 89'680 ÷ 365 × 80 % = 196.5589 → **196.55**.
- Tage: 28.1. Unfalltag (voll) · 29.1., 30.1. Wartetage (80 %) · ab **31.1.** Taggeld.
- **Januar** (→ Abrechnung Februar): `no_pay` = (2 × 0.20 + 1) = 1.40 Tage × 6'700 ÷ 31 = 302.5806 → **302.60**;
  Taggeld 1 × 196.55 = **196.55**.
- **Februar** (→ Abrechnung März): `no_pay` = 14 × 6'700 ÷ 28 = **3'350.00**; Taggeld 14 × 196.55 = **2'751.70**.
- Jeder Kalendertag 28.1.–14.2. steht in genau einer Abrechnung: 28.–31.1. im Februar, 1.–14.2. im März.

**Abrechnung Februar 2027 (G6a)**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Kinderzulage | | | 215.00 |
| Lohn entfällt – Unfall vom 28.1.2027, 29.–31.1. (2 Wartetage × 20 % + 1 Tag) | 1.40 Tage × 6'700.00 ÷ 31 | | −302.60 |
| Unfalltaggeld 31.1.2027 | 1.00 Tag × 196.55 | 80 % | 196.55 |
| **Bruttolohn** | | | **6'808.95** |
| AHV/IV/EO | 6'397.40 | 5.30 % | −339.05 (339.0622) |
| ALV | 6'397.40 | 1.10 % | −70.35 (70.3714) |
| NBU | 6'397.40 | 1.25 % | −79.95 (79.9675) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−801.75** |
| **Auszahlung** | | | **6'007.20** |

AHV-Basis = 6'700.00 − 302.60 (Zulage und Taggeld ohne AHV). Firma: AHV 339.05 · VK (678.10 × 1.8 % =
12.2058) 12.20 · ALV 70.35 · FAK (102.3584) 102.35 · BU (57.5766) 57.60 · BVG 368.15 = **949.70**.

**Abrechnung März 2027 (G6b)**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Kinderzulage | | | 215.00 |
| Lohn entfällt – Unfall vom 28.1.2027, 1.–14.2. | 14.00 Tage × 6'700.00 ÷ 28 | | −3'350.00 |
| Unfalltaggeld 1.–14.2.2027 | 14.00 Tage × 196.55 | 80 % | 2'751.70 |
| **Bruttolohn** | | | **6'316.70** |
| AHV/IV/EO | 3'350.00 | 5.30 % | −177.55 (177.55) |
| ALV | 3'350.00 | 1.10 % | −36.85 (36.85) |
| NBU | 3'350.00 | 1.25 % | −41.90 (41.875) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−568.70** |
| **Auszahlung** | | | **5'748.00** |

Firma: AHV 177.55 · VK (355.10 × 1.8 % = 6.3918) 6.40 · ALV 36.85 · FAK (53.60) 53.60 · BU (30.15) 30.15 ·
BVG 368.15 = **672.70**. Die Suva vergütet der Firma 196.55 + 2'751.70 = 2'948.25. Basis des 13. 2027
gemindert um 302.60 + 3'350.00. Aufgabe «Unfall der Suva melden» seit 28.1. (Erfassung).

### G7 · Militär mit vollem Lohn
Grundperson. Absenz `militaer` **Mo 1.2.–Fr 19.2.2027** (WK, 19 Tage).
**Abrechnung März 2027** = Grundabrechnung: Monatslohn 6'700.00 · AHV −355.10 · ALV −73.70 · NBU −83.75 · BVG
−312.40 · Abzüge −824.95 · **Auszahlung 5'875.05** · Firma **977.25**. Keine Zeile, kein Verbrauch der Skala;
Block «Zeit»: «Militär 1.–19.2.2027 (19 Tage) – Lohn läuft, EO an die Firma». Aufgabe «EO anmelden» seit der
Erfassung, erledigt mit dem Dokument (§1.4).

### G8 · Überstunden ohne Ausschluss (= d2a F14, bestätigt)
Grundperson, `industry`, kein Ausschluss. Buchung `payout` **10 h** am 29.1.2027, Stundenkonto am Vortag
+14:00 h, keine Woche über 45 h → `ÜZ_offen` 0.
Stundensatz = 6'700 × 13 ÷ (42.5 × 52) = **39.411765**. Überstunden = 10 × 39.411765 × 1.25 = 492.6471 → **492.65**.

**Abrechnung Februar 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Überstunden 10.00 h × 39.4118 | | 125 % | 492.65 |
| **Bruttolohn** | | | **7'192.65** |
| AHV/IV/EO | 7'192.65 | 5.30 % | −381.20 (381.2105) |
| ALV | 7'192.65 | 1.10 % | −79.10 (79.1192) |
| NBU | 7'192.65 | 1.25 % | −89.90 (89.9081) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−862.60** |
| **Auszahlung** | | | **6'330.05** |

Firma: AHV 381.20 · VK (762.40 × 1.8 % = 13.7232) 13.70 · ALV 79.10 · FAK (115.0824) 115.10 · BU (64.7339) 64.75 ·
BVG 368.15 = **1'022.00**. Stundenkonto danach +4:00 h.

### G9 · entfallen
Der Ausschluss des Zuschlags am Vertrag ist weg (15.12.2026) – ausbezahlte Stunden tragen immer 125 %.

### G10 · Überzeit `industry`
Grundperson, `industry`. Januar 2027: Woche 4.–10.1. Ist 49:00 h, Woche 11.–17.1. Ist 49:00 h
→ ÜZ je 4 h, **ÜZ_pflichtig 8 h** (T = 0); keine Überzeit ausbezahlt; Stundenkonto am Vortag +30:00 h.
Buchung `payout` **20 h** am 29.1.2027 → `ÜZ_offen` = min(8, 30) = 8 → **8 h Überzeit, 12 h Überstunden**.
- Überzeit 8 × 39.411765 × 1.25 = 394.1176 → **394.10** (ArG 13)
- Überstunden 12 × 39.411765 × 1.25 = 591.1765 → **591.20**

**Abrechnung Februar 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Überzeit (ArG) 8.00 h × 39.4118 | | 125 % | 394.10 |
| Überstunden 12.00 h × 39.4118 | | 125 % | 591.20 |
| **Bruttolohn** | | | **7'685.30** |
| AHV/IV/EO | 7'685.30 | 5.30 % | −407.30 (407.3209) |
| ALV | 7'685.30 | 1.10 % | −84.55 (84.5383) |
| NBU | 7'685.30 | 1.25 % | −96.05 (96.0663) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−900.30** |
| **Auszahlung** | | | **6'785.00** |

Firma: AHV 407.30 · VK (814.60 × 1.8 % = 14.6628) 14.65 · ALV 84.55 · FAK (122.9648) 122.95 · BU (69.1677) 69.15 ·
BVG 368.15 = **1'066.75**. `sums.overtime_arg_hours` = 8.

### G11 · Überzeit `office`
Grundperson, aber `office`. Überzeit im Jahr 2027 bis Ende Oktober **70 h**, davon nichts
ausbezahlt → `ÜZ_pflichtig` = 70 − 60 = **10 h**. Stundenkonto am Vortag +45:00 h. Buchung `payout` **20 h** am
29.10.2027 → **10 h Überzeit, 10 h Überstunden**, beide 125 %.
- Überzeit 10 × 39.411765 × 1.25 = 492.6471 → **492.65**
- Überstunden 10 × 39.411765 × 1.25 = 492.6471 → **492.65**

**Abrechnung November 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Überzeit (ArG) 10.00 h × 39.4118 | | 125 % | 492.65 |
| Überstunden 10.00 h × 39.4118 | | 125 % | 492.65 |
| **Bruttolohn** | | | **7'685.30** |
| AHV/IV/EO · ALV · NBU · BVG | | | wie G10: **−900.30** |
| **Auszahlung** | | | **6'785.00** |

Firma wie G10: **1'066.75**. Mit `industry` wären es 20 h Überzeit – derselbe Betrag, aber 20 h im Zähler
`overtime_arg_hours`.

### G12 · Pauschale mit Reglement (= d2a F13, bestätigt)
Januar 2027, Grundperson, `flat_expenses` 200.00 `small`, Spesenreglement an den Sätzen genehmigt.
Brutto 6'700.00 · Abzüge −824.95 · Nettolohn 5'875.05 · **Pauschalspesen +200.00** (nach Netto, keine Basis) ·
**Auszahlung 6'075.05** · Firma **977.25**. Lohnausweis 13.2.1 = 200 je Monat, Bemerkung Ziffer 15.

**G12b · Teilmonat**: Eintritt **15.3.2027**, sonst wie G12. Monatslohn 6'700 × 17/31 = 3'674.1935 → **3'674.20** ·
Pauschale 200 × 17/31 = 109.6774 → **109.70**.

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn 15.–31.3. | 6'700.00 × 17/31 | | 3'674.20 |
| **Bruttolohn** | | | **3'674.20** |
| AHV/IV/EO | 3'674.20 | 5.30 % | −194.75 (194.7326) |
| ALV | 3'674.20 | 1.10 % | −40.40 (40.4162) |
| NBU | 3'674.20 | 1.25 % | −45.95 (45.9275) |
| BVG 16/30 | 312.40 × 16/30 | | −166.61 |
| **Abzüge** | | | **−447.71** |
| **Nettolohn** | | | **3'226.49** |
| Pauschalspesen 15.–31.3. | 200.00 × 17/31 | | 109.70 |
| **Auszahlung** | | | **3'336.19** |

Firma: AHV 194.75 · VK 7.00 · ALV 40.40 · FAK 58.80 · BU 33.05 · BVG 196.35 = **530.35** (wie d2a F3).

### G13 · Pauschale ohne Reglement
Wie G12, aber die Sätze ab 1.3.2027 tragen kein `expense_rules_approved_on`. Abrechnung März 2027: **Halt**
«Pauschalspesen ohne genehmigtes Spesenreglement im März 2027 – Genehmigung an den Sätzen eintragen oder einen
Vertrag ohne Pauschale erfassen.» Die übrigen Personen laufen.

### G14 · Pauschale im Monat ohne Arbeit
Grundperson (4. DJ, Budget reicht), `flat_expenses` 200.00 `small`, Reglement genehmigt. Abrechnung Februar enthielt
+200.00 Pauschale. Krank 100 % **Mo 1.2.–So 28.2.2027**, kein Stempel im Februar → Februar «ohne Arbeit».

**Abrechnung März 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| **Bruttolohn** | | | **6'700.00** |
| AHV/IV/EO · ALV · NBU | 6'700.00 | 5.30 · 1.10 · 1.25 % | −355.10 · −73.70 · −83.75 |
| BVG | | | −312.40 |
| **Abzüge** | | | **−824.95** |
| **Nettolohn** | | | **5'875.05** |
| Pauschalspesen März | | | 200.00 |
| Pauschalspesen – Februar 2027 ohne Arbeit | | | −200.00 |
| **Auszahlung** | | | **5'875.05** |

Firma **977.25**. Lohnausweis 13.2.1 im Jahr: Summe der Zeilen (hier netto 200 für Februar + März).

### G15 · Spesen effektiv
Grundperson. Quittung Bahn und Mittagessen Kundenbesuch, **86.40**, Art `travel`, Datum 24.2.2027, vom Admin
am 3.3.2027 bestätigt. Abrechnung März 2027: Grundabrechnung, Nettolohn 5'875.05 · **Spesen +86.40** ·
**Auszahlung 5'961.45** · Firma **977.25**. Zeile «Spesen – Reise, 24.2.2027 (Dokument 100 000 123)». Lohnausweis
13.1.1 (ohne Reglement: Betrag oder Kreuz nach Rz 52).

### G16 · Unbezahlter Urlaub
Grundperson. Absenz `unbezahlt` **Mo 12.4.–So 18.4.2027** (7 Kalendertage, ganz; 5 Arbeitstage à 8:30 h =
**42:30 h** Soll). Stundensatz ohne 13. `6'700 × 12 ÷ (42.5 × 52) = 36.380090…`; `42.5 × 36.380090 = 1'546.1538` →
**1'546.15** [A4]. (Früher nach Kalendertagen: `7 × 6'700 ÷ 30 = 1'563.35` – das Wochenende kostete mit.)

**Abrechnung Mai 2027**

| Zeile | Basis | Satz | Betrag |
|---|---|---|---|
| Monatslohn | | | 6'700.00 |
| Lohn entfällt – unbezahlter Urlaub 12.04.–18.04.2027 | 42:30 h × 36.3801 | | −1'546.15 |
| **Bruttolohn** | | | **5'153.85** |
| AHV/IV/EO | 5'153.85 | 5.30 % | −273.15 (273.1541) |
| ALV | 5'153.85 | 1.10 % | −56.70 (56.6924) |
| NBU | 5'153.85 | 1.25 % | −64.40 (64.4231) |
| BVG | | | −312.40 |
| **Abzüge** | | | **−706.65** |
| **Auszahlung** | | | **4'447.20** |

Firma: AHV 273.15 · VK (546.30 × 1.8 % = 9.8334) 9.85 · ALV 56.70 · FAK (82.4616) 82.45 · BU (46.3847) 46.40 ·
BVG 368.15 = **836.70**.

### G17 · Ohne Rappen – was geprüft wird
| # | Lage | Soll |
|---|---|---|
| a | Absenz Krankheit 15.–31.12.2026, Abrechnung Januar 2027 | keine Zeile (2a F16) |
| b | Krankheit Fr 5.3.–Fr 5.3. und Mo 8.3.–Mi 10.3. (zwei Absenzen) | Wochenende 6./7.3. zählt mit (§1.0.3): 6 Tage, nicht 4 |
| c | Unfall Sa 6.3.2027, Absenz ab Mo 8.3., `event_day` 6.3. | Wartetage 7.3. und 8.3. (7.3. liegt ausserhalb der Spanne – nichts abzuziehen; 8.3.: 20 %), Taggeld ab **9.3.** |
| d | Familienzulage, Ausfall ganz ab 1.2.2027 ohne Lohn | Zulage Februar–Mai; im Juni entfällt sie mit Warnung (§1.7) |
| d2 | Krank ab 15.1.2027, Lohn bis 4.2., danach ohne Lohn (Gegenrechnung 15.12.2026, FamZV 10) | Zulage bis April; im Mai entfällt sie (gezählt ab 15.1.) |
| e | Auszahlung 10 h, Stundenkonto am Vortag +6 h | 422 «Das Stundenkonto am 28.1.2027 beträgt nur 6:00 h.» |
| f | Buchung `payout` mit `vacation_minutes` | 422 (OR 329d) |
| g | Neu-Freigeben Februar nach einer neu bestätigten Quittung | die Quittung steht in der neuen Februar-Abrechnung, nicht noch einmal im März |
| h | Militär im Februar und Krankheit im März | Militär verbraucht nichts; Skala unverändert |

---

## 5 · Was in 2b **nicht** gebaut wird (gehört zu Durchlauf 3 oder wartet auf den ersten Fall)

- **Austritt**: Schlussabrechnung mit der Zeit des laufenden Monats, Ferienentschädigung, Ausgleich der
  Pauschale, Abredeversicherung (Brief), Sperrfristen OR 336c gegen die Absenzen, Verlängerung der
  Probezeit um Krankheit/Unfall (OR 335b Abs. 3 – wirkt nur auf Kündigungsfristen).
- **Lohnausweis**: die Ziffern oben sind Vermerke; Feld für Feld prüft Durchlauf 3.
- **Ferienkürzung** OR 329b (Vorschlag je Dienstjahr) – Durchlauf 3.
- **Mutterschaft** (EO 80 %, 14 Wochen) – Halt bis zum ersten Fall; Vaterschaft/Betreuung nach [Frage 1].
- (Privatanteil Geschäftsauto: gebaut mit Buchhaltung 1a, 22.12.2026.)
- **Rückfall und Spätfolge** eines Unfalls, **Unfall unter 8 h** – Halt.
- **Quellensteuer mit Zeit-Zeilen** in Zahlen (Regel steht: `no_pay` und Taggeld periodisch, Überstunden
  aperiodisch) – Fälle folgen mit der Tarifdatei SG 2027.
- Kurzarbeit, KTG (gibt es nicht), Taggeld anderer Versicherungen, EO an die Person.

---

## 6 · Offene Fragen an den Inhaber (mit Vorschlag)

> **Entschieden 15.12.2026** (Inhaber): Frage 1 «so, wie es richtig ist» → die Leitung entscheidet
> **wie Militär** (Lohn 100 %, EO an die Firma): rechtlich zulässig (mehr als die EO-Mindestleistung
> 80 %), eine Regel für jeden EO-Fall, Entscheid 19 gilt sinngemäss. Mutterschaft bleibt ein Halt bis
> zum ersten Fall. Frage 2: **45 h für alle**.

1. **Vaterschaft und Betreuungsurlaub**: Lohn 100 % wie Militär, die EO (80 %, max. 220 je Tag) an die Firma?
   **Vorschlag: ja** – dieselbe Regel wie Entscheid 19, auf der Abrechnung ändert sich nichts. Die Zeiterfassung
   teilt dazu `eltern` in `mutter` und `vater` (B8). **Mutterschaft** bleibt ein Halt bis zum ersten Fall.
2. **Höchstarbeitszeit der Werkstatt** (B1): Ist der Betrieb als **industrieller Betrieb** dem ArG unterstellt
   (45 h) oder gewerblich (Werkstatt 50 h)? **Vorschlag: 45 h für alle**, wie die Zeiterfassung heute – es ist
   die strengere Lesart; ändert sich das, bekommt `arg_group` die Gruppe `trade` (50 h, Zuschlag ab der
   ersten Stunde).

## 7 · Die wichtigsten Entscheide des Fachexperten [E]

- **Eine** Zählung für alles, was entfällt: Kalendertage der Absenz-Spanne × Grad, Lohn ÷ Kalendertage des
  Monats; Wochenende zwischen zwei gleichen Absenzen zählt mit.
- **Keine Zeile «Lohnfortzahlung Krankheit»** (`sick_pay` entfällt) – innerhalb der Skala läuft der Lohn.
- **Neues Dienstjahr = neues volles Budget**, auch mitten in einer Krankheit; Karenz verbraucht kein Budget.
- **Unfalltag als eigenes Feld** (`event_day`); Taggeld von der Firma ausbezahlt, Tagessatz `round5`,
  Familienzulagen im versicherten Verdienst; Abweichung der Suva als Zeile von Hand `accident_allowance`.
- **Militär: kein Zähler, kein Ausweis** – nur die Aufgabe «EO anmelden».
- **Überzeit zuerst**: eine Auszahlung deckt zuerst die zuschlagspflichtige Überzeit, gedeckelt durch das
  Stundenkonto (was nicht mehr darin steht, ist durch Freizeit ausgeglichen).
- **Pauschale im laufenden Monat**, im Folgemonat zurückgenommen, wenn der Monat ganz ohne Arbeit war; ohne
  genehmigtes Reglement Halt.
- **Familienzulage** im Monat des Beginns der Verhinderung + 3 Monate, danach ohne Lohnanspruch: nicht zahlen, warnen, Nachzahlung von Hand (berichtigt, Gegenrechnung 15.12.2026, FamZV 10).
- **Unbezahlter Urlaub** erzeugt «Lohn entfällt» (sonst bezahlte die Firma den Urlaub).

---

## 8 · Quellen (abgerufen 15.12.2026)

- ESTV, *Wegleitung zum Ausfüllen des Lohnausweises*, gültig ab 1.1.2026 (Rz 14 Taggelder in Ziffer 1, Rz 33/35
  Ziffer 7, Rz 49–60 Spesen und Spesenreglement):
  https://www.estv.admin.ch/dam/de/sd-web/afP1GDFr8gE3/dbst-form-lohna-wegleitung-2026-de.pdf
- WEKA, *Taggeld bei Unfall: Berechnung des Taggelds* (letzter Lohn, 13., Familienzulagen im Jahresverdienst,
  ÷ 365 × 80 %, Kalendertage, ab dem 3. Tag nach dem Unfalltag; Familienzulagen nicht prämienpflichtig):
  https://www.weka.ch/themen/personal/sozialversicherungen/krankheit-unfall/article/taggeld-bei-unfall-berechnung-des-taggelds/
- WEKA, *Unfalltaggeld: Der Unterschied zum Krankentaggeld*:
  https://www.weka.ch/themen/personal/sozialversicherungen/krankheit-unfall/article/unfalltaggeld-der-unterschied-zum-krankentaggeld/
- UVV Art. 22 (versicherter Verdienst, Familienzulagen Abs. 2 lit. b, Höchstbetrag): https://justement.ch/ref/art.+22+cpv.+4+OAINF
- Obergericht Zürich, *Krankheit und Unfall* (Zürcher Skala, Karenz):
  https://www.gerichte-zh.ch/themen/arbeit/waehrend-arbeitsverhaeltnis/arbeitsverhinderung/krankheit-und-unfall
- Gesetze: OR 321c, 324a, 324b, 327a, 327c, 329d, 333; ArG Art. 3, 9, 12, 13; UVG Art. 3, 16, 17; UVV Art. 7, 13,
  22; ATSG Art. 19; EOG Art. 19, 19a; FamZV Art. 10; AHVV Art. 6, 9; DBG Art. 84.
- Werte und Sätze 2027 wie `d2a_soll.md` §3 und Plan §16 (nicht neu abgerufen).
