# Backend – FastAPI (Python 3.12)

> **Ist-Stand.** Wie das Backend so geworden ist (Rundenberichte, Testnotizen), steht in
> `docs/history/2026-10-backend-claude-md-chronik.md`. Die Prozesslogik steht in
> `PROCESS_CORE.md`, die Regeln als prüfbare Sätze in `SYSTEM_LOGIC.md`. Im Zweifel gilt der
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
- **Basis `161`**: `alembic/versions/161_baseline.py` führt `161_baseline.sql` aus (das Schema
  bis 161, eingefroren aus `pg_dump --schema-only`, nie von Hand ändern). Eine DB, die schon
  auf 161 steht, bekommt nichts; die nächste Migration ist `162`.
- **Der Start** (`main.lifespan`, unter einem Advisory-Lock): die Trigger aus der
  Fachschicht neu schreiben – `statuses.terminal_guard_sql` (Endzustand),
  `log.append_only_sql` (jede Tabelle aus `log.APPEND_ONLY`: Zeiterfassung, Personalangaben, Lohn-Sätze) und
  `log.triggers_sql` (die Funktionen des Logs, `log`/`log_seal` unveränderlich, je Tabelle
  der Zeilen-Trigger `trg_log_row`); scheitert das, startet er nicht. Danach, je in eigener
  Sitzung (Handelnder: das System, `start`) und nur mit Warnung bei Fehlschlag: der Betreiber
  als nummerierter Datensatz (`sites.operator`), die Rechtstexte als Dokumente
  (`legal.adopt_templates`, nur solange es noch keine gibt) und das Siegel des Logs für jeden
  abgeschlossenen Tag (`log.seal_due`; danach alle 5 Minuten im Takt, `services/tick`). Admin wird nur `initial_admin_email`,
  beim Login (`core/auth`).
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
│                       actor.py (WER handelt: act, public(…), system_session) ·
│                       auth.py (Firebase-JWT, get_current_user, require_employee, require_admin;
│                       nur bestätigte Adressen) · clock.py (**die eine Uhr**: jetzt/heute in Europe/Zurich, `utcnow`, Tag `day` «24.10.2026», `stamp`) ·
│                       signed.py (signierte Links, LINK_SECRET) ·
│                       oidc.py (der Takt: Google-Token prüfen, require_tick) ·
│                       reading.py (ein Lesedurchgang `once` – `tasks.collect`: Zeiterfassung,
│                       Personalangaben, Abrechnungen, Personen je Frage einmal; ausserhalb frisch)
├── domain/           ← der fachliche Kern: KEINE DB, KEINE Services
│   ├── statuses.py   ← jeder Zustand: Beschriftung, Ampelton, Achsen, stock, terminal
│   ├── modules.py    ← die Prozessschrittmodule (MODULES) und was jedes deklariert; je Modul
│   │                   `clean_config` ↔ `config_schema` (JSON-Schema → `ModuleInput`, Wächter
│   │                   `test_module_config_schema`)
│   ├── capture_types/← Erfassungspunkt-Typen (text · yes_no · photo · signature · measure)
│   ├── sampling.py   ← die Stichprobe als EINE Zahl
│   ├── chain.py      ← die Kettenregel (an Artikel-Vorlage UND Auftrag)
│   ├── order_date.py ← das eine Datum am Auftrag: «bis» · «ab», `problem` ↔ `clean`
│   ├── loop.py       ← die Wiederholung: Takte, Kalender (wie ein Dauerauftrag), Wahl je Zeile,
│   │                   Prüfung der Einstellung (`problems` ↔ `clean`), Zustände (`STATES`)
│   ├── log.py        ← das Log: Funktionen und Trigger (wer handelt, Zeilen, Ereignisse,
│   │                   unveränderlich, Schwärzen, Siegel), OBJECT (Tabelle → Ding),
│   │                   TABLE_WORDS (ein Wort je Tabelle für den Verlauf)
│   ├── voucher.py    ← der Beleg: Direction, Stufen, Steuer (VAT_RATES, vat_split,
│   │                   vat_choices nach Anschrift), Saldo (balance), Mahnstufen, Wörter
│   ├── currency.py   ← Währungen (ISO 4217) mit ihren Nachkommastellen
│   ├── incoterms.py  ← die elf Klauseln der Incoterms 2020 mit Erklärung
│   ├── communication.py ← Kanäle (auch die Notiz), Rollen, Versandarten, Betreff/Anliegen, overdue (2 h), Signatur
│   ├── newsletter.py ← Quellen der Einwilligung, Gültigkeit der Bestätigung
│   ├── timekeeping.py← Zeiterfassung: Absenzarten (je EINE Wirkung), Regeln CH (ArG/OR),
│   │                   Hinweise, Reglement-Texte (ⓘ), append-only-Trigger
│   ├── uid.py        ← UID-Normalform und Prüfziffer (eCH-0097); die UID einer Firma liest `sites.uid_of`
│   ├── document_states.py ← die Zustände eines Dokuments (eigener Katalog, nicht in `statuses`)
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
├── dump_statuses.py  ← domain/statuses.py + document_states.py → frontend/src/lib/status-catalog.ts
├── dump_words.py     ← domain/words.py (die Kernwörter) → frontend/src/lib/words.ts
├── dump_vocab.py     ← Schlüssel und Wörter aus domain/… → frontend/src/lib/vocab.ts
├── deadcode.py       ← «was liest eigentlich niemand mehr?» (beide Seiten)
├── measure_verlauf.py← Messung: Verlauf und Aufgaben bei 50'000 Nachrichten (rollt zurück)
├── build_geoip.py    ← DB-IP Lite → IP→Land (im Docker-Build)
├── inter_widths.mjs  ← die Breiten der Schrift Inter, im Browser gemessen → assets/fonts/inter-widths.json
│                       (damit `a4` Zeilen und Seiten eines Papiers rechnet; neu, wenn die Schrift wechselt)
├── invariant_report.py · scenario_report.py  ← lesen tests/invariants.py · tests/matrix.py
```

### Wo was steht (`services/`)
| Bereich | Datei(en) |
|---|---|
| Prozess-Engine | `release.py` (Freigabe: `_checked` – dieselbe Prüfung für den Entwurf –, `pick_problem` ↔ `unpickable`, Übernahme), `process.py` (Laufzeit-Schreibweg: `_pass`, `confirm_step`, `advance_payments`, Durchlauf, Ende, Rückkehr; `lock_orders`), `order_state.py` (nur Ableitungen: Auftragsstatus, Rückführungskette, Halt, Arbeitsliste, Abweichung, Log-Seiten), `orders.py` (Entwurf prüfen, anlegen), `order_view.py` (wie ein Auftrag gezeigt wird: `steps_view`, wer was sieht `involved` · `visible_steps`, `response`, Nachbarn `related`, FIFO und Stückwahl für den Entwurf – hinter `routers/orders`), `materialize.py`, `loop.py` (die Wiederholung: `freeze` bei der Freigabe, `problem` = warum gerade kein Nachfolger, `create_next` über `orders.create_order`, `end`, `view`, `todo_items`; Kalender und Wahl in `domain/loop.py`) |
| Prozessbild, Protokoll, Journey, Genealogie | `flow.py`, `record.py`, `journey.py`, `genealogy.py` |
| Module | `capture.py`, `sampling.py`, `consumption.py`, `places.py`, Beleg: `voucher.py` (Kern: lesen, Ableitungen, Anlage, Rahmen) → `voucher_head.py` (Belegkopf, Anschrift, Positionen) → `voucher_money.py` (Geld-Zeilen, Erstattung, QR, anstehende Papiere) → `voucher_rules.py` (`REQUIRED_FOR` · `NEEDS` → `gaps`, Eigentum und Anfrage als Grund ↔ Tor) → `voucher_input.py` (was hereinkommt: Mail oder nur ablegen, Zahl, Betrag, Frist, Tag, Text, Partei) → `voucher_offer.py` (Verben bis zur Zusage) · `voucher_billing.py` (Verben ab der Zusage: Rechnung, Geld, Papiere, Storno) → `voucher_actions.py` (`VERBS`, `can`, `assert_allowed`, `apply`) → `voucher_view.py` (`embed_data`) (+ `voucher_docs.py`, `a4.py` (die A4-Vorlage jedes Papiers), `legal.py`, `payment_list.py`, `stripe_pay.py`, `qrbill.py`) |
| Arbeitsschritt | `workstep.py` (Unterlagen und Hilfsmittel am Schritt: `problems` (gibt es sie?), `link` (Unterlage → Referenz mit Pflichtfeld `step.document` am Artikel bzw. Auftrag), `aids` (Instanzen mit Ort), `named_documents`); Form und Ort im Kern `domain/modules` (`guides` · `equips`, `clean_step`); geprüft über `article_process.step_problems` (eine Stelle für Vorlage, Entwurf und Freigabe) |
| Artikel, Instanzen, Bestand, Stückliste | `articles.py`, `article_process.py`, `article_names.py`, `instances.py`, `bom.py` |
| Personen, Adressen, Firmen | `people.py`, `address.py`, `address_book.py`, `sites.py`, `geography.py`, `geoip.py`, `phone.py` |
| Kommunikation | `spam.py` (Anfragen der Website: die KI liest zuerst, Spam wird aussortiert – `seen` (wer schon aussortiert ist, bleibt es: gleiche E-Mail oder Name + Firma, vor der KI; ist der Absender schon als Spam entschieden, still verworfen: `auto`) · `screen` · `hold` · `open_held` · `sender` · `by_sender` (je Absender eine Gruppe und eine Aufgabe) · `release` (je Anfrage) · `discard` (für den Absender), Ereignisse `inquiry.held` · `.released` · `.discarded`), `communication.py` (anlegen, Seiten `page`, «offen» als Abfrage), `mailbox.py` (verbinden, abgleichen, senden; `usable` = die eine Regel «das Postfach kann senden») + `mail_parse.py` (eine Gmail-Nachricht lesen: Text, Zitate, Anhänge, Massenpost – rein), `sending.py` (Senden: Dokumente und Beleg-Papiere in einer Mail, `send_problem` ↔ `assert_send`, `voucher_papers`, `attach`), `outbox.py` (jede Mail des Hauses: `deliver` – mit `documents` bekommt sie ihren Link und den einen Knopf –, `build`, `firm`, `signer`), `mail_link.py` (der Link einer Mail: `url`, `button`, `documents`, `person`, `first_of`), `mail_layout.py` (die eine Vorlage, `as_signer`, das Bild der Unterschrift `SIGNET`), `inquiry.py`, `newsletter.py`, `login_link.py` (der Anmeldelink im Kleid des Hauses) |
| Verlauf | `history.py` (ein Verlauf je Nummer: Nachrichten, Dokumente, Änderungen aus dem Log; `HIDDEN`), Wörter der Tabellen in `domain/log.TABLE_WORDS` |
| Lohn (Durchläufe 1, 2a, 2b, 3 A, 3 B) | `leaving.py` (Kündigung: `notice_problem` ↔ `assert_notice`, `preview` (fehlt das Schreiben: «Zugang beweisen»), `exit_day` – A aus EINER Quelle, der Kündigung (auch Aufhebung und Tod), ein Wiedereintritt = kein Austritt –, `has_left`, `death_due`; Kern `domain/leaving.py` – der Austrittstag Schritt für Schritt), `payroll_final.py` (Schlussabrechnung, rechnet nur: `leave_in`, `closing`, `time_until`; Ferienkürzung `cut` · `open_cuts`), `payroll_exit.py` (über dem Lauf: Aufgaben des Austritts `due` – dazu `pay-void` (Kündigung nichtig geworden); `correction_open`; Papier `uvg_paper`), `pay_slips.py` (die untere Schicht: gültige Abrechnungen `slips`, `events`, Zeilen von Hand, «steht der Monat in einer Datei?» `filed_months` · `not_filed`, was sich nicht mehr ändert `settled` (schliesst Absenzen, Verträge, Feiertage), Sperre `lock_lines` – die Zeiterfassung liest sie, ohne den Lauf zu importieren), `staff_facts.py` (Personalangaben: `write`, `confirm`, `at`, `contract_papers`, Schloss), `pay_rates.py` (Sätze der Gesellschaft je Stichtag; die Bundeswerte je Jahr fest in `domain/payroll_federal.py`, fehlt ein Jahr: Halt), `payroll.py` (Lauf: `compute` · `preview` · `release` (der Reihe nach, `order_problem`) · Zeilen von Hand · `make_file` – nur Abrechnungen, die in keiner Datei stehen, Papiere der Gesellschaft mit Schloss `admin_only` · `paid`), `payroll_docs.py` (Papiere Lohnabrechnung, QST-Abrechnung, Lohnausweis, Jahreslisten), `payroll_qst.py` (QST-Abrechnung, AHV-Akonto mit Betrag, fällige Aufgaben `due`), `payroll_year.py` (Jahresende: Lohnausweis und Jahreslisten – Vorschau, Freigabe `certificate_problem` ↔ `assert_certificate` · `year_problem` ↔ `assert_year`, Aufgaben `due`; Kern `domain/payroll_year.py`), `payroll_view.py` (Lauf, Person, Lohnzahlungen, Quittungen), `payroll_time.py` (Zeit im Lohn: `time_in` trägt aus der Zeiterfassung zusammen, Spesen `confirm_expense` (Monat `_expense_month`, Tor `pay_slips.not_filed`), Aufgaben `due` – EO, Unfall, QST-Anmeldung (Dokument `staff.registration`, Teil `staff:qst-in`; EINE Lesart `registrations_open`), Quittung; Familienzulage je Monat `month_claim` (auch am Unfalltag) + `pr.allowance_amount`, `qst_start`), Route `routers/pay.py`; Kern `domain/staff_facts.py` (Katalog, Prüfregeln, `pick`), `domain/payroll.py` (`Rates`, abgeleitete Werte, Rechenkern `calc`), `domain/payroll_time.py` (Zeit des Vormonats: Skala, Unfall, EO, Auszahlung (EINE Lohnart «Überstunden und Überzeit», 125 %), Überzeit nur als Anzeige, Pauschale, Familienzulage, Block «Zeit»), `domain/qst_tariff.py` (Tarifdatei lesen), `domain/pain001.py` (Zahlungsdatei), `domain/iban.py` |
| Zeiterfassung | `time_book.py` (das Buch einer Person `load`, Vertrag am Tag, Soll, Absenzen; das Ende aus der Kündigung `ends` → `Book.ends`, Wiedereintritt `starts_anew`, `company_id`; `trial` = eine Kopie für die Vorschau), `time_ledger.py` (das Konto `ledger` in ganzen Minuten, je Tag gerundet – `tk.whole`, Ferien als Jahresanspruch `entitlement` · `vacation_year` · `vacation_until`, Aufgaben `tasks`), `time_entries.py` (die EINE Schreibstelle `record`, `preview`, `swipe`, `payout_problem`; Absenzen schliesst der Lohn `absence_closed`, Stempel die 7 Tage), `employment.py` (Vertrag: jeder mit Lohn, `contract_problem`, `add_contract`, abgeschlossen mit dem Lohn `closed`) – die Zeit importiert den Lohnlauf nicht (nur `pay_slips`); eine Person sperrt `core/locks.person`, `time_view.py` (Antwort der Karte), `holidays.py` (Feiertage, Regeln der Gesellschaft) |
| Dokumente | `documents.py` (Anlage, Referenzen, Löschen, Suche), `access.py` (wer sieht was), `fields.py` (Pflichtfelder), `requirements.py` (was Module erwarten), `reading.py` (Lesen + Zuordnung; `pages.py` jede Seite eines PDF als Text, im Takt und auf Abruf; ein 3D-Modell liest die KI nur als `step.summary`), `domain/step.py` (STEP lesen: Masse mit fester Kennung, Toleranz, Grafik, Einheit am Wert), `composing.py` (Verfassen), `signing.py` (Unterschreiben: EINE Liste `signers` je Block mit Stand und Handlung `ask` · `sign`, `sign_here` = mein Block im ERP), `ai.py` (die eine Tür zur KI), `record_labels.py` (Datensätze benennen: Typ aus der Registry, `objects.TYPES`; EINE Regel für den Namen – die Suche `numbers` liefert Nummern, `labels` benennt, auch die Dokumente der Referenzsuche) |
| Der Takt | `tick.py` (`TASKS`: Siegel, Website-Statistik aufräumen (`site`), Wiederholungen (`loop`), Mails, Aufnahmen (`voice`), KI – je Aufgabe eigene Sitzung, Advisory-Lock, Zeitgrenze, Ereignis `tick.<name>`; `each` = die eine Schleife über Einträge: je Eintrag gespeichert, eine Ausnahme kostet nur diesen Eintrag, wird gemeldet und gezählt – `mail.follow_failed` · `talk.failed` · sonst `tick.item_failed`, nach `TRIES` aufgegeben; Fehlversuche zählt `log.tries`), Route `routers/internal.py`, Anmeldung `core/oidc.py` |
| Der Assistent (Phase 5, `docs/konzept/phase5-bauplan.md`) | `handgriff.py` (Handlungen aus den Routen `operations`, das Lesbare `reads` + `look` (jede lesende Route des Personals, als die Person, für die die KI arbeitet – ohne sie `ai_tools.reader` –, verworfen), `incomplete` (fehlen nur Werte → trotzdem ein Vorschlag), `call` über ASGI mit den Rechten der Person – Probelauf oder Übernehmen genau einmal; der Vorschlag im Log: `prepare` mit Probelauf, `run` = Übernehmen (wartet auf), `changes_of` (alt → neu, wie es jetzt ist), `drop`, `settle` (wartet auf, wie `run`); eine Route mit Datei beschreibt sich über die Felder ihrer Form, `open_at`, `open_where` – wo offene Vorschläge stehen, für «zu tun»), `talk.py` (das Gespräch: `say` (auch mit dem Text von Aufnahmen, `recordings`), die KI `answer` mit Werkzeugen lesen · abrufen · nachschlagen · vorbereiten · weglegen – sie führt nie aus; eine Sperre je Gespräch, «Stopp» über `talk.stop`; `stream` live in eigenem Faden, Text Wort für Wort, `catch_up` im Takt; `clean` putzt Steuerzeichen), `ai.py` (die Tür: `converse` mit Werkzeugen, Schritten live `on_step`, Text live `on_text`, `stopped`, Zwischenspeicher `cache_control`, Dauer `ms` je `ai.call`, Deckel in Franken), `ai_tools.py` (die Werkzeuge der KI mit EINEM ausdrücklichen Betrachter – der Person, für die sie arbeitet; `tools_for` lesen + `wissen`, `erp_tools` nachschlagen · abrufen · vorbereiten · weglegen; `reader` nur für «Auf einen Blick» und das Wissen; `catalog` = die Handlungen als Text für den Auftrag, aus den Routen), `memory.py` (im Wissen suchen: Notizen, Dokumente, entschiedene Handgriffe, pgvector), `pins.py` («Auf einen Blick»: offene Vorschläge + Wissen, das Wissen nur auf Bedarf (`refresh`), neu gewählt nur bei Änderung am Datensatz – die Marke ist seine jüngste Log-Id, `_mark`; der Takt rechnet nichts vorab), `follow.py` (Vorschläge aus einer eingehenden Mail, im Takt), `core/outside.py` (nach aussen erst nach dem Speichern; im Probelauf `NeedsHand`) |
| Sprache (Phase 4, `docs/konzept/phase4-bauplan.md`) | `recordings.py` (EINE Stelle: `start`, `add_chunk`, `stop`, `advance` – Abschnitte der Reihe nach über `ai.transcribe` → `recording.segment`, dann der ganze Text → `recording.done` (er geht in die Eingabe, die Person schickt ihn), Stücke weg; `due`/`sweep` für den Takt, `dismiss` verwirft eine gescheiterte oder abgeschriebene; `context` = die Stecknadel), `ai.py` (`transcribe`, Gemini über `_vertex` – dieselbe Stelle wie `embed`), Stücke in `recording_chunks` (nicht im Log), Bytes über `attachments.put_object` (eigener Bucket `RECORDINGS_BUCKET`, sonst die Zeile) |
| Claude über MCP | `mcp.py` (Metadaten, Client/Code/Zugang signiert, `token`, `bearer`, `grants`/`revoke` (offen = `_OPEN`: nicht getrennt, zuletzt benutzt ≤ `REFRESH_TTL`), JSON-RPC `handle` mit den Werkzeugen des «+» als die Person), Route `routers/mcp.py` (am Datensatz: `routers/access.py`), Projektakte `docs/konzept/mcp.md` |
| Aufgaben | `tasks.py` (EINE Stelle: `collect` – Quellen aus `SOURCES` (`source(fn)`; der Prozess-Kern meldet seine in `kern.py` an, wie bei `fields.HANDLERS`, `requirements.SOURCES`, `reading.REFERENCES`, `sending.PAPERS`, `payroll_exit.HOLDS`; Wächter `test_kern_grenze`: Lohn, Zeit, Dokumente, Kommunikation, Rechtstexte, Website, Personen importieren keinen Kern-Dienst), Kompetenz folgt dem Ort –, `may`, `view` – jede Aufgabe, die ich darf und kann, früheste zuerst –, `take` – wer nimmt, hat sie, `task_focus` –, `set_competences`), Kompetenzen in `domain/competences.py`, Projektakte `docs/konzept/aufgaben.md` |
| Website-Statistik | `site_stats.py` (Meldung der Seite `record`, Anfrage `convert`, Tagesschlüssel, `prune` im Takt) · `site_stats_view.py` (die Auswertung, `view`) · `domain/site_sources.py` (woher: die eine Regel, beim Lesen) · Tabellen `site_hits` · `site_salts` (nicht im Log) |
| Querschnitt | `objects.py` (Nummernkreis), `lookup.py` (Nummer ODER Name), `visitor.py` (öffentliche Türen: Absender, Begrenzung, Land), `attachments.py` (der Korb: Cloud Storage, sonst DB), `passkey.py`, `log.py` (das eine Log: Ereignisse, Prozess, Siegel, Schwärzen) |

## OpenAPI → Frontend-Typen (Single Source of Truth)
Nach jeder Änderung an einem Request/Response-Schema, am Statuskatalog oder an einem
Vokabular, das die Oberfläche kennt (Modulschlüssel, Farbfamilie, Erfassungstyp, Richtung,
Stufe, Vorgabe, Incoterm, Versandart, Kanal-Art, Symbol der Zeiterfassung, Takt …):
```bash
cd backend && python -m scripts.dump_openapi     # → backend/openapi.json
cd backend && python -m scripts.dump_statuses    # → frontend/src/lib/status-catalog.ts
cd backend && python -m scripts.dump_vocab       # → frontend/src/lib/vocab.ts
cd backend && python -m scripts.dump_words       # → frontend/src/lib/words.ts
cd ../frontend && npm run generate:types          # → src/types/api.ts
```
Die CI generiert alle neu und bricht bei jedem Unterschied ab. Ein neuer Schlüssel in
`vocab.ts` macht das Frontend rot, bis seine Tabellen (Symbol, Farbe, Hover) ihn kennen – das
ist gewollt (`Record<ModuleKey, …>`). Das Ergebnis hängt an
der FastAPI-/Pydantic-Version – vorher prüfen:
```bash
python -c "import fastapi,pydantic;print(fastapi.__version__, pydantic.VERSION)"
# muss zu requirements.txt passen (fastapi==0.162.0, pydantic==2.14.1)
```
Ein neuer Status ist **eine Zeile in `CATALOG`**; fehlt einem Stück-Zustand `stock`, startet
die App nicht.

## API-Endpunkte (aus dem Code)
Quelle: `@router.<methode>(…)` in `app/routers/*.py` mit dem Präfix aus `APIRouter(prefix=…)`,
registriert in `main.py`. **206 Routen**. Auth: `admin` = `require_admin`,
`staff` = `require_employee` (admin oder employee), `user` = angemeldet, `–` = ohne
Anmeldung. Einige Routen prüfen zusätzlich im Rumpf (vermerkt).

| Methode | Pfad | Auth | Zweck |
|---|---|---|---|
| GET | `/health` | – | Health Check + Stand der Datenbank (`schema`: `current` · `behind`, `revision`, `head`) – der Deploy wird rot, wenn sie nicht auf dem Stand des Codes steht (`scripts/check-schema.sh`) |
| GET · PATCH | `/api/v1/auth/me` | user | Eigenes Profil lesen / ändern (Selbstbedienung, `people.apply_profile_update`) |
| POST | `/api/v1/auth/link` | – | **Anmeldelink im Kleid des Hauses** (`services/login_link`): Firebase erzeugt den Link, die Mail geht aus dem Postfach der Gesellschaft zum Land, in der Sprache der Seite (`lang`: de · fr · en · it, `login_link.WORDS`); 5/h je Absender; `sent=false` → die Oberfläche schickt ihn über Firebase |
| POST | `/api/v1/auth/me/email-check` | user | Ist die neue Anmelde-E-Mail frei? (`people.email_problem`, vor dem Firebase-Bestätigungslink) |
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
| GET | `/api/v1/erp/objects/{object_id}` | staff | Was ist diese Objektnummer? (QR-Scan) |
| GET · POST | `/api/v1/erp/records` | staff | Benutzer-Feed / Person anlegen (Personal-Rollen nur Admin) |
| GET · PATCH | `/api/v1/erp/records/{object_id}` | staff | Person lesen / ändern – Kunden jedes Personal, Rollen und Mitarbeitende nur der Admin (`policy`, `may_edit`) |
| POST · PATCH · DELETE | `/api/v1/erp/records/{object_id}/addresses` · `/{address_id}` | staff | Adressbuch einer Person (dieselbe Regel) |
| GET · DELETE | `/api/v1/erp/records/{object_id}/passkeys` · `/{passkey_id}` | staff (selbst · Admin) | **Zugang**: Passkeys einer Person sehen / entfernen – dieselben Dienste wie das Konto (`routers/access`, `policy` «person.access»; kein Handgriff) |
| GET · POST | `/api/v1/erp/records/{object_id}/mcp` · `/{grant_id}/revoke` | staff (selbst · Admin) | **Zugang**: offene Verbindungen einer Person mit Claude / trennen (`mcp.grants` · `revoke`) |
| GET | `/api/v1/erp/people` | staff | **Personensuche** (`people.search`: Nummer, Firma, Name, E-Mail; `staff=true` nur Personal) |
| GET | `/api/v1/erp/companies` | staff | Firmen-Vorschläge (Nummer, Name, UID) |
| GET · POST | `/api/v1/erp/articles` | staff | Artikel-Feed / anlegen = freigeben (`replaces_object_id` löst einen Vorgänger ab) |
| GET | `/api/v1/erp/articles/name-suggestions` | staff | Ähnliche Namen, lexikalisch, ohne KI |
| POST | `/api/v1/erp/articles/validate` | staff | Entwurf prüfen, ohne ihn anzulegen |
| GET | `/api/v1/erp/articles/{object_id}` | staff | Artikel lesen (es gibt kein Ändern) |
| GET | `/api/v1/erp/articles/{object_id}/stock` | staff | Bestand in drei Ebenen, seitenweise |
| GET | `/api/v1/erp/articles/{object_id}/process` | staff | Eingefrorener Erzeugungsprozess (nur lesen) |
| GET | `/api/v1/erp/instances` · `/{object_id}` | staff | Instanz-Feed / eine Instanz |
| GET | `/api/v1/erp/instances/{object_id}/units` | staff | Nummern der Einzelinstanzen, seitenweise |
| GET | `/api/v1/erp/instances/{object_id}/units/{suffix}/genealogy` | staff | Woraus besteht das Stück, worin steckt es (Ableitung aus dem Log) |
| GET | `/api/v1/erp/places` · `/{object_id}` | staff | Halter suchen / Kann diese Nummer etwas halten? (404 ist eine Antwort) |
| GET · POST | `/api/v1/erp/orders` | user · staff | Auftrag-Feed (Partner: nur die eigenen) / Auftrag erteilen = freigeben (staff) |
| GET | `/api/v1/erp/orders/article-options` · `/unit-options` · `/module-catalog` | staff | Auswahl für den Entwurf (FIFO-Vorauswahl vom Server, `preselect=N`) |
| POST | `/api/v1/erp/orders/validate` | staff | Entwurf prüfen inkl. Vorschau des Prozessbildes |
| GET | `/api/v1/erp/orders/{object_id}` | user | Auftrag lesen; ein Partner sieht nur sein Modul, ein Unbeteiligter 404 |
| GET | `/api/v1/erp/orders/{object_id}/units?edge=` | staff | Stücke einer Kante des Prozessbildes |
| POST | `/api/v1/erp/orders/{object_id}/date` | staff | **Das Datum** setzen oder verschieben – «bis» oder «ab», `null` = keins; nur im Prozess, nie in die Vergangenheit (`orders.set_date`, `domain/order_date`) |
| POST | `/api/v1/erp/orders/{object_id}/loop/end` | staff | **Wiederholung beenden** – nur am neuesten Auftrag der Kette, auch wenn er abgeschlossen ist (`loop.end` → `loop.ended`; sonst 409) |
| POST | `/api/v1/erp/orders/{object_id}/steps/{step_id}/confirm` | staff | **Ein Modul bestätigen** – für EINE Instanz (`instance_object_id`, `verification`) |
| GET | `…/steps/{step_id}/hold?instance=&group=` | staff | Nummern einer Gruppe (`sample` · `failed` · `rest`), erst auf Klick |
| GET | `…/steps/{step_id}/record` | staff | Modul-Protokoll, seitenweise |
| POST | `…/steps/{step_id}/voucher` | user | **Eine Handlung am Beleg** (`voucher.VERBS`, `can` ist das Tor) |
| POST | `…/steps/{step_id}/voucher/payment` | user | Zahlungsabsicht für die Bezahlkarte vorbereiten |
| POST | `…/steps/{step_id}/voucher/refund` | staff | Kartenzahlung über den Dienst erstatten |
| GET | `…/steps/{step_id}/voucher/transfer` | user | Überweisungsangaben + Swiss QR-Rechnung |
| GET | `…/steps/{step_id}/voucher/correctable` | staff | Welche Rechnung mindert dieser Beleg? (Suche, auch über Auftragsgrenzen) |
| POST | `/api/v1/erp/attachments` | staff | Ein Bild, das kein Dokument ist (die gezeichnete Unterschrift, `attachments.store_image`) – jede andere Datei wird ein Dokument |
| GET | `/api/v1/erp/documents?q=` | staff | **Dokument-Feed** und Suche (Nummer, Art, Name, Volltext – ohne KI; `access.visible`) |
| POST | `/api/v1/erp/documents` | staff | **Freigeben** (multipart: Datei oder gescannte Seiten → PDF, Art, Name, Referenzen, Pflichtfeld `target`, Schloss `viewers`; `replaces` = dieses Dokument löst ein anderes ab – der unterschriebene Scan übernimmt dessen Referenzen ausser Pflichtfeldern und sein Schloss, das Original hängt danach an ihm, `documents.replace`) – die einzige Anlage (`documents.file`); um eine Unterschrift bittet erst die Mail (`services/sending`) |
| POST | `/api/v1/erp/documents/read` | staff | Den Entwurf lesen lassen (KI): Vorschlag für Art, Name, Referenz, Werte – nichts gespeichert (`reading.propose`) |
| POST | `/api/v1/erp/documents/compose` | staff | Eine Runde Verfassen (KI) – oder ohne Gespräch ein fertiges Papier (`current`) nur setzen, ohne KI; Papier als A4-HTML, nichts gespeichert (`composing`). Unterschriftsblöcke: genau die Personen in `signers` (das Feld), ohne Feld die Objektnummern in `current.signers` – eine unbekannte wird abgewiesen. Als Vorschlag nur im Entwurf (`x-draft`: «Übernehmen» → 409 `in_draft`) |
| GET | `/api/v1/erp/documents/targets` · `/of/{object_id}` · `/requirements` | staff | Datensätze zum Referenzieren · die Kacheln eines Datensatzes (mit Pflichtfeldern) · worauf Module warten |
| GET | `/api/v1/erp/documents/{object_id}/model` · POST `/api/v1/erp/documents/model` | staff | **Was das ERP aus einem 3D-Modell liest** (`domain/step`): Teile, Masse mit Kennung, Toleranz und Grafik – gespeichert bzw. im Entwurf (nichts gespeichert) |
| GET · POST | `/api/v1/erp/onshape?url=&version=` · `/api/v1/erp/onshape/step` · `GET`/`POST /api/v1/erp/onshape/number/{nr}` | staff | **Onshape** (`services/onshape`, kein Handgriff): Versionen und Teile eines Part Studios mit Hüllmass, Material, Gewicht (nur mit Material) · die STEP-Datei (AP242) eines Teils in einer Version – nichts gespeichert · die Artikelnummer ans Teil schreiben («Part number», Arbeitsstand; ohne Rumpf der zuletzt verknüpfte Teil = «Nochmal»), steht sie schon da (`numbered`), «In Onshape öffnen» (`open`, die Version aus `onshape.linked`); ein Link auf eine Baugruppe oder einen anderen Reiter: ein Satz; ohne Schlüssel 503 |
| GET | `/api/v1/erp/documents/{object_id}` | staff | Ein Dokument (404, wenn man die Referenz nicht sehen darf) |
| GET | `/api/v1/erp/documents/{object_id}/pages/{page}` | staff | **Eine Seite ganz als Text** (`services/pages`: aus dem gespeicherten Text, fehlt sie noch, liest die KI sie jetzt und speichert sie – auch im Probelauf von «abrufen», `outside.errand`; geht das nicht, sagt der Vermerk warum); die übrigen Seiten schreibt der Takt ab |
| POST · DELETE | `/api/v1/erp/documents/{object_id}/refs` · `/refs/{ref_id}` | staff | Referenz setzen / entfernen (ein Pflichtfeld nie) |
| POST | `/api/v1/erp/documents/{object_id}/field` · `/read` · `/delete` | staff | In ein Pflichtfeld (`fields.apply`; wartet ein Modul darauf, liest die KI die Felder ab wie im Entwurf – `values`, `why`, `reading.values_for`) · Lesen nachholen · löschen mit Grund (nur, was nirgends hängt). **Gesendet** wird ein Dokument als Mail (`POST /erp/messages` mit `documents`) |
| POST | `/api/v1/erp/documents/template` | admin (im Dienst) | AGB/Datenschutz einer eigenen Gesellschaft «aus Vorlage» |
| GET | `/api/v1/public/document/{token}` | – (Token; angemeldet mehr, `core/auth.maybe_user`) | **Seite einer Mail** (`services/mail_link`: ein Link je Mail): ihre Dokumente (die «Betrifft»-Parteien der Mail), die der Link öffnet (`opens`: vertraulich nur angemeldet im Schloss; sonst `login`), je Papier mit Unterschriften, wer unterschreibt, Handlungen; `person` · `person_name` = wer handelt (`acting`: angemeldet die Person, sonst die eine im «An» ohne Cc/Bcc, solange nichts vertraulich ist); keins mehr da → 410, angemeldet und nichts offen → 404 |
| POST | `/api/v1/public/document/{token}/{nr}/sign` · `/decline` | – (Token) | Unterschreiben (PNG) / ablehnen mit Grund – endgültig |
| POST | `/api/v1/public/document/{token}/{nr}/agree` · `/reject` · `/payment` | – (Token) | Annehmen/ablehnen nur die Partei (`facts.party`), bezahlen jeder mit dem Link. Ist es ein Papier eines Belegs (`deal`: Stationen, Hinweis überholt/abgelaufen/storniert, Handlungen aus `can` der Partei): Offerte annehmen / ablehnen / Kartenzahlung vorbereiten (`voucher_docs.public_act`); sonst 409 |
| GET | `/api/v1/attachments/{token}/preview` | – | Vorschaubild der ersten Seite (PDF, Bild), abgeleitet |
| GET | `/api/v1/erp/messages/{id}/attachments/{index}` | staff | Ein Anhang für den Entwurf – aus Gmail geholt bzw. aus dem Korb (`mailbox.attachment`) |
| POST | `…/steps/{step_id}/voucher/preview` | staff | **Vorschau → Freigeben**: die Papiere, die diese Handlung hinausgäbe (zurückgerollter Lauf, `voucher_docs.preview`) samt Mail (`letter`); hinaus geht es aus der Eingabe an der Person (`MessageIn.voucher`) |
| GET | `/api/v1/public/legal/{kind}?country=` | – | AGB (der Gesellschaft zum Land des Besuchers) · Datenschutz · Impressum (des Betreibers) als A4-Dokument oder als Link auf die Datei (`legal.for_visitor`) |
| GET | `/api/v1/erp/payments?person=\|company=` | staff | **Zahlungen** einer Person oder eigenen Gesellschaft (Ableitung, `services/payment_list`) |
| GET | `/api/v1/attachments/{token}` | – | Bild ausliefern (unerratbarer Token) |
| POST | `/api/v1/payments/webhook` | – (Signatur) | Rückmeldung des Zahlungsdienstes – bucht eine Geld-Zeile am Beleg, sonst nichts |
| GET | `/api/v1/erp/history/{object_id}?before=&limit=&changes=` | staff | **Der Verlauf eines Datensatzes** – eine Seite (30), die neuesten zuerst: Nachrichten, Dokumente, Änderungen je Handlung (`services/history`; ohne `changes` keine Änderungen – geblättert wird nur durch, was gezeigt wird); Dokumente nach `access`, Zeiterfassung nur selbst/Admin |
| POST | `/api/v1/erp/messages` | staff | Nachricht anlegen (jede Art dieselbe Form); eine Mail trägt `documents` (Link, «Betrifft», Schloss, Bitte um Unterschrift an wen ein Block hat) und `voucher` (eine Papier-Handlung am Beleg in derselben Anfrage, `services/sending`); `closing` = der Gruss, wie er im Entwurf steht |
| POST | `/api/v1/erp/messages/preview` | staff | **Vorschau einer Mail**: dieselbe Anlage (`communication.preview`) in einem Savepoint, zurückgerollt – das HTML, wie es hinausginge; nichts gespeichert (`x-draft`) |
| GET | `/api/v1/erp/messages/channels` | staff | Kanäle, aus denen man schreiben kann |
| GET | `/api/v1/erp/messages/mailboxes?company=` | staff | Postfach einer eigenen Gesellschaft |
| POST · DELETE | `/api/v1/erp/messages/mailboxes/{channel}/connect` · `/{channel}` | staff | Verbinden (Google-Zustimmung) / trennen – nur Admin (im Dienst geprüft) |
| GET | `/api/v1/erp/inquiries/held?company=` | staff | **Aussortiert**: Anfragen der Website, die die KI für Spam hält und über die noch niemand entschied (`services/spam.open_held`) |
| POST | `/api/v1/erp/inquiries/held/{held_id}/release` · `/discard` | staff | **Kein Spam** (wird angelegt wie eben gekommen, samt Bestätigung, `spam.release`) · **Spam** (`spam.discard`) – je Anfrage genau ein Entscheid |
| POST | `/api/v1/erp/messages/{message_id}/resend` | staff | **Neu senden** – eine Mail, die nicht hinausging (`communication.failed`), wieder zum Versand geben |
| POST | `/api/v1/mail/push` | – (Google-Token wie der Takt) | **Gmail meldet** über Pub/Sub: in diesem Postfach ist etwas Neues – es wird abgeholt (`mailbox.push`) |
| GET | `/api/v1/erp/messages/latest` | staff | Die Nummer der jüngsten Nachricht – steigt sie, frischt das offene ERP den Verlauf auf; abgeglichen wird ohne Browser (Push, Takt) |
| POST | `/api/v1/internal/tick` | – (Google-Token, `core/oidc`) | **Der Takt** (Cloud Scheduler, alle 5 Min.): jede Aufgabe aus `tick.TASKS` (Siegel des Logs, Mails holen und senden, Aufnahmen aufräumen und zu Ende abschreiben, KI: Gespräche nachholen, Handgriffe aus Mails, Bedeutungs-Zahlen); je `ok` · `skipped` · `failed`, 500 wenn eine scheitert; ohne `TICK_AUDIENCE`/`TICK_SERVICE_ACCOUNT` 503 |
| GET | `/api/v1/mail/callback` | – (signierter `state`) | Rückkehr von Google → `/erp?mail=…` |
| POST | `/api/v1/public/page` | – | **Eine Seite der Website meldet sich** (Ansicht mit Herkunft, Klick auf Telefon/Mail/Route; Text-JSON ≤ 2 KB, `services/site_stats`) – ohne Cookie, die IP wird nicht gespeichert; immer 204 |
| GET | `/api/v1/erp/site-stats?days=` | staff | **Website-Statistik** (7 · 30 · 90 · 365 Tage): Kennzahlen mit Vorzeitraum, Verlauf, Quellen, Seiten, Länder, Gerät, Sprache, Anfragen (`site_stats_view.view`) |
| GET · POST | `/api/v1/newsletter/confirm?t=` | – (signierter Link) | GET zeigt einen Knopf, POST bestätigt → angemeldet (Quelle aus dem Link) → `/newsletter/bestaetigt`; ein Link ohne Person (frühere Anmeldeseite) → 400 «abgelaufen». Eine Anmeldung von der Website gibt es nicht (16.12.2026, `docs/attic.md`) |
| GET · POST | `/api/v1/newsletter/unsubscribe?t=` | – (signierter Link) | GET zeigt einen Knopf, POST meldet ab; One-Click (RFC 8058) direkt |
| GET · PUT | `/api/v1/auth/me/newsletter` | user | Mein Newsletter (Konto) – direkt an/ab, die Adresse ist bestätigt |
| GET | `/api/v1/erp/newsletter/{object_id}` | staff | Zustand und Nachweis einer Person |
| POST | `/api/v1/erp/newsletter/{object_id}/invite` · `/unsubscribe` | staff | Bitte um Bestätigung schicken / abmelden (anmelden kann das ERP niemanden) |
| POST | `/api/v1/erp/assistant/talks` | staff | **Dem Assistenten etwas sagen – live** (`{text, talk?, hint_object_id?, files?, recordings?}`; ohne Text mit `talk`: antworten auf das, was dasteht; `recordings` = die Aufnahmen, deren Text darin steht – erst damit gelten sie als gesendet): die Nachricht ist gespeichert, dann ein NDJSON-Stream – `{talk}` sofort, `{step}` je Schritt der KI, `{text}` ihre Antwort Wort für Wort, am Ende `{talk}` mit Antwort und Vorschlägen. Läuft direkt am Dienst (`BACKEND_URL`), begrenzt durch Schritte, Deckel und «Stopp»; die KI arbeitet in eigener Sitzung zu Ende, auch wenn die Leitung abreisst (`talk.stream`) |
| POST | `/api/v1/erp/assistant/talks/{id}/stop` | staff (selbst · Admin) | **Stopp** – die KI hält vor ihrem nächsten Schritt an (`talk.stop`, Antwort «Angehalten.») |
| GET | `/api/v1/erp/assistant/door` | staff | Die direkte Adresse des Dienstes für das Gespräch live (`BACKEND_URL`; leer = dieselbe) |
| GET | `/api/v1/erp/assistant/talks/open` · `/talks/{id}` | staff (selbst · Admin) | Meine offenen Gespräche (die Zahl am «+») · ein Gespräch |
| POST | `/api/v1/erp/assistant/files` | staff | Eine Datei ins Gespräch (multipart `files`; mehrere gescannte Seiten werden EIN PDF, `documents.one_file`) – in den Korb (`attachments.store_raw`) |
| GET | `/api/v1/erp/assistant/handgriffe/{id}` | staff (Gespräch: selbst · Admin) | Ein Vorschlag (offen: mit `changes` alt → neu) |
| POST | `/api/v1/erp/assistant/handgriffe/{id}/run` | staff (Gespräch: selbst · Admin) | **Übernehmen** (am Datensatz) – genau einmal, mit meinen Rechten, durch die echte Route; 409 wartet auf · schon übernommen · nur von Hand; fehlen Werte, der Satz der Route |
| POST | `/api/v1/erp/assistant/handgriffe/{id}/drop` · `/done` | staff (Gespräch: selbst · Admin) | **Weg** · von Hand erledigt (Entwurf freigegeben, `result`; 409, solange er auf einen anderen wartet) |
| GET · POST | `/api/v1/erp/assistant/pins/{object_id}` · `/refresh` | staff | **Auf einen Blick**: offene Vorschläge + Wissen, `stale` und `mark` (jüngste Log-Id am Datensatz) · das Wissen auf Bedarf neu wählen (Knopf «Anzeigen»; nur bei Änderung am Datensatz, sonst kein Aufruf) |
| GET | `/.well-known/oauth-protected-resource` · `/oauth-authorization-server` · `/openid-configuration` | – | **MCP**: wo und wie man sich anmeldet (RFC 9728 · 8414) |
| POST | `/api/v1/mcp/oauth/register` · GET `/authorize` · POST `/token` | – (PKCE, signiert) | OAuth 2.1 für jeden Claude-Client: anmelden (ohne Speichern) · weiter zu `/erp/verbinden` · Code oder Erneuerung gegen Zugang (`mcp.grant`) |
| GET · POST | `/api/v1/mcp/oauth/request?r=` · `/approve` | staff | Die Seite «Claude verbinden»: wer will · erlauben/ablehnen → Adresse zurück zum Client |
| POST | `/api/v1/mcp` | – (Zugang aus MCP) | **Das Protokoll** (JSON-RPC: `initialize` · `ping` · `tools/list` · `tools/call`) als die Person; ohne Zugang 401 mit `resource_metadata`; GET 405 |
| PUT | `/api/v1/mcp/upload/{link}` | – (signierter Link aus `datei_ablegen`) | **Eine Datei hinein**: unverändert in den Korb, als die Person des Links, genau einmal (`mcp.receive`, `mcp.upload`), ≤ 30 MB, Verbindung offen; zurück der Schlüssel `file` für den Dokument-Vorschlag |
| POST | `/api/v1/erp/recordings` | staff | **Aufnahme beginnen** (`{hint_object_id?, mime, context?}`; `context` = die Stecknadel, steht vor dem Text) → `recording.start`; `Recording` (`services/recordings`) |
| POST | `/api/v1/erp/recordings/{id}/chunks` | staff (nur wer aufnimmt) | **Ein Stück** (multipart `segment`, `seq`, `file`; ≤ 4 MB; dasselbe Stück ersetzt es; nach Ende 409) |
| POST | `/api/v1/erp/recordings/{id}/stop` | staff (nur wer aufnimmt) | **Stopp** (`{segments}`) → `recording.stop` |
| POST | `/api/v1/erp/recordings/{id}/advance` | staff (selbst · Admin) | **Weiter abschreiben**, so weit die Zeit reicht (`ai.until(50)`): Abschnitte → Text → `done`; `problem` sagt, warum nicht |
| GET | `/api/v1/erp/recordings/open` | staff | Meine Aufnahmen, deren Text noch nicht gesendet ist (mit `/assistant/talks/open` die Zahl am «+») |
| POST | `/api/v1/erp/recordings/{id}/dismiss` | staff (selbst · Admin) | **Verwerfen** einer gescheiterten oder abgeschriebenen Aufnahme → `recording.dismissed`, weg aus dem «+» |
| GET | `/api/v1/erp/tasks` | staff | **Aufgaben**: meine und jede, die ich nehmen kann (früheste zuerst), beim Admin alle mit wem sie hat, bei allen «!» wo niemand im Personal sie kann (`services/tasks.view`) |
| POST | `/api/v1/erp/tasks/{key}/take` | staff | Eine Aufgabe **nehmen** – ersetzt meine bisherige; hat sie schon jemand, 409 (`tasks.take`) |
| GET | `/api/v1/erp/time/{object_id}?month=` | staff (selbst · Admin) | **Zeiterfassung** einer Person: Konto, Ferien, Verträge, Buchungen, ein Monat (`services/time_view`) |
| POST | `/api/v1/erp/time/{object_id}/swipe` | staff (selbst · Admin) | Kommen ↔ Gehen, Serverzeit, ein Schlüssel je Wisch (idempotent; eine Richtung, die schon gilt, schreibt nichts) |
| POST | `/api/v1/erp/time/{object_id}/entries` · `/entries/preview` | staff (selbst · Admin) | **Ein Eintrag** (Stempel nachtragen/korrigieren, Absenz, Buchung = Admin, Rücknahme; der Nachweis ist ein Dokument im Feld `time.proof`) / dieselbe Regel als Vorschau, ohne zu schreiben (`time_entries.record` · `preview`) |
| POST | `/api/v1/erp/records/{object_id}/pay/expenses/{document}/confirm` | admin | **Quittung bestätigen** (Betrag, Art Reise · Übrige, Tag, Wort): eine Zeile Spesen im offenen Monat, Ereignis `pay.expense_ok` ohne Betrag (`payroll_time.confirm_expense`, privat) |
| POST | `/api/v1/erp/records/{object_id}/staff-facts/notice/preview` | admin | **Kündigung prüfen**, ohne zu speichern: Austrittstag Schritt für Schritt, Hinweise, nichtig mit erstem Tag (`leaving.preview`, privat) |
| POST | `/api/v1/erp/records/{object_id}/pay/uvg` | admin | Papier **«Abredeversicherung»** zum Austritt ablegen – fest, ohne Betrag, Feld `staff.uvg` (`payroll_exit.uvg_paper`, privat) |
| GET · POST | `/api/v1/erp/records/{object_id}/pay/certificates/{company}/{year}` · `/release` | admin | **Lohnausweis** eines Jahres: Vorschau (speichert nichts) · prüfen und freigeben mit Prüfsumme (`payroll_year.release_certificate`, privat) |
| GET · POST | `/api/v1/erp/pay/companies/{object_id}/years/{year}/{kind}` · `/release` | admin | **Jahresliste** `ahv` · `suva` · `pk`: Vorschau · freigeben (Suva mit `expected`), privat |
| POST | `/api/v1/erp/time/{object_id}/contracts` | admin (im Dienst) | Neuer Vertrag ab Stichtag, mit Lohn (Austritt = Kündigung; nach A ein Wiedereintritt) |
| GET · PUT | `/api/v1/erp/time/companies/{object_id}` · `/rules` | staff · admin | Feiertage und Regeln des Landes einer eigenen Gesellschaft / Kanton setzen (die Frist des Nachweises gilt fest je Absenzart) |
| GET | `/api/v1/erp/time/companies/{object_id}/proposal?year=` | admin | Vorschlag der Feiertage (OpenHolidays) – geholt, nicht gespeichert |
| POST · DELETE | `/api/v1/erp/time/companies/{object_id}/holidays` · `/{holiday_id}` | admin | Feiertage übernehmen / einen entfernen (Soft-Delete) |

## Befehle statt Feld-Updates
- **Ein Auftrag entsteht als GANZES** (ein `POST`); es gibt kein `PATCH /orders/{id}`.
- **Bewegt wird er über zwei Befehle**: `confirm` (ein Modul bestätigen) und `voucher` (eine
  Handlung am Beleg); dazu `date` (das eine Datum verschieben) und `loop/end`. Alle sind POST; ein Wächter verbietet `PATCH` und `DELETE` im
  Auftrags-Router (`test_pieces_and_log.test_orders_and_instances_have_no_path_to_change_or_delete`),
  damit jede Zustandsänderung durch die Stelle geht, die den Log schreibt.
- **Der Beleg** (`services/voucher.py`): jedes Verb steht EINMAL in `VERBS` – Stufen
  (`offer` · `agreed` · `billed`), nötige Stammdaten (`needs` → `DataGap`), wer darf
  (`party`: `ALWAYS` · `IF_WE_PRICE` · `IF_THEY_PRICE`) und die Funktion. `can` liest
  dieselbe Tabelle für die Knöpfe und `assert_allowed` weist an ihr ab (fehlende Angabe →
  400 mit Feldname, falsche Stufe → 409). `pay_online`/`refund_online` ändern den Beleg
  nicht – gebucht wird nur vom Webhook (`record_payment`). Nach jeder Handlung (`_after`)
  entsteht, was dazugehört (Quittung), und die Stücke ziehen weiter
  (`process.carry_on` → `advance_payments` → `confirm_step(auto=True)`; nur `carry_on` fragt, was von selbst weiterzieht – Wächter `test_carry_on`). Ein Dokument entsteht nur über
  `voucher_docs.issue` (ein Dokument im Feld `voucher.doc`, Partei in `facts.party`, ausgestellt und abgelegt – **hinaus geht es nie von dort**: die Mail mit Link entsteht in der
  Eingabe an der Person (`MessageIn.voucher` → `sending.voucher_papers`); eine Einstellung am Modul
  gibt es nicht). Eine Rechnung über null ist eine gewöhnliche Rechnung: im
  Inland ohne Papier und Nummer, ins Ausland als «Proforma-Rechnung» (`vo.is_proforma`).
- **Die Positionen sind bis zur Zusage gerechnet** (`voucher.lines_of` → `voucher_head.drafted_lines`):
  je Artikel, über den der Beleg spricht (`counts_of`: offen im Auftrag, ab dem ersten Hinausgehen die
  eingefrorenen Stücke), Menge aus den Stücken, der Preis aus `price_of` (vom Modul vorgegeben, sonst
  am Beleg eingetragen – ein Preis am Artikel kommt dort als nächste Quelle dazu), Leistung aus dem
  Modul, der Satz aus der Anschrift (`fit_vat`). Gespeichert ist im Angebot nur, was ein Mensch **je
  Artikel** eintrug (`line_input`, Verb `price` mit `article_id`); mit der Zusage oder dem Storno
  schreibt `settle_lines` die Positionen fest, ab dann liest `lines_of` die Tabelle. Niemand führt
  nach, das Lesen schreibt nie (Wächter `test_the_lines_are_computed_until_agreed_and_reading_writes_nothing`).
- **Die Stufe ist abgeleitet** (`Voucher.stage`, `hybrid_property` aus `cancelled_on` ·
  `billed_on` · `agreed_on`, auch in SQL); die Spalte `vouchers.stage` liest niemand mehr
  (`PENDING_DROP`, Migration 202 zog die Tage nach).
- **Jedes Verb sagt, was es tut und welche Felder es liest** (`Verb.does` · `Verb.fields`, ein
  Papier-Verb dazu `mail` – `Verb.inputs`); `VoucherUpdate.action` ist ein `Literal` aus `VERBS`,
  seine Beschreibung daraus erzeugt. Jede Abweisung in `voucher_input` nennt ihr Feld.
- **Der eine Knopf** der Leiste (`voucher_actions.PRIMARY` → `primary_of`): je Lage die Verben in
  Vorrangfolge, es gilt das erste, das `can` führt; `voucher_view.lage` sagt Schlüssel, Text und
  `ours` ohne `can` (für «zu tun»), `situation` fügt den Knopf hinzu.
- **Ein Papier, eine Zeile** (`domain/voucher.PAPERS`: Wort, gestellt?, Betreff, Satz der Mail; `paper_kind` mit Proforma und Mahnstufe). **Geld** fragt `Balance.owed` ·
  `Balance.overpaid` (mit `SETTLED_TOLERANCE`). **Ein Datum aus einer Eingabe**: `number.date_of`
  (im Beleg `voucher_input.day_of` mit Feld).

## Unternehmen (`services/sites.py`)
`company_settings` trägt **mehrere** Firmen: eigene Gesellschaften (`is_own`) mit voller
Rechtsidentität und fremde (nur `EXTERNAL_FIELDS`: Name, Rechtsform, UID). Genau eine eigene
ist **Betreiber** (`is_operator`, partieller Unique-Index; ohne Markierung tolerant die
älteste). Die EINE Auflösung: `find_operator()` (rein lesend), `by_object_id()`,
`require_own()`, `company_of_person()` (die Gesellschaft einer Person: ihre Firma, wenn sie eine
unserer ist – dieselbe Angabe ist die Gesellschaft der Anstellung, `time_book.company_id` –, sonst der
Betreiber; Vorwahl einer Ausgabe), `company_for_country()` (aus `owners()`: **Land ≻ Region ≻ Betreiber** als EINE
Regel, einmal geladen – auch die Vorwahl der stellenden Gesellschaft einer Einnahme (`voucher_head.default_issuer`), Weltkarte `territory_map`/`country_map` und die Aufräum-Regel in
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
- **Jede Sperre an einer Stelle** (`core/locks`: die Räume `TICK` · `RECORDING` · `HANDGRIFF` · `TALK`, die Schlüssel `STARTUP` · `SEAL` · `TASKS`; `xact` bis zum Ende der Transaktion, `hold`/`let_go` über Commits hinweg auf eigener Verbindung – Takt und Aufnahmen; Wächter `test_locks`).
- UTC-Timestamps; Pydantic v2 (`model_validate`, `model_dump`,
  `ConfigDict(from_attributes=True)`); SQLAlchemy 2.1 (`Mapped[T]`, `mapped_column`).
- **Fehler**: `raise NotFound("…")`, `Invalid(…)`, `Conflict(…)` … aus `domain/errors` (eigener
  Code: `Conflict("…", code="pick_stale")`); EIN Übersetzer `main.rejected_handler` →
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
  Hintergrundarbeit (Takt, Abgleich, Abschreiben) hat eigene Sitzungen und speichert je Einheit.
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
(Gmail), Stripe-Schlüssel (`docs/stripe-setup.md`), `ANTHROPIC_API_KEY` und `AI_DAILY_CAP_CHF` (Deckel in Franken), `VERTEX_PROJECT`/`VERTEX_REGION` (Bedeutungs-Zahlen und Abschreiben von Aufnahmen, setzt der Deploy; einmal `infra/setup-vertex.sh`, für Aufnahmen dazu `infra/setup-sprache.sh`), `VERTEX_GEMINI_REGION` (wo Gemini abschreibt; leer = `VERTEX_REGION`), `RECORDINGS_BUCKET` (eigener Bucket der Aufnahmen ohne Soft Delete, setzt der Deploy; leer = Stücke in der DB, nie im Datei-Bucket)
(KI, `docs/dokumente.md`), `GOOGLE_MAPS_API_KEY` (Adress-Suche, `infra/README.md`), `FILES_BUCKET` (Datei-Ablage, setzt der Deploy; leer = in der DB), `LINK_SECRET` (signierte Links, `core/signed`; leer = abgeleitet aus `DATABASE_URL`, Warnung im Log), `GMAIL_TOPIC` (Gmail meldet neue Mails über Pub/Sub, setzt der Deploy; einmal `infra/setup-gmail-push.sh`; leer = der Takt holt ab), `TICK_AUDIENCE`/`TICK_SERVICE_ACCOUNT` (der Takt, setzt der Deploy; leer = kein Takt, 503), `BACKEND_URL` (die direkte Adresse des Dienstes für das Gespräch live, setzt der Deploy; leer = über dieselbe Adresse). Secrets nie im Repo.

## Tote Stellen finden
```bash
cd backend && python -m scripts.deadcode              # beide Seiten
cd backend && python -m scripts.deadcode --backend    # nur das Backend
```
Jede Fundstelle ist ein **Hinweis**, kein Urteil: ein Endpunkt wird über den Router
aufgerufen, ein Wächter über den Test.
