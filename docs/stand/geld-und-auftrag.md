# Geld und Auftrag

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.
>
> Verbindlich ist das Zielbild `docs/konzept/neubau/zielbild-fassung-9.md`; welche Datei was tut, steht je Etappe in
> `PROCESS_CORE.md`, die Regeln als prüfbare Sätze in `SYSTEM_LOGIC.md`. Artikel, Stück, Schritte: `stueck-und-artikel.md`.
> E7 «Lohn als Geldereignis» steht in `lohn.md`.

## Die Seite des Auftrags
**Was dazukommt, steht auf der Linie. Was schiefgeht, steht daneben. Aufhalten dürfen nur Geld, Ja und Tür.**

- Zuoberst das schwarze Band (`order/order-overview`): was, für wen, Menge, fertig bis, darunter der Stand in einem Satz. Dann **die Linie**
  (`order/order-line`, Bausteine `flow-line`; Punkte und Sätze rein in `lib/order-line.orderLine`, Wächter `order-line.test.mjs`):
  Offerte und Ja, Anzahlung, Stücke (solange keines da ist), die Schritte, Ware hinaus bzw. Ins Lager, Rechnung, Bezahlt. Es steht nur da, was
  der Auftrag kennt: intern ohne Geldpunkt, ohne Stück ohne «Ware hinaus», der Mietmonat nur Rechnung und Bezahlt, eine Bestellung der Website mit
  «Bezahlt» zuerst. **Nur Ansicht**: was geht und was hält, sagt der Server. Was jetzt dran ist, steht in `MoneyOut.turn` (`order_next.turn`,
  dieselbe Quelle wie die Aufgaben: Offerte, Zusage, Anzahlung, Stücke, Rechnung, Zahlung, Rückzahlung, Storno); `next` nennt nur die nächste
  Stufe, auch wenn sie noch wartet. Dieser Punkt ist «jetzt», ein Haken steht nur bei einer Tatsache, und ist der Auftrag abgeschlossen, bleibt
  höchstens zu viel Bezahltes offen (`holds` prüft es an jedem Fall des Wächters). Der Satz im Band springt zu seinem Punkt.
- Je Punkt ein Zeichen, der Name, eine Tatsache. Ein Tipp öffnet ihn an Ort und Stelle; offen ist beim Laden, was jetzt dran ist (rotes Zeichen). Eine
  Aufgabe ist am geschlossenen Punkt ein roter Punkt, «Nehmen» steht darin. Wer etwas eingibt, dem bleibt der Punkt offen, auch wenn inzwischen ein anderer dran ist. Das **Schloss** steht unter dem Punkt, der aufhält.
- **Daneben**, mit Grund und Name: Nacharbeit, Ausschuss, gesperrt, nicht entschiedenes Material, allein geprüft, nicht nötig, weggelassen, anders gemacht, «Hinaus mit Grund»
  (Schluss: Abweichung mit `unchecked`; von Hand umgelagert, solange es im Auftrag war: `StepsOut.outs`), Mahnung, Gutschrift, Rückzahlung, Storno
  (`cancelled_reason`, `cancelled_by`). Bernstein, solange etwas zu tun ist, sonst grau.
- Die Aufgaben springen an ihren Punkt (`step:<n>`, `schluss`, `stuecke`, `geld` = der Punkt mit «Als Nächstes»). **Ein roter Hauptknopf** im
  Kopf steht nur da, wenn das Geld jetzt dran ist, mit genau der Handlung des offenen Punkts (`Line.act`, `headAct`). War jemand schneller,
  während ein Formular offen stand, geht es zu und eine Meldung sagt, wer es erfasst hat (`overtaken`).
- Darunter zugeklappt, je eine Zeile mit Stand: Stücke, Ausgaben, Kosten, Gehört dazu, Kunde, Wiederholen, Stammdaten, Verlauf; «Geld» nur ohne
  Geldpunkt.

**Gefunden** wird ein Auftrag über Nummer, Titel und seine Person: Name, Firma, Ort, Telefon (`orders.listing` mit
`people.matching`, siehe ‹CRM›), im Feed, in jedem Referenzfeld und von der KI (`record_labels.numbers`) gleich. An der Person und
an der fremden Firma stehen ihre Aufträge in der Kachel «Aufträge». Der Server nennt Treffer in
Nummer oder Titel zuerst: ein Referenzfeld zeigt nur acht Aufträge.

## E2 – Rechnung stellen

- Vorlage mit Fassungen (eine neue nur mit einer Änderung, `template.same_problem` ↔ `assert_changed`; `<Nr>-<n>`,
  `objects.version_nr` – an der Vorlage selbst nur «Fassung n», sonst überall nur «Nr-n»; **der Name gehört zur
  Fassung**: frei nur vor der ersten, danach nur mit einer neuen, `templates.name_problem` ↔ `assert_name`,
  `versions.name`), Auftrag (Anlegen = Freigeben, Fassung fest; **für die Firma oder privat** `orders.business`,
  vorbelegt «Firma», fest ab dem ersten Papier – `money.buyer_problem` ↔ `assert_buyer`, `billing` liest es), Beleg
  mit Positionen am Auftrag (Einheit aus der festen Liste `domain/money.UNITS` mit UN/ECE-Code, als Knöpfe), Rechnung
  (Nummer = Objektnummer des Papiers, Geldereignis mit lückenloser Journalnummer je Gesellschaft, QR, Mail aus der
  Eingabe), Perioden («abgeschlossen bis»), Tore `domain/gates` (T1, T7, T13).

## Die Papiere des Geldes

- **Im QR stehen nur Zeichen, die die Bank annimmt** (`qrbill.typed`, SIX IG 2.4): ’ – „ aus Word werden ' - ", Code und Zahlteil gleich.
  Passt die Anschrift des Zahlenden trotzdem nicht (andere Schrift, zu lang), bleibt sein Feld leer; beim Aussteller gibt es keinen Code
  und einen Satz.
- **Die Papiere des Geldes** (Inhaber 20.12.2026, Änderungsakte U24, `services/a4`): über der Haarlinie nur das grosse
  Wort und «Nr. <Nr> | <Datum>»; unter der Linie zuoberst in den Angaben fett **der rote Faden** (`Doc.refs`: «Auftrag
  <Nr>», dazu die angenommene Offerte bzw. bei Quittung und Gutschrift die Rechnung oder Quittung), eine feine Linie,
  dann die übrigen Angaben; eine Folgeseite mit nur dem Zahlteil trägt «Nr. | Datum | Auftrag <Nr>». Die Preisspalten heissen
  «Einzelpreis» und «Gesamtpreis», die Währung steht beim Total (nur die Proforma trägt eigene Köpfe mit Währung).
- **Jede Rechnung heisst gross «Rechnung»** (auch Anzahlungs-, Teil- und Schlussrechnung), ihre Art steht als fette
  erste Zeile (`Doc.lead`), Betreff «Rechnung <Nr>» (`money.paper_title`); im ERP bleibt die Art. Getrennt wird mit
  einem senkrechten Strich (`a4.SEP` · `joined`), nie mit «·»;
- **AGB hängen an keinem Papier** – nur die Offerte nennt sie in einem Satz mit Fassung und Link auf `/agb` und hält
  das Dokument fest; stammen die AGB aus der Vorlage, sagt der Satz auch «Unsere Haftung ist begrenzt (AGB Ziffer 13).»
  (`a4.Agb.liability`; `offers.terms_document_id`, Migration 221; die Zusage zeigt die Fassung). Name eines Papiers
  «<Wort> <Nr> <Name>», Betreff seiner Mail «<Wort> <Nr>», bei einer Mahnung
  «<Wort> zur Rechnung <Nr>» (`sending.paper_subject`; das Papier selbst behält seine Nummer; die Eingabe zeigt keinen Betreff).

### In der Sprache der Partei
**Jeder Beleg trägt eine Sprache** (`vouchers.language`: de, fr, en, it; Migration 272), vorbelegt mit der Sprache der Person des
Auftrags, eine Wiederholung erbt sie. Geändert wird sie unter «Bedingungen» (`PUT …/money/language`,
`money.set_language`, `order/order-language.tsx`), **auch nach Offerte, Zusage und Rechnung**: Ausgestelltes bleibt, das nächste
Papier folgt; sie steht nicht im Fingerabdruck der Offerte. Im ERP steht sie nur da, wenn sie nicht Deutsch ist.
- **Jedes Papier an die Partei** (Offerte, Rechnung jeder Art, Proforma, Gutschrift, Storno, Stornogebühr, Mahnung, Quittung und
  Gutschrift dazu) baut ein Builder mit `@money.spoken`; jeder Satz geht durch `tongue.say`, das Wörterbuch ist
  `assets/papiere/<sprache>/geld.json`. Vorschau und Freigabe sind derselbe Weg.
- **Im ERP bleibt alles Deutsch**: Art, Name und Felder des Dokuments, das Log, der Fingerabdruck. Zahlen und Tage bleiben schweizerisch.
- **Betreff und Text der Mail** kommen vom Server in dieser Sprache (`MoneyOut.mail`, `domain/papers.MAIL_LEADS`,
  `sending.paper_subject`), der Mensch ändert sie in der Eingabe.
- **Freies übersetzt das ERP nicht**: ist die Sprache nicht Deutsch, steht über den Positionen «Positionen bitte auf Französisch
  schreiben.» (`language_hint`); die KI erfährt es am Feld.
- Wächter `tests/test_geld_sprachen.py` (jede Art in jeder Sprache, Bühne `tests/papers_every_kind.py`): kein deutsches Wort, dieselben Beträge.

## Der Ablauf und das Geld im Auftrag

- Der Schritt mit Start und Schluss (Zielbild Teil 5) trägt den Ablauf. Die fünf Module des alten Kerns
  (Datenerfassung, Aussondern, Verbrauch, Bewegen, Zahlung), der Arbeitsschritt, die Stichprobe, die Kette, die
  Wiederholung, der Beleg und die Zahlungen-Liste sind entfernt (`docs/attic.md`).
- **Papiere, die Geld fordern oder mindern** (Offerte, jede Rechnung samt Proforma, Gutschrift, Storno, Mahnung)
  stellt nur «Büro» oder der Admin (`policy` `money.issue`, Inhaber 22.12.2026); sehen und Positionen erfassen darf
  jedes Personal.
- **Der Ablauf kennt den Schluss und die Sperre von Hand** (`Progress.ended` · `barred`): beide halten den Auftrag nie
  auf; wo erledigt werden kann, sagt der Server je Stück (`UnitOut.may_do`, auch Nacharbeit); fällt der Befund einer
  Prüfung weg, fällt ihre Sperre (`checking.lift_if_gone`). Eine Nachweis-Regel gilt ab dem Moment, in dem sie
  eingetragen wird (`since`).
- **Der Entwurf einer Fassung** (Vorlage, Artikel) bleibt im Browser bis «Freigeben» oder «Verwerfen»
  (`lib/version-draft`); kam inzwischen eine Fassung dazu, heisst er veraltet. Eine Offerte von vor dem 22.12.2026
  gilt mit dem alten Fingerabdruck weiter (`offers.same`).
- **Die Lieferbedingung steht auf der Offerte** (U126), mit Ort, wie auf der Rechnung, und in ihrem Fingerabdruck: wer sie danach
  setzt oder ändert, stellt eine neue. Eine Offerte ohne sie (bis 29.12.2026) gilt weiter, bis sich ändert, was auf ihr steht.
- **Geld und Auftrag, Einzelheiten:** Der Auftrag trägt seinen Zustand aus EINER Ableitung (`services/order_status`,
  `domain/order_states`): Storniert, Rechnung offen, Zahlung offen, Abgeschlossen, dazu **«Angefragt»**, solange die Zusage zu seiner Offerte
  fehlt. «Angefragt» ist kein Ende (`order_states.ended`; Browser `orderEnded`).
- **Widerruf** (RL 2011/83/EU Art. 11a, `domain/withdrawal`, `services/withdrawal`, Migration 247): Privatpersonen mit
  Rechnungsanschrift EU/EWR, die per Link annahmen, sehen auf `/dokument` «Vertrag widerrufen» → «Widerruf
  bestätigen»; append-only `withdrawals`, genau einmal, Bestätigung mit Datum und Uhrzeit über `outbox`, offene
  Nachricht ans Büro; das ERP führt nichts aus, Personal hat den Knopf nicht. Bei einer Leistung läuft die Frist 14 Tage, wenn
  die AGB der Offerte den Knopf nennen (Vorlage ab 24.12.2026, Ziff. 12.3), sonst 12 Monate länger (`withdrawal._informed`). Der Hinweis
  ans Büro: ausgenommen ist nur die reine Lieferung nach Angaben oder Massen, mit Montage gilt der Widerruf im Zweifel.
- **Nach einer Zusage über den Link** geht gleich eine Mail an die hinterlegte Adresse der Partei (`services/acknowledge`, über
  `outbox`, genau einmal, in ihrer Sprache, ohne Link und ohne Papier): Nummer der Offerte, Name, Tag und Uhrzeit, «Stimmt das
  nicht, melden Sie sich». Ohne E-Mail keine Mail; scheitert sie, gilt die Zusage (Meldung). «Zusage erfassen» von Hand sendet keine.
- **Links, die für die Kundschaft handeln**, stehen nie im Verlauf, bei der KI oder in Claude; Personal sagt über den Link nie für sie zu.
- **Zweimal gesendet zählt nicht doppelt**: ein Auftrag mit denselben Angaben, den dieselbe Person eben (10 Minuten) angelegt
  hat (`orders.create_by_hand`), und dieselbe Anzahlungs- oder Teilrechnung (Art, Betrag, höchstens sieben Tage her, nicht ganz
  gutgeschrieben; `invoices.part_twin_question`, auch über die Mail) fragen nach wie eine Zahlung: 409 `ask`, `sure`,
  «Trotzdem anlegen» bzw. «Trotzdem stellen» oder «Trotzdem senden».
- **Eine Zahlung von Hand** nennt ihre Lieferantenrechnung (`pays`); die Bankdatei fragt nach, wenn dieselbe Zahlung
  schon erfasst sein könnte (`maybe`). Von Hand fragt sie ebenso: derselbe Betrag am selben Beleg innert 7 Tagen ist 409 `ask`
  am Feld `sure` (`payments.twin_question`), «Trotzdem buchen» bucht; eine angefochtene Kartenzahlung meldet sich, gebucht wird nichts.
- **Eine Vorauszahlung in EUR mit Schweizer MWST** rechnet zum ESTV-Kurs (`money.official_rate`), der Bankbetrag steht
  im Ereignis; ohne Steuer gilt der Bankkurs.
- **Eine Einfuhr** wird mit Grund gegengebucht (bezahlt: zuerst die Zahlung), danach ist ihr Papier neu buchbar
  (`booking_no`, Migration 246).
- **Eine falsch gebuchte Lieferantenrechnung** ebenso (Lieferant, Betrag, Steuersatz, Währung; Migration 299): bezahlt oder
  ausgebucht nennt der Satz, was zuerst gegenzubuchen ist (`payments._bill_paid`; eine Zahlung ohne Angabe zeigt auf die Rechnung,
  wenn nur eine offen ist, `expenses.only_open`). Danach wartet dasselbe Papier wieder. Ihre Positionen zählen nirgends mehr
  (`expenses.priced_lines`). Die Gegenbuchung einer Rechnung oder Einfuhr trägt den Tag ihres Belegs (`payments._offset`): ist
  sein Monat offen, stehen Gegenbuchung und neue Buchung darin, sonst beide im nächsten offenen – Vorsteuer, Bezugsteuer und
  Kosten zählen nie zweimal (zu ist, was `periods.closed_until` sagt, auch durch die MWST-Freigabe). Wurde nach der Rechnung eine
  Überzahlung behalten, ist zuerst diese gegenzubuchen (`payments._kept`). Neu gebucht
  folgen die Stücke der Zeile mit gleichem Text und gleicher Einheit (`pieces.follow_lines`), sonst wird die Belegzeile am Stück
  gewählt. Ist das Papier selbst falsch, kommt eine Gutschrift des Lieferanten.
- **Die Sperre an einem sicherheitsrelevanten Stück** hebt eine zweite Person auf (`domain/piece.release_problem` ↔
  `assert_release`, `services/piece_release`; Fähigkeit des Schritts oder Admin, bei einer Sperre von Hand jedes
  andere Personal; nie wer sperrte oder den Befund gab), Aufgabe `piece-release:<Stück>`; sonst allein mit Grund. Ein
  zurückgenommener Schluss lässt die Sperre stehen. Ein verlangtes Weglassen lässt sich zurückziehen (`withdraw`,
  Migration 243). Arbeit ohne gestempelte Zeit ist eine Kostenlücke.
- **Uneinbringlich ausbuchen** darf eine Person allein, mit Grund.
- **Eine Lieferantenrechnung für mehrere Aufträge**: gebucht und bezahlt an EINEM Auftrag, jede Position trägt auf
  Wunsch ihren eigenen (`voucher_lines.order_id`, Migration 258; dieselbe Gesellschaft, auch nachträglich: «Anderer
  Auftrag», `expenses.move_line`). Es wandern nur die Kosten. Kosten, Einstand und Inventar lesen EINE Stelle
  (`expenses.order_lines`); Bezugskosten ohne eigenen Auftrag folgen der Ware ihrer Rechnung nach Wert. Eine Rechnung
  stellt seit E2 der Auftrag (`services/invoices`, `PROCESS_CORE.md`), Offerte, Zusage, Anzahlungs-, Teil- und
  Schlussrechnung seit E4 (`services/offers`); Zahlungseingang steht seit E3 (`services/payments`); Gutschrift,
  Storno, Rückzahlung und Mahnung seit E5a (`services/credits`, `reminders`). Als Bibliothek bleiben `services/a4.py`
  (A4-Vorlage), `qrbill`, `domain/currency`, `domain/incoterms` und der Kern von `stripe_pay`.

## E3 – Geld kommt herein

- **Unsere Pflichtangaben** (`services/seller`, `problem` ↔ `assert_ready`): ohne Anschrift und, bei Steuer, ohne unsere MWST-Nummer geht
  keine Rechnung (auch Anzahlung, Teil, Stornogebühr) – der Satz nennt, was am Betreiber fehlt.
- **Kein Papier «Rechnung» ohne Ort des Empfängers** (`seller.party_problem`, MWSTG 26): Name und Ort gehören darauf. Fehlt die Anschrift
  (häufig «Privat» ohne private Anschrift), steht das Schloss mit dem Satz schon am Abschnitt. Eine fehlende Strasse hält nicht an, eine Ausnahme
  für kleine Beträge gibt es nicht (sie gilt nur für Kassenzettel). Offerte, Quittung und Gutschrift sind frei.
- **Steuer erst ab der Steuerpflicht** (`domain/vat_return.LIABLE_FROM`, 1.1.2027): eine Rechnung mit Schweizer Steuer für eine Leistung oder eine
  Anzahlung davor hält an. Eine Vorauszahlung davor wird angenommen (das Geld ist da): die Quittung trägt ihren Tag, gebucht wird sie in der
  ersten Periode der Steuerpflicht (`periods.booking_period(taxed=True)`) – so steht die Steuer in der ersten Abrechnung. Diese Quittung
  und ihre Gutschrift weisen keine MWST aus (`payments.shows_tax`), ausgewiesen wird sie auf der Rechnung.
- **Zu viel bezahlt** ist immer eine Aufgabe (`money-refund:<Beleg>`, «Zu viel bezahlt klären»), auch bei einer doppelten Zahlung: der
  Mensch zahlt zurück oder behält (`money.overpaid_note`). Geld nach dem Ausbuchen (Konkursdividende) gehört uns: «Überzahlung behalten».
- **Was im Saldo nicht mehr zählt** (`money.void`, gelesen von `payments._entries`): eine ersetzte Rechnung und eine unbezahlt ganz
  gutgeschriebene Anzahlung oder Teilrechnung, je samt ihren Gutschriften. Nach dem Ersetzen lässt sich ein Zuviel darum behalten wie vorher,
  und Geld nach der gutgeschriebenen Anzahlung ist wieder eine Vorauszahlung mit Quittung. War die Anzahlung bezahlt oder ist der Auftrag
  storniert, zählt sie weiter: das Geld gehört dann der Partei.
- **Das Zahlblatt** liegt über der Rechnung (`beleg/pay-sheet`, Stripe Elements): Apple Pay, Google Pay, Karte, TWINT mit den Zeichen der
  Anbieter. Karte und Apple Pay bleiben auf der Seite, TWINT wechselt in die App und kommt zurück. Es gilt 30 Minuten (`stripe_pay.OPEN_SECONDS`, eine Minute Luft); ein neues schliesst das zuletzt geöffnete
  derselben Rechnung.
- **Bezahlt wird gebucht, sobald wir es wissen**: durch den Webhook oder bei der Rückkehr des Kunden
  (`POST …/pay/{session}`, `stripe_pay.returned`, gelesen bei Stripe, nie aus dem Browser), beide über `_book`; wer als Zweiter
  kommt, findet die Zahlung (`known`). Der Bezahlknopf braucht alle drei Schlüssel, auch den des Webhooks.
- **Karte ohne Antwort**: bricht die Verbindung beim Erstatten ab, bleibt die Erstattung ausgelöst; derselbe Dialog fragt mit demselben
  Schlüssel noch einmal, ein neuer sieht zuerst beim Dienst nach (`stripe_pay._settle_unsure`). Der Webhook antwortet 500 nur für unser Geld,
  das sich (noch) nicht buchen liess (`UNBOOKED`) – dann stellt der Dienst noch einmal zu.
- Ein Zahltag höchstens zwei Kalenderjahre zurück (`payments.BACK_YEARS`); eine Position höchstens 999'999'999.99; ein Nullzeichen in einem
  Text weist jede Route am Feld ab (`main.no_null_characters`).
- Ist erst die Anzahlung bezahlt, heisst der Stand «Anzahlung bezahlt», nie «beglichen» (`order-stand.settledWord`).
- Zahlung, Ausbuchung je Satz, Überzahlung, Gegenbuchung, Quittung vor der Rechnung, offene Posten, Bankdatei
  camt.054/053, Karte über Stripe Checkout – `services/payments`, `bank_file`, `docs/konzept/neubau/e3-geld-herein.md`

## E4 – Offerte, Zusage, Anzahlung, Schlussrechnung

- **Aus einer Anfrage der Website** (`services/wishes`): «Offerte erstellen» an der Nachricht öffnet den Entwurf des Auftrags mit
  Person, Titel, Vorlage und Position (`GET /erp/inquiries/{id}/order`); die Anfrage steht daneben. Die Wahl hält `messages.wish`
  (Schlüssel; `{}` = nur Text), die Wörter der Position `offers` in `website/src/config/products.mjs`. Ein Teil bringt den Preis, den
  der Kunde sah, netto; **aus einem Richtpreis wird nie ein Preis**, das Feld bleibt leer und «Anlegen» wartet. Vorlage: die zuletzt für
  eine solche Anfrage gewählte, sonst die einzige mit Offerte, sonst wählt der Mensch. `OrderIn.inquiry` hängt die Anfrage
  samt Fotos an den Auftrag, **je Anfrage genau einer** (Sperre `locks.INQUIRY`).
- **Hat die Partei keine E-Mail**, sagt der Server keinen Mailtext (`MoneyOut.mail` und `receipt_mail` leer): dann ist «Ohne Mail stellen»
  der eine schwarze Knopf, die Seite des Papiers bietet nur «Von Hand übergeben» (`unsent_by_mail`), und die Offerte nennt keinen Link,
  sondern «… bis zu diesem Datum schriftlich» (`offers._after`). Ein Ja oder Nein von Hand erfasst **jedes Personal**, das es hört (wer, wie, wann, und wer es
  erfasst hat); gestellt wird die Offerte vom Büro.
- Auf `/dokument` heisst der Knopf «Zahlungspflichtig annehmen» (in jeder Sprache der Seite), direkt darüber steht das Total wie auf dem
  Papier.
- Offerte mit Zusage oder Ablehnung per Link (oder von Hand, genau eins je Offerte, eine Ablehnung von aussen wird
  eine offene Nachricht, `offer_rejections`), «gültig bis» mit 14 · 30 · 60 Tagen, die Anzahlung in der Offerte (im
  Fingerabdruck, vorbelegt in der Anzahlungsrechnung), **die Verrechnung als EINE Frage der Vorlage** (`billing`:
  keine Rechnung · Rechnung am Schluss · Offerte → Schlussrechnung · Offerte → Anzahlung x % → Schlussrechnung; «Geld
  vorher» daraus abgeleitet, Tor T2; bei «keine Rechnung» weist T7 jede Rechnung ab – Migration 224), Aufgabe
  «Schlussrechnung stellen», Anzahlungs-, Teil- und Schlussrechnung mit Abzug je Satz, Eigentumswahl –
  `services/offers`, `docs/konzept/neubau/e4-offerte-schluss.md`
- **Nachfragen** (`unsent.asks`, `offers[].ask`): ist die geltende, offene Offerte 10 Tage draussen, steht am Auftrag die
  Aufgabe «Nachfragen» und an der Offerte ein Knopf – die Eingabe der Partei als Anruf, Betreff «Offerte <Nr>», betrifft der
  Auftrag. Der erste Anruf oder die erste Mail ab diesem Tag beendet sie: die Partei (oder wer die Offerte sonst bekam)
  ist beteiligt, und die Nachricht trägt den Auftrag, das Papier oder den Betreff der Offerten-Mail. Ein Kontakt vorher zählt
  nicht, ein geplanter erst zu seiner Zeit, was niemanden erreichte nie. Zusage, Ablehnung, Storno, Ablauf und eine neue
  Offerte beenden sie auch. An die Kundschaft geht nichts von selbst.

## E5a – Korrigieren und mahnen, Ort der Leistung

- Gutschrift ganz · je Position · je Satz, Storno mit Stornogebühr – **Rechtsgrund Pflicht, ohne Vorbelegung**:
  Vergütung mit dem Code der Leistung oder Annullierungsentschädigung ohne MWST und ohne Vermerk (`money.fee_problem`
  ↔ `assert_fee`, `cancellations.fee_kind`); zur Vergütung kommt auf Wunsch die Entschädigung als zweite Zeile ohne MWST auf dieselbe Rechnung
  (`fee.damages`, AGB 12.2; eine Prüfung der AGB gibt es nicht, Inhaber 20.12.2026) –;
- eine Gutschrift auf eine Rechnung mit Restbetrag (mehr als `money.TOLERANCE`, `credits.carries_slip`) trägt auf
  ihrem Papier einen QR-Zahlteil über den neuen offenen Betrag mit der Referenz der Rechnung (`credits.paper`, Betrag
  aus `reminders.open_after_credit`);
- eine **ganz gutgeschriebene Anzahlung oder Teilrechnung zählt nicht mehr** (`money.counted`): sie wird nicht abgezogen, lässt sich neu
  stellen und gibt die Arbeit nicht frei; nur zum Teil gutgeschrieben zählt sie weiter – den Unterschied sagt der Satz am Formular
  (`credits.credit_effect`). Hat die Schlussrechnung sie schon abgezogen, lässt sie sich nicht mehr ganz gutschreiben – zuerst die
  Schlussrechnung ersetzen oder gutschreiben (`credits.taken_problem`);
- **«Rechnung ersetzen»** an der Schlussrechnung, auch der Miete (`services/replacing`, `POST …/money/replace` und `…/replace/preview`):
  für eine falsche Anschrift, Firma statt privat oder eine fehlende Bestellnummer. Ein Zug: die Gutschrift «Widerruft die Rechnung X vom …
  ganz.», die neue Rechnung «Ersetzt die Rechnung X vom ….», eine Mail mit beiden. Positionen, Preise, Steuercode, Leistungszeitraum (war er leer:
  das alte Rechnungsdatum), Währung und Kurs bleiben; Anschrift, Zahlungsfrist und Mahnstufen sind neu. Der Zahlteil trägt, was an der
  alten offen war. Schon ganz gutgeschrieben (Form «Ganze Rechnung», kein Storno): es entsteht nur die neue. Es hält bei einer Rechnung, die zum Teil oder je
  Position gutgeschrieben, ausgebucht oder über 0 ist, und wenn der Steuercode zur neuen Anschrift nicht passt (`replace_problem`). Preis, Menge,
  Satz oder anderer Kunde: Gutschrift bzw. Storno und neuer Auftrag;
- **welche Rechnung ersetzt ist, ist abgeleitet** (`money.replaced`: eine zweite Schlussrechnung im selben Beleg gibt es nur so). Sie
  heisst «ersetzt», zählt nicht mehr als Guthaben (`invoices.credited`), ihre Seite `/dokument` nennt die neue und zeigt weder Zahlteil noch
  Karte (`replacing.note`), ebenso die ihrer Mahnungen; eine Zahlung mit der alten Referenz findet den Auftrag, die Bestätigung einer
  Kartenzahlung nennt die geltende (`replacing.standing`). Die Gutschrift geht an den Empfänger der alten Rechnung, «Nicht mahnen bis» gilt
  für die neue weiter;
- **«Ihre Referenz»** steht freiwillig im Dialog jeder Rechnung und nur auf dem Papier (`invoices.REFERENCE` in den Angaben des Dokuments), vorbelegt
  aus der letzten Rechnung des Auftrags (`invoices.last_reference`);
- **keine Rechnung mit offenem Betrag ohne IBAN** der Gesellschaft (`seller.assert_payable`, Feld `company.iban`; auch Anzahlung, Teilrechnung und
  Stornogebühr, keine Ausnahme für die Karte). Frei sind Offerte, Gutschrift, Vorschau und eine Rechnung, die schon bezahlt ist. Der
  Satz steht schon im offenen Formular (`iban_why`, beim Ersetzen `halt`), dort bleiben nur «Vorschau» und «Zurück»;
- die **Stornogebühr verrechnet zuerst das Guthaben** der Partei (`FeeDraft.rest`): gedeckt ohne Zahlteil und mit dem Satz, was
  zurückgeht, sonst der Zahlteil über den Rest;
- **«Nicht mahnen bis»** je Rechnung (`reminder_pauses`, append-only, Migration 265; `reminders.pause`, `money.pause_problem`): ein Tag, höchstens
  ein Jahr voraus, mit Grund – bis und mit ihm ruhen Mahnung, Betreibung und ihre Aufgaben, offen und fällig bleibt sie; ohne Tag wird wieder
  gemahnt;
- `credits.credit_note` baut nur den Satz auf `/dokument` der Rechnung – und nur, solange der offene Rest dem Zahlteil
  der jüngsten Gutschrift entspricht (sonst «Offen sind noch …» ohne Zahlteil, ohne Zahlteil kein Satz) –, Rückzahlung
  – Karte ausgelöst im ERP mit «Mit Karte erstatten» (`stripe_pay.card_refund`, Obergrenze ohne ausgelöste
  `payments.card_refundable`, an der Zahlung «Erstattung ausgelöst, wird gebucht»), gebucht nur über den Webhook
  `charge.refunded`;
- an einer Vorauszahlung «Quittung senden» (die Mail mit dem Papier, die Quittung mit MWST gibt es nur bei Vorauszahlung);
- **an jeder Zahlung und Rückzahlung «Bestätigung senden»** – eine Mail ohne MWST über `outbox` (`payments.confirm` ↔
  `confirm_problem`, Ereignis `money.confirmed`, `POST /erp/money/events/{id}/confirm`; die Karte bestätigt von
  selbst);
- vor jeder Rechnung je Quittung ein Papier «Gutschrift zur Quittung <Nr> vom <Datum>» mit Netto und Steuer je Satz
  (`payments.refund`, `money_events.credits_id` → die Zahlung, I32) –, Mahnung 1–3 ohne Gebühr und Zins (die Mahngebühr der AGB,
  Ziff. 6, nur gegenüber Geschäftskunden, schlägt das ERP niemandem vor), Lieferstopp
  als Hinweis;
- **Ort der Leistung** (E5 Runde 2 G): Positionsart Ware · Arbeit (der Ort «Wo und woran?» nur mit Auslandsbezug,
  sonst ein Halt mit Satz am Feld, `vat_place.where_problem`; «Dienstleistung» ist keine Wahl der Bedienung mehr,
  Migration 226), Lieferbedingung und Montage am Beleg (`PUT …/money/abroad`), Codes nach `domain/vat_place`, Halt mit
  Satz, Aufgaben `money-register` · `money-export-proof` (`services/place`), Quittung mit Pflichtzeile «Für: … gemäss
  Offerte <Nr> vom <Datum>», AGB-Vorlage ab `2026-12-24` mit Ziff. 12.2 (ältere Rechtstexte: Admin-Aufgabe, die neue
  Vorlage zu übernehmen – `legal.outdated`) – `services/credits`, `reminders`, `place`, Migrationen 222 · 223 · 225,
  Oberfläche an den Geldpunkten der Linie – am Punkt mit dem nächsten Schritt der Stand · «Als Nächstes» mit genau einer Handlung, der
  Rest unter «Weitere»; ist zu viel bezahlt, stehen «Rückzahlung erfassen» und «Überzahlung behalten» nebeneinander · je Punkt seine Papiere und Zahlungen · Positionen · Summen · Bedingungen
  (`order/order-money.tsx`), `docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`

## E5b-1 – Währung und Kurs

- verkauft wird in CHF oder EUR – vorbelegt aus dem Land der Rechnungsanschrift (`money.sale_currency`), änderbar bis
  zum ersten Papier (`PUT …/money/currency`, `money.currency_change_problem`);
- jedes Geldereignis in EUR friert seinen Kurs ein (`rate` · `rate_source` · `rate_date`: Monatsmittel der ESTV aus
  `fx_rates` – nur der Admin trägt ein, im Teil «Kurse» am Betreiber, `GET · POST /erp/rates`; eine Zahlung mit dem
  Betrag der Bank in CHF, Pflicht bei Überweisung; die Gutschrift mit dem Kurs ihrer Rechnung, die den Rest nimmt mit
  dem Rest in Franken – `credits.francs`), jede Geldzeile ihre Franken (`net_chf` · `tax_chf`, kaufmännisch über
  `money.to_chf`), das Papier «Kurs … CHF/EUR | ESTV-Monatsmittel MM.JJJJ» und «MWST 8.1 % in CHF …»;
- fehlt der Kurs, hält das Papier mit Satz und der Admin hat die Aufgabe `money-rate:<Währung>:<Monat>`;
- Bankdatei mit `InstdAmt`, Karte online nur mit dem Kurs des Monats, offene Posten je Währung – `services/fx`,
  Migration 227, Invarianten I29 · I33

## E5b-2 – Zoll, Proforma, Ausfuhrnachweis

- Ware mit Code `export` trägt Zolltarifnummer, Ursprung und – bei Preis 0 – den Zollwert je Einheit
  (`voucher_lines.hs_code` · `origin` · `customs_value`, `money.customs_problem`; Halt nur an Schlussrechnung und
  Proforma, am Feld `lines.{i}.…`), jedes Papier mit Export verlangt Lieferbedingung und Ort
  (`vat_place.incoterm_problem`);
- **die Proforma** ist eine Rechnung über 0 mit Export: Papier «Proforma-Rechnung» mit «Wert für Zollzwecke», ohne
  Zahlteil und MWST-Summen, Geldzeile `export` 0.00/0.00, Knopf «Proforma stellen»;
- die Aufgabe `money-export-proof` kommt auch nach ihr, die KI liest Nummer und Datum der Veranlagungsverfügung
  (Anforderung `money.export_proof:<Auftrag>`), Invariante I28;
- dazu der Betrag der Bank in CHF höchstens 10 % neben dem Monatskurs (`money.bank_rate_problem` in
  `payments.chf_problem`, Feld `chf`) und bar mit CHF die Kursquelle «Kasse» – Migration 228

## E6-1 – Lieferantenrechnung

- Geld geht hinaus – der Ausgabe-Beleg (`direction = out`) am Auftrag je Lieferant oder an der eigenen Gesellschaft je
  Lieferant und **Kostenart** (`domain/cost_kinds`, 16 Arten, «Sozialversicherungen» nie mit MWST und auf 223 statt in den Aufwand, generiert als
  `vocab.COST_KINDS`);
- eine Lieferantenrechnung entsteht nur aus einem Dokument der Art «Lieferantenrechnung» (die KI liest Nummer, Datum,
  Fälligkeit, Betrag, MWST je Satz in `facts`, `reading.BILL_FIELDS`; **der Code rechnet nach**
  (`domain/bill_reading`, je Satz und gegen das Total, 0.05): geht genau eine Lesart auf, gilt sie, sonst bleibt das
  Feld leer mit «Bitte prüfen»; Lieferant (MWST-Nummer, dann IBAN früherer Rechnungen, dann exakter Name – nur wenn es
  genau einer ist, `services/bill_supplier`) und die Kostenart seiner letzten Rechnung sind vorbelegt, die Vorschau
  steht beim Öffnen da, sobald Lieferant und Kostenart erkannt sind; gebucht wird nie von selbst). **Das gelesene Konto** steht
  am Buchungsblatt; ist es ein anderes als auf allen gebuchten Rechnungen dieses Lieferanten, steht dort rot «Anderes Konto als
  bisher …», beim ersten Konto ein ruhiger Satz, bei einem bekannten (auch QR-IBAN, auch mehrere) nichts
  (`bill_supplier.account_note`; keine Sperre, gebucht ist es bekannt; den QR-Code liest das ERP nicht). Steuer je Satz **wie gedruckt** (Hinweis über 0.05,
  `money.bill_rows`), Codes `money.PURCHASE_CODES` (Lieferant im Ausland nur «Ohne MWST»), Positionen Ware · Kosten,
  eine Gutschrift des Lieferanten mit Minus und Grund, Nummer je Gesellschaft und Lieferant einmal (409 `duplicate`),
  Journal, Periode, Kurs;
- **vor dem 1.1.2027 (`vat_return.LIABLE_FROM`, Beginn der MWST-Pflicht) nie mit Steuer**: abgewiesen am Feld `lines.<i>.tax_code` mit dem
  Weg («Ohne MWST» und der ganze Betrag; was abziehbar ist, im ersten Quartal in Ziffer 410), ebenso die Einfuhr (`day`; sie wird keine
  Aufgabe) und die Spesenquittung (`vat`);
- **Hinweise ohne Sperre**: das Datum liegt über sechs Monate zurück · dieselbe Nummer in anderer Schreibweise ist schon gebucht;
- ein Kassenbon oder eine Quittung für einen Kauf von uns ist auch eine «Lieferantenrechnung» (`reading._prompt`);
- das Dokument danach eingefroren im Feld `money.bill`;
- Aufgaben `money-bill:<Dokument>` (ab Dokumenten vom 1.1.2027) und `money-pay:<Geldereignis>`;
- Zahlung von Hand, Ausbuchung (Skonto), Gegenbuchung über `services/payments` – nie online, nie vor der Rechnung;
- Teil «Ausgaben» an Auftrag und Gesellschaft, «Offene Lieferantenrechnungen» – `services/expenses`,
  `routers/expenses`, Migration 229, Invarianten I34 · I35

## E6-2 – Einfuhr, Bezugsteuer, Einstand

- **die Einfuhr** ist ein eigenes Geldereignis `import` aus dem Dokument «Veranlagungsverfügung Einfuhr» (Feld
  `money.import`, Teil `money:import-<Journalnr>`, danach eingefroren) am Beleg dessen, der sie belastet (Spediteur
  oder BAZG) – EINE Zeile `import`, Netto 0, Steuer = Einfuhrsteuer, immer CHF (`money.import_rows` ↔ `assert_import`,
  am Beleg in fremder Währung `expenses.import_problem` am Feld `party`; `POST …/money/imports` an Auftrag und
  Gesellschaft, an der Gesellschaft mit Kostenart; die KI liest Nummer, Datum und Einfuhrsteuer,
  `reading.IMPORT_FIELDS`);
- **die Bezugsteuer** (`acquisition`, Leistung aus dem Ausland) wird nie gespeichert – Steuer 0 an der Zeile,
  gedruckte Steuer abgewiesen, abgeleitet `money.acquisition_tax` und gezeigt «Bezugsteuer 8.1 % CHF 178.20, gleich
  hoch als Vorsteuer»;
- Zahlung und Ausbuchung verteilen je Code über `money.held_tax` (ohne Steuer · ganz Steuer · aus dem Brutto);
- Lieferant im Ausland: Ware nur `none`, sonst `acquisition` oder `none` (`money.purchase_choices`);
- **Bezugskosten** (`landed`, nur am Auftrag) und **der Einstand je Ware** – Netto in Franken (Kurs ihrer Rechnung) +
  Anteil der Bezugskosten aller Lieferanten des Auftrags nach Wert, Rest an die grösste, bei Gleichstand an die erste
  (`money.landed`, gelesen `expenses.landed_of`, abgeleitet, nie gespeichert; die Einfuhrsteuer nie darin);
- jede Position kennt ihre Rechnung (`voucher_lines.money_event_id`, Migration 230);
- Invarianten I36 · I37

## E6-3 – Belastungen aus der Bankdatei

- die Lieferantenrechnung trägt ihre **Zahlungsreferenz** (`money_events.pay_reference`, QR-Referenz oder `RF…`,
  kompakt; die KI liest sie im Feld «Zahlungsreferenz», der Code prüft die Prüfziffer – EINE Stelle
  `domain/pay_reference`, Migration 231);
- die Bankdatei liest auch **Belastungen** (`camt.debits`, `DBIT`) und zeigt sie als eigene Gruppe «Belastungen»:
  zugeordnet **nur über die Referenz** (`expenses.bills_by_reference`: genau eine Lieferantenrechnung der
  Gesellschaft, nie über Betrag oder Name), sonst «ohne Zuordnung» mit Satz – erklärt wird die Zeile nach dem Übernehmen unter «Bank»;
- gebucht über `payments.record` am Ausgabe-Beleg **an genau die Rechnung der Referenz** (`money_events.pays_id`; eine
  Zahlung von Hand bleibt der Reihe nach angerechnet), Invariante I38

## E15 – Wiederholung: Lieferabo und Miete

- **ein Auftrag wiederholt sich** (Takt, erster Termin, bis; `order_loops` append-only, je Termin genau ein Auftrag,
  die Zusage des ersten trägt die Kette);
- **mit und ohne Rechnung derselbe Weg**: auch eigene Arbeit (Reinigung, Inventur) mit einer Vorlage «Keine Rechnung»,
  ohne Position; nur eine Vorlage ohne Schritte, Stücke und Rechnung nicht (`domain/loop.empty`), und eine Miete braucht eine Rechnung;
- **jeder Termin ist geschuldet**: ein offener Auftrag hält den nächsten nicht auf. Abgesagt wird mit Grund: «Auslassen»,
  solange es den Auftrag noch nicht gibt, sonst «Auftrag stornieren». Den ersten stornieren beendet die ganze Wiederholung –
  das Formular sagt es;
- der nächste entsteht im Takt so früh, wie die letzten Läufe wirklich dauerten plus eine Woche
  (`domain/loop.RESERVE`), nie ein gepflegtes Feld; ohne Erfahrung 30 Tage vorher (`EARLY`), nie vor dem Termin davor;
- fehlt Ware, wartet er, und am Artikel steht früh genug «bestellen» oder «produzieren» mit «Bestellt» und Menge –
  daraus lernt das ERP die Lieferzeit. Offen ist bestellt minus eingegangen; was an einem Tag vom Lieferanten kam, geht an die
  Bestellung, die es genau voll macht, sonst an die älteste (ein Rest, der nie kommt, verdirbt keine spätere Lieferzeit), gelernt wird erst vom letzten Teil; «Kommt nicht mehr» (mit Grund, im Verlauf des Artikels) nimmt den
  Rest einer Bestellung heraus, auch einen Vertipper (`leadtime.delivery`, `supply.drop`);
- **mit einer Position «Vermietung» ist der Auftrag der Mietvertrag**: je Zeitraum ein Auftrag ohne Schritte nur mit
  der Rechnung, das Gerät heisst «vermietet» (abgeleitet, ohne Gewährleistung), Ende nur am Ende eines Zeitraums;
- Aufgaben `article-supply` · `loop-missed` · `loop-stop` (ab der 2., Miete ab der 3. Mahnung) · `loop-return`;
- jede Rechnung gibt ein Mensch frei – `services/loops` · `leadtime` · `supply`, Migration 241

## Direktkauf auf der Website (Produkte, Stufe 2)
Aus, bis der Admin am Betreiber «Direkt bestellen» einschaltet. Regeln und Entscheide: `docs/konzept/produkte.md`.

- **Was direkt kaufbar ist, ist abgeleitet** (`services/shop.offer` · `part_problem`): Schalter ein und nicht pausiert, Preis, Bild, Gewicht und
  Masse am Artikel, nicht sicherheitsrelevant, in Stück, **mindestens zwei Stücke frei**, höchstens acht je Bestellung, erst ab der Steuerpflicht
  (`vat_return.LIABLE_FROM`). Alles andere bleibt «Anfragen». Paket, Sperrgut oder nur Abholen folgt aus Gewicht und Massen (`domain/parcel`).
- **Zuerst das Geld, dann der Auftrag**: «Bestellen» schreibt nur einen Bestellzettel (`web_orders`, Migration 294) und öffnet das Zahlfeld. Meldet
  der Zahlungsdienst das Geld (`checkout.session.completed` mit `metadata.web_order`), entstehen in **einem** Schritt Person, Auftrag nach der
  Vorlage «Verkauf ab Lager», Positionen, gegriffene Stücke, Zahlung und Quittung (`web_orders.paid` · `fulfil`). Genau einmal; was nicht gelingt,
  wird nicht quittiert und vom Takt (`shop`) nachgeholt. **Bezahlt heisst immer: es gibt einen Auftrag** – fehlt das Stück, mit einer roten Aufgabe.
- **Der Preis auf dem Zettel gilt.** Auf dem Beleg steht er netto; die Rundung trägt die Position «Versand». Bei «Abholen» kann die Summe um wenige
  Rappen abweichen, immer innerhalb der Toleranz von 5 Rappen (`money.TOLERANCE`).
- **Der Leistungsempfänger** ist, was der Kunde tippte (`web_orders.typed`), nicht die Adresse an der Person: eine fremde E-Mail ändert nie eine Person.
- **«Versendet» ist ein Knopf** (`services/shipping.ship`): Stücke abschliessen, Lieferschein, Schlussrechnung (nur mit `money.issue`, sonst bleibt sie
  als Aufgabe) und die Mail an den Kunden. Er steht an jedem bezahlten Auftrag, dessen Vorlage keine Schritte hat; ein Schritt dazu kommt zuerst (R86). Bei Abholung zuerst «Bereit zum Abholen»:
  nie mit einem gesperrten Stück oder einer gesperrten Fassung (T5, T10, `finish.barred`). Wird danach gesperrt oder etwas wieder offen, gilt es nicht
  mehr und ist wieder eine Aufgabe (`told_ready`). Ist ein Teil schon einzeln hinaus, schliesst man auch den Rest einzeln ab.
- **«Ihre Bestellung»** (`/bestellung?t=…`): Stand, Papiere der eigenen Mails, Sendungsnummer, Storno bis zum Versand (`web_orders.cancel`). Das Stück
  ist sofort frei; das Geld gibt ein Mensch zurück (Aufgabe «Zu viel bezahlt klären»).
- **Die Position kennt ihren Artikel** (`voucher_lines.article_object_id`, Migration 293): ein Stück eines anderen Artikels lässt sich ihr nicht zuordnen
  (`finish.other_article`; der Nachfolger zählt als derselbe). Arbeit hat keinen.
- **Eine Kartenerstattung, die später scheitert** (`refund.failed` · `refund.updated`), hebt die gebuchte Rückzahlung mit einer Gegenbuchung auf.

## MWST der Schweiz

- **MWST CH** (Steuercodes `domain/money.CODES` mit den Sätzen aus `money.RATES`, mit Gültigkeit, R63): 8.1 % ·
  2.6 % · 3.8 % · 0 % Export «Steuerfreie Ausfuhr (Art. 23 Abs. 2 MWSTG)» (Ware ins Ausland, Ausfuhrnachweis
  im Feld `money.export_proof`, sonst 8.1 % im Hundert – keine Umbuchung) · 0 % `abroad` «Ort der Lieferung im
  Ausland» (Ziff. 221: Arbeit oder Montage mit Einbau beim Kunden im Ausland; an Unternehmer DE/AT dazu
  «Steuerschuldnerschaft des Leistungsempfängers» und UID) · 0 % Reverse Charge (Dienstleistung an eine Firma
  im Ausland) · 0 % nicht im Inland steuerbar (Dienstleistung an eine Privatperson im Ausland) · `damages`
  ohne MWST und ohne Vermerk (nur die Annullierungsentschädigung) – je mit Pflichtsatz auf dem Papier; in EUR dazu die
  Steuer in CHF (E5b-1). **Der
  Code folgt dem Ort der Leistung** (E5 Runde 2 G): EINE reine Funktion `domain/vat_place.decide` aus der Art
  der Position (Ware · Arbeit an einem Gegenstand mit Ort «bei INEXXIO» · «beim Kunden» – gefragt nur mit
  Auslandsbezug; Dienstleistung nur noch in alten Positionen),
  Lieferadresse, Sitz, Firma/privat, UID, Lieferbedingung (Incoterm) und «Montieren wir dort?» (`vouchers.assembly`, ohne
  Vorgabe, bei Ware ins Ausland): nur geliefert | dort nur aufgestellt → `export`; erst beim Kunden zusammengebaut → in DE/AT ein
  Halt; fest verbunden → `abroad` – Pflicht nur mit Arbeit beim Kunden (Migration 248); Inland = CH, LI, Büsingen
  78266; gewählt wird nur bei mehr
  als einem Code. Was in DE/AT eine Registrierung verlangte (privat mit Lieferung im Ausland, DDP), hält an
  (Satz am Feld, Aufgabe `money-register`, Admin); Unternehmer in AT ohne UID ebenso. Die Entscheidungstabelle
  steht als Fälle im MWST-Soll; dazu «Ohne MWST», «Bezugsteuer» (`acquisition`, Steuer 0, abgeleitet) und
  «Einfuhrsteuer» (`import`, nur mit der Veranlagungsverfügung) nur im Einkauf.

## Herkunft

Die Schritte gibt es seit E10a, den Artikel seit E8 neu, das Stück seit E9. Der alte Kern ist mit E1 (Code) und E2
(Tabellen, Migration 216) entfernt. Der alte Stand: `docs/history/2026-12-neubau-e1-process-core.md` und
`…-system-logic.md`; was darin entschieden war: `docs/attic.md` («Der alte Kern»).
