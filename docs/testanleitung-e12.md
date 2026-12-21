# Testanleitung E12 «Womit» (Dev)

Nur auf https://inexxio-dev.web.app. Baut auf E9 (Stück), E10a (Schritte) und E11 (Prüfen) auf.

Du brauchst:
- **A** (du, Admin) mit den Fähigkeiten «Bauen», «Büro», «Konstruieren»;
- den Artikel **«Flachstahl 40×8»**, Einheit **m**, Rückverfolgung «Los», kein Betriebsmittel, mit freigegebener
  Fassung und einem Einstand (Eingang über eine Lieferantenrechnung) – oder ohne Preis (dann steht «ohne Preis»);
- den Artikel **«Abkantpresse»**, Betriebsmittel «Ja», mit freigegebener Fassung und genau **einem** Stück
  (Eingang «gefunden», Grund «Halle 1»);
- einen Kunden mit einem eigenen Stück (Eingang «vom Kunden», z. B. «Kranträger Kunde»).

## A. «Womit» an der Vorlage
1. Neue Vorlage «Konsole anschweissen», Start **«Vorhandene Stücke»**, Verrechnung **«Rechnung am Schluss»**.
2. «+ Schritt» → «Schweissen», Wer «Bauen», «Immer». Darunter **«+ Womit»**:
   - Artikel «Flachstahl 40×8», Menge je Stück **0.6**;
   - zweiter Eintrag: «Abkantpresse», Menge **1** → «Fassung 1 freigeben».
   - Erwartet: abgewiesen, der Satz steht **an der Menge** der Presse («Betriebsmittel … ohne Menge»).
3. Menge der Presse leeren. Beim Flachstahl die Menge leeren → freigeben.
   - Erwartet: abgewiesen an der Menge des Flachstahls («Material … braucht eine Menge»).
4. Menge 0.6 wieder eintragen → freigeben.
   - Erwartet: «Fassung 1» gilt.

## B. Die Zeile am Schritt (R39)
1. Auftrag nach «Konsole anschweissen» für den Kunden anlegen, im Abschnitt «Stücke» das Kundenstück greifen.
2. Abschnitt «Schritte», «1. Schweissen».
   - Erwartet: unter «Womit» «0.6 m Flachstahl 40×8» mit der Zeile **«gebraucht 0.6 m | frei … m | fehlt …»** – rot,
     wenn etwas fehlt – und «Abkantpresse» mit der Zahl der Pressen.

## C. Erledigen mit Quelle (R11, R40, R18)
1. «Schweissen erledigen» → das Kundenstück scannen (oder «Ohne Scan» mit Grund).
   - Erwartet: die Eingabe «Womit»; beim Flachstahl ein **Vorschlag** (die ältesten Stangen zuerst), die Presse ist
     schon eingetragen (es gibt nur eine).
2. Ohne Quelle beim Flachstahl «Erledigen».
   - Erwartet: abgewiesen «Womit 1 «Flachstahl 40×8»: welches Stück? Bitte scannen.»
3. «Quelle scannen» → eine Stange über die Suche wählen (nicht gescannt) → «Erledigen» ohne Grund.
   - Erwartet: abgewiesen, das Feld **«Grund ohne Scan»** ist Pflicht. Grund «Etikett fehlt» → «Erledigen».
   - Erwartet: erledigt; im Protokoll darunter «0.6 m Flachstahl 40×8 | <Stange> | ohne Scan: Etikett fehlt» und
     «belegt: Abkantpresse | <Presse> | ohne Scan».
4. Die Stange öffnen.
   - Erwartet: «Inhalt 6 m», **«Rest 5.4 m»**; Abschnitt **«Verbaut» → «Steckt in»** mit dem Kundenstück, 0.6 m,
     Auftrag. In der Liste des Bestands «Rest 5.4 von 6 m».
5. Das Kundenstück öffnen.
   - Erwartet: «Verbaut» → **«Enthält»** die Stange (0.6 m) und die Presse («belegt»).
6. Die Presse öffnen.
   - Erwartet: kein Rest, kein «aufgebraucht» – belegt, nie verbraucht; der Bestand der Presse bleibt 0 (R18).

## D. Fehlt Material (R39)
1. Eine Vorlage mit «Womit» Flachstahl **50** m je Stück (mehr als vorhanden) → Auftrag → erledigen mit einer Stange.
   - Erwartet: abgewiesen mit der Zeile «gebraucht 50 m | frei … | fehlt …» und dem Hinweis auf Eingang «gefunden».
2. Zwei Stangen scannen, die zusammen nicht reichen.
   - Erwartet: «… ein weiteres Stück scannen» bzw. dieselbe Zeile.

## E. Zurücknehmen
1. Im Protokoll von C das «erledigt» zurücknehmen (mit Grund).
   - Erwartet: die Stange hat wieder **6 m**, «Verbaut» ist leer.
2. Noch einmal erledigen (wie C).

## F. Verrechnen (R16, R72)
1. Im Auftrag aus C: Abschnitt **«Material»** mit «0.6 m Flachstahl 40×8 | aus … | in … | Schritt 1», daneben
   «Verrechnen» und «Im Preis enthalten»; am Schritt kein rotes Zeichen (die Frage kommt erst mit der Rechnung).
2. Im Abschnitt «Geld» eine Position erfassen und die **Schlussrechnung** stellen wollen.
   - Erwartet: angehalten mit «Eine Entnahme unseres Materials beim Kunden ist noch nicht entschieden – verrechnen oder
     im Preis enthalten (Abschnitt «Material»).»
3. «Verrechnen» → Bezeichnung, Menge 0.6, Preis **vorbelegt mit dem Einstand je m** (ohne Preis leer) → «Verrechnen».
   - Erwartet: eine Position «Flachstahl 40×8 | 0.6 m» unter «Positionen»; im Abschnitt «Material» steht sie statt der
     Knöpfe. Die Schlussrechnung geht jetzt.
4. Das «erledigt» zurücknehmen wollen.
   - Erwartet: abgewiesen – die Entnahme ist schon entschieden.
5. Gegenprobe mit einer Vorlage **«Offerte → Schlussrechnung»**: dieselbe Entnahme.
   - Erwartet: kein Abschnitt «Material», die Rechnung hält nicht (das Material steckt im Preis).

## G. Material des Kunden in unserem Stück
1. Der Kunde bringt Material (Eingang «vom Kunden», Artikel «Flachstahl 40×8»). Ein Auftrag, der **unser** Stück baut
   (Start «Neue Stücke»), «Womit» Flachstahl; die Stange des Kunden im Auftrag greifen und beim Erledigen scannen.
   - Erwartet: im Abschnitt «Material» **«Anrechnen»** und **«Beigestellt»**, am Teil das rote Zeichen «zu tun»
     (Aufgabe Büro).
2. «Beigestellt».
   - Erwartet: das Zeichen ist weg; die Zeile sagt «beigestellt».
3. Gegenprobe «Anrechnen» an einer zweiten Entnahme: Preis mit Minus vorbelegt → eine Position mit Minus.

## Was du NICHT siehst (gewollt)
- Kein Ausbau eines verbauten Stücks – kommt mit E13/E14.
- Keine Halter-Kette bis zum Arbeitsplatz: «am Ort» heisst frei bei uns oder in diesem Auftrag gegriffen.
- Mehrverbrauch und Verschnitt sind eine Abweichung «Anders gemacht» (E11).
