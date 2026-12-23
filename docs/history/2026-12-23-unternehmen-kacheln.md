# 23.12.2026 – Das Unternehmen als Seite aus Kacheln

**Auftrag des Inhabers:** der Datensatz einer eigenen Gesellschaft soll übersichtlicher und schöner werden, ohne Reiter und ohne
Verstecktes. Zwei Runden Entwürfe als Artefakt: «Datenblatt | Leitstand | Kapitel» (abgelehnt), dann Kacheln nach seinen
Bildern «Hell | Kontrast | Nacht». Gewählt: **Kontrast mit den roten Akzenten aus Nacht**, hell, kein Dunkelmodus, **Ecken wie im
Design System** (6 und 8 px statt 18 bis 24 px).

## Gebaut
- `DetailBody tiles` · `RecordPane tiles` · `TileRow` · `TileStack` · `Card dark | dashed`: jeder Abschnitt wird allein über CSS zur
  Kachel. Darum steht die ganze Seite in der neuen Form, auch die Bereiche weiter unten; ihr Inhalt ist unverändert.
- `company-overview`: Überblick (schwarz), was kommt und geht (`lib/money-weeks`), zu tun, MWST, Lohn, Bank. Kein neuer Endpunkt.
- «Neue Firma» in derselben Form. «Gebiete» nur noch für den Admin (andere sahen nur «Das darf nur der Admin.»).

## Abgewogen
- **Glas** aus dem Entwurf weggelassen: es kostet Lesbarkeit und ist im ERP ausgeschlossen.
- **Rot** ist Akzent und Warnung zugleich. Darum trägt Überfälliges immer sein Wort, und nur eine Aufgabe hat den roten Knopf.
- Die Zahlen oben stehen weiter unten noch einmal, aus derselben Abfrage. Die Seite wird dadurch **nicht kürzer** (Desktop 12'891
  statt 11'603 px); kürzer wird sie erst, wenn Lohn, Geld, MWST und Bilanz selbst überarbeitet sind.
- Bis die übrigen Datensätze folgen, sieht das Unternehmen anders aus als Person, Artikel und Auftrag.

## Geprüft
Lokal mit Testdaten, 1440 und 390 px: eigene Gesellschaft als Admin und ohne Adminrechte, fremde Firma, jeder Sprung der Kacheln,
kein seitlicher Überlauf. `money-weeks.test.mjs` neu.
