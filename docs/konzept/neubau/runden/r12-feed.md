# R12 · Feed: «Ein Ort, ein Muster»

Wunsch des Inhabers: one single source of truth **and interaction**. «Scannen» links im Feed stört; man öffnet
den Auftrag, dort steht der Knopf. Überall dieselben Muster.

Team: Produkt-Design (Apple/Linear), Informationsarchitektur, Ruedi als Werkstatt-Nutzer, Red Team.
Grundlage: r9-ux, r9-synthese, r10-proto, r12-entscheide, Prototyp `erp-proto2.html` (1280 und 390 px, von Hand
und mit einem Inventar-Skript durchgeklickt). Zur Orientierung habe ich den echten Feed gelesen
(`frontend/src/components/erp/feed-panel.tsx`). Er hat dieselbe Bruchstelle: «Nehmen» steht an der obersten
Aufgabe im Feed. Das Repo habe ich nur gelesen, `git status` ist leer.

Ordner `/tmp/claude-0/s/067316962092/scratchpad/r12feed/`: Screenshots `vor-*` und `nach-*` (d = 1280, m = 390),
Prüfskripte `check.js`, `inv.js`, `shots.js` und `scanflow.js`. Unverändert liegen dort auch die alten Quellen
(`r10build-vorher/`) und der alte Prototyp (`erp-proto2-vorher.html`).

---

## 1 · Inventar (vorher)

Legende: **D** = Doppelung (dieselbe Handlung an zwei Orten) · **F** = Handlung steht nicht an ihrem Datensatz ·
**M** = abweichendes Muster (gleiche Sache sieht anders aus oder heisst anders).

| Handlung | Wo sie vorher stand | Befund | Nachher |
|---|---|---|---|
| Nehmen | Jetzt-Karte (rot) **und** Hauptknopf am Auftrag | D, F | nur am Auftrag |
| Erfassen / Scannen eines Schritts | Jetzt-Karte «Erfassen» bzw. «Scannen» **und** Auftrag «Befund erfassen» bzw. «Scannen» | D, F, M (vier Wörter für eine Sache) | nur am Auftrag, immer «‹Schritt› erfassen» (Symbol: Hand oder Scan) |
| Gegenprüfen | Jetzt-Karte **und** Auftrag | D, F | nur am Auftrag |
| Offerte bzw. Rechnung freigeben | Jetzt-Karte «Ansehen» **und** Auftrag-Kopf **und** Kopf der Zahlung (eigener Datensatz) | D (3×), M («Ansehen» und «freigeben» für dieselbe Sache) | nur am Auftrag |
| Mahnen | nur am Kopf der Zahlung; die Aufgabe öffnete aber den **Auftrag**, wo kein Knopf stand | F, **Bug**: die Aufgabe zeigte ins Leere | Hauptknopf am Auftrag |
| Vorschlag (KI) öffnen | Jetzt-Karte «Vorschlag öffnen» **und** Anliegen an der Person «Öffnen» **und** Gespräch «Öffnen» | D, M | an der Person; im Gespräch nur als Link |
| Antworten (Mail) | Jetzt-Karte «Antworten» (öffnete nur die Person) **und** Eingabe an der Person **und** `mailto:`-Symbol im Kopf | D, M (ein Knopf, der nur öffnet; mailto umgeht das ERP) | nur die Eingabe an der Person |
| Prüffrist starten | Jetzt-Karte «Starten» **und** Stück «Kalibrierung starten» | D, F, M | nur am Stück |
| Offerte Kranprüfung | Jetzt-Karte «Ansehen» **und** Stück «Offerte ansehen» | D, M (Verb) | nur am Stück, «Offerte freigeben» |
| Fassung bestätigen | Jetzt-Karte «Ansehen» → Vorlage bzw. Artikel | M (Knopf, der nur öffnet) | Karte ist die Tür, Knopf an der Vorlage bzw. am Artikel |
| Fassung n übernehmen | ein **Etikett** im Auftragskopf führte die Handlung ohne Rückfrage aus | M (ein Etikett, das handelt) | ⋯ am Auftrag; das Etikett zeigt nur den Zustand und öffnet die Vorlage |
| Artikel ändern | Knopf «Ändern» (grau, als einziger Hauptknopf nicht gefüllt) **und** jedes Wort der Spezifikation **und** ⋯ | D (3×), M | ⋯ «Ändern …» (nur verantwortliche Person) |
| Etikett drucken | QR-Symbol im Kopf des Stücks **und** ⋯ | D | ⋯ |
| Akte als PDF | ein Abschnitt, der nur aus einem Knopf bestand | M | ⋯ |
| Kommen / Gehen | Wischknopf an der Person (Zeit) **und** Handlung in der Suche | D | Wischknopf an der Person |
| Neuer Auftrag, Neue Person, Neue Vorlage, Neuer Artikel | «+» **und** Suche (leeres Feld und Treffer) | D | «+» |
| Verkauf ab Lager | nur in der Suche | F | «+» |
| Frage an die KI | Suche (Antwort als Toast) **und** Gespräch im «+» | D | Suche gibt die Frage ins Gespräch |
| «Mail an X» | Treffer in der Suche, der nur die Person öffnete | M (sah aus wie eine Handlung, war eine Tür) | weg; man findet die Person |
| Scannen in der Suche | öffnete das Stück | ok, nur die Regel fehlte | öffnet den Datensatz, an dem man mit dem Ding handelt (siehe R4) |
| Zahlung als Datensatz | eigener Kopf, eigener Hauptknopf, eigene Liste; die Belegnummer ist im ERP ein **Name**, keine Objektnummer | D (Kopf und Knöpfe doppelt) | Abschnitt «Geld» am Auftrag; «Zahlung öffnen» führt dorthin |
| «Zur Zahlung» (Link im Abschnitt Geld) | Auftrag | Tür zu einer Doppelung | weg |
| Verteilen (Zeit), Antworten, Wischknopf | im Abschnitt ihres Datensatzes | ok | bleibt |
| Rest sperren, Anders gemacht, Kalender-Abo, Nummer kopieren | ⋯ | ok | bleibt |
| Türen: Danach, Läuft, «seit 07:12», «CHF … offen», «2 Termine knapp», Liste, Woche | links bzw. Suche | ok (öffnen nur) | bleibt; «1 Fassung wartet» war als einziger Wert nicht antippbar (M) und ist jetzt eine Tür |

Gezählt: 14 Doppelungen, 6 Handlungen am falschen Ort, 11 abweichende Muster, 1 Bug (Mahnen).

---

## 2 · Regelwerk «Ein Ort, ein Muster» (10 Regeln)

1. **Eine Handlung hat genau einen Ort: ihren Datensatz.** Tür und Handlung sind zweierlei. Eine Tür öffnet nur
   etwas (Datensatz, Ansicht, Hilfe) und darf überall stehen. Eine Handlung ändert etwas oder beginnt einen
   Vorgang und steht nur an ihrem Datensatz.
2. **Liste, Feed und «Jetzt» dienen nur dem Finden und Öffnen.** Eine Zeile oder Karte ist immer ganz eine Tür
   und enthält keinen Knopf. Das Ziel ist genau ein Datensatz; links ist er danach markiert.
3. **«Jetzt» ist eine Liste mit Gewicht, keine zweite Bedienung.** Die oberste Aufgabe ist grösser und zeigt
   ihren Zustand (frei · Zeit läuft · wartet), handelt aber nicht. Ein Tippen öffnet den Datensatz, an dem sie
   erledigt wird. Ein Widerspruch zur einen Quelle ist das nicht, denn die Aufgabe ist eine Ableitung aus dem
   Datensatz und zeigt auf ihn wie ein Lesezeichen.
4. **Scannen ist ein Weg.** In der Suche öffnet ein Scan den Datensatz, an dem man mit dem Ding handelt: Liegt
   das Stück in einem laufenden Auftrag, ist das der Auftrag, sonst das Stück. Beim Erfassen ist der Scan ein
   Teil der Handlung (Verifikation) und gilt schon: Kam man über den Scan, beginnt die Erfassung bei diesem Stück.
5. **Jeder Datensatz ist gleich gebaut.** Oben der Kopf mit Symbol, Titel, Türen in der Unterzeile und ⋯, dann
   das Zustandsbild, höchstens 4 Zahlen, Etiketten und **höchstens ein Hauptknopf**. Steht dort kein Knopf,
   sagt eine Zeile, wer dran ist oder worauf es wartet. Darunter folgen die zugeklappten Abschnitte.
6. **Der Hauptknopf ist die nächste Handlung, die jetzt mir gehört.** Er heisst immer Verb + Sache
   («Befund erfassen», «Kalibrierung starten», «Offerte freigeben», «Mahnen») und ist immer gefüllt. Alle
   anderen Handlungen des Datensatzes liegen im ⋯ des Kopfs. Was nur einen Abschnitt betrifft (Antworten,
   Kommen/Gehen, Verteilen), steht in diesem Abschnitt.
7. **Ein Etikett zeigt einen Zustand und handelt nie.** Es darf eine Tür sein (Woche, Vorlage, Dokument), mehr
   nicht. Dasselbe gilt für Wörter in einem Satz ausserhalb des Vorlage-Editors.
8. **Was keinen eigenen Datensatz hat, ist ein Abschnitt seines Datensatzes.** Die Zahlung ist «Geld» am Auftrag,
   so wie die Belegnummer im ERP ein Name ist. Ein Treffer, ein Kopf, ein Knopf.
9. **Die Suche findet und öffnet; das «+» legt an und spricht.** Die Suche (Ctrl K, unten am Handy) liefert
   Datensätze, Ansichten, Listen und Hilfe und führt nichts aus. Eine Frage reicht sie ins Gespräch weiter. Das
   «+» ist der eine Ort für Neues (Auftrag, Person, Vorlage, Artikel, Verkauf ab Lager) und für das Gespräch.
10. **Zeigen darf man vieles, ändern nur an einem Ort.** Dieselbe Angabe darf als Ableitung mehrfach erscheinen
    (Termine in «Danach», an der Person und in der Woche; Geld in der Zahl im Kopf und im Abschnitt). Die
    Wahrheit liegt einmal im Log, die Handlung einmal am Datensatz. Der Wächter zählt Knöpfe, nicht Anzeigen.

---

## 3 · Abwägungen

**Was es in der Werkstatt kostet (Handschuhe, Handy):**

| Weg | vorher | nachher |
|---|---|---|
| Aufgabe nehmen | Jetzt «Nehmen» (1) | Karte (1) → «Nehmen» (2) |
| Danach erfassen | Jetzt «Erfassen» (1) | Karte (1) → «Befund erfassen» (2) |
| Über das Etikett am Stück | Suche → Scan → Stück → ? (kein Knopf am Stück) → Auftrag → Knopf → in der Erfassung **noch einmal** scannen | Suche → Scan → Auftrag → «Befund erfassen»; die Erfassung beginnt beim gescannten Stück |

- Der Weg über «Jetzt» kostet **1 Tipp mehr je Aufgabe**. Werkstatt-Sicht (Ruedi): «Ein Tipp mehr ist nichts,
  wenn der Knopf immer am selben Ort sitzt, gross, oben im Auftrag.» Dafür sieht man am Auftrag, welches
  Stück, welcher Termin und ob eine Gegenprüfung hängt, also das, was die Karte nicht zeigen kann. Mit
  Handschuhen zählt die feste Stelle mehr als der gesparte Tipp.
- Der Scan-Weg wird **kürzer** als vorher: Es gibt keinen Umweg über das Stück und keinen zweiten Scan. Für die
  Halle ist das der Hauptweg, der Weg über «Jetzt» der zweite.
- Kommen und Gehen gibt es nicht mehr in der Suche. Kosten: zweimal am Tag ein Tipp auf «seit 07:12» (Tür zur
  Zeit an der eigenen Person). Wir halten das für vertretbar; mit dem Badge am Hallen-Tablet (r9-ux §3) entfällt es.
- Wer am Desktop viel tippt, kann mit Ctrl K nichts mehr anlegen («neu auftrag»). Das «+» steht direkt neben dem
  Suchfeld. Verworfen haben wir einen «Neu …»-Treffer als Tür zum «+»: Er wäre regelkonform, gäbe aber dem Neuen
  zwei Eingänge, und genau das stört den Inhaber.
- Ein Einwand des Red Teams: «Wird ‹Jetzt› ohne Knöpfe nicht bloss eine Liste?» Ja, und genau das soll es sein.
  Das Gewicht der obersten Karte bleibt, und der Zustand (Zeit läuft, wartet, KI vorbereitet) steht darauf. Ein
  zweiter Einwand: Das Stück im laufenden Auftrag hat keinen Hauptknopf mehr, sondern die Zeile «Handeln im
  Auftrag …». Das ist eine Tür im Kopf, kein Knopf; die Regel bleibt rein.
- **Offen:** Das ⋯ wird zum Sammelort für seltene Handlungen (Fassung übernehmen, Ändern, Etikett, Akte). Das ist
  gewollt, die Handlungen sind aber weniger sichtbar. Für «Fassung n übernehmen» sagt das Etikett im Kopf, dass
  es sie gibt.

---

## 4 · Änderungen (priorisiert, alle gebaut)

1. **«Jetzt»-Karte ohne Knöpfe**: Die ganze Karte ist eine Tür (›, Fokus mit der Tastatur, Enter) und zeigt
   ihren Zustand (frei · Zeit läuft · wartet · KI vorbereitet). Der geöffnete Datensatz ist links markiert (Karte
   und Zeilen). Weg sind Scannen, Erfassen, Nehmen, Gegenprüfen, Starten, Ansehen, Vorschlag öffnen, Antworten
   und «Auftrag». (`ui1.js` `vJetzt`, `nowCard`, `nowHeld`, `taskTarget`)
2. **Zahlung ist ein Abschnitt des Auftrags**: Der eigene Datensatz ist weg (`vBeleg`). Die Zahlung zu öffnen
   führt zum Auftrag mit aufgeklapptem «Geld» (Stufen, Nummer, fällig, Mahnstufe, Positionen, Marge).
   **Mahnen** ist der Hauptknopf am Auftrag; damit ist der Bug behoben, dass die Mahn-Aufgabe ins Leere zeigte.
   In der Suche ist der Auftrag der Treffer für «Rechnung», «Offerte» oder «Zahlung». (`app.js` `open`, `ui1.js`)
3. **Hauptknopf einheitlich**: «‹Schritt› erfassen» statt «Scannen» oder «Erfassen», «Offerte freigeben» statt
   «Offerte ansehen», «Nehmen» mit Symbol. «Ändern» (der einzige graue Hauptknopf) ist ins ⋯ gewandert.
4. **Scannen in der Suche öffnet den Auftrag**, wenn das Stück darin läuft. Die Erfassung beginnt bei diesem
   Stück. Ein Stück im laufenden Auftrag zeigt im Kopf «Handeln im Auftrag …». (`app.js` `palScan`, `cap`;
   `ui3.js` `openCap`; `ui2.js` `vStueck`)
5. **Suche ohne Handlungen**: Kommen/Gehen, «Mail an …», «Neu …» und Verkauf ab Lager sind weg. Die Gruppen
   heissen jetzt Datensätze · Öffnen (Woche, Lernpfad, Tour) · Listen · Frage. Im leeren Feld stehen «Zuletzt»
   und «Ansichten». Eine Frage geht ins Gespräch im «+». (`ui3.js` `palItems`, `vPal`; `app.js` `askInChat`)
6. **«+» = Neues**, neu auch «Verkauf ab Lager» (wer verrechnen darf). (`ui3.js` `newChips`)
7. **Etikett handelt nie**: «Fassung n vorgeschlagen» öffnet die Vorlage; das Übernehmen liegt im ⋯ (nur für
   leitende Personen). Die Wörter der Artikel-Spezifikation sind Text und keine Knöpfe mehr. (`ui1.js`, `ui2.js`,
   `ui3.js` `vMenu`)
8. **⋯ sammelt die übrigen Handlungen**: Etikett (das QR-Symbol im Kopf ist weg), Akte als PDF (der Abschnitt
   ist weg), Ändern (nur für die verantwortliche Person und nicht, solange eine Fassung wartet).
9. **Mail nur über die Eingabe an der Person**: Das `mailto:`-Symbol ist weg. Das Telefon bleibt als Weg nach
   aussen (Anruf).
10. «1 Fassung wartet» im Inhaber-Kopf von «Jetzt» ist eine Tür; Enter öffnet auch eine Karte, die den Fokus hat.
11. Die Tour folgt: Schritt 1 (Karte → Hans → «Öffnen»), Schritt 4 (Karte → «Nehmen»), Schritt 11 (Karte →
    «Kalibrierung starten»).

Unverändert sind `vorlage.js`, `lern.js` und `core.js` (geprüft mit `cmp`). Geändert habe ich `app.js`,
`ui1.js`, `ui2.js`, `ui3.js`, `style.css` (Block «r12» am Ende) und `tour.js`, dann neu gebaut mit `build.py`
(`erp-proto2.html`, 287'653 Byte).

---

## 5 · Tests

| Test | d (1280) | m (390) | angepasst |
|---|---|---|---|
| test1 Tour, 12 Schritte | bis zum Ende; einzige Meldung ist die absichtlich blockierte Schrift `ERR_FAILED` | ebenso | – |
| test2 ganzer Ablauf von Hand | Auftrag abgeschlossen, bezahlt, 13.5 h, F4, Auftrag 690 mit Vorschlag 4; keine Fehler | ebenso | `now-main` → `now-card` + `mainbtn` (Karte öffnet, Knopf am Datensatz); Schritt 1 über `anl-open` an Hans |
| test3 frei erkunden | 67 Datensätze (Zahlungen öffnen den Auftrag), keine Fehler | ebenso | – |
| test4 Vorlage bearbeiten | F1, Entwurf «wartet», 0 select, keine Fehler (wie r10) | ebenso | Artikel ändern über ⋯ statt über ein Wort |
| test5 Artikel & Nummer | F1 gesperrt · F2/F3 aufbrauchen · F4 gilt, neue Nummer 100000701, keine Überbreite | ebenso | «Ändern» über ⋯ |
| test6 Lernpfad | A und B ohne Fehler | ebenso | – |

Keine Prüfung ist schwächer geworden. Die Anpassungen gehen nur den neuen Weg, die Endzustände sind dieselben.

**Eigener Wächter** `r12feed/check.js` (d und m): Er meldet jede Handlung in der linken Spalte (alles ausser
Türen), mehr als einen Hauptknopf im Kopf, Handlungen unter den Treffern der Suche, JS-Fehler,
`scrollWidth > Breite` und `<select>`. Durchlaufen werden alle 5 Personen: Jetzt → Karte → «Nehmen» und dazu
7 Suchwörter.
- Nachher: **0 Verstösse, 0 Fehler** (d und m).
- **Gegenprobe** am alten Prototyp: 13 Verstösse je Breite (prop, take, startFrist links; Suche «Gehen», «Neuer …»,
  «Verkauf ab Lager»). Der Wächter schlägt also an.

**`r12feed/scanflow.js`** (d und m), ohne Fehler: Ruedi nimmt; Scan in der Suche → Auftrag 100000690 mit
«Befund erfassen» → Erfassung beim gescannten Stück (Phase Antwort). Ein Stück im laufenden Auftrag zeigt
«Handeln im Auftrag Heukrananlage Keller». Die Frage «offene rechnungen geld» landet im «+» mit Antwort.

**Screenshots** (`r12feed/`): `vor-*` und `nach-*`, je d und m: `1-ruedi-jetzt`, `2-ruedi-auftrag`,
`3-ruedi-genommen`, `3b-…-jetzt-genommen`, `4-sandra-mahnen` (vorher ohne Knopf, nachher «Mahnen»), `5-hans`,
`6-stueck`, `jetzt-<Person>`; nur nachher: `7-scan-auftrag`, `8-scan-erfassen`, `9-stueck-im-auftrag`,
`10-frage-im-plus`.

## 6 · Für das echte ERP (nur Hinweis, nicht gebaut)

`feed-panel.tsx` hat «Nehmen» an der obersten Aufgabe im Feed (`TakeButton`). Nach diesen Regeln wandert es an
den Schritt bzw. den Datensatz, und die Zeile bleibt eine Tür. Der Scan im Suchfeld («Datensatz scannen»)
passt schon zu R4. Ob er bei einem Stück im laufenden Auftrag den Auftrag öffnen soll, ist eine Entscheidung
für den Inhaber.
