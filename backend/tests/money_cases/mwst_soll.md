# MWST-Soll – das Geld-Wissen der alten Beleg-Tests

Etappe E0 (`docs/konzept/neubau/bauplan.md`, Zeile «Tests: MWST-Soll herausschreiben»). Herausgezogen
aus `test_voucher_module`, `test_zahlung_ablauf` und dem alten Beleg, bevor der alte Kern fiel.

- **Maschinenlesbar:** `mwst_soll.json` (dieselben Fälle, dieselben Zahlen).
- **Gefahren von:** `test_mwst_soll.py` über EINE Funktion `rechne(fall)`. Die Anbindung
  ist `neu.py` (gegen `domain/money`, reine Funktionen, keine Datenbank).
- **Befund 3:** `test_befund3_ausfuhrnachweis.py` (mit Datenbank), erwarteter Fehler bis E5.

Regeln, die für jeden Fall gelten: Positionspreis **netto**, jeder andere Betrag **brutto**. Steuer
**je Satz auf der Summe** gerundet, **kaufmännisch** (halber Rappen auf), auf die kleinste Einheit der
Währung. Eine Währung je Vorgang. Toleranz 0.05 – darunter gilt eine Forderung als beglichen.

## Rechnungen (Einnahme)

| Fall | Eingabe | Netto je Satz | Steuer je Satz | Summe (netto / Steuer / brutto) | Recht |
|---|---|---|---|---|---|
| `inland_gemischt` | 3 × 320.00 (8.1) · 2 × 45.50 (2.6) · 1 × 180.00 (3.8) · 2 × 500.00 (8.1), Teilbetrag 250.00 | 8.1: 1210.00 · 3.8: 180.00 · 2.6: 91.00 | 98.01 · 6.84 · 2.37 | 1481.00 / 107.22 / 1588.22 | MWSTG 25, 26 Abs. 2 f |
| `rundung_je_satz_auf_der_summe` | 10 × 0.15 (8.1) als einzelne Positionen | 1.50 | 0.12 (je Zeile wären es 0.10) | 1.50 / 0.12 / 1.62 | Rundung je Satz auf der Summe |
| `rundung_kaufmaennisch` | 1 × 12.50 (2.6) | 12.50 | 0.325 → **0.33** | 12.50 / 0.33 / 12.83 | kaufmännisch, nicht Banker's |
| `export` | Ware, Lieferadresse DE, 3 × 320.00 | Export 0 %: 960.00 | 0.00, Pflichtsatz «Steuerfreie Ausfuhr (Art. 23 Abs. 2 MWSTG)» | 960.00 / 0.00 / 960.00 | MWSTG 23 Abs. 2 Ziff. 1; Satz fest, wählbar nur `export`; erledigt erst mit Ausfuhrnachweis |
| `reverse_charge` | Dienstleistung, Firma mit Sitz DE, 4 × 150.00 | Reverse Charge 0 %: 600.00 | 0.00, «Steuerschuldnerschaft des Leistungsempfängers» | 600.00 / 0.00 / 600.00 | MWSTG 8 Abs. 1 |
| `nicht_im_inland_steuerbar` | Dienstleistung, Privatperson DE, 2 × 200.00 | 0 %: 400.00 | 0.00, «Ort der Dienstleistung im Ausland (MWSTG Art. 8 Abs. 1) – nicht im Inland steuerbar» | 400.00 / 0.00 / 400.00 | MWSTG 8 Abs. 1, keine MWST-Nr. nötig (V1) |
| `dienstleistung_sitz_im_inland` | Dienstleistung, Lieferadresse DE, Sitz CH, 1 × 1000.00 (8.1) | 1000.00 | 81.00; wählbar normal · reduziert · Beherbergung | 1000.00 / 81.00 / 1081.00 | Dienstleistung folgt dem Sitz |
| `proforma` | Ware DE, 2 × 0.00 | – (Positionen über null zählen) | – | 0.00 / 0.00 / 0.00, Papier **«Proforma-Rechnung»** | T3 Nr. 34; Wert für den Zoll steht auf dem Papier (nicht in dieser Tabelle) |
| `fremdwaehrung_eur` | Ware DE, EUR, 3 × 299.95 | Export: 899.85 EUR | 0.00 | 899.85 / 0.00 / 899.85 | eine Währung je Vorgang; **kein Kurs** im alten Kern (Befund 5, M18) |
| `fremdwaehrung_ohne_nachkommastellen` | Dienstleistung, Firma JP, JPY, 2 × 15000 | Reverse Charge: 30000 | 0 | 30000 / 0 / 30000 (ohne «.00») | ISO 4217 |

## Ort der Leistung – die Entscheidungstabelle (E5 Runde 2, G, `domain/vat_place.decide`)

Soll: `docs/konzept/neubau/mwst-ort-und-codes.md`, Inhaber H3. Je Position die Art (Ware · Arbeit an einem
Gegenstand mit **Ort der Arbeit** · Dienstleistung = «nur Planung, Beratung, Schulung»); im Inland (Lieferadresse
**und** Sitz) ist eine Arbeit ohne Ort richtig, mit Bezug zum Ausland hält sie, bis «Wo und woran?» beantwortet ist
(R1 Korrekturen, Inhaber 20.12.2026); Spesen, Reise und Transport bekommen die Art der
Hauptleistung. Inland = CH, LI und Büsingen (DE 78266). Die Montage ist **eine Frage ohne Vorgabe**, sobald Ware ins
Ausland geht; die Antwort gilt für alle Waren und Arbeiten des Auftrags (22.12.2026, UStAE 3.12 Abs. 4):
«bei uns fertig gebaut und gelaufen, dort nur aufgestellt» (`attach`) → `export` · «erst beim Kunden zusammengebaut,
nicht fest verbunden» (`build`) → `abroad`, in DE/AT ein **Halt** (Montagelieferung: der Kunde schuldet die Steuer
nicht) · «fest mit Boden, Gebäude oder Gerät des Kunden verbunden» (`install`) → `abroad`. Mit Arbeit beim Kunden ist
sie Pflicht; ohne solche Arbeit gibt es dazu «nur geliefert» (`deliver`), und ohne Antwort gilt genau das. Eine
Registrierung in DE/AT ist nicht geplant: was sie verlangte, hält an (Aufgabe `money-register`, nur Admin).
Codes: Inland `normal/reduced/lodging` (wählbar; an einer Ware dazu `rent` «Vermietung», Normalsatz, E15) · `export` (0 %, «Steuerfreie Ausfuhr (Art. 23 Abs. 2
MWSTG)», Ausfuhrnachweis Pflicht – ohne ihn 8.1 % im Hundert, keine Umbuchung) · `abroad` (0 %, «Ort der
Lieferung im Ausland (Art. 7 Abs. 1 Bst. a MWSTG) – in der Schweiz nicht steuerbar.», Ziffer 221; an ein
Unternehmen in DE/AT dazu «Steuerschuldnerschaft des Leistungsempfängers» und seine UID) · `reverse` ·
`outside` (Dienstleistung). Spalte «Codes» je Position, «/» = wählbar, der erste der Vorschlag.

| Fall | Positionen | Lieferadresse | Käufer | Bedingung | Codes | Halt | Vermerk | Recht |
|---|---|---|---|---|---|---|---|---|
| `ort_ware_inland` | Ware | CH | Firma ohne UID | – | normal/reduced/lodging/rent | – | – | MWSTG Art. 7 Abs. 1 |
| `ort_ware_liechtenstein` | Ware | LI | Firma ohne UID | – | normal/reduced/lodging/rent | – | – | MWSTG Art. 3 Bst. a (Inland mit LI) |
| `ort_ware_buesingen` | Ware | DE 78266 | privat | – | normal/reduced/lodging/rent | – | – | MWSTG Art. 3 Bst. a (Büsingen) |
| `ort_ware_export_dap` | Ware | DE 78462 | Firma DE123456789 | DAP | export | – | – | MWSTG Art. 23 Abs. 2 Ziff. 1; Ausfuhrnachweis Pflicht |
| `ort_ware_export_privat` | Ware | DE | privat | – | export | – | – | MWSTG Art. 23 Abs. 2 Ziff. 1 |
| `ort_ware_ddp_de` | Ware | DE | Firma DE123456789 | DDP | export | **Halt** `incoterm` + Aufgabe `money-register` | – | Inhaber H3; INEXXIO wäre Einführerin (EUSt) |
| `ort_ware_ddp_at` | Ware | AT | Firma ATU12345678 | DDP | export | **Halt** `incoterm` + Aufgabe `money-register` | – | Inhaber H3 |
| `ort_ware_ddp_fr` | Ware | FR | Firma ohne UID | DDP | export | – | – | Inhaber H3 nennt DE/AT |
| `ort_arbeit_bei_inexxio_ch` | Arbeit (bei INEXXIO) | CH | Firma ohne UID | – | normal/reduced/lodging | – | – | MWSTG Art. 7 Abs. 1 |
| `ort_arbeit_bei_inexxio_ausgefuehrt` | Arbeit (bei INEXXIO) | DE | Firma DE123456789 | – | export | – | – | MWSTG Art. 23 Abs. 2 Ziff. 1; 48-h-Regel (MWST-Info 04 Ziff. 8.2.2.3) |
| `ort_montage_ch` | Ware + Arbeit (beim Kunden) | CH | Firma ohne UID | – | normal/reduced/lodging/rent · normal/reduced/lodging | – | – | MWSTG Art. 7 Abs. 1 |
| `ort_montage_de_ohne_wahl` | Ware + Arbeit (beim Kunden) | DE | Firma DE123456789 | – | export · export | **Halt** `assembly` | – | MWST-Info 06 Ziff. 2.3, 3.1, 3.3 |
| `ort_montage_de_aufstellen` | Ware + Arbeit (beim Kunden) | DE | Firma DE123456789 | aufstellen | export · export | – | – | MWST-Info 06 Ziff. 3.1 |
| `ort_montage_de_einbau_firma` | Ware + Arbeit (beim Kunden) | DE | Firma DE123456789 | Einbau | abroad · abroad | – | «Steuerschuldnerschaft des Leistungsempfängers» | MWSTG Art. 7 Abs. 1 Bst. a; § 13b UStG |
| `ort_montage_de_einbau_privat` | Ware + Arbeit (beim Kunden) | DE | privat | Einbau | abroad · abroad | **Halt** `business` + Aufgabe `money-register` | – | Inhaber H3 |
| `ort_montage_de_bau_firma` | Ware + Arbeit (beim Kunden) | DE | Firma DE123456789 | Zusammenbau dort | abroad · abroad | **Halt** `assembly` + Aufgabe `money-register` | «Steuerschuldnerschaft des Leistungsempfängers» | UStAE 3.12 Abs. 4 Satz 5, 6 |
| `ort_montage_at_bau_firma` | Ware + Arbeit (beim Kunden) | AT | Firma ATU12345678 | Zusammenbau dort | abroad · abroad | **Halt** `assembly` + Aufgabe `money-register` | «Steuerschuldnerschaft des Leistungsempfängers» | § 3 Abs. 7, § 19 Abs. 1 UStG AT |
| `ort_montage_fr_bau_firma` | Ware + Arbeit (beim Kunden) | FR | Firma ohne UID | Zusammenbau dort | abroad · abroad | – | – | MWSTG Art. 7 Abs. 1 Bst. a |
| `ort_montage_de_nur_geliefert_mit_arbeit` | Ware + Arbeit (beim Kunden) | DE | Firma DE123456789 | nur geliefert | export · export | **Halt** `assembly` | – | widerspricht sich |
| `ort_ware_de_nur_geliefert` | Ware | DE | Firma DE123456789 | nur geliefert | export | – | – | MWSTG Art. 23 Abs. 2 Ziff. 1 |
| `ort_ware_de_montage_im_preis_einbau` | Ware (Montage im Preis) | DE | Firma DE123456789 | Einbau | abroad | – | «Steuerschuldnerschaft des Leistungsempfängers» | UStAE 3.12 Abs. 4 Satz 6; § 13b UStG |
| `ort_ware_de_montage_im_preis_bau` | Ware (Montage im Preis) | DE | Firma DE123456789 | Zusammenbau dort | abroad | **Halt** `assembly` + Aufgabe `money-register` | «Steuerschuldnerschaft des Leistungsempfängers» | UStAE 3.12 Abs. 4 Satz 5, 6 |
| `ort_pruefung_vor_ort_de_firma` | Arbeit (beim Kunden) | DE | Firma DE123456789 | – | abroad | – | «Steuerschuldnerschaft des Leistungsempfängers» | MWSTG Art. 7 Abs. 1 Bst. a; § 13b UStG |
| `ort_arbeit_vor_ort_at_privat` | Arbeit (beim Kunden) | AT | privat | – | abroad | **Halt** `business` + Aufgabe `money-register` | – | Inhaber H3 |
| `ort_arbeit_vor_ort_at_ohne_uid` | Arbeit (beim Kunden) | AT | Firma ohne UID | – | abroad | **Halt** `uid` | «Steuerschuldnerschaft des Leistungsempfängers» | § 11 Abs. 1a UStG AT |
| `ort_arbeit_vor_ort_at_firma` | Arbeit (beim Kunden) | AT | Firma ATU12345678 | – | abroad | – | «Steuerschuldnerschaft des Leistungsempfängers» | § 19 Abs. 1 UStG AT |
| `ort_dienstleistung_ch` | DL | DE, Sitz CH | Firma ohne UID | – | normal/reduced/lodging | – | – | MWSTG Art. 8 Abs. 1 |
| `ort_dienstleistung_de_firma` | DL | DE | Firma DE123456789 | – | reverse | – | – | MWSTG Art. 8 Abs. 1 |
| `ort_dienstleistung_de_privat` | DL | DE | privat | – | outside | – | – | MWSTG Art. 8 Abs. 1 |
| `ort_dienstleistung_at_ohne_uid` | DL | AT | Firma ohne UID | – | reverse | **Halt** `uid` | – | § 11 Abs. 1a UStG AT |
| `ort_spesen_folgen_der_hauptleistung` | Arbeit (beim Kunden) + Arbeit (beim Kunden) | DE | Firma DE123456789 | – | abroad · abroad | – | «Steuerschuldnerschaft des Leistungsempfängers» | MWSTG Art. 19 Abs. 4 (Nebenleistung teilt das Los der Hauptleistung) |
| `ort_arbeit_inland_ohne_ort` | Arbeit | CH | Firma ohne UID | – | normal/reduced/lodging | – | – | MWSTG Art. 7 Abs. 1, Art. 8 Abs. 1 |
| `ort_arbeit_ausland_ohne_ort_haelt` | Arbeit (ohne Antwort) | DE | Firma DE123456789 | – | export | **Halt** `lines.0.work_place` «Wo und woran?» | – | MWSTG Art. 7 / Art. 8 |
| `ort_sitz_ausland_lieferung_ch` | Arbeit (bei uns) + Planung + Arbeit (ohne Antwort) | CH, Sitz DE | Firma DE123456789 | – | normal/reduced/lodging · reverse · normal/reduced/lodging | **Halt** `lines.2.work_place` | – | MWSTG Art. 7 Abs. 1, Art. 8 Abs. 1 |

## Lieferantenrechnung (Ausgabe) – ohne gedruckte Steuer, wählbar nach dem Sitz

Art `lieferant` (`neu._lieferant`): Nennt das Papier keine Steuer, ist sie Netto × Satz, gerundet. Der Satz folgt dem
Sitz des Lieferanten.

| Fall | Eingabe | Wählbar | Netto | Steuer |
|---|---|---|---|---|
| `lieferantenrechnung_inland` | CH, 395.00 netto (427.00 brutto), 8.1 | normal · reduziert · Beherbergung · ohne MWST | 395.00 | 32.00 |
| `lieferantenrechnung_glatt` | CH, 1000.00 netto (1081.00 brutto), 8.1 | dito | 1000.00 | 81.00 |
| `lieferantenrechnung_ausland` | DE, Ware 250.00 EUR, ohne MWST | nur «Ohne MWST» (Einfuhr-/Bezugsteuer separat) | 250.00 | 0.00 |

## Saldo, Ausgleich, Skonto

`offen = Rechnung − gutgeschrieben + behalten − bezahlt − ausgebucht`.

| Fall | Rechnung | Geld | Offen / Zustand | «Rest ausgleichen» | Danach | Recht |
|---|---|---|---|---|---|---|
| `ausbuchung` | 1037.76 (3 × 320.00 zu 8.1) | 1037.34 bezahlt | 0.42 / teilweise | Ausbuchung, **Grund Pflicht** | 0.00 / beglichen | Entgeltsminderung MWSTG 41 |
| `ueberzahlung` | 1037.76 | 1091.84 bezahlt | −54.08 / überzahlt | Überzahlung behalten (+54.08), kein Grund | 0.00 / beglichen | Entgelt MWSTG 24 |
| `innerhalb_toleranz` | 1037.76 | 1037.72 bezahlt | 0.04 / beglichen | nichts | – | Toleranz 0.05 |
| `skonto_saldo` | 1594.00 (1000.00 zu 8.1 + 500.00 zu 2.6) | 1562.12 bezahlt (−2 %) | 31.88 / teilweise | Ausbuchung, Grund «Skonto» | 0.00 / beglichen | MWSTG 41 |
| `skonto_je_satz` (**nur Soll**, M14) | wie oben, Skonto 2 % | – | – | Minderung je Satz: 8.1: 20.00 netto / 1.62 Steuer · 2.6: 10.00 / 0.26 → 31.88 | – | MWSTG 41: die Minderung mindert die Steuer ihres Satzes. **Der alte Kern rechnet das nicht** (eine Ausbuchung ist ein Betrag, «die Steuer rechnet die Buchhaltung») → erwarteter Fehler bis E2 |

## Gutschrift (Storno nach der Rechnung) – seit E5a im Neubau (`neu.py`)

Die Gutschrift umfasst die ganze Rechnung abzüglich der Gutschriften, die sie schon minderten – **je Satz,
Netto und Steuer je für sich** (`money.credit_left`); eine Gutschrift über mehr als den Rest wird
abgewiesen, der Satz nennt den Rest. Die früheren Gutschriften gehören zum Beleg (E5a, die Fussnote des
alten Kerns entfällt). Was zu viel bezahlt ist, geht als **Rückzahlung** zurück (`refund`).

| Fall | Rechnung | Frühere Gutschrift | Gutschrift je Satz | gutgeschrieben | Offen / Zustand | Nach Rückzahlung |
|---|---|---|---|---|---|---|
| `gutschrift_ganze_rechnung` | 1037.76 (960.00 zu 8.1), 500.00 bezahlt | – | 8.1: 960.00 / 77.76 | 1037.76 | −500.00 / überzahlt | 0.00 / beglichen |
| `gutschrift_rest_je_satz` | 318.80 (200.00 zu 8.1 + 100.00 zu 2.6) | 50.00 zu 8.1 (54.05) | 8.1: 150.00 / 12.15 · 2.6: 100.00 / 2.60 | 264.75 | 0.00 / beglichen | – |
| `gutschrift_nie_unter_null` | 102.60 (100.00 zu 2.6) | 150.00 zu 2.6 | – | – | **abgewiesen**: «Gutschreibbar sind noch CHF 100.00 netto zu 2.6 % (102.60 brutto).» | – |

**Je Position** (`gutschrift_position`, `money.line_credit` → `money.credit_rows`): Menge oder Betrag netto,
höchstens der Rest der Position; erreicht das Netto eines Satzes den Rest, ist die Steuer genau der Rest.

| Fall | Rechnung | Gutschriften | Ergebnis |
|---|---|---|---|
| `gutschrift_teil_position` | 1131.13 (3 × 320.00 zu 8.1 + 2 × 45.50 zu 2.6) | Position 1, Menge 1 | 8.1: 320.00 / 25.92 = 345.92; offen 785.21 / teilweise |
| `gutschrift_rundung_rest` | 1.19 (2 × 0.55 zu 8.1 = 1.10 / 0.09) | Position 1 je 1 Stück, zweimal | erste 0.55 / 0.04, zweite 0.55 / **0.05** (der Rest); offen 0.00 |
| `gutschrift_nie_mehr` | wie `teil_position` | danach Position 1, Menge 3 | **abgewiesen**: «Position 1 «Kran»: gutschreibbar sind noch 2 Stk, 640.00 netto zu 8.1 %.» |

**Storno** (`storno`): die Anzahlungsrechnung ganz gutgeschrieben, die Stornogebühr eine eigene Rechnung.

| Fall | Eingabe | Ergebnis |
|---|---|---|
| `storno_nach_anzahlung` | 10'000.00 netto zu 8.1; Anzahlung 30 % = 3'243.00 bezahlt; Gebühr 500.00 zu 8.1 | Gutschrift 3'000.00 / 243.00; Gebühr 500.00 / 40.50 = 540.50; offen −2'702.50 / überzahlt; Rückzahlung → 0.00 / beglichen |
| `storno_schadenersatz` | wie oben, die Gebühr 500.00 als Schadenersatz (Annullierungsentschädigung nach AGB) | Gutschrift 3'000.00 / 243.00; Gebühr «Annullierungsentschädigung» 500.00 / 0.00 = 500.00, ohne Zeile MWST und **ohne Vermerk** (kein Entgelt, MWSTG Art. 18 Abs. 2 Bst. i; Code `damages`, in der Abrechnung Ziffer 910 – nachzuprüfen); immer wählbar (die Prüfung der AGB-Ziffer ist entfernt, Inhaber 20.12.2026); offen −2'743.00 / überzahlt; Rückzahlung → 0.00 / beglichen |

## Mahnung – seit E5a im Neubau (`money.next_reminder`)

Drei Stufen (Zahlungserinnerung · 2. Mahnung · Letzte Mahnung), von Hand, **keine Gebühr, kein
Verzugszins**; der Satz nennt den offenen Betrag. Gemahnt wird nur, was wir stellen. Jede Mahnung setzt
eine neue Frist (ihr Tag + 10); die nächste Stufe geht **ab dem Tag nach dieser Frist** – wie die erste ab
dem Tag nach «Zahlbar bis».

| Fall | Fällig | Gemahnt | Offen | Nächste Stufe |
|---|---|---|---|---|
| `mahnung_erste_stufe` | vor 15 Tagen | – | 1000.00 (37.76 bezahlt) | 1 «Zahlungserinnerung», ab Tag nach Fälligkeit (vor 14 Tagen) |
| `mahnung_zweite_stufe` | vor 20 Tagen | vor 3 Tagen (Frist in 7 Tagen) | 1037.76 | 2 «2. Mahnung», **in 8 Tagen** (E5a: Frist + 1; vorher «in 7») |
| `mahnung_nach_der_letzten` | vor 40 Tagen | vor 35, 25, 5 Tagen | 1037.76 | keine |
| `mahnung_nicht_faellig` | in 5 Tagen | – | 1037.76 (offen) | keine |
| `mahnung_lieferantenrechnung` | vor 40 Tagen, Ausgabe | – | 1037.76 (überfällig) | keine – dort zahlen wir |

## Währung und Kurs (E5b) – seit E5b-1 im Neubau (`money.to_chf` · `spread_chf` · `bank_rate`, `services/fx`)

Verkauft wird in CHF oder EUR (die Währung aus dem Land der Rechnungsanschrift, änderbar bis zum ersten Papier).
Jedes Geldereignis in EUR trägt seinen Kurs (Monatsmittel der ESTV, bei einer Zahlung der Betrag der Bank), jede
Zeile ihre Franken (`net_chf` · `tax_chf`, kaufmännisch gerundet). Eine Gutschrift nimmt den Kurs ihrer Rechnung.
**Wo mit dem Geld die Steuer entsteht** (Vorauszahlung vor der Rechnung mit Steuer, MWSTG 40 Abs. 1 Bst. c), gilt der
Kurs der ESTV, nie der der Bank (MWSTV 45 Abs. 1, 3, 5); ihre Gutschrift nimmt den Kurs der Quittung (MWST-Info 07
Ziff. 1.3.2.2). Der Betrag der Bank bleibt im Ereignis (`chf`), die Differenz ist eine Kursdifferenz.
Fehlt der Kurs des Monats, hält das Papier mit Satz, und der Admin hat die Aufgabe `money-rate:<Währung>:<Monat>`.
Gefahren rein über `neu.py` (Art `kurs`); die Wege am Auftrag (Aufgabe Ausfuhrnachweis, Halt, Bankdatei, Karte)
prüft `tests/test_kurs.py`.

| Fall | Eingabe | Ergebnis |
|---|---|---|
| `kurs_export_eur` | Ware DE, EUR, 3 × 299.95, Kurs März 0.94000 | Export 0 %: 899.85 / 0.00 EUR; CHF 845.86 / 0.00; Pflichtsatz Ausfuhr; Papier «Kurs 0.94000 CHF/EUR \| ESTV-Monatsmittel 03.2027» (die Aufgabe Ausfuhrnachweis: `test_ort_der_leistung.py`) |
| `kurs_eur_mit_mwst` | Ware CH, Beleg EUR gewählt, 1 × 1000.00 (8.1), Kurs 0.94000 | 1000.00 / 81.00 EUR; CHF 940.00 / **76.14**; Papier «MWST 8.1 % in CHF 76.14» |
| `kurs_rundung` | Steuer 12.35 EUR, Kurs 0.93456 | CHF 11.54 (11.541816, kaufmännisch) |
| `kurs_gutschrift_rechnung` | Rechnung März (0.94000), Gutschrift April (0.93000) über 500.00 netto (8.1) | 500.00 / 40.50 EUR; CHF **470.00 / 38.07** (Kurs der Rechnung) |
| `kurs_zahlung_bank` | Rechnung 899.85 EUR; Zahlung 899.85 EUR, gutgeschrieben CHF 838.12 | offen 0.00 / beglichen; Kurs 0.931400 «Bank»; Σ CHF der Zeilen 838.12; keine Kursdifferenz |
| `kurs_fehlt` | Rechnung EUR am 3.5.2027, kein Kurs Mai | **Halt** «Kurs EUR Mai 2027 fehlt – der Admin trägt ihn ein (ESTV-Monatsmittel).», Aufgabe `money-rate:EUR:2027-05` |
| `kurs_anzahlung_schluss` | CH-Kunde in EUR, 10'000.00 netto (8.1); Anzahlung 30 % im Januar (0.95000), Schluss im März (0.94000) | Anzahlung 3'000.00 / 243.00 EUR = CHF 2'850.00 / 230.85; Schluss 7'000.00 / 567.00 EUR = CHF 6'580.00 / 532.98; Σ CHF-Steuer **763.83** (≠ 810.00 × 0.94 = 761.40 – bestätigt, TH7: jede Rechnung zum Kurs ihres Tages, MWSTV 45) |
| `kurs_vorauszahlung_steuer` | CH-Kunde, 1'000.00 netto (8.1) in EUR; 1'081.00 EUR vor der Rechnung im März (0.94000), Bank CHF 1'006.41; zurück im April (0.93000) 317.00, dann 764.00 | Quittung Kurs 0.94000 «ESTV-Monatsmittel», CHF **940.00 / 76.14** (nicht der Bankkurs 0.931000: 931.00 / 75.41); Bankbetrag 1'006.41 im Ereignis; Gutschriften zur Quittung mit **ihrem** Kurs: 275.66 / 22.33, der Rest 664.34 / 53.81 – zusammen genau 940.00 / 76.14 |
| `kurs_vorauszahlung_ausfuhr` | dasselbe als Ausfuhr (0 %), 1'000.00 EUR, Bank CHF 931.00 | keine Steuer, also der Betrag der Bank: Kurs 0.931000 «Bank», CHF 931.00 / 0.00 |
| `kurs_karte_online` | Rechnung 500.00 EUR, Karte online, Kurs März 0.94000 | Kurs 0.94000 «ESTV-Monatsmittel», CHF 470.00 |
| `kurs_karte_ohne_kurs` | wie oben, ohne Kurs März | kein «Mit Karte bezahlen»: der Satz «Kurs EUR März 2027 fehlt …» |

## Zoll, Proforma, Ausfuhrnachweis (E5b-2) – seit E5b-2 im Neubau (Art `zoll`, `neu._zoll`)

Rein über `vat_place.decide` (Code), `money.customs_halt` · `vat_place.incoterm_problem` (Halt mit Feld und
Satz), `money.paper_word`, `money.proforma_rows` (die Proforma bekommt eine Geldzeile `export` 0.00/0.00, D6) und
`money.customs_total`. Die Aufgabe `money-export-proof` und das Papier prüft `test_ort_der_leistung.py`.

| Fall | Eingabe | Soll |
|---|---|---|
| `proforma_zollwert` | Ware DE, 2 × 0.00 «Muster», Zolltarif 8431.10, Ursprung CH, Zollwert 150.00, DAP Konstanz | Papier «Proforma-Rechnung», Geldzeile export 0.00/0.00, «Wert für Zollzwecke» 300.00, kein Zahlteil, Ausfuhrnachweis verlangt |
| `export_ohne_zolltarif` | Ware DE, 1 × 1000.00, ohne Zolltarifnummer | Halt `lines.0.hs_code` «Position 1 «Ware»: Zolltarifnummer fehlt – 6 bis 8 Ziffern, z. B. 8306.29.» |
| `export_ohne_ursprung` | wie oben mit Zolltarif, ohne Ursprung | Halt `lines.0.origin` |
| `export_ohne_lieferbedingung` | Ware DE, Zollangaben da, ohne Incoterm | Halt `incoterm` «Mit Ausfuhr braucht das Papier eine Lieferbedingung mit Ort …» |
| `inland_ohne_zollangaben` | Ware CH, ohne Zolltarif | keine Frage, kein Halt, Rechnung 1000.00 / 81.00, kein Ausfuhrnachweis |

Gegenprobe (gemacht): `money.needs_customs` auf jede Ware → `inland_ohne_zollangaben` rot.

## Lieferantenrechnung (E6) – seit E6-1 im Neubau (Art `lieferant`, `neu._lieferant`)

Wie gedruckt (`money.bill_rows`): Netto je Satz aus den Positionen, die Steuer je Satz die gedruckte – weicht sie
um mehr als 0.05 von der gerechneten ab, ein Hinweis; gebucht wird, was gedruckt ist. Wählbar nach dem Sitz des
Lieferanten (`money.purchase_choices`: Inland normal · reduced · lodging · none, Ausland nur none). Ort, Journal,
Einfrieren des Dokuments und die Dublette prüft `tests/test_ausgaben.py` (am Dienst).

| Fall | Eingabe | Soll |
|---|---|---|
| `lieferant_inland` | CH, 395.00 Kosten zu 8.1 %, gedruckt 32.00 | 395.00 / 32.00, offen 427.00 |
| `lieferant_gedruckte_steuer_still` | wie oben, gedruckt 32.05 | gebucht 32.05, kein Hinweis |
| `lieferant_gedruckte_steuer` | wie oben, gedruckt 32.10 | gebucht 32.10, Hinweis «… weicht um 0.10 ab.» |
| `lieferant_ohne_mwst` | CH, 300.00 ohne MWST | 300.00 / 0.00 |
| `lieferant_steuer_bei_none` | ohne MWST, gedruckt 5.00 | abgewiesen am Feld `taxes.0.tax` |
| `lieferant_ausland_ware_eur` | DE, 1'000.00 EUR Ware, Kurs 0.94 | none 1000.00 / 0.00, CHF 940.00 / 0.00 |
| `lieferant_gutschrift` | −100.00 zu 8.1 %, Grund «Rücksendung» | −100.00 / −8.10 |
| `lieferant_gutschrift_ohne_grund` | wie oben ohne Grund | abgewiesen am Feld `reason` |
| `lieferant_zahlung_eur_chf` | 1'000.00 EUR bezahlt, Bank CHF 938.50 | Kurs 0.938500 (Quelle «Bank»), Σ Franken 938.50 |
| `lieferant_skonto` | 1'081.00 zu 8.1 %, bezahlt 1'059.38 | Ausbuchung 21.62 = 20.00 / 1.62 |
| `lieferant_doppelt` | dieselbe Nummer desselben Lieferanten zweimal | 409 `duplicate` am Feld `number` – nur am Dienst (`test_ausgaben.test_lieferant_doppelt`) |

Gegenprobe (gemacht): `money.PRINTED_TOLERANCE` auf 0 → `lieferant_gedruckte_steuer_still` rot.

## Einfuhr, Bezugsteuer, Einstand (E6-2) – seit E6-2 im Neubau (Arten `einfuhr` · `einstand` · `lieferant`, `neu._einfuhr` · `_einstand`)

Die Einfuhr ist ein eigenes Geldereignis mit der Veranlagungsverfügung: EINE Zeile `import`, Netto 0, Steuer =
Einfuhrsteuer, immer CHF (`money.import_rows`). Die Bezugsteuer wird nie gespeichert (Steuer 0 an der Zeile
`acquisition`), sondern abgeleitet (`money.acquisition_tax`). Der Einstand je Ware ist Netto CHF + Anteil der
Bezugskosten nach Wert, der Rest an die grösste, bei Gleichstand an die erste (`money.landed`).

**Eine falsch gebuchte Einfuhr wird gegengebucht** (22.12.2026, MWST-Info 09: die Vorsteuer folgt der gültigen
Verfügung): mit Grund, genau einmal, am Tag der Verfügung (ist ihr Monat zu, im nächsten offenen); danach ist dasselbe Papier und dieselbe Nummer wieder frei. Eine
Einfuhr mit Minus gibt es nicht. Ist sie schon bezahlt oder ausgebucht, zuerst die Zahlung gegenbuchen (der Satz nennt
sie), sonst stünde Bezahltes ohne Rechnung da. Eine Berichtigung des BAZG mit neuer Verfügung: die alte gegenbuchen,
die neue buchen. Gefahren am Dienst in `tests/test_ausgaben.py`.

**Eine falsch gebuchte Lieferantenrechnung ebenso** (31.12.2026): Gegenbuchung und neue Buchung stehen in
derselben Periode – der des Belegs, ist sie zu, der nächsten offenen –, so zählen Vorsteuer und Bezugsteuer nie zweimal. Ist das Papier selbst falsch, kommt eine Gutschrift des Lieferanten.
Gefahren am Dienst in `tests/test_lieferantenrechnung_gegenbuchen.py` und `tests/test_gegenbuchen_stichtag.py`.

| Fall | Eingabe | Erwartet |
|---|---|---|
| `einfuhr_hubwerk` | Verfügung 82.42; Spediteur Fracht 120.00 Bezugskosten zu 8.1 %, gedruckt 9.72 | Einfuhr `import` 0.00 / 82.42; Spediteur offen **212.14**; Vorsteuer 92.14 |
| `einfuhr_ohne_steuer` | Verfügung mit 0 | abgewiesen am Feld `tax` |
| `einfuhr_mit_minus` | Verfügung mit −82.42 | abgewiesen am Feld `tax` – gegengebucht wird, nie mit Minus |
| `einfuhr_gegengebucht` | 82.42 gebucht, gegengebucht, mit 28.42 neu gebucht; Spediteur wie oben | offen **158.14**; Vorsteuer 38.14 |
| `einstand_hubwerk` | Hubwerk 1'000.00 EUR (0.94), Fracht 120.00, Zoll 0 | Einstand **1'060.00** – die Einfuhrsteuer nicht darin |
| `einstand_verteilt` | Ware 600.00 und 400.00, Fracht 50.00 | **630.00** · **420.00** |
| `einstand_drittel` | 3 × 100.00, Fracht 10.00 | **103.34** · 103.33 · 103.33, Σ 310.00 |
| `einstand_ohne_ware` | Fracht 80.00, keine Ware | kein Einstand, Satz «Bezugskosten ohne Ware – sie gehen in keinen Einstand.» |
| `bezugsteuer_onshape` | Onshape (US) 2'500.00 USD `acquisition`, Kurs 0.88 | 2'500.00 / 0.00 USD, CHF 2'200.00 / 0.00; Bezugsteuer abgeleitet **178.20**; offen 2'500.00 |
| `bezugsteuer_gedruckt` | `acquisition` mit gedruckter Steuer 8.10 | abgewiesen am Feld `taxes.0.tax` |
| `bezugskosten_an_gesellschaft` | Bezugskosten ohne Auftrag | abgewiesen am Feld `lines.0.kind` |
| `fracht_ueber_die_grenze` | Fracht DE–CH 300.00 (Bezugskosten) eines Lieferanten aus DE, ohne MWST | 300.00 / 0.00, keine Bezugsteuer: die Einfuhrfracht ist befreit (MWSTG Art. 23 Abs. 2 Ziff. 5, 45a); bei Bezugskosten steht «Ohne MWST» zuerst, bei Kosten die Bezugsteuer |
| `ware_ausland_bezugsteuer` | Ware aus DE mit `acquisition` | abgewiesen am Feld `lines.0.tax_code` |

Gegenprobe (gemacht): in `money.landed` den Rest nicht an die grösste Ware → `einstand_drittel` rot (103.33 · 103.33 ·
103.33).

## Befund 3 – Aufgabe «Ausfuhrnachweis» verschwindet

Export gestellt und bezahlt, Nachweis fehlt → Leiste «proof», `ours`, Aufgabe `pay:<Beleg>`. Nach 121
Tagen ohne Änderung und ohne Geld-Zeile lässt der Vorfilter `tasks._PAYMENT_CANDIDATES` den Beleg weg:
**die Aufgabe ist fort, der Nachweis fehlt weiter. Bestätigt** (Vorbedingung grün, bei 119 Tagen steht
sie noch da). Soll: eine Aufgabe verschwindet nie still. `xfail(strict)` «Befund 3, behebt E5».

**Im Neubau (E5 Runde 2, G):** die Aufgabe heisst `money-export-proof:<Auftrag>` (Büro, `services/place`) und
steht von der ersten gestellten Rechnung mit Ausfuhr, **ohne Altersfilter**, bis ein Dokument im Feld
«Ausfuhrnachweis» (`money.export_proof`) am Auftrag liegt – geprüft auch nach 200 Tagen
(`test_ort_der_leistung.py`).

## Nicht in der Tabelle (heute nicht als Zahl prüfbar ohne Datenbank)

Wert für den Zoll je Stück (Pflicht nur für eine Warenzeile über null ins Ausland), Zahlungsart Karte
(gebucht nur vom Webhook, zurück nur, was geschuldet ist), Swiss QR-Rechnung, die Nummern
(`<Auftrag>-n`, Gutschrift aus derselben Zählung). Sie stehen in den alten Tests und in CLAUDE.md
(«Zahlung»).
