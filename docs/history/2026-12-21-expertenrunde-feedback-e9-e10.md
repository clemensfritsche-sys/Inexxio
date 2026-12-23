# Expertenrunde 21.12.2026 – Rückmeldungen des Inhabers zu E8 bis E10b

> Protokoll einer Runde (kein Ist-Stand). Grundlage: Zielbild Fassung 9 (R1–R20, Begriffe 17–29, Fälle 9–31, 53,
> 69, 100, Offene Punkte), Bauplan (E11–E14), `PROCESS_CORE.md`, `docs/aenderungsakte.md`, der Code auf `develop`
> am 21.12.2026. Die Zahlen sind Dev-Daten.
>
> Am Tisch: **UX** (Bedienung ERP, Werkstatt-Alltag) | **Lager** (Materialwirtschaft, Rückverfolgung) |
> **Planung** (Produktionsplanung und Einkauf im KMU) | **Treuhand** (Buchhaltung CH, nur wo Geld betroffen) |
> **Architektur** (Datenmodell, eine Sache – eine Stelle, Ableitung statt Spalte).
> Die drei Grundsätze des Inhabers (robust | einfach | so günstig wie möglich, so teuer wie nötig) gelten je Frage.

---

## 1. Kopf des Artikels: Nummer und Fassung doppelt

**Befund aus dem Code**
- `article/article-detail.tsx`: `DetailHeader objectId={id}` zeigt «100000249», dazu `actions={article.version_nr}`
  «100000249-1» mit Hover «Die gültige Fassung.». Die Nummer steht also zweimal.
- `template/template-detail.tsx`: genauso, `actions={latest.version_nr}` («Nr-n», Hover «Die jüngste Fassung –
  nach ihr laufen neue Aufträge.»).
- `detail-frame.DetailHeader` kennt schon `objectIdText` (statt der Nummer) und `objectIdHint` (Hover) – das
  Werkzeug für eine Zusammenführung ist da, ohne neues Bauteil.
- **Befund (Widerspruch):** Änderungsakte **U22** (19.12.2026, «erledigt»): «An der Vorlage selbst heisst sie nur
  ‹Fassung 2› (**Kopf**, Liste, ‹Fassung 2 freigeben›); ‹Nr-n› mit Strich nur, wo sie von aussen genannt wird».
  Der Kopf der Vorlage zeigt aber «Nr-n» – und `frontend/CLAUDE.md` beschreibt genau das («Kopf mit der jüngsten
  Fassung als ‹Nr-n›»). Entweder ist U22 im Kopf nicht umgesetzt, oder der Entscheid wurde stillschweigend
  geändert. Der Artikel folgt heute dem Muster der Vorlage, also derselbe Widerspruch.

**Stimmen**
- **UX:** Zweimal fast dieselbe Zahl liest das Auge als Fehler. Im Kopf will ich *eine* Kennung und ein Wort.
- **Architektur:** R4 sagt nur, was ein Strich bedeutet, nicht dass der Kopf ihn zeigen muss. U22 ist die Regel des
  Inhabers: am Ding selbst «Fassung n», von aussen «Nr-n». Am Artikel gilt sinngemäss dasselbe – eine Regel für
  beide, sonst zwei Wege.
- **Lager:** Das Etikett trägt QR «Nr-n» – das ist «von aussen genannt» und bleibt so. Der Scan öffnet den Artikel;
  im Kopf muss ich dann sehen, *ob die gescannte Fassung die gültige ist*. Das ist die eigentliche Frage am Regal.
- **Planung:** Ohne Fassung (Entwurf) darf nichts Leeres oder Halbes stehen.

**Varianten**
- **(A) Nummer + «Fassung n»** (U22 wörtlich): «100000249 | Fassung 1», ohne Fassung nur die Nummer und das Etikett
  «Entwurf». Hover an «Fassung 1»: «Gültig ist 100000249-1.»
- **(B) Nur «100000249-1»** über `objectIdText`, Hover «Artikel 100000249, gültige Fassung 1». Kürzer, aber widerspricht
  U22 und macht die Nummer des Dings unsichtbar, wo man sie abtippt.
- **(C) Wie heute**, nur leiser. Löst die Irritation nicht.

**Empfehlung: (A)**, für Artikel **und** Vorlage gleich – das setzt U22 im Kopf endlich um. Ohne Fassung steht nur
die Nummer. Nach einem Scan von «Nr-n», die nicht die gültige ist, zeigt der Kopf einen Hinweis «Gescannt: Fassung 1
| gültig: Fassung 2» (das ist Bauplan E13 «Fassung beim Scan» – bis dahin reicht (A)).
**Aufwand:** klein (zwei Stellen, eine Zeile Text, ½ AT mit Wächter-Prüfung `nehmen`/`sep`).
**Offen für den Inhaber:** U22 gilt auch für den Kopf (dann ist die Vorlage nachzuziehen) – oder will er am Kopf
bewusst «Nr-n»? Dann U22 berichtigen.

---

## 2. Umlagern: Lagerplatz 100000250 lässt sich nicht wählen

**Befund aus dem Code (bestätigt)**
- `services/record_labels.numbers`: Personen, Firmen, Aufträge, Vorlagen, Artikel über `lookup.matches` (Teil der
  Nummer **oder** Name); Stücke nur mit `if q.isdigit(): Piece.object_id == int(q)` – **nur die volle 9-stellige
  Nummer**. «00250» oder «Regal» findet kein Stück. `lookup.matches` sagt in seinem eigenen Docstring, warum
  Gleichheit falsch ist («die tippt niemand ab»).
- Das Feld sagt aber «Lagerplatz, Person oder Firma – Nummer oder Name» (`piece-detail.tsx`) – es verspricht, was der
  Server nicht hält.
- Derselbe Weg trifft `piece-ui.findPiece`: «Stück greifen» im Auftrag (`order-pieces.tsx`) und das Stück der
  Garantieverlängerung (`order-lines.tsx`). Gibt man «100000249» ein, findet man den *Artikel*, den `findHolder`
  aber wegfiltert – die Liste bleibt leer.
- Benannt wird ein Stück als «<Artikel>-<n> <Name des Artikels>» (`record_labels`, Zeile ~64) – der Lagerplatz heisst
  in der Liste also «100000249-1 Regal 1» mit seiner eigenen Nummer 100000250 als Kennung.

**Stimmen**
- **Lager:** Am Regal scanne ich. Wer tippt, tippt «Regal» oder die letzten Ziffern vom Etikett. Beides muss gehen.
- **Architektur:** Die Korrektur ist *ein* Join `Piece → Article` und `lookup.matches(q, Piece.object_id,
  articles.NAME)` – dieselbe Regel wie überall, keine neue. Verschrottete Stücke gehören nicht in die Auswahl.
  Achtung Menge: «Schraube» trifft bald hunderte Stücke; das bestehende `limit` reicht, die Liste nennt Ort und
  Zustand nicht – das ist für «Greifen» zu wenig.
- **UX:** Beim Umlagern sind Lagerplätze der Normalfall. Sie zuerst zeigen ist billig und hilft; einen eigenen Filter
  oder Schalter braucht es nicht.
- **Planung:** Beim Greifen im Auftrag hilft «frei bei uns» zuerst mehr als jede Sortierung nach Nummer.

**Varianten**
- **(A) Nur die Korrektur:** Teil der Nummer und Name des Artikels finden Stücke (ohne verschrottete).
- **(B) A + Reihenfolge je Zweck:** `findHolder` zeigt Lagerplätze (Stücke von Betriebsmitteln) vor Personen und
  Firmen; `findPiece` zeigt freie vor gesperrten und die Zeile sagt den Zustand («frei bei uns | Regal 1»). Die
  Reihenfolge entscheidet der Server (ein Parameter `prefer=place|free`), nicht der Browser.
- **(C) Eigene Lagerplatz-Auswahl** (Baum Halle → Regal → Fach). Zu viel für ~1'000 Artikel und ein paar Regale.

**Empfehlung: (A) sofort, (B) im selben Zug, wenn es unter einem Tag bleibt; (C) nicht.** Der Scan bleibt der
Hauptweg; Tippen ist der Rückfall und muss dann wenigstens finden.
**Aufwand:** (A) ½ AT mit Test (Gegenprobe: «00250» findet 100000250, «Regal» findet es, ein verschrottetes nicht);
(B) zusätzlich ½–1 AT.
**Offen:** keiner – das ist ein Fehler, kein Entscheid.

---

## 3. «frei bei uns» | «bei einer Person» | «beim Kunden»

**Befund aus dem Code**
- `domain/piece.where`: endet die Kette bei einer **eigenen Gesellschaft** → «bei uns» (`free`); bei einer **Person des
  Personals** (`staff`) → `person` = **«bei einer Person»**; bei jeder anderen Person oder fremden Firma → `customer`
  = «beim Kunden»; liegt es in einem Stück, das kein Lagerplatz ist → «verbaut».
- `state` gibt für das Personal also **`person`, nicht `free`**; `free_at_us` ist nur `state == "free"`. Ein Stück beim
  Mitarbeiter zählt **nicht** zum Bestand, und «Nachbestellen» (`pieces._reorder`, liest `stock`) kann dadurch
  ausgelöst werden.
- Testanleitung `docs/history/testanleitungen/testanleitung-e9.md` D.1: «Umlagern nach dich selbst → ‹bei einer Person›; Frei bei uns sinkt».
  **Code und Anleitung stimmen überein.** Die Erwartung des Inhabers («an Personal = frei bei uns») stimmt mit
  beiden **nicht** überein – das ist kein Fehler im Code, sondern eine Frage an den Entscheid.
- Zielbild R14 sagt «Halter-Kette endet **bei uns**» – ob eine Person des Personals «uns» ist, lässt der Satz offen.
  Der Code hat es eng ausgelegt (nur die Gesellschaft).
- Kleiner Befund: «Personal» liest der Code aus der **heutigen** Rolle (`UserProfile.role in STAFF_ROLES`). Verliert ein
  Monteur beim Austritt den Zugang (Rolle → `user`), steht sein Werkzeug von da an «beim Kunden». Die Aufgabe
  «Rückgabe» (`payroll_exit.HOLDS`) fängt das auf, das Wort ist aber falsch – besser wäre «bei einer Person» für jede
  Person ohne eigenen Vorgang, oder die Rolle am Tag des Umlagerns.
- Zweiter kleiner Befund: «beim Kunden» heisst auch eine Ansprechperson des **Lieferanten** (Rücksendung, Fall 53) –
  `where` kennt nur Personal | sonst.

**Der Gedanke, einfach erklärt (für den Inhaber)**
- Zwei Fragen stehen hinter jedem Stück: **Wem gehört es?** (Eigentum, aus Herkunft bzw. Beleg, R15) und **Wer hat
  es gerade?** (Ort = Halter-Kette: Fach → Regal → Gesellschaft, oder → Person, oder → Firma).
- **«Frei bei uns»** ist die *eine* Zahl für «kann ich es morgen früh aus dem Lager nehmen?»: uns gehörig, im Lager
  einer unserer Gesellschaften, nicht gesperrt, in keinem Auftrag, kein Betriebsmittel.
- **Werkzeug beim Monteur** gehört uns, ist aber nicht im Lager – wer es braucht, muss den Monteur fragen. Darum
  «bei einer Person», nicht frei. (Werkzeug sollte ohnehin ein **Betriebsmittel** sein – das zählt nie als Bestand,
  R18.)
- **Mietgerät beim Kunden** gehört uns, ist aber beim Kunden – nie Bestand (Wächter-Fall R14). **Kundenmaterial bei
  uns** liegt im Regal, gehört aber nicht uns – auch nie «frei bei uns».

**Stimmen**
- **Lager:** Die enge Auslegung ist richtig. Eine Schachtel Schrauben im Lieferwagen des Monteurs ist für den
  Nachbestell-Vorschlag *nicht* da. Wer «Bestand» aufweicht, bestellt zu spät.
- **Planung:** Einverstanden, aber am Artikel will ich die Stücke beim Personal *sehen*: «frei bei uns 2 | bei
  Personen 1 | beim Kunden 1». Sonst sucht man.
- **UX:** Das Wort «bei einer Person» sagt nicht, bei *wem*. In der Zeile steht der Halter schon (`PieceLine`), gut.
- **Architektur:** Nichts am Modell ändern. Wenn der Inhaber den Lieferwagen als Lager will: der Lieferwagen ist ein
  Stück eines Betriebsmittels (Lagerplatz), das bei der Gesellschaft liegt – dann ist alles darin «frei bei uns»,
  ohne Sonderregel.
- **Treuhand:** Für die Inventur zählt Eigentum, nicht Ort: Stücke beim Personal und Ersatzteillager beim Kunden
  (Fall 100) gehören in den Vorrat. Die Inventurliste darf darum nicht «frei bei uns» lesen, sondern «uns gehörig».

**Varianten**
- **(A) So lassen** (Code = Anleitung), am Artikel die Aufteilung nach Ort zeigen.
- **(B) Personal zählt als «bei uns»** – Werkzeug und Material beim Monteur sind Bestand. Einfacher Satz, aber
  falscher Bestand für Nachbestellen und Planung.
- **(C) Mobile Lager** als Lagerplatz (Fahrzeug, Koffer) – mit dem heutigen Modell schon möglich.

**Empfehlung: (A) + (C) als Gebrauch**, (B) nicht. Klein nachziehen: die Aufteilung am Artikel und das Wort für
Personen ausserhalb (Lieferant ≠ Kunde) bei E13/E14 prüfen.
**Aufwand:** Aufteilung am Artikel ½ AT; nichts am Kern.
**Offen für den Inhaber:** Bestätigen, dass «bei einer Person» nicht Bestand ist (dann ist nichts falsch). Soll die
Inventur (später B-Etappen) «uns gehörig» lesen? (Treuhand: ja.)

---

## 4. Einkauf über einen Auftrag – wer ist «für wen»?

**Befund aus dem Code**
- `services/orders._party`: Partei eines Auftrags ist **immer eine Person**; eine Firma wird abgewiesen («es bestellt
  immer eine Person»). Der Kunde wird im Abschnitt «Kunde» (`order-buyer`) gezeigt.
- Lieferantenrechnung (E6-1, `services/expenses`): Ware **nur am Auftrag**; an der Gesellschaft nur Kosten mit
  Kostenart (`money.BILL_KINDS`). Der Lieferant ist die Partei des Ausgabe-Belegs, nicht des Auftrags – Firma oder
  Person (`expenses.party_problem`).
- Eingang am Artikel «Vom Lieferanten» (`pieces._check_line`): verlangt eine **offene Ware-Zeile** derselben
  Gesellschaft und desselben Lieferanten; der Einstand kommt aus dieser Zeile (`pieces.costs`, `money.landed` am
  Auftrag).
- Start einer Vorlage heute: «ohne Stück» | «neue Stücke» | «vorhandene Stücke» (E10a). «Vom Lieferanten» als
  Start gibt es noch nicht (Zielbild Begriff 10, Fälle 9 | 14 | 69).
- Zielbild Fall 9: «Einkaufsauftrag ‹gehört zu›, Start vom Lieferanten»; Begriff 19/Tabelle 3.1: der Auftrag hat eine
  **Partei** – nicht zwingend einen Kunden.
- **Folge heute:** Der Inhaber kann einen Auftrag mit sich selbst als Partei anlegen, die Lieferantenrechnung mit Ware
  dort buchen und am Artikel den Eingang machen. Technisch geht es – fachlich steht er als «Kunde» seines eigenen
  Einkaufs da, und der Auftrag erscheint in seinen Stunden, Aufgaben und (ab E14) Margen.

**Stimmen**
- **Planung:** Für Lagerware ist der Lieferant die Gegenseite. Im Zielbild ist die Partei des Einkaufsauftrags der
  Lieferant – nach «es bestellt immer eine Person» also seine Ansprechperson (der Verkäufer bei Würth). Das passt, und
  «Kunde» ist dann nur das falsche Wort am Abschnitt.
- **Treuhand:** Ware fürs **Lager** ist Vorrat (Bestandkonto, Aufwand erst beim Verbrauch); Ware für einen
  **Kundenauftrag** ist Materialaufwand dieses Auftrags. Wird Lagerware an einem Scheinauftrag mit «Kunde = Inhaber»
  gebucht, verfälscht das jede spätere Auswertung je Auftrag und je Kunde. Wichtig ist mir: der Einstand bleibt am
  Stück (das ist gebaut) und der Ort der Buchung lässt «Lager» erkennen. Für die MWST (Vorsteuer) ist es gleich.
- **Architektur:** (b) bricht R58 nicht (Beleg am Auftrag *oder* an der Gesellschaft), braucht aber Ware an der
  Gesellschaft ohne Kostenart oder eine Kostenart «Warenvorrat» – und `money.landed` (Bezugskosten nach Wert) rechnet
  heute je Auftrag. Das wäre ein zweiter Ort für Einstand. (c) ein eigener Datensatz «Bestellung» ist genau das, was
  das Zielbild mit «Auftrag nach Vorlage» vermeiden will – nein.
- **UX:** Heute schreibt der Inhaber «für wen: ich» – das versteht in drei Monaten niemand. Mindestens die Wahl der
  Partei muss «Lieferant» heissen können.
- **Lager:** Wichtig ist der Weg Aufgabe «Nachbestellen» → Einkauf → Eingang am Artikel mit Los und Zeugnis. Den gibt es
  schon, er braucht nur einen sauberen Auftrag.

**Varianten**
- **(a) Einkaufsauftrag** mit Partei = **Ansprechperson des Lieferanten**, Vorlage «Einkauf Lager» (Verrechnung
  «keine Rechnung», Start «ohne Stück» heute, «vom Lieferanten» später). Lieferantenrechnung mit Ware am Auftrag,
  Eingang am Artikel aus der Zeile. **Heute ohne Code möglich.**
- **(b) Ware an der Gesellschaft** («Lager») ohne Auftrag: einfacher für reine Lagerware, aber zweiter Ort für
  Einstand und Bezugskosten, und kein Termin «fertig bis» (Lieferverzug, Fall 14).
- **(c) Eigener Datensatz «Bestellung».** Widerspricht dem Zielbild (ein Muster: Auftrag nach Vorlage).

**Empfehlung: (a)** – heute so arbeiten, mit der Ansprechperson des Lieferanten als Partei (nicht sich selbst).
Kleiner Nachzug, sobald möglich (½–1 AT): der Abschnitt heisst «Partei» bzw. «Kunde» | «Lieferant» je nach Vorlage
(eine Angabe «Einkauf» an der Vorlage, Wort abgeleitet), und die Aufgabe «Nachbestellen» bietet «Einkauf anlegen» mit
der Vorlage an. **Start «vom Lieferanten»** (Eingang direkt am Auftrag, Schritt wartet auf Material) und
**«gehört zu»** kommen mit E12 bzw. **E14** nach Bauplan. (b) erst prüfen, wenn die Buchhaltungs-Etappen (B1–B6)
zeigen, dass der Treuhänder Lagerware getrennt sehen muss – dann als Merkmal der Vorlage («Lager»), nicht als zweiter
Ort.
**Aufwand:** (a) heute 0; Wort/Angabe an der Vorlage ½–1 AT; Start «vom Lieferanten» Teil von E12/E14.
**Offen für den Inhaber:** Darf die Partei eines Einkaufs eine Person des Lieferanten sein (Zielbild: ja)? Soll die
Vorlage ein Merkmal «Einkauf» tragen? Treuhänder bei der Wahl (Offener Punkt 3) fragen: Lagerware über Einkaufsauftrag
genügt als Nachweis für den Vorrat?

---

## 5. Teilmenge einer Charge (20 schlechte aus 1'000 Schrauben)

**Befund aus dem Code**
- `pieces.content` ist eine Spalte, `> 0`, gesetzt beim Entstehen; Sperren und Verschrotten (`piece_marks`) gelten
  **für das ganze Stück**. Ein «Abteilen» gibt es nicht; R11 («Rest bleibt im Stück, sonst neues Stück») kommt mit
  **E12** («Inhalt und Rest»). Zielbild Fall 30 «Gutes abteilen» ist Offener Punkt 1 («vor dem Bau des Prüfpunkts
  entscheiden»).
- Achtung für jede Lösung: `pieces._check_line` zählt, wie viel auf einer Belegzeile schon eingegangen ist, als
  **Σ Inhalt der Stücke mit dieser Zeile**. Ein abgeteiltes Stück, das die Zeile erbt, würde doppelt zählen.

**Kann man es heute abbilden?**
- Nicht sauber. Möglich sind nur Notbehelfe: (1) das ganze Stück **sperren** mit Grund «enthält ca. 20 schlechte,
  aussortieren» – der Bestand sinkt um 1'000 statt um 20; (2) die Schlechten physisch weglegen und eine **Notiz** am
  Stück – der Bestand stimmt dann um 20 nicht. «Gefunden» mit 980 neu anlegen und das alte verschrotten **nicht** tun:
  Einstand, Los und Herkunft gingen verloren, und das Verschrotten von 1'000 löst T12 aus.

**Stimmen**
- **Lager:** Das kommt jede Woche vor (Wareneingang, ein paar krumme). Ohne Abteilen sperrt man ganze Schachteln oder
  lügt im Bestand. Ich will: «20 abteilen» → neues Stück mit eigener Nummer und Etikett, Los bleibt gleich.
- **Architektur:** **Ein** Grundbaustein: *Abteilen* (neues Stück aus einem Stück, Herkunft «abgeteilt aus <Nr>»,
  gleiche Fassung, gleiches Los und Zeugnis, gleicher Ort). Danach wirken Sperren, Verschrotten, T12, Greifen
  unverändert. Kein «Verschrotten einer Menge» daneben – das wäre der zweite Weg für dieselbe Sache. Der Inhalt des
  Ursprungs wird abgeleitet (ursprünglicher Inhalt − Σ abgeteilt) – genau das braucht E12 für den Rest. Die Belegzeile
  bleibt am Ursprung; das neue Stück liest Einstand über ihn.
- **Treuhand:** Einstand anteilig je Einheit (`unit_cost` rechnet schon je Einheit) – kein Rundungsrest-Problem, wenn
  der Rest am Ursprung bleibt. T12 (CHF 500) auf den **Wert des abgeteilten Stücks** ist richtig: 20 Schrauben
  verschrottet allein, 1'000 Lager-Hubwerke nicht.
- **Planung:** Bitte nicht auf E12 (Mai) warten, wenn es einzeln vorziehbar ist – aber auch nichts bauen, was E12
  wieder umwirft.
- **UX:** Am Stück eine Handlung «Abteilen» mit Menge, dann sofort «Etikett» für das neue. Die Frage «gesperrt oder
  verschrotten?» stellt man danach am neuen Stück wie gewohnt.

**Varianten**
- **(A) Abteilen vorziehen** als erster Baustein von E12 (Inhalt abgeleitet, Herkunft `split`, Zeiger auf den
  Ursprung, Wächter «Σ Inhalt = ursprünglicher Inhalt»).
- **(B) Verschrotten bzw. Sperren einer Menge** direkt am Stück. Schnell, aber zweiter Weg; das Gesperrte hätte keine
  eigene Nummer, kein Etikett, keinen eigenen Ort.
- **(C) Warten auf E12** und bis dahin ganz sperren.

**Empfehlung: (A) vorziehen**, schmal (nur Abteilen, kein Plan «älteste zuerst», kein Verbrauch am Schritt). Es ist
der Teil von E12, den der Alltag sofort braucht, und er ändert E12 nicht, sondern legt seinen Grund (Inhalt als
Ableitung). Fall 30 (Stichprobe, wer wählt die Messungen) bleibt bei E11.
**Aufwand:** 2–3 AT (Migration: Herkunft `split` + Zeiger, Inhalt-Ableitung an EINER Stelle statt der Spalte zu lesen,
`_check_line` am Ursprung, Etikett, Test der Gegenform «abteilen > Rest»).
**Offen für den Inhaber:** Vorziehen vor E11/E12 – ja? Darf man aus einem *gesperrten* Stück das Gute abteilen
(Lager: ja, das neue ist dann nicht gesperrt – mit Grund)?

---

## 6. Stücke im Auftrag – einfach erklärt

**Befund aus dem Code** – `order_pieces` (E9): greifen und loslassen; ein Stück ist in höchstens einem laufenden
Auftrag (R8, partieller eindeutiger Index); ein gesperrtes nur mit Grund (R17, die Sperre endet dann). Start der Vorlage
(E10a): ohne Stück | neue Stücke (`pieces.receive`, Herkunft «gemacht») | vorhandene Stücke. Der Scan eines Stücks im
laufenden Auftrag öffnet den Auftrag (`ObjectResolution.opens`).

**Die Erklärung für den Inhaber**
1. Ein Auftrag arbeitet an Dingen – an *Stücken* mit eigener Nummer: der Kran, die Konsole, das Hubwerk zur Reparatur.
2. **Greifen** heisst: «dieses Stück gehört jetzt zu diesem Auftrag». **Loslassen** heisst: «nicht mehr».
3. Ein Stück kann nur in **einem** laufenden Auftrag sein – so baut niemand dieselbe Konsole in zwei Kräne ein.
4. Ein gegriffenes Stück ist **nicht mehr «frei bei uns»**; der Bestand und «Nachbestellen» sehen das sofort.
5. Die **Schritte** laufen je Stück: «Schweissen erledigt» an Konsole 1, nicht an Konsole 2 – und wer ein Stück
   scannt, landet direkt in seinem Auftrag.
6. Der **Start** sagt, woher die Stücke kommen: **vorhandene Stücke** (Reparatur, Umbau: man greift, was schon da ist),
   **neue Stücke** (Fertigung: der Auftrag macht n neue des Artikels, sie bekommen beim Anlegen ihre Nummer),
   **ohne Stück** (Beratung, Montage oder Service beim Kunden, wo uns kein Ding gehört und keins entsteht).
7. **Brauchen** Sie es, wenn ein Ding durch die Halle geht oder später nachweisbar sein muss (Garantie,
   Rückverfolgung, Prüfung). **Nicht brauchen** Sie es für reine Arbeit beim Kunden an einer Anlage, die wir nicht
   führen – dann «ohne Stück»; die Stunden zählen trotzdem am Auftrag.

**Stimmen** – **UX:** Das Wort «greifen» ist gut, weil es eine Handlung ist; am Auftrag braucht es oben einen Satz
«Stücke in diesem Auftrag: 3». **Lager:** «ohne Stück» darf nicht der bequeme Standard werden – wo Material verbaut
wird, kommt mit E12 «Womit», das liest den Ort. **Planung:** Für eine Kranmontage beim Kunden mit unserem Kran ist der
Kran das Stück (Garantie ab E13); für einen Service an einem fremden Kran ohne Teile reicht «ohne Stück».

**Empfehlung:** nichts am Code; den Satz 1–7 als ⓘ am Abschnitt «Stücke» und an den drei Kacheln des Starts.
**Aufwand:** ¼ AT (Texte). **Offen:** Soll ein fremder Kunden-Kran, den wir regelmässig prüfen, als Stück «vom Kunden»
geführt werden (dann ja greifen – E14 Fristen brauchen es)?

---

## 7. Feed: nochmals klicken = abwählen → «Jetzt»?

**Befund aus dem Code**
- `app/(erp)/erp/page.tsx`: `onSelect` ruft `open(type, id)` – ein zweiter Klick auf die gewählte Zeile setzt dieselbe
  Wahl noch einmal, nichts geschieht. Es gibt schon `handlers.onReset` (`setSel(null)` …) – der Weg zu «Jetzt» ist also
  da, nur ohne Bedienung im Feed. Ein Escape am Feed gibt es nicht.
- Auto-Save (`lib/saver.ts`): beim Verlassen und beim Wechsel des Datensatzes geht der offene Stand **sofort** hinaus;
  verloren geht beim Abwählen also nichts.
- Am Handy ist der Datensatz eine eigene Seite mit «←» (`onBack` → Liste); «Jetzt» steht dort oben in der Liste – das
  Abwählen braucht es am Handy nicht.

**Stimmen**
- **UX:** Gmail und Outlook kennen kein Abwählen durch nochmaliges Klicken; das Muster heisst «Toggle» und ist
  unsichtbar – niemand entdeckt es, und wer zweimal klickt, weil die Seite langsam lädt, landet unerwartet auf «Jetzt».
  Im ERP lädt ein Datensatz nach (Skeleton) – Doppelklicks sind häufig. Besser ein **sichtbarer** Weg: ein Eintrag
  «Jetzt» zuoberst im Feed (oder das Symbol im Kopf des Feeds) und **Escape**, wenn kein Dialog offen ist.
- **Architektur:** Escape ist im ERP schon belegt durch `useDialog` (der oberste Dialog schliesst zuerst) – Escape am
  Feed darf nur greifen, wenn kein Dialog, kein Blatt und keine Liste offen ist und kein Feld den Fokus hat. Sonst
  schliesst ein Escape gegen eine Vorschlagsliste den ganzen Datensatz.
- **Planung:** Ich will morgens von jedem Datensatz mit einem Klick zu «Jetzt» – das ist der Zweck.

**Varianten**
- **(A) Toggle** (nochmals klicken = abwählen). Billig, aber unsichtbar und mit Doppelklick-Falle.
- **(B) Sichtbarer Eintrag «Jetzt»** zuoberst im Feed (eine Zeile wie die Aufgabe, gewählt, wenn nichts offen ist) +
  Escape ohne offenen Dialog und ohne Fokus in einem Feld.
- **(C) Klick auf das Logo/den Kopf des Feeds.** Ebenfalls versteckt.

**Empfehlung: (B).** Ein sichtbarer Weg statt eines geheimen; Escape als Abkürzung für die, die es wissen. Das Toggle
nicht bauen (Grundsatz robust: ein Doppelklick darf nie die Seite wegnehmen).
**Aufwand:** ½ AT (Zeile + Escape-Regel + Wächter im `dialog.test`, dass ein offener Dialog Vorrang hat).
**Offen für den Inhaber:** Einverstanden, dass «Jetzt» als Zeile im Feed steht statt Abwählen durch Klick?

---

## Befunde in einem Blick (Code ↔ Zielbild, Änderungsakte, Anleitung)

1. **U22 nicht im Kopf umgesetzt:** Vorlage (und Artikel) zeigen im Kopf «Nr-n», U22 verlangt «Fassung n»; die
   Frontend-Doku beschreibt den Code, nicht den Entscheid.
2. **Stücke nur mit voller Nummer suchbar** (`record_labels.numbers`) – gegen `lookup.matches` und gegen den Platzhalter
   «Nummer oder Name»; trifft Umlagern, Greifen und das Stück der Garantieverlängerung.
3. **«frei bei uns» beim Personal:** Code = Testanleitung D (nicht frei). Die Erwartung des Inhabers weicht ab – Entscheid
   nötig, kein Fehler. Nebenbei: Personal wird aus der *heutigen* Rolle gelesen; Lieferanten-Personen heissen «beim
   Kunden».
4. **Einkauf:** Der Auftrag verlangt eine Person «Kunde»; das Zielbild kennt eine Partei (beim Einkauf der Lieferant).
   Heute geht es mit der Ansprechperson des Lieferanten; das Wort «Kunde» passt dann nicht.
5. **Teilmenge:** kein Abteilen vor E12; jede spätere Lösung muss `_check_line` (Σ Inhalt je Belegzeile) beachten.
