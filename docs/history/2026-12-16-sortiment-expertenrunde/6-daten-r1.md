# Experte 6 · Produktdaten & Auffindbarkeit – Positionspapier Runde 1

## 1. Kurzurteil zur Akte

Die Akte stellt die richtigen Fragen (Karte am Artikel, Übersetzung einmal gespeichert, eine Adresse je Produkt, QR nach GS1-Muster), beantwortet aber die Datenfragen fast nur mit Verweisen auf Fassung 1, die in der Datei gar nicht mehr steht (F7–F10, F16, F17 sind nur noch Namen, `sortiment.md:1611`). Wie die Daten **auf die statische Website kommen und wann**, sagt sie nicht. Diese Lücke ist der grösste Fehler in meinem Bereich, denn die Website geht heute nur über einen Release mit Freigabe des Inhabers in Produktion (`deploy-prod.yml`: `push: main` + `environment: production`). Die Karte «Verkauf» ist überladen (Preise je Markt, Optionen, Lieferarten, Miete, «nur für», Anzahlung). Für Stufe 1 reicht ein Drittel davon.

## 2. Was die Akte sagt – gemessen am Code

| Thema | Akte | Urteil | Beleg |
|---|---|---|---|
| Produkt = Karte am Artikel (E10) | statt eigenem Objekt | **gut**: 1'000 Teile ohne zweite Datensätze | `models/article.py` hat keinen Text, kein Bild, keinen Preis |
| Artikel unveränderlich vs. Karte änderbar | Karte «gehört der Kette» | **zu clever**: das Glied der Kette als Schlüssel bringt einen neuen Begriff. Einfacher: Die Karte hängt am Artikel und wandert beim Ersetzen mit | `replaces_object_id` → `replaced_by_id` |
| Preis | «am falschen Ort» im Modul, Vorschlag Preis je Markt mit «gültig ab» (F10) | **teils**: Die eine Stelle gibt es schon. `voucher_head.price_of` sagt wörtlich «Ein Preis am Artikel (im Aufbau) kommt hier als nächste Quelle dazu – nirgends sonst». Markt und «gültig ab» sind für Stufe 1 zu viel | `voucher_head.py:94` |
| Übersetzung (E13, F21) | KI einmal beim Speichern, Wächter bricht den Build | **halb richtig**: Ein Build, der wegen eines Produkttexts abbricht, hält die ganze Website an. Der Wächter gehört ins **ERP-Tor**, nicht in den Build | `website/src/i18n/t.mjs` (Wörterbücher im Git, nicht im ERP) |
| Seite statisch, Preis live (F17) | nur ein Satz | **fehlt**: Wer baut neu, wann, mit welcher Freigabe? | kein Zeitplan im Workflow, Prod nur per Release |
| Feed (L1) | «ein Katalog-Feed, JSON + XML» | **gut**: Diese eine öffentliche Leseroute braucht auch der Build | Vorbild `routers/website.py` + `scripts/erp-contact.mjs` |
| Strukturierte Daten (K2) | Vorschlag | **fehlt im Detail**. Merchant Center verlangt Versandkosten, und die sind mit E61 zurückgestellt → **Shopping ist bis dahin gesperrt** | `lib/seo.mjs` hat heute Organisation und Leistungen, kein Product |
| GTIN (L3) | offen | **richtig später**: Für Google genügt `identifier_exists=no` + Marke + Artikelnummer, Amazon braucht GTIN | – |
| Bilder per KI (F7) | Original + KI-Fassung | **Stufe 2**. Ein Bild ist ohnehin ein **Dokument** (eine Ablage) | `services/documents.py`, `docs/dokumente.md` |
| Dokumente öffentlich (F9) | «am Artikel öffentlich» | **gut, aber ohne Regel**: Heute ist kein Dokument öffentlich ausser den Rechtstexten (Pflichtfeld + eigene Route) | `routers/legal.py`, `domain/documents.FIELDS` |
| 3D (F8) | «Export aus Onshape» | **Stufe 2+**: Der Betrachter (occt, mehrere MB) und das Offenlegen der Konstruktion sind ein eigener Entscheid | `components/erp/model-view` |
| `cad_url` als «einziger Ansatz zu 3D» | §3 | **falsch**: Gefallen mit Migration 199, die Verbindung steht im Log | `docs/backlog.md`, `services/onshape.opening` |
| QR (E16, E32) | `id.inexxio.com/<nr>` | **gut**. Der Scanner liest heute schon jede 9-stellige Zahl aus jedem Text | `frontend/src/lib/scan.ts:11` |
| Teile-Katalog heute | «1:1 aus dem ERP vorbereitet» | **Verstoss gegen ERP-Master**: Er ist von Hand gepflegt, hat 4 Teile, keine Nummer und keinen Preis | `website/src/config/catalog.mjs` |
| Erfolg messen | ohne Cookies | **schon gebaut**: Produktseiten zählen von selbst (Pfad, Quelle, «Seiten nach Anfragen») | `services/site_stats.py` |

## 3. Mein Konzept

**Ziel in einem Satz:** Ein Artikel, den wir verkaufen wollen, bekommt im ERP **einmal** Text, Preis und Bilder und steht danach in vier Sprachen auf einer eigenen, für Google lesbaren Seite der Website.

### 3.1 Das minimale Produktdatenmodell (Stufe 1)

**Neu ist genau eine kleine Tabelle `offers`, im ERP «Angebot»** (die Karte «Verkauf» der Akte, abgespeckt). Je Artikel gibt es höchstens eine Zeile. Sie ist änderbar und steht im Log (der Trigger hält jede Änderung fest; die Preisgeschichte ist damit gratis da).

| Feld | Wer pflegt | Bemerkung |
|---|---|---|
| `public` (aus · öffentlich) | Personal | nur zwei Zustände; «nur für» ist Stufe 2 bzw. ein Mensch mit Offerte |
| `title` je Sprache (de, fr, en, it) | Mensch, KI schlägt vor | Vorgabe ist der Artikelname, ≤ 70 Zeichen |
| `lead` je Sprache | Mensch, KI schlägt vor | ein Satz ≤ 155 Zeichen = Meta-Beschreibung und Google-Text |
| `body` je Sprache | optional | Markdown ≤ 2'000 Zeichen |
| `price` | Personal | **netto CHF, eine Zahl**; die Anzeige inkl. 8.1 % MWST wird abgeleitet (Preisbekanntgabe) |
| `area` | Personal | einer der Bereiche der Website (Krantechnik, Fahrzeugtechnik …), damit gibt es keine neue Taxonomie |
| `documents` | Personal | geordnete Liste von Dokumentnummern: Bilder bilden die Galerie (das erste ist das Hauptbild), PDF werden Downloads (Anleitung, Datenblatt, Konformität) |

**Nicht neu**, sondern aus dem Artikel gelesen (unveränderlich, nie abgetippt): Artikelnummer (= `sku`/`mpn`), Abmessungen, Gewicht und Ware/Dienstleistung. Freitext-Spezifikation wie `material` oder `surface` zeige ich **nicht**, weil sie unübersetzt wäre. Was textlich zählt, gehört in `body`.

**Das Tor (zwei Formen einer Regel, ein Modul `offers`):** `offers.public_problem` ↔ `assert_public`. Öffentlich wird ein Angebot nur, wenn:
- Titel und Satz in **jeder live-Sprache** stehen,
- jede Übersetzung den **Fingerabdruck des aktuellen Deutsch** trägt (dasselbe Muster wie `quelle:` beim Ratgeber),
- ein Preis und ein Bild da sind,
- jedes gewählte Dokument offen ist (`viewers IS NULL`, kein Lohn- oder Personal-Teil),
- der Artikel nicht ersetzt ist.

Ändert jemand das Deutsch eines öffentlichen Angebots, nimmt das Speichern **alle vier Sprachen in einem Zug** (die KI-Übersetzung ist vorbelegt, der Mensch sieht sie und speichert). So gibt es nie eine halbe Sprache, und die Website bricht nie wegen eines Produkts.

**Ersetzen:** Der Entwurf des Nachfolgers übernimmt das Angebot (wie heute Felder und Schritte). Das alte wird mit dem Ersetzen von selbst nicht mehr öffentlich, abgeleitet aus `replaced_by_id`.

**Preis in den Beleg:** `price_of` bekommt die dritte Quelle «Angebot». Damit ist das Leitbild erfüllt: ein Preis, eine Stelle, im Beleg überschreibbar (E40).

### 3.2 Weg ERP → Website: gebaut, nicht live

- **Eine öffentliche Leseroute** `GET /api/v1/public/catalog`. Sie liefert die öffentlichen Angebote mit Sprachen, Preis, Artikeldaten, Links auf die Dateien (nur offene Dokumente) und der Liste «ersetzt → durch». Sie ist zugleich der spätere Feed (L1): **eine Schnittstelle nach aussen**.
- **Der Build liest sie** (Muster `scripts/erp-contact.mjs`) und erzeugt je Produkt und Sprache eine statische Seite `/produkte/<nummer>` (fr `/fr/produits/<nummer>` …). Bilder werden beim Build geholt und als WebP ausgeliefert. Die Seite hängt zur Laufzeit nicht am ERP. Die Seiten stehen in `pages.ts` (Sitemap, hreflang, llms.txt von selbst). Eine ersetzte Nummer leitet mit 301 auf die neueste der Kette weiter (Weiterleitungen aus dem Feed, `merge-hosting.mjs`).
- **Ist das ERP beim Build nicht erreichbar, bricht der Build ab.** Firebase behält die letzte Website. Das ist besser als eine Website ohne Produkte.
- **Preis und Verfügbarkeit live**: Wie `contact.ts` heute die Telefonnummer austauscht, tauscht ein kleines Skript Preis und «ab Lager / auf Bestellung» aus derselben Route aus. Die Wahrheit für Geld ist immer der Server beim Bestellen (Akte F26: Weicht der Preis ab, kommt keine Bestellung zustande, sondern der neue Preis wird gezeigt).
- **Das ungelöste Problem, das die Akte übersieht:** Neue Produktdaten brauchen einen **neuen Website-Build in Produktion**, und Produktion geht heute nur per Release mit Freigabe. Mein Vorschlag: ein eigener Ablauf **«Katalog»**, nächtlich und auf Knopfdruck. Er baut **denselben Commit, der in Produktion läuft**, neu, mit den heutigen ERP-Daten, und lädt nur das Hosting hoch. Das ist Inhalt, kein Code. Der Inhaber muss diese Ausnahme von Regel 7 **ausdrücklich entscheiden**. Die Alternative (Produktseiten vom Backend rendern lassen) ist live, braucht aber Kopf und Fuss im Backend: teurer, und ein zweiter Weg zu HTML.

### 3.3 Übersetzung

Die KI übersetzt mit dem **Glossar aus `website/src/i18n/README.md`**, also demselben, das die Website schon nutzt. Gespeichert wird in `offers`; der Mensch sieht es einmal. Kosten: Rappen. Es braucht **keinen neuen KI-Weg**: Die Route `offers` ist eine gewöhnliche Handlung, also kann die KI über `handgriff` ein ganzes Angebot (Texte in vier Sprachen) als Vorschlag am Artikel vorbereiten, und der Mensch übernimmt es in «Auf einen Blick». Das gibt es heute schon.

### 3.4 Auffindbarkeit

**Stufe 1**
- `Product` + `Offer` als JSON-LD aus `lib/seo.mjs`: `name`, `description`, `image`, `sku` = `mpn` = Nummer, `brand` INEXXIO, `offers.price` CHF inkl. MWST, `availability` vom Build.
- Sitemap und hreflang (schon da).
- Kanonische URL je Sprache.
- Ratgeber-Artikel verlinken Produkte.
- Keine Bewertungen (`seo.mjs` verbietet erfundene).

**Später**
- **Merchant-Center-Feed**: dieselbe Route als XML. Er braucht aber Versandkosten (E61 zurückgestellt) und eine Rückgaberegel. Ohne diese kein Shopping.
- **Amazon**: erst mit GTIN (GS1-Mitgliedschaft).

### 3.5 QR und Geräteseite

**Jetzt nur das Etikett:** Neue Etiketten tragen `https://id.inexxio.com/<nummer>` (`encodeObjectCode`). Der ERP-Scanner liest es schon. Eine Hosting-Regel leitet auf die Produktseite des Artikels der Instanz weiter, sonst auf die Anfrage mit vorausgefüllter Nummer. Das kostet einen Nachmittag, und ein Etikett hält 20 Jahre: Wer heute ohne Adresse druckt, verschenkt jede spätere Geräteseite. **Die Geräteseite selbst** (Besitzer, Teilebaum, Stückliste) **kommt in Stufe 2**, mit Erfahrung.

### 3.6 Pflegeaufwand

Nicht 1'000 Artikel, sondern die **100–200 Artikel, die wir verkaufen**. Je Artikel: einschalten, Preis, 1–3 Fotos, KI-Text und Übersetzung prüfen. Das sind 5–10 Minuten, einmalig also **15–30 Stunden**. Laufend fallen nur Preisänderungen an, und dafür fehlt die Massenänderung (offen in CLAUDE.md). Eine Preisrunde über 200 Artikel von Hand ist zumutbar, eine über 1'000 nicht.

**Neue Begriffe (3):** Angebot · Katalog (die eine öffentliche Leseroute) · Produktseite.

## 4. Fünf Einwände an die anderen – und meine Antwort

1. **Hüter des Kerns:** «Ein Artikel wird nach der Freigabe nicht geändert. Eine änderbare Karte bricht das.»
   **Antwort:** Das Angebot ist nicht der Artikel, sondern eine eigene Zeile, so wie Dokumente und Notizen am Artikel. Die Spezifikation bleibt unveränderlich. Wäre jede Preisänderung ein neuer Artikel, gäbe es neue Nummern, kaputte URLs und kaputte Etiketten.

2. **Red Team:** «Ein nächtlicher Build heisst veralteter Preis im HTML, und Google straft Abweichungen.»
   **Antwort:** Der Server rechnet beim Bestellen. Die Seite tauscht den Preis live aus. Bis zum Merchant Center ist eine Verzögerung von ≤ 24 h im JSON-LD folgenlos. Mit dem Feed liest Google den Feed, und der ist live.

3. **Kunde/UX:** «Wir wollen Filter, Suche, Varianten und Vergleiche.»
   **Antwort:** Bei 200 Produkten genügen die Bereiche der Website als Einteilung und die Karte «Ihr Teil ist nicht dabei? Foto schicken». Varianten sind eigene Artikel (Akte F3). Eine Suche kommt erst, wenn die Statistik Suchende zeigt.

4. **Inhaber/Betrieb:** «KI-Übersetzungen von Fachwörtern sind riskant, und wer pflegt das?»
   **Antwort:** Das Glossar steht fest, und ein Mensch übernimmt jedes Angebot einmal. Gepflegt wird nur, was öffentlich ist. Der Katalog-Ablauf ist der einzige neue Betriebsweg, und er braucht deinen Entscheid.

5. **Order-to-Cash:** «Wir brauchen Preise je Markt, Kundenpreise, Optionen, Miete und Abo in der Karte.»
   **Antwort:** Stufe 1 hat einen CHF-Preis netto. Ein Kundenpreis entsteht im Beleg, denn der Preis ist dort heute überschreibbar. Optionen sind eigene Produkte. Markt und Miete kommen erst, wenn ein häufiger echter Fall scheitert.

## 5. Prüffälle

1. **Preis 120 → 135, während eine Offerte über 120 gesendet ist.** Ist der Artikelpreis eine *live* Quelle in `price_of`, ändert sich der Fingerabdruck. Die Offerte gilt dann als überholt, und der Kunde kann nicht annehmen (`voucher.fingerprint`, `offered_hash`). **Soll:** Die Offerte hält 120, also schreibt das Anbieten den Preis in die Belegzeile fest. Das muss vor dem Bau entschieden sein.
2. **Ein Tippfehler im deutschen Satz eines öffentlichen Produkts wird korrigiert.** Das Speichern verlangt alle vier Sprachen mit neuem Fingerabdruck, die KI-Fassung ist vorbelegt. Das Produkt bleibt durchgehend öffentlich.
3. **Artikel 100482117 wird durch 100500001 ersetzt.** Das Angebot geht mit, `/produkte/100482117` antwortet mit 301 auf die neue Nummer, und die Sitemap nennt nur die neue.
4. **Als Bild wird ein Dokument mit Schloss oder ein Lohndokument gewählt.** Das wird am Feld `documents` abgewiesen und nie veröffentlicht.
5. **Das ERP ist während des nächtlichen Katalog-Builds nicht erreichbar.** Der Build ist rot, die alte Website bleibt online, und es gibt eine Meldung.
6. **Das Handy scannt das Etikett `id.inexxio.com/100482117` am Kran.** Es öffnet die Produktseite des Artikels bzw. die Anfrage mit der Nummer. Der ERP-Scanner öffnet die Instanz.
7. **Rich-Results-Test auf `/fr/produits/<nr>`:** Product und Offer gültig, Preis CHF inkl. MWST, hreflang zu de/en/it, Eintrag in der Sitemap.
8. **Ein Artikel mit `public` an, aber ohne italienischen Text.** Das Tor weist das Einschalten ab, und der Satz nennt die fehlende Sprache. Die Website bricht nie.
