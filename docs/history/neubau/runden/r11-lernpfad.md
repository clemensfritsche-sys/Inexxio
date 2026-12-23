# Runde 11 – Lernpfad «So baust du eine Vorlage»

Prototyp: `/tmp/claude-0/s/067316962092/scratchpad/erp-proto2.html` (gebaut aus `r10build/`, `python3 build.py`).
Bilder: `/tmp/claude-0/s/067316962092/scratchpad/r11/` (`s-d|m-NN` = «Zeig mir» je Lektion, `t6-*` = Test 6).

## Gebaut

**1. Lernpfad** – Eingang oben in der Liste «Vorlagen» («So baust du eine Vorlage · 11 kurze Lektionen») und in
der Suche («Vorlage bauen lernen»). Baut «Konsole K-200 schweissen» als Übungsvorlage aus dem Leeren:

| # | Lektion | danach läuft |
|---|---|---|
| 1 | Schritte (Zuschneiden, Schweissen, Naht prüfen, Zum Kunden – als Vorschläge im «+») | 2 Stücke |
| 2 | Antwort gut / nicht gut | 2 |
| 3 | Nacharbeit höchstens 2× (Bogen mit «2×») | 1 gut, 1 einmal nachgeschweisst |
| 4 | Endet: «dann sperren · endet» (rotes Ende) | 3., gesperrt |
| 5 | Überspringen: Startfrage «Verzinken?» + «Zum Verzinker» nur wenn ja (Nebengleis gestrichelt) | ja / nein |
| 6 | Entweder-oder: Startfrage «Oberfläche», «Lackieren» – beide mit «nur wenn» → sichtbare **Gabelung** (Raute, zwei Spuren mit Etikett, Zusammenführung) | Lack / verzinkt |
| 7 | Gleichzeitig: Typenschild bestellen ‖ Lieferschein schreiben (zwei Balken) | 1 Stück teilt sich |
| 8 | Pflichtprüfung ⛨ + «nicht wer Schweissen machte» | Halt «2. Person» |
| 9 | Zum Schluss: Rechnung (läuft auch nach dem gesperrten Ende) | 3 |
| 10 | Durchspielen: ▶ zeigt alle Fälle; Fund «Verzinken? ändert in keinem Fall etwas» → «Frage streichen» | – |
| 11 | Fassung freigeben mit Grund → wartet auf zweite Person (wegen ⛨) | – |

Je Lektion ein Satz (vorher Auftrag, nachher Ergebnis mit ✓), alles Weitere hinter «i». «Zeig mir» klickt die
echten Knöpfe sichtbar vor (Tipp-Markierung); man kann es jederzeit selbst tun. Am Ende «so sieht sie aus»:
die ganze Linie mit Legende (Gabelung, gestrichelt, Bogen mit Zahl, rotes Ende, Schild, zwei Balken, Zum Schluss)
und «Stücke laufen lassen».

**2. Gewöhnlicher Editor** kann dasselbe, ohne Formular und ohne `<select>`: «nur wenn» setzen/ändern/entfernen
(Chips aus Startfragen und früheren Antworten, «immer», neue Startfrage), «gleichzeitig» bilden (Wort im Satz)
und auflösen («gleichzeitig ✕»), Gabelung entsteht von selbst. Startfragen als Chips («+ Frage», Vorschläge,
«Frage: a | b» tippen). Die Prüfung kennt alles (fehlendes «danach», «nur wenn» auf spätere/fehlende Antwort,
ungenutzte Startfrage gelb). ▶ im Kopf jeder Vorlage spielt die Fälle durch.

**3. Bild**: übersprungene Schritte gestrichelt (Symbol, Rahmen, Umleitung am Gleis); Gabelung mit Raute,
gestrichelten Ästen zu den Spur-Etiketten und Zusammenführung (Kreis); gleichzeitig mit zwei Balken;
Schlaufen als Bögen mit Zahl; ⛨ als Abzeichen am Symbol. 390 px: dieselben Formen, Spuren nebeneinander
(halbe Breite), kein waagrechtes Scrollen.

## Test

- `r10build/test6.js` (neu), d und m: **A** «Zeig mir» durch alle 11 Lektionen → Übersicht; **B** alles selbst
  geklickt (Einstieg über die Suche) inkl. Prüfungen: Nebengleis gezeichnet, Gabelung «Lack|verzinkt»,
  Durchspielen findet die unnütze Frage und meldet danach «Jeder Fall kommt an», Freigabe, «Fertig» schliesst;
  **C** gewöhnlicher Editor an «Hydraulikzylinder»: «nur wenn» setzen → gestrichelt, entfernen; «gleichzeitig»
  bilden → zwei Balken, auflösen. Nach jeder Lektion: `scrollWidth == innerWidth`, kein Scroll-Container läuft
  waagrecht über, 0 `<select>`, keine JS-Fehler/Warnungen. Ergebnis: **d none · m none**.
  Gegenprobe: Spurreihenfolge absichtlich verdreht → Test meldet «B6: Gabelung falsch: verzinkt|Lack».
- test1–5 d und m: grün wie vorher (test1 nur der beabsichtigte Font-Abbruch `ERR_FAILED`; test4 endet «wartet»
  wie in r10).

## Korrekturrunden

1. Nach jeder Lektion stand der offene Satz über dem Bild (verdeckte Zusammenführung, Bogen) → Satz schliesst vor
   dem Lauf. Zwei rote Knöpfe (Freigeben + Weiter) → Freigeben im Lernpfad erst in Lektion 11. Gabelung: Spuren in
   Reihenfolge der Startwerte, mehr Luft an Teilung/Zusammenführung, Spuren als gestrichelte Kästen mit Etikett.
   Balken von «gleichzeitig» überdeckten den Kopf → Abstand. Mobil zwei ✕ übereinander → «Beenden» als Wort.
   Mini-Pfad im Durchspielen ohne gleichzeitige Schritte → ergänzt. ⛨ kaum sichtbar → Abzeichen am Symbol.
2. Äste der Gabelung liefen quer durch die Etiketten → Ast endet am Etikett, weiter zum Symbol. Punkte-Beschriftung
   lag auf den Titeln («Lack» über «Lackieren», «2. Person» über «Naht prüfen») → an Stationen nur der Punkt,
   Beschriftung am Start, Ziel, Ende und bei Halt (Farbe/Ring). Legende «Zum Schluss» abgeschnitten → Zeichen ohne
   Text. Test 6 fand einen echten Fehler: wer nach «Weiter» schnell einen Schritt antippte, dem schloss der
   verspätete Lauf der vorigen Lektion den Satz wieder → Lauf prüft, ob die Lektion noch dieselbe ist.

## Selbstkritik

- **Lektion 10 ist keine echte Lücke**, sondern eine überflüssige Startfrage («Verzinken?» – nach Lektion 6
  entscheidet «Oberfläche»). Lehrreich, aber «eine Lücke gefunden» wäre ehrlicher mit einem fehlenden Weg; der
  Lernweg erzeugt keinen.
- Lektion 5 → 6 baut um: aus dem Nebengleis «nur wenn Verzinken = ja» wird eine Spur der Gabelung. Wer das
  nicht mitliest, sieht ein Bild «springen». Ein Satz erklärt es, nicht das Bild.
- Die Punkte zeigen an Stationen keinen Namen mehr; bei zwei Punkten auf derselben Station sieht man einen.
- Mobil ist die Gabelung eng (zwei Spuren à ~160 px, Titel brechen); mehr als zwei Spuren würden schmal.
  Lange Nacharbeit-Titel brechen mobil unschön neben «2×».
- Nebengleis neben Nebengleis (mehrere «nur wenn» hintereinander mit verschiedenen Fragen) wird je einzeln
  umgeleitet – korrekt, aber unruhig.
- «gleichzeitig» kann nur einfache Schritte (ohne «nur wenn», ohne Folge) – bewusst, sagt ein Toast; eine Ebene.
- Die Übungsvorlage lebt nur im Prototyp-Zustand; wer «Beenden» drückt und neu startet, beginnt von vorn.

## Grenzen

Nur Prototyp (ein HTML, Zustand im Speicher). Keine Barrierefreiheits-Prüfung über Tastatur hinaus, Animationen
ohne «reduzierte Bewegung». Repo nicht geändert, nichts veröffentlicht, nichts committet.
