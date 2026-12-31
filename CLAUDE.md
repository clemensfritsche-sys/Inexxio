# INEXXIO – Enterprise Central System

> **So ist die Doku geordnet.** Diese Datei trägt, was für **jede** Aufgabe gilt: Kontext, Architektur, Leitbild,
> Konventionen, Schema, Tests, Pflichtregeln, Deployment. Was je Modul gebaut ist, steht in **`docs/stand/<modul>.md`**
> – hier nur der Zweck, die harten Regeln und der Pfad.
>
> **Vor jeder Änderung an einem Modul seine Datei in `docs/stand/` ganz lesen.** Die Kurzfassung hier genügt nicht.
>
> **Beide beschreiben den IST-STAND – sonst nichts.** Wie das System so geworden ist (die Runden, Testnotizen, Messungen,
> verworfenen Anläufe), steht in `docs/history/` (die frühere CLAUDE.md bis Oktober 2026 wörtlich:
> `docs/history/2026-10-claude-md-chronik.md`). **Ein Rundenbericht gehört nach `docs/history/`, nicht in CLAUDE.md und
> nicht nach `docs/stand/`.**
>
> **Lesereihenfolge:** `CLAUDE.md` → `docs/stand/<modul>.md` des Moduls → am Kern (Prozess, Artikel, Stück, Auftrag, Geld)
> dazu `PROCESS_CORE.md` (welche Datei was tut, je Etappe) und `SYSTEM_LOGIC.md` (Regeln R1–R84 und Tore T1–T13 mit
> Stand – das Soll der Tests) → `docs/attic.md` (was entfernt ist und welche Entscheidung darin steckt) →
> `docs/history/` (warum es so wurde). Für die Teilprojekte `backend/CLAUDE.md`, `frontend/CLAUDE.md`,
> `website/WEBSITE_PLAN.md`. Anforderungen (Zielbild, mit Kopfstatus): `docs/Lastenheft_v1.0.md`.
> **Entscheide des Inhabers** (bleibt so · wird umgesetzt · offen): `docs/aenderungsakte.md`.
>
> **Der Kern ist neu gebaut** (Etappen E0 bis E15): verbindlich bleibt das Zielbild
> `docs/konzept/neubau/zielbild-fassung-9.md`, die Etappen stehen in `docs/konzept/neubau/bauplan.md`.

## Was ist Inexxio?
Zentrales Unternehmenssystem für ein produzierendes Schweizer KMU (GmbH, Maschinenbau,
ca. 10 Mitarbeitende, ca. 1'000 Artikel). Ziel ist Website + ERP + Buchhaltung + HR +
Qualitätsmanagement. **Gebaut sind heute** das Fundament, der Kern (Artikel, Stück, Auftrag, Prüfen, Geld), die
Buchhaltung bis zum Jahresabschluss, das CRM mit Kommunikation, die Zeiterfassung, der Lohn, die Dokumente (eine
Ablage), der Assistent (KI) und die öffentliche Website. Je Bereich ein Satz, dazu was fehlt: `docs/stand/ueberblick.md`.

## Architektur

**Im Einsatz** – verdrahtet und in Betrieb:
```
Frontend:  Next.js 16, React 19, TypeScript strict, App Router, Tailwind CSS (statischer Export)
Website:   Astro 7 (website/), reines HTML, gleiche Hosting-Site wie das ERP
Backend:   FastAPI (Python 3.12), SQLAlchemy 2.1, Pydantic v2, Alembic
DB:        PostgreSQL (Cloud SQL), universeller 9-stelliger Nummernkreis
Auth:      Firebase Authentication (Magic Link · Google SSO · Passkeys/WebAuthn)
Dateien:   Cloud Storage, je Umgebung ein Bucket (inexxio-dev-files · inexxio-prod-files,
           privat, FILES_BUCKET vom Deploy); ohne Bucket in der DB. Eine Stelle:
           services/attachments, ausgeliefert über einen unerratbaren Token (vertrauliche: signiert, befristet)
Karten:    Google Places (Adress-Suche in jedem Adressfeld); Schlüssel je Umgebung aus dem
           Secret Manager (GOOGLE_MAPS_API_KEY), nicht aus der Datenbank
Infra:     Google Cloud Run (europe-west6) + Firebase Hosting; Cloud Scheduler ruft alle
           5 Minuten den Takt (POST /api/v1/internal/tick, Google-Token, infra/README.md)
Zahlung:   Stripe Checkout mit Elements (services/stripe_pay): «Mit Karte bezahlen» auf /dokument
           einer offenen Rechnung öffnet das Zahlblatt über der Rechnung (Stripe.js erst beim Klick); gebucht wird durch den Webhook (checkout.session.completed,
           signaturgeprüft) oder bei der Rückkehr (Stand bei Stripe gelesen), beide über stripe_pay._book, genau einmal über payments.record; danach genau eine Zahlungsbestätigung
           über payments.confirm (dieselbe Stelle wie «Bestätigung senden» im ERP); docs/stripe-setup.md). Schlüssel eingeschränkt (rk_…).
           «Mit Karte erstatten» im ERP (stripe_pay.card_refund: Refund API, Idempotency-Key je
           Dialog; money.refund_requested VOR dem Aufruf in eigener, sofort gespeicherter Sitzung, danach
           money.refund_sent bzw. money.refund_failed; höchstens der Rest DIESER Zahlung,
           payments.card_left – gebucht nur durch charge.refunded). Bankdatei
           camt.054/053 (domain/camt, services/bank_file) ordnet Gutschriften über die Referenz zu,
           Belastungen nur über die Zahlungsreferenz der Lieferantenrechnung (E6-3)
E-Mail:    Gmail API – je eigener Gesellschaft und je Person im ERP ein Postfach, Abgleich + Versand.
           OPTIONAL: ohne OAuth-Client wird eine Mail nur erfasst (docs/gmail-setup.md)
KI:        Claude API (Anthropic SDK) – EINE Tür services/ai.py: Lesen (Haiku 5.5),
           Verfassen, Gespräch (Sonnet 5.5, mit Werkzeugen), Spam-Prüfung (Haiku 5.5), Deckel
           10 CHF je Tag, jeder Aufruf im Log (Kosten, Dauer); im Gespräch Websuche und Lesen
           von Seiten (Werkzeuge des Anbieters, je Suche 1 Rappen unter dem Deckel). Diktieren live und Tondateien:
           Google Transcribe über Vertex AI (EU); Bedeutungs-Zahlen: Vertex AI + pgvector. OPTIONAL: ohne ANTHROPIC_API_KEY
           bleibt das Gespräch Text; ohne Vertex fehlen Diktieren und Suche nach Bedeutung
           (`docs/stand/assistent.md`)
Scanner:   OpenCV.js (Paket @techstark/opencv-js, als /vendor/opencv-<Version>.js
           ausgeliefert, geladen erst beim Scannen)
3D:        OpenCascade (Paket occt-import-js, LGPL, als /vendor/occt-import-js-<Version>/
           ausgeliefert) + Three.js, geladen erst, wenn ein 3D-Modell geöffnet wird
PDF:       PDF.js (Paket pdfjs-dist, Apache-2.0, als /vendor/pdfjs-<Version>/ ausgeliefert): ein fremdes
           PDF mit allen Seiten, geladen erst beim Öffnen
Onshape:   API-Schlüssel des Unternehmenskontos (ONSHAPE_ACCESS_KEY · _SECRET_KEY, Secret
           Manager). services/onshape liest ein Teil (GET /erp/onshape) und holt seine
           STEP-Datei (POST /erp/articles/{nr}/step); am Artikel (E8): Teil wählen, «STEP holen»
           als Dokument «3D-Modell», nach der Freigabe schreibt articles die Artikelnummer ans Teil
           (onshape.write_number nach dem Speichern; scheitert es, steht es im Verlauf). Der
           Schlüssel braucht dafür das Recht «Write»
```

**Geplant, aber NICHT verdrahtet** (keine Zeile Code): Typesense (Suche) ·
Carrier-Anbindung (Versand). Was davon einmal gebaut und
wieder entfernt wurde, steht in `docs/attic.md`.

## Monorepo-Struktur
```
inexxio/
├── CLAUDE.md · PROCESS_CORE.md · SYSTEM_LOGIC.md · README.md
├── website/          ← öffentliche Website (Astro) – WEBSITE_PLAN.md, START.md
├── frontend/         ← Next.js: /erp (ERP), /konto, /login, /abmelden, /agb – frontend/CLAUDE.md
├── backend/          ← FastAPI – backend/CLAUDE.md
│   └── app/{core,domain,models,schemas,routers,services}/, alembic/, scripts/, tests/
├── firebase.json     ← Hosting, Rewrites, Security-Header, Weiterleitungen alter Pfade
├── .github/workflows ← quality.yml (das Gate), deploy.yml (der eine Ablauf), deploy-dev.yml (develop), deploy-prod.yml (main)
├── infra/README.md   ← Infrastruktur, wie sie eingerichtet ist (Umgebungen, Kosten, Rollback)
├── scripts/          ← check-schema.sh (nach jedem Deploy) · dump-db.sh · reset-dev-db.sql ·
│                       tested-before.sh (gleicher Stand schon geprüft?) ·
│                       same-code.mjs (hat sich nur Text geändert, nie Code? – Prüfung für
│                       Arbeiten an Kommentaren)
└── docs/             ← stand/ (Ist-Stand je Modul) · adr/ (gültige, mit Kopfstatus; historische in history/adr/) · attic.md · backlog.md (offen, auch die Befunde)
                         · design-system/ (README = Regeln, reference/assets/logo) · konzept/neubau/ (Zielbild, Bauplan) · gmail-setup.md · stripe-setup.md
                         · passkeys.md · dokumente.md · verfahrensdokumentation.md (wie gebucht wird, GeBüV) · history/
```
Messwerkzeug: `backend/scripts/deadcode.py` – «was liest eigentlich niemand mehr?» für
Backend und Frontend (Erreichbarkeit + Exporte ohne Leser).

## Die Module – Zweck, harte Regeln, wo der Stand steht

**Zuerst die genannte Datei ganz lesen, bevor du hier etwas änderst.** Die Regeln unten sind nur die, deren Bruch Schaden
macht.

### Geld und Auftrag → `docs/stand/geld-und-auftrag.md`
Offerte, Zusage, Rechnung, Zahlung, Gutschrift, Mahnung, Währung, Zoll, Lieferantenrechnung, Einfuhr, Wiederholung und Miete,
MWST-Codes.
- **Gebuchtes ändert sich nie**: korrigiert wird mit Gutschrift, Storno oder Gegenbuchung; ein ausgestelltes Papier ist
  eingefroren.
- **Eine Schreibstelle**: jede Zahlung über `services/payments.record`, ein Geldereignis ohne Geldzeilen nur über
  `journal.event`. Eine Kartenzahlung buchen Webhook und Rückkehr über dieselbe Funktion
  (`stripe_pay._book`), eine Kartenerstattung nur der Webhook.
- **Kein Papier entsteht von selbst**: jede Rechnung gibt ein Mensch frei; Papiere, die Geld fordern oder mindern, stellt nur
  «Büro» oder der Admin (`policy` `money.issue`).
- **Der Steuercode folgt dem Ort der Leistung** (`domain/vat_place.decide`); was unklar ist, hält an. Soll:
  `backend/tests/money_cases/mwst_soll.md`.
- Auftrag: Anlegen = Freigeben, die Fassung ist fest.

### Artikel, Stück, Schritte, Prüfen, Termine → `docs/stand/stueck-und-artikel.md`
Artikel und Vorlage mit Fassungen, das Stück mit Nummer und Ort, Schritte mit Prüfpunkten und Material, Schluss, Fristen, Kosten.
- **Was an Stück und Schritt geschieht, ist append-only**; Zustand, «fertig», «frei», Rest und Kosten sind abgeleitet.
- **Ein Stück kommt nur über `pieces.receive` herein** (geteilt mit `pieces.split`, ausgebaut in `services/removals`), ist in
  höchstens einem laufenden Auftrag; verschrottet ist endgültig.
- **Hinaus nur durch und gut** (T6), nie gesperrt (T5), nie eine gesperrte oder noch nicht gültige Fassung (T10).
- **Wo eine zweite Person verlangt ist** (T3, T8, T9, T12), ist es nie, wer es machte, verlangte oder freigab.
- Eine Abweichung trägt Grund und Namen; das Soll dafür ist `SYSTEM_LOGIC.md`.

### Log, Dokumente, Schloss → `docs/stand/dokumente-und-log.md`, `docs/dokumente.md`
Das eine Log für alles, die eine Ablage für jede Datei, die Vertraulichkeit.
- **Die Datenbank schreibt das Log selbst** und es ist unveränderlich; ohne Handelnden (`core/actor.act`) scheitert jedes
  Schreiben. Geschwärzt wird nur über `log.redact`.
- **Dieselbe Datei ist dasselbe Dokument**; angelegt wird es erst mit «Freigeben»; ein Pflichtfeld ist änderbar, nie leer.
- **Das Schloss gilt überall** (`services/viewers`): ERP, Link, Verlauf, Suche, Aufgabe, KI.
- Am Server öffnet ein PDF nur `services/pdf`; im Browser zeichnet es `components/beleg/pdf-pages`.

### CRM, Kommunikation, Mail, Newsletter → `docs/stand/crm-und-mail.md`
Personen, Firmen, Adressbuch, Nachrichten im Verlauf, Gmail je Gesellschaft und Person, Rundschreiben und Newsletter.
- **Die Rolle ist der Zugang** (`domain/policy.RULES`; im Frontend nur `isStaff()` und `isAdmin()`); von selbst Admin wird nur
  `initial_admin_email`, solange es keinen gibt.
- **Jede Mail des Hauses geht durch `services/outbox`**, wird beim Anlegen gebaut und geht genau einmal hinaus.
- **Eine persönliche Mail sehen nur ihre Personen**, auch kein Admin (`viewers.sees_message` ↔ `viewers.sql`); ist die Gesellschaft
  beteiligt, sehen sie alle. Jede neue Abfrage über Nachrichten geht durch diese Regel (`tests/test_mail_ein_ort.py`).
- **Eine Firma entsteht nur über `sites.resolve`** (Schlüssel UID bzw. Name), eine Person über `people.ensure` oder die Anlegemaske.
- **Newsletter nur mit Einwilligung als Nachweis** (append-only); das ERP meldet niemanden an.
- «Offen» ist abgeleitet; die Richtung einer Nachricht ist eine Tatsache, nicht die Rolle des Absenders.

### Der Assistent → `docs/stand/assistent.md`
Das «+» als Gespräch mit der KI, Vorschläge, Sprache, Wissen, Claude über MCP.
- **Die KI führt nie aus**: sie bereitet einen Vorschlag vor, übernommen wird er von der Person im ERP, genau einmal.
- **Sie schlägt nur vor, was der Mensch ganz sieht** (`handgriff.opens`); eine Mail sendet und ein Papier stellt immer ein Mensch.
- **Ein Vorschlag ist die echte Route** mit den Rechten der Person; kein zweiter Weg, keine gepflegte Liste.
- **Die KI liest genau als die Person, für die sie arbeitet**, mit deren Schloss; was alle sehen, liest als `ai_tools.reader`.
  Dem Admin nennt sie auch die Zahlen aus Bank und Buchhaltung (`handgriff.BOOKS`), nie den Lohnlauf.
- **Ton wird nie gespeichert**: ein Diktat wird live Text im Feld, gesendet von der Person.
- Eine Tür `services/ai.py`, Deckel in Franken je Tag. Ohne KI geht alles andere weiter.

### Zeiterfassung → `docs/stand/zeiterfassung.md`, `docs/zeiterfassung-spezifikation.md`
Stempel, Absenzen, Stundenkonto, Ferien, Verträge.
- **Gespeichert wird nur Eingegebenes, append-only**; Konto, Ferien und Hinweise sind Ableitungen (`time_ledger.ledger`).
- **Eine Schreibstelle** `time_entries.record`: Stempel ändert die Person 7 Tage zurück, der Admin bis zur Lohnabrechnung
  (Absenzen beide bis dahin); danach korrigiert eine Buchung.
- **Ein Wisch wird nie von selbst wiederholt**: ohne Antwort zeigt die Seite, was der Server wirklich hat.
- Sichtbar nur für die Person selbst und den Admin.

### Lohn → `docs/stand/lohn.md`
Anstellung, Personalangaben, Lohnlauf, Zahlungsdatei, Quellensteuer, Austritt, Jahresende.
- **Lohn sehen nur die Person und der Admin**; keine Beträge in Aufgaben, Ereignissen und Geldereignissen.
- **Eine Vorschau schreibt nichts**; freigegeben wird mit ihrer Prüfsumme, der Reihe nach. Was das ERP nicht sicher rechnen
  kann, hält an und sagt den Satz.
- **Keine Doppelzahlung**: eine Datei enthält nur Abrechnungen, die noch in keiner stehen; ist die zweite Person hinterlegt, nie allein.
- Bundeswerte stehen im Code (`domain/payroll_federal`), Soll und Fälle in `backend/tests/payroll_cases/`.

### MWST, Bank, Bilanz, Jahresabschluss → `docs/stand/mwst-bank-bilanz.md`
Die Buchhaltung, abgeleitet aus dem, was ohnehin erfasst ist.
- **Niemand bucht: das ERP übersetzt**; Konten und Tabellen stehen im Code (`domain/accounts`), Unbekanntes hält an.
- **Festgeschriebenes ändert sich nie**; der Unterschied steht im nächsten Monat, der Jahresabschluss ist eine eigene Schicht.
- **Der Mensch wählt ein Wort, nie ein Konto**; ein Vorschlag wird erst mit «Bestätigen» gebucht.
- Wer Konten, Tabellen oder eine Regel in `domain/ledger` ändert, ändert den Kontenplan (`ledger_plan.checksum`, `RULES`).
- Nur der Admin sieht und handelt; Kontoauszüge einlesen darf, wer Zahlungen erfasst.

### Konformität → `docs/stand/konformitaet.md`
Die Mappe am Stück und die Konformitätserklärung (Maschinenrecht).
- **Die Erklärung schreibt nie die KI**: feste Sätze, Werte nur aus der Mappe, erst wenn nichts fehlt.
- **Das ERP sagt nie «in Ordnung», nur «vollständig»**; einordnen und beantworten tut ein Mensch, geliefert ist eingefroren.

### Aufgaben und Takt → `docs/stand/aufgaben-und-takt.md`
Was jemand zu tun hat, und was ohne offenen Browser läuft.
- **Eine Aufgabe ist abgeleitet**, nie angelegt, nie abgehakt (`services/tasks.collect`); jeder Bereich meldet sich an.
- **Eine Person, eine Aufgabe**; «Nehmen» steht nur am Datensatz. Lesen schreibt nichts.
- **Der Takt** (`services/tick.TASKS`, alle 5 Minuten): je Eintrag gespeichert, ein kaputter Eintrag hält die übrigen nicht auf.

### Website → `docs/stand/website.md`, `website/WEBSITE_PLAN.md`
Die öffentliche Website (Astro, getrennt vom ERP, dieselbe Hosting-Site) und ihre Statistik.
- **Jeder Text geht durch `t()`** und wird im selben Zug in jede gebaute Sprache übersetzt; der Build bricht sonst ab.
- **Was nicht feststeht, steht nicht da**; keine Beispielbilder, keine Platzhalter-Vermerke.
- **Kontaktdaten und Rechtstexte kommen aus dem ERP**; Kopf und Fuss gelten auch für Konto und ERP.
- **Keine Cookies, keine IP**; was nicht in den Index soll, trägt `noindex`.

## Leitbild (VERBINDLICH)

### ERP ist Master – alles andere ist Spiegelbild
Jeder Datensatz hat **genau EINEN Ort, an dem er gepflegt wird: das ERP.** Konto, Website
und alles andere sind Spiegel. Dieselbe fachliche Angabe ist **nie an zwei Stellen
editierbar**; ausserhalb des ERP schreibt nur der **Selbstbedienungs-Pfad** einer Person auf
ihre eigenen Daten, und zwar über **denselben Pfad** (`people.apply_profile_update`).
**Das ERP muss ALLES können**, was aussen geht (`ErpAdminUpdate` erbt von
`UserProfileUpdate`). **Jede Route der Selbstbedienung** (`/api/v1/auth/…`) steht in
`domain/policy.SELF_SERVICE` – mit ihrem Gegenstück am ERP-Datensatz oder als `SelfOnly` mit Grund
(Passkey einrichten, Anmelde-E-Mail wechseln); Wächter `test_erp_master`, Prüfung
`docs/history/2026-11-11-erp-master-pruefung.md`.

### Eine Sache, eine Stelle
Gleiche Bedeutung → gleicher Name, gleiche Datenform, **eine** Implementierung:
`services/address.py` (Adressen) · `services/people.py` (Personennamen, Personensuche
`people.search` hinter `GET /erp/people`) · `services/address_book.py` · `services/lookup.py` («welchen Datensatz meinst du», Nummer ODER Name) ·
`services/sites.py` (Gesellschaften) · `objects.obj_nr` (Objektnummer) · `objects.TYPES` (**welche Typen eine Nummer tragen** – Tabelle und Wort; Namen über die Registry, `record_labels`) · `core/clock` (**jetzt, Tag, Zeitstempel** – `utcnow` · `day` · `stamp`; Wächter `test_clock`) · `core/locks` (**jede Sperre** – Räume und Schlüssel, `xact` · `hold`, eine Person `person`; Wächter `test_locks`) · `domain/policy.py` (**wer
darf was** – eine Regeltabelle `RULES`, `may` ↔ `require`; Rollen nur dort) · `domain/errors.py`
(**jede Abweisung**: `Invalid` · `Forbidden` · `NotFound` · `Conflict` …, EINE Antwortform
`{detail, code, field?}`) · `domain/number.py` (jede Zahl aus einer Eingabe) ·
`services/documents.py` (jede Datei, `file` ist die einzige Anlage) · `services/handgriff.py` (jede
Handlung der KI – die echte Route) · `core/outside.py` (alles nach aussen) · `services/ai.py` (jeder
KI-Aufruf) · `components/erp/document-draft.tsx` (jeder Entwurf) ·
`components/form/field.tsx` + `use-field.ts` (jedes Eingabefeld, ESLint-Wächter) ·
`components/erp/address-field.tsx` · `object-select.tsx` (jedes Referenzfeld) ·
`lib/when.ts` (die einzige Datums-Ausgabe) · `lib/use-autosave.ts`. Zwei Wege für dieselbe
Sache sind ein Bug, auch wenn beide funktionieren.

**Ein Trennzeichen** (R1b, Inhaber 21.12.2026): Getrennt wird mit « | » (`domain/words.SEP` ·
`joined`, generiert nach `lib/words.ts`; auf Papier und in der Mail der Strich `a4.SEP` · `a4.joined`),
aufgezählt mit Komma und «oder» (`words.either`); «·» ist nirgends sichtbar – nicht im ERP, nicht in
Mails, Papieren, Abweisungen und auf der Website (Wächter `tests/test_kein_punkt.py`,
`frontend/scripts/sep.test.mjs`, `website/scripts/check-site.mjs`). Kommentare, Docstrings und Texte
nur für die KI dürfen es tragen.

### Das Feld erklärt sich – für Mensch und KI
Eine Regel steht **am Feld** (Länge, Muster, Einheit, Bereich, Beispiel, worauf eine Nummer zeigt –
`Field(description=…)`, Beschreibungen aus der Fachschicht erzeugt, wo es Listen sind) und gelangt
von dort ins JSON-Schema, das die KI über `handlung` liest; was sich nicht am Feld sagen lässt,
lehrt die Route im Probelauf mit einem Satz. **Nie still korrigieren** (zu lang wird abgewiesen,
nicht gekürzt), **jede Abweisung nennt ihr Feld** (422: `field` und `fields` = je Feld der Satz, das genaue
Feld als Pfad – `rates.qst.0.debtor_number` – und dazu das Feld oben –
die Oberfläche schreibt ihn ans Feld, statt die Regel nachzubauen). Wächter
`tests/test_felder_erklaert.py`: jedes Feld einer Handlung beschrieben · kein Feld kürzt still ·
Abweisung mit Feld · Partner ist eine Person. Der Auftrag der KI nennt keine Route (`test_auftrag_ohne_routen`): was sie
kann, sagen Katalog und Felder – dieselben, die Claude über MCP und der Mensch sehen.

### Zwei Formen einer Regel – nie zwei Regeln
Braucht eine Regel eine Form, die den **Grund** nennt, und eine, die **prüft/abweist**,
stehen beide in EINEM Modul mit demselben Namensstamm (`composing.title_problem` ↔
`assert_title`, `competences.drop_problem` ↔ `assert_drop`, `sending.send_problem` ↔ `assert_send`). So sagen
Oberfläche und Dienst garantiert dasselbe.

### Weitere Grundsätze
- **Ableitung statt Spalte** – eine gespeicherte Kopie ist die zweite Wahrheit (offen,
  fällig, Zustand eines Dokuments, Stundenkonto, Ferien).
- **Nichtverfügbarkeit ist kein Zustand** – was fehlt, ist eine Zeile; das System
  **bietet an**, der Mensch entscheidet; automatisch angelegt wird nie etwas.
- **`can` ist Auskunft UND Tor** – ein Knopf, der nie etwas tun kann, steht nicht da.
- **Kein Löschen, Gegenbuchung** – Soft-Delete, Korrekturbelege, Log append-only.
- **`busy` sperrt Handlungen, nie Geometrie** – ein Auto-Save verschiebt nichts.
- **Nichts scheitert still** – eine Betriebsmeldung geht durch EINE Stelle mit Stufe (`core/report`:
  info · warn · error; ERROR geht per Mail, `infra/setup-meldungen.sh`), ein gescheiterter Abruf meldet sich (`lib/notice`), eine
  gescheiterte Migration macht den Deploy rot (`/health` → `scripts/check-schema.sh`), ein
  Ausfall der KI nennt seinen Grund (`ai.problem`).
- **Über die API-Grenze wird generiert, nicht gespiegelt**: Status-Katalog
  (`scripts/dump_statuses` → `lib/status-catalog.ts`) und Vokabular (`scripts/dump_vocab` →
  `lib/vocab.ts`: Kompetenzen, Versandarten, Kanal-Arten, Symbole der Zeiterfassung, Länder mit Währung und
  Steuerkennungen `domain/countries`, Kantone, Anrede, die Personalangaben `domain/staff_facts`: Arten, Titel,
  Wörter jeder Auswahl; Lohnarten, Bundeswerte, Rollen); was die Oberfläche selbst hält (Symbol,
  Farbwert, Hover), ist gegen die generierten Schlüssel getippt (`Record<…Key, …>`) – ein
  neuer Schlüssel ist ein Typfehler. Die CI prüft, dass alles Generierte aktuell ist. Jeder Aufruf in `lib/api.ts` trifft eine Backend-Route
  (`tests/test_api_routes.py`). **Die Kernwörter** stehen EINMAL in `domain/words.py`
  (`scripts/dump_words` → `lib/words.ts`); ein altes Wort in einer festen Zeichenkette macht den
  Wächter R83 rot (`tests/test_woerterbuch.py`, `frontend/scripts/words.test.mjs`; die Ausnahmeliste
  für den alten Kern ist seit E1 leer).

## Konventionen
- DB-Felder snake_case, Englisch · API `/api/v1/{resource}` · Timestamps UTC in der DB.
- **Speichern am Ende der Anfrage** (`core/database.DB`, `scope="function"`): kein Router und
  kein Dienst einer Anfrage ruft `commit` (`flush` genügt für eine Nummer; Wächter
  `test_handgriff`); Hintergrundarbeit (Takt, Abgleich, Diktieren) speichert je Einheit.
- **Soft-Delete**: nie hard delete, nur `is_active=false` – und `is_active` gibt es **nur, wo
  wirklich gelöscht wird** (`models/base.SoftDeleteMixin`: Adressen, Referenzen, Feiertage,
  Postfächer, Nachrichten, Passkeys, Firmen). Append-only-Tabellen,
  Ableitungen und Belege tragen die Spalte nicht. `is_active` (Soft-Delete) und `status`
  (fachlich) sind zwei Achsen – nicht verwechseln.
- **Fehler**: eine Art aus `domain/errors` mit einem Satz, der die Sache **nennt** (Nummer oder
  Name in «»); Dienste und Fachschicht kennen kein HTTP (Wächter `test_errors`). Die Antwort ist
  überall `{detail, code, field?}` (bei 422 dazu `fields`); die Oberfläche liest sie als `ApiError`
  (`message`, `code`, `field`, `fields`).
- Max. Funktionslänge 80 Zeilen · TypeScript strict, kein `any` · ESLint `no-unused-vars`.
- **Autosave** überall (`lib/use-autosave.ts`, debounced 3 s, Enter sofort, Rückmeldung im
  Karten-Kopf). Kein Speichern-Knopf.
- **Datum** nur über `lib/when.ts` (`when` = Auskunft, `day` = Tag auf dem Papier); eingegeben
  wird es mit oder ohne Punkte («3.12.26», «031226», «3.12» = dieses Jahr – `parseDay`), beim
  Tippen kommen die Punkte von selbst (`typeDay`).
- **Nummernkreis**: universell 9-stellig, 100'000'001–999'999'999, für ALLE Objekte;
  Registry `objects` (hält auch Nummern entfernter Typen, `objects.TYPES`). Die
  Rechnungsnummer ist die Objektnummer des Rechnungspapiers, und ein Strich nach einer Nummer heisst
  Fassung (Zielbild R1, R4; E2).
- **MWST CH**: 8.1 % · 2.6 % · 3.8 %, dazu die Codes ohne Steuer – nur aus `domain/money.CODES`, bestimmt vom Ort der
  Leistung (`docs/stand/geld-und-auftrag.md` «MWST der Schweiz»).

## Design System (VERBINDLICH)
Grundlage ALLER Oberflächen (Website, Konto, ERP, E-Mail, Papiere). Regeln, wie sie gebaut sind:
**`docs/design-system/README.md`** (vor UI-Arbeit lesen), Skill `inexxio-design-system`; das
Artefakt «INEXXIO Design System» zeigt dasselbe zum Anschauen und folgt dem Code. Tokens **nur** in
`frontend/src/styles/design-system/colors_and_type.css` (zwei Schichten: Skalen → Rollen; die
Website generiert ihre daraus); **jedes Token wird gelesen** (Wächter `design.test.mjs`).
Farbe = Bedeutung: **kühle, neutrale Grautöne** (v4) tragen die Fläche, **Rot (`inexxio`) ist
der eine laute Akzent** (nie in Überschriften), **Slate (`accent`) die leise Stimme**. **Ein Radius,
4 px, überall** (`--r`). Website: eine Überschrift-Form, Rot nur für die
Anfrage, Glas nur, was schwebt (Kopfleiste, Handy-Leiste, Knöpfe auf Fotos), im ERP nur auf der schwarzen Kachel. Wörter: kein
«Fixpreis», keine «Werkstatt». ERP: Struktur vor Fläche (Haarlinien statt
Schatten), **jeder Datensatz ist eine Seite aus hellgrauen Kacheln auf Weiss, mit schwarzen Symbolen und einer schwarzen Kachel mit Foto** (`DetailBody tiles`, README §7;
Felder mit der Beschriftung in der Linie, gefüllt grau, leer weiss, keine Reiter, eine Sprungleiste darüber); links die Liste, rechts das «+»; Symbole sind schwarz (keine Farbe je Art), Status als Etikett mit Wort, Lucide-Symbole statt Text, tabellarische Zahlen,
Infotexte im Hover, 8-px-Raster, Inter / Inter Tight. **Die Alt-Palette ist weg** (`slate-*`,
`blue-*`, `gray-*`, `brand-*`, `#2563eb`: 0 Vorkommen), ebenso Dunkelmodus und die v4-Mockups.
Eine unbekannte Tailwind-Klasse oder CSS-Variable erzeugt still nichts – hinsehen, nicht nur bauen.

## Schema
- **Die Migration ist der einzige Weg.** `backend/start.sh` fährt `alembic upgrade head` bei
  **jedem** Start, auf jeder Umgebung. Scheitert der Lauf, **startet der Dienst nicht** (Cloud
  Run behält die alte Revision); einzige Ausnahme ist «Can't locate revision» (die DB ist
  neuer als der Code, nach einem Revert) – dann startet er mit Warnung. Es gibt **keine
  Start-Netze** mehr (kein `create_all`, keine Spalten-/Index-Netze, keine Daten-Reparaturen
  beim Start; entfernt Oktober 2026, `docs/attic.md`).
- **Basis `161`** (`alembic/versions/161_baseline.sql`, eingefroren aus `pg_dump`) fasst die
  früheren 161 Migrationen zusammen; jede Änderung ist eine neue Migration ab `162`.
- **Eine gescheiterte Migration bleibt nie unbemerkt**: `/health` sagt `schema` (`current` ·
  `behind`), `revision` und `head` (503, wenn etwas nicht stimmt); nach jedem Deploy liest
  `scripts/check-schema.sh` das und macht den Lauf rot.
- **Der Start schreibt nur, was aus dem Code folgt**: die Trigger aus der Fachschicht
  (`log.append_only_sql` (Liste `log.APPEND_ONLY`), `log.triggers_sql` – die
  Funktionen des Logs und je Tabelle ihr Zeilen-Trigger; eine Tabelle, die `domain/log.OBJECT`
  nicht kennt, hält den Start an; geschrieben wird nur, was nicht genau so dasteht), den Betreiber als Datensatz
  und die Rechtstexte als Dokumente (`main.lifespan`). Er löscht nichts und ernennt niemanden
  – von selbst Admin wird nur `initial_admin_email`, beim Login, solange es keinen gibt (`core/auth`).
- **Neue Tabelle** = voller Spaltensatz in der Migration (inkl. geerbter `is_active`,
  `created_at`, `updated_at`); Datenänderungen stehen in der Migration selbst.
  **Zwei-Deploy-Regel für Drops**: erst das Mapping weg, im Folge-Deploy die Spalte (Liste in
  `docs/backlog.md`). Ein Wächter baut das Schema aus den Migrationen und verlangt beide
  Richtungen: alles, was ein Modell kennt (Tabelle, Spalte, Index, Fremdschlüssel), steht da,
  und nichts, was kein Modell kennt (Ausnahmen in `PENDING_DROP`).

## Tests und CI
- Das Gate steht **einmal** in `.github/workflows/quality.yml`: auf jedem Push eines
  Feature-Branches und vor Dev- **und** Prod-Deploy, ausser derselbe Inhalt ist eben geprüft (nicht auf Pull Requests – der Release-PR
  wäre ein dritter Lauf desselben Codes); die Jobs laufen parallel
  (mit pip-/npm-Cache), die Backend-Tests in vier Teilen mit je eigener Datenbank – welche Datei wo läuft,
  rechnet `tests/parts.py` aus der Dateiliste. Frontend `type-check` · `lint` (ESLint trägt die Hausregeln: Datum
  nur über `lib/when`, Rollen nur über `isStaff`, kein `disabled={busy}` an Feldern) ·
  `npm test` · Build; Backend `ruff check` (nur F-Regeln, `backend/ruff.toml`), `pytest
  tests/ -rs` mit `INEXXIO_REQUIRE_DB=1` (ohne DB ein Fehler, kein stiller Skip; das Schema
  baut der Testlauf aus den Migrationen), generierte Dateien (`openapi.json`, `api.ts`,
  `status-catalog.ts`) aktuell; Website `npm test`, `astro check`, `export-erp.mjs
  --check`, Build mit `check-site`. Aus dem Deploy baut das Gate nicht (`build: false`)
  und läuft nicht noch einmal, wenn genau dieser Inhalt in den letzten 24 Stunden bestand (`scripts/tested-before.sh`).
- **Tests prüfen Verhalten, nicht Quelltext** – Regeln der Oberfläche prüft die Oberfläche selbst
  (`frontend/scripts/*.test.mjs`, auf dem Syntaxbaum, `scripts/lib/source.mjs`); kein Backend-Test liest
  ihren Quelltext (Wächter `test_tests_read_behaviour`); Personen und Firmen kommen aus
  `tests/factories.py` (Fixtures `make_person`, `make_firm`, `own_company`).
- **Lokal testen wie die CI**: gegen ein Schema, das nur aus den Migrationen kommt
  (`tests/test_schema_is_built_by_the_migrations.py` baut es selbst).
- Das Soll steht vor dem Test: `SYSTEM_LOGIC.md` (R1–R84, T1–T13) und das MWST-Soll
  (`backend/tests/money_cases/mwst_soll.md` + `.json`). `tests/invariants.py` prüft die Invarianten
  I16 bis I43 (Geld, Lohn, Bank, Bücher, Jahresabschluss); eine neue entsteht mit ihrer Etappe.
- **Die Doku hat einen Wächter** (`tests/test_doku.py`): CLAUDE.md bleibt kurz, jeder genannte `docs/`-Pfad existiert.
- **Jeder neue Wächter wird gegen seine Bug-Form gegengeprüft** – ein Wächter, der nie
  anschlägt, ist von einem kaputten nicht zu unterscheiden. Wächter prüfen die **Regel**,
  nicht die Form der heutigen Lösung.

## Sicherheit und Datenschutz
**Gebaut:** HTTPS/HSTS, CSP und Security-Header (`firebase.json`; Google nur mit den genauen
Adressen – Anmeldung, Karten; `connect-src` nennt den eigenen Cloud-Run-Dienst genau, der Deploy
setzt ihn statt `*.a.run.app` ein – dort läuft das Gespräch mit der KI live; `unsafe-inline`/
`unsafe-eval` bleiben, solange Next-Export, Google Maps und der Scanner sie brauchen); Firebase-Anmeldung,
Passkeys serverseitig (`services/passkey.py`), eine Anmeldung läuft ab (`core/auth.assert_login`); Secrets nur im Google Secret Manager. **Jede
Änderung** steht im Log (`log`, von der Datenbank selbst geschrieben, mit Handelndem und
Vorgang), jeder KI-Aufruf auch (`ai.call`, Handelnder `ai` im Namen der Person); geöffnete
Dokumente (`document.read`, `document.viewed`) ebenso. Das Log ist
unveränderlich und je Tag versiegelt; Schwärzen (Datenschutz) nur über `log.redact`. Hochgeladene Dateien, die nicht Bild oder PDF sind, kommen mit
`Content-Security-Policy: sandbox`.
**Vorgemerkt, nicht gebaut:** TOTP-MFA für Admins, Brute-Force-Sperre.
CH DSG + DSGVO: **keine Cookies, kein Einwilligungs-Dialog**; die **eigene Statistik der Website**
speichert keine IP und legt nichts auf dem Gerät ab (`docs/stand/website.md`). Buchungsbelege unveränderlich (10 Jahre).

## Pflichtregeln für Claude – vor jeder Änderung
1. **Zuerst mit Remote synchronisieren** – vor der ersten Code-Änderung einer Sitzung:
   ```bash
   git fetch origin develop
   git pull origin develop
   git log --oneline -5
   git status
   ```
2. **Dateien immer frisch lesen** – Kontext-Zusammenfassungen beschreiben Dateien, wie sie
   *waren*. Vor jedem Edit die Datei neu laden.
3. **Nur auf Basis des aktuellen `develop`-Stands** ändern – nie auf Basis früherer
   Sitzungen, ungepushter eigener Edits oder Annahmen.
4. **Branch-Workflow**: Entwicklung auf Feature-Branch (z. B. `claude/...`); Merge nach
   `develop` erst nach ausdrücklicher Freigabe; direkt auf `develop` nur auf Anweisung.
5. **Im Zweifel gilt der Code.** Eine Doku-Aussage, die der Code widerlegt, wird korrigiert,
   nicht befolgt. Ausnahme `SYSTEM_LOGIC.md`: es ist das vorher notierte **Soll** der Tests –
   widerspricht der Code einem Satz dort, ist das ein Befund (`open_finding` +
   `docs/backlog.md`), keine Doku-Korrektur; ausser der Satz beschreibt einen Ist-Zustand
   («gebaut», «es gibt kein …»), dann gilt diese Regel.
6. **CLAUDE.md und `docs/stand/` beschreiben nur den Ist-Stand.** Nach einer Runde wird der Stand in
   `docs/stand/<modul>.md` nachgezogen, hier nur, wenn sich eine Regel für alles oder eine harte Regel eines Moduls
   ändert; der **Rundenbericht** (was, warum, gemessen, verworfen) gehört als
   `docs/history/<JJJJ-MM-TT>-<thema>.md` nach `docs/history/`, nie hierher.
7. **Zwei Stufen, ein Weg nach oben** (entschieden 21.11.2026): `develop` = **Staging**
   (inexxio-dev, jeder Push), `main` = **Produktion** (inexxio-prod). Ein **Release** ist ein Pull
   Request `develop` → `main`, eröffnet erst, wenn ein Stand live gehen soll, gemergt **nur mit
   Freigabe des Inhabers**. Der Merge rollt nichts aus: live geht es erst mit dem Start von Hand (Actions → «Deploy →
   Production» → «Run workflow» → `main`), **auch der nur durch den Inhaber oder auf sein ausdrückliches Wort**. Nie direkt
   auf `main` committen; kein PR, der offen liegen bleibt. **Ein Release = ein Lauf in Actions**
   («Deploy → Production»). `develop` bleibt nach dem Merge bestehen (GitHub löscht ihn nicht mehr,
   «Automatically delete head branches» ist aus, 28.11.2026); nach dem Release nichts auf `develop`
   schieben, nur um ihn nachzuziehen – sonst liefe Dev noch einmal mit demselben Stand.
8. **Website: jede Sprache mitdenken** – eine Änderung an einem Text der Website ist erst fertig,
   wenn sie in jeder gebauten Sprache (`website/src/config/languages.mjs`) nachgezogen ist (Glossar
   und Regeln: `website/src/i18n/README.md`); der Build erzwingt es.
9. **Daten zuerst auf Dev, dann in der Produktion** (Inhaber, 27.12.2026): was ins ERP eingespielt wird, wird auf Dev geprobt.
   Dev bekommt den Inhalt der Produktion mit `scripts/copy-prod-to-dev.sh` (`infra/README.md`).
10. **Rollback-Punkte als Commit-Hash nennen** – Git-Tags lassen sich aus der
   Cloud-Umgebung nicht pushen und sind auf dem Remote nicht nachweisbar.

## Lokale Entwicklung
Schritt für Schritt, auch was die Anmeldung lokal braucht: `README.md`. Kurz:
```bash
docker compose up -d                          # PostgreSQL 16 mit pgvector (Migration 170), Datenbank inexxio_local
cp .env.example backend/.env                  # gelesen wird backend/.env
cd backend && pip install --require-hashes -r requirements.lock && alembic upgrade head
cd backend && uvicorn app.main:app --reload --port 8000

# Website, danach Frontend (ohne Website-Build sind Kopf/Fuss Platzhalter)
cd website && npm install && npm run build
cd frontend && npm install && npm run dev
```

## Deployment
- **Ein Ablauf** `.github/workflows/deploy.yml` (Gate **und** Build von Website + Frontend als
  Artefakt **gleichzeitig** → erst wenn beide grün: Backend nach Cloud Run + `check-schema.sh` →
  Hosting genau dieses Artefakts); `deploy-dev.yml` und `deploy-prod.yml` rufen ihn nur mit den
  Werten ihrer Umgebung auf (Prod nach der Freigabe). Die umgerechneten Bilder der Website liegen
  im Zwischenspeicher (`actions/cache`, `website/node_modules/.astro`). Wie lange er dauert, bestimmen die Backend-Tests.
- **Staging (Dev)**: Push auf `develop`. Cloud Run `inexxio-backend-dev` (europe-west6, min 0 / max 2),
  Firebase Hosting `inexxio-dev` → https://inexxio-dev.web.app; nie indexiert (X-Robots-Tag).
- **Produktion (Prod)**: Release-PR `develop` → `main` (Regel 7), dann Start von Hand auf `main` (`workflow_dispatch`); setzt den
  `/api/**`-Rewrite per `jq` auf den Prod-Dienst und bricht sonst ab (min 0 / max 2 bis zum
  Go-live; mehr Instanzen erst ab Cloud SQL `db-g1-small`).
- Erster Besuch nach einem Deploy: einmal Hard-Refresh (Ctrl+Shift+R).

## Status
Phase 1 · Deployment develop → https://inexxio-dev.web.app · Website in Produktion https://inexxio.com · Stand je Bereich, was
nicht vorhanden und was offen ist: `docs/stand/ueberblick.md` · bewusst Wartendes: `docs/backlog.md`.

## Phasenplan
| Phase | Zeitraum | Inhalt |
|-------|----------|--------|
| 1 – Fundament | Mt. 1–5 | Google Cloud, Firebase Auth, Website, ERP Kern |
| 2 – Kernprozesse | Mt. 6–10 | Einkauf + Lieferantenportal, Produktion, Verkauf + Kundenportal, Stripe |
| 3 – Erweiterungen | Mt. 11–16 | NCR/8D, CAPA, Audit, Risiko, ISO 9001, HR, Buchhaltung |
| 4 – KI & Auto | Mt. 17–22 | Bestellvorschlag KI, Semantische Suche, OCR |
| 5 – Advanced | Mt. 23+ | Bexio-Integration, Onshape API, ISO 14001 |
