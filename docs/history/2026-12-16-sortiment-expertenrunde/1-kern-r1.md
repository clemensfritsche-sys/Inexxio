# Experte 1 · Hüter des Kerns · Runde 1

## 1. Kurzurteil

Die Akte baut einen zweiten Bestellweg neben einem, den es schon fast fertig gibt: Heute legt das Personal einen Auftrag an (Zahlung + Bewegen), das System macht Anbieten und Zusage bei Bedarf selbst (`loop._carry_agreement`, `services/loop.py:318`), und der Kunde zahlt auf `/dokument` mit Karte (`stripe_pay.prepare`, Webhook bucht an den Beleg). Fünf Kern-Änderungen (Weitergabe in `_pass`/`_finish`, «erwartet» in `order_state._derive`, dritte Absicht in `UnitPick`, Beleg liest erwartete Stücke, Lieferschein am Bewegen) sind gebaut, um Fälle zu lösen, die bei ~10 Mitarbeitenden ein Mensch in zwei Minuten löst. Mein Vorschlag: **Stufe 1 = null Kern-Änderungen.** Der Kunde löst nur aus, was heute das Personal auslöst.

## 2. Was bleibt, was weg muss

| Aus der Akte | Urteil | Grund |
|---|---|---|
| E14/E19 Bestellung = Auftrag, Nr. = Auftragsnummer | **bleibt** | Kein zweites Modell. |
| E38 Shop benutzt dieselbe Anlage (`orders.create_order`) | **bleibt** | Genau so legt schon die Wiederholung an (`loop.create_next`). |
| E28/E58 Papiere aus A4-Vorlage, AB durch Menschen | **bleibt** | `voucher_docs`, `papers_due` – unverändert. |
| E56 Storno regelt Geld, Stücke holt ein Mensch | **bleibt** | Bestehend. |
| E39 «Ihre Bestellung» aus `/dokument` | **bleibt, ohne Ausbau in Stufe 1** | `/dokument` zeigt schon die Papiere einer Mail und hat «Jetzt bezahlen». |
| E20/E43/E44/E45/E64 Weitergabe, Bau-/Verkaufs-/Lieferauftrag als Kette | **weg aus Stufe 1** | Grösste Kern-Änderung (`_finish`, `return_to_order_id` umdeuten, `_loans_toward`). Der Normalfall Ersatzteil ab Lager braucht sie nicht. |
| E46 «erwartet» im Auftragsstatus | **weg** | Kern-Änderung an `order_state._derive`, nur Folge der Weitergabe. |
| E47/E50/E63 Seriennummer auf Papieren umbauen | **weg** | `voucher.serials_of` ist gebaut und richtig für ab Lager. Umbau ohne Not. |
| E51/E59 Lieferschein am Bewegen (Fassung 27) | **weg aus Stufe 1** | Neues Papier + neue Regel «verlässt unseren Besitz» (`places.chains_for`). Die Rechnung nennt schon Seriennummern. |
| E54/E60 + Fassung 27 «erst zahlen, dann Aufträge» (`order.checkout`, erfüllen, Abgleich im Takt) | **weg** | Braucht einen Betrag **bevor** es einen Beleg gibt → zweite Preis/MWST-Rechnung neben `voucher_head.drafted_lines` oder ein Probelauf; dazu Abgleich-Job. Drei neue Teile für einen Fall, den die Reservierung durch den Auftrag schon löst. |
| E57 Karte merken, Abo im Korb | **später** (Stufe 3) | Stripe-Kunde verletzt bewusst «Keinen Kunden-Datensatz beim Dienst» (`stripe_pay.py`, Kopf). |
| E31 Karte «Verkauf» am Artikel | **bleibt als Idee, aber nicht AM Artikel** | Ein Artikel wird nach der Freigabe nicht geändert (CLAUDE.md, Datenmodell). Preis und Text ändern sich. |
| E5 Bestellen ohne Anmeldung | **zurück zum Entscheid** | Ein öffentlicher Auftrag reserviert Lager (Exklusivität `uq_order_units_active`). Ohne geprüfte E-Mail kann ein Bot das Lager leer «bestellen». Magic Link ist ein Klick. |
| E27 kein «Offerte anfordern» | **lockern** | Was nicht an Lager ist, geht in Stufe 1 an die bestehende Anfrage (`services/inquiry`) – Ausnahme = Mensch. |

## 3. Mein Konzept

**Ziel (ein Satz):** Ein Kunde kauft ein Teil, das an Lager liegt, in wenigen Klicks und zahlt sofort – und im ERP entsteht genau der Auftrag, den heute das Personal von Hand anlegen würde.

### Stufe 1 – «Ab Lager kaufen» (neue Begriffe: **Verkaufsangaben**, **Bestellen**)

**Ablauf einer Bestellung**

1. Website zeigt Produkte aus dem ERP: Name, Bild, Text, Preis CHF netto, «an Lager: n» (`consumption.free_numbers`/`_counted`, schon da). Nicht an Lager → Knopf «Anfragen» (bestehendes Formular mit Artikelnummer).
2. Korb im Browser (`localStorage`, nur Nummer + Menge) – wie jeder Entwurf im ERP, nichts am Server.
3. «Bestellen» verlangt Anmeldung (Magic Link · Google · Passkey, gebaut). Danach Anschrift aus dem Adressbuch (`address_book`, gebaut).
4. **Ein** `POST` (neue Route, `policy`-Regel «jede angemeldete Person für sich»), unter dem Handelnden = Kunde (`core/actor.act`), in einer Transaktion:
   - `orders.create_order` mit **einer festen Form**: Zeilen «Lager» mit FIFO-Stücken (`consumption.free_numbers`, wie `loop._draft`), Schritte `[Zahlung (Einnahme, Frist 0 = Vorauszahlung, Eigentum «an die Partei», Preise aus den Verkaufsangaben in `Beleg.PRICES`), Bewegen (Ziel offen)]`.
   - Verben `ask` → `agree` (die Partei sagt selbst zu – kein «stilles» System-Ja wie in der Schlaufe, sondern der Klick des Kunden) → `bill`, über `voucher_actions.apply`, genau wie `_carry_agreement` es heute tut.
   - `voucher_docs.issue` legt die Rechnung ab, `voucher_docs.mail_paper` schickt sie mit Link (`outbox.deliver`, `mail_link`) – diese Mail **ist** die Bestellbestätigung.
   - Der Browser zeigt sofort die Bezahlkarte (`stripe_pay.prepare`, unverändert). Der Webhook bucht (`voucher_money.record_payment`), `process.carry_on` lässt die Stücke durch die Zahlung – sie stehen an «Bewegen», das ist eine **Aufgabe** für Kompetenz «Bewegen» (`tasks.collect`).
5. Personal scannt Ware, dann Ziel (Kunde) → Stück am Kunden; am Ende des Auftrags «Verkauft» (`process._finish`, `voucher.sold_units`).
6. Quittung steht an (`papers_due`), ein Mensch gibt sie frei – mit der Mail aus der Eingabe schreibt er «versandt, Sendungsnummer …». Keine neue Versandmail-Mechanik.

**Ausnahmen = Mensch:** nicht bezahlt → die Zahlung ist überfällig in «zu tun», ein Mensch storniert (Gutschrift entsteht von selbst). Preis geändert, während der Korb lag → die Route rechnet aus dem Beleg (`voucher.lines_of`) und weist ab, wenn der Betrag nicht dem gezeigten entspricht (ein Satz, nie still). Lager weg zwischen Ansicht und Klick → `validate_draft` sagt es, der Kunde sieht «nur noch n an Lager».

**Neu (Kosten):**
| Neu | Kosten |
|---|---|
| **Verkaufsangaben** – eine append-only Tabelle wie `pay_rates`: je Artikel und Stichtag Preis CHF, sichtbar ja/nein, Kurztext; Bilder sind **Dokumente** mit Referenz auf den Artikel (gebaut). Gehört zum Artikel, ändert ihn nicht. | 1 Tabelle, 1 Maske im Artikel, Übersetzung über die KI (E13) |
| **Bestellen** – ein Dienst (~80 Zeilen) + eine Route + eine `policy`-Regel + ein eindeutiger Schlüssel gegen Doppelklick (Ereignis `order.placed` mit Idempotenz-Schlüssel, eindeutiger Index wie `ix_log_handgriff_done`) | 1 Dienst, 1 Index |
| Website: Produktliste/-seite aus öffentlicher Lese-Route (statt `catalog.mjs` von Hand) | Teilprojekt Website |

**Kern-Änderungen: keine.** `process._pass`, `order_state._derive`, `UnitPick`, `voucher*` bleiben, wie sie sind. Eine kleine Abwägung offen: `pay_online` gibt es nur in `BILLED` (`voucher_actions.py:379`). Ich nehme die Rechnung vor dem Geld in Kauf (Vorauszahlungsrechnung ist in der Schweiz üblich) statt eine Stufe am Verb zu öffnen. Preis: ein abgebrochener Kauf hinterlässt Rechnung + Gutschrift – sauber, aber Papier.

### Stufe 2 – «Auf Bestellung» (erst mit Erfahrung aus Stufe 1; neue Begriffe: höchstens **Folgeauftrag**)

- **Projekt / Maschine «nur für»**: das gibt es heute schon vollständig – Personal legt den Auftrag mit «Neu» an; der Erzeugungsprozess des Artikels darf ein Zahlungsmodul mit «Dieser Artikel» tragen (`Beleg.THIS`, `domain/modules.py:571`); Offerte per Mail, Annehmen und Bezahlen auf `/dokument`. Kein Bau nötig, nur eine Produktseite, die auf «Anfragen» führt.
- **Lagerteil gerade leer**: erst wenn Stufe 1 zeigt, dass das häufig ist. Dann **nicht** die Weitergabe im Kern, sondern das Muster, das die Schlaufe schon hat: ein Ereignis «Folgeauftrag» mit dem Entwurf, der Takt legt ihn über `orders.create_order` an, sobald die Stücke ruhen (`loop.problem`/`_not_resting` sind genau diese Prüfung). Kosten: ein Ereignis, eine Aufgabe im Takt; Kern unberührt. Risiko (bewusst): ein freier Moment, in dem jemand das Stück greift – dann wartet der Folgeauftrag wieder, sichtbar in «zu tun».
- Preise je Markt / Währung: `default_issuer` wählt die Gesellschaft schon aus dem Land; Fremdwährung ist ein Verb (`currency`). Erst Daten, dann Regel.

### Stufe 3 – später
Geräteseite per QR (`scan.ts` trägt nur die Nummer; die Seite liest Genealogie und Dokumente) · Lieferschein · Miete (Eigentum «an uns» + Rückführung, beides gebaut) · Abo (Schlaufe, gebaut; Karte merken neu) · Google Shopping.

**Komplexitätsbudget Stufe 1:** 2 Begriffe, 1 Tabelle, 1 Index, 1 Dienst, 0 Kern. Die Akte: ~10 Begriffe, 5 Kern-Stellen, neuer Stripe-Ablauf, neuer Abgleich-Job, neues Papier.

**Zwei Wege für dieselbe Sache in der Akte (Verstoss «Eine Sache, eine Stelle»):**
1. Bestellbestätigung als eigene Eingangsbestätigung **neben** der Papier-Mail (`voucher_docs.mail_paper`).
2. «Ihre Bestellung» `/bestellung` **neben** `/dokument` (E39 sagt selbst: kein zweiter Ort).
3. Checkout-Betrag vor dem Beleg **neben** `voucher.lines_of`.
4. «Weitergabe» als zweite Bedeutung von `return_to_order_id` neben der Rückführung – eine Spalte, zwei Richtungen, eine Stelle in `_finish`, die beides unterscheiden muss.
5. Preis «am Artikel» **und** im Modul überschreibbar (E40) – zwei Quellen. Bei mir: Verkaufsangaben → `Beleg.PRICES` beim Anlegen kopiert; danach gilt nur der Beleg.

## 4. Erwartete Einwände und meine Antwort

1. **Kunde/UX: «Anmelden vor dem Kauf kostet Umsatz.»** – Magic Link ist ein Feld und ein Klick in der Mail; Google ein Klick. Dafür: Adressbuch, `/dokument` als angemeldete Person, keine Dubletten. Gast-Kauf mit Reservierung öffnet das Lager für Bots; Gast-Kauf ohne Reservierung braucht «erst zahlen» = die teure Mechanik. Wenn der Inhaber E5 hält, dann nur mit der Fassung-27-Kasse – und das soll er mit diesem Preisschild entscheiden.
2. **Inhaber: «Ich will auch Maschinen online verkaufen.»** – Ein Kran für 50'000 geht über eine Offerte; der Weg (Auftrag mit «Neu», Offerte-Mail, Annehmen + Bezahlen auf `/dokument`) ist heute gebaut. Online heisst dort: Produktseite + Anfrage, nicht Korb.
3. **Red Team: «Nicht bezahlte Aufträge blockieren Lager.»** – Ja, sichtbar als überfällige Zahlung in «zu tun»; Anmeldung + 5 Bestellungen je Stunde und Person (Muster `inquiry`) begrenzen Missbrauch. Automatischer Storno ist eine neue Regel – erst, wenn es häufig passiert.
4. **Order-to-Cash: «Rechnung vor Zahlung, Gutschrift bei Abbruch ist unschön; wo ist der Lieferschein?»** – Rechtlich sauber, buchhalterisch nachvollziehbar. Die Alternative (Zahlung an `AGREED` öffnen) ist eine Ein-Zeilen-Änderung an `VERBS["pay_online"].stages`, aber eine Kern-Frage am Beleg (Geld ohne Rechnung) – ich lasse sie offen für den Profi. Lieferschein: die Rechnung nennt die Seriennummern; ein Paketzettel reicht für Teile.
5. **Produktdaten: «Ohne Kategorien, Varianten, Übersetzung, SEO ist es kein Shop.»** – Stichworte (E2) und KI-Übersetzung (E13) passen in die Verkaufsangaben. Varianten = verschiedene Artikel (E10, bestätigt). Statisch für SEO: Build liest die öffentliche Route; Preis und Lager live. Das ist Website-Arbeit, kein Kern.

## 5. Prüffälle (Stufe 1)

1. **Zwei Verschleissrinnen ab Lager, Karte, CH-Firma.** Ein Auftrag, 2 FIFO-Stücke, Zahlung mit Preis aus Verkaufsangaben, MWST 8.1 % aus der Anschrift; Webhook → Stücke an «Bewegen» → Aufgabe; Scan → «Verkauft». Kein Kern-Code berührt.
2. **Doppelklick / Netzabbruch beim «Bestellen».** Gleicher Idempotenz-Schlüssel → genau ein Auftrag, zweite Antwort liefert denselben.
3. **Letztes Stück: zwei Kunden gleichzeitig.** Einer bekommt den Auftrag, der andere 409 aus `uq_order_units_active` → «nur noch 0 an Lager».
4. **Kunde bezahlt nie.** Zahlung überfällig in «zu tun»; Mensch storniert; Gutschrift von selbst; Stücke werden frei (Ende des Auftrags über Storno – zu prüfen: Weg der Stücke nach Storno ist heute Abweichung durch Menschen, E56).
5. **Preis geändert, Korb alt.** Route rechnet aus `voucher.lines_of`, weicht ab → Abweisung mit neuem Preis, kein Auftrag.
6. **Lieferadresse Deutschland.** Export-MWST 0 %, Zollwert-Pflicht (`needs_customs`) – fehlt der Wert, scheitert `ask`. Erwartung: Stufe 1 liefert nur in die Schweiz, oder die Verkaufsangaben tragen den Zollwert. Muss vor dem Bau entschieden sein.
7. **Teil nicht an Lager.** Kein Korb-Knopf, «Anfragen» öffnet die bestehende Anfrage mit Artikelnummer; ein Mensch legt Bau- und Verkaufsauftrag von Hand an.
8. **Artikel ersetzt** (`replaced_by_id`) während er im Korb liegt: Bestand des alten wird weiterverkauft (E8); ist er leer, zeigt der Korb «ersetzt durch …» – nur Anzeige, keine Regel im Auftrag.
