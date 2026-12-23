# 6 | Bilder, Inhalte, Pflege

> Art Director und Produktdaten, 23.12.2026. Alle Webquellen (Q…) am 23.12.2026 abgerufen, Liste am Ende. «Annahme» heisst: nicht belegt.
## 1 Kernaussage
1. **Das Produkt im Bild bleibt immer das fotografierte.** Wir stellen es frei und setzen es auf einen festen, kühlgrauen Grund. Eine KI, die das Produkt neu malt, kommt für Katalogbilder nicht zum Einsatz.
2. **Einmal pflegen, fünfmal nutzen.** Acht Pflichtangaben am Artikel ergeben Karte, Produktseite, Google, Datenblatt und Offerte. Das meiste ist abgeleitet oder von der KI vorgeschlagen, ein Mensch gibt mit einem Knopf frei.
3. **Teuer ist die Zeit, nicht die KI.** 1000 Artikel kosten rund CHF 50 an Technik, aber etwa 120 Stunden Arbeit. Darum zuerst die 30 bis 50 Teile, die wirklich verkauft werden.
## 2 Konzept
### 2.1 Was gepflegt wird
**Regel: Die Fassung sagt, was das Teil IST. «Verkauf» sagt, wie wir es ZEIGEN und anbieten.** So bleibt E10, und eine Textänderung braucht nie eine neue Fassung.

| Angabe | Pflicht | Wer füllt | Lebt in | Erscheint |
|---|---|---|---|---|
| Titel (bis 60 Zeichen) | ja | vorbelegt aus dem Namen der Fassung | Verkauf | überall |
| Ein Satz (bis 140) | ja | KI schlägt vor | Verkauf | Karte, Seite, Google, Offerte |
| Hauptbild | ja | Mensch fotografiert, ERP stellt frei | Verkauf | überall |
| Preis und Kaufweg | ja | Mensch (Papiere 1 und 5) | Verkauf | Karte, Seite, Google, Offerte |
| Für wen (aus, alle, nur für) | ja | Mensch | Verkauf | steuert alles |
| Wofür (Heukran, Hallenkran, Fahrmischer …) | ja | KI schlägt vor, feste Liste | Verkauf | Ort auf der Website, Filter |
| Passt zu (Marke und Typ, oder «für alle») | ja | **nur Mensch**, KI darf höchstens fragen | Verkauf | Karte, Seite, Suche |
| Gewicht und Masse | ja | aus Onshape, sonst wägen und messen | **Fassung, neu** | Seite, Versand, Datenblatt |
| 1 bis 3 Kontrollmasse («passt, wenn …») | nein, bei Teilen empfohlen | Mensch, wählt aus den Massen im STEP | Fassung, neu | Seite, Datenblatt |
| Beschreibung (3 bis 5 Sätze) | nein | KI schlägt vor | Verkauf | Seite, Google, Datenblatt |
| Weitere Bilder (bis 7), 1 Video | nein | Mensch | Verkauf | Seite |
| Technische Daten | nein | Haken an die Merkmale der Fassung | Fassung, Auswahl in Verkauf | Seite, Datenblatt |
| Anleitung | nein (Maschine: siehe Konformität) | Dokument | Dokument am Artikel | Seite |
| Hersteller und seine Nummer | nur bei Zukauf | Mensch, KI liest das Typenschild | Fassung, neu | Suche, Google |

**Abgeleitet, nie getippt:** Adresse der Seite, Alternativtext («‹Titel›, Ansicht von vorn»), «ab Lager», Lieferzeit, Bruttopreis, Garantie, «ersetzt durch», Datenblatt als PDF, Google-Zeile (Marke INEXXIO, Nummer = Artikelnummer). **Die Adresse trägt die Nummer** (`…/auslaufrinne-100482117`). Gelesen wird nur die Nummer. So bricht nie ein Link, wenn der Titel ändert.
**Merkmale zeigen wir nie von selbst.** In der Spezifikation kann Internes stehen. Ein Merkmal erscheint erst mit Haken und wird je Sprache einmal übersetzt, danach gilt es überall.
### 2.2 Neue Fassung, neuer Artikel
| Fall | Was geschieht | Was der Mensch tut |
|---|---|---|
| Neue Fassung, Teil sieht gleich aus (z. B. neue Prüfung) | «Verkauf» bleibt, die Seite bleibt online. Der Kunde merkt nichts | Aufgabe «Stimmen Bild und Text noch?», 1 Klick «Stimmt» |
| Neue Fassung ändert Teil, Masse, Gewicht oder ein gezeigtes Merkmal | dieselbe Aufgabe, dazu die Liste alt und neu. Technische Daten folgen der gültigen Fassung sofort | Bild erneuern oder «Stimmt» |
| **Neuer Artikel ersetzt den alten** | «Verkauf» wird **als Entwurf** kopiert, Bilder mit Vermerk «vom Vorgänger» | prüft vor allem «Passt zu», dann veröffentlichen |
| Der alte Artikel danach | seine Seite bleibt erreichbar: «Ersetzt durch …», sonst Restverkauf nach E8 | nichts |

**Vorschlag, E10 zu ergänzen:** Bisher gehört die Karte der ganzen Kette, und der Nachfolger erbt sie sofort (F2, Prüffall 6 in `sortiment.md`). Ein neuer Artikel entsteht aber gerade dann, wenn das Teil **nicht** überall passt (R20). Bild und «Passt zu» sind dann oft falsch. Darum Kopie als Entwurf, online erst mit einem Klick.
### 2.3 Tor «kann auf die Website»
Zwei Formen einer Regel: `sales.public_problem` und `assert_public`. Fehlt etwas, steht der Satz am Feld, der Knopf ist gesperrt. Das Tor prüft: acht Pflichtangaben | gültige Fassung (kein Muster, kein Betriebsmittel) | jede Sprache da und aktuell (E13) | Bild freigegeben, ab 1500 Pixel, zu dieser Fassung bestätigt | kein verbotenes Wort (Liste aus `check-site.mjs`).
**Zustände (abgeleitet):** Aus | Fehlt noch 2 | Bereit | Auf der Website | Nur für 2 | Auf der Website, bitte prüfen. «Bitte prüfen» nimmt nie etwas offline, ausser die Fassung wird gesperrt.
**Vorschau** zeigt Karte, Seite am Handy, Google und Datenblatt, umschaltbar in vier Sprachen, aus denselben Bausteinen wie die Website.
### 2.4 Zeit je Produkt (Annahme, mit den ersten 10 Teilen messen)
| Schritt | Ersatzteil | Maschine, Anlage |
|---|---|---|
| Putzen, hinstellen, 3 Fotos | 3 Min. | 30 Min., bei einer Montage mitnehmen |
| Freistellen ansehen, freigeben | 1 Min. | 10 Min. |
| Text ansehen, ändern | 1 Min. | 20 Min. |
| Passt zu, Preis, Gewicht | 2 Min. | 30 Min. |
| **Summe** | **7 Min.** (die ersten eher 15) | **1.5 Std.** |
### 2.5 Bild-Ablauf
1. **Foto** mit dem Handy über «+» oder am Artikel. Das Original wird ein Dokument und bleibt für immer unverändert.
2. **Aufbereiten (15 bis 30 Sekunden):** drehen, freistellen, **eine** Korrektur für das ganze Bild (Helligkeit, Weissabgleich am weissen Blatt), fester Grund, fester Schatten, fester Zuschnitt.
3. **Vergleichen:** Regler vorher und nachher, Lupe an den Kanten. Drei Knöpfe: «Übernehmen», «Kante nachbessern» (Pinsel), «Original im Rahmen verwenden».
4. **Fertig:** Das ERP rechnet jedes Format (4:3, 1:1, 4:5) aus derselben Freistellung. Nichts wird abgeschnitten.

**Der Kniff heisst Rezept.** Gespeichert sind Original, Maske und Nummer des Rezepts (Grund, Schatten, Rand). Gefällt der Look in zwei Jahren nicht mehr, ändern wir das Rezept und rechnen alle Bilder neu, ohne ein Foto zu wiederholen.

**«Nichts am Produkt ändert sich» ist hier Bauart, nicht Hoffnung.** Jeder Punkt des Produkts kommt aus dem Original. Prüfung durch den Rechner: Original mit derselben Korrektur gegen Ergebnis, innerhalb der Maske, erlaubt ist nur Rundung. Prüfung durch den Menschen: nur noch die Kante (fehlt ein Bügel, ist ein Loch zu?).
**Selbst ausprobiert (23.12.2026)** mit dem freien Werkzeug `rembg` an drei Bildern der Website: Löcher, Griffbügel und Haken blieben, das Ergebnis ist brauchbar. Modell `isnet`: rund 3 Sekunden, 2.4 GB Speicher, grösste Abweichung im Produktkern 4 von 255 (weicher Maskenrand). `birefnet-lite` war am Rand sauberer, brauchte aber so viel Speicher, dass der Lauf nach einem Bild abbrach. Glas, Ketten und dünne Seile sind **nicht** geprüft.

**Warum nicht das Gemini-Bildmodell für den Katalog?** Es malt jedes Bild ganz neu, auch das Produkt.
| Frage | Stand |
|---|---|
| Neustes Modell | «Nano Banana 3», `gemini-nano-banana-3`, Modellkarte vom 8.12.2026 (Q1). Google nennt selbst: kann erfinden, kleine Schrift oft unscharf, räumliches Verständnis begrenzt |
| Preis je Bild in 2K | Nano Banana 3: USD 0.050. `gemini-3.1-flash-image`: USD 0.101. `gemini-3-pro-image`: USD 0.134 (Q2) |
| EU | Nano Banana 3 und 3 Pro nur über den Endpunkt `global`, ohne Zusage zum Ort (Q3, Q4). **`gemini-3.1-flash-image` läuft im Verbund `eu`** (Q5), 10 % teurer (Q2) |
| Rechte | Google beansprucht kein Eigentum am Ergebnis und trainiert nicht mit unseren Daten ohne Erlaubnis. Die Freistellung von Ansprüchen gilt nicht bei Markenrecht (Q6) |
| Kennzeichen | Unsichtbares SynthID und Herkunftsdaten C2PA sind drin (Q1). Google Shopping verlangt, dass die Angabe «KI-erzeugt» in der Datei bleibt (Q7, Q8) |
| Maske | `gemini-3.1-flash-image` und 3 Pro kennen keine Bearbeitung mit fester Maske (Q4, Q5). Man kann ihnen also nicht verbieten, das Produkt anzufassen |

**Drei Wege im Vergleich** (CHF 0.80 je USD wie `ai.py`; 3 Bilder je Artikel; beim Generieren je 2 Versuche)
| Weg | 50 Artikel | 1000 Artikel | Urteil |
|---|---|---|---|
| **A Freistellen plus fester Grund** | unter CHF 1 | rund CHF 12 (Annahme: 30 s, 4 Kerne, 8 GB) | **Standard** |
| B Generativ, 3.1 Flash, EU, 2K | rund CHF 27 | rund CHF 530 | nur Hintergrund für Kampagnen |
| B2 Generativ, Nano Banana 3, global, 2K | rund CHF 12 | rund CHF 240 | nein: ohne EU, Produkt kann abweichen |
| C Bild aus dem 3D-Modell | CHF 0 | CHF 0 | **Lückenfüller** für Teile ohne Foto |
| Dazu Texte und Übersetzung | rund CHF 2 | rund CHF 40 (Annahme: 3 Aufrufe) | **Arbeit bei 7 Min.: 6 Std. und 117 Std.** |

**C im Detail:** Steht ein STEP an der Fassung, zeichnet der 3D-Betrachter drei feste Ansichten als Bild auf demselben grauen Grund. Darunter steht «Darstellung aus dem 3D-Modell». Sobald ein Foto da ist, rückt es nach vorn. Bei Google das Foto verwenden, dort muss das echte Teil zu sehen sein (Q7).

**Fotoanleitung (6 Sätze, im ERP neben dem Knopf):** 1. Putzen Sie das Teil und legen Sie es auf den nackten Boden, mit einem Meter Luft rundum. 2. Fotografieren Sie bei Tageslicht vor dem offenen Tor, ohne Blitz und ohne direkte Sonne. 3. Stellen Sie sich zwei bis drei Meter weg, gehen Sie in die Knie und zoomen Sie zweifach. 4. Machen Sie drei Bilder: schräg von vorn links, genau von der Seite, nah an der Stelle, wo es befestigt wird. 5. Das ganze Teil ist im Bild, und beim ersten Foto liegt ein weisses Blatt daneben. 6. Keine Menschen, keine Nummernschilder, keine Kundennamen im Bild.
### 2.6 Bildsprache: drei Richtungen
| | **1 Nordlicht** (nüchtern) | **2 Glut und Frost** (Kampagne) | **3 Im Einsatz** (echt) |
|---|---|---|---|
| Idee | Stahl wie ein Uhrwerk: ruhig, genau | Das Feuer, das den Stahl verbindet, und die Kälte, in der er hält | Heu, Beton, Menschen, Dreck |
| Licht | weich von oben links, ein klarer Glanz auf der Kante | dunkel, eine warme Quelle (Funken, glühende Naht), kaltes Gegenlicht | Tageslicht, wie es ist |
| Hintergrund | kühles Hellgrau aus unseren Tokens, weicher Schatten | fast schwarzes Blaugrau, Frost, Schnee, Betonstaub, Atem | Scheune, Baustelle, Halle |
| Winkel und Zuschnitt | 30° von links, Kamera auf Teilhöhe, immer gleich; Teil mittig, füllt 80 % | tief und nah, angeschnitten, links Platz für einen Satz | Augenhöhe, Hand oder Mensch als Massstab |
| Format | 4:3 (Karte), 1:1 (Google) | 16:9 und 4:5, auch Video | 4:3 |
| Farbe | nur das Teil hat Farbe | Orange nur aus echten Funken, sonst kalt | natürlich, kein Filter |
| Wo | **jedes Katalogbild** | Bühne, Kopf von `/produkte`, Mail, Inserat | Bilder 2 bis 5, Belege |

**Empfehlung: 1 für alles, 3 als zweites Bild, 2 für höchstens vier bis sechs Bilder im Jahr.** Auffallen entsteht durch den Gegensatz. Brennt jede Schraube, brennt nichts.
**So entsteht Richtung 2, günstig und echt:**
- **Funken** macht unsere eigene Schweisserei: abends, Licht aus, Handy auf dem Stativ, zwei Sekunden belichten. **Frost** ist ein kalter Januarmorgen: Rinne mit Raureif, Greifer im Schnee, dampfender Heustock.
- **Vier Motive:** Rinne mit Funkenregen | Greifer hebt Heu, Atem in der Kälte | Kranhaken mit Eis | glühende Naht im Dunkeln.
- Ein generierter Hintergrund ist erlaubt, das Produkt kommt auch hier aus dem Foto. **Nie** ein KI-Funke an einer Stelle, wo niemand schweissen darf: Funken und Heu gehören **nie** ins selbe Bild (Brandgefahr, jeder Bauer sieht es).

**Regeln fürs Haus:** Rot bleibt der Anfrage vorbehalten, also kein roter Grund, kein rotes Licht. Rot am Produkt (Greifer) ist seine Farbe und bleibt. «Keine Filter» (`docs/design-system/README.md:132`) braucht einen Zusatz: Katalogbilder dürfen freigestellt und gleichmässig belichtet sein.
**Name:** «FIRE + ICE» ist für die Willy Bogner GmbH als Marke geschützt. Belegt sind Einträge in den USA (Q9), Schweiz und EU habe ich nicht prüfen können. Feuer und Eis als Motiv ist frei, der Name, seine Schreibweise und das «B» nicht. Eine bekannte Marke kann auch ausserhalb ihrer Waren geschützt sein. Darum heisst es bei uns anders und bleibt ein interner Name. Nur ein Hinweis, keine Rechtsauskunft.
### 2.7 Video, 3D, Texte
- **Video:** höchstens eines je Produkt, nur wo Bewegung etwas zeigt (Greifer, Funk, Einbau). 10 bis 20 Sekunden, quer, ohne Ton. Kein KI-Video vom Produkt. Für Ersatzteile lohnt sich höchstens «So wird es montiert».
- **3D als Bild:** siehe C. Drehen auf der Website ist Sache des 3D-Papiers. Das Bild steht immer zuerst, 3D lädt auf Wunsch.
- **Vier Sprachen:** Der Mensch gibt das Deutsche frei. Die KI übersetzt mit dem Glossar der Website. Ein zweiter Aufruf vergleicht Zahlen, Nummern, Marken und Verneinungen mit dem Deutschen. Abweichung = Hinweis am Feld. Freigabe für alle drei mit einem Knopf, eine Sprache lässt sich einzeln ändern. Ändert das Deutsche, sind die drei «veraltet» und die alte Seite bleibt online, bis neu freigegeben ist.
- **Die KI erfindet nichts:** Zahlen, Normen, Marken und Traglasten nur aus Fassung oder Eingabe. Fehlt etwas, steht «[prüfen: …]», und das Tor hält. Das Muster gibt es bei der Betriebsanleitung schon.

**Tonalität:** Satz 1 sagt, was es für Sie tut. Satz 2, was es ist. Satz 3, was Sie vor dem Bestellen wissen müssen. Sie-Form, kurze Sätze, kein Lob in eigener Sache.

> **Auslaufrinne.** Bringt den Beton von der Trommel dorthin, wo Sie ihn brauchen. Verzinkter Stahl, schwenk- und klappbar, mit Griffbügel zum Führen. Die Verlängerungsrinne hängen Sie vorne ein. Passt zu Ihrem Fahrmischer, wenn der Lochabstand am Halter [prüfen: Mass] beträgt. Unsicher? Schicken Sie uns ein Foto, wir prüfen es vor dem Versand.<br>
> **Funkfernsteuerung für Heukrane.** Sie stehen dort, wo Sie am besten sehen. Sender in die Hand, und der Kran läuft: vom Boden, vom Wagen oder vom Heustock aus. Niemand muss mehr in die Kabine klettern. Ob Ihr Kran sich umrüsten lässt, sehen wir an der Steuerung. Ein Foto vom offenen Schaltkasten genügt, öffnen darf ihn nur eine Elektrofachkraft.<br>
> **Heukran nach Mass.** Ihr Heu kommt vom Wagen auf den Stock, und Sie bleiben am Boden. Wir bauen den Kran für Ihre Scheune: Spannweite, Hubhöhe und Fahrbahn richten sich nach dem Gebäude. Sie bedienen ihn per Funk, ohne Kabine. Wir messen, bauen, montieren und zeigen Ihnen die Bedienung. Den Preis kennen Sie vor dem Auftrag.

(Mass der Rinne, Material und Umrüstung muss der Inhaber bestätigen. Umrüsten wird heute bewusst nicht beworben, WEBSITE_PLAN 125.)
### 2.8 ERP-Fläche «Verkauf»
Ein Abschnitt (`Card jump`, dieselbe Bauart wie «Inhalt») zwischen «Bestand» und «Inhalt»; vor der ersten Fassung steht nur «Zuerst eine Fassung freigeben». Im Kopf der Zustand als Wort, dahinter «Vorschau».
| Block | Inhalt |
|---|---|
| **1 Stand** | «Fehlt noch 2: Passt zu, Italienisch». Jedes Wort springt ans Feld. Rechts der Knopf **«Veröffentlichen»**, danach «Änderungen veröffentlichen». «Von der Website nehmen» steht unter «Mehr» |
| **2 Bilder** | Reihe von Kacheln, die erste ist das Hauptbild, ziehen ordnet. Unter jeder ein Wort: aufbereitet, wartet, vom Vorgänger, aus 3D. Letzte Kachel gestrichelt: «Foto» oder «Aus 3D-Modell». Klick öffnet das Blatt mit dem Regler |
| **3 Text** | Titel, Satz, Beschreibung. Knopf «Vorschlag» (die KI liest Fassung, Bilder, Notiz). Darunter eine Zeile: «Französisch, Englisch, Italienisch: aktuell» |
| **4 Wofür** | Chips «Wofür», Chips «Passt zu» mit Vorschlägen aus dem Gebrauch (wie die Merkmale), Haken an den Merkmalen |
| **5 Angebot** | Für wen, Preis, Kaufweg, Verkaufsvorlage, Versand (Papiere 1 und 5) |
| **6 Papiere** | Anleitung, Datenblatt (abgeleitet), was sonst öffentlich ist |

Gewicht, Masse, Kontrollmasse und Hersteller stehen **nicht** hier, sondern bei «Inhalt». Das Tor springt dorthin.
**Speichern:** Text und Bild sind ein Entwurf, bis jemand veröffentlicht. Selbstspeichern direkt auf die Website hiesse, halbe Sätze live zu schalten. Der Preis geht seinen eigenen Weg.
**Aufgabe:** höchstens **eine** je Artikel (`sale:<Artikel>`, Büro, Teil `verkauf`), nur wenn die Seite online ist und etwas zu prüfen ist, oder wenn jemand «Soll auf die Website» gewählt hat. Sonst gäbe es 1000 Aufgaben. **Freigabe:** jedes Personal; eine zweite Person verlangen wir nicht.
**Handy zuerst:** Etikett scannen, «Foto», drei Bilder, fertig. Text und Preis macht das Büro am Bildschirm.
## 3 Anknüpfung im Code
**Gibt es:** Artikel ohne Verkaufsangaben, Ersatz-Kette `backend/app/models/process.py:55`, Kopie der Stammdaten beim Ersetzen `services/articles.py:323`, Merkmale im Gebrauch `:416`, Inhalt der Fassung `domain/article.py:55` | Hüllmass und Gewicht liest Onshape schon, wir werfen sie weg `services/onshape.py:93` | Datei unverändert ablegen `services/attachments.py:110`, Pflichtfeld setzen `services/documents.py:443`, Teile `article:<…>` erlaubt `domain/documents.py:117`, öffentliche Datei heute nur Rechtstexte `services/documents.py:173` | Vertex mit Verbund `eu` `services/ai.py:705`, eine Tür `:710`, Preise und Deckel `:170` | Entwurf im Browser `frontend/src/lib/use-version-draft.ts:10`, Seite `article-detail.tsx:106`, 3D-Zeichner `lib/model-scene.ts:26`, Aufgaben anmelden `services/tasks.py:100` | Teile der Website von Hand `website/src/config/catalog.mjs`, Bilder `photos.mjs:140`, «veraltet» per Fingerabdruck `website/scripts/languages.mjs:131`

**Fehlt:** Tabelle `article_sales` (eine Zeile je Artikel, Geschichte im Log) | Tabelle der Bilder (Original, Maske, Rezept, Reihenfolge, Fassung) | Dienst `sales` mit Tor | eigener kleiner Cloud-Run-Dienst fürs Freistellen, 0 Instanzen in Ruhe (der heutige hat 512 MB, `.github/workflows/deploy.yml:28`, das reicht nicht) | Handyfoto HEIC lesen (`services/ai.py:253` weist ab, am Feld umgehen wie `website/src/config/inquiry.mjs:21`) | Bildpreise in `ai.PRICES` | Vorschau.
## 4 Woran der Inhaber nicht gedacht hat
1. **Das heutige Bild der Auslaufrinne ist ein KI-Bild, nicht unser Teil** (`docs/history/2026-10-23-menu-titelbilder.md`, Nachtrag). Als Stimmung ging das. **Sobald man die Rinne kaufen kann, muss es weg**, sonst zeigen wir etwas, das niemand bekommt. Die drei anderen Teilebilder bitte auch bestätigen.
2. **Zwei Regeln widersprechen sich:** `website/src/assets/photos/README.md` verbietet KI-Bilder, `photos.mjs` erlaubt sie. Neu: Stimmung darf generiert sein, ein käufliches Produkt nie.
3. **Handyfotos verraten den Ort.** Die Datei trägt oft Koordinaten, also die Scheune des Kunden. Was hinausgeht, darf keine tragen.
4. **Google verlangt ab 31.1.2027 mindestens 500 × 500 Pixel, empfiehlt 1500, und das Teil soll 75 bis 90 % füllen** (Q7). Text, Logo und Preis im Bild sind verboten. Unser Rezept erfüllt das von Anfang an.
5. **KI-Texte an Google** gehören in eigene, gekennzeichnete Felder (Q8). Das ERP muss sich darum merken, ob ein Text von der KI stammt.
6. **EU-Kennzeichnung:** Seit 2.8.2026 gelten Pflichten für täuschend echte KI-Bilder, ausdrücklich auch von Gegenständen (Q10). Freistellen ändert das Produkt nicht und dürfte nicht darunter fallen (Annahme). Für generierte Szenen empfehle ich einen kleinen Vermerk «Hintergrund mit KI».
7. **Bild ist Versprechen.** Zubehör, das nicht dabei ist, gehört nicht ins Hauptbild. **Kundenfotos brauchen ein Ja**, bei Scheunen genügt ein Satz in der Abnahme. Bei Menschen immer.
8. **Teile fotografiert man, bevor sie hinausgehen.** Ein Prüfpunkt «Foto fürs Verzeichnis» in der Bauvorlage kostet eine Minute. Form «Foto» gibt es schon.
## 5 Entscheide
| Nr. | Frage | Varianten | Empfehlung |
|---|---|---|---|
| 1 | Wie entstehen Katalogbilder? | a Freistellen und fester Grund, b KI malt neu, c beides je Bild wählbar | **a** |
| 2 | Bildsprache | a nur Nordlicht, b Nordlicht plus Glut und Frost für die Bühne, c Glut und Frost überall | **b** |
| 3 | Teile ohne Foto | a nicht zeigen, b Bild aus 3D mit Vermerk, c grauer Rahmen | **b**, ohne STEP a |
| 4 | Nachfolger-Artikel (ändert E10) | a erbt sofort, b Entwurf mit einem Klick, c leer beginnen | **b** |
| 5 | Übersetzungen | a KI mit Gegenprüfung, ein Knopf, b jeder Text gegengelesen, c nur Deutsch | **a**, Maschinen b |
| 6 | Womit beginnen? | a 10 Teile als Probe, dann 30 bis 50, b alle 1000, c nur Maschinen | **a** |
## 6 Was bewusst nicht
- Kein eigener Datensatz «Produkt», kein zweites System für Bilder, keine Ordner. Kein Bildbearbeiter im ERP ausser dem Kantenpinsel.
- Kein automatisches Veröffentlichen, auch nicht bei «vollständig». Keine KI-Menschen, keine KI-Kunden, kein KI-Video vom Produkt.
- Keine Texte von Hand je Kanal. Braucht ein Kanal mehr, kommt ein Feld dazu, wenn der Kanal da ist.
## 7 Risiken und Unsicherheit
- **Freistellen scheitert** bei Ketten, Seilen, Gittern, Glas und grossen Anlagen. Ausweg: Pinsel oder Original im Rahmen. Anlagen zeigen wir ohnehin in der Umgebung.
- **Verzinktes Teil auf grauem Boden** hat wenig Kontrast. Probe mit 10 echten Teilen, bevor der Dienst gebaut wird. Die Probe kann auf einem Laptop laufen.
- **Falsches «Passt zu»** ist der teuerste Fehler. Darum nie von der KI gesetzt.
- Preise und Modellnamen ändern in Monaten. Zeiten und Cloud-Kosten sind Annahmen. Schweizer Praxis zu KI-Produktbildern habe ich nicht belegt gefunden. Der Weissabgleich kann Farbtöne verschieben: bei Lack gilt die RAL-Nummer im Text.
## 8 Was das klickbare Bild zeigen muss
1. ERP, Artikel Auslaufrinne mit «Verkauf»: Zustand «Fehlt noch 2», ein Klick springt ans Feld, nach dem Ausfüllen «Bereit», dann «Auf der Website».
2. Blatt «Foto»: Regler vorher und nachher an einer echten Rinne, die drei Knöpfe, daneben die sechs Sätze der Anleitung.
3. Vorschau als Karte, Seite am Handy, Google, Datenblatt, mit Umschalter der vier Sprachen.
4. Dasselbe Teil in den drei Bildsprachen nebeneinander, dazu die Bühne in «Glut und Frost».
5. Der Fall «neue Fassung»: Aufgabe, alt und neu, «Stimmt».

**Quellen (23.12.2026):** Q1 deepmind.google/models/model-cards/nano-banana-3 | Q2 cloud.google.com/vertex-ai/generative-ai/pricing und aistudio.google.com/docs/pricing | Q3 docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/nano-banana-3 und …/docs/learn/locations | Q4 …/models/gemini/3-pro-image | Q5 …/models/gemini/3-1-flash-image | Q6 cloud.google.com/terms/service-terms (Ziff. 18, 20) | Q7 support.google.com/merchants/answer/6324350 | Q8 support.google.com/merchants/answer/14743464 | Q9 trademarks.justia.com/owners/willy-bogner-gmbh-5642455 (nur im Suchergebnis gesehen) | Q10 artificialintelligenceact.eu/article/50, Datum: goodwinlaw.com «EU AI Act Transparency Obligations Are Now in Force» | Freistellen: github.com/danielgatis/rembg (MIT; Lizenz des gewählten Modells vor dem Bau prüfen)
