# PROCESS_CORE — die Prozesslogik

> **Im Neubau.** Verbindlich ist ab jetzt das Zielbild
> **`docs/konzept/neubau/zielbild-fassung-9.md`** (eingefroren 18.12.2026, Änderungen nur über einen
> Entscheid des Inhabers). Gebaut wird in Etappen nach **`docs/konzept/neubau/bauplan.md`**.
> Diese Datei sagt nur, was davon heute gebaut ist.
>
> Der alte Kern (Artikel, Auftrag, Instanz und Einzelinstanz, fünf Module, Abweichungsauftrag,
> Wiederholung, Beleg) ist mit Etappe E1 entfernt. Seine Prozesslogik steht wörtlich in
> `docs/history/2026-12-neubau-e1-process-core.md`; was darin entschieden war, in `docs/attic.md`.

## Was vom Zielbild gebaut ist

| Etappe | Stand |
|---|---|
| E0 · Vorarbeiten | gebaut – nur Gerüst, keine fachliche Änderung: Start robust (`to_regclass`), Registries für Aufgaben, Pflichtfelder und Anforderungen, Wörterbuch `domain/words` mit Wächter (R83), Fähigkeiten als Wortschatz, MWST-Soll `backend/tests/money_cases/` |
| E1 · Alter Kern weg | gebaut – Code des alten Kerns entfernt |
| E2 · Rechnung stellen | gebaut – Tabellen des alten Kerns entfernt (Migration 216); **Vorlage** mit Fassungen (Start «ohne Stück», Schluss «Rechnung am Schluss» oder keine, Schritte noch nicht), **Auftrag** (Anlegen = Freigeben, Fassung fest), **Beleg** mit Positionen am Auftrag, **Rechnung** (Nummer = Objektnummer des Papiers, Geldereignis mit lückenloser Journalnummer, QR, per Mail aus der Eingabe), **Perioden** («abgeschlossen bis»), Tore T1, T7 (Teil), T13 |
| E3 · Geld kommt herein | Kern gebaut (Backend): **Zahlung** (von Hand, Weg bar · Überweisung · Karte; online nur der Zahlungsdienst), **Rest ausbuchen** und **Überzahlung behalten** je Satz, **Gegenbuchung** genau einmal, **Quittung** einer Vorauszahlung (R65), Zahler ≠ Partei (R67), Saldo mit Zustand und fällig, **offene Posten**, Aufgabe «fällig» – Migration 218; **Bankdatei** (camt.054/053: Vorschau, Übernehmen, Dokument «Bankauszug») und **Karte online** (Stripe Checkout auf `/dokument`, gebucht nur durch den Webhook). Oberfläche am Abschnitt «Geld» |
| E4 · Offerte, Zusage, Anzahlung, Schluss | gebaut – Soll `docs/konzept/neubau/e4-offerte-schluss.md`: **Offerte** (Papier, gültig bis, Fingerabdruck aus Positionen, Eigentum, Frist, Anschrift und Codes; eine neue löst die alte ab), **Zusage** per Link auf `/dokument` (Name) oder von Hand, genau einmal je Beleg, friert Positionen und Eigentum ein; **die Verrechnung** in der Vorlage als EINE Frage (keine Rechnung · Rechnung am Schluss · Offerte → Schlussrechnung · Offerte → Anzahlung x % → Schlussrechnung; Migration 224) mit Tor **T2** (Schloss am Auftrag); **Anzahlungs- und Teilrechnung** (kumulativ je Satz verteilt), **Schlussrechnung** zieht sie je Satz ab (R61, I22); **Eigentumswahl** Pflicht bei Ware (R15); Quittungen der Reihe nach angerechnet; fällig = älteste offene Rechnung – Migration 219; die Offerte trägt ihre Anzahlung (Fingerabdruck) und lässt sich ablehnen (Link oder von Hand, genau einmal, `offer_rejections`, Migration 224); Aufgabe «Schlussrechnung stellen» |
| E5a · Korrigieren und mahnen | gebaut (Backend und Oberfläche) – Soll `docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`: **Gutschrift** zu einer Rechnung (ganz · je Position · Betrag je Satz, höchstens der Rest, Satz der Rechnung, R60), **Rückzahlung** (von Hand; Karte nur über den Webhook `charge.refunded`), **Storno** als feste Handlung (Gutschriften über alles Offene + optionale Rechnung «Stornogebühr»), **Mahnung** Stufe 1–3 ohne Gebühr und Zins, Aufgaben «mahnen», «Betreibung prüfen», «zurückzahlen», **Lieferstopp** nur als Hinweis (R75) – Migration 222; Runde 2: Rechtsgrund der Stornogebühr (Entgelt · Schadenersatz), «Gutschrift zur Quittung», Papierkopf und «Rechnung» als Wort jeder Rechnung – Migration 223 |
| E5 Runde 2 G · Ort der Leistung | gebaut (Backend und Oberfläche) – Soll `docs/konzept/neubau/mwst-ort-und-codes.md`, `e5-runde2-entscheide.md` §G/§H: Positionsart Ware · Arbeit an einem Gegenstand (mit Ort) · Dienstleistung, Codes `abroad` und `damages`, Entscheidungstabelle `domain/vat_place`, Lieferbedingung und Montage, Halt «Registrierung DE/AT nötig», Ausfuhrnachweis, Quittung «Für: …», AGB Ziff. 12.2 – Migration 225 |
| E5b · Ausland | offen (Währung, Kurs, Proforma) – Ware ins Ausland geht seit Runde 2 G (Code `export`) |
| E6 – E15 | offen |

Es gibt heute **keinen Artikel, kein Stück und keine Schritte**. Die Regeln und Tore mit ihrem
Stand: `SYSTEM_LOGIC.md`.

## Was E2 gebaut hat – wo es steht

| Teil | Code |
|---|---|
| Vorlage und Fassung | `models/process.py` (Template, Version), `domain/template.py` (Inhalt: `clean`, `gaps`, T1 `release_problem` ↔ `assert_release`), `services/templates.py`, `services/versions.py` (`release` unter `locks.VERSION`, Recht `version.release` = Fähigkeit «Konstruieren» oder Admin), `routers/templates.py` |
| Auftrag | `models/process.Order` (Fassung fest per Trigger `trg_orders_version_fixed`, R24), `services/orders.py`, `routers/orders.py` |
| Nummer mit Fassung | `services/objects.version_nr` – «Nr-n», EIN Format (R4), wo eine Fassung von aussen genannt wird (Auftrag, Auswahl im neuen Auftrag, Papier); an der Vorlage selbst nur «Fassung n» (`VersionOut.n`, Inhaber 19.12.2026) |
| Tore | `domain/gates.py` (`gate` · `check` · `require` · `off`; Code `gate_<Tor>`); T1 in `domain/template`, T7 und T13 in `domain/money` |
| Geld (rein) | `domain/money.py`: Steuercodes mit Gültigkeit je Jahr (R63), Rundung je Satz auf der Summe (`tax_on`, auch für `domain/voucher`), Preis-0-Gründe (R68), T7, T13 |
| Beleg und Positionen | `models/money.py` (Voucher, VoucherLine), `services/money.py` (die einzige Schreibstelle für Positionen), `routers/money.py` |
| Rechnung | `services/invoices.py`: Vorschau ohne Nummer; Leistungsdatum = Rechnungsdatum, ausser am Auftrag («Rechnung stellen», die EINE Stelle) anders gewählt – die Mail zeigt es nur als Text; auf dem Papier die Frist nur als «Zahlbar bis»; Freigeben in einer Transaktion – Objektnummer ziehen → Papier → `documents.file(object_id=…)` → `money_events` + `money_lines` (die einzige Schreibstelle, R59); Papier nie ablösbar, nie löschbar (`documents.FROZEN`, R60); Mail «Freigeben und senden» über `MessageIn.invoice` (`sending.INVOICE`), die Vorschau der Mail zieht keine Nummer (`sending.PREVIEW`) |
| Journal und Perioden | `services/journal.py` (max+1 unter `locks.JOURNAL`, lückenlos je Gesellschaft, R5), `services/periods.py` (nur vorwärts, höchstens bis Ende des laufenden Monats, Buchungsperiode = Monat des Belegdatums oder der nächste offene, R66) |
| Invarianten | `tests/invariants.py`: I16 (Lohn), I17 Journal lückenlos, I18 Rechnungspapier ↔ Geldereignis 1:1; E3: I19 Saldo = Σ Geldzeilen, I20 Referenz einmal, I21 Gegenbuchung einmal; E4: I22 Σ Steuer aller Rechnungen = Steuer der Gesamtleistung je Satz |

## Was E3 gebaut hat – wo es steht

Soll: `docs/konzept/neubau/e3-geld-herein.md`.

| Teil | Code |
|---|---|
| Saldo und Verteilen (rein) | `domain/money.py`: `balance` (EINE Funktion: offen, Zustand `open` · `partial` · `settled` · `overpaid`, Toleranz 0.05; Vorzeichen `SIGN`, eine Gegenbuchung zählt wie ihr Original), `overdue`, `allocate` (Betrag brutto anteilig je Steuercode, Rest an den grössten, Steuer aus dem Brutto `tax_in`), `settle_kind`, `reason_problem`, Wege `METHODS` |
| Geldereignisse von E3 | `services/payments.py` – **die eine Stelle** für Zahlung (`record`, auch für Bankdatei und Zahlungsdienst), Ausgleich (`write_off`, `keep_overpayment`: der Rest je Satz) und Gegenbuchung (`reverse`, je Original einmal, eine Online-Zahlung nie von Hand); Journal, Periode, T13 wie die Rechnung; Referenz eindeutig je Gesellschaft (`reference_problem` ↔ `assert_reference`, Index `uq_money_events_reference`); Recht `money.payment` (Fähigkeit «Büro» oder Admin) |
| Quittung (R65) | `payments._receipt`: Zahlung vor jeder Rechnung → Papier «Quittung» (Feld `money.receipt`, eingefroren über `documents.FROZEN`), Steuerpunkt = Valuta, verteilt nach den Positionen (ohne Positionen abgewiesen); eine Rückzahlung vor jeder Rechnung gibt je Quittung (neueste zuerst) ein Papier «Gutschrift zur Quittung <Nr> vom <Datum>» mit Netto und Steuer je Satz (`payments.refund` · `receipt_left`, Feld `money.credit`, `credits_id` → die Zahlung, I32); danach oder nach einer Doppelzahlung keines; die Rechnung danach zeigt «Bereits erhalten» und «Noch zu bezahlen» (`invoices._received`, `a4.Doc.received` · `rest`), der Zahlteil trägt den Rest |
| Lesen | `payments.balance_of` (vor der Rechnung gilt das Total der Positionen als Forderung) · `due_of` · `view` (im Abschnitt «Geld»: Saldo, Zustand, fällig, Ereignisse, `may_*`) · `open_items` (EINE Abfrage, die ältesten fälligen zuerst, Seiten zu 30) · `voucher_by_invoice_number` (Nummer, `RF…`, QR-Referenz) |
| Aufgabe | «fällig» `money-due:<Beleg>` – seit E5a die Aufgabe «mahnen» in `reminders._tasks` (Quelle in `tasks.SOURCES`): eine Rechnung kann die nächste Mahnstufe bekommen → am Auftrag, Abschnitt «Geld», «Büro» |
| Bankdatei | `domain/camt.py` (rein: nur Gutschriften `CRDT`, gebucht, nicht storniert; je `TxDtls` eine Zeile; Betrag, Valuta sonst Buchungsdatum, `RF…`/QRR, Zahler; Referenz der Bank `TxDtls/Refs/AcctSvcrRef`, sonst `Ntry/AcctSvcrRef`-Stelle, sonst `NtryRef`-Stelle; ≤ 5 MB, kein DOCTYPE/ENTITY, auf lokale Namen – jede Fassung von camt.054/053) · `services/bank_file.py` (`preview` schreibt nichts: `matched` · `known` · `unmatched` mit Satz – Fremdwährung, keine Referenz, Rechnung unbekannt, andere Gesellschaft, Valuta in der Zukunft, schon beglichen (auch durch eine Gutschrift davor in derselben Datei); `book` bucht jede zugeordnete über `payments.record` – Weg `bank`, Referenz der Bank, Quelle `BANK_FILE` – und legt die Datei als Dokument «Bankauszug» (Quelle `bank`, mit Schloss: wer einliest; der Admin) an die Gesellschaft; dieselbe Datei zweimal bucht nichts) |
| Karte online | `services/stripe_pay.py`: `pay_problem` ↔ `assert_pay` (ein Rechnungspapier, Zahlungsdienst bereit, offen > 0.05; `offer` = `pay` je Dokument auf der Seite des Links), `checkout` (Stripe Checkout über den offenen Betrag, eine Zeile «Rechnung <Nr>», Metadaten Gesellschaft · Beleg · Rechnung, zurück auf `/dokument?t=…`, Ereignis `money.checkout`), `handle_webhook` (Signatur; `checkout.session.completed` + `paid` → `payments.record` ohne Person, Weg `online`, Referenz = `payment_intent`, heute; schon gebucht: `known`; passt nicht zusammen: Meldung `error`, nichts gebucht; neu gebucht → genau eine Zahlungsbestätigung `_thank` über `outbox.deliver`, nur mit Postfach und E-Mail der Partei) |
| Routen | `routers/money.py`: `POST /erp/orders/{nr}/money/payments` · `/writeoff` · `/keep`, `POST /erp/money/events/{id}/reverse`, `GET /erp/companies/{nr}/open-items?after=`, `POST /erp/companies/{nr}/bank-file/preview` · `/bank-file` (multipart `file`); `routers/public_documents.py`: `POST /public/document/{token}/{nr}/pay`; `routers/payments.py`: `POST /payments/webhook` |

## Was E4 gebaut hat – wo es steht

Soll: `docs/konzept/neubau/e4-offerte-schluss.md`.

| Teil | Code |
|---|---|
| Rein | `domain/template.py` (`billing` none · at_end · offer · deposit, daraus `money_before`, `deposit_percent`, Lücke T1) · `domain/money.py` (Tor T2 `work_problem` ↔ `assert_work`, Stufe des Belegs, `ownership_problem` ↔ `assert_ownership`, `part_problem`, `allocate_part` kumulativ, `final_rows` ganz − frühere je Satz, `credit_receipts`, Fingerabdruck) |
| Offerte und Zusage | `services/offers.py` (Vorschau/Freigabe ohne Geldereignis, Ablösen über `documents.replace`, Zusage per Link und von Hand – EINE Regel, Ereignis `money.accepted`; Ablehnung per Link und von Hand `reject_problem` ↔ `assert_reject`, Ereignis `money.rejected`; Aufgaben «Offerte nachfassen» und «Schlussrechnung stellen», `order_lock` = Satz von T2); Tabellen `offers` (mit Anzahlung) · `acceptances` · `offer_rejections` (append-only, eine Zusage je Beleg, eine Ablehnung je Offerte) |
| Rechnungen | `services/invoices.py`: `_issue` für alle Arten unter `money.lock` (dieselbe Sperre wie das Journal, auch für Positionen und Eigentum); Papierteil `money:<art>-<Nr>` |
| Routen | `routers/money.py`: `PUT …/money/ownership`, `POST …/money/offer/preview` · `/offer`, `POST …/money/accept`, `POST …/money/{deposit|partial}/preview` · `/{deposit|partial}`; `routers/public_documents.py`: `POST /public/document/{token}/{nr}/accept` (10 je Link und Stunde) |

## Was E5a gebaut hat – wo es steht

Soll: `docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md` (Abschnitt «Im Bau entschieden (E5a)»).

| Teil | Code |
|---|---|
| Rein | `domain/money.py`: Arten `fee` · `credit` · `refund` (Vorzeichen in `SIGN`, Rückzahlung gegenbuchbar), Stufe `cancelled`; Gutschrift `credit_left` (Rest je Code, Netto und Steuer je für sich) · `credit_whole` · `credit_problem` ↔ `credit_rows` (erreicht das Netto den Rest, ist die Steuer genau der Rest) · `LineLeft` · `line_credit_problem` ↔ `line_credit`; Überzahlung `keepable` · `keep_problem` (aus einer Gutschrift nie behaltbar, Z3) · `refund_problem`; Mahnung `next_reminder` · `pay_until` (Tag + 10) · `remind_problem` ↔ `assert_remind` · `open_per_invoice` (der Reihe nach, älteste zuerst); `delivery_hint` |
| Gutschrift und Storno | `services/credits.py`: `bills` (jede Rechnung mit Rest), `credit_problem` ↔ `assert_credit` (Recht `money.payment`), `preview` · `release` (unter `money.lock`, Papier «Gutschrift» im Feld `money.credit`, Geldereignis `credit` mit `credits_id` → Rechnung und Grund, Zeilen `credit_lines` je Position), Storno `cancel_problem` ↔ `assert_cancel` · `cancel_preview` · `cancel` (Gutschriften, Rechnung «Stornogebühr» als Geldereignis `fee` mit Rechtsgrund `fee_kind` – Entgelt mit Steuercode oder Schadenersatz `damages` ohne MWST, MWSTG 18 Abs. 2 Bst. i; `money.fee_problem` ↔ `assert_fee`, Felder `fee.kind` · `fee.tax_code` –, Zeile `cancellations`, Ereignis `money.cancel`), `view` (je Rechnung `credit_left` · `lines_left` · `may_credit`/`credit_why`; `may_cancel`/`cancel_why`); nach dem Storno weist jede Änderung am Beleg ab (409 `cancelled`, `money.cancelled_problem`) |
| Rückzahlung | `services/payments.py`: `refund_problem` ↔ `assert_refund` (nur Überzahlung, nie `online` von Hand), `refund`, Aufgabe `money-refund:<Beleg>`; `services/stripe_pay.py`: `charge.refunded` · `charge.refund.updated` → je erfolgreicher Erstattung genau eine Rückzahlung `online` (Referenz `re_…`; `booked` · `known` · `pending` · `unknown`; eine ausgelöste, die scheitert: `money.refund_failed`, `failed`). **Runde 2 E2**: `stripe_pay.card_refund` (Route `POST …/money/card-refunds`, Recht `money.payment`) ruft die Refund API mit Idempotency-Key je Dialog und schreibt nur `money.refund_requested`; Obergrenze `payments.card_refund_problem` ↔ `assert_card_refund` (`card_refundable` = min(`online_left`, `refundable`) − ausgelöste, `requested_refunds`), Anzeige `EventOut.card_pending` |
| Mahnung | `services/reminders.py`: offen je Rechnung (`states`, EINE Abfrage je Beleg), `preview` · `release` (Papier im Feld `money.reminder`, Teil `money:reminder-<Nr>-<n>`, eingefroren; Zeile `reminders`, Ereignis `money.reminder`), `out` (je Rechnung `open` · `due` · `overdue` · `reminders` · `reminder` mit `lead` · `may_remind`/`remind_why`), `hint` (Lieferstopp), Aufgaben `money-due:<Beleg>` («mahnen», ab dem Tag der nächsten Stufe) und `money-collect:<Nr>` (bis ein Dokument im Feld `money.collection` liegt) |
| Senden | `MessageIn.invoice` mit `paper` `credit` · `cancel` · `reminder` (`invoices.paper_for_mail` → `credits` · `reminders`); ein Storno schickt alle Papiere in einer Mail, Betreff = das erste |
| Tabellen | Migration 222: `money_events.credits_id`, `credit_lines` · `cancellations` · `reminders` (append-only, im Log) |
| Routen | `routers/money.py`: `POST …/money/credit/preview` · `/credit`, `…/cancel/preview` · `/cancel`, `…/refunds`, `…/reminder/preview` · `/reminder` |
| Oberfläche | `frontend/src/components/erp/order/order-correct.tsx`: je Rechnung in den Geldereignissen ihr Stand (Etikett überfällig · offen · beglichen · gutgeschrieben, fällig, offen, gutgeschrieben, gestellte Mahnungen) und leise «Gutschrift» (nur bei `may_credit`; Segment `CREDIT_MODES`, je Position Menge oder Betrag, je Satz brutto, Grund mit `credit_reasons`) und die nächste Mahnstufe (`reminder.word`, gesperrt mit `remind_why`; `reminder.lead` geht als Text in die Mail); am Auftrag das Etikett «storniert», der Lieferstopp als Hinweis und unten leise «Auftrag stornieren» (Grund, «Mit Stornogebühr» mit Text, Betrag, Rechtsgrund «Entgelt (mit MWST)» · «Schadenersatz (ohne MWST)» als Knöpfe ohne Vorbelegung, Steuercode nur beim Entgelt; Vorschau aller Papiere); «Rückzahlung erfassen» in `order-payments` (vorbelegt `refund_amount` · `refund_payee`, Satz `refund_note`). Jedes Papier per Mail (`lib/mail-draft`, `paper` `credit` · `cancel` · `reminder`), mit Vorschau ohne Nummer oder ohne Mail |
| Invarianten | `tests/invariants.py`: I23 Gutschrift ≤ Rechnung (je Code und je Position), I24 Gutschrift ↔ Papier 1:1 zur Rechnung desselben Belegs, I25 = I19 mit Gutschrift, Rückzahlung und Gebühr, I26 storniert = ganz gutgeschrieben bzw. ausgebucht, I27 Mahnstufen der Reihe nach (Stufe 1 nicht vor dem Tag nach «Zahlbar bis»), I30 Gutschriften + Ausbuchungen ≤ gestellt je Code, I31 Rückzahlungen ≤ Zahlungen |

## Was E5 Runde 2 G gebaut hat – Ort der Leistung

Soll: `docs/konzept/neubau/mwst-ort-und-codes.md`, Entscheide §G/§H in `e5-runde2-entscheide.md`; die
Entscheidungstabelle als Fälle in `backend/tests/money_cases/mwst_soll.json` (`ort_der_leistung`).

| Teil | Code |
|---|---|
| Rein | `domain/vat_place.py`: Arten `KINDS` (`goods` · `work` · `service`), Ort der Arbeit `WORK_PLACES` («bei INEXXIO» · «beim Kunden»), Montage `ASSEMBLY` (Pflichtwahl ohne Vorgabe); `decide` (je Position die wählbaren Codes, der Halt mit Feld, ob er eine Registrierung DE/AT verlangte), `order_halt`, `notes` (Vermerk «Steuerschuldnerschaft des Leistungsempfängers»), `hints` (Ausfuhrnachweis, EXW, 48 Stunden, Unternehmer DE); Inland = CH, LI, Büsingen 78266; `work_place_problem` · `assembly_problem`. `domain/money.py`: Codes `abroad` (0 %, Ziff. 221) und `damages` (ohne MWST, ohne Vermerk), `choices` → `vat_place.decide`, `line_problem` mit `work_place`, `FEE_KINDS` Vergütung · Annullierungsentschädigung, `fee_problem` mit `no_clause` |
| Anwenden | `services/money.py`: `place_of` (Lieferadresse, PLZ, Sitz, Firma, UID, Incoterm, Montage), `allowed`, `place_problem`, `_recode` (jede Position folgt dem Ort, wenn er sich ändert), `set_abroad` (`PUT …/money/abroad`), `abroad_view`; `services/invoices.py`: jedes Papier hält am Halt an (`_common_problem`), Vermerke `place_notes`, Lieferbedingung in den Angaben |
| Aufgaben und Feld | `services/place.py`: `money-register:<Beleg>` (nur Admin – Entscheid über eine Steuerpflicht im Ausland), Feld «Ausfuhrnachweis» `money.export_proof` am Auftrag und Aufgabe `money-export-proof:<Auftrag>` (Büro, ohne Altersfilter, bis das Dokument da ist); keine Umbuchung auf 8.1 % |
| Quittung | `payments.receipt_for`: Pflichtzeile «Für: <Titel bzw. erste Position> gemäss Offerte <Nr> vom <Datum>», die Offerte im roten Faden; 0 % ohne Steuerzeile, mit Pflichtsatz |
| Storno | `credits.fee_codes` (die Codes der Positionen), `credits.damages_problem` – die Annullierungsentschädigung nur, wenn die AGB der angenommenen Offerte die Klausel tragen (`legal.clause_problem`, `legal.CLAUSE`); AGB-Vorlage `assets/legal/agb/2027-01-01.md` mit Ziff. 12.1–12.3; ältere Rechtstexte → Admin-Aufgabe `legal:<Gesellschaft>:agb:<gültig ab>` (`legal.outdated`) |
| Tabellen | Migration 225: Art `work`, `voucher_lines.work_place` (Pflicht genau bei `work`), `vouchers.incoterm` · `incoterm_place` · `assembly` |
| Oberfläche | `order/order-lines.tsx` (Art und Ort der Arbeit, Steuer nur bei mehr als einer Wahl), `order/order-place.tsx` (Lieferbedingung, Montage, Halt, Hinweise, «Ausfuhrnachweis ablegen»), `order/order-correct.tsx` (Rechtsgrund aus `vocab.FEE_KINDS`, Codes aus `fee_codes`, `damages_why`) |

**Grenzen in E2:** nur Hauswährung CHF (Ware ins Ausland geht seit E5 Runde 2 G); eine Rechnung je
Auftrag und Partei (Einzelrechnung); Storno und Gutschrift seit E5a; keine Schritte, keine
Stücke (E4).

## Lesen vor Arbeit am Kern

1. `docs/konzept/neubau/zielbild-fassung-9.md` – Glossar, Datenmodell, Regeln R1–R84, Tore T1–T13.
2. `docs/konzept/neubau/bauplan.md` – Etappen, Abnahme, Definition of Done (§8).
3. `docs/konzept/neubau/bestandsaufnahme-code.md` – was im Code war, Weg der Datenbank, Befunde.
