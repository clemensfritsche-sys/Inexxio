# R9 · Projekte und Neuentwicklung – trägt das Modell?

Stand 17.12.2026 · reine Konzeptarbeit, Repo nur gelesen. Drei Stimmen: **PL** Projektleiter Anlagenbau ·
**EK** Leiter Entwicklung/Konstruktion · **AR** PLM-/ERP-Architekt (so einfach wie möglich).
Bewertung: ✓ geht mit dem Modell · R mit Regel/Voreinstellung · L Lücke · A bewusst ausserhalb.
*Kursiv* = bei Normen nicht sicher.

**Kurz für den Inhaber.** Ja, das Modell kann Projekte – ein Projekt ist ein **Auftrag mit Teilaufträgen**,
nichts Eigenes. Es fehlen vier kleine Dinge: eine **Zeitachse als Ansicht**, **Stunden am Schritt** (für die
Nachkalkulation), ein **Termin mit Hilfsmittel** (Hebebühne, Lastwagen) mit Warnung bei Doppelbelegung, und
**Fassungen am Artikel**. Das Letzte ist das wichtigste Ergebnis: Artikel und Vorlage ändern sich nach
**derselben Regel** – eine Mechanik «Fassung» für beide. CAD bleibt in Onshape; das ERP friert bei jeder
Freigabe ein, was gilt (STEP, Zeichnung als PDF, Stückliste), damit es auch in zehn Jahren noch da ist.

---

## 1 · Was ist ein Projekt in diesem Betrieb?

**PL:** Ein Projekt dauert **Wochen bis Monate**, hat **mehrere Gewerke** nach- und nebeneinander (Statik,
Werkstatt, Montage, Elektrik) und **Geld in Etappen**. Eine Heukrananlage ist eins, eine Reparatur nicht.

**AR:** Genau das kann der Auftrag schon: die Gewerke sind **Teilaufträge**, «gleichzeitig» ist eine Gruppe,
die Etappen sind **Rechnung**-Schritte, die Akte ist der **Verlauf** des Auftrags. Ein eigener Datensatz
«Projekt» wäre eine zweite Klammer um dieselben Dinge – nach dem Leitbild ein Bug.

### Was ein PM-Werkzeug sonst hat – und was davon 10 Leute brauchen

| Baustein | Nötig bei 10 Leuten? | Im Modell | Bew. |
|---|---|---|---|
| Phasen, Abhängigkeiten | ja | Schritte, Teilaufträge, Reihenfolge, «erst wenn» | ✓ |
| Meilensteine, Termine | ja, grob | Schritt mit **Frist**; Datum «bis/ab» je Teilauftrag | ✓ |
| Gantt | nur als **Bild** | Zeitachse als Ansicht – fehlt | L klein |
| Budget gegen Ist | **ja**, als Nachkalkulation | Soll = Zusage ✓; Fremd = Ausgabe-Belege ✓; Material = Nachweis × Einkaufspreis R; **Stunden fehlen** | L |
| Ressourcen | minimal | §4 | L klein |
| Risiken, Projektakte | kurz | Notiz; Verlauf + Dokumente | ✓ |
| Kritischer Pfad, Ausgleich, EVA, Risikomatrix | **Overkill** | – | A |

**Vorschlag mit möglichst wenig Neuem**
1. **Projekt = Auftrag nach einer Vorlage der Art «Projekt»** – nur ein Wort, damit der Feed sie filtern kann.
2. **Zeitachse** = Ansicht am Auftrag: jede Zeile ein Teilauftrag oder ein Schritt mit Frist, Balken aus
   «ab/bis», heute-Linie, rot was überfällig ist. Nur lesen; verschoben wird am Datum des Teilauftrags.
3. **Stunden am Schritt**: «Arbeiten» und «Prüfen» bekommen ein optionales Feld «Stunden» (je Person).
   Kein Stempeln auf Aufträge in der Zeiterfassung – das wäre eine zweite Erfassung derselben Zeit.
4. **Kosten-Block am Auftrag** (Ableitung über alle Teilaufträge): Zusage · Fremd · Material · Stunden × Satz ·
   Marge. Der Satz ist **eine** Zahl der Gesellschaft (Stundenkostensatz), kein Lohn je Person.

### Geprüft an drei Projekten

**P1 · Heukrananlage Bauer Meier, Tuttwil (4 Monate, CHF 85'000)**
Vorlage «Heukrananlage» F2, Startwerte Spannweite 14 m, Bahnlänge 32 m, Holen/Montage.

✓ Anfrage (Mail → Person) · Besichtigung (Arbeiten, Masse/Foto als Prüfen) · Offerte + Anzahlung 30 %
(Rechnung) · Statik = Teilauftrag beim Ingenieur, danach **Prüfen ⛨ «Statik liegt vor, unterschrieben»** ·
Kranbahn, Katze, Steuerung als Teilaufträge «gleichzeitig» · Verzinken = Auswärts · Abnahme mit Belastungsprobe
= Prüfen ⛨ mit Gegenprüfung · Schulung = Arbeiten + Dokument «Einweisung», Unterschrift des Kunden ·
Schlussrechnung · **Wartungsvertrag = Wiederholung** der Vorlage «Jährliche Kranprüfung» am verkauften Stück.
R Konformitätserklärung, gesperrt bis die Abnahme «gilt» (§3) · Nachtrag = Schritt «Rechnung» einschieben.
L Montage 3 Tage mit Hebebühne (Termin, Belegung, §4) · Bauer will 2 m mehr Bahn: **Startwert im laufenden
Auftrag ändern** ist ungeklärt · Nachkalkulation: Stunden fehlen.

**P2 · Neuentwicklung Heukran-Typ HK-2 (12 Monate)** – §2; trägt mit zwei Lücken (Muster, eBOM).

**P3 · Sonderaufbau Hakengerät auf Kunden-LKW der Gemeinde (6 Wochen)**
Kunden-LKW = Stück der Partei («vom Kunden übernommen») ✓ · Aufbau verbauen in fremdes Eigentum → Aufgabe
«Verrechnen» (r7-proto, nicht gebaut) L · Abnahme Strassenverkehrsamt = Auswärts mit festem Datum «ab» ✓ ·
Unterlagen = Dokumente am Stück ✓ · Rückgabe = Bringen ✓.

**Ergebnis:** In allen drei Projekten ist die Struktur ✓. Was fehlt, ist **Sicht und Geld**, nicht Logik.

---

## 2 · Neuentwicklung und Konstruktion

### Der Weg Idee → Serie (EK)

Der Entwicklungsauftrag ist eine gewöhnliche Vorlage der Art «Projekt»: **Idee** (Notiz, «+») ✓ → **Konzept**
(Dokument, Prüfen ⛨ «Konzept freigegeben») ✓ → **CAD** in Onshape A → **Zeichnung** (PDF an der Fassung) R →
**Prototyp** (Teilauftrag Fertigung – braucht einen Artikel, der noch nicht Serie ist) L → **Test** (Prüfen mit
Messwerten; «nicht gut → Konstruktion ändern» = Weiche «zurück zu … höchstens n×») ✓ → **Freigabe** der
Artikel-Fassung, zu zweit R → **Serie** = Vorlage «Fertigung HK-2» F1 ✓.

### Wo was steht

| Ding | Master | Im ERP |
|---|---|---|
| Geometrie, Konfigurationen | Onshape | nur die **Version** (Log `onshape.linked`, gebaut) |
| 3D-Modell, Masse (PMI) | Onshape | **STEP-Dokument je Fassung** (gebaut: Masse → Soll-Ist-Punkte) |
| Zeichnung | Onshape-Drawing | **PDF-Dokument je Fassung** – neu |
| eBOM | Onshape-Baugruppe | gelesen; **heute nur Part Studio** – L |
| mBOM, Arbeitsplan | **ERP** (Material an den Schritten der Vorlage) | ✓ |
| Artikelnummer | ERP → ans Teil in Onshape | ✓ gebaut |

**AR zum Widerspruch eBOM ↔ mBOM** («zwei Stücklisten = zwei Wahrheiten»?): Es sind zwei Fragen, keine
Kopie. Die eBOM sagt *was*, die mBOM *wie und wann*. Regel: die eBOM wird nie im ERP gepflegt, nur gelesen
(eingefroren mit der Fassung); der **Probestart** vergleicht und meldet «Lagerbock 2× in Onshape, 1× in der
Vorlage». Damit bleibt jede Angabe an genau einer Stelle.

**Warum STEP und PDF im ERP** (EK): Onshape ist ein Abo – gekündigt oder gelöscht, ist die Version weg; die
Unterlagen müssen zehn Jahre halten (§3). Der Export ist ein **Abzug der freigegebenen Fassung**, keine zweite Wahrheit.

### Das starke Ergebnis: eine Mechanik «Fassung» für Artikel **und** Vorlage

Heute gibt es drei Ablöse-Ketten mit drei Regeln: Artikel (`replaced_by_id`, immer neue Nummer), Dokument
(`replaces`, der Scan löst ab), Vorlage (Zielbild: Fassungen). **AR:** Artikel und Vorlage sind dasselbe
Prinzip und sollen **eine** Mechanik teilen:

| Regel | Vorlage | Artikel |
|---|---|---|
| Identität bleibt, Inhalt in nummerierten Fassungen | Vorlage K-200, F3 | Artikel 100000420, F3 (= Zeichnungsindex C) |
| Eine Fassung ist unveränderlich | ✓ | ✓ – **«nach Freigabe unveränderlich» gilt weiter, je Fassung** |
| Freigabe: verantwortliche Person, Grund, Vergleich zur Vorfassung | ✓ | ✓ |
| ⛨ lockern nur zu zweit | Prüfung weg, Toleranz weiter | tragendes Mass, Werkstoff, Nachweisstufe gesenkt |
| Wer sie benutzt, friert ein | Auftrag friert Vorlage-Fassung | Stück trägt **«Artikel · Fassung»** und «Vorlage · Fassung» |
| Neue Nummer nur, wenn nicht austauschbar | – | **Form-Fit-Function**: passt das neue überall, wo das alte hinging? Nein → neuer Artikel ersetzt den alten (`replaced_by_id` wie heute) |

Der Inhalt einer Artikel-Fassung: Spezifikation, Onshape-Version, STEP, Zeichnungs-PDF, eBOM, Nachweisstufe,
CE-Unterlagen des Typs. Die Fassung zeigt auf die Vorlage, nach der sie gebaut wird (nicht umgekehrt).

Im Code: eine Tabelle `fassungen` (Ding, n, Inhalt, Grund, wer, zweite Person, gilt ab), **eine**
Freigabe-Funktion. Dokumente bleiben bei `replaces`; die Zeichnung C ist ein Dokument **an** Fassung 3.

Das ist ein **Umbau**, kein Detail (Widerspruch unten): Stückliste und Offerte zeigen auf den Artikel,
gebaut wird die neueste freigegebene Fassung – keine Kaskade wie heute bei jeder neuen Nummer.

### Änderungswesen (ECR → ECO) mit dem, was es gibt

**Antrag (ECR)** = Notiz am Artikel oder «Stimmt so nicht» an der Vorlage, dreimal → Aufgabe ✓ · **Prüfung** =
Aufgabe der verantwortlichen Person, Grosses wird ein Entwicklungsauftrag ✓ · **Änderung (ECO)** = Entwurf der
neuen Fassung mit Grund und Probestart R · **Freigabe** zu zweit bei ⛨ R. Kein eigenes ECR/ECO-Objekt.

**Wirksamkeit** (EK, PL): Bei uns reichen drei Formen, alle aus dem «Einfrieren» abgeleitet:
- **neue Aufträge** (Vorgabe): wer nach der Freigabe startet, bekommt die neue Fassung;
- **ab Datum** («gilt ab 1.3.», z. B. Lagerbestand erst aufbrauchen): ein Feld an der Fassung;
- **auch laufende** (Pflicht bei ⛨-Verschärfung, Sicherheit): jedes betroffene Stück bekommt die Aufgabe
  «auf Fassung 4 bringen» – nacharbeiten (Abweichung mit Grund) oder sperren.
**«Ab Seriennummer»** ist dasselbe wie «ab Auftrag»: Stücke tragen ihre Fassung, also ist die Serie ab
Nummer X einfach die erste mit F4. Keine eigene Regel nötig.

**Stücke in Fertigung bei einer Zeichnungsänderung:** Sie behalten ihre Fassung und werden nach ihrer
Zeichnung fertig (der Schritt zeigt die Unterlagen **ihrer** Fassung, nie die neueste). Nur bei «auch laufende»
entsteht eine Aufgabe je Stück. **Schon ausgelieferte** Stücke findet der Nachweis («alle Krane mit
Artikel 420 F2») → Service-Aufträge. ✓

### Varianten und Konfiguration (Kran mit verschiedenen Längen)

**EK:** Drei Fälle, drei Antworten:
1. **Wenige feste Varianten, auf Lager** (Katze 2 t / 3,2 t): je ein Artikel. ✓
2. **Mass nach Auftrag** (Kranbahn 32 m, Spannweite 14 m): **ein** Artikel «Kranbahn HK» + **Startwerte** der
   Vorlage; die Masse stehen am Stück, die anlagenbezogene Zeichnung ist ein **Dokument am Stück**. In Onshape
   eine **Konfiguration**; die Konfigurationswerte = die Startwerte (Abgleich von Hand, später über die API). R
3. **Jede Anlage anders** (Sonderaufbau): wie 2., Konstruktion als Schritt im Projekt.

**AR:** Nie ein Artikel je Länge – tausend Artikel mit Pflichtfeldern je Projekt. Ein Artikel ist, was man
**wiederholt** einkauft, lagert oder verkauft. **Lücke:** «Startwert bestimmt Material» ist im Prototyp nur
angezeigt, nicht gerechnet (r8-erp-proto Punkt 8). L

### Der Prototyp und «nur Freigegebenes erzeugt Neues»

Ein Prototyp braucht ein Stück eines Artikels, der noch nicht Serie ist. **Vorschlag:** jede Artikel-Fassung
hat einen **Reifegrad** «Muster» oder «Serie». Eine Muster-Fassung darf nur in einem Auftrag der Art «Projekt»
entstehen, nie verkauft werden (keine Offerte, keine Konformitätserklärung), und wird nicht zur Serie, sondern
von der ersten Serien-Fassung abgelöst. Muster-Stücke bleiben mit Fassung im Nachweis (Testbericht). R/L

---

## 3 · Technische Dokumentation und CE-Konformität

*Vorbehalt:* Die **Maschinenverordnung (EU) 2023/1230** gilt ab 20.1.2027 (löst 2006/42/EG ab); *ob und ab
wann die Schweizer MaschV (SR 819.14) sie nachvollzieht, habe ich nicht verifiziert.* Technische Unterlagen
*mindestens 10 Jahre* aufbewahren (*Beginn der Frist am Text prüfen*). Für Brückenkrane *nach meinem Wissen*
EN 15011 und EN 13001, Risikobeurteilung EN ISO 12100. Ob Kran + Kranbahn am Gebäude eine Maschine ist, ist eine
Rechtsfrage. **Mit einer Fachstelle klären.**

**Wo es hängt (EK):**

| Unterlage | Gehört zu | Entsteht |
|---|---|---|
| Risikobeurteilung | **Artikel-Fassung**; Einzelanlage: Stück | Dokument, **Pflicht zur Freigabe** einer «Maschine» (wie HS bei Ware) |
| Statik, Zeichnungen, Normenliste | Fassung bzw. Stück | Dokumente |
| Betriebsanleitung | Fassung, je Sprache | Dokument (KI-Entwurf, Mensch gibt frei) |
| Konformitätserklärung | **Stück** (SN) | Papier aus fester Vorlage: Typ, **Fassung**, SN, Normen, Unterzeichner |
| Abnahmeprotokoll | Stück | Protokoll des Prüfschritts (gebaut) |
| Typenschild | Stück | Etikett mit SN, Baujahr |

**Regeln (R):**
1. Die Konformitätserklärung entsteht nur, wenn jede ⛨-Prüfung des Stücks **gilt** (gemacht, bestanden,
   gegengeprüft) – dieselbe Regel, die r8 für «Papier an den Kunden» schon festgelegt hat.
2. CE-Unterlagen sind **nie löschbar** (wie die Papiere eines Belegs, Pflichtfeld) und hängen an der Fassung.
   Das Stück findet sie über «Artikel · Fassung» – auch in zehn Jahren, auch wenn es längst F7 gibt.
3. Die **technische Akte** eines Stücks ist eine Ableitung: Unterlagen seiner Fassung + seine eigenen + sein
   Nachweis (Lose, Zeugnisse). Ein Knopf «Akte als PDF» (für Behörde/Kunde) – L (klein).
Die eigentliche Arbeit (Risikobeurteilung schreiben, Normen wählen) bleibt **Fachleistung** – A.

---

## 4 · Planung und Kapazität

**PL:** Ja, ein wenig. Was weh tut, ist nicht «wer ist um 14 Uhr wo», sondern: **zwei Montagen in derselben
Woche mit derselben Hebebühne**, oder die Montage angesetzt, während der einzige Elektriker in den Ferien ist.

**Heute schon da:** Datum «bis/ab» je Auftrag · Aufgaben nach Datum · Kompetenzen · Absenzen und Ferien ·
Hilfsmittel am Schritt («nie reserviert»).

**Minimal-Vorschlag (AR):**
1. **Termin am Schritt** (Tag, nicht Uhrzeit; ein oder mehrere Tage) – nur wo er zählt: Montage, Abnahme, Besichtigung.
2. **Hilfsmittel am Termin** werden für diese Tage **belegt** (das Wort «reserviert» bleibt beim Lager).
3. **Wochenplan** = Ableitung: je Tag die Termine, wer die Kompetenz hat und **nicht abwesend** ist, welche
   Hilfsmittel belegt sind. **Warnung**, nie Sperre: «Hebebühne am 14.4. zweimal» · «Elektrik: am 14.4. niemand da».
4. Optional ein **Kalender-Abo** (ICS) je Person als Spiegel – das ERP bleibt Master. R

**Overkill:** Stundenplanung, Ressourcenausgleich, Auslastung in Prozent, Schichtpläne. Zehn Leute regeln das am
Montagmorgen – das System muss nur Kollisionen sichtbar machen.

---

## 5 · Bewertung

- **✓** Projektstruktur (Phasen, Gewerke, parallel) · Meilensteine, Termine · Projektakte, Risiken · mBOM ·
  Wartungsvertrag · Kunden-Eigentum im Sonderaufbau.
- **R** Etappen und Nachtrag · Änderungswesen ECR/ECO · Wirksamkeit (neu · ab Datum · auch laufende) ·
  Varianten nach Mass · STEP/PDF je Fassung im ERP · CE-Unterlagen an Fassung/Stück, Erklärung erst wenn ⛨ gilt.
- **L** Artikel-Fassung = Vorlage-Fassung (Umbau, stärkster Hebel) · Muster-Fassung · Nachkalkulation (Stunden)
  · Termin/Belegung/Wochenplan (klein) · Zeitachse (klein) · Startwert im laufenden Auftrag ändern · Startwert
  bestimmt Material · eBOM aus Onshape-Baugruppe · Verrechnen bei fremdem Eigentum · Akte als PDF (klein).
- **A** CAD, Geometrie, Konfiguration (Onshape) · Inhalt der Risikobeurteilung, Normenwahl (Fachleistung) ·
  Gantt-Planung, kritischer Pfad, EVA, Ressourcenausgleich (Overkill).

### Empfehlung

**Kein Projektmodul.** Ein Projekt ist ein Auftrag mit Teilaufträgen. Dazu, in dieser Reihenfolge:

1. **Fassung als eine Mechanik für Vorlage und Artikel** (mit Form-Fit-Function-Regel und Reifegrad
   Muster/Serie). *Robust:* jedes Stück weiss in zehn Jahren, nach welcher Zeichnung und welchem Ablauf es
   gebaut wurde – die Grundlage für CE und Rückruf. *Einfach:* eine Regel statt drei. *Günstig:* es wird
   ohnehin für die Vorlage gebaut; der Artikel nutzt denselben Code.
2. **Zeichnung und STEP je Fassung einfrieren** (Onshape-Export bei der Freigabe). Billig, schützt vor Abo-Ende.
3. **Stunden am Schritt + Kosten-Block** – ohne Nachkalkulation offeriert man das nächste Projekt blind.
4. **Termin + Belegung + Wochenplan mit Warnung.** Klein, verhindert den teuersten Alltagsfehler.
5. **Zeitachse** als Ansicht – zuletzt, sie ist nur Bild.
6. Später: eBOM aus Onshape-Baugruppe, «Akte als PDF».

**Widersprüche, offen benannt** (je mit meiner Auflösung):
- «Artikel nach Freigabe unveränderlich, Änderung = neuer Artikel» (heute) ↔ Fassungen (Zielbild #fest 6) →
  unveränderlich bleibt **jede Fassung**; neue Nummer nur, wenn nicht austauschbar.
- «Nur Freigegebenes erzeugt Neues» ↔ Prototyp → Muster-Fassung, eng begrenzt.
- «Onshape ist Master» ↔ «10 Jahre im ERP» → eingefrorener Abzug, nie geändert.
- «Eine Sache, eine Stelle» ↔ eBOM und mBOM → zwei Fragen; die eBOM wird nur gelesen und verglichen.
- «Hilfsmittel nie reserviert» ↔ Belegung → Belegung ist Tatsache des Termins, warnt, sperrt nicht.
- Zeiterfassung je Tag ↔ Stunden je Auftrag → Zuordnung, nicht Arbeitszeit; *Risiko:* zwei Zahlen, die nicht
  aufgehen – Hinweis bei grosser Differenz.

---

## Fragen an den Inhaber

1. **Artikel ändern** – (a) immer neue Nummer wie heute · (b) **neue Fassung, neue Nummer nur wenn nicht
   austauschbar** · (c) immer Fassung. *Empfehlung (b):* Praxis im Maschinenbau, eine Regel mit der Vorlage.
2. **Heukrananlage als Artikel?** – (a) je Anlage ein eigener Artikel · (b) **ein Typ-Artikel «Heukrananlage HK»,
   Masse als Startwerte, Statik/Zeichnung am Stück** · (c) gar kein Artikel, nur Auftrag. *Empfehlung (b):*
   Nachweis, CE und Wartung brauchen ein Stück; tausend Artikel braucht niemand.
3. **Nachkalkulation** – (a) **Stunden am Schritt** · (b) Stempeln auf Aufträge in der Zeiterfassung · (c) keine.
   *Empfehlung (a):* billig, kein zweites Stempeln; (b) erst, wenn die Werkstatt ohnehin ein Tablet am Platz hat.
4. **Planung** – (a) **Termin + Belegung + Wochenplan mit Warnung im ERP** · (b) geteilter Google-Kalender
   daneben · (c) nichts. *Empfehlung (a)*, mit Kalender-Abo als Spiegel; (b) ist billig, aber eine zweite Wahrheit.
5. **Prototypen** – (a) **Muster-Fassung am Artikel** · (b) Prototyp ohne Artikel (freies Stück) · (c) erst
   freigeben, dann bauen. *Empfehlung (a):* der Testbericht hängt so an genau der Fassung, die getestet wurde.
6. **CE-Unterlagen** – (a) **je Typ (Artikel-Fassung) + Anlagenblatt je Stück** · (b) vollständige Akte je
   Anlage · (c) nur je Typ. *Empfehlung (a)*, aber **vorher mit einer Fachstelle klären**, ob eine Heukrananlage
   mit Kranbahn als Serienmaschine oder Einzelanfertigung gilt und welche Fassung der Maschinenverordnung in
   der Schweiz ab 2027 anzuwenden ist – das kann ich nicht sicher beantworten.
