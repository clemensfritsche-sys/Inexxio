# 6 | Entscheide: Widersprüche auflösen, streichen, Stufen neu fassen
Gegner und Vereinfacher, 25.12.2026. Papiere 1 bis 5 und die Akte gelesen, Behauptungen stichprobenweise am Code von `165f3605` geprüft. P1 bis P5 = Papiere dieser Runde.
## 1 Urteil in fünf Sätzen
1. Das Konzept trägt, aber die Papiere zusammen sind wieder zu gross: Projekte dieser Art scheitern nicht an der Kasse, sondern weil vor dem ersten verkauften Teil zu viel gebaut wird.
2. Es genügen **2 neue Tabellen und 4 Seiten**; alles andere gibt es schon oder es kommt erst, wenn es jemand verlangt.
3. Die grösste Streichung: **Kauf auf Rechnung online fällt zum Start weg.** «Anfragen», Offerte per Link annehmen, Rechnung 30 Tage: Das kann das ERP heute.
4. Drei Dinge fehlten allen: Was geschieht bei einem **falsch gelieferten** Teil, was fällt mit der **Domain** alles aus, und dass «alle betreuen» nicht «alle geben Geld zurück» heissen muss.
5. Der Engpass bleibt ausserhalb der Software: 0 Artikel im ERP, 2 echte Anfragen in 33 Tagen. Ohne echte Fotos, Preise und gezählte Teile nützt keine Zeile Code.
## 2 Die Widersprüche a bis j
| | Entscheid | Grund |
|---|---|---|
| **a Kran** | **Drei Fragen:** Breite, was greifen, Neubau oder bestehend. Je mit «Weiss ich nicht», das die Spanne breit lässt | «Heukran = Funk statt Kabine» ist entschieden (`WEBSITE_PLAN.md`, 125). Der Mensch mit dem Sender steht fest im Bild |
| **b Laufrolle, Rollenträger** | Das Feld **«Sicherheitsrelevant»** entscheidet: Ja heisst immer «Anfragen», nie «Bestellen». Keine Ausnahme am gescannten Gerät | Am Code geprüft: Pflichtwahl vor der Freigabe, also nie leer; wer «Ja» später abwählt, braucht die zweite Person (`domain/article.needs_second`). Lücke: Ein falsches «Nein» in der **ersten** Fassung prüft niemand, darum steht die Antwort beim Verkauf nochmals gross da. Der Scan löst die **Passung**, nicht den **Einbau** und die Haftung. Dafür ist die Anfrage vom Gerät fertig ausgefüllt (Gerät, Teil, Menge): ein Tipper, Kontakt, dann Offerte mit «Zahlungspflichtig annehmen». Folge, die man kennen muss: Ein solches Teil, einzeln verfolgt, braucht beim Eingang ein Zeugnis (`pieces.trace_needs`) |
| **c Geräteseite** | Oben ein Satz: «Zuerst sichern: ausser Betrieb nehmen, Bereich absperren. Jemand verletzt: 144.» Dann **1 rot «Steht still? Anrufen» \| 2 weiss «Teil finden» \| 3 weiss «Anleitung»**, je 64 px. Darunter als Zeile (56 px): «Nicht dringend? Foto und Nachricht schicken» | Stillstand ist ein Anruf, kein Formular. «Störung melden» als zweiter grosser Knopf würde den Mechaniker raten lassen, welcher schneller ist. «Anleitung» steht gross, weil das Schild sie neben dem Code nennt. «Anrufen» wählt direkt |
| **d Weiterleiten, Referenz** | **Eine leise Zeile** unter dem roten Knopf: «Link weitergeben \| Fragen? 052 378 22 47». Der Link trägt Teil, Menge und Gerät. Die Referenz ist **kein Feld von uns**, sondern ein freiwilliges Feld im Zahlfeld (`custom_fields`, höchstens 3, nachgelesen [1]), 60 Zeichen wie `reference` im ERP | Wer braucht und wer bezahlt sind oft zwei Menschen. Das Handy teilt selbst, wir bauen nur den Link |
| **e Lagerzusage** | **Vor dem Kauf:** «Ab Lager. Versandbereit in 2 Arbeitstagen.» **Nach dem Kauf:** ein Tag, «Geht spätestens am Dienstag, 5. Januar hinaus», gerechnet mit unseren Feiertagen, gespeichert als Termin des Auftrags | Die Produktseite ist fest gebaut, ein Datum darauf veraltet. Der Kunde will nach dem Bezahlen einen Tag, und das ERP will einen Termin. Nie ein Ankunftstag |
| **f Knopf** | Unser Knopf heisst **«Bestellen»** und öffnet nur das Zahlfeld. Der Knopf darin heisst **«Bezahlen»** (`submit_type` kennt keinen eigenen Text [1]). Direkt daneben über `custom_text`: «Mit dem Bezahlen bestellen Sie verbindlich. Es gelten unsere AGB.» | **Für die Schweiz reicht es nach den gelesenen Quellen:** SECO verlangt, dass klar ist, welcher Klick bestellt, dass man Fehler korrigieren kann und sofort eine Bestätigung kommt [2]. Den Wortlaut empfiehlt der Bund nur, in der EU ist er Pflicht [3]. «Bestellen» allein nennt er ungeeignet für den Abschluss; bei uns schliesst er nichts ab. Eine Juristin oder ein Jurist bestätigt es zusammen mit den AGB. Private in der EU: nicht online |
| **g «Versendet»** | **Ein Knopf, zwei Beschriftungen.** Mit «Büro»: «Versendet und Rechnung freigeben», darüber der Betrag («540.50, offen 0.00»). Ohne «Büro»: «Versendet», die Rechnung wird eine Aufgabe | Die Regel bleibt ganz: Ein Mensch mit dem Recht gibt frei und sieht, was. Tor `money.issue` bleibt unverändert. Nur bei bereits bezahlten Bestellungen; fordert die Rechnung Geld, bleibt sie ein eigener Klick |
| **h Bestand** | **Verkauft wird ab 1 freien Stück**, solange die Menge reicht. Regel «ab 2» fällt weg | Wir haben von vielen Teilen eines oder zwei: «ab 2» würde den Kauf dort abschalten. Bei 2 Anfragen im Monat treffen sich zwei Käufer in 30 Minuten praktisch nie. Bezahlt einer, schliessen wir die offenen Zahlfelder, für die der Bestand nicht mehr reicht (`stripe_pay._close` gibt es). **Zielkonflikt:** Einmal kann jemand zahlen und warten müssen. Geschieht es zweimal im Jahr, gilt «ab 2» |
| **i Kopf-Knopf** | Auf Produkt- und Geräteseiten ist er **weiss mit Linie**, sonst bleibt er rot. Am Handy ist dort auch der Körper am Rand schwarz statt rot. Das Design-System erhält den Satz: «Rot ist der nächste Schritt dieser Seite, genau einmal je Bildschirm.» | Zwei rote Knöpfe heben sich auf. Die Regel wird schärfer, nicht weicher |
| **j Glut und Frost** | **Ja, als eigene Bühne, nie als Filter über Teilen.** (1) Ein Abend in der eigenen Halle und ein Wintermorgen: vier echte Motive und ein Film von 15 Sekunden (glühende Naht, Kranhaken mit Eis, Greifer im Schnee, Rinne mit Raureif). (2) Sie tragen die Bühne der Startseite, Karriere, Speziallösungen, Rundschreiben und Inserate. (3) Im Katalog bleibt nur ein leises Zeichen davon: **derselbe kühle Grund mit einem warmen Schein am unteren Rand**, einmal gemacht, hinter jedem Teil gleich | Der Wunsch heisst «auffallen», nicht «Funken am Trichter». Auffallen entsteht im ersten Bild, Kaufen im klaren Bild. So erkennt man uns an jedem Bild, und kein Teil wird verfälscht. Funken und Heu nie zusammen: Brandgefahr. Der Inhaber entscheidet mit fertigen Bildern vor sich (Frage 1) |
### Weitere Widersprüche, ebenfalls entschieden
| Sache | Entscheid |
|---|---|
| Storno: bis zum Packen (P3, P4) oder bis zum Scan (P2) | **Bis zum Scan.** Das ist der einzige Moment, den das System sicher kennt |
| Stand für den Kunden: zwei, drei oder vier Punkte | **Zwei:** «Bestellt» und «Unterwegs», bei Abholung «Liegt bereit». «Geliefert» weiss die Post, wir nicht: Link zur Sendung |
| Garantie zwei Jahre (Akte G3) oder AGB (P4) | **AGB:** 12 Monate für Betriebe, 2 Jahre für Private. Ein fester Satz, nie am Artikel |
| Versand 20.50 für alles (Muster) oder nach Mass (P4) | Abgeleitet aus Masse und Gewicht: Paket, Sperrgut oder nur Abholen. Paket einmal je Bestellung bis 30 kg, Sperrgut je Stück. Fehlen Masse: «Anfragen» |
| Menge: 1 bis 9 (P3) oder 1, 2, 3, «mehr» (P5) | «− 1 +», höchstens so viele wie frei sind |
| Fremder Code: «kennen wir nicht» (P3) oder nichts verraten (P1) | «Nummer und Zeichen passen nicht zusammen. Bitte prüfen oder anrufen.» |
| Code geheim (Akte, Muster) oder offen (P1) | **Offen und für immer**, wie P1 |
| Zwei Bestellknöpfe (P2: «Zahlungspflichtig bestellen», dann Zahlfeld) oder einer (P3) | **Einer**, nach f. Der Zettel entsteht bei «Bestellen» |
| Kasse als eigene Seite (P2) oder in der Spalte (P3) | In der Spalte. Zuerst ein halber Tag Probe mit `ui_mode = "form"`, Rückfall `embedded_page` an derselben Stelle |
## 3 Was noch zu viel ist
**Weg zum Start, mit dem Zeichen, wann es kommt:** Kauf auf Rechnung online (wenn dieselbe Firma zum dritten Mal bestellt) | Kundenpreise und Rabatte (erster Kunde damit; bis dahin Offerte) | Kran-Zeichnung mit sieben Ebenen (nach drei nachgerechneten Anlagen; bis dahin Foto und **ein** Beispiel mit Preis) | eigener Dienst fürs Freistellen (ab etwa 20 Teilen; bis dahin bereitet Claude die Bilder mit einem Skript auf) | Schnittstelle der Post (5 Pakete je Woche) | Adresse aus dem Konto im Zahlfeld (Geldbörsen haben sie) | Korb | Schildarchiv als Automatik (einmal im Jahr von Hand, wenn 20 Schilder draussen sind).
| Was | Vorher | Nachher | Was bleibt |
|---|---|---|---|
| **Neue Tabellen** | **7:** Verkauf, Preise, Bilder, Bestellzettel, Schilder, Besitzerwechsel, Rücknahme | **2** | `article_sales` (Verkauf) und `web_orders` (Zettel). Bilder sind Dokumente in der Ablage, Verkauf nennt ihre Reihenfolge. Besitzer = bei wem das Stück ist; ein Wechsel ist «Umlagern», das gibt es (U89) |
| **Seiten für Kunden** | **11:** Produkte, Produkt, Bestellen, Anfrage, Nur für Sie, Ihre Bestellung, Gerät, Ersatzteil, Störung, Geräte im Konto, Hilfe am Code | **4** | Produkte \| Produkt (Kasse und Anfrage darin; dieselbe Seite auch «Für …», dann aus dem ERP geladen statt fest gebaut) \| Ihre Bestellung (aus `/dokument`) \| Gerät (Teil finden, Meldung und Code-Eingabe darin). Das Konto erhält nur eine Kachel |
| **Neue Seiten im ERP** | 0 | **0** | Abschnitt «Verkauf» und Teileliste am Artikel, Knopf «Schild» am Stück |
| **Angaben am Artikel** | **15:** für wen, Kaufweg, Titel, Satz, Preis, passt zu, Bild, Beschreibung, gehört dazu, Rubrik, Vorlage, Lieferzeit, Masse, Garantie, Suchwörter | **9** | **Pflicht 4:** Bild, Satz, Passt zu, Preis (oder «nach Offerte»). **Für «Bestellen» 5:** dazu Masse und Gewicht. Vorbelegt: für wen, Rubrik. Freiwillig: Lieferzeit in Wochen, Gut zu wissen. Der Kaufweg ist **abgeleitet**; Suchwörter sind die Merkmale, die es gibt |
| **Felder anderswo** | **13** | **8** | Artikel an der Position \| Gerät an der Position \| Code am Stück \| «zurückgenommen» am verkauften Stück \| Teileliste im Inhalt der Fassung \| je Gesellschaft: Preis Paket, Preis Sperrgut, «Bestellen pausiert bis». Weg: Freigabe für Rechnung, Höchstbetrag, Hersteller mit Nummer, seine Seriennummer (beides als Merkmal bzw. Los), «passt in alte Geräte» (gilt: «austauschbar») |
| **Handgriffe je Verkauf ab Lager** | 24 | **3** | Aufgabe, Scan, «Versendet» (P2, gezählt) |
## 4 Jeder ursprüngliche Wunsch
| Wunsch | Stufe | Gelöst durch |
|---|---|---|
| Ein universeller Bereich Produkte | 1 | Eine Seite, dieselbe Karte auch in jeder Rubrik |
| Detailseiten | 1 | Ein Aufbau für Teil, Kran und Service; nur der Knopf ist anders |
| Für alle oder nur für eine Person oder Firma | 1, 2 | Feld «für wen». Stufe 1: Offerte mit Artikel und Bild. Stufe 2: im Konto, nie im öffentlichen Bau |
| Preise | 1 | Ein Feld netto; brutto gross, netto klein; Warnung ab 30 % Abweichung |
| Währungen, Märkte | 5 | Euro bewusst gesetzt, kein Preis nach Kaufkraft. Bis dahin Offerte in Euro, die gibt es |
| Kauf | 2 | Karte, Geldbörse, TWINT (wenn Stripe es für uns bewilligt) |
| Miete, Abo | 1, 5 | Stufe 1 als Produkt mit «Anfragen»; Miete und Lieferabo führt das ERP schon (E15). Online abschliessen: beim zweiten gleichen Fall |
| Lieferzeit, Lager | 1, 2 | Lager aus freien Stücken; sonst Wochen; Zusage nach Entscheid e |
| Google Shopping | 5 | Dieselben Daten, sobald man direkt kaufen kann |
| Später Amazon | 5 | Vorbereitet durch dieselben Daten, gebaut erst bei belegter Nachfrage; zuerst fünf Händler anrufen |
| ERP ist Master | 1 | Abschnitt «Verkauf», nirgends sonst; `catalog.mjs` auf der Website entfällt |
| Lebenszyklus | 1 | Innere Änderung = neue Fassung, Kunde merkt nichts. Ersetzt = Seite nennt den Nachfolger. Weg = Knopf weg, Seite bleibt |
| Bestellablauf im ERP | 2 | Zwei Wege: «Sofort» und «Mit Offerte»; bezahlt heisst immer, es gibt einen Auftrag |
| SEO | 1 | Feste Seiten, Produktdaten, sprechende Adresse, vier Sprachen |
| Bilder | 1 | Drei feste: frei, mit Mass, eingebaut |
| Videos | 1, 4 | Der Film aus j zuerst, danach «So wird es montiert» (MP4 am Schritt gibt es, U90) |
| 3D aus Onshape | 4 | Export, eigener Betrachter, nur auf Tippen |
| Anleitungen, Zertifikate | 1, 3 | Dokumente am Artikel und am Stück; Anleitung und Erklärung am Code ohne Konto. Zeugnisse nur für den Besitzer |
| Seriennummer | 2, 3 | Nummer des Stücks auf Lieferschein, Schild und im Konto |
| Ersatzteile über digitalen Zwilling | 4 | Teileliste der Fassung, nach der sein Gerät gebaut wurde, dazu die Tausche |
| QR an Maschine und Komponenten | 3 | Ein Code überall, Schilder A bis D |
| KI-Bildaufbereitung, Fotoanleitung | 1 | Freistellen, fester Grund, Teil bleibt Pixel für Pixel echt; sechs Sätze neben dem Knopf. Gemini nur für Hintergründe |
| Auffälliger Look | 1 | Entscheid j |

**Fehlt: nichts ganz.** Bewusst abgelehnt ist einer: Preise von selbst nach Kaufkraft. Noch ohne Lösung: **Occasionen** (Akte I5) und **Spedition mit eigenem Portal** (nur per Offerte).
## 5 Die fünf Stufen neu
| Stufe | Der Kunde kann | Wir bauen | Der Inhaber bringt | Fertig, wenn | Stopp, wenn |
|---|---|---|---|---|---|
| **1 Zeigen** | Teil, Kran und Service finden, Preis sehen, mit einem Tipper anfragen, Link weitergeben | «Verkauf» am Artikel, zwei Seiten, Suche mit Tippfehlern, Artikel an der Position, «Auftrag daraus» | echte Fotos, Preise, «Passt zu»; einen Abend für j | jemand ausser dem Inhaber stellt ein Teil in unter 10 Minuten online, und eine echte Anfrage wird ohne Abtippen zur Offerte | nach 3 Monaten unter 5 echte Anfragen: nicht weiterbauen, Kunden anrufen |
| **2 Kaufen** | in 2 bis 4 Tippern bezahlen, Stand sehen, stornieren, zurückgeben | Kasse in der Spalte, Zettel, «erfüllen», «Versendet», «Zurückgenommen», Pause-Schalter | AGB durch Juristin oder Jurist, Lager gezählt, Bestand mit Treuhänder geklärt, TWINT bei Stripe schriftlich geklärt | ein Kauf, ein Storno, eine Rückgabe mit echtem Geld durchgespielt, bis zum Bankabgleich | Bestand stimmt zweimal im Monat nicht, oder eine Bestellung liegt zweimal über 2 Arbeitstage |
| **3 Schild** | Gerät scannen: anrufen, Teil anfragen, Anleitung lesen | `id.`, Code am Stück, Geräteseite, Schild als PDF oder DXF | Domain auf die GmbH, 10 Jahre verlängert; ein Musterschild | das montierte Schild öffnet bei Nässe, Staub und auf altem Handy das richtige Stück, und ein Fremder sieht keinen Namen | Domain nicht gesichert: **kein** Metallschild hinaus |
| **4 Teile finden** | am eigenen Gerät das Teil sehen und anfragen oder kaufen | Teileliste, Kacheln «Oft gewechselt», Bild mit Punkten, zuletzt 3D | einen vollständig gepflegten Kran | drei Leute, die den Kran nicht kennen, finden je drei Teile in unter einer Minute | die Liste stimmt an einem gelieferten Gerät nicht: zuerst Daten, kein 3D |
| **5 Kanäle** | uns dort finden, wo er sucht; in Euro anfragen | Datei für Google, Preis in Euro, später Marktplätze | Händler anrufen, Märkte wählen | ein Verkauf kam nachweisbar über den Kanal, und Preis und Lager sind überall gleich | ein Kanal kostet drei Monate mehr, als er bringt |

**Geht vor Stufe 3 eine Maschine hinaus**, braucht sie ihr Metallschild im Klartext und die Anleitung auf Papier. Der Code kommt später als eigenes kleines Schild daneben.
## 6 Wenn im Alltag etwas schiefgeht
| Fall | Was geschieht | Hält es? |
|---|---|---|
| **Server aus** | Seiten mit Bild und Text stehen (fest gebaut), der Knopf wird «Anrufen». Wer schon im Zahlfeld ist, kann zahlen; Stripe stellt erneut zu, der Takt holt nach. Am Gerät: Telefon steht fest auf der Seite und auf dem Metall | **Ja**, mit zwei Auflagen: Telefon und der Satz «Zuerst sichern» stehen **ohne** Server da; die Anleitung liegt gedruckt beim Kran, denn die Datei kommt vom Server |
| **Zwei kaufen das letzte Stück** | Der Erste erhält es, das zweite Zahlfeld schliesst. Zahlt der Zweite im selben Moment: Auftrag ohne Stück, rote Aufgabe, Anruf am selben Tag: warten oder Geld zurück | **Ja.** Nie eine Zahlung ohne Auftrag |
| **Falsches Teil geliefert** | Beim Scan muss «Versendet» ein Stück eines anderen Artikels abweisen; ein anderes Stück desselben Artikels tauscht es (beides zu bauen). Trotzdem falsch: «Zurückgeben» fragt «Falsch geliefert?» Dann zahlen **wir** das Porto und senden sofort Ersatz (neuer Auftrag, gratis). Hat der Kunde falsch gewählt: 14 Tage, sein Porto | **Erst mit dieser Ergänzung**; sie fehlte in allen Papieren und gehört in die AGB. Und «Zurückgenommen» muss gebaut sein, sonst bleibt das Stück verkauft (P2, B3) |
| **Person in den Ferien** | Aufgaben hängen an «Lager» und «Büro», nicht an einem Namen. Nach einem Arbeitstag rot. Alle weg: «Bestellen pausiert bis …», die Seite zeigt den Tag und «Anfragen» | **Ja**, wenn mindestens zwei Personen «Büro» haben. Vor Stufe 2 prüfen |
| **Stripe gesperrt** | Knopf wird «Anfragen», Rechnung mit QR wie heute. Geld bei Stripe kann liegen bleiben: Auszahlung täglich, sobald möglich | **Ja** |
| **Domain gesperrt oder weg** | Website, Schilder **und unsere Mail** fallen zusammen aus. Es bleiben Telefon und Klartext auf dem Metall, das ERP unter der Adresse des Hosters | **Nur teilweise.** Vorsorge: GmbH als Halterin, zwei Zugänge, eine Kontaktadresse beim Registrar, die **nicht** auf `inexxio.com` endet, Kundenliste jährlich ausserhalb |
## 7 Fragen, die nur der Inhaber beantworten kann
| Nr. | Frage | Varianten | Empfehlung |
|---|---|---|---|
| 1 | Wie laut soll «Glut und Frost» sein? | a) nur Startseite und Werbung \| b) dazu der leise warme Schein hinter jedem Teil \| c) auch Funken bei den Teilen | **b**, entscheiden an drei fertigen Bildern |
| 2 | Dürfen wir einen Kranpreis zeigen? | a) eine gebaute Anlage mit ihrem Preis \| b) eine Spanne \| c) keinen | **a**, b nach drei nachgerechneten Anlagen |
| 3 | Ist die Besichtigung für einen neuen Kran gratis? | a) ja, in der Schweiz \| b) ja, bis zu einer Fahrzeit \| c) nein, wird angerechnet | **b**, Sie nennen die Zeit |
| 4 | Wer darf Geld zurückgeben und Rechnungen freigeben? | a) alle \| b) nur Personen mit «Büro», mindestens zwei | **b.** Alle betreuen Produkte, antworten und versenden trotzdem |
| 5 | Wer zahlt das Porto, wenn ein Kunde sein richtiges Teil zurückgibt? | a) der Kunde \| b) wir | **a.** Bei unserem Fehler immer wir |
## 8 Unsicher, und Quellen
- Nicht ausprobiert: Kasse in der Spalte, freiwilliges Referenzfeld darin, zwei gleichzeitige Käufer. «Praktisch nie» in h ist Schätzung aus 2 Anfragen in 33 Tagen, keine Messung.
- Die Zahlen «vorher» sind aus Akte und Papieren beider Runden zusammengezählt; einzelne Namen waren dort nur Vorschlag. Rechtliches ist gelesen, nicht juristisch geprüft. Teilehaftung vor dem ersten Verkauf mit der Versicherung klären.
- TWINT über Stripe nennt P3 «nicht für Firmen». Fällt es weg, bleibt der Weg gleich, nur mit Karte und Geldbörsen.
- **Quellen, abgerufen 25.12.2026:** [1] docs.stripe.com/api/checkout/sessions/create.md (`submit_type`, `custom_text`, `custom_fields`) | [2] seco.admin.ch/de/onlinehandel | [3] kmu.admin.ch/de/die-gesetze-der-schweiz-und-der-eu
