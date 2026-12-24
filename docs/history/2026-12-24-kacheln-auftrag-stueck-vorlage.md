# Auftrag, Stück und Vorlage als Kachelseite, mehr Abstand, Start am Handy, «+» rechts (24.12.2026, U69)

**Auftrag des Inhabers:** die ausstehenden Datensätze im neuen Design; zwischen den Abschnitten mehr Abstand; am Handy beginnt das ERP
nicht mehr mit einer Liste über die ganze Breite; das «+» an den rechten Rand – ob von der Seite oder von unten, sollten Fachleute sagen.

## Entschieden: das «+» kommt von rechts
Geprüft wurden drei Formen: (A) Griff rechts, Blatt von rechts | (B) Griff unten rechts, Blatt von unten | (C) Griff rechts, Blatt von unten.
Gewählt A: das Blatt folgt dem Finger (bei C zieht man quer und es kommt von unten), links die Daten und rechts der Assistent ist eine einfache
Regel, und am PC steht das Blatt neben dem Datensatz statt über der Liste. B verdeckt am wenigsten und bliebe die Rückfallebene. Preis von A: die
Wölbung liegt am Handy über dem Ende rechtsbündiger Knöpfe – darum der weisse Saum und eine Trefferfläche nur, wo man sie sieht.

## Gebaut
- **Abstand** 32 statt 14 px zwischen allen Kacheln (`--tile-gap`); nur die Aufgaben stehen eng beisammen.
- **Start am Handy**: die Liste ist offen, dahinter der eigene Datensatz bei «Zeit». «Zurück» führt immer dorthin, von dort hinaus.
- **«+»**: `lib/wave` kennt nur noch links und rechts – der Rand unten, das Blatt über ein Stück des Rands (`span`) und die zweite Feder sind weg.
- **Auftrag, Stück, Vorlage** samt Entwurf auf der Kachelseite; die Lade-Form ist überall dieselbe.

## Dabei gefunden und behoben
- Im Gespräch nahm die scrollende Fläche dem Blatt den Wisch zum Schliessen weg (`touch-action`).
- `use-visual-frame` hätte ein Blatt unter den Kopf der Seite geschoben; es bleibt jetzt in seinem eigenen Platz.
- Das Zeichen «zu tun» an einer ganzen Kachel hing im Weiss über ihr; es steht jetzt in ihrem Kopf.

## Aus der Schlussprüfung (unabhängig, im Browser)
Keine verlorenen Felder, Knöpfe oder Rechte. Behoben: Am Handy bezog sich der Assistent beim Start auf den eigenen Datensatz, der nur hinter der
Liste liegt | auf der Website lag das «+» am quer gehaltenen Handy unter «Anrufen» (jetzt unter 520 px Höhe nicht da) | die zugeklappte Kachel «Geld»
zeigte ihre Aufgabe nicht | «Jetzt» nannte ein Ziel (`steps`), das es am Auftrag nicht gibt | zwei rote Hauptknöpfe zugleich am Auftrag.
**Nicht geprüft:** echte Geräte (iPhone, Android samt Tastatur), eine Anmeldung ohne Admin, «Aus einem Stück» mit Vorschlag der KI.

## Nachtrag, vom iPhone des Inhabers
- **Das «+» der Website ruckelte mit der Adresszeile:** seine Höhe hing in Prozent am Fenster. Jetzt misst es wie das Menü in `svh`.
- **Es wartete sichtbar auf das ERP:** aus dem nachgebauten Knopf ist dieselbe Wölbung geworden (`lib/wave.PLUS`, ein Ort für Form und Lage). Sie geht
  sofort auf, zeigt eine graue Form und lässt sich ziehen; der Rahmen übernimmt an genau derselben Stelle. Wer vorher schliesst, bricht das Laden ab.
- **Ein weisses Viereck um das Zeichen der Liste:** der Fokusrahmen für die Tastatur, den Safari auch nach einem Wisch zeigt. `lib/wave.focusBack`
  zeigt ihn nur noch, wer mit Tab oder Escape bedient.
- **Nach unten ziehen lädt auch den offenen Datensatz neu** – derselbe Baustein wie in der Liste (`PullRefresh`, in `RecordPane`). Nur ganz oben; über
  einer Unterschrift, einem 3D-Modell oder einer gescrollten Liste darin zieht der Finger dort. Frisch Getipptes bleibt stehen und wird gespeichert.
- **Eine feine helle Linie an jeder Wölbung** (Entscheid des Inhabers, 24.12.2026): 1 px, 60 % Weiss, wie am Menü der Website – statt des weissen
  Saums von 3 px nur am «+». Sie steht im Kern (`lib/wave.dress`), nicht mehr je Stylesheet.
