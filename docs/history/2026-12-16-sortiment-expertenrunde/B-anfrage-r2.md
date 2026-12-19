# Lager B «Anfrage zuerst» (Experten 3 + 4) · Runde 2

Geprüft am Stand `develop` c5e1f22.

## 1. Entscheid der inneren Unterschiede

**a) Geräteseite: nicht in Stufe 1. Neue Etiketten tragen aber ab sofort eine Adresse (Experte 6 hat recht).**
- Das Etikett trägt heute nur die nackte Nummer (`frontend/src/lib/scan.ts:14`, `encodeObjectCode` → `String(objectId)`). Der Scanner liest auch eine Nummer in einer URL (`scan.ts:11`). Eine Adresse auf dem Etikett kostet also fast nichts, und ein Etikett hält 20 Jahre.
- Die Geräteseite selbst ist teurer, als Experte 3 schrieb:
  1. Es gibt keine öffentliche Leseroute für Stücke. Öffentlich sind nur `routers/website.py:38` (Kontakt) und `routers/public_documents.py:72` (Token einer Mail).
  2. `genealogy.parts_of` (`services/genealogy.py:147`) gibt Auftragsnummern und Zustände heraus (`:171`). Für aussen braucht es einen eigenen, gefilterten Feldsatz.
  3. Die Stückliste rechnet nur für Stücke, die im ERP über ein Verbrauchsmodul gebaut wurden. Die installierte Basis (Heukrane aus der HS-Steiner-Zeit) hat keine. Die Seite wäre für genau die Kunden leer, für die sie gedacht ist.
- **Entscheid:** In Stufe 1 tragen neue Etiketten `https://inexxio.com/g/<Nummer>-<Prüfcode>`. Der Prüfcode ist kurz und wird mit `core/signed.sign` erzeugt (`core/signed.py:55`). Die Adresse führt auf die **Anfrage mit vorausgefüllter Gerätenummer**. Die Seite mit den Teilen kommt in Stufe 3, wenn Stücklisten echter Geräte existieren.

**b) Browser-Liste UND strukturiertes Feld: beide haben recht, an verschiedenen Enden.**
- Das kann `POST /api/v1/contact` heute:
  - Es kennt genau fünf Felder: `message, name, company, phone, email` (`services/inquiry.py:87`), dazu Fotos, Herkunft, Newsletter und Sprache.
  - Das Teil kommt nur als Text ins Anliegen (`website/src/scripts/form.ts:279`, `?teil=<Name>`, ohne Nummer und ohne Menge).
  - `_body` (`inquiry.py:202`) hängt Firma, Telefon und Herkunft als Text an.
- **Entscheid:** Im Browser liegt eine Liste (`localStorage`, nur Nummer und Menge). Sie wird als **ein** Feld `items` gesendet.
- Der Server prüft das Feld in `inquiry.read`: Jede Nummer muss ein öffentlicher Artikel sein, die Menge ist eine ganze Zahl von 1 bis 999. Er schreibt es als feste Zeilen in die Nachricht («2 × 100482117 Auslaufrinne»). Eine Abweisung nennt ihr Feld.
- Kosten: ein Feld, eine Prüfung, eine Zeile in `_body`. Das ist kein neuer Weg.

**c) `services/follow` macht aus einer Website-Anfrage heute GAR NICHTS – Befund.**
- `follow._CANDIDATES` verlangt `m.gmail_id IS NOT NULL` (`services/follow.py:72`).
- `inquiry.record` legt die Nachricht ohne `gmail_id` an (`inquiry.py:232`).
- Die Formular-Anfrage wird also nie gelesen. Der Docstring (`follow.py:10`) suggeriert das Gegenteil. Unser Kernversprechen «KI bereitet den Auftrag vor» war in Runde 1 **ungedeckt**.
- Auch eine echte Mail bekäme keine Preise, weil es keine Preisquelle gibt. `voucher_head.price_of` kennt nur die Modulvorgabe oder den am Beleg eingetragenen Preis; «Preis am Artikel (im Aufbau)» steht dort als Lücke.
- **«Dasselbe wie letztes Mal»:** Eine Kopie eines Auftrags gibt es nur in der Wiederholung (`loop.create_next`, `services/loop.py:259`). In der Oberfläche gibt es keinen Knopf «Nochmal». Der Umweg über das «+» geht (KI liest den alten Auftrag, Vorschlag öffnet den Entwurf, `lib/proposal-draft.ts:148` `orderFromProposal`), hängt aber an der KI.
- **Entscheid:**
  1. Die Bedingung in `follow` öffnen: Website-Anfragen (Kanal der Gesellschaft, `inbound`, ohne `gmail_id`) gelten auch als Kandidaten.
  2. `price_of` bekommt die Quelle «Preis am Artikel».
  3. Ein Knopf «Nochmal» am Auftrag öffnet einen Entwurf mit seinen Zeilen und Schritten. Die Freigabe läuft über `create_order` wie immer. Das ist reines Frontend und der nützlichste kleine Baustein für Stammkunden.

## 2. Zugeständnisse an «Direkt kaufen»

1. **Preis brutto.** «CHF 380.– exkl. MWST» als einziger Preis (Experte 3, Runde 1) verstösst gegen die PBV, sobald Private die Seite sehen. Gezeigt wird der Endpreis inkl. 8.1 % MWST, darunter klein der Preis netto. Dasselbe gilt für Anfragelisten.
2. **Eingangsbestätigung.** Sie ist gebaut (`inquiry.confirm`). Sie muss aber die Liste mit Nummer und Menge nennen, sonst ist sie für eine Bestellung wertlos.
3. **«Annehmen und mit Karte bezahlen» ist heute KEIN Klick.**
   - `pay_online` gibt es erst in der Stufe `billed` (`services/voucher_actions.py:379`).
   - Bei Vorauszahlung bleibt der Beleg nach der Annahme «Zugesagt – Sie sind dran: Rechnung» (`voucher_view.py:112`). Ein Mensch stellt die Rechnung, erst dann kann der Kunde mit Karte zahlen.
   - Der Kunde wartet also zweimal auf uns. Das war in unseren Papieren geschönt.
4. **Robustheit.** Ihr Muster «zuerst Auftrag und Beleg, dann Geld» (Experte 2) ist sauberer als jede Kasse. Ihr Bestellschlüssel mit eindeutigem Index ist für jede öffentliche Route nötig, die einen Auftrag anlegt.
5. **Ein Preis, eine Stelle.** Der Preis gehört nicht an den unveränderlichen Artikel, sondern an eine append-only Zeile je Stichtag (Experten 1 und 6). Der Beleg friert ihn mit der Zusage ein.

## 3. Einwände, die bleiben

1. **Die Nachfrage ist nicht gemessen.** 25 Tage Prod: 4 echte Anfragen, 0 Anrufe (Experte 3, `site-stats`). Eine Kasse mit Stripe-Fehlerfällen, Index und Prüffällen für ein Volumen nahe null verletzt Grundsatz 3.
2. **Ob das Teil passt, prüft ein Mensch.** Bei Teilen zu eigenen Maschinen ist das falsche Teil der teuerste Fehler, nicht die Wartezeit. Ein Korb kann das nicht prüfen.
3. **Lager ist keine verlässliche Zahl.** Ab Lager heisst: Instanzen sind erfasst, an ihrem Ort und frei. Wie viele Verschleissteile heute so im ERP stehen, weiss niemand. Ein Korb auf falschem Bestand verkauft Luft. Bei einer Anfrage schaut ein Mensch ins Regal.
4. **Auf Rechnung.** Gemeinden und Lohnunternehmer zahlen auf Rechnung, das Red Team will im Shop nur Karte. Damit trifft der Shop nicht die Stammkunden.
5. **Die stille Rechnung.** Sie bricht E58 und das Leitbild «jedes Papier durch einen Menschen». Experte 5 sagt es selbst.

## 4. Vorschlag Minimal-Konsens

**Gemeinsame Bausteine. Sie werden einmal gebaut und tragen beide Stufen:**

| Baustein | Stufe 1 | Stufe 2 |
|---|---|---|
| **Verkaufspreis** (append-only je Artikel und Stichtag, netto CHF), dritte Quelle in `price_of` | Offerte rechnet von selbst | der Bestell-Dienst rechnet daraus |
| **Katalog-Route** `GET /api/v1/public/catalog` (Name, Satz, Bild als offenes Dokument, Preis brutto/netto) | Build + Live-Preis | dieselbe |
| **Produktkarte** (`PhotoCard` mit Preis) | Knopf «+ Liste» | dazu «Bestellen» |
| **Browser-Liste** (Nummer + Menge) | geht als `items` an `/contact` | geht an `/order` |
| **Etikett mit Adresse** | → Anfrage mit Gerät | → Geräteseite (Stufe 3) |

**Stufe 1 «Anfrage mit Liste»** (neue Begriffe: Verkaufspreis · Katalog · Liste):
1. Kunde füllt die Liste und sendet das Formular mit `items`.
2. `follow` liest es (Befund c behoben) und bereitet `POST /erp/orders` vor: Lager-Zeilen, Zahlung mit Preisen vom Artikel, Bewegen.
3. Ein Mensch übernimmt das am Datensatz, bietet an, und die Offerte geht als Mail hinaus.
4. Der Kunde nimmt auf `/dokument` an.
5. Stammkunden zahlen auf Rechnung, neue Kunden per Vorauszahlung.

Dazu der Knopf «Nochmal» am Auftrag. Kernänderungen: null.

**Stufe 2 «Direkt kaufen»** – nur **ein Knopf und eine Route mehr**:
- Für Artikel mit «an Lager ≥ 1», für Liefer- und Rechnungsadresse CH/FL, nur mit Karte.
- `POST /order` mit Bestellschlüssel → `create_order` mit derselben festen Form wie der Vorschlag in Stufe 1 → stille Zusage über die Verben (Muster `loop._carry_agreement`) → Rechnung → Karte.
- **Die Form des Auftrags ist in beiden Stufen dieselbe Funktion.** In Stufe 1 ruft sie der KI-Vorschlag, in Stufe 2 die Route. So gibt es keinen zweiten Weg.
- **Auslöser für Stufe 2** (gemessen aus dem Log): ≥ 20 Anfragen mit Liste im Monat, davon ≥ 80 % unverändert zum Listenpreis angenommen, oder Anfrage → Offerte im Median über 1 Arbeitstag.

## 5. Rote Linien

1. **Kein Geld ohne Beleg.** Es gibt keine Kasse vor dem Auftrag (`order.checkout`, «erfüllen»), auch nicht in Stufe 2.
2. **Keine Kernänderung** an `_pass`, `_finish` oder `_derive`. Es gibt keine Weitergabe-Kette und kein «erwartet».
3. **Ein Preis, eine Stelle.** Nie ein zweiter Preis im Build, im Korb oder im Feed.
4. **Kein Stufe-2-Bau, bevor Stufe 1 gemessen ist** und der Auslöser erreicht ist.
5. **Keine Geräteseite ohne echte Stückliste.** Eine leere Teileseite ist schlechter als eine Anfrage.
6. **Kein Etikett mehr ohne Adresse**, ab dem ersten Druck nach dem Entscheid.
