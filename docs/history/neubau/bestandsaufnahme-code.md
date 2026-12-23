# Bestandsaufnahme Code für den Neubau des Kerns

Stand 18.12.2026 · `develop` @ `4d55c59` · nur gelesen, kein Code geändert. Grundlage für das Zielbild: r9-synthese
(Fassung 8), r12-entscheide, r12-prozess (Modell C), r13-experten (V1–V16, Buchhaltung C.3), r13-abo, r12-treuhand,
prod-bestand. Zahlen mit `wc -l` (Python ohne Leerzeilen-Filter, TS/TSX ohne das generierte `types/api.ts`).
Abhängigkeiten aus einem Import-Graphen über `backend/app` (auch die Importe innerhalb von Funktionen).

**Legende der Einteilung:** **=** bleibt unverändert · **~** bleibt, wird angepasst · **⟳** wird ersetzt (neu gebaut,
Teile wiederverwendbar) · **✕** fällt weg.

---

## 0 · Das Wichtigste

1. **Der Kern ist rund ein Drittel des Codes, aber er ist nicht sauber abgetrennt.** Backend: Prozess/Artikel/Stück
   ≈ 11.6k Zeilen, Beleg ≈ 8.1k, dazu ≈ 7.2k Zeilen in 29 Dateien ausserhalb, die den Kern lesen. Unberührt bleiben
   ≈ 28k von 55k Zeilen. 69 Dienste bilden **einen einzigen Import-Zyklus** (über Importe in Funktionen) – der Kern
   lässt sich nicht einfach «abschneiden», die Kanten müssen vorher bewusst getrennt werden (§1.4).
2. **Vom Beleg ist viel wiederverwendbar**: MWST-Rechnung je Satz, Rundung, QR-Rechnung, Stripe, A4-Vorlage, die
   Papier- und Mail-Sätze, Mahnstufen, Geld-Zeilen, Senden aus der Eingabe, die Dokumentseite `/dokument`. Geschätzt
   **50–60 %** der Beleg-Zeilen gehen mit Umbau mit; neu sind Geldereignis, mehrere Rechnungen je Beleg, Steuercode
   mit Gültigkeit und lückenlose Nummer je Gesellschaft (§2.3).
3. **Datenbank:** Prod hat 0 Kern-Zeilen und **keinen einzigen Fremdschlüssel** von bleibenden Tabellen in den Kern.
   Der Neubau ist darum ein sauberer *Drop + Create* nach der Zwei-Deploy-Regel – **aber** der Start der jeweils
   vorigen Revision schreibt Trigger auf Kern-Tabellen ohne `to_regclass`-Schutz. Wer zu früh droppt, verliert den
   Rollback (§3).
4. **Befund bestätigt:** `consumption._free` prüft den Ort nicht; derselbe Fehler steckt im Bestand (Zählung nur nach
   Status). Dazu sieben weitere Befunde (§5).
5. **Reihenfolge:** zuerst entkoppeln (ohne fachliche Änderung, releasefähig), dann den alten Kern entfernen, dann
   droppen und neu bauen. `develop` muss jederzeit releasefähig bleiben – im Januar 2027 laufen die ersten echten
   Lohnläufe und das Jahresende (Lohnausweis, AHV, Suva) über denselben Release-Weg (§6).

---

## 1 · Karte des heutigen Codes

### 1.1 Grösse je Schicht

| Bereich | Zeilen | davon Kern (Prozess/Artikel/Stück) | davon Beleg | davon «hängt am Kern» | unberührt |
|---|---:|---:|---:|---:|---:|
| `backend/app` (Python: domain, services, routers, models, schemas, core, main) | 55'220 | 11'574 | 8'149 | 7'248 | 28'249 |
| `backend/tests` | 33'845 | ≈ 15'660 | (in Kern enthalten) | ≈ 4'330 | ≈ 13'850 |
| `backend/alembic/versions` | 56 Dateien, Basis `161_baseline.sql` + 162–215 | – | – | – | bleibt (Historie) |
| `frontend/src` (ohne generiertes `types/api.ts` 17'557) | 37'090 | 7'316 | 3'570 | 5'567 | ≈ 20'600 |
| `frontend/scripts/*.test.mjs` | ≈ 3'960 | `modules`, `process-graph`, `process-lines`, `process-ui`, `beleg` (≈ 610) | | | Rest |
| Doku | PROCESS_CORE 936 · SYSTEM_LOGIC 570 | beide ⟳ | | | |

«Kern» und «Beleg» zusammen: **≈ 19.7k Backend + ≈ 10.9k Frontend + ≈ 15.7k Tests ≈ 46k Zeilen**, die ersetzt werden.

### 1.2 Backend – Kern im Einzelnen

| Schicht | Datei (Zeilen) | Inhalt heute | Einteilung |
|---|---|---|---|
| domain | `modules.py` (931) | Registry der fünf Modultypen, `config_schema`, `clean_step`, Kompetenz je Modul | ⟳ «Schritt» ohne Typ (Modell C); Idee `config_schema` bleibt |
| domain | `capture_types/*` (472) | Text · Ja/Nein · Bild · Signatur · Soll-Ist | ⟳ → 5 Prüfpunkt-Formen; `measure.py` (Toleranz, `below`, ISO 2768-m) ~ wiederverwendbar |
| domain | `statuses.py` (337) | Status-Katalog für Stück, Auftrag, Artikel **und Dokument**, `terminal_guard_sql` | ~ Dokument-Zustände herauslösen; Stück: nur «gesperrt» · «verschrottet» gespeichert (V2) |
| domain | `loop.py` (185), `order_date.py` (59), `chain.py` (29), `content.py` (100), `sampling.py` (96) | Wiederholung, «ab \| bis», Kettenregel, Inhalt, Stichprobe | ⟳ Termin (V6) · ✕ Kette · ~ Inhalt (Regel «Menge < Inhalt → Rest») · ✕ Stichprobe heutiger Form (K16) |
| services | `process.py` (699), `order_state.py` (528), `order_view.py` (361), `orders.py` (145), `release.py` (467) | Ausführung `confirm_step`, `_pass`, `_derive`, Anlage = Freigabe, Exklusivität | ⟳ |
| services | `consumption.py` (539), `bom.py` (196), `genealogy.py` (222), `materialize.py` (121) | Verbrauch, FIFO, Stückliste, Inhalt entnehmen | ⟳ «Womit» (V-A.2); Genealogie als Ableitung aus Log bleibt als Idee |
| services | `places.py` (459), `instances.py` (249) | Ort als Zeiger, Halterkette, Ausbau | ⟳ Ort bleibt Zeiger (r13-abo: Mietstück als Halter) – Kettenlogik ~ wiederverwendbar |
| services | `articles.py` (238), `article_process.py` (115), `article_names.py` (93) | Artikel, Ersetzen, Pflicht zur Freigabe, Gewicht aus Stückliste | ⟳ Artikel + Fassung «-n» (Entscheid R12-10); `missing_for_release`, `bom_weight` ~ |
| services | `flow.py` (698), `journey.py` (228), `record.py` (200) | Prozessbild als Graph aus dem Log, Protokoll | ⟳ gerade Liste → Bild viel einfacher; Protokoll als Ableitung bleibt |
| services | `workstep.py` (134), `capture.py` (61), `sampling.py` (172) | Anleitung, Unterlagen, Hilfsmittel, 3D-Masse | ~ Unterlagen + Masse aus 3D (`_model_problems`) übernehmen; Hilfsmittel → «Womit» (Betriebsmittel) |
| services | `loop.py` (424) | Nachfolger im Takt, stille Zusage | ⟳ später (V8); r13-abo L1–L5 |
| routers | `orders.py` (593, 20 Routen), `articles.py` (234), `instances.py` (180), `places.py` (64) | | ⟳ |
| models | `order*`, `instance*`, `article*`, `process_step`, `process_event` (View), `capture` (≈ 580) | | ⟳ / ✕ |
| schemas | `order.py` (688), `process.py` (393), `article.py` (391), `instance.py` (169), `place.py` (58) | | ⟳ |

### 1.3 Backend – Beleg (Modul «Zahlung»)

| Datei (Zeilen) | Was drin steckt | Einteilung | wiederverwendbar |
|---|---|---|---|
| `domain/voucher.py` (1001) | Richtung Einnahme/Ausgabe, `VAT_RATES`, `vat_split` · `split_at` · `less` · `totals` · `gross_of` (Steuer je Satz auf der Summe), `Balance`, Papierarten `PAPERS`, Mahnstufen, Mail-Sätze `REMINDER_LEADS`, Zahlungsarten, Ausbuchungsgründe, `settle_kind`, Proforma, Wörter | ~ | **≈ 75 %**; neu: Steuercode mit `gilt ab` statt Konstante (M5/J2), Rechnungsart, Steuerpunkt |
| `domain/currency.py` (131), `domain/incoterms.py` (109) | Rundung HALF_UP, Rappen, Incoterms 2020 | = / ~ | **100 %**; Kurs + Quelle + Stichtag kommt dazu (M18) |
| `services/qrbill.py` (135) | Swiss QR, SCOR-Referenz | = | **100 %** |
| `services/stripe_pay.py` (461) | Payment Intent, Webhook mit Signatur, Erstattung, Idempotenz | ~ | **≈ 80 %** – nur Schlüssel `Voucher/Order` → Rechnung/Geldereignis (`_row_of`, `prepare`) |
| `services/a4.py` (488) | die eine A4-Vorlage, echte Seiten, AGB-Seiten, Lohnabrechnung | = | **100 %** (Lohn und Rechtstexte hängen schon daran) |
| `services/voucher_money.py` (272) | Geld-Zeilen Zahlung · Ausbuchung · Überzahlung, Gegenbuchung, Referenz eindeutig | ~ | ≈ 70 % |
| `services/voucher_billing.py` (467) | Rechnung stellen, Gutschrift über ganze Rechnung, Lieferantenrechnung mit Abweichungsgrund, Ausfuhrnachweis | ~ | ≈ 60 %; neu Anzahlung/Schluss (M1–M3), Teilgutschrift (M13), Einfuhr (M6) |
| `services/voucher_docs.py` (616) | Vorschau als zurückgerollter Lauf, `letter` (Papier + Mail), `issue`, `mail_paper`, `public_view`/`public_act` | ~ | ≈ 50 % (Muster vollständig, Quelle der Positionen neu) |
| `services/voucher_head.py` (714) | Gesellschaft wählen/vorwählen (`default_issuer`, `issuer_company`), Anschrift einfrieren, `uid_of` | ~ | ≈ 60 %; `uid_of` gehört nach `sites` (§5) |
| `services/voucher_offer.py` (382) | Offerte, Zusage, `offered_hash`, `fingerprint` | ~ | ≈ 50 % |
| `services/voucher_actions.py` (389), `voucher_rules.py` (225), `voucher_input.py` (202), `voucher_view.py` (701) | `VERBS`-Tabelle, `can` = Auskunft und Tor, `situation` ohne Sackgasse, Lücken je Verb | ⟳ | Muster 100 %, Inhalt ≈ 30–40 % |
| `services/voucher.py` (857) | Positionen aus den Stücken (`lines_of`, `price_of`, `settle_lines`), Eigentum `sold_units` | ⟳ | ≈ 30 % – hängt am alten Stück-Modell (43 Verweise auf Order/Unit) |
| `services/payment_list.py` (117), `routers/payments_list.py` | Zahlungen-Liste an Person und Gesellschaft | ~ | ≈ 80 % |
| `routers/payments.py` (47) | Stripe-Webhook | = | 100 % |
| `routers/public_documents.py` (140) | `/dokument`: annehmen, ablehnen, bezahlen | ~ | ≈ 80 % |
| `models/voucher.py` (446), `schemas/voucher.py` (689) | Voucher, VoucherLine, VoucherQuote, VoucherEntry | ⟳ | Spaltenwahl als Vorlage |

**Was davon besonders wertvoll ist (fachlich geprüft, r12-treuhand §1):** Steuer je Satz auf der Summe, Gutschrift
statt Änderung mit Bezug, Ausbuchung mit Grund (Art. 41) und Überzahlung (Art. 24), Ausfuhrnachweis als Pflicht-
dokument, Proforma ins Ausland, Zollwert, die Wahl der eigenen Gesellschaft, Vorschau → Freigeben durch einen
Menschen, «ein Weg hinaus» (Papier nur in einer Mail aus der Eingabe), QR und Stripe nur über den Webhook gebucht.
Das ist Arbeit von Wochen, die nicht neu geschrieben werden soll.

### 1.4 Was ausserhalb am Kern hängt (Kanten aus dem Import-Graphen)

| Stelle (Zeilen) | woran | Einteilung | Was zu tun ist |
|---|---|---|---|
| `services/tasks.py` (545) | `_steps`, `_payments`, `_loops` (Z. 112–245, `_PAYMENT_CANDIDATES` 150–159), `modules.competence_of`, `consumption`, `order_state`, `voucher_view.lage` | ~ | Quellen als Liste von Lieferanten (jede Quelle registriert sich), Kern liefert «Schritt wartet» und «Beleg: wir sind dran» neu |
| `domain/competences.py` (62) | 8 Kompetenzen, `Module.competence` | ~ | → 7 Tätigkeiten (B.3), Migration der Wörter in `user_profiles.competences` |
| `domain/log.py` (500) | `OBJECT`, `TABLE_WORDS`, `_VOUCHER` für 14 Kern-Tabellen | ~ | Einträge der neuen Tabellen im **selben** Deploy wie ihre Migration (sonst startet der Dienst nicht, `triggers_sql` Z. 481) |
| `domain/documents.py` (135) | Pflichtfelder `voucher.*`, `step.document`, `capture.photo`; Teil `step:` · `unit:`; importiert `statuses` | ~ | neue Feldschlüssel; Dokument-Zustände nicht mehr im Stück-Katalog |
| `services/fields.py` (229) | `HANDLERS` für `voucher.original`/`voucher.export`/`capture.photo` (Z. 200–220) | ~ | Registry bleibt, Kern meldet seine Felder an |
| `services/requirements.py` (170), `services/reading.py` (294) | Lesen der Lieferantenrechnung (`of_vouchers`, Join `VoucherQuote` Z. 215) | ~ | an Geldereignis «Lieferantenrechnung» |
| `services/sending.py` (142), `schemas/communication.py` | `MessageIn.voucher` → `voucher_papers` | ~ | Mechanismus bleibt, Ziel = neue Beleg-Handlung |
| `services/objects.py` (93) | `TYPES`: article · order · instance | ~ | `instance` → Stück, neu Vorlage; alte Nummern bleiben in `objects` |
| `services/record_labels.py` (117), `services/lookup.py` (40) | Namen von Artikel/Instanz/Auftrag | ~ | |
| `services/ai_tools.py` (335) | `ROUTES` Z. 52–58 (article/order/instance) | ~ | neue Routen eintragen; Katalog und `handlung` folgen von selbst aus den Routen |
| `services/history.py` (276) | generisch über Objektnummer + `TABLE_WORDS` | = | nur Wörter |
| `services/handgriff.py`, `services/mcp.py`, `routers/mcp.py` | Handlungen **aus den Routen** abgeleitet | = | nichts – neue Routen sind automatisch Vorschläge (Wächter `test_felder_erklaert` verlangt Beschreibungen) |
| `services/legal.py` (Z. 171) | `voucher_head.uid_of` | ~ | `uid_of` nach `sites` |
| `services/onshape.py` (303) | `Article` | ~ | an Artikel-Fassung (Abzug je Fassung, K15) |
| `services/payroll_exit.py` (208) | `places` (Aufgabe «Rückgabe»: ein Stück liegt bei der Person) | ~ | neue Ort-Abfrage |
| `services/tick.py` (323) | Aufgabe `loop` | ~ | bis zum Neubau der Wiederholung aus `TASKS` nehmen |
| `services/time_entries.py` (513) | – | ~ | Zeit am Auftrag (Regel 21): Zuordnung zum Stempel |
| `routers/documents.py`, `routers/erp.py` (`VoucherParty`) | über fields/requirements/reading | ~ | |
| `main.py` | `include_router` ×6, `_sync_database_rules` | ~ | |
| `scripts/dump_vocab.py`, `dump_statuses.py` | generieren `lib/vocab.ts`, `status-catalog.ts` aus Kern-Domain | ~ | CI prüft Aktualität |
| Website (`website/`) | **nichts** (nur Kontakt und Kopf/Fuss) | = | |

**Kein Fremdschlüssel** einer bleibenden Tabelle zeigt in den Kern (geprüft in `161_baseline.sql` und `models/`):
die 14 FK der Basis hängen entweder innerhalb des Kerns oder an `documents`, `messages`, `user_profiles`, Lohn/Zeit.
Querverweise laufen über Objektnummern (Dokument-Referenzen, «Betrifft», Ort) – ohne FK.

### 1.5 Frontend

| Bereich | Dateien (Zeilen) | Einteilung |
|---|---|---|
| Prozess-Editor | `process-designer` 675 · `definition-lines` 569 · `module-card` 227 · `step-frame` 202 · `lib/modules.ts` 487 | ⟳ Karten «Was · Wer · Prüfen» (Prototyp r13) |
| Prozessbild | `process-flow` 354 · `process-columns` 507 · `flow-column` 582 · `lib/process-graph.ts` 210 | ⟳ gerade Linie, viel kleiner |
| Ausführung | `capture-work` 509 · `capture-form` 187 · `step-record` 171 · `model-points` 94 · `photo-capture` 154 | ⟳; `photo-capture`, `signature-pad`, `model-view` = |
| Datensätze | `order-detail` 656 · `article-detail` 851 · `instance-detail` 79 · `stock-view` 203 · `stock-bar` 54 · `unit-number(s)` 274 · `place-trail` 69 · `order-date` 44 · `loop-card` 198 | ⟳ |
| Beleg | `beleg-work` 188 · `erp/beleg/*` 2'845 · `pay-online` 199 · `payment-list` 115 · `components/beleg/{deal,paper,stations}` 223 | ~ ≈ 50 %: `paper-sheet`, `invoice`, `terms`, `parties`, `goods`, Stripe-Karte |
| Hängt am Kern | `feed-panel` 328 · `detail-pane` 133 · `app/(erp)/erp/page.tsx` 305 · `lib/proposal-draft.ts` 170 (Entwurf aus Vorschlag: Auftrag mit Schritten, Wiederholung) · `lib/feed.ts` · `lib/use-feed-lists.ts` · `lib/process-status.ts` (auch von `document-detail`, `record-status`) · `onshape-field` · `new-record` · `components/scan/*` | ~ |
| **Falscher Name, geteilt** | `module-ui.tsx` (312: `ActionButton`, `LedgerRow`, `Amount`, `StageAction`, `ValueBar`) – importiert von **Lohn (8 Dateien), Zeit (3), Zahlungen-Liste, Feed** | ~ zuerst an einen neutralen Ort verschieben, sonst reisst das Löschen des Kerns Lohn und Zeit mit |
| Generiert | `types/api.ts`, `lib/vocab.ts`, `lib/status-catalog.ts`, `lib/api.ts` (Aufrufe, Wächter `test_api_routes`) | ~ neu erzeugt |
| Unberührt | Konto, Anmeldung, Kommunikation, Zeit, Lohn, Dokumente, «+»/Assistent, Website-Statistik, Design-System | = |

---

## 2 · Einteilung je Modul

### 2.1 Bleibt unverändert (=)

Fundament und alles, was Prod an Daten trägt: `core/*` (Anmeldung, Akteur, Uhr, Sperren, `outside`, Signatur,
OIDC) · Personen, Firmen, Adressbuch, Gesellschaften (`people`, `sites`, `address*`, `geography`, `phone`) · Kommunikation,
Postfach, Mail-Vorlage, Outbox, Newsletter, Kontaktformular, Spam · Dokumente (`documents`, `signing`, `viewers`,
`access`, `pages`, `attachments`, `composing`) · Log und Siegel (`domain/log` ausser den Tabellenlisten) · Zeit und
Lohn (alle `time_*`, `payroll*`, `staff_facts`, `employment`, `leaving`) · Assistent (`ai`, `talk`, `handgriff`,
`mcp`, `pins`, `memory`, `follow`, `recordings`) · Website-Statistik · `a4`, `qrbill`, `currency`, `incoterms`, `hs`,
`countries`, `uid`, `iban`, `number`, `step` (STEP-Leser), Passkeys.

### 2.2 Bleibt, wird angepasst (~)

| Modul | Anpassung |
|---|---|
| `tasks` | Quellen entkoppeln; neue Quellen: Schritt wartet je Stück, zweite Person, Befund/gesperrt («Mensch entscheidet»), Frist «gültig bis», Beleg «wir sind dran» |
| `competences` | 7 Tätigkeiten (Büro · Lager · Bauen · Schweissen · Elektrik · Konstruieren · Kranprüfung); Nachweis am Tag (Regel 24) |
| `statuses` | Dokument-Achse herauslösen; Stück: gespeichert nur gesperrt/verschrottet |
| `domain/log` | `OBJECT`, `TABLE_WORDS`, `APPEND_ONLY` um die neuen Tabellen; Kern-Einträge raus |
| `documents` / `fields` / `requirements` / `reading` | neue Pflichtfelder (Unterlage am Schritt, Foto/Unterschrift eines Prüfpunkts, Papiere des Schlusses, Lieferantenrechnung, Ausfuhrnachweis, Veranlagungsverfügung Einfuhr); «gültig bis» als Angabe eines Dokuments (V7) |
| `sending`, `outbox`, `mail_layout`, `public_documents`, `components/beleg/*` | neue Beleg-Handlung als Ziel; Sätze und Layout bleiben |
| `objects`, `record_labels`, `lookup`, `ai_tools.ROUTES` | neue Typen und Routen |
| `onshape` | an Artikel-Fassung; Abzug (STEP) je Fassung nie löschbar |
| `time_entries` / `time_ledger` | Zuordnung des Stempels zur genommenen Aufgabe (r9 Regel 21) – eine Spalte, Ableitung je Auftrag |
| `payroll_exit` | «Rückgabe» über neue Ort-Ableitung |
| `tick` | `loop` heraus bis zum Neubau der Wiederholung; später Fristen |
| `payment_list`, `stripe_pay`, `voucher_money`, `voucher_billing`, `voucher_head`, `voucher_offer`, `voucher_docs` | umgehängt auf das Geldereignis (§2.3) |
| Frontend: `feed-panel`, `detail-pane`, `erp/page.tsx`, `proposal-draft`, `module-ui` (verschieben), `onshape-field`, `scan/*` | |

### 2.3 Wird ersetzt (⟳) – und was davon mitgeht

| Heute | Neu (Zielbild) | mit |
|---|---|---|
| Artikel + `replaces_object_id` | Artikel + **Fassung «Nr-n»** (Muster/Serie, Freigabe mit Grund, zu zweit bei tragend) | `missing_for_release`, HS, Gewicht aus Stückliste, Onshape |
| Instanz → Einzelinstanz (Status gespeichert) | **Stück · Inhalt · Los** (V1), Zustand abgeleitet (V2), Ort als Zeiger | Halter-Kette, «am Ort» (`places`), Inhalt/Rest (`content`, `consumption.rests`) |
| Prozess am Artikel / Auftrag mit 5 Modultypen | **Vorlage mit Fassung: Start · Schritte · Schluss**, Schritt = Was · Wer · Prüfpunkte · Womit · Wo · immer/manchmal · Unterlagen | `config_schema`-Idee, Prüfpunkt Soll-Ist (`measure`), 3D-Masse, Unterlagen-Pflichtfeld |
| Auftrag, Abweichungsauftrag, Rückführung | Auftrag nach Fassung, Abweichung = anders als Vorlage mit Grund, Befund, «gehört zu» (V9) | Exklusivität-Index, Anlage = Freigabe, Termin |
| Datenerfassung + Stichprobe | Prüfpunkt je Stück, Wer prüft (selbst/zweite Person), Nacharbeit n× → gesperrt, Schluss als Tor | Verifikation per Scan/Tastatur, eine Antwort je (Auftrag, Schritt, Stück, Frage, Durchlauf) |
| Beleg = ein Zahlungsmodul im Auftrag, eine Rechnung | **Beleg an Auftrag oder Gesellschaft** (V10), **mehrere Rechnungen** (Anzahlung · Teil · Schluss · Einzel), **Geldereignis** mit Steuercode, Steuerpunkt, Kurs, lückenloser Nummer je Gesellschaft und Periode (J1–J10) | siehe §1.3 |
| Wiederholung | bleibt fachlich (V8 später), wird auf neuen Auftrag/Beleg umgehängt; Abo-Ergänzungen L1–L5 | `domain/loop` Takt, `_next_date` |

### 2.4 Fällt weg (✕)

Modultypen als Code-Typen und ihre Farben/Symbole im Editor (`MODULES`, `MODULE_TONE`) · Kettenregel `domain/chain` ·
`Module.terminal`/`passes_itself` · Stichprobe als Anteil (`domain/sampling`, `services/sampling`) · Prozessbild als
Graph mit Gabelungen (`flow.py` in heutiger Grösse) · Rückführung `return_to_order_id` · Ausgang als Wahl (V4) ·
Hilfsmittel als eigene Liste (→ Womit) · `process_log`-Sicht und `ProcessEvent` in heutiger Form · «eine Rechnung je
Modul» · `Voucher.stage` als Stufe des Moduls · die Kompetenzen Kommunizieren/Verrechnen/Bewegen/Prüfen als Wörter.

---

## 3 · Datenbank: den Kern neu aufsetzen, ohne die bleibenden Daten zu gefährden

### 3.1 Was im Weg steht (geprüft)

| Punkt | Stelle | Folge |
|---|---|---|
| Kern-Tabellen | `articles`, `article_process_steps`, `orders`, `order_lines`, `order_units`, `process_steps`, `instances`, `instance_units`, `captures`, `vouchers`, `voucher_lines`, `voucher_quotes`, `voucher_entries`; Sicht `process_log` (Migration 166) | Prod: 0 Zeilen (prod-bestand); Dev: Testdaten |
| Start schreibt Trigger **ohne** Existenzprüfung | `statuses.terminal_guard_sql` (`DROP TRIGGER IF EXISTS … ON instance_units`, statuses.py ab Z. 293) · `log.triggers_sql` (je Modell-Tabelle, log.py Z. 481) | Ist eine Tabelle weg, die eine Revision noch mappt, **startet diese Revision nicht**. Ein Rollback nach dem Drop auf die Revision davor scheitert dann am Start. |
| Unbekannte Tabelle hält den Start an | `log.missing` / `triggers_sql` | Neue Tabelle ohne `OBJECT`-Eintrag im selben Deploy → kein Start |
| Log unveränderlich | `log_immutable`, auch `TRUNCATE` | Alte Kern-Zeilen und `process.*`-Ereignisse bleiben für immer (Dev: viele, Prod: zu prüfen). Neue Ableitungen dürfen sie **nicht** mitlesen. |
| Registry `objects` | `services/objects.py`, nie gelöscht | Nummern alter Typen bleiben; `types_of` filtert auf `TYPES` |
| Append-only | `log.APPEND_ONLY` (nur Zeit/Lohn) | neue Tatsachen-/Geldtabellen kommen hinzu |
| Schema-Wächter | `test_schema_is_built_by_the_migrations.py` (`PENDING_DROP_TABLES` Z. 160) | Zwischen den Deploys stehen die alten Tabellen dort |

### 3.2 Vorschlag: drei Deploys, Expand/Contract

| Schritt | Inhalt | Rollback |
|---|---|---|
| **V0 · Sichern und zählen** (kein Deploy) | (a) Prod: On-demand-Backup in Cloud SQL **und** `pg_dump`; `scripts/dump-db.sh` kennt nur Dev (`PROJECT=inexxio-dev` fest) – parametrisieren. Prüfen, ob die PITR aus `infra/README.md` §3 auf Prod wirklich eingeschaltet ist. (b) Prod-Prüfabfrage, Ergebnis in `docs/history/`: Zeilen je Kern-Tabelle (= 0), `objects` je Typ, `document_refs`/`message_parties` mit Nummern aus Kern-Typen, Dokument-Teile `step:`/`unit:`, `task_focus`-Schlüssel des Kerns, Log-Zeilen mit `table_name` aus dem Kern und `event LIKE 'process.%'`. (c) Zählstand der bleibenden Tabellen (Personen, Firmen, Dokumente, Referenzen, Nachrichten, Log, Zeit, Lohn) als Vergleich für nach D2. | – |
| **D1 · Kern-Code weg, Tabellen bleiben** (keine Migration) | Router, Dienste, Modelle, Schemas, UI des alten Kerns entfernt; `terminal_guard_sql` raus (oder mit `to_regclass`); Kern aus `log.OBJECT`/`TABLE_WORDS`; alte Tabellen in `PENDING_DROP_TABLES` + `docs/backlog.md`; Feed ohne Artikel/Aufträge/Instanzen. Das ERP ist für Prod vollständig (dort gibt es keinen Kern-Datensatz). | Zurück auf D0: Tabellen unberührt, die alte Revision startet. Alte Trigger an den alten Tabellen bleiben stehen und schaden nicht (niemand schreibt). |
| **D2 · Drop + neue Tabellen** (Migration 216 ff., zusammen mit dem Code der ersten Neubau-Etappe) | `DROP VIEW process_log`; `DROP TABLE` der 13 Kern-Tabellen (Reihenfolge der FK: `voucher_*`, `captures`, `order_units`, `order_lines`, `process_steps`, `vouchers`, `instance_units`, `instances`, `article_process_steps`, `orders`, `articles`); `DROP FUNCTION instance_units_terminal_guard`; `task_focus`-Zeilen mit Kern-Schlüsseln weg; in `objects` die Typen ohne Tabelle umbenennen (`instance` → `instance_alt` usw., Nummern bleiben vergeben); `user_profiles.competences` auf die 7 Tätigkeiten abbilden. Danach `CREATE` der neuen Tabellen mit vollem Spaltensatz, dazu `OBJECT`, `TABLE_WORDS`, `APPEND_ONLY` im selben Code. `downgrade()` wirft (Hausbrauch, vgl. 206). | Zurück auf D1: D1 mappt keine Kern-Tabelle – startet. Weiter zurück nur mit Wiederherstellung (V0). |

Warum nicht in einem Deploy droppen und neu bauen: dann gibt es keinen Rollback ohne Datenbank-Wiederherstellung,
und eine Wiederherstellung verliert alles, was seit dem Backup geschrieben wurde (Mails, Stempel, Log) – genau die
Daten, die bleiben müssen.

**Namen:** Weil D1 die alten Modelle schon entfernt, dürfen die neuen Tabellen in D2 die guten Namen wieder tragen
(`articles`, `orders`, `vouchers`). Wo das Ding etwas anderes ist, bekommt es einen neuen Namen (`pieces` statt
`instance_units`, `templates`/`versions` statt `article_process_steps`/`process_steps`).

**Grobe Form der neuen Tabellen (Skizze, nicht Entscheid):**

| Tabelle | Inhalt | Log |
|---|---|---|
| `articles` · `versions` | Artikel; Fassung «-n» für Artikel **und** Vorlage (eine Mechanik, r9 «eine Tabelle Fassung»), eingefrorener Inhalt als JSON, Reifegrad, Grund, Freigabe, zweite Person | Zeile |
| `templates` | Vorlage (eigene Objektnummer, V13: nicht Teil der Artikel-Fassung) | Zeile |
| `pieces` · `lots` | Stück (Objektnummer, Artikel-Fassung, Inhalt, Los, Ort-Zeiger als Zwischenspeicher), Los mit Zeugnis-Dokument | Zeile |
| `orders` · `order_pieces` | Auftrag nach Fassung (Kopie eingefroren), Startwerte, Termin, «gehört zu»; Zugehörigkeit mit partiellem Unique-Index | Zeile |
| Tatsachen des Ablaufs | Antworten, «nicht nötig», Abweichung, gesperrt/verschrottet – als **Log-Ereignisse mit neuem Präfix** oder eigene append-only Tabelle `answers` mit Unique je (Auftrag, Schritt, Stück, Frage, Durchlauf) | append-only |
| `vouchers` · `voucher_lines` · `invoices` · `money_events` (+ Zeilen je Steuercode) | Beleg an Auftrag oder Gesellschaft; Rechnungen mehrere je Beleg; Geldereignis J1 mit Steuerpunkt, Kurs, Journalnummer | `money_events` append-only |
| Steuercodes | **im Code** mit `gilt ab` (wie `payroll_federal`), nicht in der DB | – |

**Das Log und die alten Ereignisse:** die neuen Ableitungen (Bild, Protokoll, Lebenslauf, Bestand) lesen nur Ereignisse
mit **neuem Präfix** (z. B. `step.*`, `piece.*`) – nie `process.*`. Sonst liest auf Dev (und bei Prod-Resten) die neue
Journey alte Ereignisse alter Nummern mit. `log_redact` schont heute `process.*`; die Regel muss auf die neuen Präfixe.

### 3.3 Risiken der Datenbank-Umstellung

| Risiko | Gegenmittel |
|---|---|
| Rollback nach D2 auf D0 unmöglich | D1/D2 getrennt; D2 erst, wenn D1 in Prod läuft und geprüft ist |
| Prod hat doch Kern-Reste (Registry, Dokument-Referenzen, Log) | Prüfabfrage V0; Referenzen bleiben als Nummern stehen (kein FK), ein Verweis auf eine alte Nummer zeigt «unbekannt» statt zu brechen |
| Neue Tabelle ohne `OBJECT` → Dienst startet nicht | Wächter `test_log` (jede Tabelle in `OBJECT` oder `EXEMPT`) läuft vor dem Deploy |
| Kompetenzen nach der Abbildung ohne Person («Konstruieren») | Migration setzt sie beim Admin; `drop_problem` gilt nur beim Entziehen |
| Migrationslauf auf zwei Instanzen gleichzeitig | heute schon so (max 2); D2 ist idempotent zu schreiben (`IF EXISTS`) |

---

## 4 · Tests und Wächter

### 4.1 Bleiben (=)

`test_log`, `test_schema_is_built_by_the_migrations`, `test_health_schema`, `test_startup`, `test_policy`,
`test_errors`, `test_locks`, `test_clock`, `test_signed`, `test_number`, `test_hs`, `test_event_loop`,
`test_no_undefined_names`, `test_tests_read_behaviour`, `test_ci`, `test_auftrag_ohne_routen`, `test_schloss`,
`test_documents` (Kern-Fälle anpassen), `test_signing`, `test_datei_ablage`, `test_communication`, `test_mailbox`,
`test_mail_*`, `test_newsletter`, `test_contact`, `test_spam`, `test_sites`, `test_user_record`, `test_erp_master`,
`test_timekeeping`, `test_lohn_*` (≈ 4'800 Zeilen), `test_mcp`, `test_ai_core`, `test_recordings`, `test_memory`,
`test_site_stats`, `test_geography`, `test_login_link`, `test_auth_verified`. Factories (`factories.py`) bleiben.

### 4.2 Angepasst (~)

`test_tasks`, `test_verlauf`, `test_handgriff`, `test_felder_erklaert`, `test_api_routes`, `test_sending`,
`test_eine_ablage`, `test_onshape`, `test_lookup`, `test_record_labels`, `test_feed_queries`, `test_papier_layout`,
`test_removed` (neue Einträge: Modultypen, Stichprobe, Kette, «eine Rechnung je Modul»), `test_assistant`.

### 4.3 Fallen mit dem Kern (✕, ≈ 15.7k Zeilen)

`test_voucher_module` (3'470), `test_zahlung_ablauf` (1'703), `matrix.py` (1'367), `test_capture_module` (1'000),
`test_flow_graph` (913), `test_consumption_module` (758), `test_move_module`, `test_disposal_module`,
`test_article_lifecycle`, `invariants.py`, `scenarios.py`, `runner.py`, `scenes/voucher.py`, `test_material_*`,
`test_step_*`, `test_terminal_status`, `test_unit_choices`, `test_wiederkehr`, `test_release_integrity`,
`test_pieces_and_log`, `test_workstep`, `test_auftrag_datum`, `test_carry_on`, `test_order_*`, `test_module_*`,
`test_scenarios`, `test_invariants`, `test_payment_not_by_hand`. Frontend: `modules`, `process-graph`, `process-lines`,
`process-ui`, `beleg`.

**Vorsicht:** `test_voucher_module` und `test_zahlung_ablauf` sind das einzige ausführbare Wissen über MWST-Fälle
(Export, Reverse Charge, Proforma, Ausbuchung, Überzahlung, Gutschrift, Mahnung, Stripe). **Vor dem Löschen die Fälle
als Soll-Liste herausschreiben** (Eingabe → erwartete Beträge je Satz) und im Neubau als Tabelle wieder fahren.

### 4.4 Wächter-Ideen, die im Neubau wieder hinein müssen

| Idee | heute | im Neubau |
|---|---|---|
| Endzustand per DB-Trigger | `trg_instance_units_terminal` | «verschrottet» als append-only Tatsache – ein späteres «nicht verschrottet» gibt es nicht |
| Exklusivität | partieller Unique-Index auf offener Zugehörigkeit | gleich, an `order_pieces` |
| Eine Antwort je … | – (heute Erfassung) | Unique-Index (Auftrag, Schritt, Stück, Frage, Durchlauf) – Regel 19 |
| `can` ist Auskunft und Tor; keine Sackgasse | `voucher_actions.VERBS`, Wächter «situation nie leer» | für Schritt **und** Beleg |
| Einträge beschrieben für die KI | `test_module_config_schema` (beide Richtungen) | jedes Feld eines Schritts/Prüfpunkts im JSON-Schema mit Beispiel |
| Matrix (Soll vorher notiert) + Invarianten über den ganzen Bestand | `matrix.py`, `invariants.py` | neu, mit SYSTEM_LOGIC als Soll; neue Invarianten: **Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung** (M2), **Bestand/Eigentum am Stichtag aus dem Log nachrechenbar**, **Journalnummer lückenlos je Gesellschaft**, **kein Stück gleichzeitig in zwei Aufträgen**, **nichts geht hinaus, ohne dass jeder Prüfpunkt gut ist** (Schluss/Tor) |
| «Was niemand verifiziert, steht nicht als von Hand» | `test_payment_not_by_hand` | für jeden Selbstlauf (Zahlung, Link-Zusage) |
| Keine N+1-Abfrage in Listen | `test_feed_queries`, `test_order_view_queries` | für Feed, Woche, Aufgaben |
| Zwei Formen einer Regel | `*_problem` ↔ `assert_*` | für Freigabe, Tor, zweite Person, «nicht nötig» |
| Wächter gegen die Bug-Form | Hausregel | jeder neue Wächter mit Gegentest |
| **Neu:** «frei» heisst bei uns | – | Wächter: ein freigegebenes Stück mit Ort bei einer fremden Partei ist nie Bestand und nie FIFO-Kandidat (Befund 1) |
| **Neu:** Ableitungen lesen keine alten Ereignisse | – | Wächter: ein `process.*`-Ereignis im Log ändert kein neues Bild |

---

## 5 · Befunde, die der Neubau beheben muss

| # | Befund | Stelle | Status |
|---|---|---|---|
| 1 | **«Frei» prüft den Ort nicht.** `_free` filtert nur Status (`Freigegeben`) und offene Zugehörigkeit; ein eigenes Gerät beim Kunden (Mietgerät, Leihgerät, Ersatz) wäre FIFO-Kandidat. Betroffen: `free_numbers` (Z. 131–143), `needs`/`plan` (Z. 150, 173, 326, 418), die Wiederholung (`services/loop.py` Z. 168), die Vorwahl im Entwurf (`routers/orders.py` Z. 239). | `services/consumption.py` Z. 103–128 | **bestätigt** |
| 2 | **Bestand zählt nur den Status.** `in_stock = stock_kind(status) == LIVE`, Segmente aus Status – ohne Ort und ohne Eigentum. Dieselbe Lücke wie 1 in der Anzeige. | `services/order_view.py` Z. 297, `schemas/instance.py` Z. 61–70 | bestätigt |
| 3 | **Aufgabe «Ausfuhrnachweis» kann still verschwinden.** Vorfilter `_PAYMENT_CANDIDATES`: eine gestellte, ausgeglichene Rechnung ohne Änderung und ohne Geld-Zeile seit 120 Tagen ist kein Kandidat mehr – fehlt dann der Ausfuhrnachweis (oder ein Papier, eine Erstattung), fällt die Aufgabe weg. MWST-Risiko (Export 0 % ohne Nachweis). | `services/tasks.py` Z. 39–42, 150–170 | sehr wahrscheinlich; mit einem Test belegen (Prod: 0 Belege, darum ohne Folge) |
| 4 | **Steuersätze ohne Gültigkeit.** `VAT_RATES` ist eine Konstante; ein Satzwechsel gilt nach Leistungszeitraum (M5). | `domain/voucher.py` Z. 707–720 | bestätigt |
| 5 | **Eine Rechnung je Modul**, keine Anzahlung mit eigenem Steuerpunkt, Vorauszahlung = Zahlungsfrist 0 (M1–M3); Nummer `<Auftrag>-n` statt lückenlos je Gesellschaft (J3); kein Kurs bei Fremdwährung (M18). | `domain/voucher.py`, `voucher_docs.issue`, `domain/currency.py` | bestätigt (r12-treuhand), Neubau-Pflicht |
| 6 | **Start-SQL ohne `to_regclass`.** Trigger werden auf jede gemappte Tabelle geschrieben, ohne zu prüfen, ob sie da ist → nach einem Drop startet die Revision davor nicht (Rollback-Falle, §3). `append_only_sql` hat den Schutz bereits. | `domain/statuses.py` ab Z. 293, `domain/log.py` Z. 481–497 | bestätigt |
| 7 | **Ein Zyklus über 69 Dienste.** Importe in Funktionen verbergen, dass Lohn, Dokumente, Kommunikation und Kern sich gegenseitig erreichen (z. B. `legal` → `voucher_head.uid_of`, `fields`/`requirements`/`sending` → Beleg, `people` → `tasks` → Kern). Die UID einer Gesellschaft gehört nach `sites`, nicht in den Beleg-Kopf. | Import-Graph; `services/legal.py` Z. 171, `services/voucher_head.py` Z. 510 | bestätigt |
| 8 | **Ein Status-Katalog für zwei Welten.** Dokument-Zustände (Unterschrift angefragt, Abgelehnt, Gelöscht) stehen im selben Katalog wie Stück- und Auftragszustände; `domain/documents` importiert `statuses`. Wer den Stück-Katalog neu baut, bricht sonst die Dokumente. | `domain/statuses.py`, `domain/documents.py` Z. 17, 130–135 | bestätigt |
| 9 | **Geteilte UI unter Kern-Namen.** `module-ui.tsx` trägt Lohn, Zeit, Zahlungen-Liste und Feed. | `frontend/src/components/erp/module-ui.tsx` | bestätigt |
| 10 | **Sicherung nur für Dev geschrieben.** `dump-db.sh` hat das Projekt fest auf `inexxio-dev`; ob die Prod-PITR eingeschaltet wurde, steht nur als Vorhaben («vor dem Go-live»). | `scripts/dump-db.sh` Z. 20–23, `infra/README.md` Z. 98–100 | zu prüfen |
| 11 | **Eigentum aus dem «jüngsten Zahlungsmodul»** (`sold_units`) trägt Miete und Leihe nicht (r13-abo); im Neubau aus Rechtsgrund **und** Besitz (Regel 6). | `services/voucher.py` | Modell-Befund |
| 12 | **Kompetenz = Recht gemischt** («Verrechnen» ist beides, V15). | `domain/competences.py` | Modell-Befund |

---

## 6 · Risiken und Abhängigkeiten, die die Reihenfolge bestimmen

### 6.1 Harte Abhängigkeiten

| Abhängigkeit | Folge für die Reihenfolge |
|---|---|
| `develop` = einziger Weg nach Prod (Regel 7) und **Januar 2027: erste echte Lohnläufe, Lohnausweis 31.1., AHV 30.1., Suva 31.1.** | Jede Etappe muss für sich releasefähig sein (keine halbe Oberfläche); kein Release-Stopp über Wochen |
| Entkoppeln vor Entfernen (Zyklus, `module-ui`, `uid_of`, Status-Katalog, `tasks`-Quellen) | Etappe 0 vor allem anderen; ohne fachliche Änderung, mit den heutigen Tests grün |
| D1 vor D2 (Rollback) | Drop erst, wenn der Code ohne Kern in Prod läuft |
| Log-`OBJECT` und Migration im selben Deploy | jede neue Tabelle samt Wörtern und Append-only-Liste in derselben Änderung |
| Artikel-Fassung vor Stück, Stück vor Auftrag | Stammdaten zuerst |
| Beleg-Geldereignis (J1–J10) **vor** der ersten Rechnung im Neubau | die Form muss stehen, bevor Geld gebucht wird (r13 C.3: «jetzt Tage, später Monate») |
| MWST-Soll aus den alten Tests | vor dem Löschen der Beleg-Tests herausschreiben |
| Wiederholung hängt an Auftrag + Beleg | zuletzt (V8 «später»); bis dahin `tick.loop` aus |
| Treuhänder (r13 C.5) | Steuercodes, Anzahlung/Schluss und Steuerpunkt vor dem ersten Export-/Anzahlungsfall abnehmen lassen |

### 6.2 Vorgeschlagene Etappen

| # | Etappe | releasefähig, weil | Grösse (grob) |
|---|---|---|---|
| E0 | **Entkoppeln**: `uid_of` → `sites`; `module-ui` → neutraler Ort; Status-Katalog teilen; `tasks`/`fields`/`requirements` als Registry; `to_regclass` im Start-SQL; Prod-Sicherung als Skript; MWST-Soll aus den Beleg-Tests herausschreiben | nichts fachlich geändert | 2–4 Tage |
| E1 | **D1**: alter Kern weg (Code, UI, Tests), Tabellen bleiben | Prod hat keinen Kern-Datensatz | 2–3 Tage |
| E2 | **D2 + Stammdaten**: Drop; Artikel + Fassung, Vorlage + Fassung, Stück · Inhalt · Los, Ort; 7 Tätigkeiten; Feed zeigt Artikel/Vorlagen/Stücke | Stammdaten ohne Ablauf sind in sich vollständig | 2–3 Wochen |
| E3 | **Beleg-Kern**: Geldereignis, Steuercodes mit Gültigkeit, Journalnummer, Beleg **an der Gesellschaft** (Kreditoren ohne Auftrag), Papiere, QR, Stripe, Senden – aus §1.3 umgehängt | Lieferantenrechnungen und Gemeinkosten sind sofort nützlich, ohne Auftrag | 3–4 Wochen (inkl. r13 E0 1–2 Wo.) |
| E4 | **Auftrag und Ausführung**: Start · Schritte · Schluss, Prüfpunkte, zweite Person, Nacharbeit, «nicht nötig», Schluss als Tor, Aufgaben, Zeit am Auftrag; Beleg am Auftrag | erste echte Aufträge | 4–6 Wochen |
| E5 | Wiederholung/Abo (L1–L5), Frist «gültig bis», Woche, Belegung | | 2–3 Wochen |
| E6 | Buchhaltung E1 (Journal-Export) … nach r13 C.4 | | separat |

Alternative zu E3/E4: Auftrag vor Beleg (dann ohne «Geld vorher» und ohne Rechnung am Schluss bis E4). Wir empfehlen
den Beleg zuerst, weil er die Form der Geldereignisse festlegt, die der Auftrag nur noch befüllt, und weil er ohne
Auftrag schon gebraucht wird (Versicherung, Miete, Software, Fahrzeuge).

### 6.3 Grösste Risiken

1. **Rollback-Falle beim Drop** (Befund 6) – gelöst nur durch D1/D2 und den Schutz im Start-SQL.
2. **MWST-Wissen geht mit den Tests verloren** – das ausführbare Soll liegt heute in 5'200 Zeilen Beleg-Tests.
3. **Lohn-Jahresende im Januar** fällt in den Neubau – `develop` muss releasefähig bleiben, sonst blockiert der Kern
   den Lohn.
4. **Der Zyklus** macht «nur den Kern löschen» zu einer Kettenreaktion; ohne E0 bricht der Typecheck an Stellen, die
   niemand erwartet (Lohn-UI über `module-ui`, Rechtstexte über `uid_of`).
5. **Alte Log-Ereignisse** (`process.*`) und alte Nummern in `objects` können neue Ableitungen verfälschen, wenn die
   neuen Ereignisse kein eigenes Präfix bekommen.
6. **Umfang**: ≈ 46k Zeilen werden ersetzt; mit den Etappen E2–E4 sind das realistisch 10–13 Wochen für eine Person
   mit Claude – länger, wenn die Treuhand-Abnahme (Steuercodes, Anzahlung) wartet.
