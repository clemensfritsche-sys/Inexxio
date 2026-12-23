# R13 · Produktabos durchgespielt: Lieferabo und Miet-/Nutzungsabo

Stand 18.12.2026 · reine Konzeptarbeit, das Repo ist nur gelesen. Grundlage: r12-prozess (Modell C: Start · Schritte ·
Schluss), r13-experten (V2, V6, V7, V8 «später», V9, V10), r13-bau (Tore), r12-treuhand (M1, M2, M5, A1, A7, J2, J3),
r9-synthese (K13), r12-entscheide, CLAUDE.md «Die Wiederholung» und «Zahlung», `domain/loop.py`, `services/loop.py`,
`services/consumption.py` (`_free`, `free_numbers`), `domain/voucher.py` (`SERVICE_DATE_LABEL`),
`docs/history/konzept/wiederkehr.md`.

Runde: **VS** Vertrieb/Servicegeschäft Maschinenbau · **TH** Treuhänder/MWST · **PA** Softwarearchitekt ·
**WM** Werkstattmeister · **PD** Produkt-Design · **RT** Red Team. **G1** robust · **G2** einfach · **G3** günstig.

## Kurz für den Inhaber

1. **Lieferabo geht fast ganz mit dem, was gebaut ist.** Die Wiederholung (Takt, FIFO je Zeile, wartet, Beenden,
   stille Zusage) trägt den Fall. Es fehlen vier kleine Dinge: **«Kündigen zum Datum»**, **Lieferstopp bei Mahnung**,
   eine **Vorwarnung, wenn Ware fehlt**, und der **Leistungszeitraum auf der Rechnung**. Ein neuer Begriff ist nicht
   nötig. Aufwand ≈ 4–6 Personentage.
2. **Miete: kein neuer Datensatz «Vertrag».** Wir empfehlen das **Mietstück als Halter**. Der Mietvertrag ist ein
   Stück (wie «INEXXIO 365», V6, schon entschieden). Er läuft monatlich in der Wiederholung und trägt die Rechnung. Das
   Gerät **liegt im Mietstück** (Ort-Zeiger, gibt es schon), und das Mietstück liegt beim Kunden. So weiss das System
   ohne neues Feld, welches Gerät bei wem gemietet ist. Das Gerät steckt in keinem Auftrag und ist darum frei für
   Service, Tausch, Rückgabe und Kauf.
3. **Ein echter Fehler ist heute schon da, auch ohne Miete:** «frei bei uns» heisst im Code nur «Status Freigegeben»
   (`consumption._free`), nicht «liegt bei uns». Ein eigenes Gerät beim Kunden (Mietgerät, Ersatzgerät, Leihgerät)
   würde von FIFO gegriffen und als Bestand gezählt. Das muss für die Miete zuerst behoben werden.
4. **MWST, offen gesagt:** Miete ist im Schweizer MWST-Recht **keine Dienstleistung, sondern eine Lieferung**
   (Gebrauchsüberlassung, MWSTG Art. 3 Bst. d Ziff. 3). Im Inland ist das Ergebnis gleich (8.1 %). Im Ausland ist es
   anders, darum **bauen wir Miete vorerst nur im Inland**.
5. **Eine Regel der Wiederholung passt nicht für Lieferungen:** «Keine Periode geht verloren» ist richtig für Miete
   und Prüfungen. Für Verbrauchsware ist sie falsch: Nach einem langen Halt bekäme der Landwirt drei Quartale Öl auf
   einmal. Hier braucht es deinen Entscheid (Frage 1).

---

## 0 · Was gebaut ist und was das neue Modell ändert

| Baustein | heute (Code) | im neuen Modell C (r12/r13) | Folge für Abos |
|---|---|---|---|
| Wiederholung | `loop.set` beim Freigeben, Nachfolger als 1:1-Kopie im Takt, `wartet` / `geht nicht mehr`, `Beenden` endgültig, Ändern gibt es nicht (O14) | bleibt; V8 (Wiederholung = Frist) **später** | trägt beide Fälle |
| Zahlung je Periode | jedes Mal Offerte → Zusage → Rechnung; die stille Zusage (`_carry_agreement`) macht Offerte und AB als Dokumente | Start «Geld vorher: nichts», **Rechnung am Schluss**, nur für gute Stücke | Je Periode reicht die Rechnung. Offerte und AB je Periode fallen weg; die Zusage zum Abo ist die des ersten Auftrags |
| Eigentum | jüngster Zahlungsbeleg: «geht an die Partei» → Verkauft, «geht an uns» → Freigegeben | gleich (r13: «Eigentum» bleibt) | Mietgerät: nie ein Beleg «an die Partei», bleibt unser |
| Ort | Zeiger, Halter = Instanz · Person · Firma · Träger | gleich | Gerät im Mietstück, Mietstück beim Kunden |
| Frei / Bestand | `Freigegeben` + keine offene Zugehörigkeit | V2: Zustand ist eine Ableitung | **Lücke**: der Ort zählt nicht |
| Rechnung | ein `Leistungsdatum` (`service_date`) | J2 Rechnungsart, J3 Steuercode (Treuhand) | Für Miete braucht es **von–bis** |

**Widerspruch zum Festhalten (RT gegen RT):** V8 wurde mit «die Wiederholung zahlt heute Rechnungen» auf «später»
geschoben. In Prod stehen aber **0 Aufträge** (Entscheid R12-1). Die Wiederholung zahlt also heute **keine**
Rechnung. «Später» bleibt richtig (G3: nicht zwei Dinge auf einmal umbauen), aber nicht aus diesem Grund. Mit dem
Neubau des Belegs (Rechnung am Schluss) darf die stille Zusage **schrumpfen**; das spart Code und Papier.

---

## 1 · Fall Lieferabo

**Beispiel:** Landwirt Huber, Heukrananlage. Jedes Quartal 2 Kanister Hydrauliköl 20 l, 1 Filtersatz und 10
Messerklingen zum Festpreis, geliefert mit der Service-Tour.

### 1.1 Vorlage «Lieferung ab Lager» (Modell C)

- **Start:** aus dem Lager · Geld vorher: Offerte und Zusage abwarten (gilt nur im ersten Auftrag, siehe 1.3)
- **1 Rüsten** · Lager · Prüfpunkt «vollständig nach Lieferschein?» Ja/Nein · prüft selbst · nicht gut: nacharbeiten 1×
- **2 Liefern** · Lager · Wo: beim Kunden · Prüfpunkt «Unterschrift Kunde» · prüft selbst
- **Schluss:** gut → zum Kunden · Papiere: Lieferschein · **Rechnung am Schluss**, Preise vorgegeben

**Am Auftrag:** drei Zeilen, je «aus dem Lager / FIFO» (heute `loop.FIFO`). Wiederholung: vierteljährlich, ab
1.3.2027, bis auf Widerruf.

**WM:** Öl verkaufen wir **als Kanister** (ein Stück). Liter aus einem 200-l-Fass abzufüllen geht heute nicht.
Entnahme aus einem «Stück mit Inhalt» gibt es nur im Verbrauch für ein Produkt (`consumption._draw`), nicht als
Verkauf. Wer lose Liter verkaufen will, braucht «Teilmenge verkaufen». **Das ist nicht geplant** (Frage an
Lager/Einkauf, nicht an dieses Konzept).

### 1.2 Periode für Periode

| Zeitpunkt | Was passiert | Tor / Regel | Geld / MWST | Eigentum / Ort | Aufgabe (Fähigkeit) |
|---|---|---|---|---|---|
| **P0 Abschluss** | Auftrag 1 freigegeben (Anlegen = Freigeben). Die Offerte nennt die Wiederholung im Satz («vierteljährlich, ab 1.3.2027, bis auf Widerruf», `loop.sentence`) und die Kündigungsfrist (AGB) | Tor **geld**: Arbeit erst mit Zusage | Offerte, Zusage per Link | Stücke liegen bei uns | Offerte freigeben (Büro) |
| **P1 1.3.** | Rüsten → Liefern → Schluss | Tor **papiere**: hinaus nur mit Lieferschein; Tor **rechnung**: erst am Schluss | Rechnung 8.1 % (Öl, Teile; **nicht 2.6 %**, das gilt für Futter, Saatgut, Dünger), «Prüfen und freigeben» | Schluss «zum Kunden» + Beleg «geht an die Partei» → **Verkauft**, Ort Huber | Rüsten, Liefern (Lager); Rechnung (Büro) |
| **P2…n** | Der Takt legt den Nachfolger am Termin an (`create_next`), mit FIFO aus dem Lager | Nachfolger nur, wenn alles frei ist (`loop.problem`) | **neu:** keine Offerte, keine AB je Periode. Die Zusage von P0 trägt (heute: stille Zusage mit 2 Papieren je Periode) | wie P1 | wie P1 |
| **Ware fehlt** | Nachfolger «**wartet**: Filtersatz: 1 gebraucht, 0 frei» (heute so gebaut). Er geht nie mit einem Teil los | Nichtverfügbarkeit ist kein Zustand | – | – | «zu tun»: Nachschub (Büro). **Neu:** Vorwarnung 14 Tage vorher als Ableitung (siehe 1.4) |
| **Lange gewartet** | heute: alle fälligen Perioden entstehen nacheinander (Grundsatz 5) | – | – | – | **Widerspruch**, siehe Frage 1 |
| **Menge ändert sich, dauernd** | Ändern gibt es nicht (O14). Weg: «Kündigen zum 31.5.» + neuer Auftrag mit Wiederholung ab 1.6. | – | neue Offerte mit neuer Menge, der Kunde sagt zu | – | Büro |
| **Menge einmalig mehr** | Ein Auftrag von Hand daneben; er verschiebt den Kalender nicht (Grundsatz 5) | – | eigene Rechnung | – | Büro |
| **Menge einmalig weniger** | Modell C: Beim Rüsten bleibt die Zeile «nicht nötig» (mit Grund und Namen). Die Rechnung am Schluss rechnet nur, was hinausging | Tor **manchmal** | Rechnung nur über Geliefertes | – | Lager. **Heute geht das nicht** (Positionen sind mit der stillen Zusage festgeschrieben, nur «Stornieren») |
| **Preisänderung** | wie dauernde Mengenänderung: Kündigen zum Stichtag + neue Kette, deren Offerte den neuen Preis trägt. Sagt der Kunde nicht zu, endet das Abo am Stichtag (Änderungskündigung) | – | Sätze mit Gültigkeit (M5) erst, wenn die MWST wechselt | – | Büro; Aufgabe «Offerte offen» |
| **Kündigung mit Frist** | **neu:** «Kündigen zum <Datum>» am neuesten Auftrag. Die Kette läuft bis dahin und endet dann von selbst. Heute gibt es nur «Beenden» sofort oder «Bis» im Entwurf | – | letzte Rechnung normal | – | Büro |
| **Kunde zahlt nicht** | Mahnung 3 Stufen, von Hand (gebaut). **Neu (Vorschlag):** Ab 2. Mahnstufe einer Rechnung der Partei **wartet** der Nachfolger («wartet: Rechnung … in 2. Mahnung»), als Satz in `loop.problem` | ein Satz mehr in der bestehenden Prüfung, kein Zustand | – | – | Mahnen (Büro); «zu tun» nennt den Halt |

### 1.3 Zahlen: je Lieferung oder jährlich im Voraus

| Variante | Wie im ERP | G1 | G2 | G3 | MWST / Abschluss (TH) |
|---|---|---|---|---|---|
| **a · Rechnung je Lieferung** (30 Tage) | Rechnung am Schluss jeder Periode | + | + | + | Steuer mit der Rechnung; Ertrag mit der Lieferung. Sauber |
| **b · Vorauszahlung je Lieferung** (Frist 0) | heute gebaut: Die Stücke passieren erst mit dem Geld (`voucher.passable`); unbezahlt hält der Auftrag, der Nachfolger wartet | + | + | + | Steuerpunkt mit der Zahlung (Art. 40 Abs. 1 Bst. c), Quittung als Papier. **Der Lieferstopp ist hier schon eingebaut** |
| **c · Jährlich im Voraus**, als Abo-Stück | Zwei Ketten: «Lieferabo Huber 2027» (Leistungs-Stück, jährlich, Rechnung über 4 Lieferungen) + vierteljährliche Lieferkette mit Preis 0 («Abgeben ohne Preis», gebaut) | o | – | + | Die Jahresrechnung ist eine **Vorauszahlung**: Steuer mit Rechnung bzw. Zahlung, sie nennt den **Zeitraum** (Q1–Q4). In der Bilanz ist sie eine **erhaltene Anzahlung** (2030), Ertrag erst mit jeder Lieferung (A1). Die Lieferungen zu 0 tragen keinen Wert → die Abgrenzung macht der TH am Jahresende von Hand. Läuft das Jahr über einen Satzwechsel (M5), wird es falsch |
| **d · Anzahlung auf den Vertrag** und Lieferrechnungen mit Abzug | Anzahlungsrechnung + je Lieferung Schlussrechnung mit Abzug (M2), über Aufträge hinweg | + | – | – | korrekt, aber M2 über eine Kette ist der teuerste Bau |

**Empfehlung:** **a** als Normalfall, **b** für Kunden, denen wir nicht trauen (Lieferstopp gratis). **c** nur auf
ausdrücklichen Wunsch und ohne neuen Code. **d** nicht bauen. **VS:** Landwirte wollen jährlich zahlen, wenn es
Skonto gibt. Skonto auf Rechnung je Lieferung ist einfacher als Vorauszahlung.

### 1.4 Was fehlt, Aufwand (Personentage, mit KI-Hilfe, inkl. Tests)

| # | Neu | Begriff? | Aufwand |
|---|---|---|---|
| L1 | **Kündigen zum Datum**: `loop.ended` mit `on`, `go_on` achtet darauf; Karte «endet am …, letzte Lieferung am …» | nein (Wort «Kündigen» statt «Beenden», das sofortige Beenden ist `on = heute`) | 0.5–1 |
| L2 | **Lieferstopp**: Satz in `loop.problem` «Rechnung … der Partei in 2. Mahnung» | nein | 0.5–1 |
| L3 | **Vorwarnung**: 14 Tage vor dem Termin rechnet eine Aufgabe nach, ob FIFO reicht (`_draft` ohne Anlegen), Schlüssel `loop-short:<Nr>` | nein (Ableitung, legt nichts an) | 1 |
| L4 | **Leistungszeitraum** auf der Rechnung (von–bis statt nur `service_date`), MWSTG Art. 26 Abs. 2 Bst. c «Datum oder Zeitraum» | nein | 1 (gemeinsam mit M2) |
| L5 | Je Periode keine Offerte/AB mehr (Rechnung am Schluss) | nein, **weniger** Code | im Neubau des Belegs enthalten |
| L6 | Verpasste Perioden zusammenfassen (je nach Frage 1) | evtl. eine Einstellung | 0.5–1 |

**Summe ≈ 4–6 PT.**

**Risiken:**
- Perioden stauen sich (Frage 1).
- Die automatisch freigegebene Rechnung (O12) bleibt heute von Hand: «Prüfen und freigeben» je Periode, bei 20 Abos
  80 Klicks im Jahr. Das ist tragbar.
- FIFO nimmt das Älteste: bei Öl mit Ablaufdatum richtig, bei Klingen egal.

### 1.5 So sieht es der Inhaber im ERP

1. **Neu anlegen → Auftrag**, Vorlage «Lieferung ab Lager», Kunde Huber, drei Zeilen «aus dem Lager». Unter dem
   Schluss die Karte **«Wiederholen»**: vierteljährlich · ab 1.3.2027 · bis auf Widerruf. Preise im Feld der Rechnung.
   **Freigeben.**
2. Die Offerte geht aus der Eingabe an Huber. Er klickt «Annehmen». Am Auftrag ✓ Zusage.
3. Am 1.3. steht der Auftrag im Feed. Josef (Lager) sieht oben **eine Aufgabe** «Rüsten». Er erledigt sie, danach
   «Liefern» mit Unterschrift auf dem Tablet.
4. Schluss: Die Rechnung steht an, du drückst **«Prüfen und freigeben»**, sie geht per Mail.
5. Am 15.5. steht in «zu tun»: «Lieferabo Huber am 1.6.: Filtersatz fehlt (1 gebraucht, 0 frei)». Ein Klick, und
   der Nachschub ist vorbereitet.
6. Huber kündigt: Am neuesten Auftrag **«Kündigen zum 31.12.2027»**. Die Karte sagt «letzte Lieferung am 1.12.».

---

## 2 · Fall Miet- und Nutzungsabo

**Beispiel:** Funkfernsteuerung für die Heukrananlage von Landwirt Keller, unser Eigentum. CHF 45 im Monat im
Voraus, Service einmal im Jahr inklusive, Tausch bei Defekt. Kündigung 3 Monate auf Monatsende. Kauf am Ende zum
Restwert nach Tabelle.

### 2.1 Kernfrage: Muss der Monatsauftrag das Gerät mitführen?

**Nein.** Steckt das Gerät in einem Auftrag, gilt die Exklusivität (ein Stück in genau einem aktiven Auftrag). Dann
blockiert die Miete den Service, den Tausch und die Rückgabe, oder die Rechnung hängt am physischen Gerät und
bricht beim Tausch. Verrechnet wird die **Leistung «Miete»**. Das Gerät braucht nur eine **Verbindung zum Vertrag**,
die man lesen kann.

### 2.2 Fünf Ansätze

| # | Ansatz | Wie | Gerät wo / bei wem? | Tausch | Service | G1 | G2 | G3 | Urteil |
|---|---|---|---|---|---|---|---|---|---|
| **A** | **Monatsaufträge mit dem Gerät** (heute möglich) | Wiederholung «gleiche Einzelinstanzen» über das Gerät + Zahlung «geht an uns» | Ort = Kunde. Status «Freigegeben» → **FIFO und Bestand halten es für frei bei uns** (`_free` prüft nur den Status) | Die Kette hängt am Gerät: Tausch = Beenden + neue Kette | Gerät ist zwischen den Monaten frei, kollidiert aber am Termin (einer wartet) | – | o | + | nein: falscher Bestand, Tausch bricht die Rechnung |
| **B** | **Ein offener Auftrag über die Laufzeit**, Rechnungen periodisch am Beleg | Gerät im Auftrag (Exklusivität = «vermietet»), mehrere Rechnungen je Beleg | eindeutig, solange der Auftrag offen ist | Gerät aus dem Auftrag greifen = Abweichung | Service braucht das Gerät, das im Mietauftrag steckt → Schritte *im* Mietauftrag, die gerade Liste (Modell C) bricht | o | – | – | nein: Jahre offene Aufträge, «eine Rechnung je Modul» fällt, Service passt nicht |
| **C** | **Eigener Datensatz «Vertrag»** | neuer Objekttyp: Partei, Geräte, Preis, Takt, Fristen, Restwert; Rechnungen vom Vertrag (Beleg-Ort wie V10) | Vertrag → Geräte | Feld am Vertrag | gewöhnlicher Auftrag | + | o | – | sauber, aber **eine zweite Wiederkehr** neben der Wiederholung (zwei Wege = Bug nach Leitbild); ≈ 15–25 PT |
| **D** | **Mietstück als Halter** (empfohlen) | Artikel «Miete Funkfernsteuerung (Monat)», eine Instanz je Vertrag (wie «INEXXIO 365», V6). Wiederholung monatlich über **das Mietstück**, Preis vorgegeben. Das **Gerät liegt im Mietstück** (Ort-Zeiger), das Mietstück liegt beim Kunden | Halter-Kette Gerät → Mietstück → Keller: eine Abfrage, kein neues Feld | Bewegen: altes Gerät heraus, Ersatz hinein. Die Rechnung läuft unberührt weiter | Gerät steckt in keinem Auftrag → gewöhnlicher Serviceauftrag | + | + | + | **ja** |
| **E** | Gerät ins Mietstück **verbauen** | Verbrauch: das Mietstück «verbaut» das Gerät | Genealogie | Ausbau = Greifen | – | o | – | + | nein: «Verbaut» heisst eingebaut. Der Lebenslauf und die Konformitätserklärung würden lügen (RT) |

**Warum D (PA):**
- Alles daran gibt es schon: das Stück als Abo (V6), die Wiederholung, der Ort-Zeiger mit Instanz als Halter, das
  Eigentum aus dem Beleg und gewöhnliche Aufträge für alles Physische.
- **Neu ist nur eine Regel**, die ohnehin fehlt: «frei bei uns» heisst unser Eigentum **und** eine Halter-Kette, die
  bei uns endet.
- Der unterschriebene Mietvertrag ist ein **Dokument am Mietstück**. Er ist der Nachweis, nicht die Wahrheit
  (Grundsatz 7 der Wiederkehr: «Der Vertrag ist die Wiederkehr»).

**RT gegen D:** «Ein Vertrag ist kein Behälter.»
- **Antwort:** Der Ort-Zeiger sagt «wer hält es». Das Mietgerät wird vom Mietverhältnis gehalten, und das liegt beim
  Kunden.
- Die Oberfläche sagt nie «im Mietstück», sondern **«vermietet an Keller (Mietvertrag 100004711)»**.
- Rest-Risiko: Wer das Gerät von Hand «zum Kunden» bewegt statt «in den Mietvertrag», verliert die Verbindung.
  Gegenmittel: Am Kunden-Ort bietet «Bewegen» für ein Gerät unseres Eigentums zuerst seine offenen Mietstücke an.

**RT gegen C:** «Ein Vertrag mit Fristen, Restwert und Kündigung *ist* ein Ding. Ihr versteckt ihn.»
- **Antwort:** Ja, und der Preis dafür ist ein neuer Objekttyp mit eigener Wiederkehr.
- Wird Miete ein grosses Geschäft (> 30 Verträge, Indexklauseln, Mietkauf), ist C der Weg. Dann wird das Mietstück
  zum Vertrag umbenannt, die Daten bleiben.
- Heute: G3.

### 2.3 Durchgespielt (Ansatz D, Modell C)

**Zwei Vorlagen, beide gewöhnlich:**
- **«Mietbeginn»**
  - Start: Gerät aus dem Mietpark + Mietstück entsteht neu.
  - Schritte:
    - 1 Gerät prüfen (Prüfer, Funktion, Foto, Seriennummer).
    - 2 Übergeben (Wo: beim Kunden, Unterschrift Übergabeprotokoll).
  - Schluss:
    - Gerät → **ins Mietstück**.
    - Mietstück → zum Kunden.
    - Papiere: Mietvertrag, Übergabeprotokoll.
    - Rechnung: erste Monatsmiete.
  - Wiederholung über das Mietstück: monatlich, ab Mietbeginn.
- **«Mietperiode»** (Kopie in der Kette)
  - Nur das Mietstück, keine Schritte.
  - Schluss: Rechnung «Miete 1.4.–30.4.2027».

| Ereignis | Was im ERP passiert | Tor / Regel | Geld / MWST | Eigentum / Ort | Aufgabe |
|---|---|---|---|---|---|
| **Abschluss** | Auftrag «Mietbeginn», Offerte nennt Miete, Takt, Kündigung, Restwert-Tabelle (Dokument) | geld: Zusage vor Übergabe | Kaution? → Frage an VS: in der Landwirtschaft unüblich, weglassen | Gerät: Mietpark → Mietstück → Keller | Prüfen (Prüfer), Übergeben (Monteur) |
| **Jeden Monat** | Takt legt «Mietperiode» an; der Auftrag ist sofort am Schluss | rechnung: am Schluss | Rechnung **im Voraus**, Frist 10 Tage, **Zeitraum** auf der Rechnung (L4). Steuer mit der Rechnung (vereinbartes Entgelt). **Nie Frist 0** (siehe unten) | unverändert | Rechnung freigeben (Büro), «zu tun» |
| **Service jährlich** | eigene Wiederholung über **das Gerät**, Vorlage «Service Funk» (Prüfpunkte, Rechnung: keine) | – | inklusive = Teil des Mietentgelts (Einheit der Leistung), keine eigene Rechnung, Teile als Kosten | Gerät bleibt im Mietstück (Schritt «Wo: beim Kunden») oder kurz zu uns und zurück | Service (Elektrik) |
| **Defekt, Tausch** | Auftrag «Tausch»: Ersatzgerät aus dem Mietpark **ins Mietstück**, defektes Gerät heraus → Werkstatt; danach Reparaturauftrag (Rechnung: keine) | Prüfpunkt am Ersatzgerät vor Übergabe | Miete läuft weiter, unverändert | Ersatz: Mietstück; defekt: bei uns, «gesperrt» bis repariert | Monteur, Elektrik |
| **Service-Kette nach Tausch** | Sie hängt am alten Gerät und läuft dort weiter (es ist frei). **Schwäche.** Heute: Beenden + neue Kette am Ersatz. Später mit V7: Frist «gültig bis» am Serviceprotokoll, das Intervall bleibt am Artikel | – | – | – | Hinweis beim Tausch: «Service-Wiederholung umziehen» |
| **Schaden durch Kunden** | Bei Rückgabe oder Service Prüfpunkt «nicht gut» → Befund mit Foto → Reparatur + Beleg «Schadenersatz» an Keller (Ware bleibt unser: «geht an uns») | – | **TH:** echter Schadenersatz ist **kein Entgelt** (MWSTG Art. 18 Abs. 2 Bst. i) → ohne MWST. Einen solchen Steuercode gibt es heute nicht (J3 «nicht steuerbar»). Ist eine **Schadenpauschale** im Vertrag vereinbart, ist sie Entgelt → 8.1 %. Klar mit TH | Gerät bleibt unser | Büro |
| **Kunde zahlt nicht** | Mahnung von Hand. Die Miete stoppt **nicht**: Der Kunde hat das Gerät noch | Lieferstopp (L2) gilt hier nicht. Bei der 3. Mahnung **Aufgabe** «Gerät zurückholen?» (Mensch entscheidet: ausserordentlich kündigen + Rückgabe) | Forderung bleibt | – | Büro |
| **Kündigung** | «Kündigen zum 30.9.» (L1) am neuesten Mietauftrag; nur auf Monatsende → **kein Teilmonat** | – | letzte Rechnung normal | – | Aufgabe «Rückgabe vereinbaren» ab 14 Tage vor Ende |
| **Rückgabe** | Auftrag «Rückgabe»: Abholen (beim Kunden) → Eingangsprüfung (Zustand, Foto, Unterschrift) → Schluss **in den Mietpark** | gesperrt, wenn nicht gut | ggf. Schadenersatz-Beleg | Gerät: Mietstück → Mietpark; Mietstück bleibt als Akte (keine Kette mehr) | Monteur, Prüfer |
| **Kauf am Ende** | Auftrag «Mietkauf»: Gerät aus dem Mietstück, Zahlung Einnahme Restwert «**geht an die Partei**» | geld | **Lieferung 8.1 %** auf den Restwert; Buchhaltung: Anlagenabgang, Buchgewinn/-verlust | Gerät **Verkauft**, Ort Keller (aus dem Mietstück zu Keller) | Büro |

**Zwei Fallen aus der heutigen Regel:**
1. **Frist 0 bei Miete wäre falsch.** Heute hält Vorauszahlung den Auftrag offen, bis Geld kommt, und der Nachfolger
   **wartet**. Bei Lieferware ist das der gewünschte Lieferstopp. Bei Miete hiesse es: Der Kunde behält das Gerät,
   und wir stellen **keine Rechnungen mehr**. Darum Miete immer mit Zahlungsfrist > 0.
   Im Modell C stellt sich das Problem nicht: Rechnung am Schluss, der Mietauftrag ist sofort fertig.
2. **Schluss «zum Kunden (gehört dann ihm)»** (r12 §5.3) darf **kein Eigentum setzen**. Service, Tausch und Rückgabe
   gehen «zum Kunden» und bleiben unser. **Eigentum bleibt allein beim Beleg** (heute so). Der Satz in r12 ist zu
   korrigieren.

### 2.4 MWST und Abschluss (TH)

| Frage | Antwort | Folge im ERP |
|---|---|---|
| Ist Miete eine Dienstleistung? | **Nein.** Überlassen eines Gegenstands zum Gebrauch ist eine **Lieferung** (MWSTG Art. 3 Bst. d Ziff. 3). Der Auftrag sagt «Dienstleistung»; das ist hier offen widerlegt | Das Mietstück ist weder «Ware» (verlangt HS, Gewicht, Ausfuhrnachweis je Rechnung) noch «Dienstleistung» (Ort = Sitz) → **Steuercode «Vermietung»** (J3) |
| Ort der Leistung | wo sich das Gerät befindet (Art. 7 Abs. 1) | Inland: 8.1 %, wie bisher. **Ausland** (Vorarlberg, Süddeutschland): befreit, wenn das Gerät ins Ausland geht und dort überwiegend genutzt wird (Art. 23 Abs. 2 Ziff. 2). Dazu Zoll für Ausfuhr und Rückkehr → **nicht bauen**, Miete nur im Inland |
| Steuerpunkt | vereinbartes Entgelt: mit der Rechnung (Art. 40 Abs. 1). Im Voraus fakturiert = Steuer in der Periode der Rechnung | nichts Neues |
| Leistungsperiode | Die Rechnung muss «Datum **oder Zeitraum**» nennen (Art. 26 Abs. 2 Bst. c) | L4: von–bis. Ein Satzwechsel (M5) gilt nach Zeitraum → eine Miete über den Wechsel wird geteilt. Selten, aber Sätze mit Gültigkeit jetzt billig |
| Service inklusive | Nebenleistung zur Miete (Einheit der Leistung, Art. 19 Abs. 4) | keine eigene Rechnung, keine Steuer |
| Anlage oder Lager? | Mietgerät = **Sachanlage (Mietpark)**, nicht Warenlager. Abschreibung nach ESTV-Merkblatt (Maschinen 30 % degressiv). Eigene Herstellung: aktiviert zu **Herstellkosten**. Effektive Methode: Die Vorsteuer auf die Teile ist abgezogen, die Miete ist steuerbar → **keine Korrektur** bei der Umwidmung | **Eigener Artikel «Funkfernsteuerung – Mietgerät»** mit Merkmal «Anlage». Umwidmen = Auftrag «Neu» dieses Artikels, der ein Lagerstück verbraucht → Herstellkosten und Datum aus dem Log. Lager nimmt es nie (A7) |
| Kauf am Ende | Verkauf einer Anlage = Lieferung 8.1 %. **Achtung Mietkauf:** Ist der Kauf schon bei Abschluss vereinbart oder wirtschaftlich sicher (Miete wird voll angerechnet), behandelt die ESTV das ganze als **Lieferung zu Beginn** → Steuer auf den ganzen Wert sofort | Restwert nach Tabelle, **Kaufoption ohne Anrechnung** (Frage 3) |
| Kaution | kein Entgelt, Verbindlichkeit | weglassen (VS) oder als Geld ohne Steuer, nicht bauen |

### 2.5 Was fehlt, Aufwand

| # | Neu | Begriff? | Aufwand |
|---|---|---|---|
| M1 | **«Frei bei uns» = unser Eigentum + Halter-Kette endet bei uns** (`consumption._free`, Bestand, FIFO, Verbrauch). Behebt auch Ersatz- und Leihgerät | nein, eine Regel genauer | 1–2 (Risiko: trifft Verbrauch und Bestand, Gegenprobe nötig) |
| M2 | Bewegen mit Ziel = Mietstück; Gerät-Ansicht «**vermietet an … seit …, Mietvertrag …**», Filter «vermietet» in Instanzen | nein | 1–2 |
| M3 | **Steuercode «Vermietung»** (Ort = Standort Gerät, Inland 8.1 %, Ausland abgewiesen mit Satz) | ja, ein **Wert** (kein Begriff), Teil von J3 | 1–2 |
| M4 | Leistungszeitraum von–bis (= L4) | nein | (in L4) |
| M5 | Merkmal «Anlage» am Artikel; die Buchhaltung liest Herstellkosten aus dem Erzeugungsauftrag | ja, **«Anlage»** – nötig, weil Lager und Anlage im Abschluss verschieden bewertet werden (OR 960a/960c) | 0.5 (+ Buchhaltung später) |
| M6 | Kündigen zum Datum (= L1), Aufgabe «Rückgabe vereinbaren» | nein | (in L1) + 0.5 |
| M7 | Steuercode «nicht steuerbar» für echten Schadenersatz (J3) | nein, ein Wert | 0.5, nach TH |

**Summe ≈ 6–9 PT** (ohne Buchhaltung). Zum Vergleich: C ≈ 15–25 PT, B bricht Modell C.

**Neue Begriffe:**
- **Keiner im Modell.** Das «Mietstück» ist ein gewöhnliches Stück; in der Oberfläche heisst es «Mietvertrag».
- **Zwei neue Werte:** Steuercode «Vermietung», Merkmal «Anlage».

**Risiken:**
- **R1** Verbindung verloren durch falsches Bewegen (Gegenmittel in 2.2).
- **R2** 12 Mietaufträge im Jahr je Vertrag im Feed; bei 10 Verträgen 120 Aufträge. Gegenmittel: Der Feed zeigt
  Ketten zusammengefasst (eine Zeile je Mietvertrag), Abrechnung allenfalls quartalsweise (Frage 3).
- **R3** Die Service-Kette folgt dem Gerät, nicht dem Vertrag (bis V7).
- **R4** M1 ändert, was als Bestand zählt.

### 2.6 So sieht es der Inhaber im ERP

1. **Neu anlegen → Auftrag**, Vorlage «Mietbeginn», Kunde Keller.
   - Zeile 1: Funkfernsteuerung – Mietgerät, aus dem Mietpark (Seriennummer 100003355-1).
   - Zeile 2: «Miete Funkfernsteuerung (Monat)» neu.
   - Karte «Wiederholen»: monatlich ab 1.4.2027, über den Mietvertrag.
   - **Freigeben.** Die Offerte mit Mietvertrag geht hinaus, Keller sagt zu.
2. Monteur und Prüfer bekommen ihre Aufgaben. Nach der Übergabe steht am Gerät **«vermietet an Keller seit 1.4.2027
   · Mietvertrag 100004711»**, auf der Karte ein Punkt am Hof Keller.
3. Jeden Monat steht in «zu tun» **«Rechnung Miete April freigeben»**. Ein Klick, die Mail geht. Im Feed ist es
   **eine Zeile** «Mietvertrag Keller · läuft · nächste 1.5.».
4. Keller ruft an, das Gerät ist defekt. Am Mietvertrag: **Neu → «Tausch»**, Ersatzgerät wählen. Der Monteur tauscht
   vor Ort. Am Mietvertrag steht jetzt das Ersatzgerät, das defekte liegt gesperrt in der Werkstatt. Die Miete
   läuft ohne Unterbruch.
5. Keller will kaufen: **Neu → «Mietkauf»**, Restwert aus der Tabelle im Vertrag. Bezahlt: Das Gerät ist «Verkauft,
   bei Keller». Am Mietvertrag **«Kündigen zum 30.6.»**.

---

## 3 · Beide Fälle zusammen

| | Lieferabo | Miete |
|---|---|---|
| Was wiederholt sich | der Auftrag mit **Ware** (FIFO) | der Auftrag mit dem **Mietstück** (gleiche Instanz) |
| Wo ist das Physische | wird jedes Mal verkauft | ein Gerät, **ausserhalb** der Kette, im Mietstück |
| Halt bei fehlender Ware | wartet (gut) | – |
| Halt bei Nichtzahlung | wartet ab 2. Mahnung (L2) / Frist 0 | **nie**; Aufgabe «zurückholen?» |
| Verpasste Perioden | Frage 1 | immer nachholen (Miete ist geschuldet) |
| Eigentum am Ende | Partei (Verkauft) | wir; Kauf = eigener Beleg |
| Neu nötig | L1–L4 (L6) | M1–M7 (L1, L4 geteilt) |
| Aufwand | 4–6 PT | 6–9 PT (davon 2 geteilt) |
| Neue Begriffe | keiner | keiner; Werte «Vermietung», «Anlage» |

**Was wir bewusst nicht bauen:**
- Indexklausel (automatische Preisänderung)
- Kaution
- Miete ins Ausland
- Mietkauf mit Anrechnung
- Teilmengen aus dem Fass verkaufen
- automatische Rechnungsfreigabe (O12)
- Vertrag als eigener Datensatz (bis > 30 Verträge)

**Was sich am Modell C korrigiert:**
- Der Schluss «zum Kunden» setzt kein Eigentum (2.3).
- Im Abo entfallen Offerte und AB je Periode; die Rechnung kommt am Schluss.

---

## 4 · Offene Fragen an den Inhaber

1. **Verpasste Lieferungen:** Steht eine Lieferkette wochenlang (Ware fehlt, Kunde zahlt nicht), sollen danach
   **alle** verpassten Lieferungen kommen (heute so) oder **nur eine** und der Rest entfällt mit Vermerk?
   Empfehlung: Es entsteht nur die älteste, dazu die Aufgabe «2 weitere fällig – nachliefern oder auslassen». Die
   Miete holt immer nach.
2. **Lieferstopp:** Soll eine Lieferkette **von selbst** warten, sobald eine Rechnung des Kunden in der 2. Mahnung
   ist? Oder nur eine Aufgabe zeigen, und ein Mensch entscheidet? In der Heusaison kann ein Stopp den Kunden kosten.
3. **Miete:** Monatlich oder quartalsweise im Voraus abrechnen? Und eine Kaufoption **ohne** Anrechnung der Miete
   (Restwert nach Tabelle)? Wird die Miete angerechnet, kann die ESTV den ganzen Wert sofort besteuern.
