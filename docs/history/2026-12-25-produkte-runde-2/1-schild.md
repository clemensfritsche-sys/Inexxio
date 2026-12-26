# Papier 1: Das Schild und der Code
> Fachperson Kennzeichnung | 25.12.2026 | alle Quellen am 25.12.2026 abgerufen | Zahlen in [ ] verweisen auf Kapitel 6
## 1 Urteil in fünf Sätzen
1. **Auf das Schild kommt `https://id.inexxio.com/100000825/K7M2Q9`: eigene Subdomain, Nummer des Stücks, sechs zufällige Zeichen.** Das ist der alte Vorschlag, nur kürzer und ohne verwechselbare Zeichen.
2. Der Code ist **kein Geheimnis**, denn ein Foto genügt. Er verhindert nur, dass jemand Nummern durchzählt. Darum steht dahinter nur, was wir jedem sagen, der vor dem Kran steht.
3. Damit fällt viel weg: Der Code wird **nie gesperrt und nie gewechselt**. Ein verlorenes Schild wird gleich nochmals gemacht.
4. Das Schild hilft auch ohne Internet: Alles Wichtige steht im Klartext, dazu Telefon und Nummer.
5. Das grösste Risiko ist nicht die Technik, sondern die **Domain**: `inexxio.com` läuft am **3.5.2029** ab [1]. Wer sie danach kauft, besitzt alle unsere Schilder.
## 2 Befunde, nach Gewicht
- **B1 Die Domain ist der schwächste Punkt.** Heute: Registrar Infomaniak, Ablauf 3.5.2029, nur gegen Transfer gesperrt, DNSSEC aus, kein CAA-Eintrag; `id.inexxio.com` gibt es noch nicht [1]. Registriert wird für 1 bis 10 Jahre [2]. Nach der Löschung bleiben 30 Tage zum Zurückholen [3]. Wem die Domain gehört (GmbH oder Person), ist von aussen nicht sichtbar.
- **B2 Das Gesetz macht den Code bald nötig, und zwar ohne Anmeldung.**
  - Ab **20.1.2027** gilt die EU-Verordnung 2023/1230, in der Schweiz über die neue Maschinenverordnung vom 4.12.2026, gleicher Tag [4][5].
  - Art. 10: Aufs Schild gehören Name, Postanschrift, Website, E-Mail, Modell und Typ, **Baujahr** (Jahr, in dem sie fertig wurde), Seriennummer. Hebezeuge tragen die Tragfähigkeit gut sichtbar und unverschlüsselt (Anhang III, 4.3.3). **Ein QR-Code ersetzt keine dieser Angaben.**
  - Digitale Anleitung: auf der Maschine steht, wie man hinkommt; druckbar und speicherbar; online **über die erwartete Lebensdauer, mindestens zehn Jahre**. Papier gratis innert eines Monats, wenn der Käufer es beim Kauf verlangt. Können Private die Maschine benutzen, gehört die Sicherheitsinformation auf Papier dazu.
  - **Neu:** «Omnibus IV» ist am 16.12.2026 unterzeichnet, aber noch nicht im Amtsblatt [6]. Nach dem letzten lesbaren Text muss die Maschine dann eine Internetadresse oder einen Code tragen oder mitführen, der **direkt** zur EU-Konformitätserklärung führt. Das gilt 30 Monate nach Inkrafttreten, also etwa ab Mitte 2029 [7]. Unser Schild erfüllt das heute schon, **wenn die Erklärung ohne Konto offen ist**.
- **B3 Norm: IEC 61406-1 passt genau.** Eine weltweit eindeutige Adresse je Gegenstand, auf eigener Domain, die zu Angaben führt. Sie wird **nie wieder vergeben, auch nicht nach dem Ende der Maschine** (4.3.1) [8]. Keine Gebühr je Schild, keine Mitgliedschaft. Erkennbar am Rahmen um den Code. Teil 2 regelt Zusatzangaben hinter dem Fragezeichen (`?.1P=…&.S=…`) [9]. Das macht die Adresse länger und nützt uns nichts: **nur Teil 1.** Ein EU-Papier zum Produktpass nennt für solche Links Anlagen mit über 50 Jahren Leben [10].
- **B4 GS1 Digital Link: nein.** Er baut auf gemieteten Nummern auf: GS1 Switzerland verlangt für zehn Nummern CHF 50 **im Jahr** (bis CHF 500'000 Umsatz), sonst eine Mitgliedschaft nach Umsatz [11]. Für den Handel später gut, auf der Packung und zusätzlich. Eine Maschine soll nicht an einem Abo hängen.
- **B5 Produktpass der EU: betrifft Krane heute nicht.** Der Arbeitsplan 2025 bis 2030 nennt Stahl, Aluminium, Textilien, Möbel, Reifen und Matratzen, aber keine Krane. Elektromotoren kommen 2028 dran, das trifft den Hersteller des Motors [12]. Kommt er doch, zeigt dieselbe Adresse auf ihn. Kein neues Schild. Auch weggelassen: NFC-Chip und eine zweite Domain.
- **B6 Gross geschrieben: nur hinten.** Ganz gross würde den Code von 33 auf 29 Felder verkleinern. Das sind 12 %. Android vergleicht `https` und den Namen aber **mit** Gross und Klein und verlangt für beide Kleinschreibung [13]. Ein Handy, das nach zwanzig Jahren nicht öffnet, ist den Gewinn nicht wert.
- **B7 Subdomain statt Hauptdomain.** `firebase.json` trägt heute 18 Weiterleitungen für Pfade der alten Website. Genau das passiert bei jedem Neubau. `id.` macht nur eines und lässt sich mit einem einzigen DNS-Eintrag zu einem anderen Anbieter umziehen. Nie ein fremder Kurzlink: Google wollte goo.gl 2025 ganz abschalten und hat einen Teil abgeschaltet [14].
- **B8 Laser auf Edelstahl ist nicht von selbst ewig.** Eine Studie an 304L fand: Oxidschichten vom Laser können sich bei Chloriden lösen, und der Stahl darunter rostet [15]. Stall und Streusalz sind solche Orte. Darum V4A, die Schrift **tief graviert** und ein zweites Schild trocken im Schaltkasten.
- **B9 Code heute.** Das Etikett (`pieces.label_html`) trägt die nackte Nummer, 62 × 29 mm, Fehlerkorrektur M, weisser Rand 2 statt 4 Felder (`qrbill.plain_svg`; DENSO verlangt 4 [16]). `scan.ts` liest die Nummer schon heute aus der neuen Adresse (geprüft), alte Etiketten bleiben gültig. Eine Bremse gibt es (`visitor.allow_link`). Die Nummer wird nie zweimal vergeben, das passt zur Norm. Ein Code am Stück fehlt.
## 3 Was wegfällt oder zusammenfällt
| Weg | Statt dessen |
|---|---|
| Tabelle der Schilder mit gesperrt und ersetzt (`piece_tags`) | **ein** Feld am Stück, einmal gesetzt, nie geändert |
| «Geheimer Code», Code wechseln beim Verkauf | der Code öffnet nur Öffentliches, Besitz hängt am Konto |
| Etikett und Schild mit zwei Inhalten | **ein** Code überall: Etikett, Schild, Mappe, Lieferschein |
## 4 Konkreter Vorschlag
### 4.1 Die Adresse
`https://id.inexxio.com/100000825/K7M2Q9` (39 Zeichen)
- **100000825** ist die Nummer des Stücks: Seriennummer auf Schild, Erklärung und Lieferschein. Ohne Fassung, ohne Typ, ohne Jahr.
- **K7M2Q9**: sechs Zeichen aus `23456789BCDFGHJKMNPQRSTVWXYZ`. Ohne 0, 1, I, L, O, ohne Vokale, also keine Verwechslung und keine Wörter. 482 Millionen Möglichkeiten; bei höchstens 30 Fehlversuchen je Nummer und Stunde dauert Raten im Mittel rund 900 Jahre. Zufällig erzeugt und gespeichert, nie gerechnet. Kleingetippt gilt auch.
- **Technik:** `id.` ist eine eigene kleine Hosting-Seite mit einer Weiterleitung auf `inexxio.com/geraet?n=…&c=…`. Firebase kann Teile der Adresse übernehmen [17]. **Immer 302, nie 301**, sonst merken sich Handys ein altes Ziel. Kein Server, keine Datenbank. `/geraet` trägt `noindex`, die Statistik speichert den Code nicht.
- **Falscher Code oder nur die Nummer:** eine Seite mit dem Feld «6 Zeichen unter dem Code», dazu das Telefon. Sie sagt nie, ob es die Nummer gibt. Scannt jemand von uns im ERP, öffnet sich das Stück direkt.
### 4.2 Wer sieht was
- **Mit Code, ohne Konto:** Typ, Baujahr, Traglast, Anleitung, Erklärung, Teile, «Er steht still». **Nie:** Kunde, Standort, Preise von früher, Geschichte, Prüfstand, eigene Zeichnungen.
- **Besitzer:** alles Weitere, nur angemeldet. Beim Kauf wissen wir, wer es ist.
- **Neuer Besitzer (Occasion):** Knopf «Der Kran gehört jetzt mir», Foto von Schild und Kaufbeleg. Ein Mensch im ERP bestätigt. Der frühere Besitzer verliert den Zugang und erhält eine Nachricht. Der neue sieht Prüfungen und Umbauten, aber weder Namen noch Rechnungen des früheren. Am Schild ändert sich nichts.
### 4.3 Schild A, Maschine: 120 × 80 × 1.5 mm, vier Löcher 4.3 mm
| Links, 62 mm breit | Schrift | Rechts, 43 mm breit | Mass |
|---|---|---|---|
| **INEXXIO GmbH** | 6 mm | QR im Rahmen nach IEC 61406-1, dunkel auf hell | 33 Felder zu 1.0 mm, ringsum 4 mm frei, zusammen 41 × 41 mm |
| Waldweg 1, 9546 Tuttwil, Schweiz | 2.5 mm | **100000825 / K7M2Q9** | 3.5 mm |
| inexxio.com \| info@inexxio.com | 2.5 mm | Anleitung \| Notice \| Istruzioni \| Manual | 2.5 mm |
| Bezeichnung: **Heukran**, Typ: **HK-1000** (Beispiel) | je 3 mm, zwei Zeilen | id.inexxio.com | 2.5 mm |
| Serien-Nr.: **100000825** | 4 mm | Tel. +41 52 378 22 47 | 3.5 mm |
| Baujahr: **2027** | 3 mm | | |
| Tragfähigkeit: **1000 kg** | 5 mm | CE, nur wenn die Maschine in die EU geht | mindestens 5 mm |

- **QR:** Fehlerkorrektur **Q** (25 %, DENSO nennt Q oder H für schmutzige Umgebung [16]). Kein Logo im Code. Lesbar aus rund 30 bis 40 cm (Faustregel 10 zu 1).
- **Ort:** auf Augenhöhe bei der Bedienung, an einem Teil, das nie getauscht wird. Hängt der Kran oben: Schild A an den Kran, **dasselbe Schild nochmals** an den Hauptschalter.
  Zusätzlich: die Tragfähigkeit gross am Kran, vom Boden lesbar. Elektrische Werte (Spannung, Strom, Frequenz) auf ein eigenes Schild am Schaltkasten.
### 4.4 Die anderen Schilder
| Schild | Wofür | Grösse, Material | Inhalt |
|---|---|---|---|
| **B Greifer** | Greifer und Lastaufnahmemittel, sie sind ein eigenes Produkt im Sinn der Verordnung | 90 × 50 mm, V4A | wie A, eigene Nummer, Eigengewicht, Tragfähigkeit; QR mit 0.8-mm-Feldern (33 × 33 mm mit Rand) |
| **C Bauteil** | Motor, Getriebe, Steuerung: was einzeln getauscht wird | 50 × 25 mm, Industriefolie mit Schutzlaminat | Name, Nummer, Code, QR mit 0.5-mm-Feldern (21 × 21 mm mit Rand). **Neben** dem Schild des Herstellers, nie darüber |
| **D Service** | bestehende Krane und fremde Marken | 70 × 40 mm, V4A oder Folie | «Betreut durch INEXXIO», Nummer, Code, QR, Telefon. **Ohne** Baujahr, Typ, CE und ohne IEC-Rahmen |
| **Kleinteile** | Rolle, Schraube, Dichtung | Etikett am Beutel | Artikelnummer, kein Code am Teil |

**Zu D:** Wer seinen Namen auf ein Produkt setzt, gilt nach Art. 2 Abs. 4 PrSG als Hersteller, wenn er sich damit als solcher ausgibt [18]. Darum das Wort «Betreut durch». Das alte Typenschild bleibt immer dran und wird fotografiert.
### 4.5 Material und Kosten
| Was | Entscheid | Kosten |
|---|---|---|
| A, B | **Edelstahl 1.4404 (V4A), 1.5 mm.** Schrift, Nummer und Code tief graviert (mindestens 0.1 mm), QR schwarz gelasert, nach dem Lasern gereinigt. Genietet oder geschraubt, nie nur geklebt | Vergleich: Shop DE, V2A, 100 × 56 mm mit Löchern EUR 15.50 bis 16.70, 90 × 70 mm EUR 14.95 bis 16.50 [19]. Für V4A in unserer Grösse **CHF 25 bis 45 je Stück** (Annahme, Offerte einholen) |
| C, D als Folie | Polyester, im Haus gedruckt | rund CHF 1 (Annahme). Hält innen 5 bis 10 Jahre (Annahme) |
| Domain | `.com` verlängern | EUR 12.19 im Jahr; Zurückholen nach Ablauf EUR 89 [20] |

**Verworfen: Aluminium.** Fotografisch eloxiertes Alu hält nach Angabe des Verkäufers über 20 Jahre [21] und ist bei Farbe besser. Aluminium verträgt aber laugenhafte Reiniger und Kalk schlecht (Fachwissen, nicht nachgelesen), und die Schrift ist nicht fühlbar.
### 4.6 Notfallplan
| Was geschieht | Was hilft |
|---|---|
| Schild weg oder unlesbar | aus dem ERP **dasselbe** Schild nochmals. Die Nummer steht auch in der Mappe, im Schaltkasten und auf dem Lieferschein |
| Code zerkratzt, kein Netz, Seite aus | Nummer und sechs Zeichen von Hand auf `id.inexxio.com`; ohne Netz Klartext und Telefon am Schild, Anleitung als PDF oder Papier beim Kran |
| ERP gibt es nicht mehr | **Schildarchiv:** einmal im Jahr schreibt das ERP je Gerät einen Ordner `100000825/K7M2Q9/` mit einer Seite, Anleitung und Erklärung. Das läuft auf jedem Webserver ohne Datenbank, unter derselben Adresse. Kopie ausser Haus |
| Anbieter, ERP oder Firmenname wechselt | nur das Ziel der Weiterleitung ändern; `inexxio.com` bleibt, für etwa EUR 12 im Jahr |
| Firma wird verkauft | Domain, Archiv und Pflicht gehen gemeinsam über, als eigener Satz im Vertrag |
| Firma hört auf | Domain auf zehn Jahre verlängern, Archiv auf einfaches Hosting, Nachfolger beim Service benennen |
| Domain verloren | Klartext gilt weiter, Kunden anschreiben, neue Schilder. Das ist der einzige Fall, der wirklich teuer wird |
### 4.7 Sofort zu tun, bevor das erste Schild hinausgeht
1. Inhaber: bei Infomaniak prüfen, dass die **GmbH** Halterin ist, zwei Personen Zugang haben und beide den zweiten Faktor nutzen.
2. Inhaber: `inexxio.com` **so lange wie möglich** verlängern (höchstens zehn Jahre voraus), automatische Verlängerung und «Renewal Warranty» einschalten. Jedes Jahr wieder auffüllen. `inexxio.ch` behalten.
3. DNSSEC einschalten, danach Website, Mail und Anmeldung prüfen. `id.inexxio.com` anlegen, mit Weiterleitung und Hilfeseite.
4. Feld `tag_code` am Stück; Etikett auf Adresse, Q und 4 Felder Rand umstellen. Danach Layout A als PDF oder DXF aus dem ERP, nie von Hand getippt.
5. **Ein** Musterschild machen. Mit altem Android und iPhone testen: nass, staubig, schräg, bei Dämmerung. Eines ein Jahr draussen lassen. Die Norm IEC 61406-1 einmal kaufen und Rahmen und Feldgrösse abgleichen.

**Prüfung bei jeder Auslieferung:** das montierte Schild mit dem ERP scannen. Es muss das Stück dieses Auftrags öffnen. Das passt zum Punkt «Typenschild» in der Mappe (`domain/conformity.py`) und fängt vertauschte Schilder ab.
### 4.8 Regeln, die nie gebrochen werden
1. `inexxio.com` wird nie aufgegeben, solange ein Schild draussen ist. Sie gehört der GmbH, nie einer Person.
2. Die Form `/<Nummer>/<Code>` gilt für immer. Eine neue Form kommt höchstens dazu.
3. Eine Nummer und ein Code werden nie geändert und nie neu vergeben, auch nicht nach dem Verschrotten.
4. Auf `id.` läuft nie etwas anderes. Keine Website, keine Mail, keine Werbung.
5. Der Code öffnet nie Personendaten, Preise oder Geschichte und ändert nie etwas. Das Einzige, was man damit tun kann, ist sich melden.
6. Was gesetzlich lesbar sein muss, steht im Klartext, nie nur im QR. Anleitung und Erklärung bleiben ohne Konto offen, über die ganze Lebensdauer der Maschine.
7. Kein Schild ohne Probescan am montierten Gerät. Kein fremdes Typenschild entfernen oder überkleben.
## 5 Was am Muster zu ändern ist
| Station | Vorher | Nachher |
|---|---|---|
| `web.html#geraet`, Schild | «Nr. 100 000 014, Baujahr 2026, 1'000 kg, Tuttwil, Schweiz» | Layout 4.3 mit allen Zeilen, sechs Zeichen, Telefon |
| dort, Satz darunter | «Im Code steckt eine zweite, geheime Folge …» | «Der Code öffnet Anleitung und Teile. Wem der Kran gehört, sieht nur der Besitzer.» Dazu bei «Jeder»: «Neu gekauft? Hier melden» |
| `erp.html#stueck` | kein Schild | Knopf «Schild», der A, B, C oder D anbietet |
| Frage «Was steht auf dem Schild?» | Frage 5 mit zwei Varianten | entschieden, weg. In der Akte: H1 und H3 `entschieden`, H1 ohne «geheim und auswechselbar» |
## 6 Unsicher oder Annahme
- **IEC 61406:** gelesen sind die freien Auszüge (Teil 1 bis 4.3.1, Teil 2 bis 5.1). Höchstlänge, Gross und Klein, kleinste Feldgrösse, Rahmen und Fehlerkorrektur stehen im bezahlten Teil. Die Länge von 39 Zeichen halte ich für unkritisch (Annahme).
- **Omnibus IV:** gelesen ist der Kompromisstext vom 19.6.2026, nicht das unterzeichnete Gesetz. Vor 2029 nachprüfen.
- **EN 15011 (Brückenkrane) und EN 13155 (Greifer):** Die Zeilen zum Schild waren nicht frei lesbar. Gewicht und Tragfähigkeit am Greifer folgen einem Merkblatt des Verbands LEEA. Vor dem Musterschild in der Norm prüfen, auch die Werte am Schaltkasten.
- **Annahmen:** CHF-Preise der Schilder, Lebensdauer der Folie, 10-zu-1-Regel, CE-Mindesthöhe 5 mm (bekannt aus der Verordnung 765/2008, nicht nachgelesen).
- **Zielkonflikt:** Zwei Metallschilder je Kran kosten mehr als eines. Bei einem Kran fällt das nicht ins Gewicht, eine Fahrt wegen eines unlesbaren Schilds schon.
- **Quellen:** [1] rdap.verisign.com/com/v1/domain/inexxio.com, dns.google | [2] icann.org/resources/pages/renew-domain-name-2018-12-07-en | [3] icann.org/resources/pages/errp-2024-02-21-en, 3.1 | [4] eur-lex.europa.eu/eli/reg/2023/1230/oj | [5] MaschV vom 4.12.2026, AS 2026 774, SR 819.14 | [6] oeil.europarl.europa.eu, 2025/0134(COD) | [7] data.consilium.europa.eu, ST 10482/26 ADD 1, Art. 5 und 9 | [8] cdn.standards.iteh.ai/samples/104621, IEC 61406-1:2022 | [9] cdn.standards.iteh.ai/samples/112292, IEC 61406-2:2024 | [10] cirpassproject.eu, D3.3 Identification Schemes v1.3 | [11] gs1.ch/en/products-services/starterkit-10 und /barcodes-standards/membership | [12] data.consilium.europa.eu, ST 8225/2025, COM(2025) 187 | [13] developer.android.com/guide/topics/manifest/data-element | [14] developers.googleblog.com, «Google URL Shortener links», Stand 1.8.2025 | [15] osti.gov/pages/biblio/1238672 | [16] qrcode.com/en/howto/code.html und /about/error_correction.html | [17] firebase.google.com/docs/hosting/full-config | [18] PrSG, SR 930.11 | [19] laser-design24.de | [20] infomaniak.com/en/domains/prices/com, mit MWST | [21] camcode.com/metalphoto.html
