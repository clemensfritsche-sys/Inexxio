# Material mit Inhalt (03.12.2026)

Testlauf Kundengeschenk, Befunde B3, B20, B21, B24: Kordel in mm als Stück ergab je Rolle 50'000
Datensätze (gemessen: 1'000 Stück → 3 s Freigabe, 10'000 → 22 s, 50'000 → 114 s und 250'000
Log-Zeilen; das Hosting bricht nach 60 s ab).

**Verworfen:** Menge als Spalte am Stück bzw. reine Mengen ohne Stück (verstösst gegen den Entscheid
vom Juli 2026 «Mengen-Spalte für Meterware: nie»; zwei Welten in jedem Modul; Blech verliert sein
Zeugnis) · «teilbares Stück» mit Inhalt auf jeder Rolle als zweite Zählung · «kleinste sinnvolle
Entnahme» als Stück (die Auflösung hängt am Projekt) · eine gescannte Rolle trotz zu wenig Rest
(Ausnahme von der bestehenden Regel – Inhaber 03.12.).

**Gebaut** (Bauplan «Material mit Inhalt»): Spalte `articles.content` (Migration 194), Regeln in
`domain/content`, Stückliste mit `amount`, Entnahme aus genau einer Rolle (`consumption._draw`,
`process._draw_from`), Rest als Ableitung (`consumption.rests`), Anzeige an Rolle, Bestand und
Stückliste, Schutz 1'000 neue Stücke je Zeile. Bewusst nicht: Nachfolger im Verbrauch, Rest messen,
Teilung, Kosten je Produkt, Gewicht der Baugruppe.

Tests `tests/test_material_inhalt.py`, gegen die Fehlerformen geprüft (Rolle «Verbaut» → 2 rot;
Stückeln aus zwei Rollen → 1 rot).
