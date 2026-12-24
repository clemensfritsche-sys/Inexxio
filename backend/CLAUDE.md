# Backend – FastAPI (Python 3.12)

> **Ist-Stand.** Wie das Backend so geworden ist (Rundenberichte, Testnotizen), steht in
> `docs/history/2026-10-backend-claude-md-chronik.md`. Der Kern (Prozess,
> Artikel, Stück, Auftrag, Geld) ist neu gebaut (E0 bis E15): Zielbild in `docs/konzept/neubau/`, was davon gebaut
> ist in `PROCESS_CORE.md`, je Modul in `docs/stand/`, die Regeln als prüfbare Sätze in `SYSTEM_LOGIC.md`. Im Zweifel gilt der
> Code.

## Technologie
Python 3.12, FastAPI 0.162, SQLAlchemy 2.1, Pydantic v2, Alembic, PostgreSQL 16;
firebase-admin 7.7, stripe 16.0, webauthn 3.0, anthropic 2.3, google-cloud-storage 3.17. Die
direkten Abhängigkeiten stehen gepinnt in `requirements.txt`; **installiert wird aus
`requirements.lock`** (alle, auch die indirekten, je mit Prüfsumme – Docker und CI mit
`--require-hashes`). Wer eine Version ändert, erzeugt die Sperrdatei neu
(`tests/test_lock.py` merkt, wenn sie nicht passt):
```bash
cd backend && uv pip compile requirements.txt --python-version 3.12 \
  --python-platform x86_64-unknown-linux-gnu --generate-hashes --no-header -o requirements.lock
```
**Mit diesen Versionen** generieren (siehe unten), sonst produziert eine neuere Umgebung
einen Diff, der lokal unsichtbar ist und erst die CI rot macht.

## Pflichtregeln – vor jeder Änderung
```bash
git fetch origin develop && git pull origin develop
git log --oneline -5 && git status
```
Dann die betroffene Datei frisch lesen – nie eine Kontext-Zusammenfassung als Dateiinhalt
behandeln.

## Starten
```bash
cd backend
pip install --require-hashes -r requirements.lock
uvicorn app.main:app --reload --port 8000
```

## Alembic und der Start
```bash
alembic upgrade head                                 # Migrationen anwenden
alembic revision --autogenerate -m "description"     # neue Migration
```
- **`start.sh` fährt `alembic upgrade head` bei JEDEM Start – auf jeder Umgebung.**
  Scheitert der Lauf, **startet der Dienst nicht** (Cloud Run behält die alte Revision).
  Einzige Ausnahme: «Can't locate revision» (die DB steht auf einer neueren Revision, etwa
  nach einem Revert) – dann startet er mit Warnung. **Es gibt keine Start-Netze**: kein
  `create_all`, keine Spalten-/Index-Netze, keine Daten-Reparaturen.
- **Start und Migration halten das laufende ERP nie auf**: auf eine Tabelle, die gerade jemand braucht, warten sie nur
  `locks.BRIEF` (500 ms), geben nach und versuchen es wieder (`main._rules`, die Schleife in `start.sh`, je gut eine
  Minute); wird sie nicht frei, startet der Dienst nicht. Darum speichert keine Migration selbst (Wächter `test_startup`).
- **Basis `161`**: `alembic/versions/161_baseline.py` führt `161_baseline.sql` aus (das Schema
  bis 161, eingefroren aus `pg_dump --schema-only`, nie von Hand ändern). Eine DB, die schon
  auf 161 steht, bekommt nichts; die nächste Migration ist `162`.
- **Der Start** (`main.lifespan`, unter einem Advisory-Lock): die Trigger aus der
  Fachschicht, geschrieben nur, wer nicht genau so dasteht (`log._trigger`, verglichen mit `pg_get_triggerdef`) – `log.append_only_sql` (jede Tabelle aus `log.APPEND_ONLY`: Zeiterfassung, Personalangaben, Lohn-Sätze) und
  `log.triggers_sql` (die Funktionen des Logs, `log`/`log_seal` unveränderlich, je Tabelle
  der Zeilen-Trigger `trg_log_row`); scheitert das, startet er nicht. Danach, je in eigener
  Sitzung (Handelnder: das System, `start`) und nur mit Warnung bei Fehlschlag: der Betreiber
  als nummerierter Datensatz (`sites.operator`), die Rechtstexte als Dokumente
  (`legal.adopt_templates`, nur solange es noch keine gibt) und das Siegel des Logs für jeden
  abgeschlossenen Tag (`log.seal_due`; danach alle 5 Minuten im Takt, `services/tick`). Von selbst Admin wird nur `initial_admin_email`,
  beim Login, solange es keinen gibt (`core/auth`).
- **dev neu aufbauen** (nur dev, alle Daten weg): `scripts/reset-dev-db.sql` auf `inexxio_dev`
  (bricht auf jeder anderen Datenbank ab), dann ein Deploy – der Start baut alles aus den
  Migrationen.

### Eine Änderung am Schema ist erst fertig, wenn …
- **neue Tabelle**: die Migration legt den **vollständigen** Spaltensatz des Modells an,
  inklusive geerbter (`is_active`, `created_at`, `updated_at`);
- **neue Spalte, Index, Fremdschlüssel**: in einer Migration – und am Modell;
- **Datenänderung**: in der Migration selbst (SQL dort ausgeschrieben, nicht aus dem Code
  gelesen – eine Migration ist eingefroren);
- **Drop**: Zwei-Deploy-Regel – erst das Mapping weg, im Folge-Deploy die Spalte; die offene
  Liste steht in `docs/backlog.md`.
- Geprüft wird das, nicht geglaubt: `tests/test_schema_is_built_by_the_migrations.py` baut
  eine Wegwerf-DB per `alembic upgrade head` und vergleicht Modell ↔ Schema in beide
  Richtungen. Die Tests selbst laufen ebenfalls auf einem Schema aus den Migrationen
  (`tests/runner.session`).

## Struktur
```
app/
├── main.py           ← App, Router-Registrierung, CORS, Start (Trigger, Betreiber, Rechtstexte)
├── core/             ← config.py (Settings – nur, was der Code liest) · database.py ·
│                       body_limit.py (wie gross eine Anfrage sein darf, aus der Route gelesen) ·
│                       actor.py (WER handelt: act, public(…), system_session) ·
│                       auth.py (Firebase-JWT, get_current_user, require_employee, require_admin;
│                       nur bestätigte Adressen) · clock.py (**die eine Uhr**: jetzt/heute in Europe/Zurich, `utcnow`, Tag `day` «24.10.2026», `stamp`) ·
│                       signed.py (signierte Links, LINK_SECRET) ·
│                       oidc.py (der Takt: Google-Token prüfen, require_tick) ·
│                       reading.py (ein Lesedurchgang `once` – `tasks.collect`: Zeiterfassung,
│                       Personalangaben, Abrechnungen, Personen je Frage einmal; die Listen Artikel, Vorlagen,
│                       Aufträge: `expect` · `one` · `each`, eine Abfrage für alle Zeilen; ausserhalb frisch)
├── domain/           ← der fachliche Kern: KEINE DB, KEINE Services
│   ├── log.py        ← das Log: Funktionen und Trigger (wer handelt, Zeilen, Ereignisse,
│   │                   unveränderlich, Schwärzen, Siegel), OBJECT (Tabelle → Ding),
│   │                   TABLE_WORDS (ein Wort je Tabelle für den Verlauf)
│   ├── voucher.py    ← Bibliothek seit E1 (der Beleg ist entfernt): Direction, Steuer (VAT_RATES,
│   │                   vat_split, vat_choices nach Anschrift), Saldo (`Balance`), Mahnstufen, Wörter
│   ├── currency.py   ← Währungen (ISO 4217) mit ihren Nachkommastellen
│   ├── incoterms.py  ← die elf Klauseln der Incoterms 2020 mit Erklärung
│   ├── communication.py ← Kanäle (auch die Notiz), Rollen, Versandarten, Betreff/Anliegen, overdue (2 h), Signatur
│   ├── newsletter.py ← Quellen der Einwilligung, Gültigkeit der Bestätigung
│   ├── timekeeping.py← Zeiterfassung: Absenzarten (je EINE Wirkung), Regeln CH (ArG/OR),
│   │                   Hinweise, Reglement-Texte (ⓘ), append-only-Trigger
│   ├── uid.py        ← UID-Normalform und Prüfziffer (eCH-0097); die UID einer Firma liest `sites.uid_of`
│   ├── document_states.py ← die Zustände eines Dokuments (der einzige Status-Katalog)
│   ├── words.py      ← die Kernwörter (Wort · nie · besser nicht), Wächter R83 `tests/test_woerterbuch.py`
│   ├── countries.py  ← die Länder: Namen → ISO-2 (`ALIASES`, `address.iso2`), Währung je Land
│   │                   (`CURRENCY`, `sites.currency_for_country`), die Wahl für Firma und
│   │                   Adressbuch, Steuerkennungen je Land – generiert nach `lib/vocab.ts`
│   ├── policy.py     ← wer darf was: `RULES` (staff · admin · self), `may` ↔ `require`, Rollen;
│   │                   `SELF_SERVICE` (jede Konto-Route → Gegenstück im ERP oder `SelfOnly`)
│   ├── errors.py     ← jede Abweisung: Invalid · Forbidden · NotFound · Conflict · Gone · …
│   └── number.py     ← eine Zahl aus einer Eingabe (1'234.50 · 1’234,50 · 1 234.50)
├── models/           ← SQLAlchemy 2.1 (je Entität eine Datei; Import über models/__init__)
├── schemas/          ← Pydantic v2 Request/Response
├── routers/          ← dünn; je Ressource eine Datei
├── services/         ← Fachlogik (siehe «Wo was steht»)
└── assets/           ← website_contact.json (generiert von website/scripts/export-erp.mjs)

scripts/
├── dump_openapi.py   ← OpenAPI → backend/openapi.json (Quelle der Frontend-Typen)
├── dump_statuses.py  ← domain/document_states.py → frontend/src/lib/status-catalog.ts
├── dump_words.py     ← domain/words.py (die Kernwörter) → frontend/src/lib/words.ts
├── dump_vocab.py     ← Schlüssel und Wörter aus domain/… → frontend/src/lib/vocab.ts
├── deadcode.py       ← «was liest eigentlich niemand mehr?» (beide Seiten)
├── build_geoip.py    ← DB-IP Lite → IP→Land (im Docker-Build)
├── inter_widths.mjs  ← die Breiten der Schrift Inter, im Browser gemessen → assets/fonts/inter-widths.json
│                       (damit `a4` Zeilen und Seiten eines Papiers rechnet; neu, wenn die Schrift wechselt)
```

### Wo was steht (`services/`)
| Bereich | Datei(en) |
|---|---|
| Der neue Kern (`PROCESS_CORE.md`) | `templates.py` (E11: Zustand der Fassungen `states` · `valid` · `usable_problem`, die zweite Person `confirm` (T9), Aufgabe `template-confirm:<Vorlage>:<n>`) · `versions.py` (Fassung freigeben unter `locks.VERSION`, T1) · `orders.py` (Anlegen = Freigeben) · `money.py` (Positionen – die einzige Schreibstelle) · `invoices.py` (Vorschau ohne Nummer; Freigeben: Nummer → Papier → Dokument → Geldereignis; `sending.INVOICE`, `documents.FROZEN`) · `payments.py` (E3: Zahlung `record` – die eine Stelle, auch für Bankdatei und Zahlungsdienst –, `write_off`, `keep_overpayment`, `reverse`, Quittung einer Vorauszahlung, `balance_of`, `open_items`, `voucher_by_invoice_number`; E5a: Rückzahlung `refund`, Aufgabe `money-refund`) · `expenses.py` (E6-1: die Lieferantenrechnung – `voucher_out` (der Ausgabe-Beleg je Auftrag und Lieferant bzw. je Gesellschaft, Lieferant und Kostenart), `prepare` · `preview` · `book`, `party_problem` ↔ `assert_party`, `document_problem` ↔ `assert_document`, `duplicate_problem` ↔ `assert_not_duplicate`, `bills_of` · `voucher_view` · `place_view` · `company_view` · `payables`, Aufgaben `money-bill:<Dokument>` · `money-pay:<Geldereignis>`, Etikett der Dokumentseite über `documents.STAMPS`; E6-2: die Einfuhr `prepare_import` · `book_import` aus der «Veranlagungsverfügung Einfuhr» (Feld `money.import`, immer CHF, `import_problem` ↔ `assert_import`), Bezugsteuer abgeleitet in `bills_of`, der Einstand je Ware `landed_of`; Route `routers/expenses.py`, vor `routers/money`) · `fx.py` (E5b-1: Kurse fremder Währungen – `enter` · `rate_of` · `rate_problem` ↔ `assert_rate` (409 `rate`), `freeze` (der Monatskurs eines Geldereignisses), `of_event` (Gutschrift und Gegenbuchung erben), `chf_lines` · `paper_notes`, Aufgabe `money-rate:<Währung>:<Monat>` am Betreiber, `view`) · `bank_file.py` (E3: Bankdatei camt.054/053 – `preview` schreibt nichts, `book` bucht die zugeordneten über `payments.record` und legt das Dokument «Bankauszug» an die Gesellschaft; rein gelesen in `domain/camt.py`; E6-3: Belastungen `debits` – zugeordnet nur über die Zahlungsreferenz der Lieferantenrechnung, `expenses.bills_by_reference`, gebucht an genau diese (`payments.record(pays=…)` → `money_events.pays_id`); die Referenz prüft EINE Stelle `domain/pay_reference.py`) · `stripe_pay.py` (E3: online mit Karte – `pay_problem` ↔ `assert_pay`, `offer`, `checkout` (Stripe Embedded Checkout), `returned` (der Stand, nur gelesen), `handle_webhook` bucht `checkout.session.completed` genau einmal) · `journal.py` (Journalnummer unter `locks.JOURNAL`) · `periods.py`; rein: `domain/template.py`, `domain/money.py` (Steuercodes je Jahr, Rundung `tax_on`, T7, T13; E3: Saldo `balance`, Verteilen `allocate`; E6-1: `PURCHASE_CODES`, `bill_line_problem` ↔ `assert_bill_line`, `bill_rows` – Steuer wie gedruckt; E6-2: `IMPORT`, Codes `acquisition` · `import`, `acquisition_tax`, `held_tax` im Verteilen, `import_problem` ↔ `assert_import`, Einstand `landed`), `domain/cost_kinds.py` (E6-1: die Kostenarten an der Gesellschaft, feste Liste mit Schlüssel, Wort, Hover und `retired`; `cost_kind_problem` ↔ `assert_cost_kind`; keine Kontonummer, R77), `domain/gates.py` (das Gerüst der Tore) |
| Artikel (E8, `PROCESS_CORE.md`) | `articles.py` (anlegen, Stammdaten, `check`, `release` unter `locks.VERSION` – Nein → `_replace`, `confirm`, `fetch_step`, der Abzug im Feld `article.step` eingefroren über `documents.FROZEN`, die Nummer nach Onshape über `outside.after`, ihr Stand je Fassung `onshape_states`, nachholen `rewrite` ↔ `rewrite_problem`, Merkmale im Gebrauch `tags_in_use`, `label_html`, Pflichtfeld `article.purchase`); rein `domain/article.py` (Inhalt, Merkmale `clean_tags` · `tags`, Lücken, Wechsel R20 Ja · Nein, zweite Person, Zustände, Tore T1 und T9), `domain/warranty.py` (gesetzliche Gewährleistung abgeleitet, Garantie zusätzlich, ab Lieferung bzw. Abnahme); `versions.append` ist die eine Schreibstelle einer Fassung |
| Schritte und Zeit (E10a · E10b · E11, `PROCESS_CORE.md`) | `steps.py` (der Ablauf eines Auftrags: `load` (Fassung, Tatsachen, Antworten, Abweichungen – EIN Lesedurchgang), `view`, `done` (mit Antworten) · `skip` · `undo` unter `locks.STEP`, T2 über `offers.order_lock`, Aufgabe je Auftrag und Schritt `step:<Auftrag>:<n>`, dazu `check:…` · `deviation:…` · `deviation-bill:…` · `order-version:…`) · `checking.py` (E11: Antworten `prepare` · `write_answers`, Sperre `block_if_needed` (T4), die zweite Person `second` (T3), `correct`, Abweichungen `drop` · `other` · `confirm` (T8) · `bill`, der Vorschlag `proposal` · `decide`) · `task_time.py` (Stunden je Person und Monat, Jahr (`year`, E10b) bzw. je Auftrag, aus `task_takes` und den Stempeln) · `now.py` («Jetzt»); rein `domain/steps.py` (Stand `progress` – auch `check` · `rework` · `blocked` · `confirm` · `wait` –, Regeln `done_problem` · `skip_problem` · `undo_problem` · `scan_problem` · `answers_problem`, Tore T3 · T4 · T8, Minuten je Aufgabe `assign`) und `domain/checks.py` (der Prüfpunkt: Form, Soll, Werte, Urteil, `changed` für T9) – **nicht** `domain/step.py`, das ist der STEP-Leser; `tasks.take` schreibt jedes «Nehmen» in `task_takes`, `tasks.let_go` |
| Womit (E12, `PROCESS_CORE.md`) | `uses.py` (die Entnahmen: «Womit» beim Freigeben prüfen `assert_release`, beim «erledigt» `prepare` (Quellen, Rest, Zeile «gebraucht \| frei \| fehlt», 422 am Feld `uses.<j>.…`) · `write`; Vorschlag `suggest`, die Zeile je Schritt `plans`; Eigentumswechsel `to_decide` · `halt_problem` (in `invoices.issue_problem`) · `bill` · `include` · `undo_problem`, Aufgabe `material:<Auftrag>`; am Stück `inside` · `contains` · `lot_pieces`); rein `domain/uses.py` (Eintrag, `kind_problem`, `release_problem`, `rest`, `allocate`, `need_line`, `direction`, `asks`); der Rest am Stück `pieces.taken` |
| Schluss (E13, `PROCESS_CORE.md`) | `finish.py` (der Schluss je Stück `finish` · `undo` unter `locks.STEP` – Ziel nach der Vorlage, Tore T5 · T6 · T10 rein in `domain/finish.py`; Stücke an Positionen `assign` · `remove` · `unbilled`, Halt der Schlussrechnung `halt_problem` (in `invoices.issue_problem`); Aufgabe `finish:<Auftrag>`; Garantie `cover` · `claim_problem` · `claims`; Ansicht `view`) · `finish_papers.py` (Lieferschein, Prüfprotokoll, Konformitätserklärung mit Block des Unterzeichners `signer_of` · `set_signer`, `papers_problem`) · `conformity.py` (die Mappe zur Konformität, rein `domain/conformity`) · `proofs.py` (R47: Regeln je Gesellschaft, gültige Nachweise über `documents.valid_until`, `unfit` für `Task.not_for`, Befunde `findings` · `confirm`, Aufgabe `proof:<Auftrag>:<Tatsache>`); «Abteilen» `pieces.split` |
| Termine, Fristen, Kosten (E14, `PROCESS_CORE.md`) | `planning.py` (Termin je Schritt `set_date`, `week`, Aufgabe `order-due:<Auftrag>`; Warnungen rein in `domain/planning.py`, nie eine Sperre) · `deadlines.py` (Fristen aus `documents.valid_until`: `view`, `drop`, `proposal`; rein `domain/deadline.py`) · `removals.py` (Ausbau: `inside`, `start`, `undo_problem`) · `assets.py` (Anlage am Stück, `book` mit «abgeschlossen bis», `register`; rein `domain/assets.py`) · `costing.py` (Arbeitssatz `rate`, `of_order`, `result`; rein `domain/costing.py`; nur Admin) |
| Wiederholung und Miete (E15, `PROCESS_CORE.md`) | `loops.py` (die Kette: `start` · `create` · `create_next` · `skip` · `end` · `keep` unter `locks.LOOP`, `run_due` im Takt, `rented` · `devices`, `view`, Aufgaben) · `leadtime.py` (Läufe, Lieferzeit, Arbeitstage) · `supply.py` («Ware fehlt», «Bestellt»); rein `domain/loop.py`; der Beleg eines Nachfolgers `money.repeat` |
| Stück (E9, `PROCESS_CORE.md`) | `pieces.py` (EINE Schreibstelle `receive` – Lieferant mit Los, Zeugnis und Ware-Zeile `_check_line`, Kunde, gefunden mit Grund; nur auf eine freigegebene Fassung, die es trägt –, `move` unter `locks.PIECE` (Halter Stück · Person · Firma, ohne Kreis, `domain/piece.move_problem`), `block` · `unblock`, `scrap` mit Tor T12 (`domain/piece.loss_problem`: ab CHF 500 oder ohne Preis die zweite Person des Lohns, Papier `scrap_paper` im Feld `piece.scrap`), `grip` · `let_go` im Auftrag (`order_pieces`, nie in zwei laufenden), `stock` · `free_by_version` · `costs` (Einstand aus der Ware-Zeile), `open_lines` (Ware-Zeilen mit Rest), `label_html`, Suche `search` (Zweck `grip` · `place`); Aufgabe `article-stock:<Nr>` unter dem Mindestbestand; meldet sich bei `payroll_exit.HOLDS` an) · `domain/piece.py` (Herkunft, Zustand abgeleitet `state`, `where`) |
| Bibliothek | `a4.py` (die A4-Vorlage jedes Papiers), `legal.py`, `qrbill.py`; `domain/papers.py` (Wörter der Papiere) · `currency.py` · `incoterms.py` · `hs.py` |
| Personen, Adressen, Firmen | `people.py`, `address.py`, `address_book.py`, `sites.py`, `geography.py`, `geoip.py`, `phone.py` |
| Kommunikation | `spam.py` (Anfragen der Website: die KI liest zuerst, Spam wird aussortiert – `seen` (wer schon aussortiert ist, bleibt es: gleiche E-Mail oder Name + Firma, vor der KI; ist diese E-Mail schon als Spam entschieden und keine Person im ERP, still verworfen: `auto`) · `screen` · `crowded` (sehr viele auf einmal: ungeprüft zur Seite) · `hold` · `open_held` · `sender` · `by_sender` (je Absender eine Gruppe und eine Aufgabe) · `release` (je Anfrage) · `discard` (für den Absender), Ereignisse `inquiry.held` · `.released` · `.discarded`), `communication.py` (anlegen, Seiten `page`, «offen» als Abfrage, eine Notiz zurücknehmen `retract`), `message_search.py` (Wörter in Betreff und Text, für die Suche im Feed), `mailbox.py` (verbinden, abgleichen, senden; `usable` = die eine Regel «das Postfach kann senden») + `mail_parse.py` (eine Gmail-Nachricht lesen: Text, Zitate, Anhänge, Massenpost – rein), `sending.py` (Senden: Dokumente in einer Mail, `send_problem` ↔ `assert_send`, `attach`), `outbox.py` (jede Mail des Hauses: `deliver` – mit `documents` bekommt sie ihren Link und den einen Knopf –, `build`, `firm`, `signer`), `mail_link.py` (der Link einer Mail: `url`, `button`, `documents`, `person`, `first_of`), `mail_layout.py` (die eine Vorlage, `as_signer`, das Bild der Unterschrift `SIGNET`), `inquiry.py`, `newsletter.py`, `login_link.py` (der Anmeldelink im Kleid des Hauses), `auto_mail.py` (automatische Mails je Adresse begrenzt, Tabelle `auto_mails`) |
| Verlauf | `history.py` (ein Verlauf je Nummer: Nachrichten, Dokumente, Änderungen aus dem Log; `HIDDEN`), Wörter der Tabellen in `domain/log.TABLE_WORDS` |
| Lohn (Durchläufe 1, 2a, 2b, 3 A, 3 B) | `leaving.py` (Kündigung: `notice_problem` ↔ `assert_notice`, `preview` (fehlt das Schreiben: «Zugang beweisen»), `exit_day` – A aus EINER Quelle, der Kündigung (auch Aufhebung und Tod), ein Wiedereintritt = kein Austritt –, `has_left`, `end_access` (der Takt nimmt nach dem Austritt die Rolle) ↔ `access_ended`, `death_due`; Kern `domain/leaving.py` – der Austrittstag Schritt für Schritt), `payroll_final.py` (Schlussabrechnung, rechnet nur: `leave_in`, `closing`, `time_until`; Ferienkürzung `cut` · `open_cuts`), `payroll_exit.py` (über dem Lauf: Aufgaben des Austritts `due` – dazu `pay-void` (Kündigung nichtig geworden); `correction_open`; Papier `uvg_paper`), `pay_slips.py` (die untere Schicht: gültige Abrechnungen `slips`, `events`, Zeilen von Hand, «steht der Monat in einer Datei?» `filed_months` · `not_filed`, was sich nicht mehr ändert `settled` (schliesst Absenzen, Verträge, Feiertage), Sperre `lock_lines` – die Zeiterfassung liest sie, ohne den Lauf zu importieren), `staff_facts.py` (Personalangaben: `write`, `confirm`, `at`, `contract_papers`, Schloss), `pay_rates.py` (Sätze der Gesellschaft je Stichtag; die Bundeswerte je Jahr fest in `domain/payroll_federal.py`, fehlt ein Jahr: Halt), `payroll.py` (Lauf: `compute` · `preview` · `release` (der Reihe nach, `order_problem`) · Zeilen von Hand · `make_file` – nur Abrechnungen, die in keiner Datei stehen, Papiere der Gesellschaft mit Schloss `admin_only` · `paid`), `pay_journal.py` (E7: Lohn im Journal ohne Beträge – `payroll_event` · `file_event` · `expense_event`; die zweite Person `set_checker` · `checker_of`, der Zahlungsauftrag `make_order` · `order_state`, `require_second` vor jeder Datei; Tor rein `domain/pay_check.py`), `payroll_docs.py` (Papiere Lohnabrechnung, QST-Abrechnung, Lohnausweis, Jahreslisten), `payroll_qst.py` (QST-Abrechnung, AHV-Akonto mit Betrag, fällige Aufgaben `due`), `payroll_year.py` (Jahresende: Lohnausweis und Jahreslisten – Vorschau, Freigabe `certificate_problem` ↔ `assert_certificate` · `year_problem` ↔ `assert_year`, Aufgaben `due`; Kern `domain/payroll_year.py`), `payroll_view.py` (Lauf, Person, Lohnzahlungen, Quittungen), `payroll_time.py` (Zeit im Lohn: `time_in` trägt aus der Zeiterfassung zusammen, Spesen `confirm_expense` (Monat `_expense_month`, Tor `pay_slips.not_filed`), Aufgaben `due` – EO, Unfall, QST-Anmeldung (Dokument `staff.registration`, Teil `staff:qst-in`; EINE Lesart `registrations_open`), Quittung; Familienzulage je Monat `month_claim` (auch am Unfalltag) + `pr.allowance_amount`, `qst_start`), Route `routers/pay.py`; Kern `domain/staff_facts.py` (Katalog, Prüfregeln, `pick`), `domain/payroll.py` (`Rates`, abgeleitete Werte, Rechenkern `calc`), `domain/payroll_time.py` (Zeit des Vormonats: Skala, Unfall, EO, Auszahlung (EINE Lohnart «Überstunden und Überzeit», 125 %), Überzeit nur als Anzeige, Pauschale, Familienzulage, Block «Zeit»), `domain/qst_tariff.py` (Tarifdatei lesen), `domain/pain001.py` (Zahlungsdatei), `domain/iban.py` |
| Zeiterfassung | `time_book.py` (das Buch einer Person `load`, Vertrag am Tag, Soll, Absenzen; das Ende aus der Kündigung `ends` → `Book.ends`, Wiedereintritt `starts_anew`, `company_id`; `trial` = eine Kopie für die Vorschau), `time_ledger.py` (das Konto `ledger` in ganzen Minuten, je Tag gerundet – `tk.whole`, Ferien als Jahresanspruch `entitlement` · `vacation_year` · `vacation_until`, Aufgaben `tasks`), `time_entries.py` (die EINE Schreibstelle `record`, `preview`, `swipe`, `payout_problem`; Absenzen schliesst der Lohn `absence_closed`, Stempel die 7 Tage), `employment.py` (Vertrag: jeder mit Lohn, `contract_problem`, `add_contract`, abgeschlossen mit dem Lohn `closed`) – die Zeit importiert den Lohnlauf nicht (nur `pay_slips`); eine Person sperrt `core/locks.person`, `time_view.py` (Antwort der Karte), `holidays.py` (Feiertage, Regeln der Gesellschaft) |
| Dokumente | `documents.py` (Anlage, Referenzen, Löschen, Suche), `access.py` (wer sieht was), `fields.py` (Pflichtfelder), `requirements.py` (welche Dokumente angemeldete Quellen erwarten – heute der Nachweis einer Absenz), `reading.py` (Lesen + Zuordnung; `pages.py` jede Seite eines PDF als Text, im Takt und auf Abruf; `domain/bill_reading.py` rechnet eine gelesene Lieferantenrechnung nach, `bill_supplier.py` schlägt Lieferant und Kostenart vor; ein 3D-Modell liest die KI nur als `step.summary`), `domain/step.py` (STEP lesen: Masse mit fester Kennung, Toleranz, Grafik, Einheit am Wert), `composing.py` (Verfassen), `signing.py` (Unterschreiben: EINE Liste `signers` je Block mit Stand und Handlung `ask` · `sign`, `sign_here` = mein Block im ERP), `ai.py` (die eine Tür zur KI), `record_labels.py` (Datensätze benennen: Typ aus der Registry, `objects.TYPES`; EINE Regel für den Namen – die Suche `numbers` liefert Nummern, `labels` benennt, auch die Dokumente der Referenzsuche) |
| Der Takt | `tick.py` (`TASKS`: Siegel, Website-Statistik aufräumen (`site`), Zugang nach dem Austritt (`leave`), Wiederholungen (`loop`), Mails, KI – je Aufgabe eigene Sitzung, Advisory-Lock, Zeitgrenze, Ereignis `tick.<name>`; `each` = die eine Schleife über Einträge: je Eintrag gespeichert, eine Ausnahme kostet nur diesen Eintrag, wird gemeldet und gezählt – `talk.failed` · sonst `tick.item_failed`, nach `TRIES` aufgegeben; Fehlversuche zählt `log.tries`), Route `routers/internal.py`, Anmeldung `core/oidc.py` |
| Der Assistent (Phase 5, `docs/konzept/phase5-bauplan.md`) | `handgriff.py` (Handlungen aus den Routen `operations`, das Lesbare `reads` + `look` (jede lesende Route des Personals, für den Admin dazu die Zahlen der Bücher `BOOKS`, als die Person, für die die KI arbeitet – ohne sie `ai_tools.reader` –, verworfen), `opens` (wo entschieden wird: Karte, Maske, Formular), `unknown` (ein Feld, das es nicht gibt), `incomplete` (fehlen nur Werte → mit Maske trotzdem ein Vorschlag), `call` über ASGI mit den Rechten der Person – Probelauf oder Übernehmen genau einmal; der Vorschlag im Log: `prepare` mit Probelauf, `change` (dieselbe Nummer, neue Werte), `run` = Übernehmen (409 `in_draft` · `stale`), `drop`, `settle`; eine Route mit Datei beschreibt sich über die Felder ihrer Form, `open_at`, `open_where` – wo offene Vorschläge stehen, für «zu tun»), `proposal_view.py` (die Karte: jeder Wert in Worten, was fehlt, die Mail), `talk.py` (das Gespräch: `say`, `mine` = die offenen und die der letzten Tage, die KI `answer` mit Werkzeugen lesen · abrufen · nachschlagen · vorbereiten · ändern · weglegen – sie führt nie aus; eine Sperre je Gespräch, «Stopp» über `talk.stop`; `stream` live in eigenem Faden, Text Wort für Wort, `catch_up` im Takt; `clean` putzt Steuerzeichen), `ai.py` (die Tür: `converse` mit Werkzeugen, Schritten live `on_step`, Text live `on_text`, `stopped`, Zwischenspeicher `cache_control`, Dauer `ms` je `ai.call`, Deckel in Franken), `ai_tools.py` (die Werkzeuge der KI mit EINEM ausdrücklichen Betrachter – der Person, für die sie arbeitet; `tools_for` lesen + `wissen`, `erp_tools` nachschlagen · abrufen · vorbereiten · ändern · weglegen; `reader` nur für das Wissen; `common` = die häufigsten Handlungen für den Auftrag, aus den Routen), `mail_write.py` (der Text einer Mail auf Knopfdruck, gespeichert wird nichts), `memory.py` (im Wissen suchen: Notizen, Dokumente, pgvector), `core/outside.py` (nach aussen erst nach dem Speichern; im Probelauf `NeedsHand`) |
| Diktieren | `dictation.py` (`live` – der WebSocket zwischen Browser und Google: Ton hin, Text zurück, `complete` am Schluss; `whole` – eine Aufnahme oder Tondatei am Stück; `words` – die Namen des Hauses), `ai.py` (`live_line` · `live_done` · `transcribe`, Vertex AI), `domain/audio.py` (Sorten und Grösse, auch in `lib/vocab.ts`). Ton wird nie gespeichert |
| Claude über MCP | `mcp.py` (Metadaten, Client/Code/Zugang signiert, `token`, `bearer`, `grants`/`revoke` (offen = `_OPEN`: nicht getrennt, zuletzt benutzt ≤ `REFRESH_TTL`), JSON-RPC `handle` mit den Werkzeugen des «+» als die Person), Route `routers/mcp.py` (am Datensatz: `routers/access.py`), Projektakte `docs/konzept/mcp.md` |
| Aufgaben | `tasks.py` (EINE Stelle: `collect` – Quellen aus `SOURCES` (`source(fn)`; ebenso angemeldet wird bei `fields.HANDLERS`, `requirements.SOURCES`, `reading.REFERENCES`, `payroll_exit.HOLDS` – seit E9 meldet sich `pieces` dort an), Kompetenz folgt dem Ort –, `may`, `view` – jede Aufgabe, die ich darf und kann, früheste zuerst –, `take` – wer nimmt, hat sie, `task_focus`; nur am Schritt eines Auftrags machen mehrere mit (`Task.shared`, `stand` = «Nehmen» oder «Mitmachen», `in_charge` = wer sie trägt, ohne heute Abwesende) –, `along` («erledigt» nimmt den Schritt mit, wer eingestempelt ist und keine Aufgabe hat), `set_competences`), Kompetenzen (in der Oberfläche «Fähigkeiten») in `domain/competences.py`, Projektakte `docs/konzept/aufgaben.md` |
| Website-Statistik | `site_stats.py` (Meldung der Seite `record`, Anfrage `convert`, Tagesschlüssel, `prune` im Takt) · `site_stats_view.py` (die Auswertung, `view`) · `domain/site_sources.py` (woher: die eine Regel, beim Lesen) · Tabellen `site_hits` · `site_salts` (nicht im Log) |
| Querschnitt | `objects.py` (Nummernkreis), `lookup.py` (Nummer ODER Name), `visitor.py` (öffentliche Türen: Absender, Begrenzung, Land), `attachments.py` (der Korb: Cloud Storage, sonst DB), `passkey.py`, `log.py` (das eine Log: Ereignisse, Siegel, Schwärzen) |

## OpenAPI → Frontend-Typen (Single Source of Truth)
Nach jeder Änderung an einem Request/Response-Schema, am Statuskatalog oder an einem
Vokabular, das die Oberfläche kennt (Kompetenz, Versandart, Kanal-Art, Symbol der Zeiterfassung,
Land, Kanton, Personalangabe, Lohnart, Rolle …):
```bash
cd backend && python -m scripts.dump_openapi     # → backend/openapi.json
cd backend && python -m scripts.dump_statuses    # → frontend/src/lib/status-catalog.ts
cd backend && python -m scripts.dump_vocab       # → frontend/src/lib/vocab.ts
cd backend && python -m scripts.dump_words       # → frontend/src/lib/words.ts
cd ../frontend && npm run generate:types          # → src/types/api.ts
```
Die CI generiert alle neu und bricht bei jedem Unterschied ab. Ein neuer Schlüssel in
`vocab.ts` macht das Frontend rot, bis seine Tabellen (Symbol, Farbe, Hover) ihn kennen – das
ist gewollt (`Record<…Key, …>`). Das Ergebnis hängt an
der FastAPI-/Pydantic-Version – vorher prüfen:
```bash
python -c "import fastapi,pydantic;print(fastapi.__version__, pydantic.VERSION)"
# muss zu requirements.txt passen (fastapi==0.162.0, pydantic==2.14.1)
```
Ein neuer Zustand eines Dokuments ist **eine Zeile in `document_states.CATALOG`**.

## API-Endpunkte (aus dem Code)
Quelle: `@router.<methode>(…)` in `app/routers/*.py` mit dem Präfix aus `APIRouter(prefix=…)`,
registriert in `main.py`. **307 Routen**. Auth: `admin` = `require_admin`,
`staff` = `require_employee` (admin oder employee), `user` = angemeldet, `–` = ohne
Anmeldung. Einige Routen prüfen zusätzlich im Rumpf (vermerkt).

| Methode | Pfad | Auth | Zweck |
|---|---|---|---|
| GET | `/health` | – | Health Check + Stand der Datenbank (`schema`: `current` · `behind`, `revision`, `head`) – der Deploy wird rot, wenn sie nicht auf dem Stand des Codes steht (`scripts/check-schema.sh`) |
| GET · PATCH | `/api/v1/auth/me` | user | Eigenes Profil lesen / ändern (Selbstbedienung, `people.apply_profile_update`) |
| POST | `/api/v1/auth/link` | – | **Anmeldelink im Kleid des Hauses** (`services/login_link`): Firebase erzeugt den Link, die Mail geht aus dem Postfach der Gesellschaft zum Land, in der Sprache der Seite (`lang`: de · fr · en · it, `login_link.WORDS`); Personal und `initial_admin_email` bekommen ihn direkt von Firebase (`by_firebase`); 5/h je Absender; `sent=false` → die Oberfläche schickt ihn über Firebase |
| POST | `/api/v1/auth/me/email-check` | user | Ist die neue Anmelde-E-Mail frei? (`people.email_problem`, vor dem Firebase-Bestätigungslink; 5/h je Person) |
| POST | `/api/v1/auth/me/sign-out` | user | **Überall abmelden** (`services/sessions.end_all`): jede Anmeldung bis jetzt und jede Verbindung mit Claude endet; Passkeys bleiben |
| GET · PUT · DELETE | `/api/v1/auth/me/signature` | user | **Meine hinterlegte Unterschrift** (PNG als `data:`-URL) lesen / hinterlegen oder ersetzen / entfernen – nur die Person selbst (`SelfOnly`, `signing.mine` · `keep`); ein Papier behält seine Kopie |
| POST | `/api/v1/auth/me/documents/{object_id}/sign` | user (Personal, im Dienst) | **Meinen Block unterschreiben** im ERP (`signing.sign_here`, dieselbe Regel wie der Link; unter `/auth`, damit es nie ein Vorschlag der KI wird – `SelfOnly`) |
| POST · PATCH · DELETE | `/api/v1/auth/me/addresses` · `/{address_id}` | user | Eigenes Adressbuch |
| POST | `/api/v1/auth/passkeys/register/options` · `/register/verify` | user | Passkey registrieren |
| GET · DELETE | `/api/v1/auth/passkeys` · `/{passkey_id}` | user | Eigene Passkeys verwalten |
| POST | `/api/v1/auth/passkeys/login/options` · `/login/verify` | – | Anmelden mit Passkey → Firebase Custom Token (Challenges begrenzt je Absender, `services/visitor`) |
| POST | `/api/v1/contact` | – | Anfrage der Website → Nachricht im ERP (`services/inquiry`); Honigtopf, Mindestzeit, 5/h je IP; 503 mit Ausweg, wenn nicht speicherbar |
| GET | `/api/v1/public/contact` | – | Telefon, E-Mail, Anschrift der Gesellschaft zum Land des Besuchers |
| GET | `/api/v1/admin/settings/public` | – | Nur der Google-Maps-Schlüssel – aus der Deploy-Konfiguration (`GOOGLE_MAPS_API_KEY`), nicht aus der Datenbank |
| GET · POST | `/api/v1/admin/companies` | staff | Firmen lesen / anlegen (eigene nur Admin) |
| GET · PATCH · DELETE | `/api/v1/admin/companies/{object_id}` | staff | Firma lesen / ändern / schliessen (eigene nur Admin; Betreiber und letzte eigene nicht schliessbar) |
| POST | `/api/v1/admin/companies/{object_id}/reopen` | staff | Geschlossene Firma wieder öffnen |
| POST | `/api/v1/admin/companies/{object_id}/operator` | admin | Zum Betreiber der Website machen |
| GET · PUT | `/api/v1/admin/territories` · `/{area}` | admin | Gebietskarte lesen / ein Gebiet zuweisen |
| GET | `/api/v1/erp/objects/{object_id}` | staff | Was ist diese Objektnummer? (Scan) |
| GET · POST | `/api/v1/erp/records` | staff | Benutzer-Feed / Person anlegen (Personal-Rollen nur Admin) |
| GET · PATCH | `/api/v1/erp/records/{object_id}` | staff | Person lesen / ändern – Kunden jedes Personal, Rollen und Mitarbeitende nur der Admin (`policy`, `may_edit`) |
| POST · PATCH · DELETE | `/api/v1/erp/records/{object_id}/addresses` · `/{address_id}` | staff | Adressbuch einer Person (dieselbe Regel) |
| GET · DELETE | `/api/v1/erp/records/{object_id}/passkeys` · `/{passkey_id}` | staff (selbst · Admin) | **Zugang**: Passkeys einer Person sehen / entfernen – dieselben Dienste wie das Konto (`routers/access`, `policy` «person.access»; kein Handgriff) |
| GET · POST | `/api/v1/erp/records/{object_id}/mcp` · `/{grant_id}/revoke` | staff (selbst · Admin) | **Zugang**: offene Verbindungen einer Person mit Claude / trennen (`mcp.grants` · `revoke`) |
| POST | `/api/v1/erp/records/{object_id}/sign-out` | staff (selbst · Admin) | **Zugang**: diese Person überall abmelden (`services/sessions.end_all`) |
| GET | `/api/v1/erp/people` | staff | **Personensuche** (`people.search`: Nummer, Firma, Name, E-Mail; `staff=true` nur Personal) |
| GET | `/api/v1/erp/companies` | staff | Firmen-Vorschläge (Nummer, Name, UID) |
| POST | `/api/v1/erp/attachments` | staff | Ein Bild, das kein Dokument ist (die gezeichnete Unterschrift, `attachments.store_image`) – jede andere Datei wird ein Dokument |
| GET | `/api/v1/erp/documents?q=` | staff | **Dokument-Feed** und Suche (Nummer, Art, Name, Volltext – ohne KI; `access.visible`) |
| POST | `/api/v1/erp/documents` | staff | **Freigeben** (multipart: Datei oder gescannte Seiten → PDF, Art, Name, Referenzen, Pflichtfeld `target`, Schloss `viewers`; `replaces` = dieses Dokument löst ein anderes ab – der unterschriebene Scan übernimmt dessen Referenzen ausser Pflichtfeldern und sein Schloss, das Original hängt danach an ihm, `documents.replace`) – die einzige Anlage (`documents.file`); um eine Unterschrift bittet erst die Mail (`services/sending`) |
| POST | `/api/v1/erp/documents/read` | staff | Den Entwurf lesen lassen (KI): Vorschlag für Art, Name, Referenz, Werte – nichts gespeichert (`reading.propose`) |
| POST | `/api/v1/erp/documents/compose` | staff | Eine Runde Verfassen (KI) – oder ohne Gespräch ein fertiges Papier (`current`) nur setzen, ohne KI; Papier als A4-HTML, nichts gespeichert (`composing`). Unterschriftsblöcke: genau die Personen in `signers` (das Feld), ohne Feld die Objektnummern in `current.signers` – eine unbekannte wird abgewiesen. Als Vorschlag nur im Entwurf (`x-draft`: «Übernehmen» → 409 `in_draft`) |
| GET | `/api/v1/erp/documents/targets` · `/of/{object_id}` · `/requirements` | staff | Datensätze zum Referenzieren · die Kacheln eines Datensatzes (mit Pflichtfeldern) · welche Dokumente erwartet werden (Anforderungen) |
| GET | `/api/v1/erp/documents/{object_id}/model` · POST `/api/v1/erp/documents/model` | staff | **Was das ERP aus einem 3D-Modell liest** (`domain/step`): Teile, Masse mit Kennung, Toleranz und Grafik – gespeichert bzw. im Entwurf (nichts gespeichert) |
| GET · POST | `/api/v1/erp/onshape?url=&version=` · `/api/v1/erp/onshape/step` | staff | **Onshape** (`services/onshape`, kein Handgriff): Versionen und Teile eines Part Studios mit Hüllmass, Material, Gewicht (nur mit Material) · die STEP-Datei (AP242) eines Teils in einer Version – nichts gespeichert; ein Link auf eine Baugruppe oder einen anderen Reiter: ein Satz; ohne Schlüssel 503. Die Artikelnummer schreibt `services/articles` nach der Freigabe zurück (`write_number`, nach dem Speichern) |
| GET | `/api/v1/erp/documents/{object_id}` | staff | Ein Dokument (404, wenn man die Referenz nicht sehen darf) |
| GET | `/api/v1/erp/documents/{object_id}/pages/{page}` | staff | **Eine Seite ganz als Text** (`services/pages`: aus dem gespeicherten Text, fehlt sie noch, liest die KI sie jetzt und speichert sie – auch im Probelauf von «abrufen», `outside.errand`; geht das nicht, sagt der Vermerk warum); die übrigen Seiten schreibt der Takt ab |
| POST · DELETE | `/api/v1/erp/documents/{object_id}/refs` · `/refs/{ref_id}` | staff | Referenz setzen / entfernen (ein Pflichtfeld nie) |
| POST | `/api/v1/erp/documents/{object_id}/field` · `/read` · `/delete` | staff | In ein Pflichtfeld (`fields.apply`; wartet eine Anforderung darauf, liest die KI die Felder ab wie im Entwurf – `values`, `why`, `reading.values_for`) · Lesen nachholen · löschen mit Grund (nur, was nirgends hängt). **Gesendet** wird ein Dokument als Mail (`POST /erp/messages` mit `documents`) |
| POST | `/api/v1/erp/documents/template` | admin (im Dienst) | AGB/Datenschutz einer eigenen Gesellschaft «aus Vorlage» |
| GET | `/api/v1/public/document/{token}` | – (Token; angemeldet mehr, `core/auth.maybe_user`) | **Seite einer Mail** (`services/mail_link`: ein Link je Mail): ihre Dokumente (die «Betrifft»-Parteien der Mail), die der Link öffnet (`opens`: vertraulich nur angemeldet im Schloss; sonst `login`), je Papier mit Unterschriften, wer unterschreibt, Handlungen; `person` · `person_name` = wer handelt (`acting`: angemeldet die Person, sonst die eine im «An» ohne Cc/Bcc, solange nichts vertraulich ist); keins mehr da → 410, angemeldet und nichts offen → 404 |
| POST | `/api/v1/public/document/{token}/{nr}/sign` · `/decline` | – (Token) | Unterschreiben (PNG) / ablehnen mit Grund – endgültig |
| POST | `/api/v1/public/document/{token}/{nr}/pay` | – (Token) | **Mit Karte bezahlen** (E3): das Zahlfeld auf der Seite (Stripe Embedded Checkout, `ui_mode` `embedded_page`) über den offenen Betrag einer Rechnung in ihrer Währung (`adaptive_pricing` aus, `locale` = `lang`) → `{client_secret, publishable_key}`; nur wenn `pay` am Dokument steht (`stripe_pay.assert_pay`, sonst 409 `not_payable`); gebucht wird erst durch den Webhook |
| GET | `/api/v1/public/document/{token}/{nr}/pay/{session}` | – (Token) | **Stand nach der Rückkehr** vom Zahlfeld (`stripe_pay.returned`): `paid` · `pending` · `open` – gelesen beim Dienst, schreibt nichts; eine Kennung einer anderen Rechnung: 404 |
| POST | `/api/v1/public/document/{token}/{nr}/accept` | – (Token) | **Offerte annehmen** (E4) mit Name – nur die aktuelle, gültige Offerte; 10 Versuche je Link und Stunde, 409 `not_offer` |
| POST | `/api/v1/public/document/{token}/{nr}/refuse` | – (Token) | **Offerte ablehnen** (E5 Runde 2) mit Name, Grund freiwillig (`price` · `date` · `competitor` · `postponed` · `other`) und Satz – genau einmal, danach keine Zusage; wird eine offene Nachricht an uns (`offers.reject_by_link`) |
| GET | `/api/v1/erp/messages/{id}/attachments/{index}` | staff | Ein Anhang für den Entwurf – aus Gmail geholt bzw. aus dem Korb (`mailbox.attachment`) |
| GET | `/api/v1/public/legal/{kind}?country=` | – | AGB (der Gesellschaft zum Land des Besuchers) · Datenschutz · Impressum (des Betreibers) als A4-Dokument oder als Link auf die Datei (`legal.for_visitor`) |
| GET | `/api/v1/attachments/{token}?s=` | – | Datei ausliefern (unerratbarer Token; die eines vertraulichen Dokuments nur mit gültiger Signatur `s`, sonst 410) |
| POST | `/api/v1/payments/webhook` | – (Signatur) | Rückmeldung des Zahlungsdienstes – prüft die Signatur; `checkout.session.completed` bzw. `…async_payment_succeeded` bezahlt → Zahlung `online` an der Rechnung, genau einmal (`booked` · `known`); `charge.refunded` · `charge.refund.updated` (E5a) → je erfolgreicher Erstattung eine Rückzahlung `online`, genau einmal (meldet der Dienst eine schon gebuchte später als gescheitert, bucht das ERP nichts zurück und meldet `error`); sonst quittiert (`unpaid` · `ignored`), passt nichts zusammen: Meldung `error` |
| GET | `/api/v1/erp/history/{object_id}?before=&limit=&changes=` | staff | **Der Verlauf eines Datensatzes** – eine Seite (30), die neuesten zuerst: Nachrichten, Dokumente, Änderungen je Handlung (`services/history`; ohne `changes` keine Änderungen – geblättert wird nur durch, was gezeigt wird); Dokumente nach `access`, Zeiterfassung nur selbst/Admin |
| POST | `/api/v1/erp/messages` | staff | Nachricht anlegen (jede Art dieselbe Form); eine Mail trägt `documents` (Link, «Betrifft», Schloss, Bitte um Unterschrift an wen ein Block hat, `services/sending`); `closing` = der Gruss, wie er im Entwurf steht |
| POST | `/api/v1/erp/messages/write` | staff | **Entwurf**: die KI schreibt den Text einer Mail (`mail_write.write`), nichts gespeichert, nie ein Vorschlag |
| GET | `/api/v1/erp/records/{object_id}/orders` | staff | Die Aufträge einer Person oder Firma mit Positionen, Total netto, Zustand (höchstens 50) |
| POST | `/api/v1/erp/messages/preview` | staff | **Vorschau einer Mail**: dieselbe Anlage (`communication.preview`) in einem Savepoint, zurückgerollt – das HTML, wie es hinausginge; nichts gespeichert (`x-draft`) |
| GET | `/api/v1/erp/messages/channels` | staff | Kanäle, aus denen man schreiben kann |
| GET | `/api/v1/erp/messages/mailboxes?company=` | staff | Postfach einer eigenen Gesellschaft |
| POST · DELETE | `/api/v1/erp/messages/mailboxes/{channel}/connect` · `/{channel}` | staff | Verbinden (Google-Zustimmung) / trennen – nur Admin (im Dienst geprüft) |
| GET | `/api/v1/erp/inquiries/held?company=` | staff | **Aussortiert**: Anfragen der Website, die die KI für Spam hält und über die noch niemand entschied (`services/spam.open_held`) |
| POST | `/api/v1/erp/inquiries/held/{held_id}/release` · `/discard` | staff | **Kein Spam** (wird angelegt wie eben gekommen, samt Bestätigung, `spam.release`) · **Spam** (`spam.discard`) – je Anfrage genau ein Entscheid |
| POST | `/api/v1/erp/messages/{message_id}/resend` | staff | **Neu senden** – eine Mail, die nicht hinausging (`communication.failed`), wieder zum Versand geben |
| POST | `/api/v1/mail/push` | – (Google-Token wie der Takt) | **Gmail meldet** über Pub/Sub: in diesem Postfach ist etwas Neues – es wird abgeholt (`mailbox.push`) |
| GET | `/api/v1/erp/messages/latest` | staff | Die Nummer der jüngsten Nachricht – steigt sie, frischt das offene ERP den Verlauf auf; abgeglichen wird ohne Browser (Push, Takt) |
| POST | `/api/v1/internal/tick` | – (Google-Token, `core/oidc`) | **Der Takt** (Cloud Scheduler, alle 5 Min.): jede Aufgabe aus `tick.TASKS` (Siegel des Logs, Mails holen und senden, KI: Gespräche nachholen, Bedeutungs-Zahlen); je `ok` · `skipped` · `failed`, 500 wenn eine scheitert; ohne `TICK_AUDIENCE`/`TICK_SERVICE_ACCOUNT` 503 |
| GET | `/api/v1/mail/callback` | – (signierter `state`) | Rückkehr von Google → `/erp?mail=…` |
| POST | `/api/v1/public/page` | – | **Eine Seite der Website meldet sich** (Ansicht mit Herkunft, Klick auf Telefon/Mail/Route; Text-JSON ≤ 2 KB, `services/site_stats`) – ohne Cookie, die IP wird nicht gespeichert; immer 204 |
| GET | `/api/v1/erp/site-stats?days=` | staff | **Website-Statistik** (7 · 30 · 90 · 365 Tage): Kennzahlen mit Vorzeitraum, Verlauf, Quellen, Seiten, Länder, Gerät, Sprache, Anfragen (`site_stats_view.view`) |
| GET · POST | `/api/v1/newsletter/confirm?t=` | – (signierter Link) | GET zeigt einen Knopf, POST bestätigt → angemeldet (Quelle aus dem Link) → `/newsletter/bestaetigt`; ein Link ohne Person (frühere Anmeldeseite) → 400 «abgelaufen». Eine Anmeldung von der Website gibt es nicht (16.12.2026, `docs/attic.md`) |
| GET · POST | `/api/v1/newsletter/unsubscribe?t=` | – (signierter Link) | GET zeigt einen Knopf, POST meldet ab; One-Click (RFC 8058) direkt |
| GET · PUT | `/api/v1/auth/me/newsletter` | user | Mein Newsletter (Konto) – direkt an/ab, die Adresse ist bestätigt |
| GET | `/api/v1/erp/newsletter/{object_id}` | staff | Zustand und Nachweis einer Person |
| POST | `/api/v1/erp/newsletter/{object_id}/invite` · `/unsubscribe` | staff | Bitte um Bestätigung schicken / abmelden (anmelden kann das ERP niemanden) |
| POST | `/api/v1/erp/assistant/talks` | staff | **Dem Assistenten etwas sagen – live** (`{text, talk?, hint_object_id?, files?}`; ohne Text mit `talk`: antworten auf das, was dasteht): die Nachricht ist gespeichert, dann ein NDJSON-Stream – `{talk}` sofort, `{step}` je Schritt der KI, `{text}` ihre Antwort Wort für Wort, am Ende `{talk}` mit Antwort und Vorschlägen. Läuft direkt am Dienst (`BACKEND_URL`), begrenzt durch Schritte, Deckel und «Stopp»; die KI arbeitet in eigener Sitzung zu Ende, auch wenn die Leitung abreisst (`talk.stream`) |
| POST | `/api/v1/erp/assistant/talks/{id}/stop` | staff (selbst · Admin) | **Stopp** – die KI hält vor ihrem nächsten Schritt an (`talk.stop`, Antwort «Angehalten.») |
| GET | `/api/v1/erp/assistant/door` | staff | Die direkte Adresse des Dienstes für das Gespräch live (`BACKEND_URL`; leer = dieselbe) |
| GET | `/api/v1/erp/assistant/talks` · `/talks/{id}` | staff (selbst · Admin) | Meine offenen Gespräche (die Zahl am «+») · ein Gespräch |
| POST | `/api/v1/erp/assistant/files` | staff | Eine Datei ins Gespräch (multipart `files`; mehrere gescannte Seiten werden EIN PDF, `documents.one_file`) – in den Korb (`attachments.store_raw`) |
| GET | `/api/v1/erp/assistant/handgriffe/{id}` | staff (Gespräch: selbst · Admin) | Ein Vorschlag (`opens`, `values` – jeder Wert, alt → neu –, `missing`, `mail`) |
| POST | `/api/v1/erp/assistant/handgriffe/{id}/run` | staff (Gespräch: selbst · Admin) | **Übernehmen** (am Datensatz) – genau einmal, mit meinen Rechten, durch die echte Route; `rev` = die gesehene Fassung; 409 `stale` · schon übernommen · nur von Hand; fehlen Werte, der Satz der Route |
| POST | `/api/v1/erp/assistant/handgriffe/{id}/drop` · `/done` | staff (Gespräch: selbst · Admin) | **Weg** · von Hand erledigt (Entwurf freigegeben, `result`) |
| GET | `/api/v1/erp/assistant/pins/{object_id}` | staff | Meine offenen Vorschläge an einem Datensatz |
| GET | `/.well-known/oauth-protected-resource` · `/oauth-authorization-server` · `/openid-configuration` | – | **MCP**: wo und wie man sich anmeldet (RFC 9728 · 8414) |
| POST | `/api/v1/mcp/oauth/register` · GET `/authorize` · POST `/token` | – (PKCE, signiert) | OAuth 2.1 für jeden Claude-Client: anmelden (ohne Speichern) · weiter zu `/erp/verbinden` · Code oder Erneuerung gegen Zugang (`mcp.grant`) |
| GET · POST | `/api/v1/mcp/oauth/request?r=` · `/approve` | staff | Die Seite «Claude verbinden»: wer will · erlauben/ablehnen → Adresse zurück zum Client |
| POST | `/api/v1/mcp` | – (Zugang aus MCP) | **Das Protokoll** (JSON-RPC: `initialize` · `ping` · `tools/list` · `tools/call`) als die Person; ohne Zugang 401 mit `resource_metadata`; GET 405 |
| PUT | `/api/v1/mcp/upload/{link}` | – (signierter Link aus `datei_ablegen`) | **Eine Datei hinein**: unverändert in den Korb, als die Person des Links, genau einmal (`mcp.receive`, `mcp.upload`), ≤ 30 MB, Verbindung offen; zurück der Schlüssel `file` für den Dokument-Vorschlag |
| WS | `/api/v1/erp/dictation/live` | staff (Token als erste Nachricht) | **Mitschreiben**: `{token}`, dann PCM (16 kHz, 16 Bit, mono), `{end}` → `{ready}` · `{now}` · `{text}` · `{done, complete}` oder `{problem}`. Nur direkt am Dienst (`BACKEND_URL`), das Hosting reicht keinen WebSocket durch; steht nicht im OpenAPI |
| POST | `/api/v1/erp/dictation` | staff | **Am Stück abschreiben** (multipart `file` ≤ 14 MB, `seconds`) → `{text}`; 422 am Feld `file`, 503 wenn ein neuer Versuch hilft |
| GET | `/api/v1/erp/tasks` | staff | **Aufgaben**: meine und jede, die ich nehmen kann (früheste zuerst), beim Admin alle mit wem sie hat, bei allen «!» wo niemand im Personal sie kann (`services/tasks.view`) |
| POST | `/api/v1/erp/tasks/{key}/take` | staff | Eine Aufgabe **nehmen** – ersetzt meine bisherige; hat sie schon jemand, 409 (`tasks.take`) |
| GET | `/api/v1/erp/time/{object_id}?month=` | staff (selbst · Admin) | **Zeiterfassung** einer Person: Konto, Ferien, Verträge, Buchungen, ein Monat (`services/time_view`) |
| POST | `/api/v1/erp/time/{object_id}/swipe` | staff (selbst · Admin) | Kommen ↔ Gehen, Serverzeit, ein Schlüssel je Wisch (idempotent; eine Richtung, die schon gilt, schreibt nichts) |
| POST | `/api/v1/erp/time/{object_id}/entries` · `/entries/preview` | staff (selbst · Admin) | **Ein Eintrag** (Stempel nachtragen/korrigieren, Absenz, Buchung = Admin, Rücknahme; der Nachweis ist ein Dokument im Feld `time.proof`) / dieselbe Regel als Vorschau, ohne zu schreiben (`time_entries.record` · `preview`) |
| POST | `/api/v1/erp/records/{object_id}/pay/expenses/{document}/confirm` | admin | **Quittung bestätigen** (Betrag, Art Reise · Übrige, Tag, Wort): eine Zeile Spesen im offenen Monat, Ereignis `pay.expense_ok` ohne Betrag (`payroll_time.confirm_expense`, privat) |
| POST · PUT | `/api/v1/erp/pay/companies/{object_id}/runs/{month}/order` · `/api/v1/erp/pay/companies/{object_id}/checker` | admin | **Zweite Person** (E7, T11): den Zahlungsauftrag des Monats als Papier für sie erstellen (`pay_journal.make_order`) · sie hinterlegen, leer = die Datei entsteht allein (`pay_journal.set_checker`), privat |
| POST | `/api/v1/erp/records/{object_id}/staff-facts/notice/preview` | admin | **Kündigung prüfen**, ohne zu speichern: Austrittstag Schritt für Schritt, Hinweise, nichtig mit erstem Tag (`leaving.preview`, privat) |
| POST | `/api/v1/erp/records/{object_id}/pay/uvg` | admin | Papier **«Abredeversicherung»** zum Austritt ablegen – fest, ohne Betrag, Feld `staff.uvg` (`payroll_exit.uvg_paper`, privat) |
| GET · POST | `/api/v1/erp/records/{object_id}/pay/certificates/{company}/{year}` · `/release` | admin | **Lohnausweis** eines Jahres: Vorschau (speichert nichts) · prüfen und freigeben mit Prüfsumme (`payroll_year.release_certificate`, privat) |
| GET · POST | `/api/v1/erp/pay/companies/{object_id}/years/{year}/{kind}` · `/release` | admin | **Jahresliste** `ahv` · `suva` · `pk`: Vorschau · freigeben (Suva mit `expected`), privat |
| POST | `/api/v1/erp/time/{object_id}/contracts` | admin (im Dienst) | Neuer Vertrag ab Stichtag, mit Lohn (Austritt = Kündigung; nach A ein Wiedereintritt) |
| GET · POST | `/api/v1/erp/templates` · GET · PATCH `/{nr}` | staff | **Vorlagen** lesen, anlegen (Name), den Namen ändern nur vor der ersten Fassung (`services/templates`, `name_problem`) |
| GET · POST | `/api/v1/erp/articles` · GET · PATCH `/{nr}` | staff | **Artikel** (E8, `services/articles`): Liste (Nummer oder Name), anlegen (Name), den Namen ändern nur vor der ersten Fassung; Stammdaten Mindestbestand, Prüfintervall, Garantie, «aktiviert» mit Anschaffungswert und -datum (nur Betriebsmittel, `asset_problem`) |
| POST | `/api/v1/erp/articles/{nr}/check` | staff | **Prüfen vor dem Freigeben** (`x-draft`): Lücken, Vergleich zur jüngsten Fassung, ob die Frage R20 kommt, neue Nummer, zweite Person, der Satz, der anhält – nichts gespeichert |
| POST | `/api/v1/erp/articles/{nr}/versions` · `/versions/{n}/confirm` | staff (Fähigkeit «Konstruieren» · Admin) | **Fassung freigeben** (`content`, `reason`, `name`, bei ab der zweiten `interchangeable` · `previous` · `use_up_until` · `use_up_order` (E10b: bis dieser Auftrag fertig ist); T1; Nein → ein neuer Artikel; `use_up_until` freiwillig) · **bestätigen** als zweite Person (T9, nie wer freigab, genau einmal) |
| GET | `/api/v1/erp/articles/tags?q=` | staff | **Merkmale im Gebrauch** (aus der jüngsten Fassung jedes Artikels, häufigste zuerst) – Vorschläge für die Spezifikation (`articles.tags_in_use`) |
| POST | `/api/v1/erp/articles/{nr}/versions/{n}/onshape` | staff (Fähigkeit «Konstruieren» · Admin) | **Nummer nach Onshape** nachholen, wenn sie nach der Freigabe nicht geschrieben wurde (`articles.rewrite`, 409 `onshape` mit Satz); der Stand steht an der Fassung (`onshape` · `onshape_note`) |
| POST · GET | `/api/v1/erp/articles/{nr}/step` · `/label?n=` | staff | **STEP holen** aus Onshape als Dokument «3D-Modell» am Artikel · **Etikett** 62 × 29 mm als HTML (QR «Nr-n»), gedruckt über den Browser |
| GET · POST | `/api/v1/erp/articles/{nr}/pieces` · GET `/pieces/lines?party=&company=` | staff | **Bestand** (E9, `services/pieces`): je Fassung frei, im Auftrag, gesperrt, unterwegs, Mindestbestand · **Eingang** (`origin` Lieferant · Kunde · gefunden, Anzahl, Los, Zeugnis, Ware-Zeile `line`, Grund, Halter) · offene Ware-Zeilen des Lieferanten |
| GET | `/api/v1/erp/pieces?q=&for=grip\|place` | staff | **Stücke suchen** (`pieces.search`): Nummer des Stücks oder Nummer und Name seines Artikels; `grip` die freien zuerst, `place` die Lagerplätze (Betriebsmittel) zuerst; je Treffer der Zustand, verschrottete nie, höchstens 16 |
| GET · POST | `/api/v1/erp/pieces/{nr}` · `/move` · `/block` · `/unblock` · `/scrap` · `/scrap/paper` · GET `/label` | staff | **Das Stück**: Ort als Kette, Umlagern (`holder`, `scanned`), Sperren mit Grund, Verschrotten (T12, 409 `gate_T12`), Papier «Auftrag zum Verschrotten», Etikett 62 × 29 mm |
| GET · POST | `/api/v1/erp/orders/{nr}/finish` · POST `/finish/{id}/undo` · `/finish/delivery` · `/finish/protocol` · `/finish/conformity` | staff | **Der Schluss** (E13, `services/finish` · `finish_papers`): je Stück der Stand · «Abschliessen» (`target`, `holder`, `scanned` oder `reason`; T5 · T6 · T10 als 409 `gate_Tn`) · Zurücknehmen mit Grund · Lieferschein · Prüfprotokoll · Konformitätserklärung eines Stücks |
| GET · PUT | `/api/v1/erp/orders/{nr}/dates` · `/steps/{n}/date` · GET `/api/v1/erp/week` | staff | **Termine** (E14): je Schritt Tag, bis, Personen (leer = entfernt) · die Woche mit Warnungen |
| GET · POST | `/api/v1/erp/orders/{nr}/loop` · POST `/loop/next` · `/skip` · `/end` · `/keep` | staff | **Wiederholung und Miete** (E15): Stand der Kette · beginnen (`every`, `first_on`, `until`) · jetzt anlegen · Termin auslassen · kündigen zum · trotz Mahnung weiter, je mit Grund |
| GET · POST | `/api/v1/erp/articles/{nr}/supply` · `/ordered` | staff | **Ware fehlt** (E15): was die nächsten Termine brauchen, was unterwegs ist · «Bestellt» mit Menge |
| GET · POST | `/api/v1/erp/deadlines/{nr}` · `/drop` · GET `/api/v1/erp/pieces/{nr}/next-check` · `/inside` | staff | **Fristen** eines Dings, «Nicht mehr erinnern» mit Grund · Vorschlag aus dem Prüfintervall · was in einem Gerät steckt (Ausbau) |
| GET · POST | `/api/v1/erp/pieces/{nr}/asset` · `/retire` · `/{id}/void` · GET `/api/v1/erp/companies/{nr}/assets` | admin | **Anlage** am Stück, Abgang, Entfernen mit Grund · Verzeichnis am Stichtag |
| GET | `/api/v1/erp/orders/{nr}/costs` · `/api/v1/erp/companies/{nr}/result` | admin | **Kosten** eines Auftrags · das Jahr der Gesellschaft (`PRIVATE_ROUTE`) |
| POST | `/api/v1/erp/orders/{nr}/proofs/{fact}/confirm` | staff | **Befund ohne Nachweis bestätigen** (R47) mit Grund – nie, wer es machte |
| POST · DELETE | `/api/v1/erp/orders/{nr}/lines/{id}/pieces` · `/{stück}` | staff | **Ein Stück auf eine Position** setzen bzw. wegnehmen (S3, R62: nur abgeschlossen zum Kunden, nie gesperrt, höchstens einmal) |
| GET · PUT · POST | `/api/v1/erp/pieces/{nr}/conformity` · PUT `/case` · `/data` · `/points/{punkt}` · POST `/confirm/{punkt}` · `/take-over` | staff | **Die Mappe zur Konformität**: was gilt, was fehlt · einordnen · Angaben · einen Punkt beantworten · Übernommenes bestätigen · von einem Stück übernehmen. Nie eine Handlung der KI |
| GET · PUT | `/api/v1/erp/companies/{nr}/finish` · `/finish/proofs` · `/finish/signer` · GET `/claims?year=` | staff (ändern: Admin) | Fähigkeiten mit Nachweis · wer die Konformitätserklärung unterschreibt (leer = der Admin) · die Garantiefälle eines Jahres |
| POST | `/api/v1/erp/pieces/{nr}/split` · `/api/v1/erp/documents/{nr}/valid-until` | staff | **Abteilen** (eine Menge kleiner als der Rest eines freien Stücks wird ein neues Stück) · «gültig bis» eines Dokuments (Nachweis) |
| POST | `/api/v1/erp/documents/{nr}/handed` | staff (Büro · Admin, `money.issue`) | **Von Hand übergeben** (`services/unsent`): eine Offerte oder Rechnung kam ohne Mail zur Partei – danach ist «Senden» keine Aufgabe mehr; 409 `sent`, wenn nichts mehr zu senden ist |
| GET · POST | `/api/v1/erp/orders/{nr}/pieces` · POST `/{stück}/release` | staff | **Stücke im Auftrag**: greifen (ein gesperrtes nur mit `reason`, R17; nie in zwei laufenden, R8) · loslassen |
| GET | `/api/v1/erp/orders/{nr}/steps` | staff | **Der Ablauf eines Auftrags** (E10a, `services/steps.view`): je Schritt der Stand je Stück, wer dran ist, das Protokoll, die Stunden (der Admin alle, sonst die eigenen), der Satz von T2 |
| POST | `/api/v1/erp/orders/{nr}/steps/{n}/done` · `/skip` · `/steps/facts/{id}/undo` | staff | **«‹Schritt› erledigen»** an einem Stück (der Reihe nach, 409 `order`; ohne Scan mit Grund am Feld `reason`; T2 409 `gate_T2`) · **«Nicht nötig»** an einem «manchmal»-Schritt mit Grund · **Zurücknehmen** (gleich danach ohne Grund, sonst mit; 409 `undo`) |
| POST | `/api/v1/erp/orders/{nr}/steps/{n}/check` · `/steps/answers/{id}/correct` | staff | **Prüfen** (E11, `services/checking`): die zweite Person beantwortet die Prüfpunkte «jemand anderes» an einem wartenden Stück (T3: eine Fähigkeit aus «Wer» oder Admin, nie wer es machte, 409 `gate_T3`; am Foto nur, wo erlaubt) · **Berichtigen** einer Antwort mit Grund (neue Zeile, die alte bleibt; 409, wenn sie nicht mehr gilt). Beim Erledigen gehen die Antworten «wer es macht» mit (`done` · `answers`); nicht gut → Nacharbeit bzw. gesperrt (T4) |
| POST | `/api/v1/erp/orders/{nr}/steps/{n}/drop` · `/orders/{nr}/deviations` · `/deviations/{id}/confirm` · `/deviations/{id}/bill` | staff | **Abweichungen** (E11): einen Prüfpunkt weglassen mit Grund · «anders gemacht» mit Grund, mit Geld oder ohne · **bestätigen** als zweite Person (T8, nie wer verlangte, 409 `gate_T8`) · **«Verrechnen?»** (Fähigkeit «Büro» · Admin): eine Position, Preis 0 = Kulanz, genau einmal |
| POST | `/api/v1/erp/orders/{nr}/uses/{id}/bill` · `/uses/included` | staff (Fähigkeit «Büro» · Admin) | **Material mit Eigentumswechsel** (E12, R16, `services/uses`): eine Entnahme verrechnen (unser Material beim Kunden, Preis > 0) bzw. anrechnen (Material des Kunden, Preis < 0) als Position · «Im Preis enthalten» bzw. «Beigestellt» – je Entnahme genau einmal; beim «erledigt» gehen die Quellen mit (`done` · `uses`: gescannt, sonst Material mit Grund) |
| POST | `/api/v1/erp/orders/{nr}/version` | staff | **Neuere Fassung der Vorlage** (R24): übernehmen (nur vor dem ersten «erledigt», 409 `adopt`) oder die bisherige behalten mit Grund |
| POST | `/api/v1/erp/templates/{nr}/versions/{n}/confirm` | staff (Fähigkeit «Konstruieren» · Admin) | **Fassung einer Vorlage bestätigen** (E11, T9): ändert sie Prüfpunkte, gilt sie erst danach; nie wer freigab, genau einmal (409 `gate_T9`) |
| POST | `/api/v1/erp/tasks/let-go` | staff | **Loslassen** meiner Aufgabe (`tasks.let_go`, eine Zeile in `task_takes`); die Antwort ist wie `GET /erp/tasks` – die Aufgaben und darin `now` («Jetzt»: meine Aufgabe, die nächsten drei, meine laufenden Aufträge, `services/now.both`, EINE Rechnung) |
| GET | `/api/v1/erp/time/{object_id}/orders?month=` · `?year=` | staff (selbst · Admin) | **Stunden je Auftrag** eines Monats oder (E10b) eines Jahres – nie beides – aus «Nehmen» und den Stempeln, «ohne Auftrag» als eigene Zeile (`task_time.month`) |
| POST | `/api/v1/erp/time/{object_id}/work` | nur die Person selbst | **Zeit zuordnen** (`task_time.assign`): Tag, von, bis, Auftrag (leer: ohne) – gestempelte Zeit der letzten 7 Tage; eine neue Zeile in `task_takes` mit `until`, die jüngere gilt; Stempel und Lohn unberührt |
| POST | `/api/v1/erp/templates/{nr}/versions` | staff (Fähigkeit «Konstruieren» · Admin) | **Fassung freigeben** (`content`, `reason`, `name` – der Name gehört zur Fassung) – T1: Grund und keine Lücke (`versions.release`) |
| GET · POST | `/api/v1/erp/orders` · GET · PATCH `/{nr}` | staff | **Aufträge**: Liste, anlegen = freigeben (Vorlage, Fassung, Person, Termine), ändern nur Titel, Termine und «für die Firma · privat» bis zum ersten Papier (`services/orders`, `money.set_buyer`) |
| GET · PATCH | `/api/v1/erp/orders/{nr}/money` | staff | **Geld am Auftrag**: Positionen, Summen je Satz, Rechnungen, `may_issue` mit Satz; Saldo, Zustand, fällig, Geldereignisse, `may_pay` · `may_write_off` · `may_keep` (E3) · Zahlungsfrist |
| POST · PATCH · DELETE | `/api/v1/erp/orders/{nr}/lines` · `/{id}` | staff | Positionen (nach der Rechnung 409 `issued`; `services/money`); Ware mit Export trägt `hs_code` · `origin` · `customs_value` (E5b-2, nur Ware – sonst am Feld abgewiesen); eine Garantieverlängerung `warranty_piece` + `warranty_months` (E10b, beides oder keins, `money.extension_problem`) |
| POST | `/api/v1/erp/orders/{nr}/invoice/preview` · `/invoice` | staff | **Rechnung**: Vorschau ohne Nummer (`x-draft`) · stellen ohne Mail; mit Mail: `POST /erp/messages` mit `invoice` (`services/invoices`); über 0 mit Export ist es die **Proforma** (E5b-2, «Wert für Zollzwecke», `MoneyOut.invoice_word`) |
| POST | `/api/v1/erp/orders/{nr}/money/payments` · `/writeoff` · `/keep` | staff (Fähigkeit «Büro» · Admin) | **Geld kommt herein** (E3): Zahlung erfassen (vor der Rechnung mit Quittung; `online` abgewiesen; in EUR `chf` = der Betrag der Bank, Pflicht bei Überweisung – E5b-1; der Kurs daraus höchstens 10 % neben dem Monatskurs, sonst 422 am Feld `chf`, bar heisst die Quelle «Kasse» – E5b-2) · Rest ausbuchen mit Grund · Überzahlung behalten – je Satz (`services/payments`) |
| PUT · POST | `/api/v1/erp/orders/{nr}/money/ownership` · `/offer/preview` · `/offer` · `/accept` · `/reject` · `/{deposit\|partial}/preview` · `/{deposit\|partial}` | staff (Zusage: «Büro» · Admin) | **E4**: Eigentumswahl · Offerte (Vorschau `x-draft`, Freigabe löst die alte ab) · Zusage von Hand · `/reject` Ablehnung von Hand (`offers.reject_by_hand`) · Anzahlungs- und Teilrechnung (Prozent oder Betrag, ≤ Rest; `services/offers`, `invoices`) |
| POST | `/api/v1/erp/orders/{nr}/money/credit/preview` · `/credit` | staff (Fähigkeit «Büro» · Admin) | **Gutschrift** (E5a) zu einer Rechnung (`invoice`): `mode` `whole` · `lines` (je Position Menge oder Betrag netto) · `rates` (Betrag brutto je Satz), `reason`; höchstens der Rest, Satz der Rechnung; Vorschau ohne Nummer (`x-draft`); mit Mail: `POST /erp/messages` mit `invoice.paper` `credit` (`services/credits`) |
| POST | `/api/v1/erp/orders/{nr}/money/cancel/preview` · `/cancel` | staff (Fähigkeit «Büro» · Admin) | **Storno** (E5a): Gutschriften über alles noch Gutschreibbare, optional eine Rechnung «Stornogebühr» (`fee`); danach weist der Beleg jede Änderung ab (409 `cancelled`); Vorschau aller Papiere (`x-draft`) |
| POST | `/api/v1/erp/orders/{nr}/money/refunds` | staff (Fähigkeit «Büro» · Admin) | **Rückzahlung** (E5a) einer Überzahlung (`amount`, `day`, `method` ohne `online`, `payee`, `reference`), höchstens was eingegangen ist (`money.refundable`) und nicht online kam; Karte nur über den Webhook |
| POST | `/api/v1/erp/orders/{nr}/money/card-refunds` | staff (Fähigkeit «Büro» · Admin) | **Mit Karte erstatten** (E5 Runde 2, E2): `payment` (die Kartenzahlung), `amount` (Teilbetrag erlaubt), `key` (Schlüssel des Dialogs = Idempotency-Key) → zuerst `money.refund_requested` (eigene Sitzung), dann die Refund API, `money.refund_sent` · `money.refund_failed`; höchstens `card_refund_left` dieser Zahlung; gebucht erst durch den Webhook (`stripe_pay.card_refund`) |
| POST | `/api/v1/erp/orders/{nr}/money/reminder/preview` · `/reminder` | staff | **Mahnung** (E5a) zu einer Rechnung, die Stufe ergibt sich (1–3, Frist + 10 Tage, keine Gebühr); 409 `remind` mit Satz; mit Mail `invoice.paper` `reminder` (`services/reminders`) |
| POST | `/api/v1/erp/money/events/{id}/confirm` | staff (Fähigkeit «Büro» · Admin) | **Bestätigung senden** (R1) einer Zahlung oder Rückzahlung: Mail ohne MWST über `outbox` (`payments.confirm` ↔ `confirm_problem`, 409 `confirmed` – mit `again` neu senden); Ereignis `money.confirmed`; die Karte bestätigt von selbst |
| POST | `/api/v1/erp/money/events/{id}/reverse` | staff (Fähigkeit «Büro» · Admin) | **Gegenbuchen** – genau einmal, mit Grund; eine Online-Zahlung nie von Hand |
| POST | `/api/v1/erp/companies/{nr}/bank-file/preview` · `/bank-file` | staff (Fähigkeit «Büro» · Admin) | **Bankdatei** camt.054/053 (multipart `file`, ≤ 5 MB, kein DOCTYPE): je Gutschrift und (E6-3, `debits`) je Belastung `matched` · `known` · `unmatched` mit Satz – eine Belastung nur über die Zahlungsreferenz einer Lieferantenrechnung · Übernehmen bucht die zugeordneten (Weg `bank`, Referenz der Bank) und legt das Dokument «Bankauszug» an die Gesellschaft; dieselbe Datei zweimal bucht nichts (`services/bank_file`) |
| GET | `/api/v1/erp/companies/{nr}/open-items?after=` | staff | **Offene Posten** einer eigenen Gesellschaft – die ältesten fälligen zuerst, 30 je Seite, je Posten seine Währung, `sums` je Währung (E5b-1) |
| POST | `/api/v1/erp/orders/{nr}/money/bills/preview` · `/bills` · `/api/v1/erp/companies/{nr}/money/bills/preview` · `/bills` | staff (Fähigkeit «Büro» · Admin) | **Lieferantenrechnung** (E6-1, `services/expenses`): aus dem Dokument der Art «Lieferantenrechnung» (`document`), Lieferant (`party`), Nummer (je Gesellschaft und Lieferant einmal, sonst 409 `duplicate`), Datum, Fällig, Währung, Positionen (Ware · Kosten, an der Gesellschaft nur Kosten mit `cost_kind`), MWST je Satz wie gedruckt (`taxes`), Grund bei Summe unter 0; Vorschau `x-draft` (Zeilen, Hinweise, Franken) · Buchen mit Journalnummer, das Dokument danach eingefroren im Feld `money.bill`; fehlt der Monatskurs, 409 `rate` |
| POST | `/api/v1/erp/orders/{nr}/money/imports` · `/api/v1/erp/companies/{nr}/money/imports` | staff (Fähigkeit «Büro» · Admin) | **Einfuhr** (E6-2, `expenses.book_import`): aus dem Dokument der Art «Veranlagungsverfügung Einfuhr» (`document`), belastet von (`party`, Spediteur oder Zollverwaltung), Nummer, Datum, Fällig, Einfuhrsteuer in CHF (`tax` > 0); an der Gesellschaft mit `cost_kind`; Journalnummer, das Dokument danach eingefroren im Feld `money.import`; ohne Vorschau |
| GET | `/api/v1/erp/companies/{nr}/money/expenses` · `/payables?after=` | staff | **Ausgaben** einer eigenen Gesellschaft je Kostenart und Lieferant mit Saldo, die Papiere, die auf das Buchen warten · **offene Lieferantenrechnungen**, fällige zuerst, 30 je Seite, Summen je Währung (E6-1) |
| POST | `/api/v1/erp/money/vouchers/{id}/payments` · `/writeoff` · `/keep` · `/reverse` | staff (Fähigkeit «Büro» · Admin) | **Am Ausgabe-Beleg** (E6-1): Zahlung an den Lieferanten (nie online, nie vor der Lieferantenrechnung, `payments.out_payment_problem`), Rest ausbuchen (Skonto), Zuviel behalten, Gegenbuchen (`event`) – dieselben Stellen wie beim Verkauf (`services/payments`) |
| POST | `/api/v1/erp/money/vouchers/{id}/lines/{line}/order` | staff (Fähigkeit «Büro» · Admin) | **Eine gebuchte Position gehört zu einem anderen Auftrag** derselben Gesellschaft (leer: wieder zu dem ihrer Rechnung) – nur die Kosten wandern (`expenses.move_line`; gelesen über `expenses.order_lines`) |
| PUT | `/api/v1/erp/orders/{nr}/money/currency` | staff | **Währung des Belegs** (E5b-1): CHF oder EUR, bis zum ersten Papier (409 `issued`, `money.set_currency`); die Preise bleiben Zahlen |
| GET · POST | `/api/v1/erp/rates` | admin | **Kurse** (E5b-1, `services/fx`): je fremde Währung im Gebrauch zwölf Monate und der nächste · einen Kurs eintragen (ESTV-Monatsmittel; append-only, der jüngste gilt; `entry_problem` am Feld) |
| GET · POST | `/api/v1/erp/companies/{nr}/periods` | staff · admin | «Abgeschlossen bis» lesen · schliessen (nur vorwärts, höchstens bis Ende des laufenden Monats, `services/periods`) |
| GET · PUT | `/api/v1/erp/time/companies/{object_id}` · `/rules` | staff · admin | Feiertage und Regeln des Landes einer eigenen Gesellschaft / Kanton setzen (die Frist des Nachweises gilt fest je Absenzart) |
| GET | `/api/v1/erp/time/companies/{object_id}/proposal?year=` | admin | Vorschlag der Feiertage (OpenHolidays) – geholt, nicht gespeichert |
| POST · DELETE | `/api/v1/erp/time/companies/{object_id}/holidays` · `/{holiday_id}` | admin | Feiertage übernehmen / einen entfernen (Soft-Delete) |

## Unternehmen (`services/sites.py`)
`company_settings` trägt **mehrere** Firmen: eigene Gesellschaften (`is_own`) mit voller
Rechtsidentität und fremde (nur `EXTERNAL_FIELDS`: Name, Rechtsform, UID). Genau eine eigene
ist **Betreiber** (`is_operator`, partieller Unique-Index; ohne Markierung tolerant die
älteste). Die EINE Auflösung: `find_operator()` (rein lesend), `by_object_id()`,
`require_own()`, `company_of_person()` (die Gesellschaft einer Person: ihre Firma, wenn sie eine
unserer ist – dieselbe Angabe ist die Gesellschaft der Anstellung, `time_book.company_id` –, sonst der
Betreiber), `company_for_country()` (aus `owners()`: **Land ≻ Region ≻ Betreiber** als EINE
Regel, einmal geladen – auch Weltkarte `territory_map`/`country_map` und die Aufräum-Regel in
`set_territory` fragen sie; Lesepfade nehmen `find_operator`, `operator()` legt an und gehört dem Start), `resolve()` (erkennen über `uid_key`/`name_key`
oder anlegen; die Identität – Name, Rechtsform, UID, fremd nur `EXTERNAL_FIELDS` – prüft für Anlegen,
Ändern und Nennen EINE Regel: `identity_problem` ↔ `assert_identity`), `legal_name()` (Name + Rechtsform, ohne «AG AG»). **Nie**
`CompanySettings.id == 1` oder ein blosses `.first()` (`tests/test_sites.py`).
`ENTITY_FIELDS` (je Gesellschaft); eine Plattform-Konfiguration in der Datenbank gibt es nicht
(der Maps-Schlüssel kommt aus dem Deploy). Die
Kontakt-E-Mail einer eigenen Gesellschaft schreibt allein das Postfach (`mailbox._contact`).

## Konventionen
- Soft-Delete (`is_active=false`), kein hard delete – die Spalte nur, wo gelöscht wird
  (`models/base.SoftDeleteMixin`); `TimestampMixin` trägt nur `created_at`/`updated_at`.
  `is_active` (Soft-Delete) und `status` (fachlich) sind zwei Achsen.
- **Jede Sperre an einer Stelle** (`core/locks`: die Räume `TICK` · `HANDGRIFF` · `TALK` · `SPAM` · `PAYROLL` · `JOURNAL` · `VERSION` · `PIECE` · `STEP` · `LOOP`, die Schlüssel `STARTUP` · `SEAL` · `TASKS`; `xact` bis zum Ende der Transaktion, `hold`/`let_go` über Commits hinweg auf eigener Verbindung – der Takt; Wächter `test_locks`).
- UTC-Timestamps; Pydantic v2 (`model_validate`, `model_dump`,
  `ConfigDict(from_attributes=True)`); SQLAlchemy 2.1 (`Mapped[T]`, `mapped_column`).
- **Fehler**: `raise NotFound("…")`, `Invalid(…)`, `Conflict(…)` … aus `domain/errors` (eigener
  Code: `Conflict("…", code="stale")`); EIN Übersetzer `main.rejected_handler` →
  `{detail, code, field?}`; eine 422 (Schema) trägt `field` und `fields` (je Feld der Satz).
  Kein `HTTPException` ausserhalb von `main.py` (`tests/test_errors.py`).
- **Jedes Feld einer Handlung erklärt sich** (`Field(description=…)`, Grenzen als `max_length`,
  `pattern`, `json_schema_extra`; Listen aus der Fachschicht erzeugt) – die KI liest genau das
  (`handgriff.operations` → `handlung`). Nie still kürzen oder umdeuten: abweisen mit Satz
  (`tests/test_felder_erklaert.py`).
- **Betriebsmeldungen** nur über `core/report` (`info` · `warn` · `error`, eine JSON-Zeile mit Stufe; kein
  `print` daneben, Wächter `tests/test_report.py`); ERROR per Mail: einmal `infra/setup-meldungen.sh`.
- **Rechte**: die Türen der Routen `require_employee` · `require_admin` lesen die Regeln `erp` · `admin`; `policy.require(actor, "time.contract")` (Tor) · `policy.may(…)` (Auskunft) –
  die Regeln in `domain/policy.RULES`; `policy.is_staff` · `is_admin` · `inside` (System oder
  Personal). Kein Rollenvergleich daneben (`tests/test_policy.py`).
- **Gespeichert wird am Ende der Anfrage** (`core/database.get_db` über `DB` =
  `Depends(get_db, scope="function")`: ohne Fehler `commit`, sonst `rollback`, vor der Antwort).
  Kein Router und kein Dienst einer Anfrage ruft `commit` – `flush` genügt für eine Nummer;
  Hintergrundarbeit (Takt, Abgleich, Diktieren) hat eigene Sitzungen und speichert je Einheit.
  Was nach aussen geht, meldet sich bei `core/outside.after` (läuft nach dem Speichern) bzw. ruft
  `outside.now` (im Probelauf eines Handgriffs `NeedsHand`). Jede Route beschreibt sich im
  Docstring in einem Satz – daraus kennt die KI die Handlungen (Wächter `test_handgriff`).
- **Das Log schreibt die Datenbank** (`domain/log`, `docs/konzept/lernende-firma.md` §1): kein
  Dienst protokolliert Zeilen-Änderungen selbst. Ein Dienst schreibt nur **Ereignisse**, die
  keine Zeile ändern (`services/log.event`). **Jede Route mit Datenbank setzt einen
  Handelnden** – `get_current_user` (die Person) oder `dependencies=[public("web" | "link" |
  "webhook" | "login" | "probe")]` oder, beim Takt, `core/oidc.require_tick` (das System, `job`); eine eigene Sitzung (Start, Job, Skript) bekommt ihn über
  `core/actor.system_session` bzw. `act`. Ohne Handelnden scheitert jedes Schreiben
  (`tests/test_log.py` prüft jede Route).
- **Pydantic verwirft unbekannte Felder still** – ein neues Feld gehört in Request-Schema
  **und** Dienst; ein Feld, das die Oberfläche nicht anbietet, verwirft der Dienst
  ausdrücklich.
- Personal-Prüfung nur über `domain/policy` (`STAFF_ROLES` auch in `require_employee`).

## Env-Variablen
`/.env.example` nennt **nur, was der Code auch liest**. Pflicht lokal: `DATABASE_URL`,
`FIREBASE_PROJECT_ID`. Optional: `INITIAL_ADMIN_EMAIL`, `GOOGLE_CLIENT_ID`/`_SECRET`
(Gmail), Stripe-Schlüssel (`docs/stripe-setup.md`), `ANTHROPIC_API_KEY` und `AI_DAILY_CAP_CHF` (Deckel in Franken), `VERTEX_PROJECT`/`VERTEX_REGION` (Bedeutungs-Zahlen, setzt der Deploy; einmal `infra/setup-vertex.sh`), `VERTEX_VOICE_REGION` (wo Google abschreibt; `eu` = EU-Verbund)
(KI, `docs/dokumente.md`), `GOOGLE_MAPS_API_KEY` (Adress-Suche, `infra/README.md`), `FILES_BUCKET` (Datei-Ablage, setzt der Deploy; leer = in der DB), `LINK_SECRET` (signierte Links, `core/signed`; leer = nur Newsletter-Links, abgeleitet aus `DATABASE_URL`, Warnung im Log; Claude und Postfächer lassen sich dann nicht verbinden), `GMAIL_TOPIC` (Gmail meldet neue Mails über Pub/Sub, setzt der Deploy; einmal `infra/setup-gmail-push.sh`; leer = der Takt holt ab), `TICK_AUDIENCE`/`TICK_SERVICE_ACCOUNT` (der Takt, setzt der Deploy; leer = kein Takt, 503), `BACKEND_URL` (die direkte Adresse des Dienstes für das Gespräch live, setzt der Deploy; leer = über dieselbe Adresse). Secrets nie im Repo.

## Tote Stellen finden
```bash
cd backend && python -m scripts.deadcode              # beide Seiten
cd backend && python -m scripts.deadcode --backend    # nur das Backend
```
Jede Fundstelle ist ein **Hinweis**, kein Urteil: ein Endpunkt wird über den Router
aufgerufen, ein Wächter über den Test.
