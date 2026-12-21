# Garantieverlängerung – Expertenrunde (21.12.2026)

**Status:** Expertenrunde, keine verbindliche Auskunft. Keine Rechts- oder Steuerberatung.
**Runde:** Schweizer MWST-Fachperson · Treuhänder (OR, Swiss GAAP) · Wirtschaftsjurist CH mit Blick auf DE/AT.
**Gelesen:** `docs/backlog.md` «Garantie und Gewährleistung» (Z. 289–304), `docs/history/2026-12-21-garantie-expertenrunde-2.md`,
`backend/app/domain/warranty.py`, `backend/app/domain/vat_place.py` (`inland`, `decide`), `backend/app/domain/money.py` (`CODES`).
**Ausgangslage:** Ein Artikel «verlängert die Garantie um n Monate», die Rechnungsposition zeigt auf ein Stück eines
Kunden; geplant: Position erbt den Code der Ware, nur Kunden in CH/LI, im Ausland Halt.

Sicherheit: **hoch** = Gesetz/ESTV-Text gelesen bzw. eindeutig · **mittel** = herrschende Praxis, nicht wörtlich
belegt · **tief** = eigene Einschätzung, keine Quelle gefunden.

---

## Wichtigstes vorweg

1. **Der Code soll nicht «geerbt», sondern fest «Normalsatz 8.1 %» sein – mit Halt, sobald irgendetwas am Ausland
   hängt.** Unter der Bedingung «nur CH/LI» kommt beim Erben ohnehin immer 8.1 % heraus; das Erben holt aber `export`
   und `abroad` in Reichweite, die es gerade ausschliessen soll. Ist der Code der Ware nicht `normal`, ist das ein
   Zeichen für Ausland → Halt.
2. **Büsingen nicht über `vat_place.inland` zulassen.** Für die MWST ist Büsingen Inland, für Versicherungsteuer und
   Versicherungsaufsicht ist es Deutschland. Die Garantie-Regel braucht ihre eigene Länderliste (CH, LI – ohne DE 78266).
3. **Korrektur zur Runde 2:** «Sachleistung statt Geld hält die Garantie von einer Versicherung fern» stimmt für die
   **Schweiz** (ESTV), **nicht für Deutschland**: Der BFH hat die Steuerbefreiung als Versicherung ausdrücklich auch
   bei einer Reparatur in natura bejaht (XI R 16/17), und das BMF wendet das branchenunabhängig an. Der Halt für DE/AT
   bleibt also richtig und ist nötig.
4. **Datum korrigiert:** BFH XI R 16/17 ist vom **14.11.2018**; 2021 sind die BMF-Schreiben dazu (11.5., 18.6.,
   18.10.2021; anzuwenden ab 1.1.2023).

---

## 1. MWST Schweiz – Nebenleistung, eigenständige Leistung oder Versicherung?

### 1(a) Mit der Ware verkauft

**Antwort:** Nebenleistung zur Lieferung (Art. 19 Abs. 4 MWSTG), gleicher Code wie die Ware – bei einem Kran,
Aufbau oder Teil in CH/LI: **8.1 %**. **Keine** ausgenommene Versicherungsleistung (Art. 21 Abs. 2 Ziff. 18 MWSTG).

**Begründung:** Die ESTV sagt es wörtlich in der MWST-Branchen-Info 16 «Versicherungswesen», Ziff. 2.1: Verspricht
ein Unternehmen für **selbst hergestellte oder gelieferte Produkte** gegen ein zusätzliches Entgelt eine Leistung für
den Schadenfall (z. B. eine verlängerte Garantiedauer für Materialschäden), ist das keine selbständige,
ausgenommene Versicherungsleistung, sondern eine Nebenleistung. Eine Versicherungsleistung setzt nach MBI 16 Ziff. 1.2
u. a. voraus, dass die Leistung **selbständig** ist (Risikoübernahme als eigenes Geschäft, Ausgleich nach Statistik).
Die allgemeinen Kriterien der Nebenleistung (eng zusammenhängend, ergänzt/rundet die Hauptleistung ab, üblicherweise mit
ihr) stehen in der MWST-Info 04 «Steuerobjekt», Abschnitt «Mehrheit von Leistungen» (Unterziffer nicht nachgeprüft).

**Abgrenzung (Kriterien «Versicherung» vs. «eigene Garantie»):**

| eher eigene Garantie (steuerbar) | eher Versicherung (ausgenommen, Art. 21 Abs. 2 Ziff. 18) |
|---|---|
| Garantin ist, wer das Produkt hergestellt oder geliefert hat | Garantin ist ein Dritter (Versicherer), auch wenn der Händler vermittelt |
| deckt Material- und Fertigungsfehler des eigenen Produkts | deckt fremde Risiken: Unfall, Bedienfehler, Diebstahl, Elementar |
| Leistung: eigene Reparatur/Ersatz | Leistung: Geld bzw. Kostenersatz an Dritte |
| keine eigene Prämienkalkulation nach Risikokollektiv | Prämie nach Gesetz der grossen Zahl, Rückversicherung |

**Sicherheit:** hoch (MBI 16 Ziff. 2.1 wörtlich; Text aus Runde 2 übernommen, in dieser Runde nicht erneut am PDF geprüft).

**Hinweis:** Schweiz und Deutschland entscheiden **entgegengesetzt** (ESTV: Nebenleistung; BFH: eigenständige
Versicherungsleistung). Das ist kein Widerspruch im System, sondern zwei Rechtsordnungen – und der Grund für den Halt DE/AT.

### 1(b) Später getrennt verkauft (eigene Rechnung, Monate nach Lieferung)

**Antwort:** **Steuerbar zu 8.1 %**, ob man sie nun als (zeitversetzte) Nebenleistung oder als eigenständige
Dienstleistung einordnet:
- **eigenständig** → Dienstleistung, Ort am Sitz des Empfängers (Art. 8 Abs. 1 MWSTG, Empfängerortprinzip); Empfänger in
  CH/LI = Inland → **8.1 %**. Keine Sonderregel nach Art. 8 Abs. 2 einschlägig (insb. nicht lit. f «Grundstück»: versprochen
  wird eine Leistung am Kran, nicht eine Leistung am Grundstück; Sicherheit mittel).
- **Nebenleistung** → Code der Hauptleistung; die war bei Kunden in CH/LI 8.1 %.
- **Versicherung**: nein – MBI 16 Ziff. 2.1 knüpft an «selbst hergestellte oder gelieferte Produkte» an, nicht an den
  gleichzeitigen Verkauf.

Wird sie an einen **späteren Eigentümer** verkauft (Stück weiterverkauft), fehlt die Hauptleistung an diesen Empfänger
ganz – dann ist sie sicher eine eigenständige Dienstleistung (Ort: dessen Sitz).

**Sicherheit:** 8.1 % und «keine Versicherung»: mittel bis hoch. Einordnung Neben- vs. eigenständige Leistung: **tief** –
keine ausdrückliche ESTV-Aussage gefunden; nur über eine Steuerauskunft (Art. 69 MWSTG) verbindlich. Für das ERP ohne Folge.

**Fürs ERP:** In beiden Fällen **Code fest `normal`** (8.1 %, gültig nach `money.CODES`), Halt bei Empfänger-Sitz oder
Einsatzort ausserhalb CH/LI. Die MWST entsteht mit der Rechnung (Art. 40 Abs. 1 lit. a MWSTG), unabhängig von der
buchhalterischen Abgrenzung (siehe 3). Wird ausnahmsweise erstattet (AGB: nur, wenn INEXXIO nicht mehr leisten kann):
Entgeltsminderung mit Gutschrift (Art. 41 MWSTG) – das ERP kann das bereits (E5a).

---

## 2. Ausland: Export, LI, DE, AT

### 2(a) Ware exportiert (0 %), Verlängerung dazu

In der Schweiz wäre sie als Nebenleistung **ebenfalls 0 %** (`export`; später allein verkauft: `reverse` bzw.
`outside`). Die Schweizer MWST ist hier also nicht das Problem – das Problem ist das **Recht am Ort des Kunden**
(Versicherungsteuer, Versicherungsaufsicht, ausländische MWST). Darum: **Halt**, solange niemand das im Zielland geklärt hat.

### 2(b) Liechtenstein

- **MWST:** unproblematisch. LI ist Zollanschlussgebiet, also Inland nach Art. 3 Bst. a MWSTG (LI hat ein gleichlautendes
  eigenes MWSTG); Rechnung mit 8.1 % wie in CH. Sicherheit: hoch.
- **Versicherung:** LI ist EWR-Staat, die Aufsicht (FMA) folgt Solvency II, nicht dem Schweizer VAG. Der EuGH hat eine
  entgeltliche Garantieverlängerung eines **Dritten** als eigenständige Versicherungsleistung eingeordnet (EuGH
  16.7.2015, C-584/13, *Mapfre asistencia*); eine eigene Herstellergarantie ist dort nicht entschieden. Eine
  liechtensteinische Versicherungsteuer im Sinne DE/AT ist mir nicht bekannt; die Schweizer Stempelabgabe auf
  Versicherungsprämien (Art. 21 ff. StG, gilt über den Zollvertrag auch in LI) träfe nur eine echte Versicherung.
- **Ergebnis:** LI zulassen ist **vertretbar**, aber weniger sicher als CH. Sicherheit: mittel (MWST hoch, Aufsicht tief).

### 2(c) Deutschland

- **USt/VersStG:** BFH 14.11.2018, XI R 16/17: Die entgeltliche Garantiezusage eines Kfz-Händlers ist **keine
  Nebenleistung** zur Lieferung, sondern eine **eigenständige Versicherungsleistung** (§ 4 Nr. 10 lit. a UStG) – **auch,
  wenn im Schadenfall in natura repariert wird**. Das BMF setzte das um (Schreiben 11.5.2021, BStBl I 2021, 781; Ergänzung
  18.6.2021: **branchenunabhängig**; Übergang bis 31.12.2022 nach 18.10.2021). Folge: Der Verkäufer ist **Versicherer
  im Sinne des VersStG**, schuldet Versicherungsteuer (allgemein 19 %), muss sich anmelden und aufzeichnen.
- **Herstellergarantie:** Ob eine Garantie, die der **Hersteller** gibt, ebenso erfasst ist, ist umstritten; Teile der
  Literatur (z. B. Rödl & Partner 2023) sehen keine Änderung für Herstellergarantien. **INEXXIO ist aber Herstellerin
  und Verkäuferin in einem** und verkauft die Verlängerung direkt an ihren Käufer gegen Entgelt – das ist genau der
  Fall der BMF-Schreiben. Sicherheit: mittel.
- **Aufsicht:** Ist es Versicherung, betriebe INEXXIO aus einem Drittstaat Versicherungsgeschäft in DE – das braucht
  eine Erlaubnis der BaFin (eigene Einschätzung nach VAG-DE, Sicherheit mittel). Das ist das eigentliche Hindernis,
  nicht die Steuer.
- **Ergebnis:** Halt bestätigt. Sicherheit: hoch für «Risiko real», mittel für die genaue Folge bei INEXXIO.

### 2(d) Österreich

Österreich besteuert Versicherungsverträge mit Risiko in AT (VersStG 1953, allgemein 11 %); Fachliteratur (KPMG AT,
Juni 2023 «Versicherungssteuer statt Umsatzsteuer») zeigt dieselbe Richtung wie DE für entgeltliche Garantien. Die
Einzelheiten habe ich **nicht** am Text geprüft. Sicherheit: tief bis mittel → Halt.

### 2(e) Welches Land zählt?

Für Versicherungsteuer und Aufsicht gilt der **Ort des Risikos**: bei beweglichen Sachen in der Regel Wohnsitz bzw.
Sitz des Versicherungsnehmers, bei **zugelassenen Fahrzeugen der Zulassungsstaat** (Solvency-II-Systematik; eigene
Einschätzung, Sicherheit mittel). Für INEXXIO: Fahrzeugaufbau auf einem deutsch zugelassenen Lkw = DE, auch wenn der
Kunde in CH sitzt.

**Fürs ERP:** Verkauf nur, wenn **Sitz/Wohnsitz des Rechnungsempfängers** **und** **Einsatzland des Stücks** (bei
Fahrzeugen: Zulassungsland) in **{CH, LI}** liegen – Büsingen ausgeschlossen. Sonst Halt mit Satz.
Die Regel «nur CH und LI, sonst Halt» ist als **vorsichtige Regel bestätigt**.

---

## 3. Treuhänder – Buchung

**Konten** (Vorschlag nach KMU-Kontenrahmen, Nummern vom Treuhänder festzulegen):
- Ertrag: eigenes Konto **«Erlöse Garantieverlängerung»** in der Klasse 3 (Dienstleistungserlöse), getrennt vom Warenerlös.
- Bilanz: **passive Rechnungsabgrenzung** (Klasse 2, «Erhaltene Garantieentgelte»); der Teil, der mehr als 12 Monate
  nach dem Bilanzstichtag aufgelöst wird, als langfristig ausweisen oder im Anhang nennen (OR 959a Abs. 2).

**Abgrenzung:** OR 958b Abs. 1 (zeitliche Abgrenzung), Realisationsprinzip OR 958c Abs. 1 Ziff. 5 (vorsichtig). Erlös
bei Rechnung **ganz abgegrenzt**, Auflösung **linear über die Laufzeit der Verlängerung**, **ab ihrem Beginn** = dem
Ende der bis dahin laufenden Garantie (vorher leistet sie nichts, die Grundgarantie und die Gewährleistung decken
das Risiko). Linear ist eine anerkannte Vereinfachung; zeigen die Erfahrungswerte, dass Fälle gegen Ende häufiger
sind, wäre eine progressive Auflösung genauer (erst mit Daten).
Endet die Garantie vorzeitig (Stück dauerhaft ausserhalb CH/LI, AGB-Vorschlag 11a.6) und wird nicht erstattet: der Rest
wird **sofort Ertrag**.
Swiss GAAP FER (falls je angewandt): Ertrag ebenfalls über den Leistungszeitraum; Ergebnis gleich.
Steuerlich (DBG 58, StG TG: Massgeblichkeit) ist eine solche Abgrenzung keine Rückstellung, sondern bildet die
Realisation ab; üblicherweise anerkannt.
**Sicherheit:** Methode hoch; «Beginn erst nach der Grundgarantie» mittel (Alternative: linear ab Verkauf über die ganze
Restdauer – der Treuhänder wählt einmal und wendet stetig an).

**Garantierückstellung (StP TG 30 Nr. 9):** Für die **Verlängerung** braucht es neben der Abgrenzung **keine** zweite
Rückstellung für dasselbe Risiko – die abgegrenzten Erlöse decken es. Eine Rückstellung zusätzlich nur, wenn die
erwarteten Kosten die noch abgegrenzten Erlöse übersteigen (verlustbringender Vertrag) – mit Erfahrungswerten belegt.
Die Garantierückstellung für **Gewährleistung und Grundgarantie** bleibt davon getrennt (Runde 2: Erfahrungswerte;
die Pauschale 1 % gilt nach Entscheid des Inhabers nicht).

**Was das ERP speichern muss** (nur Eingegebenes, der Rest abgeleitet – Leitbild «Ableitung statt Spalte»):
- je verkaufter Verlängerung: die **Position** (Geldzeile mit `net_chf`, Datum der Rechnung), das **Stück**, die **Monate n**;
- am Stück: **Lieferung bzw. Abnahme** (Beginn, E10b) und die Garantie des Artikels (`articles.warranty_months`, gibt es).

**Was es ableitet:**
- `Beginn` = Ende der Garantie vor dieser Verlängerung (`warranty.warranty_until(delivered, months, extended_before)`;
  ohne Garantie: die Lieferung), `Ende` = `add_months(Beginn, n)`;
- Stand der Abgrenzung an jedem Stichtag = Netto × verbleibende Tage / Laufzeit-Tage (vor Beginn: alles), Ertrag je
  Monat/Jahr = Differenz der Stände; eine Liste zum Jahresabschluss (bis die Buchhaltung im ERP steht).
- Tagesgenau statt monatsweise ist genauer und nicht aufwendiger; Rundung je Jahr auf Rappen, Rest im letzten Jahr.

---

## 4. Jurist – Inhalt der AGB-Ziffer und VAG

### 4(a) Mindestinhalt (AGB-Ziffer und Papier «Garantienachweis»)

Der Vorschlag Ziff. 11a aus Runde 2 deckt das Wesentliche. Mindestens:
1. **Garantin** (Firma, Anschrift, E-Mail) und **Stück** (Artikel, Nummer/Seriennummer).
2. **Verhältnis zur Gewährleistung:** freiwillig, **zusätzlich**, schränkt die gesetzlichen Rechte nicht ein, diese
   sind unentgeltlich (gegenüber Konsumenten in DE/AT Pflicht nach § 479 BGB bzw. VGG; in CH Gebot von Art. 8 UWG).
3. **Gedeckte Fehler** (Material- und Fertigungsfehler), **Leistung** (Reparatur oder Ersatz nach Wahl von INEXXIO, Arbeit,
   Teile, Anfahrt), **keine Geldleistung** ohne vorherige Zustimmung.
4. **Beginn und Ende**: Beginn = Ende der laufenden Garantie, Dauer n Monate, Enddatum auf dem Papier ausgeschrieben.
5. **Voraussetzungen**: Bedienung nach Anleitung, Wartung und Prüfung in den Intervallen (Nachweis), Meldung innert Frist
   schriftlich, Prüfung durch INEXXIO.
6. **Ausschlüsse**: Verschleiss, Verbrauchsmaterial, Bedienfehler, Überlast, Unfall, höhere Gewalt, fehlende Wartung,
   Eingriffe Dritter, Gebühren, Folgeschäden.
7. **Gebiet**: nur Einsatz in CH/LI; Ende bei dauerhaftem Einsatz anderswo.
8. **Übertragung**: geht mit dem Stück auf den neuen Eigentümer über, wenn gemeldet (vorgeschlagen; alternativ «nicht
   übertragbar» – dann sinkt der Wert, und die Abgrenzung muss bei Verkauf enden).
9. **Erstattung**: grundsätzlich keine; ausser INEXXIO kann nicht mehr leisten.
10. **Frist für Ansprüche aus der Garantie**: Fehler innerhalb der Laufzeit gemeldet → Anspruch bleibt; ohne Regel gälte
    die allgemeine Verjährung (OR 127, 10 Jahre; eigene Einschätzung zur Einordnung als Garantievertrag eigener Art,
    Sicherheit mittel).
11. **Recht und Gerichtsstand** wie Ziff. 15.

Sicherheit: mittel – Wortlaut muss ein Anwalt prüfen.

### 4(b) Ist es ein Versicherungsvertrag nach VAG (FINMA-Bewilligung)?

**Antwort:** In der Schweiz **eher nein**, solange es eine akzessorische Garantie der Herstellerin für **ihre eigenen**
Stücke gegen **eigene** Fehler mit **Sachleistung** ist. Bewilligungspflichtig ist nach Art. 2 und 3 VAG die Ausübung der
Versicherungstätigkeit; VAG und VVG definieren die Versicherung nicht. Nach der Praxis des Bundesgerichts braucht es
kumulativ: Risiko, Leistung des Versicherten (Prämie), Leistung des Versicherers im Risikofall, **Selbständigkeit der
Operation** und Kompensation der Risiken nach den Gesetzen der Statistik (BGE 114 Ib 244 – dort war gerade die
Selbständigkeit streitig). Einer Garantie, die als Teil der eigenen Lieferung das eigene Leistungsversprechen erweitert,
fehlt in der Regel die Selbständigkeit. Dieselbe Linie zieht die ESTV in MBI 16 Ziff. 1.2/2.1.

**Was die Einordnung kippen kann** (vermeiden):
- Deckung fremder Risiken (Unfall, Bedienfehler, Diebstahl, Elementar);
- Geldleistung oder Kostenersatz an Dritte statt eigener Reparatur;
- Verkauf für **fremde** Produkte oder als losgelöstes Produkt an Dritte, die nie bei INEXXIO gekauft haben;
- Prämien nach Risikokollektiv kalkuliert, Rückversicherung, Werbung als «Versicherung».

**Sicherheit:** mittel. Ein Entscheid oder eine FINMA-Aussage genau zu Hersteller-Garantieverlängerungen wurde **nicht
gefunden**. Für LI (FMA, Solvency II) und DE/AT siehe 2 – dort deutlich unsicherer.

---

## 5. Nur während der Garantie oder auch danach?

**Empfehlung: nur, solange die Garantie des Stücks läuft** (`warranty_until` ≥ Tag des Verkaufs; beim Verkauf mit der
Ware ohnehin). Danach **nicht** – oder höchstens später mit einer **kostenpflichtigen Zustandsprüfung durch INEXXIO**
vorher (Mängel behoben, Prüfprotokoll als Dokument am Stück), bis ein Bedarf da ist.

**Gründe:**
- **Antiselektion:** nach Ablauf kauft sie, wer schon ein Problem sieht.
- **Lückenlose Deckung:** eine Garantie nach einer Lücke ist keine «Verlängerung» mehr, sondern eine neue Zusage auf ein
  gebrauchtes Stück – inhaltlich und rechtlich näher an einer Versicherung (Risikoübernahme für einen Gegenstand in
  unbekanntem Zustand) und weiter weg von der ESTV-Nebenleistung «zum gelieferten Produkt». Sicherheit: tief (eigene
  Einschätzung), aber jede Abweichung erhöht das Risiko, keine senkt es.
- **Gewährleistung ist kein Massstab:** die Verlängerung verlängert die **Garantie**, nicht die Gewährleistung. Läuft nur
  noch die Gewährleistung (Artikel ohne Garantie), beginnt die Verlängerung mit der Lieferung und läuft daneben – zulassen,
  aber nur bis zum Ende der Gewährleistung verkaufen (sonst entsteht wieder die Lücke).

**Fürs ERP:** Halt, wenn `heute > warranty_until(…)` bzw. (ohne Garantie) `heute > legal_until(…)`; und Halt ohne
bekanntes Lieferdatum (dann lässt sich der Beginn nicht rechnen).

---

## Regel fürs ERP

| Regel | Begründung | Quelle | Sicherheit |
|---|---|---|---|
| Code der Verlängerung **fest `normal` (8.1 %)**, nicht vom Code der Ware geerbt | In CH/LI identisch; Erben macht `export`/`abroad` erreichbar | Art. 19 Abs. 4, Art. 8 Abs. 1 MWSTG; MBI 16 Ziff. 2.1 | hoch |
| Ist der Code der Ware am selben Auftrag nicht `normal` (Export, Ort im Ausland …) → **Halt** | Zeichen für Auslandbezug | wie oben | hoch |
| Verkauf nur, wenn **Rechnungsempfänger-Sitz und Einsatzland** (Fahrzeug: Zulassungsland) in **{CH, LI}** – **Büsingen ausgeschlossen** | Versicherungsteuer/Aufsicht DE/AT; Büsingen ist für VersStG Deutschland | BFH XI R 16/17; BMF 11.5./18.6.2021; eigene Einschätzung zum Risikoort | hoch (DE), mittel (AT, LI) |
| Keine ausgenommene Leistung (nie Code «ausgenommen» oder ohne MWST) | eigene Herstellergarantie ist keine Versicherung | Art. 21 Abs. 2 Ziff. 18 MWSTG; MBI 16 Ziff. 1.2, 2.1 | hoch (zusammen), mittel (später allein) |
| Später allein verkauft: ebenfalls `normal`, an den aktuellen Eigentümer | eigenständig oder Nebenleistung – gleicher Satz | Art. 8 Abs. 1 MWSTG | mittel |
| Verkauf nur, solange die Garantie läuft (ohne Garantie: die Gewährleistung); sonst Halt | Antiselektion, Nähe zur Versicherung | eigene Einschätzung | mittel |
| Halt ohne Lieferdatum des Stücks | Beginn nicht rechenbar | – | hoch |
| Gespeichert: Position (Netto CHF), Stück, Monate n. Abgeleitet: Beginn = Ende der bisherigen Garantie, Ende = Beginn + n | Ableitung statt Spalte | Leitbild; `warranty.warranty_until`, `add_months` | hoch |
| Eigene Ertragsart «Garantieverlängerung», Erlös passiv abgegrenzt, linear ab Beginn der Verlängerung, tagesgenau | zeitliche Abgrenzung | OR 958b Abs. 1, 958c Abs. 1 Ziff. 5, 959a Abs. 2 | hoch (Methode), mittel (Beginn) |
| Endet die Garantie vorzeitig ohne Erstattung → Rest sofort Ertrag; mit Erstattung → Gutschrift (Entgeltsminderung) | | OR 958b; Art. 41 MWSTG | mittel |
| MWST mit der Rechnung, nie abgegrenzt | vereinbartes Entgelt | Art. 40 Abs. 1 lit. a MWSTG | hoch |
| Keine zusätzliche Garantierückstellung für die Verlängerung (nur bei erwarteten Kosten > Abgrenzung) | sonst doppelt | StP TG 30 Nr. 9 | mittel |
| Garantienachweis als Papier am Stück mit Garantin, Stück, Beginn/Ende, Gebiet, Leistung, Ausschlüssen, «zusätzlich zur Gewährleistung» | Transparenz; B2C DE/AT Pflicht | § 479 BGB; Art. 8 UWG | mittel |
| Leistung nur in natura (Reparatur/Ersatz), keine Deckung fremder Risiken | hält die Zusage in CH von der Versicherung fern | BGE 114 Ib 244 (Selbständigkeit); MBI 16 Ziff. 1.2 | mittel |

## Bleibt offen für eine verbindliche Auskunft

1. **ESTV (Steuerauskunft nach Art. 69 MWSTG):** später und getrennt verkaufte Garantieverlängerung, auch an einen
   späteren Eigentümer – Nebenleistung oder eigenständige Dienstleistung; Bestätigung «keine Versicherungsleistung».
   (Am Satz 8.1 % ändert es voraussichtlich nichts.)
2. **Anwalt Aufsichtsrecht / FINMA (CH) und FMA (LI):** Hersteller-Garantieverlängerung gegen Entgelt keine
   bewilligungspflichtige Versicherungstätigkeit – in LI unter Solvency II besonders.
3. **Steuerberater DE und AT** (nur, falls je im Ausland verkauft werden soll): Versicherungsteuer und Aufsicht für eine
   Hersteller- und Verkäufergarantie eines Schweizer Unternehmens (BMF-Schreiben 2021 im Volltext, österreichische
   Praxis); bis dahin Halt.
4. **Treuhänder:** Kontonummern; Beginn der Auflösung (ab Beginn der Verlängerung oder ab Verkauf) – einmal wählen,
   stetig anwenden; ob progressiv statt linear, sobald Erfahrungswerte vorliegen.
5. **Anwalt (Vertrag):** Wortlaut Ziff. 11a samt Übertragbarkeit, Erstattung, Gebiet, Frist für Ansprüche; Verkauf nach
   Ablauf nur mit Zustandsprüfung.

---

## Quellen

- MWST-Branchen-Info 16 Versicherungswesen (PDF 6.2.2025), Ziff. 1.2, 2.1: https://www.swissvat.ch/fileadmin/user_upload/MBI16_06.02.2025.pdf (Wortlaut aus Runde 2, in dieser Runde nicht erneut geöffnet)
- BFH 14.11.2018, XI R 16/17 (Garantiezusage Kfz-Händler = Versicherungsleistung, auch bei Sachleistung): https://www.datev-magazin.de/nachrichten-steuern-recht/steuern/umsatzsteuer-versicherungsteuer-garantiezusage-eines-kfz-haendlers-als-versicherungsleistung-bfh-urteil-vom-14-november-2018-xi-r-16-17-55539
- BMF-Schreiben 11.5.2021 (BStBl I 2021, 781), 18.6.2021, 18.10.2021: https://www.ey.com/de_de/technical/steuernachrichten/bmf-zu-garantiezusagen-eines-verkaeufers-als-versicherungsleistung-update · https://blogs.pwc.de/de/steuern-und-recht/article/228727/update-bmf-garantiezusagen-als-umsatzsteuerfreie-versicherungsleistung/ · https://www.iww.de/gstb/steuerrecht-aktuell/umsatzsteuer-garantiezusagen-von-kfz-haendlern-bmf-verlaengert-uebergangsfrist-f141196
- Rödl & Partner, 18.4.2023 (Herstellergarantien): https://www.roedl.com/insights/umsatzsteuer-entgeltliche-garantiezusage-versicherungsleistungen-neuregelung/
- CMS, Neuausrichtung der Umsatzsteuer bei Garantieverlängerungen: https://cms.law/de/deu/legal-updates/zur-neuausrichtung-der-umsatzsteuer-bei-garantieverlaengerungen
- KPMG Österreich, Tax News 06/2023 «Versicherungssteuer statt Umsatzsteuer»: https://kpmg.com/at/de/media/newsletter/tax-news/2023/06/tn-versicherungssteuer-statt-umsatzsteuer.html (nicht im Volltext gelesen)
- BGE 114 Ib 244 (Merkmale des Versicherungsbegriffs, Selbständigkeit): https://www.servat.unibe.ch/dfr/bge/b1114244.html
- Uni Zürich, Skript Versicherungsrecht (Versicherungsbegriff nicht im Gesetz definiert): https://www.uzh.ch/cmsssl/ius/dam/jcr:e33f6f7c-85f5-46db-8720-e5b995048390/wpp_versicherungsrecht_ml_fs21.pdf
- Steuerpraxis TG StP 30 Nr. 9: https://steuerpraxis.tg.ch/steuerpraxis/2026-09/stp-30-nr-9-ruckstellungen

Nicht selbst nachgelesen (aus Fachwissen, als solches markiert): MWSTG Art. 3, 8, 19, 21, 40, 41, 69; MWST-Info 04
(Unterziffer zur Nebenleistung); OR 127, 958b, 958c, 959a; VAG Art. 2, 3; StG Art. 21 ff.; EuGH C-584/13 *Mapfre*;
VersStG DE/AT (Sätze 19 % und 11 %); Risikoort nach Solvency II; § 479 BGB, VGG.
