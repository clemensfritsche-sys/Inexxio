# Expertenrunde 21.12.2026 (zweite Runde) – Befunde aus vier Testläufen mit Claude in Chrome

> Protokoll einer Runde (kein Ist-Stand). Grundlage: die Befunde B1–B36 aus vier automatischen Testläufen auf Dev
> (21.12.2026), der Code auf `claude/feedback-e9-e10` (= `develop` + PR 354), Dev-Daten nur gelesen. Auftrag des
> Inhabers: **nicht korrigieren, weil es jemandem auffiel** – je Punkt prüfen, ob er wirklich falsch ist oder schon
> gut so, wie er ist. Grundsätze: robust | so einfach wie möglich | so günstig wie möglich, so teuer wie nötig.
>
> Am Tisch (dieselben wie am Vormittag): **UX** (Bedienung ERP, Werkstatt-Alltag) | **Lager** | **Planung**
> (Produktion und Einkauf im KMU) | **Treuhand** (nur wo Geld, Zeit oder Lohn betroffen) | **Architektur**.
>
> Urteile: **Fehler** (widerspricht Regel, Leitbild oder Zielbild, oder bricht) | **lohnt** (Verbesserung, die etwas
> bringt) | **so lassen** (mit Grund) | **Anleitung** (die Testanleitung ist falsch). Aufwand in Stunden (h).

---

## Kurz: was die Runde gefunden hat

Von 36 Befunden sind **6 echte Fehler**, davon zwei mit Geld: **B34** (Stempel ohne Vertrag zählen als Plus – das ginge
mit 125 % in die Schlussabrechnung) und **B2** (die Lieferantenrechnung kennt keine Einheit – der Einstand eines Artikels
in m, kg oder l ist dann falsch, und mit ihm die Grenze CHF 500 von T12). **B19/B11** ist ein Anzeigefehler mit Folgen
(der Auftrag aus dem Feed zeigt 60 s lang «Privat» und **kein Schloss T2**). Dazu **B24** («here»), **B5** («2.000») und
ein Nebenbefund **N1** (das Log bekommt bei jeder Anfrage eine Zeile, wenn eine Person in zwei Browsern angemeldet ist).
Rund ein Drittel der Befunde ist **so lassen** – bewusst so, Testdaten oder ein Artefakt des Testwerkzeugs.

---

## E9 E – Lieferant, Einstand

### B1 – Verfassen setzt die Art «Rechnung»
**Befund:** `document-draft.tsx:252` übernimmt die Art des verfassten Papiers ohne Rücksicht (`if (p.art) setArt(p.art)`),
anders als das Lesen (`:118`, `a || p.art` – der Mensch gewinnt). Das Papier sieht aus wie eine Rechnung von INEXXIO,
weil Verfassen genau das tut: **wir** schreiben ein Papier (`services/composing`, `a4`).
**Stimmen:** Planung: Eine Lieferantenrechnung verfasst niemand, sie kommt als PDF oder Scan. UX: Dass die KI eine vorher
gewählte Art überschreibt, ist unschön, aber im Alltag kommt Verfassen nur mit Vertrag, Zeugnis und eigenen Papieren vor –
dort stimmt die Art der KI. Architektur: «der Mensch gewinnt» wäre eine Zeile; der Nutzen ist klein.
**Urteil: so lassen** (Testbehelf). Die eine Zeile (`setArt((a) => a || p.art)`) nur, falls einmal ein echter Fall auftaucht.

### B2 – Lieferantenrechnung ohne «Einheit» an der Position
**Befund:** `bill-sheet.tsx:76` schickt jede Position mit `unit: null`; der Server setzt dann `money.DEFAULT_UNIT` = «Stk»
(`schemas/expenses.py:30`, `services/expenses.py:294`). Der Eingang am Artikel vergleicht die Einheit der Zeile mit der des
Artikels (`pieces._check_line`, `pieces.py:326`) und der Einstand ebenso (`domain/piece.unit_cost`, `piece.py:135`): ist sie
anders, «zählt die Zeile Stücke». Beispiel: Rechnung «100 m Draht à 2.00 = 200.00», Artikel in m, ein Los mit 100 m →
**Einstand CHF 2.00 statt 200.00**, und die Zeile liesse 100 Lose zu.
**Stimmen:** Treuhand: Der Einstand ist der Wert im Vorrat und die Schwelle von T12 (CHF 500, zweite Person beim
Verschrotten) – ein Faktor 100 daneben ist ein echter Fehler, kein Schönheitsfehler. Lager: Draht, Blech, Öl, Kabel – bei
uns täglich. Architektur: Die Regel ist richtig gebaut (gleiche Einheit → je Einheit), es fehlt nur das Feld; der Server
nimmt `unit` schon an. Keine zweite Regel.
**Urteil: Fehler.**
**Korrektur:** In `bill-sheet` je Ware-Position die Einheit als Knöpfe aus `MONEY_UNITS` (dasselbe Bauteil wie
`order-lines`), vorbelegt «Stk», bzw. aus dem Gelesenen; beim Eingang (`article-stock.LinePick`) bei `same_unit = false`
ein Satz: «Die Zeile zählt Stück, nicht m – der Einstand gilt je Stück.» **Aufwand:** 2–3 h. **Test:** Backend: Zeile
«100 m à 2.00», Artikel in m, Eingang 1 Los à 100 m → Einstand 200.00; Gegenprobe mit «Stk» → 2.00 (heutiges Verhalten).

### B3 – Dialog «Lieferantenrechnung buchen» nicht vorbelegt
**Befund:** Ein verfasstes Papier liest niemand nach (`document-draft.tsx:110`, `source === 'compose'`); vorbelegt wird
aus dem, was die KI aus Scan oder PDF gelesen hat (`reading.BILL_FIELDS` → `facts`).
**Urteil: Anleitung** – mit einem echten PDF testen.

### B4 – Am Stück steht die Rechnung nicht
**Befund:** `routers/pieces.py:82` `_line_text` gibt nur «Text (Lieferant)»; die Zeile kennt aber ihr Geldereignis
(`voucher_lines.money_event_id`) und dieses sein Dokument (`money_events.document_id`) und die Nummer des Lieferanten
(`supplier_number`).
**Stimmen:** Lager: Bei einer Reklamation beim Lieferanten brauche ich vom Stück aus die Rechnung und das Los – in zwei
Klicks. Treuhand: Der Weg Stück → Beleg ist der Prüfpfad des Inventarwerts. Architektur: Nur lesen, was schon da ist;
nichts speichern.
**Urteil: lohnt.** **Korrektur:** `PieceOut` um `bill` (Nummer des Lieferanten, Objektnummer des Dokuments, Auftrag)
ergänzen; am Stück eine Zeile «Lieferantenrechnung <Nr> | <Dokument>» (ObjId öffnet). **Aufwand:** 2–3 h. **Test:**
Stück aus einer Ware-Zeile → `bill` nennt Dokument und Nummer; Stück «gefunden» → leer.

### B5 – «noch 2.000 Stk offen»
**Befund:** `pieces.py:332` schreibt `{left:f}` ohne `normalize()`; dieselbe Form steht in `expenses.py:728`. Die Menge als
Text hat sonst EINE Form (`domain/money._qty` = `normalize():f`, `money.py:1367`) – gebraucht an sechs Stellen, je von Hand.
**Stimmen:** Architektur: Zwei Wege für dieselbe Sache – der Fehler ist die Folge. Die bestehende Form öffentlich machen
(`money.qty_text`) und an allen Stellen lesen.
**Urteil: Fehler** (klein). **Korrektur:** `money.qty_text` + die Stellen in `pieces`, `expenses`, `offers`, `invoices`,
`credits`, `money` darauf. **Aufwand:** 1 h. **Test:** Abweisung nennt «2 Stk»; `qty_text(Decimal("2.000")) == "2"`,
`qty_text(Decimal("100")) == "100"` (nicht «1E+2»).

### B6 – Zeugnis: «fehlt» ohne Satz, der Satz steht unten
**Befund:** Der Server weist richtig am Feld ab (`pieces.py:386`, `field="certificate"`), aber `ObjectSelect` kennt kein
`error`; `article-stock.tsx:157` sammelt darum die Sätze von Lieferant, Zeugnis, Ort und Fassung unter dem Formular. Das
widerspricht dem Leitbild «die Oberfläche schreibt ihn ans Feld». Dass zuerst nur der Satz zum Los kommt, ist richtig: der
Server nennt die erste Lücke.
**Urteil: lohnt.** **Korrektur:** `ObjectSelect` bekommt `error` (wie `Field`), `article-stock` reicht `at.party` |
`at.certificate` | `at.holder` dorthin; dasselbe überall, wo ein `ObjectSelect` heute eine Abweisung darunter sammelt.
**Aufwand:** 1–2 h. **Test:** `scripts/field.test.mjs` bzw. ein Wächter: kein `ErrorText` mit `at.<feld>` neben einem
`ObjectSelect` desselben Feldes.

### B7 – Beim Scrollen im Dialog rutscht die Seite mit, der Fuss der Website verdeckt Knöpfe
**Befund:** Das ERP ist eine Fläche von `100dvh − Kopf` (`erp/page.tsx:247`), darunter steht – gewollt, Entscheid 60 – der
Fuss der Website (`app/layout.tsx:51`). Kommt ein inneres Scrollen (Blatt, Liste, Datensatz) an sein Ende, scrollt der
Browser das **Fenster** weiter: der Fuss schiebt sich herein, der Kopf des ERP unter den Kopf der Website.
`overscroll-behavior` steht nirgends im Frontend.
**Stimmen:** UX: Das passiert mit jedem Mausrad, nicht nur im Test – und genau beim Knopf «Buchen». Architektur: Den Fuss
im ERP wegnehmen widerspräche Entscheid 60; nötig ist nur, dass inneres Scrollen nicht an das Fenster weitergeht.
**Urteil: lohnt.** **Korrektur:** eine Regel in `globals.css` für die ERP-Fläche: `overscroll-behavior: contain` an jedem
Element darin (wirkt nur an Scrollflächen). **Aufwand:** 1 h (mit Hinsehen in Chromium, Rad und Trackpad). **Test:**
`design.test.mjs` prüft, dass die Regel steht; von Hand: ans Ende eines Blatts scrollen → das Fenster bleibt.

### B8 – Knöpfe nur als Symbol, der Name nur im Hover
**Befund:** Bewusst so: Designregel 4 «Symbol vor Text im ERP, der Name im Hover» (`docs/design-system/README.md:41`),
`ui/action.ActionButton`; in einer Leiste mit `Steady` klappt der Name nicht aus, er steht nur in der Blase. **Am Handy
gibt es kein Hover**, und ein Tipp auf einen Knopf handelt, ohne Blase (`hints.tsx`). In der Halle (U38: jede Person auf
ihrem Telefon) sieht man bei «‹Schritt› erledigen» also ein Scan-Symbol und einen Stift – ohne Wort.
**Stimmen:** UX: Für Zeilenknöpfe und Wiederholtes ist das Symbol richtig. Die **eine** Handlung eines Blocks (schwarz,
`tone="primary"`) muss ihr Wort tragen – sonst traut sich in der Werkstatt niemand. Planung: «Eingang buchen», «Greifen»,
«‹Schritt› erledigen» sind die Handlungen, die Lehrlinge zuerst lernen. Architektur: Keine neue Komponente, eine Regel in
`ActionButton`: `primary` zeigt den Namen immer; die übrigen bleiben Symbol.
**Urteil: lohnt** – als Ergänzung der Designregel 4, **Entscheid des Inhabers**. **Korrektur:** `ActionButton` mit
`tone="primary"` zeigt den Namen sichtbar (auch in `Steady`), README Regel 4 um den Satz ergänzen. **Aufwand:** 2 h.
**Test:** `scripts/action.test.mjs`: ein primärer Knopf rendert seinen Namen als Text.

### B9 – Anleitung «Titel» / «Keine»
**Urteil: Anleitung.** Das Dokument hat «Name», die Rückverfolgung heisst «Ohne» (`ARTICLE_WORDS.trace`).

### B10 – «Telefon | fehlt» nach dem Anlegen
**Befund:** Beim Anlegen Pflicht sind nur Name und E-Mail (CLAUDE.md «CRM»); das Telefon gehört zu den Pflichtangaben des
Profils (`required_fields`), und «| fehlt» ist die gewollte Markierung, solange es leer ist.
**Urteil: so lassen.**

### B11 – «Bestellt | Firma INEXXIO GmbH» erscheint nach dem Buchen
Siehe **B19** (dieselbe Ursache). **Zusätzlicher Befund:** Die Person 100000005 ist der eigenen Gesellschaft zugeordnet
(nötig für die Anstellung, `people.employment_problem`). `money.firm_of` (`money.py:105`) und `orders._business`
(`orders.py:98`) fragen nur `people.is_business` – also ist bei **jedem Auftrag für einen Mitarbeiter «Firma INEXXIO GmbH»
vorbelegt**: eine Rechnung von INEXXIO an INEXXIO, z. H. des Mitarbeiters.
**Stimmen:** Treuhand: Ein Personalkauf ist privat; eine Rechnung an sich selbst gibt es nicht. Architektur: Eine Regel an
EINER Stelle: eine eigene Gesellschaft ist für den Auftrag keine Firma (`firm_of` → `None`, wenn `is_own`); `_business`
liest dieselbe Frage.
**Urteil: Fehler** (klein, aber jeder Personalkauf). **Korrektur:** `money.firm_of` und `orders._business` über eine
Funktion «Firma als Käufer» (eigene Gesellschaft ausgenommen). **Aufwand:** 1 h. **Test:** Auftrag für eine Person der
eigenen Gesellschaft → `business = false`, keine Wahl; Gegenprobe fremde Firma → «Firma» vorbelegt.

### B12 – «Die Gesellschaft» im Formular, danach «100000002 INEXXIO GmbH»
**Befund:** Leer heisst «die Gesellschaft des Eingangs» (`article-stock.tsx:153`), das Stück nennt sie dann mit Nummer.
**Urteil: so lassen** – beides stimmt; das Stück zeigt, welche.

### B13 – ⓘ-Texte abgeschnitten
**Befund:** Die Blase wird umbrochen, nicht gekürzt (`.ix-tip`, `globals.css:503`: `max-width: 280px`, `white-space:
normal`), sie hängt am `body` (`TipHost`) und kann nicht abgeschnitten werden. Das «…» kommt sehr wahrscheinlich aus dem
Barrierefreiheitsbaum, den das Testwerkzeug liest (lange Namen werden dort gekürzt).
**Urteil: so lassen** (Testwerkzeug). Unsicher nur, solange es niemand von Hand gesehen hat – einmal mit der Maus prüfen.

---

## E9 F – Sperren, Greifen

### B14 – Feed-Suche: «Keine Treffer», obwohl «Aufträge 1»; ein Stück findet sie nicht
**Befund:** Aufträge, Vorlagen und Artikel sucht der Server; ihre Zeilen gelten nur für **diese** Suche
(`erp/page.tsx:96`, `current = query === search.trim()`). In den 300 ms der Entprellung und bis die Antwort da ist, sind sie
ausgeblendet, die übrigen Zeilen passen nicht → «Keine Treffer» (`feed-panel.tsx:285`), obwohl gleich darauf der Auftrag
kommt. Das Testwerkzeug liest genau in diesem Augenblick. Ein Stück ist kein Typ des Feeds; geöffnet wird es über Scan,
Klick auf die Nummer oder `api.resolveObject` (`page.tsx:111`).
**Stimmen:** UX: «Keine Treffer» während des Ladens ist eine falsche Aussage – die graue Form gehört dorthin. Lager: Wer
die Nummer vom Etikett abtippt, will das Stück, egal welcher Typ.
**Urteil: lohnt** (beides klein). **Korrektur:** (1) Solange die Suche nicht `current` ist oder eine Server-Liste dieser
Suche noch lädt: `Skeleton` statt «Keine Treffer». (2) Ist die Suche eine volle Objektnummer, die keine Zeile trägt: eine
Zeile «<Nr> öffnen» über `resolveObject` (jeder Typ, auch Stück). **Aufwand:** 2 h. **Test:** `feed.test.mjs`: nicht
aktuelle Suche → kein «Keine Treffer»; volle Nummer ohne Zeile → eine Öffnen-Zeile.

### B15 – Verlauf am Stück: leer, mit Schalter nur Rohfelder
**Befund:** Bewusst: der Verlauf zeigt Änderungen nur mit «Änderungen zeigen», und dann technisch `feld: alt → neu`
(CLAUDE.md «Der Verlauf»). Am Stück sind die Änderungen aber die ganze Geschichte (`piece_moves`, `piece_marks`,
`order_pieces`), und die Felder sind interne Ids (`order_id: 12`, `piece_id: 11` – Dev-Verlauf von 100000267). Das ⓘ am
Grund (`piece-detail.tsx:176`) verspricht «im Verlauf», ohne den Schalter zu nennen.
**Stimmen:** Lager: Für ein Stück will ich den Lebenslauf: eingegangen (Lieferant, Los) – umgelagert nach Regal 3 –
gesperrt «Gewinde beschädigt» – gegriffen für Auftrag 100000236 – losgelassen. Das ist Rückverfolgung. Architektur: Nicht
den Verlauf umbauen (er ist für alle Datensätze gleich), sondern am Stück die **Tatsachen** lesen, die es schon gibt –
abgeleitet, nichts gespeichert. UX: Bis dahin wenigstens das ⓘ ehrlich.
**Urteil: lohnt** – in zwei Schritten. **Korrektur:** sofort das ⓘ «steht am Stück und im Verlauf (‹Änderungen zeigen›)»;
dann ein Abschnitt «Lebenslauf» am Stück aus den drei Tabellen (Tag, wer, was, mit Nummer und Name des Auftrags bzw. Halters).
**Aufwand:** ¼ h + ½–1 AT. **Test:** Stück eingehen, umlagern, sperren, greifen, loslassen → fünf Zeilen in dieser Reihenfolge.

### B16 – In «Stück greifen» sieht man die Sperre nicht
Siehe **Frage 2 (b)**. **Urteil: lohnt** (dort gelöst).

### B17 – Abweisung nennt nur die Nummer des Auftrags
**Befund:** Konvention: der Satz nennt die Sache mit Nummer **oder** Name in «» (CLAUDE.md «Fehler»); die Nummer ist die
Kennung, ein Klick darauf öffnet.
**Urteil: so lassen.**

### B18 – «Loslassen» (Stück) ohne Rückfrage, Wort nur im Hover
**Befund:** Bewusst: «Eine Rückfrage gibt es nicht – die Sicherheit kommt aus den Guards» (`ui/action.tsx`). Loslassen ist
umkehrbar (wieder greifen; ein gesperrtes nur mit Grund). Das Wort: siehe B8 (nur die primäre Handlung trägt es immer).
**Urteil: so lassen.**

### B19 – «Bestellt: Firma | Privat» wechselt «von selbst»
**Befund:** Der Wert wechselt nicht – im Log steht `business ∅→true` beim Anlegen, danach keine Änderung (Dev, Auftrag
100000281). Es wechselt die **Anzeige**: `order-detail.tsx:37` setzt die Zeile des Feeds als `initialData`. Die Liste
liefert bewusst ohne Einzelheiten (`routers/orders.py:30` und `:45`: `firm`, `why_buyer`, **`lock`** nur mit `detail`).
React Query hält `initialData` 60 s für frisch (`use-feed.ts:13`), also zeigt der Auftrag bis zum nächsten Nachladen
«Bestellt: Privat» (weil `firm` leer ist), kann nicht umschalten (`may_buyer = false`) und zeigt **das Schloss T2 nicht**.
Erst eine Handlung (Greifen, Buchen) lädt nach – dann «Firma INEXXIO GmbH». Artikel und Vorlage tragen in der Liste
dieselbe Antwort wie einzeln – dort ist `initialData` harmlos.
**Stimmen:** UX: Ein Feld, das «von selbst» umspringt, zerstört Vertrauen. Treuhand: «Privat» oder «Firma» entscheidet
über die Rechnungsanschrift – die Anzeige muss stimmen. Architektur: Die Liste ist eine andere Antwort als der Datensatz;
sie darf ihn nicht vertreten. Einfachste richtige Korrektur: `initialData` am Auftrag weg (die graue Form für ~100 ms).
**Urteil: Fehler.** **Korrektur:** `order-detail.tsx`: kein `initialData` aus der Feed-Zeile. **Aufwand:** ½ h + Wächter.
**Test:** `scripts/queries.test.mjs`: `initialData` nur in Detailansichten, deren Liste dieselbe Antwort liefert (Liste
der erlaubten: Artikel, Vorlage); Gegenprobe: am Auftrag eingefügt → rot.

---

## E10 B – Schritte

### B20 – Vorlage 100000261-2: Schritt 3 nur «Bauen»
**Urteil: so lassen** (Testdaten, vom Inhaber so angelegt).

### B21 – Fähigkeiten unter «Mitarbeit»
**Befund:** `user-detail.tsx:233` – der Abschnitt heisst «Mitarbeit» (beim Personal), dort steht `Competences` (`:240`).
**Urteil: Anleitung.**

### B22 – Einen Datensatz schliessen (Abwählen)
**Befund:** `erp/page.tsx:253` ruft bei jedem Klick `open(…)`; der Weg zu «Jetzt» ist da (`handlers.onReset`, `:238`), nur
ohne Bedienung. Am Handy ist es eine eigene Seite mit «←» – dort braucht es nichts.
**Stimmen:** UX (am Vormittag gegen das Umschalten): unsichtbar, Doppelklick-Falle beim Laden. Planung: Der Inhaber will
von jedem Datensatz mit einem Klick zu «Jetzt» – und er klickt in der Liste. Architektur: Die Falle lässt sich ohne neue
Fläche schliessen: der zweite Klick gilt erst, wenn der Datensatz schon offen war (nicht im selben Doppelklick, nicht
während er lädt). Eine Zeile «Jetzt» im Feed wäre ein zweites Element neben der Aufgabe zuoberst – mehr Fläche für
dieselbe Sache. Escape: braucht eine Regel gegen Dialoge, Listen und Felder; der Inhaber drückt keine Tasten – weglassen.
**Urteil: lohnt – so, wie der Inhaber es will, mit Schutz.** Kein Escape, keine Zeile «Jetzt».
**Wie es für ihn aussieht:** Er klickt links auf die Zeile, die gerade offen (farbig hinterlegt) ist, und rechts erscheint
wieder «Jetzt» mit seiner Aufgabe. Fährt er mit der Maus über die offene Zeile, sagt die Blase «Nochmals klicken: schliessen».
**Korrektur:** `onSelect`: ist die Zeile die gewählte und seit mindestens 500 ms offen → `onReset`; sonst `open`.
`data-tip` an der gewählten Zeile. **Aufwand:** 1 h. **Test:** `feed.test.mjs`: zwei Klicks im Abstand < 500 ms lassen
den Datensatz offen, ein späterer Klick schliesst.

### B23 – «‹Schritt› erledigen» öffnet sofort die Kamera
**Befund:** Bewusst: der Scan ist der Normalfall (R57), «Ohne Scan» verlangt einen Grund. Das fehlende Wort: B8.
**Urteil: so lassen.**

### B24 – «here» statt «Bei uns»
**Befund:** `order-steps.tsx:63` setzt `step.where` roh in die Zeile; das Wort steht in `vocab.TEMPLATE_WORDS.where`
(aus `domain/template.py:46`). Die Vorlage (`template-steps.tsx:97`) macht es richtig.
**Urteil: Fehler.** **Korrektur:** `lookup(TEMPLATE_WORDS.where, step.where)`; im Schema `schemas/step.py:56` `where` als
`Literal` der Schlüssel, damit der Typ die Wahl kennt. **Aufwand:** ¼ h. **Test:** ein Wächter in `words.test.mjs` bzw.
`house.test.mjs`: kein Feld aus `TEMPLATE_WORDS` wird ohne `lookup` gerendert (Gegenprobe mit der alten Zeile).

### B25 – Auftrag 100000281 in EUR
**Befund:** Richtig nach der Regel (`money.sale_currency`: Land der Rechnungsanschrift). Der Auftrag ist «Firma», die
Geschäftsanschrift von 100000005 liegt in Konstanz (DE) – darum EUR und `abroad: true` (Dev gelesen).
**Urteil: so lassen** (Testdaten). Mit der Korrektur zu B11 wird der Auftrag eines Mitarbeiters privat – dann CHF.

### B26 – «Für» findet keine Firma
**Befund:** Bewusst: es bestellt immer eine Person (`orders._party`). `people.search` findet die Personen einer Firma über
ihren **Namen** (`people.py:295`), nicht über ihre **Nummer**.
**Urteil: lohnt (klein)** – nicht die Firma wählbar machen, sondern: wer die Nummer der Firma tippt, bekommt ihre Personen.
**Korrektur:** `CompanySettings.object_id` als weitere Spalte in `people.search`. **Aufwand:** ½ h. **Test:** Suche
«100000002» findet die Personen der Firma; Gegenprobe ohne Zuordnung nicht.

### B27 – «Jetzt»: dreimal «100000005 Clemens Fritsche», die neue Aufgabe fehlt
**Befund:** Dev gelesen: `next` sind drei Aufgaben `field:100000005:staff.ahv_nr` | `…civil_status` | `…iban`, alle am Teil
«lohn» derselben Person, `what` leer (`now.py:40` kennt nur Schritte). Sie sind älter (18:01) als die Aufgabe des Auftrags
(18:56) – nach dem Arztpraxis-Modell kommen sie zuerst. Richtig gerechnet, aber unlesbar: drei gleiche Zeilen ohne Inhalt.
**Stimmen:** UX: «Jetzt» ist die Startseite; drei gleiche Zeilen sehen aus wie ein Fehler. Architektur: Eine Aufgabe trägt
keinen Satz – das bleibt. Aber dieselbe **Stelle** (Datensatz + Teil) ist für den Menschen eine Sache: eine Zeile mit
Anzahl. Das Wort der Stelle für Pflichtfelder gibt es schon (der Titel des Feldes).
**Urteil: lohnt.** **Korrektur:** `now.py`: Aufgaben derselben Stelle zu einer Zeile zusammenfassen («Lohn | 3 Angaben
fehlen» bzw. die Titel der Felder), `what` für Pflichtfelder aus dem Titel des Feldes. Die nächsten drei zählen dann
Stellen. **Aufwand:** 3–4 h. **Test:** drei Feld-Aufgaben einer Person + ein Schritt → zwei Zeilen, der Schritt sichtbar.

### B28 – Nach «Nehmen» bleibt die rote «1»
**Befund:** Bewusst: die Aufgabe ist jetzt meine und weiter zu tun; «Nehmen» verschwindet (`detail-frame.tsx:300`).
**Urteil: so lassen.**

### B29 – Tab nach dem Namen eines neuen Artikels springt in den Fuss
**Befund:** «Anlegen» steht im Kopf (vor dem Feld); nach dem Feld folgt im Dokument der Fuss der Website. Die Reihenfolge
ist richtig, das Fenster scrollt dabei – dieselbe Ursache wie B7 nur über die Tastatur.
**Urteil: so lassen** (mit B7 genügt es).

### B30 – «ist dran» heisst zweierlei
**Befund:** `domain/steps.py:28` «ist dran» = der Schritt ist für dieses Stück fällig; `order-steps.tsx:74` «Du bist dran.»
= du hast die Aufgabe genommen.
**Stimmen:** UX: Im selben Block zweimal «dran» mit zwei Bedeutungen. Das Personen-Wort gehört zu «Nehmen».
**Urteil: lohnt (klein).** **Korrektur:** Person: «Du hast diesen Schritt.» | «<Name> hat ihn.» | «Noch niemand hat ihn
genommen.»; das Wort am Stück bleibt. **Aufwand:** ¼ h. **Test:** keiner nötig (Text).

---

## E10 G – Stunden

### B31 – Kommen/Gehen: Klick wirkt nicht
**Befund:** Bewusst: «Ein Klick allein stempelt nicht – das Wischen ist die Bestätigung» (`time-swipe.tsx:8`); Ziehen mit
der Maus geht (`onPointerDown/Move/Up` mit Pointer-Capture), Tastatur Pfeil oder Enter. Das Testwerkzeug kann schlecht
ziehen. Nebenbei: der Kommentar sagt 70 %, der Code löst bei 60 % aus (`TRIGGER = 0.6`, `:17`).
**Urteil: so lassen** (Testwerkzeug); den Kommentar auf 60 % berichtigen.

### B32 – «Loslassen» der Aufgabe nur unter «Jetzt»; dasselbe Wort für Stück und Aufgabe
**Befund:** `now.tsx:46`; am Auftrag steht nur «Nehmen» (`TakeTask`, R78). Wer am Auftrag pausiert, muss zu «Jetzt».
**Stimmen:** UX: Wo ich nehme, lasse ich los. Lager: Ein Wort für «nicht mehr meins» ist gut – Stück und Aufgabe dürfen es
teilen. Architektur: R78 sagt, wo «Nehmen» steht; «Loslassen» an derselben Stelle ist dieselbe Regel.
**Urteil: lohnt** (Ort), das **Wort so lassen**. **Korrektur:** `TodoChip`: ist die Aufgabe meine, daneben «Loslassen»
(`api.letGo`). **Aufwand:** 1 h. **Test:** `nehmen.test.mjs` um «Loslassen nur dort, wo Nehmen steht, und in ‹Jetzt›».

### B33 – «Stunden» sieht anklickbar aus
**Befund:** Eine Überschrift mit Blase (`order-steps.tsx:240`, `data-tip`), kein Knopf.
**Urteil: so lassen.**

### B34 – Eintritt 21.12., Stempel 1.–15.12. zählen +143 h
**Befund:** Dev gelesen: ein Vertrag ab 21.12.2026 (die früheren ohne Lohn hat Migration 215 entfernt), die Stempel davor
stehen weiter. Schreiben ohne Vertrag ist verboten (`time_entries.py:65`, `_no_contract`) – **aber das Konto beginnt beim
ersten Stempel** (`time_ledger.py:226–228`, `starts` mit `blocks_by_day`) und rechnet Tage ohne Vertrag mit Soll 0 und vollem
Ist. Dieselbe Lücke öffnet eine **Berichtigung**, die den Stichtag hinter vorhandene Stempel schiebt
(`employment.correction_problem` prüft nur «abgerechnet»).
**Stimmen:** Treuhand: Das Stundenkonto geht in die Schlussabrechnung (Stundenkonto ± am Austrittstag, Überzeit mit
125 %) – 143 h ohne Vertrag wären ausbezahltes Geld ohne Grundlage. Rechtlich ist Arbeit vor dem Vertrag trotzdem Arbeit
(OR 320 Abs. 2) – dann ist der **Vertrag** falsch, nicht das Konto; das muss sichtbar werden, nicht still zählen.
Architektur: «Stempel nur mit Vertrag» ist die Regel; das Konto muss dieselbe lesen. Zwei Formen: das Konto zählt nur Tage
mit Vertrag, und eine Berichtigung darf keine Stempel aus dem Vertrag schieben.
**Urteil: Fehler.** **Korrektur:** (1) `time_ledger._day`: ohne Vertrag am Tag zählt das Ist nicht, der Tag trägt den
Hinweis «Kein Vertrag – zählt nicht» (Admin sieht ihn im Kalender). (2) `employment`: ein neuer oder berichtigter
Stichtag, der Stempel aus jedem Vertrag fallen liesse, wird mit Satz am Feld `valid_from` abgewiesen («Am 1.12.2026 stehen
Stempel – der Vertrag muss sie decken.»). **Aufwand:** 3–4 h. **Test:** Konto mit Stempel vor dem ersten Vertrag → 0;
Berichtigung des Stichtags hinter einen Stempel → 422 am Feld; Gegenprobe vor den Stempel → geht.

### B35 – Konto +143:03, gestempelt 143:02
**Befund:** Das Konto rundet je Tag (`tk.whole`, Soll, Pause, «Stand gestern»); «Total gestempelt» (`task_time.py:50`)
rundet die Summe einmal, mit `round()`. Eine Minute Unterschied ist die Folge zweier Rundungen derselben Sekunden, keine
falsche Zeit. (Die 143 h selbst sind B34.)
**Stimmen:** Architektur: Zwei Rundungen derselben Sache sind unschön; aber die Stunden je Auftrag sind eine Zuordnung, kein
Konto. Treuhand: Eine Minute ohne Geldwirkung – nicht anfassen.
**Urteil: so lassen.**

### B36 – Anleitung G: «Summe = heute gestempelt»
**Urteil: Anleitung.** «Total gestempelt» ist der gewählte Monat bzw. das Jahr (`time-orders.tsx`).

---

## Frage 2 – Stück-Suche: Name des Artikels, Reihenfolge, verschrottete

**Befund:** `record_labels.numbers` (`record_labels.py:112`) findet ein Stück heute nur über einen Teil **seiner** Nummer
(PR 354). `findHolder` und `findPiece` (`piece-ui.tsx:34`, `:41`) filtern die allgemeine Referenzsuche
(`documentTargets`) im Browser nach Typ; Zustand und Ort kennen sie nicht. Ein Lagerplatz heisst «<Artikel>-<n> <Name>» –
alle Stücke von «Regal» heissen «Regal», unterscheiden sich nur in der Nummer.

**Stimmen:** Lager: «Regal» oder «Schraube» tippen muss gehen; beim Greifen sehen, ob es gesperrt ist (B16), sonst merke
ich es erst nach dem Klick. Planung: Freie zuerst. UX: Beim Umlagern sind Lagerplätze der Normalfall. Architektur: Die
allgemeine Referenzsuche muss **alle** Stücke finden – auch verschrottete (ein Dokument hängt man an ein verschrottetes
Stück, z. B. das Papier zum Verschrotten). Zweck-Regeln (ausblenden, ordnen, Zustand) gehören nicht dorthin, sondern in
eine Suche der Stücke, die dieselbe Treffer-Regel liest.

**Entscheid:**
- **(a) Ja** – in `record_labels.numbers`: ein Stück auch über Name **und Nummer seines Artikels** (Join `Piece → Article`,
  `lookup.matches(q, Piece.object_id, Article.object_id, articles.NAME)`), nicht nur bei Ziffern. Überall gleich.
- **(b) Ja, über eine Suche der Stücke** `pieces.search(q, purpose)` (eine Route `GET /erp/pieces?q=&for=grip|place`):
  dieselbe Treffer-Regel, je Zeile der Zustand (`domain/piece.state`) und der Halter; `grip`: frei bei uns zuerst, dann
  der Rest mit Zustand («gesperrt», «im Auftrag 100000236») – löst B16; `place`: Stücke von Betriebsmitteln (Lagerplätze)
  zuerst. `findPiece` liest sie; `findHolder` = Lagerplätze aus ihr, dann Personen und Firmen wie heute.
- **(c) Teilweise** – verschrottete **nur** in `pieces.search` weg (man kann sie weder greifen noch etwas hineinlegen);
  in der allgemeinen Referenzsuche bleiben sie.
**Aufwand:** (a) 1 h; (b)+(c) 4–6 h. **Test:** «Regal» findet den Lagerplatz, «00250» ebenso; `for=grip` bringt frei vor
gesperrt und kein verschrottetes; `documentTargets` findet das verschrottete weiter.

---

## Nebenbefunde (beim Lesen der Dev-Daten)

**N1 – Das Log bekommt bei jeder Anfrage eine Zeile.** Im Verlauf von 100000005 springt `last_login_at` bei jeder Anfrage
zwischen zwei Werten hin und her (21.12. 12:00 ↔ 24.11. 18:01) – die Person ist in zwei Browsern angemeldet, `core/auth.py:137`
schreibt jede Abweichung. Jede Anfrage wird so eine Zeile im unveränderlichen Log. **Urteil: Fehler.** **Korrektur:** nur
schreiben, wenn die Anmeldung **neuer** ist (`login > user.last_login_at`). **Aufwand:** ½ h. **Test:** zwei Tokens
abwechselnd → eine Änderung, nicht n.

**N2 – Kommentar 70 % / Code 60 %** im Wischknopf (siehe B31).

---

## Das bauen wir (nach Wert geordnet)

1. **B34** Stempel ohne Vertrag zählen nicht; Stichtag darf keine Stempel verlieren – 3–4 h (Geld).
2. **B2** Einheit an der Lieferantenrechnung – 2–3 h (Einstand, T12).
3. **B19** Auftrag ohne `initialData` aus der Liste (Anzeige, Schloss T2) – ½ h + Wächter.
4. **B11** eigene Gesellschaft ist nie die Käuferin-Firma – 1 h.
5. **N1** `last_login_at` nur vorwärts – ½ h.
6. **B24** «Bei uns» statt «here» – ¼ h; **B5** eine Form der Menge `money.qty_text` – 1 h.
7. **Frage 2** (a) sofort, (b)+(c) mit B16 – 5–7 h.
8. **B7** `overscroll-behavior: contain` im ERP – 1 h.
9. **B27** «Jetzt» je Stelle eine Zeile mit Wort – 3–4 h.
10. **B22** nochmals klicken schliesst (mit Schutz) – 1 h; **B32** «Loslassen» an der Stelle – 1 h; **B30** Wörter – ¼ h.
11. **B8** die primäre Handlung trägt ihr Wort – 2 h, **nach Entscheid des Inhabers** (Designregel 4).
12. **B4** Rechnung am Stück – 2–3 h; **B6** Abweisung am Referenzfeld – 1–2 h; **B14** Laden statt «Keine Treffer», volle
    Nummer öffnet – 2 h; **B26** Firmennummer findet ihre Personen – ½ h; **B15** ⓘ sofort, Lebenslauf am Stück ½–1 AT.

Zusammen rund 4–5 Arbeitstage; 1–6 allein rund 1½ Tage.

## Bewusst nicht

- **B1** Art beim Verfassen (Testbehelf), **B10** Telefon «fehlt», **B12** «Die Gesellschaft», **B13** ⓘ (Testwerkzeug),
  **B17** Nummer im Satz, **B18** keine Rückfrage beim Loslassen, **B23** Kamera zuerst, **B25** EUR (Testdaten),
  **B28** rote «1» bleibt, **B29** Tab in den Fuss, **B31** Klick stempelt nicht, **B33** «Stunden», **B35** eine Minute.
- Keine Zeile «Jetzt» im Feed und kein Escape (B22), keine Firma als Partei eines Auftrags (B26), kein neues Wort für das
  Loslassen der Aufgabe (B32), keine zweite Rundung der Stunden (B35).
- **Anleitung berichtigen:** B3 (mit PDF testen), B9 («Name», «Ohne»), B20 (Testdaten), B21 («Mitarbeit»), B36 (Monat).

## Offen für den Inhaber

1. **B8:** Darf Designregel 4 ergänzt werden – «die eine schwarze Handlung eines Blocks trägt ihr Wort, auch am Handy»?
2. **B22:** Einverstanden mit «nochmals klicken schliesst», ohne Escape und ohne eigene Zeile «Jetzt»?
3. **B34:** Bei Stempeln ohne Vertrag (heute nur 100000005 auf Dev): den Vertrag auf den 1.12. berichtigen oder die Stempel
   stehen lassen (sie zählen nach der Korrektur nicht)?
