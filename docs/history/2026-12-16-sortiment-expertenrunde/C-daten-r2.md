# Runde 2 · C · Datenfragen (Produktdaten + Hüter des Kerns)

Gilt für **beide Lager** (Direkt kaufen / Anfrage zuerst): beide brauchen denselben Preis, dieselbe Seite, dasselbe Tor.

## 1. Wo liegen Preis, Text, Bild, «auf der Website»?

**Entscheid: eine änderbare Zeile je Artikel, Tabelle `article_sales`, im ERP der Abschnitt «Verkauf» am Artikel. Das Bild ist ein Pflichtfeld-Dokument, keine Spalte.**

| Vorschlag | Urteil | Beleg |
|---|---|---|
| Preis + Haken **am Artikel** (Inhaber/Kunde) | nein | Der Artikel hat heute **keine Änderungsroute**: `routers/articles.py` kennt nur `POST /validate` (:124) und `POST ""` (:141). Die Unveränderlichkeit ist gebaut, nicht nur Doku. Eine PATCH-Route öffnet die ganze Zeile. |
| append-only je Stichtag wie `pay_rates` (Kern) | nein | `pay_rates` ist append-only, weil Lohnabrechnungen rechtlich einfrieren (`domain/log.APPEND_ONLY`, `log.py:54`). Beim Verkauf friert **der Beleg** den Preis ein (`settle_lines`, `voucher_head.py:123`). Ein Stichtag bringt nichts, und das Autosave (3 s) erzeugte Zeilen am Laufmeter. |
| änderbare Tabelle «Angebot» mit Body, Bereich, Dokumentliste (Daten) | ja, aber abgespeckt | siehe unten |

**`article_sales`** (eine Zeile je Artikel, Schlüssel `article_id`): `price` (netto CHF, leer erlaubt) · `public` (ja/nein) · `texts` (JSONB `{de|fr|en|it: {title ≤ 70, lead ≤ 155}}`). **Kein** Body, **kein** Bereich, **keine** Dokumentliste in Stufe 1. `is_active` gibt es nicht (nichts wird gelöscht; «aus» ist `public = false`).

**Bild = Pflichtfeld `article.photo`** in `domain/documents.FIELDS` (`documents.py:35`) mit Handler in `services/fields.HANDLERS` (`fields.py:207`): nur Bild, nur offen (`viewers IS NULL`). Der eindeutige Index `uq_document_refs_field` (`models/document.py:70`) garantiert genau ein Foto, «änderbar, nie leer» gilt schon. Galerie = Stufe 2.

**Preisgeschichte über das Log genügt.** Der Trigger schreibt jede Änderung mit wer, wann, `price: 120 → 135` (CLAUDE.md «Das Log»). Die Tabelle muss nur in `domain/log.OBJECT` stehen (Ding = der Artikel); dann steht die Geschichte von selbst im Verlauf des Artikels. Eine zweite Geschichte daneben wäre die zweite Wahrheit.

**Ersetzen:** `articles.apply_replacement` (`articles.py:211`, heute eine Zeile) kopiert die Zeile und die Foto-Referenz auf den Nachfolger. Kein Entwurfs-Code im Browser. Der Vorgänger fällt von selbst heraus: öffentlich heisst `public AND replaced_by_id IS NULL`. Das wird abgeleitet, nicht geschaltet.

## 2. Preis in den Beleg

`price_of` (`voucher_head.py:94`) bekommt die dritte Quelle: **vom Modul vorgegeben ≻ am Beleg eingetragen ≻ Artikel**. Der Artikel steht zuletzt, damit ein Kundenpreis am Beleg möglich bleibt.

**Der Fall von Experte 6 trifft zu, ich habe es im Code geprüft:** Im Angebot ist `lines_of` eine reine Ableitung (`voucher.py:181–192` → `drafted_lines`). `fingerprint` hasht `str(ln.price)` (`voucher.py:536–551`). `changed_since_offer` vergleicht mit `offered_hash` (`:557–563`). Ein **live** gelesener Artikelpreis ändert sich, während die Offerte draussen ist, und schon ist die Offerte «überholt». Der Kunde kann dann nicht annehmen.

**Regel: Anbieten schreibt den Preis fest.** In `voucher_offer.offer` wird unmittelbar vor `row.offered_hash = fingerprint(...)` (`voucher_offer.py:271`) für jede Zeile, deren Preis vom Artikel kommt, `line_input(db, row, article).price` gesetzt. `line_input` gibt es (`voucher_head.py:101`), und es ist gegen Gleichzeitigkeit geschützt. Ab da gilt «eingetragen», und der Fingerabdruck bleibt stabil. Ohne Offerte (Direkt kaufen: `ask` → `agree`) schreibt `settle_lines` bei der Zusage fest, auch das gibt es schon. **Nicht** in `Beleg.PRICES` kopieren (Vorschlag Kern): PRICES ist «am Beleg fest», damit wäre kein Kundenpreis mehr möglich, und es wäre ein zweiter Mechanismus. Die Wiederholung bleibt unberührt: die stille Zusage verlangt weiterhin Modulpreise (`loop.py:339–340`).

## 3. Wie kommen die Produkte auf die Website?

**Kein nächtlicher Ablauf.** Das Einfachste, das trägt:

- **`GET /api/v1/public/catalog`** in `routers/website.py`, neben `/contact` (:38) und mit `public("web")`. Die Route liefert Nummer, Texte je Sprache, Netto-Preis, Foto-Link, «an Lager n» und die Liste ersetzt → durch.
- **Build** (`scripts/erp-catalog.mjs`, Muster `erp-contact.mjs`) erzeugt die Karten im bestehenden `PartCatalog`. `catalog.mjs` von Hand entfällt; heute sind es 4 Teile ohne Nummer.
- **Live** (`scripts/catalog.ts`, Muster `contact.ts`): Ein Skript tauscht Preis und «an Lager» aus und **blendet aus, was nicht mehr öffentlich ist**. Preis, Lager und «aus» wirken damit sofort, nur ein **neues** Produkt wartet auf den nächsten Build.
- **Achtung Reihenfolge:** Die Website wird **vor** dem Backend gebaut (`deploy.yml:179`, `needs: [quality, build]`) und liest das **alte** Prod-ERP (`SITE_API`, `deploy.yml:99`). Beim ersten Release gibt es die Route noch nicht. Also gilt: 404 heisst «noch kein Katalog» (Warnung). Jeder andere Fehler bricht den Build ab, und Firebase behält die alte Seite. Leere Produktseiten wären schlimmer.
- **Neues Produkt schneller als ein Release?** Dafür reicht `workflow_dispatch` an `deploy-prod.yml`, beschränkt auf `refs/heads/main`. Das ist derselbe Commit mit derselben Freigabe im Environment `production`, also kein neuer Ablauf, keine Ausnahme von Regel 7 und kein Zeitplan. Ob es sich lohnt, sagt die Erfahrung.
- Die Prüfung `check-site` muss Texte aus dem ERP vom Fund «Deutsch an `t()` vorbei» ausnehmen, weil sie schon je Sprache kommen. Die Anzeige ist brutto inkl. 8.1 % und darunter «exkl. MWST»; rechnen tut nur der Beleg.

## 4. Übersetzung

**Das Tor sitzt im ERP, nie im Build.** EIN Modul `services/sales`: `public_problem` ↔ `assert_public` (Leitbild «Zwei Formen einer Regel»). Öffentlich wird ein Artikel nur mit Titel und Satz in **de, fr, en, it** (`schemas.admin.Language`, `admin.py:49`), mit Preis, mit Foto und nur, wenn er nicht ersetzt ist. Der Build zeigt nur, was das Tor passiert hat, und bricht darum nie an einem Produkt.

**Kein Fingerabdruck je Übersetzung.** Ob eine Übersetzung nach einer Korrektur am Deutsch veraltet ist, beurteilt ein Mensch: Die vier Felder stehen nebeneinander (Ausnahme = Mensch). **Wer übersetzt:** Die Route `PUT /erp/articles/{nr}/sale` ist eine gewöhnliche JSON-Route des Personals. Damit steht sie von selbst im Katalog der KI (`handgriff.operations`), und die KI kann die vier Sprachen als Vorschlag in «Auf einen Blick» vorbereiten. Es braucht keinen neuen KI-Weg. **Langtext braucht es in Stufe 1 nicht:** Titel und ein Satz genügen, und die Masse kommen aus dem Artikel (Abmessungen, Gewicht).

## 5. QR

`encodeObjectCode` gibt heute die nackte Nummer zurück (`scan.ts:14–16`), das Etikett druckt sie mit Stufe M (`object-label.tsx:11`). Der Scanner findet die 9 Ziffern in jedem Text (`scan.ts:11`). Eine Adresse kostet also keinen Parser.

**Entscheid: ja, aber nur auf Instanz-Etiketten, mit Prüfcode, auf der Hauptdomain.** Die Form ist `https://inexxio.com/i/<nr>-<code>`; eine neue Subdomain mit DNS und Zertifikat entfällt. Der Code ist kurz (6 Zeichen) und aus `core/signed`. Weil der Browser das Geheimnis nicht kennt, liefert ihn der Server mit dem Datensatz. Ohne Prüfcode lässt sich die installierte Basis durchzählen, sobald es eine Geräteseite gibt. Ein Etikett ohne Code müsste man dann neu kleben, und es hält 20 Jahre. In Stufe 1 leitet `firebase.json` `/i/**` nur zur Anfrage mit der Nummer weiter, es gibt keine Seite und keine Daten. **Kosten:** etwa ½ Tag. **Risiko:** Der QR wird dichter (Version 3 statt 1), deshalb das kleinste gedruckte Etikett vorher probescannen.

## 6. Seriennummer

**`voucher.serials_of` bleibt** (`voucher.py:433`), E63 fällt weg. Gründe: Stufe 1 hat keinen Lieferschein. Die Rechnung ist für ein Ersatzteil das Papier, das der Kunde behält (Garantie). Der Code ist gebaut und richtig. Sie umzubauen wäre Arbeit ohne Fall.

## Komplexitätsbudget Stufe 1

| Art | Neu | Wiederverwendet in Stufe 2 |
|---|---|---|
| **Begriffe (2)** | **Verkauf** (Abschnitt am Artikel) · **Katalog** (die eine öffentliche Leseroute) | beide |
| Tabelle | `article_sales` (article_id, price, public, texts, Zeitstempel), Eintrag in `log.OBJECT` | ja: Bestellen liest Preis und `public` |
| Spalte an `articles` | **keine** | – |
| Pflichtfeld | `article.photo` (+ Handler) | Galerie, Feed-Bild |
| Index | keiner extra (Schlüssel = article_id) | – |
| Routen | `PUT /erp/articles/{nr}/sale` (Personal) · `GET /public/catalog` | Feed (XML), Geräteseite, Preisprüfung beim Bestellen |
| Regel | `sales.public_problem` ↔ `assert_public` | Tor für «bestellbar» |
| Kern-Stellen | `price_of` +1 Quelle · Festschreiben in `voucher_offer.offer` · Kopie in `apply_replacement` | Direkt kaufen nutzt sie unverändert |
| Website | `erp-catalog.mjs` (Build) · `catalog.ts` (live), `catalog.mjs` von Hand weg | Produktseite je Nummer, JSON-LD |
| Ablauf | **keiner**; optional `workflow_dispatch` an `deploy-prod.yml` | – |
| QR | `encodeObjectCode` + Prüfcode vom Server + 1 Weiterleitung | Geräteseite |
| **Nicht in Stufe 1** | Body, Galerie, Bereich, Stichtag-Preise, Märkte, Fingerabdruck je Sprache, nächtlicher Build, Lieferschein, Geräteseite | – |

**Prüffälle dazu:** (1) Preis 120 → 135, während die Offerte draussen ist: Annehmen zu 120 geht, `changed_since_offer` ist falsch. (2) Neue Offerte nach der Änderung: sie hat 135. (3) Kundenpreis 110 am Beleg eingetragen: Er schlägt den Artikelpreis. (4) `public` ohne italienischen Satz: abgewiesen am Feld `texts.it`. (5) Foto mit Schloss: abgewiesen. (6) Artikel ersetzt: Der Nachfolger hat Preis, Texte und Foto, der Vorgänger fällt aus dem Katalog. (7) Erstes Release: Katalog 404 → Build grün mit Warnung. (8) ERP 500 beim Build: rot, die alte Seite bleibt.
