# Lager A «Direkt kaufen ab Lager» (Experten 1, 2, 5) · Runde 2

## 1. Entscheid des inneren Streits

**Vorweg ein Befund, der alle betrifft:** Online bezahlen gibt es nur an einer *gestellten Rechnung*. `pay_online` hat `stages=(vo.BILLED,)` (`services/voucher_actions.py:379`), `stripe_pay.prepare` prüft genau dieses Tor (`assert_allowed(…, "pay_online")`, `services/stripe_pay.py:203`). Die Annahme auf `/dokument` führt nur `agree` aus (`PUBLIC_VERBS = {"agree", "reject"}`, `services/voucher_docs.py:506`). Danach steht der Beleg auf «zugesagt», und die Leiste verlangt «Rechnung stellen» von Hand (`PRIMARY["agreed"] = ("bill",)`, `voucher_actions.py:118`). **«Annehmen und gleich mit Karte bezahlen» gibt es heute also nicht.** Dazwischen sitzt immer ein Mensch, der die Rechnung stellt. Das trifft beide Lager.

**a) Geldfluss → «Auftrag zuerst, dann Karte».** Das Muster «autorisieren → Auftrag anlegen → einziehen» (O2C) braucht vier neue Teile: ein Ereignis `order.checkout`, einen Betrag *vor* dem Beleg (eine zweite Preis- und MWST-Rechnung neben `voucher.lines_of`), ein neues Webhook-Ereignis samt `capture` (heute kennt `handle_webhook` nur `succeeded` und die Erstattungen, `stripe_pay.py:322–328`) und einen Abgleich im Takt. Dazu bricht es den Grundsatz «gebucht wird nur, was der Dienst meldet, ohne Zustand bei uns» (`stripe_pay.py:192–198`). O2C hat recht, dass ein unbezahlter Auftrag Stücke festhält. Diese Sorge löst aber eine Aufgabe «nicht bezahlt» besser als eine Kasse, siehe c). **Der Preis dafür:** Die Rechnung entsteht vor dem Geld (Vorauszahlungsrechnung). Ein abgebrochener Kauf hinterlässt Rechnung und Gutschrift. Das ist sauber, macht aber Papier.
*Korrektur am Red Team:* «Beleg auf zugesagt, dann `prepare`» geht so nicht. Ohne `bill` gibt es keine Karte.

**b) Anmeldung → Pflicht, Magic Link genügt.** Ein Auftrag reserviert Lager (`uq_order_units_active`). Eine nicht geprüfte E-Mail hält also Stücke fest und schreibt über `people.ensure` in den Verlauf einer fremden Person. Der «Gast mit Karte» des Red Teams braucht eigene Regeln (I7: Anschrift nur am Beleg, nie im Adressbuch). Das ist eine Ausnahme-Logik, kein Klick weniger. Ein Magic Link kostet ein Feld und einen Klick in der Mail und ist für den Kunden dasselbe wie das Double Opt-in. Dafür gibt es das Adressbuch, `/dokument` als angemeldete Person und keine Dubletten.

**c) Wer sagt zu → das System, still, mit denselben Verben wie die Wiederholung.** Weil Bezahlen eine Rechnung braucht (siehe oben), führt «Klick = Antrag, AB von Hand» zu Folgendem: Der Kunde kann beim Klick **nicht** bezahlen. Er wartet auf einen Menschen, der zusagt und die Rechnung stellt. Das *ist* «Anfrage zuerst» mit Reservierung. Echter Direktkauf heisst darum: `ask` → `agree` → `bill` durch das System, wie `loop._carry_agreement` (`services/loop.py:318`), danach die Bezahlkarte. E58 bleibt in seinem Kern erhalten, denn AB und Quittung stehen danach an (`papers_due`, `services/voucher_money.py:71–90`: «Hinaus geht es nie von selbst») und gehen durch einen Menschen. Der Packer bestätigt mit der AB-Mail den Versand. Das Recht deckt eine Klausel in den AGB ab («Vertrag mit Zahlung»), dazu die Eingangsbestätigung. Der Inhaber muss diese Abkehr ausdrücklich entscheiden.

## 2. Zugeständnisse an «Anfrage zuerst»

1. **Die Messung entscheidet die Stufe 1.** Bei 344 Besuchen und rund 4 echten Anfragen in 25 Tagen, 9 Besuchen auf der Verschleissteil-Seite und 0 Anrufen wäre eine Kasse Technik ohne Kunden. Der Engpass ist Gefunden-werden, nicht Bezahlen. Wir geben die Kasse in Stufe 1 auf.
2. **«Passt das Teil?»** ist bei Ersatzteilen zu eigenen Maschinen die Hauptfrage. Ein Mensch, der die Anfrage prüft, verhindert Retouren.
3. **Gemeinden und Lohnunternehmer zahlen auf Rechnung.** Für sie ist die Offerte mit QR-Rechnung der richtige Weg, auch später.
4. **Ausland läuft nur über die Offerte.** Hier sind wir einig (Red Team I8).
5. **QR am Gerät:** Stufe 1 trägt nur die Adresse auf dem Etikett (Experte 6), die Geräteseite kommt später.

## 3. Einwände, die bleiben

1. **«Mit einem Klick annehmen und bezahlen» ist nicht gebaut** (siehe §1). Der Weg von 3 und 4 sieht für den Kunden so aus: Anfrage → Offerte-Mail → Annehmen → *warten, bis jemand die Rechnung stellt* → Rechnungs-Mail → Bezahlen. Das sind zwei Mails und zwei Wartezeiten. Das ist hinnehmbar, man muss es aber ehrlich so nennen.
2. **Freitext + KI ist kein Bestellweg.** `Inquiry` kennt nur `name`, `email`, `message`, `phone`, `company`, `photos` (`services/inquiry.py:97–111`), keine Zeilen. Rät die KI aus Freitext Artikel und Menge (`services/follow`), führt das zu Preis- und Mengenfehlern, die niemand bemerkt. Wir verlangen **strukturierte Zeilen** (Nummer, Menge) und einen **festen, deterministischen Entwurf** ohne KI-Raten.
3. **Ohne Reservierung kann das Teil zwischen Anfrage und Offerte weg sein.** Das ist tragbar, solange der Mensch prüft. Es ist aber ein Grund für Stufe 2.
4. **25 Minuten Personalzeit je Bestellung** (Experte 4, §3) sind bei einer Rinne für 120 Franken zu teuer. Der Auslöser für Stufe 2 muss **festgelegt** sein, sonst kommt sie nie.

## 4. Minimal-Konsens: Stufe 1 = Anfrage zuerst, gebaut aus den Bausteinen von Stufe 2

**Ziel Stufe 1:** Ein Kunde sieht Preis und Bestand eines Teils, schickt eine Liste mit Nummer und Menge, und das Personal hat mit einem Klick den richtigen Auftrag.

| Baustein | Stufe 1 | Stufe 2 (ein Knopf mehr) |
|---|---|---|
| **Preis am Artikel** (append-only mit Stichtag, dritte Quelle in `voucher_head.price_of`, `:94–100`; der Docstring sieht genau das vor) | Offerte rechnet den Preis von selbst | derselbe Preis im Beleg |
| **Katalog** (eine öffentliche Leseroute + Build, Experte 6) | Preis brutto inkl. MWST, «an Lager: n» | dieselbe Route |
| **Liste im Browser** (`localStorage`: Nummer und Menge) | geht als Anfrage | geht als Bestellung |
| **`Inquiry.lines`** (strukturiert, geprüft gegen Katalog) | Anfrage mit Zeilen, Spam-Prüfung, Eingangsbestätigung (gebaut) | – |
| **`shop.draft(lines, person, address)`**: Lager-Zeilen FIFO, Zahlung (Einnahme, Eigentum «an die Partei», Preise in `Beleg.PRICES`), Bewegen. **Kern des Konsenses.** | erzeugt aus der Anfrage einen **Vorschlag** «Auftrag anlegen» an der Person (gewöhnlicher Handgriff, Mensch übernimmt) | dieselbe Funktion, direkt `orders.create_order` |
| Zusage, Rechnung | Mensch: Anbieten → Kunde nimmt an → Mensch stellt die Rechnung | System: `ask`/`agree`/`bill` wie `_carry_agreement` |
| Bezahlen | `/dokument`, Karte oder QR (gebaut) | Bezahlkarte direkt nach dem Klick (dasselbe `prepare`) |
| Idempotenz-Schlüssel + Preisvergleich | nicht nötig | Pflicht |

**Stufe 2** ist dann: eine Route «Bestellen» (Anmeldung, Idempotenz-Index `order.placed` wie `ix_log_handgriff_done`, Vergleich mit dem gezeigten Preis), die `shop.draft` direkt anlegt und still zusagt. Dazu eine Aufgabe «nicht bezahlt nach 1 Tag». **Auslöser:** mehr als 20 Anfragen im Monat mit Listenpreis, die unverändert angenommen werden, oder mehr als 1 Tag Rückstand im Innendienst. Gezählt wird das aus dem Log (Anfrage → Annahme ohne Preisänderung). Bis dahin ist nichts weggeworfen. Neu wäre nur die Route.

**Neue Begriffe Stufe 1 (3):** Verkaufspreis · Katalog · Anfrageliste.

## 5. Rote Linien

**Darf auf keinen Fall gebaut werden:**
- Geld vor dem Beleg: `order.checkout`, Autorisierung ohne Auftrag, Abgleich im Takt.
- Kern-Änderungen für den Verkauf (`_pass`, `_finish`, `order_state._derive`, Umdeutung von `return_to_order_id`, «erwartet», Weitergabe-Ketten).
- Eine zweite Preisquelle neben `price_of` und eine zweite Bestellseite neben `/dokument`.
- Die KI rät Artikel und Menge aus Freitext und legt daraus einen Auftrag an.
- Gast-Käufe mit Sonderregeln, Auslandsverkauf im Shop, gemerkte Karte, Miete im Korb.

**Darf auf keinen Fall fehlen:**
- Strukturierte Zeilen und **eine** Entwurfsfunktion, die beide Stufen nutzen.
- Endpreis inkl. MWST (und Versand bzw. «zzgl. Versand laut Offerte») sichtbar.
- Webhook `unknown` und Rückbuchung (`charge.dispute.created`) **nie still**, sondern über `core/report` als Aufgabe. Heute gibt `_note_payment` ohne Beleg nur `"unknown"` zurück (`stripe_pay.py:338–340`).
- Ein festgelegter, messbarer Auslöser für Stufe 2.
- Das Eingeständnis an den Inhaber: Die schnellste heutige Zahlung braucht einen Menschen, der die Rechnung stellt.
