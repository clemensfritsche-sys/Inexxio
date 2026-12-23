# R12 · Treuhand, Steuer, Revision – Prüfung «Fassung 8»

Stand 18.12.2026 · Konzeptarbeit, Repo nur gelesen. Rollen: **TH** Treuhänder/Steuerberater · **RV** Revisor (Red Team).
Grundlage: CLAUDE.md (Ist), r9-synthese, r9-faelle, r9-projekte, r12-entscheide; Stichproben im Code
(`domain/voucher.py`, `domain/currency.py`, `services/voucher_billing.py`, `services/qrbill.py`).
Mandant: INEXXIO GmbH, TG, ~10 MA, Maschinenbau, Inland + Export. **G1** robust · **G2** einfach · **G3** günstig.

---

## 0 · Das Wichtigste in fünf Sätzen

1. Der **heutige Beleg ist steuerlich erstaunlich sauber** (Art. 26 MWSTG, Steuer je Satz auf der Summe, Gutschrift statt
   Änderung, Ausfuhrnachweis, Leistungsdatum, Log versiegelt) – die Gefahr liegt im **Umbau auf «mehrere Rechnungen je
   Beleg»**: Anzahlung, Schlussrechnung und Storno müssen MWST-technisch genau eine Lesart haben.
2. Die Buchhaltung braucht vom ERP **keine Kontonummern, sondern Tatsachen**: je Geldereignis Gesellschaft, Art
   (Anzahlung · Schluss · Gutschrift · Zahlung …), Steuercode je Satz, Steuerpunkt, Währung + Kurs, Gegenpartei, Beleg-
   Dokument – **lückenlos nummeriert je Gesellschaft** und **nach Periodenabschluss gesperrt**. Das muss jetzt ins Modell.
3. Drei Lücken sind echte Steuerrisiken: **Einfuhr-/Bezugsteuer** (Material aus der EU, Onshape, Google, Anthropic),
   **Montage im Ausland** (Werklieferung = Lieferung im Ausland, ggf. ausländische MWST) und **Incoterm DDP**
   (INEXXIO wird Importeur in der EU). Alle drei gehören vor einen Treuhänder, bevor das erste Exportprojekt läuft.
4. Fassung 8 sagt «Beleg ist ein Ding am Auftrag» – aber **Miete, Versicherung, Fahrzeuge, Software haben keinen Auftrag**.
   Entweder gibt es Kreditoren ohne Auftrag, oder der Zahlungsverkehr lebt an zwei Orten. Offener Widerspruch.
5. **Keine eigene Finanzbuchhaltung bauen.** Empfehlung: jetzt ein sauberes **Buchungsjournal als Export** (Variante C),
   später dieselbe Schnittstelle an Bexio (Variante B), wenn der Treuhänder dort arbeitet.

---

## 1 · Was zwingend ist und im Modell schon stimmt

| Pflicht | Grundlage | Im ERP / Fassung 8 | Urteil |
|---|---|---|---|
| Rechnungsinhalt (Name, Ort, MWST-Nr., Datum, Leistung, Leistungsdatum, Entgelt, Satz, Steuer) | MWSTG 26 | A4-Vorlage, `service_date` aus dem Prozess, Pflichtsatz je 0-%-Fall | ✓ |
| Steuer je Satz auf der Summe, kaufmännisch gerundet | MWST-Info 16 | `vat_split`, `currency.round_to` (HALF_UP), eine Rundungsstelle | ✓ |
| Keine Änderung einer gestellten Rechnung, Korrektur per Gutschrift mit Bezug | MWSTG 26/41, GeBüV 3 | Gutschrift über ganze Rechnung, nennt Original (Nr. + Datum) | ✓ |
| Entgeltsminderung (Skonto, Verlust, Kulanz) mit Grund | MWSTG 41 | Ausbuchung mit Grund, Überzahlung = Entgelt (Art. 24) | ✓ |
| Export 0 % nur mit Ausfuhrnachweis | MWSTG 23 Abs. 2/4 | Veranlagungsverfügung als Pflichtdokument, «erledigt» erst damit | ✓ |
| Dienstleistung ins Ausland nach Empfängerort | MWSTG 8 Abs. 1 | «Reverse Charge» (Firma) / «nicht im Inland steuerbar» (privat) | ✓ (Ausnahmen Abs. 2 s. §2) |
| Unveränderlichkeit, Nachvollziehbarkeit | OR 957a, GeBüV 3–4 | Log append-only per Trigger, Tagessiegel, Soft-Delete, Pflichtfelder nie löschbar | ✓ stark |
| Belegprinzip | OR 957a Abs. 2 Ziff. 2 | Jedes Papier ist ein Dokument; Lieferantenrechnung mit Dokument Pflicht | ✓ |
| Eine Währung je Vorgang, kein erfundener Kurs | – | `currency.py` rechnet bewusst nicht um | ✓ als Haltung, Lücke s. §2.6 |
| QR-Rechnung, pain.001 (Lohn) | SIX IG | SCOR-Referenz, pain.001.001.09 | ✓ |
| Lohn: AHV/ALV/FAK/UVG/BVG/QST, Lohnausweis, Jahreslisten | AHVG, DBG 127 | gebaut (3 A/B) | ✓ |
| Stichtagslisten rekonstruierbar | OR 958c (Inventar) | Bestand/Eigentum sind Ableitungen aus dem Log → jeder Stichtag nachrechenbar | ✓ **echter Vorteil** |

RV: «Die Ereignis-Architektur ist für eine Revision ein Geschenk – jeder Stichtag ist reproduzierbar. Das haben viele
KMU-Systeme nicht.»

---

## 2 · Was fehlt, falsch oder riskant ist

Gewichtung: **H** Steuer-/Haftungsrisiko · **M** Mehraufwand beim Abschluss · **N** nice to have.

### 2.1 MWST

| # | Thema | Befund | Risiko | Lösung im Modell |
|---|---|---|---|---|
| M1 | **Anzahlungsrechnung** | Bei vereinbartem Entgelt entsteht die Steuer **mit der Rechnungsstellung** (MWSTG 40 Abs. 1 lit. a), bei Anzahlung **ohne** Rechnung mit der Vereinnahmung (lit. c). Heute «Vorauszahlung = Zahlungsfrist 0» – der Steuerpunkt liegt dann beim Zahlungseingang, nicht beim späteren Rechnungsdatum. | H | Jede Rechnung trägt **Art** (Anzahlung · Teil · Schluss · Einzel) und **Steuerpunkt**; eine Zahlung vor jeder Rechnung erzeugt einen Steuerpunkt an ihrem Datum (Quittung als MWST-konformes Papier). |
| M2 | **Schlussrechnung mit Abzug** | Zwei zulässige Formen; das Haus braucht **eine**: Schlussrechnung über die **ganze Leistung** mit Steuer je Satz, darunter die Anzahlungen **mit Nummer, Datum, Netto und Steuer** abgezogen → Restbetrag. Sonst doppelt versteuert oder zu wenig. | H | `final = Σ Leistung − Σ Anzahlungsrechnungen (je Satz)`; Invariante: Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung. |
| M3 | Anzahlung, dann Storno | Bezahlte Anzahlungsrechnung + Abbruch → Gutschrift der Anzahlung **und** neue Rechnung Stornogebühr/erbrachte Teilleistung. Fall 6 in r9 nur «wenn die Vorlage es hat». | H | Storno eines Belegs mit Anzahlungen = feste Handlung, nicht Vorlagen-Sache. |
| M4 | Anzahlung zum Export-Satz | 0 % auf die Anzahlung gilt nur, wenn die Ausfuhr später nachgewiesen wird; scheitert sie, ist Inland-Satz geschuldet. | M | Schlussrechnung prüft Nachweis für den ganzen Beleg; ohne Nachweis Aufgabe «Satz berichtigen». |
| M5 | **Satzwechsel** | `VAT_RATES` sind Konstanten ohne Datum. Eine Erhöhung (Finanzierung 13. AHV-Rente, frühestens 2028 – **Stand unsicher**) gilt nach **Leistungszeitraum**, nicht Rechnungsdatum; Anzahlungen spannen über den Wechsel. | H (beim Wechsel) | Sätze **mit Gültigkeit** (`gilt ab`), gewählt nach Leistungsdatum; wie `payroll_federal` je Jahr. Jetzt billig, später teuer. |
| M6 | **Einfuhrsteuer** | Lieferant im Ausland = «Ohne MWST» ✓, aber die **Einfuhrsteuer** kommt mit der Veranlagungsverfügung (Passar/Spediteur, ZAZ) – das ist der Vorsteuerbeleg, und Zoll + Fracht gehören in den **Einstandspreis**. Fehlt ganz. | H | Ausgabe-Beleg kennt «Einfuhr»: Veranlagungsverfügung als Dokument, Einfuhrsteuer (Vorsteuer) und Zoll/Fracht als Zeilen, Bezug auf die Warenlieferung. |
| M7 | **Bezugsteuer** | Dienstleistungen aus dem Ausland (Onshape/PTC, Google Cloud, Anthropic, Stripe, ausl. Ingenieur) → Bezugsteuer Ziff. 383 + Vorsteuer 405 (MWSTG 45). Für Abrechnende **ab dem ersten Franken**. Ob ein Anbieter in CH registriert ist, entscheidet. Heute nur der Satz im Kommentar. | M (meist neutral, aber Formfehler → Busse/Nachbelastung bei Saldosteuer!) | Steuercode «Bezugsteuer» an der Lieferantenrechnung; im Export eigene Zeile. |
| M8 | **Montage im Ausland** | Heukran wird beim Bauern in DE/AT/IT **montiert** = Werklieferung, Ort der Lieferung **im Ausland** (MWSTG 7). Schweizer 0 % ist richtig, aber im Zielland oft **dortige MWST** (DE §13b Reverse Charge, wenn der Bauer Unternehmer ist; sonst Registrierung). Kranbahn mit Fundament = ggf. grundstücksbezogen. «Anschrift entscheidet» deckt das nicht. | H | Am Beleg Ware **mit Montage im Ausland** als eigener Fall (Hinweis auf dem Papier, Aufgabe «Auslands-MWST prüfen»); erst nach TH-Abklärung je Land freischalten. |
| M9 | **Incoterm DDP** | «inkl. Einfuhrsteuer» heisst: INEXXIO ist **Importeur in der EU** → EU-Einfuhrumsatzsteuer, meist Registrierung im Zielland. | H | DDP ins Ausland sperren oder nur mit Bestätigung «Auslandsregistrierung vorhanden». |
| M10 | **Abgeben ohne Preis** | Gleiche Mechanik für Garantie, Ersatz, Muster, **Geschenk** – steuerlich verschieden: Garantie = Teil des früheren Entgelts; Geschenk > CHF 500 je Empfänger/Jahr = **Eigenverbrauch** (MWSTG 31 Abs. 2 lit. c), Muster für Unternehmenszwecke frei. | M | **Grund Pflicht** bei Preis 0 (Garantie · Kulanz · Muster · Geschenk); Geschenk > 500 → Aufgabe/Exportzeile Eigenverbrauch. |
| M11 | Versicherung + Selbstbehalt (Fall 84, Szenario 15) | Fassung 8: «Versicherung = Beleg ohne Stücke». **Falsch**: Leistungsempfänger bleibt der Kunde (bzw. der Geschädigte); die Versicherung zahlt als **Dritte**. Zwei Rechnungsempfänger für eine Leistung = zwei halbe Rechnungen ohne Leistung. | M | **Eine** Rechnung an den Kunden; Zahlungszeile mit **Zahler ≠ Partei** («bezahlt durch Versicherung X»), Selbstbehalt = Rest. Ausnahme nur, wenn die Versicherung selbst den Auftrag gab. |
| M12 | Inzahlungnahme (Fall 8) | Zwei Geschäfte, **Bruttoprinzip** (OR 958c Abs. 1 Ziff. 7): Verkauf voll mit MWST, Ankauf separat; Verrechnung nur als Zahlungsart. Wiederverkauf des Altkrans ggf. **Margenbesteuerung** (MWSTG 24a, Kennzeichen auf Rechnung, keine MWST ausweisen). | M | Zahlungsart «Verrechnung mit Beleg X» (beide Seiten); Margenbesteuerung von Hand mit TH, bis es regelmässig wird. |
| M13 | Teilgutschrift | Nur ganze Gutschrift; Minderung nach Rechnung läuft als «Ausbuchung Kulanz». Ein vorsteuerberechtigter Kunde muss seine Vorsteuer kürzen – er braucht ein **Papier**. | M | Teilgutschrift (Betrag je Position/Satz, Grund) als Papier. |
| M14 | Skonto/Ausbuchung bei gemischten Sätzen | Ausbuchung muss **anteilig je Satz** die Steuer mindern. Code hat `split_at` – ob jede Ausbuchung bei 8.1 %/2.6 % gemischt splittet, nicht geprüft. | M | Test: Beleg mit zwei Sätzen, Skonto 2 % → Steuerminderung je Satz. Skonto als **Kondition** aufs Papier (Fall 79). |
| M15 | Saldosteuersatz | Ändert **keine Rechnung** (Kunden sehen 8.1 %), nur die Abrechnung. Bei viel Export und viel Materialeinkauf mit Einfuhrsteuer ist die **effektive Methode meist günstiger** (Vorsteuer, auch Einfuhrsteuer, voll abziehbar; Export bleibt steuerfrei). Grenzen SSS: Umsatz ≤ CHF 5.024 Mio, Steuer ≤ CHF 108'000. | M | Modell neutral halten: Steuercode je Zeile genügt für beide Methoden. Entscheid TH. |
| M16 | Vereinbart vs. vereinnahmt | Wahl der Firma (MWSTG 40 Abs. 2). Das Journal muss **beides** liefern können: Steuer nach Rechnungsdatum **und** nach Zahlung (anteilig je Satz). | M | Zahlungszeile trägt ihre Steueraufteilung (abgeleitet aus der Rechnung). |
| M17 | Mehrere eigene Gesellschaften | Jede ist ein **eigenes Steuersubjekt** mit eigener Buchhaltung, MWST-Abrechnung, Nummernraum. Leistungen zwischen ihnen = echte Rechnungen (oder MWST-Gruppe). | H, sobald > 1 Gesellschaft fakturiert | Gesellschaft ist Pflichtachse jedes Geldereignisses (ist es schon, `issuer_company_id`); Journal je Gesellschaft. |

### 2.2 Fremdwährung und Rundung

- **Kurs fehlt** (M18, M): `currency.py` rechnet bewusst nicht um – richtig für den Beleg, aber die **MWST-Abrechnung
  verlangt CHF** (MWSTG 54, MWSTV 45: ESTV-Monatsmittelkurs oder Devisen-Tageskurs, Methode stetig). Auch steuerfreie
  Exporte stehen in Ziff. 220 in CHF. Lösung: mit jeder Rechnung/Gutschrift/Lieferantenrechnung in Fremdwährung den
  **Kurs, die Quelle (ESTV-Monatsmittel) und den Stichtag einfrieren** – als Tatsache, nicht gerechnet beim Lesen.
  Kursdifferenz beim Zahlungseingang = Buchhaltung (r9 Fall 82 «A» stimmt).
- Zahlung in EUR auf CHF-Rechnung: ERP nimmt den gutgeschriebenen CHF-Betrag ✓.
- Rundung: 0.01 CHF auf der Rechnung ist zulässig; 5-Rappen nur bar → Ausbuchung «Rundung» ✓.

### 2.3 GeBüV, Aufbewahrung, Belege

| # | Befund | Risiko | Lösung |
|---|---|---|---|
| G1 | **Dateien im Bucket sind löschbar** (Konsole, Admin). Log und DB sind geschützt, das PDF nicht. 10 Jahre (OR 958f), Liegenschaften 26 (nicht relevant). | H (Revision) | Retention Policy / Bucket Lock auf dem Datei-Bucket (≥ 11 Jahre) oder eigener Archiv-Bucket für Buchungsbelege; Hash des Dokuments im Log ✓ prüfen. |
| G2 | Ein Dokument «gelöscht wird nur, was nirgends hängt» – eine **gescannte Lieferantenrechnung**, deren Referenz jemand entfernt, wird löschbar. | M | Was einmal Buchungsbeleg war (in einem Journal-Export stand), ist **nie mehr löschbar**. |
| G3 | **Verfahrensdokumentation** fehlt (GeBüV 4): wie entsteht ein Beleg, wie wird gescannt, wer gibt frei, wie wird archiviert. Papieroriginale darf man nach ordentlichem Scan vernichten (ausser Ausnahmen) – nur mit dokumentiertem Verfahren. | M | Eine Seite `docs/verfahren-buchfuehrung.md`, vom TH gegengelesen. |
| G4 | `log.redact` (DSG) darf **keine** buchungsrelevanten Felder schwärzen. | M | Schwärzen nur an Feldern, die nicht in einem Journal-Ereignis stehen; Wächter. |
| G5 | Belegnummern: **lückenlos ist in CH nicht Gesetz**, eindeutig je Gesellschaft schon. `<Auftrag>-<n>` ist zulässig. Die Revision will aber die **Vollständigkeit der Schnittstelle** prüfen können. | M | Lückenlose **Journalnummer je Gesellschaft** auf jedem Geldereignis (s. §3). |
| G6 | Zugriff: Daten in europe-west6 ✓; Exportformat muss in 10 Jahren lesbar sein. | N | Journal als CSV + PDF/A der Papiere; jährlicher Archiv-Export. |

### 2.4 Abschluss: unfertige Arbeiten, Lager, Anlagen, Rückstellungen

| # | Thema | Befund | Lösung im Modell |
|---|---|---|---|
| A1 | **Erhaltene Anzahlungen** | Anzahlung ist **kein Ertrag**, sondern Verbindlichkeit (Konto 2030), Ertrag erst mit Lieferung/Abnahme (Realisationsprinzip). Das Journal muss die Art der Rechnung kennen (M1). | Rechnungsart → Exportzeile «Anzahlung» vs. «Ertrag». |
| A2 | **Angefangene Arbeiten** | Bewertung zu **Herstellkosten**, höchstens Niederstwert (OR 960c). Für ein KMU: *completed contract* – kein Teilgewinn. POC (Teilgewinn) erlaubt Swiss GAAP FER 22; unter OR in der Praxis vertretbar, aber **nicht empfohlen** (Steuer, Aufwand). | Stichtagsliste «laufende Aufträge»: Material zum Einstand + Stunden × **Herstellkostensatz** + Fremdleistungen − (separat) erhaltene Anzahlungen; drohender Verlust (Kosten > Zusage) = Hinweis Rückstellung. |
| A3 | **Ein Satz** (r9 «Stunden × ein Satz») | Für Offerte/Nachkalkulation zählt der **Vollkostensatz** (inkl. Verwaltung/Vertrieb), für die Bilanz nur der **Herstellkostensatz** (ohne Vertrieb/Verwaltung, ohne Gewinn). Ein Satz für beides überbewertet unfertige Arbeiten. | Zwei Zahlen der Gesellschaft mit Stichtag: Herstellkostensatz · Verrechnungssatz (Regie). Kein Lohn je Person nötig. |
| A4 | **Lagerwert** | Einstand = Preis der Belegzeile (r9 L5) reicht nicht: Fremdwährung (Kurs, M18), **Bezugskosten** (Fracht, Zoll; Einfuhrsteuer nicht, wenn Vorsteuer), Rabatt/Skonto. FIFO ✓ zulässig und im Modell natürlich. | Einstand = Belegzeile in CHF (eingefrorener Kurs) + verteilte Bezugskosten (wertmässig je Zeile). Fehlt der Preis: «ohne Preis», nie 0 ✓ (r9). |
| A5 | **Niederstwert** | Ladenhüter, beschädigte, Muster-Fassungen, durch neue Fassung «nicht austauschbare» Alt-Teile → Wertberichtigung. | Stichtagsliste mit **letzter Bewegung** und Fassung; Abwertung bleibt Entscheid TH. |
| A6 | **Warenreserve** | Steuerlich (ESTV-Praxis, auch TG): **Drittel** auf Warenlager zum tieferen Wert von Einstand/Herstellung und Marktwert, zulässig nur mit **Inventarliste**. Ob auch auf angefangene Arbeiten: kantonal verschieden – **TH bestätigen**. | Nur: unterschriebene Inventarliste per 31.12. (Jahresinventur r9 #20 ✓), Werte je Position. Die Reserve bucht der TH. |
| A7 | **Betriebsmittel vs. Anlage** | Betriebsmittel nicht im Lagerwert ✓ (r9 L6). Aber: über der **Aktivierungsgrenze** (z. B. CHF 1'000) ist es eine **Sachanlage** mit Abschreibung (ESTV-Sätze: Maschinen 30 % degressiv, Werkzeuge 45 %, Fahrzeuge 40 %). Fahrzeuge: Privatanteil 0.9 %/Monat (Lohnausweis). | Betriebsmittel trägt **Anschaffungsdatum + Anschaffungswert + Belegbezug**; Anlagenspiegel und Abschreibung macht die Buchhaltung. |
| A8 | **Garantierückstellung** | Zulässig, pauschal (Praxis oft 1–5 % des garantiebehafteten Umsatzes) oder nach Erfahrung. ERP kann beides liefern. | Abweichungsauftrag mit **Grund «Garantie»** + Kosten (A2-Logik) und Umsatz je Artikel mit «Garantie bis»; Liste am Jahresende. |
| A9 | **Ferien- und Überstundensaldo** | Am 31.12. ein Guthaben der Mitarbeitenden = **passive Abgrenzung**. Daten sind da (`time_ledger`). | Stichtagsliste Stunden × Stundensatz (+ Sozialversicherungen) je Person, nur Admin. |
| A10 | **Debitoren-/Kreditorenliste per Stichtag** + Delkredere | Offene-Posten-Liste je Partner ist «offen» (CLAUDE.md). Steuerlich Delkredere pauschal (Bund: 5 % Inland, 10 % Ausland – **TH bestätigen**, TG analog). | OP-Liste **per beliebigem Stichtag** (aus Log), je Gesellschaft, Inland/Ausland getrennt. |

### 2.5 Kalkulation, Zeit, Lohn

- **Zeit am Auftrag (F1 b)** ist richtig und reicht: Nachkalkulation = Stunden × Satz (A3). **Lohn nicht auf Aufträge
  buchen** – die Finanzbuchhaltung braucht Lohnaufwand je Lohnart, die Kostenträgerrechnung lebt im ERP. Ein KMU mit
  10 MA braucht **keine** Kostenträger in der FiBu.
- **Kostenstellen**: höchstens **Sparte** (Kran · Fahrzeug · Service · Speziallösungen) als Angabe der Vorlage/des
  Auftrags → Erlöskonto bzw. Segment im Export. Mehr ist Overkill (G2).
- **Lohnjournal** je Monat und Gesellschaft fehlt als Export: Lohnart → Kontoart, **Arbeitgeberbeiträge** (werden
  gerechnet, `_employer`), Abgrenzung 13. Monatslohn bei Monatsabschluss, Spesen (LA 13.x). Daten sind da, nur die
  Ausgabe fehlt.
- Randnotiz Lohn: QST nur SG gebaut – die Firma sitzt in **TG**; wer QST-pflichtig in TG wohnt, fehlt; **Grenzgänger
  DE** (4.5 % nach DBA, Ansässigkeitsbescheinigung) ist eine eigene Form. Prüfen, bevor jemand so eingestellt wird.
- Revisionspflicht: Opting-out (OR 727a Abs. 2) nur bis **10 Vollzeitstellen im Jahresdurchschnitt** – «ca. 10 MA»
  liegt **auf der Grenze**. Darüber eingeschränkte Revision (ca. CHF 4–10k/Jahr). Vollzeitstellen jährlich zählen
  (Daten aus `time_contracts`).

### 2.6 Debitoren, Kreditoren, Zahlungsverkehr

| # | Befund | Lösung |
|---|---|---|
| Z1 | **Zahlungseingang von Hand** erfasst. Bei 50+ Rechnungen/Monat fehleranfällig. | **camt.054** (bzw. camt.053) einlesen: SCOR-Referenz → Beleg, Rest als Aufgabe. Datei-Upload genügt (G3); EBICS/bLink später. |
| Z2 | **Kreditoren ohne Auftrag** (Miete, Versicherung, Leasing, Treibstoff, Software) – Fassung 8 kennt nur «Beleg am Auftrag». | **Widerspruch** zu «Beleg = Ding am Auftrag». Entweder Ausgabe-Beleg **ohne Auftrag** (an der Gesellschaft, mit Kostenart) – oder diese Kreditoren bleiben ganz in der Buchhaltung. Halb-halb ist die schlechteste Lösung (zwei Zahlungsläufe). |
| Z3 | **Zahlungslauf Lieferanten** (pain.001) fehlt; nur Lohn. | Dieselbe `domain/pain001` für Kreditoren; **QR-Code der Lieferantenrechnung lesen** (deterministisch: QR-IBAN, Referenz, Betrag) statt KI-Lesen; Freigabe der Zahlungsdatei zu zweit (r9 K4 ✓). |
| Z4 | Mahnwesen 3 Stufen ✓. Verzugszins 5 % (OR 104) und Mahngebühren nur, wenn in AGB vereinbart. | AGB prüfen; Betreibung als Dokument/Aufgabe. |
| Z5 | Doppelte Wahrheit Bank: Wer gleicht ab – ERP oder Bexio? | **Eine** Stelle: Debitoren-OP + Zahlungseingang im ERP (Beleg, Mahnung, Eigentum hängen daran); Bank-Abstimmung in der Buchhaltung gegen die gelieferten Buchungen. Bexios automatische Zuordnung für Debitoren dann **aus**. |

---

## 3 · Was jetzt ins Kernmodell muss – und was warten darf

**Leitsatz:** Das ERP liefert **fachliche Tatsachen**, die Buchhaltung macht daraus **Konten**. Kontonummern im Kern
wären eine zweite Wahrheit (Kontenplan ändert sich, Treuhänder wechselt).

### Jetzt (billig im Neubau, teuer danach)

| # | Muss ins Modell | Warum |
|---|---|---|
| J1 | **Geldereignis** als eine Form: Rechnung · Gutschrift · Zahlung · Ausbuchung · Überzahlung · Verrechnung · Lieferantenrechnung · Einfuhr · Lohnlauf · Zahlungsdatei. Jedes mit Gesellschaft, Gegenpartei, Datum, **Steuerpunkt**, Betrag **je Steuercode** (netto/Steuer), Währung, **Kurs+Quelle+Stichtag**, Dokument, Bezug (Original, Beleg, Auftrag). | Grundlage für jede Buchhaltung, egal welche. Steht im Log ohnehin – braucht nur eine feste Form. |
| J2 | **Rechnungsart**: Anzahlung · Teil · Schluss · Einzel · Gutschrift (ganz/teilweise); Schluss rechnet Anzahlungen je Satz ab (Invariante M2). | MWST + Abgrenzung (A1). |
| J3 | **Steuercode** statt nur Satz: Inland 8.1/2.6/3.8 · Export · Dienstleistung Ausland · nicht steuerbar · Einfuhr (Vorsteuer) · **Bezugsteuer** · Eigenverbrauch · Margenbesteuerung · ohne MWST. **Sätze mit Gültigkeit**. | M5–M10, M15. |
| J4 | **Journalnummer lückenlos je Gesellschaft** (Sequenz unter Sperre, wie Belegnummer) auf jedem Geldereignis. | Vollständigkeitsnachweis der Schnittstelle (G5). |
| J5 | **Periodensperre**: «exportiert/abgeschlossen bis» je Gesellschaft. Danach entsteht nichts mehr *in* der Periode; ein verspäteter Beleg behält sein Belegdatum, bekommt aber eine **Buchungsperiode** in der offenen Zeit. Zwei Daten: Belegdatum · Buchungsperiode. | MWST-Quartal nach Einreichung, Jahresabschluss. Korrektur alter Perioden = MWSTG 72 (Finalisierung 180 Tage) via TH. |
| J6 | **Einstand in CHF am Stück/Los** inkl. Bezugskosten; Herkunft = Belegzeile. | Lagerwert, Kosten, Warenreserve (A4–A6). |
| J7 | **Kreditoren ohne Auftrag** entscheiden (Z2) – Modellfrage, nicht Oberfläche. | Sonst zwei Zahlungswege. |
| J8 | **Grund bei Preis 0** (Garantie · Kulanz · Muster · Geschenk) und Zahler ≠ Partei. | M10, M11. |
| J9 | Betriebsmittel mit Anschaffungswert/-datum/Beleg; Sparte am Auftrag; zwei Stundensätze mit Stichtag. | A3, A7, Erlöskonten. |
| J10 | Buchungsbelege nie löschbar + Bucket-Retention. | G1, G2. |

### Darf warten

| Was | Wann |
|---|---|
| Kontenplan, Mapping Steuercode/Art/Sparte → Konto | mit der ersten Schnittstelle (eine Tabelle ausserhalb des Kerns) |
| MWST-Abrechnung selbst (eMWST-XML) | nur Variante A – vermutlich nie |
| camt.054-Import | sobald > ~30 Zahlungen/Monat |
| Zahlungslauf Kreditoren | mit J7 |
| Margenbesteuerung im System | ab ~10 Occasionen/Jahr (r9 L8 ✓) |
| Teilgewinn/POC | nie (completed contract) |
| Anlagenbuchhaltung, Abschreibung, Kassenbuch, Fremdwährungs-Bewertung, Delkredere | Buchhaltung |
| E-Rechnung (eBill, ZUGFeRD/XRechnung für DE-Kunden) | wenn Kunden es verlangen; DE-Pflicht betrifft inländische DE-Umsätze, nicht CH-Lieferanten – **bestätigen** |

---

## 4 · Varianten für die Buchhaltung

Annahmen: ~10 MA, Umsatz grob CHF 2–4 Mio, ~30–80 Ausgangs- und ~80–150 Eingangsrechnungen/Monat, 1 Gesellschaft
fakturiert. Preise 2026 **Richtwerte, nicht verifiziert**.

| | **A · Eigene FiBu im ERP** | **B · ERP + Bexio** (oder Abacus) | **C · Export an Treuhänder** |
|---|---|---|---|
| Was das ERP baut | J1–J10 **plus** Hauptbuch, Kontenplan, MWST-Abrechnung, Bilanz/ER, Anlagen, Bank, Abschlussbuchungen | J1–J10 + API-Übertragung (Debitoren, Kreditoren, Zahlungen, Lohnjournal) | J1–J10 + Journal-Export (CSV im Format des TH) + Belegpaket (PDF) |
| Entwicklung | 4–9 Monate, dauerhaft Pflege (Sätze, Formulare, ESTV-Änderungen) | J1–J10 + 3–6 Wochen Schnittstelle | J1–J10 + 1–2 Wochen |
| Laufend | TH für Abschluss/Steuern ~CHF 4–8k/J; Revision akzeptiert das System? | Bexio ~CHF 1–1.5k/J (Abacus: Einführung CHF 10–30k + Lizenz – überdimensioniert); TH-Abschluss ~4–8k/J | TH bucht + MWST + Abschluss ~CHF 8–15k/J |
| Aktualität der Zahlen | sofort | sofort | Monat/Quartal verzögert |
| Risiko | **hoch**: eigene MWST-Abrechnung, eigene Fehler ohne Gegenkontrolle, Revisor muss ein Eigenbau-System prüfen | mittel: API-Änderungen, wer ist Master der Bank (Z5) | tief: TH trägt Fachrisiko; Abstimmung über Journalnummer |
| G1/G2/G3 | G1 ✗ · G2 ✗ · G3 scheinbar ✓ | G1 ✓ · G2 ~ · G3 ✓ | G1 ✓ · G2 ✓ · G3 ~ |

**Empfehlung: C jetzt, B später – A nicht.**
1. **Jetzt**: J1–J10 ins Kernmodell (Fassung 8), dazu ein Journal-Export je Gesellschaft und Periode. Den Treuhänder
   wählen **nach** seiner Software (Bexio, Abacus/AbaWeb, Banana – alle lesen CSV-Journale) und das Exportformat mit
   ihm festlegen. Kreditoren ohne Auftrag zunächst beim TH (aus dem Bankauszug), bis J7 entschieden ist.
2. **Ab ~12 Monaten Betrieb** oder wenn der Inhaber Zahlen monatlich will: dieselben Ereignisse per API an Bexio (B).
   Weil J1 dieselbe Form hat, ist das nur Transport.
3. **A** lohnt erst, wenn das ERP an andere verkauft würde – dann ist es ein anderes Produkt.

**Widersprüche, offen:**
- «ERP ist Master» ↔ Bexio gleicht die Bank ab: Master der **Debitoren** ist das ERP, Master der **Bank/Hauptbuch** die
  Buchhaltung. Das muss als Regel geschrieben stehen (Z5), sonst zwei Wahrheiten für «bezahlt».
- «Beleg = Ding am Auftrag» ↔ Gemeinkosten-Kreditoren (Z2/J7).
- «So günstig wie möglich» ↔ Treuhänder bucht alles (C ist pro Jahr teurer als B); der Gewinn von C ist tiefes Risiko
  und kein Eigenbau – G1 vor G3.
- r9 «Buchhaltung, Lagerwert, Kassenbuch extern» ↔ Lagerwert braucht Einstand **im ERP** (J6). Extern ist die
  *Bewertung*, nicht die *Menge × Einstand*.

---

## 5 · Unsicherheiten – vom echten Treuhänder zu bestätigen

| # | Frage | Warum unsicher |
|---|---|---|
| U1 | **MWST-Satzerhöhung** (13. AHV-Rente) – ob, wann, wie hoch | politischer Stand Ende 2026 nicht verifiziert |
| U2 | **Montage im Ausland** je Land (DE, AT, IT, FL): Werklieferung, §13b, Registrierung, grundstücksbezogene Leistung | länderspezifische Praxis, hängt am Kunden (Landwirt pauschaliert?) |
| U3 | Effektive Methode vs. Saldosteuersatz; vereinbart vs. vereinnahmt | braucht Zahlen (Einfuhrvolumen, Exportanteil) |
| U4 | Welche Software-Anbieter (Onshape/PTC, Google, Anthropic, Stripe) in CH MWST-registriert sind → Bezugsteuer ja/nein | Registerstand ändert sich |
| U5 | Warenreserve auf angefangene Arbeiten im Kanton TG; Delkredere-Sätze TG | kantonale Praxis |
| U6 | Opting-out: Zählung der Vollzeitstellen (Lernende, Teilzeit, Inhaber) | Grenzfall 10 |
| U7 | Schlussrechnung: Abzug der Anzahlungen netto + Steuer je Satz – Form mit TH/ESTV-Praxis (MWST-Info 16) abstimmen | zwei Praxisformen, eine wählen |
| U8 | Versicherungsfälle (Haftpflicht des Schädigers vs. eigene Kasko des Kunden) | Leistungsempfänger je Fall verschieden |
| U9 | Aufbewahrung nach Maschinenverordnung 2023/1230 (technische Unterlagen ≥ 10 J. ab Inverkehrbringen) ↔ GeBüV-Frist ab Geschäftsjahr | zwei Fristen, verschiedener Beginn – die längere gilt |
| U10 | QST TG und Grenzgänger DE/AT | nicht Kern dieser Prüfung |
| U11 | Gesetzesstand: GeBüV/OR-Revision Aktienrecht 2023 (Aufbewahrung, elektronische Belege) als gültig angenommen | ohne Quellenprüfung |

---

**Ehrlich zum Schluss (RV):** Das Modell ist steuerlich besser als die meisten KMU-Lösungen – *weil* alles aus Ereignissen
abgeleitet wird. Der grösste Fehler wäre, beim Neubau des Belegs die Geldereignisse wieder «irgendwie im Log» zu lassen,
statt ihnen jetzt **eine feste, lückenlos nummerierte Form mit Steuercode** zu geben. Das kostet im Neubau Tage, später
Monate.
