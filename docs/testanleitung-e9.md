# Testanleitung E9 «Stück, Ort, Lager» (Dev)

Nur auf https://inexxio-dev.web.app. Du brauchst:
- **A** (du, Admin);
- für Teil G eine zweite Person **B** (die «Zweite Person» aus dem Lohnlauf, auch von aussen mit E-Mail);
- einen Artikel mit gültiger Fassung aus E8 (hier «Schraube M12», Einheit «Stk», Rückverfolgung «Ohne»,
  Sicherheitsrelevant «Nein», Betriebsmittel «Nein»).

## A. Gefunden – Anfangsbestand
1. Den Artikel öffnen → Abschnitt «Bestand».
   - Erwartet: «Frei bei uns 0 Stk», «Noch keine Stücke.», Knopf «Eingang».
2. «Eingang» → bei «Woher» ist nichts gewählt. «Gefunden» wählen, «Wie viele Stücke» 3, Grund leer → «Eingang buchen».
   - Erwartet: Am Feld «Grund» der Satz «Gefunden braucht einen Grund, etwa «Anfangsbestand».»
3. Grund «Anfangsbestand» → «Eingang buchen».
   - Erwartet: Drei Zeilen, je mit eigener Nummer, «<Artikelnr>-1», «frei bei uns» (grün), «Ohne Preis».
   - Oben «Frei bei uns 3 Stk».

## B. Ein Stück öffnen
1. Auf die Nummer eines Stücks klicken.
   - Erwartet: Der Kopf «Stück» (braun) mit Name «<Artikelnr>-1 Schraube M12», Etikett «frei bei uns».
   - Abschnitte Stück · Ort · Sperren und verschrotten · Verlauf.
   - Unter «Ort» die Gesellschaft.
2. «Etikett» (oben bei der Nummer).
   - Erwartet: Der Druckdialog mit einem Etikett 62 × 29 mm, QR mit der Nummer des Stücks.

## C. Lagerplatz
1. Einen Artikel «Regal R1» anlegen: Betriebsmittel «Ja», Fassung 1 freigeben.
2. Dort «Eingang» → «Gefunden», 1 Stück, Grund «Regal steht» → buchen.
   - Erwartet: Das Stück steht als «bei uns, nicht frei» – ein Betriebsmittel zählt nie zum Bestand.
3. Zurück zu einer Schraube → «Umlagern nach» → die Nummer des Regals (tippen oder 📷) → «Umlagern».
   - Erwartet: Unter «Ort» «<Regal> in <Gesellschaft>»; die Schraube bleibt «frei bei uns».
4. Das Regal öffnen → «Umlagern nach» → die Nummer der Schraube.
   - Erwartet: Abgewiesen – ein Stück liegt nie in sich selbst (kein Kreis).

## D. Bei einer Person, beim Kunden
1. Eine Schraube → «Umlagern nach» → dich selbst (A).
   - Erwartet: «bei einer Person»; am Artikel «Frei bei uns 2 Stk».
2. Eine Schraube → zu einem Kunden (Person ausserhalb des Personals).
   - Erwartet: «beim Kunden»; am Artikel «Frei bei uns 1 Stk».

## E. Vom Lieferanten mit Einstand
1. An einem Auftrag eine Lieferantenrechnung buchen (E6) mit einer Ware-Position «Schraube M12», Menge 10, Einheit
   «Stk», Preis 6.00. Das Papier als **echtes PDF oder Scan** ablegen – ein verfasstes Papier liest die KI nicht, dann
   ist «Lieferantenrechnung buchen» leer (B3).
2. Am Artikel «Eingang» → «Vom Lieferanten», Lieferant = derselbe.
   - Erwartet: Unter «Belegzeile» die Zeile «Rechnung <Nr> | Schraube M12 | noch 10 Stk».
3. Die Belegzeile wählen, 8 Stücke → buchen.
   - Erwartet: 8 Zeilen mit Einstand «CHF 6.00» (mit Bezugskosten am Auftrag etwas mehr). Ein Stück öffnen: unter
     «Stück» steht «Lieferantenrechnung <Nummer des Lieferanten>» mit der Nummer des Dokuments (B4).
4. Noch einmal 3 Stücke auf dieselbe Zeile.
   - Erwartet: «Auf dieser Belegzeile sind noch 2 Stk offen – nicht mehr.» am Feld «Wie viele Stücke».
5. Einen Artikel mit Rückverfolgung «Los» nehmen → «Vom Lieferanten» ohne Los.
   - Erwartet: Am Feld «Los / Charge-Nr.» der Satz, dass das Los dazugehört; ohne abgelegtes Zeugnis ebenso am Zeugnis.

## F. Sperren, im Auftrag greifen
1. Eine Schraube → Grund «Gewinde beschädigt» → «Sperren».
   - Erwartet: Etikett «gesperrt» (rot), «Gesperrt: Gewinde beschädigt»; am Artikel zählt sie nicht mehr frei.
2. Einen Auftrag öffnen → Abschnitt «Stücke» → «Stück greifen» → die gesperrte Schraube → «Greifen».
   - Erwartet: Das Feld «Grund» erscheint mit dem Satz des Servers.
3. Grund «Nachgeschnitten, geht» → «Greifen».
   - Erwartet: Die Schraube steht im Auftrag als «im Auftrag»; die Sperre ist aufgehoben.
4. Dieselbe Schraube in einem zweiten Auftrag greifen.
   - Erwartet: Abgewiesen – sie steckt schon im ersten Auftrag.
5. Den Scanner im Feed (Kamera oben) auf das Etikett der Schraube halten.
   - Erwartet: Es öffnet sich der **Auftrag**, nicht das Stück. Ein Klick auf die Nummer im Auftrag öffnet das Stück.
6. Im Auftrag «Loslassen».
   - Erwartet: Die Schraube ist wieder «frei bei uns».

## G. Verschrotten mit zweiter Person (T12)
1. Ohne zweite Person (Lohnlauf an der Gesellschaft: «Zweite Person» leer): eine Schraube «ohne Preis» → Grund «Rost»
   → «Verschrotten».
   - Erwartet: «verschrottet» (grau); am Stück ist danach nichts mehr zu tun.
2. Im Lohnlauf der Gesellschaft B als «Zweite Person» hinterlegen.
3. Eine andere Schraube «ohne Preis» öffnen.
   - Erwartet: Kein «Verschrotten», dafür der Satz «Verschrotten ab CHF 500 oder ohne Preis … bestätigt «B»: zuerst den
     Auftrag zum Verschrotten erstellen.»
4. Grund «Rost» → «Auftrag zum Verschrotten erstellen».
   - Erwartet: «Auftrag zum Verschrotten <Nr> | wartet auf die Unterschrift»; der Satz nennt die Unterschrift.
5. Das Papier öffnen (Klick auf die Nummer) → bei B «Anfragen». B unterschreibt über den Link.
6. Zurück am Stück.
   - Erwartet: «Verschrotten» ist da. Grund → «Verschrotten» → «verschrottet».
7. Eine Schraube mit Einstand CHF 6.00 verschrotten.
   - Erwartet: Geht ohne Papier (unter CHF 500).

## H. Mindestbestand → Nachbestellen
1. Am Artikel unter «Stammdaten» Mindestbestand 5.
   - Erwartet: Unter «Bestand» «Mindestbestand 5 Stk – nachbestellen» (gelb); im Feed das rote Zeichen am Artikel,
     Aufgabe für «Büro».
2. Stücke «Gefunden» buchen, bis frei ≥ 5.
   - Erwartet: Das Zeichen ist weg.

## I. Aufbrauchen ohne Tag
1. Am Artikel eine Fassung 2 freigeben, «Ja», Vorfassung «Aufbrauchen», ohne Tag.
   - Erwartet: Fassung 1 «aufbrauchen», solange ein Stück der Fassung 1 frei ist.
2. Alle freien Stücke der Fassung 1 verschrotten oder zu einem Kunden umlagern.
   - Erwartet: Fassung 1 «aufgebraucht» (grau).

Rückmeldung wie immer mit 📌 an der Stelle oder in einem Satz mit dem Buchstaben und der Nummer des Schritts.
