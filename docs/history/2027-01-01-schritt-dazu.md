# «Schritt dazu, nur hier» (1.1.2027)

Regel R86, Änderungsakte U138, Migration 302. Aus der Linie (U130, Paket 4/5), ausgelöst vom Inhaber mit «Mach bitte weiter».

## Was es ist

Mitten im Auftrag zeigt sich, dass noch etwas zu tun ist. Das «+» auf der Linie fügt einen Schritt ein, der nur in diesem Auftrag gilt,
mit Grund und Name. Die Vorlage und der nächste Auftrag bleiben, wie sie sind.

## Der Kern: eine feste Nummer

Bisher war die Nummer eines Schritts sein Platz in der Liste der Fassung, und der Platz wurde an vielen Stellen zum Nachschlagen und zum
Vergleichen («davor», «danach») benutzt. Ein eingefügter Schritt hätte jede Tatsache dahinter verschoben: «erledigt» stünde am falschen Schritt.

- Die Nummer ist jetzt fest: an der Vorlage ihr Platz, dazugekommen 1001, 1002 … je Auftrag. Bestehende Tatsachen stimmen ohne Umrechnung.
- `domain/steps.Line` ist der eine Baustein zum Nachschlagen und Reihen. Er hat absichtlich kein `[]`, kein `len` und keine Schleife: der alte
  Zugriff bricht, statt still den falschen Schritt zu treffen.
- Zwei Wächter am Server (niemand liest den Inhalt einer Fassung an `steps.load` vorbei, niemand rechnet mit der Nummer), einer in der
  Oberfläche; jeder gegen seine Bug-Form geprüft.

## Was die Tests fanden

- Ein Auftrag der Website mit einem Schritt dazu galt weiter als reiner Versand: «Versendet» hätte den Schritt übergangen. Zuerst ging er
  darum nur noch über den Schluss; das war zu grob (unten).
- «Verrechnen?» vor dem Ja hatte keine Aufgabe, weil das Schloss alle Aufgaben des Auftrags zurückhielt, nach dem Ja aber keine Antwort mehr.
  Fragen zu Abweichungen stehen jetzt auch vor dem Ja in der Aufgabenliste, auch bei «anders gemacht».
- Auf der Vorschlagskarte der KI stand ein Schritt mit seiner Nummer im Pfad und seine Teile mit dem englischen Schlüssel. Jetzt steht «2. Schweissen» da,
  und die Teile tragen ihr Wort.

## Was die unabhängige Prüfung fand, und was jetzt gilt

- Storniert oder widerrufen: «Verrechnen?» und «Abweichung bestätigen» blieben für immer als Aufgabe stehen. Jetzt geht nur «noch kein Ja» durch das
  Schloss (`offers.called_off`).
- Website: mit einem Schritt dazu gab es «Versendet» nie mehr und nach ihm gar keine Aufgabe. Jetzt kommt der Schritt zuerst, danach derselbe
  Weg mit Aufgabe, Abholung und Mail. «Bereit» gilt nicht mehr, wenn danach ein Schritt dazukam; es wird neu gemeldet.
  Dasselbe gilt für einen zurückgenommenen Schritt, eine auf «nicht gut» berichtigte Antwort und ein gesperrtes Stück: gezählt wird, was nach
  dem Augenblick der Meldung geschah, statt einer Liste der Schritte im Ereignis.
- Ein älteres Prüfprotokoll galt nach «nicht nötig» wieder. Jetzt gilt es nur noch für Stücke, die vorher abgeschlossen waren.
- «Verrechnen?» fragte auch für einen Schritt, den niemand macht. Und sagte die Kundschaft Ja, bevor jemand antwortete, stand nirgends, dass es
  nicht in der Offerte steht.
- «Nicht nötig» ging am Server schon, bevor der Schritt dran ist, angeboten war es nicht.
- Kleineres: Karte der KI (Anleitung, Soll mit Toleranz, je Prüfpunkt eine Zeile), Fokus nach «Einfügen», der Satz an der Unterlage, der Verlauf
  («2. Verstärken» statt 1001), der Kalender reihte nach Nummer. Der Wächter fängt diese Form jetzt auch.

## Zurück auf den alten Code

Ein reiner Code-Revert ist nicht tragfähig, sobald es `added`-Zeilen gibt: der alte Code kennt den Schritt 1001 nicht, findet aber seine
Tatsachen. Dann hilft nur ein neuer Stand, der die Nummer weiter kennt und das «+» weglässt.

## Geprüft

- Zufällige Folgen (einfügen, erledigen, nicht nötig, bestätigen, zurücknehmen, abschliessen, wieder öffnen): kein «erledigt» steht je an
  einem anderen Schritt, ein abgeschlossenes Stück ändert sich nicht. 40 Folgen zu 45 Schritten, in der Suite 12.
- Alter und neuer Code mit denselben 20 zufälligen Folgen ohne Zusatz: Ansicht, Schluss, Prüfprotokoll, Aufgaben und Stand gleich, Byte für Byte. Gemessen vor der
  Änderung an den Aufgaben vor dem Ja; die ist gewollt und der einzige bekannte Unterschied für Aufträge ohne Zusatz.
- Im Browser bei 360, 390 und 1280 px, nichts ragt über den Rand.

## Verworfen

- **Nummern neu vergeben** und die Tatsachen umschreiben: Tatsachen sind unveränderlich.
- **Eine eigene Fassung je Auftrag** («Kopie der Vorlage»): zwei Wahrheiten, und die Frage «neuere Fassung» hätte keinen Sinn mehr.
- **Löschen**: «Nicht nötig» mit Grund sagt dasselbe und bleibt sichtbar.

## Bewusst so

- Ist ein Stück schon abgeschlossen, geht ein neuer Schritt nur nach dem letzten erledigten, auch für die übrigen Stücke.
- «Anders gemacht» mit Geld nach dem Ja fragt weiter «Verrechnen?», obwohl die Positionen dann fest sind (409). Das war vorher so.
- Material eines dazugekommenen Schritts zählt im Bedarf erst, wenn der Auftrag seine Stücke hat.
