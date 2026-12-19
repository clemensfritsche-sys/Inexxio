# R9 · Chefarchitekt gegen Red Team: Fassung 7.2 + Runde 8 auf dem Prüfstand

Stand 17.12.2026 · Konzept, Repo nur gelesen. **CA** = Chefarchitekt · **RT** = Red Team · **❓** = nur der Inhaber kann entscheiden.

## 0 · Kurz

- Seit Runde 6 ist das Modell **gewachsen, nicht schlanker geworden**. Wir zählen 7 Werkzeuge, 13 Wörter,
  8 Code-Typen und 8 Ort-Arten, dazu je drei Stufen für Vier-Augen und für die Selbstprüfung, vier Folgen
  an einer Weiche und drei verschiedene Schwellen fürs «Lernen».
- **Gemeinsames Urteil:** Der Kern trägt. Er braucht aber eine Aufräumrunde, keinen weiteren Ausbau. Mit
  sechs Zusammenlegungen sinkt das, was ein Vorlagenbauer lernen muss, von **≈ 57 auf ≈ 41** Begriffe. Die
  Regeln sinken von **≈ 34 auf 20**, die Code-Typen von **8 auf 5**.
- **Die wichtigste Einsicht der Runde** ist das **Tor**. Vier-Augen «vorher/nachher», Selbstprüfung, die
  Regel «gilt» und die Pflichtprüfung sind dieselbe Frage: Was muss erfüllt sein, bevor etwas
  Unumkehrbares geschieht? Ein Stück verlässt das Haus, ein Papier oder Geld geht hinaus, eine Fassung
  gilt. Daraus wird **ein** Prinzip «Absicherung».

---

## 1 · Widersprüche und offene Entscheide

| # | Widerspruch (Fundstelle) | Entscheid | Begründung |
|---|---|---|---|
| W1 | **Ein Beleg über zwei Schritte.** Offerte und Zusage stehen vorne, die Rechnung nach dem Ende (r8-erp 1). Heute gilt «ein Beleg je Modul». | **Der Beleg ist ein Ding am Auftrag, je Partei einer. Schritte «Rechnung» sind Halte an diesem Beleg** (Offerte · Zusage · Anzahlung · Schlussrechnung). Mehrere Rechnungen je Beleg. | Sonst brauchen Akonto und Schluss zwei Belege, die sich kennen müssen – eine zweite Wahrheit. |
| W2 | **⛨ lockern: vorher oder nachher?** Die Tabelle im Zielbild sagt «nachher», die Regel 3 meint «vorher». | **Vorher.** Die Freigabe einer Fassung *ist* ein Tor. | «Nachher» liesse 7 Tage Aufträge auf einer ungeprüften Lockerung starten. Eine Fassung ist nie eilig. |
| W3 | **Was gilt als «lockern»?** 300 bar ist strenger, 2.5 bar Abfall lockerer (r8-erp 4). | **Jede Änderung an einem ⛨-Schritt braucht eine zweite Person**, auch eine Verschärfung. ❓ (Frage 3) | Eine Regel «was ist lockerer?» müsste jede Eigenschaft einordnen und wäre nie vollständig. Verschärfungen sind selten. |
| W4 | **Laufende Aufträge nach einer ⛨-Änderung.** Regel 4 sagt «müssen übernehmen», die Tour sagt «bleiben auf Fassung 3». | **Ein Auftrag behält seine Fassung immer.** Eine Korrektur erreicht ihn nur als **Abweichung, die das System je laufendem Auftrag vorschlägt** («Schritt X wie in Fassung 4»). Bei ⛨ ist das eine Aufgabe, die **am nächsten Tor hält**, bis sie entschieden ist. ❓ (Frage 2) | Ein Wechsel mitten im Lauf wäre ein zweiter Mechanismus; die Abweichung gibt es schon. |
| W5 | **Jedes Stück mit Nummer und Etikett.** Heute hat die Einzelinstanz weder Objektnummer noch Etikett (r8-erp 9). | **Jedes Stück bekommt eine 9-stellige Nummer. Ein Etikett bekommt, was gescannt wird** (einzeln, Gebinde). Die alte Form `<Instanz>-<Suffix>` bleibt als Name lesbar. | Eine Nummer kostet eine Zeile; ohne sie braucht der Nachweis eine zweite Adressform. Modelländerung – gehört in den Umbauplan. |
| W6 | **Los = Stück mit Inhalt** (Prototyp, r8-nachweis) gegenüber **«Instanz → Los, nur der Name»** (#einfach). | **#einfach ist falsch und wird korrigiert.** Die Instanz als Gruppe entfällt. Ein Gebinde ist ein Stück mit Inhalt, ein Einzelteil ein Stück mit Inhalt 1. `batch` plus `content` werden ein Weg. | Heute zwei Wege für dieselbe Schachtel – nach Leitbild ein Bug. Der Status einer Mutter war schon heute Fiktion. |
| W7 | **7 Werkzeuge, 13 Wörter, 8 Code-Typen** – drei Zahlen für eine Sache. | **Zwei Ebenen statt drei: 13 Wörter in 5 Familien, und eine Familie ist ein Code-Typ** (Bewegen · Prüfen · Papier · Rechnung · Teilauftrag). Die Ebene «7 Werkzeuge» entfällt. | Die Werkzeuge waren eine Zwischenebene, die weder Halle noch Code braucht. |
| W8 | **Sperre** als eigener Code-Typ «aussondern» (r8: «Sperren ist kein move»). | **Die Sperre ist eine Tatsache** (Grund, wer), kein Ort und kein Typ. «Aussondern» ist das Werkstattwort für Prüfen mit festem Urteil: *gesperrt* bleibt, wo es ist; *verschrottet* ist die Folge «→ Verlust». | Damit braucht es keinen achten Typ. «Rest sperren» im Rückruf ist dieselbe Tatsache; Greifen hebt sie auf (wie heute). |
| W9 | **Selbst gefertigte Lose mit Stichprobe** (200 Laschen) – offen. | **Regel: Was eigene Wege gehen kann, ist ein Stück. Was zusammen läuft, ist ein Gebinde.** Prüfen an einem Gebinde heisst *n Messungen an einem Ding*; die Stichprobe ist die Zahl der Messungen. «Nicht bestanden» sperrt das Gebinde, Aussortieren heisst Abteilen (Gutes → neues Gebinde). ❓ (Frage 5) | Fällt die Instanz weg, ist die Messung am Gebinde der einzige ehrliche Ort. Konsolen mit Schlagzahl sind 50 Stücke. |
| W10 | **Abweichung mit Preisfolge** («Kolbenstange polieren», 0.– oder Nachtrag?). | **Geld ändert nur der Beleg.** Beim Einfügen fragt das System «verrechnen?». *Nein* steht als «Kulanz» sichtbar am Beleg, *Ja* wird ein Nachtrag an die Partei (Fall A). ❓ (Frage 1) | Eine Abweichung, die still den Preis ändert, ist eine zweite Stelle für Geld. |
| W11 | **Bringen: «Eigentum ändert es nie»** (Werkzeugkachel) gegenüber **R1 «mit Rechtsgrund und Besitz (Bringen an Partei)»**. | **Eigentum ist eine Ableitung aus Rechtsgrund (Beleg) und Besitz.** Bringen liefert den Besitz, nie den Rechtsgrund. Die Kachel wird «ändert es nie allein». | So rechnet der Code heute (`voucher.sold_units`). |
| W12 | **Verbindung ändert Eigentum still** (r7 §5.1): Unser Material im Kundenfahrzeug, ohne Folge für das Geld. | **Wechselt durch Verbauen der Eigentümer, entsteht die Aufgabe «Verrechnen»** (abgeleitet, keine Automatik). | Sonst geht Material ohne Rechnung hinaus. |
| W13 | **Teilmenge eines Einzelteils** verbaut es ohne Identität (r7 §5.2). | **Menge = Inhalt heisst ganz.** Ein Einzelteil (Inhalt 1) ist damit nie eine Teilmenge. | Der versteckte Modus `menge is None` verschwindet. |
| W14 | **Nacharbeit (c) neben «zurück zu X» (a)**: zwei ähnliche Folgen mit getrennter Zählung. | **Eine Folge «nacharbeiten»:** *Was?* ist entweder ein neuer Schritt («Naht nachschweissen») oder «nochmals ab X». Danach kommt dieselbe Prüfung, höchstens n-mal, dann gesperrt plus Aufgabe. | Eine Zählung, eine Grenze; Verzinker und geflickte Naht sind derselbe Satz. |
| W15 | **Drei Schwellen fürs Lernen:** 3× in 12 Monaten (Abweichungen) · 3 Aufträge und 30 % (Vorlagen) · 3× in 90 Tagen (r6). | **Eine Regel: dieselbe Abweichung 3-mal in 12 Monaten wird eine Aufgabe an die verantwortliche Person.** | Drei Zahlen für eine Sache. |
| W16 | **Vier-Augen beim Verschrotten:** Fall B sagt «zweite Person», die Tabelle «aus», der Prototyp «ab CHF 500». | **Ab einem Wert zu zweit** (Vorgabe CHF 500, in der Regeltabelle). | Wie beim Schwund; bei jeder Konsole zu zweit wird weggeklickt. |
| W17 | **Abweichung doppelt:** «im Auftrag einfügen/überspringen» und «Abweichung = eigener Auftrag». | **Beide bleiben, mit getrennten Namen.** *Abweichung* ist der andere Weg im selben Auftrag. Ein Stück aus einem Endzustand zu holen (gesperrt, verbaut), ist ein gewöhnlicher Auftrag, der es greift. | Zwei Fragen: anderer Weg oder anderes Ding. |
| W18 | **Altlasten im Text:** «Unterauftrag», «Umsetzen», «Zugang», ein Schritt «Warten auf Rücklieferung ⏱» (Fall B), obwohl Warten kein Baustein mehr ist; Vorlage-«Arten» Arbeit · Herstellung · Pflicht. | **Bereinigen.** Warten ist «erst wenn» an Schritt 6. Die Art der Vorlage ist abgeleitet: Herstellung, wenn ein Neues Stück entsteht; Pflicht, wenn der Auslöser nicht «Hand» ist. | Lohn, MWST, QST bleiben Rechenwerke mit abgeleiteten Aufgaben (r6-RT §2). |
| W19 | **«Je Auftrag»-Schritt und ein Stück, das vorher endete** (Zylinder 3 «nicht reparierbar» muss trotzdem zurück). | **Ein je-Auftrag-Schritt wartet auf jedes Stück, das ihn noch erreicht.** Ein ausgeschiedenes Stück erreicht nur Schritte «auch am Ende». | Im Prototyp so, im Zielbild fehlt der Satz. |

---

## 2 · Minimalität

### 2.1 Die Kandidaten

| Kandidat | Urteil | Warum |
|---|---|---|
| **Artikel-Revision + Vorlage-Fassung = «Fassung»** | **Ja.** | Eine Tabelle `fassung(ding, n, inhalt, grund, freigabe)`, ein Ritual (verantwortliche Person, Grund, Probestart, Vergleich), eine Regel «Stück trägt seine Fassungen». Neue Artikelnummer nur, wenn nicht austauschbar. |
| **Prüfen + Zählen** | **Ja im Code, nein im Wort.** | Zählen = Prüfen mit Soll = Bestand; die Differenz wird ein *Vorschlag* Bewegen → Verlust. Das Wort bleibt. |
| **Neues Stück + Eingang** | **Ja im Code, nein im Wort.** | Beides ist `move(Herkunft → Ort)`; «Eingang» für eine Fertigung versteht die Halle nicht. |
| **Teilauftrag + gleichzeitig** | **Uneinig** (siehe 2.3). | |
| **⛨ + Vier-Augen + «nicht dieselbe Person» = «Absicherung»** | **Ja, in drei Stufen und mit dem Tor.** | *frei* (allein, sichtbar) · *Pflicht ⛨* (nicht allein überspringen, Änderung zu zweit) · *zu zweit* (eine andere Person bestätigt – nie wer die Arbeit machte –, spätestens am Tor). Das Tor ersetzt «vorher/nachher»: Die Arbeit läuft weiter, das Unumkehrbare wartet. Wo es kein späteres Tor gibt (Bankverbindung → Zahlungsdatei; Endzustand aufheben → nächster Griff), ist die Handlung selbst das Tor. Zwei Dreierskalen und die Regel «gilt» entfallen. |
| **Aufgabe + Frist** | **Ja.** | Die Frist ist das Datum der Aufgabe. Schritt und Auftrag tragen denselben **Termin «ab | bis»** wie heute (`order_date`); «erst wenn Tatsache» bleibt. |

### 2.2 Weitere Zusammenlegungen (vom CA eingebracht, RT geprüft)

- **Ort-Arten 8 → 7:** «Fund» und «Anfang» sind dieselbe Herkunft ohne Beleg (Grund, zu zweit). Der Anfangsbestand ist einmal ein Vorgang zu zweit. **RT einverstanden.**
- **Folgen einer Antwort 4 → 3:** weiter · nacharbeiten · Ende mit Ausgang (W14). Teilauftrag ist ein
  Schritt mit «nur wenn», keine Folge. **RT einverstanden.**
- **Ausgänge 4 → 3:** erfüllt · teilweise · gescheitert. «Abgebrochen» ist «gescheitert» mit Grund
  «abgebrochen». **RT: knapp einverstanden.**

### 2.3 Wo zu viel zusammengelegt ist – Verkrampfung

- **Variante B (`move` mit Ort-Tabelle):** Der RT warnt, sie sei *dichter, nicht einfacher*. Die Spalte
  `verbindet` ist nur in einer Zeile wahr, also ein `if` in Verkleidung. **Einigung:** B bleibt, aber die
  Familie «Bewegen» bekommt im Code **je Werkstattwort eine lesbare Funktion von 5–10 Zeilen**
  (`verbauen()` …), die nur Argumente belegt. Der Wächter «Ort-Art wörtlich ≤ 5» bleibt.
- **«Einzelteil = Gebinde mit Inhalt 1»:** im Code richtig; in der Oberfläche heisst ein Hubwerk nie «Gebinde».
- **Rechnung als «Baustein»:** Verkrampft, wenn man sie wie Prüfen behandelt. Sie bleibt ein Teilsystem
  mit einer Tür in den Weg (W1).
- **Lohn/MWST als Vorlage «Pflicht»:** verkrampft (W18).
- **gleichzeitig:**
  - **CA:** Es entfällt. Ein Teilauftrag startet, ohne zu warten; gewartet wird am Schritt, der das
    Ergebnis braucht («erst wenn Teilauftrag erfüllt»).
  - **RT:** Bei 30 Leuten arbeiten Elektriker und Schlosser *am selben Kran* gleichzeitig. Ohne Gruppe wartet
    der eine, und die Halle umgeht die Reihenfolge.
  - **Abwägung (robust vor einfach):** Die Gruppe bleibt, eine Ebene. Der Teilauftrag braucht sie aber
    nicht: er läuft nebenher und wird mit «erst wenn» abgeholt. **Einig.**

---

## 3 · Zukunft 5–10 Jahre

| Szenario | Trägt | Bricht oder droht | Vorkehrung jetzt (billig) |
|---|---|---|---|
| **30 Mitarbeitende** | Aufgabenliste, Kompetenzen; «zu zweit» leichter | Freigabe der Vorlagen als Flaschenhals | Verantwortliche Person je Vorlage |
| **Zweiter Standort** | Halter-Kette, Nummer, Fassung gilt überall | «verfügbar» braucht eine Wurzel | **Standort = Wurzel der Halter-Kette**, kein neuer Begriff |
| **Buchhaltung** | Beleg = Rechnung, Buchung = Ableitung, Gegenbuchung | **Bestandswert fehlt** (Bilanz) | Eingang hält den **Einstandswert** fest; Wert je Stück = Ableitung |
| **Kundenportal** | Link, Schloss, Partei antwortet per Link, Konto als Spiegel | – | Portal = Liste der Links einer Person |
| **Lieferantenportal** | Lieferant beantwortet Lieferschein, Los, Zeugnis | Scan bleibt bei uns | Eingang «vorbelegt durch Partei», bestätigt per Scan |
| **Sensoren** | Antwort einer Maschine = Tatsache mit Quelle | Rohdaten sprengen das Log | Ins Log **nur Urteil und Kennwerte**, Rohdaten als Dokument |
| **KI führt aus** | Handgriff = echte Route, Rechte der Person | KI an ⛨ oder als zweite Person | **Fest:** KI handelt nur bei *frei*, nie an einem Tor, nie Freigabe |
| **Andere Länder** | Gesellschaft je Land, MWST je Anschrift, Sprache | **Lohn ist schweizerisch** | Lohn = Rechenwerk je Land, ausserhalb des Kerns |

**Trägt:** Tatsache = Log, Ableitung statt Spalte, `core/outside`, Handgriff, universelle Nummer. **Was am ehesten bricht:** die Ableitung unter Last (Herkunft
über das ganze Log, Rest je Rolle). Regel F8-20: eine **Projektion ist ein Zwischenspeicher, aus dem Log
nachrechenbar**; ein Wächter vergleicht nachts.

---

## 4 · Robustheit im Alltag

| Was schiefgeht | Was passiert in Fassung 8 |
|---|---|
| **Kein Netz in der Halle** | Prüfen, Verbauen, Fotos auf dem Gerät gesammelt (Schlüssel, Gerätezeit). **Tore gehen nur online.** Zwei Tablets verbrauchen offline dieselbe Rolle → beides gilt, Rest negativ → **Befund**. **Was physisch geschah, wird nie abgewiesen.** ❓ (Frage 6, heute gilt «nur online») |
| **Falsch gescannt** | Falscher Artikel: Satz am Feld. Falsches Los: merkt kein System – Berichtigung bis zum Tor allein, danach Gegenbuchung mit Grund, bei «Charge» zu zweit. |
| **Doppelt erfasst** | Je (Auftrag, Schritt, Stück, Frage, Durchlauf) gilt eine Antwort; dazu der Idempotenz-Schlüssel je Gerätevorgang. Eingang: (Partei, Lieferschein, Position) eindeutig. |
| **Zurücknehmen** | Vor dem Tor Berichtigung, danach Gegenbuchung bzw. Korrekturpapier. Nichts wird gelöscht. |
| **Mensch vergisst** | Abgeleitete Aufgabe mit Termin, ab Tag 5 auch beim Admin; «Rückkehr erwartet bis» wird «nachfragen». |
| **Vorlage falsch, 20 Aufträge laufen** | Neue Fassung (bei ⛨ zu zweit). **Zwei Listen**: noch nicht erreicht → je Auftrag die vorbereitete Abweichung (ein Klick); schon vorbei → Vorschlag «nachprüfen» (Auftrag, der greift). Bei ⛨ hält jedes betroffene Stück am Tor. Nie still, nie «Alles übernehmen». |
| **Datenbank zurückgespielt** (letzter offener Bruch) | Fremdes trägt seine fremde Kennung, der Abgleich holt ohne Doppel nach, das Siegel zeigt die Lücke. Was in der Lücke hinausging, kommt auf eine Liste für einen Menschen. Die Anleitung fehlt heute. |

---

## 5 · Kernmodell «Fassung 8» (eine Seite)

**Begriffe (12)**
1. **Ding** – alles mit einer 9-stelligen Nummer.
2. **Artikel** – was etwas ist; Nachweisstufe *einzeln · Charge · ohne*.
3. **Stück** – das Einzige, was sich bewegt; hat einen Inhalt (1 bei einzeln), einen Ort und ein Etikett, wenn es gescannt wird.
4. **Vorlage** – das Rezept: Schritte, Startwerte, Auslöser (Hand · Kalender · Tatsache).
5. **Fassung** – der eingefrorene Stand eines Artikels oder einer Vorlage.
6. **Auftrag** – läuft nach einer Fassung; Termin *ab | bis*; Ausgang *erfüllt · teilweise · gescheitert*.
7. **Schritt** – ein Werkstattwort (13) aus einer Familie (Bewegen · Prüfen · Papier · Rechnung · Teilauftrag).
8. **Tatsache** – was geschah: ein Logeintrag, unveränderlich.
9. **Beleg** – die Vereinbarung über Geld mit einer Partei; Stufen Offerte → Zusage → Rechnungen.
10. **Aufgabe** – abgeleitet: wer jetzt etwas tun muss, bis wann.
11. **Abweichung** – im Auftrag anders als die Fassung, mit Grund.
12. **Absicherung** – *frei · Pflicht ⛨ · zu zweit*, geprüft am **Tor**.

**Regeln (20, je ein Satz)**
1. Nur Stücke bewegen sich; Ort, Rest, Status, Bestand und Eigentum sind Ableitungen aus Tatsachen.
2. Jedes Stück hat eine Nummer; ein Etikett bekommt, was gescannt wird.
3. «Einzeln» wird ganz gescannt; bei «Charge» wird das Gebinde gescannt und eine Menge eingegeben; «ohne» braucht keinen Scan.
4. Eine Menge kleiner als der Inhalt wird ein neues Stück, wenn das Ziel sie nicht aufnimmt; ein gescanntes Stück entsteht nie neu.
5. Der Eingang verlangt die Herkunft nach der Nachweisstufe (Lieferschein, Los, Zeugnis, Seriennummer); ohne Zeugnis kommt nichts in ein tragendes Produkt.
6. Eigentum folgt Rechtsgrund und Besitz; Verbautes gehört dem Eigentümer des Trägers; ein Wechsel dadurch erzeugt die Aufgabe «Verrechnen».
7. Eine Sperre ist eine Tatsache mit Grund, die endet, wenn ein Auftrag das Stück greift; verschrottet ist endgültig.
8. Artikel und Vorlage ändern sich nur durch eine neue Fassung, die die verantwortliche Person mit Grund und nach bestandenem Probestart freigibt.
9. Jede Änderung an einem ⛨-Schritt braucht vor der Freigabe eine zweite Person.
10. Ein Auftrag behält seine Fassung; eine Korrektur erreicht ihn nur als vorgeschlagene Abweichung, bei ⛨ haltend am Tor.
11. Jedes Stück trägt die Fassungen, nach denen es entstand.
12. Weichen gibt es nur als «nur wenn» (Startwert oder frühere Antwort) und als Folge einer Antwort: weiter · nacharbeiten (höchstens n-mal, dann gesperrt mit Aufgabe) · Ende mit Ausgang.
13. «Gleichzeitig» ist eine Gruppe einer Ebene; ein Teilauftrag läuft nebenher und wird mit «erst wenn» abgeholt.
14. Kein Sprung nach vorn, keine Schleife ohne Grenze, keine Formel in einer Weiche: Jede Fassung ist vollständig durchrechenbar.
15. Schritte «auch am Ende» laufen nach jedem Ausgang; ein Schritt je Auftrag wartet auf jedes Stück, das ihn noch erreicht.
16. Tore sind: Ein Stück verlässt das Haus, ein Papier oder Geld geht hinaus, eine Fassung gilt; vor dem Tor muss jede Absicherung erfüllt sein, sonst ist die Handlung selbst das Tor.
17. Bei «zu zweit» bestätigt eine andere Person als die, die handelte; die KI und Maschinen zählen nie als Person.
18. Geld ändert nur der Beleg; eine Abweichung ohne Nachtrag steht als Kulanz am Beleg.
19. Je (Auftrag, Schritt, Stück, Frage, Durchlauf) gilt eine Antwort; Nachgetragenes, das physisch geschah, wird nie abgewiesen, nur als Befund markiert; Berichtigung vor dem Tor, Gegenbuchung danach.
20. Aufgaben sind abgeleitet, ihr Datum ist der Termin; jede Projektion ist ein Zwischenspeicher, der aus dem Log nachgerechnet werden kann.

**Bewusst nicht drin:**
- Instanz als Gruppe
- Nummer je Schraube
- Status einer einzelnen Mutter
- «zurück zu» als eigene Folge
- Warten als Schritt
- Vorlage-«Art» als Feld
- Lohn, MWST und QST als Vorlage
- eine Klassierung «lockerer/strenger»
- Fassungswechsel mitten im Auftrag
- automatische Übernahme
- «vorher/nachher» als Stufe
- die KI als Ausführende an einem Tor, als zweite Person oder als Freigeberin
- Rohdaten von Sensoren im Log
- Gruppe in Gruppe, Formeln in Weichen, eine neunte Ort-Art
- eine Abweichung, die still Geld ändert
- drei Lernschwellen

### Vergleich vorher → nachher

| Was | 7.2 + R8 | Fassung 8 |
|---|---|---|
| Begriffe Kern | 15 | **12** |
| Was ein Vorlagenbauer lernt | ≈ 57 (7 Werkzeuge, 13 Wörter, 10 Eigenschaften, 3 Weichen, 4 Folgen, 3 Arten, 2×3 Stufen, ⛨, 3 Nachweis, 4 Ausgänge …) | **≈ 41** (13 Wörter/5 Farben, 7 Eigenschaften, 3 Weichenformen, 3 Folgen, 3 Absicherungen, 3 Nachweis, 3 Ausgänge …) |
| Eigenschaften am Schritt | 10 | **7**: wer · womit · Antwort/Soll · nur wenn · Folge · Termin/erst wenn · Absicherung (+ «auch am Ende», «je Stück» als Schalter) |
| Regeln | ≈ 34 | **20** |
| Code-Typen | 8 (r8) bzw. 6 (A) / 3 (B) | **5** |
| Ort-Arten | 8 | **7** |
| Stufenskalen | 2 (Vier-Augen, Selbstprüfung) × 3 | **1** × 3 + Tor |
| Neue Kern-Tabellen | ≈ 8 | **4** (stueck · vorlage · fassung · beleg_halt); Tatsache = Log, Sperre = Tatsache |

Ehrlich: Die 13 Wörter bleiben. Gezählt am Text des Zielbilds, nicht am Code.

---

## 6 · Fragen an den Inhaber (6)

**1. Kostet eine Abweichung den Kunden etwas?**
- (a) Nie, eine Abweichung ist immer Kulanz.
- (b) Beim Einfügen fragt das System «verrechnen?»: Nein = sichtbare Kulanz, Ja = Nachtrag, den der Kunde annimmt.
- (c) Immer ein Nachtrag.
- **Empfehlung (b):** Geld ändert nur der Beleg, und der Kunde sieht nie eine Überraschung.

**2. Eine Pflichtprüfung war falsch, 20 Aufträge laufen. Was gilt für sie?**
- (a) Sie bleiben auf der alten Fassung, nichts weiter.
- (b) Je Auftrag schlägt das System eine Abweichung vor, die betroffenen Stücke halten am Tor, bis entschieden ist.
- (c) Alle stellen automatisch um.
- **Empfehlung (b):** (a) liefert wissentlich Falsches aus; (c) wechselt mitten im Lauf und ist der fehleranfälligste Code.

**3. Braucht jede Änderung an einer Pflichtprüfung eine zweite Person, auch eine Verschärfung?**
- (a) Nur das Lockern.
- (b) Jede Änderung.
- **Empfehlung (b):** Was «lockerer» ist, lässt sich nicht sauber festlegen (300 bar strenger, 2.5 bar Abfall lockerer – in derselben Fassung).

**4. Wer darf die zweite Person sein, wenn im Haus niemand da ist?**
- (a) Nur Personal im Haus; sonst wartet das Stück.
- (b) Auch jemand von aussen per Link (Schweissaufsicht eines Partners, ZfP-Prüfer).
- (c) Dazu die Gegenprüfung am Foto und Messwert, vermerkt.
- **Empfehlung (b) + (c) für gewöhnliche Nähte, nur (b) für Kranprüfung und tragende Nähte.**

**5. 200 Laschen aus einer Tafel: ein Gebinde oder 200 Stücke?**
- (a) Ein Gebinde mit Inhalt 200; die Stichprobe sind 13 Messungen daran; ist sie nicht gut, wird das Gebinde gesperrt und aussortiert durch Abteilen.
- (b) 200 Stücke mit Nummer ohne Etikett.
- **Empfehlung (a):** Laschen haben keine eigene Geschichte. Was eigene Wege geht (Konsolen mit Schlagzahl), sind Stücke.

**6. Darf die Halle ohne Netz arbeiten?**
- (a) Nein, wie heute.
- (b) Prüfen, Verbauen und Fotos offline; Tore (Haus verlassen, Papier, Geld) nur online; Widersprüche werden ein Befund, nie eine Abweisung.
- **Empfehlung (b):** Sonst wird auf Papier notiert und später «geschönt» nachgetragen – das schlechteste Ergebnis für die Qualität.

---

**Wo CA und RT uneinig bleiben**
- **Gleichzeitig:** Die Gruppe bleibt, eine Ebene (RT setzt sich durch, robust vor einfach).
- **Variante B:** B bleibt mit Wörter-Funktionen darüber (Kompromiss). Kippt der Wächter über 5 Stellen mit
  einer Ort-Art beim Namen, gilt der Rückfall auf 5 Türen.
- **«Abgebrochen» als eigener Ausgang:** Der RT hält ihn für ein Wort, das die Halle sucht. Der CA hält ihn
  für Grund statt Ausgang. Nach dem Grundsatz «so einfach wie möglich» hier entschieden: Grund.
