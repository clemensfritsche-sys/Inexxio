# Artikel, Stück, Schritte, Prüfen, Termine

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.
>
> Verbindlich ist das Zielbild `docs/konzept/neubau/zielbild-fassung-9.md`; welche Datei was tut, steht je Etappe in
> `PROCESS_CORE.md`, die Regeln als prüfbare Sätze in `SYSTEM_LOGIC.md`. Was am Auftrag mit Geld, Sperre und zweiter Person
> gilt, steht auch in `geld-und-auftrag.md` («Der Ablauf und das Geld im Auftrag»).

## E8 – Artikel mit Fassung

- **Stück und Vorlage sind Kachelseiten.** Stück (`piece/piece-overview`): Überblick neben Ort, Fristen, Abteilen, Sperren; dann Angaben,
  Konformität, Verbaut, Anlage, Verlauf. Vorlage (`template/template-overview`): Überblick neben der Grundlage (Name, Start, Verrechnung), darunter **dieselbe Linie wie am
  Auftrag, zum Bearbeiten** (`template/template-line`, Punkte rein in `lib/template-line`): die Geldpunkte zeigen die Verrechnung, der Anteil steht am
  Punkt «Anzahlung», Ziel und Papiere an «Ware hinaus», «+» zwischen zwei Punkten fügt einen Schritt ein, was fehlt, steht am Punkt. Kommt nach der
  letzten Prüfung noch Arbeit, steht der Hinweis daneben (`VersionOut.hint`). «Fassung n freigeben» als eigene Kachel neben den Fassungen; ohne
  Fassung steht die Grundlage vorne.
- **Der Artikel ist eine Kachelseite** (`article/article-overview`): Überblick, Bestand, Inhalt, Fassungen, Stammdaten, Verlauf; die Freigabe ist eine eigene
  Kachel neben dem Inhalt, vor der ersten Fassung steht der Inhalt vorne; im Bestand drei Stücke, die übrigen auf einen Klick;
- **Kachel «Verkauf»** (`article/article-sale`, Tabelle `article_sales`, Migration 290, `services/sales`): der Platz auf der Website
  («Heukran: Brückenkran») und die Preisspanne in CHF inkl. MWST. Je Platz ein Artikel; «bis» höchstens das Vierfache von «von»
  (Schutz vor einer Null zu viel). Sie hängt am Artikel, nicht an der Fassung: ein neuer Preis braucht keine Freigabe. Zeigt die
  Website keinen Betrag, sagt die Kachel warum.
  **Ein Teil steht ganz hier** (Migration 291): Sein Platz ist ein **Regal** («Teil für Fahrmischer», «Teil für Krane»), das beliebig
  viele Artikel trägt; dazu ein Preis (leer = «Preis auf Anfrage»), ein Satz (höchstens 120 Zeichen), «Passt zu» und bis zu drei
  Bilder als Dokumente im Feld `article.picture` (Teil `article:frei` · `masse` · `eingebaut`). Ohne das erste Bild steht es nicht auf
  der Website. Ein Bild ist immer offen: ein vertrauliches Dokument wird abgewiesen, und wird es später vertraulich, verschwindet das
  Teil. Name und Satz übersetzt die KI auf Knopfdruck als Vorschlag, gespeichert wird erst mit «Übernehmen»; ändert sich der deutsche
  Text, gilt die Übersetzung nicht mehr und die Website zeigt Deutsch (`sales.translation`);
- der Artikel mit Fassungen `<Nr>-<n>` in derselben Tabelle `versions` wie die Vorlage – Rückverfolgung,
  sicherheitsrelevant und Reifegrad Pflichtwahl ohne Vorbelegung (R9), Freigabe mit Grund und ohne Lücke (T1), «Passt
  das neue Teil überall?» (R20: Ja → nächste Fassung, Vorfassung «aufbrauchen» (Tag freiwillig, «spätestens bis») oder
  «gesperrt»; Nein → ein neuer Artikel – «unsicher» heisst «Nein», der den alten ersetzt,
  `articles.replaces_object_id`), **die zweite Person** bei sicherheitsrelevant und «Ja» (T9: eine andere interne
  Person mit «Konstruieren» oder der Admin, nie wer freigab; bis dahin gilt die vorherige – `version_confirmations`),
  die Spezifikation als Merkmale (Liste, Vorschläge aus den Merkmalen im Gebrauch; ein langes bricht im Chip um), **die Unterlagen je Fassung** (U128):
  das 3D-Modell (`step`, STEP) ist Pflicht bei Einheit Stück (`BODY_UNITS`), von Hand gewählt oder aus Onshape geholt;
  Zeichnung (PDF), Zuschnitt (DXF, ab zwei mit Bezeichnung) und weitere Dateien (`files`, freiwillig). Geprüft wird jede neu
  gewählte (Sorte am Inhalt, nicht gelöscht, nicht vertraulich); freigegeben sind sie eingefroren (Felder `article.step` ·
  `article.file`: nie gelöscht, abgelöst oder vertraulich). Ein neues Modell verlangt je Unterlage der Vorfassung «gilt
  weiter» (`change.kept`, `domain/article.stale`), auch bei «Nein». Am Auftrag stehen Modell, Zeichnung und Zuschnitt der
  gebauten Fassung, nie die weiteren Dateien. «Paket für Lieferant» lädt dasselbe als ZIP (`services/article_package`, nur
  gültig oder aufbrauchen). An jeder Fassung ob die Nummer in Onshape steht (sonst warum, «Nummer
  nach Onshape» holt nach), Stammdaten (Mindestbestand, Prüfintervall, Vorlauf und Vorlage einer Frist, Garantie –
  freiwillig und zusätzlich zur gesetzlichen Gewährleistung, beide ab Lieferung bzw. Abnahme, `domain/warranty`),
  Etikett 62 × 29 mm mit QR «Nr-n» – `services/articles`, `domain/article`, Migration 233, `PROCESS_CORE.md`
- **Die Listen** Artikel, Vorlagen und Aufträge zeigen je Zeile dieselbe Ansicht wie der Datensatz, gelesen in einem
  Durchgang (`core/reading`, `articles.expect` · `money.expect`): die Zahl der Abfragen hängt nicht an der Zahl der
  Zeilen (Wächter `test_listen_tempo`).

## E9 – Stück, Ort, Lager

- **das Stück** mit eigener Nummer (R2), entstanden am Artikel – vom Lieferanten mit Los und Zeugnis nach der
  Rückverfolgung und der Ware-Zeile seiner Lieferantenrechnung (Einstand, `pieces.costs`; kommt die Rechnung nach der Ware,
  trägt man sie je Stück nach, `pieces.set_line` – eine gültige wird nie ersetzt), vom Kunden (bleibt seins)
  oder «gefunden» mit Grund –, nur nach einer freigegebenen Fassung, die es trägt (R25, R27);
- **die Bezeichnung** (Migration 276): frei, höchstens 120 Zeichen, jederzeit änderbar (`pieces.describe`), beim Eingang
  nur bei einem einzigen Stück; sie steht im Namen voran (`record_labels._pieces`: «Halle 2, 5 t | 100000012-1
  Hallenkran»), wird überall gefunden (`record_labels.pieces_query`) und steht auf Lieferschein und Prüfprotokoll. Unsere
  Nummer bleibt, ein Abgeteiltes erbt sie nicht. Änderbar ist an `pieces` nur sie
  (`log.CHANGEABLE`);
- **«Gehört»** (`services/piece_owner`, Tabelle `piece_owners`, append-only, Migration 296): das Stück liegt bei uns und gehört jemand anderem, Teile
  auf Kommission oder eine Maschine. Jede Zeile heisst «ab diesem Tag und weiter»; an einem Tag gilt die jüngste, deren Tag nicht danach liegt
  (`at`), leer = uns; das Feld zeigt dann unsere Gesellschaft mit Nummer und Name, und ihre Nummer heisst am Server dasselbe wie leer (`valid`;
  eine andere eigene Gesellschaft wird abgewiesen). Gesetzt beim Eingang vom Lieferanten ohne Belegzeile oder am Stück, dort mit **«Seit»** (nie in der Zukunft, `change`). Nicht bei
  Kundenware und Gekauftem (`problem`), nicht solange es als Anlage geführt ist; nach Verkauf oder Verschrotten nur mit einem früheren Tag. Ein Teil erbt den
  Besitzer beim Abteilen und hat danach seine eigene Geschichte. Es ist frei, kaufbar und verbaubar, zählt aber nicht zum Bestand. Das Inventar nennt den
  Besitzer **am Stichtag**; ist es unterschrieben und änderte sich der Name, fragt das ERP nach (409 `ask`, weiter mit `sure`);
- **Schild und Geräteseite** (Produkte, Stufe 3): jedes Stück hat sechs feste Zeichen (`pieces.tag_code`, `domain/tag`, nie geändert, ohne
  verwechselbare Zeichen). Der QR auf Etikett und Schild ist `pieces.tag_url` (in der Produktion `id.inexxio.com`, U113; `infra/README.md` «Diese Adresse steht auf Metall»); das ERP liest daraus die Nummer. `services/plates` druckt vier Schilder in
  wahrer Grösse (Maschine 120 × 80, Greifer 90 × 50, Bauteil 50 × 25, Betreut 70 × 40 mm). Ein Typenschild gibt es nur für selbst Gebautes
  und nur mit bestätigten Angaben aus der Mappe; fehlt etwas, steht der Satz statt des Knopfs. Die Anleitung liegt im Feld `device.manual` am
  Stück, sonst in der Mappe, sonst am Artikel. Öffentliche Seite: `docs/stand/website.md`;
- EINE Schreibstelle `pieces.receive` (auch für den Start einer Vorlage, E10);
- **der Ort** ist ein Zeiger auf einen Halter – ein Stück (Lagerplatz = ein Stück eines Betriebsmittels), eine Person,
  eine Firma –, ohne Kreis;
- «frei bei uns» abgeleitet (`domain/piece.state`, R14, R18), gespeichert nur Tatsachen (`pieces` · `piece_moves` ·
  `piece_marks` append-only; nach «verschrottet» und «gab es nie» weist der Trigger `piece_final` alles ab ausser «zurückgenommen»,
  Migration 298);
- **ein Versehen zurücknehmen** (`pieces.restore`, mit Grund, beide Zeilen bleiben): danach gilt wieder, was davor war, auch eine
  Sperre, und das Stück steckt wieder in seinem Auftrag; ist der schon verrechnet, bleibt es draussen und gesperrt. Wurde es zu zweit verschrottet (T12), nimmt es nur die zweite Person
  zurück, und ein neues Verschrotten braucht einen neuen Auftrag. Welche Marke gilt, sagt eine Stelle (`pieces.MARKED` · `mark_of`); den Buchwert
  einer Maschine bucht der nächste offene Monat zurück, Festgeschriebenes bleibt;
- **«Loslassen» nur, was falsch gegriffen ist** (`pieces.let_go_by_hand`, `domain/piece.let_go_problem`): Angefangenes und hier Ausgebautes
  bleibt im Auftrag (im stornierten wird ein fertiges, gutes Stück frei). Hier angelegt und nie begonnen («20 statt 2»): derselbe Weg, mit
  Grund, auch mehrere zusammen – dann «gab es nie» (`void`), ohne Ausschuss und Kosten; gab es alle nie, lässt sich neu anlegen. Stand
  daran je etwas erledigt, auch zurückgenommen, geht nur fertig machen oder verschrotten (sonst wäre T12 umgangen);
- im Auftrag greifen, nie in zwei laufenden (`order_pieces`, R8), ein gesperrtes nur mit Grund (R17);
- **Verschrotten ab CHF 500 oder ohne Preis** mit der zweiten Person des Lohns (T12, Papier «Auftrag zum Verschrotten»
  im Feld `piece.scrap`);
- Aufgabe «Nachbestellen» (`article-stock:<Artikel>`, Büro) unter dem Mindestbestand;
- «aufbrauchen» ohne Tag endet als «aufgebraucht», wenn kein Stück der Fassung mehr frei ist;
- der Scan eines Stücks in einem laufenden Auftrag öffnet den Auftrag;
- **in der Liste links** steht ein Stück in seinem Filter «Stücke», in der Suche (eigener Block, höchstens 5, dann «Alle Stücke
  zeigen») und unter «Zu tun» – nie unter «Alle», ein Eingang bringt Hunderte Schrauben. Vom Server geblättert, das jüngste
  zuerst, auch verschrottete mit ihrem Zustand (`GET /erp/pieces/list`, `pieces.listing`);
- gesucht wird ein Stück über seine Nummer oder Nummer und Name seines Artikels (`pieces.search`, `GET
  /erp/pieces?for=grip|place`: zum Greifen die freien zuerst, zum Umlagern die Lagerplätze, je mit Zustand,
  verschrottete nie);
- das Stück nennt seine Lieferantenrechnung (`PieceOut.bill`) – `services/pieces`, Migration 234, `PROCESS_CORE.md`

## E10a – Schritte, Aufgaben, Zeit, Jetzt

- **die Vorlage mit Start** – ohne Stück · neue Stücke (am Auftrag Artikel und Anzahl, `pieces.receive` mit Herkunft
  «gemacht») · vorhandene Stücke – **und Schritten** (Was, Text, Wer = Fähigkeiten, Wo, immer · manchmal,
  `domain/template`);
- **neue Stücke erst, wenn das Geld vorher da ist** (T2, U126): verlangt die Vorlage Zusage oder Anzahlung, legt der Auftrag
  keine an und nimmt weder Artikel noch Anzahl; danach «Stücke anlegen» im Abschnitt «Stücke» (`orders.make`,
  `POST …/orders/{nr}/pieces/new`), genau einmal. Ein Folgeauftrag ohne Vorbild hat dieselbe Aufgabe;
- **ohne Stück kein Schritt** (`steps.Loaded.begin`): beginnt die Vorlage mit Stücken und steckt keines darin, ist kein Schritt
  dran, kein Auftrag «fertig», und das Lager hat die Aufgabe `pieces:<Auftrag>`;
- am Auftrag je Stück der Reihe nach «‹Schritt› erledigen» mit Scan oder ohne Scan mit Grund (bei Rückverfolgung),
  «Nicht nötig» an «manchmal» mit Grund, Zurücknehmen (60 s ohne Grund, sonst mit), alles als Tatsache in `step_facts`
  (append-only), «fertig» abgeleitet (`domain/steps` – nicht `domain/step`, der STEP-Leser);
- **je Auftrag und Schritt EINE Aufgabe** `step:<Auftrag>:<n>` (eine Fähigkeit aus «Wer» genügt, T2 hält sie zurück), **«Nehmen»
  nur am Datensatz** (R78, `detail-frame.TakeTask`, Wächter `nehmen.test.mjs`);
- jedes «Nehmen» und «Loslassen» mit Zeitpunkt (`task_takes`) – **die Stunden je Auftrag sind abgeleitet**: jede
  gestempelte Minute gehört der Aufgabe, die die Person gerade hatte (`domain/steps.assign`, Stempel und Lohn
  unberührt), am Auftrag und in der Zeitkarte;
- **«Jetzt»** statt der leeren Seite (meine Aufgabe mit «Loslassen», die nächsten drei, meine Aufträge; ohne Aufgabe
  die Haltung) – `services/steps` · `task_time` · `now`, Migration 235, `PROCESS_CORE.md`

## E10b – aufbrauchen bis Auftrag, Jahresstunden, Garantieverlängerung

- «aufbrauchen, bis Auftrag N fertig ist» (`articles.use_up_order_problem`, abgeleitet über `steps.finished`), die
  Stunden je Auftrag auch für ein Jahr (`task_time.year`, `?year=`), die **Garantieverlängerung** als Position mit
  Stück und Monaten – nur mit dem Stück im selben Auftrag, nur CH und LI, immer 8.1 %
  (`domain/warranty.extension_problem`, `money.extension_problem`, Migration 236, Änderungsakte U41);
- die Garantie selbst mit E13

## E11 – Prüfen

- **Prüfpunkte am Schritt** der Vorlage – Frage, Form Ja/Nein · Zahl · Text · Foto · Unterschrift, Soll mit Toleranz,
  wer prüft (wer es macht · jemand anderes, am Foto erlaubt), wenn nicht gut (nacharbeiten höchstens n-mal · sperren),
  am Los n Werte (Stichprobe) – `domain/checks`;
- erledigt nur mit den Antworten (`check_answers`, append-only, Berichtigen mit Grund), nicht gut → «Nacharbeit k von
  n» bzw. das Stück gesperrt (T4); Nacharbeit nimmt kein Material ein zweites Mal, nur zusätzlich Angegebenes (`uses.prepare`);
- **die zweite Person** (T3: eine Fähigkeit aus «Wer» oder der Admin; Aufgabe `check:<Auftrag>:<n>` nie für, wer es machte oder mitmachte – diese Person prüft am
  Schritt **allein, nur mit Grund** («Allein prüfen», `checking.alone`; Grund und Name an der Prüfung, im Verlauf, im Prüfprotokoll);
- **Abweichungen** mit Grund und Namen (`order_deviations`, append-only: vor der Prüfung gemacht · Prüfpunkt
  weggelassen · nicht nötig mit Prüfpunkten – beides gilt erst mit der zweiten Person, T8 – · anders gemacht mit
  «Verrechnen?» → Position, 0 = Kulanz);
- **die Fassung einer Vorlage, die Prüfpunkte ändert, gilt erst mit der zweiten Person** (T9, `templates.confirm`);
  verglichen wird mit der zuletzt gültigen Fassung, nicht mit der vorherigen; eine neuere gültige Fassung erscheint am Auftrag als Vorschlag – übernehmen nur vor dem ersten «erledigt», sonst
  behalten mit Grund (R24); ändert sie nur Unterlagen, geht übernehmen immer, und der Schluss wartet nicht auf den Entscheid – `services/checking`, Migration 237, `PROCESS_CORE.md`

## Schritt dazu, nur hier (R86, U138)

- **«+» auf der Linie des Auftrags** fügt einen Schritt ein, der nur hier gilt: derselbe Editor und dieselbe Prüfung wie an der Vorlage
  (`template.added_step`), dazu «Warum?». Am Punkt steht «nur hier», aufgeklappt Grund und Name. `services/step_added`,
  `POST …/orders/{nr}/steps`, gespeichert als Abweichung `added` (`order_deviations`: `step`, `after_step`, `content`, Migration 302);
- **feste Nummer je Schritt**: an der Vorlage ihr Platz, dazugekommen ab 1001 (`domain/steps.ADDED`). `n` ist überall diese Nummer,
  nachgeschlagen und gereiht wird nur über `domain/steps.Line` (kein `[]`, kein `len`, keine Schleife), die sichtbare Nummer ist `place` und kommt
  vom Server. Gelesen werden die Schritte eines Auftrags nur über `steps.load` bzw. `steps.own_lines`, nie aus der Fassung (Wächter
  `tests/test_feste_nummer.py`, Oberfläche `order-line.test.mjs`);
- **wo**: nur, wo danach an keinem Stück etwas erledigt oder nicht nötig ist (`place_problem` ↔ `free_after`; `StepsOut.places` sagt, wo das «+»
  steht). Nie an einem fertigen oder stornierten Auftrag, nie an einer Mietperiode. Das Schloss vor dem Ja hält das Arbeiten, nicht das Einfügen;
- **für wen**: für jedes Stück, das noch nicht abgeschlossen ist. Ein abgeschlossenes Stück und sein Prüfprotokoll bleiben, wie sie sind
  (`Progress.never`, abgeleitet aus den Zeitpunkten); wird sein Schluss zurückgenommen, gilt der Schritt auch ihm;
- **doch nicht nötig**: «Nicht nötig» mit Grund, mit Prüfpunkten zu zweit (T8). Gelöscht wird er nie;
- **Prüfung zuletzt** (U131): steht er ohne Prüfung mit Soll nach der letzten Prüfung, sagt das Formular es, und Sicherheitsrelevantes geht
  nur mit Grund hinaus;
- **«Kostet es den Kunden etwas?»** nur, solange sich die Positionen ändern lassen (`may_charge`); dann dieselbe Frage «Verrechnen?» wie bei
  «anders gemacht», als Aufgabe schon vor dem Ja;
- **eine neuere Fassung** lässt sich danach nicht mehr übernehmen, mit Satz; ändert sie nur Unterlagen, geht es weiter;
- an einem Auftrag ab Lager (Website) kommt er vor «Versendet» und «Bereit zum Abholen», danach gilt derselbe Weg (`shipping.open_work`);
  hatte der Kunde «bereit» schon erhalten und wird etwas wieder offen (ein Schritt dazu, einer zurückgenommen, eine Antwort auf «nicht gut»
  berichtigt), gilt es nicht mehr, bis es jemand neu meldet; solange der Schritt offen ist, steht es oben am Ablauf (`told_ready`);
- ein Prüfprotokoll von vorher gilt nur noch für Stücke, die da schon abgeschlossen waren (`finish_papers.protocols_that_count`);
- «Verrechnen?» entfällt, wenn er «nicht nötig» und an keinem Stück gemacht ist (`checking.may_answer`); kam das Ja der Kundschaft vor der
  Antwort, steht an der Abweichung, dass es nicht in der Offerte steht (`checking.unbilled`, abgeleitet);
- «Nicht nötig» steht an ihm auch, bevor er dran ist; im Verlauf und auf der Karte der KI steht er mit Platz und Namen (`steps.label`).

## Unterlagen am Schritt

- **Ein Schritt der Vorlage trägt Unterlagen** (`content.steps.<i>.documents`, höchstens `template.DOCS_MAX`): PDF, Bild, 3D-Modell, Video als
  MP4, gesucht oder neu abgelegt; sie gelten für jeden Auftrag dieser Vorlage – `services/step_documents`, `template/template-documents`;
- **geprüft wird beim Freigeben** (`step_documents.assert_release`): vorhanden, nicht gelöscht, nicht vertraulich, ein Video nur als MP4; dann hängt
  das Dokument an der Vorlage. Ein Entwurf bindet nichts. Was in einer freigegebenen Fassung steht, auch in einer alten, wird **nie gelöscht,
  abgelöst oder vertraulich**: eine neue Zeichnung ist eine neue Fassung. Freigeben, Löschen, Ablösen und Schloss warten aufeinander
  (`documents.hold`);
- **am Auftrag** (`order/order-documents`) je Unterlage ein grosser Knopf unter der Anleitung, nach der Fassung, nach der der Auftrag läuft, auch bei
  verschlossenem Auftrag; ein Tipp öffnet sie gleich dort, geholt wird erst dann (über `GET /erp/documents/{nr}`: Recht, Schloss, `document.read`).
  Beim PDF dazu der Knopf, der die Datei selbst öffnet. Ist eine Unterlage nachträglich vertraulich (privater Teil), steht nur ihre Nummer da;
- daneben das **3D-Modell der Artikelfassung, die gebaut wird** (`content.step` je Stück, mit Fassungsnummer), abgeleitet;
- **nur Unterlagen anders** (`template.only_documents_differ`, der ganze Inhalt beider Fassungen in heutiger Form): die Frage bleibt am Auftrag stehen,
  still übernommen wird nichts, aber sie sperrt weder das Übernehmen (`checking.adopt_problem`) noch den Schluss (`checking.proposal_holds`).

## E12 – Womit

- **«Womit» am Schritt** der Vorlage – Material mit Menge je Stück, ein Betriebsmittel ohne (`content.steps.<i>.uses`,
  `domain/uses`, beim Freigeben geprüft `uses.assert_release`);
- jedes «erledigt» nimmt aus **gescannten** Stücken (ohne Scan mit Grund; ein Betriebsmittel ist vorbelegt, wenn es
  genau eines gibt), als Tatsache in `step_uses` (append-only, gilt mit ihrem «erledigt», zurückgenommen ist das
  Material wieder da);
- **der Rest bleibt im Stück** – abgeleitet `pieces.taken`, bei 0 «aufgebraucht» (R11);
- fehlt Material, weist es ab mit der Zeile «gebraucht | frei | fehlt» (R39), die ältesten schlägt der Server vor
  (R40, «am Ort» = frei bei uns oder im Auftrag gegriffen). Ist der Artikel bestellt, nennt die Abweisung zuerst den Eingang
  dieser Bestellung, sonst «gefunden» (`uses.absent`) – bestellte Ware käme sonst zweimal herein;
- ein Betriebsmittel wird belegt, nie verbraucht (R18), und abgewiesen, wenn das Papier mit «gültig bis», das am Stück zählt,
  abgelaufen ist (`deadlines.expired_problem`, dieselbe Prüfung für das Prüfmittel einer Antwort; berichtigen geht mit dem Prüfmittel
  von damals); ohne Datum und nach «Nicht mehr erinnern» sperrt nichts;
- **wechselt das Eigentum** (R16): unser Material im Stück des Kunden hält bei «Rechnung am Schluss» die
  Schlussrechnung, bis je Entnahme «Verrechnen» (Position, vorbelegt mit dem Einstand, R72) oder «Im Preis enthalten»
  entschieden ist – bei Offerte und ohne Rechnung keine Frage –, Material des Kunden in unserem Stück ist immer eine
  Aufgabe für das Büro (`material:<Auftrag>`: «Anrechnen» mit Minus oder «Beigestellt»), gespeichert in
  `order_deviations.use_id`;
- am Stück «Steckt in», «Enthält», «Wo steckt das Los» – `services/uses`, Migration 238, `PROCESS_CORE.md`

## E13 – Schluss als Tor

- **der Schluss je Stück** – gute nach der Vorlage «ins Lager» oder «zum Kunden» (`content.finish.good`, Pflichtwahl),
  gesperrte «bleibt» oder «zurück zum Kunden»;
- hinaus nur durch und gut (T6), nie gesperrt (T5), nie eine gesperrte oder noch nicht gültige Fassung (T10, auch beim
  Greifen und Entnehmen);
- **gut zum Kunden geht nichts, solange das Schloss des Auftrags gilt** (T2: Zusage oder Anzahlung fehlt, storniert,
  widerrufen; gehört er zu einem Mietvertrag, auch dessen – `finish.lock_of`, gelesen einmal je Auftrag). «Ins Lager» (nur
  an einen Platz bei uns), «bleibt» und «zurück zum Kunden» bleiben frei;
- **«Zurückgenommen»** (`finish.take_back`, `POST /erp/pieces/{nr}/return`, Migration 293): ein geliefertes, verrechnetes Stück ist wieder unseres, mit
  Grund, «gut» (sofort frei) oder «gesperrt». Eine neue Zeile `returned` am Auftrag, der es verkaufte (nie an einer Reparatur danach); Garantie, Lagerwert und Verkaufszahl folgen
  daraus. Geld fliesst dabei keines, das ist die Gutschrift am Auftrag. Noch nicht verrechnet: «Rückgängig» am Schluss, wie bisher;
- **eine Kontrolle, bevor etwas hinausgeht** (`services/going_out.look`, Sätze `domain/going_out.problem` ↔ `assert_out`). Hinaus ist
  jeder Halter ausserhalb unserer Gesellschaften; ob Kunde, Lieferant oder Prüfstelle, errät niemand. Zum Stück gehört, was
  darin ist: verbaut, und was mit seinem Halter darin liegt (Kiste, Koffer, Maschine), jede Ebene;
  - **als gut geliefert** (Schluss «zum Kunden», «Versendet», Material an einem Auftrag ohne Stück, Website): Gesperrtes und
    gesperrte Fassungen nie, auch darin; Sicherheitsrelevantes ohne gute Prüfung nur mit Grund (U131). Die Website bietet
    solche Stücke nicht an (`shop.free`);
  - **Umlagern** (`pieces.move_by_hand` → `going_out.by_hand`) und ein **Eingang gleich ausserhalb** (`going_out.received`): was
    offen ist, nur mit Grund (gesperrt, gesperrte Fassung, ohne gute Prüfung, offener Schritt, zweite Prüfung, Schloss des
    Auftrags). Gesperrtes nie an die Partei seines laufenden Auftrags (mit ihrer Firma). Ist ein Schritt «Auswärts» dran, ist
    der Weg dorthin die Arbeit selbst (`domain/finish.goes_away`): kein Grund, ausser zur Partei des Auftrags oder bei Gesperrtem;
  - **was der Kunde kaufte und schon hatte** (`finish.bought`; nie bei Miete oder «bleibt unseres»), geht auch gesperrt oder mit
    gesperrter Fassung mit Grund zu ihm zurück, am Schluss und beim Umlagern. «Nie» gilt für die erste Lieferung;
  - **sein eigenes Stück** bekommt der Besitzer immer zurück, auch gesperrt; unser gesperrtes Teil darin nur mit Grund, auch beim
    Schluss «zurück zum Kunden»;
- **der Rückruf** (R85, U137; `services/recall`, Sätze `domain/recall`, Tabelle `recall_notes`, Migration 301): Ist etwas Gesperrtes
  bei einem Kunden, steht es dort, wo gesperrt wurde (Stück, oder Artikel bei einer Fassung), als Liste je Kunde mit Geräten,
  Auftrag und Telefon, und als eine Aufgabe je Sperre ans Büro. Am betroffenen Gerät steht, warum, und ob informiert:
  - **eine Regel** (`domain/recall.concerns`): informiert wird jeder Halter ausserhalb unserer Häuser (die Firma, sonst die Person), bei
    dem jetzt etwas davon ist: selbst, verbaut, darin liegend, jede Ebene; Material eines Auftrags ohne Stück als dieser Auftrag. Egal
    wie es dorthin kam: geliefert, umgelagert, Leihe, Miete, Montage, beim Lackierer; auch wer es aus dem Personal kaufte. Ausnahme:
    es kam schon gesperrt und mit Grund von uns zu ihm (der Grund steht am Weg, `piece_moves.reason`). Verkauft er es weiter, zählt der neue;
  - **eine Sperre endet nur durch einen Menschen** (`pieces.standing`, die eine Stelle für Rückruf, Ausgebautes und Abgeteiltes): jede
    steht für sich, Aufheben beendet nur diese; ist noch jemand nicht informiert, darf es nur Büro oder Admin (`piece_release.lift_problem`, auch wenn ein
    berichtigter Befund sie höbe: dann eine Aufgabe ans Büro). Greifen löst sie zur Arbeit, ohne guten Schluss losgelassen ist es wieder gesperrt (auch
    was nach einem zurückgenommenen Schluss davon kam), Verschrotten nimmt nur das Stück selbst aus der Liste, beides beendet sie nicht. Ist das Stück danach gut
    abgeschlossen, zählt nur, was vorher daraus genommen wurde oder draussen war. **«Rückruf aufheben»** (`pieces.clear`, Marke `cleared`)
    beendet einen Fehlalarm am gegriffenen oder verschrotteten Stück, mit Grund, nur Büro oder Admin (`recall.clear`) und zu zweit wie «Sperre aufheben»;
  - **eine Fassung** ruft zurück, sobald die nächste mit «bisherige: gesperrt» gilt, nicht beim Ablauf von «aufbrauchen bis»;
  - **«Informiert»** (`recall.inform`, Büro): wie, freiwillig eine Notiz; append-only, gilt für das, was auf der Liste stand (`things`).
    Was dazukommt, ist offen; zurückgenommen wird mit einer Gegenzeile; eine neue Sperre fragt neu. Nie ein Vorschlag der KI;
  - **zusammen sperren** (`pieces.block(also=…)`): die Maske zeigt, was früher abgeteilt oder ausgebaut wurde oder aus demselben Los ist, und wo es ist;
    nichts vorgewählt. Zusammen Gesperrtes ist eine Sperre (`piece_marks.with_id`), auch der im Auftrag abgeteilte und der danach ausgebaute Teil (`pieces.same_block`).
    Ist ein Stück selbst und als Fassung gesperrt, steht es nur an sich;
  - **vor dem Freigeben** mit «bisherige: gesperrt» sagt die Maske, wie viele bei wie vielen draussen sind (`recall.would`);
  - **Reparatur danach:** ein geliefertes Stück einer gesperrten Fassung darf in einen Auftrag (`pieces.grip`), Neues nie;
- **die gute Prüfung steht zuletzt** (`domain/going_out.checked`): Jede Arbeit danach öffnet sie wieder, auch ein späterer Schritt
  desselben Auftrags, Nacharbeit davor, ein Ausbau (am Gerät und am Teil) und die Rückkehr von ausserhalb. Ein **Zeugnis** zählt ab
  dem Tag, an dem es ans Stück kam (Feld «Zeugnis» am Stück, auch nachgereicht), bis wieder daran gearbeitet wird. Abgeteiltes erbt,
  was am Ganzen vorher geschah; die gute Prüfung des Geräts gilt für das darin Verbaute, nicht für das nur darin Liegende. Die
  Fassung einer Vorlage sagt, wenn nach der letzten Prüfung noch etwas kommt (`VersionOut.hint`, `domain/going_out.after_check`);
- **der Grund** (`risk`, beim Umlagern `reason`; getrennt von «ohne Scan») steht mit dem, was dagegen sprach, am Stück («Hinaus mit
  Grund», Name und Tag, `going_out.shown`), im Auftrag auch als Abweichung. Für die Prüfung gilt er dort, bis wieder daran gearbeitet
  wird. Die KI sieht das Feld nicht und kann es nicht vorschlagen (`schemas/common.BY_HUMAN`);
- `order_finishes` append-only, Zurücknehmen mit Grund, Aufgabe `finish:<Auftrag>` (Lager, Teil `schluss`);
- **Papiere** Lieferschein (`order.delivery`), Prüfprotokoll (`order.protocol`), Konformitätserklärung am Stück
  (`piece.conformity`, siehe «Konformität», unterschrieben von der hinterlegten Person der Gesellschaft, sonst dem
  Admin; ein Ja/Nein-Prüfpunkt kann sie verlangen, `paper_if`);
  **je Stück ein eigenes Prüfprotokoll**, am Auftrag und am Stück (Kasten «Prüfprotokolle», ein Klick für alle, ganz oder gar
  nicht), mit freiwilligem «gültig bis» (leer: die bisherige Frist gilt weiter). Es gilt nur das jüngste des Stücks in diesem
  Auftrag, solange danach kein Schritt und keine Antwort dazukam und es dort nicht gesperrt abgeschlossen ist –
  `finish_papers.protocols_that_count`, eine Lesart für T6, Fristen und Ablösung. Es bleibt, wie es ist; stimmt das Datum
  nicht, gilt ein neues Protokoll (Migration 278 hängte die früheren Sammelpapiere auch an ihre Stücke);
  Lieferschein und Prüfprotokoll sprechen die Sprache des Belegs (`finish_papers.language_for`); was jemand eintrug, bleibt;
- **Positionen tragen Stücke** (`voucher_line_pieces`, Schlussrechnung nur über abgeschlossene gute Stücke, T7; zählt eine Position mehr, als ihre
  zugeordneten Stücke in derselben Einheit hergeben, hält sie an: nachliefern, oder «Nur Geliefertes verrechnen» mit Grund,
  `finish.bill_delivered`, auch nach der Zusage, die Abweichung steht am Auftrag; ist von einer Position gar nichts gut
  geliefert, fällt sie so ganz weg. Nach dem ersten solchen Entscheid am Beleg (Ereignis `order.short`) gilt eine Position ohne Artikel und ohne
  Stück nicht mehr als Lücke. War das einzige Stück Ausschuss, ist der Auftrag mit der Schlussrechnung zu Ende (`finish.spent`); bleibt sonst nichts zu verrechnen: nachliefern oder stornieren. Ist schon mehr angezahlt, als übrig
  bliebe, hält das Kürzen an, bis die frühere Rechnung gutgeschrieben ist. Dieselbe Lücke, `finish.short_many`, lässt den Auftrag laufen, statt «Fertig»; bei «Keine Rechnung» gibt es sie nicht),
  zugeordnet auch nach der Zusage bis zur Schlussrechnung; ein Muster im Auftrag mit einer bezahlten Ware sagt es vor der
  Offerte (`finish.sample_hint`, R27);
- **Nachweis einer Fähigkeit** (`company_settings.proof_skills`, `documents.valid_until`: ohne Datum gilt er ab der Ablage unbefristet; ohne gültigen Nachweis kein
  Angebot der Aufgabe, eine Antwort trotzdem ist ein Befund, der den Schluss bis zur Bestätigung hält,
  `services/proofs`);
- **Garantie am Stück** (Lieferdatum, Gewährleistung bis, Garantie bis, Garantiefall `claim_piece` an der Position,
  Liste je Jahr an der Gesellschaft): das Gerät zählt ab dem Verkauf (der Auftrag, auf dessen Position es steht), sonst ab der
  ersten Übergabe, die keine Miete war. **Eine Reparatur danach deckt nur ihre Arbeit** («Letzte Reparatur gedeckt bis»,
  `finish.cover`, `work_from` und `work_until`); am Gerät eines Kunden gibt es nur sie, nie die Garantie des Artikels. Ein
  Garantiefall geht, solange eines von beiden läuft; verlängern lässt sich nur, was am Gerät selbst noch läuft;
- **«Abteilen»** am Stück (`pieces.split`), frei oder im laufenden Auftrag, auch gesperrt (97 gut, 3 nicht): Los, Zeugnis und Herkunft
  gelten auch am Teil, und was am Ganzen gemacht und geprüft ist, steht mit Namen und Zeit auch an ihm (`steps.split`); das
  verbrauchte Material bleibt am Ganzen, und ein «erledigt», dessen Material beiden gehört, wird danach nicht mehr zurückgenommen
  (`uses.shared`). Geteilt wird nur, wovon mehr als eines da ist, nie Verkauftes in der Reparatur (`pieces._part_problem`). Geliefert und verrechnet wird, was im Ganzen blieb (`pieces.left_whole`) – `services/finish` · `finish_papers`, Migration 239, `PROCESS_CORE.md`

## E14 – Termine, Fristen, Kosten

- **«Ich muss warten»** (U136, Migration 300): am Schritt hinter «Geht nicht?», «Worauf?» und «Weiter am» (vorbelegt der nächste Arbeitstag,
  `StepsOut.next_day`). Es ist der Termin mit Grund (`step_dates.reason`), kein Zustand: es sperrt nichts, lässt die Aufgabe los (wer sie auch hat) und
  schickt nichts hinaus. Der geplante Termin mit seinen Namen bleibt darunter und gilt nach «Es geht weiter» wieder (`domain/planning.in_force`).
  Am Tag steht der Schritt wieder oben; liegt der Tag nach «fertig bis», bekommt das Büro sofort die Aufgabe `order-due:<Auftrag>:wait`;
- **Termin je Schritt** mit freiwilligen Namen (`step_dates` append-only), **die Woche** unter «Jetzt» – Warnungen
  (doppelt belegt, abwesend, ohne Nachweis, Betriebsmittel), nie eine Sperre;
- «Fertig bis» vorbei → Aufgabe `order-due:<Auftrag>`;
- **Fristen** aus `documents.valid_until` (am Stück je Art das längste; an Person und Firma jedes Papier, bis «Abgelöst
  durch …» ein länger gültiges am selben Datensatz nennt – das wirkt nur, solange jenes dort hängt; der Vorlauf am
  Papier (`documents.lead_days`, sonst am Artikel, sonst 30 Tage), die Vorlage am Artikel, Aufgabe `deadline:<Dokument>:<Ding>`, «Starten» füllt den Auftrag vor und greift das Stück, «Nicht mehr erinnern»
  mit Grund, beides nur für dieses Datum und dasselbe Ereignis `deadline.dropped`), Vorschlag aus dem Prüfintervall (Monate oder Zählerstand);
- **Die Prüfung eines Stücks** (`deadlines.exam_arts`): der Auftrag ist aus einer Frist gestartet oder nach der Prüfvorlage des
  Artikels. Dann ist «gültig bis» am Prüfprotokoll vorbelegt (ab dem Prüftag), die Fristen der Art «Prüfprotokoll» und der Art
  des Startdokuments ruhen, solange das Stück darin steckt (oder noch nicht gegriffen ist), und ein Protokoll mit Datum löst
  sie ab, auch mit einem kürzeren (`supersede`, dasselbe Ereignis wie «Abgelöst durch …»). In jedem anderen Auftrag löst ein
  Datum nur ein früheres «Prüfprotokoll» ab. Gilt das Protokoll nicht mehr, steht die alte Frist wieder da.
  Fristen, Ablösungen und der Kasten nennen nur Papiere, die die Person sehen darf (`access.visible`); eine Frist an einem
  privaten Teil ohne Schloss ist eine Aufgabe des Admins;
- **«Gehört zu»** jederzeit änderbar, ohne Kreis, Stunden und Kosten rechnen hinauf;
- **Ausbau** als Start «Aus einem Stück» (`piece_removals`; ein ganzes Stück behält seine Nummer, das Eigentum folgt dem Gerät);
- **die Anlage am Stück** (`piece_assets`: linear, höchstens der halbe Satz des Merkblatts der ESTV, gebucht mit
  «abgeschlossen bis» als `depreciation`);
- **Kosten nur für den Admin** – Arbeitssatz = Lohnkosten ÷ gestempelte Stunden der letzten 12 Monate (je Person ab ihrem ersten Monat
  mit Stempeln; wer nie stempelt, zählt nicht), je Auftrag
  Preis − Material − Fremdleistungen − Arbeit, je Gesellschaft die Stunden im Jahr, eine Lücke wird genannt, nie 0 –
  `services/planning` · `deadlines` · `removals` · `assets` · `costing`, Migration 240
