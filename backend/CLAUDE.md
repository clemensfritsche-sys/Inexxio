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
Einrichten (Datenbank mit pgvector, `backend/.env`, was die Anmeldung lokal braucht): `README.md`.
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
| Artikel (E8, `PROCESS_CORE.md`) | `articles.py` (anlegen, Stammdaten, `check`, `release` unter `locks.VERSION` – Nein → `_replace`, `confirm`, `fetch_step`, die Unterlagen `_papers_problem` in den Feldern `article.step` · `article.file`, eingefroren über `documents.FROZEN` und `lock_problem`; `article_package.py`: das ZIP für den Lieferanten, die Nummer nach Onshape über `outside.after`, ihr Stand je Fassung `onshape_states`, nachholen `rewrite` ↔ `rewrite_problem`, Merkmale im Gebrauch `tags_in_use`, `label_html`, Pflichtfeld `article.purchase`); rein `domain/article.py` (Inhalt, Merkmale `clean_tags` · `tags`, Lücken, Wechsel R20 Ja · Nein, zweite Person, Zustände, Tore T1 und T9), `domain/warranty.py` (gesetzliche Gewährleistung abgeleitet, Garantie zusätzlich, ab Lieferung bzw. Abnahme); `versions.append` ist die eine Schreibstelle einer Fassung |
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

## API-Endpunkte
Die Liste steht im Code, nicht hier: jede Route in `app/routers/*.py` (registriert in `main.py`), Zweck im Docstring,
Recht an der Tür (`require_admin` · `require_employee` · `get_current_user` · `public(…)`, dazu `policy.require` im
Rumpf); generiert mit jedem Feld in `backend/openapi.json`. Suchen:
```bash
grep -rn '@router\.' app/routers                         # Methode und Pfad
grep -n '"/api/v1/erp/orders' openapi.json                # ein Bereich mit Schemas
```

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
`/.env.example` nennt **nur, was der Code auch liest**; gelesen wird `backend/.env` (`core/config`, der Startordner). Pflicht lokal: `DATABASE_URL`,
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
