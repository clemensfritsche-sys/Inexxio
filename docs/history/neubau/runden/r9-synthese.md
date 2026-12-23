# R9 · Runder Tisch · Fassung 8

Stand 17.12.2026 · Konzept, Repo nur gelesen. **FÄ** Fälle · **PR** Projekte (PL, EK Konstrukteur, AR PLM) · **CA**
Chefarchitekt · **RT** Red Team · **UX** · **WS** Werkstatt R8. **G1** robust · **G2** einfach · **G3** günstig.

## A · Zusammenfassung für den Inhaber

1. Die fünf Teams sind sich im Kern einig: das Modell trägt, es braucht kein neues Modul, aber vier neue Angaben.
2. Neu: **wer wie lange an einem Auftrag war**, **wer und was in welcher Woche belegt ist**, **wann eine Prüfung oder
   ein Zeugnis abläuft** und **Fassungen auch für Artikel** – alles aus dem, was man ohnehin festhält.
3. Für die Stunden stempelt niemand doppelt: wer eine Aufgabe nimmt, bucht ab da seine Zeit auf diesen Auftrag.
4. Die Wochenplanung warnt nur («Hebebühne am 14.4. doppelt»), sie sperrt nie.
5. Prüffristen hängen am Ding selbst (Kran, Lieferwagen, Drehmomentschlüssel, Schweisszeugnis) und werden fällig eine Aufgabe – beim Kunden auch eine Verkaufschance.
6. Ein Artikel bekommt eine neue Fassung statt einer neuen Nummer, solange das neue Teil überall passt, wo das alte hinging.
7. Qualität schützt **eine** Regel: bevor ein Stück das Haus verlässt, ein Papier oder Geld hinausgeht oder eine Fassung
   gilt, muss jede Pflichtprüfung gemacht und, wo verlangt, von einer zweiten Person bestätigt sein.
8. Die Oberfläche zeigt je Bildschirm nur, wo etwas steht und was jetzt zu tun ist; Regeln sieht nur, wer eine Vorlage baut.
9. Uneinig sind die Teams bei der Genauigkeit der Stunden und beim Arbeiten ohne Netz – das entscheidest du (Teil F).
10. Einige Rechtsfragen (Maschinenverordnung ab 2027, Selbstprüfung beim Schweissen, Stunden je Person auswerten) kann
    kein Team sicher beantworten; sie gehören vor eine Fachstelle (Teil G).

---

## B · Das Modell «Fassung 8» auf einer Seite

**Begriffe (12, wie CA; drei geschärft).** Aus dem heutigen ERP unverändert dazu: Person, Firma, Dokument, Nachricht, Kompetenz.

1. **Ding** – alles mit einer 9-stelligen Nummer.
2. **Artikel** – was etwas ist; Nachweisstufe *einzeln · Charge · ohne* (Pflichtwahl ohne Vorbelegung); Eigenschaften *tragend*, *Betriebsmittel*.
3. **Stück** – das Einzige, was sich bewegt; Inhalt (1 bei einzeln), Ort, Etikett nur wenn gescannt; **trägt Artikel- und Vorlage-Fassung**.
4. **Vorlage** – das Rezept; Auslöser *Hand · Kalender · Frist an einem Ding*.
5. **Fassung** – eingefrorener Stand eines Artikels **oder** einer Vorlage; beim Artikel Reifegrad *Muster · Serie*.
6. **Auftrag** – läuft nach einer Fassung; Termin *ab | bis*; Ausgang *erfüllt · teilweise · gescheitert*.
7. **Schritt** – ein Werkstattwort aus einer Familie; darf einen **Termin** tragen.
8. **Tatsache** – was geschah; Logeintrag, unveränderlich.
9. **Beleg** – Vereinbarung über Geld mit einer Partei; Halte Offerte · Zusage · Rechnungen.
10. **Aufgabe** – abgeleitet: wer jetzt etwas tun muss, bis wann.
11. **Abweichung** – im Auftrag anders als die Fassung, mit Grund.
12. **Absicherung** – *frei · Pflicht ⛨ · zu zweit*, geprüft am **Tor**.

**Regeln (24).** 1–20 vom CA, teils geschärft; 21–24 neu.

1. Nur Stücke bewegen sich; Ort, Rest, Status, Bestand und Eigentum sind Ableitungen aus Tatsachen.
2. Jedes Stück hat eine Nummer; ein Etikett bekommt, was gescannt wird.
3. «Einzeln» wird ganz gescannt, bei «Charge» das Gebinde plus Menge, «ohne» braucht keinen Scan.
4. Eine Menge kleiner als der Inhalt wird ein neues Stück, wenn das Ziel sie nicht aufnimmt; ein gescanntes Stück entsteht nie neu.
5. Der Eingang verlangt die Herkunft nach Nachweisstufe und hält den Einstandspreis der Belegzeile fest; ohne Zeugnis kommt nichts in ein tragendes Produkt.
6. Eigentum folgt Rechtsgrund und Besitz; Verbautes gehört dem Eigentümer des Trägers; ein Wechsel dadurch erzeugt die Aufgabe «Verrechnen».
7. Eine Sperre ist eine Tatsache mit Grund und endet, wenn ein Auftrag das Stück greift; verschrottet ist endgültig.
8. Artikel und Vorlage ändern sich nur durch eine neue Fassung, freigegeben von der verantwortlichen Person mit Grund nach bestandenem Probestart; eine neue Artikelnummer gibt es nur, wenn das neue Teil nicht überall passt, wo das alte hinging.
9. Jede Änderung an einem ⛨-Schritt oder einem tragenden Artikel braucht vor der Freigabe eine zweite Person.
10. Ein Auftrag behält seine Fassung; eine Korrektur erreicht ihn nur als vorgeschlagene Abweichung, bei ⛨ haltend am Tor.
11. Jedes Stück trägt die Fassungen, nach denen es entstand; «auf Fassung n bringen» ist eine Tatsache, die sie ändert.
12. Weichen gibt es nur als «nur wenn» (Startwert oder frühere Antwort) und als Folge einer Antwort: weiter · nacharbeiten (neuer Schritt oder nochmals ab X, höchstens n-mal, dann gesperrt mit Aufgabe) · Ende mit Ausgang.
13. «Gleichzeitig» ist eine Gruppe einer Ebene; ein Teilauftrag läuft nebenher und wird mit «erst wenn» abgeholt.
14. Kein Sprung nach vorn, keine Schleife ohne Grenze, keine Formel in einer Weiche; jede Fassung ist durchrechenbar.
15. Schritte «zum Schluss» laufen nach jedem Ausgang; ein Schritt je Auftrag wartet auf jedes Stück, das ihn noch erreicht.
16. Tore: ein Stück verlässt das Haus, ein Papier oder Geld geht hinaus, eine Fassung gilt; davor muss jede Absicherung erfüllt sein, sonst ist die Handlung selbst das Tor.
17. Bei «zu zweit» bestätigt eine andere Person als die, die handelte; KI und Maschinen zählen nie als Person.
18. Geld ändert nur der Beleg; eine Abweichung fragt «verrechnen?», ohne Nachtrag steht sie als Kulanz am Beleg.
19. Je (Auftrag, Schritt, Stück, Frage, Durchlauf) gilt eine Antwort; was physisch geschah, wird nie abgewiesen, nur als Befund markiert – bei ⛨ hält der Befund am Tor.
20. Aufgaben sind abgeleitet, ihr Datum ist der Termin; jede Projektion ist ein Zwischenspeicher, aus dem Log nachrechenbar.
21. **Zeit am Auftrag:** Gestempelte Arbeitszeit wird der Aufgabe zugeordnet, die die Person gerade genommen hat; Zuordnen ändert nie die Arbeitszeit und ist bis zum Abschluss des Tages (7 Tage) korrigierbar.
22. **Termin und Belegung:** Ein Schritt mit Termin (Tag oder Tage) belegt seine Personen und Hilfsmittel; Doppelbelegung, Absenz oder fehlende Kompetenz ergeben eine Warnung, nie eine Sperre.
23. **Frist an einem Ding:** fällig ist das «gültig bis» eines Dokuments oder die letzte Tatsache X plus Intervall (Monate oder Zählerstand); daraus wird eine Aufgabe mit «Starten», nie ein still angelegter Auftrag.
24. **Kompetenz am Tag:** Eine Kompetenz mit Nachweispflicht gilt nur an Tagen mit gültigem Dokument an der Person; eine Antwort ohne gültigen Nachweis ist ein Befund (Regel 19).

**Werkstattwörter (13) in 5 Familien** – Familie = Code-Typ = Farbe; das Wort ist Beschriftung und Vorbelegung.
- **Bewegen:** Neues Stück · Eingang · Arbeiten (mit oder ohne Material) · Zuschneiden · Ausbauen · Bringen · Auswärts
- **Prüfen:** Prüfen · Zählen · Aussondern (sperren oder verschrotten, Grund Pflicht)
- **Papier:** Dokument · **Rechnung:** Rechnung · **Teilauftrag:** Teilauftrag

Antwort-Arten: ✓ erledigt · Ja/Nein · Auswahl · Zahl (Soll-Ist) · **Text** · Foto · Unterschrift.

**Bewusst nicht drin:** Instanz als Gruppe · Nummer je Schraube · Ebene «7 Werkzeuge» · Warten als Schritt ·
Vorlage-«Art» · «lockerer/strenger» · Fassungswechsel im laufenden Auftrag · automatische Übernahme · Kenntnisnahme
«nachher» · KI an einem Tor · Formeln in Weichen · **Projektmodul**, Gantt, Auslastung · eigener Kalender · eigene
Schalter-Maske · dritte Artikelart · eBOM-Pflege · Buchhaltung, Lagerwert, Kassenbuch (extern).

**Neu aus Fälle- und Projekte-Team – als bestehende Prinzipien**

| Neu | als Prinzip | gebaut wird |
|---|---|---|
| Zeit am Auftrag | Zuordnung (`task_focus` gibt es) | eine Spalte am Stempel, Ableitung je Auftrag/Schritt |
| Kosten, Nachkalkulation | Ableitung | Einstand am Eingang; Kosten = Material × Einstand + Stunden × **ein** Satz der Gesellschaft |
| Belegung, Woche | Termin am Schritt + Warnung | Termin-Token; Ansicht «Woche»; ICS-Abo als Spiegel |
| Fristen an Dingen | Auslöser der Vorlage → Aufgabe | Intervall am Artikel, «gültig bis» am Dokument |
| Kompetenz mit Ablauf | Dokument an der Person | Kompetenz kennt «braucht Nachweis» |
| Fassung für Artikel | Mechanik der Vorlage | eine Tabelle `fassung`, eine Freigabe, Muster/Serie |
| STEP, Zeichnung | Dokument an der Fassung | Onshape-Abzug bei Freigabe, nie löschbar |
| Konformitätserklärung | Papier am Tor | nur, wenn alle ⛨ gelten |
| Betriebsmittel | Eigenschaft, keine Art | nicht in Bestand und Lagerwert, trägt Fristen |
| Schnellverkauf | Handlung in der Suche | feste Vorlage, ein Blatt, Auftrag in einem Zug |

---

## C · Konflikte und Einigungen

| # | Konflikt | Einigung | Grund |
|---|---|---|---|
| K1 | UX «weniger zeigen» ↔ FÄ «mehr abbilden» | Mehr im Modell, nicht im Bild: Neues erscheint nur als Ausnahme oder im Abschnitt; Kopf bleibt Bild + ≤ 4 Zahlen + 1 Knopf | G2 Halle, G1 Daten |
| K2 | CA 12 Begriffe ↔ WS 13 Wörter ↔ FÄ «7 Werkzeuge weg» | Zwei Ebenen: Begriffe für Bauende, Wörter für die Halle; Werkzeug-Ebene entfällt | G2 |
| K3 | PR «Termin am Schritt, Belegung» ↔ CA «ab\|bis» | Am Schritt zusätzlich «am» (von–bis), nur wo vor Ort gearbeitet wird; Belegung warnt | G1; CA-Vorbehalt |
| K4 | FÄ «zwei feste Regeln» ↔ CA «3 Stufen + Tor» | Absicherung am Schritt (3 Stufen); global drei feste Regeln: Bank/Zahlungsdatei vorher · ⛨ in Fassung vorher · Verlust ab CHF 500 zu zweit; keine Kenntnisnahmen | G1 + G2 |
| K5 | FÄ «Stempel bekommt Ort» ↔ PR «Stunden-Feld» ↔ Zeit je Tag | Zuordnung der gestempelten Zeit; «nicht zugeordnet» am Abend verteilbar; kein Stunden-Feld | G1 eine Quelle; PL dagegen → F1 |
| K6 | Fassung für Artikel ↔ heute «Änderung = neuer Artikel» | Fassung; neue Nummer nur, wenn nicht austauschbar; Muster für Prototypen | G2 eine Mechanik → F3 |
| K7 | Nachweis überall ↔ nur tragend | Pflichtwahl ohne Vorbelegung; Vorschlag «tragend → Charge + Zeugnis», Kleinkram «ohne» | G1 Kran, G2 Kabelbinder |
| K8 | Kalender ja/nein | Kein eigener Kalender; Woche = Ableitung; Google-Kalender daneben wäre zweite Wahrheit | G1, G3 → F2 |
| K9 | Schnellverkauf ↔ «eine Maske» | Handlung «Verkauf ab Lager» in der Suche; dahinter ein gewöhnlicher Auftrag | G2 |
| K10 | UX 4 Folgen ↔ CA 3 Folgen | Code 3 Folgen, eine Zählung; Bild 4 Zeilen (zwei sind dieselbe Folge) | Wort ≠ Code |
| K11 | UX-Fähnchen «zurück an Kunde» | Ausgang = erfüllt/teilweise/gescheitert; Stück = bleibt/gesperrt/verschrottet; «zurück» ist ein Schritt «zum Schluss» | zwei Dinge getrennt |
| K12 | Betriebsmittel ↔ «keine dritte Artikelart» | Eigenschaft an Ware | Laser bleibt Ware |
| K13 | Frist am Ding ↔ heutige Wiederholung | Beide: Wiederholung bei vereinbartem Geld, Frist bietet an | G3; CA will später vereinen, RT nicht |
| K14 | «Nur Freigegebenes erzeugt Neues» ↔ Prototyp, Einzelanfertigung | Offerte braucht keinen Artikel; erst «Neues Stück» braucht eine Fassung; Muster nie verkauft | G1 bleibt |
| K15 | Onshape ↔ 10 Jahre; eBOM ↔ mBOM | Abzug je Fassung; eBOM nur gelesen, Probestart vergleicht | eine Stelle |
| K16 | 200 Laschen: Gebinde ↔ Stücke | Gebinde, Stichprobe = n Messungen, Aussortieren = Abteilen; Konsolen mit Schlagzahl sind Stücke | eigene Geschichte → Stück |
| K17 | Offline ↔ heute «nur online» | uneinig in Tiefe und Zeitpunkt | → F4 |
| K18 | «Abgebrochen» als Ausgang (RT) ↔ Grund (CA) | Grund | G2; RT dagegen |
| K19 | Startwert im laufenden Auftrag ändern | Abweichung mit Grund; verboten, wenn ein passierter Schritt daran hing; Geld über Beleg | Regeln 10, 18 |

### Der Streit, gekürzt (die 5 wichtigsten)

**K5 · Stunden**
- **FÄ Betriebsleiter:** «Ohne Stunden je Auftrag offerieren wir das nächste Heukranprojekt blind. Der Stempel existiert, er braucht nur einen Ort.»
- **PR PL:** «Ein Monteur auf der Alp wechselt nicht viermal am Tag das Tablet. Ein Feld ‹Stunden› füllt er am Abend.»
- **CA:** «Ein Feld daneben ist eine zweite Wahrheit: 41 Stunden im Auftrag, 38 in der Zeiterfassung, und keiner weiss, was stimmt.»
- **UX:** «Wer ‹Nehmen› tippt, wechselt.» **RT:** «Wer vergisst zu nehmen, bucht den Tag auf den Morgenauftrag.»
- **Einigung:** Zuordnung; Unzugeordnetes steht am Tag und ist 7 Tage verteilbar – der Abendweg des PL ohne zweite Zahl. PL bleibt skeptisch → F1.

**K4 · Vier-Augen**
- **FÄ Finanzen:** «Bei zehn Leuten liest niemand eine Kenntnisnahme. Zwei feste Regeln, sonst ‹aus mit Grund›.»
- **CA:** «‹Nachher› weg, einverstanden. Aber die Naht am Kran braucht eine zweite Person – am Schritt, nicht in einer Rechtetabelle.»
- **WS:** «Samstags ist nur ein Schweisser da.» **CA:** «Er arbeitet weiter; nur der Kran verlässt das Haus nicht. Das ist das Tor.»
- **Einigung:** wie K4. FÄ: «Solange die Wertgrenze eine Zahl ist und keine Tabelle.»

**K3 · Termin**
- **PR AR:** «Zwei Montagen mit derselben Hebebühne in derselben Woche ist der teuerste Fehler im Jahr.»
- **CA:** «‹Am 14.–16.› ist eine dritte Form, heute gilt ‹nie beide›.» **FÄ Service:** «‹Nicht vor Dienstag› sagt kein Monteur.»
- **RT:** «Sperrt die Belegung, verschiebt jemand den Termin im System, damit es passt. Nur warnen.»
- **Einigung:** «am» nur am Schritt; am Auftrag bleibt ab|bis. CA: «Wird es am Auftrag verlangt, kommt die Frage zurück.»

**K1 · Weniger zeigen gegen mehr abbilden**
- **UX:** «Jede neue Angabe will in den Kopf. Dann sind wir wieder bei 9 Filtern.»
- **FÄ Generalist:** «Eine abgelaufene Kranprüfung, die niemand sieht, ist schlimmer als ein voller Kopf.»
- **UX:** «Sie erscheint – rot, wenn fällig, und als Aufgabe in ‹Jetzt›. Davor nicht.»
- **Einigung:** Ausnahmen laut, Normales unsichtbar; jede Angabe hat einen Ort (E2), ein Wächter zählt den Kopf.

**K6 · Fassung für Artikel**
- **PR EK:** «Heute zieht jede Zeichnungsänderung eine neue Nummer durch Stücklisten, Offerten und Onshape.»
- **RT:** «Wer entscheidet ‹austauschbar›? Wenn es bequem ist, sagt jeder Ja.»
- **PR AR:** «Die Frage steht bei der Freigabe, mit Grund, beim tragenden Artikel zu zweit. Wer falsch Ja sagt, steht im Log.»
- **Einigung:** Regel 8/9; RT verlangt, dass jedes Stück seine Artikel-Fassung zeigt (Regel 11).

---

## D · Gegenprobe: 15 harte Szenarien

**9 halten · 5 halten nach Nachbesserung · 1 bricht teilweise (akzeptiert).**

| # | Szenario | Fassung 8 | Ergebnis |
|---|---|---|---|
| 1 | Nachkalkulation Heukrananlage (P1, #34) | Zuordnung + Material + Fremd | hält; ohne Tablet am Abend verteilen |
| 2 | Abkantpresse fällt aus (#32) | Sperre an der Presse → Woche zeigt ihre Termine | **nachgebessert:** Schritte ohne Termin mit der Presse als Hilfsmittel stehen als «ohne Termin» in der Woche |
| 3 | Mietkran reserviert (#93) | Termin «am» belegt den Kran | hält (Warnung genügt) |
| 4 | Kranprüfung beim Kunden (#45) | Intervall am Artikel, letzte Prüfung → Aufgabe, KI bereitet Offerte vor | **nachgebessert:** «nicht mehr erinnern» als Tatsache mit Grund |
| 5 | Schweisszeugnis läuft im Auftrag ab (#35, #71) | Aufgabe erscheint ihm nicht; schweisst er trotzdem: Befund, ⛨ hält am Tor bis Sonderfreigabe | hält (Regeln 19, 24) |
| 6 | 200 Laschen, Stichprobe (#30) | Gebinde, 13 Messungen, sperren, Abteilen | hält; ersetzt heutige Stichprobe (Umbau) |
| 7 | Zeichnung ändert in Fertigung (#31) | Stücke behalten F3; ⛨ → «auf F4 bringen» | hält |
| 8 | Prototyp HK-2 fällt im Test durch (P2) | Muster-F1 → Muster-F2 → «auf F2 bringen» | **nachgebessert:** Regel 11 ergänzt |
| 9 | Bauer will 2 m mehr Bahn (P1) | Startwert als Abweichung, Nachtrag per Link | **nachgebessert:** K19 |
| 10 | Schrauben und Öl am Schalter (#96) | «Verkauf ab Lager», Gebinde + Menge, bar | **bricht teilweise:** Laufkundschaft ohne Namen; Krücke Sammelperson je Gesellschaft, Nachweis endet dort |
| 11 | Aufbau auf Kunden-LKW (P3, #98) | → «Verrechnen» | hält |
| 12 | Rückruf Los H-2231 (#101) | «Wo steckt es?», Rest sperren | hält, wenn Los/Zeugnis beim Eingang Pflicht |
| 13 | Notfall 22 Uhr (#97) | Vorlage «Notfall» | **nachgebessert:** leerer Startwert erlaubt, wenn kein «nur wenn» davor daran hängt; Lücke ist Aufgabe vor dem nächsten Tor |
| 14 | Kein Netz auf der Alp (#40) | F4 (a) Papier + Nachtrag «ohne Scan»; (b) Puffer am Gerät | hält in beiden, (a) mit schlechterer Akte |
| 15 | Anzahlung + Schluss; Versicherung + Selbstbehalt (#77, #84) | Beleg je Partei, mehrere Rechnungen je Beleg; Versicherung = Beleg ohne Stücke | hält mit Regel; Eigentum nur aus dem Beleg mit Stücken; Umbau «eine Rechnung je Modul» |

Zusätzlich: Antwort-Art **Text** fehlte bei UX (Seriennummer Fremdgerät, #49) – ergänzt. Ohne Belegzeile (Fund) zeigen Kosten «ohne Preis», nie 0.

---

## E · UX-Leitplan für den Neubau des Prototyps

### E1 · Prinzipien (12, bereinigt)

1. **Eine Maske** – was man sieht, folgt aus Rechten und Kompetenz; kein Umschalter (Vorführen: ⋯ «Als … ansehen», nur Admin).
2. **Je Bildschirm eine Frage** – Jetzt «Was jetzt?», Datensatz «Wo steht es?», Erfassen «Wie ist es?»; ≤ 1 gefüllter Knopf.
3. **Kopf** = Zustandsbild + ≤ 4 Zahlen + 1 Knopf, auf 390 × 844 ohne Scrollen; ein Wächter zählt.
4. **Primär ist Ink**; Rot nur für «bei mir zu tun» und Fehler.
5. **Kein Dropdown** – ≤ 3 Segment, ≤ 7 Etiketten-Reihe, mehr Suchblatt (ESLint).
6. **Zustand, nicht Mechanik** – Regeln nur in der Vorlage, Erklärung im ⓘ, ≤ 1 grauer Satz je Abschnitt.
7. **Status als Bild + Wort** – gefüllt erledigt, Ring dran, leer kommt; nie nur Farbe.
8. **Ausnahmen laut, Normales still** – Frist, Belegung, Befund, Tor-Halt nur, wenn sie zutreffen.
9. **Direkt am Ding** – Station und Wort tippen; jede Geste mit Tipp- und Tastaturweg.
10. **Suche ist der Hauptweg** – Datensätze, Handlungen, Fragen, Scan; jede Filterliste in ≤ 2 Tippen.
11. **Rückgängig statt Dialog** – Antwort = erledigt, 5 s «Rückgängig», danach «Berichtigen» bis zum Tor.
12. **Daumen zuerst** – 390-px-Skizze vor Desktop, Ziele ≥ 44 px (Halle 64), Handlung unten.

### E2 · Wo steht was

| Angabe | sofort | ein Tipp | nur Vorlage/Artikel | nur Admin |
|---|---|---|---|---|
| nächste Handlung | 1 Knopf im Kopf | – | – | – |
| Stand des Auftrags | Linie im Kopf | Ablauf | Regeln der Station | – |
| Geld offen | Kennzahl | Positionen, Zahlungen | Preise | – |
| Kosten, Marge, Stunden | – | Abschnitte «Geld», «Zeit» (Büro, Inhaber) | – | Stundensatz |
| meine laufende Zeit | «seit 08:12» an der Aufgabe | Tag mit «nicht zugeordnet» | – | – |
| Termin, Belegung | Datum an der Station; amber bei Doppel | Woche | Termin-Token | – |
| Frist an einem Ding | Etikett nur ≤ 60 Tage oder fällig | «nächste Prüfung» im Lebenslauf | Intervall | – |
| Kompetenz-Nachweis | Etikett nur ≤ 60 Tage | Stammdaten | «braucht Nachweis» | Kompetenz setzen |
| Befund, Tor-Halt | Etikett + Knopf für wer lösen kann | Protokoll | – | – |
| Fassung | – | ⋯ «Eingefroren aus F3» | Fassungen, Vergleich | – |
| ⛨ · Nummer, QR, Log | Schild am Titel | ⓘ · ⋯ «Alle Angaben» | ⛨-Schalter im Satz | – |
| feste Regeln (Bank, CHF 500) | – | – | – | ja |

### E3 · Bildschirme

**1 · Jetzt.** *Sofort:* MEINE Aufgabe als Karte (Titel, wer, KI-Vorbereitung in einer Zeile, Knopf «Antworten»,
«Scannen» oder «Nehmen»); «Danach» 3 Zeilen (rot meins, grau nehmbar); «Läuft» mit Mini-Linie und n/m; unten Suche
+ «+». Inhaber zusätzlich «CHF 54'000 offen · 2 Termine knapp · 1 Fassung wartet». Leer: «Nichts für dich gerade».

**2 · Suche/Kommando.** *Sofort:* Feld (Handy unten, Desktop ⌘K); leer: zuletzt geöffnet, «Neu: …», Wörter
(«offene Rechnungen», «Woche», «fällige Prüfungen»). *Beim Tippen:* Datensätze ·
Handlungen (nur erlaubte, jetzt mögliche: «Verkauf ab Lager», «Rechnung für Heukran Keller stellen») · «✦ fragen».
Scan öffnet das Stück.

**3 · Auftrag.** *Sofort:* Titel, Kunde · Termin; Linie mit Ring und «│» vor «zum Schluss», darunter Schritt · wer ·
seit; Stücke ✓/✕ getrennt; Zahlen (Stücke, Geld offen, Tage bis Termin, Abweichungen); Ausnahme-Etiketten («Hebebühne
doppelt 14.4.», «Gegenprüfung offen»); 1 Knopf oder «M. Brunner ist dran». *Ein Tipp:* Ablauf (Person + Zeit grau,
Abweichung amber umrandet, Termin an der Station) · Stücke · Geld (mit Recht: Kosten, Marge) · Zeit · Zeitachse (nur
mit Teilaufträgen) · Verlauf/Dokumente.

**4 · Person/Firma.** *Sofort:* Name, Funktion · Firma, ✆ ✉; Zahlen offene Anliegen · laufende Aufträge · Geld offen ·
letzter Kontakt; offenes Anliegen zuoberst mit KI-Vorschlag; Eingabe. Eigenes Personal: Wochenzeile Mo–Fr,
Nachweis-Etikett nur bei Ablauf. *Ein Tipp:* Verlauf, Stammdaten, Kompetenzen mit «gültig bis», Zeit, Lohn (Recht).

**5 · Stück mit Lebenslauf.** *Sofort:* Name; Zustand · Ort · gehört; «HK F3» klein; Frist-Etikett nur fällig;
Lebenslauf oben = jetzt, Material eingerückt mit Los. *Ein Tipp:* «Steckt drin», Herkunft mit Stichtag, Dokumente
der Fassung, QR, «Akte als PDF». Los: «Wo steckt es?» als Baum, «Rest sperren» im ⋯, «ohne Zeugnis» rot nur wenn wahr.

**6 · Vorlage bauen (Linie + Satz).** *Sofort:* Titel, «F3 gilt», ▶, «✓ Keine Fehler» bzw. «1 Lücke»; «Beim Start:»
Startwerte als Segmente; Linie (56 px, Lucide-Symbol in Familienfarbe, Titel, rechts höchstens ⛨ · zwei Gesichter
mit Strich · Weiche; je Stück = drei kleine Kreise); Zone «Zum Schluss»; «Sag, was anders sein soll … 🎤» (KI baut
einen markierten Entwurf, unsichere Werte bleiben Lücken). *Tipp auf
Station:* der Satz mit Tokens («**Prüfen** · **Druckabfall** in **bar**, gut bis **2.0**. Macht **jemand mit Prüfen**,
**nicht wer ‹Dichtungen einbauen› machte**. **⛨** · **am [Termin]** · womit **[Hilfsmittel]**»); Token → Etiketten,
Ziffernblock oder Linie als Auswahl. *Tipp auf Antwort-Etikett:* Blatt «Wenn ‹nicht gut›:» (weiter · nochmal ab … ·
nacharbeiten · endet), «höchstens 2×», danach «Stück: gesperrt | verschrottet». *Einfügen:* «+» → Palette «Was
passiert?», 7 Kacheln + «Mehr». *Ändern:* tippen = Entwurf F4, Vergleich in der Linie (neu grün, weg durchgestrichen,
geändert amber), «Freigeben» mit «Warum?», bei ⛨ «An … zur Bestätigung». Geist-Stationen aus Abweichungen. Artikel
gleich gebaut: Spezifikation statt Linie, Nachweisstufe · tragend · Betriebsmittel · Prüfintervall als Tokens, bei
der Freigabe «austauschbar? Ja | Nein».

**7 · Werkstatt erfassen.** *Sofort, ganzes Gerät:* Name des Handelnden gross (Badge je Vorgang, Abmeldung nach
10 Min); Schritt; Stück «●○○ 1 von 3», «2. Mal»; erste Zeile der Anleitung; Antwortfläche (Ziffernblock 72 px mit
Gut-Zone; Ja/Nein 96 px; Foto öffnet sofort); Antwort = erledigt, 5 s Rückgängig. *Ein Tipp:* ⓘ Anleitung · ⋯
«Anders gemacht» (Satz + Foto) · «nicht gut» → Befund (Foto + Satz, Mikrofon). Unsichtbar: Regeln, Fassung, Nummern.

**8 · Papier freigeben.** *Sofort:* Empfänger und Betrag als Titel, fällig; A4-Vorschau; daneben **nur Auffälliges**
(Preis 0 = Kulanz, Abweichung, Fremdwährung, Zollwert fehlt); Mail in einem Satz; «Freigeben und senden» + «Nur
ablegen». Tor zu: statt Knopf «Wartet: Gegenprüfung ‹Naht› · M. Brunner». *Ein Tipp:* Mail ganz.

**9 · Woche.** Ansicht ohne eigene Daten (Suche «Woche», an Person und Betriebsmittel). *Sofort:* Mo–Fr (Handy: ein
Tag, wischen), Zeilen = Personen und belegte Betriebsmittel, Kärtchen = Termin-Schritt, amber bei Doppel, schraffiert
Absenz, oben die Warnungen als Sätze. *Ein Tipp:* Kärtchen → Auftrag am Schritt; verschoben wird nur dort. ICS im ⋯.

**10 · Handy.** Unten Suche (48 px) + «+»; Datensatz als Blatt von unten (92 %); Kopf in 360 px (Titel 22 px,
8-px-Stationen, Zahlen 2 × 2); Abschnitte aufklappbar, keine Sprungleiste; Werkstatt füllt das Gerät; Kommen/Gehen bleibt ein Wisch.

### E4 · Tour (12 Schritte)

1. Hans Meier schreibt, drei Zylinder seien undicht – «Jetzt» zeigt seine Mail mit einem vorbereiteten Auftrag.
2. Sandra öffnet den Vorschlag, wählt «Abholen: ja» und legt an; die Linie steht im Kopf.
3. Die Offerte geht mit Link hinaus, Hans nimmt an, die Stücke ziehen von selbst weiter.
4. Ruedi tippt «Nehmen» – ab jetzt läuft seine Zeit auf diesem Auftrag.
5. Befund: Zylinder 3 ist nicht reparierbar; er endet, geht «zum Schluss» aber trotzdem zurück.
6. Ruedi scannt die Schachtel Dichtungen und tippt «2» – das Los steht im Lebenslauf des Zylinders.
7. Die Druckprüfung zeigt 3.1 bar: nacharbeiten, beim 2. Mal 1.2 bar «gut».
8. Weil Ruedi selbst geprüft hat, hält die Rücklieferung am Tor, bis Martin gegengeprüft hat.
9. Die Rechnung zeigt nur «Polieren 0.– Kulanz»; Sandra gibt frei, das Geld kommt per QR.
10. Der Auftrag zeigt 14 Stunden und die Marge; die Woche zeigt die Hebebühne nächste Woche doppelt.
11. Der Drehmomentschlüssel muss kalibriert werden – «Starten» legt den Auftrag an.
12. Der Werkstattleiter tippt 250 → 300 bar in den Satz, Martin bestätigt, Fassung 4 gilt; laufende Aufträge bekommen einen Vorschlag.

---

## F · Offene Fragen an den Inhaber (6)

Von den Experten entschieden: jede ⛨-Änderung zu zweit · laufende Aufträge nach ⛨-Fehler (Vorschlag, Halt am Tor) ·
Laschen als Gebinde · «verrechnen?» · Nachweis als Pflichtwahl · Buchhaltung extern · Schnellverkauf · «Abgebrochen» als Grund.

**F1 · Wie genau wollen wir wissen, wer wie lange an einem Auftrag war?** (a) gar nicht, Pauschalen · (b) die Zeit
läuft auf die genommene Aufgabe, Rest am Abend verteilen · (c) nur Tagesrapport. **Empfehlung (b):** eine Quelle,
Nachkalkulation und Regie-Rechnung werden möglich; braucht ein Gerät je Monteur. PL skeptisch; Rechtsfrage G5.

**F2 · Planen wir die Woche im ERP?** (a) Google-Kalender daneben · (b) Termine an Schritten, Woche mit Warnungen,
Kalender-Abo als Spiegel · (c) nicht planen. **Empfehlung (b):** verhindert Doppelbelegung; (a) ist billig, aber eine zweite Wahrheit.

**F3 · Ändert sich ein Artikel: neue Nummer oder neue Fassung?** (a) immer neue Nummer wie heute · (b) Fassung, neue
Nummer nur, wenn nicht mehr überall passend · (c) immer Fassung. **Empfehlung (b)** mit Muster für Prototypen: eine
Regel mit der Vorlage, Praxis im Maschinenbau. Ehrlich: kein kleiner Umbau.

**F4 · Darf die Halle und die Montage ohne Netz arbeiten?** (a) nein, Papier und Nachtrag mit Grund · (b) Prüfen,
Verbauen, Fotos, Unterschrift auf dem Gerät puffern, Tore nur online, Widersprüche werden Befund. **Empfehlung (b),
aber in der zweiten Bauetappe:** robust für die Alp, doch der teuerste Code (Gerätezeit, Doppel, Zusammenführen).
G1 gegen G3 – dein Entscheid.

**F5 · Wer darf die zweite Person sein, und wer gibt Werkstatt-Fassungen frei?** (a) nur Personal im Haus, du gibst
alles frei · (b) auch extern per Link, bei gewöhnlichen Nähten auch am Foto (vermerkt); der Werkstattleiter gibt frei,
du bist zweite Person bei ⛨ · (c) wie (b), nie am Foto. **Empfehlung (b), für tragende Nähte und Kranprüfung nur vor
Ort.** Hängt alles an dir, veralten die Vorlagen.

**F6 · Bieten wir fällige Prüfungen bei Kunden aktiv an?** (a) nur intern erinnern · (b) die KI bereitet Offerte und
Termin vor, ein Mensch sendet · (c) nicht verfolgen. **Empfehlung (b):** planbarer Umsatz, dieselbe Form wie eigene
Fristen. Vermietung und Occasionen bleiben bis ~10 Fälle im Jahr Ausnahme von Hand.

---

## G · Was eine Fachstelle klären muss

1. **Maschinenverordnung (EU) 2023/1230** (ab 20.1.2027): Übernahme in die MaschV (SR 819.14); Heukrananlage mit
   Kranbahn = Maschine, Serie oder Einzelanfertigung; wer unterzeichnet; Beginn der Aufbewahrung (≥ 10 Jahre).
2. **EN 1090-2 / ISO 3834**: Unabhängigkeit des Prüfers vom Schweisser je Ausführungsklasse, Gegenprüfung am Foto,
   Umfang der Rückverfolgbarkeit (EXC2/EXC3). → Zertifizierungsstelle.
3. **ISO 9606**: Gültigkeit und Bestätigung der Schweisserprüfung (Form der Frist an der Kompetenz).
4. **Wiederkehrende Kranprüfung**: Pflicht, Intervall, wer sachkundig ist (Suva/EKAS), Hinweispflicht des Herstellers.
5. **Stunden je Person auswerten** (F1): zulässig nach ArGV 3 Art. 26 und DSG oder nur je Auftrag; Reglement nötig?
6. **Kundenunterschrift auf dem Tablet**: Beweiswert. **Kundenmaterial im Produkt** (ZGB 727): genügt «Verrechnen»?
7. **MWST** (Treuhänder): Margenbesteuerung (MWSTG 24a), Versicherung + Selbstbehalt, Inzahlungnahme.
8. **Produktehaftpflicht** (PrHG): Fristen für die Aufbewahrung von Nachweis und Losen.

---

**Ehrlich zum Schluss.** Uneinig bleiben auch: Variante B im Code (Kompromiss: Wort-Funktionen, Wächter ≤ 5) und
die spätere Vereinigung von Wiederholung und Frist. Fassung 8 hat **mehr Modell** als 7.2, aber **weniger zu lernen**.
Grösste Umbauten gegenüber heute: Instanz als Gruppe fällt weg, jedes Stück eine Nummer, Fassungen für Artikel, ein
Beleg mit mehreren Rechnungen.
