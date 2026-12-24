# 5 | Preise, Märkte, Kanäle

Stand 23.12.2026, Code `develop` d58f5327. Alle Webseiten abgerufen am 23.12.2026. Aufwand steht als klein, mittel, gross (nicht gemessen).
## 1 Kernaussage
1. **Ein Preis ist eine Zeile am Artikel mit «gültig ab», und es gilt immer der tiefste Preis, der für diesen Kunden heute gilt.** Rabatte werden nie gestapelt, und ab dem Beleg ist der Preis eingefroren.
2. **Ein Markt ist eine Währung (CHF oder EUR), nicht ein Land.** Preise nach Kaufkraft raten wir ab: Bei Maschinen liegen die EU-Länder nah beieinander (Index 95 bis 111), und günstigere Auslandpreise schaden zuerst in der Schweiz.
3. **Das Problem ist nicht der Kanal, sondern dass uns fast niemand findet.** Bei 85 Schweizer Besuchen bringen Stammkunden, QR an der Maschine und acht gute Seiten mehr als Amazon. Google Shopping geht erst, wenn man bei uns wirklich kaufen kann.
## 2 Konzept
### 2.1 Der Preis: eine Tabelle, eine Regel
Neue Tabelle `article_prices`, nur anfügen, nie ändern. Eine Zeile:

| Feld | Bedeutung | ab Stufe |
|---|---|---|
| Artikel | Objektnummer, nicht die Fassung (eine neue Prüfung ändert keinen Preis) | 1 |
| Netto, Währung | ohne MWST, zwei Nachkommastellen, wie `voucher_lines.price` | 1 (CHF), 2 (EUR) |
| Art | Preis, Richtpreis «ab», auf Anfrage | 1 |
| Je | einmal, je Monat (Miete) | 1, Miete 3 |
| Gültig ab, bis | «bis» leer = offen; mit «bis» und für alle ist es eine Aktion | 1 |
| Nur für | leer = alle; sonst Person oder Firma | 2 |
| Ab Menge | Staffel, Vorgabe 1 | 3 |

**Rabatt in Prozent** gibt es nur an einem Ort: am Kunden (z. B. Fachhändler 20 %), gerechnet auf den Listenpreis. Das ist Stufe 3.
**Abo je Takt** braucht keinen Preis: Menge × Preis je Lieferung. Die Wiederholung macht der Auftrag schon (E15).

**Was gewinnt:**
1. Von Hand am Beleg eingetragen: gilt immer.
2. Sonst: von allen Zeilen, die heute, in dieser Währung, für diesen Kunden und diese Menge gelten, die **tiefste**.
3. Gibt es keine: «Preis auf Anfrage», nie 0 und nie umgerechnet.

Warum «tiefste» statt einer Rangliste: Ein Stammkunde sieht sonst während einer Aktion einen höheren Preis als ein Fremder. Eine Rangliste mit sechs Stufen kann niemand am Telefon erklären, diesen Satz schon. Ein Projektpreis über Liste ist ein Artikel «nur für» diesen Kunden (E18) oder von Hand. Eine neue Zeile derselben Sorte (Liste, oder derselbe Kunde und dieselbe Menge) löst die alte ab, auch wenn sie höher ist. «Tiefste» gilt nur zwischen den Sorten: Liste, Aktion, Staffel, Kundenpreis.
### 2.2 Wo eingefroren
| Moment | Welcher Preis |
|---|---|
| Karte, Produktseite, Liste im Browser | heutiger Preis; im Browser liegen nur Nummer und Menge (E62) |
| Anfrage geht ein | der Server rechnet und schreibt den **gezeigten** Preis in die Anfrage, damit das Büro ihn kennt |
| Position am Auftrag | Preis kopiert, ab da ohne Verbindung zur Liste |
| Offerte | eingefroren durch den Fingerabdruck, gilt bis «gültig bis» |
| Direktkauf (später) | der Preis im Moment von «Bestellen»; ist er inzwischen höher, zeigt die Seite ihn neu und fragt; ist er tiefer, gilt der tiefere |
| Abo, Miete | der Preis der Zusage trägt die Kette; neuer Preis = neue Zusage |

**Preisänderung mit offenen Offerten:** Die Offerte bleibt gültig. Beim Freigeben eines neuen Preises zeigt das ERP «3 offene Offerten mit altem Preis», jede anklickbar. Es ändert sie nie selbst. Läuft eine ab und wird neu gestellt, fragt das Büro: alter oder neuer Preis.
### 2.3 Anzeige und Rundung
- Gross: **Preis inkl. MWST** in CHF, klein darunter netto. Pflicht für Konsumenten, sobald man online bestellen kann; Versandkosten getrennt und gut sichtbar; «ab» nur mit genau benanntem Produkt ([SECO, FAQ](https://www.seco.admin.ch/de/faq-pbv)). Gleich für Firma und privat (E4).
- Gespeichert wird netto, gerundet nur beim **Vorschlag**: bis 100 auf 1, bis 1'000 auf 5, darüber auf 10. Der Bruttopreis wird gerechnet und nie schön gerundet: Sonst stimmt die Rechnung nicht mit der Website überein, und Google verlangt denselben Preis bis zum Ende. Der EUR-Preis ist netto mit dem Satz «ohne MWST und Einfuhrabgaben Ihres Landes».
- **Aktion:** Der durchgestrichene Preis erscheint von selbst nur, wenn der alte vorher 30 Tage galt ([PBV Art. 16, KMU-Portal](https://www.kmu.admin.ch/de/kennzeichnung-der-preise)). Das ERP weiss es aus den Zeilen. Niemand muss die Regel kennen.
### 2.4 Untergrenze
Beim Eintragen eines Preises, der darunter liegt, eine **Warnung, nie eine Sperre**: «Unter den Kosten der letzten Aufträge.»
- Gekauft: höchster Einstand der letzten drei Eingänge (`pieces.costs`). Gemacht: Kosten je Stück der letzten drei Aufträge (`costing`).
- Kosten sieht nur der Admin. Personal sieht nur den Satz, nicht die Zahl. Fehlen Kosten, heisst es «Kosten unbekannt», nie «alles gut».
- Geprüft wird auch der Endpreis des Kunden: Prozent und Fremdwährung sind genau die Fälle, die niemand nachrechnet.
### 2.5 Kaufkraft und Märkte
- Haushaltskonsum 2025: Schweiz 175 % des EU-Schnitts ([Eurostat](https://ec.europa.eu/eurostat/statistics-explained/index.php/Comparative_price_levels_of_consumer_goods_and_services)).
- **Maschinen und Ausrüstung** 2025: teuerstes EU-Land 111, günstigstes 95 ([Eurostat](https://ec.europa.eu/eurostat/statistics-explained/index.php/Comparative_price_levels_for_investment)). Der Abstand ist also klein. Einen eigenen Schweizer Wert nur für Maschinen konnte ich nicht lesen.
- **Recht:** Seit 2022 ist es unlauter, Kunden in der Schweiz im Fernhandel ohne sachlichen Grund beim Preis schlechter zu stellen oder ungefragt umzuleiten ([UWG Art. 3a, SECO](https://www.seco.admin.ch/de/einkaufen-im-ausland)). In der EU ist ein anderer Preis nicht an sich verboten ([Rat der EU](https://www.consilium.europa.eu/de/policies/geo-blocking/)). Ob Art. 3a auch einen Schweizer Händler trifft: juristisch prüfen.
- **Praktisch:** Eine Offerte in EUR landet beim Schweizer Nachbarn. Der Rufschaden ist grösser als der Mehrverkauf.

**Empfehlung:** EUR-Preis als eigene Zeile. Das ERP schlägt CHF ÷ ESTV-Monatskurs vor, ein Mensch übernimmt. Kein Umschalten nach IP. Weicht ein EUR-Preis mehr als 5 % vom Kurs ab, entsteht eine Aufgabe «EUR-Preise prüfen». Kein Preis je Land, keine Automatik, kein Kaufkraft-Faktor.
### 2.6 Kanäle: was wirklich geht
| Kanal | Befund | Urteil |
|---|---|---|
| **Google, normale Suche** | Produkt-Auszeichnung ist auch für Seiten erlaubt, auf denen man nicht direkt kaufen kann («product snippet») ([Google](https://developers.google.com/search/docs/appearance/structured-data/product)) | sofort, Stufe 1 |
| **Google Shopping, gratis** | Kauf auf unserer Website muss möglich sein ([Einstieg](https://support.google.com/merchants/answer/6363310?hl=en)). Schweiz verlangt Versandkosten ([Spezifikation](https://support.google.com/merchants/answer/7052112?hl=en)) | erst mit Direktkauf und fester Versandpauschale |
| **Einkauf durch KI** | ChatGPT: live nur in den USA ([OpenAI](https://chatgpt.com/merchants/)), Feed für US, CA, MX ([Feed](https://developers.openai.com/commerce/specs/feed)). Google (UCP): USA im Aufbau, Kanada und Australien nächstes Jahr, nur ausgewählte Händler ([Google](https://support.google.com/merchants/answer/16837055?hl=en)) | nichts bauen, gute Daten genügen |
| **Amazon.de** | 39 € im Monat, Gewerbe und Industrie 15 %, Auto 15 % bis 50 € und darüber 9 % ([Amazon](https://sell.amazon.de/preisgestaltung)); dazu deutsche MWST-Fragen, Rücksendungen und eine verantwortliche Person in der EU ([WKO](https://www.wko.at/handel/versandhandel/eu-produktsicherheitsverordnung-allgemeine-informationen), Art. 16 GPSR) | nein, frühestens mit einem kleinen Serienteil |
| **Galaxus** | wählt Händler einzeln aus, GTIN Pflicht ([Anforderungen](https://confdg.atlassian.net/wiki/spaces/PHCM/pages/169532789253/Our+Requirements+-+Formalities)) | nein, falsches Publikum |
| **agropool, landwirt.com** | agropool: 26'683 Angebote, Schweizer Landwirtschaft, Rubrik Innenwirtschaft, keine eigene für Krane ([agropool](https://www.agropool.ch/)); landwirt.com: Schweizer Händler, auch «Preis auf Anfrage» ([landwirt](https://www.landwirt.com/land-schweiz)). Preise für Händler nicht gefunden | **Test:** Heukran, Funk-Set, Occasion, von Hand |
| **Ricardo, tutti** | aktuelle Gebühren nicht belegbar | nur Einzelstücke und Occasionen, von Hand |
| **Fachhändler** | Landmaschinen-Betriebe haben den Kunden schon (Annahme) | **ja:** fünf anrufen, Prozent am Kunden |

**Google-Feld «Marke»:** Bei unseren Nachbauteilen steht immer INEXXIO, nie Liebherr. Google verlangt den wirklichen Hersteller. Marke INEXXIO plus Artikelnummer (MPN) ersetzt die GTIN; `identifier_exists=no` ist nur für echte Einzelanfertigungen. GTIN erst kaufen, wenn ein Marktplatz sie verlangt.
### 2.7 Ein Feed für alles
Eine Quelle: `GET /api/v1/public/catalog` (JSON, nur öffentliche Artikel). Der Website-Bau schreibt aus **demselben Abzug** Seiten, JSON-LD, Sitemap, `llms.txt` und je Kanal eine Datei (`/feeds/google-ch-de.xml`). So können Seite und Feed sich nie widersprechen.

| Gruppe | Felder |
|---|---|
| Kennung | Nummer (bleibt immer, auch als `id` und MPN), Marke, GTIN falls da, Gruppe (Varianten), ersetzt durch |
| Text je Sprache | Titel (höchstens 150 Zeichen), Beschreibung (höchstens 5'000), Adresse der Seite |
| Bild | Hauptbild mindestens 500 × 500 Pixel (Google setzt das ab 31.1.2027 durch), weitere Bilder, Video |
| Angebot | Preis brutto und netto, Währung, gültig bis, ab Lager oder Lieferzeit, Zustand, Versandkosten |
| Technik | Merkmale, Mass, Gewicht, passt zu (Marke, Typ, Baujahr), Vergleichsnummern, Zolltarif, Ursprung |

Hinaus geht nie: Bestand als Zahl, Kosten, Kundenpreise, Artikel «nur für», Lieferant.
### 2.8 Wie der Katalog innert Minuten auf die Website kommt
| Variante | Neues Produkt nach | ERP steht still | Aufwand | Risiko |
|---|---|---|---|---|
| A Nur beim Release (Fassung 2) | Tagen, mit Freigabe | alles steht | klein | niemand pflegt gern etwas, das er nicht sieht |
| B Seite live vom ERP gerechnet | Sekunden | Seite weg | mittel | zweiter Seitenbau neben Astro, Kaltstart (Prod läuft mit 0 Instanzen) |
| **C Katalog-Lauf, dazu Preis live** | etwa 5 Minuten (Annahme, messen) | **alles steht** | mittel | Lauf scheitert, siehe unten |
| D Eigener Schreiber über die Hosting-Schnittstelle | 1–2 Minuten | alles steht | gross | viel eigener Code; jede Datei muss im Verzeichnis stehen |

**Empfehlung C:**
1. Im ERP «Auf der Website zeigen» oder neuer Preis → der Takt sieht: Stand des ERP ≠ `/katalog-stand.json` der Website → startet den Katalog-Lauf. Es ist ein Vergleich, kein Ereignis. Ein verlorener Lauf holt sich so von selbst nach. Auch «gültig ab 1. Februar» löst sich so aus.
2. Der Lauf nimmt **den Code, der gerade live ist** (nicht `main`), die gespeicherte ERP-Hälfte dieses Releases und den neuen Katalog. Er ändert nie Code und braucht darum keine Freigabe. Bricht `check-site`, bleibt die alte Website stehen und das ERP nennt den Artikel. Mehrere Änderungen in fünf Minuten geben einen Lauf. Nach 60 Minuten ohne Erfolg: Meldung (`core/report`).
3. **Preis und «ab Lager» holt ein kleines Skript live**, mit einer Minute Zwischenspeicher. Antwortet das ERP nicht, bleibt der gebaute Preis mit «Stand 23.12.2026». Sonst steht alles im HTML, für Google und ohne JavaScript.
4. Eine leere oder halbe Antwort des ERP darf den Katalog nie leeren: Der Lauf bricht ab, wenn mehr als ein Drittel der Artikel fehlt.

Artikel «nur für Sie» gehen nie in den Bau. Sie kommen nach der Anmeldung live, in derselben Karte.
### 2.9 Welche Seiten, nach dem, was jemand sucht
| Suche (Suchmenge unbekannt, Annahme) | Seite | Was sie besser macht |
|---|---|---|
| Auslaufrinne Fahrmischer, Schurre, Trichter | je Teil eine Seite | Suche heute zeigt [Liebherr](https://assets-cdn.liebherr.com/versions/d6127a7d-3e68-47a2-8d9b-64ce0536c2e9/original)- und [Stetter](https://schwing-stetter.com/fileadmin/service/ersatzteile-zubehoer/SWG-22-8571_Ersatzteile_Fahrmischer_DE_RZ_RED.pdf)-PDF **ohne Preis**: Preis, Mass, «passt zu» |
| Funkfernsteuerung Heukran nachrüsten | Set-Seite | Ein Händler bietet eine AUTEC-Funkfernsteuerung für «Heukran, Hallenkran, Brunnhuber, Stepa» um EUR 2'130 an ([eBay](https://www.ebay.de/str/forstfunkholzleitner), nur im Suchtreffer gelesen, Seite nicht abrufbar). Wir bieten Einbau und Prüfung dazu, «ab»-Preis |
| Heukran Ersatzteile, dazu Kranmarke | je Marke, die wir wirklich betreuen | Typenschild-Foto, die zehn häufigsten Teile |
| Mischtrommel wechseln, Kosten | bestehende Seite Trommeltausch | Richtpreis, Tage Ausfall |
| Kranprüfung, Pflicht, Kosten | bestehender Ratgeber | Knopf «Prüfung anfragen» mit Preis |
| Heukran neu, Kosten | bestehender Ratgeber | drei Beispiele mit «ab»-Preis |

**Dünne Seiten verhindern:** Eine eigene Seite bekommt ein Artikel erst mit eigenem Foto, «passt zu», drei Massen oder Merkmalen, Preisangabe und Lieferzeit. Sonst steht er nur als Karte auf der Gruppenseite. Varianten (Länge 1'300 oder 1'500) teilen eine Seite. Adresse: `/produkte/auslaufrinne-100012345`: Der Name darf sich ändern, die Nummer bleibt und leitet weiter. Ein ersetzter Artikel **behält seine Seite** mit «ersetzt durch»: Alte Nummern werden jahrelang gesucht.

**Sprachen:** alle vier, wie entschieden (E3, E13). Aber 452 von 454 Besuchen waren deutsch: Fr, en, it kommen als KI-Vorschlag, gemahnt wird nichts. Texte aus dem ERP laufen neben `t()` und brauchen eine eigene Prüfung im Bau.
### 2.10 Was realistisch Kunden bringt (Reihenfolge)
1. **Die bekannten Kunden.** hs-steiner.ch brachte 31 Besuche, Google 29. Also: Produkte dort verlinken, jede Rechnung und jeder Servicebesuch mit QR.
2. **Google-Unternehmensprofil «INEXXIO»**: steht noch offen in `website/START.md`. Gratis, für «Kran Service in der Nähe» vermutlich das Stärkste.
3. **Acht gute Seiten** aus 2.9, danach Suchbegriffe aus der Search Console lesen statt raten.
4. **Kleiner Anzeigen-Test:** CHF 300 in drei Monaten auf fünf genaue Begriffe. Kein Kunde daraus: aufhören.
5. **Newsletter:** erst ab etwa 50 Angemeldeten, höchstens viermal im Jahr, nur mit Nutzen (Winter: Trommeltausch planen).

**Messen ohne Cookies:** Seite → «+ Liste» → Anfrage → Auftrag → bezahlt. Die Statistik zeigt je Produkt diese fünf Zahlen. Der Besucher bleibt nur einen Tag erkennbar; ab der Anfrage zählt die Nachricht. QR trägt `utm_source=qr`. Der Auftrag muss sich seine Anfrage merken (fehlt). Echte Anrufe misst niemand.
## 3 Anknüpfung im Code
| Gibt es | Wo |
|---|---|
| CHF und EUR, Währung aus dem Land; Einheit «Monat», MWST-Code Vermietung | `backend/app/domain/money.py:280`, `:283`, `:104`, `domain/vat_place.py:71` |
| ESTV-Kurs, ohne Kurs kein Papier | `services/fx.py:113`, `:131` |
| Preis an der Position, netto, eingefroren in der Offerte | `models/money.py:119`, `services/offers.py:119`, `domain/money.py:1084` |
| Einstand je Stück, Bestand «frei bei uns», Lieferzeit | `services/pieces.py:343`, `:318`, `services/leadtime.py:177` |
| Kosten je Auftrag (nur Admin) | `services/costing.py:212` |
| Ersetzt-Verweis, Zolltarif, Ursprung, Merkmale | `models/process.py:78`, `domain/article.py` (`FIELDS`) |
| Gesellschaft zum Land, öffentliche Leseroute und Live-Tausch als Muster | `services/sites.py:287`, `routers/website.py:38`, `website/scripts/erp-contact.mjs`, `website/src/scripts/contact.ts` |
| Seitenliste für Sitemap und llms.txt; JSON-LD, ein «Product» ohne Preis bricht den Bau | `website/src/lib/pages.ts`, `lib/llms.ts`, `website/src/lib/seo.mjs`, `scripts/check-site.mjs:464` |
| Anfrage kennt Einstieg und Quelle | `services/site_stats.py:168`, `models/site_hit.py:49` |

**Fehlt:** `article_prices` | **der Artikel an der Position** (`VoucherLine` kennt nur Text und Stücke: ohne ihn weiss niemand, was sich verkauft) | Anfrage am Auftrag | Marke, «passt zu», Vergleichsnummern, Mass, Gewicht am Artikel | Katalog-Route | Knoten `product` in `seo.mjs` | Katalog-Lauf (`deploy.yml` baut heute alles) | gespeicherte ERP-Hälfte je Release (Artefakt heute 7 Tage) | Ereignis «+ Liste». `website/src/config/catalog.mjs` (vier Teile von Hand) fällt weg.
## 4 Woran der Inhaber nicht gedacht hat
1. **KI-Bilder müssen gekennzeichnet bleiben.** Google verlangt, dass die Kennung im Bild (IPTC) erhalten bleibt ([Spezifikation](https://support.google.com/merchants/answer/7052112?hl=en)). Unser Bildbau (sharp) [löscht solche Angaben als Standard](https://sharp.pixelplumbing.com/api-output/). Das muss man beim Bau ausdrücklich verhindern. Ob eine reine Licht-Korrektur schon dazu zählt, ist unklar; ein neuer Hintergrund sicher eher.
2. **Direktkauf nur Schweiz und Liechtenstein.** Für Private in der EU kommen MWST, Zoll, Widerruf und verantwortliche Person dazu. Das ERP hält dort schon an.
3. **Die Versandpauschale ist die Eintrittskarte für Google.** «Versand laut Offerte» reicht nicht. Start: eine Pauschale für Paketware, Sperriges bleibt Anfrage.
4. **Fremde Marken:** «passend für Liebherr» in der Beschreibung ja, als Marke, im Logo oder am Anfang des Titels nein (Annahme, Markenrecht prüfen).
5. **Die Statistik täuscht.** 207 von 454 Besuchen kamen aus den USA, 343 «direkt», 64 von 66 Anfragen ohne Besuch (Spam). Vorgabe der Ansicht: CH, LI, DE, AT.
6. **Konkurrenten lesen mit.** Bestand als Zahl, Staffeln und Kundenpreise nie öffentlich. Listenpreise von Teilen: ja, der Nutzen ist grösser.
7. **Zwei eigene Websites.** hs-steiner.ch bleibt bestehen. Produkttexte nur auf inexxio.com, dort nur ein Link, sonst konkurrieren wir mit uns selbst.
8. **Preise altern still.** Aufgabe «Preis prüfen», wenn ein Listenpreis älter als 12 Monate ist oder der Einstand seither um 10 % stieg.
## 5 Entscheide
| Nr. | Frage | Varianten | Empfehlung |
|---|---|---|---|
| P1 | Welcher Preis gilt? | a) der tiefste gültige; b) Rangfolge Kunde vor Aktion vor Liste; c) Rabatte stapeln | **a** |
| P2 | Preise öffentlich? | a) alle Teile; b) nur nach Anmeldung; c) nur «ab» | **a**, Anlagen mit «ab» |
| P3 | Märkte | a) CHF und EUR, EUR von Hand auf Vorschlag; b) nur CHF; c) je Land nach Kaufkraft | **b** zum Start, **a** beim ersten Teil für DE oder AT |
| P4 | Katalog auf die Website | a) mit dem Release; b) Katalog-Lauf ohne Freigabe; c) live | **b** (ändert Fassung 2, «erscheint mit dem nächsten Release») |
| P5 | Versandkosten | a) eine Pauschale Paket; b) nach Gewicht; c) laut Offerte | **c** jetzt, **a** mit dem Direktkauf |
| P6 | Erster Kanal ausser Google | a) agropool oder landwirt.com, 3 Monate; b) Amazon; c) Händler anrufen | **c**, daneben **a** |
| P7 | Wer setzt Preise? | a) jedes Personal; b) Büro und Admin; c) nur Admin | **b**, wie Rechnungen stellen (`money.issue`) |

Bestehende Entscheide: E3, E4, E10, E13, E18, E40 bleiben. **E17 wird einfacher** (Markt = Währung), E26 bleibt (CHF führt).
## 6 Was bewusst nicht
Kaufkraft-Automatik, Preis nach IP, Gutscheincodes, Bewertungssterne, Vergleichsportale, Feeds an Kanäle ohne Verkauf, GTIN auf Vorrat, Preisregeln mit Bedingungen («wenn Menge und Land und Kunde»), Cookies oder Google Analytics, ein zweiter Preis im Feed, Seiten je Dorf oder Kanton.
## 7 Risiken und Unsicherheit
- **Suchmengen sind nicht gemessen.** Die Seitenliste stützt sich auf Fachwissen und eine Stichprobe der Treffer (Suche aus den USA). Search Console entscheidet.
- **Zu kleine Zahlen:** Mit zwei echten Anfragen beweist kein Vergleich etwas. Erfolg heisst vorerst «mehr als 15 echte Anfragen in drei Monaten».
- «Tiefster Preis» kann einen vergessenen alten Kundenpreis ziehen. Dagegen: Kundenpreise tragen immer ein «bis» (Vorschlag 12 Monate).
- Katalog-Lauf und Release können sich überholen: gemeinsame Warteschlange mit Reihenfolge nötig, sonst verdrängt ein Lauf ein [wartendes Release](https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues). Der Vergleich im Takt räumt den Rest auf. Das ERP braucht einen Schlüssel, der bei GitHub genau diesen einen Lauf starten darf. Engste Rechte, im Secret Manager.
- Bilder: Der Lauf muss sie aus dem ERP holen und zwischenspeichern, sonst wird er mit 200 Artikeln langsam.
- Rechtlich zu prüfen: UWG Art. 3a für uns, fremde Marken, Produktsicherheit EU, Anzeige netto für Firmen. Nicht belegt: Gebühren von agropool, landwirt.com, Ricardo, Galaxus und GS1 Schweiz; Offerten einholen.
## 8 Was ins klickbare Bild gehört
1. **ERP, Artikel, «Verkauf»:** Preis eintragen, «gültig ab», Vorschau «Kunde sieht CHF 389.16 inkl. MWST», Warnung Untergrenze, «2 offene Offerten».
2. **Preis-Prüfer:** Kunde und Menge wählen → «gilt: Aktion CHF 340, weil tiefer als Kundenpreis 350».
3. **Produktseite Auslaufrinne:** Foto, Preis inkl., klein netto, «ab Lager», «passt zu», Masse, «+ Liste». Dieselbe Seite mit «ab» (Funk-Set) und mit «ersetzt durch».
4. **Schalter «ERP antwortet nicht»:** Die Seite bleibt, mit «Stand 23.12.2026».
5. **Zustand am Artikel:** «wird veröffentlicht …», «auf der Website seit 14:32», «fehlt noch: Foto, passt zu».
6. **So sieht es Google:** der Treffer mit Preis, daneben die Seite. **Weg vom Klick zum Auftrag** je Produkt: fünf Zahlen, dazu die Quelle.
