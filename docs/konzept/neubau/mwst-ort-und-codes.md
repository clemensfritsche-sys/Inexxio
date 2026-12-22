# MWST: Ort der Leistung und Steuercodes – finale Antworten (Gremium 20.12.2026)

Quelle: Expertengremium (Treuhand MWST, Zoll/Export, Steuerberater DE) mit Gegenprüfung, 20.12.2026.
Gilt als Soll für Teil G der E5 Runde 2. Entscheide des Inhabers dazu: `e5-runde2-entscheide.md` §H.

## 1. Arbeiten an Gegenständen = Lieferung
Service, Reparatur, Wartung, Kranprüfung, Fahrzeugaufbau, Montage eines gelieferten Krans sind Lieferungen
(MWSTG 3 Bst. d Ziff. 2: «… bloss geprüft, geeicht, reguliert, in der Funktion kontrolliert …»; MWST-Info 06
Teil II Ziff. 1). Ort: wo der Gegenstand bei der Ablieferung ist (7 Abs. 1 Bst. a) bzw. Beginn des Transports
(Bst. b). Dienstleistung (Art. 8) bleibt nur Engineering, Pläne, Beratung, Schulung ohne Lieferung. Nebenleistungen
(Spesen, Reise, Transport) folgen der Hauptleistung (19 Abs. 4).
Deutsches Fahrzeug im Thurgau aufgebaut/repariert: 8.1 %, befreit nur bei direkter Ausfuhr mit Nachweis (23 Abs. 2
Ziff. 1/3; auf eigenen Rädern innert 48 h nach Übergabe, MWST-Info 04 Ziff. 8.2.2.3, MBI 05 Ziff. 7).

ERP: Positionsarten `goods` Ware · `work` Arbeit an einem Gegenstand (Pflichtfeld «Ort der Arbeit»: Werkstatt CH ·
beim Kunden = Land der Lieferadresse) · `service` Dienstleistung. Büsingen (PLZ 78266) und LI = Inland.
`work` in CH für Kunden im Ausland mit `export`: Ausfuhrnachweis Pflicht + Hinweis zur 48-h-Regel.

## 2. Montage in DE/AT
Nebenleistung (nur aufstellen, anschliessen, Probelauf) → `export`, Ziff. 220. Werklieferung (eingebaut, angepasst,
Abnahme vor Ort: Heukrananlage, fest montierter Kran, Aufbau beim Kunden) → `abroad` für alle Positionen, Ziff. 221
(MWST-Info 06 Ziff. 2.3, 3.1, 3.3; getrennte Rechnung ändert nichts). DE: Kunde Unternehmer/Landwirt schuldet
(§ 13b Abs. 2 Nr. 1, Abs. 5, 7, 8 UStG), Vermerk § 14a Abs. 5 «Steuerschuldnerschaft des Leistungsempfängers».
AT: § 19 Abs. 1 UStG, § 11 Abs. 1a: UID des Kunden Pflicht. Privatkunde in DE/AT oder DDP bei Ware → INEXXIO
müsste sich dort registrieren → Halt.

> **Seit 22.12.2026** drei Arten der Montage statt zwei, dazu «nur geliefert», wenn sie im Warenpreis stecken könnte:
> `docs/history/2026-12-22-montage-de-at.md`, `backend/tests/money_cases/mwst_soll.md`. Das Folgende ist der erste Stand.

ERP: Pflichtwahl ohne Vorgabe an jedem Auftrag mit Montage ausserhalb CH («nur aufstellen, anschliessen, Probelauf»
→ `export` · «eingebaut, angepasst oder Abnahme vor Ort» → `abroad`). Halt + Aufgabe `money-register`
«Registrierung DE/AT nötig» bei Privatkunde DE/AT mit `abroad`/`work` beim Kunden und bei DDP mit Ware nach DE/AT
(Hinweis: DAP statt DDP). Halt in AT ohne UID; in DE Steuernummer/Unternehmerbescheinigung verlangt.
Aufgabe Ausfuhrnachweis Material («franko Grenze»).

## 3. Stornogebühr
Mit AGB-Klausel: pauschale Annullierungsentschädigung = Schadenersatz, nicht steuerbar (MWST-Info 04 Ziff. 3.8.2.1;
MWSTG 18 Abs. 2 Bst. i). Vergütung des Geleisteten und einvernehmliche Auflösung = Entgelt (Ziff. 3.8.1).
Zwei Arten: «Vergütung erbrachter Leistung» (Code der Leistung) · «Annullierungsentschädigung (AGB Ziff. 12.2)»
Code `damages` (keine MWST, kein Vermerk; Ziffer 910 – nachzuprüfen). `damages` nur wählbar, wenn die AGB-Fassung
der angenommenen Offerte (`offers.terms_document_id`) die Klausel hat; sonst Abweisung mit Satz. Nicht bei
Privatkunden in der EU während einer Widerrufsfrist; nicht für reine Aufträge (OR 404).
AGB-Klausel (Inhaber 20.12.2026: so, mit 10 %):
> 12.2 Rücktritt vor Fertigstellung. Tritt der Kunde nach der Auftragsbestätigung und vor der Ablieferung vom
> Vertrag zurück, schuldet er a) die Vergütung der bis zum Rücktritt geleisteten Arbeit sowie des für ihn
> beschafften oder bearbeiteten Materials zu den Ansätzen der Offerte; das Material wird ihm auf Verlangen
> ausgehändigt; und b) eine Annullierungsentschädigung von 10 % des Nettopreises der nicht ausgeführten Leistungen.
> Dem Kunden steht der Nachweis offen, dass INEXXIO kein oder ein geringerer Schaden entstanden ist; der Nachweis
> eines höheren Schadens bleibt INEXXIO vorbehalten. Buchstabe b gilt nicht für Aufträge, die jede Partei jederzeit
> widerrufen kann (Art. 404 OR), und nicht während eines gesetzlichen Widerrufsrechts.
Mahngebühr (AGB Ziff. 6, CHF/EUR 20): bleibt in den AGB als Möglichkeit; das ERP mahnt ohne Gebühr (Inhaber 20.12.2026, §H).

## 4. Schlussrechnung und Quittung
U7 richtig: Total je Satz, Abzug je früherer Rechnung netto + Steuer je Satz, Rest = Steuer gesamt − Steuer der
Abzüge (nicht neu gerechnet). Anzahlungsrechnung zählt in der Periode ihres Datums (MWSTG 40 Abs. 1 Bst. b).
Quittung (`payments._receipt`) genügt MWSTG 26 nur mit Leistungsbeschreibung: Pflichtzeile «Für: <Titel> gemäss
Offerte <Nr> vom <Datum>», Faden um die Offerte; mehrere Sätze im Verhältnis der Offerte; bei `export`/`abroad`
keine Steuer + Pflichtsatz. Vorauszahlung auf befreite Leistung: keine Steuer (40 Abs. 1 Bst. c).

## 5. Ausfuhrnachweis fehlt
Dann 8.1 % aus dem Betrag «im Hundert» (8.1/108.1). Aufgabe `money-export-proof` ab der Rechnung bis Dokument im
Feld «Ausfuhrnachweis» (Originaldatei, Nummer und Datum). EXW: Hinweis «Kopie der Ausfuhrverfügung anfordern –
INEXXIO als Versender». Korrektur spätestens nach MWSTG 72.

## 6. Kurs 2027
ESTV-Monatsmittel für die ganze Periode, auch Vorsteuer. Gutschrift zum Kurs der Rechnung (automatisch erlaubt).
CHF netto je Satz und CHF MWST je Satz je round(×Kurs; 0.01). Aufgabe ab dem 25. Vermerk «ESTV-Monatsmittelkurs
gültig für MM.JJJJ: 1 EUR = x.xxxxx CHF».

## 7. Geschenke
500 je Person und Jahr, Einstand ohne MWST; Muster und Werbegeschenke zählen nie. Über 500: Aufgabe `money-gift`
«unternehmerischen Grund belegen oder Vorsteuer korrigieren (Ziff. 415)»; Korrektur = Vorsteuer auf Einstand
(+33 % bei Eigenherstellung, MWSTV 69 Abs. 3).

## Steuercodes
| Code | Satz | Ziffer | Pflichtsatz |
|---|---|---|---|
| normal | 8.1 % | 200/303 | – |
| reduced | 2.6 % | 200/313 | – |
| lodging | 3.8 % | 200/343 | – (nicht angeboten) |
| export | 0 % | 200/220 | «Steuerfreie Ausfuhr (Art. 23 Abs. 2 MWSTG)» + Nachweis |
| abroad (neu) | 0 % | 200/221 | «Ort der Lieferung im Ausland (Art. 7 Abs. 1 Bst. a MWSTG) – in der Schweiz nicht steuerbar.» + bei Unternehmern DE/AT «Steuerschuldnerschaft des Leistungsempfängers» und UID |
| reverse | 0 % | 200/221 | «Steuerschuldnerschaft des Leistungsempfängers» (+ AT UID) |
| outside | 0 % | 200/221 | «Ort der Dienstleistung im Ausland (Art. 8 MWSTG) – nicht im Inland steuerbar» |
| damages (neu) | – | 910 (prüfen) | kein MWST-Vermerk |
| none | – | – | nur Lieferantenrechnungen |

## Entscheidungstabelle
| Position | Wo / wohin | Kunde | Code |
|---|---|---|---|
| Ware, Arbeit, Montage | CH, LI, Büsingen | alle | normal |
| Ware | Versand ins Ausland, direkte Ausfuhr | alle (nicht DDP) | export + Nachweis |
| Ware mit DDP | DE/AT | alle | Halt money-register |
| Arbeit in der Werkstatt CH | bleibt in CH | alle | normal |
| dasselbe | direkt ausgeführt | alle | export + Nachweis |
| Montage nur aufstellen/anschliessen/Probelauf | DE/AT | alle | export (ganzer Auftrag) |
| Werklieferung, Arbeit beim Kunden, Kranprüfung vor Ort | DE/AT | Unternehmer/Landwirt | abroad |
| dasselbe | DE/AT | privat | Halt money-register |
| Dienstleistung | Empfänger CH | alle | normal |
| dasselbe | Empfänger Ausland | Unternehmer | reverse |
| dasselbe | Empfänger Ausland | privat | outside (Grundstück DE/AT: Halt) |
| Spesen, Reise, Transport | wie Hauptleistung | – | Code der Hauptleistung |
| Annullierungsentschädigung AGB 12.2 | – | – | damages |
| Vergütung erbrachter Leistung beim Storno | – | – | Code der Leistung |

## Ein menschlicher Treuhänder einmal abnicken
1. Werklieferung oder Nebenleistung je Produkttyp (v. a. Schwenkkran auf bestehendem Fundament).
2. Zollweg beim Fahrzeugaufbau (aktive Veredelung oder freier Verkehr, Automobilsteuer).
3. DE/AT: Bauabzugsteuer/Freistellung § 48b EStG beim Heukran, Registrierung bei Privatkunden.
Nicht nachgelesen (vor Umsetzung prüfen): UStAE 3.12 Abs. 4, § 48 EStG, §§ 59 ff. UStDV, UStG AT § 19 Abs. 1 UAbs 2,
Ziffer 910, Finanzamt Konstanz, Automobilsteuer, Grundlage «Einstand ohne MWST» bei 500.
