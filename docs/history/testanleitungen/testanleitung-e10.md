# Testanleitung E10a «Schritte, Aufgaben, Zeit, Jetzt» (Dev)

Nur auf https://inexxio-dev.web.app. **Zuerst E9** nach `docs/history/testanleitungen/testanleitung-e9.md` (A bis I) – E10a baut darauf auf
(Stücke, Artikel, Lagerplatz). Danach diese Anleitung.

Du brauchst:
- **A** (du, Admin) mit einem Vertrag in der Zeiterfassung (sonst gibt es keine Stunden);
- eine zweite Person **B** im Personal (Mitarbeitende) mit der Fähigkeit «Bauen» (Personendatensatz, Abschnitt «Mitarbeit», Feld «Fähigkeiten») und einem Vertrag – am besten auf
  einem zweiten Gerät oder in einem privaten Fenster angemeldet;
- den Artikel «Schraube M12» aus E9 (Rückverfolgung «Ohne») und einen Artikel mit Rückverfolgung «Einzeln»
  (hier «Seilwinde», Fassung freigegeben).

## A. Vorlage mit Schritten
1. Neue Vorlage «Winde überholen» → im Abschnitt «Ablauf» **Start**: drei Kacheln «Ohne Stück», «Neue Stücke»,
   «Vorhandene Stücke». «Vorhandene Stücke» wählen.
2. «+ Schritt» → Was «Demontieren», «Wer kann das?» → «Bauen», Wo «Bei uns», «Immer».
3. «+ Schritt» → Was «Entrosten», Wer «Bauen», Wo «Bei uns», **«Manchmal»**.
4. «+ Schritt» → Was «Montieren», Wer «Bauen» und «Schweissen», Wo «Bei uns», «Immer».
5. Bei Schritt 3 «Wer kann das?» leer lassen → «Fassung 1 freigeben» mit Grund.
   - Erwartet: Abgewiesen, der Satz steht **am Feld «Wer kann das?» von Schritt 3**.
6. «Bauen» wählen → freigeben.
   - Erwartet: «Fassung 1» steht in der Liste der Fassungen.
7. Mit ↑ ↓ einen Schritt verschieben.
   - Erwartet: Das Band «Geändert. Gilt erst, wenn Sie Fassung 2 freigeben.» – «Verwerfen» stellt es zurück.

## B. Auftrag mit vorhandenen Stücken
1. Neuer Auftrag nach «Winde überholen», Kunde beliebig → «Anlegen».
2. Abschnitt «Stücke»: zwei Seilwinden greifen (Nummer oder 📷).
3. Abschnitt «Schritte».
   - Erwartet: «0 von 6 erledigt»; Schritt 1 «Demontieren» mit beiden Stücken «ist dran» (gelb), Schritte 2 und 3
     «später» (grau); am Schritt 1 das rote Zeichen der Aufgabe und daneben **«Nehmen»**.
   - Im Feed: die Aufgabe steht zuoberst als Zeile des Auftrags – **ohne** «Nehmen»-Knopf (R78).

## C. Nehmen, erledigen, zurücknehmen
1. Am Schritt 1 «Nehmen».
   - Erwartet: «Du bist dran.»; das Zeichen bleibt rot (meine Aufgabe).
2. «Demontieren erledigen» (📷) → die Nummer der ersten Seilwinde scannen.
   - Erwartet: Das Stück wechselt bei Schritt 1 auf «erledigt», bei Schritt 2 auf «ist dran». Im Protokoll eine Zeile
     «1. Demontieren | erledigt | <Nr> | gescannt | <dein Name>» mit **«Rückgängig»**.
3. Innerhalb einer Minute «Rückgängig».
   - Erwartet: Die Zeile ist durchgestrichen, «Zurückgenommen von <dir>», das Stück wieder «ist dran» bei Schritt 1.
4. Nochmals erledigen, diesmal **«Ohne Scan»** → das Stück wählen, Grund leer → «Erledigen».
   - Erwartet: Abgewiesen am Feld «Grund» – ein Stück mit Rückverfolgung «Einzeln» braucht ohne Scan einen Grund.
5. Grund «Etikett unleserlich» → «Erledigen».
   - Erwartet: Protokoll «ohne Scan», darunter «Grund: Etikett unleserlich».
6. Über eine Minute warten → an dieser Zeile «Zurücknehmen».
   - Erwartet: Es fragt «Warum zurücknehmen?» – ohne Grund geht es nicht mehr. Abbrechen (nochmals klicken).
7. Schritt 3 «Montieren» für dieses Stück versuchen: geht nicht – dort steht es noch «später». (Die Reihenfolge gilt je
   Stück.)

## D. «Nicht nötig»
1. Am Schritt 2 «Entrosten» → **«Nicht nötig»** → Grund leer.
   - Erwartet: Der Knopf ist gesperrt, solange kein Grund dasteht.
2. Grund «Kein Rost» → «Nicht nötig».
   - Erwartet: Alle Stücke, die Schritt 2 noch nicht hatten, stehen dort «nicht nötig»; die erledigte Seilwinde
     springt auf Schritt 3. Am Schritt 1 «Demontieren» gibt es keinen «Nicht nötig»-Knopf (immer).

## E. Zwei Personen, eine Aufgabe
1. Als **B** den Auftrag öffnen.
   - Erwartet: Am Schritt, den A genommen hat, «<A> ist dran.» – kein «Nehmen» für B.
2. Als B an einem anderen Schritt mit offener Aufgabe «Nehmen» (falls A ihn nicht hat).
   - Erwartet: B ist dran; nimmt B danach eine andere Aufgabe, ist die erste wieder frei (eine Person, eine Aufgabe).
3. Eine Person ohne «Bauen» und ohne «Schweissen» sieht die Aufgaben nicht (nur der Admin sieht alle).

## F. «Jetzt»
1. Als A im ERP nichts öffnen (Detailbereich leer).
   - Erwartet: Statt der Haltung **«Jetzt»**: deine Aufgabe (Auftrag, Schritt, «1/6» o. ä.), «Loslassen», darunter
     «Als Nächstes» und «Meine Aufträge». Eine Zeile öffnet den Auftrag – «Nehmen» gibt es hier nicht.
2. «Loslassen».
   - Erwartet: «Nichts für dich gerade …», darunter die Haltung (wenn auch sonst nichts ansteht).
3. Am Handy: «Jetzt» steht oben in der Liste (ohne Suche und Filter).

## G. Stunden
1. Als A **Kommen** stempeln, am Auftrag eine Aufgabe nehmen, ein paar Minuten warten, **Gehen** stempeln.
2. Auftrag → Abschnitt «Schritte» → «Stunden».
   - Erwartet: Deine Zeit unter deinem Namen (der Admin sieht alle, B nur die eigene).
3. Deine Zeitkarte (Personendatensatz → «Zeit»): unter dem Kalender **«Stunden je Auftrag | <Monat>»**.
   - Erwartet: Der Auftrag mit derselben Zeit; was ohne Aufgabe gestempelt war, steht als «Ohne Auftrag». «Total gestempelt»
     ist die gestempelte Zeit **des gezeigten Monats** (nicht nur von heute) – das Stundenkonto ändert sich dadurch nicht.

## H. Neue Stücke am Start
1. Vorlage «Winde bauen»: Start **«Neue Stücke»**, ein Schritt «Montieren» (Bauen) → Fassung 1 freigeben.
2. Neuer Auftrag danach.
   - Erwartet: Die Felder «Artikel» und «Neue Stücke». Ohne Artikel ist «Anlegen» gesperrt.
3. Artikel «Seilwinde», «Neue Stücke» 2 → «Anlegen».
   - Erwartet: Im Abschnitt «Stücke» zwei neue Stücke; am Stück die Herkunft «Im Auftrag entstanden»; am Artikel unter
     «Bestand» stehen sie «im Auftrag».
4. «Neue Stücke» 501 → abgewiesen am Feld.

## I. Geld vorher (T2)
1. Vorlage mit Verrechnung «Offerte → Anzahlung → Schlussrechnung» und einem Schritt; Auftrag anlegen.
   - Erwartet: Oben das Schloss mit dem Satz; im Abschnitt «Schritte» derselbe Satz, **keine** Knöpfe «erledigen», und
     keine Aufgabe am Schritt – erst nach Zusage bzw. Anzahlung.

## J. E10b – aufbrauchen, bis ein Auftrag fertig ist
1. Artikel mit Fassung 1 und einem Stück; einen Auftrag mit zwei Schritten anlegen, das Stück greifen.
2. Am Artikel Fassung 2 freigeben: «Passt das neue Teil überall?» **Ja** → «Aufbrauchen» → «Bis Auftrag fertig ist»
   den Auftrag aus 1 wählen.
   - Erwartet: An Fassung 1 steht «aufbrauchen | bis Auftrag … fertig ist».
3. Im Auftrag beide Schritte erledigen.
   - Erwartet: Fassung 1 steht jetzt als «aufgebraucht».
4. Gegenprobe: dasselbe mit einem Auftrag, der schon fertig ist → beim Freigeben ein Satz am Feld «Auftrag … ist schon
   fertig».

## K. E10b – Stunden eines Jahres
1. In der Zeitkarte einer Person mit Stunden auf Aufträgen den Teil «Stunden je Auftrag» öffnen, «Jahr» wählen.
   - Erwartet: alle Aufträge des Jahres, «ohne Auftrag» als eigene Zeile, unten «Total gestempelt».

## L. E10b – Garantieverlängerung
1. Kunde in der Schweiz, Auftrag mit einem Stück (gegriffen). Eine Position «Garantieverlängerung 24 Monate», Preis
   z. B. 450, darunter «Garantieverlängerung» öffnen, das Stück wählen, 24 Monate.
   - Erwartet: Steuer 8.1 %, an der Zeile «Garantie + 24 Monate | Stück …»; auf der Rechnung dieselbe Zeile.
2. Das Stück im Auftrag loslassen.
   - Erwartet: an der Position der Satz «… vorerst nur zusammen mit dem Stück im selben Auftrag …», die Rechnung hält.
3. Kunde in Deutschland (auch Büsingen 78266) → derselbe Versuch wird abgewiesen mit dem Satz zur Versicherungsteuer.
4. Ein Stück des Kunden (Herkunft «vom Kunden») → abgewiesen, es gehört nicht uns.

## Was E10 nicht kann (kommt später)
Prüfpunkte am Schritt (E11) · die Garantie im Auftrag (Lieferdatum, «Garantie bis», Garantiefall an der Position) und
die Verlängerung separat (E13) · Dokumente am Schritt auswählen · offline arbeiten (gibt es nie, R57).
