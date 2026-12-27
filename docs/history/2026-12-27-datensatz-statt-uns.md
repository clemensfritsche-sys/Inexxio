# Der Datensatz statt «Uns» (27.12.2026)

**Anlass:** Am Stück stand im Feld «Gehört» das Wort «Uns». Der Inhaber wollte dort den Datensatz des Unternehmens, verlinkt, und dieselbe
Regel überall, wo es ähnliche Fälle gibt.

**Regel:** Meint ein Feld einen bestimmten Datensatz, steht er da, mit Nummer und Name, auch wenn er nur die Vorgabe ist. Ein Wort steht nur für
«nichts», für eine Regel oder für einen Zustand (`docs/design-system/README.md` §7).

**Gebaut**
- `ObjectSelect.emptyOption` nimmt ein Wort oder den gemeinten Datensatz. Wird er gewählt oder gescannt, bleibt der Wert nach aussen `null`.
- `ObjectSelect.opens`: ein Pfeil neben der Beschriftung öffnet den Datensatz, nur an gespeicherten Feldern (in einer Eingabe ginge sie verloren).
- Umgestellt: am Stück «Gehört» (auch nur gelesen, als Marke), beim Eingang «Gehört» und «Ort», an der Lieferantenrechnung «Gehört zu Auftrag»
  (zweimal), an der Gesellschaft «Unterschreibt die Konformitätserklärung». Im neuen Auftrag entfällt «Meine Gesellschaft»: das Feld steht nur da,
  wenn ein Vorschlag die Gesellschaft nennt.
- Server: die Nummer unserer Gesellschaft, bei der das Stück geführt wird, heisst bei «Gehört» dasselbe wie leer (vorher abgewiesen). Gespeichert wird
  leer, sonst fiele das Stück aus Bestand und Inventar. Eine andere eigene Gesellschaft bleibt abgewiesen.
- Die Anlage am Stück zeigt vor ihrem Beginn nicht mehr «Buchwert 0.00», sondern ab wann sie zählt.

**Bewusst nicht:** «frei bei uns», «Kunden schulden uns» (Zustand, Fliesstext); «Keine», «Zu keinem» (wirklich nichts); Namen ohne Nummer in Zeilen
und Überblicken (eigenes Thema).

**Nachgerechnet** (eigene Datenbank, bis Ende 2031): eine Anlage am Stück bucht nur die Abschreibung. Kommt sie aus dem Kauf des Betriebs, muss dieser
mit demselben Betrag bei «Maschinen, Fahrzeuge, Einrichtung» erfasst sein, sonst wird der Monat nicht festgeschrieben.

**Befund, offen:** `docs/backlog.md` «Besitzer vor dem Beginn einer Anlage».
