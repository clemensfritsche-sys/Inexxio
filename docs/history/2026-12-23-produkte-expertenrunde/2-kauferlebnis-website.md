# 2 | Kauferlebnis auf der Website
Papier der Expertenrunde «Produkte», 23.12.2026. Alle Preise, Masse und Zeiten in den Skizzen sind **Beispielwerte**. Quellen Q1 bis Q16 am Schluss.
## 1 Kernaussage
**Eine Produktseite für alles** (Teil, Zubehör, Maschine, Projekt, Service, Wiederkehrendes) und **eine Bestellseite für alles**: nur der Preis und der Knopf ändern sich. **Ein Teil mit Konto braucht 2 Klicks und kein Feld**, ohne Konto 3 Klicks und 3 Felder; ein Kran 6 Klicks bis zum Richtpreis mit Anfrage, weil dort ein Mensch das Gebäude ansehen muss. Schnell wird es nicht durch weniger Knöpfe, sondern weil wir schon wissen, **was passt** (Gerät, Konto) und **weniger fragen** (höchstens 4 Wahlen).
## 2 Konzept
### 2.1 Was die Vorbilder wirklich zeigen
| Vorbild | Tatsache | Was wir übernehmen |
|---|---|---|
| Tesla | Der Kauf brauchte 64 Klicks, das gesetzte **Ziel** waren 10; «zahllose Kombinationen» fielen weg, Kunden wurden zu Kernpaketen geführt (Q1). Nach einer zweiten Schilderung steckten 44 von rund 60 in **einem Kreditpapier** (Q2). Eine andere Quelle: rund 40 weg (Q3). Ob 10 je erreicht wurde, ist nicht belegt. | Der grösste Gewinn liegt in den **Papieren**, nicht im Knopf. Wenige Pakete statt vieler Optionen. |
| Tesla heute | Einmalige, nicht rückzahlbare Bestellgebühr mit Karte; Restzahlung, Lieferort und Zulassung **später** in der App (Q4). | Nur fragen, was jetzt nötig ist. Der Rest kommt auf der Seite «Ihre Bestellung». |
| Amazon 1-Click | Adresse und Karte sind gespeichert, der Warenkorb fällt weg; US-Patent am 11.9.2017 abgelaufen (Q5). | Wer ein Konto hat, sieht alles schon ausgefüllt. |
| Liebherr | Teil finden über Foto, Text, QR oder Nummer, auch kombiniert; bei Unsicherheit **Prüfung durch den Servicepartner** (Q6). Dafür braucht es ein freigeschaltetes Konto. | Die vier Wege und die Prüfung durch einen Menschen. **Nicht** das Freischalten. |
| Trumpf | Foto machen, Teil wird erkannt, bestellen (Q7). | Foto als gleichwertiger Eingang, zuerst mit Mensch, später mit KI. |
| KA-Cranes, BKL | Krankonfigurator mit laufendem Preis, KA-Cranes: «Net price (non-binding) plus packaging & freight», «10 weeks», Knopf «Request a free quote» (Q8, Q9). | Im Kranbau ist ein **offener Richtpreis** machbar. Beide verkaufen den Kran nicht mit einem Klick. Wir behaupten es auch nicht. |

Dazu gemessen: 11.3 Felder hat eine Kasse im Schnitt, 8 genügen meist (Q10). In einer US-Umfrage brach fast jeder Fünfte ab, weil er kein Konto anlegen wollte (Q11). Darum: nie Kontozwang (E5 bleibt).
### 2.2 Wo Produkte leben
- **`/produkte`** ist die Übersicht. Name «Produkte», nie «Shop» (E1 bleibt).
- **`/produkte/<name>-<nummer>`** ist die Seite. Die **Nummer entscheidet**, der Name ist nur lesbar. Der Name in der Adresse friert bei der ersten Veröffentlichung ein; so gibt es nie tote Links.
- Je Sprache eigene Adressen wie heute: `/fr/produits/…`, `/en/products/…`, `/it/prodotti/…`. Die Nummer bleibt gleich.
- **In den Bereichen** stehen dieselben Karten: Verschleissteile zeigt die Fahrmischerteile, Heukrananlagen Greifer, Seile, Funk und Anlagen. Die Bereichsseiten bleiben die Seiten für Google zum Thema. **Keine eigenen Kategorieseiten daneben**, Filter sind nicht im Index.
- **Menü:** ein Punkt «Produkte» zwischen Speziallösungen und Service, **sobald 10 Produkte vollständig sind**. Bis dahin leben sie nur in den Bereichen. Ein Menüpunkt mit 3 Karten wirkt leer. (Ändert WEBSITE_PLAN Entscheid 127, «Shop rechts als Symbol»: ein Wort findet man, ein Symbol muss man deuten.)
- **«Ihr Gerät»** steht als erstes Feld auf `/produkte`: eine Nummer oder ein Foto schlägt jeden Filter.
**Suche: ein Feld, vier Eingaben.** Name («Rinne»), unsere Nummer (Artikel oder Gerät), Nummer eines Herstellers, Foto. Filter höchstens zwei: «Wofür» (Heukran, Hallenkran, Fahrmischer) und «Ab Lager». Bis etwa 200 Produkte sucht der Browser in einer kleinen Liste, ohne Suchdienst. **Foto, Stufe 1:** das Foto geht mit dem bestehenden Formular ans Büro, der Satz sagt ehrlich «Ein Mensch schaut es an». **Stufe 2:** die KI nennt höchstens drei Vorschläge, ein Mensch bestätigt vor dem Versand. Eine öffentliche KI-Tür braucht einen eigenen Deckel, sonst leert ein Bot den Tagesdeckel des ERP.
### 2.3 Drei Preisarten, vom ERP bestimmt
| Preisart | Anzeige | Knopf | Was entsteht |
|---|---|---|---|
| **Preis** | CHF 420.– inkl. MWST, Lieferung CHF 18.– | **Bestellen** | verbindliche Bestellung |
| **Richtpreis** | CHF 48'000.– bis 56'000.–, verbindlich ist die Offerte | **Besichtigung anfragen** | Anfrage mit den Angaben, danach Offerte |
| **Preis nach Besichtigung** | «Den Preis nennen wir nach der Besichtigung.» Dazu **zwei gebaute Beispiele mit Preis** | **Besichtigung anfragen** | dasselbe |

- Nie nur «Preis auf Anfrage». Die Forschung rät bei schwierigen Preisen zu typischen Fällen mit Preis (Q12, von 2006, der Grund gilt weiter).
- **Ein Preis muss stimmen:** wer Ware online bestellen lässt, muss den tatsächlich zu bezahlenden Preis in Franken zeigen; Versandkosten separat und gut sichtbar (Q13). «Versand laut Offerte» (Sortiment Fassung 2) geht darum bei «Bestellen» **nicht**.
- Firmen sehen darunter klein «CHF 388.53 ohne MWST». Kein Umschalter. Das Wort «Fixpreis» bleibt verboten. Es heisst einfach «Preis».
- E27 («kein Offerte anfordern als Ausweg») bleibt im Sinn: «Besichtigung anfragen» ist kein Ausweg, sondern der echte nächste Schritt. Bei einem Teil gibt es diesen Knopf nie.
### 2.4 Konfiguration: höchstens vier Wahlen
1. Eine Wahl steht nur da, wenn sie **Preis, Passung oder Lieferzeit** ändert. Alles andere entscheidet INEXXIO.
2. Jede Wahl hat **2 bis 4 Kacheln** mit Bild und Wort, eine ist vorgewählt («Meist gewählt», nur wenn es stimmt). Nie Klapplisten.
3. Preis und Lieferzeit rechnen **sofort** mit. Eine Wahl, die nicht geht, sagt warum. Immer eine Kachel **«Weiss ich nicht»**. Sie blockiert nie, sie wird unsere Frage.
4. Wiederkehrendes ist eine Wahl, kein eigenes Produkt: «Einmal | alle 6 Monate». Das Wort «Abo» allein bricht heute den Bau der Website ab (`check-site.mjs:56`); «regelmässig liefern» ist ohnehin klarer.
### 2.5 Warenkorb: ja, aber unsichtbar
- **«Bestellen» geht direkt** zur Bestellseite, ohne Halt. Dort steht «Noch etwas dazu?» mit passenden Teilen, ein Tippen fügt sie an.
- Zweiter, leiser Knopf: **«Auf die Liste»**. Erst dann erscheint oben ein Zeichen mit der Zahl. Wer nichts sammelt, sieht nie einen Korb.
- Die Liste liegt im Browser, ohne Preise (E62 bleibt). Eine Bestellung, eine Lieferung (E11 bleibt). Teile und Kran nie zusammen: ein Kran geht nicht auf die Liste.
### 2.6 Klicks, ehrlich gezählt
Gezählt ab der offenen Produktseite bis zur Zusage; jedes Tippen zählt, auch eine Wahl. Von Google oder QR landet man direkt dort; vom Menü her kommen 2 Klicks dazu.

| Fall | Klicks | Felder | Weg |
|---|---|---|---|
| Teil, mit Konto, auf Rechnung | **2** | 0 | Bestellen, Verbindlich bestellen |
| Teil nochmals (Konto oder Gerät) | **2** | 0 | Nochmal bestellen, Verbindlich bestellen |
| Teil, ohne Konto, Karte oder TWINT | **3** + Zahlung | 3 (Name, E-Mail, Adresse) | Bestellen, Adressvorschlag, Verbindlich bestellen; danach die Zahlung |
| Teil regelmässig, mit Konto | **3** | 0 | Takt, Bestellen, Verbindlich bestellen |
| Kran bis zur Anfrage | **6** | 4 (Name, E-Mail, Telefon, Standort) | 4 Wahlen, Besichtigung anfragen, Senden |
| Kran, Offerte annehmen | wie heute auf `/dokument` | 1 (Name) | gebaut; danach die Anzahlung |
| Service am Gerät (QR), mit Konto | **3** | 0 | Service, Was ist los, Senden |
| Service am Gerät, ohne Konto | **3** | 1 (Telefon) | dasselbe |

**Warum nicht 1 Klick?** Das Schweizer Recht verlangt, dass man erkennt, mit welchem Klick der Vertrag entsteht, Eingaben vorher korrigieren kann und sofort eine Bestätigung bekommt (Q14). Zwei Klicks erfüllen das sauber. Ein einziger spart 2 Sekunden und bringt Fehlbestellungen.
### 2.7 «Nur für Sie»
- **Gleiche Seite, gleicher Knopf**, oben eine Zeile «Für Muster Transport AG zusammengestellt, gültig bis 31. März».
- **Zwei Wege hinein:** über das Konto (Abschnitt «Für Sie») oder über einen Link in einer Mail aus dem ERP. Der Link ist unerratbar.
- **Wer sieht es:** die Person oder alle Personen der Firma (E12 bleibt). Ohne Recht antwortet die Seite wie bei einer Adresse, die es nicht gibt; sie verrät nichts. Nie im Index, nie in Suche, Feed oder KI-Listen.
- Ein persönlicher **Preis** auf ein allgemeines Produkt braucht keine zweite Seite: angemeldet steht «Ihr Preis».
- Ein ganzes Projekt («Kran Scheune Muster») ist dieselbe Seite mit Ihren Bildern, Ihrem 3D-Modell und der Offerte (E18 bleibt).
### 2.8 Nach dem Kauf: zwei Listen, eine Geräteseite
- Konto bekommt zuoberst **«Meine Geräte»** und **«Bestellungen»**. Heute hat es nur Angaben zur Person.
- **Die Geräteseite ist dieselbe Seite wie hinter dem QR**, mit drei Stufen:

| Wer | Sieht |
|---|---|
| Jeder, der scannt | Typ, Baujahr, Bild, Anleitung, Sicherheit, passende Teile mit Preis, Anrufen. **Kein** Name, Standort, Preis des Geräts, keine Papiere |
| Besitzer, angemeldet | dazu Bestellungen, Rechnungen, Erklärung, nächste Prüfung, Garantie, frühere Arbeiten |
| Personal | dazu ein Knopf «Im ERP öffnen» |

- «Ihre Bestellung» wächst aus `/dokument` (E39 bleibt): Stand in Worten («Bestellt, in Arbeit, unterwegs, geliefert»), der nächste Termin, die Papiere, **ein** Knopf für das, was jetzt nötig ist.
### 2.9 Vertrauen, Handy, Sprache, Telefon
- **Vertrauen mit prüfbaren Sätzen:** wer das Teil prüft (Name, Bild), Lieferzeit aus echten Läufen, «Nicht sicher? Wir prüfen vor dem Versand, ob es passt.» Keine Sterne, solange es keine echten Bewertungen gibt.
- **Im Stall:** Hauptknopf 56 px hoch und unten fest, alle Ziele mindestens 48 px mit Abstand (Norm: 24 px, streng 44 px, Q15; 56 px ist unsere Annahme für Handschuhe). Nichts nur mit Wischen oder Zoomen erreichbar. 3D lädt nur auf Tippen, sonst reicht das Netz in der Scheune nicht.
- **Barrierefrei:** Tastatur, Vorlesen, Kontrast; jedes Bild und jede Wahl hat Worte; das 3D-Modell hat immer die Teileliste daneben. Das deutsche Gesetz nimmt Kleinstunternehmen nur bei **Dienstleistungen** aus (Q16); ob wir darunterfallen, ist zu prüfen.
- **Sprache:** jedes Produkt in vier Sprachen, sonst wird es nicht veröffentlicht (E3, E13, E31 bleiben). Auch Bestellseite und Bestätigung sprechen sie.
- **Telefon gleichwertig:** auf jeder Seite «Lieber am Telefon? Nennen Sie die Nummer 100 482 251.» Das Büro legt **dieselbe Bestellung** an, der Kunde bekommt denselben Link «Ihre Bestellung». Der Knopf «Anrufen» steht nie im Kleingedruckten.
### 2.10 Skizze: Übersicht `/produkte`
1. **Kopf** (`StageHero`, Wort «Produkte»): **«Das richtige Teil. Schnell bei Ihnen.»**
2. **Suchfeld gross:** «Name, Nummer oder Foto». Darunter: «Die Nummer steht auf dem Schild an Ihrer Maschine.»
3. Angemeldet: **«Ihre Geräte»**, je Gerät eine Karte «Heukran, 2019. 14 passende Teile».
4. **Zwei Filter**, dann **Karten**: Bild, Name, ein Satz, Preis, «Ab Lager» oder «in etwa 3 Wochen». Die ganze Karte ist der Link.
5. Letzte Karte: **«Ihr Teil ist nicht dabei? Schicken Sie ein Foto.»** (Text gibt es schon.) **Kontakt** (`ContactSection`).
### 2.11 Skizze: Produktseite Teil
**Erster Bildschirm (Handy), ohne Scrollen:**
Bild gross | **Auslaufrinne** | «Hauptrinne am Trommelauslauf, schwenk- und klappbar.» | **Passend zu:** Liebherr HTM 904 (angemeldet: **«Passt zu Ihrem Fahrmischer 100 482 190»**, grüner Haken) | Wahl «Stahl | Kunststoff» | **CHF 420.– inkl. MWST** | «Ab Lager. Bei Ihnen am Freitag, 9. Januar. Lieferung CHF 18.–» | unten fest **[ Bestellen ]** und **[ Anrufen ]**
**Darunter sichtbar:**
1. «Passt es sicher?» Eine Masszeichnung mit drei Massen zum Nachmessen und «Foto schicken, wir prüfen vor dem Versand.» «Das brauchen Sie dazu»: 2 bis 3 Teile (Schrauben, Dichtung), je mit Haken, **nie vorangehakt**. «Einbau»: drei Bilder, dazu die Zeit («45 Minuten, zu zweit») oder «Wir bauen es ein».
**Ausgeklappt nur auf Tippen:** Technische Daten | 3D-Ansicht | Anleitung und Nachweise (PDF) | Ersetzt durch, frühere Nummern | Als PDF.
**Ersetzt:** die Seite bleibt, statt des Knopfs steht «Diese Rinne gibt es nicht mehr. Passend ist die neue.» mit einem Knopf dorthin. Keine stille Weiterleitung.
### 2.12 Skizze: Produktseite Kran
1. **Kopf** (`StageHero`): Bild oder Video | «Heukran mit Funk» | **«Sie stehen im Licht und sehen, was Sie greifen.»**
2. **«Ihr Kran in vier Fragen»**, links das Bild (ändert sich mit), rechts die Kacheln:
   Länge der Scheune (bis 20 m | bis 35 m | länger) | Last am Greifer (300 kg | 500 kg | mehr) | Dach (Holz | Stahl | Weiss ich nicht) | Greifer (mit | ohne)
3. Fest unten: **«Richtpreis CHF 48'000.– bis 56'000.–, montiert, inkl. MWST. In etwa 14 Wochen.»** **[ Besichtigung anfragen ]** Darunter klein: «Verbindlich ist die Offerte nach der Besichtigung.»
4. «Was drin ist»: 5 Punkte mit Haken. «Was dazukommen kann»: 3 ehrliche Punkte (Verstärkung im Dach, Stromanschluss, weite Anfahrt).
5. «So läuft es ab» (`SolutionPath`): Besichtigung, Offerte, Anzahlung, Bau, Montage und Übergabe mit Ihrer Geräteseite.
6. Zwei gebaute Anlagen mit Foto, Mass und **Preis**. Dann Fragen (`FaqStage`), Kontakt.
**Ausgeklappt:** Masse, 3D, Nachweise, Garantie, «Als PDF für die Bank oder die Familie». Ein Kran wird selten allein entschieden.
### 2.13 Skizze: Bestellseite `/bestellen`
Eine Seite, keine Schritte. Von oben:
1. **«Ihre Bestellung»**: Bild, Name, Wahl, Menge (− 1 +), Preis. «Noch etwas dazu?»
2. **Wohin?** Mit Konto eine Zeile und «ändern». Ohne Konto Name, E-Mail, Adresse (ein Suchfeld). Firma und andere Rechnungsadresse eingeklappt. «Schon ein Konto? Link per E-Mail.» Nie Pflicht.
3. **Zahlen:** Karte und TWINT | Rechnung (Regel siehe Entscheid 4). Freiwillig: «Bitte vor dem Versand prüfen, ob es passt» mit Gerätenummer oder Foto.
4. **Total CHF 438.– inkl. MWST und Lieferung.** AGB als Link im Satz, kein Häkchen. **[ Verbindlich bestellen ]**
Danach: **«Danke. Ihre Bestellung 100 482 377 ist bei uns.»** Was als Nächstes geschieht, wann, wer. Erst **hier** das Angebot «Konto anlegen? Ein Klick, ohne Passwort». Preis hat sich geändert: die Seite sagt es und fragt neu. Doppelt getippt oder Netz weg: eine Bestellung, nicht zwei.
### 2.14 Skizze: Geräteseite (QR)
1. **«Heukran 100 482 113»**, Bild, Baujahr. Zuoberst zwei gleich grosse Knöpfe: **[ Teil finden ]** **[ Er steht still: anrufen ]**
2. **Teile:** zuerst die sechs häufigsten Verschleissteile mit Bild und Preis; darunter «Im 3D-Modell zeigen» und «Alle Teile».
3. **Anleitung und Sicherheit**, je ein Tippen. **Service:** «Steht still | Prüfung | Etwas anderes», Foto freiwillig, Senden.
4. Angemeldet: nächste Prüfung, Bestellungen, Papiere. Nicht angemeldet, eine Zeile: «Ist das Ihr Gerät? Anmelden.»
## 3 Anknüpfung im Code (selbst nachgesehen)
| Gibt es | Wo |
|---|---|
| Karten, Köpfe, Wege, Fragen, Kontakt als Bausteine | `website/src/components/{PhotoCard,StageHero,ContactSection,FaqStage}.astro`, `spezial/SolutionPath.astro` |
| Teile-Katalog von Hand, ohne Preis, vier Teile, Felder «wie ein ERP-Artikel» | `website/src/config/catalog.mjs:1-60`, `components/PartCatalog.astro:20-41` |
| «Teil anfragen» und Kontodaten füllen das Formular vor | `website/src/scripts/form.ts:276-295` |
| Annehmen und Bezahlen über Link, ohne Konto | `backend/app/routers/public_documents.py:107,127`; Kartenzahlung **nur für eine Rechnung** `services/stripe_pay.py:169-188` |
| Nachfolger und Gültiges des Artikels | `backend/app/services/articles.py:93,223` |
| «Frei bei uns» als eine Ableitung | `backend/app/domain/piece.py:119`; Lieferzeit `services/leadtime.py:177-212` |
| Besitzer, «Enthält», Garantie am Stück | `backend/app/schemas/piece.py:90-127` |

| Fehlt | Bemerkung |
|---|---|
| Preis, Text, Bild, Sichtbarkeit am Artikel; öffentliche Leseroute | andere Papiere der Runde |
| `/produkte` und Produktseite | `check-site.mjs:598-615` verlangt jede Seite im Menü. Produkte brauchen die Ausnahme wie die Ratgeber-Artikel |
| `/bestellen` | gehört ins **Next-Frontend**, nicht in die Website: diese erlaubt nur eigene Skripte (`Base.astro:91`), Stripe und Anmeldung laufen dort nicht |
| «Meine Geräte», «Bestellungen» | `frontend/src/components/account/sections/` kennt nur Person, Sicherheit, Lohn, Unterschrift |
| Geräteseite, QR mit Adresse `id.inexxio.com` (E32) | Etikett trägt heute die nackte Nummer (`services/pieces.py:854-873`) |

**Eine Vorlage für öffentlich und persönlich (Vorschlag):** die Website baut je Sprache **eine** leere Produktseite; das Backend füllt sie und liefert `/produkte/…` aus, zwischengespeichert. Das Muster gibt es: Kopf und Fuss werden heute so ans ERP gegeben (`website/scripts/export-shell.mjs:9-10`). Gewinn: ein neues Produkt ist **in Minuten** online statt erst mit dem nächsten Release, und «Nur für Sie» ist wirklich dieselbe Seite.
## 4 Woran der Inhaber nicht gedacht hat
1. **Der Engpass ist «passt es?», nicht der Klick.** Eine falsche Rinne kostet mehr als zehn gesparte Klicks bringen.
2. **Der Käufer ist oft nicht der Finder.** Der Fahrer steht am Fahrzeug, das Büro bezahlt. Darum ein Knopf «An Büro schicken»: teilt die Bestellseite mit allem darin.
3. **Gebraucht verkauft:** der neue Besitzer scannt. Er braucht «Gerät übernehmen», wir prüfen und bestätigen. Bis dahin sieht er nur die erste Stufe.
4. **Fremde Marken:** heikel. Es heisst «passend zu», nie so, als wäre es deren Teil. Fachprüfung nötig.
5. **Lange Lieferzeit ist kein Makel, eine falsche schon.** Ohne genügend echte Läufe steht «Termin nennen wir am nächsten Arbeitstag», keine Zahl.
6. **Zwei gleiche Listen verhindern:** `catalog.mjs` muss am Tag der ersten Produktseite weg, sonst pflegen wir doppelt. **Leere Zustände:** «Ab Lager» ohne Zähler, sonst liest die Konkurrenz mit.
7. **Die Zahlen von heute** (85 Schweizer Besuche in 33 Tagen) erlauben keine A/B-Tests. Besser: fünf Kunden am Handy zuschauen, je 20 Minuten.
## 5 Entscheide
| Nr. | Frage | Varianten | Empfehlung |
|---|---|---|---|
| 1 | Menüpunkt «Produkte» | a sofort, b ab 10 vollständigen Produkten, c nur Symbol | **b** |
| 2 | Direkt bestellen von Anfang an? | a nur Liste mit Anfrage (Sortiment Fassung 2), b direkt für Teile mit Preis, geprüft und an Lager, c für alles | **b**, mit wenigen Teilen. Die Anfrage bleibt der Weg für alles andere |
| 3 | Richtpreis für Krane öffentlich? | a Spanne zeigen, b nur gebaute Beispiele mit Preis, c gar nichts | **a**, wo wir mindestens drei Anlagen nachgerechnet haben, sonst **b** |
| 4 | Rechnung für Neukunden? | a für alle, b nur wer schon einmal bezahlt hat, sonst Karte oder TWINT, c nie | **b** |
| 5 | «Passt es nicht, nehmen wir es zurück»? | a versprechen (unbenutzt, 30 Tage), b nur wenn wir die Passung geprüft haben, c nicht | **b** |
| 6 | Wie kommen Seiten online? | a Backend füllt eine Vorlage, sofort, b beim Bau der Website, erst mit Release, c gemischt | **a**; fällt das Backend aus, bleibt nur der Zwischenspeicher. Vor dem Bau messen |
| 7 | Warenkorb | a unsichtbar bis zum zweiten Teil, b immer sichtbar, c keiner | **a** |
## 6 Was bewusst nicht
Kein 1-Klick-Kauf | kein Kontozwang | kein Freischalten wie bei Liebherr | keine Kategorieseiten neben den Bereichen | kein Konfigurator mit mehr als vier Fragen | kein verbindlicher Onlinekauf eines Krans | keine App | kein Chatfenster | keine Sterne, Uhren («nur noch 2 Stunden») oder vorangehakte Zusätze | kein Umschalter netto und brutto | keine Gutscheincodes.
## 7 Risiken und wo ich unsicher bin
- **Bestellen braucht den Ablauf im ERP.** Offerten und Rechnungen stellt heute nur ein Mensch mit «Büro» (`domain/policy.py:66`), Karte geht nur auf eine Rechnung. «Verbindlich bestellen» und sofort zahlen braucht dort eine Lösung (E54, E58 widersprechen sich hier). Ohne sie ist mein Weg nur eine schöne Anfrage. Papier «Ablauf» muss das lösen.
- **Entscheid 6 a** hängt an Cloud Run mit mindestens 0 Instanzen; der erste Aufruf kann langsam sein. Verhalten des Zwischenspeichers von Firebase nicht gemessen.
- Teslas Seite sperrt den Abruf; Q4 stammt aus der Zusammenfassung der Suche. Heutige Klicks bei Tesla habe ich **nicht** selbst gezählt.
- Der Platz im Kopf für einen sechsten Punkt (dazu «ERP» für Personal) bei 1200 px ist nicht gemessen, besonders nicht auf Französisch.
- Verkauf in die EU verlangt mehr (Beschriftung des Knopfs, Widerruf, Belehrung). Nicht vertieft. Start nur Schweiz und Liechtenstein. Ob die Preisregeln gegenüber reinen Firmenkunden gelten, sagt die Quelle nicht. Brutto zeigen ist sicher.
## 8 Was das klickbare Bild zeigen muss
1. `/produkte` am Handy und am Rechner, mit Suche nach Name **und** Gerätenummer, dazu «nichts gefunden».
2. Teil: einmal fremd, einmal angemeldet («passt zu Ihrem …»), einmal «ersetzt».
3. Bestellseite mit und ohne Konto, dazu die Danke-Seite. **Ein Zähler zeigt Klicks und Felder mit**, damit man die Zahlen aus 2.6 selbst nachprüft.
4. Kran mit vier Fragen und mitlaufendem Richtpreis, auch mit «Weiss ich nicht». «Nur für Sie» als dieselbe Seite: Umschalter öffentlich | für Muster Transport AG.
5. Geräteseite mit Umschalter Fremder | Besitzer | Personal, und das Konto mit «Meine Geräte» und «Bestellungen».
## Quellen (alle abgerufen am 23.12.2026)
Q1 [Next Big Idea Club, Auszug McNeill «The Algorithm»](https://nextbigideaclub.com/magazine/tesla-proven-formula-business-hypergrowth-bookbite/59449/) | Q2 [Podcast 3 Takeaways 294, McNeill (nur Suchauszug; er sagt dort «60»)](https://pod.wave.co/podcast/3-takeaways/the-secret-system-behind-tesla-spacex-and-radical-innovation-294) | Q3 [Texas Border Business, 1.6.2026](https://texasborderbusiness.com/elon-musk-saw-the-dominos-app-and-couldnt-believe-tesla-needed-64-clicks-to-sell-a-car/) | Q4 [Tesla, Ordering (nur Suchauszug)](https://www.tesla.com/support/ordering) | Q5 [Wikipedia, 1-Click](https://en.wikipedia.org/wiki/1-Click) | Q6 [Liebherr, Parts Assistant](https://www.liebherr.com/en-az/n/part-identification-and-ordering-in-seconds-259968-6368810), Konto: [Kundenmagazin (nur Suchauszug)](https://www.liebherr.com/en-us/mobile-and-crawler-cranes/lwe/customer-magazine/all-about-cranes/myliebherr_customer_portal_1-4407614) Q7 [Trumpf, Easy Order](https://www.trumpf.com/en_US/newsroom/local-press-releases/press-release-detail-page/release/trumpf-harnesses-ai-to-help-customers-order-spare-parts-faster/) | Q8 [KA-Cranes, SSK III](https://ka-cranes.com/en/pillar-jib-crane/pillar-jib-crane-ssk-iii/) | Q9 [BKL Krankonfigurator](https://www.bkl.de/en/crane-configurator/) | Q10 [Baymard, Formularfelder](https://baymard.com/blog/checkout-flow-average-form-fields) | Q11 [Baymard, Delayed Account Creation, 19 % (nur Suchauszug)](https://baymard.com/research-articles/delayed-account-creation) | Q12 [NN/g, Preise für typische Fälle](https://www.nngroup.com/articles/show-prices-for-common-scenarios/) Q13 [SECO, FAQ Preisbekanntgabe](https://www.seco.admin.ch/de/faq-pbv) | Q14 [SECO, Onlinehandel, Art. 3 Abs. 1 lit. s UWG](https://www.seco.admin.ch/de/onlinehandel) | Q15 [W3C, WCAG 2.2 Zielgrösse (nur Suchauszug)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | Q16 [BFSG § 3](https://www.gesetze-im-internet.de/bfsg/__3.html)
