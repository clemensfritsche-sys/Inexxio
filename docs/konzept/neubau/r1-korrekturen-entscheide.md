# R1 Korrekturen – Entscheide des Inhabers (20.12.2026)

Grundlage: Expertenrunde E5 Runde 3 zu den Rückmeldungen vom 20.12.2026. Umgesetzt sind die Punkte
1, 2, 3, 4, 6, 7, 8 und 9; Punkt 5 (Trenner «·») und Punkt 10 kommen in einer eigenen Runde.

1. **Vorlage: neue Fassung nur mit Änderung.** «Fassung n freigeben» steht erst da, wenn sich am Ablauf oder
   am Namen etwas geändert hat; dann ein Band «Geändert. Gilt erst, wenn Sie Fassung n freigeben.» mit
   «Verwerfen». Der Server prüft dasselbe (`domain/template.same_problem` ↔ `assert_changed`, Feld `content`).
   Die Stammdaten der Vorlage entfallen, der Name steht im Ablauf.
2. **Positionsart Ware · Arbeit.** «Wo und woran?» (Ort der Arbeit) fragt die Maske nur mit Auslandsbezug;
   fehlt er dort, hält das Papier mit einem Satz am Feld (`vat_place.where_problem`, `lines.{i}.work_place`).
   «Dienstleistung» ist keine Wahl der Bedienung mehr (alte Positionen bleiben gültig). Migration 226 lockert
   die Regel aus 225 (`work_place` nur bei `work`, nicht mehr Pflicht). `vat_place.decide` und das MWST-Soll
   sind nachgezogen, kein Ergebnis hat sich geändert.
3. **Offerte ablehnen** (F1): auf `/dokument` ist «Ablehnen» ein leiser Textlink, die Gründe sind Knöpfe mit
   gewähltem Zustand (✓), die Bestätigung neutral.
4. **Abgelehnte Offerte im ERP** (F2): die Ablehnung steht in der Zeile der Offerte – «abgelehnt | <Grund>», das
   Wort aus dem Vokabular (`REJECT_REASONS`, der Server liefert den Schlüssel `reason` und die Notiz `note`
   getrennt); die Notiz nur beim Aufklappen, kein doppelter Satz; die Anzahlung in der Mail der Offerte ist der Betrag der Offerte.
6. **Beträge** (F3): jedes Betragsfeld trägt die Währung im Feld, rechtsbündig; ausserhalb des Tippens zeigt
   es den Betrag wie das ERP sonst (zwei Stellen, Tausendertrennung im Schweizer Format: «1000» → «1'000.00»,
   `use-field.amountShown` über `lib/utils.formatAmount`, EINE Stelle). Nur die Anzeige: der Wert bleibt, wie
   getippt, das Verlassen löst kein zweites Auto-Save aus; die Eingabe liest Apostroph und Komma
   (`numericOnly`). «gültig bis» der Offerte mit Erklärung im Hover.
7. **Gutschrift mit Zahlteil:** bleibt nach einer Gutschrift auf einer Rechnung etwas offen, trägt die
   Gutschrift einen QR-Zahlteil über den neuen offenen Betrag mit der Referenz der Originalrechnung;
   `/dokument` der Rechnung sagt es in einem Satz – nur, solange der offene Rest diesem Zahlteil entspricht
   (sonst «Offen sind noch CHF …» ohne Zahlteil; trug die jüngste Gutschrift keinen, kein Satz). Die Schwelle ist
   die der Mahnung (`money.TOLERANCE`, `credits.carries_slip`).
8. **Bestätigung statt Quittung:** eine Quittung mit MWST gibt es nur bei einer Vorauszahlung. Neu an jeder
   Zahlung und Rückzahlung «Bestätigung senden» – eine Mail ohne MWST über `outbox`, EINE Stelle
   (`payments.confirm` ↔ `confirm_problem`), die auch die Karte nutzt (`stripe_pay._thank`, automatisch).
9. **Keine Prüfung der AGB-Klausel 12.2:** die Annullierungsentschädigung ist immer wählbar
   (`credits.damages_problem`, `legal.clause_problem` und `damages_why` entfernt). Es bleiben
   `legal.outdated`, `offers.terms_document_id` und die AGB-Vorlage mit Ziff. 12.2.
