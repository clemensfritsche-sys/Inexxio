# Experte 3 «Kunde & Verkauf» – Positionspapier Runde 1

## 1. Kurzurteil

Die Akte baut einen Amazon-Checkout (Korb, Karte zuerst, drei verkettete Aufträge, Weitergabe, Lieferschein, Abo, Miete) für einen Betrieb, dessen Website in 25 Tagen **344 Besuche, rund 4 echte Anfragen und 0 Anrufe** gebracht hat (gemessen in Prod, `GET /erp/site-stats?days=90`: 66 Anfragen, davon 64 Spam aus HU; `/fahrzeugtechnik/verschleissteile` 9 Besuche, Handy 61 von 344). Der Umsatz von INEXXIO liegt nicht bei Fremden, die einen Korb füllen, sondern bei **Stammkunden, die «genau das Teil für meine Anlage» brauchen** – und deren Problem ist nicht Bezahlen, sondern **Finden und Sicher-sein, dass es passt**. Darum: zuerst Gerät + Teil + Anfrage mit einem Klick zur Annahme (das gibt es zu 80 % schon), der Korb mit Kartenzahlung erst, wenn Zahlen zeigen, dass ihn jemand braucht.

## 2. Was aus der Akte dem Kunden nützt – und was nicht

| Aus der Akte | Nutzen | Grund |
|---|---|---|
| QR am Gerät → Geräteseite (E16, E32) | **hoch** | Der Bauer im Stall weiss keine Artikelnummer; das Gerät weiss sie. Wie Liebherr/MyLiebherr: Seriennummer → Teileliste. Ersetzt jede Suche. |
| Teileliste des Geräts (Stückliste, `services/genealogy`) | **hoch** | «Passt das?» ist im Agrar-Ersatzteil die Hauptfrage und der Hauptgrund für Retouren. Die Ableitung ist gebaut, nur nicht öffentlich. |
| Anleitung / Konformität am Gerät | mittel-hoch | Wird gesucht, wenn etwas klemmt; senkt Anrufe. |
| Bestellen ohne Anmeldung (E5) | **hoch** | Kein Landwirt legt ein Konto an, um eine Rinne zu kaufen. |
| Preis sichtbar | **hoch** (Verschleissteile) | Galaxus/Würth-Gewohnheit; «Preis auf Anfrage» bremst bei Kleinteilen. Bei Maschinen egal. |
| «Ab Lager» / Lieferzeit (Ableitung) | hoch | In der Heuernte zählt «morgen da» mehr als der Preis. |
| Rechnung statt Karte für Stammkunden | **hoch** | Gemeinden und Lohnunternehmer zahlen per Rechnung, Punkt. Gibt es heute (Beleg, QR-Rechnung). |
| Annehmen + Bezahlen auf `/dokument` | hoch | Gebaut (`mail_link.acting`, Stripe-Webhook). Das *ist* der «Tesla-Klick» für B2B. |
| Korb mit Karte zuerst, `order.checkout`, «erfüllen» (Fassung 27) | niedrig (heute) | Löst Zahlungen von Fremden, die es noch nicht gibt. |
| Drei Aufträge Bau → Verkauf → Lieferung, Weitergabe, «erwartet» (E43–E47, E64) | **keiner direkt** | Der Kunde sieht nichts davon; er sieht «bestätigt – unterwegs – da». Kernänderung für unsichtbaren Nutzen. |
| Lieferschein als neues Papier (E51, E59) | mittel, später | Im Paket liegt heute die AB/Rechnung; ein Lieferschein ist nett, kein Kaufgrund. |
| «Ihre Bestellung» `/bestellung` (N45) | mittel | Mail + `/dokument` + Konto-Liste reichen am Anfang. |
| Abo / Miete im Korb (E23, E42, E57) | niedrig | Kein Kunde hat danach gefragt; Wartungsvertrag läuft heute über die Wiederholung von Hand. |
| Märkte, Währungen, Google Shopping, Amazon | niedrig | 2 echte Auslandsanfragen. Teile für eigene Maschinen sucht niemand bei Google Shopping. |
| 3D, digitaler Zwilling, KI-Bildbearbeitung | Spielerei (für den Kunden) | Ein scharfes Foto mit Pfeil «dieses Teil» schlägt jedes 3D-Modell am Handy im Stall. |
| Jedes Produkt in jeder Sprache (E3, E13) | mittel | Romandie ja – aber nur für die veröffentlichten Teile, nicht 1'000 Artikel. |
| E27 «Kein Offerte anfordern als Ausweg» | **falsch für B2B** | Für Ersatzteile zu eigenen Maschinen ist die Anfrage mit Rückmeldung in 2 h (Regel «überfällig nach 2 h» gibt es) besser als ein Korb, der das falsche Teil verkauft. |

## 3. Mein Konzept

**Ziel in einem Satz:** *Ein Kunde findet das richtige Teil für seine Maschine in Sekunden und hat es mit einem Klick verbindlich bestellt – mit dem, was das ERP schon kann.*

### Die fünf Kundenwege (Klicks ab Ankunft)

| Weg | Ablauf | Klicks |
|---|---|---|
| **A · Teil per QR nachbestellen** (Stammkunde, Gerät von uns) | QR am Gerät scannen → Geräteseite (Typ, Baujahr, Teile mit Foto) → Teil(e) antippen «+» → «Anfragen» (Gerät und Teile schon eingetragen; Name, Telefon/E-Mail einmal) → Senden. Zurück kommt die Offerte per Mail → «Annehmen» auf `/dokument` (Rechnung oder Karte). | 3 + Kontakt, dann **1** |
| **B · Verschleissteil ohne QR** (Fahrmischer, alte HS-Steiner-Anlage) | Bereichsseite → Teilekatalog (Foto, Preis «ab Lager / x Tage») → «+» → Anfrage. Oder Typenschild-Nummer eintippen → Geräteseite. Oder «Foto schicken» (gibt es, `catalog.missing`). | 2–3, dann 1 |
| **C · Maschine / Projekt anfragen** | Wie heute: `ContactSection` → Gespräch, Besuch → Offerte → «Annehmen» online, Anzahlung als zweites Zahlungsmodul (E22, gebaut). | wie heute + 1 |
| **D · Störung melden** | Geräteseite oben: «Kran steht? Anrufen» (Telefon der Gesellschaft, Gerätenummer im Text) – `CallPanel` gibt es. | 1 |
| **E · Wo ist meine Bestellung?** | Link in jeder Mail → `/dokument`; angemeldet im Konto «Meine Aufträge» (API gibt es: `routers/orders.py:64`, `view.involved` – es fehlt nur die Oberfläche). | 1 |

### Stufe 1 (muss) – drei neue Begriffe

1. **Produkt** = ein Artikel mit Foto, kurzem Text, Preis (netto, CHF) und dem Haken «auf der Website». Nur so viele, wie wirklich nachgefragt werden (Start: die ~20–50 Verschleissteile, die heute in Offerten vorkommen). Der Preis am Artikel ist **die eine Stelle**; der Beleg liest ihn als Vorgabe (Akte E40; `voucher.price_of` ist genau dafür vorgesehen). Der Katalog `website/src/config/catalog.mjs` war schon «1:1 aus dem ERP vorbereitet» – er wird ein Spiegel.
2. **Geräteseite** = öffentliche Ableitung einer verkauften/gelieferten Instanz: Artikel, Baujahr, Teile (aus der Stückliste, nur Teile, die Produkt sind, sonst «Teil anfragen»), freigegebene Anleitungen, Störungs-Telefon. **Kein Eigentümer, kein Ort, kein Preis-Verlauf.** Erreichbar über QR (`https://inexxio.com/g/<Nummer>-<Prüfcode>`; der ERP-Scanner findet die 9 Ziffern trotzdem, `frontend/src/lib/scan.ts` parst Text/URL tolerant). Der Prüfcode (signiert, `core/signed`) verhindert, dass ein Mitbewerber die fortlaufenden Nummern durchzählt und unsere installierte Basis abliest.
3. **Anfrageliste** = Merkzettel im Browser (`localStorage`, nur Nummern und Menge, wie Akte E62), der als **eine Anfrage** über den bestehenden Weg geht (`POST /api/v1/contact`, Spam-Prüfung, Eingangsbestätigung, offene Nachricht, KI-Vorschlag aus der Mail via `services/follow`). Das Personal bekommt einen vorbereiteten Auftrag mit Zahlungsmodul und vorgegebenen Preisen – «Prüfen und freigeben» → Offerte geht per Mail. Kein Checkout, kein neuer Zahlungsweg, keine Kernänderung.

Damit ist die Bestellung **die Annahme der Offerte** – rechtlich sauber, das Personal prüft «passt das Teil zu dieser Anlage?» und sagt den echten Liefertermin. Stammkunden bekommen Rechnung (Zahlungsfrist am Beleg), Neue Vorauszahlung/Karte – vom Menschen entschieden, keine «Konditionen»-Logik.

### Kann warten (Stufe 2, nur mit Messung)

- **«Direkt bestellen»** (Korb + Karte, Zusage durch den Klick wie `loop.agreed`) für Produkte, bei denen ≥ 80 % der Anfragen unverändert zum Listenpreis angenommen werden – Auslöser: z. B. 20 solche Annahmen im Monat. Die Statistik zählt Anfragen schon (`site_stats.convert`).
- Lieferschein, `/bestellung`-Seite, Weitergabe-Kette, Abo/Miete, Fremdwährung, Feeds, 3D.

### Seiten der Website (Skizze)

- **Bereichsseiten bleiben**, wie sie sind (v4). Auf `/fahrzeugtechnik/verschleissteile` und neu `/krantechnik/ersatzteile` wird `PartCatalog` aus dem ERP gefüllt: Bildkarte (`PhotoCard`) mit Preis «CHF 380.– exkl. MWST», Zeichen «ab Lager» / «ca. 2 Wochen», Knopf «+ Zur Anfrage» statt «Teil anfragen». Letzte Karte bleibt «Ihr Teil ist nicht dabei? Foto schicken».
- **Unten fest am Handy** (wo heute die `MobileBar` ist): «Anfrage (3)» – öffnet die Anfrage mit der Liste oben, darunter das bekannte Formular in zwei Schritten.
- **Geräteseite `/g/…`** (noindex): grosses Wort = Typ, Foto, «Baujahr 2019 · Nr. 123 456 789», Knopf-Reihe «Kran steht? Anrufen» · «Anleitung», darunter die Teile als Liste mit Foto – gleiche Karte wie im Katalog. Keine Produktseite je Teil in Stufe 1 (E36 vertagt): die Karte reicht, Zoom aufs Foto.
- Keine Wörter «Shop», «Warenkorb» (E1 passt).

### Was der Kunde nach dem Kauf sieht

1. Sofort: Eingangsbestätigung (gibt es) – «Danke für Ihre Anfrage», mit der Liste.
2. Innert Stunden: Offerte-Mail mit Knopf «Offerte ansehen» → `/dokument`: «Als <Name> annehmen» · Bezahlen (Karte/QR).
3. AB mit Termin (Mensch gibt frei, wie heute), Rechnung mit QR. Jede Mail im Briefstil, Datum ausgeschrieben.
4. Angemeldet: im Konto «Meine Aufträge» und – später – «Meine Geräte» (die Geräteseiten der Stücke, die an ihn verkauft sind; Eigentum ist abgeleitet, `voucher.sold_units`).

## 4. Fünf Einwände an die anderen – und meine Antwort

1. **Hüter des Kerns:** «Eine öffentliche Geräteseite öffnet das ERP nach aussen.» – Sie ist eine reine Lese-Ableitung mit festem, kleinem Feldsatz, ohne Person, hinter Prüfcode; dieselbe Art wie `/dokument` mit Token. Dafür entfallen in Stufe 1 **alle** fünf Kernänderungen der Akte (§0.3). Das ist der bessere Tausch.
2. **Red Team:** «Eine Anfrage ist langsam, der Kunde kauft bei der Konkurrenz.» – Für Teile zu *unseren* Maschinen gibt es kaum Konkurrenz, wohl aber das Risiko des falschen Teils. Und gemessen: 0 Anrufe, eine Handvoll Anfragen – das Nadelöhr ist Gefunden-werden, nicht Bezahlen. Die Regel «überfällig nach 2 h» und die Aufgabe in «zu tun» gibt es schon.
3. **Inhaber/Betrieb:** «Jede Offerte von Hand frisst Zeit.» – Die KI liest die Anfrage und bereitet den Auftrag mit Preisen aus dem Artikel vor (`services/follow`, `handgriff`); der Mensch prüft und gibt frei: eine Minute. Wenn das zu viel wird, ist genau das der Auslöser für Stufe 2 – mit Daten, nicht mit Annahmen.
4. **Order-to-Cash:** «Ohne Checkout, Idempotenz, Lieferschein ist es kein Verkauf.» – Der Verkauf läuft über den gebauten Beleg: Offerte → Annahme auf `/dokument` → Rechnung/Karte (Webhook, eine Referenz = eine Zahlung). Fassung 27 ist gute Technik für ein Problem, das wir in Stufe 1 nicht haben.
5. **Produktdaten/Auffindbarkeit:** «1'000 Artikel brauchen Texte, Bilder, Übersetzungen, Google-Feeds.» – Nein. Veröffentlicht wird, was gefragt wird (20–50 Teile); der Besitzer findet über den QR, nicht über Google. Google findet die Bereichsseiten (Heukran, Fahrmischer-Verschleissteile). Jedes Produkt braucht genau: ein gutes Foto, einen Satz, einen Preis – und die Übersetzung nur dieses Satzes.

## 5. Prüffälle (echte Kunden)

1. **Landwirt im Toggenburg, Heukran (von uns, 2019), Greiferzahn abgebrochen, Juli, Handy im Heustock.** Scannt QR am Kranbalken → sieht «Greiferzahn» mit Foto → «+» → Anfrage mit Name/Telefon → am selben Tag Offerte → «Annehmen» → Rechnung 30 Tage. *Soll: ≤ 4 Eingaben bis gesendet, kein Konto.*
2. **Alte HS-Steiner-Anlage (1998) ohne QR.** Kunde tippt Typenschild-Nummer oder schickt Foto. *Soll: Anfrage geht durch; beim nächsten Kranservice klebt der Monteur das Etikett (Instanz nachträglich angelegt).*
3. **Lohnunternehmer, Stammkunde, 2 Auslaufrinnen + 1 Einfülltrichter für den Fahrmischer.** Katalog → 3 × «+» → Anfrage. *Soll: Offerte mit Listenpreis, Zahlungsfrist Rechnung, eine Lieferung.*
4. **Gemeinde-Werkhof braucht Offerte als PDF für den Gemeinderat, zahlt nur auf Rechnung.** *Soll: Offerte-PDF aus `/dokument`, Annahme später durch den Werkhofchef, QR-Rechnung; keine Karte nötig.*
5. **Erstkunde aus Deutschland findet Verschleissteile über Google, will den Preis sehen.** *Soll: Preis CHF exkl. MWST sichtbar, Hinweis «Versand und Zoll in der Offerte»; Offerte mit Export/Proforma-Logik, die es gibt.*
6. **Samstag in der Heuernte, Kran steht.** QR → «Kran steht? Anrufen». *Soll: 1 Tipp bis zum Anruf, Gerätenummer sichtbar zum Vorlesen; kein Korb im Weg.*
7. **Kunde ruft an: «Dasselbe wie letztes Mal.»** *Soll: Personal findet den letzten Auftrag an der Person und legt daraus einen neuen Entwurf an.* (Zu prüfen: «Auftrag als Vorlage» von Hand gibt es heute nur über die Wiederholung – wenn das fehlt, ist es die nützlichste kleine Ergänzung im ERP überhaupt.)
8. **Falsches Teil geliefert (Kunde hat sich vertan).** *Soll: Retoure als gewöhnliche Abweichung, Gutschrift über das Zahlungsmodul – nichts Neues.*

*Wer nach diesen acht Fällen einen Korb mit Karte vermisst, soll den Fall nennen, der heute häufig vorkommt und mit Anfrage + Annahme scheitert.*
