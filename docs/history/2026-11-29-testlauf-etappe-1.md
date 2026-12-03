# Testlauf Kundengeschenk – Etappe 1 (29.11.2026)

Erster realer Fall (Testprotokoll «Kundengeschenk Bogenbrücke»), angehalten im Einkauf. Etappe 1
behebt die kleinen Befunde und die Blocker; die grossen Themen (Einheiten, Arbeitsschritt,
Vorschläge, Onshape) folgen nach dem Testlauf.

| Befund | Ursache | Lösung |
|---|---|---|
| B25 «Niemand da, der das kann» trotz Vertrag | Kein Fehler: Aufgaben bekommt nur, wer eingestempelt ist (Sonntag, nicht eingestempelt). Das Wort klang nach «keine Kompetenz». | Hover «Niemand eingestempelt, der das kann». Regel unverändert. |
| B28 «Anfragen» schickt eine Mail? | Nein – bei einer Ausgabe geht in keiner Stufe ein Papier hinaus (`flow.collects`). Wort und Papierflieger täuschten. | Verb «Anfrage erfassen», Symbol Stift (aus `paper_verbs`). Kein zweiter Knopf «Nur erfassen» – das wäre ein zweiter Weg. |
| B14 Firma beim Anlegen einer Person verloren | Der Entwurf «Neue Person» kannte nur eine Firmen-Nummer und liess `new_company` still fallen. | `PersonCreate` ohne `new_company`, `extra="forbid"`: zuerst die Firma (eigener Vorschlag), dann die Person mit `{"$handgriff": n}`. Ein unbekanntes Feld ist `unknown_field` (422) und wird kein Vorschlag (`handgriff.incomplete`). Der Wertesatz eines wartenden Vorschlags bekommt die Nummer, sobald der Vorschlag davor übernommen ist (`handgriff.fill_known`) – vorher blieb das Feld im Entwurf für immer leer. |
| B12 Telefon fehlt beim Anlegen | `PersonCreate` kannte nur das Minimum. | Telefon, Sprache, Geburtsdatum kommen mit (`people.create_person` → `ensure`); der Entwurf zeigt sie zur Kontrolle, bleibt sonst kurz. |
| B13 Ansicht bleibt nach «Übernehmen» alt | Das Formular am Datensatz füllt sich nur einmal (Auto-Save). | Nach «Übernehmen» alles Offene neu holen, dann `HANDGRIFF_TAKEN` – die offene Detailansicht beginnt neu. |
| B26 Claude findet den Auftrag, öffnet ihn nicht | `GET /erp/orders/{id}` steht jeder angemeldeten Person offen (Partner sieht sein Modul) und zählte darum nicht als Lese-Route des Personals. | `handgriff._routes`: lesende Routen für jede angemeldete Person zählen mit (ohne Admin, ohne Passkeys). Test `test_every_record_the_search_finds_opens`, gegengeprüft. |
| B16 Fremde Firma zeigt unsere Website | `website` wurde jeder Firma gesetzt. | Nur eigene Gesellschaften. Die ausländische MWST-Nr. steht auf der Lieferantenrechnung – kein Feld an der Firma nötig (Inhaber 29.11.). |
| B27 «Was ist zu tun?» ↔ «Leistung» | Zwei Wörter, eins davon von Hand gespiegelt. | «Leistungsbeschreibung», `voucher.TASK` → `lib/vocab.VOUCHER_TASK`. |
| B18 «Wer kann das?» bei Zahlung/Bewegen | Jeder Schritt hatte das Feld. | `Module.choosable`: nur Datenerfassung und Verbrauch; sonst fest, eine abweichende Angabe wird abgewiesen, alte Schritte lesen die Vorgabe. |
