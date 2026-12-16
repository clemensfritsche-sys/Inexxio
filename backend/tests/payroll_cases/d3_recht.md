# Lohn · Durchlauf 3 · Rechts-Soll «Austritt und Jahresende» (Tor 1)

> Rechtsprüfer, 15.12.2026. Grundlage: `docs/konzept/lohn-bauplan.md` (freigegeben) §8.12, §10, §13,
> §14; gebaut sind Anstellung, Fristen, Probezeit und `exit_kind` (`d1_soll.md` §C, `domain/payroll`
> `probation_end` · `earliest_exit`) und die Vertragsregeln (`assets/ai/arbeitsvertrag.md`). Fall: GmbH
> mit Sitz TG, rund 10 Mitarbeitende, kein GAV, Monatslohn, Verträge nach OR.
>
> **Dieses Soll gilt vor dem Code**: widerspricht der Bau einem Satz hier, ist das ein Befund, keine
> Doku-Korrektur. Die Rechnung (Schlussabrechnung, Lohnausweis, Jahreslisten, Ferienkürzung) steht in
> `d3_soll.md` (Fachexperte Lohn) – hier nur, was sie **von hier** braucht (§0).
>
> Herkunft: **[G]** Gesetz · **[BGer]** Bundesgericht · **[P]** herrschende Praxis/Lehre · **[E]** vom
> Rechtsprüfer entschieden (der Inhaber kann widersprechen, der Bau folgt dem Text hier) · **[?]** offene
> Frage an den Inhaber (§11). Alle Personen und Daten sind Musterfälle.
>
> **Nachtrag 15.12.2026 – Vereinfachung (Entscheide des Inhabers, gilt vor dem Text unten):** Die Kündigung hat keine Form; fehlt das Schreiben (Dokument `staff.notice`), sagt die Vorschau «Zugang der Kündigung beweisen – Schreiben ablegen.». A kommt nur aus der Kündigung, die Anstellung endet dort von selbst – einen Austrittsvertrag (0 h), `exit_kind`, `exit_reason`, R29 und die Aufgaben «Austritt erfassen» · «befristet, nach A gestempelt» gibt es nicht; arbeitet eine befristet Angestellte weiter (OR 334 Abs. 2), berichtigt der Admin die Befristung.

---

## 0 · Was die Rechnung (`d3_soll.md`) von hier bekommt

| Was | Soll | Wo |
|---|---|---|
| **Austrittstag A** | = letzter Tag des Arbeitsverhältnisses, berechnet nach §1–§3 (Kündigung, Probezeit, Frist, Sperrfristen, Endtermin, Sonderfälle). Der Austrittsvertrag (0 h) gilt **ab A + 1** (so hält die Zeiterfassung den Schlussstand am Vortag fest, `timekeeping.ledger`). | §1.4, §2.5 |
| **Lohn bis** | immer bis und mit A – auch bei Krankheit über A hinaus (die Lohnfortzahlung OR 324a endet mit dem Arbeitsverhältnis) [G]. Einzige Leistung nach A: der Lohnnachgenuss beim Tod (§3.4). | §3 |
| **Wann A fest ist** | erst **nach** A: bis dahin kann eine Sperrfrist ihn noch verschieben (§2.4). Der Austrittsvertrag wird darum am Tag nach A oder später erfasst (7-Tage-Regel) [E]. Bis dahin ist A eine Ableitung aus der Kündigung (`staff_facts` `notice`, §1.2) und heisst «angekündigt». | §1.4 |
| **Negative Saldi** | Abzug nur, wenn die Person kündigt oder gerechtfertigt fristlos entlassen wurde, und erst mit der Bestätigung des Admins je Schlussabrechnung (Klausel im Vertrag, Existenzminimum) – sonst nur ein Vorschlag *(Gegenrechnung 15.12.2026)*. | §5.3 |
| **Freistellung** | Lohn läuft bis A wie gearbeitet (inkl. 13.); Ferien und Überstunden gelten nur als bezogen, soweit in der Zeiterfassung so gebucht (§5). Pauschalspesen entfallen in einem Kalendermonat ganz ohne Arbeit (Arbeitsvertrag Nr. 23) – auch in der Freistellung. | §5 |
| **Ferienentschädigung** | Beim Austritt ist der positive Feriensaldo auszuzahlen – das Abgeltungsverbot (OR 329d Abs. 2) endet mit dem Arbeitsverhältnis [G/P]. Ausser er ist in der Freistellung bezogen (§5). | §5 |

---

## 1 · Kündigung erfassen

### 1.1 Grundsätze
- **Die Kündigung ist eine empfangsbedürftige Erklärung: es zählt der Tag des Zugangs** (Z), nicht der
  Tag des Schreibens oder Versands [BGer 113 II 259]. Ein eingeschriebener Brief, der nicht abgeholt wird,
  gilt am Tag als zugegangen, an dem die Abholung nach der Abholungseinladung erstmals möglich und zu
  erwarten war – **nicht** am 7. Tag der Abholfrist (die 7-Tage-Fiktion gilt nur im Prozess)
  [BGer 137 III 208 – Mietrecht, nur sinngemäss; dazu BGE 143 III 15, 140 III 244] *(Gegenrechnung 15.12.2026)*. Persönlich übergeben
  gegen Unterschrift = an diesem Tag.
- **Form**: die Kündigung ist formfrei, ausser der Vertrag verlangt Schriftform (OR 335 Abs. 1) [G]. Der
  Vertrag aus dem Verfassen (`arbeitsvertrag.md` Nr. 25) verlangt keine. Begründet wird sie schriftlich,
  wenn die andere Seite es verlangt (OR 335 Abs. 2) [G]. **[E]:** das ERP verlangt keine Form, aber
  fragt sie ab (Beweis): `letter` (Brief) · `email` · `oral` (mündlich); bei `oral` der Hinweis «Den Zugang
  muss beweisen, wer kündigt – schriftlich bestätigen lassen.»
- **Wer kündigt**: `employee` (die Person) · `company` (die Firma). Dazu ohne Kündigung: `mutual`
  (Aufhebungsvertrag) · `fixed_end` (befristet) · `death` (Tod). Die Werte sind dieselben wie `exit_kind`
  (gebaut, `d1_soll` §C.1) – **eine** Liste.
- **Eine Kündigung ist unwiderruflich**, sobald sie zugegangen ist; zurückgenommen wird sie nur im
  Einverständnis beider [P]. Im ERP: der Admin entfernt die Angabe (`value = null`) mit Grund.

### 1.2 Wo sie steht – eine Personalangabe `notice` (nur Admin)
**[E]** Keine neue Tabelle: die Kündigung ist eine Art im Katalog `domain/staff_facts` (append-only,
Schloss der Person, Admin schreibt = bestätigt; «Berichtigen» und «Entfernen» wie jede Angabe).

| Feld | Regel | Beschreibung am Feld |
|---|---|---|
| `valid_from` | = Tag des Zugangs Z; nicht in der Zukunft | «Tag, an dem die Kündigung zuging (bei Einschreiben: erster möglicher Abholtag), z. B. 15.6.2027.» |
| `by` | `employee` · `company` · `mutual` · `fixed_end` · `death` | «Wie das Arbeitsverhältnis endet.» |
| `immediate` | Bool, Standard false; nur bei `employee` · `company` | «Fristlos aus wichtigem Grund (OR 337).» |
| `form` | `letter` · `email` · `oral`; nur bei `employee` · `company` | «Wie die Kündigung zuging.» |
| `requested_exit` | Datum oder leer | «Termin, den die Kündigung nennt bzw. der vereinbart ist (Aufhebung, Befristung, Todestag); leer = frühester zulässiger.» Pflicht bei `mutual` · `fixed_end` · `death`. |
| `bans_checked` | Bool; **Pflicht true** bei `by = company`, nicht fristlos, nach der Probezeit | «Geprüft: keine Schwangerschaft, kein Betreuungsurlaub, kein Einsatz in einer Hilfsaktion des Bundes (OR 336c Abs. 1 lit. c–d) – das ERP kennt diese Zeiten nicht.» Gespeichert wird **nur** das Häkchen, nie eine Gesundheitsangabe (DSG Art. 5 lit. c Ziff. 2: Gesundheit ist besonders schützenswert). |
| `document` | Dokument oder leer | Das Schreiben als Dokument Art «Kündigung», Pflichtfeld **`staff.notice`** an der Person, Schloss der Person. |

Prüfung: **`notice_problem` ↔ `assert_notice`** (zwei Formen einer Regel). Die Vorschau
(`GET …/pay/notice/preview?…`, schreibt nichts) zeigt den Rechenweg §1.3 Schritt für Schritt, **bevor**
die Firma die Kündigung abschickt – derselbe Satz wie beim Speichern.

**Ist die Kündigung der Firma nichtig (§2.3), wird sie nicht gespeichert** (422, `field = valid_from`):
«Die Kündigung vom 20.10.2027 wäre nichtig: Sperrfrist wegen Krankheit vom 1.10.2027 bis 30.10.2027
(OR 336c). Frühestens am 31.10.2027 neu kündigen.» [E] – eine nichtige Kündigung hat keine Wirkung, es
gibt nichts zu speichern; nie still.

### 1.3 Der Vorschlag des Austrittstags – Schritt für Schritt
Eingaben: die Anstellung (`service_from`, `probation_months` – ohne abgelegten unterschriebenen Vertrag 1 Monat –,
Arbeitstage), die Absenzen der Zeiterfassung (`time_entries`, Art und Tage), die Kinder
(`staff_facts` `child`), `sex`, die Kündigung (§1.2).

1. **Probezeitende P** = `probation_end` (gebaut), **verlängert nach OR 335b Abs. 3** [G] um jede Verhinderung
   wegen Krankheit, Unfall oder Militär/Zivildienst/Zivilschutz, die in die Probezeit fällt:
   - zählt nur eine **ganztägige** Absenz `krank` · `unfall` · `militaer` (Teilarbeitsunfähigkeit verkürzt die
     Probezeit nicht «effektiv») [E/P];
   - gezählt in **Kalendertagen** der Verhinderung (eine Kette, §2.1) [E – Lehre uneinheitlich, Kalendertage
     sind die einfache und für die Person günstigere Lesart];
   - schrittweise: fällt eine Verhinderung in die schon verlängerte Probezeit, verlängert sie weiter.
   - Keine Probezeit (`probation_months = 0`, Übernahme) → P gibt es nicht.
2. **In der Probezeit** (Z ≤ P): A = Z + 7 Kalendertage (fest, OR 335b Abs. 1), an jedem Wochentag,
   auch über P hinaus (OR 335b Abs. 1) [G]. **Sperrfristen gelten in der Probezeit nicht** (OR 336c Abs. 1:
   «nach Ablauf der Probezeit») [G]. Fertig.
3. **Danach**: Frist n Monate nach dem Gesetz, nach dem Dienstjahr **am Tag Z** (1. DJ 1, 2.–9. DJ 2,
   ab 10. DJ 3 – OR 335c Abs. 1, gebaut `legal_notice_months`). Ordentliches Ende **E** = letzter Tag des
   Monats (Monat von Z + n) – OR 335c: «auf das Ende eines Monats» [G].
4. **Fristfenster**: die Frist wird **vom Endtermin rückwärts** gerechnet [BGer 134 III 354 E. 2; 131 III 467]:
   Fristbeginn **B** = erster Tag des Monats (Monat von E − n + 1); die Tage zwischen Z und B gehören nicht
   zur Frist – eine Krankheit dort verschiebt nichts. Länge **L** = E − B + 1 Kalendertage.
5. **Genannter Termin T** (`requested_exit`):
   - T **vor** E → die Kündigung gilt auf E (Umdeutung, keine Nichtigkeit) [P]. Satz: «Die Kündigung auf den
     31.7.2027 ist zu früh – sie gilt auf den 31.8.2027.»
   - T **nach** E → E := T, wenn T ein Monatsende ist, sonst das nächste Monatsende nach T [E]. Das Fenster
     bleibt n Monate lang (B = erster Tag des Monats von E − n + 1): ein späterer Termin verlängert den
     Schutz nicht [E].
6. **Nur bei `by = company`, nicht fristlos**: Sperrfristen nach §2 gegen das Fenster (Restfrist §2.4).
   Bei `by = employee` entfällt der Schritt (OR 336c schützt nur vor der Kündigung durch die Firma) [G].
7. **Vaterschaft** (OR 335c Abs. 3) [G], nur bei `by = company`: hat die Person Anspruch auf den Urlaub des
   anderen Elternteils (OR 329g: Kind mit Geburtsdatum in den letzten 6 Monaten vor E – am Monatsende sauber,
   E = 31.8. → nach dem 28.2. –, `sex` männlich oder schon eine Absenz `vater` seit der Geburt), verlängert sich
   die Frist um die **nicht bezogenen Urlaubstage**: Anspruch = 2 × Arbeitstage je Woche aus dem Vertrag, minus
   die Tage mit Absenz `vater` seit der Geburt. Verlängert wird um diese Zahl **Arbeitstage** (Prüfung
   15.12.2026: so rechnet der Code, `domain/leaving._father`), **ohne** weiteren Endtermin [E – der Wortlaut sagt nur «um
   die Anzahl Tage»; OR 336c Abs. 3 gilt hier nicht. Lehre uneinheitlich, darum ein Hinweis an den Admin].
8. **Ergebnis A** = das Ende nach 6–7; die Vorschau zeigt jeden Schritt mit Datum und Artikel.

### 1.4 Austritt erfassen – danach
- **«Austritt erfassen»** ist eine Aufgabe des Admins (§10), fällig ab **A + 1**: neuer Vertrag 0 h ab
  A + 1 mit `exit_kind` = `notice.by` (Abweichung → 422 «Die Art des Austritts passt nicht zur Kündigung»).
- Weicht `valid_from − 1` vom berechneten A ab, verlangt das ERP `exit_reason` mit Satz («Austritt am
  31.8.2027 statt am 31.7.2027 – Grund?») [E]: der Admin kann klüger sein als die Rechnung (Schwangerschaft
  während der Frist bekannt geworden, Vergleich) – aber nie still.
- Ohne Kündigung (`notice`) gibt es keinen Austritt aus `employee` · `company` [E]; `mutual` · `fixed_end` ·
  `death` brauchen ebenfalls die Angabe `notice` mit `requested_exit` – **ein** Weg für alle fünf Arten.

---

## 2 · Sperrfristen (OR 336c)

### 2.1 Was eine Verhinderung ist (aus der Zeiterfassung)
- **Kette** = **eine eigene Absenz der Zeiterfassung** (eine Wurzel ihrer Ersatzkette), ihre Kalendertage.
  **Jede eigene Absenz ist eine neue Verhinderung mit eigener Sperrfrist** – zwei Absenzen werden nie über
  arbeitsfreie Tage verbunden (KG SG BO.2016.47, BGE 120 II 124) *(Gegenrechnung 15.12.2026)*. Ein Rückfall derselben Krankheit
  wird nicht erkannt; das geht zu Gunsten der Person (die Kündigung ist im Zweifel eher nichtig). Kein neues
  Feld; liegen zwei Ketten höchstens 14 Tage auseinander, warnt die Vorschau («Rückfall derselben Krankheit?»).
- Gruppe **Krankheit/Unfall** (`krank`, `unfall`) – OR 336c Abs. 1 lit. b; **auch Teilarbeitsunfähigkeit**
  (Absenz über einen Teil des Tages) zählt als Tag der Verhinderung [P – Kanton BS, Praxis].
- **Jede neue Kette ist eine neue Verhinderung mit eigener Sperrfrist** [E]. Recht: eine neue, andere
  Krankheit löst eine neue Frist aus, ein Rückfall derselben Krankheit nicht [BGer 120 II 124; P]. Das ERP
  kennt keine Diagnose (und soll keine kennen, DSG) – es zählt darum **für die Person günstig**; die Folge
  einer falschen Annahme ist nur ein späterer Austritt, nie eine nichtige Kündigung.
- Gruppe **Dienst** (`militaer`) – OR 336c Abs. 1 lit. a.
- **Mutterschaft** (`mutter`, erster Tag = Niederkunft) – lit. c.
- **Nicht in der Zeiterfassung** (lit. c Schwangerschaft, cbis–cquinquies verlängerter Mutterschaftsurlaub,
  Betreuungsurlaub, Urlaub des überlebenden Elternteils, lit. d Hilfsaktion): nur das Häkchen `bans_checked`
  (§1.2) und Abweichung mit Grund (§1.4).

### 2.2 Die Sperrtage – je Grund eine Regel

| Grund | Gesperrt sind | Quelle |
|---|---|---|
| Krankheit/Unfall | in einer Kette jeder Tag d mit **(d − erster Tag + 1) ≤ Budget(Dienstjahr am Tag d)**; Budget 1. DJ **30**, 2.–5. DJ **90**, ab 6. DJ **180** Kalendertage. Beginnt während der Kette ein Dienstjahr mit längerem Budget, gilt ab dann das längere, die verstrichenen Tage abgezogen. | OR 336c Abs. 1 lit. b [G]; BGer 133 III 517; Kanton BS (Beispiel: krank ab 25.4.2025, 6. DJ ab 12.7.2025 → gesperrt bis 21.10.2025) |
| Militär, Zivildienst, Zivilschutz | die Diensttage; **dauert der Dienst mehr als 11 Tage** (Kette in Kalendertagen), dazu **28 Tage davor und 28 Tage danach** | OR 336c Abs. 1 lit. a [G] |
| Mutterschaft | vom ersten Tag `mutter` (Niederkunft) bis und mit dem gleichen Wochentag **16 Wochen später** (= Niederkunft + 112 Tage) | OR 336c Abs. 1 lit. c, OR 77 Abs. 1 Ziff. 2 [G] |

Gilt **nur** für eine **ordentliche** Kündigung **der Firma** **nach der Probezeit** [G]. Militär im Voraus:
die 28 Tage davor kennt das ERP nur, wenn das Aufgebot als Absenz (in der Zukunft) erfasst ist –
Hinweis in der Vorschau: «Liegt ein Aufgebot vor? Erst als Absenz erfassen.» [E]

### 2.3 Zugang in einer Sperrfrist → nichtig
Liegt Z auf einem Sperrtag, ist die Kündigung **nichtig** (OR 336c Abs. 2 Satz 1) [G] – auch wenn die Firma
die Krankheit nicht kannte [P]. Sie muss nach dem Ende der Sperrfrist **neu** ausgesprochen werden. Das ERP
weist sie ab (§1.2) und nennt den ersten Tag danach.

### 2.4 Sperrfrist während der laufenden Frist → Unterbruch und Endtermin
OR 336c Abs. 2 Satz 2 und Abs. 3 [G], rechenbar:
1. Von B an zählt das ERP Tag für Tag; ein **Sperrtag zählt nicht**, jeder andere Tag zählt eins.
2. Ist die L-te Zahl erreicht, ist das der Tag **F** (Ende der Restfrist). Ohne Sperrtag im Fenster ist F = E.
3. **A = letzter Tag des Monats von F** (der nächste Endtermin, Abs. 3).
4. Sperrtage **nach F** zählen nicht mehr: in der Verlängerung bis zum Endtermin unterbricht keine neue
   Sperrfrist [BGer 124 III 474].
5. Eine Verhinderung, die **vor B** beginnt und ins Fenster reicht, sperrt nur ihre Tage im Fenster.

Gleichwertig, zum Gegenrechnen: F = E + (Anzahl Sperrtage zwischen B und F).

### 2.5 Kündigung durch die Person
Die Kündigung durch die Person ist von OR 336c **nicht** betroffen [G]: gültig auch während Krankheit oder
Dienst, keine Verlängerung. (OR 336d – Kündigung durch die Person, während ein Vorgesetzter Dienst leistet und
sie ihn vertreten muss – ist im KMU denkbar, aber selten: **nicht gebaut**, §12.)

---

## 3 · Fristlos, Tod, Aufhebung, befristet

| Art | Austrittstag A | Lohn bis | Das System tut | Quelle |
|---|---|---|---|---|
| **Fristlos** (`immediate`, Firma oder Person) | **= Z** (Tag des Zugangs) | A | keine Sperrfrist (OR 336c gilt nur für die ordentliche Kündigung); Hinweis an den Admin: «Fristlos nur aus wichtigem Grund, sofort nach Kenntnis (wenige Arbeitstage). Ist sie ungerechtfertigt, schuldet die Firma den Lohn bis zum ordentlichen Ende und bis zu 6 Monatslöhne Entschädigung (OR 337c).» Bei fristlosem Austritt der Person ohne Grund: Hinweis OR 337d (¼ Monatslohn). Die Rechnung macht daraus **nichts von selbst**. | OR 337, 337c, 337d [G] |
| **Tod** (`death`) | **= Todestag** | A | Das Arbeitsverhältnis erlischt (OR 338 Abs. 1). **Lohnnachgenuss** (OR 338 Abs. 2): ein weiterer Monatslohn, **nach 5 Dienstjahren** (`service_from`) zwei, gerechnet vom Todestag – nur wenn die Person Ehegatte, eingetragene Partnerschaft oder minderjährige Kinder hinterlässt, sonst andere Personen, gegenüber denen sie eine Unterstützungspflicht erfüllt hat. **Er fällt nicht in den Nachlass** und geht an diese Personen, nicht an die Erben [P]. Das ERP fragt: «Hinterlässt die Person Anspruchsberechtigte? Wer, mit welchem Konto?» – gebaut als Aufgabe mit dem Betrag nach dieser Regel, **ausbezahlt ausserhalb von pain.001** [?] Frage 2. Keine Mail an das Konto der verstorbenen Person; Abmeldungen wie beim Austritt. | OR 338 [G] |
| **Aufhebungsvertrag** (`mutual`) | **= vereinbarter Tag** (`requested_exit`) | A | Keine Frist, keine Sperrfrist. Gültig nur, wenn er schriftlich und **nicht einseitig** ist: der Verzicht der Person auf zwingende Ansprüche (Sperrfrist, Lohn) braucht ein Entgegenkommen der Firma (echter Vergleich) [BGE 118 II 58, OR 341 – kein einseitiger Verzicht] *(Gegenrechnung 15.12.2026)*. Pflicht: das Papier als Dokument Art «Aufhebungsvertrag» (Feld `staff.notice`), **von Hand unterschrieben abgelegt** (Beweis, OR 341 Abs. 1) [E]. Hinweis: «Die Arbeitslosenversicherung kann Einstelltage verhängen.» | OR 335, 341 [G] |
| **Befristet** (`fixed_end`) | **= vereinbartes Ende** | A | Endet ohne Kündigung (OR 334 Abs. 1), **Sperrfristen verlängern es nicht**. Läuft die Arbeit stillschweigend weiter, wird es unbefristet (OR 334 Abs. 2) → das ERP warnt, wenn nach A Stempel stehen. Heute verfasst das ERP **keine** befristeten Verträge (`arbeitsvertrag.md` «nie»); `fixed_end` gilt für einen von Hand gezeichneten Vertrag. Kettenverträge ohne sachlichen Grund gelten als unbefristet [P] – nur ein Hinweis. | OR 334 [G] |

---

## 4 · Missbräuchliche Kündigung – nur ein Hinweis

Das ERP **prüft keine Missbräuchlichkeit** (OR 336) – sie hängt am Motiv, das kein System kennt [E]. Bei
`by = company` zeigt die Vorschau einmal:
«Eine Kündigung ist missbräuchlich, wenn sie wegen einer persönlichen Eigenschaft, der Ausübung eines Rechts,
eines Dienstes, einer Gewerkschaftszugehörigkeit oder nach Treu und Glauben geltend gemachter Ansprüche
ausgesprochen wird (OR 336). Auf Verlangen ist sie schriftlich zu begründen (OR 335 Abs. 2). Die Person kann
bis zum Ende der Frist schriftlich Einsprache erheben und innert 180 Tagen nach dem Austritt klagen; die
Entschädigung beträgt bis 6 Monatslöhne (OR 336a, 336b). Im Zweifel Rechtsberatung.»
Massenentlassung (OR 335d) ist bei rund 10 Mitarbeitenden nicht möglich (Schwelle: Betrieb mit mehr als
20) – kein Hinweis.

---

## 5 · Freistellung

### 5.1 Recht
- Die Firma darf die Person für die Frist freistellen; **der Lohn läuft weiter** wie gearbeitet, mit 13. und
  Zulagen (OR 324 Abs. 1, Annahmeverzug) [G]. Was die Person in dieser Zeit anderswo verdient, darf
  angerechnet werden (OR 324 Abs. 2) [G].
- **Ferien gelten als bezogen, soweit der Bezug in der Freistellung zumutbar ist**: massgebend ist das
  Verhältnis von Freistellungsdauer zu offenen Ferientagen im Einzelfall; die Stellensuche hat Vorrang
  [BGer 128 III 271 E. 4]. Überstunden nie ohne Einverständnis (OR 321c Abs. 2, BGE 123 III 84) *(Gegenrechnung 15.12.2026)*.
- Krankheit in der Freistellung: Ferien in dieser Zeit sind keine Ferien (die Zeiterfassung gibt sie schon
  heute zurück: «krank in den Ferien»).

### 5.2 Im ERP (nichts Neues gebaut) [E]
- Freistellung = Absenzen der Zeiterfassung, die der Admin **im Voraus** erfasst:
  - so viele Tage **«Ferien»**, wie der Admin als zumutbar entscheidet;
  - Überstunden-Ausgleich: eine **Buchung** (Admin, Art «Korrektur», minus die Stunden, Grund «Ausgleich in
    der Freistellung») und dafür die Tage als «Bezahlte Absenz»;
  - alle übrigen Tage **«Bezahlte Absenz»**.
- Die Vorschau der Freistellung gibt einen Hinweis **nur für Ferien** [E]: als bezogen gelten sie höchstens zu
  einem Anteil von ¼–⅓ der Freistellung, im Einzelfall (BGE 128 III 271). **Überstunden gelten nie als bezogen**
  ohne Einverständnis der Person (OR 321c Abs. 2, BGE 123 III 84) *(Gegenrechnung 15.12.2026)*. Der Admin entscheidet.
- Das **Freistellungsschreiben** ist ein gewöhnliches Dokument (Art «Freistellung», Feld `staff.notice`);
  es muss sagen, dass Ferien und Überstunden mit der Freistellung als bezogen gelten und Zwischenverdienst
  anzurechnen ist – sonst gilt im Streit nichts als bezogen [P].

### 5.3 Negative Saldi am Ende
- **Zu viel bezogene Ferien**: nach überwiegender Lehre und Praxis **nicht zurückzufordern**, insbesondere
  nicht nach einer Kündigung der Firma, bei Betriebsferien oder von der Firma angeordnetem Bezug; zulässig
  nur bei Missbrauch oder einer schriftlichen Rückzahlungsklausel [P – Swissmem, law.ch]. Der Vertrag aus
  dem Verfassen hat **keine** solche Klausel (die KI darf keine schreiben).
- **Minusstunden**: abziehbar nur, wenn die Person sie selbst zu verantworten hat und hätte ausgleichen
  können; nie, wenn die Firma keine Arbeit hatte, freigestellt hat oder selbst kündigte und kein Ausgleich
  mehr möglich war (OR 324) [P].
- **Gilt (Inhaber-Entscheid 1, Gegenrechnung 15.12.2026)**: abgezogen wird nur, wenn die Person kündigt
  (`by = employee`) oder nach einer gerechtfertigten fristlosen Entlassung (`company`, fristlos); die
  Vertragsvorlage trägt dafür die Klausel (`arbeitsvertrag.md` Ziffer 15) – auch für die Kürzung nach
  Kalenderjahr. Weil ältere Verträge die Klausel nicht haben und der pfändbare Teil (OR 323b Abs. 2) nicht
  rechenbar ist, **schlägt die Vorschau den Abzug nur vor**; gerechnet wird er erst, wenn der Admin je
  Schlussabrechnung bestätigt: «Der Vertrag enthält die Klausel, der Betrag lässt das Existenzminimum.»
  Ohne Bestätigung kein Abzug (H3b); ein negativer Auszahlungsbetrag hält an.

---

## 6 · Abredeversicherung UVG

### 6.1 Recht
- Die Nichtberufsunfall-Versicherung (nur wer ≥ 8 h je Woche arbeitet) **endet mit dem 31. Tag nach dem Tag,
  an dem der Anspruch auf mindestens den halben Lohn aufhört** (UVG Art. 3 Abs. 2) [G].
- Durch **Abrede** (Abredeversicherung) lässt sie sich **bis 6 Monate** verlängern (UVG Art. 3 Abs. 3) [G];
  abgeschlossen **und bezahlt vor dem Ende der Nachdeckung**, sonst nicht mehr möglich (Suva).
- **Die Firma muss die Person informieren** (UVV Art. 72 Abs. 2, seit 1.1.2017: der Versicherer informiert die
  Firma, die Firma die Person) [G]. Unterbleibt es, kann die Deckung aus Vertrauensschutz trotzdem bejaht
  werden – das Risiko trägt dann der Versicherer bzw. die Firma im Regress [P].

### 6.2 Im ERP
- **Papier «Abredeversicherung»** (A4, `a4.Doc`, Art «Abredeversicherung», Pflichtfeld **`staff.uvg`** an der
  Person, Schloss der Person) – entsteht ohne KI aus fester Vorlage [E]; keine Unterschrift nötig.
- Nur für Personen mit NBU (Vertrag ≥ 8 h je Woche am Austritt; sonst keine Aufgabe).
- **Aufgabe** «Abredeversicherung» ab der Kündigung (`notice`), fällig **spätestens A**; erledigt, wenn das
  Papier abgelegt ist. Hinaus geht es wie jedes Papier aus der Eingabe an der Person (Senden U20) oder
  wird übergeben.
- Tag **N** «Nachdeckung endet» = der 31. Tag nach dem letzten Tag mit mindestens halbem Lohn – A + 31, wenn der
  Lohn bis A läuft. Ist er vorher unter die Hälfte gefallen (Krankheit über das Budget, unbezahlter Urlaub; ein
  Taggeld zählt als Lohn), rechnet das ERP den Tag aus der Schlussabrechnung und warnt «Lohnanspruch endete vor
  dem Austritt …» (H4: ab 26.6. → N = 26.7.) *(Gegenrechnung 15.12.2026)*.

### 6.3 Wortlaut – Eckpunkte (fest, ohne Betrag)
1. Titel «Ihre Unfallversicherung nach dem Austritt»; Person, Firma, Suva als Versicherer.
2. «Ihr Arbeitsverhältnis endet am {A}. Gegen Unfälle in der Freizeit (Nichtberufsunfälle) sind Sie noch bis
   und mit {N} versichert.»
3. «Mit einer Abredeversicherung der Suva verlängern Sie diesen Schutz um einen bis höchstens sechs Monate.
   Sie muss **bis {N} abgeschlossen und bezahlt** sein; danach ist es nicht mehr möglich.»
4. «Abschliessen: online bei der Suva (suva.ch/abredeversicherung). Die Prämie legt die Suva fest.» – **kein
   Betrag im Papier** [E]: er ändert sich (heute CHF 65 je Monat, Suva) und gehört der Suva.
5. «Sie brauchen keine Abredeversicherung, wenn Sie gleich danach mindestens 8 Stunden je Woche bei einer
   neuen Arbeitgeberin arbeiten oder Arbeitslosenentschädigung beziehen – dann sind Sie dort versichert.»
6. «Ohne Erwerb sind Unfälle sonst über Ihre Krankenkasse versichert (mit Franchise und Selbstbehalt);
   melden Sie dort die Unfalldeckung wieder an.»
7. «Eine Krankentaggeld-Versicherung hat die Firma nicht; es gibt darum kein Übertrittsrecht.» (Entscheid 6)
8. Datum, Firma; keine Unterschrift; Fussnote UVG Art. 3, UVV Art. 72.

---

## 7 · Arbeitszeugnis (OR 330a)

### 7.1 Recht
- Die Person kann **jederzeit** ein **Vollzeugnis** verlangen: Art und Dauer, Leistungen und Verhalten
  (OR 330a Abs. 1) – während des Arbeitsverhältnisses als **Zwischenzeugnis**, danach als Schlusszeugnis [G].
- Auf **besonderes Verlangen** nur eine **Arbeitsbestätigung**: Art und Dauer, sonst nichts (Abs. 2) [G].
- **Wahr und wohlwollend**; das Wohlwollen findet seine Grenze an der Wahrheit [BGer 136 III 510 E. 4.1].
  Klar, vollständig, **keine Codes** (verschlüsselte Formulierungen sind unwahr) [P].
- **Krankheit** nur, wenn sie Leistung oder Verhalten erheblich beeinflusst hat oder im Verhältnis zur Dauer
  erheblich war bzw. ein sachlicher Grund zur Beendigung war [BGer 136 III 510]. Der Anspruch verjährt nach
  10 Jahren (OR 127) [P].

### 7.2 Im ERP – wie der Arbeitsvertrag [E]
- Verfasst im **gewöhnlichen Dokument-Entwurf** (`compose`, Art `reference`), Regeln in
  `assets/ai/arbeitszeugnis.md` (§7.3). Drei Sorten an einem Feld: `full` (Vollzeugnis) · `interim`
  (Zwischenzeugnis) · `confirmation` (Arbeitsbestätigung).
- **Fakten** (Vorgabe ins Verfassen, nur diese): Name, Vorname, Geburtsdatum; Gesellschaft; `service_from`
  (bei Übernahme: «bei HS Steiner seit …, ab 1.1.2027 bei …»); A (Schlusszeugnis); je Vertrag Funktion und
  Pensum mit Zeitraum. **Nicht** in den Fakten: Lohn, Absenzen, Krankheit, Unfall, `exit_reason`,
  `notice.by` (siehe Regel 9), Personalangaben.
- Aufgaben und Beurteilung **gibt der Admin im Gespräch ein**; die KI fragt nach, was fehlt.
- Pflichtfeld **`staff.reference`** an der Person, Schloss der Person. **Datum des Schlusszeugnisses = A**,
  auch wenn später ausgestellt [P].
- **Unterschrieben** von einer zeichnungsberechtigten Person der Firma; erledigt ist die Aufgabe, wenn das
  unterschriebene Zeugnis abgelegt ist und die Person es im Konto sieht [?] Frage 3 (Hand oder ERP).
- **Aufgabe** «Arbeitszeugnis» ab der Kündigung (`notice`), fällig A; ein Zwischenzeugnis entsteht nur auf
  Verlangen (keine Aufgabe von selbst).

### 7.3 Vorschlag: Inhalt von `assets/ai/arbeitszeugnis.md`
(Text für die Bauleitung – die Datei schreibt der Bau.)

```markdown
# Arbeitszeugnis verfassen

Du verfasst ein **Arbeitszeugnis** nach Art. 330a OR. Die Fakten stehen unten unter «Die Fakten»; ein
Datum, eine Funktion, ein Pensum kommt **nur** von dort. Aufgaben und Beurteilung kommen **nur** aus dem
Gespräch mit der Person, für die du arbeitest. Fehlt etwas für ein Vollzeugnis (Aufgaben, Beurteilung von
Leistung oder Verhalten), schreibst du kein Zeugnis, sondern fragst im Feld reply danach.

Sorte (Feld «Sorte»): Vollzeugnis · Zwischenzeugnis · Arbeitsbestätigung.

## Aufbau
1. Titel: «Arbeitszeugnis» · «Zwischenzeugnis» · «Arbeitsbestätigung».
2. Person: «Frau/Herr {vorname} {name}, geboren am {geburtsdatum}, war vom {eintritt} bis {austritt} bei der
   {firma} als {funktion} mit einem Pensum von {pensum} % angestellt.» Zwischenzeugnis: «… ist seit dem
   {eintritt} … angestellt.» Bei Übernahme: «… seit dem {service_from} bei HS Steiner, ab dem 1.1.2027 bei
   der {firma} (Übernahme nach Art. 333 OR).» Mehrere Funktionen: je mit Zeitraum.
3. Aufgaben: als kurze Liste, in der Reihenfolge ihrer Bedeutung, so wie im Gespräch genannt.
4. Nur Vollzeugnis und Zwischenzeugnis: Leistung (Fachwissen, Qualität, Arbeitsweise, Einsatz), dann
   Verhalten (gegenüber Vorgesetzten, Kolleginnen und Kollegen, Kundschaft).
5. Schluss: Schlusszeugnis «Wir danken {ihr/ihm} … und wünschen … alles Gute.»; Zwischenzeugnis: Anlass nur,
   wenn die Person ihn nennen will («auf ihren Wunsch»).
6. Ort, Datum ({austritt} beim Schlusszeugnis, sonst heute), Unterschriftsblock der Firma.

Arbeitsbestätigung: nur Punkte 1, 2 und 6 – keine Aufgabenbeurteilung, keine Leistung, kein Verhalten,
kein Dank, kein Austrittsgrund.

## Regeln
1. **Wahr.** Jede Aussage muss aus dem Gespräch belegt sein. Erfinde nichts, steigere nichts.
2. **Wohlwollend**, aber nie unwahr: eine Schwäche, die der Admin nennt und die für das Gesamtbild wichtig
   ist, sagst du sachlich und ohne Abwertung; unwichtige lässt du weg.
3. **Klar, keine Codes.** Keine verschlüsselten Wendungen («stets bemüht», «im Rahmen ihrer Fähigkeiten»,
   «trug zur Verbesserung des Betriebsklimas bei», «gesellig»). Keine Notenskala, keine Superlativ-Ketten.
   Schreibe so, dass eine Leserin ohne Zeugniscode genau versteht, was gemeint ist.
4. **Vollständig**: nichts Wesentliches weglassen, das ein neuer Arbeitgeber erwartet (Hauptaufgaben,
   Leistung, Verhalten). Auffälliges Schweigen ist auch ein Code.
5. **Nie** erwähnen: Krankheit, Unfall, Schwangerschaft, Mutter-/Vaterschaft, Militär- oder Zivildienst,
   Absenzen, Gewerkschaft, Religion, Herkunft, Privatleben, Lohn, Kündigungsfristen, Streit, Freistellung.
   **Ausnahme** nur, wenn der Admin es ausdrücklich verlangt, weil eine lange Arbeitsunfähigkeit im
   Verhältnis zur Dauer erheblich war (BGE 136 III 510) – dann ein neutraler Satz ohne Diagnose
   («war vom … bis … an der Arbeit verhindert»), und du weist im Feld reply darauf hin.
6. **Nie** einen Grund für das Ende nennen, ausser der Admin sagt, dass die Person es wünscht («verlässt uns
   auf eigenen Wunsch»). Den freiwilligen Grund `exit_reason` kennst du nicht und erfragst ihn nicht.
7. **Nie** eine Empfehlung, Wiedereinstellung oder Bedauern schreiben, die der Admin nicht ausdrücklich
   will – und nie weglassen, wenn er sie will.
8. Gleiche Form und gleiches Geschlecht im ganzen Text («Frau»/«Herr» nach der Anrede der Person, ohne
   Angabe Vorname und Name ohne Anrede).
9. Zahlen (Daten, Pensum) nur aus den Fakten, nicht runden, nicht «anpassen».
10. **Nie eine Person als Unterzeichner einsetzen** – nur Partei, Firma, Funktion ergänzen; wer zeichnet,
    kommt aus der Liste der Blöcke.
11. Eine Seite, höchstens zwei. Ich-Form der Firma («wir»).
```

---

## 8 · Rückgabe (OR 339a)

- Mit dem Ende gibt jede Seite zurück, was ihr die andere für die Dauer überlassen hat (Werkzeug, Fahrzeug,
  Schlüssel, Unterlagen, Kundendaten) [G]; die Person darf nichts zurückbehalten, was für den Betrieb nötig
  ist [P].
- **Im ERP nichts Neues** [E]: eine **Aufgabe «Rückgabe»** (Admin) ab der Kündigung (`notice`), fällig A; sie
  nennt die **Instanzen, deren Ort die Person ist** (`instance_units.place_object_id` = ihre Nummer, über
  `services/places`, auch in der Halter-Kette). **Erledigt ist abgeleitet**: die Person hält nichts mehr
  (zurückgegeben heisst: Ort neu gesetzt – über «Bewegen» oder den Ort). Schlüssel und Ähnliches ohne
  Artikel erscheinen nicht; wer sie erfasst haben will, legt sie als Artikel an (Hilfsmittel sind Ware, B51).
- Die Aufgabe trägt keinen Satz und keinen Betrag; ein Verrechnen eines Schadens mit dem Lohn ist eine Zeile
  von Hand (OR 323b Abs. 2 beachten), nie von selbst.

---

## 9 · Aufbewahrung und Datenschutz

### 9.1 Fristen

| Daten | Frist | Quelle |
|---|---|---|
| Lohnabrechnungen (`wage_slips` + Papier), Zahlungsdateien, Lohnausweis, QST-Abrechnung, Zeilen von Hand, Spesenbelege | **10 Jahre** ab Ende des Geschäftsjahres (Buchungsbelege) | OR 958f Abs. 1 [G] |
| Unterlagen für die AHV-Arbeitgeberkontrolle (Lohnbescheinigung, Personalangaben AHV) | in den 10 Jahren enthalten; Beiträge verjähren nach 5 Jahren | OR 958f, AHVG Art. 16 [G] |
| Zeiterfassung | mind. 5 Jahre nach Ablauf ihrer Gültigkeit | ArGV 1 Art. 73 Abs. 2 [G] |
| Arbeitsvertrag, Zeugnis, Kündigung, Personalangaben | bis Ablauf der Ansprüche: Lohn 5 Jahre (OR 128 Ziff. 3), Zeugnis 10 Jahre (OR 127) → **10 Jahre nach A** | [G/P – EDÖB nimmt 10 Jahre für das Personaldossier an] |
| Arztzeugnisse, Nachweise (`time.proof`) | so kurz wie möglich: bis zum Ende allfälliger Ansprüche, **5 Jahre nach A** [E] | DSG Art. 6 Abs. 3–4 (Verhältnismässigkeit, Löschung), OR 328b [G] |
| Bewerbungsunterlagen eingestellter Personen | nach der Probezeit nur, was für das Arbeitsverhältnis nötig ist; abgelehnte: sofort vernichten | OR 328b, DSG Art. 6 [G/P – EDÖB] |

**[E] In Durchlauf 3 wird nichts gelöscht oder geschwärzt.** Die Fristen sind die Regel für einen späteren
Durchlauf «Fristen abgelaufen» (Aufgabe für den Admin mit den betroffenen Dokumenten, frühestens 2032 für
Nachweise). Grund: die erste Frist läuft frühestens 5 Jahre nach dem ersten Austritt ab.

### 9.2 Was nach dem Austritt sichtbar bleibt – das Schloss
- **Nichts ändert sich am Schloss**: Lohn, Personalangaben, Lohn-Dokumente (`pay.*`, `staff.*`) sehen weiter
  **nur die Person und der Admin** (`pay.see` = SELF, `pay.admin`) [G – OR 328b, DSG]. Kein Personal sieht sie,
  auch nicht nach dem Austritt; die KI liest wie die Person, für die sie arbeitet, `reader` nichts.
- Was **jedes Personal** sieht, bleibt: Name, Kommunikation, Verlauf ohne private Ereignisse – wie bei jeder
  Person (Personen werden nicht deaktiviert).
- Kündigung, Freistellung, Aufhebungsvertrag, Zeugnis, Abredeversicherung: Dokumente mit Schloss der Person
  (§1.2, §5.2, §6.2, §7.2).
- `exit_reason` bleibt geheime Spalte (Log «[geheim]»).

### 9.3 Schwärzen (`log.redact`)
- **Nie während der Aufbewahrung**: das Log ist Teil der Buchungsnachweise; eine Schwärzung vor Ablauf der
  10 Jahre bei Lohnzeilen wäre eine Verletzung von OR 958f [E].
- Lohnbeträge stehen ohnehin nie im Log (geheime Spalten, keine Beträge in `documents.facts`) – es gibt
  nichts zu schwärzen, was nicht schon «[geheim]» ist.
- Verlangt eine ausgetretene Person Löschung (DSG Art. 32 Abs. 2 lit. c), gilt: was eine Aufbewahrungspflicht
  hat, bleibt (DSG Art. 6 Abs. 4, Art. 31 Abs. 1 rechtfertigt) – sonst nach Ablauf schwärzen. Gebaut wird
  das in Durchlauf 3 **nicht**.

### 9.4 Das Konto der ausgetretenen Person
- **Die Rolle wird `user`** (`policy.STAFF_ROLES` gibt sonst weiter Zugang zum ERP, zu Kundendaten und zu
  MCP). [E] Kein automatischer Wechsel: eine **Aufgabe «Zugang beenden»** für den Admin, fällig A + 1, solange
  die Person nach A noch eine Personal-Rolle hat. Mit der Rolle fallen die Verbindungen mit Claude von selbst
  (nur Personal); ihre Passkeys bleiben (Konto).
- **Das Konto bleibt** und zeigt ihr weiter Lohnabrechnungen, Lohnausweise, Arbeitsvertrag, Zeugnis und
  Abredeversicherung – `pay.see` ist SELF und **unabhängig von der Rolle** (Entscheid 20: elektronisch im
  Konto; sie muss den Lohnausweis des Austrittsjahrs im Folgejahr noch bekommen) [E].
  **Wächter**: eine Person mit Rolle `user` und Austritt sieht über `GET /auth/me/pay` ihre Papiere und kann
  sie öffnen; ein `user` ohne Anstellung sieht nichts.
- Ihre Meldungen (`POST /auth/me/staff-facts`) nimmt das Konto nach A nicht mehr an, **ausser** `iban`
  (Nachzahlungen) und die Anschrift (Lohnausweis, Steuer) [E].
- Auf Wunsch kann sie ihre Unterlagen als Datei holen; das Recht auf Herausgabe (DSG Art. 28) erfüllt der
  Download der Papiere im Konto.

---

## 10 · Fälle auf den Tag genau

Gemeinsam: Firma TG, Monatsende als Endtermin, 5 Arbeitstage (Mo–Fr). DJ = Dienstjahr am Tag Z
(`service_year`). «Sperr» = Sperrtage nach §2.2. Jeder Fall ist ein Soll für `earliest_exit` (erweitert) und
für `notice_problem`.

| # | Lage | Eingaben | Rechenweg | Ergebnis |
|---|---|---|---|---|
| **R1** | Kündigung in der Probezeit | Eintritt 1.3.2027, Probezeit 3 Mt (P = 31.5.2027), Frist leer (7 T); Firma, Zugang Do 20.5.2027 | Z ≤ P → Z + 7 | **A = 27.5.2027** |
| **R2** | Probezeit verlängert | wie R1; krank Mo 10.5.–Fr 14.5.2027 (5 Kalendertage); Firma, Zugang Do 3.6.2027 | P = 31.5. + 5 = 5.6.2027; Z ≤ P → Z + 7; keine Sperrfrist in der Probezeit | **A = 10.6.2027** (ohne Verlängerung wäre es 31.7.2027) |
| **R3** | Krank am Zugang, in der Probezeit | wie R2, dazu krank Di 1.6.–Fr 4.6.2027 | P = 5.6. + 4 = 9.6.2027; Z = 3.6. ≤ P; gültig trotz Krankheit | **A = 10.6.2027**, gültig |
| **R4** | 1. Dienstjahr | Eintritt 1.3.2027, Probezeit 1 Mt; Firma, Zugang Mo 14.6.2027 | 1. DJ → 1 Mt → E = 31.7.; Fenster 1.7.–31.7., keine Sperrtage | **A = 31.7.2027** |
| **R5** | 2. Dienstjahr | `service_from` 1.3.2027; Firma, Zugang Mo 10.4.2028 | 2. DJ (ab 1.3.2028) → 2 Mt → E = 30.6.2028 | **A = 30.6.2028** |
| **R6** | 10. Dienstjahr | Übernahme, `service_from` 1.9.2017 (10. DJ 1.9.2026–31.8.2027); Person, Zugang Mo 15.2.2027 | 3 Mt → E = 31.5.2027 | **A = 31.5.2027** |
| **R7** | Grenze 9./10. DJ (Zugang zählt) | `service_from` 1.9.2018; Firma, Zugang (a) Di 31.8.2027 · (b) Mi 1.9.2027 | (a) 9. DJ → 2 Mt; (b) 10. DJ → 3 Mt | **(a) A = 31.10.2027 · (b) A = 31.12.2027** |
| **R8** | Kündigung während Krankheit – nichtig | `service_from` 1.3.2027, Probezeit 1 Mt; krank Fr 1.10.–Mo 15.11.2027; Firma, Zugang Mi 20.10.2027 | 1. DJ → Budget 30 → Sperr 1.10.–30.10.2027; Z ist Sperrtag | **422 nichtig**: «… frühestens am 31.10.2027 neu kündigen.» |
| **R9** | Neu ausgesprochen, noch krank | wie R8, Zugang Di 2.11.2027 | Sperrfrist vorbei (Tag 33 > 30); 1 Mt → E = 31.12.; Fenster 1.12.–31.12., Krankheit bis 15.11. ausserhalb | **A = 31.12.2027**, gültig |
| **R10** | Teilarbeitsunfähigkeit | wie R8, aber vom 1.10. an nur halbtags krank | zählt wie ganz (§2.1) | **422 nichtig**, wie R8 |
| **R11** | Krankheit während laufender Frist | Übernahme `service_from` 1.5.2022 (5. DJ); Firma, Zugang Do 25.2.2027; krank Mo 19.4.–Mi 28.4.2027 | 2 Mt → E = 30.4., B = 1.3., L = 61; Budget 90 → Sperr 19.4.–28.4. (10); gezählt 1.3.–18.4. = 49, Rest 12 ab 29.4. → F = 10.5.2027; Endtermin | **A = 31.5.2027** |
| **R12** | Krankheit vor dem Fenster, reicht hinein | wie R11, aber krank Fr 26.2.–Fr 12.3.2027 (Zugang 25.2. gesund) | Sperrtage im Fenster 1.3.–12.3. (12) → F = 30.4. + 12 = 12.5.2027 | **A = 31.5.2027** |
| **R13** | Neue Krankheit in der Verlängerung zählt nicht | wie R11, dazu krank Mo 17.5.–Fr 21.5.2027 | F = 10.5. erreicht; 17.5. liegt nach F (BGer 124 III 474) | **A = 31.5.2027** (unverändert) |
| **R14** | Dienstjahrwechsel in der Krankheit | `service_from` 1.3.2027; Firma, Zugang Mo 20.12.2027; krank Sa 15.1.–Fr 31.3.2028 | 1. DJ → 1 Mt → E = 31.1.2028, B = 1.1., L = 31; Sperr: Tag 1–30 = 15.1.–13.2. (Budget 30); 14.2.–29.2. Tag 31–46 > 30 → nicht gesperrt; ab 1.3. 2. DJ Budget 90 → 1.3.–31.3. gesperrt (Tag 47–77). Gezählt: 1.1.–14.1. = 14, 14.2.–29.2. = 16 (= 30), 1.4. = 31 → F = 1.4.2028 | **A = 30.4.2028** |
| **R15** | Kündigung durch die Person während Krankheit | wie R8, aber die **Person** kündigt, Zugang Mi 20.10.2027 | OR 336c gilt nicht; 1 Mt → E = 30.11. | **A = 30.11.2027**, gültig, keine Verlängerung |
| **R16** | Militär – Zugang im Schutz | Übernahme `service_from` 1.5.2022 (6. DJ ab 1.5.2027); Dienst Mo 6.9.–Fr 24.9.2027 (19 Tage > 11); Firma, Zugang Mo 16.8.2027 | Sperr 9.8.–22.10.2027 (28 Tage davor, Dienst, 28 danach) | **422 nichtig**: frühestens am 23.10.2027 |
| **R17** | Militär – während der Frist | wie R16, Zugang Fr 30.7.2027 | 6. DJ → 2 Mt → E = 30.9., B = 1.8., L = 61; gezählt 1.8.–8.8. = 8; Sperr 9.8.–22.10.; Rest 53 ab 23.10. → F = 14.12.2027 | **A = 31.12.2027** |
| **R18** | Kurzer Dienst (≤ 11 Tage) | wie R17, Dienst nur Mo 13.9.–Mi 15.9.2027 | nur die 3 Diensttage gesperrt → F = 30.9. + 3 = 3.10.2027 | **A = 31.10.2027** |
| **R19** | Mutterschaft | Mitarbeiterin, Absenz `mutter` ab Mo 14.6.2027 (Niederkunft); Firma, Zugang (a) Fr 1.10.2027 · (b) Di 5.10.2027 | Sperr 14.6.–Mo 4.10.2027 (16 Wochen) | **(a) 422 nichtig · (b) gültig**, Frist ab dort; Lohn: Mutterschaft hält an (Bauplan §5.2) |
| **R20** | Vaterschaft (OR 335c Abs. 3) | `service_from` 1.3.2027, Probezeit 1 Mt; Kind geboren So 2.5.2027, Vater, 0 Tage `vater` bezogen; Firma, Zugang Do 10.6.2027 | 1 Mt → E = 31.7.; nicht bezogen 2 × 5 = 10 → + 10 **Arbeitstage** (2.–13.8.), kein Endtermin *(Gegenrechnung 15.12.2026)* | **A = 13.8.2027** (Hinweis an den Admin) |
| **R21** | Zu früher Termin | `service_from` 1.3.2025 (3. DJ); Person, Zugang So 20.6.2027 «per 31.7.2027» | 2 Mt → frühestens 31.8. → Umdeutung | **A = 31.8.2027**, Satz «… gilt auf den 31.8.2027» |
| **R22** | Späterer Termin | wie R21, «per 31.12.2027» | später als E → gilt | **A = 31.12.2027** |
| **R23** | Befristet | von Hand gezeichneter Vertrag bis 30.9.2027; krank ab Mi 15.9. bis 20.10.2027 | endet ohne Kündigung, keine Sperrfrist | **A = 30.9.2027**; Lohn und Lohnfortzahlung bis 30.9. |
| **R24** | Tod nach mehr als 5 DJ | Übernahme `service_from` 1.6.2015; gestorben Fr 12.3.2027; Ehemann lebt | erlischt am Todestag; Lohnnachgenuss 2 Monate ab Todestag | **A = 12.3.2027**; Lohn bis 12.3.; Lohnnachgenuss = 2 Monatslöhne an den Ehemann (Aufgabe, §3) |
| **R25** | Tod im 1. DJ | `service_from` 1.3.2027; gestorben Fr 10.9.2027; hinterlässt minderjährige Tochter | 1 Monat | **A = 10.9.2027**; Lohnnachgenuss = 1 Monatslohn an die Tochter (gesetzliche Vertretung) |
| **R26** | Tod, ohne Anspruchsberechtigte | wie R25, ledig, keine Kinder, niemand unterstützt | kein Lohnnachgenuss | **A = 10.9.2027**; kein Nachgenuss; Restlohn an den Nachlass |
| **R27** | Fristlos durch die Firma | `service_from` 1.3.2025; Firma, fristlos, Zugang Mo 14.6.2027; die Person ist krank | keine Sperrfrist für die fristlose | **A = 14.6.2027**; Hinweis OR 337c |
| **R28** | Aufhebungsvertrag während Krankheit | unterzeichnet Di 10.8.2027, Ende 31.8.2027; krank 20.8.–15.9.2027 | vereinbart, keine Sperrfrist; Papier von Hand unterschrieben Pflicht | **A = 31.8.2027**; ohne abgelegtes Papier 422 |
| **R29** | Austritt weicht ab | wie R4 (A = 31.7.2027), Admin erfasst 0 h ab 1.9.2027 | `valid_from − 1` = 31.8. ≠ 31.7. | `exit_reason` Pflicht, sonst 422 mit Satz |
| **R30** | Sonstiger Sperrgrund nicht bestätigt | wie R4, `bans_checked` leer | Firma nach der Probezeit | 422 `field = value.bans_checked` |

---

## 11 · Offene Fragen an den Inhaber (je mit Vorschlag)

1. **Negative Saldi beim Austritt** (zu viel Ferien, Minusstunden). Vorschlag: das ERP zieht **nie von selbst**
   ab; nur bei Kündigung durch die Person darf der Admin eine Zeile von Hand mit Grund erfassen. Alternative
   (nicht empfohlen): eine Rückzahlungsklausel in die Vertragsvorlage aufnehmen – das ändert `arbeitsvertrag.md`
   und gilt nur für neue, von Hand unterschriebene Verträge.
2. **Lohnnachgenuss beim Tod** (OR 338). Er geht an Angehörige, nicht an die verstorbene Person – pain.001 kennt
   nur die Person. Vorschlag: **Aufgabe mit dem Betrag nach Regel**, bezahlt von Hand im E-Banking und als
   Zeile von Hand in der Schlussabrechnung festgehalten (AHV-Behandlung bestimmt der Fachexperte).
   **Entschieden *(Gegenrechnung 15.12.2026)***: die Schlussabrechnung läuft gewöhnlich bis zum Todestag (kein Halt);
   der Lohnnachgenuss ist eine Aufgabe mit dem Betrag nach Regel, bezahlt von Hand an die Berechtigten, im
   Lohnausweis Ziffer 4. Ein eigener
   Zahlungsempfänger wird erst beim ersten Fall gebaut (Bauplan §5.2 «Leistungen nach dem Austritt»).
3. **Unterschrift des Arbeitszeugnisses.** Das Gesetz verlangt keine Schriftform nach OR 13; Arbeitgeber und
   Leser erwarten aber ein eigenhändig unterschriebenes Original. Vorschlag: **von Hand unterschreiben, Scan
   ablegen** (wie der Arbeitsvertrag), das Original geht per Post an die Person, das PDF steht im Konto.
   Alternative: die Unterschrift im ERP (`signing`) genügt, Papier auf Verlangen.
4. **Freistellung und Ferien.** Vorschlag: Faustregel «Ferien und Überstunden gelten als bezogen, wenn die
   Freistellung mindestens dreimal so lang ist» als **Vorschlag** in der Vorschau, entschieden vom Admin; das
   Freistellungsschreiben sagt es ausdrücklich. Alternative: Ferien in der Freistellung nie anrechnen und
   auszahlen (teurer, aber nie strittig).

## Die wichtigsten [E] (vom Rechtsprüfer entschieden)

- **Austrittstag A = letzter Tag**; der Austrittsvertrag (0 h) gilt ab A + 1 und wird **erst nach A**
  erfasst – bis dahin ist A eine Ableitung und kann sich durch eine Sperrfrist verschieben.
- **Die Kündigung ist eine Personalangabe `notice`** (keine neue Tabelle), eine Liste der Arten = `exit_kind`;
  eine **nichtige Kündigung der Firma wird abgewiesen**, nie gespeichert.
- **Sperrtage Tag für Tag**: Tag d einer Kette ist gesperrt, wenn (d − Beginn + 1) ≤ Budget des Dienstjahres
  am Tag d; jede neue Kette ist eine neue Verhinderung (für die Person günstig, ohne Diagnose); Restfrist
  zählt Tage ohne Sperre, dann Monatsende; nach F zählt nichts mehr.
- **Schwangerschaft, Betreuungsurlaub, Hilfsaktion** kennt das ERP nicht: ein Häkchen «geprüft», keine
  Gesundheitsdaten gespeichert.
- **Probezeit verlängert** um ganztägige Krankheit, Unfall, Dienst in Kalendertagen; Sperrfristen gelten in der
  Probezeit nie.
- **Missbräuchlichkeit**: ein Hinweis, keine Prüfung.
- **Abredeversicherung**: festes Papier ohne Betrag, Tag «Nachdeckung endet» = A + 31, Aufgabe bis A.
- **Zeugnis**: Verfassen wie der Arbeitsvertrag, Fakten ohne Absenzen, Lohn und Grund; nie Krankheit von
  selbst, nie Codes.
- **Nach dem Austritt**: Rolle `user` über eine Aufgabe; das Konto zeigt ihre Lohnpapiere weiter (SELF,
  unabhängig von der Rolle); **nichts wird in 3 gelöscht oder geschwärzt**.

---

## 12 · Was in Durchlauf 3 NICHT gebaut wird

- Prüfung der **Missbräuchlichkeit** (OR 336) – nur der Hinweis.
- **OR 336d** (Kündigung durch die Person während Dienst eines Vorgesetzten), **Massenentlassung** (OR 335d).
- Sperrgründe ausserhalb der Zeiterfassung (Schwangerschaft, verlängerter Mutterschaftsurlaub,
  Betreuungsurlaub, Urlaub des überlebenden Elternteils, Hilfsaktion) als **Daten** – nur das Häkchen.
- Unterscheidung **Rückfall ↔ neue Krankheit** (das ERP kennt keine Diagnose).
- **Arbeitsplatzbezogene Arbeitsunfähigkeit** (BGer: sperrt allenfalls nicht) – das ERP sperrt immer.
- **Kündigungsschreiben** als eigene Vorlage (verfassbar im gewöhnlichen Entwurf, ohne Regeldatei);
  Vorlagen für Freistellung und Aufhebungsvertrag ebenso.
- **Befristete Verträge** verfassen; Kettenvertrags-Prüfung.
- Ansprüche aus ungerechtfertigter fristloser Kündigung (OR 337c/337d) rechnen.
- **Lohnnachgenuss** als Zahlung an Dritte (Frage 2), Zahlungen nach dem Austritt allgemein.
- **Löschen und Schwärzen nach Fristen** (§9.1) – Regel steht, gebaut später.
- Automatischer Rollenwechsel beim Austritt (heute Aufgabe).
- Arbeitgeberbescheinigung ALV als Formular (Bauplan §5.3), Freizügigkeit BVG (macht die Pensionskasse; das
  ERP meldet nur den Austritt).

---

## Quellen

- OR (SR 220), Art. 13, 77, 127, 128, 321c, 323b, 324, 324a, 328b, 329d, 329g, 330a, 333, 334, 335, 335b, 335c,
  336–336d, 337–337d, 338, 339a, 341, 958f: https://www.fedlex.admin.ch/eli/cc/27/317_321_377/de – Wortlaut
  Art. 336c (Abs. 1 lit. a–d, Abs. 2, 3) über https://www.droit-bilingue.ch/en-de/2/22/220-336c-480.html
- UVG (SR 832.20) Art. 3; UVV (SR 832.202) Art. 72 Abs. 2 – Hinweise:
  https://www.helsana.ch/de/unternehmen/uebersicht-versicherungen/unfallversicherung/abredeversicherung ·
  https://app.omnilex.ai/de/sources/commentaries/ch-fedlex--832.202--72
- Suva, Abredeversicherung (31 Tage, bis 6 Monate, vor Ende abgeschlossen und bezahlt, CHF 65/Monat, ≥ 8 h):
  https://www.suva.ch/de-ch/versicherung/unfallversicherung/abredeversicherung
- BGer 134 III 354 (Rückwärtsrechnung der Frist): https://servat.unibe.ch/dfr/bge/c3134354.html ;
  BGer 133 III 517 (Dienstjahrwechsel) und Beispiel Kanton BS:
  https://www.bs.ch/wsu/awa/arbeitsbeziehungen/arbeitsverhaeltnisse/rechtsberatung/sperrfristen-und-kuendigungsschutz ;
  BGer 124 III 474, 113 II 259, 115 V 437, 131 III 467 (über https://law.ch/lawinfo/unzeitkuendigung/rechtsfolgen/) ;
  WEKA, Sperrfristen berechnen:
  https://www.weka.ch/themen/personal/kuendigung-arbeitszeugnis/kuendigungsfristen/article/sperrfristen-berechnen-korrekte-und-taggenaue-berechnung-der-fristen/
- BGer 128 III 271 (Ferien in der Freistellung): https://servat.unibe.ch/dfr/bge/c3128271.html
- Zu viel bezogene Ferien: https://www.swissmem.ch/de/wissen/personalwesen/arbeitsrecht/rueckforderung-von-zu-viel-bezogenen-ferien-bei-beendigung-des-arbeitsverhaeltnisses.html ·
  https://law.ch/lawinfo/ferienanspruch/zu-viel-bezogene-ferien
- BGer 136 III 510 (Zeugnis: wahr, wohlwollend, Krankheit): https://servat.unibe.ch/dfr/bge/c3136510.html
- EDÖB, Leitfaden Personendaten im Arbeitsbereich:
  https://www.edoeb.admin.ch/dam/edoeb/de/Dokumente/aDSG/leitfaden_ueber_diebearbeitungvonpersonendatenimarbeitsbereich_DE.pdf.download.pdf/leitfaden_ueber_diebearbeitungvonpersonendatenimarbeitsbereich_DE.pdf ;
  Aufbewahrung HR-Daten (WEKA): https://www.weka.ch/themen/datenschutz-und-it-recht/datenschutz-umsetzen/article/hr-daten-diese-aufbewahrungsfristen-gelten-fuer-mitarbeiterdaten/
- DSG (SR 235.1) Art. 5, 6, 28, 31, 32: https://www.fedlex.admin.ch/eli/cc/2022/491/de

**Nicht am Volltext geprüft** (Praxis-Quellen, vor dem Bau gegenlesen): BGer 137 III 208 (Zugang Einschreiben,
Mietrecht – sinngemäss, dazu 143 III 15 / 140 III 244), 118 II 58 (Aufhebungsvertrag; statt 119 II 449,
Gegenrechnung 15.12.2026), 120 II 124 (neue Krankheit), die Faustregel «dreimal» in §5.2 und die Lesart
von OR 335c Abs. 3 ohne Endtermin (R20).
