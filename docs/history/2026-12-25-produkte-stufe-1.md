# Produkte, Stufe 1 «Zeigen»: Heukran und Trommel (25.12.2026)

**Auftrag** (Inhaber, Akte U103): Stufe 1 bauen, zuerst Krane und Trommel. Vorbild Tesla, gepaart mit unserer Website, nichts
neu erfinden. Die Spanne nennt er selbst.

**Grundlage:** zwei Fachpapiere, Inhalt und Gestaltung: `docs/history/2026-12-25-produkte-stufe-1-inhalt.md` und
`docs/history/2026-12-25-produkte-stufe-1-gestaltung.md`. Wo dieser Bericht abweicht, gilt der Bericht.

## Gebaut
- `Konfigurator.astro` als Kopf der zwei bestehenden Seiten, dahinter `config/products.mjs`, `lib/choice.mjs`, `scripts/products.ts`.
- Kachel «Verkauf» am Artikel (Tabelle `article_sales`, Migration 290), `GET /api/v1/public/prices`.
- Die Wahl steht auf Deutsch in der Nachricht der Anfrage, mit dem Richtpreis des Tages.

## Entschieden und verworfen
- **Keine neuen Seiten**: die zwei Seiten gibt es, sie werden gefunden. Eine zweite daneben wäre Doppelspur.
- **Frage «Breite» gestrichen**: sie änderte weder Bild noch Preis. Das klärt die Besichtigung.
- **Heukran mit echten Fotos**, nicht gerendert: ein erfundener Kran verspricht etwas, das wir nicht gebaut haben. Das Bild folgt der
  zuletzt berührten Frage. **Trommel als Bildreihe**: das Fahrgestell steht still, Neues wird rot und bleibt.
- **Kein drehbares 3D**: schwer auf dem Handy, und kein Kunde kauft deswegen.
- **Keine Spalte für die Wahl**: die Nachricht genügt, sie ist für Menschen und Suche lesbar.
- **Migration 290 statt 280**: 280 bis 289 blieben für die Arbeit nebenan frei.
- «Bauformen» auf der Kranseite (`PhotoRows`) ist weg: der Konfigurator zeigt dasselbe.

## Geprüft
Tastatur, ohne JavaScript, ohne Preise, zehn Breiten von 320 bis 1920 px, Absenden bis zur Danke-Karte, die Kachel im ERP samt
Abweisung einer Null zu viel. Tests: `backend/tests/test_verkauf.py`, `test_contact.py`, `website/scripts/products.test.mjs`.

**Gelernt:** `languages.mjs --prepare` nach einem gewöhnlichen Build ohne `SITE_RECORD=1` leert die Wörterbücher.
