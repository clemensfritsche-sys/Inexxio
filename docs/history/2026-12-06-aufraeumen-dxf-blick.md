# Aufräumen: DXF weg, «Auf einen Blick» nur auf Bedarf (06.12.2026)

## DXF aus Onshape – entfernt
Auf Dev scheiterte jeder der drei Wege (Onshape gab die Abwicklung nicht aus). Entscheid des
Inhabers: ganz raus, später neu. Entfernt: Route `POST /erp/onshape/dxf`, `onshape.dxf`, das Feld
`OnshapePart.dxf` und das Lesen der Abwicklungs-Körper (`includeFlatParts`), Häkchen und Ablage im
Entwurf, `api.onshapeDxf`, Test. Bleibt: STEP, Gewicht, Artikelnummer ans Teil. Der robustere
`_export` (sagt Onshapes Satz, statt mit `KeyError` abzubrechen) bleibt – er gilt für STEP.
Neu beginnen: Forum-Faden «sheet metal flat pattern through the API» (translations, `partIds` =
deterministische Kennung der Abwicklung). Rollback-Punkt vorher: `c1ec9ae9`.

## «Auf einen Blick» – Wissen nur auf Bedarf
Vorher wählte die KI beim Öffnen von selbst neu (bei Änderung im Umfeld, höchstens alle 15 min)
und der Takt rechnete zuletzt geöffnete Datensätze vorab (`pins.ahead`) – Tokens für Ansichten,
die niemand las. Jetzt: die offenen Vorschläge stehen wie bisher; das Wissen erst nach «Anzeigen»
(`usePinned.ask` → `pins.refresh`), und auch dann nur, wenn sich im Umfeld etwas geändert hat.
Entfernt: `pins.ahead`, der Schritt im Takt, die Ruhezeit `QUIET` (sie war nur gegen Auto-Save beim
Öffnen nötig). Wächter `test_at_a_glance_costs_nothing_until_someone_asks`, gegengeprüft am alten
Code (Takt fragt die KI → rot).
