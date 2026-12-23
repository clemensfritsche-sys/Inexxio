# Projektakte «Produkte»

> **Kopfstatus:** Fassung 1 vom 23.12.2026 | Vorschlag, **noch nichts entschieden, noch nichts gebaut** | Entscheid: Inhaber | Führung: Claude
> **Zum Anschauen und Klicken:** Artefakt «INEXXIO Produkte», https://claude.ai/artifact/ArU5QB9nLGawcTZzKmVMwL (16 Stationen, 1:1 auf der heutigen Website und dem heutigen ERP)
> **Woher es kommt:** acht Papiere der Expertenrunde, `docs/history/2026-12-23-produkte-expertenrunde.md`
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

1. **Alles hängt am Artikel.** Neuer Abschnitt «Verkauf»: für wen (niemand, alle, nur für …), Kaufweg, Titel, Satz, Preis, passt zu, Bild. Website, Google und später Marktplätze lesen dort. Nirgends sonst wird etwas gepflegt.
2. **Eine Seite für jedes Produkt.** Nur der Knopf ist anders: «Bestellen» | «Anfragen» | «Besichtigung anfragen». Dieselbe Karte steht auf der Seite «Produkte», in jeder Rubrik und im Konto.
3. **Nur für einen Kunden** ist dieselbe Seite, sichtbar nur für diese Person oder Firma, nie im öffentlichen Bau der Website.
4. **Jedes gelieferte Gerät hat eine Seite.** Der QR-Code auf dem Schild öffnet sie. Von dort geht es zum richtigen Teil.
5. **Die Teileliste ist der digitale Zwilling.** Danach wird gebaut, und danach findet der Kunde sein Teil: als Liste, im Bild, in 3D.

### Der wichtigste Punkt: Was passiert, wenn jemand bestellt?

**Grundregel: Was wir fordern, gibt ein Mensch frei. Was wir erhalten haben, bestätigt das System.**

So läuft ein Kauf mit Karte oder TWINT:

1. Der Kunde drückt «Zahlungspflichtig bestellen». Der Server prüft Ware, Preis und Adresse und legt den Auftrag **zur Probe** an, ohne ihn zu behalten.
2. Er speichert einen **Bestellzettel**. Noch kein Auftrag, keine Nummer, kein Stück gegriffen.
3. Kommt das Geld, entstehen **in einem Schritt**: Person, Auftrag, gegriffenes Stück, Zahlung, Quittung und E-Mail. Klappt eines nicht, entsteht nichts, und es kommt eine rote Aufgabe.
4. Jemand packt und versendet (zwei Mal schieben und scannen). Der Kunde sieht jeden Schritt auf «Ihre Bestellung».
5. Nach der Lieferung gibt ein Mensch die Rechnung frei: «bereits erhalten, offen 0.00». Im Labor geprüft mit 540.50: MWST 40.50, genau einmal.

**Wer bestimmt den Ablauf?** Ein Mensch, einmal, in der **Vorlage**. Am Artikel steht nur, welche gilt. Der Verkauf ist nicht immer gleich, aber fünf Fälle decken alles ab:

| Fall | Was von selbst entsteht | Wer noch klickt | Geld |
|---|---|---|---|
| Teil ab Lager | Person, Auftrag, Stück, Zahlung, Quittung | packen, versenden, danach Rechnung | sofort |
| Teil, das wir erst bauen | Anfrage mit Artikel an der Position | Büro bestätigt Preis und Termin | sofort oder 30 Tage |
| Kran nach Mass | Anfrage mit vier Antworten | Besichtigung, Offerte, dann **ein** Auftrag für Bau und Montage | 40 % bei Zusage, Rest nach Übergabe |
| Service und Prüfung | Anfrage mit Gerät und Ort | Termin, vor Ort scannen, Protokoll | nach Aufwand |
| Schwer oder ins Ausland | Anfrage | Offerte mit Spedition; ihre Rechnung ist eine Ausgabe auf demselben Auftrag | vor dem Versand |

**Bauen und verkaufen: ein oder zwei Aufträge?** Einer, wenn es nur für diesen Kunden ist. Zwei («gehört zu»), wenn das Teil auch jemand anderem gehören könnte. Den Bauauftrag schlägt das ERP vor, freigeben tut ihn ein Mensch.

**Wenn etwas schiefgeht:**

| Was | Was geschieht |
|---|---|
| Kunde bricht ab | nichts bleibt zurück, der Zettel wird nach 30 Tagen geschwärzt |
| Preis ändert sich während des Zahlens | der Preis auf dem Zettel gilt 30 Minuten, danach fragt die Seite neu |
| Letztes Stück | kein Direktkauf, sondern Anfrage. Direkt kaufen geht nur ab zwei freien Stücken |
| Zahlung abgelehnt | nichts abgebucht, nichts bestellt, nochmals versuchen |
| TWINT bestätigt spät oder gar nicht | der Takt fragt alle 5 Minuten bei Stripe nach und holt es nach |
| Bezahlt, aber kein Auftrag möglich | rote Aufgabe, neuer Versuch, sonst Geld zurück |
| Kunde storniert vor dem Packen | Stück wird frei, ein Mensch gibt die Gutschrift frei |
| Kunde schickt zurück | 14 Tage, unbenutzt, nur Lagerware; danach gilt die Garantie |

Geprüft und verworfen: zuerst Auftrag anlegen und Stück 30 Minuten halten. Grund: Kommt TWINT zu spät, wäre das Geld da und nichts gebucht, und ein Bot könnte das Lager leer greifen. Vergleich mit 13 Fällen: Papier 7, Kapitel 5. Wir wechseln, wenn zwei Käufer öfter als einmal im Monat dasselbe letzte Stück wollen.

## 4 Die Stufen

Jede nützt für sich allein. Die nächste beginnt erst, wenn ihr Auslöser da ist.

| Stufe | Was | Auslöser | Aufwand |
|---|---|---|---|
| **1 Zeigen** | Acht Teile mit Preis. Abschnitt «Verkauf», Artikel an der Position der Offerte, Seite je Teil, «Anfragen», Knopf «Auftrag aus Anfrage» | Runde 1 beantwortet | mittel |
| **2 Kaufen** | Karte und TWINT, Bestellzettel, «Ihre Bestellung», Storno, Menüpunkt «Produkte» | acht Teile sauber, fünf Anfragen durchgelaufen, AGB geprüft, Lager gezählt | gross |
| **3 Schild** | QR-Code und Geräteseite mit vier Sichten | erste Stücke mit Anleitung im ERP | mittel |
| **4 Teile finden** | Teileliste, dann Bild mit Punkten, dann 3D | ein Vorzeigekran ist vollständig gepflegt | gross |
| **5 Kanäle** | Google Shopping, Euro, Marktplätze | Stufe 2 verkauft | mittel |

**Vor dem ersten Metallschild** muss die Adresse feststehen, auch wenn Stufe 3 später kommt.
**Abbruchregel:** Drei Monate nach Stufe 1 unter fünf echte Anfragen heisst: nicht weiterbauen, sondern Kunden anrufen.

## 5 Alle Themen

**Dieser Abschnitt ist die Pflichtliste.** Ein Thema verschwindet hier nie, es wechselt nur den Stand:
`offen` | `Vorschlag` (gilt, bis der Inhaber widerspricht) | `Frage` (braucht ihn, mit Runde) | `entschieden` | `gebaut`.
P1 bis P8 sind die Papiere.

| Nr. | Thema | Unser Vorschlag in einem Satz | Stand | Quelle |
|---|---|---|---|---|
| **A** | **Website** | | | |
| A1 | Seite «Produkte» | alle Produkte, Suche nach Name, Nummer, Gerät; Menüpunkt erst ab acht fertigen Produkten | Vorschlag | P2 |
| A2 | Produkte in jeder Rubrik | dieselbe Karte, dieselbe Quelle | Vorschlag | P2 |
| A3 | Produktseite | links Bild, rechts Preis, Lager und **ein** roter Knopf | Vorschlag | P2 |
| A4 | Wie wenig Klicks | Teil mit Konto 2 Klicks, 0 Felder; ohne Konto 3 Klicks, 3 Felder, dazu die Zahlung | Vorschlag | P2 |
| A5 | Korb | unsichtbar bis zum zweiten Teil, nur Lagerware | Vorschlag | P2, P7 |
| A6 | Rot | heute nur «Anfrage»; auf der Produktseite trägt es den nächsten Schritt, also auch «Bestellen» | Frage 4 | Artefakt |
| A7 | Suchmaschinen | feste Seiten, Produktdaten für Google, sprechende Adresse `/produkte/<name>-<nummer>`, die nie wechselt | Vorschlag | P2, P5 |
| A8 | Sprachen | jede gebaute Sprache, KI übersetzt, Maschinen liest ein Mensch gegen | Frage 4 | P6 |
| **B** | **Bilder und Inhalt** | | | |
| B1 | Fotos aufbereiten | freistellen und immer derselbe kühle Grund («Nordlicht»); das Teil selbst bleibt echt | Frage 4 | P6 |
| B2 | Auffälliger Look | «Glut und Frost», Funken gegen Schnee: nur 4 bis 6 Bilder im Jahr für Startseite und Werbung, nie im Katalog, nie den Namen einer fremden Marke | Frage 4 | P6 |
| B3 | KI-Bilder (Gemini) | nur für Hintergründe, mit Kennzeichnung, nie für das Teil | Frage 4 | P4, P6 |
| B4 | Teile ohne Foto | Bild aus dem 3D-Modell mit Vermerk, sonst nicht zeigen | Frage 4 | P6 |
| B5 | Video | später, zuerst eines vom Heukran | offen | P6 |
| B6 | 3D auf der Website | Export aus Onshape, eigener Betrachter; Onshape selbst lässt sich nicht einbetten | Vorschlag | P3 |
| B7 | Texte | ein Satz in Alltagssprache: Was tut es für den Kunden? | Vorschlag | P6 |
| **C** | **Preis** | | | |
| C1 | Preis am Artikel | ein Feld netto, brutto eintippen ist erlaubt; eingefroren an Offerte und Bestellung | Vorschlag | P5, P7 |
| C2 | Eigener Preis für Kunden, Rabatte | eigene Tabelle, erst mit dem ersten solchen Kunden; der tiefste gültige gilt, immer mit Enddatum | Frage 2 | P5 |
| C3 | Aktion mit durchgestrichenem Preis | erst nach 30 Tagen zum alten Preis, sonst unlauter | Vorschlag | P4, P5 |
| C4 | Währung | CHF zuerst, Euro von Hand beim ersten Teil für DE oder AT | Frage 7 | P5 |
| C5 | Kaufkraft je Markt | **nein:** rechtlich heikel und schlecht fürs Vertrauen; je Währung ein bewusst gesetzter Preis | Vorschlag | P5 |
| C6 | Richtpreis für Krane | vier Fragen, dann eine Spanne; öffentlich erst nach drei nachgerechneten Anlagen | Frage 2 | P2 |
| C7 | Kaufen, mieten, Abo | Kaufen zuerst; Miete und Abo auf der Website beim zweiten gleichen Fall im ERP | Frage 7 | P5 |
| C8 | Wer setzt Preise | Büro und Admin | Frage 2 | P5 |
| C9 | Rabatt am Telefon | Büro bis 10 % mit Grund, darüber der Admin | Frage 8 | P7 |
| **D** | **Verfügbarkeit** | | | |
| D1 | Ab Lager | ja oder nein, abgeleitet aus freien Stücken, nie von Hand | Vorschlag | P1 |
| D2 | Lieferzeit | «Versandbereit in 2 Arbeitstagen»; kein Tag der Ankunft, den Transport kennen wir nicht | Vorschlag | P7 |
| D3 | Nicht an Lager, auf Anfrage | wird eine Anfrage, kein Kauf | Vorschlag | P7 |
| D4 | Lager stimmt | nur wenn jeder scannt; die acht Teile monatlich zählen | Frage 8 | P7 |
| **E** | **Bestellung und Geld** | | | |
| E1 | Reihenfolge Geld und Auftrag | zuerst Geld, dann Auftrag (Kapitel 3) | Frage 1 | P1, P7 |
| E2 | Ablauf je Produkt | eine Vorlage, der Artikel zeigt darauf | Vorschlag | P1 |
| E3 | Vorauszahlung, Teilzahlung | gibt es im ERP bereits: Anzahlung in Prozent, Rest nach Lieferung | Vorschlag | P1 |
| E4 | Kauf auf Rechnung | nur angemeldete, vom Büro freigegebene Firmen | Frage 2 | P1, P7 |
| E5 | Stornieren | der Kunde selbst bis zum Packen, danach Rückgabe | Frage 3 | P1 |
| E6 | Rückgabe | 14 Tage, unbenutzte Lagerware, für alle | Frage 1 | P4, P7 |
| E7 | Versand | eine Paketpauschale oder Abholung | Frage 2 | P5, P7 |
| E8 | Spedition | per Offerte; ihre Rechnung wird Ausgabe auf dem Auftrag | Vorschlag | P1 |
| E9 | Grenze je Bestellung | CHF 2'000 gegen gestohlene Karten | Frage 3 | P7 |
| E10 | Stripe, TWINT, Gebühren | TWINT früh beantragen, Auszahlung einmal bis zum Bankabgleich durchspielen | offen | P7 |
| E11 | «Ihre Bestellung» | wächst aus der heutigen Seite `/dokument`, ohne Konto | Vorschlag | P1, P2 |
| **F** | **Recht** | | | |
| F1 | Märkte | CH alle; LI Firmen direkt; Private in LI und Firmen in DE und AT per Offerte; Private in der EU später | Frage 3 | P4 |
| F2 | AGB | ein Nachtrag, vor Stufe 2 vom Anwalt gelesen | Frage 3 | P4 |
| F3 | Tragende und sicherheitsrelevante Teile | nur auf Anfrage | Frage 3 | P4, P7 |
| F4 | Haftung, Versicherung | mit der Versicherung klären, bevor das erste Teil hinausgeht | offen | P4 |
| F5 | Anleitung im Netz | mindestens zehn Jahre erreichbar (neue EU-Regeln ab 20.1.2027) | Vorschlag | P4 |
| **G** | **Dokumente und Garantie** | | | |
| G1 | Anleitung, Nachweise, Zertifikate | am Artikel oder am Stück abgelegt, wie heute | Vorschlag | P4 |
| G2 | Seriennummer für den Kunden | die Nummer des Stücks, auf Lieferschein, Schild und im Konto | Vorschlag | P1, P3 |
| G3 | Garantie | zwei Jahre, abgeleitet aus Stück und Lieferdatum | Frage 3 | P4 |
| **H** | **Ersatzteile und Schild** | | | |
| H1 | Adresse am Schild | `id.inexxio.com/<Nummer>/<Code>`, der Code ist geheim und auswechselbar | Frage 1 | P3 |
| H2 | Wer sieht was | Jeder: Typ, Anleitung, Erklärung, Teile, Störung. Besitzer: dazu 3D, Geschichte, Papiere. Dazu Techniker und INEXXIO | Frage 5 | P3 |
| H3 | Schild an Bauteilen | ja, an Motor und Greifer; führt direkt zum Teil | Frage 5 | P3 |
| H4 | Bestehende Krane | bei jedem Servicebesuch Schild und Fotos | Frage 5 | P3 |
| H5 | Wie fein | das kleinste verkaufte Teil, daneben immer die ganze Baugruppe. Eine Schraube nennt ihre Norm und führt zum Rollenträger | Frage 6 | P3 |
| H6 | Teil finden | Liste, Foto, Bild mit Punkten, 3D: vier Wege, ein Ziel | Frage 6 | P3 |
| H7 | Teil getauscht | ein Scan am neuen Teil, dann stimmt der Zwilling | Vorschlag | P3 |
| H8 | Zukaufteile | Hersteller und Nummer nennen, ganze Einheit selbst verkaufen | Vorschlag | P3 |
| H9 | Zehn Jahre Ersatzteile versprechen | erst, wenn die Lieferanten es tragen | Frage 6 | P3, P7 |
| **I** | **Leben eines Produkts** | | | |
| I1 | Kleine Änderung innen | neue Fassung des Artikels, für den Kunden unsichtbar | Vorschlag | P1 |
| I2 | Ersetzt | Nachfolger eintragen; «passt in alte Geräte?» beantwortet ein Mensch, sonst Anfrage | Vorschlag | P3, P7 |
| I3 | Aus dem Sortiment | Seite bleibt, Knopf weg, Hinweis auf Nachfolger; Ersatzteile bleiben | Vorschlag | P2 |
| I4 | Nachfolger übernimmt Verkaufsangaben | als Entwurf, ein Klick | Vorschlag | P6 |
| I5 | Occasionen | Preis und Foto am Stück, immer Anfrage | offen | P7 |
| **K** | **Kanäle und Kunden** | | | |
| K1 | Google Shopping | dieselben Daten, sobald der Direktkauf läuft | Frage 7 | P5 |
| K2 | Amazon, agropool, landwirt.com | eine Ausgabe der gleichen Daten; erst bei echter Nachfrage. Zuerst Händler anrufen | Frage 7 | P5 |
| K3 | Händler | offen, wer Garantie gibt und wer als Besitzer erscheint | Frage 7 | P7 |
| K4 | «Für Sie zugeschnitten» im Konto | seine Geräte, passende Teile, Produkte nur für ihn | Vorschlag | P2, P5 |
| K5 | Kunden ohne E-Mail | das Büro erfasst dieselbe Bestellung am Telefon | Frage 8 | P7 |
| **L** | **Betrieb** | | | |
| L1 | Wer antwortet, packt, pflegt | je ein Name und eine Vertretung | Frage 1 | P7 |
| L2 | Not-Aus und Ferien | ein Schalter «Bestellen aus» mit Satz und Datum | Frage 8 | P7 |
| L3 | Welche Gesellschaft verkauft | genau eine | Frage 3 | P7 |
| L4 | Inventur und Anfangsbestand | zählen, Buchung mit dem Treuhänder klären, **bevor** Eingänge erfasst werden | Frage 8 | P7 |
| L5 | Handelsware | Bilder nur mit Erlaubnis; steigt der Einkaufspreis, kommt eine Aufgabe | offen | P7 |
| L6 | Tippfehler im Preis | Warnung, wenn er stark abweicht | Vorschlag | P7 |
| L7 | Paket verloren oder beschädigt | wer trägt es, ab wann, welche Versicherung | offen | P7 |
| L8 | Nur in der Produktion pflegen | Artikel in der Testumgebung sind Testdaten | Vorschlag | P7 |

## 6 Die Runden

**So gehen wir vor.** Je Runde höchstens fünf Fragen, jede mit Varianten und Empfehlung. Ohne Antwort auf Runde 1 beginnt Stufe 1 nicht. Zu Runde 2 bis 8 fragt Claude von sich aus, spätestens bevor die genannte Stufe beginnt. Eine offene Runde wird bei jedem Gespräch über Produkte zuerst genannt.

### Runde 1, jetzt: Damit wir anfangen können

| Nr. | Frage | Varianten | Empfehlung |
|---|---|---|---|
| 1 | Womit beginnen? | a) acht Teile mit Preis und «Anfragen» \| b) gleich Direktkauf \| c) zuerst Ersatzteile in 3D | **a**, b gleich danach |
| 2 | Wer betreut es, und welche acht Teile? | a) eine Person mit Vertretung \| b) das Büro gemeinsam | **a**, nichts Tragendes dabei |
| 3 | Kauf mit Karte | a) zuerst Geld, dann Auftrag \| b) zuerst Auftrag | **a** |
| 4 | Rückgabe | a) 14 Tage, unbenutzte Lagerware, für alle \| b) keine | **a** |
| 5 | Schild | a) Nummer und geheimer Code \| b) nur Nummer | **a** |

### Die weiteren Runden

| Runde | Thema | Vor | Themen |
|---|---|---|---|
| 2 | Preis und Kasse | Stufe 2 | C2, C6, C8, E4, E7 |
| 3 | Recht und Grenzen | Stufe 2 | E5, E9, F1, F2, F3, G3, L3 (mit Anwalt, Versicherung, Treuhänder) |
| 4 | Bild und Sprache | Stufe 1, erstes Bild | A6, A8, B1 bis B4 |
| 5 | Schild und Gerät | Stufe 3 | H2, H3, H4 |
| 6 | Ersatzteile | Stufe 4 | H5, H6, H9 |
| 7 | Kanäle und Märkte | Stufe 5 | C4, C7, K1, K2, K3 |
| 8 | Alltag | Stufe 2 | C9, D4, K5, L2, L4 |

Eine Runde mit mehr als fünf Themen wird geteilt. Was `offen` ist (B5, E10, F4, I5, L5, L7), klärt Claude vor und bringt es als Frage in die passende Runde.

### Entschieden

Noch nichts. Jeder Entscheid kommt hierher: Datum, Frage, Wahl, Grund. Er steht zusätzlich in `docs/aenderungsakte.md`.

## 7 Was der Inhaber jetzt schon tun kann

1. Acht Teile bestimmen, die oft verlangt werden und nichts tragen. Zählen, Preis setzen.
2. Fotos: draussen im Schatten, drei Schritte weg und zweifach herangeholt, auf Höhe des Teils, abgewischt, rundum Luft. Je Teil fünf: vorn, hinten, Schild, Detail, im Einsatz.
3. Google-Unternehmensprofil einrichten und TWINT bei Stripe beantragen.
4. Mit dem Treuhänder klären, wie der erste gezählte Bestand gebucht wird. **Vorher keine Eingänge erfassen.**

## 8 Was heute im Code fehlt

| Was | Wo | Grösse |
|---|---|---|
| Abschnitt «Verkauf» am Artikel | neue Tabelle, `can` und Tor `sales.public_problem` ↔ `assert_public` | mittel |
| Artikel an der Position von Offerte und Rechnung | `voucher_lines.article_object_id`; der Fingerabdruck der Offerte muss mitgehen | klein |
| Bestellung von der Website | Bestellzettel `web_orders`, Kasse im Frontend, Webhook antwortet erst 200, wenn gespeichert | gross |
| Teileliste in der Fassung | `parts`: Position, Artikel, Menge, Quelle | mittel, mit Onshape gross |
| Schild | Code je Stück, Adresse `id.inexxio.com` | klein, Geräteseite mittel |

Neue Migrationen beginnen bei 264. Die 13 Fälle aus Papier 7 stehen als Tests, bevor der Direktkauf gebaut wird.
Lücken, die schon heute bestehen und vor Stufe 2 zu sein müssen: `docs/backlog.md` «Produkte: Befunde».

## 9 Was sich gegenüber «Sortiment» ändert

Es bleiben: ERP als einzige Quelle, «Produkte» statt «Shop», jede Sprache, kein Konto nötig, dieselbe Regel für Firmen und Private, keine Reservation, zuerst Geld und dann Auftrag.
Es ändern sich, sobald der Inhaber zustimmt: Nachfolger nie von selbst (E8) | Verkaufsangaben am Nachfolger als Entwurf (E10) | Markt gleich Währung, engere Liste zum Start (E17) | Adresse am Schild mit geheimem Code (E32).

## 10 Was wir nicht sicher wissen

- Ob mehr Besucher kommen, nur weil Preise dastehen. Darum die Abbruchregel.
- Ob Stripe eine offene TWINT-Zahlung sicher abbricht. Unser Weg braucht die Antwort nicht.
- Recht: Die Papiere stützen sich auf gelesene Quellen, nicht auf einen Anwalt.
- Ob die 3D-Modelle in Onshape sauber genug sind, um Teile einzeln anzutippen. Zuerst an einem Vorzeigekran prüfen.
- Preise, Masse und Lieferzeiten im Artefakt sind Beispiele. Der Kran dort ist ein vereinfachtes Modell, kein echtes CAD.

## 11 Wie diese Akte lebt

1. Claude führt sie nach: nach jedem Entscheid und jeder gebauten Stufe, im selben Zug wie das Artefakt.
2. Kommt ein neues Thema, erhält es eine Zeile in Kapitel 5. Gelöscht wird keine.
3. Was gebaut ist, wandert nach `docs/stand/<modul>.md`; hier steht dann nur noch `gebaut`.
4. Wird die Akte länger als heute, wird gekürzt. Berichte und Messungen gehören nach `docs/history/`.
5. Widerspricht sie dem Code, gilt der Code, und sie wird korrigiert.
