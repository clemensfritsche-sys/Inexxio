# r14 · Objektnummer als Rechnungsnummer – kurze Expertenrunde

Runde: Treuhänder/MWST/GeBüV (TH) · Revisor (RV) · Softwarearchitekt (SA) · Red Team (RT).
Grundlage: r14-nummer-w19 Frage 1 (Empfehlung: Journalnummer ab 1001 als Rechnungsnummer), Zielbild Fassung 9
(§3.1 Nummern-Regeln, R1, R4, R5, R60, R61, W3), CLAUDE.md «Nummernkreis» und «Dokument».
Keine Rechtsberatung – die Rechtsaussagen vor E2 vom Treuhänder bestätigen lassen.

**Vorschlag des Inhabers:** Jedes Papier ist ohnehin ein Ding mit eigener 9-stelliger Objektnummer. Diese Nummer
ist die Rechnungsnummer. Es gibt keinen zweiten Nummernkreis auf dem Papier. Die lückenlose Journalnummer läuft im
Hintergrund für die Buchhaltung weiter.

**Ergebnis vorweg:** Die Runde übernimmt den Vorschlag. Er ist rechtlich zulässig, für die Revision mindestens gleich gut
und im System einfacher als die Journalnummer auf dem Papier. Die Empfehlung aus r14 Frage 1 (Variante d mit
Journalnummer) wird ersetzt.

---

## 1. Recht (TH)

| Quelle | Verlangt | Erfüllt die Objektnummer? |
|---|---|---|
| MWSTG Art. 26 Abs. 2 | Keine Nummer, nur die Angaben (Leistungserbringer, Empfänger, Datum, Art, Umfang, Entgelt, Satz, Steuer). Die Rechnung muss eindeutig erkennbar sein. | Ja. Die Objektnummer ist sogar über **alle** Gesellschaften eindeutig, nicht nur je Gesellschaft. |
| OR 957a, GeBüV Art. 2–4, 9 | Belegprinzip, Integrität, Auffindbarkeit, 10 Jahre, dokumentiertes Verfahren. Keine Lückenlosigkeit der Rechnungsnummer. | Ja. Die Lückenlosigkeit liegt im Journal (R5). Das Verfahren muss in der Verfahrensdokumentation (G3) stehen: «Die Rechnungsnummer ist die Objektnummer. Sprünge sind gewollt. Die Vollständigkeit belegt das Journal.» |
| ESTV-Praxis (MWST-Info Buchführung) | Prüfspur Beleg ↔ Abrechnung. Keine fortlaufende Rechnungsnummer vorgeschrieben. | Ja, über die 1:1-Verbindung Rechnung ↔ Geldereignis (siehe 2). |
| EU (DE § 14 Abs. 4 Nr. 4 UStG, MwSt-RL Art. 226) – nur falls je eine eigene EU-Gesellschaft Rechnungen stellt | «Fortlaufend» und «einmalig». Nach Verwaltungspraxis genügt eine aufsteigende, einmal vergebene Nummer. Eine lückenlose Folge ist nicht verlangt. | Ja. Die Objektnummer steigt und wird nie wiederverwendet. Für eine EU-Gesellschaft mit dem dortigen Berater bestätigen. |

**Lücken in der Rechnungsnummer sind in der Schweiz zulässig.** Sie sind schon in der Empfehlung r14 aufgetreten
(1001, 1004, 1009). Mit der Objektnummer werden die Sprünge grösser (100004711, 100009322). Rechtlich ändert das
nichts.

## 2. Revision (RV)

- **Die Vollständigkeit prüft man über das Journal, nicht über die Rechnungsnummer.** Bedingung ist eine **harte
  1:1-Verbindung**: Jede gestellte Rechnung (und jede Gutschrift) hat genau ein Geldereignis mit Journalnummer. Jedes
  Geldereignis der Art «Rechnung» bzw. «Gutschrift» zeigt auf genau ein Papier. Das sichern ein Unique-Index in beide
  Richtungen und eine Invariante.
- **Prüfweg:** Journal lückenlos (R5) → jede Rechnungs-Zeile im Journal nennt ihre Rechnungsnummer → das Papier ist
  über diese Nummer sofort auffindbar. Umgekehrt: Die Registry `objects` listet jedes je ausgestellte Papier der Art
  «Rechnung». Die Revision kann prüfen, dass Registry und Journal dieselbe Menge ergeben.
- **Das ist sogar stärker als eine lückenlose Rechnungsfolge.** Eine solche Folge beweist nur, dass keine Nummer
  fehlt. Der Abgleich Registry ↔ Journal beweist zusätzlich, dass keine Rechnung ohne Buchung existiert.
- **Der Journal-Export** (E1) führt beide Nummern in einer Zeile: «Journal 1007 · Rechnung 100004711 · Auftrag
  100000245». Der Treuhänder sortiert nach der Journalnummer.

## 3. Welcher Datensatz trägt die Nummer? (SA)

**Das ausgestellte Papier, also das Dokument der Art «Rechnung».** Es gibt keinen eigenen Datensatz «Rechnung»
daneben, denn zwei Dinge für eine Sache wären zwei Wahrheiten.

- **Der Beleg (das Zahlungsmodul bzw. der Vorgang) trägt die Rechnungsnummer nicht.** Ein Beleg hat oft mehrere
  Rechnungen (Anzahlung, Teilrechnung, Schlussrechnung, R61) und Gutschriften. Jede davon ist ein eigenes Papier und damit
  ein eigenes Ding. Diese Aufteilung gibt es schon, eine neue Objektart ist nicht nötig.
- **Das Geldereignis** trägt die Journalnummer und zeigt auf das Papier («Dokument» im Zielbild §3.1). Es braucht keine
  eigene Objektnummer.
- **Vergabe:** Die Nummer wird **erst mit «Freigeben»** vergeben, in derselben Transaktion wie die Journalnummer. Die
  Reihenfolge lautet: Nummer ziehen (`obj_nr`), Papier mit dieser Nummer rendern, Dokument unter dieser Nummer
  anlegen, Geldereignis schreiben. **In der Vorschau** steht «Rechnungsnummer wird bei der Freigabe vergeben» bzw. ein
  Platzhalter. Zieht ein zurückgerollter Probelauf trotzdem einen Wert aus `object_id_seq`, ist das harmlos: Lücken
  sind erlaubt. Die Journalnummer dagegen darf **nicht** aus einer Postgres-Sequenz kommen (eine Sequenz rollt nicht zurück),
  sondern nur aus einem Zähler unter Sperre (R5 sagt es schon).
- **Unveränderlich:** Das Rechnungsdokument darf **nie abgelöst werden** (`documents.replace` gesperrt für die Arten
  Rechnung und Gutschrift). Sonst bekäme die «gleiche» Rechnung eine zweite Nummer. Korrigiert wird nur mit einer
  Gutschrift (R60). Das Feld bleibt nie löschbar wie heute (`voucher.doc`).

## 4. Gutschrift, Storno, Mahnung und die übrigen Papiere

**Eine Regel für alle Papiere: Die Nummer eines Papiers ist seine Objektnummer.**

| Papier | Eigene Nummer | Nennt |
|---|---|---|
| Offerte, AB | ja (Objektnummer) | Auftrag |
| Rechnung (Anzahlung, Teil, Schluss) | ja = **Rechnungsnummer** | Auftrag; die Schlussrechnung nennt die abgezogenen Rechnungen mit Nummer und Datum (R61) |
| Gutschrift (auch die vom Storno) | ja = **Gutschriftsnummer** | Originalrechnung mit Nummer und Datum (R60) |
| Mahnung | ja (Objektnummer des Papiers) | **gross die Rechnungsnummer**: «Mahnung zu Rechnung 100004711 vom 3. Dezember 2026». Der Kunde bezieht sich auf die Rechnungsnummer. Die Mahnung ist kein neuer Steuerbeleg. |
| Quittung | ja | Rechnung |
| Proforma (Export über 0) | ja | Auftrag; kein Geldereignis über einen Betrag (siehe Haken) |

Im Zielbild §3.1 und in R60 wird «Journalnummer der Originalrechnung» durch «Rechnungsnummer (Objektnummer) und
Datum der Originalrechnung» ersetzt. W3 wird entsprechend neu aufgelöst.

## 5. QR-Referenz, Scannen, Kunde, Lieferant

- **QR-Referenz (QRR, 26 Ziffern + Prüfziffer):** Sie enthält die 9-stellige Rechnungsnummer, mit Nullen
  aufgefüllt. Ein Gesellschaftsteil ist nicht nötig, weil die Nummer über alle Gesellschaften eindeutig ist. Die
  QR-IBAN trennt die Gesellschaft ohnehin. Der camt-Import ordnet die Zahlung direkt der Rechnung zu.
- **Scannen:** Das ist der grösste Gewinn. **Das QR-Etikett, die Rechnungsnummer und die Objektnummer sind dieselbe
  Zahl.** Auf dem Papier steht eine Nummer weniger. Wer «100004711» tippt, scannt oder am Telefon nennt, landet über
  `lookup` direkt auf der Rechnung. «Gesellschaft + Nummer» entfällt (das war der Nachteil der Journalnummer).
- **Kundensicht:** Neun Ziffern sind üblich (Swisscom, SBB, Versicherungen). Lesbarkeit: auf dem Papier
  «Rechnung 100004711», ohne Strich und ohne Buchstaben (R1, R4). Darunter steht «Auftrag 100000245». Beide sind
  gleich lang, darum braucht es **immer** die Beschriftung davor. Der Kunde sieht nur Sprünge. «Warum fehlt
  100004712?» fragt kein Kunde, und der Treuhänder bekommt die Antwort in G3.
- **Lieferantenrechnungen:** Ihre Nummer bleibt ihre und ist ein Feld am Geldereignis («Rechnungsnummer des
  Lieferanten»). Das abgelegte Dokument hat zwar eine Objektnummer, aber diese ist **nicht** eine Rechnungsnummer.
  Die Oberfläche beschriftet sie darum «Dokument 100…». Kreditorenbelege bekommen ihre Journalnummer wie bisher.

## 6. Red Team – Nachteile und Haken

1. **Grosse Sprünge zeigen das Volumen ungenau.** Zwischen zwei Rechnungen liegen alle anderen Dinge (Stücke, Personen,
   Dokumente). Ein Mitbewerber kann daraus nichts über die Zahl der Rechnungen ablesen, eher weniger als aus 1001, 1004.
   Das ist kein Nachteil.
2. **Der Treuhänder ist «Rechnung 1007» gewohnt.** Er arbeitet aber mit dem Journal, und das bleibt vierstellig und
   lückenlos. Das gehört in G3 und in das Gespräch vor E2.
3. **Die Verwechslung Rechnung ↔ Auftrag ↔ Stück** ist möglich, weil alle neun Ziffern haben. Die Beschriftung ist darum
   Pflicht («Rechnung …», «Auftrag …»). Dafür findet `lookup` jede Nummer eindeutig, eine Verwechslung führt also
   höchstens zum falschen Datensatz, nie zu einem doppeldeutigen.
4. **Die Inland-Rechnung über null** erzeugt heute weder ein Papier noch eine Nummer. Gibt es dafür ein Geldereignis mit
   Journalnummer, zeigt es auf kein Papier. Ausnahme deshalb: «Geldereignis über 0 ohne Papier» ist erlaubt und von der
   1:1-Invariante ausgenommen. Alternativ immer ein Papier erzeugen. Das muss **entschieden** werden.
5. **Die Ablösung** (Scan löst Original ab) würde die Nummer ändern. Darum ist sie für Rechnung und Gutschrift
   gesperrt (siehe 3).
6. **Eine EU-Gesellschaft** sollte die Zulässigkeit dort bestätigen lassen. Wahrscheinlich genügt die Objektnummer,
   aber das ist nicht geprüft.
7. **Migration:** Bestehende Belegnummern `<Auftrag>-<n>` bleiben auf den alten Papieren stehen (unveränderlich). Ab
   dem Neubau gilt die neue Regel. Im Journal-Export steht für alte Papiere die alte Nummer.

## 7. Empfehlung

**Den Vorschlag des Inhabers übernehmen.** Die Rechnungsnummer ist die Objektnummer des Rechnungsdokuments. Dieselbe
Regel gilt für jedes Papier: Die Nummer eines Papiers ist seine Objektnummer. Auf jedem Papier steht dazu
«Auftrag 100000245» als Bezug. Die Journalnummer bleibt lückenlos je Gesellschaft, wird aber **nicht** auf dem Papier
gedruckt (höchstens klein im Fuss, falls der Treuhänder das wünscht) und steht im Journal-Export neben der
Rechnungsnummer.

**Begründung, einfach gesagt:**
- Es gibt einen Nummernkreis statt zwei. Das entspricht dem Grundsatz «eine Sache, eine Stelle».
- Gescannte Nummer, gedruckte Nummer und Rechnungsnummer sind dieselbe.
- Die Nummer ist über alle Gesellschaften eindeutig.
- Rechtlich zulässig, weil in der Schweiz keine lückenlose Rechnungsnummer verlangt ist.
- Die Revision prüft die Vollständigkeit über das Journal und die 1:1-Verbindung.

**Bedingungen (nicht verhandelbar):**
1. 1:1-Verbindung Rechnung/Gutschrift ↔ Geldereignis (Unique beidseitig, Invariante).
2. Die Nummer wird erst mit der Freigabe vergeben, in derselben Transaktion wie die Journalnummer.
3. Das Rechnungsdokument lässt sich nie ablösen.
4. Die Nummern tragen immer eine Beschriftung.
5. Die Verfahrensdokumentation G3 erklärt Sprünge und Prüfweg.

**Offen an den Treuhänder:**
- Akzeptiert er die Vollständigkeitsprüfung über Journal und Registry statt über eine Rechnungsfolge?
- Will er die Journalnummer klein auf dem Papier?
- Wie soll die Inland-Rechnung über 0 behandelt werden (Haken 4)?
