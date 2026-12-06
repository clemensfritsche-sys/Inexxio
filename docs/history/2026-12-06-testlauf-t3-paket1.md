# Testlauf T3 – Paket 1 (06.12.2026)

Bericht des Inhabers aus dem geführten Testlauf (Präfix «T3», 41 Befunde). Beurteilt nach der
Logik des Systems; hier nur, was in Paket 1 gebaut wurde und warum.

## Entscheide des Inhabers
- E-Mail einer neuen Person bleibt **Pflicht** (Nr. 4).
- Das 3D-Modell aus Onshape entsteht **sofort** als Dokument (Nr. 11, Paket 3).
- Der Kopf eines Schritts zeigt **nur den Modulnamen** (Nr. 12) – ersetzt «Der Schritt heisst wie
  sein erster Punkt» aus Testlauf 1 (B4/B23).
- AB und Quittung gehen **immer** durch «Prüfen und freigeben»; das Modul legt nur die Vorwahl
  Mail/Ablegen fest (Nr. 32/33, Paket 4).

## Gebaut
| Nr | Was |
|---|---|
| 1 | Fehlt der Prozess, sagt die Freigabe «ein Prozessschritt – wie entsteht der Artikel?» (`articles.NO_STEP`; kein vorgegebener Weg – ein Beispiel passte nie für alle, z. B. nicht für eine Dienstleistung) |
| 12 | Schrittkopf = Modulname; `modules.name_of` und `ModuleFacts.name` entfernt |
| 14 | «Wie bestellen?» leer: Warnfarbe und Stern |
| 20 | Linie der Wiederholung erst, wenn sie eingeschaltet ist (`loopLine`) |
| 21 | «Lager» gesperrt, wenn es kein greifbares Stück gibt (`ArticleOption.existing`; Verbautes und Verkauftes zählen – Ausbau, Retoure) |
| 24 | Sichtbarer Hinweis, während die KI ein gewähltes Dokument abliest |
| 25 | Eine doppelte Angabe nennt ihre Spalte (aus «Key (…)» von Postgres) – Ursache selbst nicht nachgestellt |
| 26 | Hinweis der Typ-Filter oben statt über der Liste |
| 27 | Verbrauch je Stück zuerst, Summe klein dahinter |
| 28 | Protokoll am Modul mit Namen und «540 mm entnommen für …» (`RecordEntry.name` · `into_name` · `amount`) |
| 30 | Zolltarifnummer in einer Form «8306.29» (`domain/hs`, Migration 196 zieht nach); Summe 0.00 statt «—»; Leistungsbeschreibung nicht abgeschnitten |
| 31 | Gesperrter Hauptknopf der Zahlung nennt den Grund sichtbar darunter |
| 37 | **Ein Dokument kann auf ein Dokument zeigen** (Inhaber 06.12.2026): die alte AGB hängt am neuen Dokument – abgelegt, keine Aufgabe, nicht löschbar, als Kachel auf der Seite des neuen. Verworfen, in dieser Reihenfolge: (1) «einmal in einem Pflichtfeld = keine Aufgabe» (Flicken, versteckt Korrekturen) · (2) «abgelöst durch / frühere Fassungen am Feld» · (3) Ersetzen wie ein Artikel mit `replaced_by_id` und «Inaktiv» (gebaut in `c2ed7d0c`, zurückgebaut: eine Spalte, ein Zustand und Sonderregeln für etwas, das eine gewöhnliche Referenz kann). Die Spalte aus Migration 197 fiel nach der Zwei-Deploy-Regel mit Migration 198 |
| 38 | Zeiterfassung: Wisch zählt ab 60 % |
| 39 | Mail an eine Person: «Guten Tag Vorname Name» steht beim ersten Klick im Text |

## Nicht gebaut (mit Grund)
- Nr. 2 (Partner leer = «beim Ausführen»), 7 (Erlauben im Claude-Client), 10 (Materialname aus der
  Onshape-Bibliothek), 15 (Nummer stand im Log als geschrieben – `onshape.numbered`), 18 (Onshape),
  23 (kein Codeweg gefunden), 36 (die KI übernahm den Text der Person).
- Nr. 13: gemessen 56 px – kein Befund am Code.

## Paket 2 – Person anlegen (06.12.2026)

| Nr. | Entscheid und Umsetzung |
|---|---|
| 5 · 22 | **Die Anlegemaske einer Person zeigt dieselben Abschnitte wie ihr Datensatz** (Inhaber: «einfach das, was schon vorhanden ist, beim Anlegen schon darstellen – keine Sonderregelungen»): Person (Vorname, Nachname, Telefon, Geburtsdatum, E-Mail, Sprache), Adressen, Firma mit Geschäftskonto, Rolle. Pflicht bleibt Name und E-Mail. «Anlegen» schickt alles in einem Aufruf (`PersonCreate.addresses`, über `address_book.add`); das Adressbuch hat dafür einen Entwurfsmodus (`AddressBook.draft`, eine Stelle `Book` für Dienst oder Entwurf). Ein Vorschlag der KI füllt alles vor, auch die Anschriften. |
| 3 · 6 | **Kein «+ Neu» in Auswahlfeldern** (Inhaber: das zentrale «+» ist der eine Weg, keine Abkürzungen). Nicht gebaut. |

## Paket 3 – Onshape (06.12.2026)

- **Befund 8:** der CAD-Link fällt (Feld, Spalte `articles.cad_url` nach der Zwei-Deploy-Regel). Die
  Verbindung stand schon im Log (`onshape.linked`); jetzt mit Version, daraus «In Onshape öffnen»
  auf genau die übernommene Version – nie der Arbeitsstand, denn ein Artikel ändert sich nie.
- **Befund 11:** das 3D-Modell wird beim Übernehmen ein Dokument (ohne Referenz), damit es im
  Entwurf Unterlage eines Prüfschritts sein kann; die Freigabe hängt es an. Verworfen: das Modell im
  Browser halten bis zur Freigabe (dann gibt es im Entwurf keine Nummer zum Wählen).
- **Befund 17:** eine Baugruppe bekommt einen Satz statt «400». Die echte Übernahme (Stückliste aus
  Onshape über die Artikelnummern, die wir ins Teil schreiben) folgt als eigenes Projekt, bald.
- **Wunsch des Inhabers:** kein eigener Knopf oben rechts – «Onshape» ist ein Feld im bestehenden
  «+ Feld hinzufügen», wie jedes optionale Feld.


## Paket 4 – Zahlung (06.12.2026)

- **Befund 29:** die Preisvorgabe zeigt genau die Artikel, die ankommen – je Zeile nur der Preis.
  In der Artikel-Vorlage hat der Artikel noch keine Nummer: die Zeile heisst «Dieser Artikel»
  (`Beleg.THIS` = «self»), die Kopie im Auftrag setzt die Nummer ein (`article_process.mirror`).
- **Befunde 32/33:** Mail oder «Nur ablegen» ist eine Einstellung des Moduls (`config.mail`,
  Standard Mail) – sie gilt überall, wo ein Papier ohne Freigabe hinausgeht (Offerte, Rechnung,
  Handlungen der Partei), und ist die Vorbelegung beim «Prüfen und freigeben». AB und Quittung
  gehen weiter durch einen Menschen.
- **Befund 34:** Abgeben ohne Preis. Im Inland «Ohne Rechnung abschliessen» (kein Papier, danach
  erledigt); ins Ausland die **Proforma-Rechnung** mit «Wert für den Zoll» je Stück (Migration 200,
  `voucher_lines.customs_value`), erledigt mit dem Ausfuhrnachweis (Hinweis: Nummer der
  Veranlagungsverfügung Export und ihr PDF, vom Spediteur bzw. aus Passar). Eine Rechnung mit
  einzelnen Zeilen über null nennt dort ebenfalls den Zollwert. Vorauszahlung brauchte nichts
  Neues: die Rechnung nach der Zusage trägt den QR. **Nicht gebaut:** Proforma für eine Ausgabe
  (Ware zum Lieferanten ins Ausland) – erst, wenn der Fall auftritt.


## Paket 5 – Datensatz-Seite (06.12.2026)

Entwurf als Artefakt «Paket 5 – Datensatz-Seite», vom Inhaber freigegeben («alle Empfehlungen: Ja»).

- **Befunde 19 · 40 · 41: EINE Seitenform für jeden Datensatz.** Vorher zwei Formen (Konto-Abschnitte
  bei Person und Firma, alte Kästen `SPEC.card`/`SpecHead` bei Artikel, Instanz, Dokument) und Reiter
  nur an der Firma. Jetzt: Kopf, mittig die Sprungleiste des Kontos (`RecordPane`), Abschnitte
  (`Card`). Die Einträge der Leiste stehen am Abschnitt (`jump` → `data-jump`), die Leiste findet
  sie – ein zweites Verzeichnis könnte vom Inhalt abweichen. Breit (`wide`): Dokument, Bestand,
  Prozess, Zahlungen. Die Firma ohne Reiter: Verlauf · Zahlungen · Firma · Personen · Dokumente ·
  Website; die Statistik fragt erst, wenn sie ins Bild kommt (`WhenSeen`). Entfernt:
  `detail-tabs.tsx`, `.erp-tab`, `SPEC.card`, `SpecHead`, der Slot `tabs` am Kopf.
- **Bestand:** unverändert in der Sache (Leiste, ein Zustand offen, Instanzen seitenweise, Nummern
  auf Klick), nur als breiter Abschnitt. Die Farben kommen aus dem Katalog (Ampelton) – «Verkauft»
  ist grün; das Grau stand nur im Entwurf.
- **Befund 16:** die Zeile «→ Bezug» bzw. «ohne Bezug» unter jedem Dokument im Feed war gebaut und
  ist auf Wunsch des Inhabers wieder weg (zu laut; ein Dokument ohne Bezug ist ohnehin eine Aufgabe
  mit rotem Zeichen). Die Referenzen stehen wieder nur im Dokument selbst.
- **Abstand unter der Sprungleiste (Inhaber):** die Fläche hatte oben 0 px, der Abstand kam vom
  ersten Abschnitt – stand dort etwas anderes (Streifen «Ersetzt Artikel», Neue Firma), klebte es an
  der Leiste. Jetzt gehört der Abstand der Fläche (`PAGE_TOP`, 56 px), der erste Abschnitt trägt
  oben nichts. **Sprung:** `scrollIntoView` schob auch das Fenster (beim letzten Abschnitt rutschte
  das ERP unter den Kopf der Website); jetzt scrollt nur die Fläche, die Überschrift landet 56 px
  unter der Leiste.
- **Befund 9:** Onshape schlicht – Link, Version, Teil, dann eine kurze Liste, was übernommen wird
  (Name, Abmessungen, Material, Gewicht zum Ankreuzen, 3D-Modell), ein Knopf. Die grauen Sätze
  zwischen den Feldern sind weg.
- **Nicht geprüft im Browser** (Anmeldung über Firebase): Typen, Lint, Tests grün; das Aussehen
  prüft der Inhaber auf Staging.
- **«+» (neuer Punkt des Inhabers): 📷 ist der Dokumentscanner** – derselbe wie «Dokument
  scannen»; mehrere Seiten werden EIN PDF am Server (`documents.one_file`, dieselbe Stelle wie die
  Freigabe).
- **Visitenkarte:** die KI liest das Foto, sucht im Web, was fehlt, und bereitet Firma → Person →
  Dokument vor. Was fehlte: der Dokument-Vorschlag verlor Datei und Referenzen. Jetzt beschreibt
  sich eine Route mit Datei über die Felder ihrer Form (`file` = Schlüssel aus dem Gespräch, `refs`
  auch mit `{"$handgriff": n}`); «Öffnen» füllt den Entwurf samt Referenzen; solange er wartet, ist
  «Öffnen» gesperrt und «erledigt» weist ab (`handgriff.settle` wie «Übernehmen»).
- **Befund 35:** eine Notiz aus dem Gespräch öffnet in der Eingabe ihres Datensatzes (Intern, an
  niemanden), dort ändern, «Speichern» erledigt den Vorschlag (`lib/note-draft`). Nur an der
  Person – nur sie hat eine Eingabe; an anderen Datensätzen bleibt «Übernehmen» in «Auf einen Blick».

### Nachtrag – Entwürfe in derselben Form (Inhaber)

- **Befund:** «Neue Firma» wich ab – eigene graue Fläche ohne Abstand, Felder in zwei Spalten statt
  wie am Datensatz, und ein Knopf «Abbrechen» oben rechts, den kein Datensatz hat. **Wie es dazu
  kam:** die Maske stammt vom 11.10.2026 (CRM Schritt 1), vor den Konto-Abschnitten (22.11.2026);
  dieser Umbau zog die Datensätze nach, die Anlegemasken nicht. Die Person-Maske (Paket 2) übernahm
  den Knopf von ihr. Der Dokument-Entwurf (graue Fläche, «Verwerfen») und die Vorschau eines
  Papiers («Abbrechen») ebenso. Die Regel stand nur in Worten; kein Wächter prüfte sie.
- **Gebaut:** die Firma zeigt beim Anlegen denselben Baustein wie am Datensatz
  (`CompanyIdentity`); der Dokument-Entwurf hat die Abschnitte «Dokument» (breit) und «Bezug» wie
  das Dokument danach (`DocumentLayout` entfernt); jeder Kopf ohne «Abbrechen»/«Verwerfen»; das
  Blatt über der Seite (`Sheet`) schliesst sich selbst (×, Escape). Wächter
  `frontend/scripts/record-page.test.mjs`: Kopf → die eine Fläche; kein «Abbrechen» im Kopf –
  gegengeprüft am alten Stand (schlägt an).
- **Websuche der KI** (Visitenkarte): mit drei Suchen brach sie ab, bevor sie eine Seite gelesen
  hatte. Jetzt fünf (je 1 Rappen), und der Auftrag sagt, wo UID und Rechtsform stehen (UID-Register,
  Zefix, Impressum) – gezielt suchen, dann lesen.
