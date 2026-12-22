# Expertenrunde 22.12.2026 – Befunde aus drei Testläufen mit Claude in Chrome (E11–E14)

> Protokoll einer Runde (kein Ist-Stand). Grundlage: drei automatische Testläufe auf Dev (Stand `fa91f622`), 58 Punkte.
> Auftrag des Inhabers: nicht jeden Punkt umsetzen, sondern fragen, ob er einen guten Grund hat. Am Tisch: UX, Lager,
> Planung, Treuhand, Architektur. Geändert wurde noch nichts; Aufwände sind geschätzt.

## Kurz

1. **Nacharbeit (S1, S2, S3)**: drei Befunde, eine Ursache. Der Server erlaubt es, die Oberfläche zeigt keinen Knopf.
   Dazu **N1**: ein von Hand gesperrtes, abgeschlossenes Stück hält den Auftrag für immer offen.
2. **Strasse fehlt auf jedem Papier des Geldes (G3)**: `money.addressee` schneidet sie weg, seit E4, auch auf der Produktion.
3. **Entwürfe gehen still verloren (G1, G2)**, und die Freigabe schweigt, wenn eine Angabe am Schritt fehlt.
4. **Anmelde-Link im Verlauf (G13)**: ein alter Eintrag auf Dev; seit 14.12. behoben. Produktion nicht geprüft.
5. **Teil 2 lief nicht als Schlosser**: die sieben Fähigkeiten waren 30 Sekunden vor der Anmeldung wieder gesetzt.
   Darum stimmt «der Mitarbeiter sieht zu viel Geld» nur zum Teil (G9).
6. **Die Grundfrage (H15)**: der Auftrag ist falsch gereiht, nicht falsch gestaltet. Die Arbeit beginnt am Handy erst nach
   1'517 px. Eine eigene Oberfläche für die Halle ist verworfen.

---

## Gruppe 1 – S1 bis S23 (Schritte, Prüfen, Womit, Schluss)

Stand: `claude/e15` 4c2cf419. Dev nur gelesen (Aufträge 100000291, 100000295, Vorlage 100000290, Stücke 100000284, 292, 293, 308).
Reproduktion der Fachschicht: `runde/g1_repro.py` (`cd backend && PYTHONPATH=. python …/g1_repro.py`) – sie zeigt den Server.
Was die Oberfläche tut, ist am Code gelesen und mit den Dev-Daten abgeglichen, **nicht im Browser nachgestellt**.
Pfade: O = `frontend/src/components/erp/order`, T = `…/template`, P = `…/piece`, B = `backend/app`. Aufwand geschätzt, mit Test.

**Kurz:** Fehler: S1, S2, S3, S4, S13, S15 (Formular), S17 (Feld), S20, S22, dazu N1. S1 und S3 haben EINE Ursache: der Server erlaubt es, die Oberfläche zeigt keinen Knopf.
S1 nie ohne N1 ausliefern. Entscheid des Inhabers: nur S11.

---

### S1 – Nacharbeit ohne Knopf
1. **Tatsache:** stimmt. `O/order-steps.tsx:84` nimmt nur `state === 'next'`, `:122` zeigt den Knopf nur dafür. Ein Stück in Nacharbeit heisst `rework`.
   Server: `done_problem` → `None`, `Progress.at` zählt `rework` mit, die Aufgabe `step:100000291:2` wird angeboten. Reproduziert; ein zweites Nein sperrt richtig (T4). `test_e11_pruefen` deckt nur den Server ab, darum blieb es unentdeckt.
2. **Verteidigung:** keine. R32 gibt den Schritt ausdrücklich zurück. Der Kommentar in der Oberfläche beschreibt es auch so.
3. **Gegenrede:** UX: Die Aufgabe sagt «Schweissen», am Datensatz geht nichts. Planung: Heute bleibt nur Zurücknehmen oder Sperren von Hand – beides verfälscht das Protokoll.
4. **Urteil: Fehler** (der schwerste der Gruppe; nur Oberfläche).
5. **Lösung:** Der Server sagt je Einheit `may_do` (= `done_problem is None`), die Oberfläche filtert danach. Dieselbe Änderung löst S3. 1 h mit Test, der jede Einheit mit `done_problem None` auch als erledigbar verlangt. Nur zusammen mit N1.

### S2 – Stückwahl fehlt, das Nein landet auf 294
1. **Tatsache:** stimmt. `DoneForm` (`O/order-steps.tsx:198`) zeigt die Wahl erst ab zwei Stücken in `next`; 293 war in Nacharbeit und fiel heraus. «Ohne Scan» nahm still 294. Dev: Nein an 293 um 05:58:02, Nein an 294 um 05:58:42, später berichtigt.
2. **Verteidigung:** Eine Wahl mit einer Möglichkeit ist keine. Mit Scan ist das Stück das in der Hand.
3. **Gegenrede:** UX und Lager: Ein Formular, das eine Prüfung festhält, muss sagen, woran.
4. **Urteil: Fehler** (Folge von S1, plus eigener Mangel: das Stück wird nie genannt).
5. **Lösung:** Kopf des Formulars immer «Schweissen erledigen | Stück 100000294», auch nach Scan; Stücke in Nacharbeit stehen in der Wahl mit «Nacharbeit». Dazu `key={piece}` am Formular (N2). 0.5 h. Keine Warnung nötig.

### S3 – Weiterarbeiten vor der Prüfung
1. **Tatsache:** stimmt. Stand `wait`; `done_problem` → `None`, `early` → `[2]` (Abweichung würde geschrieben). Kein Knopf (gleiche Zeile wie S1), und `Progress.at` lässt `wait` bewusst weg → keine Aufgabe, kein «Nehmen». Dev 100000295: Schritt 3 `wait`, Aufgabe leer.
2. **Verteidigung:** R33 sagt «wartet». Dass das ERP dort niemanden hinschickt, ist richtig.
3. **Gegenrede:** R34 sagt «wird nicht abgewiesen». Planung: Ist der Prüfer weg, wird grundiert – dann soll es im Protokoll stehen. Architektur: Der Server kann es, getestet; nur der Zugang fehlt.
4. **Urteil: Fehler** beim Knopf, **so lassen** bei der Aufgabe.
5. **Lösung:** `may_do` aus S1 gilt auch für `wait`; daneben sichtbar: «Die Prüfung von «Schweissen» fehlt noch – es wird als Abweichung vermerkt.» Keine Aufgabe, darum auch keine eigene Zeitzuordnung – hinnehmen. 0.5 h zusätzlich.

### S4 – «frei 0 m | fehlt 0.6 m», wenn alles zugeschnitten ist
1. **Tatsache:** stimmt. `B/services/uses.py:435` setzt den Vorrat auf leer, wenn am Schritt niemand dran ist, `:447` schreibt trotzdem `need_line(…, 0, …)`. Der Rest von 100000284 ist 3.6 m. `missing` ist dabei falsch gesetzt = grau, aber der Text behauptet das Gegenteil.
2. **Verteidigung:** Den Vorrat nicht zu rechnen, wenn ihn niemand braucht, ist sparsam.
3. **Gegenrede:** Lager: «fehlt» löst eine Bestellung aus. Eine nicht gerechnete Zahl darf nicht als 0 dastehen.
4. **Urteil: Fehler.** Derselbe Zweig trifft auch einen Auftrag unter Schloss T2 – dort liest es sich als echter Mangel.
5. **Lösung:** ohne offene Einheit keine Zeile (`line` leer); die Menge steht daneben ohnehin. 0.5 h. Fällt weg: ein falscher Satz.

### S5 – 0.6 m je Stück oder total?
1. **Tatsache:** Je Stück (`content.steps.<i>.uses.quantity`). Es steht nirgends am Auftrag; die Menge steht dafür doppelt («0.6 m …» und «gebraucht 0.6 m», `O/order-uses.tsx:51–53`).
2. **Verteidigung:** Erledigt wird je Stück, also ist die Menge je Stück die, die man abmisst. R39 verlangt keine Summe.
3. **Gegenrede:** Lager: Bei 3 Stücken und 1 m frei sagt die Zeile «genug» und fehlt erst beim zweiten Stück.
4. **Urteil: lohnt.**
5. **Lösung:** «je Stück 0.6 m», danach «gebraucht 1.8 m | frei 18 m» für die noch offenen Stücke (Menge × `len(prog.at(n))`); `missing` ebenso. Das Erledigen prüft weiter je Stück. 1 h, zusammen mit S4.

### S6 – zwei Grund-Felder
1. **Tatsache:** stimmt: «Grund» (`O/order-steps.tsx:203`) und «Grund ohne Scan» je Material (`O/order-uses.tsx:118`). Die 6–7 Klicks sind Folge des Tests ohne Kamera; die Anleitung verlangt immer «Ohne Scan».
2. **Verteidigung:** Zwei Tatsachen (Stück, Quelle), beide mit Pflichtgrund (R10, R57, Entscheid 21.12.2026). Der Aufwand ohne Scan soll spürbar sein; mit Scan bleiben Stück, Stange, Erledigen.
3. **Gegenrede:** UX: Der Grund ist derselbe («Kamera defekt»). Zweimal tippen bringt «x».
4. **Urteil: lohnt** (ein Feld), die Klickzahl: **Anleitung**.
5. **Lösung:** EIN Feld «Warum ohne Scan?», gezeigt, sobald etwas ohne Scan ist; die Oberfläche schreibt den Satz an beide Tatsachen. Server unverändert. 1 h. Fällt weg: ein Feld je Material.

### S7 – Kamera sofort an
1. **Tatsache:** teils. Kamera startet sofort: ja. Kein sichtbarer Schliessen-Knopf: ja; Klick daneben und Esc schliessen (`components/scan/scan-dialog.tsx:52, 183`). «Nummer tippen nicht sichtbar»: am Code nicht belegt – das Suchfeld ist immer im Dialog.
2. **Verteidigung:** Wer «scannen» drückt, will die Kamera; ein Zwischenschritt kostet bei jedem Scan.
3. **Gegenrede:** UX: Am Handy füllt der Dialog das Bild, es gibt kein Esc und kaum ein «daneben».
4. **Urteil:** Kamera **so lassen**, Schliessen **lohnt**.
5. **Lösung:** ein ✕ in die Ecke gegenüber der Taschenlampe. 0.5 h.

### S8 – Rückgängig, Zurücknehmen, Berichtigen
1. **Tatsache:** stimmt. Bis 60 s «Rückgängig» ohne Grund, danach «Zurücknehmen» mit Grund; «Berichtigen» gilt einer Antwort, nicht dem Schritt.
2. **Verteidigung:** Ein Vertipper soll nichts kosten, eine alte Tatsache einen Grund. Berichtigen (R30) und Zurücknehmen sind verschiedene Dinge.
3. **Gegenrede:** UX: «Rückgängig» und «Zurücknehmen» sind dieselbe Handlung mit zwei Namen.
4. **Urteil: so lassen**; das Wort angleichen, wenn die Datei offen ist.
5. **Lösung:** beide Male «Zurücknehmen», nach 60 s mit Grund. 0.1 h.

### S9 – «5 von 9 erledigt»
1. **Tatsache:** stimmt. `Progress.count` zählt Stücke × Schritte, nur erledigt oder «nicht nötig». Reproduziert: (5, 9), obwohl alle drei Stücke einen Schluss haben. Dieselbe Zahl in «Jetzt» (`services/now.py:37, 70`) und an der Auftragsliste (`routers/orders.py:68`).
2. **Verteidigung:** Als Mass der Arbeit ist Stücke × Schritte genauer als Stücke. An gesperrten Stücken wurde wirklich nicht alles getan.
3. **Gegenrede:** UX: «9 was?» Planung: Ein fertiger Auftrag darf nicht halb fertig aussehen.
4. **Urteil: lohnt** – das Bleiben bei 5 ist Teil von N1 (**Fehler**).
5. **Lösung:** N1 bringt «Fertig». Dazu «5 von 9 Arbeitsgängen» bzw. nach dem Schluss «Fertig – 1 gut, 2 gesperrt». 0.5 h. Keine zweite Zählung.

### S10 – «prüft jemand anderes»
1. **Tatsache:** stimmt für das Sichtbare; der Grund steht im Hover (`O/order-steps.tsx:114`, `check_problem`). Am Handy gibt es keinen.
2. **Verteidigung:** Infotexte im Hover sind Hausregel.
3. **Gegenrede:** UX: Das ist kein Infotext, sondern der Grund, warum mein Knopf fehlt (R84).
4. **Urteil: lohnt.**
5. **Lösung:** Den Satz des Servers sichtbar zeigen und die Fähigkeit nennen: «Das prüft jemand anderes mit «Schweissen» – nie, wer es gemacht hat.» Die Worte «Wartet auf die zweite Person.» daneben fallen weg. 0.5 h.

### S11 – vier Augen
1. **Tatsache:** Der Ablauf stimmt, Tor T3 ist nicht kaputt. `Progress.doers` enthält nur, wer «erledigt» schrieb. `checking.correct` (`B/services/checking.py:162`) prüft T3 nur bei «jemand anderes». Dev, Stück 294: Mitarbeiter schweisst; Admin berichtigt «Naht» 06:03:35, prüft «Spaltmass» 06:03:48. Reproduziert: T3 lässt den Admin zu, den Macher weist es ab.
2. **Verteidigung:** R33 schliesst aus, «wer den Schritt erledigt hat» – der Admin hat nicht geschweisst. Es sind zwei verschiedene Prüfpunkte, die Berichtigung steht mit Name und Grund im Protokoll. In einem Betrieb mit einem oder zwei Prüfern blockiert jede Verschärfung oft das Stück.
3. **Gegenrede:** Qualität (ISO 9001): Wer aus «Nein» ein «Ja» macht, gibt selbst ein Urteil ab; danach sieht den Schritt niemand mehr mit frischem Blick. Zudem darf heute **jedes** Personal eine Antwort «wer es macht» berichtigen, ohne Fähigkeit des Schritts.
4. **Urteil: Entscheid des Inhabers.**
   - **A so lassen** – Protokoll genügt. 0 h.
   - **B Berichtigen zählt als Machen**: wer eine Antwort «wer es macht» berichtigt, prüft diesen Schritt am selben Stück nicht mehr. 1 h.
   - **C** eine Antwort «wer es macht» berichtigt nur, wer sie gab, oder wer die Fähigkeit hat. 0.5 h.
   - **Empfehlung: A**; B erst, wenn eine Norm oder ein Kunde Prüfer verlangt, die den Schritt nie berührt haben.
5. **Lösung:** nach Entscheid.

### S12 – Nachweis rückwirkend
1. **Tatsache:** stimmt. `B/services/proofs.py:135` misst jede Tat an den **heutigen** Regeln (`proof_skills` ohne Beginn). Getroffen werden nur Stücke ohne Schluss.
2. **Verteidigung:** Ableitung statt Spalte; streng ist die sichere Seite; «Bestätigen» mit Grund löst es. Wer die Regel einträgt, weil sie schon immer galt, will genau das.
3. **Gegenrede:** R47 redet vom gültigen Dokument am Tag der Tat, nicht von einer Regel, die es noch nicht gab. Planung: Ein Eintrag in den Stammdaten hält unerwartet alle laufenden Aufträge an.
4. **Urteil: lohnt.**
5. **Lösung:** der Eintrag merkt sich seinen Tag (`since` im vorhandenen JSON, vom Server gesetzt), `findings` zählt erst ab dann; kein Feld, keine Migration, ohne Tag gilt wie bisher. 1–1.5 h.

### S13 – gesperrt zeigt «Zum Kunden»
1. **Tatsache:** stimmt. `O/order-finish.tsx:90`: `useState(u.targets[0])` – einmal gesetzt, nach dem Sperren nicht nachgezogen. Der Server wiese die Buchung ab (T5), falsch gebucht wurde nichts (Dev: beide «bleibt»).
2. **Verteidigung:** keine für die Anzeige; das Tor hielt.
3. **Gegenrede:** UX: Bei nur einem Ziel gibt es keine Wahl – bis zum Neuladen kommt man nicht weiter.
4. **Urteil: Fehler.**
5. **Lösung:** `const target = u.targets.includes(picked) ? picked : u.targets[0]`. 0.25 h.

### S14 – Abschliessen fehlt, zwei gleiche Symbole
1. **Tatsache:** stimmt. Statt des Knopfs steht der Satz (`:101, 108`). «Konformitätserklärung erstellen» (`:162`) und «Prüfprotokoll erstellen» (`:222`) tragen dasselbe Symbol ohne Wort; das erste liegt direkt unter dem Satz, der das zweite verlangt.
2. **Verteidigung:** Ein Knopf, der nichts tun kann, steht nicht da; der Satz sagt, was fehlt. Eine KE ohne Unterschrift gilt nicht, der Fehlklick ist harmlos.
3. **Gegenrede:** UX: Der Satz nennt einen Knopf, daneben liegt ein anderer. Zwei verschiedene Papiere brauchen ein Wort.
4. **Urteil:** fehlender Knopf **so lassen**; Symbole **lohnt**.
5. **Lösung:** Beide Papier-Knöpfe tragen ihr Wort; die KE erscheint erst, wenn das Prüfprotokoll nicht mehr fehlt. 0.5–1 h.

### S15 – Berichtigte Antwort
1. **Tatsache:** stimmt. Neueste Antwort zuoberst (`services/steps._answers_out`). Das Formular bleibt offen: `CorrectForm` hat kein `onDone` (`O/order-steps.tsx:294`) und hängt danach an der ersetzten Antwort; nochmals senden → 409.
2. **Verteidigung:** Neueste oben ist richtig – es ist die gültige.
3. **Gegenrede:** UX: Offenes Formular heisst «hat nicht geklappt».
4. **Urteil:** Formular **Fehler**; Reihenfolge **Anleitung falsch** («darunter»).
5. **Lösung:** nach Erfolg schliessen. 0.25 h.

### S16 – «Gefunden» ohne Los
1. **Tatsache:** stimmt. Das Feld gibt es nur beim Lieferanten (`P/article-stock.tsx`, `{supplier && … lot}`); `_incoming_problem` verlangt es nur dort. Der Server nähme ein Los bei jeder Herkunft an.
2. **Verteidigung:** Bei der Inventur ist das Los oft unbekannt; ein Pflichtfeld erzeugt erfundene Lose. R12 meint den Eingang vom Lieferanten.
3. **Gegenrede:** Lager: Beim Anfangsbestand steht die Charge meist auf der Stange – genau die 1000 Artikel der ersten Inventur. Ohne Los findet ein Rückruf («Wo steckt das Los») sie nie.
4. **Urteil: lohnt** (freiwillig, nicht Pflicht).
5. **Lösung:** Feld «Los / Charge-Nr.» bei Rückverfolgung Los für jede Herkunft, Pflicht nur beim Lieferanten; sonst Hinweis «Leer, wenn unbekannt.» 0.5 h, nur Oberfläche. **Vor der Erstinventur**, denn ein Los nachtragen geht nicht.

### S17 – Vorlage freigeben
1. **Tatsache:** halb. **Falsch freigegeben wurde nichts:** Fassung 1 von 100000290 hat die Frage «Naht i. O.?» und an der Presse keine Menge. Das Tor nennt die erste Lücke, und `gap_fields` (`B/domain/template.py:192`) prüft den Schluss vor den Schritten (reproduziert: beide Lücken gefunden, nur der Schluss genannt); eine Menge am Betriebsmittel prüft danach `uses.assert_release`. Satz über dem Knopf: stimmt – `T/template-flow.tsx:119` reicht nur `content.steps.*` ans Feld, der `error` von `FinishChoice` (`:80`) ist damit tot.
2. **Verteidigung:** Eine Lücke nach der anderen ist einfacher als eine Wand roter Sätze.
3. **Gegenrede:** UX: Dann aber von oben nach unten und am Feld – der Platz dafür ist schon gebaut.
4. **Urteil: Fehler** (klein, nur das Feld). Eine Lücke auf einmal: **so lassen**.
5. **Lösung:** auch `content.finish*` an `onError`, im Satz über dem Knopf ausnehmen; in `gap_fields` den Schluss hinter die Schritte. 0.5 h.

### S18 – Presse unter «Enthält»
1. **Tatsache:** stimmt. `uses.contains` (`:399`) liefert Material und Betriebsmittel; `P/piece-detail.tsx` hat nur den Titel «Enthält», daneben steht «belegt».
2. **Verteidigung:** Womit gefertigt wurde, gehört in den Lebenslauf (Rückruf bei defekter Maschine).
3. **Gegenrede:** Lager: Eine Presse steckt nicht in der Konsole.
4. **Urteil: lohnt** (falsches Wort, richtige Daten).
5. **Lösung:** Zeilen ohne Menge unter «Gemacht mit»; nur Oberfläche. 0.25 h. Am Betriebsmittel umgekehrt «Gebraucht für» statt «Steckt in».

### S19 – gesperrte Fassung «frei bei uns»
1. **Tatsache:** stimmt (100000308 `free`). Der Stand kommt aus den Marken am Stück (`domain/piece.state`), nicht aus der Fassung; gesperrt wird beim Greifen, Verbauen, Hinausgeben (T10, R26).
2. **Verteidigung:** R14 definiert «frei» ohne Fassung, das Stück selbst ist in Ordnung und oft umbaubar. Kein zweiter Sperrgrund am Stück.
3. **Gegenrede:** Lager: Der Bestand zählt es (`pieces.stock:286`) – zehn unbrauchbare Teile verhindern «Nachbestellen». `uses.candidates:107` schlägt es sogar vor, T10 weist es danach ab (am Code gelesen, nicht nachgestellt).
4. **Urteil: lohnt.** Stand so lassen, Bestand und Vorschlag nicht.
5. **Lösung:** `stock` und `candidates` lassen Stücke gesperrter Fassungen weg; am Stück der Zusatz «Fassung gesperrt». `free_by_version` nicht anfassen (daran hängt «aufbrauchen»). 1.5 h.

### S20 – «Fassung 2 gilt.»
1. **Tatsache:** stimmt. `T/template-flow.tsx:109` schreibt die jüngste Nummer, ohne den Stand zu lesen; Dev: Fassung 2 `waiting`. Auch der Kopf (`T/template-detail.tsx:75`) sagt von ihr «nach ihr laufen neue Aufträge» – falsch. Kein Bestätigen-Knopf: richtig, der Tester gab sie selbst frei (T9); der Grund steht nur im Hover.
2. **Verteidigung:** Bis E11 galt die jüngste immer. Die Aufgabe für «Konstruieren» entsteht richtig.
3. **Gegenrede:** Planung: Wer das liest, legt den Auftrag im Glauben an, die neue Fassung gelte.
4. **Urteil: Fehler** (falsche Aussage).
5. **Lösung:** Satz aus dem Stand: «Fassung 1 gilt. Fassung 2 wartet auf die Bestätigung einer anderen Person mit «Konstruieren».»; Kopf ebenso. 0.5–1 h.

### S21 – «Prüfmittel» immer
1. **Tatsache:** stimmt, an jedem Prüfpunkt jeder Form (`O/order-checks.tsx:89`), als «(freiwillig)».
2. **Verteidigung:** Entscheid des Inhabers (E11, Punkt 4): freiwillig scannen. Nötig für «Messmittel ausser Toleranz – welche Antworten?» (Zielbild Fall 58).
3. **Gegenrede:** UX: Bei Ja/Nein, Text, Foto und Unterschrift misst niemand. Qualität: Eine Lehre (gut/schlecht) wäre Ja/Nein mit Prüfmittel – selten.
4. **Urteil: lohnt.**
5. **Lösung:** nur bei Form «Zahl» zeigen. 0.25 h. Fällt weg: ein Feld an vier Formen; der Entscheid bleibt.

### S22 – Protokoll ohne Einheit und Soll
1. **Tatsache:** stimmt. `B/services/finish_papers.py:161–169` druckt Wert und Urteil; `checks.soll_text` und `unit` gibt es und das ERP zeigt sie. Auch das Prüfmittel fehlt, obwohl `e13-schluss.md:109` es verlangt.
2. **Verteidigung:** keine; ein Prüfprotokoll ohne Soll belegt nichts.
3. **Gegenrede:** Treuhand/Kunde: Auf dasselbe Papier druckt `:172` die internen Gründe der Abweichungen wörtlich (auch «anders gemacht» = Kulanz).
4. **Urteil: Fehler.**
5. **Lösung:** «Spaltmass: 2.1 mm | Soll 2 mm −0.5 +0.5 | gut | Name», Prüfmittel, wenn genannt. 0.5–1 h. Die Abweichung bleibt (ISO 9001 8.7), gedruckt mit ihrem Wort aus `DEVIATIONS`; den freien Grund nur im ERP. Bereits erstellte Papiere bleiben, wie sie sind.

### S23 – «Freigegeben» trotz fehlender Unterschrift
1. **Tatsache:** stimmt. `domain/documents.status:167` kennt nur **angefragte** Unterschriften; die KE wird mit Block, aber ohne Anfrage abgelegt (`make_conformity:281`). Der Schluss rechnet selbst richtig (`conformity_of`) und hält.
2. **Verteidigung:** Freigegeben heisst «ein Mensch hat das Papier abgelegt»; viele Papiere mit Block werden auf Papier gezeichnet. Das Dokument listet offene Blöcke, der Auftrag zeigt «KE wartet auf Unterschrift».
3. **Gegenrede:** `docs/dokumente.md` Regel 7: «Gültig ist erst, was alle unterschrieben haben.» Kunde: Eine «freigegebene» KE geht versehentlich hinaus.
4. **Urteil: lohnt.**
5. **Lösung:** ein Wort mehr im Katalog: «Unterschrift offen», wenn ein Block des Papiers weder unterschrieben noch angefragt ist; abgeleitet, gilt auch für Verträge. 1–1.5 h; vorher prüfen, was `FREIGEGEBEN` liest (Senden, Lohn). Protokoll und Lieferschein ohne Block bleiben «Freigegeben».

---

## Selbst gefunden

- **N1 – Fehler, wichtig: ein von Hand gesperrtes, abgeschlossenes Stück hält den Auftrag für immer offen.** `ds.progress` kennt nur die Sperre aus der Prüfung (T4), der Schluss auch die Marke (`finish.is_blocked:95`). Dev 100000291: alle drei Stücke haben einen Schluss, trotzdem `finished: false`, und `step:100000291:2` wird weiter angeboten. Folgen am Code: `planning.closed` (`:193`) wird nie wahr → «Fertig bis» meldet sich weiter; «aufbrauchen, bis Auftrag N fertig ist» endet nie. Mit S1 allein käme sogar ein Knopf an einem abgeschlossenen Stück.
  **Lösung:** `progress(…, ended=…)`: ein Stück mit gültigem Schluss ist zu Ende (`finished` wahr, nicht in `at`, `done_problem` nennt es). 1.5–2 h mit Test.
- **N2 – Antworten bleiben beim Stückwechsel stehen** (`DoneForm` ohne `key`): die für A getippte Antwort geht an B. 0.1 h, mit S2.
- **N3 – `steps.done` fragt die Marke «gesperrt» nicht:** an einem von Hand gesperrten Stück liesse sich weiterarbeiten (nur gelesen). Mit N1 zusammen entscheiden: Satz «ist gesperrt» in `done_problem`.
- **N4 – Vorschlag aus gesperrter Fassung** (`uses.candidates`), siehe S19.
- **N5 – Für die Unterschrift der KE gibt es keine Aufgabe.** Es meldet sich nur «Abschliessen» (Lager), das ohne Unterschrift nicht geht. Eine Aufgabe für die bevollmächtigte Person wäre richtig, 1 h; ausserhalb der Liste, darum nur gemeldet.
- **Testanleitung:** «immer Ohne Scan» bläht die Klicks auf (S6); «die neue darunter» ist falsch (S15).

## Reihenfolge
1. N1 + S1 + S3 + S2/N2 (zusammen, 3.5–4 h) – 2. S13, S15, S4/S5, S20, S17, S22 (3–4 h) – 3. S16 vor der Erstinventur, S19 – 4. der Rest, wenn die Datei offen ist.

---

## Gruppe 2 – G1 bis G20

Stand: Code `claude/e15` (4c2cf419), Dev nur gelesen. Reproduziert mit Python-Funktionen der Fachschicht: G1, G3. G15 mit der
echten Schriftdatei gesetzt. Kein Browser, kein Server-Log. Aufwand = Schätzung.
Pfade: `fe/` = `frontend/src/components/erp/`, `be/` = `backend/app/`.

## G1 – «Fassung 1 freigeben» ohne Wirkung, ohne Satz
**Tatsache: stimmt.** Der Server weist ab, die Oberfläche unterdrückt den Satz am Knopf. `fe/template/template-flow.tsx`
(`Release`): `error && field !== 'reason' && !field?.startsWith('content.steps.')` – eine Lücke in einem Schritt steht nur
oben am Feld, ohne Hinscrollen. Reproduziert mit der Eingabe aus D1: «Schritt 1, Prüfpunkt 1: die Einheit fehlt (z. B. mm).»,
Feld `content.steps.0.checks.0.unit`; mit Einheit «h» geht es. «Zählerstand» war unschuldig. Die Anleitung nennt keine Einheit,
und das Feld «Einheit» (`template-steps.tsx`, `NumberSoll`) ist nicht als Pflicht markiert. Dass auf Dev genau diese 422 kam,
ist aus Eingabe und Code geschlossen (Server-Log nicht gelesen).
**Verteidigung:** «Jede Abweisung steht an ihrem Feld» (Leitbild) – richtig, solange man das Feld sieht.
**Gegenrede:** UX: Wer unten klickt, schaut unten hin. Architektur: Der Artikel macht es schon besser
(`article-release.tsx`, Satz als Schloss beim Knopf).
**Urteil: Fehler (blockiert).**
**Kleinste Lösung:** die Ausnahme `content.steps.` streichen (Satz immer auch beim Knopf), das Feld ins Bild scrollen,
«Einheit» als Pflicht markieren. 1 h. Löst den Satz-Teil von S17 mit.

## G2 – Entwurf von Artikel und Vorlage verloren
**Tatsache: stimmt.** Der Inhalt liegt in `useState(formOf(…))` (`template-detail.tsx`, `article-detail.tsx`);
`detail-pane.tsx` hängt die Seite je Nummer neu ein. Wechsel, Neuladen und ein übernommener Vorschlag löschen ihn still. Nur
der Name speichert vor der ersten Fassung selbst – das verstärkt den Irrtum.
**Verteidigung:** bewusst: `be/services/templates.py` «einen gespeicherten Entwurf gibt es nicht … Kopie neben der Fassung wäre
die zweite Wahrheit». Autosave gilt für Werte, die sofort gelten; eine Fassung gilt erst mit der Freigabe. Das bleibt richtig.
**Gegenrede:** Konstruktion: Eine Vorlage ist eine halbe Stunde Arbeit. Architektur: «lebt im Browser» heisst nicht «bis zum
nächsten Klick»; das «+» merkt seinen Entwurf im Browser (`frontend/src/lib/draft.ts`).
**Urteil: Fehler.** Der Server-Entscheid bleibt.
**Kleinste Lösung:** EIN Hook nach dem Vorbild `lib/draft`: Inhalt und Grundfassung je Nummer im Browser, weg mit Freigabe oder
«Verwerfen» (dieser Knopf muss auch vor der ersten Fassung stehen); gilt inzwischen eine neuere Fassung, ein Satz. 2–3 h. Keine
Tabelle, keine Warnung beim Verlassen. Grenze: nur auf diesem Gerät.

## G3 – Strasse fehlt im Adressblock
**Tatsache: stimmt, und es betrifft jedes Papier des Geldes.** `be/services/money.py:208` nimmt `address[1:]`, als stünde
zuerst der Name; `services/address.lines` liefert den Namen ausdrücklich nicht. Reproduziert: aus «Bahnhofstrasse 1 | 9000
St. Gallen» wird «9000 St. Gallen». Betroffen: Offerte, Rechnung, Proforma, Quittung, Gutschrift, Stornogebühr, Mahnung.
Der Zahlteil liest direkt und stimmt. **Zweite Folge:** Derselbe Text steckt im Fingerabdruck der Offerte
(`offers.fingerprint_of`): Ändert sich nur die Strasse, merkt es die Offerte nicht. Der Test übersah es, weil er die Adresse
als `["", "Neue Gasse 1"]` vorgibt (`test_offerte_schluss.py:983`) – die Form des Fehlers.
**Verteidigung:** keine.
**Urteil: Fehler (schwer, der Kunde sieht es).**
**Kleinste Lösung:** `[1:]` streichen; Test mit echter Anschrift über alle Papiere. 1 h. **Zu beachten:** offene, nicht
angenommene Offerten gelten danach als «verändert» und müssen neu gestellt werden; angenommene nicht. Schon gestellte Papiere
bleiben (eingefroren).

## G4 – Lieferschein ohne Adresse
**Tatsache: stimmt.** `be/services/finish_papers.py` `make_delivery`: nur `intro=["An <Name>."]`.
**Verteidigung:** `e13-schluss.md` zählt den Inhalt auf (Nummer, Artikel, Los, Inhalt, Datum) und nennt keine Anschrift; bei
Abholung braucht es keine.
**Gegenrede:** Lager: Der Lieferschein liegt beim Paket und sagt dem Fahrer, wohin.
**Urteil: lohnt.**
**Kleinste Lösung:** statt «An …» die Zeilen der **Lieferadresse** (Firma, z. H., Strasse, Ort). `money.billing` kennt die
Lieferadresse schon (`shipped`), gibt aber nur Land und PLZ heraus – sie dort als Zeilen mitgeben und wie die Rechnung
aufbereiten. 1–1.5 h. Keine Adresswahl am Auftrag dazubauen.

## G5 – Stücknummer fehlt auf der Rechnung
**Tatsache: stimmt.** Position 2 trägt das Stück 100000292 (Dev, `orders/100000291/money`), das Papier setzt nur `customs_sub`
(`be/services/invoices.py:378`, `:512`). `finish.line_pieces` liest dort niemand.
**Verteidigung:** keine – Entscheid S3 in `e13-schluss.md:12`: «Stücknummern auf Lieferschein und Rechnung». Der Hinweis im
Code (`order-lines.tsx:281`) behauptet es auch.
**Urteil: Fehler (Entscheid nicht gebaut).**
**Kleinste Lösung:** «Stück 100000292» in die leise zweite Zeile der Position; bei vielen die ersten fünf und «und n weitere
(Lieferschein)». 1 h mit Test.

## G6 – «Stücke» an der Position erst nach der Lieferung
**Tatsache: stimmt.** `order-lines.tsx` `LinePieces`: ohne geliefertes Stück `return null`.
**Verteidigung:** S3: zugeordnet wird erst nach dem Schluss; vorher gibt es nichts zu wählen («ein Knopf, der nie etwas tun
kann, steht nicht da»). Vergisst man es, hält T7 die Schlussrechnung mit Satz.
**Urteil: so lassen.** Ein Hinweis mehr wäre eine Zeile ohne Handlung an jeder Position. In der Anleitung einen Satz ergänzen.

## G7 – Kosten: Lücke genannt, daneben 0.00
**Tatsache: stimmt zur Hälfte.** `order-costs.tsx` zeigt «Material 0.00», «Bleibt 1200.00» und die Lücke zuunterst. «Arbeit
0:00 h 0.00» ist dagegen wahr: nichts gestempelt. Mit Stunden, aber ohne Lohnabrechnung käme der Satz «Stunden ohne Arbeitssatz»
(`costing._labour`).
**Verteidigung:** Die Regel ist dem Wort nach erfüllt: Die Lücke hat eine Zeile.
**Gegenrede:** Treuhand: `e14-termine-kosten.md` sagt «Was fehlt, ist eine Zeile, nie eine 0». «Bleibt 1200» fett, die Lücke
grau darunter: Der Chef liest 1200.
**Urteil: Fehler (klein, aber irreführend).**
**Kleinste Lösung:** gibt es Lücken, stehen sie **über** dem Ergebnis, und dieses heisst «Bleibt (unvollständig)»; eine Zeile
0.00 mit Lücke zeigt «–». Dafür muss der Server sagen, zu welcher Zeile die Lücke gehört (Material · Arbeit · Preis). 1 h.

## G8 – Jahr: «Lohn mit Beiträgen (0 von 12 Monaten) 0.00»
**Tatsache: stimmt** (`company-year.tsx`). Die Lücke steht in der Klammer; «Bleibt» rechnet trotzdem ohne Lohn.
**Verteidigung:** Eine Übersicht, keine Jahresrechnung; die Klammer ist ehrlich. Ein Betrieb ohne Angestellte hat wirklich 0.
**Urteil: lohnt, zusammen mit G7.**
**Kleinste Lösung:** 0 Monate → «Lohn: noch keine Abrechnung» und «–»; das Ergebnis heisst «Bleibt (ohne Lohn)». 0.5 h.

## G9 – Mitarbeiter ohne Büro sieht Geld
**Tatsache: die Voraussetzung stimmt nicht.** Laut Verlauf 100000243 gab der Admin die sieben Fähigkeiten um 05:49:14–17 UTC
zurück, der Mitarbeiter meldete sich um 05:49:44 an. **Teil 2 lief also mit «Büro».** Dass «Lieferantenrechnung buchen» und
«Einfuhr buchen» sichtbar waren, ist damit richtig; ohne Büro fehlen sie (`may_book`, `expenses.py:747`). Achtung: Auch andere
Befunde aus Teil 2 (Nehmen, zweite Person) entstanden mit allen Fähigkeiten.
**Was ohne Büro wirklich bleibt (Code):** Zahlungen, Zusage von Hand, Ausgaben, Bankdatei und Gutschrift verlangen
`money.payment` = Büro. Sichtbar für jedes Personal sind Preise, offene Posten, Lieferantenrechnungen, Postfach. Zwei Unstimmigkeiten:
(a) «Bankdatei einlesen» steht für alle da, der Server weist danach ab – «ein Knopf, der nie etwas tun kann, steht nicht da»
(`company-money.tsx`, `bank_file.py:216`); (b) **eine Offerte oder Rechnung stellen darf jedes Personal**, eine Zahlung
erfassen nur das Büro (`routers/money.py` nur `require_employee`, kein `policy.require` in `invoices` und beim Freigeben in `offers`).
**Verteidigung:** Zehn Personen, Vertrauen, jeder springt ein. Zielbild 7.1 Nr. 8 «Zeigen darf man vieles»; geschützt sind Lohn,
Kosten, Marge (nur Admin). Dagegen Nr. 9: «was jemand sieht, folgt aus Rolle und Fähigkeit».
**Gegenrede:** Halle: Es stört nicht als Geheimnis, sondern als Lärm. Treuhand: Eine Rechnung ist unwiderruflicher als eine Zahlung.
**Urteil: Entscheid des Inhabers** (a ist ein Fehler).
- **A wie heute:** sehen und Rechnung stellen darf jedes Personal.
- **B stellen nur mit «Büro», sehen darf jeder (Empfehlung):** Offerte, Rechnung und Mahnung verlangen dieselbe Regel wie die
  Zahlung; Hauptknopf und Formulare fallen ohne Büro weg. 2–3 h, wird schlichter. Ohne Büro-Person bleibt der Admin.
- **C Geld ganz verbergen ohne Büro:** mehr Schutz, aber jede Ansicht, Suche und die KI müssten filtern. 1–2 Tage; nicht nötig.
**Kleinste Lösung für (a):** `may_import` an der Ansicht, Knopf sonst weg. 0.5 h.

## G10 – Verfassen überschreibt den eingegebenen Namen
**Tatsache: stimmt.** `fe/document-draft.tsx`, `onPaper`: `if (p.name) setName(p.name)` – bei jeder Runde. Beim Lesen einer
Datei gilt das Gegenteil: `n || p.name`.
**Verteidigung:** Im Gespräch entsteht das Papier; ändert die Person das Thema, soll der Name folgen. Bei der **Art** wurde so
entschieden (frühere Runde, B1: so lassen).
**Gegenrede:** Der Name ist frei getippt, ihn still zu ersetzen widerspricht «der Mensch entscheidet».
**Urteil: Fehler (klein).**
**Kleinste Lösung:** wer Art oder Name selbst tippt, behält sie; sonst führt die KI weiter. Eine Merkhilfe je Feld, 0.5 h.
Dieselbe Regel für beide Felder.

## G11 – «+» → «Neu anlegen» ohne Bezug
**Tatsache: stimmt.** `app/(erp)/erp/page.tsx`: `onCreate={(t) => startCreate(t)}` gibt den offenen Datensatz (`hint`) nicht
weiter. Der Dokument-Entwurf (`DraftSeed.refs`) und der Auftrag (`template`, `party`, `piece`, `article`) könnten ihn aufnehmen;
der Kommentar in `DraftSeed` beschreibt es sogar für Foto und Datei.
**Verteidigung:** «+» heisst «etwas Neues», der offene Datensatz ist oft Zufall. Ein falscher Kunde am Auftrag ist teurer als
drei Klicks; beim Dokument ohne Bezug kommt eine Aufgabe.
**Urteil: lohnt für das Dokument, beim Auftrag nur für die Vorlage.** Ein falscher Bezug am Dokument ist ein sichtbarer Chip
mit ✕; eine offene Vorlage ist eine klare Absicht. Person, Artikel und Stück nicht vorbelegen.
**Kleinste Lösung:** in `onCreate`: Dokument → `refs: [hint]`; Auftrag → `template`, wenn eine freigegebene Vorlage offen ist. 0.5–1 h.

## G12 – «fällig 01.01.2027» und «Heute geprüft, gilt bis 22.12.2027»
**Tatsache: kein Widerspruch in den Daten, aber im Satz.** Die Frist kommt aus Dokument 100000298 (Dev: `until 2027-01-01`,
`due`); der zweite Satz ist der Vorschlag, was gälte, **wenn** heute geprüft würde (`fe/deadlines.tsx`, `deadlines.proposal`).
**Verteidigung:** R55: Das Intervall füllt nur vor, der Mensch sieht es – «beim Abschluss», nicht dauernd am Stück.
**Urteil: Fehler im Wort.** Der Satz behauptet eine Prüfung, die es nicht gab – bei einem Kran heikel.
**Kleinste Lösung:** «Würde heute geprüft: gültig bis 22.12.2027 (Prüfintervall des Artikels).» 0.25 h.

## G13 – Anmelde-Link im Klartext im Verlauf
**Tatsache: stimmt; die Ursache ist seit 14.12.2026 behoben, der alte Eintrag steht noch.** Dev, Nachricht 66 vom 10.12.2026,
«Ihr Link zum Anmelden», an 100000005 (Admin), ohne Schloss: Jedes Personal sieht sie an der Gesellschaft und an der Person.
Es ist die einzige im Verlauf der Gesellschaft bis 15.11. zurück.
**Ursache:** Die Anmeldemail legt absichtlich keine Nachricht an (`login_link.send` → `mailbox.send_direct`); der Gmail-Abgleich
holte sie danach aus «Gesendet» herein. Seit dem 14.12. merkt sich das ERP Gmails Nummer (`mail.sent`) und überspringt sie
(`mailbox.ingest`).
**Gefahr:** Der Link meldet als der Empfänger an; Firebase verlangt dazu die E-Mail, und die steht daneben. Solange er galt,
hätte jedes Personal Admin werden können. Laut Firebase ein Einmal-Code; die Gültigkeit ist amtlich **nicht belegt** (eine
private Quelle nennt 6 Stunden). Nach zwölf Tagen sehr wahrscheinlich tot; nicht ausprobiert.
**Restlücken:** scheitert das Merken der Nummer (heute nur eine Warnung) oder hängen Dev und Prod am selben Postfach, käme eine
neue Anmeldemail wieder herein (`mail.sent` gilt nur in der eigenen Datenbank). **Prod nicht geprüft** (nicht erlaubt).
**Urteil: Fehler (Sicherheit, heute klein, aber billig zu schliessen).**
**Kleinste Lösung:** (1) der Abgleich übernimmt eine eigene Mail mit einem Anmelde-Code nie – eine Bedingung und ein Test;
(2) eine Migration nimmt vorhandene solche Nachrichten aus dem Verlauf und entfernt den Code aus dem Text. Der Text einer
Nachricht kann auch im Log stehen – dann `log.redact`; prüfen. 1–2 h. (3) Der Inhaber oder der Koordinator sucht in Prod nach
diesem Betreff.

## G14 – «CHF 48000.00» neben «47'400.00»
**Tatsache: stimmt.** Zahlen in Sätzen umgehen `formatAmount`: `piece-asset.tsx:44–45`, `company-year.tsx:54, 55, 86, 90`,
`order-costs.tsx:28`. **Verteidigung:** keine; `lib/utils` nennt sich «die eine Stelle».
**Urteil: Fehler (Kosmetik).** **Kleinste Lösung:** `formatAmount` an diesen Stellen. 0.5 h.

## G15 – «40x8» erscheint als «40×8»
**Tatsache: stimmt nur fürs Auge.** Die Schrift tut es: Inter und Inter Tight ersetzen «x» zwischen Ziffern durch das
Malzeichen (Funktion `calt`, mit den eigenen Schriftdateien nachgestellt; ohne `calt` bleibt «x»). Gespeichert, gesucht und
kopiert wird «x». **Verteidigung:** So schreibt man Masse richtig.
**Urteil: so lassen.** `calt` abschalten nähme auch andere Verbesserungen weg; nichts ist falsch.

## G16 – Liste zeigt beim Stück des Kunden nur den Ort
**Tatsache: stimmt.** `PieceLine` (`fe/piece/piece-ui.tsx`) zeigt den Halter ohne Wort; der Zustand heisst «bei uns, nicht frei».
**Verteidigung:** Der Ort ist im Lager die Frage; am Stück selbst steht beides.
**Gegenrede:** Lager: Ein fremdes Stück in der eigenen Liste verwechselt man genau dann, wenn man greift.
**Urteil: lohnt.** **Kleinste Lösung:** bei `origin === 'customer'` «vom Kunden» in die Zeile; das Feld ist schon da. 0.25 h.

## G17 – rotes Zeichen erst nach 5–10 s weg
**Tatsache: plausibel, Zeit nicht nachgemessen.** Autosave wartet 3 s, dann speichern, dann lädt «zu tun» nach
(`feed.TOUCHES` `erp/orders` → `todo`; `use-feed.ts`). Die Kette ist vollständig.
**Verteidigung:** Das Zeichen ist abgeleitet; früher weg wäre geraten. Enter speichert sofort.
**Urteil: so lassen.**

## G18 – «Rechnung stellen»: Mail, roter gesperrter Knopf, Vorschau
**Tatsache: stimmt.** `order-detail.tsx` `MainButton`: Geht es, öffnet er die Mail (Hover sagt es); geht es nicht, bleibt er
rot und springt zum Schloss. Die Vorschau steht erst da, wenn gestellt werden darf (`IssueForm`: sonst nur `GateLock`).
**Verteidigung:** Die Mail **ist** der Normalfall und zeigt das Papier; gestellt wird erst mit «Freigeben und senden». Die
Vorschau zeigt, was wirklich gestellt würde.
**Gegenrede:** UX: Rot heisst «jetzt dran». Zielbild 7.3 Nr. 5: «Ein Hauptknopf **oder** die Zeile …». Für den Schlosser ist
der auffälligste Knopf der falsche, solange gearbeitet wird.
**Urteil: Mail so lassen; Vorschau so lassen; roter Knopf: Fehler.**
**Kleinste Lösung:** Geht die Stufe nicht, kein Hauptknopf im Kopf; der Satz steht unter «Als Nächstes». 0.5 h, es fällt Code
weg. Mit G9 B sieht ihn die Halle ohnehin nie.

## G19 – «Als Nächstes» nennt nur einen Punkt
**Tatsache: stimmt.** `issue_problem` · `_common_problem` geben die erste Lücke zurück (`invoices.py:190`).
**Verteidigung:** Bewusst (E5 Runde 2, C2: genau eine Handlung); spätere Lücken hängen oft an der ersten. Der Tester lobt den
Abschnitt selbst («sagt genau, was fehlt», «soll bleiben»).
**Urteil: so lassen.** Eine Liste hiesse, jedes Tor umzubauen.

## G20 – Artikel öffnet beim Entwurf; «Frei bei uns» doppelt
**Tatsache: stimmt.** Reihenfolge Entwurf → Fassungen → Bestand (`article-detail.tsx:94–111`); `article-stock.tsx` `Summary`
zeigt «Frei bei uns 1 Stk» und gleich danach «1 frei bei uns».
**Verteidigung:** Beim Anlegen ist der Entwurf richtig zuoberst. Die zwei Zahlen sind nicht dasselbe: Menge (12 m) und Anzahl
Stücke (2) – bei Stückware sehen sie gleich aus.
**Gegenrede:** Lager: Angelegt wird ein Artikel einmal, nachgeschaut täglich.
**Urteil: lohnt.** **Kleinste Lösung:** sobald eine Fassung gilt, steht «Bestand» zuoberst; aus der zweiten Zahl fällt «frei
bei uns» weg, wenn sie gleich der ersten ist. 0.5 h.

## Nebenbei gefunden
1. **Teil 2 wurde mit allen Fähigkeiten getestet**, nicht nur Bauen und Schweissen (siehe G9). A3/A4 und alles, was «darf
   nicht» prüft, ist zu wiederholen; auch die Notiz «Heute hat er nur Bauen und Schweissen» stimmt nicht.
2. **Fingerabdruck der Offerte ohne Strasse** (siehe G3).
3. **Rechnung und Offerte stellen ohne Büro** (siehe G9 b).
4. **Links auf Dokumente im Verlauf**: Die Mails stehen Wort für Wort da, samt Link. Wer ihn abgemeldet öffnet, handelt auf der
   Seite als die Empfängerin (`mail_link.acting`, ausser bei Vertraulichem) – Personal könnte so eine Offerte «annehmen». Von
   Hand erfassen darf das Büro es ohnehin; der Nachweis «vom Kunden» wäre aber falsch. Nicht dringend, fürs Backlog.

## Reihenfolge
G3 · G1 · G13 · G2 · G5 · G12 · G7/G8 · G18 · G4 · G9 a · G10 · G14 · G20 · G16 · G11 – zusammen rund 12–15 h. Offen beim
Inhaber: G9 (A · B · C, Empfehlung B).

---

## Gruppe 3 – Bedienung und Gestaltung (H1–H15)

Geprüft an einer Kopie (eigene Test-DB, Admin und Mitarbeiter «Marco Schlosser», 1440 und 390 px), Dev nur gelesen.
Bilder: `runde/bilder/`. Pfade ohne Vorsatz: `/home/user/Inexxio/frontend/src/components/erp/`.
Aufwand in Stunden, geschätzt, mit Test. Stimmen: UX | Lager | Planung | Treuhand | Architektur.

## Das Wichtigste zuerst
Der Inhaber hat recht. Das Bild ist nicht falsch gestaltet, sondern **falsch gereiht**: Wer in der Halle arbeitet, sieht am
Telefon zuerst Kunde, Vorlage und «Rechnung stellen»; seine Arbeit beginnt nach 1'517 px (2.6 Bildschirme). Das
Zielbild hat das schon entschieden (7.3 Reihenfolge und aufklappbar am Handy, 7.4 Schritt gross in der Halle), und der
Bauplan führte 7.4 in E10. Gebaut ist es nicht. Es braucht also kein neues Konzept, sondern das eigene Zielbild.

## H1 – Start «Jetzt»
**Tatsache.** Reproduziert: Ein Schritt, der Marco **mit Termin morgen zugeteilt** ist, fehlt unter «Als Nächstes». Sein
Termin wird zum Datum der Aufgabe (`backend/app/services/planning.py:40–47`), damit kommt er nach allem Älteren, und
`backend/app/services/now.py:23` schneidet nach drei ab. Er steht nur unter «Woche». Welche Aufgaben die Testperson auf Dev
damals sah, ist nicht belegt; dieselbe Ursache passt.
«Nehmen» ist nur eine Hand (32×26 px).
**Verteidigung.** Das früheste Datum zuerst ist der Entscheid des Inhabers (Arztpraxis-Modell). «Nehmen» nur am Datensatz
ist R78: erst sehen, dann nehmen. Drei Zeilen halten die Seite ruhig.
**Gegenrede.** Planung: Ein Termin mit Name ist eine Zusage; sie darf nicht verschwinden. UX: Drei Klicks stören nur, weil
der zweite am falschen Ort landet. Architektur: R78 nicht aufweichen, sonst steht «Nehmen» wieder an vier Orten.
**Urteil: Fehler** (Zugeteiltes fehlt). R78: **so lassen**.
**Lösung.** `now.py`: mir zugeteilte Schritte zuerst, dann die übrigen nach Datum. Die Zeile öffnet den Datensatz **an der
Stelle**. Mit H15 A sind es zwei Klicks: Zeile, «Nehmen». 2–3 h.

## H2 – «Du hast diesen Schritt»
**Tatsache.** `order/order-steps.tsx:95`. «Du bist dran» stand nur in der Testanleitung.
**Verteidigung.** «hast» sagt «genommen»; «ist dran» heisst am Stück schon «der nächste Schritt». Zwei Sachen, zwei Wörter.
Der Satz ist ausserdem ein Entscheid aus der letzten Runde (B30).
**Urteil: Anleitung falsch.** Nichts am Code.

## H3 – Der Auftrag: lang, Rechnung laut
**Tatsache.** Auftrag mit 3 Stücken, vor jeder Arbeit: Mitarbeiter 10 Abschnitte (1440: 3'868 px, 390: 5'054 px), Admin 11
(390: 5'633 px). «Schritte» selbst braucht 1'004 px. Rot «Rechnung stellen» (`order/order-detail.tsx:140–155`) ist der
einzige farbige Knopf – auch beim Schlosser und auch, wenn das Tor noch zu ist (dann springt er nur zum «Geld»).
«Auftrag wiederholen» ist an jedem wiederholbaren Auftrag ein schwarzer Hauptknopf (`order/order-loop.tsx`).
**Verteidigung.** Eine Seite für alle ist gewollt (7.1 Nr. 9). Dass der rote Knopf auch
zu sichtbar bleibt, ist Absicht (Kommentar über `MainButton`): er führt zum Schloss, das den Grund nennt. Rot = die eine Handlung (R79). Leere Abschnitte zeigen, was
es gibt.
**Gegenrede.** R79 meint die nächste Handlung, nicht die nächste **Geld**-Handlung: vor dem letzten Schritt ist nicht die
Rechnung dran. Planung: «Wiederholen» braucht vielleicht jeder zwanzigste Auftrag. Treuhand: Das Büro verliert nichts, wenn
«Geld» weiter unten steht; der Knopf kommt, sobald er geht.
**Urteil: lohnt** – der Knopf (gegen die heutige Absicht: den Grund zeigt «Geld» ohnehin) und die Länge, siehe H15 A.
**Lösung.** Knopf nur, wenn die Stufe wirklich geht (`if (!may) return null`), 0.5 h. «Wiederholen» leise statt schwarz, 0.25 h.
Der Rest ist H15 A.

## H4 – Symbole ohne Wort, kleine Ziele
**Tatsache.** Gemessen am Handy: «Nehmen» 32×26, «Ohne Scan» 32×34, «Termin setzen» 32×26, «Weglassen» 62×18;
Ja/Nein mit 6 px Abstand (`order/order-checks.tsx:56`). Der Name eines Symbols erscheint am Handy erst **nach** dem Tippen –
dann ist die Handlung schon geschehen. «Erledigen» trägt sein Wort (358×34).
**Verteidigung.** Regel 4 «Symbol vor Text» hält das ERP ruhig, und die Ausnahme für den schwarzen Knopf ist erst einen Tag
alt (B8, Inhaber 21.12.2026). Am Bildschirm mit Maus stimmt die Regel.
**Gegenrede.** UX: Eine Regel, die auf Hover baut, gilt nicht ohne Hover. Lager: Mit Handschuhen sind 26 px nicht treffbar;
Zielbild 7.4 verlangt 64, Ja/Nein 96. Architektur: nicht jeden Knopf einzeln, sondern an EINER Stelle.
**Urteil: lohnt.** Nicht überall Wörter, sondern dort, wo am Telefon gearbeitet wird.
**Lösung.** `ui/action.tsx`: Ohne Hover-Gerät (`@media (hover: none)`) mindestens 44 px Höhe, für alle Knöpfe. Wort sichtbar an
«Nehmen» und «Ohne Scan». Ja/Nein: 64 px, halbe Breite je Knopf. Zusammen 3 h. Entfällt: der Hover-Text am Handy.

## H5 – Vorlage: viele Knöpfe je Prüfpunkt
**Tatsache.** Drei Schritte, zwei Prüfpunkte: 3'948 px, 96 Knöpfe. Jeder Prüfpunkt zeigt alles, auch was fast nie gilt:
«Konformitätserklärung, wenn» (`template/template-steps.tsx:216`) bei jedem Ja/Nein, «Werte bei einem Los» (`:245`) auch
ohne Los. «Menge je Stück» hat am Betriebsmittel den Platzhalter 0.4, obwohl dort keine Menge gilt.
**Verteidigung.** Eine Vorlage schreibt man selten und bewusst; dafür arbeitet die Halle ohne Fragen. Alles sichtbar heisst:
nichts versteckt. Jede Wahl ist eine Regel aus E11 und E13 und wird gebraucht.
**Gegenrede.** UX: Selten heisst nicht oft geübt, gerade dann muss es klar sein. Architektur: Keine Wahl streichen, nur den
Normalfall zeigen; ein Assistent mit Schritten wäre mehr Fläche für dieselbe Sache.
**Urteil: lohnt.**
**Lösung.** Je Prüfpunkt sichtbar: Frage, Form, Soll. Der Rest hinter «Mehr» (eine Zeile sagt, was vom Normalfall abweicht).
«Papier nur, wenn die Antwort … ist» statt «Konformitätserklärung, wenn»; «Wie viele Stück eines Loses messen» statt «Werte
bei einem Los». Mengenfeld am Betriebsmittel weg. 4 h.

## H6 – Felder grau auf grau
**Tatsache.** Bestätigt, schlimmer als gemeldet: Das Feld «Grund» bei «Ohne Scan» ist **unsichtbar** (`hand-5-ohnescan.png`),
Grund und Kasten haben beide `--bg-2`. Dasselbe an rund zehn Stellen: `order/order-checks.tsx:127`,
`order/order-uses.tsx:23`, `order/order-steps.tsx:197,222,303`, `order/order-deviations.tsx:20`,
`order/order-finish.tsx:117,143`, `company-finish.tsx:76`, `template/template-steps.tsx:195`. Feldhöhen 38 neben 52 px.
«Höchstens so oft» (`:236`) steht schief: Feld mit Etikett neben Knöpfen ohne.
**Verteidigung.** Graue Felder ohne Rahmen sind die Hausregel – auf Weiss. Im Kasten hat sie niemand bedacht.
**Urteil: Fehler.**
**Lösung.** Die Regel gibt es schon: `.kt-card .kt-input { background: #fff }` (`/home/user/Inexxio/frontend/src/app/globals.css`).
Eine Klasse für den grauen Kasten statt zehnmal Inline-Stil, darin Felder weiss. 1.5 h; Höhen und «Höchstens so oft» 1 h.
Dazu ein Wächter: kein Inline-`--bg-2` um ein Eingabefeld.

## H7 – Listen nach oben, Seite springt, Fuss über dem ERP
**Tatsache.** (a) Die Liste öffnet nur nach oben, wenn unten weniger als 160 px frei sind (`search-select.tsx`, `useListBox`) –
Absicht. (b) Fuss über dem ERP: reproduziert mit einem Klick auf die rote Zahl; danach ist das **Fenster** 100 px
gescrollt, der Kopf verdeckt den Titel (`zahl-sprung-1440.png`). Ursache: das native `scrollIntoView` in
`/home/user/Inexxio/frontend/src/lib/todo.ts:48`, ebenso `capture/handgriff-card.tsx:130`, `communication/composer.tsx:472`.
`detail-frame.tsx:166` verbietet genau das. (c) Sprung beim **Freigeben**: nicht belegt; dieselbe Ursache ist möglich.
**Verteidigung.** (a) Ohne diese Regel stünde die Liste ausserhalb des Bildes.
**Urteil:** (a) so lassen, (b) **Fehler**, (c) nach (b) nochmals prüfen.
**Lösung.** Die drei Stellen nehmen den vorhandenen Sprung der Fläche; Wächter: kein `scrollIntoView` im ERP. 1.5 h.

## H8 – Schliessen am breiten Bildschirm, Escape
**Tatsache.** Escape tut nichts. Der zweite Klick auf die gewählte Zeile schliesst, der Hover sagt es.
**Verteidigung.** Genau so entschieden, gestern (B22): kein Escape, keine Zeile «Jetzt». Escape gehört dem Dialog darüber.
**Gegenrede.** UX: Der zweite Klick ist geheim; dreimal gemeldet heisst, man findet ihn nicht. Ein sichtbares ✕ oben rechts
versteht jeder. Architektur: Der Knopf ist als «Zurück» am Handy schon da (`md:hidden`).
**Urteil: Entscheid des Inhabers.** 1 so lassen | 2 «✕» im Kopf auch am breiten Bildschirm (0.5 h) | 3 dazu Escape
(2 h, Regel gegen Dialoge und Listen). **Empfehlung 2**, ohne Escape; der zweite Klick darf bleiben.

## H9 – 390 px: Stück-Zeilen brechen
**Tatsache.** Reproduziert: «1000/000/41-1 | 1 Stk | INEX/XIO/Gmb/H», neun Zeilen je Stück, Abschnitt «Stücke» 818 px.
Ursache `piece/piece-ui.tsx:69–88`: `flex: 1; minWidth: 0; overflowWrap: anywhere` neben Knöpfen.
Die Sprungleiste ist abgeschnitten, weil man sie wischt (README §7).
**Verteidigung.** Nur für die Leiste: Wischen ist Absicht, das angeschnittene Wort zeigt es.
**Urteil: Fehler** (Zeile), Leiste **so lassen**.
**Lösung.** Der Text bekommt `flex: 1 1 200px`, die Knöpfe rutschen darunter. 0.5 h.

## H10 – Gesellschaft: 14 Einträge
**Tatsache.** Admin 8'064 px, 14 Einträge in der Leiste, vier davon Lohn. Der Eintrag «Firma» führt zu «Allgemeine Angaben»
(`organization-detail.tsx:299`).
**Verteidigung.** Die Seite öffnet praktisch nur der Admin, und dort selten. Einmal im Jahr «Jahresende» direkt zu treffen
ist mehr wert als eine kurze Leiste. Mitarbeitende sehen vom Lohn nichts.
**Gegenrede.** UX: Vier Lohn-Einträge sind ein Thema. Treuhand: Lohn-Sätze und Lohnlauf gehören ohnehin zusammen.
**Urteil:** das Wort **Fehler**, die Länge **lohnt klein**.
**Lösung.** Überschrift = Eintrag («Firma»). In der Leiste EIN Eintrag «Lohn» für die vier Abschnitte, die Abschnitte selbst
bleiben. 1 h. Keine Unterseiten, keine Reiter.

## H11 – Person: Lohn vor Name und Adresse
**Tatsache.** `user-detail.tsx`: Verlauf, Zeit, Lohn, dann Person, Adressen, Firma. Der Lohn ist 1'044 px (selbst) bzw.
1'422 px (Admin) lang, mit zehn leeren «Eintragen», auch ohne Vertrag; der Name beginnt bei 1'554 bzw. 1'933 px.
**Verteidigung.** «Zeit» oben ist entschieden (Spezifikation) und wird täglich gebraucht. Der Name steht schon im Kopf.
**Gegenrede.** Lohnangaben meldet man einmal. Treuhand: Fehlt etwas, führt die rote Zahl ohnehin an die Stelle.
**Urteil: lohnt.**
**Lösung.** Reihenfolge Verlauf, Zeit, Person, Adressen, Firma, **dann** Lohn; ohne Vertrag statt zehn leerer Felder eine Zeile.
1.5 h.

## H12 – Haltung und «2. Dez.»
**Tatsache.** Die Haltung steht auch **unter** offenen Aufgaben, solange keine genommen ist (`now.tsx:36`); nur bei Leere wäre
`:29`. Das Datum steht ohne Wort (`:72`). «Meine Aufträge» wiederholt Zeilen aus «Als Nächstes».
**Verteidigung.** Die Haltung ist dem Inhaber wichtig, er hat sie selbst freigegeben (28.11.2026). «Ohne Aufgabe die
Haltung» (U39) – «ohne **genommene** Aufgabe» ist eine mögliche Lesart.
**Gegenrede.** UX: Wo Arbeit steht, ist sie Beiwerk; bei leerem Tisch wirkt sie. Planung: «2. Dez.» kann seit, bis oder am
heissen.
**Urteil:** Datum **lohnt**; Haltung **lohnt** und erfüllt den Wortlaut («Nichts für dich gerade» und die Haltung).
**Lösung.** `now.tsx:36` streichen. Das Datum mit Wort: «seit 2. Dez.», bei einem Termin «bis 23. Dez.». 1 h. Ein Auftrag
aus «Als Nächstes» steht nicht nochmals unter «Meine Aufträge» (inbegriffen).

## H13 – Stück: Knöpfe nur Symbol, kein Abbrechen
**Tatsache.** «Sperren» und «Verschrotten» sind nur Symbole (`piece/piece-detail.tsx:245,251`). Ein Formular in der Zeile
schliesst über denselben Knopf, ein «Abbrechen» gibt es nicht.
**Verteidigung.** «Kein Abbrechen, kein Verwerfen» ist Hausregel (README §7): nichts gilt, bevor man bestätigt. Beide
Handlungen verlangen einen Grund, aus Versehen geschieht also nichts.
**Gegenrede.** UX: Endgültiges muss sein Wort tragen. Die Hausregel zielt auf Entwürfe; wer ein Formular öffnet, sucht den
Weg zurück – der Knopf müsste offen als ✕ erscheinen.
**Urteil: lohnt** (Wort), kein «Abbrechen»: **so lassen**.
**Lösung.** «Verschrotten» und «Sperren» mit Wort; der offene Knopf zeigt ✕ statt seines Symbols. 1 h.

## H14 – Kosten und Ausgaben zusammenlegen
**Tatsache.** «Ausgaben» = Lieferantenrechnungen, sieht jedes Personal, mit Handlungen (`order/order-expenses.tsx`). «Kosten» =
Rechnung aus Preis, Material, Fremdleistungen und **Löhnen**, nur Admin, ohne Handlung (`order/order-costs.tsx`).
**Verteidigung.** Verschiedene Rechte und verschiedene Fragen: «Was müssen wir bezahlen?» und «Was bleibt?». Zusammengelegt
sähe derselbe Abschnitt je nach Rolle anders aus.
**Gegenrede.** Treuhand: Eine Ausgabe ist nicht gleich Kosten (Material ab Lager, Lohn). Verschmelzen wäre fachlich falsch.
**Urteil: so lassen.** Klein: Ein leerer Abschnitt «Ausgaben» muss am Handy nicht offen stehen (H15 A).

## H15 – Die Grundfrage
**Verteidigung des Heutigen.** Eine Seite, alle Tatsachen, nichts versteckt, dieselbe Seite für alle – das hat Doppelspuren
verhindert, und das Büro arbeitet damit gut. Der Ablauf (nehmen, scannen, erledigt) stimmt.
**Was nicht stimmt.** Die Seite ist nach Entstehung gereiht (Kunde, Vorlage, Stücke …), nicht nach «was ist dran». Alle
Abschnitte sind gleich laut. Das trifft auch das Büro, nicht nur die Halle. Darum ist «eine eigene Oberfläche für die Halle»
die Antwort auf die falsche Frage.

### Variante A – Ordnung am Auftrag
```
AUFTRAG  Konsolen Muster          (kein roter Knopf, solange nichts zu verrechnen ist)
100000043 für Anna Keller | fertig bis 29. Dez.
------------------------------------------------
Schritte                              0 von 9
 1. Zuschneiden        Bauen | bei uns
    Auf 600 mm ablängen, entgraten.
    0.6 m Flachstahl | Presse
    44  45  46
 [   Nehmen   ]   danach   [ ZUSCHNEIDEN ERLEDIGEN ]
 2. Schweissen                          später
 3. Grundieren                          später
Stücke 3 >   Schluss >   Geld >   Ausgaben – >
Kunde >   Ablauf >   Wiederholen >   Stammdaten >   Verlauf >
```
- Reihenfolge: Schritte, Stücke, Schluss, Geld, Ausgaben, Kosten, dann Kunde, Ablauf, Wiederholen, Stammdaten, Verlauf.
  Ist jeder Schritt fertig, rückt «Schluss» bzw. «Geld» von selbst nach oben – dann stimmt es auch fürs Büro.
- Schritte, die nicht dran sind, je eine Zeile. Am Handy sind die Abschnitte darunter zu (Zielbild 7.3).
- **An einer Kopie ausprobiert** (ohne Zuklappen der Abschnitte): «Schritte» beginnt am Handy bei 56 statt 1'517 px, der
  aktuelle Schritt samt «Zuschneiden erledigen» steht ohne Scrollen da (`skizze-a-vergleich.png`, links heute;
  `skizze-a-1440.png`). Die Seite wird dadurch allein kaum kürzer (4'871 statt 5'054 px); kurz macht sie erst das Zuklappen.
- Fällt weg: der rote Knopf, solange die Stufe nicht geht, Kopfzahl als eigener Block, wiederholte Sätze am Schluss.
- **8–12 h**, nur Oberfläche.

### Variante B – A und dazu «der Schritt gross»
```
+--------------------------------+
| Konsolen Muster            ✕   |
| Zuschneiden          1 von 3   |
|                                |
| Stück 100000044                |
| Ist die Naht durchgehend?      |
|                                |
|  [   JA   ]      [  NEIN  ]    |
|                                |
|  ⋯ Anders gemacht | Ohne Scan  |
+--------------------------------+
   erledigt -> nächstes Stück, 5 s «Rückgängig»
```
- «… erledigen» öffnet statt des Kastens in der Zeile dieses Blatt: ein Stück, eine Frage, ein grosser Knopf (Zielbild 7.4).
- Es **ersetzt** das heutige Formular (`DoneForm` und die Prüfung der zweiten Person), für alle, auf jedem Gerät. Dieselben
  Routen, dieselben Regeln, kein Umschalter. Würde es daneben gebaut, wäre es ein zweiter Weg – dann lieber nicht.
- Fällt weg: die grauen Kästen am Schritt (H6 teilweise), Ja/Nein klein (H4 teilweise).
- **zusätzlich 12–20 h.** Risiko: Material ohne Scan, Stichprobe am Los und zweite Person müssen alle hinein.

### Variante C – eigene Oberfläche für die Halle
Eigene Startseite, eigene Navigation, eigene Seiten je Rolle. **40 h und mehr**, danach jede Änderung doppelt. Widerspricht
Zielbild 7.1 Nr. 9 («Eine Maske für alle, kein Umschalter»). In einem Betrieb mit zehn Personen macht dieselbe Person
morgens Büro und nachmittags Halle. **Verwerfen.**

### Genügt A?
**Hart geprüft: für heute ja, für einen Schritt ohne Prüfpunkte ganz, für einen mit Prüfpunkten nicht ganz.** A behebt, was
gemeldet wurde: man findet seine Arbeit und sieht den Knopf. B verbessert das Beantworten. Ob das nötig ist, weiss heute
niemand, denn in der Halle hat noch niemand damit gearbeitet; der Test kam von einer Person am Schreibtisch.
Meine frühere Empfehlung («ein Schritt öffnet gross») ist als Ziel richtig, aber als **erster** Schritt falsch: Ein schönes
Blatt nützt nichts, wenn man es nach 1'517 px sucht.

### Empfehlung
1. **Jetzt: die Fehler und A.** 2. Dann ein Auftrag mit einer Person aus der Halle am eigenen Telefon, 30 Minuten zuschauen.
3. **B nur, wenn sie beim Beantworten hängen bleibt** – und dann als Ersatz, nicht daneben. C nie.

**Frage an den Inhaber:** 1 nur A | 2 A, zuschauen, dann über B entscheiden (**empfohlen**) | 3 A und B gleich.

## Nebenbei gefunden
- **«Jetzt» ist oben abgeschnitten und nicht erreichbar**, sobald der Inhalt höher ist als das Fenster (1440×760: Überschrift
  35 px über dem Rand, auch ganz oben; `jetzt-760.png`). `detail-pane.tsx:136` zentriert mit `justify-center` in einer
  scrollenden Fläche. Lösung: innen `my-auto`. 0.25 h. **Fehler.**
- Der Kopf des Auftrags bekommt kein `todo` (`order/order-detail.tsx`): kein rotes Zeichen, kein Sprung wie an der Person. 0.25 h.
- «+ Anders gemacht» bricht zwischen Plus und Wort, auch bei 1440 px (`order/order-deviations.tsx`). 0.1 h.
- «Erledigen» geht, ohne den Schritt zu nehmen. Vom Server her erlaubt, aber dann fehlt die Zeit am Auftrag (Stunden folgen
  aus «Nehmen»). Vorschlag zum Diskutieren: «erledigen» nimmt den Schritt gleich mit, wenn ihn niemand hat. Nicht gerechnet.

## Aufwand
Fehler und Knopf H3 (H1, H3, H6, H7, H9, H10 Wort, nebenbei) rund 8–9 h | Kleines (H4, H5, H10–H13) rund 12 h | A 8–12 h | B 12–20 h.

---

