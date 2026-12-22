# E5b «Ausland» und E6 «Ausgaben» – Bau-Soll (Neubau, Zielbild Fassung 9)

> **Status:** verbindliches Bau-Soll vom 20.12.2026 (Nacht). Der Inhaber gab keinen Input mehr; jede offene Frage hat
> das Expertenteam (UX/UI, Treuhand MWST/Rechnungswesen CH, Zoll/Export, Architektur, Red Team) **selbst entschieden**
> – nach den drei Grundsätzen des Inhabers zusammen: **1. funktioniert, extrem robust · 2. so einfach wie möglich ·
> 3. so günstig wie möglich, so teuer wie nötig**. Jede Entscheidung steht mit Grund da (§1), das Red Team hat jede
> geprüft («RT:»). Was rechtlich unsicher ist, trägt **«Treuhänder abnicken»** (Liste §9). Was der Inhaber morgen
> bewerten soll: §8.
>
> Grundlagen: `e5-korrigieren-mahnen-ausland.md` (A1–A7, W1–W8 – hier bereinigt; wo sich beide widersprechen, gilt
> **diese** Datei), `mwst-ort-und-codes.md` (§5–§7, Steuercodes), `e5-runde2-entscheide.md` (§F Kurs, §H),
> `r1-korrekturen-entscheide.md`, Bauplan E5/E6/§10, Zielbild 3.1 · 4.6 · 6.1–6.3 · 6.8 · 6.9, SYSTEM_LOGIC R58,
> R60, R63, R64, R72.

---

## 0 · Was es heute im Code gibt (gelesen, nicht vermutet)

| Befund | Stelle |
|---|---|
| R58 steht schon als DB-Check: `(order_id IS NULL) <> (cost_kind IS NULL)` – Beleg am Auftrag **oder** an der Gesellschaft mit Kostenart. Es gibt aber **keinen einzigen** Beleg mit `direction = 'out'`, keine Kostenart-Liste, keinen Dienst dafür. | `backend/app/models/money.py:38`, `:56` |
| `money_events.kind` erlaubt schon `supplier_invoice`, `import`, `payroll`, `payment_file`, `expenses`; `supplier_number` ist da; `rate`, `rate_source`, `rate_date` mit Check «CHF oder Kurs» sind da – **keine Stelle schreibt einen Kurs** (`_book` und `_issue` setzen ihn nie). | `models/money.py:105–111`, `:154–159`; `services/payments.py:311` `_book`; `services/invoices.py:466` `_issue` |
| Fremdwährung ist gesperrt: `LATER_E5` und `currency_problem` («kommt mit E5»); der Beleg nimmt die Währung der **Gesellschaft**, nicht der Anschrift. | `domain/money.py:120`, `:257`; `services/money.py:58–71`; `services/invoices.py:169` |
| Steuercodes des Verkaufs `CODES` ohne «ohne MWST» (`none` steht nur in der Bibliothek `voucher.VAT_RATES`, mit `purchase_vat_choices` für Lieferanten – heute ungenutzt). Keine Codes für Einfuhr und Bezugsteuer. | `domain/money.py:146`; `domain/voucher.py:731`, `:773–784` |
| **Lücke Proforma ↔ Ausfuhrnachweis:** eine Proforma (Rechnung über 0) hat **keine Geldzeile** – `money.split` überspringt Netto 0, `Draft.rows` ist dann leer – und die Aufgabe «Ausfuhrnachweis» findet Aufträge nur über eine Geldzeile mit Code `export` und `net > …`. **Eine Proforma ins Ausland bekommt nie die Aufgabe** (stille Lücke wie Befund 3). | `domain/money.py:211–221`; `services/invoices.py:97–100`; `services/place.py:39–55` |
| Proforma-Papier: das Wort «Proforma-Rechnung» kommt schon (`paper_word`), ein Zahlteil fehlt richtig (`_payslip` bei Brutto ≤ 0) – **«Wert für Zollzwecke», Zolltarifnummer, Ursprung fehlen**; `voucher.PROFORMA_TOTAL` ist nur ein Wort. `domain/hs.py` (Zolltarifnummer prüfen und formen) ist da, ungenutzt. | `domain/money.py:249`; `services/invoices.py:358–363`; `domain/voucher.py:397–399`; `domain/hs.py` |
| Bankdatei liest **nur Gutschriften** (`CRDT`) und weist jede Fremdwährung ab. | `domain/camt.py:4`, `:133`; `services/bank_file.py:55` |
| QR-Zahlteil kann CHF und EUR. | `services/qrbill.py:20` |
| Lesen mit KI: die Felder «Rechnungsnummer · Rechnungsdatum · MWST-Nummer · Gesamtbetrag · Fälligkeit · Nummer der Veranlagungsverfügung» sind als Schlüssel schon da (`FIELD_KEYS`), je mit Leser (`reading.clean`); angemeldet ist nur die Zeiterfassung und die Spesenquittung. | `services/requirements.py:42–64`, `:115–132`; `services/reading.py:140–166` |
| Wächter R59: Geldereignisse schreiben nur `invoices` und `payments`, Positionen nur `services/money`. | `tests/test_geld.py:422–428` |
| Wächter R77: keine Spalte `account|konto|ledger` an Beleg und Geld. | `tests/test_geld.py:432–441` |
| Offene Posten lesen nur Einnahmen (`v.direction = 'in'`). | `services/payments.py:1074`, `:1120` |
| **Eine Bestellung oder Zusage an einen Lieferanten gibt es nicht** (kein Beleg `out`, kein Einkaufsauftrag, kein Artikel, kein Stück). | ganzer Code; Zielbild: Einkauf über Start «vom Lieferanten» (E9) |
| Nächste freie Migration: **227** (letzte `226_arbeit_ohne_ort.py`). Nächste freie Invariante: **I33** (I28 und I29 sind im E5-Soll vergeben, aber nicht gebaut). | `backend/alembic/versions/`; `backend/tests/invariants.py` |

---

## 1 · Die Entscheide (mit Grund, Abwägung und Prüfung durch das Red Team)

| # | Entscheid | Grund | Abwägung / RT |
|---|---|---|---|
| D1 | **Kurs von Hand je Monat und Währung**, Quelle «ESTV-Monatsmittel», eine Tabelle `fx_rates` ohne Gesellschaft (der ESTV-Kurs ist für alle gleich), Aufgabe ab dem 25. des Vormonats. Gilt für Verkauf **und** Vorsteuer. | Inhaber §F; 12 Einträge im Jahr je Währung; keine Abhängigkeit von einer Schnittstelle. | RT: «Ein vergessener Kurs blockiert eine Rechnung.» → ja, gewollt (Halt mit Satz + Aufgabe, nie still falsch). |
| D2 | **Jede Geldzeile trägt Netto und Steuer in CHF** (`money_lines.net_chf`, `tax_chf`), **auch bei CHF** (dann gleich); die Migration füllt die bestehenden. Gerundet EINMAL: `round(Betrag × Kurs; 0.01)` je Zeile. | Inhaber §F «Netto in CHF je Satz speichern»; die Buchhaltung (B1) liest eine Spalte statt zwei Fälle; die Rundung ist eingefroren. | **Zielkonflikt** mit «Ableitung statt Spalte»: die CHF-Zahl ist aus Betrag × Kurs ableitbar. Gewählt: speichern (Entscheid des Inhabers, Buchungsbeleg unveränderlich), **mit Invariante I33** «CHF = round(Betrag × Kurs)» – so ist die Kopie nie still falsch. |
| D3 | **Verkauf nur in CHF und EUR** (Segment), vorbelegt aus dem Land der **Rechnungsanschrift** (`countries.CURRENCY`; alles ausser EUR → CHF), änderbar bis zum ersten Papier. **Einkauf in jeder Währung** aus `domain/currency` (USD für Onshape). | QR kann nur CHF/EUR (`qrbill.py:20`); einkaufen muss man, was der Lieferant stellt. | RT: «USD-Kurs fehlt am Tag der Onshape-Rechnung.» → derselbe Halt und dieselbe Aufgabe wie EUR, je Währung, die an einem offenen Beleg vorkommt. |
| D4 | **Zahlung in Fremdwährung:** Betrag in der Währung des Belegs; bei Überweisung **Pflicht** «gutgeschrieben bzw. belastet in CHF» → Kurs der Zahlung = CHF ÷ Betrag, Quelle «Bank»; bar und Karte am Terminal: CHF Pflicht, wenn bekannt, sonst Monatskurs; **online (Stripe)**: Monatskurs der Valuta. Die CHF-Zeilen einer Zahlung mit Bank-CHF summieren genau auf den CHF-Betrag (Rest an die grösste Zeile). Kursdifferenz rechnet das ERP nicht. | Inhaber W7: es gibt nur das CHF-Konto, die Bank nennt immer den CHF-Betrag – er ist die Tatsache. | RT: «Stripe-Webhook in einem Monat ohne Kurs?» → Karte in Fremdwährung wird **nur angeboten**, wenn der Kurs des laufenden Monats da ist (`stripe_pay.pay_problem`); kommt der Webhook trotzdem ohne Kurs (Monatswechsel), bucht er mit dem jüngsten früheren Monatskurs, Quelle nennt diesen Monat, und meldet `report.warn` – Geld geht nie verloren. |
| D5 | **Gutschrift trägt den Kurs ihrer Rechnung** (G9), Mahnung kein Kurs (kein Geldereignis), Quittung den Kurs ihrer Zahlung. | mwst-ort §6 («automatisch erlaubt»), hebt in CHF genau auf. | – |
| D6 | **Proforma = Rechnung über 0** (wie heute) **plus eine Geldzeile `export` mit 0.00/0.00**, damit Code und Aufgabe «Ausfuhrnachweis» sie sehen; auf dem Papier je Position Zolltarifnummer, Ursprung, Zollwert je Einheit, unten «Wert für Zollzwecke». | Schliesst die Lücke aus §0 mit einer Zeile, ohne zweiten Weg. | RT: «Eine Zeile mit 0 verfälscht I22/I19?» → nein, Σ 0; I28 prüft gerade sie. Treuhänder abnicken (TH4). |
| D7 | **Zolltarifnummer, Ursprung (ISO-2) und Zollwert je Ware mit Code `export`** sind Pflicht auf Rechnung und Proforma – **Ursprung ohne Vorbelegung** (Knopf «CH» zuerst angeboten); Zollwert je Einheit nur bei Preis 0. **Lieferbedingung mit Ort Pflicht**, sobald eine Position `export` trägt. | Spediteur und Passar brauchen sie; ein falsch vorbelegtes «CH» bei zugekaufter Ware ist eine falsche Ursprungsangabe. | **Zielkonflikt** einfach (CH vorbelegt) ↔ robust (Pflichtwahl). Gewählt: robust (wie die Eigentumswahl). |
| D8 | **Geschenk > CHF 500 nicht in E5b – mit E9.** | Die Bemessung ist der Einstand ohne MWST (mwst-ort §7); den gibt es erst am Stück (E9). Ohne ihn wäre der Wert eine Schätzung von Hand – eine Aufgabe ohne verlässliche Zahl ist Lärm. | RT: «Fällt bis dahin ein Geschenk über 500 durch?» → ja, möglich; Treuhänder prüft Geschenke im Jahresabschluss. Backlog. |
| D9 | **Ausgabe-Beleg = derselbe Beleg (`vouchers`) mit `direction = 'out'`**, Partei = die **Firma** des Lieferanten (bzw. eine Person, wenn ein Privater stellt), am Auftrag **oder** an der eigenen Gesellschaft mit Kostenart. Je Ort und Lieferant **ein** Beleg (an der Gesellschaft: je Lieferant **und** Kostenart); jede Lieferantenrechnung ist ein Geldereignis darin. | R58 steht als Check schon da; kein zweites Modell; Saldo, Zahlung, Ausbuchung, Gegenbuchung, Journal, Perioden wirken unverändert. | RT: «Partei Firma widerspricht ‹es bestellt immer eine Person›?» → die Regel gilt für Kunden. Der Gläubiger einer Rechnung ist die juristische Person, deren MWST-Nr. auf dem Blatt steht. |
| D10 | **Kostenarten als feste Liste im Code** (`domain/cost_kinds.py`, generiert nach `lib/vocab.ts`), **stabiler Schlüssel + Wort**, ein Eintrag kann `retired` werden (nicht mehr wählbar, alte Belege bleiben gültig). **Keine Kontonummer im Code** (R77) – die Zuordnung zum KMU-Kontenrahmen steht nur hier (§4.3) als Vorschlag für die Kontierungstabelle (B2). | Der Treuhänder ändert Wörter, fügt Schlüssel hinzu, legt alte still – **ohne Datenumbau** (gespeichert ist nur der Schlüssel). Eine Tabelle mit Admin-Maske kostet Migration, Maske, Log, Rechte – für eine Liste, die sich ein- bis zweimal im Jahr ändert. | **Abwägung** günstig (Code) ↔ selbständig (Tabelle): eine Änderung braucht einen Deploy (Minuten). Gewählt: Code. Kippt, sobald der Treuhänder selbst pflegen will → dann Tabelle mit denselben Schlüsseln (kein Umbau der Belege). |
| D11 | **Vorsteuer = die Steuer, wie sie auf der Rechnung steht** (je Satz eingegeben, vorbelegt `tax_on`). Weicht sie um mehr als 0.05 von Netto × Satz ab: **Hinweis** am Feld, kein Halt. | MWSTG 28: abziehbar ist die in Rechnung gestellte Steuer; das ERP rechnet sie nicht neu (nie still korrigieren). | RT: «Eine falsch gelesene Zahl der KI wird Vorsteuer.» → Hinweis sichtbar vor dem Buchen, der Mensch bucht (R70); Treuhänder sieht alles im Journal. |
| D12 | **Einfuhrsteuer = eigenes Geldereignis `import`**: Dokument = die **Veranlagungsverfügung** (Pflicht, im Namen von INEXXIO), Partei = wer sie uns belastet (Spediteur oder BAZG), **eine Zeile Code `import`, Netto 0.00, Steuer = Betrag der Verfügung**; offen ist genau die Steuer. Zoll und Fracht sind **Bezugskosten-Positionen** einer Lieferantenrechnung. | Zielbild 6.8 kennt «Einfuhr» als Art; die Vorsteuer verlangt die Verfügung als Beleg; Netto 0 hält «offen = Netto + Steuer» für jede Zeile ohne Sonderfall. | **Abwägung:** die Bemessungsgrundlage steht nicht in einer Spalte, nur auf der Verfügung (Dokument). Für Ziffer 400/405 genügt die Steuer. Treuhänder abnicken. |
| D13 | **Bezugsteuer (Onshape USD):** Position Code `acquisition`, Satz = Normalsatz am Leistungsdatum, **Steuer 0.00 gespeichert** (der Lieferant stellt keine); die Bezugsteuer = round(Netto CHF × Satz) ist **abgeleitet** (Ziffer 383) und gleich hoch als Vorsteuer (Ziffer 405). | Offen = Netto + Steuer bleibt ohne Sonderfall richtig; eine Zahl, die man nicht schuldet, steht nicht als Schuld da. | RT: «Gemischte Verwendung → nicht voll abziehbar?» → INEXXIO ist voll steuerpflichtig, keine ausgenommenen Umsätze bekannt. Treuhänder abnicken. |
| D14 | **Einstand je Ware-Position in CHF ist abgeleitet**, nie gespeichert: Netto CHF der Position + Anteil der **Bezugskosten** (Positionen der Art «Bezugskosten» aller Ausgabe-Belege **desselben Auftrags**) nach Wert, Rappen-Rest an die grösste Position. Einfuhrsteuer zählt nie (Vorsteuer). | R72 «aus der Belegzeile (inkl. Bezugskosten)»; Gewicht gibt es nicht (kein Artikel); eine späte Frachtrechnung ändert den Einstand, solange E9 ihn nicht am Eingang festhält. | RT: «Wert statt Gewicht ist ungenau bei schwerer, billiger Ware.» → ja; ein Schlüssel nach Gewicht kommt erst mit Artikel (E8). |
| D15 | **Abweichung von einer Zusage: nicht in E6 – mit E9.** | Es gibt keine Bestellung, also keine Zusage, von der abgewichen werden kann (§0). Eine Bestellung als Dokument mit Betrag nur für diesen Vergleich wäre ein halber Einkauf. | Bauplan E6 Abnahme 4 wandert nach E9 (Start «vom Lieferanten» mit Bestellung). `reading.check` (±5 %) bleibt bereit. |
| D16 | **Bezahlen:** offen/bezahlt aus demselben Saldo; Zahlung von Hand (`payments.record`, Beleg `out`), **Belastungen aus der Bankdatei** über die Zahlungsreferenz der Lieferantenrechnung (QRR/SCOR, von der KI gelesen, `pay_reference`), sonst «ohne Zuordnung». **pain.001 für Lieferanten nicht jetzt – mit E7** (Zahlungsdatei zu zweit, T11). | Bezahlt wird heute im E-Banking (QR scannen); die Bank hat ihre eigene Freigabe. Eine Zahlungsdatei ohne T11 wäre Geld hinaus ohne zweite Person (R69). | RT: «Doppelt bezahlt?» → die Aufgabe «bezahlen» verschwindet mit der Zahlung; die Bankdatei bucht dieselbe Bankreferenz nie zweimal (Index `uq_money_events_reference`). |
| D17 | **Eine Lieferantenrechnung entsteht immer aus einem abgelegten Dokument** (Art «Lieferantenrechnung»): Dokument zuerst (Scan, Datei, Mail-Anhang – die KI liest Nummer, Datum, Fälligkeit, Betrag, MWST-Nr., je Satz Netto/Steuer, Referenz), dann «Lieferantenrechnung buchen» am Auftrag bzw. an der Gesellschaft. Aufgabe `money-bill:<Dokument>` bis gebucht – für Dokumente ab dem **1.1.2027**. | Ein Weg für Mensch, KI und Mail (`follow`): Vorschlag «Dokument ablegen» → «Lieferantenrechnung buchen» mit `{"$handgriff": n}`; der Beleg hat immer seinen Buchungsbeleg (R71). Stichtag: das Journal beginnt 2027 (Bauplan §2), Rechnungen 2026 bucht der Treuhänder. | RT: «Wer die Art falsch wählt (‹Rechnung›), bekommt keine Aufgabe.» → richtig; die KI schlägt «Lieferantenrechnung» vor, das Wort steht im Wörterbuch. Bewusst nur ein Wort, kein Raten. |
| D18 | **Lieferanten-Gutschrift = Lieferantenrechnung mit Minus** (Grund Pflicht). Keine eigene Art. | Ein Weg; die Vorsteuer mindert sich von selbst. | – |
| D19 | **Skonto beim Lieferanten = Ausbuchung** am Ausgabe-Beleg (bestehend `write_off`, je Satz, Grund «Skonto») – mindert die Vorsteuer (MWSTG 41). | Kein neuer Code. | – |
| D20 | **Keine neuen Tore.** Die Halte von E5b/E6 sind Sätze der Dienste (`x_problem` ↔ `assert_x`) mit Feld. | Zielbild 5.3 hat 13 Tore; ein Halt ist kein Tor. | – |
| D21 | **Recht:** Lieferantenrechnung, Einfuhr, Zahlung, Ausbuchung = `money.payment` (Büro · Admin); Kurse = neue Regel `money.rate` (Admin). | Wie E3/E5a. | Zu zweit (R69) erst mit E7. |

---

## 2 · E5b – Währung und Kurs (W1–W8, bereinigt)

### 2.1 Regeln

| Nr | Regel | Funktionen |
|---|---|---|
| W1 | Neuer Beleg: Währung aus dem Land der Rechnungsanschrift (`countries.CURRENCY`), nur `CHF` · `EUR`, sonst `CHF`. Die Währung der Gesellschaft entscheidet nicht mehr. | `services/money.voucher_of` (create), `money.sale_currency(country)` |
| W2 | Änderbar bis zum ersten Papier (Offerte, Rechnung, Quittung); Preise bleiben Zahlen, der Satz sagt es. | `money.currency_problem(code)` ↔ `assert_currency` (CHF·EUR, ersetzt «kommt mit E5»); `beleg.currency_change_problem(db, voucher)` ↔ `assert_currency_change`; `PUT …/money/currency` |
| W3 | Kurs je Währung und Monat (erster Tag), **die jüngste Zeile gilt** (append-only, Berichtigung = neue Zeile), Satz ≤ 6 Nachkommastellen, > 0, Monat höchstens der nächste. | `services/fx.py`: `entry_problem` ↔ `assert_entry`, `enter`, `rate_of(db, currency, day)` |
| W3a | Fehlt der Kurs des Monats, hält **jedes Geldereignis in Fremdwährung**: «Kurs EUR März 2027 fehlt – der Admin trägt ihn ein (ESTV-Monatsmittel).» | `fx.rate_problem(db, currency, day)` ↔ `fx.assert_rate`; gelesen in `invoices._common_problem`, `credits`, `payments.record`, `expenses.bill_problem` |
| W4 | Eingefroren mit dem Geldereignis: `rate`, `rate_source` («ESTV-Monatsmittel» · «Bank» · «Karte»), `rate_date` (Monatserster bzw. Valuta). Gutschrift: Kurs der Rechnung. Bei CHF alles leer. | `invoices._issue`, `payments._book`, `expenses._book` – EINE Hilfe `fx.freeze(...)` |
| W5 | Je Geldzeile `net_chf`, `tax_chf` = `money.to_chf(Betrag, Kurs)` (kaufmännisch auf 0.01, EINE Stelle). Bank-Kurs: die Zeilen summieren genau auf den CHF-Betrag (`money.spread_chf`, Rest an die grösste). | `domain/money.to_chf`, `chf_rows`, `spread_chf`, `bank_rate(chf, amount)` |
| W6 | Zahlung in Fremdwährung wie D4. Ausnahme (22.12.2026, MWSTV 45): eine Vorauszahlung mit Schweizer MWST rechnet zum Monatskurs der ESTV, ihre Gutschrift zum Kurs der Quittung (`money.official_rate`). | `payments.record(..., chf=…)`, `payments.chf_problem` ↔ `assert_chf` |
| W7 | QR in CHF oder EUR auf die eine IBAN (heute schon). | unverändert |
| W8 | Offene Posten zeigen die Währung je Zeile, Summen je Währung, nie gemischt. | `payments.open_items` |
| W9 | Bankdatei: eine Gutschrift auf dem CHF-Konto für eine EUR-Rechnung nimmt den EUR-Betrag aus `AmtDtls/InstdAmt` (Ccy EUR) und den CHF-Betrag aus `Amt`; fehlt `InstdAmt`, bleibt sie «ohne Zuordnung» mit Satz. | `camt.Credit.instructed`, `bank_file._unmatched_why` |
| W10 | Karte online in Fremdwährung nur mit Kurs des laufenden Monats (sonst `pay` fehlt, Satz). | `stripe_pay.pay_problem` |

### 2.2 Datenmodell – **Migration 227** `227_waehrung_kurs.py`

- `fx_rates` (append-only, `log.APPEND_ONLY`; `log.OBJECT["fx_rates"] = None` – ein Kurs ist kein Ding, das Log hält
  wer): `id`, `currency` (String 3, Check `<> 'CHF'`), `month` (Date, Check Tag = 1), `rate` (Numeric 14,6, Check > 0),
  `source` (String 40, Vorgabe «ESTV-Monatsmittel»), `created_by`, `created_at`, `updated_at`; Index
  `(currency, month, id)`.
- `money_lines.net_chf`, `tax_chf` (Numeric 14,2): Migration füllt `= net`, `= tax` für jedes Ereignis in CHF und bricht
  ab, wenn es ein Ereignis in anderer Währung gibt (es gibt keines); danach `NOT NULL`.
- `money_events`: Check `ck_money_events_rate` bleibt; neu Check `rate_source IN ('ESTV-Monatsmittel','Bank','Karte')`
  oder leer.
- Kein Feld an `vouchers` (Währung ist da).

### 2.3 Papiere

Bei Fremdwährung unter den Summen (Rechnung jeder Art, Gutschrift, Quittung): «Kurs 0.94000 CHF/EUR | ESTV-Monatsmittel
03.2027» und je Satz mit Steuer > 0 «MWST 8.1 % in CHF 76.14» (aus `tax_chf`, nie neu gerechnet). Bei Bank-Kurs
(Quittung): «Kurs der Gutschrift 0.931400 CHF/EUR (Bank, 12.03.2027)». Mahnung: Betrag in EUR, keine Kurszeile.
Trenner `a4.SEP`.

### 2.4 Aufgaben

| Schlüssel | Wann | Ort | Wer | Datum | weg, wenn |
|---|---|---|---|---|---|
| `money-rate:<Währung>:<JJJJ-MM>` | (a) ab dem 25. des Vormonats für den nächsten Monat, sobald es **irgendeinen** Beleg in dieser Währung gibt, der nicht beglichen bzw. storniert ist; (b) sofort für einen vergangenen Monat, den ein Papier braucht | Betreiber-Gesellschaft, Teil `geld` | Admin (`rule="admin"`) | 25. des Vormonats bzw. heute | Kurs eingetragen |

EINE Abfrage, kein Altersfilter.

### 2.5 Oberfläche (Design System, `docs/design-system/README.md`)

- Auftrag, Abschnitt «Geld», über den Positionen: **Segment «CHF · EUR»** (≤ 3 Werte, R82), nur bis zum ersten Papier;
  danach Text «EUR» am Betrag. Satz bei Wechsel: «Die Preise bleiben Zahlen – sie werden nicht umgerechnet.»
- Stand: bei Fremdwährung leise Zeile «Kurs 0.94000 CHF/EUR | März 2027» (Hover: Quelle).
- «Zahlung erfassen» in EUR: zweites Betragsfeld «Gutgeschrieben in CHF» (Pflicht bei Überweisung), Währung im Feld,
  rechtsbündig (r1 Punkt 6).
- Betreiber-Gesellschaft, Abschnitt «Geld», Teil **«Kurse»** (nur Admin): je Währung die letzten 12 Monate als
  `LedgerRow`, «Kurs eintragen» (Monat · Währung · Kurs), Hover «ESTV-Monatsmittelkurs, publiziert um den 25.».
  Kein `<select>`: Währung als Etiketten-Reihe der Währungen, die an Belegen vorkommen.
- Offene Posten: Spalte Währung, Summen je Währung.

### 2.6 Invarianten

- **I29 Kurs:** jedes Geldereignis ≠ CHF hat `rate`, `rate_source`, `rate_date`; Quelle «ESTV-Monatsmittel» → der Kurs ist
  der jüngste aus `fx_rates` für Währung und Monat, der **vor** der Freigabe eingetragen war; jede Gutschrift trägt Kurs
  und Datum ihrer Rechnung. *Gegenprobe:* Gutschrift mit Monatskurs ihres eigenen Tages → rot.
- **I33 CHF je Zeile** (neu): CHF-Ereignis → `net_chf = net`, `tax_chf = tax`; sonst `= round(× rate)` bzw. bei «Bank»
  Σ `net_chf + tax_chf` = der CHF-Betrag aus dem Ereignis (Abweichung je Zeile ≤ 0.01 × Zeilen). *Gegenprobe:* Rundung
  `ROUND_HALF_EVEN` → rot im Fall `kurs_rundung`.

### 2.7 MWST-Soll – neue Fälle (`mwst_soll.md` + `.json`, Abschnitt «Währung und Kurs (E5b)»; alte bleiben)

| Fall | Eingabe | Erwartet |
|---|---|---|
| `kurs_export_eur` | Ware DE, EUR, 3 × 299.95, Kurs März 0.94000 | Export 0 %: 899.85 EUR / 0.00; CHF 845.86 / 0.00; Pflichtsatz Ausfuhr; Aufgabe Ausfuhrnachweis |
| `kurs_eur_mit_mwst` | Ware CH, Beleg EUR gewählt, 1 × 1000.00 (8.1), Kurs 0.94000 | 1000.00 / 81.00 EUR; CHF 940.00 / **76.14**; Papier «MWST 8.1 % in CHF 76.14» |
| `kurs_rundung` | Steuer 12.35 EUR, Kurs 0.93456 | CHF-Steuer 11.54 (11.541816, kaufmännisch) |
| `kurs_gutschrift_rechnung` | Rechnung März (0.94000), Gutschrift April (Kurs April 0.93000) über 500.00 netto (8.1) | 500.00 / 40.50 EUR; CHF **470.00 / 38.07** (Kurs der Rechnung) |
| `kurs_zahlung_bank` | Rechnung 899.85 EUR; Zahlung 899.85 EUR, gutgeschrieben CHF 838.12 | Saldo 0.00 EUR / beglichen; Kurs der Zahlung 0.931400, Quelle «Bank»; Σ CHF der Zeilen 838.12; keine Kursdifferenz |
| `kurs_fehlt` | Rechnung EUR mit Datum 3.5.2027, kein Kurs Mai | **Halt** «Kurs EUR Mai 2027 fehlt …», Aufgabe `money-rate:EUR:2027-05` |
| `kurs_anzahlung_schluss` | CH-Kunde in EUR, 10'000.00 netto (8.1); Anzahlung 30 % im Januar (0.95000), Schluss im März (0.94000) | Anzahlung 3'000.00/243.00 EUR = CHF 2'850.00/230.85; Schluss 7'000.00/567.00 EUR = CHF 6'580.00/532.98; Σ CHF-Steuer **763.83** (≠ 810.00 × 0.94 = 761.40 – jede Rechnung zu ihrem Kurs; bestätigt TH7, MWSTV 45) |
| `kurs_karte_online` | Rechnung 500.00 EUR, Karte online, Kurs März 0.94000 | Zahlung 500.00 EUR, Kurs 0.94000 «ESTV-Monatsmittel»; ohne Kurs des Monats kein «Mit Karte bezahlen» |

### 2.8 Wächter (je mit Gegenprobe)

- `test_kurs.py::test_no_foreign_paper_without_rate` – Gegenprobe: `fx.assert_rate` übersprungen → Ereignis ohne Kurs
  scheitert am DB-Check (rot, nicht still).
- `…::test_credit_takes_the_rate_of_its_invoice` – Gegenprobe: Monatskurs → I29 rot.
- `…::test_currency_fixed_after_first_paper` – Gegenprobe: Prüfung entfernt → Wechsel nach Offerte geht → rot.
- `…::test_rate_task_never_disappears_silently` – Aufgabe bleibt, bis der Kurs da ist, auch nach 60 Tagen.
- `test_geld.py::test_r59…` unverändert grün.

---

## 3 · E5b – Zoll, Proforma, Ausfuhrnachweis (A2–A5, bereinigt)

### 3.1 Regeln

| Nr | Regel | Funktionen |
|---|---|---|
| A2 | Je Position Art Ware mit Code `export`: **Zolltarifnummer** (`domain/hs`, Pflicht), **Ursprung** ISO-2 (Pflicht, ohne Vorbelegung), **Zollwert je Einheit** (Pflicht nur bei Preis 0). Fehlt etwas → Halt beim Papier mit Feld `lines.{i}.hs_code` · `.origin` · `.customs_value`; die Position selbst darf so stehen (wie Preis 0 ohne Grund). | `domain/money.customs_problem(line)` ↔ `assert_customs` |
| A3 | Lieferbedingung mit Ort Pflicht, sobald eine Position `export` trägt; EXW behält den Hinweis «Ausfuhrverfügung anfordern». | `vat_place.incoterm_problem(place, codes)` ↔ `assert_incoterm`, gelesen in `invoices._common_problem` und Offerte |
| A4 | Proforma = Rechnung über 0 mit mindestens einer Position `export` (`paper_word`), derselbe Weg `_issue`, **Geldzeile `export` 0.00/0.00** (D6), kein Zahlteil, Summe «Wert für Zollzwecke» = Σ Menge × (Preis, bei 0 Zollwert). | `money.proforma_rows(split, codes)`, `money.customs_total(lines)`; `invoices.paper` |
| A5 | Ausfuhrnachweis je Auftrag (seit G): die Aufgabe `money-export-proof:<Auftrag>` steht **auch für eine Proforma** – `_PROOF_SQL` nimmt Rechnungen mit Zeile `export`, deren Netto über ihren Gutschriften liegt **oder 0 ist**. Beim Ablegen ins Feld liest die KI «Nummer der Veranlagungsverfügung» und «Datum» (Anforderung `money.export_proof`). | `services/place._PROOF_SQL`, `requirements.source(_export_proofs)` |
| A6 | DDP und Montage im Ausland: **erledigt** durch G (Halt mit `money-register`). A6 des E5-Soll (Bestätigung) entfällt. | – |
| A7 | Geschenk > 500: **E9** (D8). | – |

### 3.2 Datenmodell – **Migration 228** `228_zoll_proforma.py`

- `voucher_lines.hs_code` (String 10), `origin` (String 2, Check `^[A-Z]{2}$`), `customs_value` (Numeric 14,2, Check ≥ 0);
  Check `kind = 'goods' OR (hs_code IS NULL AND origin IS NULL AND customs_value IS NULL)`.
- Keine Datenänderung.

### 3.3 Papiere

- **Rechnung mit Ausfuhr:** je Ware-Position eine zweite, leise Zeile «Zolltarif 8426.19 | Ursprung CH»; Angaben:
  Lieferbedingung mit Ort.
- **Proforma-Rechnung:** Wort «Proforma-Rechnung», Faden «Auftrag | Offerte»; Angaben Lieferbedingung, Leistungsdatum,
  Grund je Position (Muster · Garantie · Kulanz · Geschenk); je Position Menge, Text, Zolltarif, Ursprung, Wert je
  Einheit, Wert; unten **«Wert für Zollzwecke CHF 300.00»** und der Satz «Ohne Berechnung – Wert nur für Zollzwecke.»;
  kein Zahlteil; Mail-Satz `voucher.PROFORMA.lead`.

### 3.4 Oberfläche

An einer Ware-Position mit Code `export` (`order-lines.tsx`) drei Felder in einer Zeile: «Zolltarifnummer» (Hover
`hs.RULE`), «Ursprung» (Etiketten CH · DE · AT · IT · FR · «andere …» → Suchblatt der Länder), «Zollwert je Einheit»
nur bei Preis 0. «Lieferbedingung» in `order-place.tsx` wird bei Export ein Pflichtfeld mit Satz. Der Knopf heisst bei
Brutto 0 «Proforma stellen». Fehlt etwas, sagt `may_issue` den Satz am Feld (R84).

### 3.5 Invarianten

- **I28 Ausfuhrnachweis verschwindet nie still** (je Auftrag, G): jeder Auftrag mit einer gestellten Rechnung oder
  Proforma mit Zeile `export`, nicht storniert, nicht ganz gutgeschrieben, ohne Dokument im Feld, hat seine Aufgabe.
  *Gegenprobe:* `_PROOF_SQL` ohne «oder 0» → die Proforma fehlt → rot.

### 3.6 MWST-Soll – neue Fälle

| Fall | Eingabe | Erwartet |
|---|---|---|
| `proforma_zollwert` | Ware DE, 2 × 0.00 Grund «Muster», Zolltarif 8431.10, Ursprung CH, Zollwert 150.00, DAP Konstanz | Total 0.00; Geldereignis mit **einer Zeile export 0.00/0.00**; «Wert für Zollzwecke» 300.00; kein Zahlteil; Aufgabe `money-export-proof` |
| `export_ohne_zolltarif` | Ware DE, 1 × 1000.00, ohne Zolltarifnummer | **Halt** `lines.0.hs_code` «Zolltarifnummer fehlt – 6 bis 8 Ziffern, z. B. 8306.29» |
| `export_ohne_ursprung` | wie oben mit Zolltarif, ohne Ursprung | **Halt** `lines.0.origin` |
| `export_ohne_lieferbedingung` | Ware DE, alles da, ohne Incoterm | **Halt** `incoterm` «Mit Ausfuhr braucht das Papier eine Lieferbedingung mit Ort» |
| `inland_ohne_zollangaben` | Ware CH, ohne Zolltarif | keine Frage, kein Halt |

### 3.7 Wächter

- `test_ort_der_leistung.py::test_proforma_gets_the_proof_task` (Gegenprobe: alte SQL → rot).
- `…::test_customs_halt_only_with_export` (Gegenprobe: Prüfung auf jede Ware → `inland_ohne_zollangaben` rot).

---

## 4 · E6 – Ausgaben (Lieferantenrechnung, Einfuhr, Bezugsteuer, Einstand)

### 4.1 Begriffe

| Wort | Bedeutung |
|---|---|
| **Ausgabe-Beleg** | `vouchers` mit `direction = 'out'`: ein Lieferant (Partei), am Auftrag **oder** an der Gesellschaft mit Kostenart. |
| **Lieferantenrechnung** | Geldereignis `supplier_invoice` mit Dokument (Art «Lieferantenrechnung»), ihrer Nummer (`supplier_number`), Datum, Fälligkeit, Positionen, Steuer je Satz wie gedruckt. Mit Minus: Gutschrift des Lieferanten. |
| **Einfuhr** | Geldereignis `import`: Dokument = Veranlagungsverfügung, eine Zeile `import` Netto 0, Steuer = Einfuhrsteuer. |
| **Bezugskosten** | Positionen der Art «Bezugskosten» (Fracht, Zoll, Transportversicherung) – sie gehen in den Einstand der Ware desselben Auftrags. |
| **Einstand** | je Ware-Position in CHF: Netto CHF + Anteil Bezugskosten; abgeleitet (D14). |
| **Kostenart** | Schlüssel aus `domain/cost_kinds` an einem Ausgabe-Beleg der Gesellschaft. |

### 4.2 Regeln

| Nr | Regel | Funktionen |
|---|---|---|
| L1 | **Genau ein Ort** (R58): Auftrag **oder** Gesellschaft + Kostenart (DB-Check besteht); **eine Einnahme nur am Auftrag** (neuer DB-Check). Je Auftrag und Lieferant ein Ausgabe-Beleg (Index besteht), je Gesellschaft, Lieferant und Kostenart einer (neuer Index). | `expenses.voucher_out(db, place, party, cost_kind)`; DB `ck_vouchers_one_place`, `ck_vouchers_in_order`, `uq_vouchers_company_party_kind` |
| L2 | Kostenart aus der Liste, nicht `retired`. | `cost_kinds.cost_kind_problem(key)` ↔ `assert_cost_kind` |
| L3 | Partei = eine Firma (fremd) oder eine Person; mit MWST-Nr. auf dem Blatt die Firma über `sites.resolve` (UID). | `expenses.party_problem` ↔ `assert_party` |
| L4 | Dokument Pflicht: ein freigegebenes Dokument, nicht gelöscht, noch in keinem Geldereignis (`document_id` eindeutig besteht). Danach steht es im Feld `money.bill` am Ort (Teil `money:bill-<Journalnr>`) und ist eingefroren (`documents.FROZEN`: nie ablösen, nie löschen – R71). | `expenses.document_problem` ↔ `assert_document` |
| L5 | Die Nummer des Lieferanten einmal je Gesellschaft und Lieferant. | `expenses.duplicate_problem` ↔ `assert_not_duplicate`; Index `uq_money_events_supplier_number` |
| L6 | Steuercodes der Ausgabe (`money.PURCHASE_CODES`): Lieferant Inland → `normal` · `reduced` · `lodging` · `none`; Lieferant Ausland → Ware `none` (Einfuhr getrennt), Dienstleistung `acquisition` oder `none`, Bezugskosten zuerst `none` (Einfuhrfracht befreit, MWSTG 23 II 5, 45a). Die Einfuhr nur `import`. | `money.purchase_choices(supplier_country, kind)`, `purchase_code_problem` ↔ `assert_purchase_code` (aus `voucher.purchase_vat_choices`, erweitert) |
| L7 | Positionen: Art **Ware** (Einstand) · **Kosten** (Fremdleistung, Material ohne Lager, alles an der Gesellschaft) · **Bezugskosten** (nur am Auftrag); Menge, Einheit (`money.UNITS`), Preis netto je Einheit in der Währung des Belegs, Code. An der Gesellschaft nur «Kosten». | `money.bill_line_problem` ↔ `assert_bill_line` |
| L8 | Steuer je Satz **wie gedruckt** (D11); Netto je Satz = Σ Positionen. Hinweis bei Abweichung > 0.05. `none` und `acquisition` haben Steuer 0.00 (sonst Satz am Feld). | `money.bill_rows(lines, taxes, currency, day)`, `money.printed_tax_hint` |
| L9 | Belegdatum = Rechnungsdatum (nicht in der Zukunft), Steuerpunkt = Belegdatum, Periode wie R66 (geschlossen → nächste offene), T13, Journalnummer. Fälligkeit Pflicht (vorbelegt Datum + 30). | `expenses._book` über `journal`, `periods`, `gates` |
| L10 | Fremdwährung: Kurs nach W3/W4 (Monat des Rechnungsdatums), CHF je Zeile (W5). | `fx.assert_rate`, `money.chf_rows` |
| L11 | Gutschrift des Lieferanten: Positionen mit Minus erlaubt, **Summe < 0 verlangt Grund**. | `money.reason_problem` (erweitert um `supplier_invoice` mit Minus) |
| L12 | **Einfuhr**: Dokument (Veranlagungsverfügung), Partei (Spediteur oder BAZG), Nummer der Verfügung (`supplier_number`), Datum, Fälligkeit, Einfuhrsteuer in CHF > 0 → Zeile `import`, Netto 0, Satz = Normalsatz (nur Auskunft). Immer CHF. **Falsch gebucht** (22.12.2026): gegenbuchen mit Grund (`payments.reverse`; schon bezahlt → zuerst die Zahlung), danach sind Papier und Nummer wieder frei (`money_events.booking_no`, Migration 246); nie mit Minus. | `expenses.import_problem` ↔ `assert_import`; `book_import` |
| L13 | **Bezugsteuer** (D13): `acquisition` mit Steuer 0.00; `money.acquisition_tax(net_chf, rate)` die Ableitung (für Anzeige und B1). | `money.acquisition_tax` |
| L14 | **Einstand** (D14): rein `money.landed(goods, costs)` → je Ware-Position CHF; gelesen `expenses.landed_of(db, order)`. Ohne Ware: nichts. Bezugskosten ohne Ware: Satz «Bezugskosten ohne Ware – sie gehen in keinen Einstand». | `money.landed`, `expenses.landed_of` |
| L15 | **Bezahlen:** `payments.record` nimmt einen Ausgabe-Beleg (keine Quittung, nie vor einer Lieferantenrechnung: «Zuerst die Lieferantenrechnung buchen»), `online` nie; Ausbuchung (Skonto), Gegenbuchung, Überzahlung wie E3. | `payments.out_payment_problem` ↔ `assert_out_payment` |
| L16 | **Bankdatei – Belastungen** (`DBIT`, gebucht, nicht storniert): Zuordnung nur über `pay_reference` = QRR/SCOR der Lieferantenrechnung derselben Gesellschaft; Betrag in CHF bzw. `InstdAmt` bei Fremdwährung (W9); sonst «ohne Zuordnung» mit Satz. | `camt.debits(raw)`, `bank_file.preview`/`book`, `expenses.bill_by_reference` |
| L17 | Wer: `money.payment` (Büro · Admin). | `policy` |

**Ein Dienst, eine Stelle:** `services/expenses.py` schreibt Lieferantenrechnung und Einfuhr (Geldereignis + Zeilen)
**und** die Positionen eines Ausgabe-Belegs. Der Wächter R59 bekommt `services/expenses.py` als dritte Stelle für
`MoneyEvent`/`MoneyLine` und als zweite für `VoucherLine` – bewusst, im PR begründet. *(RT: «zwei Stellen für
Positionen?» – nein: `services/money` schreibt Positionen der Einnahme, `expenses` die der Ausgabe; beide über EINE
Hilfe `money.line_values` für Menge, Einheit, Preis.)*

### 4.3 Kostenarten (vorläufig, bis der Treuhänder sie abnimmt)

`domain/cost_kinds.py`: `KINDS: dict[str, CostKind(word, hint, retired=False)]`, generiert nach `lib/vocab.ts`
(`COST_KINDS`). Der KMU-Kontenrahmen steht **nur hier** als Vorschlag für die Kontierungstabelle (B2), nie im Code (R77).

| Schlüssel | Wort | Hover (wofür) | KMU-Konto (Vorschlag) | MWST-Ziffer Vorsteuer |
|---|---|---|---|---|
| `material` | Material und Waren | Material und Handelsware, die an keinem Auftrag hängt | 4000 / 4200 | 400 |
| `subcontract` | Fremdarbeiten | Arbeiten Dritter für unsere Leistungen (Verzinken, Laser, Prüfstelle) | 4400 | 400 |
| `rent` | Miete und Nebenkosten | Halle, Büro, Parkplätze, Nebenkosten | 6000 | 405 |
| `repair` | Unterhalt und Reparaturen | Maschinen, Werkzeug, Einrichtung, Gebäude | 6100 | 405 |
| `leasing` | Leasing | Leasing von Maschinen und Geräten | 6105 | 405 |
| `vehicle` | Fahrzeuge | Service, Treibstoff, Abgaben, Leasing der Fahrzeuge | 6200 | 405 |
| `insurance` | Versicherungen und Gebühren | Sachversicherungen, Haftpflicht, Bewilligungen, Gebühren | 6300 / 6360 | 405 |
| `energy` | Energie und Entsorgung | Strom, Gas, Wasser, Entsorgung | 6400 / 6460 | 405 |
| `office` | Büro und Kommunikation | Büromaterial, Telefon, Internet, Porto | 6500 / 6510 | 405 |
| `it` | Informatik und Software | Software-Abos (Onshape, Google), Hardware unter CHF 1'000 | 6570 | 405 |
| `advice` | Treuhand und Beratung | Treuhand, Revision, Recht, Beratung | 6530 | 405 |
| `marketing` | Werbung | Website, Inserate, Messen, Werbegeschenke | 6600 | 405 |
| `staff_other` | Weiterbildung und Personal | Kurse, Personalsuche, Arbeitskleider (Klasse 5) | 5800 | 405 |
| `asset` | Anschaffung (Anlage) | Maschine, Fahrzeug, Einrichtung ab CHF 1'000 – aktivieren (Klasse 1) | 1500 ff. | 405 |
| `other` | Übriges | was in keine Art passt – der Treuhänder ordnet zu | 6700 | 405 |

Nicht als Kostenart: Lohn (E7), Bankspesen und Zinsen (kommen aus der Bankdatei, B-Etappen), Steuern. **Am Auftrag**
gibt es keine Kostenart – der Auftrag ist der Kostenträger (Vorsteuer Ziffer 400). **Treuhänder abnicken:** Liste,
Ziffer 400/405 je Art, Grenze «Anlage ab CHF 1'000».

### 4.4 Datenmodell

**Migration 229** `229_ausgaben.py` (Runde E6-1)
- `vouchers`: Check `ck_vouchers_in_order` `direction = 'out' OR order_id IS NOT NULL`; Index
  `uq_vouchers_company_party_kind` `(company_object_id, party_object_id, cost_kind) WHERE order_id IS NULL`.
- `voucher_lines.kind`: Check um `cost` erweitern (Ware bleibt `goods`).
- `money_events.due_on` (Date); Check `ck_money_events_bill`: `kind NOT IN ('supplier_invoice','import') OR
  (document_id IS NOT NULL AND supplier_number IS NOT NULL AND due_on IS NOT NULL)`; Index
  `uq_money_events_supplier_number` `(company_object_id, party_object_id, supplier_number) WHERE kind IN
  ('supplier_invoice','import')`.
- `domain/documents.FIELDS`: `money.bill` «Lieferantenrechnung», `money.import` «Veranlagungsverfügung Einfuhr».
- Keine Datenänderung (es gibt keinen Ausgabe-Beleg).

**Migration 230** `230_einstand.py` (Runde E6-2)
- `voucher_lines.kind`: Check um `landed` erweitern; Check `kind <> 'landed'` … nur an Belegen am Auftrag (im Dienst,
  der DB fehlt der Bezug – Invariante I36).

**Migration 231** `231_belastung.py` (Runde E6-3)
- `money_events.pay_reference` (String 35, QRR 27 Ziffern oder `RF…`), nur an `supplier_invoice`; Index
  `ix_money_events_pay_reference` (nicht eindeutig: dieselbe QRR kann ein Lieferant zweimal schicken → dann
  «zwei Rechnungen mit dieser Referenz – von Hand»).

Steuercodes: `domain/money.PURCHASE_CODES` (`normal`, `reduced`, `lodging`, `none`, `acquisition`, `import`) mit
Wort und Ziffer; `RATES` je Stichtag um `none` 0, `acquisition` = Normalsatz, `import` = Normalsatz ergänzt.
`CODES` des Verkaufs bleibt unberührt (kein Einkaufscode an einer Verkaufsposition – Wächter).

### 4.5 Aufgaben

| Schlüssel | Wann | Ort | Wer | Datum | weg, wenn |
|---|---|---|---|---|---|
| `money-bill:<Dokument>` | Dokument Art «Lieferantenrechnung», angelegt ab 1.1.2027, nicht gelöscht, in keinem Geldereignis | der Auftrag bzw. die Gesellschaft, an der es hängt, Teil `geld` (ohne Referenz: zuerst `unfiled`) | Büro | Anlage des Dokuments | gebucht – oder die Art geändert |
| `money-pay:<Geldereignis>` | Lieferantenrechnung bzw. Einfuhr mit offenem Rest am Beleg (der Reihe nach angerechnet, älteste zuerst) | Ort des Belegs | Büro | Fälligkeit − 5 Tage | Rest ≤ 0.05 |
| `money-rate:<Währung>:<Monat>` | auch für Einkaufswährungen (USD) | Betreiber | Admin | wie §2.4 | Kurs da |

### 4.6 Routen

| Methode | Pfad | Recht | Zweck |
|---|---|---|---|
| POST | `/erp/orders/{nr}/money/bills/preview` · `/bills` | Büro · Admin | Lieferantenrechnung am Auftrag: `document`, `party`, `number`, `day`, `due_on`, `currency`, `lines[]` (`kind`, `text`, `quantity`, `unit`, `price`, `tax_code`), `taxes[]` (`code`, `tax`), `pay_reference`, `reason`. Vorschau `x-draft` (Hinweise, CHF, Einstand) |
| POST | `/erp/companies/{nr}/money/bills/preview` · `/bills` | Büro · Admin | dasselbe an der Gesellschaft, dazu `cost_kind` |
| POST | `/erp/orders/{nr}/money/imports` · `/erp/companies/{nr}/money/imports` | Büro · Admin | Einfuhr: `document`, `party`, `number`, `day`, `due_on`, `tax` |
| GET | `/erp/companies/{nr}/money/expenses` | Personal | Ausgabe-Belege der Gesellschaft je Kostenart und Lieferant, mit Saldo |
| GET | `/erp/companies/{nr}/payables?after=` | Personal | offene Lieferantenrechnungen, die fälligen zuerst, 30 je Seite |
| POST | `/erp/money/vouchers/{id}/payments` · `/writeoff` | Büro · Admin | Zahlung bzw. Ausbuchung an einem Ausgabe-Beleg (`chf` bei Fremdwährung) |
| GET | `/erp/orders/{nr}/money` | Personal | dazu `expenses[]` (je Beleg Ereignisse, Saldo, Einstand je Ware) |

Jedes Feld mit `Field(description=…)` (Wächter `test_felder_erklaert`); damit kennt die KI die Routen von selbst
(`handgriff.operations`) – auch aus einer Mail: «Dokument ablegen» → «Lieferantenrechnung buchen» mit
`{"$handgriff": n}`.

### 4.7 Lesen mit KI

- `requirements.SENTENCES["money.bill"]`: «Eine Rechnung eines Lieferanten an {company} – Nummer, Datum, Fälligkeit,
  Gesamtbetrag, Währung, MWST-Nummer des Lieferanten, je Steuersatz Netto und MWST, Zahlungsreferenz und IBAN aus dem
  Zahlteil.» Felder: Rechnungsnummer · Rechnungsdatum · Fälligkeit · Gesamtbetrag · Währung · MWST-Nummer ·
  Referenz · IBAN · «Netto 8.1 %» · «MWST 8.1 %» · «Netto 2.6 %» · «MWST 2.6 %» · «ohne MWST».
- `FIELD_KEYS` und Leser (`reading._KINDS`) um `currency`, `pay_reference` (QRR/SCOR, Prüfziffer im Code), `iban`
  (`domain/iban`), `net_<Satz>` / `tax_<Satz>` erweitert. **Die KI liest ab, der Code prüft** (Prüfziffer QRR, IBAN,
  UID). Was der Leser nicht versteht, fehlt.
- Ausgelöst, wenn die Art «Lieferantenrechnung» ist oder vorgeschlagen wird (Hinweis `money.bill:<Ort>` wie
  `pay.expense:`), und für eine Veranlagungsverfügung (`money.import`: Nummer, Datum, Einfuhrsteuer).
- `step.summary`-Regel gilt weiter: ein 3D-Modell liest die KI nie roh.

### 4.8 Papiere

E6 stellt **kein eigenes Papier** aus. Das Dokument des Lieferanten ist der Buchungsbeleg (eingefroren). Die
Lieferantenrechnung heisst überall «Lieferantenrechnung <Nr. des Lieferanten> | <Lieferant>», ihr Dokument
«Dokument 100…» (Zielbild 3.1).

### 4.9 Oberfläche (Design System)

- **Auftrag, Abschnitt «Geld»:** unter den Einnahmen ein Teil **«Ausgaben»** (`order/order-expenses.tsx`): je
  Lieferant eine Zeile (Name, offen, Etikett offen · fällig · bezahlt), aufklappbar zur Zeitlinie wie
  `order-timeline` (Lieferantenrechnung, Einfuhr, Zahlung, Ausbuchung); darunter **Einstand** je Ware in CHF (leise
  Tabelle, tabellarische Zahlen; Hover «Netto CHF + Anteil Bezugskosten nach Wert»). Leiser Knopf «Lieferantenrechnung
  buchen» – **nie** der rote Hauptknopf (R79). Ist ein Dokument offen (`money-bill`), steht es oben als Zeile mit
  «Buchen» (rotes `TodoAt`).
- **Dialog «Lieferantenrechnung buchen»** (ein Blatt, keine Reiter): links das Dokument (Vorschau), rechts von oben:
  Lieferant (Referenzfeld `object-select`, vorbelegt aus der MWST-Nr.) · Nummer · Datum · Fällig · Währung (Etiketten
  der Währungen, CHF zuerst) · Positionen (Art als Segment **Ware · Kosten · Bezugskosten** ≤ 3, Text, Menge, Einheit,
  Preis, Code als Etiketten ≤ 7) · «MWST wie auf der Rechnung» je Satz (vorbelegt, Hinweis am Feld bei Abweichung) ·
  Total (Vergleich mit dem gelesenen Gesamtbetrag, Hinweis bei Abweichung) · Referenz. Vorbelegt aus dem Gelesenen,
  jedes Feld mit Herkunft im Hover. «Vorschau» → «Buchen». Fehler am Feld (`fields`).
- **Einfuhr buchen**: kleiner Dialog (Verfügung, Partei, Nummer, Datum, Fällig, Einfuhrsteuer CHF).
- **Gesellschaft, Abschnitt «Geld»**: neuer Teil **«Ausgaben»** vor «Offene Posten»: Liste je Kostenart (Wort) mit
  Lieferanten und offen; «Lieferantenrechnung buchen» mit **Kostenart als Suchblatt** (15 > 7, R82); Teil
  **«Offene Lieferantenrechnungen»** (fällig zuerst, wie Offene Posten); «Bankdatei» liest jetzt auch Belastungen
  (zweite Gruppe «Belastungen» in der Vorschau).
- **Dokumentseite**: eine Lieferantenrechnung zeigt «gebucht | Journal …» bzw. «noch nicht gebucht – am Auftrag …»
  als Etikett mit Wort; keine Handlung am Dokument (R78).
- Handy 390 px: Dialog einspaltig, Dokument oben eingeklappt.

### 4.10 Invarianten

- **I34 Ein Ort, eine Richtung** (R58): jeder Beleg `out` hat genau Auftrag oder Gesellschaft + Kostenart aus der Liste
  (auch `retired`), jeder Beleg `in` hängt am Auftrag. *Gegenprobe:* Insert mit beidem → DB-Check (IntegrityError);
  Kostenart «xyz» per SQL → I34 rot.
- **I35 Lieferantenrechnung ↔ Dokument 1:1**: jede `supplier_invoice`/`import` hat ein Dokument (nicht gelöscht, Feld
  `money.bill` bzw. `money.import` am Ort des Belegs), eine Nummer, eindeutig je Gesellschaft und Lieferant.
  *Gegenprobe:* Index entfernt → zweimal dieselbe Nummer → rot.
- **I36 Einfuhr und Bezugsteuer**: `import` hat genau eine Zeile `import`, Netto 0, Steuer > 0, Währung CHF;
  `acquisition` hat Steuer 0; `landed` nur an Belegen am Auftrag. *Gegenprobe:* Bezugsteuer gespeichert (8.1 %) → rot
  (sie würde als Schuld erscheinen).
- **I37 Einstand verliert keinen Rappen**: je Auftrag Σ Einstand der Ware = Σ Netto CHF Ware + Σ Netto CHF
  Bezugskosten (wenn es Ware gibt). *Gegenprobe:* Verteilung ohne Rest an die grösste → rot im Fall
  `einstand_drittel`.
- **I19** (Saldo) gilt unverändert auch für Ausgabe-Belege – geprüft, nicht neu geschrieben.

### 4.11 MWST-Soll – neue Fälle (Abschnitt «Lieferantenrechnung (E6)» in `neu.py`; die alten `lieferantenrechnung_*` bleiben)

| Fall | Eingabe | Erwartet (Vorsteuer je Satz · offen) |
|---|---|---|
| `lieferant_inland` | CH, 1 × 395.00 Kosten, `normal`, gedruckt MWST 32.00 | Netto 395.00, Steuer 32.00 (Ziffer 405 an der Gesellschaft); offen 427.00 |
| `lieferant_gedruckte_steuer` | wie oben, gedruckt 32.05 | Steuer **32.05** (wie gedruckt), Hinweis «weicht um 0.05 ab» nicht gezeigt (≤ 0.05); bei 32.10 Hinweis «weicht um 0.10 ab» |
| `lieferant_ohne_mwst` | CH, nicht registriert, 300.00 `none` | 300.00 / 0.00; offen 300.00 |
| `lieferant_steuer_bei_none` | `none` mit Steuer 5.00 | **abgewiesen** `taxes.0.tax` «Ohne MWST hat keine Steuer» |
| `lieferant_ausland_ware_eur` | DE, 1 × 1'000.00 EUR Ware `none`, Kurs 0.94000 | 1'000.00 / 0.00 EUR; CHF 940.00 / 0.00 |
| `einfuhr_hubwerk` | Verfügung: Einfuhrsteuer CHF 82.42 (8.1 % auf 1'017.50); Spediteur: Fracht 120.00 Bezugskosten `normal` 9.72, belastet die Einfuhrsteuer weiter | Einfuhr: Zeile `import` 0.00 / 82.42; Spediteur-Beleg offen 120.00 + 9.72 + 82.42 = **212.14**; Vorsteuer 9.72 + 82.42 |
| `einstand_hubwerk` | Auftrag: Hubwerk (Ware, CHF 940.00 aus EUR), Fracht 120.00 (Bezugskosten), Zoll 0 (Industriezoll seit 2024 aufgehoben) | Einstand Hubwerk **1'060.00**; Einfuhrsteuer nicht im Einstand |
| `einstand_verteilt` | Ware A 600.00, Ware B 400.00, Fracht 50.00 | A **630.00**, B **420.00** |
| `einstand_drittel` | 3 × Ware je 100.00, Fracht 10.00 | Rest an die grösste, bei Gleichstand an die **erste**: **103.34** · 103.33 · 103.33; Σ 310.00 |
| `bezugsteuer_onshape` | Onshape (US), 2'500.00 USD, `acquisition`, Kurs USD 0.88000 | gespeichert 2'500.00 / 0.00 USD, CHF 2'200.00 / 0.00; Bezugsteuer abgeleitet **178.20** (Ziffer 383) = Vorsteuer 178.20 (Ziffer 405); offen 2'500.00 USD |
| `lieferant_gutschrift` | CH, −100.00 `normal`, gedruckt −8.10, Grund «Rücksendung» | −100.00 / −8.10; ohne Grund **abgewiesen** |
| `lieferant_zahlung_eur_chf` | Rechnung 1'000.00 EUR (0.94000); bezahlt, belastet CHF 938.50 | Saldo 0.00 EUR; Kurs 0.938500 «Bank»; Σ CHF 938.50 |
| `lieferant_skonto` | 1'081.00 (1'000.00 / 81.00 `normal`), bezahlt 1'059.38 (−2 %) | Ausbuchung «Skonto» 21.62 → je Satz 20.00 / 1.62 (Vorsteuer gemindert) |
| `lieferant_doppelt` | dieselbe Nummer desselben Lieferanten zweimal | zweite **abgewiesen** 409 `duplicate` «Lieferantenrechnung 4711 von … ist schon gebucht (Journal 17).» |

### 4.12 Wächter (je mit Gegenprobe)

- `test_ausgaben.py::test_r58_one_place` – Insert mit Auftrag **und** Kostenart → IntegrityError; Gegenprobe: dasselbe
  ohne Check (Migration rückwärts im Test-Schema) → kein Fehler → der Test weiss, dass er etwas prüft.
- `…::test_in_voucher_only_at_order` (neuer Check), Gegenprobe wie oben.
- `…::test_bill_needs_its_document_and_freezes_it` – danach `documents.replace` und Löschen → 409; Gegenprobe: FROZEN
  ohne `money.bill` → Löschen geht → rot.
- `…::test_no_purchase_code_on_a_sale_line` – `acquisition` an einer Verkaufsposition → abgewiesen.
- `…::test_landed_cost_sums_exactly` (I37), `…::test_acquisition_tax_is_derived` (I36).
- `…::test_bill_task_until_booked` – Aufgabe bleibt nach 200 Tagen; Gegenprobe Altersfilter → rot.
- `test_geld.py::test_r59…` erweitert um `services/expenses.py` (bewusst); Gegenprobe bleibt.
- `test_geld.py::test_r77…` unverändert (keine Spalte `account`; `cost_kind` trifft das Muster nicht).
- `test_bank_file.py::test_debit_matched_only_by_reference` – Gegenprobe: Zuordnung über Betrag → zwei gleiche
  Beträge → rot.

---

## 5 · Was ausdrücklich NICHT gebaut wird

| Nicht | Warum | Wann |
|---|---|---|
| Geschenk > CHF 500 (Eigenverbrauch) | braucht den Einstand am Stück (D8) | E9 |
| Abweichung einer Lieferantenrechnung von der Zusage | es gibt keine Bestellung (D15) | E9 |
| pain.001 für Lieferanten, Kreditorenlauf | zu zweit (T11) | E7 |
| QR-Code der Lieferantenrechnung maschinell dekodieren | die KI liest die Referenz als Text, der Code prüft die Prüfziffer | B-Etappen |
| Margenbesteuerung (Occasion) | von Hand, selten (Zielbild 6.3) | später |
| Gewicht, Packliste, Ursprungserklärung/EUR.1, Ausfuhranmeldung aus dem ERP (Passar) | macht der Spediteur; ohne Artikel kein Gewicht | E8/später |
| Weitere Verkaufswährungen (USD, GBP), eigenes EUR-Konto, automatische Kurse («Kurs holen») | QR, Inhaber §F | Backlog |
| Kursdifferenz, Kontierung, MWST-Abrechnung | Buchhaltung | B1–B3 |
| Einstand am Stück festhalten | es gibt kein Stück | E9 (liest `expenses.landed_of`) |
| Kostenart je Position, Aufteilung einer Rechnung auf zwei Kostenarten | eine Rechnung, eine Kostenart; teilt der Treuhänder | bei Bedarf |
| Einnahme-Beleg an der Gesellschaft (ohne Auftrag) | kein Fall bekannt; Check verbietet ihn | bei Bedarf |
| Lieferanten mahnen uns / Verzugszins | – | – |
| Bezugsteuer zum reduzierten Satz | selten (E-Books) | bei Bedarf |

---

## 6 · Der Schnitt: fünf Runden, je ein PR

Reihenfolge nach Risiko: **zuerst, was bestehende Geld-Wege berührt** (Kurs an jedem Ereignis), solange die
Abnahme frisch ist; dann das Neue in kleinen Scheiben. Jede Runde ist für sich mergebar, startet auf Dev aus den
Migrationen (`check-schema.sh` grün) und lässt Lohn und Dokumente unverändert (D9 Bauplan).

| Runde | Inhalt | Migration | Schätzung | Risiko |
|---|---|---|---|---|
| **E5b-1 Währung und Kurs** | §2 ganz: Währung aus Anschrift, Segment, `fx_rates` + Teil «Kurse», Kurs eingefroren an jedem Ereignis, `net_chf`/`tax_chf` (gefüllt), Papierzeilen, Zahlung mit CHF, Bankdatei `InstdAmt`, Karte nur mit Kurs, offene Posten je Währung, Aufgabe `money-rate`, I29, I33 | 227 | 2–2.5 AT | **hoch** – jeder Geld-Weg schreibt neu CHF-Spalten |
| **E5b-2 Zoll und Proforma** | §3 ganz: Zollangaben je Ware, Lieferbedingung Pflicht bei Export, Proforma mit Zeile 0 und «Wert für Zollzwecke», Aufgabe auch für die Proforma, KI liest die Verfügung, I28 | 228 | 1–1.5 AT | mittel – berührt `_common_problem` und `place` |
| **E6-1 Lieferantenrechnung** | §4: Ausgabe-Beleg an Auftrag und Gesellschaft, Kostenarten, Codes `normal/reduced/lodging/none`, Dokument + KI-Lesen, Buchen mit Journal/Periode/Kurs, Gutschrift des Lieferanten, Aufgabe `money-bill`, Zahlung von Hand und Ausbuchung (Skonto), Teil «Ausgaben» an Auftrag und Gesellschaft, offene Lieferantenrechnungen, Aufgabe `money-pay`, I34, I35 | 229 | 3–3.5 AT | mittel – neu, aber in bekannter Form |
| **E6-2 Einfuhr, Bezugsteuer, Einstand** | Einfuhr (`import`, Verfügung), `acquisition`, Bezugskosten (`landed`), Einstand je Ware (Ableitung + Anzeige), I36, I37 | 230 | 1.5–2 AT | niedrig – rein + Anzeige |
| **E6-3 Belastungen aus der Bankdatei** | `pay_reference` (KI liest, Code prüft), camt `DBIT`, Vorschau-Gruppe «Belastungen», Zuordnung nur über die Referenz | 231 | 1 AT | niedrig – eigener Zweig im Parser |

**Summe 8.5–10.5 AT** (Bauplan: E5 Rest 4–4.5 + E6 5–7). E5b-1 ist Voraussetzung für Fremdwährung in E6-1; E6-1 ist
Voraussetzung für E6-2 und E6-3. E5b-2 hängt nur an `develop`.

### Abnahme je Runde (auf Dev, mit echten Fällen; dazu immer «Lohn-Vorschau und ein Dokument unverändert»)

**E5b-1**
1. Kurs März EUR 0.94000 als Admin eintragen; eine falsche Zahl berichtigen (neue Zeile, die jüngste gilt).
2. Auftrag an eine Firma in DE: Beleg steht auf EUR; nach der Offerte ist das Segment Text.
3. Rechnung DE in EUR (Fall `kurs_export_eur`): Kurszeile auf dem Papier, CHF im Geldereignis.
4. Rechnung CH-Kunde in EUR mit 8.1 %: «MWST 8.1 % in CHF 76.14».
5. Zahlung 899.85 EUR mit CHF 838.12 → beglichen, Kurs «Bank».
6. Rechnung im Mai ohne Mai-Kurs → Halt mit Satz, Aufgabe beim Admin; Kurs eintragen → geht.
7. Gutschrift im April zum Kurs der März-Rechnung.
8. Bankdatei mit EUR-Gutschrift (`InstdAmt`) → zugeordnet; ohne `InstdAmt` → «ohne Zuordnung» mit Satz.
9. Alle bestehenden CHF-Rechnungen zeigen unverändert; Invarianten I17–I33 grün über den Bestand.

**E5b-2**
1. Proforma mit zwei Mustern nach DE: Zolltarif, Ursprung, Zollwert, «Wert für Zollzwecke 300.00», kein Zahlteil.
2. Danach steht «Ausfuhrnachweis ablegen» am Auftrag; die Verfügung ablegen → KI liest Nummer und Datum → Aufgabe weg.
3. Export-Rechnung ohne Zolltarif → Satz am Feld; ohne Lieferbedingung → Satz.
4. Inland-Rechnung fragt nichts davon.

**E6-1**
1. Eine echte Versicherungsrechnung scannen, Art «Lieferantenrechnung», an die Gesellschaft → Aufgabe «Buchen»; KI
   hat Nummer, Datum, Betrag, MWST-Nr. gelesen → Kostenart «Versicherungen und Gebühren» → Buchen → Journal, Dokument
   eingefroren, Aufgabe weg.
2. Dieselbe Nummer noch einmal → abgewiesen.
3. Lieferantenrechnung am Auftrag (Verzinkerei, Fremdarbeiten → Art «Kosten»): steht unter «Ausgaben».
4. Zahlung von Hand mit Skonto 2 % → Ausbuchung je Satz → bezahlt; Aufgabe «bezahlen» weg.
5. Eine Mail mit PDF-Rechnung: der Vorschlag «Dokument ablegen» → «Lieferantenrechnung buchen» kommt und lässt sich
   am Datensatz übernehmen.
6. Eine Lieferantenrechnung in EUR mit Kurs; ohne Kurs → Halt.

**E6-2**
1. Onshape-Rechnung USD 2'500 → Code «Bezugsteuer», angezeigt «Bezugsteuer 8.1 % CHF 178.20, gleich hoch als Vorsteuer».
2. Hubwerk aus DE: Lieferantenrechnung EUR (Ware), Spediteur (Fracht als Bezugskosten), Einfuhr mit Verfügung →
   Einstand Hubwerk CHF 1'060.00, Einfuhrsteuer als Vorsteuer, nicht im Einstand.

**E6-3**
1. Lieferantenrechnung mit QR-Referenz buchen, im E-Banking zahlen, camt.054 einlesen → Belastung zugeordnet, bezahlt.
2. Eine Belastung ohne Referenz → «ohne Zuordnung» mit Satz; von Hand zahlen geht.

### Je Runde (Definition of Done, Bauplan §8)

Gate grün · Wächter mit Gegenprobe im PR beschrieben · `test_felder_erklaert` für jede neue Route · generierte
Dateien (`openapi.json`, `api.ts`, `vocab.ts`: `COST_KINDS`, `PURCHASE_CODES`, `RATE_SOURCES`, Wörter) · CLAUDE.md,
PROCESS_CORE.md, SYSTEM_LOGIC.md (R58 «gebaut in E6», R64 «gebaut in E5b», R72 «Gerüst E6»), Rundenbericht in
`docs/history/` mit Commit-Hash · Merge nach `develop` nur mit Freigabe.

---

## 7 · Zielkonflikte (offen gezeigt)

- **Ableitung ↔ Entscheid des Inhabers (D2):** CHF je Zeile gespeichert; die Kopie ist durch I33 abgesichert.
- **Einfach ↔ robust (D7):** Ursprung ohne Vorbelegung kostet einen Klick je Position; dafür nie ein falsches «CH».
- **Günstig ↔ selbständig (D10):** Kostenarten im Code – der Treuhänder braucht für eine Änderung einen Deploy.
- **Vollständig ↔ ehrlich (D8, D15):** Geschenk und Abweichung kommen später, weil die Zahl dafür (Einstand,
  Bestellung) noch fehlt – lieber nichts als eine Schätzung.
- **Bequem ↔ sicher (D16):** keine Zahlungsdatei für Lieferanten vor T11 – bezahlt wird im E-Banking.
- **Genau ↔ möglich (D14):** Einstand nach Wert, nicht nach Gewicht – Gewicht gibt es noch nicht.
- **Vollständige Aufgabe ↔ Lärm (D17):** «Lieferantenrechnung buchen» erst für Dokumente ab 1.1.2027.

---

## 8 · Was der Inhaber morgen bewerten soll (8 Punkte)

| # | Unsere Wahl | Die Alternative |
|---|---|---|
| 1 | **CHF je Geldzeile gespeichert**, auch bei CHF; abgesichert durch eine Invariante (D2, nach Ihrem Entscheid §F). | Nur Kurs speichern, CHF beim Lesen ableiten (keine Kopie, aber jede Auswertung rechnet). |
| 2 | **Kostenarten als feste Liste im Code** (15 Arten, §4.3), Änderung per Deploy ohne Datenumbau. | Tabelle mit Maske für Admin/Treuhänder (selbständig, ~1 AT mehr, mehr Teile). |
| 3 | **Eine Lieferantenrechnung entsteht nur aus einem Dokument der Art «Lieferantenrechnung»**; die Aufgabe «buchen» ab Dokumenten vom 1.1.2027. | Erfassen auch ohne Dokument (schneller, aber ohne Buchungsbeleg – R71). |
| 4 | **Einfuhrsteuer als eigenes Geldereignis mit der Veranlagungsverfügung**, Netto 0. | Einfuhrsteuer als Zeile auf der Rechnung des Spediteurs (ein Schritt weniger, aber der Beleg der Vorsteuer fehlt am Ereignis). |
| 5 | **Bezugsteuer nicht gespeichert, abgeleitet** (Steuer 0 an der Zeile, Bezugsteuer = Netto CHF × 8.1 %). | Bezugsteuer als Zahl speichern (sichtbarer, aber dann braucht der Saldo einen Sonderfall). |
| 6 | **Geschenk > 500 und «Abweichung von der Zusage» erst mit E9** (Einstand, Bestellung). | Jetzt mit Werten von Hand (Schätzung, Aufgabe ohne verlässliche Zahl). |
| 7 | **Keine Zahlungsdatei für Lieferanten vor E7**; bezahlt wird im E-Banking, die Bankdatei ordnet Belastungen über die Referenz zu (E6-3). | pain.001 schon in E6 (bequemer, aber Geld hinaus ohne zweite Person – R69). |
| 8 | **Ursprungsland Pflicht ohne Vorbelegung, Lieferbedingung Pflicht bei Export.** | «CH» vorbelegt, Lieferbedingung freiwillig (schneller, Risiko falscher Zollangaben). |

---

## 9 · Treuhänder abnicken (neu, ergänzt TH1–TH10 in `docs/backlog.md`)

- **TH7** (bleibt): Monat des Kurses = Monat des Belegdatums; CHF-Steuer je Rechnung zu ihrem Kurs (Fall
  `kurs_anzahlung_schluss`: Σ 763.83 statt 761.40).
- **TH4** (bleibt): Proforma als Geldereignis mit Zeile `export` 0.00 im Journal.
- **TH11 Vorsteuer wie gedruckt:** das ERP übernimmt die Steuer der Lieferantenrechnung, rechnet nicht neu; Hinweis ab
  0.05 Abweichung – genügt das?
- **TH12 Einfuhrsteuer:** Vorsteuer nur mit Veranlagungsverfügung auf INEXXIO als Importeurin; Partei = wer sie
  belastet (Spediteur oder BAZG mit ZAZ); Bemessungsgrundlage nur auf dem Dokument – genügt das?
- **TH13 Bezugsteuer:** jede Dienstleistung aus dem Ausland (Onshape, Google, Adobe) mit `acquisition`, voll
  abziehbar; Kurs ESTV-Monatsmittel des Rechnungsmonats; abgeleitet statt gespeichert – richtig?
- **TH14 Kostenarten:** die Liste §4.3, Ziffer 400 (Auftrag, Material, Fremdarbeiten) vs. 405 (übrige), Anlage ab
  CHF 1'000.
- **TH15 Einstand:** Bezugskosten nach Wert verteilt, Einfuhrsteuer nie im Einstand, Zoll seit 1.1.2024 für
  Industriegüter meist 0 – richtig für die Lagerbewertung?
- **TH16 Lieferanten-Gutschrift** als Lieferantenrechnung mit Minus (Vorsteuerkorrektur im Monat der Gutschrift).
- **TH17 Skonto beim Lieferanten** als Ausbuchung je Satz (Vorsteuerminderung MWSTG 41).
- **TH18** Rechnungen von 2026, die 2027 bezahlt werden: bucht der Treuhänder ausserhalb (das ERP verlangt sie nicht).
