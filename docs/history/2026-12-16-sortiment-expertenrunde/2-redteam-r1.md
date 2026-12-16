# Experte 2 – Red Team (Robustheit, Geld, Recht) · Runde 1

## 1. Kurzurteil

Die Akte ist im Kleinen sorgfältig (Preis nie im Korb, Referenz-Index gegen doppelte Zahlung,
Lieferschein-Fälle), im Grossen aber gefährlich: sie verlegt den heikelsten Moment, «Geld ist da,
Bestellung noch nicht», in eine neue Kasse (`order.checkout` → «erfüllen» → drei verkettete Aufträge
mit Weitergabe), statt ihn zu vermeiden. Dazu kommen fünf Kern-Änderungen (`_pass`, `_finish`,
`_derive`, Beleg, Bewegen) für Fälle, die heute ein Mensch in Minuten löst. Rechtlich fehlen die
Pflichtteile eines Online-Verkaufs (Versandkosten im Endpreis, sofortige Eingangsbestätigung,
Auslandsgrenze), dafür sind Miete, Abo mit gemerkter Karte und Weitergabe-Ketten schon entschieden.

## 2. Bruchstellen der Akte (schwerste zuerst)

| # | Fall | Was passiert (Code-Beleg) | Schwere | Abhilfe |
|---|---|---|---|---|
| 1 | **Karte bezahlt, «erfüllen» scheitert** (Artikel inzwischen ersetzt, Stück weg, Prüfung in `release._checked` wirft 409 `pick_stale`) | Geld ohne Beleg. Der Webhook findet den Beleg nur über `metadata.voucher_id` (`_row_of`); ohne ihn **still `"unknown"`, 200** (`stripe_pay.py:340`). Erstatten geht nur an einem Beleg (`refund` → `card_payment`): Geld, das niemand sieht und niemand zurückgeben kann. | **kritisch** | Umkehren: **zuerst Auftrag und Beleg, dann zahlen** (siehe §3). Zusätzlich: `"unknown"` geht über `core/report` als ERROR, nie still. |
| 2 | **E52 «bezahlte Bestellung nie abweisen»** | Aus einem Lagerkauf wird stillschweigend ein Nachschub mit neuem Termin. Dem Kunden wurde «ab Lager» gezeigt. Das ist eine Vertragsänderung ohne seine Zustimmung (OR 1: übereinstimmende Willenserklärung) und eine irreführende Angabe (UWG Art. 3 Abs. 1 lit. b). | hoch | Mit «Auftrag zuerst» wird gar nicht erst bezahlt: der Klick scheitert mit dem Satz «nicht mehr an Lager». |
| 3 | **Doppelklick / Netzabbruch / zweiter Tab** | `orders.create_order` hat keinen Idempotenz-Schlüssel, `source_reference` gibt es nicht (grep: 0 Treffer). Eine öffentliche Route würde zwei Aufträge anlegen. Die Akte will «keinen neuen Index», braucht aber auf Rechnung «einen Schlüssel aus dem Browser». Wo der eindeutig sein soll, sagt sie nicht. | hoch | **Ein** eindeutiger Index auf einem Bestell-Schlüssel (Log-Ereignis `order.placed` mit Unique-Index wie `ix_log_handgriff_done`). Die Wiederholung desselben Schlüssels liefert denselben Auftrag zurück. |
| 4 | **Zwei Zahlungsabsichten für denselben Beleg** (zwei Tabs, Zurück-Knopf) | `prepare` erzeugt bei jedem Aufruf eine neue Absicht (gewollt, `stripe_pay.py:196`). Werden beide bezahlt, entstehen zwei Zeilen mit verschiedener `pi_…`. Der Index `uq_voucher_entries_reference` greift nicht, der Beleg ist überzahlt. | mittel | Das ist heute schon sichtbar (Saldo negativ → «Erstatten» in «zu tun»). Im Shop wird es häufiger. Die Bezahlkarte deaktiviert den Knopf nach `confirmPayment`. Die Überzahlung bleibt eine Aufgabe, keine neue Regel. |
| 5 | **Rückbuchung (Chargeback) / Betrug** | `EVENTS` kennt nur `succeeded`, `refunded` und `refund.updated`. `charge.dispute.created` wird ignoriert. Der Beleg bleibt «erledigt», die Ware ist weg, das Geld auch. | hoch | `charge.dispute.created` → Ereignis + Aufgabe «Rückbuchung» am Beleg (Verrechnen). Ware geht erst, wenn die Zahlung **eingegangen** ist (Frist 0 gibt es schon). Stripe Radar bleibt an. 3-D Secure macht das Payment Element von selbst (SCA). |
| 6 | **Versandkosten fehlen** (G3 «offen», Positionen entstehen nur aus Stücken, `voucher.lines_of`) | Ohne Versand im Endpreis wird gegen PBV Art. 3/4 (tatsächlich zu bezahlender Preis) und UWG lit. s verstossen. Für EU-Konsumenten verlangt die Verbraucherrechte-RL Art. 6 den Gesamtpreis **inklusive** Lieferkosten vor dem Klick. | hoch | Stufe 1: **Versand im Preis enthalten**, nur Inland (Paket). Keine neue Positionsart. |
| 7 | **E4 «Firmen und Private gleich»** gegen PBV | Konsumenten müssen in der Schweiz den Endpreis inkl. MWST in CHF sehen. Netto für Firmen ist erlaubt, aber nicht als einziger Preis für alle. | mittel | Einfach **immer brutto inkl. 8.1 %**, darunter klein «exkl. MWST». Eine Anzeige für alle. |
| 8 | **Ausland** (Export 0 %, Zoll, Fremdwährung, EU-Konsumenten) | Preis ändert mit dem Land (Export netto, `fit_vat`); EU-Konsument: Einfuhr-MWST/Zoll (DAP), 14 Tage Widerruf, seit 19.06.2026 **Widerrufs-Schaltfläche** (RL 2023/2673), GPSR-Angaben auf der Angebotsseite, Rom I Art. 6. | **kritisch** für eine Stufe 1 | **Stufe 1 bestellt nur mit Liefer- und Rechnungsadresse CH/FL.** Ausland läuft wie heute: Anfrage → Offerte → «Offerte zahlungspflichtig annehmen» auf `/dokument`. Das ist gebaut, mit Widerrufsbelehrung in AGB Ziff. 12. |
| 9 | **Gast-Bestellung mit fremder E-Mail** | `people.ensure` hängt sie an die bestehende Person: ein Fremder schreibt in deren Verlauf (und Adressbuch); ein Tippfehler schickt Anschrift und Bestellung an Unbeteiligte (DSG Art. 8). | hoch | Ein Gast zahlt **nur mit Karte**. Seine Anschrift bleibt am Beleg (eingefroren) und geht nie ins Adressbuch. Die Bestätigungsmail nennt keine Anschrift, nur den Link. Auf Rechnung kauft nur, wer angemeldet ist und eine bestätigte Kondition hat. |
| 10 | **Klick = Zusage** (Akte §2, F18) | Der Vertrag steht im Moment des Klicks. Für einen Preisfehler bleibt nur der Irrtum (OR 24 Abs. 1 Ziff. 4, «wesentlich» ist streitig). Gleichzeitig verlangt E58 eine AB «von Hand» für einen Vertrag, der schon besteht. Damit gibt es zwei Momente des Vertragsschlusses. | mittel | **Klick = Antrag des Kunden** («zahlungspflichtig bestellen»). Die sofortige Mail ist ausdrücklich nur Eingangsbestätigung (UWG lit. s Ziff. 4, Pflicht). Angenommen ist der Vertrag mit der AB (Mensch, wie heute). Wird nicht angenommen: «Stornieren», Erstattung über die bestehende Tür. Eine Klausel in den AGB, keine Logik. |
| 11 | **Weitergabe-Kette Bau → Verkauf → Lieferung** (E43/E44/E64) | Drei Aufträge je Kauf, neue Zahl «erwartet», Umbau von `return_to_order_id`; jede Ausnahme (Storno im Bau, Tausch, Teillieferung) eine neue Kombination mit eigener Invariante. | hoch (Komplexität = Instabilität) | **Stufe 1: nur «ab Lager», ein Auftrag** (Stücke + Zahlung + Bewegen). Was auf Bestellung gebaut wird, geht über Anfrage und Offerte (gebaut). |
| 12 | **Abo mit gemerkter Karte / Miete** (E42, E57) | Off-session-Belastung (MIT), abgelaufene Karten, Fehlschläge im Takt, Rückgabe – neu, selten, schlecht getestet; widerspricht `stripe_pay.py:34` («kein Customer beim Dienst»). | hoch | **Weglassen.** Ein Abo ist heute die Schlaufe mit QR-Rechnung je Periode (gebaut). |
| 13 | **Drei Preis-Orte** (Karte am unveränderlichen Artikel, Modul «überschreibbar» E40, Beleg) | zwei Wahrheiten | mittel | Preis append-only je Stichtag; der Beleg friert ihn mit der Zusage ein (`settle_lines`); im Shop kein Überschreiben. |

**Heute schon robust:** `uq_order_units_active` (Exklusivität), Freigabe unter Zeilensperre → 409
`pick_stale` (`release.py:259/281`), `uq_voucher_entries_reference` + `record_payment` mit `hold`
(idempotent), Signatur über rohe Bytes, idempotente Erstattung, `offered_hash`, `voucher_docs.public_act`.

## 3. Mein Konzept: Robustheit und Recht

**Ziel in einem Satz:** Ein Kunde in der Schweiz kauft ein Lagerteil zum angezeigten Endpreis und
zahlt mit Karte; danach gibt es **genau einen** Auftrag mit **genau einem** Beleg, und jeder Franken
hängt an ihm.

**Was Stufe 1 mindestens braucht:**
1. **Auftrag zuerst, dann Geld.** «Bestellen» ruft die bestehende Anlage (`orders.create_order`) mit
   den Lager-Stücken (FIFO vom Server), einem Zahlungsmodul (Einnahme, Eigentum «an die Partei»,
   Frist 0) und einem Bewegen-Modul auf. Der Beleg steht sofort in der Stufe «zugesagt», wie die stille
   Zusage der Wiederholung (`loop.agreed`). Danach folgt `stripe_pay.prepare` am **vorhandenen** Beleg.
   Das ist exakt der heutige Webhook-Weg, ohne `order.checkout`, ohne «erfüllen» und ohne Takt-Abgleich
   bei Stripe.
2. **Ein Bestell-Schlüssel** aus dem Browser, eindeutig in der DB. Die Wiederholung liefert denselben
   Auftrag.
3. **Der Server rechnet den Preis.** Der Browser schickt den gezeigten Endpreis mit. Weicht er ab, wird
   nicht bestellt, sondern der neue Preis gezeigt (wie in der Akte).
4. **Unbezahlte Bestellung**: hält die Stücke, ist nach 1 Tag eine Aufgabe («nicht bezahlt») für
   Verrechnen; der Mensch storniert. Keine Automatik.
5. **Recht, eine Seite:** Endpreis inkl. MWST und Versand (Versand im Preis, nur CH/FL); Knopf
   «Zahlungspflichtig bestellen»; vor dem Klick eine Übersicht mit Korrekturmöglichkeit; AGB-Link und
   Hinweis, dass der Vertrag mit der Auftragsbestätigung zustande kommt; Impressum ist da. Das deckt
   UWG Art. 3 Abs. 1 lit. s Ziff. 1–4 ab. Die **Eingangsbestätigung** geht sofort automatisch
   (`outbox.deliver`, wie bei der Anfrage). Die Datenschutzerklärung nennt Stripe (Übermittlung in die
   USA, DSG Art. 16).
6. **Korb ohne Cookie:** `localStorage` mit Artikelnummer und Menge, ohne Preise. In der Schweiz gibt
   es dafür keine Einwilligungspflicht; selbst nach ePrivacy wäre es «unbedingt erforderlich».
7. **Webhook nie still:** `unknown` und `charge.dispute.created` werden gemeldet und zur Aufgabe.

**Bewusst weglassen:** Auslandsverkauf an Konsumenten (Widerruf, Widerrufs-Schaltfläche, GPSR, Zoll,
OSS) · Fremdwährung · «auf Bestellung» und die Weitergabe-Kette · Miete · Abo mit gemerkter Karte ·
Kauf auf Rechnung für Gäste · Teillieferung im Shop (ein Korb = eine Sendung, sonst gehört der Kauf
in eine Offerte) · Lieferschein-Automatik (das Paket braucht keinen; die Rechnung nennt die Seriennummer)
· Gutscheine.

**Pflicht-Invarianten:**
- **I1** Je Bestell-Schlüssel höchstens ein Auftrag.
- **I2** Jede Zahlung des Dienstes hängt an genau einem Beleg, sonst gibt es eine Meldung *und* eine
  Aufgabe.
- **I3** Der Betrag auf der Rechnung ist gleich dem Endpreis vor dem Klick (Preis, MWST, Versand).
- **I4** Ein Stück steht in höchstens einem offenen Auftrag (gebaut).
- **I5** Keine Ware verlässt das Haus, bevor der Beleg bezahlt ist (Frist 0) oder ein Mensch es
  freigibt.
- **I6** Jede Shop-Bestellung hat eine Eingangsbestätigung im Verlauf.
- **I7** Ein Gast schreibt nie in Stammdaten einer bestehenden Person (nur Verlauf und Beleg).
- **I8** Kein Beleg aus dem Shop mit Liefer- oder Rechnungsland ausserhalb CH/FL.

## 4. Fünf Einwände an die anderen Sichtweisen und meine Antwort

1. **Hüter des Kerns: «Keine neue Tabelle, kein neuer Index.»** Doch, genau einen: den
   Bestell-Schlüssel. Ohne ihn ist Doppelklick-Sicherheit eine Behauptung. Dafür entfallen die fünf
   Kern-Änderungen der Akte. Das ist der bessere Tausch.
2. **Kunde/UX: «Wenige Klicks wie Tesla, Gast, alles sofort.»** Tesla verkauft in jedem Land mit eigener
   Gesellschaft und eigener Rechtsabteilung. Bei uns gilt: Gast ja, aber nur mit Karte und nur in der
   Schweiz. Zwei Pflicht-Elemente bleiben, und sie kosten keinen Klick: die Übersicht vor dem Klick und
   der Knopftext «zahlungspflichtig bestellen».
3. **Inhaber/Betrieb: «Die AB von Hand ist Arbeit.»** Bei Lagerteilen in der Schweiz und wenigen
   Bestellungen ist sie zehn Sekunden Arbeit, und sie fängt Preisfehler, bevor ein Vertrag entsteht.
   Automatisieren erst, wenn die Zahl es fordert (Stufe 2, mit Messung).
4. **Order-to-Cash-Profi: «Bau-, Verkaufs- und Lieferauftrag trennen, Teillieferung, Lieferschein.»**
   SAP-Logik für hundert Aufträge am Tag. Bei uns ist jeder Sonderfall selten, also ein Mensch mit
   Offerte und Abweichung. Jede Kette ist ein neuer Ort für Stillstand und zwei Wahrheiten.
5. **Produktdaten/Auffindbarkeit: «Preise je Markt, Google Shopping, Amazon.»** Google Merchant
   sperrt Konten bei abweichendem Preis oder fehlenden Versand- und Rückgabe-Angaben. Mehrere Märkte
   heissen Wechselkursrisiko, PBV je Land und Auslandsrecht. Stufe 1 ist ein Markt (CHF, CH/FL). Ein
   Feed kommt erst, wenn der eine Preis stabil stimmt.

## 5. Harte Prüffälle (Soll vorher notiert)

1. **Doppelklick auf «Bestellen»** (zwei POST mit demselben Schlüssel, gleichzeitig) → ein Auftrag,
   beide Antworten nennen dieselbe Nummer.
2. **Letztes Stück, zwei Käufer gleichzeitig** → einer bekommt den Auftrag, der andere 409 «nicht mehr
   an Lager». Es wird kein Geld belastet.
3. **Webhook zweimal, gleichzeitig** → eine Zahlungszeile (`record_payment` + Index).
4. **Webhook kommt nie** (Stripe-Störung) → der Beleg bleibt offen, nach 1 Tag eine Aufgabe; der Kunde
   sieht auf «Ihre Bestellung» «Zahlung wird geprüft», nie «bezahlt» aus dem Browser.
5. **Zahlung ohne Beleg** (Absicht mit fremden oder alten Metadaten) → Meldung ERROR + Aufgabe, nicht
   «unknown» still.
6. **Preis ändert sich zwischen Korb und Klick** → keine Bestellung, der neue Preis wird gezeigt;
   Rechnung = neuer Preis nur nach erneutem Klick.
7. **Zwei Tabs bezahlen beide** → zwei Zahlungen, der Beleg ist überzahlt, «Erstatten» steht in «zu tun»,
   Erstattung auf die Karte über die bestehende Tür.
8. **Rückbuchung des Karteninhabers nach dem Versand** → Ereignis und Aufgabe am Beleg, Saldo offen.
9. **Gast bestellt mit der E-Mail eines bestehenden Kunden und neuer Adresse** → Bestellung im Verlauf
   der Person, die Adresse nur am Beleg, das Adressbuch unverändert, kein Kauf auf Rechnung möglich.
10. **Lieferadresse Deutschland im Shop** → am Feld abgewiesen mit dem Satz «Ins Ausland bitte über eine
    Anfrage – wir schicken Ihnen eine Offerte»; es entsteht kein Beleg.
