# 3 | Ersatzteile, digitaler Zwilling, QR (Expertenrunde «Produkte», 23.12.2026)
Quellen in eckigen Klammern, Liste am Schluss, alle abgerufen am 23.12.2026. «Annahme» heisst: nicht belegt.
## 1 Kernaussage
1. **Die Teileliste ist der Zwilling, nicht das 3D-Modell.** Bild, Zeichnung und 3D sind nur drei Arten, auf dieselbe Zeile zu tippen; wer mit 3D beginnt, hat ein schönes Bild ohne bestellbares Teil.
2. **Der grösste Nutzen kommt zuerst vom Schild:** QR am Kran, eine Geräteseite, «Teil anfragen» mit Foto. Das Gerät ist damit schon bekannt, und das ist die halbe Teilefindung.
3. **3D zeigen wir selbst**, exportiert aus Onshape. Live einbetten geht nicht: Onshape verbietet es technisch (gemessen, siehe 2.6).
## 2 Konzept
### 2.1 Eine Teileliste je Artikel-Fassung
Neues Feld `parts` im Inhalt der Fassung. Je Zeile:

| Feld | Bedeutung |
|---|---|
| `pos` | Positionsnummer («12»), in der Fassung eindeutig. Der gemeinsame Schlüssel für Liste, Bild und 3D. |
| `article` | Artikelnummer des Teils |
| `quantity` | wie oft im Gerät |
| `with` | freiwillig: «immer zusammen mit» Position … (Rolle mit Dichtung) |
| `source` | aus Onshape: Dokument, Reiter, Teil, Einbauorte. Von Hand angelegt: leer. |

**Mehrere Ebenen brauchen kein eigenes Feld.** Der Rollenträger ist selbst ein Artikel mit eigener Teileliste. Kran → Rollenträger → Rolle ergibt sich beim Lesen. Kein Kreis, höchstens sechs Ebenen. **Das Bild mit Punkten** (`pictures`): ein Dokument, je Punkt eine Position und eine Stelle im Bild.
**Kein zweites «Womit».** «Womit» in der Vorlage sagt, was wir beim Bauen verbrauchen (auch Farbe und Schweissdraht). Die Teileliste sagt, was man am fertigen Gerät ersetzen kann. Das ERP zeigt Unterschiede als Hinweis, nie als Sperre.
### 2.2 Was ist wählbar? Eine Regel
**Ob ein Teil verkauft wird, steht nur am Artikel** (Abschnitt «Verkauf»). Die Zeile sagt nur, dass es im Gerät steckt. Daraus folgt:

> Ein Klick wählt das kleinste Teil unter dem Finger, das wir verkaufen. Verkaufen wir es nicht, wählt er die nächstgrössere Baugruppe, die wir verkaufen. Gibt es keine, wird es eine Anfrage mit genau diesem Teil.

Rechts steht immer der Weg nach oben: «Rolle | **ganzer Rollenträger** | Fahrwerk».

| Fall | Was der Kunde sieht |
|---|---|
| **Schraube, Mutter, Normteil** | Die Zeile nennt die Norm («M16 × 60, 10.9, verzinkt»), damit der Mechaniker sie selbst kaufen kann. Bestellbar nur im Set. Klick auf die Schraube wählt das Set bzw. die Baugruppe. |
| **Rolle** | einzeln bestellbar; «Dichtung dazu» ist vorgewählt (`with`) |
| **Rollenträger** | eigene Zeile, «ganze Baugruppe»; darin «enthält: 2 Rollen, 1 Achse …» |
| **Verschleissset** | ein gewöhnlicher Artikel mit eigener Teileliste. «Auch im Set 100000xxx» ist abgeleitet. Kein Sonderfall im Code. |
| **Zukaufteil (Motor)** | unser Artikel mit Hersteller und Herstellernummer. Den ganzen Motor verkaufen wir; für das Innenleben zeigt die Seite die Herstellernummer, die Motornummer und den Weg zum Hersteller. Deutz sucht selbst über die Motornummer [6]. |
| **Sicherheitsrelevant** (Seil, Haken, Bremse; Feld `safety` gibt es) | bestellbar, mit klarem Satz: Einbau durch eine Fachperson, danach Prüfung. Daneben «Einbau durch uns». |
| **Nicht verkäuflich** (Tragrahmen) | im Bild grau, Klick führt zur Anfrage |
| **Sonderanfertigung** | eigener Artikel, sichtbar nur am Gerät dieses Kunden |
### 2.3 Ersetzte Teile: Vorsicht, hier liegt eine Falle
«Ersetzt durch» heisst im ERP heute: Das neue Teil passt **nicht** überall (R20, «Nein», auch «unsicher»). Eine neue Fassung derselben Nummer heisst: passt überall. Daraus folgt für Ersatzteile:
- **Neue Fassung, gleiche Nummer:** der Kunde bekommt immer die gültige. Er merkt nichts, ausser einem Satz im Datenblatt.
- **Neue Nummer:** darf **nie von selbst** in ein altes Gerät vorgeschlagen werden. Der neue Artikel braucht eine Angabe **«Als Ersatz in alte Geräte?»**: Ja | mit Umbausatz (Artikel) | Nein | noch prüfen. Vorgabe «noch prüfen» = Anfrage.

E8 der alten Akte («neuer Artikel wird verkauft») gilt für Neukauf; für Ersatzteile muss sie so ergänzt werden.
### 2.4 Geräte ohne Modell und ohne Daten
- **Fahrmischer anderer Marken:** ein Artikel je Gerätetyp («Fahrmischer 9 m³, Marke, Typ»), nur mit Teileliste, nie verkauft. «Passt zu» am Verschleissteil ist die Umkehrung dieser Listen. Es wird nirgends doppelt gepflegt.
- **Alte HS-Steiner-Krane:** ein Artikel «Bestandskran HS Steiner» ohne Teileliste, je Kran ein Stück mit Herkunft «vom Kunden». Die Liste **wächst von selbst**: Was wir je dorthin geliefert, dort ein- oder ausgebaut haben, steht unter «Für dieses Gerät schon geliefert». Dazu Fotos des Typenschilds. Niemand zeichnet 20 Jahre nach.
- **Keine fremden Explosionszeichnungen** abzeichnen oder scannen (Annahme: Urheberrecht des Herstellers). Eigene Fotos mit Punkten genügen.
### 2.5 Zwilling: wie konstruiert und wie gebaut

| | Artikel-Fassung (wie konstruiert) | Stück (wie gebaut, wie heute) |
|---|---|---|
| Woher | Teileliste, Onshape | «Enthält» aus gescannten Entnahmen, «Ausgebaut» |
| Heute da | nur Merkmale und ein Teil als STEP | ja: Stück, Menge, Auftrag, Zeitpunkt, Los |
| Fehlt | Teileliste, Bild, 3D | die **Position** (welche von vier Rollen), der **Tausch** |

**Die Geräteseite legt beide übereinander:** Grundlage ist die Teileliste der Fassung, nach der das Stück entstand. Kennt das Stück an einer Zeile ein echtes Teil, steht dessen Nummer und Datum daneben («Rolle, getauscht am 4. März 2028»). Fehlt es, steht nur der Artikel. Nie so tun, als wüssten wir es.

**Der Tausch als eine Handlung** fehlt und ist der Schlüssel, dass der Zwilling nicht veraltet. Heute nimmt ein Schritt nur Material, das die Vorlage plant. Im Service weiss man es vorher nicht. Neu am Auftrag: «Teil getauscht» | altes Teil (aus der Liste oder unbekannt) | neues Teil scannen | Position freiwillig. Dahinter die beiden bestehenden Tatsachen Entnahme und Ausbau.

**Baut der Kunde selbst ein:** Die Bestellung kennt das Gerät. Nach der Lieferung steht dort «geliefert, Einbau nicht bestätigt», der Kunde tippt «eingebaut». Das ist seine Aussage und so gekennzeichnet, nicht unser Prüfnachweis.
### 2.6 3D: exportieren, nicht einbetten
**Live einbetten scheidet aus.** Die Antwort von `cad.onshape.com` trägt `X-Frame-Options: SAMEORIGIN` und erlaubt als Rahmen nur Onshape- und PTC-Adressen (selbst gemessen). Ein Mitarbeiter von Onshape bestätigt es [1]. Ein geteilter Link geht ohne Anmeldung auf [2], zeigt aber das echte Modell in fremder Oberfläche ohne Bestellknopf.

**Der Weg:**
1. Die Person fügt am Artikel den Link der **Baugruppe** ein, in einer festen Version (wie heute beim Teil).
2. Der Server holt Aufbau, Stückliste und Lagen: Die Stückliste nennt je Zeile Menge, Teilenummer und ihre Einbauorte (`relatedOccurrences`), der Aufbau je Einbauort die absolute Lage [3][4]. Damit ist «dieses Netz = diese Zeile» gerechnet, nicht geraten.
3. **Zuordnen zum Artikel:** zuerst über Dokument, Reiter und Teil, die wir am Artikel schon speichern; dann über die Teilenummer. **Grund:** Unsere Nummer wird erst nach der Freigabe in den Arbeitsstand geschrieben. In der Version, die wir lesen, steht sie also oft noch nicht.
4. Was keinen Artikel hat, ist eine Lücke in der Liste: «Artikel wählen | weglassen | Normteil». Vorgeschlagen wird, übernommen von einer Person.
5. Onshape liefert **glTF** und **fertige Bilder**, auch in seiner Explosionsansicht [4]. Das Bild ist die Explosionszeichnung, ohne dass jemand sie zeichnet.

**Offen, vor dem Bau einen halben Tag prüfen:** Ob Onshape im glTF der Baugruppe die Teile so benennt, dass man sie den Einbauorten zuordnen kann, ist nicht dokumentiert. Wenn nicht, holen wir jedes verschiedene Teil einzeln und setzen es mit der bekannten Lage selbst zusammen. Das geht sicher, kostet aber je Teil einen Abruf.

**Format und Grösse:** glTF (GLB), gepackt mit Meshopt. Gemessen mit einer kleinen Testbaugruppe (18 Teile, 5'040 Dreiecke): 192 kB roh, 39 kB gepackt; je nach Teil 4 bis 8 Bytes je Dreieck. Hochgerechnet: Kran mit 150'000 Dreiecken 0.6 bis 1.2 MB (Annahme, am echten Kran messen). Entpacker 25 kB, Three.js 171 kB übertragen. Der heutige ERP-Betrachter lädt dagegen 7.6 MB OpenCascade (3.1 MB übertragen); er bleibt im ERP und geht nie auf die Website.
**Wer rechnet:** Onshape macht die Dreiecke. Vereinfachen und packen läuft einmal im Browser der Person, die importiert (wie OpenCascade heute). Kein neuer Dienst.
**Grenzen:** höchstens 150'000 Dreiecke, 1.5 MB, geladen erst beim Antippen von «3D». Vorher steht das Bild.

**Kosten:** Onshape zählt im Jahr je Person 2'500 Abrufe (Standard), 5'000 (Professional) oder 10'000 (Enterprise); danach wird abgewiesen [5]. Aufbau, Stückliste, Bilder und ein Export: rund 10 bis 30 Abrufe je Baugruppe. Teil für Teil bei 80 verschiedenen Teilen: rund 160 bis 250 (beides Schätzung). Der heutige Import fragt je Teil zwei Mal nach (Hüllmass, Gewicht); bei Baugruppen muss das weg. Ein Kunde löst **nie** einen Abruf aus. Lizenzgebühren: keine zusätzlichen.

**Konstruktionswissen schützen, ehrlich:** Was der Browser zeichnet, kann jemand herunterladen und messen. Verkleinern hilft wenig: Ein bekanntes Mass genügt zum Zurückrechnen. Darum:
- Nur zeigen, was man an der Maschine von aussen auch messen könnte. Innenleben, Schweissvorbereitung, Passungen und Toleranzen fallen beim Import weg.
- STEP und die Masse daraus gehen nie hinaus. Das Netz ist grob (gerundete Kanten statt Radien).
- **Öffentliche Produktseite: Bilder und ein grobes Modell der Hülle.** Das Modell mit Teilen gibt es nur an der Geräteseite, für den angemeldeten Besitzer und wen er freigibt.
### 2.7 Der QR und das Schild
**Adresse:** `https://id.inexxio.com/100000825/k7m2q9wx`. Das ist E32, ergänzt um acht zufällige Zeichen.
- **Warum:** Unsere Nummern laufen fortlaufend. Ohne Zusatz blättert jeder durch alle Geräte aller Kunden. Der Zusatz steht hinter «/», nicht hinter «-»: Ein Strich heisst bei uns Fassung (R4).
- **Zufällig und gespeichert, nicht aus einem Schlüssel gerechnet.** Wird der Schlüssel je gewechselt, wären sonst alle Schilder wertlos. Ein Schild lässt sich ersetzen, ein kopiertes sperren.
- **Nur die Nummer eingetippt:** immer dieselbe neutrale Seite («Code vom Schild eingeben, anmelden oder anrufen»), auch wenn es die Nummer nicht gibt.
- **Grösse:** Der Code hat gleich viele Felder wie ohne Zusatz (29 × 29, gerechnet). Auf 26 mm sind das 0.8 mm je Feld, auf 20 mm noch 0.5 mm.
- **Norm:** IEC 61406 beschreibt genau das: eine weltweit eindeutige Adresse auf dem Schild als QR oder NFC [7]. GS1 Digital Link baut auf GS1-Nummern auf (Mitgliedschaft mit Gebühr: Annahme) und lohnt erst im Handel; E16 bleibt. NFC später, dieselbe Adresse.

**Wer sieht was:**

| | Ohne Code | Mit Code (steht am Gerät) | Besitzer (angemeldet) | Freigegebener Techniker | Personal |
|---|---|---|---|---|---|
| Typ, Bild, Baujahr, Nummer | nein | ja | ja | ja | ja |
| Anleitung, Sicherheit, Störung melden, Anrufen | nein | ja | ja | ja | ja |
| Teileliste, Bild mit Punkten, anfragen | nein | ja | ja | ja | ja |
| 3D mit Teilen, Prüfberichte, getauschte Teile | nein | nein | ja | ja | ja |
| Eigene Preise, Bestellungen, Rechnungen | nein | nein | ja | nein | ja |
| Name und Standort des Besitzers | nein | **nie** | ja | ja | ja |

- **Techniker:** Der Besitzer gibt eine Person frei, für dieses Gerät, jederzeit entziehbar. Bestellt der Techniker, bestellt und zahlt er selbst; für den Besitzer nur, wenn dieser es bestätigt.
- **Personal:** dieselbe Seite, oben «Im ERP öffnen». Der Scan im ERP bleibt unverändert: Er liest die Nummer schon heute aus einer Adresse, alte Etiketten gelten weiter.
- **Besitzerwechsel:** Der neue Besitzer scannt und tippt «Gehört jetzt mir». Das wird eine Nachricht im ERP, eine Person bestätigt. Der Neue sieht die Technik (Teile, Prüfungen), **nie** Namen, Preise und Papiere des Vorgängers. Freigaben des Alten enden.
- **Verschrottet oder zurückgerufen:** steht gross zuoberst. Bei einem fehlerhaften Los finden wir über «Wo steckt das Los» jedes Gerät und können jeden Besitzer anschreiben.

**Das Schild (20 Jahre):** Maschine: Metallschild mit QR, Nummer in Klarschrift und Telefon. Ein Hersteller nennt für Metalphoto-Aluminium 20 Jahre und mehr im Freien, für einfach gelasertes DuraBlack nur 8 bis 10 [8] (Angaben der Verkäufer). Kleine Teile: Folie. Ein zweites Schild gehört ins Kranbuch. **Die Adresse ist ein Versprechen:** Domain gesperrt, automatisch verlängert, die Form ändert sich nie; dahinter darf alles wechseln.
**Komponenten (Motor):** ein eigenes Stück mit eigenem Schild **neben** dem Schild des Herstellers. Nur was einzeln verfolgt oder getauscht wird. Rolle und Schraube bekommen keines.
### 2.8 Der Weg des Kunden, ohne 3D
Scannen → Geräteseite → drei Wege nebeneinander: **Foto machen | Liste (Verschleiss zuerst) | Bild mit Punkten** → Teil → «In die Bestellung» oder «Anfragen». Gerät und Position reisen mit. Ziel: unter 30 Sekunden bis zum Teil.
**Foto:** Die KI vergleicht nur mit den 10 bis 60 Zeilen **dieses** Geräts und zeigt höchstens drei Vorschläge; gewählt wird vom Menschen. Unsicher heisst «Wir schauen es an», mit Foto und Gerät schon in der Anfrage. Liebherr macht es seit 2026 gleich: Foto, Text, QR oder Nummer, danach Abgleich mit dem Katalog zur Seriennummer [9]. Auch John Deere filtert auf die Seriennummer [10]. **Beide beginnen beim Gerät, nicht beim 3D.**
### 2.9 Reihenfolge, je mit Auslöser

| Stufe | Was | Auslöser |
|---|---|---|
| **A** | Schild mit Code, Geräteseite, «Teil anfragen» mit Foto, «schon geliefert», Anleitung | jetzt; braucht nur Stücke |
| **B** | Teileliste, Bild mit Punkten, Regel 2.2. Start: Fahrmischer-Verschleissteile und **ein** Kran | 20 gepflegte Teile mit Preis |
| **C** | Import der Baugruppe aus Onshape (Liste und Bild), Tausch im Service | der erste neue Kran, der so gebaut wird |
| **D** | 3D auf der Geräteseite | die Teileliste dieses Krans ist vollständig |
## 3 Anknüpfung im Code

| Gibt es | Wo |
|---|---|
| Baugruppe wird abgewiesen (hier ansetzen); Export mit Warten; Nummer ans Teil im **Arbeitsstand** | `backend/app/services/onshape.py:144`, `:163`, `:208` |
| Link, Version und Teil je Fassung; Felder des Inhalts; «ersetzt» | `domain/article.py:65`, `:55`; `models/process.py:78` |
| Stückliste aus einer Baugruppen-STEP (Name und Anzahl, ohne Lage) | `domain/step.py:243` |
| «Enthält», «Steckt in», «Wo steckt das Los»; Ausbau mit Nummer | `services/uses.py:401`, `:389`, `:410`; `services/removals.py:51`, `:84` |
| Ein Schritt nimmt nur **geplantes** Material (`uses` der Vorlage) | `services/uses.py:150` |
| Wem ein Stück gehört (abgeleitet aus Position, Ausbau, Herkunft) | `routers/pieces.py:97` |
| Etikett 62 × 29 mm, QR = nackte Nummer | `services/pieces.py:854`, `services/articles.py:492`, `services/qrbill.py:96` |
| Scan liest die Nummer auch aus einer Adresse | `frontend/src/lib/scan.ts:13`, `:16` |
| 3D-Szene ohne React, mit Treffer unter dem Zeiger (für Masse, nicht für Teile); Körper verliert heute die Namen | `frontend/src/lib/model-scene.ts`, `lib/model.ts` (`readBody`) |
| Muster für öffentliche Tür: Token, Bremse, Schloss | `routers/public_documents.py`, `services/visitor.py:75`, `services/mail_link.py:55` |
| Dokumente sieht nur das Personal | `services/access.py:33` |

**Fehlt:** Teileliste an der Fassung | Bild mit Punkten | «Verkauf» am Artikel | Hersteller und Herstellernummer | Seriennummer des Herstellers am Stück (heute nur «Los») | «Als Ersatz in alte Geräte?» | Tabelle der Schilder (Stück, Code, gesperrt) | Besitzerwechsel und Freigaben | Tausch im Service | Gerät an der Bestellposition (heute nur beim Garantiefall) | Dokumente «für den Kunden sichtbar» | Unteradresse `id.` und öffentliche Route.
**Kleiner Befund:** Der weisse Rand um den QR ist zwei Felder breit (`qrbill.py:101`); üblich sind vier. Am Metallschild vorsehen.
## 4 Woran der Inhaber nicht gedacht hat
1. **Die digitale Anleitung braucht das Schild ohnehin.** Ab 20.1.2027 verlangt die Maschinenverordnung bei digitaler Anleitung: Hinweis auf der Maschine, druckbar und speicherbar, online über die erwartete Lebensdauer und mindestens zehn Jahre ab dem Inverkehrbringen [11]. Auf Verlangen beim Kauf Papier. Darum steht die Anleitung **ohne Anmeldung** hinter dem Code.
2. **Die Anleitung gehört zur Fassung des Geräts.** Eine neue Anleitung darf die alte am alten Kran nicht verdrängen.
3. **Falsches Teil an einem Kran ist ein Haftungsthema**, nicht nur eine Rücksendung. Darum «noch prüfen» als Vorgabe.
4. **Kein Netz im Stall:** Nummer und Telefon müssen auf dem Schild lesbar sein.
5. **Wann ist es da, und wer baut es ein?** Neben dem Teil: Lieferzeit und «Einbau durch INEXXIO». Der Einbau ist oft das bessere Geschäft.
6. **Lebensende:** Können wir ein Teil nicht mehr liefern, sagt die Seite, was stattdessen geht. Wie lange wir Teile zusagen, ist ein Verkaufsargument und ein Versprechen.
7. **Störung melden** am Schild bringt wohl mehr Aufträge als der Teilekauf (Annahme). **Erinnerung an den Service:** Die Fristen am Stück gibt es schon; der Besitzer sieht sie heute nirgends.
## 5 Entscheide des Inhabers
1. **Adresse (ändert E32):** a) nur Nummer | **b) Nummer und Zufallscode** | c) nur Zufallscode. *b:* lesbar und nicht zu erraten.
2. **Was sieht, wer nur scannt?** a) nur Kontakt | **b) Anleitung und Teile, nie Besitzer und Geschichte** | c) alles.
3. **Feinheit:** a) nur Baugruppen | **b) kleinste verkaufte Einheit, dazu immer die ganze Baugruppe** | c) jede Schraube.
4. **3D:** a) ab sofort | **b) erst mit vollständiger Teileliste, nur für den Besitzer** | c) nie.
5. **Bestehende Krane:** a) nur neue | **b) bei jedem Servicebesuch Schild und Fotos** | c) alle in einer Aktion.
6. **Ersetzte Teile:** a) automatisch das neue | **b) nur mit ausdrücklichem Ja, sonst Anfrage.** Ergänzt E8.
7. **Wie lange liefern wir Ersatzteile?** a) keine Zusage | **b) zehn Jahre, wo wir es selbst bauen** | c) auf Lebenszeit. Preis und Risiko gehören zu ihm.
## 6 Was bewusst nicht
Kein Katalogsystem von aussen. Keine App. Kein Live-Onshape. Kein automatisches Umhängen auf Nachfolger. Keine Position als Pflicht. Kein 3D-Scan alter Krane. Keine Betriebsdaten vom Kran (später). Keine Schilder auf Kleinteilen. Keine KI, die ein Teil selbst bestellt.
## 7 Risiken und Unsicheres
- **Die Pflege ist das grösste Risiko.** Heute stehen 0 Artikel in der Produktion. Ohne jemanden, der 20 Teile sauber anlegt, bleibt alles leer. Eine leere Liste zeigt die Seite nie; dann steht dort «Foto schicken».
- **Zielkonflikt:** Das schöne 3D ist das Herzensthema, der Nutzen je Franken liegt bei A und B. Ich empfehle, 3D an einem Vorzeigekran zu zeigen, nicht überall.
- **Zielkonflikt Schutz und Erlebnis:** Je feiner das Modell, desto mehr verrät es.
- Nicht geprüft: Welchen Onshape-Plan wir haben; ob ein Teil über Versionen immer dieselbe Kennung behält (der Code nimmt es an); wie Onshape glTF-Teile benennt; ob Firebase Hosting `id.` sauber weiterleitet; Recht an fremden Marken und Zeichnungen; Wortlaut von Art. 10 Abs. 7 nur über den Kommentar der tekom gelesen, nicht im Amtsblatt. Der Hinweis bei Liebherr auf QR nennt nicht, wo der Code klebt.
## 8 Klickbares Bild
1. **Schild** am Kran → Handy → Geräteseite, umschaltbar: Fremder | mit Code | Besitzer | Techniker | Personal.
2. **Bild mit Punkten und Liste:** Tippen auf Schraube, Rolle, Rollenträger zeigt die Regel aus 2.2, daneben «ganze Baugruppe».
3. **Dasselbe in 3D** mit Schieber «auseinander»; dieselbe Zeile leuchtet auf.
4. **Foto → drei Vorschläge → Bestellung**, dazu der Fall «Wir schauen es an».
5. **Alter HS-Steiner-Kran** ohne Modell: Fotos, «schon geliefert», «Teil anfragen».
6. **ERP:** Teileliste an der Fassung mit Lücken nach dem Import; «Teil getauscht» am Auftrag; das Stück mit «gebaut | getauscht».
## Quellen (abgerufen 23.12.2026)
[1] forum.onshape.com/discussion/22015 (Okt. 2023), dazu eigene Abfrage der Kopfzeilen von cad.onshape.com | [2] cad.onshape.com/help/Content/Collaboration/share_documents.htm | [3] onshape-public.github.io/docs/api-adv/assemblies | [4] cad.onshape.com/api/v10/openapi (`…/bom`, `…/explodedviews`, `…/shadedviews`, `…/export/gltf`) und onshape-public.github.io/docs/api-adv/translation | [5] onshape-public.github.io/docs/auth/limits | [6] deutz.com/en/parts-service/service-portal-shop, serviceportal.deutz.com (Suchauszug) | [7] IEC 61406-1:2022, Vorschau vde-verlag.de; GS1: ref.gs1.org/standards/digital-link/uri-syntax | [8] mpofcinci.com/metalphoto; troteclaser.com (DuraBlack, Juli 2023) (Suchauszug) | [9] liebherr.com/cs-cz/n/part-identification-and-ordering-in-seconds-259968-3736502 (21.5.2026); liebherr.com, «Spare parts catalog» | [10] deere.com/en/parts-and-service/parts/partslookup-faq (Suchauszug) | [11] tekom, «New Machinery Regulation», 2/2023, S. 14–18
