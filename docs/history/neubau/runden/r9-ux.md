# R9 · UX – eine Maske für alles, Vorlagen ohne Formulare

Team: Product Design, UX-Research (Halle/KMU), Interaction Design. Grundlage: Prototyp ohne Tour selbst
durchgeklickt (1280 und 390 px), Baukasten `zielbild-v71.html#baukasten`, `r8-werkstatt.md`,
Design-System. Eigene Bilder: `/tmp/claude-0/s/067316962092/scratchpad/r9ux/`. Das Repo ist unverändert.

**Urteil.** Das Modell ist gut, aber die Oberfläche zeigt das Modell statt der Arbeit. Fast jeder
Bildschirm erklärt sich in grauen Sätzen, zeigt die Mechanik als Etiketten («einmal für den Auftrag»)
und fragt über Auswahllisten. Richtig gemacht sind bisher nur die grossen Antwortknöpfe der Werkstatt
(`r8/d-20.png`); von dort aus bauen wir alles.

---

## 1 · Kritik – die 14 schlimmsten Probleme

| # | Wo | Problem | Beleg |
|---|---|---|---|
| 1 | Kopf | **Rollen-Umschalter Büro · Werkstatt · Inhaber** ergibt drei Produkte mit drei Navigationen. Die Werkstatt hat keine Suche, kein «Neu» und keinen Feed. Das widerspricht «eine Maske». | `r9ux/d-13-werkstatt.png`, `r9ux/d-00-start.png` |
| 2 | Feed | **9 Filter mit Zahlen in 5 Zeilen** füllen am Handy 40 % des Bildschirms, bevor eine Aufgabe zu sehen ist. Die Filter bilden Tabellen ab, nicht Fragen. | `r9ux/m-00-start.png` |
| 3 | Zu tun | Der Satz «Abgeleitet: was jemand mit deiner Kompetenz … Nie von Hand angelegt, nie abgehakt.» ist Architektur. Das Etikett «Kommunizieren» an jeder Aufgabe ist Rauschen. | `r9ux/d-00-start.png` |
| 4 | Start | Der Slogan füllt die halbe Fläche. Die eine nächste Aufgabe steht klein in einer Liste. | `r9ux/d-00-start.png` |
| 5 | Auftrag | **Man sieht nicht, wo er steht.** Der Kopf zeigt Nummer, Kunde, «Fassung 2» und ein blasses «Im Prozess». Welcher Schritt, wer, Termin und Geld stehen erst nach dem Scrollen, verteilt auf Etiketten. | `r9ux/d-03-auftrag-kran.png`, `…-s1.png`, `r9ux/m-03-auftrag-kran.png` |
| 6 | Auftrag | **Mechanik als Etiketten im laufenden Auftrag**: «einmal für den Auftrag», «für jedes Stück einzeln», «läuft auch nach Ende». Schritt 7 trägt 7 Etiketten in 3 Zeilen. | `r9ux/d-03-auftrag-kran-s1.png` |
| 7 | Ablauf | **Buchstaben-Kreise P T R N V D B** sind Geheimsprache; «P» ist dort auch der Avatar. Das verstösst gegen «Lucide statt Text». | `r9ux/d-05-vorlage-s1.png`, `r8/d-27.png` |
| 8 | Schritt | **Sieben Auswahllisten in einer Karte** (Werkzeug, Wer, Nicht dieselbe Person, Antwort, nochmal ab, Nur wenn, Gilt), dazu zwei Kästchen und ein Satz, der mitten im Feld umbricht. «Prüfen – heute: Datenerfassung». | `r9ux/d-20-stepedit-crop.png` |
| 9 | Vorlage | Drei Erklärblöcke über dem Ablauf («Das Rezept …», «Geschützt. Fassung 3 …», ein ausgegrauter Knopf samt Begründung, «Faustregel …»). Der erste Schritt beginnt erst bei 600 px. | `r9ux/d-05-vorlage.png` |
| 10 | Werkstatt | Ruedi bekommt eine Prüfung, die er nicht machen darf («Darfst du nicht», rot). Über den Antworten steht die ganze Regelmechanik (Pflicht, Soll, Weiche, «für jedes Stück»). | `r8/d-27.png`, `r8/m-28.png` |
| 11 | Abweichung | Ein Dialog mit Segment, zwei Feldern, 4 Zeilen Infoblock und «Abbrechen/Speichern». Mit Handschuhen ist das zu viel. | `r8/d-24.png` |
| 12 | Neuer Auftrag | Zwei Auswahllisten, dann «Beim Anlegen passiert» mit 4 Punkten und «Vorher gibt es nichts am Server». (Die Startwerte als Segmente sind schon richtig.) | `r9ux/d-12-neworder.png` |
| 13 | Los/Stück | Zwei gelbe Kästen («Lücken zeigt das System offen …», «Grenze, ehrlich …») warnen nicht vor **diesem** Los. So wird Gelb wertlos. Jeder Abschnitt hat links einen Erklärsatz. | `r9ux/d-07-los.png`, `r9ux/d-06-stueck.png` |
| 14 | Zahlung | Der Kopf sagt «Zahlung 100000598-1» statt «Fritz Keller · CHF 41'726.60, davon 12'517.98 bezahlt». Der Schrittzeiger beginnt mit «Entwurf». | `r9ux/d-08-beleg.png` |

Nebenbei: Die Tour-Leiste deckt 25 % (Desktop) bis 40 % (Handy, `r8/m-22.png`) und verzerrt jedes
Urteil. In jeder Feed-Zeile steht die Objektnummer, obwohl niemand beim Lesen nach ihr sucht.

---

## 2 · Gestaltungsprinzipien (prüfbar)

| # | Regel | Prüfung | Vorbild |
|---|---|---|---|
| P1 | **Eine Maske.** Was man sieht, folgt aus Rechten und Kompetenz, nie aus einem Umschalter. | 0 Umschalter; eine Route je Ansicht für alle | Linear, Things |
| P2 | **Je Bildschirm eine Frage.** Start «Was jetzt?» · Datensatz «Wo steht es?» · Erfassen «Wie ist es?» | ≤ 1 gefülltes Element (Knopf) | Apple HIG «Clarity» |
| P3 | **Der Kopf beantwortet alles Wichtige**: Zustandsbild, ≤ 4 Kennzahlen, 1 Handlung, ohne Scrollen auf 390 × 844 | alles über 600 px | Uber-Fahrt, Airbnb-Buchung, Wallet |
| P4 | **Eine nächste Handlung = ein grosser Knopf** (48 px, Halle 64), der Rest im ⋯ | ≤ 1 primärer Knopf | Uber «Bestätigen» |
| P5 | **Kein Dropdown.** ≤ 3 → Segment, ≤ 7 → Etiketten-Reihe (6 px, keine Pillen), mehr → Suchblatt | `<select>` 0-mal (ESLint-Wächter) | iOS-Einstellungen, Karten |
| P6 | **Gezeigt wird, was ist.** Die Erklärung steckt in ⓘ (Hover am Desktop, langes Drücken am Touch) | ≤ 1 grauer Satz je Abschnitt | Things, Linear |
| P7 | **Zustand, nicht Mechanik.** Regeln stehen nur in der Vorlage. | Regel-Etiketten ausserhalb der Vorlage: 0 | Uber zeigt das Auto, nicht den Dispatch |
| P8 | **Status als Bild + Wort.** Gefüllt = erledigt, Ring = dran, leer = kommt | jedes Bild mit Wort («nie nur Farbe») | Paketverfolgung, Activity |
| P9 | **Direkt am Ding.** Station tippen, Antwort ziehen, Wort im Satz tippen | jede Geste hat Tipp- und Tastaturweg | Things, Kurzbefehle |
| P10 | **Suche ist der Hauptweg**: Datensätze, Handlungen, Fragen | jede Handlung ist über die Suche erreichbar | Spotlight, Raycast, ⌘K |
| P11 | **Normales leise, Ausnahmen laut.** Rot = bei mir zu tun / Fehler, Amber = wartet | ohne Ausnahme ist der Bildschirm schwarz-grau | Linear, Health |
| P12 | **Daumen zuerst.** Zuerst wird die 390-px-Skizze gebaut, Ziele ≥ 44 px, die Handlung steht unten | Skizze vor Desktop | Apple HIG, Uber |

---

## 3 · EINE Maske für alles

**Gerüst, auf allen Geräten gleich:**
- **Jetzt** (Start): oben MEINE eine Aufgabe (bestehende Regel `tasks.view`: genommen, sonst die
  früheste nehmbare), darunter «Danach» (3 Zeilen) und «Läuft» (was ich verfolgen darf, je mit
  Mini-Linie).
- **Suche/Kommando** ersetzt die Filter: am Handy als festes Feld unten, am Desktop über ⌘K bzw. `/`,
  mit Scan im Feld.
- **Datensatz als Karte**: Kopf nach P3, darunter zugeklappte Abschnitte. Am Desktop steht er rechts
  der Liste, am Handy kommt er als Blatt von unten.
- **«+»** ist das bestehende Gespräch.

**Gleiche Maske, andere Rechte:** Ruedi sieht in «Jetzt» seine Aufgabe mit «Scannen» und unter
«Läuft» nur Aufträge mit seinen Schritten, ohne Geld. Das ist die Werkstatt-Maske, nur ohne eigenes
Produkt. Sandra sieht oben die Mail und unter «Läuft» die Beträge. Der Inhaber hat in «Läuft» eine
Zeile mehr: «CHF 54'000 offen · 2 Termine knapp · 1 Vorlage wartet». **Hallen-Tablet:** Den Handelnden
bestimmt ein Badge-Scan oder Passkey je Vorgang, nach 10 Minuten Ruhe ist die Person abgemeldet. Das
ersetzt «R. Kunz | M. Brunner».

**Kopf eines Datensatzes (für jede Art gleich gebaut):**
```
[Symbol] Heukrananlage Keller, Sirnach                ⋯
         Fritz Keller · bis 29.1.
 ●──●──●──●──●──◉──○ │ ○        Abnahme · M. Brunner, seit 2 Tg
 1/1 Stück     CHF 29'209 offen     43 Tage
 [            Abnahme erfassen            ]   ← nur wenn ICH kann
```
Kennzahlen (≤ 4, nur nicht leere): **Auftrag** Stücke ✓/✕/gesamt · Geld offen · Tage bis Termin ·
Abweichungen · **Person/Firma** offene Anliegen · laufende Aufträge · Geld offen · letzter Kontakt ·
**Stück** Ort · Zustand · gehört · Auftrag · **Los** Rest/Menge · Ort · Zeugnis · verbaut in n ·
**Vorlage** gilt Fn · laufende Aufträge · Lücken · Abweichungen · **Zahlung** Betrag · bezahlt ·
fällig · Stufe als Bild.

---

## 4 · Vorlagen bauen ohne Formulare

### Bewertung der Ideen

| Idee | Urteil |
|---|---|
| Linie, Stationen einfügen | **Kern.** Einfach, passt aufs Handy, gibt es schon. |
| Stationen frei auf einer Fläche (Graph) | **Spielerei.** Layout und Überkreuzungen machen es schwer, am Handy unbrauchbar. |
| Weiche: Linie von der Antwort ziehen | **Ja, als Abkürzung am Desktop.** Am Touch deckt der Finger das Ziel; der Tippweg ist der Hauptweg. |
| Zurück als Bogen, Zahl antippen | **Kern.** Sofort verständlich, der Baukasten zeigt es schon. |
| «Nur wenn» als Weichen-Symbol | **Ja**, mit der Bedingung als Wort darunter. |
| Schild = Pflicht | **Ja**, trivial. |
| Zwei Gesichter mit Strich | **Ja, mit Wort**; das Symbol allein ist unklar. |
| Satz mit antippbaren Wörtern | **Beste Idee.** Liest sich wie Reden, ersetzt jedes Feld und ist zugleich die Ansicht. |
| Vorlage aus Gespräch | **Ja**, als Start und für Änderungen; das Ergebnis ist immer ein markierter Entwurf. |
| Vorlage aus Vormachen | **Nur schwach.** Der erste Auftrag ist selten sauber. Abweichungen aus Aufträgen werden «Geist-Stationen» zum Übernehmen. |
| Durchspielen mit Punkten | **Ja, zum Verstehen.** Die Prüfung selbst läuft dauernd, nicht auf Knopf. |

### Empfehlung: «Linie + Satz», das Gespräch als Startrampe

Drei Teile: **die Linie** (Reihenfolge), **der Satz** je Station (was, wer, was festgehalten wird),
**die Ränder** (was eine Antwort ändert). Dazu kommt eine **Live-Prüfung**.

**4.1 Die Linie.** Sie steht senkrecht, auf jedem Gerät. Eine Station ist eine Zeile von 56 px mit
**Lucide-Symbol in der Familienfarbe** statt Buchstabe (Hammer Arbeiten, Messuhr Prüfen, Schere
Zuschneiden, LKW Bringen, Pfeil-rein Eingang, Franken Rechnung, Blatt Dokument), dem Titel und rechts
höchstens drei Zeichen: ⛨ Pflicht · `users` mit Strich (nicht dieselbe Person) · Weiche (nur wenn).
- **Je Stück oder einmal** zeigt die Form, nicht ein Etikett: drei gestapelte kleine Kreise gegen einen
  Kreis. Die Vorbelegung kommt aus dem Wort (Prüfen/Arbeiten je Stück, Rechnung/Bringen einmal).
- **«Läuft auch nach Ende» entfällt als Begriff.** Unter der Linie liegt die Zone **«Zum Schluss»**
  (Haarlinie mit Wort). Was dort steht, läuft für jedes Stück, auch für ein abgebrochenes
  (zurückbringen, Lieferschein, Rechnung). Eine Station zieht man hinein oder hinaus; die Regel wird
  so zum Ort.
- **Startwerte** stehen als Kopf der Linie: «Beim Start: [Abholen? ja|nein] [Kolben-Ø 40|50] +».
- **Einfügen**: `+` auf der Linie (Desktop beim Zeigen, Touch immer als Punkt) öffnet ein Blatt
  **Palette** mit Suchfeld «Was passiert?» (Synonyme aus r8), darunter 7 Kacheln (Symbol + Wort) und
  «Mehr» mit 6 weiteren. Tippt man frei «Druck prüfen 250 bar», schlägt das System Prüfen, Titel und
  Messwert in bar vor; Enter übernimmt.
- **Verschieben**: am Griff ⋮⋮, am Touch nach langem Druck (300 ms, Haptik), mit der Tastatur über
  Alt+↑/↓. Ein Bogen wandert mit; wird er ungültig, ist er sofort rot.

**4.2 Der Satz** ersetzt die Karte mit 7 Auswahllisten. Ein Tippen auf die Station klappt darunter
den Satz auf:

> **[Prüfen]** · **[Druckabfall]** in **[bar]**, gut bis **[2.0]**. Macht **[jemand mit Prüfen]**,
> **[nicht wer «Dichtungen einbauen» machte]**. **[⛨ Pflicht]** · **[für jedes Stück]** · [+ Anleitung] [+ Unterlage]

- Jedes fette Wort ist ein **Token** (6 px, gepunktet unterstrichen). Ein Tippen öffnet am Wort ein
  Popover:
  - Auswahl ≤ 7: Etiketten-Reihe (z. B. die 8 Kompetenzen als Symbol + Wort).
  - Zahl: Ziffernblock mit Einheit und − / +.
  - Bezug auf eine Station: **die Linie selbst wird zur Auswahl**. Gültige frühere Stationen bekommen
    einen Ring, alles andere wird grau.
  - Schalter (⛨): Tippen schaltet um, durchgestrichen bedeutet aus.
- **Antwort-Art** ist das erste Token mit 6 Symbolen: ✓ erledigt · Ja/Nein · Auswahl · Zahl · Foto ·
  Unterschrift. Ändert man sie, baut sich der Satz neu.
- Ein fehlender Pflichtwert ist eine **Lücke** im Satz («gut bis [ __ ]», roter Punkt). Tab springt
  zur nächsten Lücke.
- Zugeklappt zeigt die Station denselben Satz kurz und grau unter dem Titel («Druckabfall ≤ 2.0 bar ·
  Prüfen · ⛨»). Eine zweite Darstellung gibt es nicht.

**4.3 Die Ränder.** Eine Station mit Antworten trägt rechts **Antwort-Etiketten** (`gut` `nicht gut`),
jedes mit einem Anfasser-Punkt. Ohne Regel laufen alle geradeaus weiter. Es gibt genau vier Folgen:
1. **weiter**: Vorgabe, keine Linie.
2. **nochmal ab …**: Bogen nach oben, Zahl «2×» am Bogen.
3. **nacharbeiten**: eingerückte, gestrichelte Station unter der Prüfung, die zur selben Prüfung
   zurückführt (r8 §1c), Zahl «2×».
4. **endet**: Fähnchen mit Ausgang `gesperrt` · `verschrottet` · `zurück an Kunde`; nach einer
   Prüfung ist «gesperrt» vorbelegt.

Am Ende eines Bogens steht ein Fähnchen «dann gesperrt»; ein Tippen darauf zeigt die drei Ausgänge.

| Eingabe | Geste |
|---|---|
| Maus | Den Anfasser ziehen. Gültige Ziele leuchten (frühere Stationen = nochmal ab; Zone unter der Station = nacharbeiten; rechter Rand = Ende), ungültige bleiben grau (spätere, «Zum Schluss»). Loslassen legt die Regel an, die Zahl ist 2. |
| Touch | Das Etikett antippen. Ein Blatt «Wenn ‹nicht gut›:» bietet 4 grosse Zeilen. Bei «nochmal ab …» schliesst es sich, die Linie markiert gültige Stationen, ein Tippen wählt. Ziehen geht nach langem Druck, ist aber nie nötig. |
| Tastatur | Tab erreicht das Etikett, Enter öffnet dieselbe Liste, ↑/↓ wählt das Ziel, Enter bestätigt, Esc bricht ab. |
| Zahl | Ein Tippen auf «2×» öffnet einen Stepper am Bogen (− 2 +, 1–5); Ziffern gehen direkt. |
| Entfernen | Bogen antippen → ✕, oder den Anfasser aufs Etikett zurückziehen. |

**«Nur wenn»**: Ein Tippen auf das Weichen-Symbol (bzw. `[immer]` im Satz) zeigt **nur frühere Fragen**
(Startwerte, frühere Antworten) als Etiketten («Abholen? → ja»). Die Station wird dann blass und
gestrichelt, darunter steht «nur wenn abholen». Spätere Fragen sind nicht wählbar.

**4.4 Live-Prüfung.** Der bestehende Motor rechnet nach jeder Änderung still (< 100 ms). An der
Station erscheint ein roter Punkt für ✕ (geht nicht) oder ein amberfarbener für ! (prüf das). Im Kopf
steht «1 Lücke»; ein Tippen springt hin, und der Satz zeigt die Stelle mit Behebung («Nur bei
‹Kolbenstange beschädigt›? [So machen]»). ▶ **Abspielen** lässt einen Punkt je Weg durchlaufen
(250 ms je Station; bei «weniger Bewegung» eine Liste der Wege). Ist alles ruhig, heisst es «Keine
Fehler gefunden», die Grenze der Prüfung steht im ⓘ.

**4.5 Fassung und Freigabe.** Wer in eine geltende Fassung tippt, öffnet den Entwurf. Oben steht
dann eine Leiste «Entwurf Fassung 4 – gilt erst nach Freigabe». Es gibt keinen eigenen Knopf zum
Entwerfen und keinen Schutz-Block. Wer nicht darf, sieht die Ansicht und im ⋯ «Rückmeldung
schicken». **Der Vergleich ist die Linie**: neu = grüner Rand links, entfernt = durchgestrichen und
blass, geändertes Token amber hinterlegt mit altem Wert im Hover. **Freigeben** (Kopf, aktiv bei
0 ✕) öffnet ein Blatt mit «Warum?» (Text oder Diktat). Lockert die Änderung ein ⛨, heisst der Knopf
«An Martin Brunner zur Bestätigung». Martin bekommt eine Aufgabe, sieht dieselben Markierungen und
hat zwei Knöpfe.

**4.6 Gespräch und Vormachen.** Eine leere Vorlage ist ein Feld mit Mikrofon: «Erzähl, wie es
abläuft.» Die KI baut die Linie über die bestehende Tür als Vorschlag. Unsichere Werte bleiben
**Lücken**, die KI rät nie. Unten an jeder Linie steht «Sag, was anders sein soll» («nach dem Prüfen
höchstens zweimal nacharbeiten, dann sperren»). Das ergibt einen markierten Entwurf wie unter 4.5 mit
«Übernehmen» und «Weg». **Vormachen, realistisch:** Abweichungen aus Aufträgen erscheinen als
**Geist-Station** (gestrichelt, blass) mit «3× in 12 Monaten eingeschoben · [Übernehmen]».

---

## 5 · Werkstatt und Erfassen

Grundsatz: Ein Bildschirm ist ein Stück und eine Frage. Gescannt wird zuerst, die Ziele sind
≥ 64 px. Es gibt keine Dialoge und keinen Text ausser bei «nicht gut».

1. «Jetzt» zeigt die Aufgabe mit **[ Scannen ]** (64 px). Die Kamera öffnet bildschirmfüllend.
2. Danach kommt der Erfass-Bildschirm. Bei mehreren Stücken steht oben eine Punktreihe (●○○
   Zylinder 1 von 3); nach jeder Antwort geht es weiter zum nächsten Stück bzw. Scan.
3. **Antwort = erledigt.** Es gibt kein «Erfassen» und kein «Speichern». Danach steht 5 s lang
   «✓ Zylinder 1 · gut [Rückgängig]» (Gmail-Muster), Bestätigungsdialoge gibt es nicht.
4. **Wischen** bleibt beim Kommen/Gehen der Zeiterfassung. Für Antworten ist es mit Handschuhen zu
   langsam, und die Rückgängig-Zeile schützt genauso.

**Antwort-Arten.** Erledigt: ein Knopf über die ganze Breite. Ja/Nein bzw. gut/nicht gut: zwei
Flächen je halbe Breite, 96 px hoch, vorher neutral, die gewählte wird grün bzw. rot. Auswahl ≤ 4:
gestapelte Flächen, bei mehr eine Suche. **Messwert**: eigener Ziffernblock (nie die
Systemtastatur), die Zahl 48 px mit Einheit, darunter ein **Balken mit der Gut-Zone** und einem
Zeiger, der mitläuft. «OK» ist ausserhalb der Zone rot und heisst dann «nicht gut erfassen». Foto:
Die Kamera öffnet sofort, danach «Nochmal». Unterschrift: ein Feld über die ganze Breite, «Fertig»
erst mit Tinte.

**Text braucht es nur an drei Stellen, Mikrofon ist dort vorgegeben:**
- «Nicht gut» → **Befund**: Foto und ein Satz.
- ⋯ → **«Anders gemacht»**: ein Satz und ein Foto. Ob eingeschoben oder ausgelassen, schlägt die KI
  aus dem Satz vor, der Mensch tippt ✓. Das ersetzt den Dialog `r8/d-24.png`.
- **Notiz** am Stück.

**Die Halle sieht nicht:** Regeln, Fassung, Weiche, Kompetenz, Nummern. ⛨ steht klein am Titel mit ⓘ.
Eine Aufgabe, die man nicht tun darf, erscheint nicht. In «Erledigt» steht das eigene Stück mit
«wartet auf Prüfung».

---

## 6 · Bildschirme

Raster 8 px; Rand 16 / 24 / 32 (Handy/Tablet/Desktop); Text höchstens 680 px breit.

**(a) Start / Jetzt** (Handy; Desktop: links 360 px «Jetzt», rechts der Datensatz)
```
INEXXIO                         (C)
Jetzt                                   Inter Tight 28
┌───────────────────────────────┐
│ ✉ Hans Meier · seit 08:06      │       Karte 8 px, Haarlinie
│ 3 Hydraulikzylinder undicht    │       17/600
│ ✦ Auftrag vorbereitet          │       KI = 1 Zeile, Slate
│ [   Antworten   ]  [Auftrag]   │       primär Ink 48
└───────────────────────────────┘
Danach
● Offerte Keller freigeben             rot = meins, grau = nehmbar
○ Abnahme Durchbiegung        31.1.
Läuft
Heukran Keller   ●●●●●◉○○   6/8         Mini-Linie statt Etikett
Zylinder Keller  ●●◉○○○○○   3/9
[ 🔍 Suchen · Scan · Befehl ]   [+]      fest unten, 48
```
Ist nichts zu tun, steht «Nichts für dich gerade», darunter klein die Haltung.

**(b) Auftrag**
```
📋 Hydraulikzylinder abdichten                     ⋯
   Hans Meier · Landtechnik Meier · bis 29.1.
 ●──●──●──◉──○──○ │ ○──○──○                    │ = Zum Schluss
          Druckprüfung
 Zyl 1 ✓   Zyl 2 ◉ 2. Mal   Zyl 3 ✕ nicht reparierbar
 ✓1 ✕1 /3      CHF 1'264 zugesagt      43 Tage
 [        Druckprüfung erfassen        ]   sonst: «M. Brunner ist dran»
 Ablauf             9 Schritte · 1 Abweichung   ›
 Stücke             3                           ›
 Geld               CHF 1'264.77                ›
 Verlauf, Dokumente 7                           ›
```
Aufgeklappt ist der Ablauf eine senkrechte Linie mit Zustand je Station (erledigt: Person und Zeit
grau · dran: Ring + Person · kommt: leer), ohne Regel-Etiketten. Eine Abweichung ist eine
eingeschobene Station mit amber Rand. «Eingefroren aus F2» steht nur im ⋯.

**(c) Person / Firma**
```
(HM) Hans Meier                           ✆  ✉  ⋯
     Werkstattchef · Landtechnik Meier AG
 1 offen    1 Auftrag läuft    CHF 0 offen    heute
┃ 3 Hydraulikzylinder undicht          08:06       offenes Anliegen zuerst
┃ Hallo zusammen, wir haben 3 …  [mehr]
┃ ✦ Auftrag «Zylinder abdichten», 3 Stk   [Öffnen]
 Antworten …                              🎤  ➤    Eingabe ohne Kastentitel
 Verlauf (Mails, Aufträge, Zahlungen gemischt)
 Stammdaten ›   Adressen ›
```
Eine Firma ist gleich gebaut, mit den Kennzahlen Personen · Aufträge · Geld offen · Kunde seit.

**(d) Stück mit Lebenslauf**
```
🏷 Heukrananlage HK Keller                    [QR] ⋯
◉ Im Prozess · Kunde, Hof Egg 3 · gehört uns
│ heute    Abnahme Durchbiegung · wartet               oben = jetzt
● 15.12.   Hubwerk SN 588 eingebaut · R. Kunz
│          └ 8 × Schraube M12, Los H-2231       ›     eingerückt = Material
● 12.12.   Anlage angefangen · R. Kunz
Steckt drin: Hubwerk SN 588 ▸ Los H-2231               Pfad, antippbar
```
Das Los ist das Spiegelbild «Wo steckt es»: ein Baum (Rest grau, verbaut schwarz), «Rest sperren» im
⋯. «Ohne Zeugnis» erscheint nur, wenn es zutrifft, dann als rotes Etikett im Kopf.

**(e) Vorlage bauen**
```
⟿ Hydraulikzylinder abdichten    F3 gilt   ▶   ✓ Keine Fehler
Beim Start: [Abholen? ja|nein] [Kolben-Ø 40|50] +
 🚚 Beim Kunden abholen           ⑂ nur wenn abholen       blass, gestrichelt
 🔍 Befund            ⦂  [nur Dichtungen] [nicht reparierbar]──▶ ⚑ endet
 🔨 Dichtungen einbauen ⦂                       ◀──╮
 🔍 Druckprüfung 250 bar ⦂ ⛨ 👥̸  [gut] [nicht gut]─╯2×  ⚑ dann gesperrt
    Druckabfall ≤ 2.0 bar · Prüfen · nicht wer «Dichtungen»
─ Zum Schluss ─────────────────────────────────
 🚚 Zurück zum Kunden · 📄 Lieferschein · Kunde · ₣ Rechnung
 Sag, was anders sein soll …                         🎤
```
⦂ = je Stück. Am Handy stehen die Antwort-Etiketten unter dem Titel, die Bögen links der Linie.

**(f) Werkstatt-Schritt (Tablet hoch / Handy)**
```
‹ Druckprüfung 250 bar                ⛨   Ruedi Kunz
  Zylinder 2 · ●●○ · 2. Mal
  10 min bei 250 bar halten                ⓘ
              1.2  bar                     48 px
  ├────────█████┤────────┤                 Gut-Zone ≤ 2.0
  [1][2][3] / [4][5][6] / [7][8][9] / [.][0][⌫]   Tasten 72 px
  [            OK · gut             ]      64 px
                                ⋯ anders gemacht
```

**(g) Rechnung/Offerte freigeben**
```
Rechnung an Hans Meier                       CHF 1'264.77
zahlbar bis 16.1.2027 · QR
┌────────────────────┐   Auffällig:
│ A4-Vorschau        │   ! Polieren 0.– (Kulanz)     › springt hin
└────────────────────┘
Mail: «Ihre Rechnung über CHF 1'264.77 …»          ›
[     Freigeben und senden     ]          Nur ablegen
```
Neben der Vorschau stehen **nur Auffälligkeiten** (Preis 0, Abweichung, Fremdwährung, fehlender
Zollwert), sonst «Alles wie zugesagt». Die Positionen stehen im Papier und werden nicht wiederholt.
Danach zeigt der Kopf der Zahlung ○ Offerte ● Zusage ● Rechnung ○ bezahlt und den offenen Betrag.

**(h) Suche / Kommando**
```
🔍 keller rech|                                     ⌘K
Datensätze   ₣ Rechnung 100000598-1 · Fritz Keller · offen
             👤 Fritz Keller · Landwirt, Sirnach
Handlungen   ↗ Rechnung für «Heukran Keller» stellen      nur, was ich darf und was jetzt geht
             ✉ Mail an Fritz Keller
Frage        ✦ «keller rech» fragen …
```
Ist das Feld leer, zeigt es die zuletzt geöffneten Datensätze, «Neu: Auftrag · Person · Vorlage ·
Artikel» und Typen als Wörter. Ein Scan öffnet das Stück direkt. ↑/↓ und Enter öffnen, ⌘Enter führt
aus, Tab grenzt auf einen Typ ein.

**(i) Handy.** Unten stehen die Suche (48 px) und «+». Ein Datensatz kommt als Blatt von unten (92 %);
nach unten wischen schliesst, vom linken Rand wischen führt zurück. Der Kopf passt in 360 px (Titel
22 px umbrechend, Linie mit 8-px-Stationen, Kennzahlen 2 × 2). Die Sprungleiste entfällt, Abschnitte
sind aufklappbare Zeilen. Werkstatt-Bildschirme füllen das ganze Gerät ohne ERP-Kopf.

**Farben, Schrift, Bewegung.**
- Farben folgen v4. **Rot nur für «bei mir zu tun» und Fehler**, nicht für den Hauptknopf: Heute sind
  «Auftrag anlegen» und «Erfassen» rot, das verwässert Rot. Primär ist Ink. Amber = wartet/Wiederholung,
  Grün = erledigt, Slate = KI und Links. Familienfarben stehen nur im Stations-Symbol.
- Schrift: Titel Inter Tight 600 28/22; Kennzahlen Inter 600 17 tabellarisch, Wort darunter 12 grau;
  Text 14; in der Halle 17 und Messwert 48. Höchstens drei Grössen je Bildschirm.
- Abstände: Kopf 24, Gruppen 32, Zeilen 48 (Touch) bzw. 40.
- Bewegung 120–180 ms, `--ease-out`, und nur mit Sinn: Ein Blatt kommt von unten; eine Station wächst
  aus dem «+»; ein Bogen zeichnet sich beim Loslassen; die Punktreihe springt nach. «Abspielen» läuft
  nur auf Wunsch. Bei `prefers-reduced-motion` steht alles still.

---

## 7 · Weglassen / hinter einen Klick

**Weg:**
- Rollen-Umschalter (zum Vorführen nur für den Admin: ⋯ → «Als … ansehen») und Personen-Umschalter
  am Tablet (→ Badge)
- die 9 Filter mit Zahlen
- die Sätze «Zu tun für … – Abgeleitet …» und «Die Werkstatt sieht nur …»
- Kompetenz-Etiketten an Aufgaben
- die Etiketten «einmal für den Auftrag», «für jedes Stück einzeln», «läuft auch nach Ende»
- die Buchstaben-Kreise
- Erklärsätze links an Abschnitten, «Faustregel …», «Das Rezept …»
- die gelben Erklärkästen am Los
- «Beim Anlegen passiert» und «Vorher gibt es nichts am Server»
- «Die KI führt nie selbst aus …» unter jedem Vorschlag (steht einmal im ⓘ)
- «– bitte wählen –» und «– heute: Datenerfassung»
- der ausgegraute Knopf «Neue Fassung entwerfen» samt Begründung
- «Entwurf» im Schrittzeiger der Zahlung
- die Tabelle «Vergleich zu Fassung 3»
- der Knopf «Alle Fälle durchspielen»
- Rot als Hauptknopf

**Hinter einen Klick:**
- Objektnummer (im Kopf beim Zeigen, in Listen nie) und QR
- «Eingefroren aus Fn» mit den Startwerten
- «Tatsachen (Log) zeigen»
- Fassungen, verantwortliche und zweite Person
- der Abschnitt «Abweichungen aus Aufträgen» (→ Geist-Stationen)
- Positionstabelle und Geld-Zeilen
- die Anleitung eines Schritts (die 1. Zeile bleibt sichtbar)
- die Sprungleiste (Desktop nur ab 5 Abschnitten)

---

## 8 · Risiken

| Risiko | Abfangen |
|---|---|
| **Versteckte Gesten** (niemand weiss, dass man ziehen kann) | Jede Geste hat einen sichtbaren Tippweg. Beim ersten Mal steht **ein** Hinweis direkt am Element («Tipp auf ‹nicht gut›, um festzulegen, was dann passiert»), danach verschwindet er. |
| **Listen ohne Filter nicht mehr gefunden** («alle offenen Rechnungen») | Die Suche kennt Typen und Zustände als Wörter, das leere Feld schlägt sie vor, gespeicherte Suchen lassen sich in «Jetzt» anheften. Test: Jede heutige Filterliste ist in ≤ 2 Tippen erreichbar. |
| **Zu wenig für Revisor/Treuhand** | ⋯ → «Alle Angaben» klappt alles auf, mit Nummern und Log, und bleibt je Person gemerkt. |
| **Kennzahl verschweigt** («1/3 fertig» ohne «1 nicht reparierbar») | Enden werden getrennt gezählt (✓1 ✕1). Jede Ausnahme hat ein Etikett im Kopf; nie nur Farbe. |
| **Symbole mehrdeutig** (Lupe = Prüfen oder Suchen?) | Im Ablauf steht immer der Titel daneben. Die 13 Symbole vorher mit 5 Leuten testen; das Ziel sind 80 % ohne Wort, sonst wird getauscht. |
| **KI baut falsch, Mensch nickt ab** | Das Ergebnis ist immer ein markierter Entwurf, unsichere Werte bleiben Lücken. Freigabe nur mit Grund und 0 ✕; ⛨ lockern nur zu zweit. |
| **Rückgängig verpasst** | «Berichtigen» im Lebenslauf (Gegenbuchung), solange der nächste Schritt nicht begann; an einer Pflichtprüfung nur zu zweit. |
| **Gemeinsames Tablet** (Ruedi tippt für Martin) | Badge je Vorgang, Abmeldung nach 10 Minuten, der Name gross oben auf jedem Erfass-Bildschirm. |
| **Die Maske wird wieder voll** | Feste Grenze: Kopf = Bild + ≤ 4 Zahlen + 1 Knopf. Neues kommt in Abschnitte oder ins ⋯; ein Wächter zählt die Elemente im Kopf. |
| **Vielarbeiter am Desktop gebremst** (50 Rechnungen) | Tastatur zuerst: ⌘K, J/K für nächste/vorige Zeile, E erledigt, Enter öffnet; die Liste steht links dauerhaft. |

---

## Reihenfolge

1. **Kopf nach P3 und Mechanik-Etiketten raus**: grösster Gewinn, kleiner Bau.
2. **«Jetzt» + Suche** als Start; Umschalter und Filter weg.
3. **Erfassen nach §5**: Ziffernblock, Antwort = erledigt, Rückgängig.
4. **Vorlage als Linie mit Symbolen und Satz-Tokens** (ersetzt alle Auswahllisten), Zone «Zum
   Schluss».
5. **Antwort-Etiketten** mit Tippweg, danach Ziehen; Live-Prüfung.
6. **Gespräch als Start**, Geist-Stationen aus Abweichungen.

Vor Schritt 4 bauen 5 Personen mit einer Papierskizze «Konsole schweissen, prüfen, höchstens zweimal
nacharbeiten, dann sperren». Ziel: unter 3 Minuten, ohne Hilfe und ohne Frage nach einem Wort.
