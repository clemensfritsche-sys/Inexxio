# R12 · Prozess definieren – radikal einfacher

Stand 18.12.2026 · reine Konzeptarbeit, das Repo ist nur gelesen. Team: Werkstattmeister (WM), Produkt-Design (PD),
Prozessarchitekt (PA), Einsteiger (EI), Red Team (RT). Mockup: `prozess-neu.html`, Bilder `r12/`.

## Kurz für den Inhaber

Eine Vorlage hat künftig nur noch **drei Teile: Start · Schritte · Schluss**. Ein Schritt ist **Was · Wer · Prüfen**.
Mehr gibt es nicht zu lernen. Was ein Schritt im System bewirkt (Material verbrauchen, Ort wechseln, Qualität sichern),
folgt aus dem, was man einträgt, und nicht aus einem Typ, den man vorher wählen muss.
Statt **34 Begriffen mit 40 Werten** kennst du **8 Begriffe**. Im Normalfall triffst du **7 Entscheide je Schritt
oder weniger**, und jeder davon ist eine sichtbare Frage mit 2 bis 4 Knöpfen.

---

## 1 · Diagnose: Warum es wirr ist

**EI (Einsteiger) nach 10 Minuten im Prototyp:** «Ich sehe ‹Rechnung · Rechnung› und weiss nicht, welches Wort was ist.
Bei ‹Lieferschein · Bewegen› dachte ich, der Lieferschein bewegt etwas. ‹endet›, und dann läuft ‹Zum Schluss› trotzdem? Ich
habe nichts falsch gemacht, aber ich habe auch nichts verstanden.»

**Gezählt: was man heute (Fassung 8 / r11) kennen muss, um eine Vorlage zu bauen**

| Gruppe | Begriffe | Werte dahinter |
|---|---|---|
| Was | Werkstattwort, Familie (Farbe), Titel, Teilauftrag/«erst wenn» | 13 Wörter, 5 Familien |
| Wer | Kompetenz («Macht jemand mit …»), «nicht wer X machte» | 8 Kompetenzen |
| Antwort | Antwort-Art, Messgrösse, «gut bis», Einheit | 7 Antwort-Arten |
| Folgen | weiter, nochmal ab …, nacharbeiten, endet, höchstens n×, danach sperren/verschrotten | 4 Folgen, 3 Stückzustände |
| Weichen | Startfragen («Beim Start»), «nur wenn»/immer, Gabelung (entsteht von selbst), gleichzeitig/nach | – |
| Schalter | ⛨ Pflicht, einmal/je Stück, Termin, Hilfsmittel «mit», Material «Nimmt», Grund (Aussondern), Anleitung, Unterlage | – |
| Ablauf | Zone «Zum Schluss», Tor (unsichtbar, wirkt aber), Ausgang erfüllt/teilweise/gescheitert | 3 Ausgänge |
| Freigabe | Fassung, Entwurf, Freigabe mit Grund, zweite Person, Lücke ↔ Hinweis, Durchspielen ▶ | – |

**Insgesamt sind das 34 Begriffe und rund 40 Werte.** Davon sieht man 9 bis 12 in jedem einzelnen Satz, auch wenn sie
ausgeschaltet sind (durchgestrichen: «~~Pflicht~~ · ~~ohne Termin~~ · immer»).

**Wo sich die Wörter widersprechen**

| Bild im Prototyp | Was kollidiert |
|---|---|
| «Rechnung · Rechnung» | Dasselbe Wort steht für Werkstattwort, Titel, Familie und den ganzen Beleg (Offerte → Zusage → Rechnung). «Offerte bis Zusage» ist ebenfalls ein Schritt vom Typ «Rechnung». Die Kompetenz dazu heisst wieder anders: «Verrechnen». |
| «Lieferschein · Bewegen» | Grau steht die **Kompetenz** «Bewegen», sie heisst aber gleich wie die **Familie** «Bewegen». In diese Familie gehört auch «Arbeiten»: Schweissen ist darum grün wie Bringen. |
| «Prüfen» | Ist zugleich Wort, Familie und Kompetenz. Der «Befund» ist ein Prüfen-Schritt, den jemand mit «Bauen» macht. |
| «Arbeiten» ↔ «Bauen», «Bringen» ↔ «Bewegen», «Rechnung» ↔ «Verrechnen» | Das Werkstattwort und die Kompetenz meinen dasselbe, heissen aber verschieden. |
| «endet» ↔ «Zum Schluss» | «endet» beendet nicht: die Schritte «zum Schluss» laufen danach weiter. Gemeint ist: «das Stück fällt aus dem Weg». |
| «Antwort erledigt» | Jeder Schritt hat eine «Antwort», auch wenn man nichts gefragt wird. |
| «nochmal ab …» ↔ «nacharbeiten» | Zwei Folgen, die man nur mit Erklärung unterscheiden kann. |
| Gabelung | Sie entsteht unsichtbar aus zwei «nur wenn» auf dieselbe Frage. Lektion 5 → 6 lässt das Bild springen (r11, Selbstkritik). |

**Ursache (PA):** Die Vorlage zeigt das **Code-Modell**: Familie = Code-Typ, Folge = Weichenart. Sie zeigt nicht die
**Arbeit**. Jede Ausnahme aus den 105 Fällen bekam einen Schalter, und dieser Schalter steht in jedem Satz. Das ist
vollständig, aber es ist eine Programmiersprache.

**WM:** «In der Halle sagt man: Zuschneiden, Schweissen, Martin schaut die Naht an, wenn sie nicht gut ist, nochmal,
nach zweimal raus. Das sind vier Dinge: was, wer, prüfen, was wenn nicht gut.»

---

## 2 · Was eine Vorlage eigentlich soll

1. **Nichts vergessen**: die Reihenfolge der Arbeit.
2. **Wer macht was**: daraus entstehen die Aufgaben.
3. **Qualität sichern**: Prüfpunkte mit Soll, Nachweis im Protokoll, nichts geht ungeprüft hinaus.
4. **Wohin am Ende**: Lager, Kunde, Papiere, Geld.

In 90 % der Fälle reicht dafür eine **gerade Liste** mit Prüfpunkten und einer festen Regel für «nicht gut».
Weichen, Gruppen und Sprünge braucht man selten. Wo man sie braucht, entscheidet ein Mensch besser als eine
vorher gebaute Weiche.

---

## 3 · Ansätze (mindestens drei, grundverschieden)

Bewertung: **R** robust · **E** einfach · **G** günstig (+ / o / –).

| # | Ansatz | Kern | R | E | G | Urteil |
|---|---|---|---|---|---|---|
| A | **Linie + Satz** (heute, r11) | 13 Wörter, Satz mit Tokens, Weichen, Gabelung, Zone | + | – | – | Kann alles, versteht der Inhaber aber nicht. Jeder Fall ist ein Schalter. |
| B | **Checkliste mit Fragen** (Assistent) | Sechs Fragen («Was entsteht? Welche Arbeiten? Was prüfen? Wohin?»), daraus wird eine Vorlage | o | + | + | Beim ersten Mal sehr leicht. Zum **Ändern** braucht es danach doch eine Ansicht der Vorlage. Taugt als Einstieg, nicht als Modell. |
| C | **Start · Schritte · Schluss; Schritt = Was · Wer · Prüfen** (Karten mit sichtbaren Knöpfen) | gerade Liste; Prüfpunkt mit Soll; eine Regel für «nicht gut»; Mechanik folgt aus dem Inhalt | + | + | + | **Empfohlen.** |
| D | **Nur Text + Prüfpunkte** (Laufkarte auf Papier) | Die Vorlage ist eine Arbeitsanweisung als Text, Struktur haben nur die Prüfpunkte | o | + | + | Am einfachsten, aber ohne «wer macht was» gibt es keine Aufgaben, und ohne Material je Schritt keine Stückliste und keinen Nachweis. Zu wenig. |
| E | **Aus Beispielauftrag / KI schlägt vor** | Erzählen oder einen Auftrag vormachen, die KI baut die Vorlage | – | + | o | Als **Beschleuniger** gut. Als Modell nicht: Das Ergebnis muss man verstehen und freigeben. Die KI darf bei Qualität nichts raten, und der erste Auftrag ist selten sauber (r9-ux). |

**Form (PD):** Satz ↔ Formular ↔ Karten. Der Satz versteckt Felder in Wörtern, daher kommt «Rechnung · Rechnung». Ein
Formular mit Auswahllisten ist verboten. **Karten mit sichtbaren Fragen und 2 bis 4 Knöpfen** zeigen jede Wahl
mit ihrem Wort, ohne Dropdown.

**Empfehlung: C**, mit B als leerem Anfang (drei Fragen: Was kommt herein? Welche Schritte? Wohin am Ende?) und E als
Knopf «Sag, wie es abläuft», der dieselben Karten füllt. Alle drei Wege schreiben in **eine** Form.

---

## 4 · Das Modell C

```
VORLAGE
 ├─ START     Stücke: entstehen neu (Artikel) · kommen vom Kunden · vom Lieferanten · aus dem Lager
 │            Geld vorher: nichts · Offerte, Zusage abwarten · + Anzahlung abwarten
 ├─ SCHRITTE  der Reihe nach; jeder:
 │            Was  (eigene Worte)        Wer  (eine Fähigkeit: Werkstatt · Schweisser · Monteur · Elektriker · Prüfer · Lager · Büro)
 │            Prüfpunkte  (je: Frage · Ja/Nein | Messwert Soll ± | Foto | Unterschrift)
 │              Wer prüft:      wer es macht | eine zweite Person
 │              Wenn nicht gut: nacharbeiten (höchstens n×, dann aussortieren) | aussortieren
 │            Mehr (selten): Material je Stück · Wo (bei uns | beim Kunden | auswärts) · immer | manchmal · Anleitung/Unterlagen
 └─ SCHLUSS   Gute Stücke: ins Lager | zum Kunden · Aussortierte: bleiben gesperrt | zurück zum Kunden
              Papiere: Lieferschein · Prüfprotokoll · Konformitätserklärung · Rechnung: keine | am Schluss
```

**Sechs feste Regeln.** Keine davon ist ein Schalter.
1. Jeder Schritt wartet auf den vorigen. Ein Stück geht der Liste nach.
2. Ein Prüfpunkt gilt **für jedes Stück** und ist **immer Pflicht**. Überspringen geht nur als Abweichung im Auftrag, mit
   Grund und Namen.
3. Prüft eine zweite Person, **wartet der nächste Schritt**, bis sie geprüft hat.
4. «Nacharbeiten» heisst: Derselbe Schritt geht mit dem Befund zurück an die Person, die ihn macht, danach wird nochmals
   geprüft. Nach n-mal wird das Stück **aussortiert** (gesperrt). Ob es verschrottet oder doch freigegeben wird,
   entscheidet ein Mensch als Aufgabe.
5. **Der Schluss gilt für jedes Stück, auch für ein aussortiertes.** Damit entfällt die Zone «Zum Schluss».
6. Hinaus geht nur, was alle Prüfpunkte bestanden hat (das Tor). Konformitätserklärung und Prüfprotokoll gibt es nur
   für gute Stücke.

**Woher die Mechanik kommt, ohne Werkstattwort (PA):**

| heute (Wort) | in C |
|---|---|
| Neues Stück, Eingang | Start «entstehen neu» bzw. «kommen vom …» |
| Arbeiten, Zuschneiden | Schritt + Material (auch Menge aus einer Rolle oder Stange) |
| Prüfen, Aussondern | Prüfpunkt + «Wenn nicht gut» |
| Bringen, Auswärts | «Wo» am Schritt; am Ende der Schluss |
| Dokument | Prüfpunkt «Unterschrift», Papiere am Schluss |
| Rechnung | Geld vorher (Start) und Rechnung (Schluss); der Beleg läuft als Spur **neben** dem Ablauf, nicht als Schritt |
| Teilauftrag | eigener Auftrag; fehlendes Material lässt den Schritt warten (Nichtverfügbarkeit ist kein Zustand) |
| Zählen, Ausbauen | Zählen ist eine eigene Handlung «Inventur», keine Vorlage. Ausbauen ist selten und wird eine Abweichung. |

**Ein durchgängiges Muster (eine Quelle, eine Handlung):** Dieselben vier Bausteine (Start · Schritt · Prüfpunkt ·
Schluss) sehen in der **Vorlage**, im **Auftrag**, in der **Werkstatt** und im **Protokoll** gleich aus und tragen
dieselben Wörter. Ein Schritt ist überall eine Karte «Was · Wer · Zustand · ein Knopf». Gehandelt wird nur am Schritt
des Auftrags («Erledigt», «Prüfen»). Eine Aufgabe zeigt dorthin und hat keinen eigenen Knopf daneben. Das passt zu
deinem Entscheid 7b.

### Glossar (8 Begriffe)

| Begriff | heisst |
|---|---|
| **Vorlage** | So machen wir es immer: Start, Schritte, Schluss |
| **Auftrag** | Einmal nach einer Vorlage, mit bestimmten Stücken |
| **Stück** | Das Ding, das durch den Auftrag geht (Konsole, Zylinder, Anlage) |
| **Start** | Was hereinkommt und ob vorher Geld oder eine Zusage nötig ist |
| **Schritt** | Was gemacht wird und wer es macht (eine Fähigkeit) |
| **Prüfpunkt** | Eine Frage mit Soll, die für jedes Stück beantwortet wird; nicht gut → nacharbeiten |
| **Aussortiert** | Nach der letzten Nacharbeit immer noch nicht gut: Das Stück ist gesperrt, ein Mensch entscheidet |
| **Schluss** | Wohin jedes Stück am Ende geht, welche Papiere entstehen, ob eine Rechnung kommt |

**Zählung:** **vorher 34 Begriffe / ~40 Werte → nachher 8 Begriffe, 16 Einstellungen**, jede als sichtbare Frage.
Im 90-%-Fall braucht man davon 7 bis 9 (Stücke, Was, Wer, Prüfpunkt mit Soll, Wer prüft, Wenn nicht gut, Gute Stücke).
Werte: 7 Fähigkeiten und 4 Prüfarten. Alles andere ist ein Knopf mit seinem Wort.

---

## 5 · Drei Beispiele, vollständig

### 5.1 Konsole K-200 schweissen (Lagerfertigung, im Mockup)
- **Start:** entstehen neu · Artikel K-200 · Anzahl beim Auftrag · Geld vorher: nichts
- **1 Zuschneiden** · Werkstatt · Material je Stück: 0.6 m Rundrohr 60×4, 1 × Platte 10 mm
- **2 Schweissen** · Schweisser · Prüfpunkte: «Naht ohne sichtbare Fehler?» Ja/Nein; «Kehlnaht a-Mass» Soll 4 ± 0.5 mm
  · prüft: zweite Person · nicht gut: nacharbeiten höchstens 2×
- **3 Verzinken** · Lager · Wo: auswärts · manchmal
- **4 Kennzeichnen** · Werkstatt · Prüfpunkt «Typenschild angebracht» Foto · prüft selbst
- **Schluss:** gute → ins Lager · aussortierte → bleiben gesperrt · Papiere: Prüfprotokoll, Konformitätserklärung
  (EN 1090 bzw. MaschV) · Rechnung: keine

Durchlauf im Mockup: Stück 1 ist gut. Stück 2 hat a-Mass 3.0 → Nacharbeit 1 von 2 an Ruedi → 4.0 gut. Stück 3 ist
dreimal nicht gut → aussortiert. Verzinken «nicht nötig». Schluss: 2 ins Lager, 1 gesperrt, Konformitätserklärung für 2.

### 5.2 Hydraulikzylinder reparieren (Service)
- **Start:** kommen vom Kunden · Geld vorher: nichts (der Kostenvoranschlag kommt nach dem Befund)
- **1 Beim Kunden abholen** · Lager · Wo: beim Kunden · manchmal
- **2 Befund** · Werkstatt · Prüfpunkte: «Reparierbar?» Ja/Nein; Foto des Schadens · prüft selbst · nicht gut: aussortieren
- **3 Kostenvoranschlag** · Büro · Prüfpunkt «Kunde sagt zu» Ja/Nein · nicht gut: aussortieren
- **4 Kolbenstange richten** · Lager · Wo: auswärts · manchmal
- **5 Dichtungen tauschen** · Werkstatt · Material: 1 × Dichtsatz (wird beim Scannen gewählt) · Prüfpunkt «Druckabfall bei
  250 bar, 10 min» Soll 0 ± 2.0 bar · prüft: zweite Person · nicht gut: nacharbeiten höchstens 2×
- **Schluss:** gute → zum Kunden · aussortierte → **zurück zum Kunden** · Papiere: Lieferschein (Unterschrift Kunde),
  Prüfprotokoll · Rechnung am Schluss (Material + Stunden; für aussortierte die Befundpauschale)

Heute braucht derselbe Fall eine Startfrage «Abholen?», «nur wenn», eine Auswahl-Antwort mit «endet», ⛨, «nicht wer»,
«nacharbeiten 2×» und drei Schritte «Zum Schluss». In C ist das: zweimal «manchmal», zweimal «aussortieren», einmal
«nacharbeiten» und der Schluss.

### 5.3 Heukrananlage montieren beim Kunden (Projekt mit Anzahlung)
- **Start:** entstehen neu · Artikel «Heukrananlage nach Mass» (1) · Geld vorher: **Offerte, Zusage und Anzahlung 30 %
  abwarten**. Der Auftrag beginnt erst, wenn beides da ist.
- **1 Aufmass** · Monteur · Wo: beim Kunden · Prüfpunkte: Spannweite (Messwert, nur festhalten), Foto Stall · prüft selbst
- **2 Kranbahn und Fahrwerk vorbereiten** · Schweisser · Material: Stückliste HK · Prüfpunkt «Nähte ohne Fehler?»
  · zweite Person · nacharbeiten 2×
- **3 Montieren** · Monteur **und** Elektriker · Wo: beim Kunden · Material: Befestigung · Prüfpunkte «Steuerung und
  Endschalter funktionieren» Ja/Nein, Foto · prüft selbst · nacharbeiten 3×
- **4 Abnahme** · Prüfer · Wo: beim Kunden · Prüfpunkte: «Probelast 1.25 × Nennlast gehalten» Ja/Nein, «Durchbiegung»
  Messwert ≤ L/500, Unterschrift Kunde · zweite Person (nie der Monteur) · nacharbeiten 2×
- **Schluss:** gute → zum Kunden (gehört dann ihm) · aussortierte → bleiben gesperrt beim Kunden + Aufgabe · Papiere:
  Konformitätserklärung (EU 2023/1230), Betriebsanleitung, Abnahmeprotokoll · Rechnung: Schlussrechnung (Rest 70 %)

Elektriker und Monteur arbeiten in Schritt 3 **gleichzeitig**: Ein Schritt darf mehrere Fähigkeiten haben, beide
bekommen die Aufgabe. Den Begriff «gleichzeitig» braucht es dafür nicht. Risikobeurteilung und Zeichnungen hängen als
Dokumente am Artikel. Die Konformitätserklärung entsteht nur, wenn jeder Prüfpunkt gut ist (Regel 6).

---

## 6 · Was verloren geht oder umständlicher wird – offen

| # | Verloren / umständlicher | Fälle | Ersatz in C |
|---|---|---|---|
| 1 | **Weiche auf eine frühere Antwort** (der Befund wählt den Reparaturweg automatisch) | #42, #52 | Der Mensch entscheidet «manchmal» am Schritt («Kolbenstange richten: machen / nicht nötig»), mit Namen im Protokoll |
| 2 | **Entweder–oder erzwungen** (Lack *oder* verzinkt, nie beides oder keins) | K-200 Lektion 6 | Zwei «manchmal»-Schritte. Nichts verhindert beides oder keins. |
| 3 | **Startfragen mit Folgen**, Stückliste je Variante (Kolben-Ø → Dichtsatz) | #92 | Das Material wird beim Scannen gewählt. Eine automatische Variante gibt es nicht. |
| 4 | **«nochmal ab X»** (mehrere Schritte zurück) | #29 Variante a | Nur Nacharbeit am selben Schritt. Mehr als das ist eine Abweichung im Auftrag. |
| 5 | **gleichzeitig, Teilauftrag** in der Vorlage | #89, #9 | Gerade Liste. Nebenarbeiten (Einkauf, Elektro-Subunternehmer) laufen als eigener Auftrag. Der Schritt wartet auf das Material. |
| 6 | **Gegenprüfung «nachher»** (weiterarbeiten, die zweite Person bestätigt bis zum Tor) | r8 §3, Samstag | Der nächste Schritt wartet. Wer am Samstag allein ist, braucht eine Vorlage mit «prüft selbst». |
| 7 | **Freiwilliger Prüfpunkt** (⛨ aus) | – | Jeder Prüfpunkt ist Pflicht. Was nicht Pflicht ist, gehört in die Anleitung. |
| 8 | **Prüfpunkt in einem «manchmal»-Schritt** (Schichtdicke nach dem Verzinken) | – | Er gehört in den nächsten Schritt, der immer läuft, als Ja/Nein mit «nicht verzinkt» als Ja. Das ist umständlich. |
| 9 | **Termin und Hilfsmittel in der Vorlage** (Belegung der Presse) | #32, #93 | Termin und Belegung gehören zum Auftrag, nicht zur Vorlage. Das Hilfsmittel steht vorerst in der Anleitung, die Warnung zur Belegung ist darum schwächer. |
| 10 | **Teilrechnungen nach Baufortschritt** in der Vorlage | #78 | Werden am Beleg von Hand gestellt. In der Vorlage stehen nur Anzahlung und Schlussrechnung. |
| 11 | **Durchspielen aller Wege** | r11 L10 | Ist nicht nötig: Eine gerade Liste endet immer. Geprüft werden nur leere Felder. |
| 12 | Zählen und Ausbauen als Wörter | #20, #53 | Inventur ist eine eigene Handlung, Ausbauen eine Abweichung. |

**Nicht verloren:** Nachweis je Stück, Los und Material, Nacharbeit nach ISO 9001 8.7 (Befund → Massnahme →
Wiederholprüfung, wer), Selbstprüfung offen je Schritt (Entscheid R12-2), Tor, Fassung mit Freigabe (unsichtbar, bis
man ändert), Eigentum am Ziel, Konformitätserklärung nur bei bestandenen Prüfungen.

---

## 7 · Red Team

| Einwand | Antwort |
|---|---|
| «Ohne Typ weiss das System nicht, was ein Schritt tut.» | Es muss nur wissen: Verbraucht er Material? Wechselt der Ort? Wird geprüft? Das steht in den Feldern. Ein leerer Schritt ist Arbeit mit Zeit, sonst nichts. **Ein Wort als Typ war die Quelle von «Rechnung · Rechnung».** |
| «Eine gerade Liste ist naiv für Projekte.» | Bei 10 Leuten hat eine Heukrananlage 4 bis 6 Schritte. Parallele Gewerke gehen über mehrere Fähigkeiten an einem Schritt, Fremdarbeit über einen eigenen Auftrag. Ein Gantt-Plan war schon in r9 extern (#90). |
| «‹manchmal› ist eine Hintertür.» | Es geht nur an Schritten ohne Prüfpunkt. «Nicht nötig» steht mit Namen im Protokoll. Prüfpunkte kann man nur als Abweichung mit Grund überspringen. |
| «Pflicht für jeden Prüfpunkt → die Leute bauen keine mehr ein.» | Ohne einen Prüfpunkt gibt es keine Konformitätserklärung und kein Prüfprotokoll. Wer CE braucht, muss prüfen. |
| «Nacharbeit am selben Schritt verwischt die Akte.» | Das Protokoll hält fest: Befund mit Wert, «Nacharbeit 1 von 2 an Ruedi», Wiederholprüfung mit Namen (siehe Mockup). Das ist genau ISO 9001 8.7. |
| «Geld ausserhalb des Ablaufs: Beim Service kommt die Offerte erst nach dem Befund.» | Die Zusage ist ein Prüfpunkt (Schritt «Kostenvoranschlag»). Später beantwortet ihn der angenommene Link selbst. Der Beleg bleibt eine Spur daneben, mit einer Rechnung am Schluss. |
| «Ihr werft Fassung 8 weg.» | Stück, Los, Tatsache, Tor, Fassung, Abweichung und Beleg bleiben. Weg fallen nur die Bauteile der Vorlage (Wörter, Familien, Folgen, Weichen, Gruppen). Das ist **weniger Code**, und nach Entscheid R12-1 ist der Umbau ohne Altlast erlaubt. |
| «Der Einsteiger versteht es, aber der Meister wird gebremst.» | Die Vorschläge («+ Schweissen» mit fertigen Prüfpunkten) und «Sag, wie es abläuft» (KI füllt die Karten) bauen eine Vorlage in Sekunden. |

---

## 8 · Mockup und Test

`prozess-neu.html` ist eine einzelne Datei ohne Netz und ohne `<select>`. Rot ist nur der eine Hauptknopf
(«Freigeben» bzw. «Erledigt»). Inhalt: Vorlage K-200 bauen (Schritt von Hand, Vorschläge, Prüfpunkte, «Wer prüft»,
«Wenn nicht gut», «Mehr») → Freigeben (gesperrt mit Grund, solange etwas fehlt) → Durchlauf mit 3 Stücken (wer ist
dran, Prüfen durch die zweite Person, Nacharbeit, aussortiert, «manchmal», Schluss, Protokoll).

Getestet mit `r12test.js` (Playwright, 1280 und 390 px). Der Test baut die Vorlage von Hand, prüft die Lücke, gibt frei
und spielt den Durchlauf ganz durch. Er prüft: keine JS-Fehler oder Warnungen, `scrollWidth = innerWidth`, kein
Container läuft waagrecht über, 0 `select`, höchstens ein roter Knopf, Schluss «2 ins Lager · 1 gesperrt», Nacharbeit
und Aussortieren stehen im Protokoll. **Ergebnis: d keine Probleme · m keine Probleme.** Bilder `r12/d-01…09`,
`r12/m-01…09` (ganze Seite; die feste Leiste erscheint darum mitten im Bild).

Grenzen: Die Zustimmung zum «manchmal» gilt im Mockup je Auftrag, nicht je Stück. Anleitung, Unterlagen und mehrere
Fähigkeiten an einem Schritt sind nur beschrieben. Die KI-Eingabe fehlt.

---

## 9 · Offene Fragen an den Inhaber (3)

1. **Zweite Person:** Wartet der nächste Schritt, bis sie geprüft hat (empfohlen: robust, einfach), oder darf man
   weiterarbeiten, und erst das Hinausgehen wartet (Samstag-Fall, aber eine Regel mehr)?
2. **«Manchmal»:** Wer entscheidet «nicht nötig»: nur das Büro beim Anlegen des Auftrags, oder auch die Person am
   Schritt (empfohlen: beide, mit Namen im Protokoll)?
3. **Fähigkeiten als Personenwörter:** Werkstatt · Schweisser · Monteur · Elektriker · Prüfer · Lager · Büro statt
   heute Kommunizieren · Verrechnen · Bewegen · Bauen · Prüfen · Schweissen · Elektrik · Kranprüfung. Passt die
   Liste, und ist «Kranprüfung» ein Prüfer mit Nachweis oder eine eigene Fähigkeit?
