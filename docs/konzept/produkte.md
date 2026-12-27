# Projektakte «Produkte»

> **Kopfstatus:** Fassung 15 vom 26.12.2026 | Runden 1 bis 4 und 8 **entschieden**, **alle fünf Stufen programmiert** (Test; 3 bis 5 mit angenommenen Antworten, Kapitel 6), der Direktkauf ist **ausgeschaltet**. Es fehlen Artikel, Preise, Gewichte und gezählte Stücke vom Inhaber | Entscheid: Inhaber | Führung: Claude
> **Zum Anschauen und Klicken:** Artefakt «INEXXIO Produkte», https://claude.ai/artifact/ArU5QB9nLGawcTZzKmVMwL (22 Stationen, 1:1 auf der heutigen Website und dem heutigen ERP)
> **Woher es kommt:** Runde 1 `docs/history/2026-12-23-produkte-expertenrunde.md` (P1 bis P8), Runde 2 `docs/history/2026-12-25-produkte-runde-2.md` (N1 bis N6; N6 entscheidet bei Widerspruch)
> Ersetzt die Akte «Sortiment», Fassung 2 (`docs/history/2026-12-23-sortiment-akte-fassung-2.md`).

## 1 Das Ziel

**Ein Kunde findet sein Produkt in Sekunden, sieht Preis und Lager und bestellt mit so wenig Klicks wie möglich. Im ERP entsteht daraus von selbst alles, was sicher ist, und der Mensch macht nur noch, was ein Mensch machen muss.**

Drei Dinge machen uns besser als einen normalen Shop: die Verbindung zum echten Stück (Nummer, Garantie, Geschichte), das Ersatzteil am 3D-Bild der eigenen Maschine, und dass Teil, Kran und Service dieselbe Seite haben.

## 2 Die ehrliche Lage

- Im echten ERP stehen **0 Artikel**. Ohne Artikel gibt es keinen Shop, keinen QR-Code und kein Ersatzteil.
- In 33 Tagen: 454 Besuche, davon 85 aus der Schweiz und 29 über Google, **2 echte Anfragen**. Der Engpass ist heute nicht die Kasse, sondern gefunden zu werden.
- Die Akte «Sortiment» hatte **64 Entscheide und keine Zeile Code**. Darum gilt neu: höchstens fünf Fragen je Runde, danach wird gebaut.
- Das Bild der Auslaufrinne auf der heutigen Website ist mit KI gemacht. Bevor wir sie verkaufen, braucht es ein echtes Foto.

## 3 Das Konzept auf einer Seite

1. **Alles hängt am Artikel.** Neuer Abschnitt «Verkauf» mit vier Pflichtangaben: **Bild, ein Satz, passt zu, Preis**; für «Bestellen» dazu Masse und Gewicht. Website, Google und später Marktplätze lesen dort. Nirgends sonst wird etwas gepflegt.
2. **Der Kaufweg ist abgeleitet**, nie gewählt: Preis da, mindestens ein freies Stück, Gewicht bekannt, nicht sicherheitsrelevant heisst «Bestellen». Alles andere heisst «Anfragen».
3. **Eine Seite für jedes Produkt, und darin wird bezahlt.** «Bestellen» öffnet das Zahlfeld in derselben Spalte, das Bild bleibt stehen. Keine Kassenseite, kein Korb. Genau ein roter Knopf je Bildschirm.
4. **Drei Bilder für jedes Teil:** frei, mit Mass, eingebaut. Die Masslinien zeichnet das ERP aus den Zahlen am Artikel. So sieht der Kunde, ob es passt, bevor er anruft.
5. **Nur für einen Kunden** ist dieselbe Seite, sichtbar nur für diese Person oder Firma, nie im öffentlichen Bau der Website.
6. **Jedes gelieferte Gerät hat eine Seite.** Der Code auf dem Schild öffnet sie: anrufen, Teil finden, Anleitung.
7. **Die Teileliste ist der digitale Zwilling.** Danach wird gebaut, und danach findet der Kunde sein Teil: als Kachel, im Bild, in 3D.

**Mass des Ganzen:** 2 neue Tabellen (`article_sales`, `web_orders`), 4 Kundenseiten (Produkte, Produkt, Ihre Bestellung, Gerät), keine neue ERP-Seite. Wer mehr will, begründet es hier.

### Der wichtigste Punkt: Was passiert, wenn jemand bestellt?

**Grundregel: Was wir fordern, gibt ein Mensch frei. Was wir erhalten haben, bestätigt das System.**

Es gibt **zwei Wege**, nicht fünf. Der einzige Unterschied, der zählt: Kann der Kunde sofort bezahlen?

| Weg | Wofür | Ablauf | Handgriffe |
|---|---|---|---|
| **Sofort** | ab Lager, Preis und Gewicht da, nicht sicherheitsrelevant | Kunde bezahlt, der Auftrag entsteht von selbst, wir scannen und drücken «Versendet und Rechnung freigeben» | 3 statt 24 |
| **Mit Offerte** | Kran, Service, tragende Teile, schwer, Ausland, auf Rechnung, nicht an Lager | Anfrage mit Produkt, Menge und Gerät, Offerte, der Kunde nimmt mit einem Klick an, Auftrag, Lieferung, Rechnung | gebautes Teil 9 statt 22 |

**Wann entsteht der Auftrag? Wenn das Geld da ist.** So machen es Shopify und Stripe.

1. «Bestellen» prüft Ware, Preis und Bestand und notiert einen **Bestellzettel**. Kein Auftrag, kein Stück gegriffen.
2. Kommt das Geld, entstehen in einem Schritt Kunde, Auftrag, gegriffenes Stück, Zahlung und Quittung.
3. **Bezahltes Geld führt immer zu einem Auftrag**, auch wenn das Stück gerade weg ist (dann mit roter Aufgabe «Kunden anrufen»). Nur ein technischer Fehler rollt zurück und wird wiederholt: Stripe stellt erneut zu, der Takt holt alle 5 Minuten nach.
4. Wir scannen das Stück (ein falsches wird abgewiesen; ab hier ist kein Storno mehr möglich) und drücken **einen** Knopf. Er erledigt Lieferschein, Schluss, Rechnung mit «offen 0.00» und die E-Mail. Das Recht «Büro» erhalten alle mit Zugang zum ERP (Kapitel 6); wer es nicht hat, meldet nur den Versand.
5. Der Kunde sieht zwei Zustände, «Bestellt» und «Unterwegs» (Abholung: «Liegt bereit»), und erhält zwei E-Mails.

**Wenn etwas schiefgeht:**

| Was | Was geschieht |
|---|---|
| Kunde bricht ab | nichts bleibt zurück, der Zettel wird nach 30 Tagen geschwärzt |
| Preis ändert sich während des Zahlens | der Preis auf dem Zettel gilt 30 Minuten, danach fragt die Seite neu |
| Zwei kaufen das letzte Stück | der Erste erhält es, offene Zahlfelder schliessen; zahlt der Zweite im selben Moment, entsteht ein Auftrag ohne Stück und ein Anruf am selben Tag |
| Zahlung abgelehnt | nichts abgebucht, nichts bestellt, nochmals versuchen |
| TWINT bestätigt spät | der Kunde sieht «Wir warten auf TWINT», der Takt fragt nach |
| Kunde storniert vor dem Scan | Stück wird frei, ein Mensch drückt «CHF … erstatten» |
| Kunde will zurückgeben | keine Rückgabe; Ausnahme sind Mängel, falsches Teil und der gesetzliche Widerruf |
| **Falsches Teil geliefert** | Ersatz sofort, das Porto zahlen wir; gehört in die AGB |
| Alle in den Ferien | «Bestellen pausiert bis …», die Seite bietet «Anfragen» |
| Stripe oder Server aus | der Knopf wird «Anfragen» oder «Anrufen», das Telefon steht fest auf der Seite |

## 4 Die Stufen

Jede nützt für sich allein. Die nächste beginnt erst, wenn die vorige fertig ist. **Wir beginnen mit Stufe 1** (Inhaber, 25.12.2026).

| Stufe | Der Kunde kann | Der Inhaber bringt | Fertig, wenn | Stopp, wenn |
|---|---|---|---|---|
| **1 Zeigen** | Teil, Kran und Service finden, Preis sehen, mit einem Tipper anfragen | echte Fotos, Preise, «passt zu» | jemand ausser dem Inhaber stellt ein Teil in unter 10 Minuten online, und eine echte Anfrage wird ohne Abtippen zur Offerte | nach 3 Monaten unter 5 echte Anfragen: Kunden anrufen |
| **2 Kaufen** | in 2 bis 4 Tippern bezahlen, stornieren, zurückgeben | AGB geprüft, Lager gezählt, Bestand mit dem Treuhänder geklärt, TWINT bei Stripe schriftlich geklärt | Kauf, Storno und Rückgabe mit echtem Geld durchgespielt, bis zum Bankabgleich | Bestand stimmt zweimal im Monat nicht |
| **3 Schild** | Gerät scannen: anrufen, Teil anfragen, Anleitung lesen | Domain auf die GmbH und auf zehn Jahre verlängert, ein Musterschild | das montierte Schild öffnet bei Nässe und Staub das richtige Stück, ein Fremder sieht keinen Namen | Domain nicht gesichert: kein Metallschild hinaus |
| **4 Teile finden** | am eigenen Gerät das Teil sehen und anfragen oder kaufen | einen vollständig gepflegten Kran | drei Fremde finden je drei Teile in unter einer Minute | Liste stimmt am Gerät nicht: zuerst Daten, kein 3D |
| **5 Kanäle** | uns dort finden, wo er sucht, in Euro anfragen | Händler anrufen, Märkte wählen | ein Verkauf kam nachweisbar über den Kanal | ein Kanal kostet drei Monate mehr, als er bringt |

Geht vor Stufe 3 eine Maschine hinaus, braucht sie ihr Metallschild im Klartext und die Anleitung auf Papier; der Code kommt später als kleines Schild daneben.

**Stand Stufe 1 (25.12.2026).** Gebaut: der Konfigurator auf Heukrananlagen und Trommeltausch in allen Sprachen, mit Farbe bei der Trommel | die Kachel «Verkauf» am Artikel | Teile ganz aus dem ERP, mit Katalog, eigener Seite und Anfrage | «Offerte erstellen» an der Anfrage: Person, Titel und Position stehen schon da, bei einem Teil auch der Preis. Es fehlen Preise und Teile im ERP (Inhaber). **Fertig ist Stufe 1 erst**, wenn eine echte Anfrage so zur Offerte wurde und jemand ausser dem Inhaber ein Teil online stellte (Tabelle oben).

**Ausgeblendet am 27.12.2026 (U116).** Der Konfigurator steht auf keiner Seite; Heukrananlagen und Trommeltausch tragen wieder ihren grossen Kopf. Vorschlag für die neue Einbindung: Karte auf der Seite, Konfigurator auf eigener Seite, sichtbar erst mit Preisen im ERP (`docs/history/2026-12-27-seitenkopf-zurueck.md`). Der Inhaber entscheidet.

**Stand Stufe 2 (26.12.2026).** Gebaut und im Testlabor ganz durchgespielt: bestellen, bezahlen, versenden, abholen, stornieren, zurücknehmen (`docs/history/2026-12-26-produkte-stufe-2.md`). Der Schalter steht am Betreiber unter «Website», «Direkt bestellen», auf Aus. **Fertig ist Stufe 2 erst**, wenn Kauf, Storno und Erstattung mit echtem Geld bis zum Bankabgleich durchgespielt sind.

**Stand Stufe 3 bis 5 (26.12.2026).** Gebaut, obwohl noch kein Artikel dasteht (Wort des Inhabers): Code und vier Schilder am Stück | Geräteseite in vier Sprachen | Teile am eigenen Gerät mit Suche | 3D-Modell, vom Menschen freigegeben | Teile einzeln bei Google, Liste für Google Shopping | Euro-Preis | «Gehört» am Stück (`docs/history/2026-12-26-produkte-stufe-3-bis-5.md`). **Fertig im Sinn der Tabelle oben ist keine davon**, solange kein Schild montiert und kein Kran gepflegt ist.

**Vom Inhaber beantwortet (25.12.2026):** Der Fahrmischer wird überall besichtigt | die Trommel gibt es in Kundenfarbe | beim Kran bestimmen Kranschiene, Grösse und Funktionsumfang den Preis, eine Liste «nicht dabei» lässt sich nicht sauber ziehen | fehlende Bilder vorerst mit vorhandenen überbrücken | die Trommelgrenzen klären Fachleute.

**Trommelgrenzen, geprüft:** bis 7, 8 oder 9, 10 m³ und mehr, als Trommelgrösse gefragt und nicht als Ladung: Auf einem Vierachser sitzt oft eine 9er-Trommel, laden darf er gerechnet nur gut 7 m³. Die Achsen stehen als «meist» da, nicht als Regel.

**Noch offen beim Inhaber:** Bilder vom Heukran in einer alten Scheune und vom Greifer mit Silage oder Mist.

## 5 Alle Themen

**Dieser Abschnitt ist die Pflichtliste.** Ein Thema verschwindet hier nie, es wechselt nur den Stand:
`offen` | `Vorschlag` (gilt, bis der Inhaber widerspricht) | `Frage` (braucht ihn, mit Runde) | `entschieden` | `gebaut`.
P1 bis P8 sind die Papiere der Runde 1, N1 bis N6 die der Runde 2.

| Nr. | Thema | Unser Vorschlag in einem Satz | Stand | Quelle |
|---|---|---|---|---|
| **A** | **Website** | | | |
| A1 | Seite «Produkte» | alle Produkte, Suche nach Name, Nummer, Gerät; Menüpunkt erst ab acht fertigen Produkten | Vorschlag | P2 |
| A2 | Produkte in jeder Rubrik | dieselbe Karte, dieselbe Quelle | Vorschlag | P2 |
| A3 | Produktseite | links das Bild (frei, Masse, eingebaut), rechts Satz, «passt zu», Preis, Anfrage. Alles aus dem ERP, ohne Auslieferung; Versand kommt mit Stufe 2 | gebaut | Inhaber |
| A4 | Wie wenig Klicks | Apple oder Google Pay 2 Tipper ohne Feld; TWINT ohne Konto 4 Tipper und 3 Felder; bezahlt wird in derselben Spalte | gebaut | N3 |
| A5 | Korb | keiner; höchstens **ein** passendes Teil zum Ankreuzen | Vorschlag | N3, N6 |
| A6 | Rot | Rot ist der nächste Schritt dieser Seite, genau einmal je Bildschirm; der Knopf im Kopf wird dort weiss | Vorschlag | N6 |
| A7 | Suchmaschinen | die Adresse `/produkte/<name>-<nummer>` steht, die Nummer wechselt nie. Jedes Teil ist ein eigener Treffer | gebaut | P2, P5 |
| A8 | Sprachen | jede gebaute Sprache, wie heute auf der Website | entschieden | Inhaber |
| A9 | Vorbilder | **Tesla ist das Leitbild für Produkte mit Wahl:** das Bild steht, man scrollt durch die Fragen, das Bild folgt jeder Wahl. Dazu Apple. Immer gepaart mit unserer heutigen Website, nichts neu erfinden | entschieden | Inhaber |
| **B** | **Bilder und Inhalt** | | | |
| B1 | Fotos aufbereiten | freistellen, immer derselbe Grund; das Teil bleibt echt. Drei feste Bilder: frei, mit Mass, eingebaut | Vorschlag | N4 |
| B2 | Auffälliger Look | «Glut und Frost» laut auf Startseite und in der Werbung; im Katalog ein leiser warmer Schein hinter jedem Teil | entschieden | Inhaber |
| B3 | KI-Bilder (Gemini) | der Inhaber macht die KI-Bilder selbst oder zusammen mit Claude | entschieden | Inhaber |
| B4 | Teile ohne Foto | Bild aus dem 3D-Modell | entschieden | Inhaber |
| B5 | Video | zuerst ein Film von 15 Sekunden für die Bühne, danach «So wird es montiert» | Vorschlag | N6 |
| B6 | 3D auf der Website | eigener Betrachter aus der STEP-Datei am Artikel; nie aus Onshape, die Anbindung fällt demnächst weg | gebaut | Inhaber |
| B8 | Übersetzungen | die KI schlägt vor, der Mensch übernimmt; ändert sich der deutsche Text, zeigt die Website bis dahin Deutsch | gebaut | Claude |
| B9 | Farbe der Trommel | als Frage im Konfigurator, das Bild färbt sich mit | gebaut | Inhaber |
| B7 | Texte | ein Satz bis 120 Zeichen: Was tut es für den Kunden? Fertige Sätze in N4 | Vorschlag | N4 |
| **C** | **Preis** | | | |
| C1 | Preis am Artikel | ein Feld netto, brutto eintippen ist erlaubt; eingefroren an Offerte und Bestellung | Vorschlag | P5, P7 |
| C2 | Eigener Preis für Kunden, Rabatte | erst mit dem ersten solchen Kunden; bis dahin per Offerte | Vorschlag | N6 |
| C3 | Aktion mit durchgestrichenem Preis | erst nach 30 Tagen zum alten Preis, sonst unlauter | Vorschlag | P4, P5 |
| C4 | Währung | CHF zuerst, Euro von Hand beim ersten Teil für DE oder AT | gebaut | P5 |
| C5 | Kaufkraft je Markt | **nein:** rechtlich heikel und schlecht fürs Vertrauen; je Währung ein bewusst gesetzter Preis | Vorschlag | P5 |
| C6 | Richtpreis für Krane | eine Spanne, öffentlich. Die Beträge nennt der Inhaber; bis dahin steht kein Betrag auf der Website | entschieden | Inhaber |
| C7 | Kaufen, mieten, Abo | Kaufen zuerst; Miete und Abo auf der Website beim zweiten gleichen Fall im ERP | angenommen: später | P5 |
| C8 | Wer setzt Preise | alle mit Zugang zum ERP, wie L9; das ERP warnt ab 30 % Abweichung | Vorschlag | P5 |
| C9 | Rabatt am Telefon | jeder mit ERP-Zugang, als eigene Position mit Minus auf dem Papier | **entschieden** (Runde 8, A) | P7 |
| **D** | **Verfügbarkeit** | | | |
| D1 | Ab Lager | ja oder nein, abgeleitet aus freien Stücken; direkt kaufbar ab zwei freien, höchstens acht je Bestellung | gebaut | P1 |
| D2 | Lieferzeit | vor dem Kauf «Versandbereit in 2 Arbeitstagen», danach ein fester Tag «spätestens am …»; nie ein Ankunftstag | gebaut | N6 |
| D3 | Nicht an Lager, auf Anfrage | wird eine Anfrage, kein Kauf | Vorschlag | P7 |
| D4 | Lager stimmt | nur wenn jeder scannt; einmal im Jahr alles zählen, direkt kaufbar ab zwei freien Stücken | **entschieden** (Runde 8, A) | P7 |
| **E** | **Bestellung und Geld** | | | |
| E1 | Reihenfolge Geld und Auftrag | zuerst Geld, dann Auftrag (Kapitel 3) | gebaut | N2 |
| E2 | Ablauf je Produkt | zwei Wege, abgeleitet; eine Vorlage «Verkauf ab Lager» ohne Schritte | gebaut | N2 |
| E3 | Vorauszahlung, Teilzahlung | gibt es im ERP bereits: Anzahlung in Prozent, Rest nach Lieferung | Vorschlag | P1 |
| E4 | Kauf auf Rechnung | online zum Start nicht; über Anfrage und Offerte, 30 Tage. Online erst, wenn dieselbe Firma zum dritten Mal bestellt | Vorschlag | N6 |
| E5 | Stornieren | der Kunde selbst bis zum Scan, danach nicht mehr. Kulanz im Ablauf, kein Recht in den AGB | gebaut | N2, N6 |
| E6 | Rückgabe | **eine Regel für jeden Direktkauf: keine Rückgabe.** Das geht, weil direkt nur bezahlt, wer keinen gesetzlichen Widerruf hat (F1). Mängel und falsches Teil sind keine Rückgabe und bleiben. Der Widerruf an einer Offerte (AGB 12.3, 12.4) ist Gesetz und bleibt, wie er gebaut ist | gebaut | Inhaber, R4 |
| E7 | Versand | abgeleitet: Paket bis 30 kg und 100 × 60 × 60 cm, Sperrgut bis 200 cm, sonst abholen; zwei Versandpreise am Betreiber | gebaut | N6 |
| E12 | Besichtigung gratis? | ja, in der ganzen Schweiz | entschieden | Inhaber |
| E15 | Besichtigung Fahrmischer | überall; kostet die Anfahrt etwas, sagen wir es vorher | entschieden | Inhaber |
| E13 | Porto bei falschem Teil | wir, hin und zurück | entschieden | Inhaber |
| E14 | Weitergeben, Referenz, Baustelle | «Link weitergeben» trägt Teil, Menge und Gerät; Referenz und andere Adresse freiwillig | Vorschlag | N5, N6 |
| E16 | Anfrage wird Offerte | ein Knopf an der Anfrage öffnet den Entwurf; ein Richtpreis wird nie zum Preis, das Feld bleibt leer | gebaut | Inhaber |
| E17 | Service auf der Website | vorerst keine Sonderlösung: die normale Anfrage genügt | entschieden | Inhaber |
| E8 | Spedition | per Offerte; ihre Rechnung wird Ausgabe auf dem Auftrag | Vorschlag | P1 |
| E9 | Grenze je Bestellung | **kein Höchstbetrag.** Jede Karte wird bei der Bank bestätigt (3-D Secure, eine Einstellung). Keine Prüfung und kein Anruf vor dem Versand | entschieden | Inhaber, R4 |
| E10 | Stripe, TWINT, Gebühren | TWINT muss Stripe bewilligen, geht nur für Private in CH, höchstens CHF 5'000; Betriebe zahlen mit Karte. Auszahlung einmal bis zum Bankabgleich durchspielen | offen | P7 |
| E11 | «Ihre Bestellung» | eigene Seite `/bestellung` ohne Konto: Stand, Papiere, Sendungsnummer, Storno | gebaut | P1, P2 |
| **F** | **Recht** | | | |
| F1 | Märkte | Anfragen kann jeder. Direkt bezahlen: Betriebe und Private mit Wohnsitz in der Schweiz, geliefert nach CH oder LI oder abgeholt. Alle anderen erhalten auf derselben Seite eine Offerte. Kein Paket nach DE, bevor die Verpackung dort angemeldet ist | gebaut | R4, Folge von E6 |
| F2 | AGB | Vorlage vom 26.12.2026 sagt «keine Rückgabe» (Ziff. 10 und 12.1). Ziff. 17 «Bestellung auf der Website» liegt als Entwurf bereit und gilt erst mit Stufe 2, vorher liest sie ein Anwalt | entschieden | Inhaber, R4 |
| F3 | Tragende und sicherheitsrelevante Teile | nur auf Anfrage, auch vom gescannten Gerät aus; das entscheidet das Feld «Sicherheitsrelevant» | Vorschlag | N6 |
| F4 | Haftung, Versicherung | Betriebshaftpflicht ab 1.1.2027, bleibt so. Kundenfahrzeug in Arbeit: der Inhaber klärt eine Lösung über die U-Nummer | entschieden, Inhaber | R4 |
| F5 | Anleitung im Netz | mindestens zehn Jahre erreichbar (neue EU-Regeln ab 20.1.2027) | gebaut | P4 |
| **G** | **Dokumente und Garantie** | | | |
| G1 | Anleitung, Nachweise, Zertifikate | am Artikel oder am Stück abgelegt, wie heute | Vorschlag | P4 |
| G2 | Seriennummer für den Kunden | die Nummer des Stücks, auf Lieferschein, Schild und im Konto | gebaut | P1, P3 |
| G3 | Garantie | wie AGB: 12 Monate für Betriebe, 2 Jahre für Private | Vorschlag | N4 |
| **H** | **Ersatzteile und Schild** | | | |
| H1 | Adresse am Schild | `id.inexxio.com/<Nummer>/<sechs Zeichen>`, offen und für immer (Kapitel 4, U113) | gebaut | N1 |
| H2 | Wer sieht was | Jeder: Typ, Anleitung, Erklärung, Teile. Besitzer: dazu Prüfungen, Geschichte, Schema. Techniker wie der Besitzer, ohne Preise | gebaut für jeden, Besitzer offen | N1 |
| H3 | Schild an Bauteilen | ja, an Motor und Greifer; führt direkt zum Teil | gebaut | P3 |
| H4 | Bestehende Krane | bei jedem Servicebesuch Schild und Fotos | angenommen | P3 |
| H5 | Wie fein | das kleinste verkaufte Teil, daneben immer die ganze Baugruppe. Eine Schraube nennt ihre Norm und führt zum Rollenträger | angenommen | P3 |
| H6 | Teil finden | Suche und sechs häufige Teile als Bilder zuerst, 3D nur auf Tippen | gebaut | N3 |
| H10 | Nach dem Scan | «Zuerst sichern», dann anrufen (rot), Teil finden, Anleitung; grosse Flächen für Handschuhe | gebaut | N3, N6 |
| H11 | Domain sichern | GmbH als Halterin, zehn Jahre, zwei Personen mit Zugang, Kontaktadresse ausserhalb von `inexxio.com` | offen | N1, N6 |
| H12 | Woher die Teileliste kommt | aus dem, was beim jeweiligen Artikel und Stück im ERP verbaut wird, **nie aus Onshape** | gebaut | Inhaber |
| H7 | Teil getauscht | ein Scan am neuen Teil, dann stimmt der Zwilling | Vorschlag | P3 |
| H8 | Zukaufteile | Überall unter INEXXIO, auch bei Google. Wer seinen Namen anbringt, haftet wie der Hersteller: tragende und elektrische Teile erst mit seinen Unterlagen, ein fremdes Typenschild bleibt dran | entschieden (U115); der zweite Satz ist ein Vorschlag | – |
| H9 | Zehn Jahre Ersatzteile versprechen | erst, wenn die Lieferanten es tragen | angenommen: nicht versprechen | P3, P7 |
| **I** | **Leben eines Produkts** | | | |
| I1 | Kleine Änderung innen | neue Fassung des Artikels, für den Kunden unsichtbar | Vorschlag | P1 |
| I2 | Ersetzt | Nachfolger eintragen; «passt in alte Geräte?» beantwortet ein Mensch, sonst Anfrage | Vorschlag | P3, P7 |
| I3 | Aus dem Sortiment | Seite bleibt, Knopf weg, Hinweis auf Nachfolger; Ersatzteile bleiben | Vorschlag | P2 |
| I4 | Nachfolger übernimmt Verkaufsangaben | als Entwurf, ein Klick | Vorschlag | P6 |
| I5 | Occasionen | Preis und Foto am Stück, immer Anfrage | offen | P7 |
| **K** | **Kanäle und Kunden** | | | |
| K1 | Google Shopping | dieselben Daten, sobald der Direktkauf läuft | gebaut | P5 |
| K2 | Amazon, agropool, landwirt.com | eine Ausgabe der gleichen Daten; erst bei echter Nachfrage. Zuerst Händler anrufen | angenommen: nicht bauen | P5 |
| K3 | Händler | offen, wer Garantie gibt und wer als Besitzer erscheint | Frage 7 | P7 |
| K4 | «Für Sie zugeschnitten» im Konto | seine Geräte, passende Teile, Produkte nur für ihn | Vorschlag | P2, P5 |
| K5 | Kunden ohne E-Mail | das ERP kann es schon: Person ohne E-Mail anlegen (Telefon oder Anschrift genügt), Auftrag wie sonst, Rechnung als PDF drucken. Nichts zu bauen | geklärt | Code |
| **L** | **Betrieb** | | | |
| L1 | Wer antwortet, packt, pflegt | alle mit Zugang zum ERP; Aufgaben hängen an «Lager» und «Büro», nicht an einem Namen | entschieden | Inhaber |
| L2 | Not-Aus und Ferien | «Bestellen pausiert bis …», die Seite bietet dann «Anfragen» | Vorschlag | N6 |
| L3 | Welche Gesellschaft verkauft | INEXXIO GmbH; in der Produktion gibt es nur diese eine eigene | geklärt | ERP |
| L4 | Teile, die schon im Regal liegen | gehören weiter dem Verkäufer des Betriebs; **keine Sonderlogik**, Ablauf in Runde 8 | **entschieden** (Runde 8) | P7 |
| L5 | Handelsware | Bilder nur mit Erlaubnis; steigt der Einkaufspreis, kommt eine Aufgabe | offen | P7 |
| L6 | Tippfehler im Preis | Warnung, wenn er stark abweicht | Vorschlag | P7 |
| L7 | Paket verloren oder beschädigt | wir ersetzen, für alle, keine Police für Pakete. Die Haftung der Post muss den Warenwert decken: bis CHF 500 ohne Zusatz, bis 1'500 «Signature», bis 5'000 «Assurance». Krane und Paletten: je Fahrt versichert, Kosten in der Offerte | entschieden | R4 |
| L9 | Wer erstattet und Rechnungen freigibt | alle mit Zugang zum ERP: jede Person erhält «Büro»; an der Regel im Code ändert sich nichts | entschieden | Inhaber |
| L10 | Falsches Teil geliefert | Ersatz sofort, Porto und Rückweg zahlen wir; der Scan weist ein falsches Teil vorher ab | Vorschlag | N6 |
| L8 | Nur in der Produktion pflegen | Artikel in der Testumgebung sind Testdaten | Vorschlag | P7 |

## 6 Die Runden

**So gehen wir vor.** Je Runde höchstens fünf Fragen, jede mit Varianten und Empfehlung. Eine offene Runde wird bei jedem Gespräch über Produkte zuerst genannt.

### Runde 3: beantwortet am 25.12.2026

Krane und Trommel zuerst | die Spanne nennt der Inhaber | KI-Bilder macht er selbst oder mit Claude | sonst Bild aus dem 3D-Modell | alle Sprachen. Stufe 1 ist freigegeben. Die nächste Runde mit Fragen ist Runde 4, vor Stufe 2.

### Runde 4: beantwortet am 26.12.2026

Der Inhaber will möglichst nichts eingrenzen und keine Rückgabe; Märkte und Paketschaden gab er an die Fachleute. Drei Fachleute und ein Gegner
(`docs/history/2026-12-26-produkte-runde-4.md`) haben entschieden, was in der Tabelle in Kapitel 5 steht. Danach wollte der Inhaber **eine Regel für alles** und gab die Wahl an Claude: keine Rückgabe.
Alle Märkte direkt (C) gingen nur mit 14 Tagen Rückgabe für alle; darum bleibt F1 bei der Empfehlung.

### Runde 8: entschieden am 26.12.2026

Inhaber: überall A, ausser L4. Dort traf keine Variante zu (siehe unter der Tabelle).

| Nr. | Frage | A (Empfehlung) | B | C |
|---|---|---|---|---|
| C9 | Rabatt am Telefon | jeder mit Zugang, als eigene Position mit Minus auf dem Papier; nichts zu bauen | bis 10 %, darüber der Admin | nie |
| D4 | Zählen, damit «ab Lager» stimmt | einmal im Jahr alles (zum Abschluss ohnehin nötig); direkt kaufbar erst ab zwei freien Stücken | dazu jeden Monat die Teile der Website | nie zählen |
| L4 | Teile, die schon im Regal liegen: woher? | mit dem Betrieb gekauft: Liste mit Anzahl und Wert, gebucht über den Beleg der Übernahme | geschenkt oder alt: «gefunden», ohne Wert | es gibt keine, alles wird neu gekauft |

**L4, der Entscheid.** Das Ersatzteillager gehört nicht uns, sondern weiter dem Verkäufer des Betriebs. Bei Reparatur und
Teileverkauf erhält er die Hälfte des verrechneten Verkaufspreises, bei neuen Anlagen einen Preis je Auftrag. Der Inhaber will
dafür **keine Sonderlogik**; geprüft von Treuhand, ERP und Betrieb: es geht mit dem, was da ist.

1. Ein Teil, das auf die Website soll, kommt als Eingang «Vom Lieferanten» (seine Firma), **ohne Belegzeile**, ins ERP. Es ist frei,
   kaufbar, versendbar und verbaubar. Nicht «Vom Kunden» (dann nie frei), nicht «Gefunden» (dann fehlt die Firma).
2. Eigene Einkäufe immer mit Belegzeile und in ein eigenes Fach. Beim Versenden und Einbauen immer scannen.
3. Er stellt monatlich eine normale Rechnung, Kostenart «Material und Waren», an der Gesellschaft; die Pauschale einer Anlage am Auftrag.
4. Was per 31.12. verkauft, aber nicht abgerechnet ist, ist unsere Schuld und wird abgegrenzt.

Beim Eingang dazu **«Gehört»** wählen (seit 26.12.2026): dann steht das Teil im Inventar unter «Eigentum anderer», mit Namen und ohne Wert. Dasselbe gilt für Maschinen. Wechselt der Besitzer später, am Stück «Seit» angeben: das Inventar nennt den Besitzer vom 31.12.

Bekannte Grenzen: Die Auftragsrechnung zeigt sie als Lücke «ohne Preis»; eine Liste «verkaufte Stücke dieses Lieferanten im
Monat» gibt es nicht (die Daten sind da). Sie steht im Backlog.

**Die Regel für die Hälfte** (Inhaber überliess sie den Fachleuten, 26.12.2026): die Hälfte des **dem Kunden verrechneten Teilepreises ohne
MWST**, nach Rabatt, ohne Versand und Arbeit, ohne Abzug von Kartengebühren. Ist der Verkäufer MWST-pflichtig, kommt seine MWST dazu (für uns
Vorsteuer). Nur so teilt sich der Erlös in jedem Fall gleich. Beispiel CHF 480 inkl. MWST: netto 444.03, je Seite 222.02. Eine Grenze für
Rabatte gibt es bewusst nicht (C9: jeder mit Zugang), der Rabatt trifft beide gleich.
**Vom Inhaber entschieden:** Formrohre und Metallwaren gehören dazu | bei Rückgabe und Garantie kommt die Hälfte zurück, abgezogen in der
nächsten Abrechnung | es gilt, solange wir von ihm Teile beziehen.
**Noch offen:** das Einverständnis des Verkäufers, schriftlich | ob er 2027 MWST-pflichtig ist | ob unsere Sachversicherung fremde Ware deckt und
die Summe reicht (die Offerte nennt «Bewegliche Sachen», sagt aber nichts zu fremdem Eigentum).

### Die weiteren Runden

| Runde | Thema | Vor | Themen |
|---|---|---|---|
| 5 | Schild und Gerät | erstes Schild | H3, H4 |
| 6 | Ersatzteile | erster gepflegter Kran | H5, H9 |
| 7 | Kanäle und Märkte | Merchant Center | C4, C7, K1, K2, K3 |
| 8 | Alltag | Stufe 2 | C9, D4, L4 (entschieden, siehe oben) |

Was `offen` ist (E10, H11, I5, L5), klärt Claude vor und bringt es als Frage in die passende Runde.

**Angenommen, damit gebaut werden konnte (26.12.2026).** Der Inhaber kann jede Zeile umwerfen, nichts davon ist teuer zu ändern:
Schild auch an Motor, Getriebe und Steuerung (H3) | bestehende Krane erhalten bei jedem Service ein Schild «Betreut durch uns» (H4) | gezeigt wird
das kleinste Teil, das wir verkaufen (H5) | kein Versprechen «zehn Jahre Ersatzteile» (H9) | Euro von Hand je Teil, keine Umschaltung nach Land (C4) |
Miete und Abo später (C7) | Google Shopping ja, Marktplätze nein (K1, K2).

### Entschieden

| Datum | Frage | Wahl | Von wem |
|---|---|---|---|
| 25.12.2026 | Womit beginnen? | die fünf Stufen, zuerst Stufe 1 | Inhaber |
| 25.12.2026 | Wer betreut es? (L1) | alle, die Zugang zum ERP haben | Inhaber |
| 25.12.2026 | Rückgabe (E6) | 14 Tage, unbenutzte Lagerware, für alle (**am 26.12.2026 ersetzt**) | Inhaber |
| 25.12.2026 | Wann entsteht der Auftrag? (E1) | wenn das Geld da ist | den Fachleuten übertragen, N2 |
| 25.12.2026 | Was steht auf dem Schild? (H1) | Nummer und sechs offene Zeichen auf eigener Adresse, alles Wichtige im Klartext | den Fachleuten übertragen, N1 |
| 25.12.2026 | «Glut und Frost» (B2) | Bühne laut, Katalog mit warmem Schein | Inhaber |
| 25.12.2026 | Kranpreis (C6) | gleich eine Spanne (Empfehlung war: zuerst eine Anlage mit Preis) | Inhaber |
| 25.12.2026 | Besichtigung (E12) | gratis in der ganzen Schweiz (Empfehlung war: bis zu einer Fahrzeit) | Inhaber |
| 25.12.2026 | Geld zurückgeben, Rechnungen freigeben (L9) | alle mit Zugang zum ERP (Empfehlung war: nur «Büro», mindestens zwei) | Inhaber |
| 25.12.2026 | Porto der Rückgabe (E13) | der Kunde; bei unserem Fehler wir (der erste Teil entfällt mit E6) | Inhaber |
| 25.12.2026 | Womit zuerst? | Krane und Trommel, nicht die Kleinteile | Inhaber |
| 25.12.2026 | Vorbild (A9) | Tesla in den Grundzügen, gepaart mit unserer Website | Inhaber |
| 25.12.2026 | Teileliste (H12) | aus dem Verbauten im ERP, nie aus Onshape | Inhaber |
| 25.12.2026 | Stufe 1 | bauen | Inhaber |
| 25.12.2026 | Inhalt der Website (A3) | im ERP gepflegt, nicht im Code | Inhaber |
| 25.12.2026 | Trommelgrenzen | Fachleute bestimmen sie | Inhaber |
| 25.12.2026 | Farbe der Trommel (B9), Besichtigung (E15), Platzhalterbilder | ja, überall, ja | Inhaber |
| 25.12.2026 | Anfrage wird Offerte (E16) | ja, jetzt | Inhaber |
| 25.12.2026 | Service (E17) | keine Sonderlösung im Moment | Inhaber |
| 26.12.2026 | Rückgabe (E6), Märkte (F1) | keine Rückgabe, eine Regel für jeden Direktkauf; darum direkt nur Betriebe und Private mit Wohnsitz in der Schweiz | Inhaber, die Wahl an Claude übertragen |
| 26.12.2026 | Höchstbetrag (E9) | keiner, auch kein Anruf vor dem Versand (Empfehlung war: ab CHF 2'000 anrufen) | Inhaber |
| 26.12.2026 | Stufe 2 | bauen: vier Grundlagen, dann der Direktkauf | Inhaber |
| 26.12.2026 | Paketschaden (L7) | wir ersetzen, keine Police für Pakete | den Fachleuten übertragen, R4 |
| 26.12.2026 | Adresse am Schild (H1) | `id.inexxio.com`, wie es die meisten Hersteller machen | Inhaber, nach einer Fachrunde |

Alle stehen auch in `docs/aenderungsakte.md` (U99 bis U103, U105 bis U115).

**Folge von L9.** «Büro» gilt im ganzen ERP, nicht nur für Produkte: Wer es hat, stellt auch Offerten, Mahnungen und Gutschriften und erfasst Zahlungen (`domain/policy`, `money.issue` und `money.payment`). Das hebt G9 vom 22.12.2026 in der Wirkung auf. Eingestellt wird es je Person, ohne Code, vor Stufe 2. Was schützt: Eine Kartenerstattung geht nur auf dieselbe Zahlung zurück, höchstens bis zu ihrem Rest, und alles steht mit Namen im Log.

## 7 Was der Inhaber jetzt schon tun kann

**Damit der Direktkauf eingeschaltet werden kann:** ein Teil mit Bild, Preis, Gewicht und Massen und mindestens zwei gezählten Stücken | Ziff. 17 der AGB vom Anwalt gelesen | bei Stripe die Ereignisse `refund.updated` und `refund.failed` am Endpunkt einschalten (`docs/stripe-setup.md`) und TWINT klären | die zwei Versandpreise | ein Testkauf mit echtem Geld. Vor dem 1.1.2027 verkauft die Website nichts direkt, weil unsere Rechnungen dann noch keine MWST tragen.

**Vor dem ersten Schild:** Domain verlängern (Punkt 1), die Überwachung der Adresse einschalten (`infra/README.md`, 2b), ein Musterschild gravieren und draussen scannen. **Vor Google Shopping:** Direktkauf eingeschaltet, Merchant Center eröffnet.

1. **Domain sichern:** `inexxio.com` läuft am 3.5.2029 ab. GmbH als Halterin prüfen, auf zehn Jahre verlängern, zwei Personen mit Zugang.
2. Teile bestimmen, die oft verlangt werden und nichts tragen. Zählen, Preis setzen.
3. Fotos: draussen im Schatten, drei Schritte weg und zweifach herangeholt, auf Höhe des Teils, abgewischt, rundum Luft. Je Teil drei: frei, von vorn mit ganzem Umriss, eingebaut.
4. Google-Unternehmensprofil einrichten. Bei Stripe schriftlich klären, ob TWINT für Verkäufe an Firmen erlaubt ist.
5. Mit dem Treuhänder klären, wie der erste gezählte Bestand gebucht wird. **Vorher keine Eingänge erfassen.**
6. Die AGB vom 26.12.2026 im ERP übernehmen, sobald sie dort angeboten werden.

## 8 Was heute im Code fehlt

| Was | Wo | Grösse |
|---|---|---|
| Teile im 3D-Bild antippen | braucht einen vollständig gepflegten Kran und saubere Modelle | mittel |
| Ansicht des Besitzers (Prüfungen, Geschichte) | Geräteseite mit Anmeldung | mittel |

Neue Migrationen beginnen bei 296 (Stand 26.12.2026).
Kleine offene Befunde: `docs/backlog.md` «Produkte: Befunde».

## 9 Was sich gegenüber «Sortiment» ändert

Es bleiben: ERP als einzige Quelle, «Produkte» statt «Shop», jede Sprache, kein Konto nötig, dieselbe Regel für Firmen und Private, keine Reservation, zuerst Geld und dann Auftrag.
Es ändern sich, sobald der Inhaber zustimmt: Nachfolger nie von selbst (E8) | Verkaufsangaben am Nachfolger als Entwurf (E10) | Markt gleich Währung, engere Liste zum Start (E17) | Adresse am Schild mit sechs Zeichen (E32).

## 10 Was wir nicht sicher wissen

- Ob mehr Besucher kommen, nur weil Preise dastehen. Darum die Abbruchregel.
- Ob Stripe eine offene TWINT-Zahlung sicher abbricht. Unser Weg braucht die Antwort nicht.
- Recht: Die Papiere stützen sich auf gelesene Quellen, nicht auf einen Anwalt.
- Ob die 3D-Modelle (STEP) sauber genug sind, um Teile einzeln anzutippen. Zuerst an einem Vorzeigekran prüfen.
- Ob das Zahlfeld in der Spalte (`ui_mode="form"`) auf allen Handys sauber läuft. Rückfall: dasselbe Feld eingebettet, an derselben Stelle.
- Ob Stripe TWINT für Firmenkunden bewilligt. Fällt es weg, bleibt der Weg gleich, mit Karte und Geldbörsen.
- Von IEC 61406 lagen nur die freien Auszüge vor, nicht die ganze Norm.
- Ob «Produkte» im Menü bei Breiten um 1400 px Platz hat: Im Muster wird die Kopfleiste dort eng.
- Preise, Masse und Lieferzeiten im Artefakt sind Beispiele. Der Kran dort ist ein vereinfachtes Modell, kein echtes CAD.

## 11 Wie diese Akte lebt

1. Claude führt sie nach: nach jedem Entscheid und jeder gebauten Stufe, im selben Zug wie das Artefakt.
2. Kommt ein neues Thema, erhält es eine Zeile in Kapitel 5. Gelöscht wird keine.
3. Was gebaut ist, wandert nach `docs/stand/<modul>.md`; hier steht dann nur noch `gebaut`.
4. Wird die Akte länger als heute, wird gekürzt. Berichte und Messungen gehören nach `docs/history/`.
5. Widerspricht sie dem Code, gilt der Code, und sie wird korrigiert.
