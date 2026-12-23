# r10 – Prototyp «Eine Maske für alles» (erp-proto2.html)

Datei: `/tmp/claude-0/s/067316962092/scratchpad/erp-proto2.html` (eine Datei, ~231 KB, HTML + CSS + Vanilla JS,
einzig Inter/Inter Tight von Google Fonts). Quellen zum Nachbauen: `r10build/` (`build.py` fügt zusammen).
Screenshots: `r10/` (d = 1280, m = 390). Repo nur gelesen, nichts geändert (`git status` leer).

## Was man sieht

| Fläche | Kern |
|---|---|
| **Eine Maske** | Suche/Befehl (Ctrl K, unten am Handy), «+», Avatar «angemeldet als …». Person wechseln nur über den Avatar (Sandra, Ruedi, Martin, Lukas, Clemens) – kein Rollenschalter. |
| **Jetzt** (links) | EINE Karte oben mit 1–2 Knöpfen, darunter «Danach», «Läuft» (Punktspur des Auftrags), Uhr «seit 07:12». |
| **Datensatz** | Kopf = Zustandsbild + ≤ 4 Zahlen + 1 Hauptknopf (rot); alles andere hinter zugeklappten Zeilen. |
| Auftrag | Spur der Stationen, Beleg-Stufe als Zahl, Geld, Zeit an Stunden. |
| Person / Firma | Kommunikation, Aufträge, offene Beträge. |
| Stück | Lebenslauf als Zeitleiste; bei Artikeln mit Fassungen «F3» im Kopf. |
| Los | Rückruf «wo steckt es» (in welchen Stücken/Kunden). |
| Ding mit Frist | Hebebühne HB-12 (Prüfung bis 8.1.), DMS-1 (Kalibrierung fällig), Schweisszeugnis Ruedi. |
| **Vorlage «Linie + Satz»** | Stationen als Linie, je Station ein Satz aus antippbaren Wörtern (Zahl → Zahlenblock, Wahl → Segment, nie `<select>`), 4 Folgen bei «nicht gut», «Zum Schluss», laufende Prüfung (Lücken als roter Punkt), «Fassung freigeben» mit Grund; Pflichtschritt geändert → ⛨ zweite Person. |
| **Werkstatt-Erfassung** | Vollbild: zuerst scannen, grosse Antworten, Zahlenblock mit Gut-Zone, 5 s Rückgängig, Text erst bei «nicht gut»; Gegenprüfung vor Ort oder am Foto (vermerkt). |
| Woche | Termine und Absenzen, Warnung bei Doppelbelegung, «in Kalender» (nur Toast). |
| Zeit | läuft auf der genommenen Aufgabe, Stunden landen am Auftrag. |
| Papier | Offerte, Rechnung, Prüfzeugnis 3.1, Mahnung: ruhige A4-Vorschau, ein Knopf «Freigeben und senden». |
| **Artikel & Nummer (r10-nummer, Empfehlung b+e)** | Lagerbock LB-60: Kopf «100000305 · **Fassung 3**», Zahlen F3 gilt · F2 aufbrauchen bis 1.3. · F1 gesperrt; Fach-Karte «gültig **F3** / F2 aufbrauchen / F1 gesperrt»; Fassungen mit Grund, wer, ⛨ zweite Person, austauschbar: Ja, Vergleich; Familie «ersetzt LB-50 · nicht austauschbar»; Bestand je Fassung; Bestellen «100000305 · F3 · Zeichnung C (PDF)». «Ändern» fragt EINE Frage ohne Vorwahl: «Passt das neue Teil überall, wo das alte hinging?» Ja → Fassung N+1 (tragend: an Clemens ⛨), Nein/unsicher → neue Nummer, ersetzt die alte. Etikett mit grossem «F3». Scan im Suchfeld: grün «✓ Lagerbock LB-60 · F3» bzw. rot «Stück 100000533 ist Fassung 1, gesperrt seit 12.1. – nimm F3 aus Fach A4» (abwechselnd). |

## Tour (12 Schritte, je ein Satz, schliessbar, «Zeig es mir» oder selbst klicken)
1 Sandra: Mail → Vorschlag · 2 Abholen ja + Anlegen · 3 Offerte senden, Kunde nimmt an · 4 Ruedi nimmt die
Aufgabe · 5 Befund · 6 Dichtungen aus Los HD-2611 · 7 Druckprüfung 0.8 → Nacharbeit → 1.2 · 8 Martin
Gegenprüfung · 9 Rechnung, bezahlt · 10 Clemens: Geld und Zeit, dann Woche mit Doppelbelegung · 11 Martin
DMS-1 starten · 12 Vorlage 250 → 300 bar, Clemens bestätigt → F4, laufender Auftrag bekommt den Vorschlag.

## Testergebnis (Playwright, chromium, 1280 und 390)
- **Tour** (test1): alle 12 Schritte bis zum Ende, d und m; einziger Konsolenfehler = absichtlich blockierte Schrift.
- **Ganzer Ablauf von Hand** (test2): Auftrag abgeschlossen, Beleg bezahlt, 13.5 h am Auftrag, Vorlage F4,
  Auftrag 690 mit Vorschlag – d und m, keine Fehler.
- **Frei erkunden** (test3): 67 Datensätze über die Suche geöffnet, alle Zeilen aufgeklappt, dazu Suche,
  Listen, Menü, «+» – je d und m: kein JS-Fehler, `scrollWidth == Breite`, 0 × `<select>`.
- **Vorlage bearbeiten** (test4): Schritt einfügen «Drehmoment prüfen 85 Nm», Lücke 90 füllen, Folge
  «nochmal», Freigeben → wartet auf zweite Person – d und m ohne Fehler.
- **Artikel & Nummer** (test5): Fassung 4 über ⛨ Clemens, neue Nummer 100000701 bei «unsicher», Etikett,
  Scan grün/rot – d und m ohne Fehler, keine Überbreite.

## Was gegenüber dem alten Prototyp (erp-proto.html) wegfiel
- Rollenschalter Büro/Werkstatt/Inhaber → eine Maske, Person über den Avatar.
- 5 Dropdowns → 0 (Segmente, Wort-Popover, Zahlenblock).
- Erklärsätze im Arbeitsbereich → nur Tour und «i»/Hover.
- Reiter und lange Formulare am Datensatz → Kopf mit ≤ 4 Zahlen + 1 Knopf, Rest zugeklappt.
- «Meine Aufgaben»-Liste als eigene Seite → «Jetzt» mit EINER Karte.
- Status als Text-Spalten → Farbe/Bild + ein Wort.

## Offen / nicht gebaut
- Wareneingang, der die Fassung bestätigt (nur als Zeile «Wareneingang bestätigt F3»).
- Verkauf ab Lager, Bestellung als eigener Ablauf; ICS-Export nur Toast; offline gibt es nicht (F4).
- Scannen ist simuliert (Knopf im Suchfeld, abwechselnd gültig/gesperrt), keine Kamera.
- Nach F4 stehen F2 und F3 beide auf «aufbrauchen» – wann eine alte Fassung gesperrt wird, entscheidet
  im Prototyp niemand (gehört in die Frage «aufbrauchen bis …» beim Freigeben).
- Neue Nummer übernimmt den Namen der alten; Name/Zeichnung der neuen Nummer müsste gleich im Blatt kommen.

## Selbstkritik (als Inhaber geschaut)
- Clemens' «Jetzt» ist voll: als Admin sieht er jede Aufgabe, die oberste Karte ist oft eine Werkstattsache.
  Das widerspricht «sofort das Wichtige» – braucht eine Regel, was der Inhaber zuoberst sieht.
- Der Artikel mit Fassungen ist die dichteste Seite (4 Zahlen + Fach-Karte + Satz). Die Fach-Karte
  wiederholt die Zahlen; sie ist richtig fürs Lager, am Bildschirm vielleicht doppelt.
- Die Befund-Erfassung hat viel leere Fläche; am Handy gut, am Desktop wirkt sie verloren.
- Woche am Handy startet bei heute statt beim ersten Konflikt.
- Das FFF-Urteil («passt überall?») bleibt die eine Schwachstelle (Red Team): der Prototyp erzwingt eine
  Antwort ohne Vorwahl, prüfen kann er sie nicht. Nach einem Jahr messen.
- Die Zahl der Tour-Wechsel zwischen Personen (5) macht die Tour lebendig, aber als Einzelnutzer fühlt sich
  das Wechseln über den Avatar etwas künstlich an.
