# Zielbild «Fassung 9» – der Neubau von Prozess, Artikel, Stück, Auftrag und Geld

> **Status: eingefroren, 18.12.2026 – Änderungen nur über Entscheid des Inhabers.**
> Dieses Dokument ersetzt Fassung 8 (`docs/history/neubau/runden/r9-synthese.md`) und alle Änderungen danach. Wie es so wurde, steht in
> `docs/history/neubau/runden/`; hier steht nur, was gilt. Rangfolge bei Widerspruch: **Entscheid des Inhabers** (`docs/history/neubau/runden/r10-entscheide.md`,
> `docs/history/neubau/runden/r12-entscheide.md`) > späteste Runde > frühere Runde. Aufgelöste Widersprüche: Teil 11.
> **Nachgezogen 18.12.2026: Entscheide E-1 bis E-4 des Inhabers** (`docs/history/neubau/runden/r12-entscheide.md` 13,
> `docs/history/neubau/runden/r14-nummer-w19.md`, `docs/history/neubau/runden/r14-objektnummer.md`): E-1 Rechnungsnummer = Objektnummer des Rechnungspapiers ·
> E-2 W19 bestätigt · E-3 «Betriebsmittel» statt «Anlagegut» · E-4 Kernwörter allgemeingültig. (E-5 und E-6 betreffen
> nur den Bauplan.)

---

## 1 · Ziel und Grundsätze

**Ziel.** Ein ERP, in dem ein KMU – zuerst ein Maschinenbau-Betrieb mit ~10 Leuten – Ware, Arbeit, Prüfung und Geld **an einer Stelle**
führt: jedes Stück mit Nummer und Lebenslauf, jede Prüfung als Nachweis, jede Rechnung MWST-sauber und später
buchbar – und dabei so einfach, dass der Inhaber eine Vorlage ohne Schulung baut.

**Grundsätze** (G1 robust · G2 einfach · G3 günstig – in dieser Reihenfolge):

1. **Eine Sache, eine Stelle.** Ein Begriff, ein Wort, eine Implementierung; zwei Wege für dasselbe sind ein Bug.
2. **Tatsache statt Zustand.** Gespeichert wird, was geschah (Log, append-only); Zustand, Ort, Bestand, Eigentum,
   Aufgaben, Ausgang, Kosten sind Ableitungen. Eine Projektion ist ein Zwischenspeicher, aus dem Log nachrechenbar.
3. **Ein Grundelement im Prozess: der Schritt.** Dazu zwei Ränder, Start und Schluss. Die Wirkung eines Schritts folgt
   aus seinen Einträgen, nie aus einem Typ.
4. **Was geschah, wird nie abgewiesen** – nur festgehalten (Abweichung, Befund). Gesperrt wird das Unumkehrbare
   (das Stück geht hinaus, Papier oder Geld geht hinaus, eine Fassung gilt) – das ist ein **Tor**.
5. **Das System bietet an, der Mensch entscheidet.** Nichts wird still angelegt; Warnungen sperren nie; die KI
   bereitet vor und führt nie aus.
6. **Ein Ort, ein Muster.** Eine Handlung steht nur an ihrem Datensatz; Listen finden und öffnen.
7. **Umbau ohne Rückwärtskompatibilität** für Prozess, Artikel, Stück, Auftrag, Beleg (Prod: 0 Aufträge, 0 Artikel,
   0 Instanzen). **Personen, Firmen, eigene Gesellschaften, Dokumente (mit Schloss und Referenzen), Kommunikation,
   Zeit, Lohn und Log bleiben** und bleiben aufrufbar (`docs/history/neubau/prod-bestand.md`).
8. **Recht wird beachtet, auch wo es (noch) nicht gilt:** EU-Maschinenverordnung 2023/1230, EN 1090 / ISO 3834 /
   ISO 9606, MWSTG (effektive Methode), GeBüV.
9. **Allgemeingültig** (Entscheid Inhaber E-4). Jedes Wort und jede Regel im Kern gilt für jedes produzierende KMU,
   jeden Handel und jeden Servicebetrieb; nichts ist auf INEXXIO oder eine Werkstatt zugeschnitten. Was nur ein
   Betrieb braucht (Fähigkeiten wie «Schweissen», Prüfpunkte, Pauschalen, Normen), sind **Daten des Betriebs** in
   seinen Listen und Vorlagen – mitgelieferte Beispiele sind Startdaten und änderbar.

---

## 2 · Glossar (40 Begriffe)

| # | Begriff | heisst |
|---|---|---|
| 1 | **Ding** | Alles mit einer eigenen 9-stelligen Objektnummer (Person, Firma, Dokument, Artikel, Vorlage, Auftrag, Stück). |
| 2 | **Person** | Mensch mit Rolle (admin · employee · user); bleibt wie heute. |
| 3 | **Firma** | Fremde Firma als Identität; eine **eigene Gesellschaft** stellt Belege, führt Journal und Periode. |
| 4 | **Dokument** | Datei + Art + Name + Referenzen, mit Schloss; trägt bei Bedarf **«gültig bis»**. |
| 5 | **Nachricht** | Mail, Anruf, intern, Notiz – wie heute. |
| 6 | **Artikel** | Was etwas ist: Spezifikation, Rückverfolgung, Merkmale; ändert sich nur über Fassungen. |
| 7 | **Vorlage** | So machen wir es immer: Start · Schritte · Schluss; ändert sich nur über Fassungen. |
| 8 | **Fassung** | Eingefrorener Stand eines Artikels oder einer Vorlage, geschrieben **«100000245-3»**; die erste ist «-1». |
| 9 | **Freigabe** | Macht eine Fassung gültig: mit Grund, ohne Lücke, bei geänderter Prüfung mit zweiter Person. |
| 10 | **Start** | Woher die Stücke kommen (neu · vom Kunden · vom Lieferanten · aus dem Lager · aus einem Stück · ohne Stück) und ob vorher Geld nötig ist. |
| 11 | **Schritt** | Was gemacht wird: Was · Wer · Prüfpunkte · Womit · Wo · immer/manchmal · Unterlagen. |
| 12 | **Schluss** | Gilt für jedes Stück: wohin gute und gesperrte Stücke gehen, welche Papiere entstehen, ob eine Rechnung kommt. |
| 13 | **Prüfpunkt** | Frage an jedes Stück in fünf Formen (Ja/Nein · Zahl · Text · Foto · Unterschrift); mit Soll kann er «nicht gut» sein. |
| 14 | **Befund** | Ein Prüfpunkt ist «nicht gut»; Folge: **nacharbeiten** (höchstens n-mal) oder **sperren**. |
| 15 | **Zweite Person** | «Wer prüft: jemand anderes» – eine andere Person als die, die den Schritt erledigte; nie KI oder Maschine. |
| 16 | **Manchmal** | Ein Schritt, den Büro oder die Person am Schritt als **«nicht nötig»** auslassen darf – mit Namen und Grund. |
| 17 | **Womit** | Artikel + Menge an einem Schritt: Material wird verbraucht, ein **Betriebsmittel** wird belegt. |
| 18 | **Fähigkeit** | Was eine Person kann (Name, optional «mit Nachweis»); die Liste sind **Daten des Betriebs**, frei zuordenbar (Startdaten als Beispiel, änderbar: Büro · Lager · Bauen · Schweissen · Elektrik · Konstruieren · Kranprüfung). |
| 19 | **Auftrag** | Einmal nach einer Vorlage-Fassung, mit bestimmten Stücken; kann auf einen anderen Auftrag zeigen («gehört zu»). |
| 20 | **Abweichung** | Im Auftrag anders gemacht als die Fassung – immer mit Grund und Namen. |
| 21 | **Ausgang** | Abgeleitet: alle Stücke gut = erfüllt · einige = teilweise · keines = gescheitert. |
| 22 | **Stück** | Das einzige Ding, das sich bewegt; jedes hat eine eigene Nummer. |
| 23 | **Inhalt** | Wie viel in einem Stück steckt (Rolle 50 m, Schachtel 1'000 Schrauben, 200 Laschen); Einzelteil = 1. |
| 24 | **Los** | Herkunftskennung vom Zeugnis (Feld «Los / Charge-Nr.»); ein Stück mit Inhalt trägt höchstens ein Los. |
| 25 | **Rückverfolgung** | Am Artikel, Pflichtwahl ohne Vorbelegung: einzeln · Los · ohne; dazu das Merkmal **sicherheitsrelevant**. |
| 26 | **Betriebsmittel** | Merkmal am Artikel: «wir nutzen oder vermieten es selbst – nie verkauft, nie verbraucht»; nie Lager, wird belegt, trägt Fristen. Ob es aktiviert ist (Anlagevermögen: Anschaffungswert, Abschreibung), ist ein eigenes Merkmal der Buchhaltung. |
| 27 | **Ort** | Wer ein Stück hält: ein Stück (Lagerplatz, Fahrzeug, Mietvertrag, Träger), eine Person oder eine Firma. |
| 28 | **Eigentum** | Abgeleitet aus dem Beleg: «geht an die Partei» oder «geht an uns». |
| 29 | **Sperre** | Die zwei gespeicherten Zustände eines Stücks: **gesperrt** (mit Grund, aufhebbar) und **verschrottet** (endgültig). |
| 30 | **Termin** | Ein Datum oder von–bis am Start (nicht vor), an einem Schritt (am, belegt) oder am Schluss (fertig bis). |
| 31 | **Frist** | «gültig bis» an einem Dokument; fällig → Aufgabe «Starten». |
| 32 | **Aufgabe** | Abgeleitet: wer jetzt wo etwas tun muss, bis wann; man nimmt sie, die Zeit läuft darauf. |
| 33 | **Tatsache** | Ein Eintrag im Log: was geschah, wer, wann – unveränderlich. |
| 34 | **Beleg** | Vereinbarung über Geld mit einer Partei, an einem Auftrag oder an einer eigenen Gesellschaft; Stufen Offerte · Zusage · Rechnungen. |
| 35 | **Rechnungsart** | Anzahlung · Teil · Schluss · Gutschrift (ganz oder teilweise). |
| 36 | **Geldereignis** | Jede Geldtatsache in einer festen Form mit Steuercode, Kurs und Journalnummer. |
| 37 | **Journal** | Lückenlose Nummer je eigener Gesellschaft auf jedem Geldereignis, mit Buchungsperiode und Periodensperre. |
| 38 | **Wiederholung** | Ein Auftrag legt seinen Nachfolger im Takt selbst an (Lieferabo, Miete, Wartungsvertrag, eigene Arbeit wie die Reinigung). |
| 39 | **Mietvertrag** | Ein Stück (Artikel «Miete … (Monat)»), das das Mietgerät hält und monatlich verrechnet wird. |
| 40 | **Tor** | Code-Wort für eine Sperre vor dem Unumkehrbaren; in der Oberfläche heisst es nie so (dort: Schloss mit Satz). |

---

## 3 · Datenmodell

### 3.1 Dinge und Nummern

| Ding | Nummer | Gespeichert (neu gebaut) | Abgeleitet |
|---|---|---|---|
| Person, Firma, Gesellschaft, Dokument | 9-stellig (bleibt) | bleibt wie heute; Dokument dazu «gültig bis» | Fähigkeit am Tag, fällige Fristen |
| **Artikel** | 9-stellig | Name, Einheit, Rückverfolgung, sicherheitsrelevant, Betriebsmittel (dazu «aktiviert» der Buchhaltung mit Anschaffungswert, -datum, Beleg), Prüfintervall (Monate, optional «oder x h/km»), Garantiedauer, Mindestbestand | aktuelle Fassung, Bestand je Fassung (Garantie bis und Gewährleistung bis stehen am Stück, ab Lieferung bzw. Abnahme – korrigiert 21.12.2026) |
| **Artikel-Fassung** | `<Nummer>-<n>` | Spezifikation, Reifegrad (Muster · Serie), austauschbar (Ja/Nein), Grund, wer, zweite Person, gilt ab, Vorfassung «aufbrauchen bis \| gesperrt», Onshape-Abzug als Dokument | Etikett des Fachs |
| **Vorlage** | 9-stellig | Name (Sparte: weggelassen, Inhaber 19.12.2026 – später prüfen, ob es sie braucht (Auswertung evtl. per KI)) | aktuelle Fassung |
| **Vorlage-Fassung** | `<Nummer>-<n>` | Start, Schritte, Schluss (eine Datenform mit JSON-Schema), Grund, wer, zweite Person | Vergleich zur Vorfassung |
| **Auftrag** | 9-stellig | Vorlage-Fassung (Verweis, keine Kopie), Partei, Termine, «gehört zu», Grund (bei gegriffenen gesperrten Stücken) – Sparte: weggelassen, Inhaber 19.12.2026 | Status, Ausgang, Stunden, Kosten, Marge, Prozessbild |
| **Stück** | 9-stellig, **jedes** | Artikel, Inhalt beim Entstehen | Zustand, Ort, Rest, Eigentum, Fassung, Lebenslauf, «steckt in», Einstand |
| **Beleg** | keine eigene (Abschnitt «Geld» an Auftrag oder Gesellschaft) | Ort (Auftrag \| Gesellschaft + Kostenart), Partei, Richtung, Gesellschaft, Positionen, Eigentumswahl, Preise | Stufe, Saldo, erledigt, Positionen bis zur Zusage |
| **Geldereignis** | **Journalnummer** je Gesellschaft (im Hintergrund, nie Rechnungsnummer) | Art, Gesellschaft, Gegenpartei, Zahler, Belegdatum, Steuerpunkt, Buchungsperiode, Beträge je Steuercode, Währung + Kurs + Quelle + Stichtag, Dokument (Rechnung/Gutschrift: genau ihr Papier, 1:1), Bezug, bei einer Lieferantenrechnung deren Nummer | Saldo, OP-Liste je Stichtag, MWST-Ziffern |
| Papier (Offerte, AB, Rechnung, Gutschrift, Mahnung, Quittung, Lieferschein, Prüfprotokoll, Konformitätserklärung …) | 9-stellig (ist ein Dokument); **die Nummer eines Papiers ist seine Objektnummer** – beim Rechnungspapier die Rechnungsnummer | wie heute; Rechnung und Gutschrift nie ablösbar | – |

**Nummern-Regeln:** ein Kreis 100'000'001–999'999'999 für alle Dinge · **keine Buchstaben** · **ein Strich heisst
immer Fassung** · die Einzelinstanz-Endung `-<Suffix>` und die Belegnummer `<Auftrag>-<n>` entfallen.

**Rechnungsnummer** (Entscheid Inhaber E-1): **die Rechnungsnummer ist die 9-stellige Objektnummer des ausgestellten
Rechnungspapiers** (Dokument Art «Rechnung»), vergeben bei «Freigeben» in derselben Transaktion wie die Journalnummer
(Nummer ziehen → Papier mit ihr rendern → Dokument anlegen → Geldereignis schreiben; die Vorschau sagt «wird bei der
Freigabe vergeben»). Es gibt **keinen zweiten Nummernkreis auf Papieren**:
- Jedes Papier (Offerte, AB, Anzahlungs-, Teil-, Schlussrechnung, Gutschrift, Mahnung, Quittung) hat seine eigene
  Objektnummer und nennt **«Auftrag <Nr>»**, wo es einen gibt; jede Nummer steht mit Beschriftung («Rechnung 100004711»).
- Die Mahnung nennt gross die Rechnungsnummer; die Gutschrift nennt Rechnungsnummer und Datum der Originalrechnung; die
  Schlussrechnung die abgezogenen Rechnungen mit Nummer und Datum.
- Die **Journalnummer** bleibt lückenlos je Gesellschaft **im Hintergrund** (Buchhaltung, Revision, Journal-Export neben
  der Rechnungsnummer); **1:1** Rechnung bzw. Gutschrift ↔ Geldereignis, ohne Ausnahme – auch eine Rechnung über 0 im
  Inland bekommt ein Papier mit Nummer.
- Ein Rechnungs- oder Gutschriftspapier wird **nie abgelöst**; korrigiert wird nur mit Storno bzw. Gutschrift.
- Die QR-Referenz enthält die Rechnungsnummer. Die Nummer einer **Lieferantenrechnung** bleibt ihre – ein Feld am
  Geldereignis; ihr abgelegtes Dokument heisst «Dokument 100…», nie Rechnungsnummer.
- **Offen:** Der Treuhänder bestätigt den Prüfweg (Vollständigkeit über Journal ↔ Registry, Sprünge in der
  Rechnungsnummer) in der Verfahrensdokumentation (Teil 10).

### 3.2 Gespeichert ↔ abgeleitet

| Gespeichert (Tatsachen im Log bzw. append-only-Tabellen) | Abgeleitet (Lesestelle, nie Spalte) |
|---|---|
| Stück entsteht (Artikel-Fassung, Vorlage-Fassung, Herkunft, Los, Einstand-Bezug) | Zustand: frei · im Auftrag · verbaut · verkauft · beim Kunden · vermietet |
| Ort gewechselt (Halter, wer, Ziel-Scan) | Ort jetzt, Halter-Kette, «am Ort» |
| Schritt erledigt / Prüfpunkt beantwortet (je Stück, Durchlauf, wer, womit) | Befund offen, Nacharbeit n von max, Protokoll, Prozessbild |
| Verbraucht (Menge, in welches Stück) | Rest, Stückliste eines Stücks, «Wo steckt es?» |
| gesperrt (Grund) · verschrottet | Bestand, «frei bei uns» |
| «nicht nötig» (wer, Grund), Abweichung (wer, Grund) | Ausgang, Abweichungen am Auftrag |
| Aufgabe genommen (`task_focus`), Stempel mit Aufgabe | Aufgaben, Stunden je Auftrag/Schritt/Person, Woche, Warnungen |
| Termin gesetzt/verschoben | Belegung, Doppelbelegung |
| Dokument mit «gültig bis», Zählerstand als Prüfpunkt | Frist fällig, Vorschlag «gültig bis» |
| Belegzeile, Zusage, Geldereignisse | Eigentum, Saldo, Kosten, Einstand am Stück, Lagerwert je Stichtag |
| Fassung freigegeben / bestätigt | gültige Fassung, «aufbrauchen bis» |

---

## 4 · Regeln (prüfbare Sätze = Testliste)

Durchsetzung: **DB** = Constraint, Index oder Trigger · **Tor Tn** = Dienst weist ab (Liste in 5.3) · **Dienst** =
eine Schreibstelle · **Ableitung** = eine Lesestelle · **Wächter** = Test über Code oder Oberfläche. Modulnamen sind
Vorschläge für den Neubau.

### 4.1 Nummern und Dinge

| R | Regel | Durchsetzung |
|---|---|---|
| R1 | Jedes Ding hat genau eine 9-stellige Objektnummer aus einem Kreis; keine Nummer enthält einen Buchstaben. Die Nummer eines Papiers ist seine Objektnummer – die Rechnungsnummer ist die des Rechnungspapiers, vergeben mit «Freigeben». | DB: Registry `objects`, Check Bereich/Ziffern; Dienst Freigeben (Nummer, Papier, Geldereignis in einer Transaktion) |
| R2 | Jedes Stück – auch eines mit Inhalt – ist ein Ding mit eigener Nummer; es gibt keine Gruppe über Stücken und kein Stück-Suffix. | DB: FK `pieces.id → objects`; Wächter: kein Suffix-Feld |
| R3 | Eine Fassung heisst `<Nummer>-<n>`, n beginnt bei 1 und ist lückenlos je Artikel bzw. Vorlage. | DB: Unique (ding, n), Vergabe unter Sperre |
| R4 | Ein Strich nach einer Objektnummer bedeutet überall Fassung; nichts anderes trägt einen Strich. | Wächter: eine Formatier-Funktion, Test über alle Papiere |
| R5 | Jedes Geldereignis trägt eine Journalnummer, lückenlos je eigener Gesellschaft; jede Rechnung und Gutschrift hat genau ein Geldereignis und umgekehrt (1:1, ohne Ausnahme). | DB: Zähler je Gesellschaft unter Sperre (keine Postgres-Sequenz) + Unique; Unique beidseitig Papier ↔ Geldereignis; Invarianten «keine Lücke», «Registry = Journal» |

### 4.2 Stück, Menge, Ort, Eigentum

| R | Regel | Durchsetzung |
|---|---|---|
| R6 | Am Stück gespeichert sind nur Tatsachen; als Zustand gespeichert sind nur «gesperrt» (mit Grund) und «verschrottet». | Ableitung `pieces.state`; Wächter: Projektion = Neuberechnung aus Log |
| R7 | Verschrottet ist endgültig. | DB-Trigger + Dienst |
| R8 | Ein Stück ist in höchstens einem laufenden Auftrag. | DB: partieller Unique-Index |
| R9 | Die Rückverfolgung (einzeln · Los · ohne) und «sicherheitsrelevant» sind am Artikel Pflichtwahl ohne Vorbelegung. | Tor T1 (Artikel-Freigabe) |
| R10 | «einzeln» wird ganz gescannt, «Los» als Stück plus Menge, «ohne» braucht keinen Scan. | Dienst `steps.done` |
| R11 | Eine Menge kleiner als der Inhalt lässt den Rest im Stück; geht die Menge weiter und nimmt das Ziel sie nicht auf, entsteht ein neues Stück; ein gescanntes Stück entsteht nie neu. | Dienst `womit` |
| R12 | Der Eingang verlangt Los und Zeugnis nach Rückverfolgung und hält den Einstand der Belegzeile fest; ohne Zeugnis kommt nichts in ein sicherheitsrelevantes Produkt. | Tor T6 + Dienst Eingang |
| R13 | Ort ist ein Zeiger auf genau einen Halter (Stück, Person, Firma); keine Zyklen; jedes Stück ausser verschrottetem hat einen Ort. | DB-Check + Dienst `places` |
| R14 | «Frei bei uns» heisst: unser Eigentum, Halter-Kette endet bei uns, nicht gesperrt, in keinem laufenden Auftrag. | Ableitung (eine Lesestelle für Bestand, FIFO, Verbrauch); Wächter: Mietgerät beim Kunden ist nie Bestand |
| R15 | Eigentum folgt allein dem jüngsten nicht stornierten Beleg mit dem Stück; ohne Beleg gilt die Herkunft (neu/Lieferant = uns, vom Kunden = Kunde). Der Schluss setzt nie Eigentum. | Ableitung `ownership`; Test «Schluss zum Kunden ohne Beleg bleibt unser» |
| R16 | Verbautes gehört dem Eigentümer des Trägers; ändert sich dadurch Eigentum, entsteht die Aufgabe «Verrechnen». | Ableitung + Aufgabe |
| R17 | Eine Sperre endet, wenn ein Auftrag das Stück greift; ein Auftrag, der gesperrte, verbaute oder verkaufte Stücke greift, braucht einen Grund. | Dienst Auftrag anlegen |
| R18 | Ein Betriebsmittel zählt nie als Lager und wird an einem Schritt belegt, nie verbraucht. | Ableitung Bestand; Dienst `womit` |

### 4.3 Fassung und Freigabe

| R | Regel | Durchsetzung |
|---|---|---|
| R19 | Artikel und Vorlage ändern sich nur durch eine neue Fassung; eine freigegebene Fassung ändert sich nie. | DB-Trigger append-only auf Fassungen |
| R20 | Bei einer neuen Artikel-Fassung ist «Passt das neue Teil überall, wo das alte hinging?» Pflichtwahl ohne Vorbelegung; «Nein» oder «unsicher» ergibt eine neue Artikelnummer (die alte zeigt «ersetzt durch»), «Ja» die nächste Fassung. | Tor T1 |
| R21 | Eine Freigabe braucht einen Grund und keine Lücke. | Tor T1 |
| R22 | Ändert, entfernt oder fügt eine Fassung einen Prüfpunkt, «Wer prüft» oder «Wenn nicht gut» – oder ist ein sicherheitsrelevanter Artikel «austauschbar: Ja» –, gilt sie erst nach Bestätigung durch eine zweite Person; bis dahin gilt die alte. | Tor T9 |
| R23 | Freigeben darf, wer die Fähigkeit hat, die die Gesellschaft dafür nennt (Startdaten: Konstruieren, Werkstattleiter); zweite Person ist eine andere Person, vorbelegt der Inhaber, auch extern per Link mit Namen. | Dienst `versions.release`; `policy` |
| R24 | Ein Auftrag läuft nach der Fassung, die beim Anlegen galt; eine neue Fassung erreicht ihn nur als vorgeschlagene Abweichung. | DB: FK auf Fassung, unveränderlich; Dienst Vorschlag |
| R25 | Jedes Stück trägt als Tatsache die Artikel- und Vorlage-Fassung, nach der es entstand; nur ein Auftrag «auf -n bringen» ändert sie. | Log; Dienst |
| R26 | Der Scan weist ein Stück einer gesperrten oder noch nicht gültigen Fassung beim Verbauen und Hinausgeben ab – mit Satz und Fach der gültigen Fassung. | Tor T10 |
| R27 | «Entstehen neu» braucht eine freigegebene Artikel-Fassung; eine Offerte braucht keinen Artikel; ein Stück einer Muster-Fassung wird nie verkauft und bekommt keine Konformitätserklärung. | Tor T10, T6 |

### 4.4 Prozess

| R | Regel | Durchsetzung |
|---|---|---|
| R28 | Eine Vorlage ist Start · Schritte · Schluss; die Schritte laufen der Reihe nach, je Stück. | Datenform + Schema |
| R29 | Ein Schritt ist erledigt, wenn alle Prüfpunkte beantwortet sind, ohne Prüfpunkt mit einem Tipp; es gibt genau ein Verb «‹Schritt› erledigen» und einen Endpunkt. | Dienst `steps.done` |
| R30 | Je (Auftrag, Schritt, Stück, Prüfpunkt, Durchlauf) gilt genau eine Antwort; Berichtigen geht bis zum Schluss als neue Tatsache mit Grund. | DB: Unique; Dienst |
| R31 | Jeder Prüfpunkt ist Pflicht für jedes Stück, das den Schritt durchläuft; ohne Soll kann er nie «nicht gut» sein. | Dienst |
| R32 | Nicht gut ist ein Befund: «nacharbeiten» gibt den Schritt mit dem Befund an dieselbe Fähigkeit zurück, höchstens n-mal, danach ist das Stück gesperrt; «sperren» sperrt sofort. | Tor T4 |
| R33 | Prüft «jemand anderes», bestätigt eine Person, die den Schritt für dieses Stück nicht erledigt hat; bis dahin wartet dieses Stück am nächsten Schritt (die anderen nicht). | Tor T3 |
| R34 | Erledigt jemand einen wartenden Schritt trotzdem, wird es nicht abgewiesen: es entsteht die Abweichung «vor der Prüfung gemacht» mit Namen, und der Schluss hält das Stück bis zur Prüfung. | Dienst + Tor T6 |
| R35 | Die zweite Person darf am Foto prüfen, ausser bei sicherheitsrelevanten Artikeln und an Prüfpunkten, die die Vorlage «nur vor Ort» nennt (Beispiel: Kranprüfung); am Foto Geprüftes ist vermerkt. | Tor T3 |
| R36 | «Nicht nötig» an einem «manchmal»-Schritt setzen Büro (beim Anlegen) oder die Person am Schritt, mit Namen und Grund; fallen dadurch Prüfpunkte weg, bestätigt eine zweite Person; zurücknehmbar bis zum Schluss. | Tor T8 |
| R37 | Ein Prüfpunkt fällt nur als Abweichung mit Grund und zweiter Person weg. | Tor T8 |
| R38 | Jede Abweichung hat Grund und Namen; berührt sie Geld, fragt das System «verrechnen?» – ohne Nachtrag steht sie als Kulanz am Beleg. | Dienst + Aufgabe |
| R39 | Ein Schritt wartet auf sein Material, ohne Zustand; fehlendes Material ist eine Zeile (gebraucht · frei · am Ort). | Ableitung `need` |
| R40 | Material muss dort liegen, wo das Stück liegt (in der Halter-Kette); aus welchen Stücken genommen wird, sagt der Server (älteste zuerst). | Dienst `womit`, Ableitung `plan` |
| R41 | Der Schluss gilt für jedes Stück, auch für gesperrte: gute → Lager \| Kunde, gesperrte → bleiben \| zurück zum Kunden. | Dienst `finish` |
| R42 | Hinaus gehen und Lieferschein, Prüfprotokoll, Konformitätserklärung bekommen nur Stücke mit allen Prüfpunkten gut, ohne offene zweite Prüfung, ohne offenen Befund, mit gültiger Fähigkeit bei jeder Antwort. | Tor T6 |
| R43 | Die Konformitätserklärung entsteht nur für Stücke, deren Prüfpunkte alle gut sind, und wird von einer bevollmächtigten Person (Recht) unterschrieben, nie von der KI. | Tor T6; `policy` |
| R44 | Der Ausgang wird abgeleitet (alle gut · einige · keines); ein Auftrag ohne Stück ist erfüllt, wenn jeder Schritt erledigt oder «nicht nötig» ist. | Ableitung |
| R45 | Steht im Start «Geld vorher», beginnt die Arbeit erst mit der Zusage bzw. der bezahlten Anzahlung. | Tor T2 |
| R46 | «Gehört zu» zeigt auf höchstens einen Auftrag, ohne Zyklus; Stunden, Kosten und Fortschritt rechnen sich hoch. | DB-Check; Ableitung |
| R47 | Eine Fähigkeit gilt nur mit gültigem Nachweis-Dokument: eine Fähigkeit «mit Nachweis» gilt nur an Tagen, an denen ein gültiges Dokument («gültig bis») an der Person hängt – welche Dokumente und Fristen, sind Daten des Betriebs (Beispiel Schweissen: Zeugnis und 6-Monats-Bestätigung); ohne sie wird die Aufgabe nicht angeboten; eine Antwort trotzdem ist ein Befund. | Ableitung; Tor T6 |
| R48 | Ein Prüfpunkt kann ein Papier im Schluss verlangen: fällt die Antwort so aus, hält der Schluss, bis das Papier da ist. Welche Prüfpunkte das sind, steht in der Vorlage des Betriebs, nie im Kern (Beispiel Maschinenbau: «wesentliche Veränderung?» beim Umbau → Konformitätserklärung). | Datenform Prüfpunkt; Tor T6 |

### 4.5 Zeit, Termin, Frist, Aufgaben

| R | Regel | Durchsetzung |
|---|---|---|
| R49 | Aufgaben sind abgeleitet; eine Person hat höchstens eine genommene Aufgabe, eine Aufgabe höchstens eine Person; genommen wird am Datensatz. | DB: `task_focus` Unique; Dienst `tasks.take` |
| R50 | Gestempelte Arbeitszeit gehört der Aufgabe, die die Person gerade genommen hat; Zuordnen ändert nie die Arbeitszeit; Unzugeordnetes ist bis zum Abschluss des Tages (7 Tage) verteilbar. | Dienst `time_entries`; Invariante Σ zugeordnet ≤ gestempelt |
| R51 | Stunden je Person und Auftrag sind auswertbar – für die Person selbst und den Admin. | `policy` |
| R52 | Ein Termin ist ein Datum oder von–bis am Start (nicht vor), an einem Schritt (am) oder am Schluss (fertig bis) und gehört dem Auftrag, nie der Vorlage. | Datenform; Dienst |
| R53 | Ein Schritt mit Termin belegt seine Personen und sein Betriebsmittel; Doppelbelegung, Absenz oder fehlende gültige Fähigkeit ergeben eine Warnung, nie eine Sperre. | Ableitung Woche; Wächter: kein Tor liest die Belegung |
| R54 | Eine Frist ist «gültig bis» an einem Dokument; fällig wird eine Aufgabe «Starten» an dem Ding, an dem es hängt; nie entsteht still ein Auftrag. | Ableitung `tasks` |
| R55 | Ein Prüfintervall am Artikel füllt «gültig bis» nur vor: das frühere von (Datum + Monate) und (Datum + Stundenintervall ÷ Stunden je Tag aus den letzten zwei Zählerständen); der Mensch sieht es beim Abschluss und kann es ändern. | Dienst Vorbelegung |
| R56 | «Nicht mehr erinnern» an einer Frist ist eine Tatsache mit Grund. | Log |
| R57 | Es gibt kein Offline-Arbeiten; Nachgetragenes trägt Grund und «ohne Scan». | Dienst; Wächter: kein Offline-Speicher |

### 4.6 Geld

| R | Regel | Durchsetzung |
|---|---|---|
| R58 | Ein Beleg hat genau eine Partei und eine Richtung und hängt an genau einem Ort: einem Auftrag oder einer eigenen Gesellschaft (dann mit Kostenart). | DB-Check «genau eins» |
| R59 | Geld ändert nur der Beleg. | Wächter: keine andere Schreibstelle für Beträge |
| R60 | Eine gestellte Rechnung ändert sich nie, ihr Papier wird nie abgelöst; Korrektur nur durch Storno bzw. Gutschrift (ganz oder teilweise) mit Rechnungsnummer und Datum der Originalrechnung. | DB append-only; `documents.replace` gesperrt für Rechnung und Gutschrift |
| R61 | Die Schlussrechnung rechnet die ganze Leistung je Steuersatz und zieht Anzahlungs- und Teilrechnungen je Satz mit Nummer, Datum, Netto und Steuer ab; Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung. | Dienst; Invariante |
| R62 | Als Lieferung verrechnet wird nur ein Stück, das gut am Schluss ankam; ein gesperrtes nie – die Arbeit daran ist eine gewöhnliche Leistungszeile (eine Pauschale dafür legt der Betrieb in seiner Vorlage an); «wie besehen» verkauft wird es nur, nachdem ein Auftrag die Sperre mit Grund aufgehoben hat (R17). | Tor T5, T7 |
| R63 | Steuer je Position, Steuercode mit Gültigkeit nach Leistungsdatum bzw. -zeitraum, gerundet je Satz auf der Summe. | Dienst; Tabelle je Jahr (wie `payroll_federal`) |
| R64 | Jedes Geldereignis trägt Gesellschaft, Gegenpartei, Belegdatum, Steuerpunkt, Buchungsperiode, Beträge je Steuercode, Währung, bei Fremdwährung Kurs + Quelle + Stichtag, Dokument und Bezug. | DB: NOT NULL/Check |
| R65 | Eine Zahlung vor jeder Rechnung erzeugt den Steuerpunkt an ihrem Datum (Quittung). | Dienst |
| R66 | In einer gesperrten Periode entsteht kein Geldereignis; ein verspätetes behält sein Belegdatum und bekommt die nächste offene Buchungsperiode. | Tor T13 |
| R67 | Der Zahler darf eine andere Partei sein als der Rechnungsempfänger (Versicherung); Empfänger bleibt der Leistungsempfänger. | Datenform |
| R68 | Preis 0 verlangt einen Grund: Garantie · Kulanz · Muster · Geschenk. | Tor T7 |
| R69 | Zu zweit, wenn Geld hinausgeht (Zahlungsdatei), wenn eine Prüfung wegfällt oder sich ändert, oder wenn Ware ab CHF 500 verschrottet wird. Eine verlorene Forderung bucht eine Person allein aus, mit Grund (Inhaber 22.12.2026). | Tore T9, T11, T12 |
| R70 | Ein Papier geht nur durch einen Menschen hinaus (Vorschau → Freigeben); die KI bereitet vor und zählt nie als Person. | Dienst; `handgriff` |
| R71 | Ein Buchungsbeleg ist nie löschbar; der Datei-Bucket hält ≥ 11 Jahre. | Dienst `documents`; Infra |
| R72 | Der Einstand in CHF hängt am Stück aus der Belegzeile (inkl. Bezugskosten); fehlt er, heisst es «ohne Preis», nie 0. | Ableitung |
| R73 | Miete hat den Steuercode «Vermietung», nur im Inland, und immer eine Zahlungsfrist > 0. | Tor T7 |
| R74 | Ein Auftrag hat höchstens einen Nachfolger; fehlt Ware, wartet er; nach einem Halt entsteht nur die älteste verpasste Lieferung, dazu eine Aufgabe «weitere fällig – nachliefern oder auslassen»; Miete holt immer nach. | DB: Unique `next`; Dienst `loop` |
| R75 | Ein Lieferstopp ist eine Aufgabe ab der 2. Mahnung, nie selbsttätig; bei Miete ab der 3. Mahnung die Aufgabe «Gerät zurückholen?». | Ableitung `tasks` |
| R76 | «Kündigen zum <Datum>» lässt die Kette bis dahin laufen und dann enden; «sofort» ist «zum heutigen Tag». | Dienst `loop` |
| R77 | Der Kern kennt keine Kontonummer; Buchungen entstehen später aus Geldereignissen nach einer Kontierungstabelle und werden festgeschrieben. | Wächter: kein Kontofeld im Kern |

### 4.7 Oberfläche

| R | Regel | Durchsetzung |
|---|---|---|
| R78 | Eine Handlung steht nur an ihrem Datensatz; Liste, Feed und «Jetzt» enthalten keinen Knopf. | Wächter (Oberfläche, wie `r12feed/check.js`) |
| R79 | Ein Datensatz hat höchstens einen Hauptknopf (rot, Verb + Sache); fehlt er, sagt eine Zeile, wer dran ist oder worauf es wartet. | Wächter |
| R80 | Ein Etikett zeigt einen Zustand und handelt nie (höchstens eine Tür). | Wächter |
| R81 | Die Suche findet und öffnet; das «+» legt an und spricht. | Wächter: keine Handlung unter Suchtreffern |
| R82 | Kein `<select>`: ≤ 3 Werte Segment, ≤ 7 Etiketten-Reihe, mehr Suchblatt. | ESLint |
| R83 | Jedes Wort der Oberfläche kommt aus dem Wörterbuch; verbotene Wörter (7.5) kommen nie vor; Wörter, die nur ein Betrieb braucht, sind seine Daten, nie Wörter des Kerns (E-4). | Wächter über generiertes `lib/vocab.ts` |
| R84 | Jedes Tor zeigt sich am Datensatz als Schloss mit einem Satz und der Person bzw. dem Datensatz, der es löst. | Wächter: je Tor ein sichtbarer Satz (Gegenprobe je Tor) |

---

## 5 · Prozessmodell

### 5.1 Vorlage

```
VORLAGE  (Fassung 100000245-3)
 ├─ START     Stücke: entstehen neu (Artikel-Fassung) · vom Kunden · vom Lieferanten · aus dem Lager
 │                    · aus einem Stück (Ausbau) · ohne Stück (an einem Datensatz: Person, Gesellschaft, Ding)
 │            Geld vorher: nichts · Offerte und Zusage · + Anzahlung x %
 ├─ SCHRITTE  der Reihe nach; jeder:
 │            Was          Titel + Beschreibung (= Anleitung)
 │            Wer          eine oder mehrere Fähigkeiten («Wer kann das?»)
 │            Prüfpunkte   je: Frage · Form (Ja/Nein | Zahl mit Soll ± und Einheit | Text | Foto | Unterschrift)
 │                         Soll optional (ohne Soll = festhalten, z. B. Aufmass, Zählerstand, Seriennummer)
 │                         Wer prüft:      wer es macht | jemand anderes (am Foto erlaubt? nicht bei sicherheitsrelevant/«nur vor Ort»)
 │                         Wenn nicht gut: nacharbeiten (höchstens n×, dann gesperrt) | sperren
 │            Womit        Artikel + Menge je Stück (Material: verbraucht; Betriebsmittel: belegt)
 │            Wo           bei uns · beim Kunden · auswärts (bei Partei) · nach <Ort> (Ziel-Scan = Quittung)
 │            immer | manchmal
 │            Unterlagen   Dokumente (Zeichnung, Sägeplan, 3D-Modell, WPS)
 └─ SCHLUSS   gute Stücke: ins Lager | zum Kunden · gesperrte: bleiben | zurück zum Kunden
              Papiere: Lieferschein · Prüfprotokoll · Konformitätserklärung (+ Betriebsanleitung als Unterlage)
              Rechnung: keine | am Schluss
```

Im Normalfall sieht man drei Einträge je Schritt (Was, Wer, Prüfpunkt); der Rest steht unter «Mehr». Die früheren
13 Werkstattwörter sind ein Schritt mit bestimmten Einträgen, ein Rand oder eine bestehende Handlung:

| früher | jetzt |
|---|---|
| Arbeiten, Zuschneiden | Schritt + Womit (Menge aus Inhalt, Rest bleibt) |
| Prüfen, Aussondern | Prüfpunkt + «Wenn nicht gut»; Schluss «gesperrt» |
| Bringen, Auswärts | Schritt mit «Wo» |
| Neues Stück, Eingang, Ausbauen | Start |
| Rechnung, Dokument | Start «Geld vorher», Schluss «Rechnung», Papiere, Prüfpunkt «Unterschrift» |
| Teilauftrag | eigener Auftrag «gehört zu»; der Schritt wartet auf sein Material |
| Zählen | Vorlage «Inventur»; ein Fach nachzählen = «Berichtigen» am Stück |

Einstieg: leere Vorlage mit drei Fragen (Was kommt herein? Welche Schritte? Wohin am Ende?), Vorschläge aus den Daten des
Betriebs («+ Schweissen» mit fertigen Prüfpunkten) und «Sag, wie es abläuft» (KI füllt dieselben Karten als markierten Entwurf; unsichere Werte
bleiben Lücken). Alle drei Wege schreiben **eine** Form.

### 5.2 Ausführung

- **Anlegen = Freigeben** des Auftrags (Entwurf im Browser), mit Vorlage-Fassung, Partei, Stücken, Terminen.
- Je Stück und Schritt entsteht eine Aufgabe für die Fähigkeit; «Nehmen» am Auftrag, ab dann läuft die Zeit darauf.
- **«‹Schritt› erledigen»**: Scan (ist Teil der Handlung; kam man über den Scan, beginnt die Erfassung bei diesem Stück),
  Prüfpunkte beantworten, Antwort = erledigt, 5 s «Rückgängig», danach «Berichtigen» bis zum Schluss.
- Zweite Person: dasselbe Verb, nur für die Prüfpunkte; das Stück wartet am nächsten Schritt.
- Nacharbeit: der Schritt kommt mit dem Befund zurück («Nacharbeit 1 von 2 an Ruedi»), danach wieder Prüfung.
- «Manchmal»: «nicht nötig – wer, warum»; bei wegfallenden Prüfpunkten zweite Person.
- Schluss: je Stück; Papiere nur für gute Stücke; Rechnung am Schluss nur über gute Stücke.
- Das **Protokoll** (Abschnitt am Auftrag und Lebenslauf am Stück) ist eine Ableitung aus dem Log: Befund mit Wert,
  Nacharbeit mit Namen, Wiederholprüfung, wer prüfte, womit (Prüfmittel), am Foto oder vor Ort – ISO 9001 8.7.

### 5.3 Tore (Code `TORE`, Oberfläche: Schloss mit Satz)

| T | Schlüssel | Satz in der Oberfläche | gelöst durch |
|---|---|---|---|
| T1 | `freigabe` | Eine Fassung mit Lücken oder ohne Grund lässt sich nicht freigeben. | Lücke füllen, Grund nennen |
| T2 | `geld` | Steht im Start Geld vorher, beginnt die Arbeit erst mit Zusage bzw. Anzahlung. | Zusage / Zahlung |
| T3 | `zweite` | Prüft eine zweite Person, wartet das Stück – nie prüft, wer es gemacht hat. | zweite Person bestätigt |
| T4 | `nacharbeit` | Nicht gut → nacharbeiten; nach dem letzten erlaubten Mal ist das Stück gesperrt. | Nacharbeit gut, sonst Sperre |
| T5 | `gesperrt` | Ein gesperrtes Stück geht nicht als geliefert hinaus und wird nicht als Lieferung verrechnet. | Schluss «gesperrt → bleibt/zurück» |
| T6 | `hinaus` | Hinaus und Papiere nur, wenn alle Prüfpunkte gut, geprüft, ohne Befund und mit gültigem Nachweis. | fehlende Prüfung/Papier |
| T7 | `rechnung` | Die Rechnung kommt am Schluss, nur über gute Stücke; Preis 0 nur mit Grund; Miete nur Inland, Frist > 0. | Schluss erreicht, Grund |
| T8 | `manchmal` | «Nicht nötig» braucht Namen und Grund; fallen Prüfpunkte weg, bestätigt eine zweite Person. | Grund + zweite Person |
| T9 | `fassung2` | Wer eine Prüfung ändert, braucht eine zweite Person – bis dahin gilt die alte Fassung. | zweite Person bestätigt |
| T10 | `fassung_scan` | Dieses Stück ist Fassung -2 und gesperrt (bzw. noch nicht gültig) – nimm -3 aus Fach A4. | anderes Stück scannen |
| T11 | `zahlungsdatei` | Eine Zahlungsdatei geht erst hinaus, wenn eine zweite Person sie freigibt. | zweite Person |
| T12 | `verlust` | Ein Verlust von Ware ab CHF 500 (verschrotten, Inventurdifferenz) bestätigt eine zweite Person. | zweite Person |
| T13 | `periode` | In einer abgeschlossenen Periode entsteht nichts mehr. | nächste offene Periode |

Jedes Tor ist in einer Konstante abschaltbar, damit der Wächter die **Gegenprobe** fährt (Tor aus → Test rot).

### 5.4 Abweichung

Abweichung = im Auftrag anders als die Fassung: Schritt dazu, Schritt weg, Prüfpunkt weg (zu zweit), «vor der Prüfung
gemacht», anderes Material, «auf Fassung -n bringen». Immer Grund und Name; berührt sie Geld → «verrechnen?». Eine
neue Vorlage-Fassung erscheint in laufenden Aufträgen als **vorgeschlagene** Abweichung; betrifft sie eine Prüfung, hält
der Schluss, bis entschieden ist. Getrennt davon: **Befund** (Prüfpunkt nicht gut) und ein gewöhnlicher Auftrag, der
gesperrte Stücke greift (mit Grund). «Abweichungsauftrag» gibt es nicht mehr.

### 5.5 Fassung und Freigabe

- **Ein Mechanismus** für Artikel und Vorlage; **zwei Tore**: der Auftrag friert die Vorlage-Fassung ein (R24), das Stück
  trägt seine Artikel-Fassung und der Scan prüft sie (R26).
- Ändern: tippen = Entwurf «-4», Vergleich zur Vorfassung (neu · weg · geändert), «Freigeben» mit «Warum?».
- Artikel: «austauschbar?» ohne Vorbelegung; «Ja» → «-4», Vorfassung «aufbrauchen bis …» oder «gesperrt»; «Nein» →
  neue Nummer, Zeile «ersetzt durch 100000456». Reifegrad Muster · Serie. Onshape-Abzug (STEP, Zeichnung) je Fassung
  als Dokument, nie löschbar; die Artikelnummer geht ans Teil in Onshape.
- **Etikett**: QR = Stücknummer · gross **«100000123-3»** · Name, bei Inhalt Los und Inhalt. Fach: «gültig -3»,
  darunter «-2 aufbrauchen bis 1.3.» oder rot «-2 gesperrt».
- Bestellung beim Lieferanten nennt «100000123-3 · Zeichnung C»; der Eingang bestätigt die Fassung, sonst Abweichung.
- Wer: Werkstattleiter gibt frei (bei INEXXIO Fähigkeit Konstruieren), Inhaber ist zweite Person, extern per Link
  erlaubt. Die **Aufsicht** über eine Fähigkeit mit Nachweis ist eine Angabe der Gesellschaft (bei INEXXIO:
  Schweissaufsicht nach ISO 14731 = der Inhaber); sie bestätigt Nachweise mit Frist (Beispiel: 6-Monats-Bestätigung
  nach ISO 9606), das System schlägt die Belege (erledigte Schritte dieser Fähigkeit) vor.

---

## 6 · Geld

### 6.1 Beleg

- Vereinbarung über Geld mit **einer Partei**, Richtung Einnahme ↔ Ausgabe, an **einem Auftrag oder einer eigenen
  Gesellschaft** (Miete, Versicherung, Software, Leasing – mit Kostenart). Mehrere Belege je Auftrag (je Partei/Richtung).
- Ein Abschnitt «Geld» an seinem Ort, kein eigener Datensatz; Stufen Offerte → Zusage → Rechnungen (+ Storno),
  abgeleitet. Positionen bis zur Zusage gerechnet, mit ihr festgeschrieben.
- Unsere Gesellschaft wählbar, vorgewählt wie heute; die Anschrift entscheidet Steuercode, Währung, Zoll.
- Bleibt aus dem heutigen Beleg: Vorschau → Freigeben, Papier als Dokument aus einer A4-Vorlage (AGB nur als Satz mit Link in der Offerte, Inhaber 20.12.2026), Mail mit Link
  auf `/dokument`, annehmen/unterschreiben/bezahlen, QR-Rechnung, Stripe, Mahnung 3 Stufen von Hand, «Rest
  ausgleichen», Proforma ins Ausland, Zollwert, Ausfuhrnachweis, Lieferantenrechnung mit Dokument und Abweichungsgrund.
- **Nummern (E-1, 3.1):** jedes Papier trägt seine Objektnummer, die Rechnung als Rechnungsnummer; anders als heute
  bekommt auch eine Rechnung über 0 im Inland ein Papier mit Nummer.

### 6.2 Rechnungsarten

| Art | Wann | MWST / Abschluss |
|---|---|---|
| Anzahlung | Start «+ Anzahlung x %» oder von Hand | Steuer mit Rechnung bzw. Zahlung; im Abschluss erhaltene Anzahlung (kein Ertrag) |
| Teil | von Hand am Beleg (Baufortschritt) | wie Anzahlung, mit Leistungszeitraum |
| Schluss | Schluss des Auftrags (auch die einzige Rechnung) | ganze Leistung je Satz minus Anzahlungen/Teile (R61) |
| Gutschrift | Storno ganz oder teilweise, je Position und Satz, mit Grund | nennt Original; Teilgutschrift ist ein Papier für die Vorsteuer des Kunden |

Storno nach bezahlter Anzahlung ist eine feste Handlung: Gutschrift der Anzahlung + Rechnung über Stornogebühr bzw.
erbrachte Teilleistung. Jede Rechnung nennt Leistungsdatum **oder Zeitraum** (von–bis).

### 6.3 MWST (effektive Methode)

Steuercodes mit Gültigkeit (Tabelle je Jahr): Inland 8.1 · 2.6 · 3.8 · Export (Ware) · Dienstleistung an Firma im
Ausland · nicht im Inland steuerbar · **Vermietung** · Einfuhr (Vorsteuer aus Veranlagungsverfügung) · Bezugsteuer ·
Eigenverbrauch (Geschenk > CHF 500 je Empfänger und Jahr) · Margenbesteuerung (von Hand) · ohne MWST (Lieferant) ·
**kein Entgelt** (echter Schadenersatz). Vereinbart ↔ vereinnahmt liefert das Journal beides. Gesperrt bzw. nur mit
Bestätigung: DDP ins Ausland, Montage im Ausland (Aufgabe «Auslands-MWST prüfen»), Miete ins Ausland.

### 6.4 Eigentum

Allein aus dem Beleg (R15): die Pflichtwahl «geht an die Partei · geht an uns» ohne Vorbelegung, eingefroren mit der
Zusage. Am Schluss liest das System sie (verkauft ↔ frei bei uns). Verbautes folgt dem Träger, ein Wechsel ergibt
«Verrechnen». Fremdes Eigentum im Haus (Kunden-LKW, gemietete Hebebühne) kommt über Start «vom Kunden/Lieferanten».

### 6.5 Lieferabo = Wiederholung

Vorlage z. B. «Lieferung ab Lager» (Rüsten · Liefern mit Unterschrift · Schluss zum Kunden, Rechnung am Schluss), am
Auftrag Zeilen «aus dem Lager / FIFO» oder «gleiche Stücke», Karte «Wiederholen» (Takt, ab, bis auf Widerruf).
- Die Zusage des **ersten** Auftrags trägt die Kette; je Periode nur die Rechnung (keine Offerte, keine AB).
- Fehlt Ware: der Nachfolger wartet; **Vorwarnung** als Aufgabe am Artikel, so früh wie die gelernte Liefer- oder
  Bauzeit es verlangt (Inhaber 22.12.2026, statt fest 14 Tage; `e15-wiederholung-miete.md`).
- Nach einem Halt nur die **älteste** verpasste Lieferung + Aufgabe (R74).
- **Lieferstopp** nur als Aufgabe ab 2. Mahnung (R75); Vorauszahlung (Frist 0) hält von selbst.
- Menge einmal weniger: Zeile «nicht nötig»; dauernd anders oder neuer Preis: «Kündigen zum» + neue Kette.
- Zahlen: Normalfall Rechnung je Lieferung; Vorauszahlung je Lieferung für unsichere Kunden; jährlich im Voraus nur
  ohne neuen Code; Anzahlung über eine Kette wird nicht gebaut.

### 6.6 Miete = der Auftrag ist der Mietvertrag

> **Geändert (Inhaber 22.12.2026, E15):** der Auftrag mit seiner Wiederholung **ist** der Mietvertrag. Es gibt keinen Artikel
> «Miete», kein Stück «Mietvertrag» und keine Vorlage «Mietperiode». Das Gerät geht zum Kunden und heisst «vermietet»,
> ein Tausch ist ein Auftrag mit «Gehört zu». Wo unten vom Mietvertrag als Stück oder Halter die Rede ist, gilt das;
> das Übrige (Mietkauf, Mahnung, Kündigung, nicht Gebautes) bleibt. Soll: `e15-wiederholung-miete.md`.

- Artikel «Miete <Gerät> (Monat)»; **je Vertrag ein Stück** (in der Oberfläche «Mietvertrag 100004711»). Das Mietgerät
  (Betriebsmittel) **liegt im Mietvertrag**, der Mietvertrag beim Kunden – Anzeige «vermietet an Keller seit 1.4.2027».
- Vorlage «Mietbeginn» (Gerät prüfen · Übergeben mit Unterschrift; Schluss: Gerät in den Mietvertrag, Mietvertrag zum
  Kunden, Papiere Mietvertrag + Übergabeprotokoll, Rechnung erste Monatsmiete); Wiederholung **monatlich** über den
  Mietvertrag, Vorlage «Mietperiode» ohne Schritte, Rechnung im Voraus mit Zeitraum, Frist > 0.
- Das Gerät steckt in keinem Auftrag: Service, Tausch («Ersatz in den Mietvertrag, defekt gesperrt in die Halle»),
  Rückgabe (in den Mietpark) und **Mietkauf** sind gewöhnliche Aufträge. Kaufoption zum **Restwert nach Tabelle, ohne
  Anrechnung** der Miete; Lieferung 8.1 %, Beleg «geht an die Partei».
- Service inklusive = Frist am Gerät (Serviceprotokoll «gültig bis»), keine Rechnung; sie folgt dem Gerät.
- Nichtzahlung stoppt die Miete nie; ab 3. Mahnung Aufgabe «Gerät zurückholen?». Kündigung nur auf Monatsende,
  Aufgabe «Rückgabe vereinbaren» 14 Tage vorher. Schaden: Beleg mit Steuercode «kein Entgelt» bzw. vereinbarte Pauschale
  8.1 %. Nicht gebaut: Kaution, Indexklausel, Miete ins Ausland, Vertrag als eigener Datensatz (erst ab > 30 Verträgen).
- Am Kunden-Ort bietet «Bewegen» für ein Gerät unseres Eigentums zuerst seine offenen Mietverträge an.

### 6.7 Fristen nach Betriebsstunden

Prüfintervall am Artikel mit Vorbelegung **«12 Monate oder 500 h»** (bzw. km). Im Service-Schritt ein Prüfpunkt
«Zählerstand» (Zahl ohne Soll). Beim Abschluss schlägt das System «gültig bis» des Serviceprotokolls nach R55 vor; das
Gerät zeigt «Nächster Service: ca. 14. März 2027 (bei ~3'500 h, Stand 3'012 h am 2. Dez.)». Wer wartet, ist die
Wahl der Service-Vorlage: **eigene Wartung** (mit Zählerstand) oder **Händler** (nur Datum, Protokoll als Dokument).
Keine Anbindung an Steuerungen; ein Gerät mit stark schwankender Nutzung bekommt bei Bedarf eine monatliche Ablese-Vorlage.

### 6.8 Buchhaltung vorsehen (jetzt bauen: E0)

Leitsatz: **Die Buchhaltung ist eine Folge der Geldereignisse**, festgeschrieben (eine geänderte Regel ändert nie
frühere Buchungen). Jetzt im Neubau (≈ 1–2 Wochen): Geldereignis in fester Form (Arten: Rechnung · Anzahlung · Teil ·
Schluss · Gutschrift · Zahlung · Ausbuchung · Überzahlung · Verrechnung · Lieferantenrechnung · Einfuhr · Lohnlauf ·
Zahlungsdatei · Spesen) · Steuercode mit Gültigkeit · Journalnummer lückenlos je Gesellschaft · Belegdatum ≠
Buchungsperiode, Periodensperre · Kurs + Quelle (ESTV-Monatsmittel) + Stichtag · Einstand in CHF am Stück ·
Beleg an der Gesellschaft · Grund bei Preis 0, Zahler ≠ Partei (Sparte am Auftrag: weggelassen, Inhaber 19.12.2026 – später prüfen, ob es sie braucht (Auswertung evtl. per KI)) · Merkmal «aktiviert» der
Buchhaltung mit Anschaffungswert, -datum, Beleg · zwei Sätze der Gesellschaft mit Stichtag (**Herstellkostensatz** für Bestand, **Verrechnungssatz** für
Offerte/Regie) · Buchungsbelege nie löschbar · keine Kontonummer im Kern.
Später (Etappen E1–E6): Journal-Export + Belegpaket → Kontenplan/Kontierung/Saldenliste → MWST-Abrechnung → camt-Import
und Kreditoren-Zahlungslauf (QR der Lieferantenrechnung lesen, zu zweit) → Abschluss → Archiv-Export und
Verfahrensdokumentation. **Ein Jahr Parallelbetrieb mit einem Treuhänder** gehört zur Einführung. Master der Debitoren
ist das ERP.

### 6.9 Kosten und Stunden

Kosten eines Auftrags = Material × Einstand + Stunden × Satz + Fremdleistungen (Ausgabe-Belege am Auftrag);
«gehört zu» rechnet hoch. Stunden kommen nur aus der Zeiterfassung (R50), auswertbar je Person (R51). Ohne Preis:
«ohne Preis», nie 0. Lohn wird nie auf Aufträge gebucht.

---

## 7 · Oberfläche

### 7.1 «Ein Ort, ein Muster» (verbindlich)

1. Eine Handlung hat genau einen Ort: ihren Datensatz. Eine **Tür** öffnet nur und darf überall stehen.
2. Liste, Feed und «Jetzt» finden und öffnen; eine Zeile oder Karte ist ganz eine Tür, ohne Knopf.
3. Scannen in der Suche öffnet den Datensatz, an dem man mit dem Ding handelt: den laufenden Auftrag des Stücks,
   sonst das Stück; beim Erledigen ist der Scan Teil der Handlung.
4. Jeder Datensatz gleich gebaut (7.3), **höchstens ein Hauptknopf, rot**, Verb + Sache; alles andere im ⋯ des Kopfs
   oder im Abschnitt, den es betrifft (Antworten, Kommen/Gehen, Verteilen).
5. Ein Etikett zeigt und handelt nie.
6. Was keinen eigenen Datensatz hat, ist ein Abschnitt (Geld am Auftrag bzw. an der Gesellschaft).
7. Suche findet, «+» legt an (Auftrag, Person, Vorlage, Artikel, Verkauf ab Lager) und spricht (Gespräch).
8. Zeigen darf man vieles, ändern nur an einem Ort; der Wächter zählt Knöpfe, nicht Anzeigen.
9. Eine Maske für alle; was jemand sieht, folgt aus Rolle und Fähigkeit (kein Umschalter).
10. Ausnahmen laut, Normales still: Frist, Belegung, Befund, Schloss nur, wenn sie zutreffen.

### 7.2 Startseite «Jetzt»

Eine Liste mit Gewicht: zuoberst **meine** Aufgabe als grosse Karte (Titel, wo, Zustand: frei · Zeit läuft «seit
07:12» · wartet · KI vorbereitet), darunter «Danach» (3 Zeilen; rot meins, grau nehmbar), «Läuft» (meine Aufträge mit
Mini-Linie n/m). Der Inhaber sieht zusätzlich eine Zeile Türen («CHF 54'000 offen · 2 Termine knapp · 1 Fassung
wartet»). Leer: «Nichts für dich gerade». Alles öffnet nur.

### 7.3 Datensatz-Aufbau (Auftrag, Stück, Artikel, Vorlage, Person, Firma, Dokument)

1. **Kopf**: Symbol, Titel (bei Fassung «100000245 · Konsole K-200 · Fassung 3»), Türen in der Unterzeile, ⋯.
2. **Zustandsbild**: am Auftrag die Linie Start · Schritte · Schluss mit Punkten je Stück; am Stück Zustand · Ort ·
   gehört · «nach 100000123-3».
3. **≤ 4 Zahlen** (Auftrag: Stücke gut/gesperrt, Geld offen, Tage bis Termin, Abweichungen).
4. **Etiketten** nur für Ausnahmen, **Schloss** mit Satz und wer löst.
5. **Ein Hauptknopf** oder die Zeile «M. Brunner ist dran» / «wartet auf Zusage».
6. **Abschnitte** (Desktop mit Sprungleiste, Handy aufklappbar): Ablauf/Protokoll · Stücke · Geld · Zeit · Verlauf ·
   Dokumente · Stammdaten. Kosten, Marge, Stunden nur mit Recht.

Kopf auf 390 × 844 ohne Scrollen; ein Wächter zählt.

### 7.4 Bedienung in der Halle

Hallen-Tablet oder Handy, ganzes Gerät: Name des Handelnden gross (Anmeldung je Vorgang), Schritt, Stück «●○○ 1 von
3», «2. Mal», erste Zeile der Beschreibung, Antwortfläche (Ziffernblock 72 px mit Gut-Zone, Ja/Nein 96 px, Foto öffnet
sofort), Ziele ≥ 64 px. Antwort = erledigt, 5 s «Rückgängig». ⋯ «Anders gemacht» (Satz + Foto), «nicht gut» → Befund
(Foto + Satz, Mikrofon). Unsichtbar: Regeln, Fassung, Nummern. Kommen/Gehen bleibt der Wisch an der eigenen Person.
Ohne Netz: Papier, später nachtragen mit Grund.

### 7.5 Wörter an EINER Stelle (Wörterbuch)

Alle Wörter der Oberfläche stehen in **einer** Quelle der Fachschicht (`domain/words`) und werden nach `lib/vocab.ts`
generiert (wie heute Status-Katalog und Vokabular); die Oberfläche tippt gegen die Schlüssel, ein Wächter (R83) prüft
verbotene Wörter.

| Sache | Wort in der Oberfläche | Code-Schlüssel | nie |
|---|---|---|---|
| Fassung | «Fassung 3», «100000245-3» | `version` | «F3», «Revision», «Version» |
| Schritt erledigen | «‹Schritt› erledigen» | `steps.done` | Erfassen, Scannen, Befund erfassen, Gegenprüfen, Bestätigen |
| Stück, Inhalt, Los | Stück · Inhalt · Los (Feld «Los / Charge-Nr.») | `piece` · `content` · `lot` | Instanz, Einzelinstanz, Gebinde, Charge |
| gesperrt | sperren · gesperrt | `blocked` | aussortiert, aussondern |
| Abweichung / Befund | Abweichung · Befund | `deviation` · `finding` | Abweichungsauftrag, Nichtkonformität |
| zweite Person | «prüft: jemand anderes» | `checker=other` | Vier-Augen, ⛨, Absicherung, Pflicht |
| Tor | Schloss mit Satz | `TORE` | Tor |
| Fähigkeit | «Wer kann das?» | `skill` | Kompetenz, Prüfer, Modul |
| Mietstück | Mietvertrag | (gewöhnliches `piece`) | Mietstück |
| Betriebsmittel | Betriebsmittel («wir nutzen oder vermieten es selbst – nie verkauft, nie verbraucht») | `asset` | Anlagegut, Anlage, Hilfsmittel |
| Rückverfolgung | Rückverfolgung: einzeln · Los · ohne | `trace` | Nachweisstufe |
| sicherheitsrelevant | sicherheitsrelevant | `safety` | tragend |
| Rechnungsnummer | «Rechnung 100004711» (Objektnummer des Papiers), darunter «Auftrag 100000245» | Objektnummer des Dokuments | Belegnummer, Journalnummer auf dem Papier |
| Termin | «nicht vor», «am», «fertig bis» | `date` (Ort) | ab \| bis am Auftrag |
| Geld | Abschnitt «Geld» | `voucher` | Zahlung als Datensatz, Modul «Zahlung» |

---

## 8 · Was gegenüber heute entfällt

| heute (CLAUDE.md) | im Neubau |
|---|---|
| Instanz als Gruppe, Einzelinstanz mit Suffix-Nummer, `kind = einzeln \| batch` | jedes Stück ein Ding; Inhalt und Los am Stück |
| Fünf Modultypen (Datenerfassung, Aussondern, Verbrauch, Bewegen, Zahlung), `MODULES`, `module_type` | ein Schritt; Start, Schluss; Beleg als Spur daneben |
| Stichprobe als Anteil je Modul (`sampling`) | jeder Prüfpunkt für jedes Stück; Messungen an einem Stück mit Inhalt (offen, Teil 10) |
| Gespeicherte Stück-Status Freigegeben · Im Prozess · Verbaut · Verkauft | Ableitung; gespeichert nur gesperrt, verschrottet |
| Auftragsstatus «Abgebrochen», Abweichungsauftrag | Ausgang abgeleitet; Abweichung im Auftrag, Befund |
| «Änderung = neuer Artikel» als einziger Weg, `replaced_by` als Kaskade | Fassung; neue Nummer nur bei «nicht austauschbar» |
| eingefrorene Modul-Kopie je Auftrag | Verweis auf die unveränderliche Fassung + Abweichungen |
| Datum am Auftrag «ab \| bis, nie beide» | ein Termin an Start, Schritt oder Schluss |
| acht Kompetenzen (Kommunizieren, Verrechnen, Bewegen, Prüfen …) | Fähigkeiten als Daten des Betriebs (sieben als Startdaten, änderbar); Recht ≠ Fähigkeit |
| Anleitung (`guide`) und Hilfsmittel (`aids`) als eigene Listen | «Was» (Beschreibung) und «Womit» |
| «Eine Rechnung je Modul», «Rechnung zurücknehmen» gibt es nicht | mehrere Rechnungen je Beleg mit Art; Teilgutschrift |
| Belegnummer `<Auftrag>-<n>` | Rechnungsnummer = Objektnummer des Rechnungspapiers; Journalnummer je Gesellschaft im Hintergrund |
| Inland-Rechnung über 0 ohne Papier und Nummer | Papier mit Nummer, 1:1 mit dem Geldereignis |
| MWST-Sätze als Konstanten (`VAT_RATES`), Proforma-Sonderwege bleiben | Steuercodes mit Gültigkeit |
| Stille Zusage mit Offerte und AB je Periode (`loop.agreed`) | Zusage des ersten Auftrags trägt, Rechnung am Schluss |
| Wiederholung holt alle verpassten Perioden nach | nur die älteste + Aufgabe (Miete: alle) |
| «Frei» = Status Freigegeben (`consumption._free`) | unser Eigentum + Halter-Kette bei uns (R14) |
| «Nehmen» an der obersten Aufgabe im Feed | «Nehmen» am Datensatz |
| Zahlung als eigener Kopf/Datensatz | Abschnitt «Geld» |
| Rot für «zu tun» und mehrere gefüllte Knöpfe | ein roter Hauptknopf; «zu tun» als Zeichen bleibt |
| — aus Fassung 8 — 13 Werkstattwörter, 5 Familien, Weichen («nur wenn», Startfragen, Gabelung, «gleichzeitig», «nochmal ab X»), Absicherung ⛨ frei/Pflicht/zu zweit, drei feste Vier-Augen-Regeln, Teilauftrag/«erst wenn»/Projekt, Kalender-Auslöser, Offline-Puffer, «Prüfer» als Fähigkeit, Vorlage-Art | gestrichen |

---

## 9 · Abdeckung

Bewertung: **✓** trägt ohne Zusatz · **R** mit Regel/Angabe aus diesem Zielbild · **H** geht nur von Hand bzw. mit
Disziplin · **L** Lücke, nicht im Neubau · **A** gehört nicht ins ERP.

### 9.1 Die 105 Fälle (`docs/history/neubau/runden/r9-faelle.md`)

| # | Fall | im Modell Fassung 9 | B |
|---|---|---|---|
| 1 | Anfrage Heukran mit Optionen | Mail → KI-Vorschlag → Auftrag nach Vorlage HK; Optionen als Zeilen bzw. «manchmal»-Schritte; Offerte per Link | ✓ |
| 2 | Einzelanfertigung ohne Artikel | Offerte mit Leistungsbeschreibung; Artikel-Fassung «-1» (Serie – ein Muster wird nie verkauft, R27) erst vor «entstehen neu» | R |
| 3 | Offerte ohne Antwort / abgelehnt | Gültigkeit = Frist am Offerten-Dokument → Aufgabe; Ablehnung → Ausgang gescheitert | ✓ |
| 4 | Nachtrag Funk mitten im Bau | Abweichung «Schritt dazu» + «verrechnen?» → Nachtrag per Link | ✓ |
| 5 | Kundenrabatt, Preisliste | Preis am Beleg von Hand | H |
| 6 | Storno nach Anzahlung | feste Handlung: Gutschrift Anzahlung + Rechnung Stornogebühr | R |
| 7 | Offerte EUR nach DE | Anschrift entscheidet; Kurs eingefroren | ✓ |
| 8 | Inzahlungnahme Altkran | zwei Belege, Zahlungsart «Verrechnung mit Beleg»; der Ankauf ohne MWST (von privat) bringt die **fiktive Vorsteuer** 8.1/108.1 vom Preis (MWSTG Art. 28a), der Verkauf ist gewöhnlich steuerbar – keine Margenbesteuerung (nur Sammlerstücke), nicht für Alteisen; gebaut beim ersten Fall | H |
| 9 | Material bestellen | Einkaufsauftrag «gehört zu», Start vom Lieferanten; Schritt wartet auf Material | ✓ |
| 10 | Drei Lieferanten-Offerten | Dokumente am Einkaufsauftrag, nur die gewählte wird Beleg | ✓ |
| 11 | Teillieferung | Eingang je Lieferung; offen = bestellt − eingegangen (Ableitung) | R |
| 12 | Falscher Artikel geliefert | Eingangs-Prüfpunkt nicht gut → gesperrt → Rücksendung, Gutschrift | ✓ |
| 13 | Überlieferung | Befund am Eingang; Mensch: behalten (Beleg nachtragen) oder zurück | R |
| 14 | Lieferverzug | Termin «fertig bis» am Einkaufsauftrag → Aufgabe | ✓ |
| 15 | Streckengeschäft | Einkauf mit Schluss «zum Kunden», Prüfpunkt Unterschrift Kunde | R |
| 16 | Abrufvertrag | Rahmenmenge fehlt; Dokument + Einzelbestellungen | H |
| 17 | Lieferantenrechnung weicht ab | Grund Pflicht, Nachweis bleibt | ✓ |
| 18 | Umlagern | «Bewegen» am Stück mit Ziel-Scan (Tatsache), kein Auftrag | ✓ |
| 19 | Mindestbestand | Angabe am Artikel → Aufgabe «Nachschub», KI bereitet Einkauf vor | R |
| 20 | Jahresinventur | Vorlage «Inventur», Prüfpunkt Zahl mit Soll = Bestand, Differenz ab CHF 500 zu zweit | R |
| 21 | Zwei Lose in einer Kiste | Scan zeigt das Los; Rest ist Lagerdisziplin | H |
| 22 | Stück ohne Etikett gefunden | Start «gefunden» mit Grund, neues Etikett | R |
| 23 | Haltbarkeit Öl, O-Ringe | «gültig bis» am Zeugnis des Loses; FIFO nimmt das Älteste | R |
| 24 | Falsch gescannt, später bemerkt | «Berichtigen» mit Grund; Ort und «steckt in» folgen | R |
| 25 | Diebstahl | verschrotten mit Grund, ab CHF 500 zu zweit; Anzeige als Dokument | ✓ |
| 26 | Eigenes Werkzeug im Bestand | Merkmal Betriebsmittel → nie Lager | ✓ |
| 27 | Serie 50 Konsolen, Verzinker | Vorlage K-200, Schritt «Verzinken» Wo: auswärts | ✓ |
| 28 | Zuschnitt aus Stange | Womit 0.6 m aus Inhalt, Rest bleibt | ✓ |
| 29 | Naht nicht gut | nacharbeiten ≤ 2×, dann gesperrt | ✓ |
| 30 | 200 Laschen, Stichprobe | Stück mit Inhalt; Messungen am Stück, nicht gut → gesperrt, Gutes abteilen | R (Detail offen) |
| 31 | Zeichnung ändert in Fertigung | neue Fassung; Stücke behalten ihre; Vorschlag «auf -4 bringen» | ✓ |
| 32 | Abkantpresse fällt aus | Betriebsmittel gesperrt; Woche zeigt belegende Schritte und «ohne Termin» | ✓ |
| 33 | Wer arbeitet nächste Woche woran | Woche aus Terminen und Aufgaben | ✓ |
| 34 | Nachkalkulation Stunden | Zeit auf genommener Aufgabe + Material × Einstand | ✓ |
| 35 | Schweisser ohne gültiges Zeugnis | Aufgabe nicht angeboten; trotzdem → Befund, Schluss hält | ✓ |
| 36 | Auswärts lackieren, kommt nicht | Termin am Schritt → Aufgabe | ✓ |
| 37 | Heukran montieren, 2 Monteure | Wo: beim Kunden, mehrere Fähigkeiten an einem Schritt, Woche, Stunden | ✓ |
| 38 | Material im Baumarkt gekauft | Spesenquittung mit Referenz auf den Auftrag → Kosten; Material «ohne Nachweis» nachgetragen | R |
| 39 | Abnahme mit Mängelliste | Prüfpunkte nicht gut → Nacharbeit; Schlussrechnung erst am Schluss | R |
| 40 | Kein Netz auf der Alp | Papier, Nachtrag mit Grund (Entscheid F4) | H |
| 41 | Autokran für Montage mieten | Einkauf (Ausgabe-Beleg), Termin belegt | ✓ |
| 42 | Zylinder reparieren | Vorlage Service (Befund, Kostenvoranschlag, Dichtungen, zweite Person) | ✓ |
| 43 | «Bis CHF 800 ohne Rückfrage» | Limit als Text in der Beschreibung; Mensch entscheidet am Prüfpunkt «Kunde sagt zu» | H |
| 44 | Wartungsvertrag Jahrespauschale | Wiederholung jährlich mit Geld | ✓ |
| 45 | Kranprüfung beim Kunden ohne Vertrag | Frist am Prüfprotokoll des Krans → Aufgabe; KI bereitet Offerte und Termin vor | ✓ |
| 46 | Teile im Servicewagen | Ort = Fahrzeug (Stück) | ✓ |
| 47 | Teil ohne Scan verbaut | Nachtrag mit Grund, «ohne Scan» sichtbar | R |
| 48 | Kran nach 8 Jahren zurück | Start «vom Kunden», ganze Akte | ✓ |
| 49 | Fremdgerät zur Reparatur | Artikel «Fremdgerät» (Rückverfolgung ohne), Prüfpunkt Text Seriennummer | R |
| 50 | Reklamation in Garantie | Garantie bis = Lieferung bzw. Abnahme + Dauer am Artikel (korrigiert 21.12.2026, vorher «Verkauf»); daneben gilt immer die gesetzliche Gewährleistung (`domain/warranty`); Rechnung Preis 0, Grund «Garantie» nur innerhalb einer der beiden Fristen, sonst «Kulanz» | R |
| 51 | Kulanz halbe Kosten | Teilbetrag mit Grund | ✓ |
| 52 | Bedienfehler | Befund → Leistungszeile (Pauschale aus der Vorlage des Betriebs) | ✓ |
| 53 | Hubwerk Garantie beim Lieferanten | Start «aus einem Stück», Rücksendung, Gutschrift; Herkunft nennt Bestellung | ✓ |
| 54 | Rücktritt vom Kauf | Gutschrift ganz, Retoure «geht an uns» | ✓ |
| 55 | Abweichungsmeldung intern | Befund bzw. Auftrag nach Vorlage «Nichtkonformität» mit Grund | ✓ |
| 56 | Massnahme, Wirksamkeit nach 3 Mt | Auftrag ohne Stück, Termin «nicht vor» am Schritt | ✓ |
| 57 | Prüfmittel kalibrieren | Frist am Kalibrierschein → «Starten» | ✓ |
| 58 | Prüfmittel ausser Toleranz | rückwärts alle Antworten «womit = 100000077» seit letzter Kalibrierung | ✓ |
| 59 | EN 1090 / ISO 3834 läuft ab | Zertifikat an der Gesellschaft mit «gültig bis» | ✓ |
| 60 | Internes Audit jährlich | Dokument an der Gesellschaft mit «gültig bis» → «Starten» | ✓ |
| 61 | Fehlerkosten im Jahr | Kosten der Aufträge mit Grund «Nichtkonformität/Garantie» | ✓ |
| 62 | Lieferwagen MFK | Frist am Prüfbericht des Fahrzeugs (Betriebsmittel) | ✓ |
| 63 | Kompressor alle 500 h | Zählerstand beim Service, «12 Monate oder 500 h» | ✓ |
| 64 | Stapler + Fahrausweis | Jahresprüfung als Frist ✓; Fahrausweis nur als Dokument an der Person, ohne Prüfung am Schritt | H |
| 65 | Presse extern reparieren | Auftrag, Schritt auswärts, Eigentum uns | ✓ |
| 66 | Bohrmaschine an Mitarbeiter | «Bewegen» zur Person; Austritt → Aufgabe Rückgabe | ✓ |
| 67 | Werkzeug verloren | verschrotten mit Grund (ab CHF 500 zu zweit) | ✓ |
| 68 | Ersatzgerät während Reparatur | Bewegen zum Kunden mit Termin, Zeile Tage × Tarif; bleibt nie Bestand (R14) | R |
| 69 | Hebebühne beim Vermieter gemietet | Start «vom Lieferanten», Eigentum Vermieter; Ausgabe-Beleg; Rückgabe-Auftrag | R |
| 70 | Einarbeitung neuer Monteur | Vorlage ohne Stück an der Person; Fähigkeit setzt der Admin danach | R |
| 71 | ISO 9606 mit 6-Monats-Bestätigung | zwei Dokumente mit «gültig bis»; System schlägt Belege vor; Schweissaufsicht bestätigt | ✓ |
| 72 | Sicherheitsunterweisung, PSA | Vorlage ohne Stück mit Unterschrift; PSA zur Person bewegen | ✓ |
| 73 | Betriebsunfall | Lohn (Suva-Meldung) + Befund/Massnahme | ✓ |
| 74 | Monteur kündigt im Auftrag | Aufgaben folgen der Fähigkeit; letzte Person einer Fähigkeit «!» | R |
| 75 | Ferienantrag und Bewilligung | nicht im Neubau (Zeiterfassung) | L |
| 76 | Pikett, Zuschlag | Lohn kennt keine Pikettzulage | L |
| 77 | Anzahlung 30 % + Schluss | Rechnungsarten, R61 | ✓ |
| 78 | Teilrechnungen nach Baufortschritt | Teilrechnung von Hand am Beleg | ✓ |
| 79 | Skonto 2 % 10 Tage | Kondition auf dem Papier; «Rest ausgleichen» mindert je Satz | R |
| 80 | Mahnung bis Betreibung | 3 Stufen; Zahlungsbefehl als Dokument; Betreibung beim Amt | A |
| 81 | Kunde in Konkurs | Ausbuchung mit Grund | ✓ |
| 82 | EUR auf CHF-Rechnung | gutgeschriebener CHF-Betrag; Kursdifferenz in der Buchhaltung (später) | R |
| 83 | Schalterkasse, Kassensturz | Bar-Zahlungen sind Geldereignisse; Kassenbuch erst mit der Buchhaltung | L |
| 84 | Versicherung + Selbstbehalt | eine Rechnung an den Kunden, Zahlung «durch Versicherung X» (Zahler ≠ Partei) | ✓ |
| 85 | MWST-Abrechnung, Abschluss, Lagerwert | Geldereignisse, Steuercodes, Einstand jetzt; Abrechnung und Abschluss in Etappen E2–E5 | L (vorgesehen) |
| 86 | Import Hubwerk, Einfuhrsteuer | Ausgabe-Beleg + Geldereignis «Einfuhr» (Veranlagungsverfügung, Zoll/Fracht in den Einstand) | R |
| 87 | Abnahme Strassenverkehrsamt | Schritt auswärts mit Prüfpunkten, Dokumente | ✓ |
| 88 | Ursprungserklärung | Lieferantenerklärungen als Dokumente am Artikel; Text von Hand | H |
| 89 | Gesamtanlage + Subunternehmer | Aufträge «gehört zu»; Sub als Schritt auswärts mit Prüfpunkt «fertig?» | ✓ |
| 90 | Terminplan mit Abhängigkeiten | Gantt extern | A |
| 91 | Neuer Krantyp, Prototyp | Muster-Fassungen, Onshape-Abzug je Fassung, Serien-Fassung löst ab | ✓ |
| 92 | Stückliste je Variante | Material beim Scannen gewählt; keine automatische Variante | H |
| 93 | Mietkran 2 Wochen, nächste reserviert | Leihe mit Termin, Belegung warnt bei Doppel; Zeile Tage × Tarif | R |
| 94 | Mietgerät beschädigt zurück | Rückgabe-Prüfpunkt → Befund → Beleg Schadenersatz («kein Entgelt») | ✓ |
| 95 | Occasion ankaufen, weiterverkaufen | Start vom Kunden + Ausgabe-Beleg; Margenbesteuerung von Hand | H |
| 96 | Schrauben und Öl am Schalter | «+» → «Verkauf ab Lager» (feste Vorlage in einem Zug); Laufkundschaft über Sammelperson | R (teilweise) |
| 97 | Notfall 22 Uhr | Vorlage «Notfall»; Papier, morgen nachtragen | R |
| 98 | Kundenmaterial im Produkt | Verbaut → Eigentum des Trägers → Aufgabe «Verrechnen» | ✓ |
| 99 | Rest Kundenmaterial zurück | Auftrag, Schluss zum Kunden | ✓ |
| 100 | Ersatzteillager beim Grosskunden | Ort Kunde, Eigentum uns; Inventur dort → Verbrauch → Beleg | R |
| 101 | Lieferant ruft Los zurück | «Wo steckt es?» aus dem Los, Rest sperren | ✓ |
| 102 | Eigene Krane zurückrufen | Suche «nach 100000245 Fassung ≤ -3», Vorlage Rückruf, Rundschreiben | ✓ |
| 103 | Kunden-LKW in der Halle beschädigt | Befund/Auftrag mit Fotos, Mail an Haftpflicht | ✓ |
| 104 | Brand, Liste für die Versicherung | Liste aus Stücken × Einstand ✓; Massen-Verschrotten als Handlung nötig | R |
| 105 | Datenbank zurückspielen | Betriebsthema | L |

Zählung: **✓ 60 · R 28 · H 10 · L 5 · A 2** (Fassung 8: 43 ✓ · 35 R · 23 L · 4 A).

### 9.2 Abo, Miete, Betriebsstunden (`docs/history/neubau/runden/r13-abo.md`, `r13-betriebsstunden.md`)

| Fall | im Modell | B |
|---|---|---|
| Lieferabo quartalsweise anlegen | Auftrag + Wiederholung, Zusage einmal | ✓ |
| Lieferung je Periode | Takt legt an, Rechnung am Schluss, «Prüfen und freigeben» von Hand | ✓ |
| Ware fehlt / Vorwarnung | wartet; Aufgabe 14 Tage vorher | ✓ |
| Menge einmal weniger | Zeile «nicht nötig» mit Grund | ✓ |
| Menge oder Preis dauernd anders | «Kündigen zum» + neue Kette | H |
| Kündigung mit Frist | «Kündigen zum <Datum>» | ✓ |
| Verpasste Lieferungen | nur die älteste + Aufgabe | ✓ |
| Kunde zahlt nicht (Abo) | Aufgabe Lieferstopp ab 2. Mahnung | ✓ |
| Jährlich im Voraus | zwei Ketten, Lieferungen zu 0, Abgrenzung von Hand | H |
| Lose Liter aus dem Fass | nicht geplant | L |
| Mietbeginn | Vorlage «Mietbeginn», Gerät im Mietvertrag | ✓ |
| Monatsmiete | Wiederholung über den Mietvertrag, Zeitraum, Frist > 0 | ✓ |
| Service inklusive | Frist am Gerät, keine Rechnung | ✓ |
| Defekt, Tausch | Auftrag «Tausch», Miete läuft weiter | ✓ |
| Schaden durch Kunden | Befund → Beleg «kein Entgelt» | ✓ |
| Mieter zahlt nicht | Aufgabe «Gerät zurückholen?» ab 3. Mahnung | ✓ |
| Kündigung, Rückgabe | «Kündigen zum» Monatsende, Auftrag «Rückgabe» in den Mietpark | ✓ |
| Kauf am Ende | Auftrag «Mietkauf», Restwert ohne Anrechnung | ✓ |
| Miete ins Ausland, Kaution, Index | nicht gebaut | L |
| Kompressor, eigene Wartung | Zählerstand beim Service → «gültig bis» vorgeschlagen | ✓ |
| Stapler beim Händler | Service-Vorlage «Händler», nur Datum | ✓ |
| Nutzung schwankt stark | zusätzliche monatliche Ablese-Vorlage | H |

---

## 10 · Offene Punkte (6)

1. **Prüfen an einem Stück mit Inhalt** (200 Laschen): wie viele Messungen, wer wählt sie, wie wird Gutes abgeteilt –
   vor dem Bau des Prüfpunkts entscheiden (Fall 30).
2. **Fachstelle:** EN 1090 / ISO 3834 (Unabhängigkeit des Prüfers je Ausführungsklasse, Prüfung am Foto), MaschVO
   2023/1230 für Hebezeuge (Modul A?) und Aufbewahrung ab Inverkehrbringen, Sachkunde Kranprüfung (Suva/EKAS).
3. **Treuhänder wählen** für den Parallelbetrieb und die Abnahme (Kontierung, Form der Schlussrechnung, Bezugsteuer,
   Montage im Ausland, DDP, Steuercode «kein Entgelt»), bevor das erste Exportprojekt läuft.
4. **Schalter ohne Namen**: Laufkundschaft über eine Sammelperson je Gesellschaft – der Nachweis endet dort; ob das genügt.
5. **Später, bewusst nicht jetzt:** Wiederholung und Frist zu einer Mechanik vereinen; Mietvertrag als eigener
   Datensatz ab > 30 Verträgen; die Massen-Handlung (Brand, Rückruf) als eigene Handlung im ERP.
6. **Prüfweg der Nummern (E-1) vom Treuhänder bestätigen** – vor dem ersten Prod-Release mit Rechnungen: Vollständigkeit
   über Journal ↔ Registry statt über eine Rechnungsfolge, Sprünge in der Rechnungsnummer, ob die Journalnummer klein
   auf das Papier soll; festgehalten in der Verfahrensdokumentation. Bei einer eigenen EU-Gesellschaft dort bestätigen.

---

## 11 · Aufgelöste Widersprüche

| # | Widerspruch | Entscheid | Quelle |
|---|---|---|---|
| W1 | Artikel ändern: immer neue Nummer (Neigung Inhaber) ↔ Fassung (Runde) | Fassung; neue Nummer nur bei «nicht austauschbar» (Pflichtwahl ohne Vorbelegung) | r12-entscheide 10; r10-nummer |
| W2 | Fassung als «F3» ↔ Nummern ohne Buchstaben | «100000245-3», erste «-1» | r12-entscheide 10 |
| W3 | Strich in Einzelinstanz-Nummern und Belegnummern ↔ Strich = Fassung | Stück eigene Nummer; **Rechnungsnummer = Objektnummer des Rechnungspapiers**, jedes Papier seine eigene, Journalnummer lückenlos im Hintergrund (1:1); Strich nur für Fassung. *Früher (Auflösung CA): Rechnung trägt die Journalnummer, ab 1001.* | **Entscheid Inhaber E-1** (18.12.2026); r14-objektnummer; früher r12-entscheide 10 + r12-treuhand J4 |
| W4 | 13 Werkstattwörter in 5 Familien ↔ «chaotisch und wirr» | ein Grundelement Schritt, Start und Schluss | r12-entscheide 7a, 8; r13-experten A.1 |
| W5 | Absicherung frei/Pflicht/zu zweit ↔ Selbstprüfung offen | jeder Prüfpunkt Pflicht; «Wer prüft» je Schritt in der Vorlage | r12-entscheide 2; r13-experten A.2 |
| W6 | Zweite Person: nächster Schritt wartet ↔ nur Hinausgehen wartet | nächster Schritt wartet **je Stück**; trotzdem → Abweichung, Schluss hält | r13-experten B.1 |
| W7 | «Manchmal» nur ohne Prüfpunkte (r12) ↔ auch mit Prüfpunkten | erlaubt; wegfallende Prüfpunkte zu zweit; Büro und Person am Schritt | r13-experten B.2 |
| W8 | Kompetenzen (8, heute) ↔ Personenwörter inkl. «Prüfer» (r12) | sieben Tätigkeiten als Startdaten, frei zuordenbar, Liste änderbar – Daten des Betriebs (E-4) | r12-entscheide 9; r13-experten B.3 |
| W9 | Zähler-Fristen streichen (r13-experten V7) ↔ «wäre perfekt» | Ablesen beim Service, «12 Monate oder 500 h», Frist bleibt ein Datum | r12-entscheide 11; r13-betriebsstunden |
| W10 | Termin «ab \| bis» am Auftrag + «am» am Schritt ↔ Termin in der Vorlage (r12) | ein Termin an Start/Schritt/Schluss, gehört dem Auftrag | r13-experten V6 |
| W11 | Prüfpunkt «Soll ist Pflicht» (r13-bau) ↔ «ohne Soll = festhalten» | Soll optional; ohne Soll nie «nicht gut» (Zählerstand, Aufmass) | r13-experten A.2; r13-betriebsstunden |
| W12 | «Aussortiert» (r12) ↔ «gesperrt» | ein Wort: sperren / gesperrt | r13-experten V3 |
| W13 | Ausgang gewählt ↔ abgeleitet | abgeleitet | r13-experten V4 |
| W14 | «Abweichung» mit drei Bedeutungen | Abweichung · Befund; kein Abweichungsauftrag | r13-experten V5 |
| W15 | Ausbauen als Abweichung (r12) ↔ als Start | Start «aus einem Stück» | r13-experten A.1 |
| W16 | Teilauftrag/«erst wenn»/Projekt ↔ gerade Liste | eigener Auftrag «gehört zu», Schritt wartet auf Material | r13-experten V9 |
| W17 | Drei Tore (Fassung 8) ↔ Tor nur Code-Wort (V12) ↔ 9 Tor-Schlüssel (Prototyp) | Tor = Code-Wort, 13 Schlüssel (5.3) als Testliste, Oberfläche: Schloss mit Satz | r13-experten V12; r13-bau |
| W18 | Drei feste Vier-Augen-Regeln + ⛨ | ein Satz: Geld hinaus · Prüfung fällt weg/ändert · Verlust ≥ CHF 500 | r13-experten V11 |
| W19 | Gesperrte Stücke nie verrechnen (r13-bau) ↔ Befundpauschale für aussortierte (r12) | nie als Lieferung; die Arbeit daran ist eine gewöhnliche Leistungszeile (die Pauschale legt der Betrieb in seiner Vorlage an, früher «Befundpauschale» im Kern); «wie besehen» nur nach Aufheben der Sperre mit Grund | **Entscheid Inhaber E-2** (18.12.2026); r14-nummer-w19 Frage 2; früher Auflösung CA aus r13-bau + r12-prozess 5.2 |
| W20 | Schluss «zum Kunden (gehört dann ihm)» ↔ Eigentum aus dem Beleg | Schluss setzt nie Eigentum | r13-abo 2.3 |
| W21 | «Frei» = Status Freigegeben ↔ Mietgerät beim Kunden | unser Eigentum + Halter-Kette bei uns | r13-abo M1 |
| W22 | Beleg nur am Auftrag ↔ Kreditoren ohne Auftrag | Beleg an Auftrag **oder** Gesellschaft | r12-entscheide 8; r13-experten V10 |
| W23 | Versicherung = Beleg ohne Stücke (Fassung 8) ↔ Leistungsempfänger | eine Rechnung an den Kunden, Zahler ≠ Partei | r12-treuhand M11 |
| W24 | Buchhaltung extern (Fassung 8, Rat Treuhand) ↔ selbst bauen | selbst bauen, jetzt vorsehen (E0), Parallelbetrieb | r12-entscheide 8; r13-experten C |
| W25 | Saldosteuersatz offen | effektive Methode | r12-entscheide 9 |
| W26 | Ein Stundensatz (Fassung 8) ↔ Bilanz braucht Herstellkosten | zwei Sätze mit Stichtag | r12-treuhand A3 |
| W27 | Offline-Puffer in 2. Etappe (Empfehlung) ↔ kein Offline | kein Offline, Papier + Nachtrag | r10-entscheide F4 |
| W28 | Verpasste Perioden alle nachholen (heute) ↔ Stau bei Lieferware | nur die älteste + Aufgabe; Miete holt nach | r12-entscheide 12 |
| W29 | Lieferstopp selbsttätig (r13-abo L2) ↔ Mensch entscheidet | Aufgabe, nie selbsttätig | r12-entscheide 12 |
| W30 | Miete monatlich ↔ quartalsweise; Kauf mit/ohne Anrechnung | monatlich; Restwert ohne Anrechnung | r12-entscheide 12 |
| W31 | Wiederholung «später, zahlt heute Rechnungen» ↔ Prod hat 0 Aufträge | bleibt «später», aber wegen G3, nicht wegen Prod | r13-abo §0 |
| W32 | Rot nur für «zu tun» (r9-ux) ↔ ein roter Hauptknopf | ein roter Hauptknopf je Datensatz; rotes Zeichen «zu tun» bleibt | r12-entscheide 7b; r12-feed |
| W33 | Handlungen in Feed/Suche/«Jetzt» (Fassung 8 E3) ↔ «one source of interaction» | Handlung nur am Datensatz; Schnellverkauf im «+» | r12-entscheide 7b; r12-feed |
| W34 | Betriebsmittel (Fassung 8) ↔ Anlage (r13-abo) – zwei Wörter für ein Merkmal | ein Merkmal **Betriebsmittel** («wir nutzen oder vermieten es selbst – nie verkauft, nie verbraucht»); «aktiviert» (Anlagevermögen) ist ein eigenes Merkmal der Buchhaltung. *Früher (Auflösung CA): «Anlagegut».* | **Entscheid Inhaber E-3** (18.12.2026); r14-nummer-w19 Frage 3 |
| W35 | Vorlage als Teil der Artikel-Fassung (V13) | nein: eigenes Ding mit Fassung, Artikel zeigt darauf | r13-experten V13 |
| W36 | Wer gibt frei: «verantwortliche Person» ↔ Inhaber | Werkstattleiter gibt frei, Inhaber zweite Person, extern erlaubt | r10-entscheide F5 |
| W37 | Kernwörter auf INEXXIO/Werkstatt zugeschnitten (früher: Nachweisstufe, «tragend», Schweiss-Regel R47, R48 «wesentliche Veränderung» als Kernregel, Befundpauschale, feste Fähigkeiten) ↔ allgemeingültig | Kernwörter allgemein: Rückverfolgung, sicherheitsrelevant, R47 «Fähigkeit gilt nur mit gültigem Nachweis-Dokument», R48 als Prüfpunkt in der Vorlage, Leistungszeile; Fähigkeiten und Pauschalen sind Daten des Betriebs | **Entscheid Inhaber E-4** (18.12.2026); r12-entscheide 13; r14-nummer-w19 |
