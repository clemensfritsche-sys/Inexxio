# Das Unternehmen als Kachelseite, ein Verlauf, ein Radius (23.12.2026)

**Auftrag des Inhabers:** der Datensatz der eigenen Gesellschaft soll alles zeigen (keine Reiter, keine Unterseiten), aber
Charakter haben. Gewählt im Artefakt nach mehreren Runden: **Hell** (weisser Grund, hellgraue Kacheln), **Schwarz** (weisses
Symbol auf Schwarz), **Foto** (Glas auf einem echten Bild in der einen schwarzen Kachel, dazu die Leiste). Dazu ein Radius für
alles (4 px, wie der Kopf der Website) und ein Verlauf für alle Datensätze.

## Gebaut
- **Kachelseite** (`detail-frame`, `globals.css` «Die Kachelseite»): `Card icon`, `TileIcon`, `TileRow` mit sechs Teilungen,
  Sprungleiste als Glas. Jeder Bereich (Zeit, Lohn, Geld, MWST, Bilanz, Nachweise, Website) steht in Kacheln; keine Funktion und
  kein Sprungziel ist weggefallen.
- **Überblick**: Gewinn, zu tun, was vom Umsatz bleibt, drei Glasfelder; was kommt und geht; Aufgaben als Kacheln; MWST, Lohn, Bank.
- **Verlauf**: eine Zeilenform für Nachricht, Notiz, Dokument und Änderung, Filter statt Schalter; der Server filtert (`kind`).
- **Radius**: `--r` ersetzt `--r-xs` bis `--r-2xl`; Website, Konto, ERP, Papier-Rahmen. Wächter `design.test.mjs`, Regel 8.
- **Sprung** (`lib/jump`): misst die Glasleiste und setzt das Ziel darunter.

## Verworfen
Dunkelmodus («Nacht»), schwarze Bereichsbänder, abgeschrägte Ecken, Kacheln ohne Rundung, Glas auf jeder Kachel (Lesbarkeit).

## Bewusst so
- Person, Auftrag, Artikel, Stück und Dokument bleiben die weisse Seite; nur Verlauf und Radius sind schon gleich.
- Eine Aufgabe trägt den Satz des Servers als Etikett. «Überfällig» steht nur, wo der Server es sagt.
- Das Foto kostet beim Öffnen des Unternehmens einmalig 88 KB, sonst lädt es niemand.

## Gefunden vor dem Ausliefern
- **Glas fehlte in Chrome**: steht `-webkit-backdrop-filter` nach `backdrop-filter`, wirft der Build die Norm-Form still weg.
  Reihenfolge gedreht, Wächter in `design.test.mjs`.
- **Suche → Nachricht**: zwischen vielen Änderungen lag sie Seiten tief. Ein Sprung zu einer Nachricht stellt den Filter auf
  «Nachrichten» und lädt, bis sie da ist (`lib/jump.sought`).
- «Eigenes Geld» springt zum Bereich, nicht zu «Bücher»; das KI-Budget hat keinen Knopf, der nichts tut; ein gescheiterter Abruf
  sagt es in der Kachel; eine Gesellschaft ohne Franken trägt die Währung an jeder Zahl.
- Kontrast auf dem Foto gerechnet: ≥ 4.5:1, wo Text steht. **Freier Text im untersten Fünftel fiele darunter** – dort nur auf Glas.

## Nachtrag: zwei Korrekturen im Verlauf
- **Am Handy liess sich die Seite seitlich schieben**: ein langer Anhang- oder Firmenname zog die Fläche einer Nachricht auf
  609 px (Spalte ohne `minmax(0, 1fr)`). Ursache behoben, und die Datensatz-Fläche steht quer fest (`overflow-x: hidden`).
- **Vorgabe des Filters ist «Nachrichten»**, «Alles» steht zuletzt; die vier Filter stehen am Handy in einer Zeile.
