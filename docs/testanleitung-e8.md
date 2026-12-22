# Testanleitung E8 «Artikel mit Fassung» (Dev)

Nur auf https://inexxio-dev.web.app. Du brauchst zwei Personen im Personal:
- **A** (du, Admin) gibt frei.
- **B** (eine zweite Person mit der Fähigkeit «Konstruieren» oder Admin) bestätigt.

Für Teil F brauchst du ein Part Studio in Onshape.

## A. Anlegen und erste Fassung
1. Feed → «+» → «Artikel». Name «Konsole Heckkran» → «Anlegen».
   - Erwartet: Der Artikel steht im Feed als «Artikel» (olivgrün), noch ohne Fassung.
2. Im Abschnitt «Entwurf» nichts wählen.
   - Erwartet: Das Schloss nennt die erste Lücke, z. B. «Die Rückverfolgung fehlt: …».
   - Keine Wahl ist vorbelegt.
3. Wählen:
   - Rückverfolgung «Einzeln»;
   - Sicherheitsrelevant «Ja»;
   - Reifegrad «Serie»;
   - Betriebsmittel «Nein»;
   - Spezifikation: «S355» Enter, «verzinkt» Enter – jedes Merkmal ist ein Etikett mit ✕.
   - Erwartet: Beim Tippen schlägt das ERP Merkmale vor, die schon an Artikeln stehen. Dasselbe Merkmal zweimal wird am Merkmal abgewiesen.
4. Grund leer lassen.
   - Erwartet: «Eine Freigabe braucht einen Grund.»
5. Grund «Erste Fassung» → «Fassung 1 freigeben».
   - Erwartet: Im Kopf steht «<Nr>-1».
   - Unter «Fassungen» steht 1 als «gültig».
   - Den Namen ändert man jetzt nur noch mit der nächsten Fassung.

## B. Nächste Fassung, austauschbar «Ja», mit zweiter Person
1. Ein Merkmal der Spezifikation entfernen oder hinzufügen.
   - Erwartet: Das Band «Geändert. Gilt erst, wenn Sie Fassung 2 freigeben.»
   - Darunter steht der Vergleich alt → neu.
2. Die Frage «Passt das neue Teil überall, wo das alte hinging?» → «Ja».
   - Erwartet: Nur «Ja» und «Nein», darunter «Im Zweifel Nein – das gibt einen neuen Artikel.»
3. Die Vorfassung → «Aufbrauchen», bei «Spätestens bis (freiwillig)» einen Tag in einer Woche wählen.
   - Leer gelassen gilt die Vorfassung, bis kein Stück mehr da ist (ab E9).
   - Erwartet: Der Hinweis «Sicherheitsrelevant: die Fassung gilt erst, wenn eine zweite Person sie bestätigt.»
4. Grund eingeben → «Fassung 2 freigeben».
   - Erwartet: Fassung 2 «wartet auf zweite Person», Fassung 1 bleibt «gültig».
   - Im Kopf steht weiter «<Nr>-1».
5. Als A: An Fassung 2 ist «Bestätigen» gesperrt, mit dem Satz «… nie, wer sie freigegeben hat».
6. Als B denselben Artikel öffnen → «Bestätigen».
   - Erwartet: Fassung 2 «gültig», «bestätigt von B».
   - Fassung 1 «aufbrauchen, spätestens bis <Tag>», im Kopf «<Nr>-2».

## C. Ohne zweite Person
1. Einen zweiten Artikel mit Sicherheitsrelevant «Nein» anlegen und Fassung 1 freigeben.
2. Etwas ändern, «Ja», Vorfassung «Gesperrt», freigeben.
   - Erwartet: Fassung 2 gilt sofort, Fassung 1 ist «gesperrt».

## D. Austauschbar «Nein» → neuer Artikel
1. Am Artikel aus A etwas ändern, «Nein» wählen.
   - Erwartet: Der Hinweis zum neuen Artikel mit eigener Nummer.
   - Der Knopf heisst «Neuen Artikel freigeben».
2. Freigeben.
   - Erwartet: Das ERP springt zum neuen Artikel mit Fassung 1 und «Ersetzt <alte Nr>».
3. Den alten Artikel öffnen.
   - Erwartet: «Ersetzt durch <neue Nr>» und das Etikett «Ersetzt» grau (nicht rot), keine Freigabe mehr, die Stammdaten sind übernommen.

## E. Etikett
1. An einer gültigen Fassung «Etikett».
   - Erwartet: Der Druckdialog des Browsers öffnet sich, Format 62 × 29 mm.
   - Auf dem Etikett: links der QR, rechts gross «<Nr>-<n>» und der Name.
2. Den QR mit dem Scan im ERP lesen.
   - Erwartet: Der Artikel öffnet sich.

## F. Onshape (STEP und Nummer zurück)
1. Im Entwurf den Link eines Part Studios einfügen → «Lesen».
   - Erwartet: Der Hinweis «Teil und STEP gelten erst mit der nächsten Fassung …». Ohne Freigabe ist der Link nach dem Neuladen weg – das ist so gewollt.
2. Version und Teil wählen.
   - Erwartet ohne Abzug: «Zum Teil aus Onshape fehlt der STEP-Abzug – «STEP holen».»
3. «STEP holen».
   - Erwartet: Das Dokument «3D-Modell» hängt am Artikel; im Entwurf steht seine Nummer mit «3D ansehen».
4. Freigeben.
   - Erwartet an der Fassung: der Link nach Onshape (öffnet ein neues Fenster), «STEP <Nr>» mit «3D ansehen» und «Nummer <Nr> steht in Onshape am Teil.»
   - Das Dokument lässt sich nicht löschen und nicht ablösen.
5. In Onshape das Teil ansehen.
   - Erwartet: Die Artikelnummer steht in der Eigenschaft «Part number».
   - Scheitert das (z. B. weil der Schlüssel nur lesen darf oder fehlt), steht an der Fassung rot «Nummer nicht in Onshape geschrieben: <Grund>» und der Knopf «Nummer nach Onshape». Die Freigabe gilt trotzdem.
   - Nach dem Beheben «Nummer nach Onshape» → die Zeile sagt «steht in Onshape».
6. «Ohne Onshape» nimmt das Teil aus dem Entwurf.

## G. Stammdaten und Betriebsmittel
1. Unter «Stammdaten» Mindestbestand, Prüfintervall und Garantie eingeben.
   - Das ⓘ an «Garantie» sagt: freiwillig, zusätzlich zur gesetzlichen Gewährleistung, ab Lieferung bzw. Abnahme.
   - Erwartet: Es speichert von selbst.
   - 0 oder 300 Monate werden mit einem Satz am Feld abgewiesen.
2. Bei einem Artikel mit Fassung «Betriebsmittel: Ja» erscheint «Aktiviert».
   - «Ja» zeigt Wert, Datum und «Beleg».
   - Einen Beleg ablegen: Er steht danach am Artikel.
3. Bei «Betriebsmittel: Nein» gibt es kein «Aktiviert».

## Was es noch nicht gibt
- Prüfpunkte (E11).
- Die zweite Person von aussen per Link (E11).
- «Ablehnen» einer wartenden Fassung: Eine neue Fassung ersetzt sie. Die wartende gilt dann nie.
- Prüfintervall «oder x h/km».
- Stücke (E9).
