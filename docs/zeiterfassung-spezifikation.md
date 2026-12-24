# Zeiterfassung – Spezifikation

INEXXIO ECS · Stand 10.11.2026 · Status: **umgesetzt** (Migration 154). Im Zweifel gilt der
Code: `backend/app/domain/timekeeping.py` (Regeln, Wörter), `services/time_book.py` ·
`time_ledger.py` · `time_entries.py` (Buch, Konto, die eine Schreibstelle), `frontend/src/components/erp/time/`.
Rundenbericht: `docs/history/2026-10-24-zeiterfassung.md`.

---

## 1. Grundsätze

1. **Funktioniert immer.** Robust bei vergessenen Stempeln, Doppelklicks, wackligem Netz,
   Vertragswechsel und Zeitumstellung.
2. **So einfach wie möglich.** Ein Wischknopf, ein Werkzeug «Erfassen», eine Karte.
3. **So günstig wie möglich.** Keine Hardware, keine Zusatz-Tools, keine Lizenzen.
4. **Eine Regel, eine Logik für alle.** Keine Gruppen, keine Ausnahmen.
5. **Gespeichert wird nur, was jemand eingibt. Alles andere wird berechnet.**
6. **Gelöscht wird nichts.** Eine Änderung ist ein neuer Eintrag, der den alten ersetzt.
7. **Nur online.** Ohne Netz wird nichts gespeichert, ein Satz sagt es («Keine Verbindung –
   nicht gestempelt. Bitte erneut wischen, sobald das Netz da ist.»).

---

## 2. Ort im System

- Ein **Abschnitt «Zeiterfassung» im Personendatensatz** (kein Reiter, kein Modul, keine
  Team-Seite): zwischen Kommunikation und Stammdaten, eine Trennlinie mit dem Wort, darunter
  **eine Karte**.
- Sichtbar **nur im eigenen Datensatz** (Personal) und **für den Admin** (bei jeder Person mit
  Personal-Rolle). Geprüft vom Server (`time_book.may_see`).
- Der Admin kann im Datensatz einer anderen Person **dasselbe** wie sie (stempeln, erfassen,
  korrigieren – vermerkt «durch Anna Roth»), dazu: Verträge und Buchungen. Der Abschluss
  (§5.3) gilt auch für ihn.
- An der **eigenen Gesellschaft** (Stammdaten, ganz unten, nur Admin): eine Karte
  «Zeiterfassung» mit Feiertagen, Absenzarten und Regeln.
- Das frühere Feld «Pensum» (und «Eintrittsdatum») im Profil ist weg – beides steht im Vertrag.

---

## 3. Datenmodell (gespeichert)

### 3.1 Vertrag – `time_contracts` (append-only)

| Feld | Regel |
|---|---|
| `person_object_id` | Pflicht |
| `valid_from` | Stichtag, eindeutig je Person |
| `weekly_minutes` | Wochenstunden (die einzige Eingabe des Umfangs; das Pensum ist abgeleitet, Wochenstunden ÷ Normalarbeitszeit der Lohn-Sätze) |
| `workdays` | Arbeitstage (Mo–So, Bitmaske), mindestens einer |
| `vacation_weeks` | mindestens gesetzlich (Alter am Stichtag: bis 20 → 5, sonst 4); leer = gesetzlich – die Maske zeigt den Wert der Person («4 Wochen (Gesetz)», `vacation_legal`) |

- Gültig ist am Tag D der Vertrag mit dem neuesten Stichtag ≤ D. Eintritt = erster Vertrag,
  jede Änderung = neuer Vertrag (auch in der Zukunft: «Geplant»). **Einen Austrittsvertrag gibt es
  nicht**: die Anstellung endet am Austrittstag A aus der Kündigung (`leaving.ends` → `Book.ends`),
  danach gilt kein Vertrag; ein Vertrag nach A ist ein Wiedereintritt (mit «Dienstjahre ab»).
  Die Wochenstunden sind mit der Normalarbeitszeit der Gesellschaft vorbelegt (`TimeView.normal_minutes`).
- **Der Vertrag trägt keine Gesellschaft** (Inhaber 16.12.2026): angestellt ist die Person bei
  **ihrer Firma** (`user_profiles.company_object_id`, `time_book.company_id`) – sie bestimmt
  Feiertage, Lohn-Sätze und Lohnlauf. Wer einen Vertrag hat oder Personal ist, zeigt auf eine
  unserer Gesellschaften (`people.employment_problem` ↔ `assert_employment`, am Feld
  `company_object_id`); die Spalte `time_contracts.company_object_id` wartet auf ihren Drop.
- **Soll je Arbeitstag = Wochenstunden ÷ Anzahl Arbeitstage**, auf ganze Minuten gerundet (25 h an Mo–Mi = 8:20 h; das Konto rechnet nur ganze Minuten, je Tag gerundet – `tk.whole`);
  an einem Feiertag 0.
- Verlangt das Geburtsdatum der Person (Jugendschutz, gesetzliche Ferien).
- **Jeder Vertrag ausser dem Austritt trägt den Lohn** (die Lohnfelder, `docs/konzept/lohn-bauplan.md`) –
  einen Vertrag «nur Zeit» gibt es nicht.
- Ein Vertrag wird nie geändert; ein Fehler wird mit einem neuen Vertrag oder einer Buchung
  behoben.

### 3.2 Einträge – `time_entries` (append-only)

EINE Tabelle für alles, was einen Tag füllt oder ein Konto bewegt:

| `kind` | Bedeutung | Felder |
|---|---|---|
| `in` / `out` | Kommen / Gehen | `at` (Zeitpunkt, UTC), `source` = `swipe` · `manual` |
| `absence` | Absenz | `art`, `day` … `until`, `minutes` je Tag (leer = **ganzer Tag** = Tagessoll), `note` |
| `booking` | Buchung (nur Admin) | `day`, `minutes` (Stundenkonto ±), `vacation_minutes` (Ferien ±), `note` (Grund, Pflicht) |
| `void` | Rücknahme eines Eintrags | `replaces_id` |

- **`replaces_id`**: eine Änderung ist ein neuer Eintrag, der den alten ersetzt (höchstens
  einmal – Unique-Index). Was gilt, ist abgeleitet: nicht ersetzt und keine Rücknahme.
- `created_by` hält fest, wer erfasst hat; `idem_key` macht einen Wisch idempotent – **je
  Person** (Unique-Index auf Person + Schlüssel; derselbe Schlüssel einer anderen Person ist ein
  anderer Wisch).
- **Der Nachweis einer Absenz ist kein Eintrag**, sondern ein Dokument im Pflichtfeld
  `time.proof` an der Person, Teil `time:<Id der Wurzel>` – der ersten Zeile der Ersatzkette
  (`Book.root`): «Ende ändern» schreibt die Absenz neu, der Nachweis bleibt. «Nachweis da» ist
  abgeleitet (`time_book.has_proof`); gesetzt wird er über `fields._proof`. Die Spalte
  `proof_url` ist ohne Mapping (fällt nach der Zwei-Deploy-Regel, `docs/backlog.md`).
- **DB-Trigger** `trg_time_entries_append_only` / `trg_time_contracts_append_only`: kein
  UPDATE, kein DELETE – auch nicht von Hand.

### 3.3 Feiertage – `holidays`

Gesellschaft · Tag · Name. Es zählt nur, was übernommen ist. Stammdaten: ein falscher
Feiertag wird entfernt (Soft-Delete, Audit-Log).

### 3.4 Regeln der Gesellschaft – `company_settings.time_rules`

`{"canton": "TG"}` – der Kanton (für den Vorschlag der Feiertage). Ob und wann ein
Nachweis nötig ist, steht **fest je Absenzart** (`domain/timekeeping.ARTS`) – keine Abweichung der
Gesellschaft, nichts zu ändern.

### 3.5 Absenzarten (Katalog im Code, je EINE Wirkung)

| Art | Wirkung | Nachweis (fest) |
|---|---|---|
| Ferien | **Ferien** – zählt als Arbeitszeit, geht vom Guthaben ab | – |
| Krankheit | **Erfüllt** – zählt als Arbeitszeit | Arztzeugnis auf Verlangen |
| Unfall | Erfüllt | Arztzeugnis auf Verlangen |
| Militär/Zivildienst | Erfüllt | Dienstbescheinigung immer |
| Mutter-/Vaterschaft | Erfüllt | Bescheinigung immer |
| Bezahlte Absenz | Erfüllt | – |
| Unbezahlter Urlaub | **Entfällt** – Soll fällt weg, der Ferienanspruch sinkt anteilig | – |
| Kompensation | **Vom Stundenkonto** – keine Gutschrift, der freie Tag geht vom Stundenkonto ab | – |

Nicht zusammengelegt: Krankheit (KTG/OR 324a) und Unfall (UVG) zahlen verschiedene
Versicherungen, Militär und Elternschaft die EO. Einen gesetzlichen Tag fürs Arztzeugnis gibt es nicht
(OR 324a, ZGB 8): der Betrieb darf es ab dem ersten Tag verlangen, von selbst wird es nie zur Aufgabe
(Änderungsakte U65).

### 3.6 Regeln Schweiz (im Code, `domain/timekeeping`)

Arbeitstage Mo–Fr (Vorschlag) · 42 h (Vorschlag) · höchstens 45 h/Woche · Ruhezeit 11 h
(unter 18: 12 h) · Pausen 15/30/60 min über 5½/7/9 h (60 nur bei einem Tagessoll über 9 h; fehlende abgezogen, §4) · Nacht 23–06 · Sonntag gesperrt ·
Mindestferien 4 Wochen, bis 20: 5 · Korrektur durch Mitarbeitende 7 Tage, durch die Administration bis zur Lohnabrechnung. Keine Obergrenze
fürs Stundenkonto, keine Schwelle fürs Ferienguthaben.

---

## 4. Berechnungen (nie gespeichert)

Alles in **Minuten**, je Tag D, in Europe/Zurich (Zeitpunkte als UTC – richtig auch an der
Zeitumstellung).

- **Block** = Kommen bis zum nächsten Gehen; gehört zum Tag des Kommens (auch über
  Mitternacht). Ein Kommen ohne Gehen **läuft höchstens 14 h** (ArG Art. 10: Tagesarbeit in
  14 h); danach ist der Tag **offen** («Gehen» fehlt), und der nächste Wisch ist wieder
  «Kommen».
- **Ist(D)** = Summe der Blöcke − **Pausenabzug**; heute inklusive des laufenden.
- **Pausenabzug** (`tk.pause_deduction`, Inhaber 16.12.2026: Pausen – auch das Znüni – sind nicht
  bezahlt): an einem vollständigen Tag (kein offener, kein laufender Block) wird die Mindestpause nach
  ArG Art. 15 (über 5½ h 15 min, über 7 h 30, über 9 h 60 – die 60 nach ArGV 1 Art. 18 nur, wenn die vertragliche
  tägliche Arbeitszeit über 9 h liegt), soweit sie nicht gestempelt ist (Lücken
  zwischen den Blöcken), von der Arbeit abgezogen – nur so viel, dass die verbleibende Arbeit mit der
  Pause ihre eigene Mindestpause erfüllt (5:40 ohne Pause → 5:30, 7:10 → 6:55). Abgeleitet, nie
  gespeichert; am Tag als Zeile «Pause abgezogen» (`DayOut.pause_deducted`).
- **Absenz am Tag**: an einem Arbeitstag gilt die **jüngste** Absenz, die ihn deckt – eine neue
  ersetzt an ihren Tagen eine ältere (krank in den Ferien: die Ferien kommen zurück).
  Minuten = Tagessoll (ganzer Tag) bzw. min(Minuten, Tagessoll). An Nicht-Arbeitstagen wirkt
  keine Absenz – Ferien über einen Feiertag ziehen dort nichts ab.
- **Saldo(D)** = Ist + Gutschrift − Soll (bei «Entfällt» sinkt das Soll, bei «Vom Stundenkonto» gibt es keine Gutschrift).
- **Höhere leitende Tätigkeit** am Vertrag: kein Saldo, kein Stundenkonto, keine Hinweise auf Grenzen (`time_ledger.runs`).
- **Stundenkonto** = Summe der Saldi bis **gestern** (ein offener Tag zählt erst, wenn er
  vollständig ist) + Buchungen.
- **Ferien = Jahresanspruch** (`time_ledger.entitlement`, OR 329a): am 1. Januar bzw. am Eintritt
  steht der **ganze Anspruch des Jahres** auf dem Konto – anteilig bis 31.12. bzw. bis zu einem
  bekannten Austritt, je Vertragsabschnitt mit seinen Ferienwochen und Wochenstunden (Kalendertage,
  nicht bei «Entfällt»: unbezahlter Urlaub mindert ihn anteilig). Ein neuer Vertrag rechnet den Rest
  des Jahres neu. **Frei = Übertrag aus dem Vorjahr + Anspruch ± Buchungen − bezogen − geplant**
  (`time_ledger.vacation_year`, an `TimeView.vacation_year`); der Übertrag steht von selbst da und
  verfällt nicht. Intern in Minuten; **Anzeige in Tagen** (÷ Tagessoll des aktuellen Vertrags), die
  Stunden im Hover: «Ferien 2027 · 12 Tage frei · 25 Tage Anspruch · 8 bezogen · 5 geplant (inkl. 2
  Tage Übertrag aus 2026)». **Negativ erlaubt** (Ferien im Voraus), dann rot.
- **Austritt**: Schlussstand (Konto, Ferien) am Vortag – der Wert für die Lohnabrechnung; die Ferien
  sind dort Übertrag + Anspruch pro rata bis zum Austritt − bezogen (`time_ledger.vacation_until`). Er
  steht erst da, wenn der Austrittstag erreicht ist; ein geplanter Austritt hat noch keinen.
- **Ferien danach** (Vorschau): frei am Ende des Jahres der Absenz, mit dieser Absenz.

---

## 5. Abläufe

### 5.1 Stempeln – der Wischknopf
- Volle Breite: die Bahn ist das Soll (grau), die grüne Fläche das Ist, in der Mitte leise
  «4:51 / 8:24 h»; Hover: «Anwesend seit 07:42 · heute 4:51 h von 8:24 h».
- Abwesend → links grün «Kommen ›», nach rechts wischen; anwesend → rechts rot «‹ Gehen»,
  nach links. Ausgelöst ab 70 % des Weges; Tastatur Pfeil/Enter.
- Serverzeit. Ohne Antwort wird nichts wiederholt: die Seite liest neu und sagt, was gilt (`lib/swipe`). Ein Schlüssel je Wisch (zweimal gesendet = einmal geschrieben); eine schon
  geltende Richtung (zweites Gerät, veraltete Seite) schreibt nichts und sagt es. Eine Sperre
  von 60 s gibt es nicht.

### 5.2 Ein Tag – Einträge und «Erfassen»
- Tag antippen → rechts (schmal: darunter) der Tag: Titel «Freitag, 23.10.2026» mit Hinweisen,
  Stempel (Kommen grün, Gehen rot), höchstens eine Absenz (mit Spanne, «ersetzt»,
  Nachweis/«Hochladen», «Ende ändern», «Zurücknehmen»). Ein offener Tag zeigt «Gehen · fehlt»
  mit «+».
- **«Ende ändern»** an einer Absenz: ein neues Ende, kürzer oder länger; der Beginn, die Art und
  die Dauer bleiben. Gespeichert als gewöhnlicher Ersatz-Eintrag (`absence` mit `replaces_id`,
  gleicher Beginn, neues Ende) über dieselbe Schreibstelle und dieselbe Vorschau. Der Abschluss
  (§5.3) prüft **nur die Tage, die sich ändern** (die wegfallen oder dazukommen) – der abgerechnete
  Teil bleibt, wie er ist. Das früheste neue Ende ist der letzte abgeschlossene Tag
  (`time_entries.end_from`, an der Absenz als `end_from`). Ist schon das Ende abgeschlossen,
  bleibt die Absenz ganz, wie sie ist (kein «Ende ändern»).
- **Zurücknehmen** einer Absenz geht nur, solange ihr Beginn offen ist. Begann sie vorher und
  endet offen, heisst Zurücknehmen «den offenen Teil zurücknehmen» = das Ende auf den letzten
  abgeschlossenen Tag setzen; eine blosse Rücknahme weist der Server mit diesem Satz ab.
- Eine Änderung steht **an der Zeile**: «geändert» (Hover: «Vorher 07:55 · geändert von …,
  Datum Zeit»), «nachgetragen», «durch Anna Roth». Unverändert übernommen = keine Änderung.
- **Ein Knopf «Erfassen»**: die Art als Symbol mit Wort: Kommen/Gehen/Pause
  (nicht in der Zukunft) und die Absenzarten (nur an Arbeitstagen). Stempel: Uhrzeit.
  **Pause: von–bis, EINE Handlung** (`kind = pause`, `time` – `until_time`, `time_entries._pause`):
  geschrieben als «Gehen» @ von und «Kommen» @ bis in derselben Anfrage, zusammen geprüft (die Folge
  mit beiden, dieselben Regeln wie jeder Stempel), ganz oder gar nicht; sie liegt in einem Block
  «Kommen»–«Gehen» (auch einem laufenden), sonst ein Satz am Feld. Eine Pause ist keine Eintragsart.
  Absenz: Umfang «Ganzer Tag | Stunden», Dauer pro Tag, Bis (oder einen späteren Tag im
  Kalender antippen). **Vorschau vom Server** (`/entries/preview`, dieselbe Regel wie beim
  Speichern): Ersetzt · Wirkung · Arbeitstage · Stunden · Ferien danach · Nachweis – oder der
  Satz, warum es nicht geht. Kein halber Tag; Ferien auch stundenweise.
- Prüfungen: Kommen/Gehen wechseln sich ab; nicht in der Zukunft («Liegt in der Zukunft –
  jetzt ist es 12:33.»); kein Stempel an einem ganztägigen Absenztag; nicht ohne Vertrag;
  Absenz beginnt an einem Arbeitstag, Dauer > 0 und ≤ Tagessoll, ganzer Tag nicht an einem Tag
  mit Stempeln, Bis ≥ Tag, höchstens ein Jahr.
- «Gehen» nach Mitternacht (02:00 nach Kommen 22:00) wird als Folgetag erkannt.

### 5.3 Abgeschlossen – Stempel nach 7 Tagen, alles andere mit dem Lohn
**Stempel** ändert die Person 7 Tage zurück (`timekeeping.closed`), die Administration bis zur Lohnabrechnung
(`time_book.stamp_closed`, Änderungsakte U63); **Buchungen** gehen für alle 7 Tage zurück.
**Absenzen, Verträge und Feiertage** bleiben offen, bis die Lohnabrechnung, die den Tag rechnet, sich
nicht mehr ändert – sie steht in einer Zahlungsdatei oder ein späterer Monat ist freigegeben
(`pay_slips.settled` → `timekeeping.paid_until`; die Zeit eines Monats rechnet der Lohn des
Folgemonats, den Lohn aus dem Vertrag der Monat selbst; Feiertage: irgendeine Abrechnung der
Gesellschaft; Inhaber 16.12.2026). So zählt ein spätes Arztzeugnis noch in Skala, Unfalltaggeld,
Familienzulage und Sperrfrist; eine freigegebene, nicht bezahlte Abrechnung wird dadurch «veraltet»
und neu freigegeben. Ist beides zu, ist der Tag **abgeschlossen** – im Kalender **blass** (antippen
geht, der Tag sagt «Abgeschlossen – korrigiert wird mit einer Buchung» ⓘ); sind nur die Stempel zu,
sagt er es. Geprüft wird an den Tagen, die eine Änderung berührt: eine Absenz über die Grenze lässt
sich am offenen Ende ändern (§5.2, «Ende ändern»), ihr abgeschlossener Teil nicht.
**Mit dem Lohn ist auch für den Admin und für Stammdaten Schluss**; ein Vertrag ändert sich danach nur durch einen
neuen Vertrag. So ändert sich ein schon abgerechneter Monat nie mehr still. Die Vergangenheit korrigiert eine
**Buchung** im offenen Zeitraum. Ein **Nachweis** lässt sich jederzeit nachreichen (er ändert
keine Zahl und keinen Eintrag – er ist ein Dokument mit Referenz). (Änderungsakte U17, geändert mit U63)

### 5.4 Vertrag und Buchungen (Admin)
Unter «Vertrag» (aufklappbar): die Verträge (Eintritt/ab/Austritt, «42 h/Woche · Mo–Fr ·
5 Wochen Ferien · INEXXIO GmbH», Aktuell/Geplant/Abgelöst; Austritt mit Schlussstand), «Neuer
Vertrag» («Gilt ab heute · ändern», Wochenstunden mit «= 80 % von 42.5 h» darunter, Arbeitstage Mo–So, Ferienwochen, Lohn), die Buchungen (Datum ·
Grund · wer · «+4:00 h · Ferien +25:12 h (+3 Tage)») und «Neue Buchung» (Übertrag bei
Einführung, Auszahlung, Korrektur – nie geändert, Fehler = Gegenbuchung).

### 5.5 Feiertage (Admin, an der Gesellschaft)
Kanton wählen → «Vorschlag für Kanton TG laden» (OpenHolidays, CC BY 4.0) → abwählen →
«Übernehmen (n)»; «Ortsfeiertag» von Hand; einen entfernen. Ist der Dienst nicht erreichbar,
sagt es ein Satz. Ein Tag des Vorschlags, der schon abgeschlossen ist (§5.3), kommt mit
`closed` und seinem Satz: blass, nicht wählbar, nicht gezählt, der Satz im Hover; «Übernehmen»
weist einen solchen Tag ab (409), statt ihn still zu übergehen.

---

## 6. Hinweise (Ampel – sie warnt nur)

| Hinweis | Bedingung | Ton |
|---|---|---|
| Nachtarbeit | Block in 23–06 | rot |
| Arbeit am Feiertag | Stempel an einem Feiertag der Gesellschaft | rot |
| Unter 18: über 9 h | Alter < 18, Tag > 9 h | rot |
| Ruhezeit zu kurz | < 11 h (unter 18: 12 h), am späteren Tag | rot |
| Über 45 h/Woche | an dem Tag, der die Grenze überschreitet (Mo–So) | rot |
| Sonntagsarbeit | Stempel am Sonntag ausserhalb der Arbeitstage | rot |
| Stempel fehlt | offener Tag | orange (Aufgabe) |
| Nachweis fehlt | Nachweis fällig, nicht hochgeladen | orange (Aufgabe) |
| Zeit fehlt | Arbeitstag ohne jeden Eintrag (kein Stempel, keine Absenz, kein Feiertag) | Aufgabe |

Im Kalender ein Punkt oben rechts (rot gewinnt), am Tag als Pille. Eine zu kurze Pause ist kein
Hinweis – sie wird abgezogen (§4).

**Was eine Aufgabe ist – EINE Regel** (`time_ledger.tasks`, 29.11.2026): was die Person **noch
richtigstellen kann**. Ein Tag der letzten 7 Tage (bis gestern), an dem «Gehen» fehlt oder gar
nichts steht; dazu ein fälliger Nachweis (jederzeit). Damit
dabei nichts still verloren geht, sieht **ab dem 5. Tag auch der Admin** den Tag als Aufgabe
(`tk.ESCALATE_DAYS`) und behält ihn, bis er richtiggestellt oder im Lohn abgerechnet ist. Gesetzliche Grenzen
(Ruhezeit, Nacht, 45 h, Sonntag, unter 18) sind Tatsachen, keine vergessenen Einträge: nur Hinweise.

**Uhrzeit tippen**: «13:40», «13.40», «1340», «940» oder «13» (= 13:00) – die letzten zwei
Ziffern sind die Minuten (`tk.clock_minute`, dieselbe Lesart im Feld `lib/clock.parseClock`). Beim
Tippen kommt der Doppelpunkt nach der Stunde von selbst (`lib/clock.typeClock`: «15» → «15:»).

---

## 7. «Zu tun» – die Zahl am Symbol

`GET /api/v1/erp/tasks` (`services/tasks`): die Aufgaben der Zeiterfassung (offener Tag, fälliger Nachweis), fehlende
Pflichtangaben und an einer eigenen Gesellschaft fehlende Feiertage sind gewöhnliche Aufgaben – rotes Zeichen am Symbol
und an der Stelle, Stand in `docs/stand/aufgaben-und-takt.md`. Die der Zeiterfassung sieht nur die Person selbst, ab dem
5. Tag auch der Admin; die Feiertage nur der Admin.

**Feiertage fällig**: laufendes Jahr ohne Feiertag → sofort; nächstes Jahr ab 1. Oktober – nur für eine Gesellschaft, bei der eine Person mit Vertrag angestellt ist (ihre Firma).

**Pflichtangaben** stehen **im Backend** (`people.required_fields` / `missing_fields`):
Vorname, Nachname, Telefon, eine Adresse, für Personal das Geburtsdatum. Das Konto zeigt
daraus den Fortschritt («Profil zu 80 % vollständig»), das ERP die Zahl – ERP ist Master.

---

## 8. Rollen und Rechte

| Aktion | Mitarbeitende (eigener Datensatz) | Admin (jeder Personal-Datensatz) |
|---|---|---|
| Stempeln, korrigieren | ✓, 7 Tage zurück | ✓, bis der Lohn des Tages abgerechnet ist (vermerkt «durch …») |
| Absenz erfassen | ✓, bis der Lohn des Tages abgerechnet ist | ✓, ebenso |
| Nachweis nachreichen | ✓ jederzeit | ✓ |
| Vertrag, Buchungen sehen | ✓ | ✓ |
| Vertrag anlegen, buchen | – | ✓, Vertrag bis der Lohn seines Monats abgerechnet ist, Buchung 7 Tage zurück |
| Feiertage, Kanton | – | ✓ |

---

## 9. Datenschutz

Jede Person sieht nur ihre eigenen Daten, der Admin alle. Keine Standortdaten, keine
Verhaltensüberwachung – erfasst werden nur Zeitpunkte. Nachweise sind Bilder (Foto/Scan),
ausgeliefert nur über eine signierte, befristete Adresse. Gelöscht wird nichts.

---

## 10. Das Reglement – an der Stelle, an der es gilt

Kein eigener Text-Dialog: die Sätze stehen als ⓘ an Karte, Stundenkonto, Ferien, Vertrag,
Kalender, Tag (Pausen, Grenzen), «Erfassen», Buchungen, Feiertagen, Absenzarten und Regeln –
**eine Quelle** (`domain/timekeeping.TEXTS`), vom Server mitgeliefert.

---

## 11. Bewusst nicht im Umfang

Genehmigungen · Monatsabschluss durch die Person · Offline-Stempeln · selbsttätiges Wiederholen eines Wischs · Team-Seite ·
Schnellzugriff ausserhalb des Datensatzes · Schichtpläne · Projekt-/Auftragszeit ·
Geofencing · Obergrenze Stundenkonto · Schwelle Ferienguthaben · halbe Tage (Stunden genügen)
· automatische Löschung nach 5 Jahren (gelöscht wird nichts).

## 12. Offen

Steht in `docs/backlog.md`: Monatsblatt zum Drucken, Wiedereintritt, ganzer unbezahlter Monat, zwei Absenzen am selben Tag.
