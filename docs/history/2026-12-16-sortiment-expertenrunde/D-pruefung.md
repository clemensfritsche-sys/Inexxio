# Prüfung D – «Sortiment» Fassung 2 gegen den Code (develop c5e1f22)

## 1. Stimmen die Aussagen?

| Aussage | stimmt? | Beleg |
|---|---|---|
| `price_of`: Modul ≻ am Beleg; Artikelpreis als nächste Quelle vorgesehen | ja | `services/voucher_head.py:94-101` (Docstring nennt den Artikelpreis «im Aufbau» ausdrücklich als nächste Quelle, «nirgends sonst») |
| Preisänderung macht eine Offerte «überholt», darum festschreiben | ja | `services/voucher.py:536-563` (`fingerprint` enthält `str(ln.price)` aus `lines_of`); `services/voucher_offer.py:270-271` setzt `offered_hash` |
| `pay_online` erst nach der Rechnung | ja | `services/voucher_actions.py:161-163` (`if not billed: drop … "pay_online"`), `services/voucher.py:357-362` |
| `follow` verlangt Gmail-Kennung → Formular-Anfragen nie gelesen | ja | `services/follow.py:72` (`m.gmail_id IS NOT NULL`); Anfrage ohne Gmail: `services/inquiry.py:234` |
| Webhook gibt `unknown` still zurück | ja | `services/stripe_pay.py:340`, `:373` (kein `report`) |
| Rückbuchung (`charge.dispute.created`) unbekannt | ja | `stripe_pay.py:324-329` (nur `EVENTS`: paid/refunded/refund_updated, sonst `ignored`); «disputed» nur als Fehlertext `:99` |
| Anfrage hat kein Feld `items` | ja | `services/inquiry.py:87` (`FIELDS`), `:96-112` (`Inquiry`) |
| `encodeObjectCode` = nackte Nummer; Parser findet die Nummer auch in einer URL | ja | `frontend/src/lib/scan.ts:11-16` (`\b([1-9]\d{8})\b` trifft auch `…/i/123456789-x7k`) |
| Artikel ohne Änderungsroute | ja | `routers/articles.py:124,141` (nur `validate`, `POST`) |
| `apply_replacement` setzt nur `replaced_by_id` – «Kopie beim Ersetzen» ist neu zu bauen | ja | `services/articles.py:211-214` |
| Pflichtfeld `article.photo` | **neu**, gibt es nicht | `domain/documents.py:35-58` (kein `article.*`) |
| Auftrags-Entwurf mit vorgegebenen Werten öffnen | **ja, gibt es schon** | `frontend/src/lib/proposal-draft.ts:148` (`orderFromProposal`), `app/(erp)/erp/page.tsx:216-218` (`openDraft` → `startCreate('order', {proposal})`), `lib/use-url-params.ts:36-39` (`?neu=…&handgriff=`) |
| «Nochmal» nur Frontend | **schief** | Die Kopie eines Auftrags (Zeilen + eingefrorene Schritte) steht schon im Backend: `services/loop.py:149-177` (`_draft`). Ein zweiter Kopierweg im Frontend wäre ein zweiter Weg. «Nochmal» gibt es heute nur bei Onshape (`routers/onshape`), nicht am Auftrag. |
| `catalog.mjs` von Hand existiert | ja | `website/src/config/catalog.mjs` |
| Preis am Artikel heute schon möglich | teilweise | `domain/modules.py:571,608` (`Beleg.THIS` – Preis in der Artikel-Vorlage), aber eingefroren mit dem Artikel, gilt nur für «neu», nicht «ab Lager» |

## 2. Einfacher machen

1. **`sales.order_form` ja, aber nicht als neue Fachfunktion neben `loop._draft`**: beide bauen denselben `OrderCreate`-Rumpf. Eine Stelle `orders.draft_of(lines, steps)` (oder `loop._draft` herausheben), daraus (a) «Nochmal» = `GET …/orders/{nr}/again` → Rumpf, (b) «Auftrag aus Anfrage» = Rumpf aus `items`. Das Frontend öffnet beides über das **bestehende** `openDraft`/`orderFromProposal` – null neue Entwurfslogik.
2. **«Auftrag aus Anfrage» muss kein eigener Knopf-Dienst sein**: die Anfrage könnte beim Eingang einen gewöhnlichen Handgriff (Vorschlag `POST /erp/orders` mit festem Rumpf, `payload` ohne KI) an der Person tragen – «Öffnen» → Entwurf existiert bereits, «zu tun» und «Auf einen Blick» gratis. Prüfen, ob `handgriff.prepare` ohne KI-Gespräch aufrufbar ist; sonst Variante 1.
3. **`article_sales` als Tabelle ist vertretbar**, weil der Artikel unveränderlich ist und der Preis sich ändern muss (`THIS` reicht nicht: eingefroren, nur «neu»). Aber kürzen: Titel + Satz in vier Sprachen weglassen – Stufe 1 genügt der Artikelname + ein deutscher Satz; die Website-Sprachen haben ihren eigenen Weg (`t()`, `npm run sprachen`). Vier Pflichtsätze je Teil (Prüffall 4) machen Pflege zur Hürde.
4. **Etikett-URL mit Prüfcode streichen** für Stufe 1: ohne Geräteseite (Stufe 3) führt sie nur auf das Formular; der Code verlangt `core/signed`, eine öffentliche Prüfroute und eine Weiterleitung. Gerätenummer im Formular von Hand genügt bis Stufe 3. (Gedruckte Etiketten halten 20 Jahre – erst ändern, wenn die Zieladresse feststeht.)
5. **Foto als Pflichtfeld**: ein Bild-Dokument am Artikel ohne neues Pflichtfeld genügt nicht (Schloss/Wahl unklar) – ok, aber dann nur eines; Prüffall 5 bleibt.

## 3. Fehlt / Widerspruch

- **«an Lager» öffentlich ist undefiniert**: zählt nur `Freigegeben`, nicht in offenem Auftrag (`order_units`), Ort bei uns (nicht beim Kunden/Lieferanten)? Braucht EINE Ableitung (z. B. `consumption.free_numbers`, `services/loop.py:167`), sonst zeigt die Website eine zweite Wahrheit. Auch: Zahl oder nur ja/nein (Konkurrenz liest mit).
- **`items` muss durch die Spamprüfung reisen**: `services/spam.py:226` baut die `Inquiry` aus dem `inquiry.held`-Ereignis neu – ohne `items` dort geht die Liste bei «Kein Spam» verloren. Dazu `_prompt` (Spam-Modell sieht die Liste) und `site_stats.convert`.
- **`price_of` nur für Einnahmen**: ein Artikelpreis darf nie in eine Ausgabe (Lieferant nennt den Preis) – Regel gehört in `price_of`.
- **Währung**: Artikelpreis CHF, aber die Anschrift kann Fremdwährung setzen (CLAUDE.md «Die Anschrift entscheidet … Fremdwährung»). Für Stufe 1 Website-Liste auf CH/FL begrenzen oder Umrechnung festlegen.
- **Brutto 8.1 % auf der Website** stimmt nur bei Inlandlieferung; Satz entscheidet die Anschrift (`fit_vat`). «inkl. MWST (CH)» mit Hinweis.
- **Gesellschaft der Offerte**: bereits geregelt (`voucher_head.default_issuer` → `sites.company_for_country`) – nichts Neues, aber in der Akte nennen.
- **Sprache**: Anfrage trägt `lang` (`inquiry.py:110`), Offerte/AB/Rechnung sind deutsch (CLAUDE.md «Belege … noch deutsch»). Ein Kunde aus /fr bekommt eine deutsche Offerte – offen benennen.
- **Katalog-Texte aus dem ERP umgehen `t()`**: `check-site` und der Sprachen-Build prüfen sie nicht; Regel nötig.
- **«Festschreiben beim Anbieten»** widerspricht dem Satz «bis zur Zusage gerechnet» nicht, wenn es über `line_input` (`voucher_head.py:104`) als gewöhnliche Eingabe je Artikel geschieht – so formulieren, sonst zweite Preisquelle.
- **Prozesskern unverändert**: hält, solange nur Entwurf + `create_order` genutzt werden.

## Urteil

Die Aussagen über den Code stimmen fast alle; falsch ist nur «Nochmal nur Frontend» – die Kopie existiert in `loop._draft`, und das Öffnen eines Entwurfs mit Werten gibt es schon (`orderFromProposal`/`openDraft`). Stufe 1 wird schlanker ohne Etikett-URL und ohne vier Pflicht-Sprachsätze, mit einer gemeinsamen Rumpf-Funktion für «Nochmal» und «Aus Anfrage». Zwingend nachzutragen sind die eine Ableitung «an Lager», `items` durch den Spam-Halt, `price_of` nur für Einnahmen in CHF und der ehrliche Satz zu MWST und Sprache.
