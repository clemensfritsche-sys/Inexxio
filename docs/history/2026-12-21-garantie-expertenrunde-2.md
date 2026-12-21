# Garantie und Gewährleistung – Expertenrunde 2 (21.12.2026)

Jurist (Kauf-/Werkvertrag, IPR) · Treuhänder (OR-Buchführung, Steuern TG) · MWST (ESTV-Praxis).
Gelesen: AGB `2027-01-01` Ziff. 10, 11, 15; `backend/app/domain/warranty.py`; `docs/backlog.md` «Garantie und Gewährleistung».
Keine Rechtsberatung – was «unsicher» heisst, muss eine Fachperson bestätigen.

---

## Wichtigster Befund vorweg

Seit 1.1.2026 (OR-Revision «Baumängel», Geschäft 22.066) ist die **5-Jahres-Frist beim unbeweglichen Werk und beim
integrierten beweglichen Werk einseitig zwingend – auch gegenüber Firmen** (Art. 371 Abs. 3 nOR), und die
**60-Tage-Rügefrist ebenso** (Art. 367 Abs. 1bis, 370 Abs. 4 nOR). Unsere AGB Ziff. 10 («Geschäftskunden 12 Monate»,
«meldet Mängel sofort») sind dort **unwirksam**. Wo ein Hallenkran ein solches Werk ist, gilt also für **jeden** Kunden
5 Jahre und 60 Tage – egal ob AGB angenommen.

---

## 1. Jurist

### 1(a) Hallenkran: 5 Jahre und 60 Tage? Verkürzbar?

**Antwort:**
- Ist der Hallenkran (samt Kranbahn) ein **unbewegliches Werk** (mit dem Gebäude fest und auf Dauer verbunden,
  Bestandteil): **5 Jahre ab Abnahme für alle Mängel** (OR 371 Abs. 2), **Rüge 60 Tage**, verdeckte Mängel 60 Tage ab
  Entdeckung (OR 367 Abs. 1bis, 370 Abs. 4). **Nicht verkürzbar – weder gegenüber Firmen noch Privaten**
  (OR 371 Abs. 3 Satz 1 nOR; «Vereinbarung einer kürzeren Frist ist unwirksam»). Verlängern geht.
- Ist er ein **bewegliches Werk, das bestimmungsgemäss in ein unbewegliches Werk integriert** ist: 5 Jahre und 60 Tage
  ebenfalls zwingend, **aber nur für Mängel, die die Mangelhaftigkeit des Gebäudes verursacht haben**
  (OR 371 Abs. 1 Satz 2, 367 Abs. 1bis lit. a, 370 Abs. 4 lit. a). Ein defekter Fahrmotor macht das Gebäude nicht
  mangelhaft → dafür gelten die gewöhnlichen Fristen (2 Jahre, B2B per AGB 12 Monate).
- Reiner **Kauf** (ohne Montage) eines Teils, das eingebaut wird: 5 Jahre nach OR 210 Abs. 2 (gegenüber Firmen
  weiterhin abdingbar – die Revision machte nur 219a und 371 zwingend), Rüge 60 Tage zwingend (OR 201 Abs. 4 nOR).
- Dazu neu zwingend: das **Recht auf unentgeltliche Nachbesserung**, wenn der Mangel eine Baute betrifft
  (OR 368 Abs. 2bis nOR). AGB Ziff. 10 schliesst es nicht aus – passt.

**Begründung / Quellen:** Schlussabstimmungstext OR (Baumängel) vom 20.12.2024 (Art. 201 Abs. 4, 219a, 367 Abs. 1bis,
368 Abs. 2bis, 370 Abs. 4, 371 Abs. 3), in Kraft 1.1.2026 (für Verträge ab diesem Datum). Walder Wyss, Newsletter
Nr. 217 (Nov. 2025): 60 Tage und 5 Jahre «einseitig zwingend». Begriff: das revidierte Recht (2013) spricht von
«unbeweglichem Werk» statt «unbeweglichem Bauwerk» – nach Gauch eine «erhebliche Erweiterung» (recht 2012, 124 ff.);
BGE 93 II 242 (Malerarbeiten kein Bauwerk), BGE 113 II 264 (Lehrgerüst kein unbewegliches Bauwerk); Bestandteil-Begriff
BGE 106 II 333 (Tankanlage auf Sockeln = Bestandteil). Botschaft: Fenster, Heizung als Beispiele integrierter Werke.

**Sicherheit:** Rechtsfolge (5 J./60 T., zwingend, auch B2B) **sicher**. Ob ein Hallenkran unbeweglich oder «nur»
integriert ist: **unsicher** – kein Bundesgerichtsentscheid zu Kranen gefunden. Kranbahn fest an Stützen/Wänden ist
wahrscheinlich Teil des unbeweglichen Werks; Kranbrücke und Katze sind demontierbar → eher integriertes bewegliches
Werk. Zusätzlich offen in der Lehre: genügt «zum Einbau bestimmt», oder muss tatsächlich eingebaut sein.

**Fürs ERP:** `legal_months` braucht ein Merkmal **«Werk am Gebäude»** (am Auftrag bzw. an der Position/dem Stück,
vorbelegt vom Artikel – derselbe Kran kann freistehend sein). Ist es gesetzt: **60 Monate für alle, unabhängig von AGB
und Firma/privat**, dazu «Rüge innert 60 Tagen ab Entdeckung». Die Unterscheidung «unbeweglich» vs. «nur integriert»
nicht abbilden – im Zweifel 60 Monate (fällt zugunsten des Kunden aus, wie heute die Regel für «Firma oder privat»).
`terms_accepted` darf diesen Fall nie verkürzen.

### 1(b) Eigene AGB-Ziffer für Garantie und Garantieverlängerung?

**Antwort:** Ja. Ziff. 11 regelt die Funktionsgarantie und INEXXIO 365, aber **nicht die Garantie am Artikel und ihre
Verlängerung** (Gegenstand, Beginn, Voraussetzungen, Übertragbarkeit, Ort). Zudem muss Ziff. 10 den zwingenden Fall
«Werk am Gebäude» ausnehmen. Vorschlag:

> **11a. Garantie und Garantieverlängerung**
>
> 11a.1 Zusätzlich zur Gewährleistung. Die Garantie ist eine freiwillige Zusage von INEXXIO. Sie gilt zusätzlich zur
> Gewährleistung (Ziffer 10) und schränkt die gesetzlichen Rechte des Kunden nicht ein; diese kann er unentgeltlich
> geltend machen, und er wählt, worauf er sich beruft.
>
> 11a.2 Gegenstand und Dauer. Garantiert ist das in der Auftragsbestätigung bzw. auf dem Garantienachweis genannte
> Stück (Nummer) gegen Material- und Fertigungsfehler. Die Dauer steht beim Artikel bzw. in der Offerte; sie beginnt mit
> der Lieferung bzw. Abnahme. Eine Garantieverlängerung verlängert diese Dauer um die vereinbarten Monate. Sie kann bis
> zum Ende der laufenden Garantie abgeschlossen werden, nur für Stücke, die in der Schweiz oder in Liechtenstein
> eingesetzt werden.
>
> 11a.3 Leistung. INEXXIO behebt einen gedeckten Fehler innert angemessener Frist selbst, nach eigener Wahl durch
> Reparatur oder Ersatz des fehlerhaften Teils, Arbeit, Teile und Anfahrt eingeschlossen. Eine Geldleistung oder den
> Ersatz von Kosten Dritter schuldet INEXXIO nur, wenn sie dem vorher schriftlich zugestimmt hat. Ersetzte Teile gehen
> in das Eigentum von INEXXIO über. Die Garantie verlängert sich durch eine Garantieleistung nicht.
>
> 11a.4 Voraussetzungen. Das Stück ist nach Anleitung bedient und innerhalb der vorgeschriebenen Intervalle gewartet
> und geprüft worden (Nachweis durch den Kunden, bei Wartung durch INEXXIO genügt deren Aufzeichnung). Der Kunde meldet
> einen Fehler innert 30 Tagen nach Entdeckung schriftlich (E-Mail genügt) und lässt INEXXIO das Stück prüfen.
>
> 11a.5 Ausgenommen sind natürlicher Verschleiss und Verschleissteile, Verbrauchsmaterial, Schäden aus unsachgemässer
> Bedienung, Überlast, Unfall, höherer Gewalt, fehlender Wartung, Änderungen oder Eingriffen Dritter ohne Zustimmung
> von INEXXIO, Prüf- und Bewilligungsgebühren sowie Folgeschäden (Ziffer 13).
>
> 11a.6 Übertragung und Ende. Die Garantie geht mit dem Stück auf einen neuen Eigentümer über, wenn der Kunde INEXXIO
> den Wechsel schriftlich meldet. Sie endet vorzeitig, wenn das Stück dauerhaft ausserhalb der Schweiz und
> Liechtensteins eingesetzt wird. Eine bezahlte Garantieverlängerung wird nicht zurückerstattet, ausser INEXXIO könne
> die Garantie nicht mehr erbringen.
>
> 11a.7 Garantiegeberin ist {{firma}}, {{strasse}}, {{plz}} {{ort}}, Schweiz, {{email}}.

Und Ziff. 10, zweiter Satz ergänzen: «… bei gebrauchten Anlagen und Teilen 1 Jahr. **Für Werke, die mit einem
Gebäude fest verbunden oder in es eingebaut werden, gelten für alle Kunden 5 Jahre und eine Rügefrist von 60 Tagen
(Art. 367 Abs. 1bis, 370 Abs. 4, 371 OR).**» Und «meldet Mängel sofort» → «meldet Mängel sofort, bei diesen Werken
innert 60 Tagen nach ihrer Entdeckung».

**Begründung:** Ziff. 11a.1 und 11a.7 decken die Pflichtangaben einer Garantie gegenüber Verbrauchern in DE/AT
(§ 479 Abs. 1 BGB: Hinweis auf unentgeltliche gesetzliche Rechte, Name/Anschrift, Verfahren, Ware, Dauer, Gebiet;
dauerhafter Datenträger spätestens bei Lieferung – gleich Art. 17 Richtlinie (EU) 2019/771, in AT VGG). Das betrifft
schon heute die Funktionsgarantie Ziff. 11 («gilt in jedem Land»). **Sachleistung statt Geld** (11a.3) hält die
Garantie von einer Versicherung fern (MBI 16 Ziff. 1.2 und 2.1; BFH XI R 16/17 betraf eine Zusage mit Kostenersatz).
**Sicherheit:** Inhalt **wahrscheinlich** angemessen; Wortlaut muss ein Anwalt prüfen (u. a. Art. 8 UWG,
Ungewöhnlichkeitsregel). Ob eine separat verkaufte Verlängerung in der Schweiz versicherungsaufsichtsrechtlich (VAG,
FINMA) unbedenklich ist, fand ich nicht belegt – **unsicher**, eher unproblematisch, solange INEXXIO nur eigene Stücke
selbst repariert.

**Fürs ERP (E9/E10):** Garantienachweis als Papier am Stück (dauerhafter Datenträger, bei Lieferung). Das Stück kennt
Eigentümer (Übertragung), Einsatzland (CH/LI), Wartungs-/Prüfnachweise (Prüfintervall am Artikel aus E8) – darauf
beruht 11a.4. Verkauf der Verlängerung nur, solange `warranty_until` nicht abgelaufen und Einsatzland CH/LI.

### 1(c) Private in DE/AT – zwingende Mindestfristen?

**Antwort:**
- **Welches Recht:** Vor Schweizer Gericht IPRG 120 (Recht am Aufenthalt des Konsumenten, **Rechtswahl
  ausgeschlossen**) – aber nur für «Leistungen des üblichen Verbrauchs» und bei Bestellung/Werbung im Ausland. Vor
  Gericht in DE/AT Rom I Art. 6: Schweizer Recht wählbar, aber **nie weniger Schutz** als die zwingenden Regeln am
  Wohnsitz, sobald INEXXIO ihre Tätigkeit dorthin ausrichtet (Website auf Deutsch, Kunden in DE/AT → ja).
  AGB Ziff. 15 behält das schon vor.
- **DE, Verbraucher:** Kauf und Werklieferung (§ 650 BGB) beweglicher Sachen **2 Jahre**, nicht verkürzbar
  (§ 476 Abs. 2 BGB); **gebraucht 1 Jahr nur, wenn der Verbraucher vorher eigens darüber informiert wurde und es
  ausdrücklich und gesondert vereinbart ist** (AGB genügt nicht). Bauwerk bzw. Sache, die für ein Bauwerk verwendet
  wurde: **5 Jahre** (§ 438 Abs. 1 Nr. 2, § 634a Abs. 1 Nr. 2; in AGB nicht verkürzbar, § 309 Nr. 8 lit. b ff).
  Eine AGB-Rügefrist für nicht offensichtliche Mängel kürzer als die Verjährung ist unwirksam (§ 309 Nr. 8 lit. b ee);
  eine Rügepflicht wie § 377 HGB gibt es für Verbraucher nicht.
- **AT, Verbraucher:** bewegliche Sachen **2 Jahre** (§ 933 ABGB, VGG § 10), Verjährung 3 Monate danach;
  unbewegliche **3 Jahre**; zwingend (KSchG § 9, VGG); **gebraucht 1 Jahr nur, wenn im Einzelnen ausgehandelt**.
  Keine Rügepflicht für Verbraucher.
- **Ausnahme Rom I Art. 6 Abs. 4 lit. a:** Dienstleistungen, die ausschliesslich in der Schweiz erbracht werden
  (z. B. Reparatur im Werk Thurgau), fallen nicht darunter – ob das für einen Fahrzeugaufbau gilt (Werk, Ware geht
  zurück nach DE), ist **unsicher**. Nicht darauf bauen.
- **LI:** nicht EU, Rom I gilt nicht; eigenes IPRG und ABGB/KSchG nach österreichischem Vorbild – **unsicher**,
  vorsichtig wie AT behandeln.

**Sicherheit:** BGB/ABGB-Fristen **sicher**; Anwendbarkeit im Einzelfall (IPRG 120 «üblicher Verbrauch» – ein Kran ist
es eher nicht; Rom I Art. 6 Abs. 4) **wahrscheinlich/unsicher**.

**Fürs ERP:** Die heutige Regel «Privat in DE/AT dieselbe Mindestfrist» stimmt für neue bewegliche Sachen (24). Ändern:
- **gebraucht + privat in DE/AT/LI → 24**, ausser ein Feld «gebraucht: Verkürzung gesondert vereinbart» ist gesetzt
  (dann 12). Heute gibt `legal_months` dort 12 – das ist **zu kurz**.
- **Werk am Gebäude + privat in AT/LI → mindestens 36**, in DE und CH 60 (→ einfach 60 für alle).
- Für Private in DE/AT keine Rügefrist anzeigen.
- `legal_months` braucht dafür das **Land des Kunden** (Rechnungs- bzw. Wohnsitzanschrift, wie `money.sale_currency`).

### 1(d) Werkvertrag mit Privaten in CH – Frist abdingbar?

**Antwort:** Nicht unter **2 Jahre** (Art. 371 Abs. 1 i. V. m. Abs. 3 Satz 2 OR: Kaufregeln «sinngemäss», also auch
OR 210 Abs. 4), und das 5-Jahres-Werk gar nicht (371 Abs. 3 Satz 1). In AGB gegenüber Konsumenten zusätzlich Art. 8 UWG.
Die Verkürzung auf 1 Jahr für **gebrauchte** Sachen passt beim Werkvertrag nur, wenn eine gebrauchte Sache geliefert
wird – **eine Reparatur an einer gebrauchten Maschine ist ein neues Werk → 2 Jahre**.

**Begründung:** Gauch, recht 2012, S. 124 ff.: OR 210 Abs. 4 «findet sinngemäss auch im Werkvertragsrecht Anwendung»
(auch die analoge Anwendung trägt die Merkmale einer Konsumentenschutz-Bestimmung). Weiter Akeret (Dissertation,
Walder Wyss) zur Analogie. Arglist: OR 199 bleibt.
**Sicherheit:** wahrscheinlich (h. L., kein BGE gefunden).

**Fürs ERP:** `used` nur bei Verkauf einer gebrauchten Sache setzen, nie bei Arbeit an einer gebrauchten (Reparatur,
Trommeltausch, Modernisierung → «neu», Beginn mit Abschluss der Reparatur – wie AGB Ziff. 10).

---

## 2. Treuhänder

### 2(a) Verkaufte Garantieverlängerung: Ertrag + passive Abgrenzung linear?

**Antwort:** Ja, zulässig und sachgerecht. Erlös bei Rechnung auf ein **eigenes Konto «Erhaltene Garantie­entgelte»
(passive Abgrenzung)**, **Ertrag linear über die Laufzeit der Verlängerung**, ab deren Beginn (also erst nach Ablauf
der Grundgarantie, nicht ab Verkauf – vorher leistet die Verlängerung nichts). Teil mit Laufzeit über 12 Monate
nach dem Bilanzstichtag als langfristig ausweisen (oder im Anhang nennen).

**Begründung:** OR 958b Abs. 1 (Aufwand und Ertrag zeitlich und sachlich abgrenzen); OR 959a Abs. 2 (passive
Rechnungsabgrenzungen); Realisationsprinzip/Vorsicht OR 958c Abs. 1 Ziff. 5. Erleichterung OR 958b Abs. 2 (Erlöse
≤ CHF 100'000) trifft INEXXIO nicht. Steuerlich gilt die Handelsbilanz (Massgeblichkeit, DBG 58; StG TG); eine
Abgrenzung, die die Realisation abbildet, ist keine Rückstellung und wird üblicherweise anerkannt.
Die MWST entsteht trotzdem mit der Rechnung (Art. 40 Abs. 1 lit. a MWSTG) – nicht abgegrenzt.
**Sicherheit:** OR-Seite sicher; «Beginn erst nach der Grundgarantie» wahrscheinlich (Alternative: linear ab Verkauf
über die ganze Restdauer – vom Treuhänder festlegen lassen und stetig anwenden).
Viele KMU buchen sofort als Ertrag; das ist bei kleinen Beträgen tolerierbar, aber nicht genauer.

**Fürs ERP:** Keine Spalte «abgegrenzt» – **Ableitung**: je verkaufter Verlängerung Netto, Beginn, Ende → Stand der
Abgrenzung an jedem Stichtag und Ertrag je Periode (Monat/Jahr). Dazu eine Kostenart/Ertragsart «Garantieverlängerung»
getrennt vom Warenerlös, damit der Treuhänder sie findet. Journal (E2-Geldereignis) bucht nur die Rechnung; die
Abgrenzung ist eine Liste zum Jahresabschluss (bis eine Buchhaltung im ERP steht).

### 2(b) Garantierückstellung pauschal 1 % im Thurgau?

**Antwort:** **Pauschal 1 % ist im Thurgau für Maschinenbau nicht zugesichert.** StP 30 Nr. 10 Ziff. 1 nennt die
Pauschale (1 % des garantiepflichtigen Umsatzes des Geschäftsjahres) **nur für das Bauhaupt- und Nebengewerbe**.
Für andere gilt StP 30 Nr. 9: anerkannt, wenn geschäftsmässig begründet – bei Garantien als bedingte Verpflichtung,
**sofern der Eintritt sehr wahrscheinlich ist**, also **mit Erfahrungswerten** (effektive Garantiekosten früherer
Jahre) oder für konkret gemeldete Fälle. Für Kranbau mit Montage in Gebäuden (Werkvertrag über Anlagen) lässt sich
«Baunebengewerbe» vertreten – unsicher. Zum Vergleich ZH (ZStB 64.6, Nov. 2026): Maschinenindustrie 1 % der letzten
zwei Jahresumsätze, aber nur bei **nachweislich erbrachten** Garantieleistungen.

**Begründung/Quellen:** Steuerpraxis TG StP 30 Nr. 10 (Fassung 2026-09) und Nr. 9; Zürcher Steuerbuch 64.6
Garantierückstellungen (Praxishinweis); der Kanton sagt selbst «ohne Rechtswirkung».
**Sicherheit:** Inhalt der TG-Praxis sicher; ob TG für INEXXIO die Pauschale akzeptiert: **unsicher** → beim Kantonalen
Steueramt TG anfragen (Ruling) oder mit Erfahrungswerten begründen.

**Daten, die das ERP liefern muss** (alles Ableitungen aus Aufträgen, Stücken und Geld):
1. **Garantiepflichtiger Umsatz je Geschäftsjahr** – Netto der Lieferungen/Werke mit Gewährleistung oder Garantie,
   getrennt nach Art (Kran, Aufbau, Service/Reparatur, Ersatzteile ohne Arbeit), Firma/privat, Land, «Werk am Gebäude».
2. **Effektive Garantiekosten je Jahr**, je Fall dem **Ursprungsauftrag/Stück und dessen Verkaufsjahr** zugeordnet:
   Stunden × interner Satz, Material zum Einstand (E6-2 `money.landed`), Fremdleistungen, Anfahrt; getrennt nach
   **Grund: Gewährleistung · Garantie · Garantieverlängerung · Funktionsgarantie (50 %-Auszahlung) · Kulanz**
   (Kulanz ist keine Rechtspflicht – steuerlich nicht rückstellbar, aber als Erfahrungswert gesondert zeigen).
3. **Quote** Kosten/Umsatz je Jahr und Mittel der letzten 3–5 Jahre (Begründung der Rückstellung).
4. **Bestand am Stichtag**: Stücke mit «Gewährleistung bis» / «Garantie bis» nach dem Stichtag und Umsatz unter
   laufender Frist (Bemessungsbasis); **offene gemeldete Mängel** mit Schätzung (Einzelrückstellung).
5. **Regress** gegen Lieferanten (Lieferantengutschriften zu Garantiefällen) als Minderung.

**Fürs ERP:** Ein Garantie-Fall braucht im Auftrag (Preis 0, schon entschieden) einen **Grund** aus fester Liste und
einen Verweis auf das Ursprungs-Stück. Ohne das gibt es keine Erfahrungswerte.

---

## 3. ESTV – später separat verkaufte Garantieverlängerung

**Antwort:** Sie bleibt **steuerbar zum Normalsatz 8.1 %**, **keine** ausgenommene Versicherungsleistung
(Art. 21 Abs. 2 Ziff. 18 MWSTG). Ob sie dann noch «Nebenleistung» oder eine eigenständige Dienstleistung ist, ist
offen – **für Kunden in CH/LI kommt dasselbe heraus**: eigenständig → Dienstleistung, Ort beim Empfänger
(Art. 8 Abs. 1 MWSTG) = Inland → 8.1 %; als Nebenleistung → Code der Hauptleistung, die bei CH/LI ebenfalls 8.1 % ist.
Ein Unterschied entstünde nur, wenn die Hauptleistung steuerfrei war (Export, Ort im Ausland) – das schliesst
«nur CH/LI» praktisch aus.

**Begründung/Quellen:** MWST-Branchen-Info 16 Versicherungswesen, Ziff. 2.1 (Stand ab 1.7.2015, PDF 6.2.2025):
«Verspricht ein Unternehmen für selbst hergestellte oder gelieferte Produkte gegen ein zusätzliches Entgelt eine
Leistung für den Schadenfall (z.B. eine verlängerte Garantiedauer für Materialschäden), handelt es sich nicht um eine
selbstständige, von der Steuer ausgenommene Versicherungsleistung, sondern um eine Nebenleistung …». Die Ziffer
knüpft nur an «selbst hergestellte oder gelieferte Produkte» an, nicht an den gleichzeitigen Verkauf. Voraussetzungen
einer Versicherungsleistung kumulativ, u. a. «die Leistung ist selbstständig» und Risikoausgleich nach Statistik
(MBI 16 Ziff. 1.2). Nebenleistung allgemein: Art. 19 Abs. 4 MWSTG, MBI 16 Ziff. 4.1.2.
**Sicherheit:** «keine Versicherungsleistung, 8.1 %» **wahrscheinlich**; die Einordnung Neben- vs. eigenständige
Leistung bei späterem Verkauf **unsicher** (keine ausdrückliche ESTV-Aussage gefunden) – verbindlich nur mit
Steuerauskunft der ESTV (Art. 69 MWSTG).

**Fürs ERP:** Verlängerung zusammen mit der Ware → Code der Hauptleistung (wie entschieden). **Später allein
verkauft → fest Normalsatz 8.1 %** (Kunde in CH/LI erzwungen). Position mit Verweis auf das Stück, damit beides
nachvollziehbar ist.

---

## Empfehlung umsetzen

1. **`domain/warranty.legal_months` erweitern** (rein, keine DB): Eingaben `country` (Kunde), `on_building`
   («Werk am Gebäude»), `used_agreed` (gebraucht: Verkürzung gesondert vereinbart). Regel:
   - `on_building` → **60**, für alle, ohne Blick auf AGB;
   - ohne angenommene AGB → 24;
   - gebraucht: CH → 12; DE/AT/LI privat → 12 nur mit `used_agreed`, sonst 24; Firma → 12;
   - privat → 24; Firma → 12.
   Dazu `notice_days(on_building)` → 60 bzw. «sofort» (B2B), für Private DE/AT keine.
2. **`used` nur beim Verkauf einer gebrauchten Sache**, nie bei Arbeit an einer gebrauchten (Reparatur = neu).
3. **«Werk am Gebäude»** als Pflichtwahl ohne Vorbelegung an der Position/dem Stück (E9/E10), vorgeschlagen vom
   Artikel (E8: Hallenkran, Kranbahn). Im Zweifel «Ja».
4. **AGB 2027-xx:** Ziff. 10 um den zwingenden Fall «Werk am Gebäude» (5 Jahre, 60 Tage) ergänzen; neue Ziff. 11a
   Garantie und Garantieverlängerung (Vorschlag oben); in Ziff. 11 «unentgeltlich» und Garantiegeberin ergänzen.
5. **Garantienachweis** als Papier am Stück bei Lieferung (dauerhafter Datenträger, § 479 BGB) mit Stück, Dauer,
   Gebiet, Verfahren, Garantiegeberin.
6. **Garantieverlängerung**: nur CH/LI, nur vor Ablauf der Garantie; zusammen verkauft → Code der Ware, allein
   verkauft → 8.1 %; eigene Ertragsart; Abgrenzung je Stichtag als Ableitung (linear ab Beginn der Verlängerung).
7. **Garantiefall erfassen**: Grund (Gewährleistung · Garantie · Verlängerung · Funktionsgarantie · Kulanz),
   Ursprungs-Stück, Stunden, Material zum Einstand, Fremdkosten → Jahresliste «Garantiekosten / garantiepflichtiger
   Umsatz / Bestand am Stichtag / offene Fälle» für den Treuhänder.
8. `backlog.md` «Garantie und Gewährleistung» danach auf die Punkte unten kürzen.

## Muss eine Fachperson verbindlich bestätigen

1. **Anwalt:** Ist ein Hallenkran (Brücke, Katze, Kranbahn) ein unbewegliches Werk oder ein integriertes bewegliches
   Werk – und reicht «zum Einbau bestimmt»? (entscheidet, ob 5 Jahre für alle Mängel oder nur für Gebäudemängel).
2. **Anwalt:** Wortlaut Ziff. 10/11a (Art. 8 UWG, Ungewöhnlichkeit, § 479 BGB, VGG); Anwendbarkeit von OR 210 Abs. 4 im
   Werkvertrag mit Privaten; IPRG 120 «üblicher Verbrauch» und Rom I Art. 6 Abs. 4 lit. a für Aufbauten/Reparaturen
   in der Schweiz; Recht und Fristen in **Liechtenstein** (IPRG LI, ABGB/KSchG LI).
3. **Anwalt/FINMA:** Ist eine separat verkaufte Garantieverlängerung aufsichtsrechtlich keine Versicherung (VAG) – in
   CH und LI (FMA)?
4. **Treuhänder + Steueramt TG:** Pauschale 1 % für INEXXIO (Kranbau als Baunebengewerbe?) oder nur
   Erfahrungswerte; Beginn der linearen Auflösung der Garantieentgelte (ab Verkauf oder ab Beginn der Verlängerung).
5. **ESTV (Steuerauskunft Art. 69 MWSTG):** separat und später verkaufte Garantieverlängerung = Nebenleistung oder
   eigenständige Leistung; Bestätigung «keine Versicherungsleistung».

---

## Quellen

- Schlussabstimmungstext OR (Baumängel), 20.12.2024: https://www.parlament.ch/centers/eparl/curia/2022/20220066/Schlussabstimmungstext%201%20NS%20D.pdf
- Walder Wyss, Newsletter Nr. 217, Teilrevision Kauf- und Werkvertragsrecht (Nov. 2025): https://www.walderwyss.com/assets/content/publications/Newsletter-Nr.-217-DE_-Teilrevision-des-kauf-und.pdf
- CMS, Neuerungen Bau- und Immobilienrecht per 1.1.2026: https://cms.law/de/che/publication/legal-flash/wichtige-neuerungen-im-bau-und-immobilienrecht-per-1.-januar-2026
- Gauch, Revision 210 und 371 OR, recht 2012: https://www.unifr.ch/ius/stoeckli/de/assets/public/files/publications/PublikationenPeterGauch/Revision210u371recht2012H4.pdf
- BGE 93 II 242: https://servat.unibe.ch/dfr/bge/c2093242.html · BGE 113 II 264: https://www.servat.unibe.ch/dfr/bge/c2113264.html · BGE 106 II 333: https://justement.ch/de/doc/decision/ch/bge/106_ii_333
- Akeret, Verjährungsfristverkürzung und Haftungsbeschränkung: https://www.walderwyss.com/assets/content/publications/Verjaehrungsfristverkuerzung-und-Haftungsbeschr_Fabian-Akeret.pdf
- § 479 BGB: https://www.gesetze-im-internet.de/bgb/__479.html (§§ 438, 476, 634a, 309, 650 BGB aus dem Gesetz, Seite war bei der Prüfung nicht erreichbar)
- WKO, VGG Fristen und Beweislast: https://www.wko.at/gewerberecht/vgg-fristen-beweislast-warenkauf-ab-2022
- Steuerpraxis TG StP 30 Nr. 10: https://steuerpraxis.tg.ch/steuerpraxis/2026-09/stp-30-nr-10-ruckstellungspraxis · StP 30 Nr. 9: https://steuerpraxis.tg.ch/steuerpraxis/2026-09/stp-30-nr-9-ruckstellungen
- Zürcher Steuerbuch, Garantierückstellungen (Praxishinweis): https://www.zh.ch/de/steuern-finanzen/steuern/treuhaender/steuerbuch/steuerbuch-definition/garantierueckstellungen--praxishinweis-.html
- MWST-Branchen-Info 16 Versicherungswesen (PDF 6.2.2025): https://www.swissvat.ch/fileadmin/user_upload/MBI16_06.02.2025.pdf
- BFH XI R 16/17 (14.11.2018): https://datenbank.nwb.de/Dokument/772522/

Nicht selbst nachgelesen (aus Fachwissen, als solches markiert): IPRG 120, Rom I Art. 6, OR 958b/958c/959a, DBG 58,
MWSTG 8/19/40/69, ABGB § 933, KSchG § 9.
