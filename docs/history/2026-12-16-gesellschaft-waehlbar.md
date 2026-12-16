# 16.12.2026 – Unsere Gesellschaft am Beleg wieder wählbar

**Entscheid des Inhabers (16.12.2026):** die stellende bzw. kaufende Gesellschaft ist am Beleg wieder
ein Auswahlfeld (Einnahme und Ausgabe), vorgewählt; ohne Wahl gilt die Vorwahl.

## Was gebaut ist
- Verb `issuer` (`voucher_actions.VERBS`, Stufe Offerte, also bis zur Zusage; `can` ist Auskunft und
  Tor), `voucher_offer.issuer`: nur eine eigene, offene Gesellschaft (`sites.require_own`, Abweisung am
  Feld `issuer`); leer = die Vorwahl. Gespeichert in `issuer_company_id` – derselben Spalte, die die
  Zusage einfriert; keine neue Spalte, keine Migration.
- Lesestelle `voucher_head.issuer_company` (Wahl bzw. eingefroren ≻ `default_issuer`).
  `default_issuer`: Einnahme unverändert `sites.company_for_country` aus dem Land der Rechnungsadresse;
  Ausgabe `sites.company_of_person(orders.creator(…))`.
- `orders.creator`: wer den Auftrag anlegte – der Handelnde (`actor_id`) der `insert`-Zeile an
  `orders` im Log. Eine Ableitung, keine Spalte; die KI handelt im Namen der Person, der Nachfolger
  einer Wiederholung im Namen dessen, der die Kette begann (`loop._on_behalf`).
- `sites.company_of_person`: Zuordnung (`user_profiles.company_object_id`), wenn eigen und offen ≻
  Gesellschaft der Anstellung (`timekeeping.employer`) ≻ Betreiber.
- Karte: `beleg/parties.tsx` `Issuer` wieder als `DocRef` (ObjectSelect) über `issuers`; nach der
  Zusage nur der Name mit Hover.
- Tests (`test_zahlung_ablauf.py`): Einnahme nach Land, Ausgabe nach Anleger (Zuordnung · Vertrag ·
  Betreiber · System), Wahl schlägt Vorwahl in beiden Richtungen, fremde Firma am Feld abgewiesen,
  eingefroren nach der Zusage.

## Alte Daten
Migration 213 hatte die vorgesetzten Werte unangebotener Entwürfe geleert; was danach in
`issuer_company_id` steht (angeboten, zugesagt), gilt wie eine Wahl bzw. eingefroren. Nichts geht verloren.

Backlog «Ausgabe: welche eigene Gesellschaft kauft?» ist damit entschieden und entfernt.
