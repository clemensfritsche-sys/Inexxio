# r14 · Rechnungsnummer und W19 – kurze Expertenrunde

Runde: Treuhänder/MWST/GeBüV (TH) · Revisor (RV) · Softwarearchitekt (SA) · Werkstattmeister (WM) · Einsteiger «für Dumme» (ED).
Grundlage: Zielbild Fassung 9 (R4, R5, R15, R61, R62, T5, T7, W3, W19, W22), bauplan §offene Entscheide 1–2, r12-treuhand G5/J2/J4, CLAUDE.md «Nummernkreis».
Keine Rechtsberatung – die Aussagen zum Recht vor E2 vom Treuhänder bestätigen lassen.

---

## Frage 1 – «Die Rechnungsnummer ist die Auftragsnummer. Macht das Sinn?»

### Was das Recht verlangt (TH, RV)

| Quelle | Was sie verlangt | Lückenlos? |
|---|---|---|
| MWSTG Art. 26 Abs. 2 | Name, Ort und UID des Leistungserbringers, Empfänger, Datum oder Zeitraum, Art und Umfang, Entgelt, Steuersatz und Steuerbetrag. | **Keine Nummer verlangt.** Die Rechnung muss nur eindeutig erkennbar sein. |
| OR 957a, GeBüV (Art. 2–4, 9) | Jede Buchung hat einen Beleg (Belegprinzip). Der Beleg ist auffindbar, unverändert und 10 Jahre lang aufbewahrt. Das Verfahren ist dokumentiert. | **Nein.** Verlangt sind eindeutig, nachvollziehbar und vollständig. |
| ESTV-Praxis (MWST-Info Buchführung/Rechnungsstellung) | Eine Prüfspur vom Beleg zur Abrechnung und zurück. | Nicht vorgeschrieben, aber die Revision **prüft die Vollständigkeit der Erlöse**: «Fehlt eine Rechnung?» |
| Falls einmal eine Gesellschaft in der EU Rechnungen stellt (DE § 14 UStG) | Eine fortlaufende, einmalige Nummer. | Fortlaufend und einmalig. Lücken sind zulässig, wenn sie erklärt sind. |

**Kurz gesagt:** In der Schweiz ist eine lückenlose Rechnungsnummer keine Pflicht, eine eindeutige Nummer je Gesellschaft schon (r12-treuhand G5). Lückenlos muss etwas anderes sein, damit die Revision die Vollständigkeit prüfen kann. Darum gibt es die **Journalnummer** (R5).

### Die vier Varianten

| | Variante | Für | Gegen |
|---|---|---|---|
| a | `<Auftrag>-n` (heute) | Am Auftrag sieht man sofort, welche Rechnung dazugehört. | **Widerspricht R4.** Der Strich heisst sonst «Fassung», also sähe «100000245-2» aus wie Fassung 2 des Auftrags. Kein Beleg ohne Auftrag (Kreditoren und Gemeinkosten, W22). Die Nummern sind über die Gesellschaft verstreut, und die Revision sieht nicht, ob eine Rechnung fehlt. |
| b | Auftragsnummer allein | Die einfachste Idee: eine Nummer für alles. | **Geht nicht.** Zu einem Auftrag gehören oft mehrere Papiere: Anzahlung, Teilrechnung, Schlussrechnung, Gutschrift, Stornogebühr (J2, R61). Alle hätten dieselbe Nummer, und die Schlussrechnung muss die Anzahlung «mit Nummer» abziehen. Ein Beleg ohne Auftrag hätte gar keine Nummer. |
| c | Eigene fortlaufende Nummer allein | Sauber für die Buchhaltung, ohne Strich und ohne Buchstaben. | Der Kunde und die Werkstatt verlieren den Bezug zum Auftrag, wenn dieser nicht auch auf dem Papier steht. |
| d | **Eigene Nummer + Auftragsnummer als Bezug auf dem Papier** | Die Buchhaltung bekommt ihre saubere Zählung, die Werkstatt und der Kunde ihre Auftragsnummer. Beides ist eindeutig, und keines trägt einen Strich. | Zwei Nummern auf dem Papier. Dafür gibt es klare Beschriftungen: «Rechnung 1007» · «Auftrag 100000245». |

### Welche eigene Nummer? (SA, RV)

Für d schlagen wir die **Journalnummer** vor, wie der Chefarchitekt (CA): eine Zählung je Gesellschaft ab 1001, ohne Strich und ohne Jahr.

- Eine zweite Zählung nur für Rechnungen wäre zwar ebenfalls zulässig. Sie wäre aber eine zweite Nummernreihe mit einer eigenen Sperre und eigenen Lücken-Fragen.
- Dass der Kunde Sprünge sieht (1001, 1004, 1009 – dazwischen liegen Zahlungen), stört rechtlich nicht. Die RV prüft die Lückenlosigkeit im Journal und nicht in der Folge der Rechnungen.
- **ED-Einwand:** «Warum fehlt 1002?» Die Antwort steht im Journal: 1002 ist die Zahlung zu 1001. Das gehört in die Verfahrensdokumentation (G3), damit der Treuhänder es nicht jedes Jahr neu fragt.
- **Vierstellig hat einen Vorteil:** Eine Rechnungsnummer wie 1007 lässt sich nie mit einer 9-stelligen Objektnummer verwechseln.
- **Nachteil:** Dieselbe Nummer 1007 gibt es bei jeder eigenen Gesellschaft. Darum sucht das ERP nach «Gesellschaft + Nummer». Auf dem Papier ist die Gesellschaft ohnehin genannt.

### Scannen, Suchen, Zahlen (WM, ED)

- **Scannbar ist das Papier selbst.** Jede Rechnung ist ein Dokument mit eigener 9-stelliger Objektnummer und QR-Etikett. Wer scannt, landet auf dem Papier, unabhängig davon, welche Nummer darauf steht.
- **Der Kunde zahlt mit der QR-Referenz.** Die QR-Referenz (27 Ziffern) trägt Gesellschaft und Rechnungsnummer. Das ERP ordnet die Zahlung dadurch von selbst zu, ganz ohne Buchstaben.
- **Ruft der Kunde an,** nennt er meist den Auftrag («der Zylinder von letzter Woche») oder die Rechnungsnummer. Beide stehen auf dem Papier, und das ERP findet beide (`lookup`).

### Empfehlung: Variante d

**Die Rechnungsnummer ist die Journalnummer** (z. B. «Rechnung 1007»). Darunter steht auf jedem Papier **«Auftrag 100000245»**. Die QR-Referenz enthält die Rechnungsnummer.

**Begründung für den Inhaber, einfach gesagt:** Ein Auftrag hat oft mehrere Rechnungen: Anzahlung, Schluss, Gutschrift. Darum kann die Auftragsnummer nicht selbst die Rechnungsnummer sein. Sie steht aber gross als Bezug auf jedem Papier, damit der alte Gedanke «ich finde alles über den Auftrag» weiter gilt. Ohne Strich bleibt die Regel «Strich = Fassung» wahr.

**Beispiel für Auftrag 100000245 (Heukran):**

| Papier | Nummer | Bezug |
|---|---|---|
| Anzahlung | Rechnung 1012 | Auftrag 100000245 |
| Schlussrechnung | Rechnung 1031 | Auftrag 100000245; Abzug der Anzahlung 1012 vom 5.2. |
| Teilgutschrift | Gutschrift 1040 | nennt Rechnung 1031 und ihr Datum |

**Offene Fragen an den Treuhänder:**
1. Akzeptiert er Sprünge in der Folge der Rechnungen, wenn das Journal lückenlos ist?
2. Gibt es eine eigene Gesellschaft im EU-Ausland? Falls ja: Die EU verlangt eine fortlaufende, einmalige Nummer. Die Journalnummer genügt dafür, wenn die Lücken erklärt sind.

---

## Frage 2 – W19 erklärt in 30 Sekunden

### Worum es geht

Auf einer Rechnung gibt es zwei Arten von Zeilen:
- **«Wir liefern dir dieses Stück»** (Lieferung): Das Stück geht als gutes Stück an den Kunden.
- **«Wir haben für dich gearbeitet»** (Leistungszeile): Stunden, Prüfung, Befund, Pauschale.

**W19 sagt:** Ein **gesperrtes** Stück steht nie als «geliefert» auf der Rechnung. Die Arbeit, die wir daran hatten, darf aber verrechnet werden, als Leistungszeile.

### Beispiel 1: Hydraulikzylinder des Kunden

Der Kunde bringt seinen Zylinder zur Reparatur. Beim Zerlegen zeigt sich, dass die Kolbenstange gerissen und der Zylinder nicht reparierbar ist. Das Stück wird **gesperrt** und geht **zurück zum Kunden** (R41).

**Auf der Rechnung steht:**

> Befund Hydraulikzylinder SN 4711: Demontage, Prüfung, Befundbericht mit Fotos – Pauschale CHF 180.00, 8.1 % MWST

**Nicht auf der Rechnung steht:** «Reparatur Hydraulikzylinder» oder «Zylinder instand gestellt». Das wäre nicht wahr, und der Kunde könnte sich darauf berufen.

### Beispiel 2: Unser eigenes Stück

Wir bauen dem Kunden einen neuen Zylinder. Bei der Endprüfung ist er nicht dicht und wird gesperrt. **Dieses Stück wird nicht verrechnet.** Der Kunde bekommt einen guten Zylinder, und dieser steht auf der Rechnung. Der gesperrte bleibt bei uns und gehört weiter uns.

### Warum die Regel

1. **Eigentum (R15):** Im ERP folgt das Eigentum dem Beleg. Steht ein Stück als Lieferung auf der Rechnung, «gehört es dann dem Kunden». Damit würden wir aus Versehen Ausschuss verkaufen, und Bestand und Eigentum im Lager wären falsch.
2. **Konformität und Haftung (T5, T6, R42):** Lieferschein, Prüfprotokoll und Konformitätserklärung gibt es nur für gute Stücke. Eine Rechnung «geliefert» für ein gesperrtes Stück würde dem eigenen Prüfprotokoll widersprechen.
3. **MWST (TH):** Im Inland ist der Satz für beide Zeilenarten gleich (8.1 %). Auch Arbeit an einem Kundengerät gilt in der Schweiz steuerlich als Lieferung (MWSTG Art. 3 Bst. d Ziff. 2). Es geht also **nicht um mehr oder weniger Steuer**. Es geht darum, dass die Rechnung **wahr beschreibt, was geleistet wurde** (Art. 26: Art und Umfang). Bei Kunden im Ausland wählt die Anschrift den Steuercode wie immer.

### Die Alternative und warum nicht

| Alternative | Problem |
|---|---|
| Gesperrte Stücke einfach verrechnen | Das ERP würde falsches Eigentum ableiten, und die Papiere widersprächen sich. |
| Gar nichts verrechnen | Die Werkstatt arbeitet gratis. Genau das wollte r12 mit der Befundpauschale verhindern. |

**Der seltene Fall «Wir verkaufen es bewusst als Ausschuss»** (wie besehen, zum Schrottpreis) ist zuerst eine bewusste Entscheidung mit Grund: Ein Auftrag greift das gesperrte Stück, und das Greifen hebt die Sperre auf. Danach ist es ein gewöhnliches Stück mit ehrlicher Beschreibung. Es entsteht keine stille Hintertür.

### Empfehlung: Bestätigen (wie im Bauplan, offener Entscheid 2)

Dazu kommt eine fertige Zeile **«Befund / Prüfung (Pauschale)»** in der Vorlage «Reparatur», damit die Werkstatt sie nicht jedes Mal neu erfinden muss.

---

## Grundsatz des Inhabers (gilt für alle drei Fragen)

**Das System ist allgemeingültig.** Jedes Wort im Kern muss für jedes produzierende KMU, für einen Handel und für einen Servicebetrieb verständlich sein. Was nur ein Betrieb braucht (Fähigkeiten wie «Schweissen», Prüfpunkte, Pauschalen), sind **Daten**, die der Betrieb selbst pflegt.

Prüfung der Fragen 1 und 2 gegen diesen Grundsatz:
- **Frage 1:** Rechnung, Auftrag und Journalnummer sind allgemein. Die Empfehlung bleibt.
- **Frage 2:** Die Regel R62 ist allgemein formuliert: «gesperrtes Stück nie als Lieferung, Arbeit daran als Leistungszeile». Das Wort **«Befundpauschale»** gehört dagegen nicht in den Kern. Es ist eine Zeile, die der Betrieb in seiner Vorlage anlegt. Im Kern heisst es nur «Leistungszeile».

---

## Frage 3 – W34: Wie heisst das Merkmal für Dinge, die wir selbst nutzen?

Gemeint sind Dinge, die wir weder verkaufen noch verbrauchen: Maschinen, Werkzeuge, Prüfmittel, Fahrzeuge und Mietgeräte.

### Die Kandidaten

| Wort | Urteil |
|---|---|
| **Anlagegut** (Vorschlag CA) | **Nein.** Für den Treuhänder heisst das «aktiviert im Anlagevermögen». Ein Messschieber für CHF 60 ist Betriebsmittel, wird aber sofort als Aufwand gebucht. Das Wort vermischt die Werkstattfrage «wird belegt statt verbraucht» mit der Buchhaltungsfrage «wird aktiviert und abgeschrieben». Das sind zwei Merkmale. |
| Anlage | Nein. Das Wort kollidiert mit «Heukrananlage» und anderen Kundenanlagen. |
| Hilfsmittel | Nein. Es klingt nach Kleinkram, und ein Fahrzeug oder eine Presse ist kein Hilfsmittel. |
| Eigenverbrauch / Eigennutzung | Nein. Beide Wörter sind MWST-Begriffe mit anderer Bedeutung. |
| Gebrauchsgut | Nein. Aus Sicht des Verkäufers ist auch ein verkaufter Kran ein Gebrauchsgut. |
| **Betriebsmittel** | **Ja.** Das Wort ist in Industrie, Handel und Service gleich verstanden (Maschinen, Werkzeuge, Prüfmittel, Fahrzeuge, Einrichtungen). Es sagt nichts über Buchhaltung oder Branche. |

### Entscheid des Teams

Das Merkmal heisst **«Betriebsmittel»** (Code-Schlüssel `asset` bleibt).

Der Satz dazu am Feld: **«Wir nutzen oder vermieten es selbst – es wird belegt, nie verkauft und nie verbraucht.»**

Ob ein Betriebsmittel **aktiviert** wird (Anschaffungswert, Abschreibung), ist ein **eigenes Merkmal der Buchhaltung**. Der Treuhänder pflegt es nach seiner Grenze, nicht die Werkstatt.

Folgen im Zielbild:
- Glossar 17 und 26 sowie die Wörtertabelle 7.x («nie: Anlagegut, Hilfsmittel») anpassen.
- W34 neu auflösen.
- Zielbild R83 entsprechend anpassen.

---

## Kernwörter aus dem Glossar (zielbild-fassung-9.md) im Licht des Grundsatzes

| Kernwort heute | Problem | Vorschlag |
|---|---|---|
| **Fähigkeit** – Startliste Schweissen · Elektrik · Kranprüfung · Konstruieren | Das sind branchenspezifische Daten im Kern. | Der Kern kennt nur das Ding «Fähigkeit» (Name, optional «mit Nachweis»). Die Liste legt der Betrieb an. Der Kern liefert höchstens «Büro» und «Lager» als Beispiel. |
| **R47** Schweissen: Zeugnis + 6-Monats-Bestätigung | Eine Norm (ISO 9606) ist hier als Kernregel geschrieben. | Allgemeine Regel: «Eine Fähigkeit mit Nachweis gilt nur, solange ein gültiges Dokument an der Person hängt.» Die Fristen sind Daten («gültig bis»). |
| **Anlagegut** | Buchhaltungsbegriff, siehe Frage 3. | **Betriebsmittel** |
| **tragend** (Merkmal am Artikel) | Klingt nach Stahlbau (EN 1090). | **sicherheitsrelevant** |
| **Nachweisstufe** | Fachjargon, für Einsteiger unklar. | **Rückverfolgung**: einzeln · Los · keine |
| **R48** «wesentliche Veränderung?» (Maschinenrecht) als Kernregel | Spezifisch für Maschinenbauer. | Ein Prüfpunkt in der Vorlage des Betriebs. Der Kern kennt nur die allgemeine Folge: «Prüfpunkt verlangt Papier X im Schluss». |
| **Befund / Befundpauschale** | «Befund» ist allgemein (Qualität), die Pauschale nicht. | «Befund» behalten. Die Pauschale ist eine Zeile in einer Vorlage. |
| **Start «vom Kunden»**, Mietvertrag, Heukran-Beispiele | Allgemein bzw. nur Beispiele. | Beispiele im Glossar gemischt wählen: Handel, Service, Produktion. |

**Ohne Befund:** Ding, Stück, Inhalt, Los, Fassung, Vorlage, Schritt, Start, Schluss, Prüfpunkt, Ort, Termin, Frist, Beleg, Geldereignis und Abweichung sind allgemein und bleiben.
