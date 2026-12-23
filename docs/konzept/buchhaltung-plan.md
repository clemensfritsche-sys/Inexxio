# Buchhaltung – Plan zum Entscheiden (22.12.2026)

> Status: **entschieden und gebaut** (Stufen 1 bis 4, 22.12.2026; Ist-Stand `docs/stand/mwst-bank-bilanz.md`, dort auch, was noch fehlt). Der Text unten ist der Plan, wie er war. Die Entscheide unten gehen dem Kalender und den Varianten weiter hinten vor. Wo Treuhand-Antworten nötig waren, gilt
> `docs/history/2026-12-22-treuhand-antworten.md`; sie gehen diesem Plan vor.

## Eine Seite für den Inhaber

**Worum geht es?** Das ERP kennt heute jede Rechnung, jede Zahlung, jeden Lohn. Es sagt aber nicht: Wie viel Geld gehört
der Firma? Hat sie Gewinn gemacht? Wie viel MWST ist fällig? Genau das fehlt noch.

**Was ist das Ziel?** Einmal erfassen, nie abtippen. Die Buchhaltung entsteht aus dem, was ihr ohnehin tut.

**Was neu ist:** INEXXIO ist eine **neue Firma** (Betrieb ab 1.1.2027) und startet klein. Es gibt also keine alte Buchhaltung zu übernehmen. Das macht es
einfacher. Es heisst aber auch: Ein fertiges Programm kostet nur rund CHF 180 bis 830 im Jahr. Selber bauen lohnt sich nicht
wegen des Geldes, sondern nur, weil nichts doppelt erfasst wird und ihr die Zahlen jeden Tag seht.

**Unsere Empfehlung: Das ERP führt die Bücher, ein Treuhänder prüft den Abschluss.** In vier Stufen. Nach jeder Stufe
könnt ihr aufhören und habt etwas Fertiges.

| Stufe | Was du danach kannst | Bis wann |
|---|---|---|
| **1 MWST und Übergabe** | Die MWST-Datei herunterladen, bei der ESTV hochladen, fertig. Dem Treuhänder ein Paket mit allen Belegen geben. | zuerst (erste Abrechnung fällig **31.5.2027**) |
| **2 Bank stimmt** | Sehen, dass im ERP genau so viel Geld steht wie auf dem Konto. Jede Zahlung hat eine Erklärung. | gleich danach |
| **3 Bilanz jeden Tag** | Gewinn und Eigenkapital jederzeit sehen. Monat abschliessen, danach ändert niemand mehr etwas. | Ziel: vor dem 31.5.2027 |
| **4 Jahresabschluss** | Eine Mappe mit allem für den Abschluss 2027. Der Treuhänder prüft, du unterschreibst. | Januar 2028 |

**Warum das für euch wichtig ist:** Fällt das Eigenkapital unter die Hälfte des Stammkapitals, muss der
Geschäftsführer handeln, und die Jahresrechnung muss geprüft werden (OR 725a). Mit Stufe 3 seht ihr das früh, nicht erst im
Folgejahr.

**Was dagegen spricht (ehrlich):** Für eine Firma dieser Grösse würde ein Programm für CHF 179 im Jahr genügen. Wer selbst
baut, trägt Fehler selbst. Darum: das erste Quartal wird ausserhalb nachgerechnet, und der Abschluss 2027 wird geprüft.

**Entschieden (Inhaber, 22.12.2026):**
1. **Das ERP führt die Bücher, ein Treuhänder prüft den Abschluss.**
2. **MWST alle drei Monate, effektiv.** Kein Antrag nötig.
3. **Kein zweites System führt parallel.** Stattdessen wird das ERP früher fertig als Herbst 2027: Die Stufen 1 bis 3 kommen
   direkt nacheinander, Ziel **vor der ersten MWST-Abrechnung (31.5.2027)**. Das geht, weil die Konten aus den
   Geldereignissen abgeleitet werden: Ist die Übersetzung da, entsteht das Hauptbuch rückwirkend ab dem ersten Tag.
   Bis dann liegt alles lückenlos im Journal, aber noch nicht auf Konten.
   *Was bleibt:* einmal nachrechnen, nicht dauernd: Q1 (MWST und Salden) wird vor dem Einreichen mit einer Rechnung ausserhalb
   des ERP verglichen. Stopp-Regel: Ist Stufe 3 Ende April nicht fertig oder stimmt der Vergleich nicht, geht das Journal in
   ein gekauftes Programm.

**Noch offen, Vorgabe bis zum Widerspruch:** Lieferanten aus dem ERP bezahlen: später. Einblick: nur Admin, der Treuhänder
bekommt ein Paket.

**Vor allem anderen, ohne Code:** Wurde beim Kauf des Betriebs MWST verrechnet oder das Meldeverfahren angewendet, und wie teilt
sich der Kaufpreis auf? Das wirkt auf die erste Abrechnung (Treuhand-Antworten, Teil 3 C).

**Was wir von dir brauchen, bevor gebaut wird:** ein Treuhänder, der Ja sagt | sein Kontenplan | das Geschäftsjahr aus den
Statuten | wie der Kaufpreis der Übernahme aufgeteilt ist | ein Kontoauszug der UBS als Datei (camt.053). Liste in §7.

---

# Einzelheiten

## 1 Ausgangslage – geprüft

**Firma:** neu gegründet, Betrieb ab 1.1.2027, kleiner Start. Einzelheiten stehen im ERP, nicht hier.

**Das korrigiert drei Annahmen früherer Runden:**
| Annahme | Tatsache | Folge |
|---|---|---|
| Rund 10 Leute, Umsatz 2–4 Mio. (r12-treuhand) | Kleiner Start, 10 Leute sind das Ziel | Kreditorenlauf und Kostenstellen sind nicht dringend |
| «Abschluss 2026 noch wie bisher» | Betrifft den alten Betrieb, nicht INEXXIO | Für INEXXIO nur: beginnt das erste Geschäftsjahr mit der Gründung und dauert bis 31.12.2027? (Statuten, Treuhänder) |
| Bilanz 31.12.2026 übernehmen | Es gibt keine. Eröffnung = Gründung (Bank 20'000 an Stammkapital 20'000) + Kauf des Betriebs | Eröffnung sind wenige Buchungen |

**Was das ERP schon kann** (`backend/app/`):
| Vorhanden | Stelle | Reicht für die Buchhaltung? |
|---|---|---|
| Lückenloses Journal je Gesellschaft, unveränderlich | `models/money.py`, `services/journal.py` | Ja, bestes Fundament |
| Steuercode und Franken je Zeile, Kurs eingefroren | `domain/money.py`, `services/fx.py` | Ja |
| Debitoren, Kreditoren, offene Posten | `services/payments.open_items`, `services/expenses.py` | Fast; Stand per beliebigem Stichtag fehlt |
| «Abgeschlossen bis», nur vorwärts | `services/periods.py` | Ja, wird zum Festschreiben benutzt |
| Lohn gerechnet, mit Arbeitgeberbeiträgen | `wage_slips.slip`, `services/pay_journal.py` | Beträge da, aber das Ereignis trägt **keine** |
| Anlagen und Abschreibung | `services/assets.py` | Ja (mit Stichtagsbestand) |
| Einstand je Ware, Kosten je Auftrag | `pieces.costs`, `services/costing.py` | Ja, Grundlage für Lager und angefangene Arbeiten |
| Bankdatei lesen | `domain/camt.py`, `services/bank_file.py` | Halb: kein Kontostand; was nicht passt, wird nirgends gespeichert |

**Was fehlt – jede Lücke mit ihrer Stufe:**
| Lücke | Heute im Code | Stufe |
|---|---|---|
| MWST-Abrechnung | nichts | 1 |
| Eröffnung, Stammkapital, Kauf des Betriebs, Darlehen | keine freie Buchung | 2 |
| Bankbewegung ohne Beleg (Spesen der Bank, Zins, Steuern, AHV, Suva, PK) | nirgends buchbar; `domain/cost_kinds.py` kennt diese Arten nicht | 2 |
| Kontostand der Bank | `camt.py` liest keinen Saldo | 2 |
| Kreditkarte, Barkasse | nur Zahlungsweg, kein Konto mit Stand | 2 |
| Kartenzahlung über Stripe: Gebühr und Auszahlung | `services/stripe_pay.py`: kein Treffer | 2 |
| Privat bezahlt oder privat bezogen (Gesellschafter) | nur Spesen über den Lohn | 2 |
| Bestätigte Spesen | gebucht über `pay_lines`, Vorsteuer daraus nicht erfasst | 2 (Vorsteuer) |
| Kursdifferenz, Rappenrest bis 0.05 | bleibt offen (`money.TOLERANCE`) | 3 |
| Konten, Buchungssätze, Saldenliste | nichts | 3 |
| Sozialversicherungen und Quellensteuer als Schuld | nur Zahlen auf der Abrechnung | 3 |
| Lager, angefangene Arbeiten, Rückstellung, Abgrenzung, Ferien, 13. Lohn | Zahlen teils da, keine Buchung | 4 |
| Direkte Steuern | nichts | 2 (Zahlung), 4 (Rückstellung) |
| Archiv ausserhalb des ERP, Verfahrensdokumentation | Log mit Tages-Siegel da, kein Export | 1 beginnen, 4 fertig |

## 2 Varianten

| | A Export an Treuhänder | **B ERP führt, Treuhänder prüft** | C Alles selbst | K Programm kaufen |
|---|---|---|---|---|
| Wer bucht | Treuhänder importiert | ERP leitet ab | ERP leitet ab | ihr im Programm, Rechnungen aus dem ERP |
| Gewinn sichtbar | wenn der Treuhänder fertig ist | jeden Tag | jeden Tag | jeden Tag |
| Bau | Stufe 1 | Stufen 1–4 | Stufen 1–4 + Abschluss, Anhang, Steuern | Stufe 1 + Anbindung |
| Laufende Kosten | Treuhand für Buchführung und Abschluss | Treuhand für Prüfung und Steuern | 0 bis zum ersten Fehler | Programm + Treuhand |
| Grösstes Risiko | späte Zahlen | Fehler im eigenen Code | Fehler ohne zweites Auge | zwei Orte, Abweichungen |

**Haftung ist in allen Varianten gleich:** Rechnungswesen und Geschäftsbericht sind Aufgabe des Geschäftsführers, nicht
übertragbar (OR 810 Abs. 2 Ziff. 3 und 5). Er haftet bei Absicht und Fahrlässigkeit (OR 754 über 827). Ein sorgfältig
gewählter Treuhänder senkt das Risiko, er nimmt es nicht weg. Falsche MWST kann gebüsst werden, auch bei Fahrlässigkeit
(MWSTG 96, 98).

**Preise, Stand 22.12.2026:**
| Programm | Preis | Quelle |
|---|---|---|
| Banana Plus Advanced | **CHF 179/Jahr** je Benutzer, Preis inkl. MWST (Professional 89) | banana.ch/de/prices, gelesen |
| bexio Basic / Advanced / Optima | **CHF 35 / 42 / 69 pro Monat** bei Jahresabo, exkl. MWST = 420 / 504 / 828 im Jahr (ohne Neukundenrabatt) | bexio.com/de-CH/pakete-preise, gelesen |
| AbaWeb Fibu, bis 2'500 Buchungen | **CHF 28.60 bis 54.60 pro Monat** je Benutzer und Mandant, exkl. MWST = 343 bis 655 im Jahr; Schnittstelle (REST) «auf Anfrage» | Preisliste eines Partners 2026 (Arcon), gelesen |
| CashCtrl PRO | rund CHF 340–350/Jahr | nur Drittquellen; die Preisseite zeigt den Betrag beim Abruf nicht: **unsicher** |
| Treuhand (Abschluss, Prüfung) | **nicht belegt**; Angaben im Netz widersprechen sich | Offerte einholen |

bexio hat eine Schnittstelle für Buchungen mit Anhängen (docs.bexio.com, gelesen). Banana liest eine Textdatei mit Soll, Haben,
Betrag und MWST-Code (banana.ch, nur über Suche gelesen).

**Streitgespräch**
- **Skeptiker:** «Bei diesem Umsatz ist eine eigene Buchhaltung Unsinn. Banana kostet 179 im Jahr. Baut Stufe 1 und hört auf.»
- **Buchhalterin:** «Aber dann tippt jemand jede Rechnung ein zweites Mal oder pflegt Importe. Und zwei Orte stimmen nie überein.»
- **Architekt:** «Die Einzelheiten hat das ERP schon. Es fehlen eine Tabelle, die übersetzt, und die Bank.»
- **Prüferin:** «Eigene Software ist erlaubt. Sie muss unveränderlich, nachvollziehbar und beschrieben sein (OR 957a, GeBüV 3 und 4).
  Das Risiko ist nicht das Gesetz, sondern ein stiller Fehler. Darum ein Jahr Gegenrechnung.»
- **Treuhänder:** «Abgrenzungen, Rückstellungen, Kaufpreis und Steuern gehören nicht in Code. Das mache ich.»
- **Controller:** «Bei wenig Kapital will ich das Eigenkapital jeden Monat sehen, nicht im Juni des Folgejahres.»

**Urteil:** Der Skeptiker hat beim Geld recht. Nur der Preis wäre kein Grund zum Bauen. Der Inhaber hat am 18.12.2026
entschieden, selbst zu bauen; das bleibt gültig, wenn (1) jede Stufe allein nützt, (2) der Treuhänder den Abschluss prüft und
(3) ein **Ausstieg** immer offen ist: Die Journaldatei der Stufe 1 lässt sich in ein gekauftes Programm laden.
**Stopp-Regel:** Stimmt die Gegenrechnung nach zwei Quartalen nicht auf den Rappen, bleibt das gekaufte Programm führend.

## 3 Die Stufen

Aufwand in **Runden** (eine Runde = Soll, Bau, Prüfung, wie bisher bei E6 oder E7). Schätzung aus der Zahl der Teile, nicht gemessen.

### Stufe 1 – MWST und Übergabe (1 Runde)
- **Inhalt:** Abschnitt «MWST» an der Gesellschaft: Quartal wählen, Ziffern mit Aufklappen bis zur einzelnen Rechnung, «Was noch
  fehlt» (Lieferantenrechnungen ohne Buchung, Kurs fehlt, Ausfuhrnachweis fehlt). «Freigeben» friert die Zahlen ein und schreibt
  die **Datei für die ESTV** (eCH-0217, Version 2.0.0). «Paket für den Treuhänder»: Journal als CSV + alle Belege + Liste.
- **Danach kannst du:** die MWST abrechnen, ohne Zahlen abzuschreiben. **Noch nicht:** Gewinn sehen.
- **Prüfung:** Ziffern = Summe der Geldzeilen auf den Rappen | jedes Ereignis in genau einer Abrechnung | die Datei besteht das
  amtliche Schema | Vorauszahlung mit späterer Rechnung zählt genau einmal | Vergleich mit einer von Hand gerechneten Abrechnung.
- **Risiko:** Belege kommen zu spät. Kein Verlust: Vorsteuer geht in das nächste Quartal, falsch Deklariertes in eine Korrektur.

### Stufe 2 – Die Bank stimmt (1 Runde)
- **Inhalt:** **Geldkonten** (Bank, Kasse, Kreditkarte, Stripe) mit Stand. Die Bankdatei wird **ganz** übernommen: jede Zeile wird
  gespeichert, bezahlt eine Rechnung oder bekommt eine Erklärung. **Freie Buchung** mit Beleg und Grund (Einlage, Darlehen,
  Steuern, Bankspesen, Zahlung an AHV, Suva, PK, Umbuchung). Vorschlag «wie beim letzten Mal» nach dem Empfänger. Eröffnung.
- **Danach kannst du:** jede Zahlung erklären; der Stand im ERP ist der Stand der Bank. **Noch nicht:** Bilanz.
- **Prüfung:** Anfangsstand + alle Zeilen = Schlussstand jeder Datei | keine Lücke zwischen zwei Dateien | jede Zeile höchstens einmal
  zugeordnet | eine von Hand erfasste Zahlung wird beim Einlesen **erkannt, nicht doppelt gebucht** (heute möglich).
- **Risiko:** Lohnzahlungen stehen im Bankauszug. Die Zeilen des Lohnlaufs erscheinen darum nur als eine Summe «Lohnlauf».

### Stufe 3 – Bilanz jeden Tag (2 Runden: Übersetzen und Gegenrechnung | Festschreiben und Ansichten)
- **Inhalt:** Kontenplan, Übersetzungstabelle (§4), Journal mit Konten, Kontoblatt, Bilanz und Erfolgsrechnung (Gliederung OR
  959a, 959b), Warnung beim Eigenkapital. Monat festschreiben.
- **Danach kannst du:** Gewinn und Eigenkapital jeden Tag sehen. Die Zahlen im Jahr sind **vorläufig** (ohne Abgrenzung, ohne
  Lagerveränderung) und sagen das auch. **Noch nicht:** einen unterschriftsreifen Abschluss machen.
- **Prüfung:** Soll = Haben je Ereignis und gesamt | Konto Debitoren = offene Posten Kunden, Kreditoren ebenso | Bankkonto = Stand der
  Bank | MWST-Konten = MWST-Abrechnungen | jedes Ereignis übersetzt, sonst hält der Abschluss mit einem Satz | Festgeschriebenes
  ändert sich nie, auch wenn die Tabelle ändert | Salden = Gegenrechnung.
- **Risiko:** eine falsche Zuordnung wirkt auf viele Buchungen. Darum gibt der Treuhänder die Tabelle frei, vor dem ersten Festschreiben.

### Stufe 4 – Jahresabschluss (gebaut 22.12.2026, `docs/history/2026-12-22-buchhaltung-4.md`; die Prüfung durch den Menschen folgt mit dem Abschluss 2027)
- **Inhalt:** Abschluss-Mappe per Stichtag: offene Posten, Anlagen, Lager mit Inventarliste, angefangene Aufträge zu
  Herstellkosten, Garantiefälle, Ferien und Stunden, Abstimmung Umsatz und Vorsteuer, Vorschläge für Abgrenzungen als **Entwurf**
  einer freien Buchung. Jahresrechnung als Papier. **Jahres-Archiv** (Journal, Konten, Papiere, Prüfsummen) und die Verfahrensdokumentation.
- **Danach kannst du:** dem Treuhänder alles auf einmal geben und unterschreiben. **Nicht:** Steuererklärung und Bewertungsentscheide.
- **Prüfung:** Schlussbilanz = Eröffnung des Folgejahres | jede Zahl der Mappe = Konto | Archiv lässt sich ohne das ERP lesen.
- **Risiko:** Bewertung (Lager, Kaufpreis, Rückstellung) bleibt Ermessen. Entscheiden Treuhänder und Geschäftsführer.

### Nur bei Bedarf – Lieferanten aus dem ERP bezahlen
Zahlungsdatei mit QR-Referenz, zweite Person, sobald eine da ist. Heute kann `domain/pain001.py` nur Löhne. Sinnvoll ab etwa 30
Lieferantenrechnungen im Monat (**unsere Schwelle, nicht belegt**). Bis dann: QR im E-Banking scannen, die Bankdatei bucht zurück.

**Weggelassen:** Kostenstellen (der Auftrag ist der Kostenträger) | Budget | Liquiditätsplan | Konsolidierung | Login für den
Treuhänder | automatische Übermittlung an die ESTV | Steuererklärung.

## 4 Das Modell

**Grundsatz (Zielbild R77):** Der Kern kennt keine Kontonummer. Buchungen entstehen aus Geldereignissen über **eine Tabelle**.

Vier neue Dinge, mehr nicht:
| Neu | Was es ist |
|---|---|
| **Konten** | Nummer, Name, Art, Gültigkeit; je Gesellschaft |
| **Übersetzung** | Ereignis + Steuercode + Kostenart → Rolle → Konto, mit Datum «gilt ab» |
| **Bankzeile** | jede Zeile der Bankdatei, unveränderlich, mit ihrer Zuordnung |
| **Festgeschriebene Buchung** | Soll, Haben, Betrag, Periode, Ereignis; entsteht beim Abschliessen, nie änderbar |

Die **freie Buchung** ist keine neue Welt, sondern ein weiteres Geldereignis (Journalnummer, Periode, Beleg, Grund).

**Festschreiben:** Offener Monat = gerechnet bei jedem Öffnen. «Abgeschlossen bis» (gibt es schon) schreibt die Buchungen fest.
Danach korrigiert nur eine Gegenbuchung im offenen Monat, mit Grund. So verlangt es GeBüV Art. 3: Eine Änderung muss feststellbar sein.
**Lücke:** Lieferantenrechnung und Einfuhr lassen sich heute nicht gegenbuchen (`payments.reverse_problem`, `money.REVERSIBLE`).
Das muss vor Stufe 3 gelöst sein.

### Übersetzung mit Beispielen
Nummern nach dem Schulkontenrahmen KMU (© SwissAccounting, gratis auf kmu.admin.ch, gelesen). **Vorschlag**; der Treuhänder gibt
den Plan frei. Ob der Rahmen in Software abgebildet werden darf, ist **nicht belegt** (bei SwissAccounting fragen). Beträge 8.1 %.

| Ereignis im ERP | Soll | Haben | Beispiel CHF |
|---|---|---|---|
| **Rechnung** `invoice`, 1'000 + 81 | 1100 Debitoren 1'081.00 | 3000 Erlös 1'000.00, 2200 Umsatzsteuer 81.00 | Handelsware 3200, reine Arbeit 3400 |
| Rechnung Export, Ausland, Reverse Charge | 1100 5'000.00 | 3000 5'000.00 | keine Steuer; MWST-Ziffer folgt dem Code |
| Proforma (0.00) | – | – | keine Buchung |
| **Anzahlungsrechnung** `deposit`, 1'000 + 81 | 1100 1'081.00 | 2030 Anzahlungen 1'000.00, 2200 81.00 | noch kein Ertrag, Steuer schon |
| **Schlussrechnung**, Leistung 3'000, Anzahlung 1'000 weg | 1100 2'162.00, 2030 1'000.00 | 3000 3'000.00, 2200 162.00 | Ertrag erst jetzt ganz |
| Teilrechnung `partial`, 1'000 + 81 | 1100 1'081.00 | 2030 oder 3000 1'000.00, 2200 81.00 | Treuhänder: Ertrag nur, wenn der Teil abgenommen ist |
| **Vorauszahlung mit Quittung**, 500 | 1020 Bank 500.00 | 2030 462.53, 2200 37.47 | Steuer mit dem Geldeingang (MWSTG 40) |
| Spätere Rechnung dazu, 1'000 + 81 | 1100 1'081.00 und 2030 462.53, 2200 37.47 | 3000 1'000.00, 2200 81.00 und 1100 500.00 | offen bleiben 581.00; Steuer zählt einmal |
| Rückzahlung der Vorauszahlung | 2030 462.53, 2200 37.47 | 1020 500.00 | Papier «Gutschrift zur Quittung» |
| **Zahlung** `payment`, Bank / bar | 1020 / 1000 1'081.00 | 1100 1'081.00 | |
| **Karte online**, 540.50, Gebühr 15.97 | Stripe-Konto 540.50; 6900 15.97; 1020 524.53 | 1100 540.50; Stripe-Konto 15.97; Stripe-Konto 524.53 | Gebühr 2.9 % + 0.30; MWST darauf: Treuhänder |
| Karte am Terminal | Durchlaufkonto, sonst wie Stripe | 1100 | |
| **Gutschrift** `credit`, 200 + 16.20 | 3000 200.00, 2200 16.20 | 1100 216.20 | an der Vorauszahlung 2030 statt 3000 |
| **Skonto an Kunden** `writeoff`, 2 % von 2'162 | 3800 40.00, 2200 3.24 | 1100 43.24 | Kulanz und Rundung gleich |
| Forderung uneinbringlich, 1'081 | 3805 1'000.00, 2200 81.00 | 1100 1'081.00 | |
| Überzahlung behalten, 50 | 1100 50.00 | 3600 46.25, 2200 3.75 | wie das ERP die Steuer rechnet |
| Rückzahlung an Kunden `refund` | 1100 | 1020 | |
| Stornogebühr mit MWST / Entschädigung ohne | 1100 | 3600 + 2200 / nur 3600 | Runde T klärt den Code |
| Gegenbuchung `offset` | das Original | mit umgekehrten Seiten | |
| **Lieferantenrechnung Material**, 3'000 + 243 | 4000 3'000.00, 1170 Vorsteuer 243.00 | 2000 Kreditoren 3'243.00 | Konto nach Kostenart |
| Lieferantenrechnung Betrieb (Telefon), 100 + 8.10 | 6500 100.00, 1171 Vorsteuer 8.10 | 2000 108.10 | |
| Anschaffung (Maschine), 12'000 + 972 | 1500 12'000.00, 1171 972.00 | 2000 12'972.00 | |
| Skonto vom Lieferanten, 2 % von 3'243 | 2000 64.86 | 4000 60.00, 1170 4.86 | |
| Zahlung an Lieferant | 2000 | 1020 oder Kreditkarte | |
| **Bezugsteuer** (Software Ausland 2'200) | 6570 2'200.00, 1171 178.20 | 2000 2'200.00, 2200 178.20 | hebt sich auf, muss aber deklariert sein |
| **Einfuhr** (Steuer 243 auf der Verfügung) | 1170 243.00 | 2000 243.00 | nur mit Veranlagungsverfügung |
| **Lohn** (Beispielzahlen: brutto 5'000, Abzüge 600, Arbeitgeber 650) | 5000 5'000.00, 5700 650.00 | 2270 Sozialvers. 1'250.00, 2210 Nettolohn 4'400.00 | Quellensteuer 2209; Sammelbuchung je Monat |
| Zahlungsdatei Lohn | 2210 4'400.00 | 1020 4'400.00 | |
| Rechnung AHV, Suva, PK bezahlt | 2270 | 1020 | was bleibt, ist die offene Schuld |
| Spesen einer Person | Kostenart, Vorsteuer 1171 | 2210 | Vorsteuer nur mit Beleg |
| **Abschreibung** `depreciation` (12'000 zu 15 %) | 6800 150.00 im Monat | 1509 150.00 | |
| Abgang einer Anlage (Buchwert 1'000) | 6800 1'000.00 | 1500/1509 1'000.00 | Verkaufserlös über Rechnung |
| **Kursdifferenz** (Rechnung 930, Bank 925) | 1020 925.00, 6900 5.00 | 1100 930.00 | entsteht beim Ausgleich, ohne MWST |
| Rappenrest bis 0.05 | 3800 0.03 | 1100 0.03 | |
| Zahllast MWST | 2200 → 2201, 2201 → 1170/1171 | Zahlung: 2201 an 1020 | beim Freigeben der Abrechnung |

**Freie Buchungen** (Stufe 2):
| Fall | Soll | Haben |
|---|---|---|
| Gründung | 1020 20'000.00 | 2800 Stammkapital 20'000.00 |
| Kauf des Betriebs | 1500, 1530, 1200, 1770 Goodwill nach Aufteilung | 1020 oder 2450 Darlehen |
| Darlehen Gesellschafter oder Bank | 1020 | 2450 (Zins 6900) |
| Privat bezahlt für die Firma | Kostenart + Vorsteuer | 2210 Kontokorrent Gesellschafter |
| Privatbezug | 2210 / 1140 | 1020 |
| Bankspesen | 6900 | 1020 |
| Kreditkarte: Abrechnung | Kreditkartenkonto | 1020 |
| Direkte Steuern | 8900 | 1020 oder 2208 |
| Rückstellung Garantie | Aufwand nach Vorgabe des Treuhänders | 2330 |
| Abgrenzung Versicherung im Voraus | 1300 | 6300 |
| 13. Lohn, Ferien, Überstunden | 5000, 5700 | 2300 |
| Angefangene Aufträge | 1270 / 1280 | 3900 / 3940 |

**Vorsicht beim Kontokorrent:** Der einzige Gesellschafter hat eigene Lohn- und Privatkonten. Dafür braucht es ein eigenes Konto,
nie eine Mischung mit 2210 Nettolohn.

## 5 MWST-Abrechnung

**Fristen:** 60 Tage nach Quartalsende (MWSTG 71, 86). Q1/2027 → 30.5. ist Sonntag → **31.5.2027**.
Fehler aus dem Jahresabschluss: spätestens in der Periode mit dem 180. Tag nach Geschäftsjahresende, nur als Differenz auf dem Formular
«Jahresabstimmung» (MWSTG 72; ESTV-Seite Jahresabstimmung). Nach 240 Tagen ohne Meldung gilt das Jahr als richtig.

| Ziffer | Aus dem ERP | Beispiel CHF |
|---|---|---|
| 200 Total Entgelte | alle Erlöse netto, inkl. Export; Vorauszahlung einmal | 55'000.00 |
| 220 Ausfuhr | Code `export` | 5'000.00 |
| 221 Leistung im Ausland | `abroad`, `reverse`, `outside` | – |
| 235 Minderung | Skonto, Gutschrift, uneinbringlich | 40.00 |
| 299 steuerbar | gerechnet | 49'960.00 |
| 30x Normalsatz 8.1 % | `normal`, `rent` | Steuer 4'046.76 |
| 31x / 34x 2.6 % / 3.8 % | `reduced` / `lodging` | – |
| 38x Bezugsteuer | `acquisition`, abgeleitet | 2'200.00 → 178.20 |
| 399 geschuldete Steuer | gerechnet | 4'224.96 |
| 400 Vorsteuer Material, Dienstleistungen | Auftrag, Material, Fremdarbeit, Einfuhr | 1'620.00 |
| 405 Vorsteuer Investitionen, Betrieb | übrige Kostenarten, Anlagen | 378.20 |
| 410 / 415 / 420 | Einlageentsteuerung / Korrektur / Kürzung: **von Hand mit Grund** | – |
| 479 / 500 zu bezahlen | gerechnet | 1'998.20 / **2'226.76** |
| 900 / 910 | Subvention / Spenden, Schadenersatz (`damages`, noch zu prüfen) | – |

Die Datei trägt Beträge je Satz, nicht die letzte Stelle der Ziffer. Die genauen Unterziffern vor dem Bau am aktuellen Formular prüfen.

**Upload:** Die ESTV nimmt nur **eCH-0217 Version 2.0.0** in «MWST-Abrechnung pro». Firma und Periode erkennt sie selbst. Ein Mensch
lädt hoch, prüft und reicht ein. Vollautomatisch: nein, und das ist gut so.

**Drei Punkte zur ersten Abrechnung** (Treuhänder, nicht raten):
1. Steuer auf **Kosten vor dem 1.1.2027** (Notariat, Beratung, Material): vermutlich über Ziffer 410 abziehbar (MWSTG 32). Belege
   sammeln, auf INEXXIO ausgestellt.
2. **Kauf des Betriebs:** Bei der Übertragung eines Gesamt- oder Teilvermögens gilt je nach Betrag oder Nähe das Meldeverfahren (MWSTG 38). Dann steht
   keine Steuer auf der Rechnung und es gibt keine Vorsteuer. Wer ein Unternehmen übernimmt, tritt zudem in dessen Steuerpflichten ein (MWSTG 16 Abs. 2).
3. **Vorauszahlung und spätere volle Rechnung:** Das ERP zeigt beide mit Steuer. Die Abrechnung zieht die Vorauszahlung ab (§4).

## 6 Alltag und Oberfläche

**Ein Ort:** der Datensatz der eigenen Gesellschaft, wie heute «Lohnlauf» und «Offene Posten». Kein neues Modul, kein neues Menü.
| Abschnitt | Zeigt | Handlung |
|---|---|---|
| **Bank** | Stand, Zeilen ohne Erklärung | Datei ablegen, zuordnen |
| **MWST** | Quartal, was fehlt | Freigeben, Datei laden, «eingereicht» |
| **Abschluss** | Gewinn, Eigenkapital, Bilanz; Konto → Buchung → Beleg | Monat abschliessen, freie Buchung, Paket |

**Aufgaben** (rotes Zeichen, von selbst): «Bankauszug JJJJ-MM fehlt» | «3 Zahlungen ohne Erklärung» | «MWST Q1 bis 31.5.» |
«Monat abschliessen» | «Eigenkapital prüfen».

**Arbeit pro Monat (Ziel, nicht gemessen):** Lieferantenrechnungen freigeben wie heute, eine Bankdatei ablegen, offene Zeilen erklären,
abschliessen. Kein Mensch sieht «Soll» und «Haben», ausser er öffnet das Kontoblatt.

**Lohnschutz:** Bei wenigen Mitarbeitenden verrät schon die Summe der Löhne den einzelnen Lohn. Darum: Bank, MWST-Freigabe und Abschluss **nur
Admin**; Lohnbuchungen als Summe mit Verweis auf den Lohnlauf; die KI liest für andere nichts davon; das Paket für den Treuhänder
trägt das Schloss. Für das Büro reichen die heutigen offenen Posten.

**Bankabgleich:** Reihenfolge der Erkennung: Referenz → schon erfasste Zahlung (gleicher Betrag, Tag ± 5, als **Vorschlag**) → Lohnlauf-Datei →
Stripe-Auszahlung → «wie beim letzten Mal» → Mensch. Ohne Referenz wird nie allein gebucht.

**Archiv und Beleg** (OR 958f: 10 Jahre; GeBüV 1–10, gelesen):
| Pflicht | Heute | Fehlt |
|---|---|---|
| Hauptbuch = Konten + Journal (Art. 1) | Journal | Konten (Stufe 3); bis dann beim Treuhänder oder in Banana |
| Änderung feststellbar (Art. 3) | nur anfügen, Log mit Tages-Siegel | Buchungen ins Siegel |
| Zeitpunkt der Speicherung nachweisbar (Art. 9 Abs. 1 Bst. b) | Zeit im Log, eigenes Siegel | Prüfsumme ausserhalb ablegen, z. B. im Paket an den Treuhänder |
| Arbeitsanweisung (Art. 4) | Projektdoku | kurze Verfahrensdokumentation, ab Stufe 1 mitwachsend |
| Ohne Hilfsmittel lesbar (Art. 6) | nur im ERP | Jahres-Archiv: CSV + PDF + Prüfsummen |
| Zugriffe aufzeichnen, Integrität prüfen (Art. 8, 10) | Zugriff auf Dokumente im Log | jährliche Prüfung als Aufgabe |

## 7 Kalender und was der Mensch liefert

| Wann | Was |
|---|---|
| **Januar 2027** | Treuhänder beauftragen, Offerte für Prüfung und Steuern. Belege ab Gründung ins ERP, auch privat bezahlte |
| **60 Tage ab MWST-Nummer** | Entscheid 2, sonst gilt vierteljährlich und effektiv |
| Februar | Testdatei der UBS (camt.053); Kontenplan |
| März–April | Stufe 1 bauen, mit Q1-Zahlen gegen Handrechnung prüfen |
| **bis 31.5.2027** | Q1 einreichen und bezahlen. Notfall: Formular von Hand aus der Liste, oder Frist online verlängern |
| Mai–August | Stufe 2; Q2 fällig 29.8. (Sonntag) → 30.8.2027 |
| September–November | Stufe 3; Gegenrechnung Q1–Q3; Q3 fällig 29.11.2027 |
| Dezember | Inventar planen |
| Januar–März 2028 | Inventar 31.12., Stufe 4, Q4 fällig 29.2.2028 |
| **bis 30.6.2028** | Geschäftsbericht 2027 fertig und unterschrieben (OR 958 Abs. 3) |

**Vor Stufe 1:** ☐ Treuhänder mit Auftrag ☐ MWST-Nummer im ERP ☐ Zugang «MWST-Abrechnung pro» (Brief mit Code) ☐ 400 oder 405 je
Kostenart bestätigt ☐ Antworten zu den drei Punkten in §5.
**Vor Stufe 2:** ☐ Geschäftsjahr und erster Abschluss (Statuten) ☐ Kaufpreis: Maschinen, Fahrzeuge, Lager, Goodwill, Zahlungsplan
☐ Darlehen ☐ camt.053 von Konto und möglichst Kreditkarte ☐ privat bezahlte Gründungskosten.
**Vor Stufe 3:** ☐ Kontenplan und Übersetzung freigegeben ☐ Importformat des Treuhänders.
**Vor Stufe 4:** ☐ gezähltes Inventar ☐ Regeln für angefangene Arbeiten, Garantie, Warenreserve.

## 8 Die fünf Entscheide

| # | Frage | Varianten | Empfehlung und Grund |
|---|---|---|---|
| **1** | Wer führt, wer schliesst ab? | a) Nur Export, Treuhänder bucht. **b) ERP führt, Treuhänder prüft den Abschluss.** c) Alles selbst | **b.** Löst auch den offenen Widerspruch aus E14 («ohne externen Treuhänder»): mindestens der **erste** Abschluss wird geprüft, wegen Gründung und Übernahme. Danach neu entscheiden |
| **2** | MWST-Rhythmus | **a) vierteljährlich.** b) jährlich mit 3 Raten. c) Saldosteuersatz statt effektiv | **a.** Neue Firma mit Anschaffungen: Vorsteuer kommt schneller zurück, Fehler fallen früh auf. b ist weniger Arbeit, aber zeigt Fehler erst nach einem Jahr; später möglich, wenn alles pünktlich war (MWSTV 76b). c wäre am einfachsten, aber ohne Abzug der Vorsteuer; danach drei Jahre gebunden an effektiv, wenn man die Frist verpasst (MWSTV 78). **Für 2027 gehen b und c nur innert 60 Tagen nach Zustellung der Nummer** (MWSTV 76a, 78). Kurze Rechnung c gegen effektiv vom Treuhänder lohnt sich |
| **3** | Gegenrechnung 2027 | **a) Treuhänder liest unser Journal je Quartal ein.** b) wir laden es in Banana (CHF 179). c) keine | **a**, sonst b. Nicht c: Vor Stufe 3 fehlt sonst ein Hauptbuch, und das ist Pflicht (OR 957a, GeBüV 1) |
| **4** | Lieferanten bezahlen | a) jetzt bauen. **b) bei Bedarf** | **b.** Wenig Rechnungen, eine zweite Person fehlt |
| **5** | Wer sieht die Bücher? | **a) nur Admin, Treuhänder bekommt das Paket.** b) eigenes Login für den Treuhänder. c) auch das Büro | **a.** Lohnschutz bei wenigen Personen; ein Login heisst neue Rolle und neue Angriffsfläche. b, wenn der Treuhänder monatlich mitarbeitet |

## 9 Abhängigkeiten und Unsicheres
- **Runde T** beantwortet TH1–TH18 (Steuerpunkt, Teilgutschrift, Stornogebühr, Kurs, 400/405). Ihre Antworten gelten vor diesem Plan.
- Der Bauplan legte B1–B6 auf ab Q3 2027. Dieser Plan zieht MWST und Export (B3, B1) **vor**, die Bank (B4) vor die Konten (B2),
  den Kreditorenlauf ans Ende, das Archiv (B6) verteilt.
- **Nicht belegt oder unsicher:** Treuhandkosten | CashCtrl-Preis | Nutzungsrecht am Kontenrahmen | MWST auf Stripe-Gebühren | langes erstes
  Geschäftsjahr | camt.053 der UBS für die Kreditkarte | Ziffer für Schadenersatz | Zahl der Buchungen pro Jahr.

## 10 Quellen (selbst gelesen, ausser anders vermerkt)
- MWSTG SR 641.20, fedlex.admin.ch/eli/cc/2009/615/de: Art. 16, 18, 28, 32, 35, 35a, 37, 38, 39, 40, 41, 42, 70–72, 86, 86a, 96, 98
- MWSTV SR 641.201 (Fassung 1.1.2027), fedlex.admin.ch: Art. 45, 76a–76d, 78, 79, 102, 122, 123, 126, 128, 129
- OR SR 220, fedlex.admin.ch/eli/cc/27/317_321_377/de: Art. 725a, 727a, 754, 810, 818, 820, 827, 957–960e
- GeBüV SR 221.431, fedlex.admin.ch/eli/cc/2002/216/de (Fassung 1.1.2013): Art. 1–10
- ESTV: estv.admin.ch/de/mwst-online-abrechnen | …/mwst-jaehrliche-abrechnung-2025 | …/mwst-jahresabstimmung | …/mwst-fristverlaengerung-einreichung-abrechnung
- eCH-0217 V2.0.0: ech.ch/de/ech/ech-0217/2.0.0 (Spezifikation, Schema, Beispiel)
- Schulkontenrahmen KMU: kmu.admin.ch/dam/de/sd-web/Q2HAXEngBfiW/schulkontenrahmen-kmu.pdf
- Preise: bexio.com/de-CH/pakete-preise | banana.ch/de/prices | arcon.ch (Preisliste AbaWeb 2026) | Stripe-Gebühr stripe.com/de-ch/payments/pricing (**nur über Suche**)
- Schnittstellen: docs.bexio.com | docs.stripe.com/reports/balance-transaction-types (Gebühr und Auszahlung als eigene Bewegungen)
