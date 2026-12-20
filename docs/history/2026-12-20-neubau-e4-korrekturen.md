# 20.12.2026 – E4-Korrekturen: Papiere, Vorlage, Auftrag, Karte auf unserer Seite

Rückmeldung des Inhabers nach dem Test von E3 auf Dev (Auftrag 100000206, Rechnung 100000207 –
die Kartenzahlung über Stripe lief durch). Je Punkt hat das Expertenteam eine Empfehlung gegeben,
der Inhaber hat entschieden; umgesetzt von drei Agenten parallel, zusammengeführt auf
`claude/neubau-e4-korrektur` ab develop `887fe51c` (E4 gemergt).

## Entscheide und Umsetzung

1. **Name der Vorlage** – nicht «einfach so» änderbar (Inhaber). Der Name gehört zur Fassung
   (`versions.name`, Migration 220); vor der ersten Fassung frei, danach nur mit einer neuen Fassung
   (`templates.name_problem` ↔ `assert_name`). Ein Auftrag zeigt den Namen seiner Fassung.
2. **«Nummer-Strich»** – eine bestimmte Fassung heisst überall «100000202-2», die Vorlage als
   Ganzes «100000202»; das Wort «Fassung» nur in der Liste der Fassungen. Auswahl im Auftrag:
   «100000202-2 Rechnung Test 1».
3. **Einheit** – feste Liste als Knöpfe (Stk · h · m · m² · m³ · kg · l · km · Pauschal, je mit
   UN/ECE-Rec-20-Code, `domain/money.UNITS`), jetzt statt in E8: sonst wären später unsaubere
   Daten aufzuräumen. Migration 220 bildet gängige Schreibweisen ab, Unbekanntes → «Stk» (eine
   offene Offerte gilt danach als «verändert»).
4. **AGB** – nur noch in der Offerte, als Satz mit Fassung und Link (`/agb`); keine angehängten
   Seiten, nichts auf Rechnung und Quittung (AGB gelten nur, wenn sie vor dem Vertragsschluss
   bekannt waren). Welche Fassung galt, steht an der Offerte (`offers.terms_document_id`,
   Migration 221) und an der Zusage (`AcceptanceOut.agb_*`, Ereignis `money.accepted`).
5. **Roter Faden** – der Kopf bleibt (Wort, darunter Nummer | Datum); erst darunter neu
   «Auftrag …» und die angenommene Offerte bzw. bei der Quittung die Rechnung (`a4.Doc.refs`).
   Die Rechnungsnummer bleibt die Nummer des Papiers – ein Auftrag kann mehrere Rechnungen haben.
6. **Kein «·»** – Nummer und Datum nebeneinander mit senkrechtem Strich (`a4.SEP`, EINE Stelle;
   ebenso Absender-, Fuss- und Unterschriftszeile, die Fusszeile der Mail `mail_layout.FOOT_SEP`).
   Dokumentname «Rechnung 100000207 Clemens Fritsche», Mail-Betreff «Rechnung 100000207» (setzt der
   Server, `sending.paper_subject`). Der vermutete Fehler (Firma statt Person im Namen) war keiner:
   bestellt die Person für ihre Firma, steht die Firma.
   **Firma oder privat** (Expertenteam, wie Amazon Business): am Auftrag die Wahl
   (`orders.business`, Migration 220), vorbelegt «Firma», fest ab dem ersten Papier
   (`money.buyer_problem` ↔ `assert_buyer`); passt ein Steuercode danach nicht mehr, wird abgewiesen.
7. **Radius der Mail** – der Kopf der Website hat seit 13.12.2026 überall 4 px, die Mail blieb bei
   8 px (gemessen auf inexxio-dev: 4 px). Karte und Knopf jetzt 4 px; Briefkopf und Bild tragen ihre
   Ecken selbst, weil Gmail `overflow:hidden` nicht überall beachtet.
8. **Währung und Karte** – die Währung gehört dem ERP (Stripe zieht nur ein, `adaptive_pricing`
   aus). Variante B gewählt: **Stripe Embedded Checkout** (`ui_mode` `embedded_page`) auf
   `/dokument`, die gehostete Seite ist entfernt; gebucht weiter nur durch den Webhook, neu auch
   `checkout.session.async_payment_succeeded` (eine später bestätigte Zahlung bliebe sonst nie
   gebucht). Rückkehr nur gelesen (`stripe_pay.returned`). CSP genau erweitert.
9. **Zahlung erfassen** – stand über den Positionen und wurde übersehen; jetzt unter den Summen,
   vor der ersten Rechnung «Vorauszahlung erfassen» (Wort vom Server, `money.PAY_WORDS`).

## Verworfen

- Auftragsnummer = Rechnungsnummer: geht mit Anzahlung und Schlussrechnung nicht auf.
- AGB auf jeder Rechnung: rechtlich wirkungslos, wirkt abschreckend.
- Eigenes Zahlformular (Variante C): viel mehr Arbeit und Risiko für wenig Gewinn.

## Offen

- Inhaber: im Stripe-Dashboard `checkout.session.async_payment_succeeded` zum Dev-Endpoint
  hinzufügen, Zahlungsdomains registrieren (Apple Pay), für Prod `STRIPE_PUBLISHABLE_KEY` anlegen
  (`docs/stripe-setup.md`).
- Zahlt eine andere Person als die Rechnungspartei, geht Stripes Beleg an die Partei
  (vorbelegte E-Mail).
- `/agb` zeigt die aktuelle Fassung, nicht unbedingt die zitierte; festgehalten ist sie über die
  Dokumentnummer.
