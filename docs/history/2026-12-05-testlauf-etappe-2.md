# Testlauf «Kundengeschenk Bogenbrücke» – Etappe 2 (05.12.2026)

Befunde aus dem Testprotokoll (Claude Doc «Testlauf», B1–B55). Etappe 2 = die klaren Fehler,
nach dem Grundsatz: **die Ursache finden, eine allgemeine Regel bauen, keine Einzelkorrektur.**
Freigabe des Inhabers: «Etappe 2 neu» (B51 gegen meine Empfehlung als Pflicht bei Ware).

| Befund | Ursache | Regel |
|---|---|---|
| B30 | Zuschlag verlangte unsere MWST-Nr. auch beim Einkauf; der Knopf fehlte, statt gesperrt zu sagen warum | Unsere MWST-Nr. braucht nur ein Papier, das wir stellen (`voucher_rules.gaps`); `next_action` kennt «agree», der Knopf steht gesperrt mit dem Satz (`gapsWord`) |
| B35 | «Offerte erfassen» mit Papierflieger bei einer Ausgabe | ein Symbol aus `paper_verbs` (`paperIcon`) für alle Knöpfe |
| B48 | Ein Beleg ohne Stücke und ohne Angebot wollte storniert werden | «Entfällt» als Ableitung (`voucher.lapsed`): kein Knopf, keine Aufgabe |
| B29 | Die Zahlung fehlte im Katalog der KI (Route offen für alle Angemeldeten) | eine ERP-Route, die jede angemeldete Person nimmt, ist für das Personal eine Handlung |
| B43 | Ein Vorschlag, der auf einen wartenden wartet, probte ohne die Kette | der Probelauf nimmt die ganze Kette davor (`handgriff._chain`, das Tiefste zuerst) |
| B46 · B51 | Dienstleistung verlangte Grösse und Gewicht; Zolldaten fehlten erst beim Export | Pflicht zur Freigabe: Ware = Abmessungen, Gewicht, HS, Ursprung; Dienstleistung nichts davon |
| B40 | Datum nur mit Punkten | `parseDay` nimmt «031226», «3.12» …; `typeDay` setzt die Punkte |
| B37 | Zahlung ohne Datum | Feld «Datum» (vorbelegt heute) an der Zahlung |
| B52 | Jedes freigegebene Papier ging per Mail | «Mail an Partei senden» / «Nur ablegen» (`mail: false`) |
| B39 · B41 · UID | Die Dokumenten-KI las Felder «wie gedruckt», ohne die Regel des Feldes; aus dem Modul geöffnet, las sie die Felder oft gar nicht | je Art eines Feldes EIN Satz für die KI und EIN Leser (`reading.clean`: Datum, Betrag, MWST-Nr.); aus dem Modul geöffnet sagt der Auftrag, zu welcher Anforderung es gehört |

**Verworfen:** B47 (schon behoben, `e3e9b4a6`); B43 Teil 1 (Suche nach Name) nicht
nachvollziehbar; Storno im Entwurf (B48) – es ging nichts hinaus, also gibt es nichts zu
stornieren.

**Offen für Thema 4/Arbeitsschritt:** B51 trifft auch Ware, die nie die Grenze sieht (z. B. ein
Artikel «Lagerplatz», B38) – sie braucht dann Platzhalter. Gehört zur Frage nach einer dritten
Art (Betriebsmittel, B4).

**Gemessen:** jede neue Regel hat einen Test, der an ihrer Bug-Form scheitert (gegengeprüft:
B30, B48, B52, B29, B46/B51, Lesen). Backend 960 grün; lokal rot nur
`test_the_seal_notices_a_later_change` – auch ohne diese Änderungen (Reste der lokalen DB).

## Thema 2 – Vorschläge der KI (05.12.2026)

**Eine Ursache für B33, B33+, B17:** ein Vorschlag hat genau einen Ort mit «Übernehmen» –
«Auf einen Blick» ganz unten im Verlauf –, aber «Öffnen» führte nur zum Datensatz. Regel: **Öffnen
führt zum Vorschlag** (die Karte scrollt ins Bild und leuchtet, `handgriff-card.want` ↔
`useWanted`). Kein zweiter Ort.

| Befund | Regel |
|---|---|
| B34 | Aus Claude stehen im «+» nur offene Vorschläge (`talk.claude_view`) |
| B11 | «weglegen» ist ein Werkzeug von `ai_tools.erp_tools` für jede KI, je nur für eigene Vorschläge (Gespräch bzw. Verbindung); ersetzen = neu vorbereiten, alten weglegen |
| B15 | «vorbereiten» sagt selbst: was die KI weiss und ein Feld hat, gehört hinein, mit Quelle in der Zeile; wer ersetzt, bereitet das Aufräumen des Alten mit vor |
| B10 | keine neue Liste (Inhaber): das «+» ist die Liste der eigenen Vorschläge, Mail-Vorschläge bleiben Aufgaben |
| B17 (von Hand erledigt) | kein Bau (Inhaber): ✕ genügt; «schon so» liesse sich nur bei Feldern erkennen, nicht bei Handlungen |

Gegenprobe: B34 (Erledigtes einer Person bleibt sonst stehen) und B11 (fremde Verbindung) schlagen
an der Bug-Form an. Der Sprung ist mit Typen und Lint geprüft, nicht in einem Browser.

## Thema 3 – Arbeitsschritt (05.12.2026)

Wurzel: Reihenfolge ging schon (mehrere Verbrauch-Schritte), es fehlte das «Wie» am Schritt.

| Befund | Entscheid und Bau |
|---|---|
| B23 (Anleitung) | Anleitung nur beim Verbrauch, Schritt für Schritt (je Punkt ein Satz); erster Punkt = Name des Schritts. Bei der Datenerfassung sind die Erfassungspunkte die Anleitung (Name = erster Punkt) |
| B50 (Gravurdatei, Zeichnung) | Unterlagen = Dokumente mit Nummer, am Schritt von Verbrauch und Datenerfassung; sie hängen mit Pflichtfeld `step.document` am Artikel bzw. Auftrag (nicht ablösbar, nicht löschbar) |
| B4 (Laser, Werkzeug) | Hilfsmittel = gewöhnlicher Artikel am Schritt, gezeigt mit Ort seiner Instanzen; nie verbraucht, nicht reserviert, nicht gescannt |
| B51 (Laser/Regal als eigene Art?) | keine dritte Artikelart: ein Laser ist Ware, HS und Ursprung bleiben Pflicht |

Später: Prüfmittel scannen, Typenschild-Vorlagen, Vorgabezeit (Thema 4), 3D statt Zeichnung
(eigenes Thema), Animation. Verworfen: ein eigenes Modul «Arbeitsschritt» (wäre ein zweiter Weg
neben Verbrauch). Gegenprobe: ohne `workstep.link` in der Freigabe schlägt
`test_an_order_from_the_article_carries_the_document_too` an. Die Oberfläche ist mit Typen, Lint
und Tests geprüft, nicht im Browser.

## Thema «3D statt Zeichnung», Etappe 1 – das 3D-Modell als Dokument (05.12.2026)

**Entscheide des Inhabers:** STEP AP242 ist das Master-Format; ein 3D-Modell ist ein gewöhnliches
Dokument (Art «3D-Modell»), am Artikel referenziert und als Unterlage am Schritt (dieselbe
Referenz mit Schloss wie jede Unterlage). Masse werden nur Prüfpunkte, wenn man sie wählt
(Etappe 2); Allgemeintoleranz ISO 2768-m. Onshape-Anbindung gleich (Etappe 3): DXF als Häkchen,
Gewicht als Vorschlag, entschieden von Hand. Die KI liest das Modell – aber nur, was der Leser
aus ihm zieht.

**Gebaut:** `domain/step` liest STEP ohne Bibliothek: Teile, Masse (feste Kennung aus dem CAD,
Art, Wert, Toleranz), die Grafik je Mass, Grafik ohne Mass (Schweisssymbol); die Einheit steht
am Wert (Onshape: Geometrie in m, Masse in mm). Sorte `model/step` an den ersten Bytes. Die KI
bekommt `step.summary` statt der Datei. Betrachter `model-view` (OpenCascade + Three.js, erst
beim ersten Modell geladen) in jeder Dokumentseite und im Entwurf, Masse anklickbar, Hüllmass.

**Gemessen:** die Kopfplatte aus Onshape (200 KB): 15 · 90 ±0.2 · 154 · Ø18 mm in 20 ms.
**Verworfen:** ein zweiter Leser im Browser (die Probe las PMI in JavaScript) – eine Sache,
eine Stelle; die rohe Datei an die KI (teuer, sagt ihr nichts).

## Etappe 2 – Masse aus dem Modell als Prüfpunkte (05.12.2026)

Hängt ein 3D-Modell als Unterlage an einer Datenerfassung, öffnet «Masse aus dem 3D-Modell» den
Betrachter: ein Klick macht ein Mass zum Soll-Ist-Punkt (Soll, Toleranz aus dem Modell, sonst
ISO 2768-m, Einheit mm, Bezug `model`), ein zweiter nimmt ihn weg. Soll-Ist kennt neu eine
Toleranz nach unten (`below`, nur gespeichert, wenn anders als oben). Der Server weist ab, wenn
das Modell nicht Unterlage desselben Schritts ist oder das Mass darin fehlt. Beim Erfassen steht
das Modell über den Punkten; das Mass des Punkts, an dem man ist, leuchtet rot. Wann und wie oft
geprüft wird, bleibt Sache von Ort im Prozess und Stichprobe.

## Nachtrag: Navigation im Betrachter (Rückmeldung Inhaber)
- OrbitControls (dreht um einen festen Punkt) ersetzt durch `lib/model-controls.ts`: drehen um den
  angefassten Punkt auf dem Körper (daneben: Mitte des Modells), Hochachse Z, schieben (rechte/mittlere
  Taste, Shift, zwei Finger), zoomen zum Punkt unter dem Zeiger (Rad, zwei Finger), kein Nachlaufen.
- Einpassen beim Laden passt die Hüllkugel in die engere Bildrichtung (Hochformat am Handy); Knopf
  «Einpassen» und Doppelklick. Höhe des Betrachters `clamp(200px, 66vw, height)`.
- Die Szene bleibt ohne React (`mount`), wiederverwendbar; für die Website bräuchte es eine öffentliche
  Route für die Masse (heute nur Personal).
- Fehler gefunden (Rückmeldung «Einpassen zentriert nicht»): Zoom und Schieben hielten sich an einen
  Bezugspunkt, der beim Laden – noch ohne Körper – im Nullpunkt (0,0,0) stand. Jetzt: Zoom neben dem
  Körper zielt auf die Ebene durch die Modellmitte, Schieben ebenso; «Einpassen» setzt die Mitte des
  Hüllquaders in die Bildmitte und behält die Blickrichtung (wie «Zoom to fit»). Mitte = Hüllquader,
  nicht Schwerpunkt: der Schwerpunkt liegt bei unsymmetrischen Teilen am Rand des Bildes.
