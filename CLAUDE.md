# INEXXIO – Enterprise Central System

> **Diese Datei beschreibt den IST-STAND – sonst nichts.** Wie das System so geworden ist
> (die Runden, Testnotizen, Messungen, verworfenen Anläufe), steht in
> **`docs/history/2026-10-claude-md-chronik.md`** (die frühere CLAUDE.md, wörtlich).
> **Ein Rundenbericht gehört nach `docs/history/`, nicht in CLAUDE.md.**
>
> **Lesereihenfolge:** `CLAUDE.md` (Kontext, Regeln, was gebaut ist) → `PROCESS_CORE.md`
> (die Prozesslogik, verbindlich vor jeder Arbeit am Prozess; die Zeichenregeln des
> Prozessbilds in `docs/prozessbild.md`) → `SYSTEM_LOGIC.md` (die
> Regeln als prüfbare Sätze, Sackgassen-Analyse) → `docs/attic.md` (was entfernt ist und
> welche Entscheidung darin steckt) → `docs/history/` (warum es so wurde). Dazu
> `backend/CLAUDE.md`, `frontend/CLAUDE.md`, `website/WEBSITE_PLAN.md` für die Teilprojekte.
> Anforderungen (Zielbild, mit Kopfstatus): `docs/Lastenheft_v1.0.md`.
> **Entscheide des Inhabers** (bleibt so · wird umgesetzt · offen): `docs/aenderungsakte.md`.

## Was ist Inexxio?
Zentrales Unternehmenssystem für ein produzierendes Schweizer KMU (GmbH, Maschinenbau,
ca. 10 Mitarbeitende, ca. 1'000 Artikel). Ziel ist Website + ERP + Buchhaltung + HR +
Qualitätsmanagement; **gebaut sind heute das Fundament, der Prozess mit fünf Modulen, das
CRM mit Kommunikation, die Zeiterfassung, die Dokumente (eine Ablage) und die öffentliche
Website** (siehe «Status»).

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
           services/attachments, ausgeliefert über einen unerratbaren Token
Karten:    Google Places (Adress-Suche in jedem Adressfeld); Schlüssel je Umgebung aus dem
           Secret Manager (GOOGLE_MAPS_API_KEY), nicht aus der Datenbank
Infra:     Google Cloud Run (europe-west6) + Firebase Hosting; Cloud Scheduler ruft alle
           5 Minuten den Takt (POST /api/v1/internal/tick, Google-Token, infra/README.md)
Zahlung:   Stripe – eigene Bezahlkarte im ERP (Payment Element + Webhook). OPTIONAL:
           ohne Schlüssel gibt es den Dienst nicht (docs/stripe-setup.md)
E-Mail:    Gmail API – je eigener Gesellschaft ein Postfach, Abgleich + Versand.
           OPTIONAL: ohne OAuth-Client wird eine Mail nur erfasst (docs/gmail-setup.md)
KI:        Claude API (Anthropic SDK) – EINE Tür services/ai.py: Lesen (Haiku 5.5),
           Verfassen, Gespräch, Folgen (Sonnet 5.5, mit Werkzeugen), «Auf einen Blick» und Spam-Prüfung (Haiku 5.5), Deckel
           10 CHF je Tag, jeder Aufruf im Log (Kosten, Dauer); im Gespräch Websuche und Lesen
           von Seiten (Werkzeuge des Anbieters, je Suche 1 Rappen unter dem Deckel). Abschreiben: Gemini über
           Vertex AI; Bedeutungs-Zahlen: Vertex AI + pgvector. OPTIONAL: ohne ANTHROPIC_API_KEY
           bleibt das Gespräch Text; ohne Vertex fehlen Abschreiben und Suche nach Bedeutung
           («Der Assistent» unten)
Scanner:   OpenCV.js (Paket @techstark/opencv-js, als /vendor/opencv-<Version>.js
           ausgeliefert, geladen erst beim Scannen)
3D:        OpenCascade (Paket occt-import-js, LGPL, als /vendor/occt-import-js-<Version>/
           ausgeliefert) + Three.js, geladen erst, wenn ein 3D-Modell geöffnet wird
Onshape:   API-Schlüssel des Unternehmenskontos (ONSHAPE_ACCESS_KEY · _SECRET_KEY, Secret
           Manager): das Feld «Onshape» im Artikel-Entwurf (services/onshape) liest; einzig
           geschrieben wird die Artikelnummer ans Teil («Part number», Arbeitsstand). OPTIONAL:
           ohne Schlüssel gibt es das Feld, Onshape antwortet 503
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
│                       same-code.mjs (hat sich nur Text geändert, nie Code? – Prüfung für
│                       Arbeiten an Kommentaren)
└── docs/             ← adr/ (gültige, mit Kopfstatus; historische in history/adr/) · attic.md · backlog.md (offen, auch die Befunde)
                         · design-system/ (README = Regeln, reference/assets/logo) · prozessbild.md · gmail-setup.md · stripe-setup.md
                         · passkeys.md · dokumente.md · history/
```
Messwerkzeug: `backend/scripts/deadcode.py` – «was liest eigentlich niemand mehr?» für
Backend und Frontend (Erreichbarkeit + Exporte ohne Leser).

## Datenmodell (gültig)

```
Artikel        Ordner + Spezifikation + Erfassungsmaske + Erzeugungsprozess. Keine Menge.
  └─ Instanz   reine Gruppe (kind = einzeln | batch), eigene Objektnummer, KEINE Menge –
               die Menge IST die Anzahl ihrer Einzelinstanzen.
       └─ Einzelinstanz   das EINZIGE Arbeitsobjekt. Menge immer 1 (nicht gespeichert),
                          eigener Status, Nummer = <Instanznr>-<Suffix> (nicht aus
                          object_id_seq), Ort als Zeiger.
```
- **Material mit Inhalt** (`domain/content`, `articles.content`, Bauplan 03.12.2026): ein Artikel
  kann einen **Inhalt je Stück** tragen (Rolle Kordel 50'000 mm, Schachtel 1'000 Schrauben; eine
  Einheit ausser «Stk» verlangt ihn, nur einzeln serialisiert). Im Lager liegt das Stück, in der
  Stückliste steht eine **Menge** daraus (`amount`, bis 3 Nachkommastellen, höchstens der Inhalt).
  **Charge oder Inhalt?** Hat jedes Teil eine eigene Geschichte → Charge; sonst ist die Schachtel
  bzw. Rolle das Stück. Je Auftragszeile höchstens 1'000 neue Stücke (`content.MAX_NEW`).
- **Einzelinstanz-Regel:** im Prozess wird ausschliesslich mit Einzelinstanzen gearbeitet.
  Jede Ansicht höherer Ebene (Instanz, Artikel, Bestand) ist Filterung/Summierung, nie eine
  eigene Datenquelle. Eine Einzelinstanz zieht **keine** Objektnummer – es kann für sie gar
  kein Etikett geben; gescannt wird immer die **Instanz**.
- **Auftrag** → geordnete Modul-Liste (eingefrorene Kopie des Prozesses) → Einzelinstanzen
  passieren sie. **Artikel und Auftrag entstehen erst mit ihrer Freigabe** (ein `POST`,
  Anlegen = Freigeben); bis dahin lebt der Entwurf im Browser, ohne Zeile und ohne Nummer.
  Ein Artikel wird danach nicht mehr geändert.
- **Das Log** (`log`, Projektakte `docs/konzept/lernende-firma.md` §1): **eine** Tabelle,
  append-only, für alles, was geschieht. **Die Datenbank schreibt es selbst**: ein Trigger
  (`domain/log.log_row`) an jeder Tabelle hält jede Änderung fest – wer (`actor_kind`
  person · ai · system · external, `actor_id` = Objektnummer), woher (`source`, `request_id`
  je Anfrage), an welchem Ding (`object_id`, `domain/log.OBJECT`), nur das Geänderte
  (`changes`); Geheimes und Binäres nie im Klartext. **Wer handelt**, setzt `core/actor.act`
  an einer Stelle (Anmeldung, `public(…)` an öffentlichen Routen, Start, Migration) – **ohne
  Handelnden scheitert jedes Schreiben**. Fachliche Ereignisse ohne Zeilen-Änderung schreibt
  `services/log.event` (z. B. `ai.call`, `mail.send_failed`, `document.read`,
  `voucher.action`). Unveränderlich per Trigger (auch `TRUNCATE`); einzige Ausnahme die
  Schwärzung `log.redact`, die sich selbst einträgt. Je abgeschlossenem Tag ein verkettetes
  Siegel (`log_seal`, `log.seal_due` beim Start und im Takt, `log.verify`).
- **Ereignisse des Prozesses** stehen im Log als `process.<art>` (`process._pass` ist die
  eine Schreibstelle, über `log.process_events`); gelesen über die Sicht `process_log`
  (`models.ProcessEvent`). Bild, Protokoll, Stückliste und Journey sind **Ableitungen aus dem
  Log**, nie aus dem heutigen Zustand.
- **Exklusivität**: ein Stück ist in genau einem Auftrag aktiv – als partieller
  Unique-Index auf der offenen Zugehörigkeit (`order_units`).
- **Dokument** (`docs/dokumente.md`): Datei + Art + Name + Referenz(en), eigene
  Objektnummer. Neun Regeln; die wichtigsten: dieselbe Datei ist dasselbe Dokument, vorher gibt
  es nichts (Entwurf im Browser, «Freigeben» legt an), es erscheint genau dort, wohin seine
  Referenz zeigt – **auch an einem anderen Dokument** (die abgelöste Fassung am neuen, die Anlage
  an ihrem Vertrag; nie an sich selbst), ein **Pflichtfeld** (`domain/documents.FIELDS`) ist änderbar, nie leer,
  gelöscht wird nur, was nirgends hängt; die Angaben (`facts`) sind ein JSON-Objekt bis 64 KB
  (`domain/documents.clean_facts`). Zustand abgeleitet: Freigegeben · Unterschrift
  angefragt · Abgelehnt · Gelöscht. **Senden ist eine Mail an der Person** (`services/sending`, Änderungsakte U20): die Dokumente
  stehen als «Betrifft» an ihr, vertraulich nur, wenn jeder Empfänger im Schloss steht (`send_problem` ↔
  `assert_send`), die Mail erbt das Schloss. **Um eine Unterschrift gebeten wird, wer einen Block auf dem
  Papier hat und die Mail bekommt** (`signing.ask`, nur mit E-Mail); **Am Dokument steht EINE Liste der Blöcke** (`signing.signers`: offen · angefragt · unterschrieben · abgelehnt, je Zeile die Handlung): «Anfragen» legt eine Mail an genau diese Person an (das Dokument darin), «Unterschreiben» ist mein eigener Block gleich im ERP (`POST /auth/me/documents/{nr}/sign`, nie ein Vorschlag der KI); «Unterschriebenes Papier ablegen» scannt das von Hand gezeichnete Papier – **der Scan löst das Original ab** (`replaces`, `documents.replace`): er übernimmt dessen Referenzen (ausser Pflichtfeldern) und Schloss, das Original hängt an ihm («hängt an <Nr>», keine Handlung mehr, offene Bitten zählen nicht, alte Links unterschreiben nicht); wird diese Referenz entfernt, ist alles wie vorher. Ein Senden-Knopf am Dokument gibt es nicht. Beim
  Verfassen ist das Feld «Unterschreiben» die Liste der Blöcke (Objektnummern); die KI ergänzt nur
  Partei, Firma, Funktion, nie eine Person. **Jedes verfasste Papier hat einen Titel** – frei, nie leer,
  nie nur die Art (`composing.title_problem` ↔ `assert_title`), als Überschrift unter dem Kopf; Text im
  Blocksatz (auch Rechtstexte), Unterschriftsblöcke ohne Überschrift, in gewöhnlicher Schrift auf einer Höhe; die Unterschrift selbst ist nur Tinte, eng zugeschnitten, bis 16 mm hoch (eine breite begrenzt die Spalte), sitzt mit dem Datum davor auf der Linie und deckt sie nie (`lib/signature-ink.paperSignature`).
- **Das Schloss** (`services/viewers`, Migration 195, Änderungsakte U19): Dokument und Nachricht
  tragen `viewers` (Objektnummern von Personen, auch von aussen; `NULL` = offen). Abgeschlossen sehen
  es im ERP nur das Personal darin und der Admin; **nach aussen öffnet der Link es nur, wer angemeldet
  darin steht** (`viewers.may_open`, bei jedem Aufruf – wer herausgenommen wird, dessen Link öffnet es
  nicht mehr; Senden U20). Sonst keine Kachel, keine Zeile im Verlauf, keine Aufgabe, kein
  Treffer, der Name eines Dokuments heisst «vertraulich» (`record_labels.LOCKED`). Wer es anlegt,
  steht immer darin; ändern (`POST …/documents/{nr}/viewers` · `…/messages/{id}/viewers`) nur er
  und der Admin (`policy` «lock»). **Die KI liest genau als die Person, für die sie arbeitet**
  (Inhaber 06.12.2026, siehe «Der Assistent») – ihr Schloss gilt; was ohne Person für alle
  gespeichert wird («Auf einen Blick», das Wissen), liest nur Offenes (`ai_tools.reader`). Eine Nachricht
  ohne Schloss im Faden einer abgeschlossenen (Gmail-Faden, oder Anliegen + gemeinsame Person)
  erbt es (`communication._inherited`, in `write`); ein Dokument aus dem Anhang einer
  abgeschlossenen Mail ebenso. Oberfläche: `components/erp/lock.tsx` (Knopf, Personen, Zeichen)
  in Entwurf, Eingabe, Dokumentseite, Kachel und Blase.
- **Status** (`domain/statuses.py`, `CATALOG`): ein Eintrag trägt Beschriftung, Ampelton,
  Achsen, Bestand ↔ Historie (`stock`) und Endgültigkeit (`terminal`); ein Stück-Status ohne
  `stock` lässt die App nicht starten. Das Frontend **bekommt** den Katalog generiert
  (`scripts/dump_statuses.py` → `frontend/src/lib/status-catalog.ts`); die Zustände eines
  Dokuments sind ein eigener Katalog (`domain/document_states`, im selben Generat
  `DOCUMENT_STATE_CATALOG`). Stücke: Freigegeben ·
  Im Prozess · Gesperrt · Verbaut · Verkauft · Verschrottet. **Verschrottet ist endgültig**,
  durchgesetzt in `_pass` **und** per DB-Trigger `trg_instance_units_terminal` – ohne
  Umgehung. **`Verkauft`** schreibt das Ziel des Auftrags: was einer anderen Partei gehört,
  wird dort «Verkauft» statt «Freigegeben» – Historie wie Verbaut (kein Bestand, kein FIFO, kein
  Verbrauch), aber ein **regulärer Start** (Service beim Kunden, Retoure).
- **Auftragsstatus** (Im Prozess · Abgeschlossen · Abgebrochen) ist abgeleitet (`_derive`),
  nie gesetzt. **Abgeschlossen** = den definierten Weg zu Ende gegangen (auch über einen
  Ausgang). Es gibt **keine Abbruch-Funktion**: der Abbruch ist eine Abweichung mit gekappter
  Rückführung.
- **Die Wiederholung** (PROCESS_CORE §6.6, Projektakte `docs/konzept/wiederkehr.md`,
  `domain/loop.py` · `services/loop.py` · `components/erp/loop-card.tsx`): eingeschaltet nur im
  Entwurf eines regulären Auftrags (Takt, Ab, Bis – unbefristet oder ein Datum, «nach Anzahl» gibt
  es nicht, `docs/attic.md` –, je Lager-Zeile «gleiche Einzelinstanzen» oder «FIFO»), eingefroren
  als Ereignis `loop.set`. **Jeder Auftrag hat höchstens einen Nachfolger**,
  eine 1:1-Kopie über `orders.create_order` (`loop.next`, eindeutiger Index); der Takt legt ihn am
  Termin an. Fehlt etwas, **wartet** er (keine Periode geht verloren); ist ein Stück verschrottet,
  «geht nicht mehr» – beides in «zu tun». Beendet wird am neuesten Auftrag (`loop.ended`). Die
  Zahlung geht jedes Mal Offerte → Zusage → Rechnung; mit Zusage des Vorgängers und allen Preisen
  vorgegeben macht das System Anfrage und Zusage still (`loop.agreed`; die Offerte liegt ab wie
  «Nur ablegen»). Zustand abgeleitet:
  läuft · wartet · geht nicht mehr · beendet · abgeschlossen · weiter im Nachfolger.
- **Abweichungen sind ganz gewöhnliche Aufträge** (PROCESS_CORE §12): wer Stücke greift, die
  nicht regulär starten (`statuses.REGULAR_STARTS`: `Freigegeben`, `Verkauft`), ist
  automatisch eine dokumentierte Abweichung (entzogen, gesperrt, verbaut). Ob ein Stück zurückkehrt, ist eine Eigenschaft der **Verbindung**
  (`order_units.return_to_order_id`). Solange eine Rückführung aussteht, ist das Modul
  gesperrt (durchgesetzt in `process.confirm_step`). **Das Greifen IST das Aufheben**
  (Gesperrt, Verbaut, Verkauft) – kein «entsperren»-Endpunkt.
- **Ort** = Zeiger am Stück (`instance_units.place_object_id` ↔ `place_unit_id`, höchstens
  eines): Halter ist eine Instanz, ein Benutzer oder ein Unternehmen, beim Verbauen das
  Träger-Stück. Ändert nie Status oder Zugehörigkeit; keine Zyklen; **jedes Stück behält
  seinen Ort, ausser es ist verschrottet** (auch Gesperrt und Verkauft). Wird ein verbautes
  Stück gegriffen (Ausbau), bekommt es den Ort seines Trägers (`places.take_out`). Eine
  Schreibstelle: `services/places.py`.
- **Eigentum ist eine Ableitung, keine Spalte** (`voucher.sold_units`): das jüngste nicht
  stornierte Zahlungsmodul, das ein Stück passiert hat, sagt «geht an die Partei» oder «geht
  an uns» (ohne Zahlungsmodul: uns). Gelesen wird es nur am Ziel (`process._finish`): an die
  Partei → **Verkauft**, sonst **Freigegeben**. Ein Storno wirkt damit von selbst; zurück in
  den Bestand kommt Verkauftes nur über eine Retoure «an uns».
- **Pflicht zur Freigabe eines Artikels** (`articles.missing_for_release`): der Name; bei **Ware**
  dazu Abmessungen, Gewicht, Zolltarifnummer (HS – **eine Form** «8306.29», eingegeben mit oder ohne
  Punkt, `domain/hs`, an Artikel und Belegzeile) und Ursprungsland – eine Dienstleistung braucht
  nichts davon. **Das Gewicht einer Baugruppe rechnet die Stückliste vor** (`articles.bom_weight`,
  `ArticleValidation.bom_weight_kg`: Gewicht × Menge, bei Inhalt der Anteil; fehlt eines, nichts) –
  der Entwurf füllt es, solange niemand einen eigenen Wert schrieb.
- **Artikel-Lebenszyklus**: keine Versionierung – Änderung = neuer Artikel, der den alten
  **ersetzt** (`replaces_object_id` bei der Anlage → `replaced_by_id`). «Inaktiv» ist eine
  **Projektion** von `replaced_by_id`, kein Schalter. Nur ein freigegebener Artikel erzeugt
  Neues (`articles.may_create`); «ab Lager» bleibt erlaubt.
- **Person, Firma, Adressbuch, Nachricht** – siehe «CRM».

## Die Module (heute fünf)

Was ein Modultyp ist, steht in `backend/app/domain/modules.py` (`MODULES`); was er im
Editor mitbringt, in `frontend/src/lib/modules.ts`. Ausgeführt wird jedes Modul über
**einen** Endpunkt (`…/steps/{id}/confirm`, `process.confirm_step`). Rahmenregeln, die jedes
Modul erbt: **`Module.terminal` = Ausgang** (Editor bietet dahinter nichts an, Freigabe
weist ab, das Bild endet dort); **`Module.passes_itself` = lässt von selbst durch** (kein
«Bestätigen» von Hand, der Satz dazu; der Kern fragt die Eigenschaft, nie den Beleg – heute nur
die Zahlung); Kettenregel `domain/chain.py`; Farbe/Symbol reisen mit dem
Schritt (`ModuleFacts`), Unbekanntes sieht unbekannt aus; ein abgeschlossenes Modul zeigt
sein Protokoll (`services/record.py`, eine Ableitung für alle); ein Modul zeigt seine Sache
in jedem Zustand, nur die Aktionen hängen daran, ob es dran ist. **Jedes Modul beschreibt seine
Einstellungen** neben `clean_config` als JSON-Schema mit Beispielen (`Module.config_schema`,
Erfassungstypen `CaptureType.FIELDS`, `sampling.SCHEMA`); daraus beschreibt sich `ModuleInput`
(`module_type` als `enum`, je Typ `x-config-by-module-type`; Herkunft einer Zeile und Takt/Wahl der Wiederholung ebenfalls als `enum`) und damit jede Route, die Schritte
nimmt – die KI liest es über `handlung`. Wächter `test_module_config_schema`: was `clean_config`
liest, ist beschrieben, und umgekehrt.

**Der Arbeitsschritt** (Testlauf B4/B23/B50, `services/workstep.py`, `components/erp/step-frame.tsx`):
zum Rahmen jedes Schritts (`clean_step`) gehören, wo das Modul es sagt, **Anleitung** (`guide`,
nur `Module.guides` = Verbrauch: Schritt für Schritt, je Punkt ≤ 120 Zeichen, höchstens 20 – bei der
Datenerfassung SIND die Erfassungspunkte die Anleitung), **Unterlagen** (`documents`) und
**Hilfsmittel** (`aids`, beide nur `Module.equips` = Verbrauch und Datenerfassung; je höchstens 10
Nummern). Der Kopf eines Schritts trägt nur den Namen des Moduls (T3 Nr. 12). Eine Unterlage ist ein Dokument und hängt mit dem Schritt am Datensatz
(Artikel bzw. Auftrag, Teil `step:<id>`, Pflichtfeld `step.document`: Schloss, nicht abzulösen,
nicht zu löschen). Ein Hilfsmittel ist ein gewöhnlicher Artikel – **nie verbraucht, nie
reserviert, nicht gescannt**; der Schritt zeigt seine Instanzen mit Ort (`workstep.aids`). Bewegen,
Aussondern und Zahlung tragen nichts davon. Es gibt keine dritte Artikelart (B51: ein Laser ist Ware).

- **Datenerfassung** (PROCESS_CORE §4.4/§4.5/§9.0–§9.5, `capture-work.tsx`): **Ein Vorgang
  ist EINE Instanz** – Charge = 1 Scan, Einzelserialisierung = n Scans. Ohne Verifikation
  400; die Tastatur ist die Alternative im Scan-Dialog und wird als `verification='manual'`
  geloggt. **Der Scan gilt der Instanz, die Erfassung der Einzelinstanz** (Nutzlast Nummer →
  Punkt → Wert, Deckung in beide Richtungen). **«Nicht bestanden» rückt nicht vor** und legt
  nichts an; der Halt ist eine **Auskunft** (`held_units`), keine Sperre – das System bietet
  einen gewöhnlichen Auftrag mit vorgewählten Stücken an. **Die Stichprobe ist EINE Zahl**
  (Anteil an der Gesamtmenge, `domain/sampling.py`), gezogen einmal je Modul mit
  Erfassungspunkten beim Erreichen, zufällig, eingefroren als `sample`-Ereignis. **Bestätigt
  wird nur, was gezogen ist** (`process._drawn_only`); der ungeprüfte Rest läuft erst, wenn die
  Stichprobe durch und bestanden ist (`process.carry_on`). Erfassungspunkte: Text · Ja/Nein · Bild (nur
  Kamera, genau eine Aufnahme je Stück) · Signatur · Soll-Ist (mit Einheit; Toleranz ± oder nach
  unten anders, `below`) – je Typ eine Datei in `domain/capture_types/`. **Masse aus dem 3D-Modell**
  (`components/erp/model-points`): hängt ein Modell als Unterlage am Schritt, klickt man im Editor
  Masse an – nur, was man wählt, wird ein Soll-Ist-Punkt mit Bezug `model` (Dokument + Kennung des
  Masses), Toleranz aus dem Modell, sonst **ISO 2768-m** (`step.ISO_2768_M`, generiert); der Server
  prüft, dass das Modell Unterlage desselben Schritts ist und das Mass darin steht
  (`workstep._model_problems`). Beim Erfassen steht das Modell über den Punkten, das Mass des
  Punkts, an dem man ist, leuchtet.
- **Aussondern** (§9.4): Verschrotten (`Verschrottet`, endgültig) ↔ Sperren (`Gesperrt`)
  ist ein **Parameter** (`config.mode`), der Zustand wird abgeleitet (`exit_status_for`).
  Ein **Ausgang**. Der **Grund ist Pflicht beim Modellieren** (`config.reason`), zur Laufzeit
  ist der Scan die Bestätigung.
- **Verbrauch** (§9.6): Komponenten **treten am Modul ein** (`process._enter_at_step`); die
  Stückliste (`config.lines`) gilt **je Produkt-Stück** und wird beim Erreichen gerechnet.
  Welche Komponente in welches Produkt ging, steht im Log (`payload.into`); die Stückliste
  eines Stücks ist eine Ableitung (`services/genealogy`). **Nichtverfügbarkeit ist kein
  Zustand** (`StepNeed`: gebraucht · verfügbar · davon am Ort); das Material muss dort
  liegen, wo das Produkt liegt (`material_place`, «am Ort» heisst in der Halter-Kette).
  **Aus welchen Kisten genommen wird, sagt der Server** (`StepNeed.plan`: älteste zuerst, am
  Ort, wenn verlangt; dazu `missing` · `misplaced`) – die Oberfläche rechnet nicht nach.
  `Verbaut` ist nicht terminal (Demontage = Greifen). Kein Ausgang. **Aus einem Stück mit Inhalt
  wird entnommen** (`consumption._draw`, `process._draw_from`): je Produkt aus genau einer Rolle
  mit genug Rest (angebrochene zuerst, am Ort; reicht keine, ein Satz – wie bei jedem Teil); die
  Rolle tritt ein und gleich wieder aus («Freigegeben», gleicher Ort), das Log hält `into` und
  `amount`. **Der Rest ist eine Ableitung** (`consumption.rests`), gezeigt umgerechnet («noch
  23 m», `content.show` ↔ `lib/quantity`); leer ist eine Rolle erst, wenn ein Aussondern sie nimmt.
- **Bewegen** (§9.8): setzt den Ort, ändert keinen Status. Das **Ziel ist optional**:
  definiert → der Scan verifiziert, offen → der Scan wählt. **Ware zuerst, Ziel zuletzt**
  (der Ziel-Scan ist die Quittung der Ablage). Eine Spedition ist ein Einkauf, also ein
  Zahlungs-Modul daneben – Bewegen weiss nichts davon.
- **Zahlung** (§9.15, Schlüssel `beleg`, `domain/voucher.py` · `services/voucher*.py` (Kern →
  Kopf → Geld → Handlungen → Ansicht, `backend/CLAUDE.md`) · `services/voucher_docs.py` ·
  `beleg-work.tsx`): Geld mit einer zweiten Partei, **Einnahme ↔
  Ausgabe** als Einstellung (`Direction`). **Bei einer Ausgabe geht in keiner Stufe ein Papier an die
  Partei** – der erste Schritt heisst darum «Anfrage erfassen» (Stift statt Papierflieger; das
  Symbol folgt `paper_verbs`). Das Feld am Modul und die Zeile am Beleg heissen gleich:
  **Leistungsbeschreibung** (`voucher.TASK`, generiert). Stufen `offer → agreed → billed` (+ `cancelled`),
  **abgeleitet** aus den Tagen (`Voucher.stage`, keine Spalte);
  **Erledigt ist abgeleitet** (Saldo 0, bei Export mit Ausfuhrnachweis). **Jedes Verb steht an
  EINER Stelle** (`VERBS`, mit dem Satz, was es tut, und den Feldern, die es liest – daraus
  `VoucherUpdate.action`), **`can` ist Auskunft UND Tor**, die Leiste der Karte ist
  `situation` (nie leer ausser Erledigt/Storniert – Wächter «keine Sackgasse»; ihr Knopf ist das
  erste Verb der Lage, das `can` führt, `voucher_actions.PRIMARY`). **Die Positionen sind bis
  zur Zusage gerechnet** (`voucher.lines_of`: Artikel und Menge aus den Stücken, der Preis vom Modul
  vorgegeben oder am Beleg je Artikel eingetragen – `price_of`, wo ein Preis am Artikel dazukommt –,
  der Satz aus der Anschrift); festgeschrieben mit Zusage oder Storno (`settle_lines`) – niemand
  führt nach, das Lesen schreibt nie. **Die Stücke
  passieren das Modul von selbst** – mit der Zusage, bei Vorauszahlung mit dem Geld
  (`process.carry_on` – die eine Stelle, die auch die Stichprobe fragt). **Preise** gibt das Modul
  bei einer Einnahme je Artikel vor, wenn gewünscht (`Beleg.PRICES`, netto, Hauswährung; am
  Beleg fest, `voucher_head.preset_prices`; den Steuersatz entscheidet die Anschrift) – die Liste
  sind genau die Artikel, die ankommen (Auftrag: seine Zeilen; Artikel-Vorlage: «Dieser Artikel»
  = `Beleg.THIS`, die Kopie im Auftrag setzt die Nummer ein), je Zeile nur der Preis.
  **Eigentum** «geht an die Partei · geht an uns» ist eine
  **Pflichtwahl ohne Vorbelegung** (`ownership_problem`: ohne Wahl kein Anbieten, keine
  Zusage), eingefroren mit der Zusage; am Ziel macht sie aus dem Stück Verkauft oder
  Freigegeben. **Unsere MWST-Nummer verlangt nur ein Papier, das wir stellen**
  (Einnahme; bei einer Ausgabe stellt die Partei aus, `voucher_rules.gaps`). **Entfällt**: im
  Entwurf, nichts ging hinaus und der Auftrag hat kein Stück mehr (`voucher.lapsed`) – kein Knopf,
  keine Aufgabe, nichts zu stornieren. **Der Beleg IST die Rechnung – eine je Modul**; ein
  **Wort für den Storno** («Stornieren»), nach der Rechnung entsteht die Gutschrift über die
  ganze Rechnung von selbst; «Rechnung zurücknehmen» gibt es nicht. Passen die Stücke nicht
  mehr (`units_problem`), bleibt nur «Stornieren». Geld-Zeilen: Zahlung · Ausbuchung (mit
  Grund) · Überzahlung behalten – die beiden letzten aus **einem Verb «Rest ausgleichen»**
  (`settle`): das Vorzeichen des Rests entscheidet (`vo.settle_kind`; zu wenig bezahlt →
  Entgeltsminderung MWSTG Art. 41, Grund Pflicht; zu viel → Entgelt Art. 24, nur wo es uns
  zufliesst); «falsch erfasst?» bucht eine Zeile gegen, **eine Referenz gehört zu
  genau einer Zahlung** (Unique-Index). Gültigkeit der Offerte in Tagen, **angenommen wird nur
  die aktuelle Fassung** (`offered_hash`). **Die Anschrift entscheidet** Steuersatz (Ware:
  Lieferadresse, Dienstleistung: Sitz; Ausland fest Export bzw. Reverse Charge), Fremdwährung,
  Zoll und den Ort der Lieferbedingung. **Unsere Gesellschaft** (die stellt bzw. kauft) ist am Beleg
  **wählbar** (Verb `issuer`, nur eigene offene Gesellschaften, sonst abgewiesen am Feld; Inhaber
  16.12.2026) und **vorgewählt** (`voucher_head.default_issuer`): bei einer **Einnahme** dieselbe Regel
  wie die Website (`sites.company_for_country`: Land ≻ Region ≻ Betreiber, aus dem Land der
  Rechnungsadresse), bei einer **Ausgabe** die Gesellschaft der Person, die den Auftrag anlegte
  (`orders.creator` – der Handelnde der `insert`-Zeile im Log – → `sites.company_of_person`: ihre Firma,
  wenn sie eine unserer ist – dieselbe Angabe ist die Gesellschaft ihrer Anstellung –, sonst der Betreiber). Eine Lesestelle `voucher_head.issuer_company`
  (Wahl ≻ Vorwahl); die Wahl gilt bis zur Zusage, mit ihr eingefroren (`issuer_company_id`); die
  eigene Gesellschaft ist nie Gegenpartei.
  Lieferantenrechnung mit Nummer, Datum, MWST-Nr. und dem **Dokument** (Feld
  `voucher.original`, die Werte liest die KI vor – auch bei einem gewählten, schon vorhandenen
  Dokument, `reading.values_for`; ein anderes Dokument bringt seine Werte mit); **weicht sie von der Zusage ab, verlangt
  die Erfassung den Grund in derselben Anfrage** (`note`, `voucher_billing.deviation_problem`,
  Abweisung am Feld), er bleibt als Nachweis (`deviation_note`) – kein Zwischenzustand; ihr Steuersatz folgt dem Land des Lieferanten (`voucher.purchase_vat_choices`: aus dem
  Ausland nur «Ohne MWST», im Inland die Sätze oder «Ohne MWST» – nie für unser Papier).
  **Abgeben ohne Preis** (Garantie, Ersatz, Muster; T3 Nr. 34): eine Einnahme über null ist eine
  Rechnung wie jede andere («Rechnung stellen», `voucher_billing.bill`), erledigt wie jede mit Saldo
  0 (`is_done`, bei Export mit Ausfuhrnachweis) – **im Inland entsteht kein Papier und keine
  weitere Nummer**, ins Ausland das gewöhnliche Rechnungspapier, das «Proforma-Rechnung» heisst
  (`vo.is_proforma`: Rechnungsbetrag 0, unten «Wert für Zollzwecke», keine Zahlungsfrist, kein
  Einzahlungsschein, eigene Mail). **Wert für den Zoll** (`voucher_lines.customs_value`, je Stück)
  verlangt nur eine Warenzeile über null ins Ausland (`needs_customs`) – ohne ihn keine Anfrage und
  kein Papier; auf jedem Papier steht er unter der Zeile. Eine Zeile über 0.00 steht trotzdem auf
  dem Papier, bei Export mit Zolltarif, Ursprung und Gewicht. Proforma für eine Ausgabe (Ware zum
  Lieferanten ins Ausland) ist nicht gebaut. **Ausfuhrnachweis** = Nummer der Veranlagungsverfügung + ihr Dokument (Feld
  `voucher.export`) – beide über `components/erp/document-field.tsx`. Teilbetrag je Position. Mahnung 3 Stufen à 10 Tage, von Hand. **Jedes Papier**
  (Offerte, AB, Rechnung bzw. Proforma-Rechnung, Quittung, Stornierung, Gutschrift, Mahnung) entsteht aus **einer
  A4-Vorlage** (`services/a4.py`), nennt je Position die **Seriennummer** (Instanznummer,
  `voucher.serials_of`), ist ein **Dokument** (Feld `voucher.doc`, nie löschbar; Art, Nummer,
  Stufe in seinen Angaben, die Partei in `facts.party`; **ausgestellt ist es mit der Freigabe** – mit Mail trägt diese ihren Link (`mail_links`, Senden U20), «Nur ablegen» hat keinen; «Senden» teilt nur – keine Mahnstufe, keine Partei), trägt die
  AGB der stellenden Gesellschaft auf eigenen A4-Seiten. **Vorschau → Freigeben**: was ein Papier
  hinausgibt (`voucher_actions.PAPER_VERBS`, abgeleitet aus `Verb.paper`: anbieten, Rechnung,
  Storno, Mahnung, `release` – die Zusage gibt keines aus), zeigt die Karte vorher (`voucher_docs.preview`,
  zurückgerollter Lauf); **AB und Quittung stehen an** (`voucher.papers_due`, «zu tun») und
  gehen immer mit «Prüfen und freigeben» durch einen Menschen (Verb `release`), nie von selbst.
  **Ein Papier geht aus der Eingabe an der Person hinaus** (Senden U20): die Vorschau rechnet
  Papier **und seine Mail** (`voucher_docs.letter`: Postfach, Partei, Betreff, Text); die Karte legt sie
  als Entwurf an die Person (`lib/mail-draft`) und springt dorthin; dort ist das Papier unter
  «Dokumente», **«Freigeben und senden»** führt die Handlung in derselben Anfrage aus
  (`MessageIn.voucher` → `sending.voucher_papers`, die Papiere in diese Mail; Papiere an eine weitere
  Partei bekommen ihre gewöhnliche Mail, `voucher_docs.mail_paper`), daneben **«Nur ablegen»**.
  **Ein Weg**: die Tür des Belegs (`…/voucher`, auch für KI und API) legt ein Papier nur ab, ohne
  Mail und Link (`voucher_docs.issue`) – hinaus geht es allein in einer Mail aus der Eingabe. Keine
  Einstellung am Modul; eine Ausgabe sendet nie.
  Es geht
  per Mail hinaus – **ein Link je Mail** (`services/mail_link`, `/dokument?t=…`), die Seite zeigt die
  Dokumente der Mail (ihre «Betrifft»-Parteien, eins oder mehrere) – **dieselbe Seite wie jedes
  Dokument**; zustimmen (annehmen, unterschreiben – **eine Knopfreihe**, «Als <Name> …» · «Ablehnen»)
  nur, wen das Dokument nennt: **wer auf der Seite handelt** (`mail_link.acting`), ist angemeldet die
  Person selbst, sonst die eine Person im «An» ohne Cc/Bcc, solange nichts vertraulich ist; bezahlen
  kann jeder, dem der Link das Dokument öffnet. **Unsere Rechnung trägt den Tag, an dem sie gestellt wird** (eine Lieferantenrechnung das
  Datum auf ihrem Papier). Steuer je Position (MWSTG Art. 26), gerundet je Satz auf der Summe; **eine Währung
  je Vorgang**. Drei Wege zum Geld: bar · Überweisung (Swiss QR-Rechnung) · Karte (Stripe,
  gebucht nur vom Webhook; zurück auf die Karte nur, was geschuldet ist).
- **Zahlungen-Liste** (`services/payment_list.py`, `GET /erp/payments`): eine Ableitung an
  jeder Person und an jeder eigenen Gesellschaft (je ein Abschnitt); Überfälliges zählt in
  «zu tun».

Entfernt (nur noch Vermerk): Ausliefern · Beschaffen · Verkauf · «Zahlung (alt)» – siehe
`docs/attic.md`.

## CRM

- **Die Rolle ist der Zugang**: `admin` · `employee` · `user` (`policy.ROLES`). Ins ERP darf
  genau `policy.STAFF_ROLES` (admin, employee), im Frontend **nur** über `isStaff()` · `isAdmin()`
  (`lib/record-status.ts`). **Wer was darf, steht in `domain/policy.RULES`** (Wächter
  `test_policy`: kein Rollenvergleich daneben). **Kundendaten ändert jedes Personal**, Rollen und
  Mitarbeitende nur der Admin (`person.edit` · `person.staff`; die Oberfläche fragt `may_edit`). **Lieferant ↔ Kunde ist eine Eigenschaft des Vorgangs**, nicht
  der Person. **Admin wird nur `initial_admin_email`** (beim Login), nie «wer zuerst
  kommt». Personen werden nicht deaktiviert; Personal kann eine Person anlegen
  (`POST /erp/records`; die Anlegemaske hat **dieselben Abschnitte wie der Datensatz** – Person,
  Adressen, Firma mit Geschäftskonto, Rolle –, Pflicht nur Name und E-Mail, alles andere kommt mit
  «Anlegen» in einem Aufruf, die Anschriften über `address_book.add`; das Anmeldekonto
  entsteht bei der ersten Anmeldung; eine neue Firma zeigt denselben Abschnitt «Allgemeine Angaben»
  wie ihr Datensatz, `organization-detail.CompanyIdentity`). **Eine Firma entsteht nie nebenbei**: zuerst die Firma, dann
  die Person, die auf sie zeigt (bei Vorschlägen `{"$handgriff": n}`; ein Feld, das es an einer
  Handlung nicht gibt, ist `unknown_field` und wird kein Vorschlag).
- **Der Zugang einer Person** (Abschnitt «Sicherheit» am Personendatensatz, `components/erp/person-access`
  – dasselbe Bauteil wie «Sicherheit» im Konto; `routers/access.py`): ihre Passkeys (entfernen) und
  ihre Verbindungen mit Claude (trennen), sichtbar und änderbar nur für sie selbst und den Admin
  (`policy` «person.access», `may_access`). Einen Passkey einrichten kann nur die Person auf ihrem
  Gerät (Konto).
- **Die Sprache gehört zur Person** (`user_profiles.language`: de · fr · en · it, `schemas.admin.Language`):
  eine neue Person bekommt die Sprache der Seite, von der sie uns zum ersten Mal schreibt (Formular,
  Newsletter, `people.ensure(language=…)`); das öffentliche Formular ändert eine bestehende nie. Die
  Person ändert sie im Konto (die Sprachwahl dort merkt sie sich), das Personal im ERP (Stammdaten,
  «Sprache»). Automatische Mails mit übersetztem Text folgen ihr (Bestätigung und Newsletter-Bitte in
  der Sprache der Seite bzw. der Person); Belege und Antworten von Hand sind noch deutsch.
- **Es bestellt immer eine Person**; die Firma ist höchstens Rechnungsempfänger «z. H.».
  **Eine fremde Firma ist ihre Identität** – Name, Rechtsform, UID (`sites.EXTERNAL_FIELDS`).
  Eigene Gesellschaften (`is_own`, nur Admin) tragen Anschrift, Bank, Währung, Gebiete und
  stellen Belege; genau eine ist **Betreiber** der Website (`sites.find_operator`). Die
  Firma einer Person ist eine **Zuordnung** (`user_profiles.company_object_id`).
- **Jeder darf eine Firma anlegen – der Schlüssel entscheidet**: `uid_key` (UID ohne
  Satzzeichen, Prüfziffer eCH-0097 selbst geprüft) bzw. `name_key` (Name + Rechtsform),
  beide eindeutig in der DB; `sites.resolve` erkennt oder legt an. Eine Dublette ist
  unmöglich, nicht verboten. Kunden sehen keine fremden Firmen.
- **Adressbuch** (`services/address_book.py`): die Anschriften gehören der Person, in zwei
  Konten (`private` · `business`, Letzteres nur mit Firma), dieselbe Maske in Konto und ERP;
  je Konto genau ein Standard je Art. Der Beleg wählt daraus (Verb `address`) und friert ein.
- **Kommunikation** (`domain/communication.py`, `services/communication.py`,
  `components/erp/communication.tsx`): **Alles ist eine Nachricht** (E-Mail, Anruf, intern,
  Notiz, Erinnerung) – ohne Objektnummer, ohne Status, ohne Typfeld. **Jede Nachricht hat einen
  Betreff, und das Anliegen IST der Betreff** (ohne «Re:» usw.; als Spalte `messages.topic` mit
  Index `(topic, at)`, gesetzt nur vom Modell mit dem Betreff, `Message._topic`). **Offen** = an
  uns, Zeitpunkt erreicht, keine spätere Nachricht von uns mit demselben Betreff; **überfällig
  nach 2 h** – «beantwortet» ist EINE Abfrage (`communication._ANSWERED`), die je Kandidatin nur
  ihr Anliegen liest; eine Antwort zählt erst, wenn sie draussen ist (nicht wartend, nicht
  aufgegeben – `mail.gave_up`). **Die Richtung ist eine Tatsache der Nachricht**
  (`messages.inbound`, gesetzt, wenn sie entsteht) – nicht die Rolle des Absenders: schreibt ein
  Mitarbeiter von seiner privaten Adresse an das Postfach, kam die Mail von aussen. Intern heisst
  intern (nur Mitarbeitende); was von aussen kam, bekommt die Antwort nach aussen. Die Beteiligten sind **Datensätze** (`message_parties.object_id`):
  An/Cc/Bcc immer Personen, **«Betrifft» jeder Datensatz**. **Wo eine Nachricht hingehört, steht sichtbar in der Eingabe**: ist die Person, an der geschrieben wird, nicht selbst Empfänger, steht sie unter «Betrifft» (intern über einen Kunden, Mail an den Lieferanten wegen eines Kunden) – ✕ nimmt sie weg, sobald jemand anderes die Nachricht bekommt; nie still angehängt. Verlauf einer Firma = der ihrer
  Personen. Feed-Zeichen am Symbol (`detail-frame` → `RecordIcon`).
- **Notiz** (Kanal `note`, `domain/communication.NOTE`): Wissen an einem Datensatz, keine Bitte –
  nie offen (`asks` aus, `quiet`), nie hinaus, **nie eine Antwort** (schliesst kein Anliegen). **Der Server entscheidet**: eine interne Nachricht an niemanden mit Text IST eine Notiz (`dc.NOTE`); ohne Text bleibt sie intern («Erledigt ohne Antwort» schliesst das Anliegen). **Eine Heimat**; «Notiz gehört woandershin»
  gibt es noch nicht (entfernt bis zur Handlung, `docs/attic.md`).
- **Der Verlauf** (`services/history.py`, `GET /erp/history/{nummer}`,
  `components/erp/history.tsx`): **ein Verlauf für jeden Datensatz** – Person, Firma, Auftrag,
  Artikel, Instanz, Dokument –, gemischt nach Zeit und **in Seiten** (30, Cursor `before` =
  Zeit · Art · Nummer; nie alles): Nachrichten (`communication.page`, Rundschreiben einmal),
  Dokumente an ihm (`access.visible`) und Änderungen aus dem Log an seiner Nummer – **je Handlung
  (`request_id`) ein Block**, technisch `feld: alt → neu`, Ereignisse mit Name und einfachen
  Angaben; übersetzt nur die Tabellennamen (`domain/log.TABLE_WORDS`). Nicht gezeigt: die
  Log-Zeilen von Nachrichten und die Nummernvergabe (`history.HIDDEN`, EINE Liste); die
  Zeiterfassung einer Person nur ihr selbst und dem Admin. An Person und Firma ist er die Liste
  der Kommunikation (mit Eingabe an der Person); andere Datensätze haben keine Eingabe.
- **Gmail-Postfach je eigener Gesellschaft** (`services/mailbox.py`, Kanal `c<Objektnummer>`,
  verbindet nur ein Admin; persönliche Postfächer gibt es nicht). Die Kontakt-E-Mail der
  Gesellschaft **ist** das Postfach (gesetzt durch Verbinden, geleert durch Trennen). Abgleich
  über **Push**: Gmail meldet jede neue Mail über Pub/Sub (`POST /api/v1/mail/push`, angemeldet
  wie der Takt), das Postfach wird sofort abgeholt (`mailbox.push`); die Anmeldung bei Gmail
  (`mailbox.watch`, 7 Tage) erneuert der Takt (`mailboxes.watch_until`; einmal
  `infra/setup-gmail-push.sh`). Der Takt holt alle 5 Minuten als Netz ab und sendet Fälliges
  (Rundschreiben, Newsletter); **der Browser gleicht nichts ab** – das offene ERP fragt nur, ob
  etwas Neues da ist (`GET /erp/messages/latest`, jede Minute). Ein unbekannter
  Absender wird Person (`people.ensure`), Massenpost nicht; eine eigene Adresse ist nie eine
  Person; eine Mail, die sich nicht verarbeiten lässt, wird übersprungen (Log). Senden: jede
  Mail genau einmal (einzeln gesperrt, sofort festgeschrieben), nur über ein verbundenes
  Postfach; **die Kennung vergibt Gmail** (eine eigene `Message-ID` ersetzt es beim Senden, gemessen
  14.12.2026): nach dem Senden hält das ERP **Gmails Nummer sofort fest** (`mail.sent`, eigene Sitzung –
  der Abgleich holt eine eigene Mail nie herein, auch eine an eine blosse Adresse wie Newsletter-Bitte
  oder Anmeldelink, die so nie eine Person anlegt) und speichert **Gmails `Message-ID`** an der Nachricht
  (`rfc_id`, sie trägt den Faden `In-Reply-To`/`References`); nach drei Abweisungen durch Gmail ist
  sie **nicht gesendet** (`communication._FAILED`, an der Mail mit «Neu senden»,
  `POST /erp/messages/{id}/resend`; die Versuche zählen danach von vorn) und der Grund steht als
  interne Nachricht im Verlauf. **Ein Rückläufer** (Unzustellbar-Meldung, die die Kennung einer Mail im ERP nennt,
  `mail_parse.bounce`) wird keine Nachricht: er steht an der Mail, die nicht ankam (`mail.bounced`,
  «nicht zugestellt» mit Adresse und Grund, `communication.undelivered`), sie beantwortet nichts,
  und eine interne Nachricht sagt es (`mailbox._bounced`). **Was die Gesellschaft schreibt, schreibt die
  Gesellschaft**: automatische Mails (Bestätigung, Newsletter-Bitte, Beleg ohne Mensch) und was direkt
  in Gmail hinausging, haben die Gesellschaft als Absenderin, nicht den Admin des Postfachs. Ist
  das Postfach einer Mail getrennt, wählt die Antwort ihres von Hand – nie still ein anderes.
  **Nie verloren**: dasselbe Postfach neu verbunden macht weiter, wo es aufhörte; ist Gmails Stand zu
  alt, kommen alle Mails seit dem letzten Abgleich (seitenweise). Erledigt im ERP =
  gelesen in Gmail. **Ein Anhang** bleibt in Gmail, bis ihn jemand öffnet – dann geht er in den
  Entwurf eines Dokuments (`mailbox.attachment`); ebenso die Fotos des Kontaktformulars. Mit der
  Freigabe merkt sich das Ereignis `document.origin`, aus welcher Mail und welchem Anhang die Datei
  kam (`communication.note_origin`): an der Mail steht dann **das Dokument statt des Anhangs**
  (Nummer, «Art · Name», ein Klick öffnet es – `communication.filed`).
- **Eine Stelle für jede Mail des Hauses** (`services/outbox.py`): `deliver` (anlegen, bauen, zum
  Versand geben – Beleg, Dokument, Eingangsbestätigung, Newsletter-Bitte), `build` (auch die
  Antwort aus dem Verlauf), `firm`, `signer`. **Gebaut beim Anlegen, nie beim Versand.**
- **Eine Mail-Vorlage – wie ein Brief** (`services/mail_layout.py`, `compose`; Inhaber 28.11.2026,
  **Richtung E «Leicht»** 07.12.2026): eine weisse Karte (8 px) mit Haarlinie auf hellem Grau, kein
  Kasten im Kasten · **Briefkopf = ein weisses Band, randlos** (EIN Bild wie unten: links INEXXIO mit
  «Kranbau · Fahrzeugbau · Service», rechts «ehemals HS Steiner»; 64 px hoch, ein Klick führt zur Website; in jedem Modus lesbar), darunter eine Haarlinie so breit wie der Text · Betreff als Überschrift · **drei Schriftgrössen** (Betreff 20 · alles andere 14 wie eine gewöhnliche Gmail-Mail · Fusszeile 12, `mail_layout.TEXT_SIZE`) · Inhalt und
  «Beste Grüsse aus <Ort der Gesellschaft>» **in derselben Schrift**, gleich darunter (ohne Strich) die **Unterschrift**
  (das Zeichen in der Schräge, Name des Menschen im Namen der Gesellschaft – ohne Funktion –, darunter die E-Mail des
  Postfachs und das Telefon der Gesellschaft; eine automatische Mail unterschreibt die Gesellschaft)
  · **ein Knopf** («Offerte ansehen», «Anmelden» …), ohne Adresse darunter · **keine Tabelle in der Mail**
  (Inhaber 10.12.2026): was zählt, steht im Satz – Gültigkeit der Offerte, Termin der AB, Betrag und
  Fälligkeit der Rechnung, Betrag von Quittung und Gutschrift, bei der Mahnung der offene Betrag –,
  Daten ausgeschrieben («9. Januar 2027», `core/clock.written`), der Rest auf dem Papier hinter dem Knopf;
  Sätze nahbar, wie man schreibt (`domain/voucher.PAPERS` · `REMINDER_LEADS`, Schlusssatz `vo.UNCLEAR`)
  · unten **ein Bild randlos** (150 px) als einzige Werbefläche (heute die Nachfolge HS Steiner → INEXXIO;
  **Stichwort und Titel stehen im Bild**, je Sprache – Gmail kehrt im dunklen Modus Schriftfarben um,
  Bilder nicht; der Satz steht im `alt`) · unter der Karte, mittig, die **Fusszeile** (Gesellschaft,
  Anschrift, E-Mail, Website, grau; beim Newsletter der Abmeldelink). Outlook am PC bekommt feste 600 px und kein verstecktes Bild
  (`<!--[if mso]>`). Gruss und Bild stehen EINMAL in
  `website/src/config/inquiry.mjs` (`letter`, in jeder Sprache), die Bilder erzeugt
  `website/scripts/make-assets.mjs --mail` nach
  `frontend/public/mail/`; Links öffnen ein neues Fenster, Radien wie v4. Was
  im Verlauf steht, ist Wort für Wort, was hinausging (`messages.html`). Antworten nennen den
  ganzen Faden (`References`); Zitate trennt das Abholen vom Text – **wo das Mailprogramm sie
  markiert** (HTML-Teil: Gmail `gmail_quote`, Outlook `divRplyFwdMsg`, Apple `blockquote
  type=cite` …, `mail_parse.QUOTE_CLASSES` · `QUOTE_STOPS`), sonst an ihren Mustern im Text
  (`mail_parse._QUOTE`) – und **behält sie**: das Zitat steht in `messages.quote` (Migration 193,
  `mail_parse.text_and_quote`), an der Mail zugeklappt hinter «···» (mit der Signatur), und die KI liest
  es mit (Vorschläge aus Mails, Verlauf) – bei einer Weiterleitung steht dort die eigentliche Sache;
  eine Grussformel-Erkennung (`domain/communication.is_greeting`). **Ein Unterzeichner**
  für jede Mail (`mail_layout.as_signer`: der Name). **Die Eingangsbestätigung** grüsst
  mit dem Namen aus dem Formular, aber nur, wenn er wie ein Name aussieht (`inquiry.salutation_name`:
  Buchstaben, Bindestrich, Apostroph, höchstens 4 Wörter und 40 Zeichen) – sonst «Guten Tag». **Das Bild der Unterschrift**
  ist **EIN Bild für jede Mail** (`mail_layout.SIGNET`, Inhaber 10.12.2026): das Zeichen von INEXXIO
  weiss auf Rot in der Schräge, ohne Schatten, Ecken 3 px, durchsichtiger Grund, 50 px – so hoch wie
  der Text daneben (Oberkante erste Zeile bis Grundlinie der dritten), mittig –
  kein Profilbild, keine Initialen, nichts zu rechnen; die Form steckt im Bild, also überall gleich
  (erzeugt von `make-assets.mjs --mail`). Ältere Mails fragen `/api/v1/mail/portrait/…` und werden
  auf dieses Bild umgeleitet.
- **Drei Versandarten einer E-Mail** (`domain/communication.DELIVERIES`): **Mail** (An/Cc
  sehen einander, Bcc bleibt Bcc) · **Rundschreiben** (Information an mehrere: je Person
  eine eigene Nachricht mit Anrede, im «An» nur sie) · **Newsletter** (ebenso, aber nur an
  Angemeldete, mit Abmeldelink im Fuss und `List-Unsubscribe`-Kopf). Rundschreiben und
  Newsletter sind **je Empfänger eine Nachricht** (`messages.group_id` → die erste,
  `messages.newsletter`) – im Verlauf steht, was hinausging; der Verlauf zeigt die Gruppe
  einmal («an 23»). Hinaus gehen sie im Takt (`mailbox.send_due`, 20 je Lauf, alle 5 Minuten);
  ein Newsletter prüft die Einwilligung beim Senden noch einmal. Die Empfänger wählt heute
  der Mensch von Hand (`MessageIn.to` = Liste von Personen, kein Filter); eine Auswahl per
  KI setzt später genau dort an. **Die Leiste hat drei Arten** (Mail · Anruf · Intern); stehen
  zwei oder mehr im «An» einer neuen Mail, fragt dieselbe Eingabe in der Zeile **«Versand»**:
  «Alle sehen einander» · «Jede Person einzeln» (Rundschreiben), dazu «Als Newsletter» –
  keine eigene Maske; Anrede und Newsletter-Fuss fest sichtbar. **Nur ein Modus**: eine Mail
  geht hinaus oder wartet auf ihr Postfach («nur erfassen» gibt es nicht; ohne verbundenes
  Postfach bietet die Eingabe keine E-Mail an). **Gruss und Unterschrift stehen im Entwurf**
  (Senden U20, Entscheid 12): der Gruss des Postfachs vorbelegt und änderbar (`MessageIn.closing`,
  leer = keiner; `mail_layout.greeting_of`), darunter grau die Unterschrift aus den Stammdaten
  (`ChannelOut.closing` · `signature`); **«Vorschau»** zeigt die Mail selbst
  (`POST /erp/messages/preview`: dieselbe Anlage, zurückgerollt), ein Papier darunter. In der Zeile
  «Dokumente» bietet die Auswahl ein vertrauliches nur an, wenn jeder Empfänger im Schloss steht;
  «Neues ablegen» öffnet den Entwurf eines Dokuments an der Person.
- **Newsletter «Post von INEXXIO»** (`domain/newsletter.py`, `services/newsletter.py`,
  `routers/newsletter.py`): **Einwilligung ist ein Nachweis** (`newsletter_consents`,
  append-only, Quelle + Wortlaut + Zeitpunkt); angemeldet = jüngste Zeile, **zwei
  Zustände**. Double Opt-in über eine Mail mit einem Knopf, immer an eine Person (in ihrem
  Verlauf); nur das Konto meldet direkt an (Adresse bestätigt). **Das ERP meldet niemanden an** – es schickt die Bitte, oder es meldet ab.
  Links signiert an einer Stelle (`core/signed`, Schlüssel `LINK_SECRET`, der frühere aus
  `database_url` prüft mit); Bestätigungs- und Abmeldeseite mit Knopf (gegen Link-Scanner),
  One-Click nach RFC 8058. Anmeldestellen:
  Häkchen im Anfrage-Formular (nie vorausgewählt; nur dann bittet die Eingangsbestätigung um
  den Klick – ohne Häkchen keine Einladung, Rechtsprüfung November 2026; das Formular geht
  durch die Spam-Prüfung), Konto, Bitte aus dem ERP. **Eine Anmeldeseite auf der Website gibt
  es nicht** (16.12.2026: Bots trugen fremde Adressen ein, jede bekam eine Mail, `docs/attic.md`);
  `/newsletter` leitet auf die Startseite, Links in Bitten an eine blosse Adresse sagen «abgelaufen».
  Die Website trägt nur noch die Ziele der Links (`/newsletter/bestaetigt` · `/abgemeldet`).
  Wörter: `website/src/config/newsletter.mjs`.
- **Kontaktformular der Website** → offene Nachricht im ERP (`services/inquiry`), siehe
  «Website».

## Der Takt

Cloud Scheduler ruft alle 5 Minuten, Tag und Nacht, `POST /api/v1/internal/tick` – was nicht
von einem offenen Browser abhängen darf. **Die Aufgaben stehen an einer Stelle**
(`services/tick.TASKS`): Siegel des Logs · Website-Statistik aufräumen (`site`: Schlüssel des Vortags weg) · Wiederholungen anlegen (`loop`) · Mails holen und senden · Aufnahmen
(`voice`) · die KI (Gespräche nachholen, auf die sie nicht antwortete, Vorschläge aus Mails,
jede Seite gescannter PDF abschreiben (`services/pages`), Bedeutungs-Zahlen für «im Wissen suchen»; alles unter 50 s, `ai.until`). Je Aufgabe eigene Sitzung
(das System, `job`), Advisory-Lock (läuft sie anderswo: übersprungen), Zeitgrenze, ein
Fehlschlag hält die übrigen nicht auf (Antwort 500 → Alarm); **ein kaputter Eintrag auch nicht**:
jede Schleife über Einträge läuft durch `tick.each` (je Eintrag gespeichert, eine Ausnahme wird
gemeldet und gezählt – `mail.follow_failed` · `talk.failed` · `tick.item_failed` –, nach drei
Versuchen gibt der Eintrag auf, statt jeden Lauf vorne zu stehen). Getanes steht im Log
(`tick.<name>`), Leerlauf nicht. Anmeldung: Google-Token (OIDC) des Dienstkontos `inexxio-tick@`, geprüft
in `core/oidc` (`TICK_AUDIENCE`, `TICK_SERVICE_ACCOUNT`; ohne sie 503). Eingerichtet im Deploy
(Job «Takt»), einmal je Projekt `infra/setup-takt.sh` (Dienstkonto, Rechte, Alarm per Mail).

## Der Assistent (Bauplan-Phase 5 – nicht der Phasenplan unten –, Projektakte `docs/konzept/lernende-firma.md`, Bauplan `docs/konzept/phase5-bauplan.md`)

- **Zwei Dinge: Gespräch und Vorschlag.** Im «+» sagt die Person, was ist (Text, Sprache, Foto,
  Datei, Stecknadel); die KI redet mit und bereitet **Vorschläge** vor (im Code: Handgriff) – alles,
  was das ERP kann. **Die KI führt nie aus.** Im Gespräch hat ein Vorschlag nur **Öffnen** (zum
  Entwurf, überall, wo es «Neu anlegen» gibt, sonst zum Datensatz – dort scrollt die Karte in «Auf
  einen Blick» ins Bild und leuchtet kurz) und **✕**; der Entwurf bekommt
  den **ganzen** Wertesatz (Auftrag: alle Zeilen, Schritte mit Einstellungen, Wiederholung; Artikel:
  Felder, Schritte, Vorgänger – `lib/proposal-draft`), was er nicht darstellen kann, nennt er oben; entschieden wird
  **am Datensatz** in «Auf einen Blick»: was sich ändert (`feld: alt → neu`, wie es jetzt ist,
  `handgriff.changes_of`) und **Übernehmen** – je Vorschlag einzeln, kein «Alles übernehmen».
  **Wissen** ist das Ergebnis: Notizen und Dokumente am richtigen Datensatz.
- **Ein Vorschlag ist die echte Route** (`services/handgriff.py`): Methode, Pfad, Werte; übernommen
  im selben Prozess über ASGI, **mit den Rechten der Person** (`core/auth.ACTING`) und denselben
  Prüfungen – kein zweiter Weg. Welche Handlungen es gibt, **folgt aus den Routen**
  (`handgriff.operations`: schreibt, verlangt Personal – auch eine ERP-Route, die jede angemeldete
  Person nimmt, wie die Zahlung –, nimmt JSON; mit Datei → nur von Hand; nichts aus
  `routers/assistant`; ein Vorschlag, der auf andere wartet, probt mit der ganzen Kette davor;
  was die KI weiss und ein Feld hat, gehört gleich hinein, mit Quelle in der Zeile – so sagt es
  «vorbereiten» selbst, für «+», Mails und Claude) – **keine Liste, keine Regel, nur Rechte**. Die KI bekommt sie als
  **Katalog** (`ai_tools.catalog`, aus den Routen erzeugt, nie gepflegt) im zwischengespeicherten
  Auftrag, die Felder einer Handlung schlägt sie nach (`handlung`) – **jedes Feld sagt dort selbst,
  was es braucht** (siehe Leitbild «Das Feld erklärt sich»), keine Regel nur für die KI. **Lesen** ebenso: `abrufen` ruft
  jede lesende Route des Personals (auch die, die jede angemeldete Person sieht, z. B. der Auftrag) (`handgriff.reads` · `look`), als die Person, für die sie arbeitet,
  hinter einem Sicherungspunkt, verworfen; den offenen Datensatz bekommt sie gleich mit der Nachricht.
- **Vorbereiten = Probelauf** in eigener Sitzung, dann verworfen (Regel 1: nach aussen erst nach
  dem Speichern, `core/outside`); was nicht geht, wird keine Karte, die KI erfährt den Satz der
  Route. **Fehlen nur Werte** (400/422, `handgriff.incomplete`), wird es trotzdem ein Vorschlag –
  ergänzt wird im Entwurf; «Übernehmen» sagt sonst den Satz der Route. Was die Person nicht darf,
  wird nie eine Karte. **Übernehmen genau einmal** (`handgriff.done`, eindeutiger Index
  `ix_log_handgriff_done`), ganz oder gar nicht. **Aufeinander aufbauen:** `{"$handgriff": n}` in
  den Werten (im Pfad `{$handgriff:n}`), der Vorschlag wartet, das ERP setzt die Nummer ein; ein
  Vorschlag mit Platzhalter im Pfad steht an dem Datensatz, den der andere anlegt, sobald es ihn gibt
  (`handgriff.PLACE_SQL`). **Was auf einen weggelegten wartet, geht mit** (`handgriff.waiting_on`) –
  nie bleibt ein Platzhalter still leer; ein Vorgänger ohne Nummer heisst «wartet … weggelegt». **Was im Entwurf entsteht** (mit Datei, oder `x-draft` an der Route wie
  Verfassen – sie speichert nichts) hat kein «Übernehmen» (409 `in_draft`), nur «Entwurf öffnen»;
  ein fertiges Papier (Vertrag) bringt Claude als `POST …/documents/compose` mit `current`.
- **Alles sind Ereignisse im Log**, keine Tabelle: `talk` (eine Nachricht, `by` person · ai; die
  erste IST das Gespräch), `handgriff`, `handgriff.done`, `handgriff.dropped`, `talk.failed`,
  `talk.stop`, `pin`. **Offen ist abgeleitet.** Ein Gespräch ist **privat** (wer es führt, und der Admin), offen,
  solange ein Handgriff offen ist oder die KI nicht geantwortet hat; abgeschlossen wird es nicht
  mehr gezeigt. Was die KI selbst weglegt (einen Handgriff ersetzt), steht nicht im Gespräch –
  die Person sieht nur das Ergebnis. Diese Ereignisse stehen nicht im Verlauf (`domain/log.EVENTS_HIDDEN`, EINE Liste).
- **Das «+»** (`components/erp/capture/capture-sheet.tsx`): Eingabe wie bei Claude – **das Feld
  bleibt immer stehen** (Stecknadel und Anhänge als Chips darin; Dateien auch mit Ctrl+V oder
  hineinziehen); **vor dem Senden gibt es nichts am Server**, was im Feld steht, ist der Entwurf
  (`lib/draft`, nur im Browser, bleibt beim Schliessen). Darüber das Gespräch (Blasen, die Antwort
  der KI als Markdown – sie formatiert, wie sie will; Vorschlag-Karten `handgriff-card.tsx` – **offene stehen gesammelt zuunterst**, übernommene und
  weggelegte dort, wo sie geschahen), «←»
  zurück zur Übersicht: «Offene Gespräche» und «Neu anlegen». **Die Antwort kommt live**
  (`talk.stream`, NDJSON): die Nachricht steht sofort, darunter jeder Schritt der KI («liest …»,
  «bereitet vor: …»), dann ihr Text Wort für Wort (`{text}`); solange ist ➤ der Stopp (`talk.stop`). Das Gespräch läuft
  **direkt am Dienst** (`BACKEND_URL`, `GET …/assistant/door`) – nicht durch das Hosting mit seinen
  60 s; begrenzt durch Schritte, Deckel und «Stopp», die Uhr (240 s, Cloud Run 300 s) ist nur das
  Netz. Die KI liest auch die früheren Gespräche der Person (`gespraeche`, nur die eigenen).
  Die KI arbeitet in eigenem Faden und eigener Sitzung; reisst die Leitung, arbeitet sie zu
  Ende. Eine Sperre je Gespräch: Stream und Takt antworten nie beide. 📷 ist der Dokumentscanner
  (derselbe wie «Dokument scannen»; mehrere Seiten werden EIN PDF, `documents.one_file`), 📄 eine
  Datei – beide legen sie in den Korb und hängen sie an die Nachricht; die KI liest sie und bereitet
  das Dokument vor: die Felder der Route mit Datei (die Form) sagen, dass der Vorschlag den Schlüssel
  der Datei in `file` trägt, dazu Art, Name und `refs` (auch `{"$handgriff": n}` – Visitenkarte:
  Firma → Person → Dokument an ihr). «Öffnen» öffnet den Dokument-Entwurf mit Datei, Art, Name und
  den Referenzen; mit der Freigabe ist der Vorschlag erledigt (`…/done`). **Wartet** ein Vorschlag
  mit Entwurf auf einen anderen, ist «Öffnen» gesperrt, und «erledigt» weist ab (`handgriff.settle`
  wie «Übernehmen»). **Eine Notiz** aus dem Gespräch öffnet in der Eingabe ihres Datensatzes
  (Intern, an niemanden; `lib/note-draft`) – dort ändern, «Speichern» erledigt den Vorschlag. Die Zahl am «+» = meine offenen Gespräche und
  Aufnahmen, die nicht abgeschrieben werden konnten (`lib/assistant.useUnfinished`) – im Rot der Aufgaben.
  **Ein Vorschlag hat genau einen Ort, den Datensatz, den er betrifft** – dort wird entschieden; ein offener
  eigener Vorschlag (aus dem «+» oder aus Claude) ist eine Aufgabe nur für die Person (`tasks._proposals`).
- **Die Stecknadel = Rückmeldung zur Software** (`lib/pin-point.ts`): auf eine Stelle zeigen →
  «Stelle: ERP · Seite · Datensatz · Herkunft (`data-where-*`) · Element» vor dem Text («ERP» auf
  `/erp`, sonst «Website»); der Hinweis ist die **Betreiber-Gesellschaft** (`is_operator`) – dort
  hängt die Rückmeldung als Notiz. Was früher an den Artikeln «ERP» und «Website» hing, bleibt dort.
- **Das «+» auf der Website** (`website/src/scripts/capture.ts`): nur für angemeldetes Personal;
  öffnet `/erp/erfassen` (dasselbe «+») in einem Rahmen – das Gespräch läuft dort, die Stecknadel
  zeigt auf die Website, «Neu anlegen» und «Öffnen» springen ins ERP (`?neu=…&handgriff=…`, `?open=…`).
- **Claude über MCP** (`services/mcp.py`, `routers/mcp.py`, Projektakte `docs/konzept/mcp.md`):
  der eigene Claude der Person (Claude.ai, Desktop, Code) verbindet sich mit `/api/v1/mcp` und
  arbeitet **als die Person** – mit denselben Werkzeugen wie das «+» (`ai_tools.tools_for` ·
  `erp_tools`, dazu `gespraeche` = ihre früheren Gespräche im «+», `talk.past`), aber mit ihren Rechten. Der Server
  sagt selbst, wo er läuft (`mcp.title`: «INEXXIO ERP» bzw. «… – Testumgebung», aus `APP_ENV`), auch auf
  der Seite «Claude verbinden» (gestaltet wie die Anmeldung). Er liest und bereitet vor; ein Vorschlag aus Claude ist
  privat (`payload.mcp`) und steht **nur am Datensatz**: in «Auf einen Blick», dort übernommen – nie
  über MCP –, und als Aufgabe nur für die Person (`tasks._proposals`); im «+» steht er nicht (Claude
  legt eigene weg oder ersetzt sie mit «weglegen»); das Gespräch selbst führt die Person in Claude. Anmelden ist OAuth 2.1 über die bestehende Anmeldung, **ohne Tabelle**:
  Client-Kennung, Code und Zugang sind signiert (`core/signed`), der Code (PKCE S256) gilt genau
  einmal (`mcp.grant`, eindeutiger Index), getrennt ist getrennt (`mcp.revoked`); nur Personal.
  **Offen** ist eine Verbindung, solange sie nicht getrennt und zuletzt (Erlauben oder jüngste
  Erneuerung) vor höchstens 30 Tagen benutzt ist (`mcp._OPEN`, dieselbe Abfrage für Liste und jede
  Anfrage) – trennt jemand in Claude selbst, fällt sie so von selbst weg. Gesehen und getrennt im
  Konto (Sicherheit) und am ERP-Datensatz (Abschnitt «Sicherheit», selbst · Admin). Erlauben auf `/erp/verbinden`; das Hosting leitet
  `/.well-known/oauth-*` an den Dienst. Protokoll: JSON-RPC über einen `POST`, ohne SDK. **Jedes Werkzeug sagt, ob es nur liest**
  (MCP `annotations`, `ai.Tool.reads`, `mcp._schema`): alle lesen ausser «vorbereiten», «weglegen» und «datei_ablegen»; keines ändert etwas
  unwiderruflich – so gruppiert der Client sie und fragt bei «liest nur» nicht bei jedem Aufruf nach.
  **Eine Datei hinein** (`datei_ablegen`, nur über MCP): nie als Text im Aufruf, sondern ein **Link zum
  Hochladen** – signiert, für die Person und ihre offene Verbindung, 15 Minuten, genau einmal (`mcp.upload`,
  eindeutiger Index); der Client lädt mit einem Befehl hoch (`PUT /api/v1/mcp/upload/{link}`, ≤ 30 MB), die
  Datei liegt im Korb wie aus dem «+», mit ihrem Schlüssel bereitet Claude das Dokument vor. Claude.ai im
  Browser braucht dafür die Domain in der erlaubten Netzwerkliste seiner Code-Ausführung.
- **Vorschläge aus Mails** (`services/follow.py`): jede neue Mail von aussen (offen, keine
  Massenpost) liest die KI im Takt – **auch die erste eines neuen Absenders**, dann mit dem Satz,
  dass die Person eben aus der Mail entstand (Telefon, Funktion, Firma aus der Signatur), und bereitet Vorschläge am Datensatz vor – **gelesen wird nur Offenes** (den Vorschlag sieht
  jedes Personal), der Probelauf läuft als die Person, die das Postfach verbunden hat; sie stehen in «Auf einen Blick» und zählen dort in «zu tun» – wer ihn
  öffnet, entscheidet. Ein Fehlschlag zählt (`mail.follow_failed`), nach dem dritten gilt die Mail
  als geprüft.
- **Auf einen Blick** (`services/pins.py`, `components/erp/pinned.tsx`) unten im Verlauf: offene
  Vorschläge (aus Mails für jedes Personal, aus Gesprächen nur die eigenen), dann **das Wissen, das
  jetzt zählt** (höchstens drei Aussagen mit Datum und Quelle) – **nur auf Bedarf**: erst der Knopf
  «Anzeigen» fragt die KI (`pins.refresh`), und auch dann nur, wenn sich am Datensatz etwas geändert
  hat (die Marke ist die jüngste Log-Id an ihm, `pins._mark`; Ereignisse des Assistenten und das
  Lesen zählen nicht) – sonst kommt der letzte Stand. Der Takt rechnet nichts vorab; Öffnen allein kostet nichts. Am Deckel bleibt der letzte Stand.
- **Im Wissen suchen** (`services/memory.py`, Migration 174): Notizen, Dokumente und entschiedene
  Handgriffe (aus Gesprächen nur ausgeführte) bekommen Bedeutungs-Zahlen (Vertex AI, `ai_memory`,
  pgvector; der Takt holt nach). Werkzeug `wissen` der KI; gefunden wird nur, was jedes Personal
  sehen darf. Ohne Vertex keine Suche nach Bedeutung, sonst nichts.
- **Die KI liest genau als die Person, für die sie arbeitet – EINE Regel** (Inhaber 06.12.2026,
  07.12.2026: wer die Antwort sieht, dessen Sicht gilt; sehen sie alle, nur Offenes): ihre
  Werkzeuge bekommen diese Person ausdrücklich (`ai_tools.tools_for(db, person)` ·
  `erp_tools(db, person, home=…, source=…)` – Lesen, Abrufen, Probelauf, Weglegen aus EINER Stelle),
  mit ihren Rechten und ihrem Schloss: im «+» wem das Gespräch gehört (auch wenn der Admin
  hineinschreibt), in Claude die angemeldete Person. Was jedes Personal sieht – der Vorschlag aus einer Mail
  (`erp_tools(…, sees=reader())`, Probelauf als wer das Postfach verbunden hat), das Wissen in «Auf
  einen Blick» und der Index des Wissens – liest als `ai_tools.reader` (Rolle `employee`, ohne eigene Nummer: nur Offenes); ein
  Werkzeug ohne Person ebenso, nie «alles». Wächter `test_schloss` (`…reads_exactly_as_its_person`,
  `…every_door_binds…`). **Einen Datensatz liest sie über die Route, die ihn einem
  Menschen zeigt** (`ai_tools.ROUTES` → `handgriff.look`): dieselben Felder, dieselben Rechte; ein
  Dokument dazu mit seinem gelesenen Text (nach `access`). Eine Tür: `services/ai.py` (`converse` mit Werkzeugen,
  Aufgaben `talk` · `follow` · `pin` · `read` · `compose`, je Zug ein `ai.call` mit Kosten und Dauer
  `ms`; Anleitung und Werkzeuge im Zwischenspeicher des Anbieters, `cache_control`; `ai.until` hält
  jede Anfrage über das Hosting unter 60 s). Der Auftrag steht wörtlich in `backend/app/assets/ai/auftrag.md`.
  Fällt die KI aus, bleibt das Gespräch Text; der Takt antwortet nach (`talk.catch_up`).
- **Deckel in Franken** (`AI_DAILY_CAP_CHF`, 10 je Schweizer Tag, Preise in `ai.PRICES`); ab 80 %
  eine Aufgabe für den Admin am Betreiber (`tasks._ai_cap`, Schlüssel `ai-cap:<Betreiber>`).
- **Sprache** (Bauplan-Phase 4, `docs/konzept/phase4-bauplan.md`, `services/recordings.py`,
  `components/erp/capture/recorder.tsx`): «Aufnehmen» im «+» – dezent in der Leiste der Eingabe
  (Punkt, Zeit, Pegel von rechts nach links, ■; Bildschirm bleibt an); **30 s Stille halten von
  selbst an** (`lib/recorder.silence`). Der Browser schickt **alle 30 s ein Stück**, je **5 Minuten ein Abschnitt** (eine
  eigene Datei); ein Stück wird wiederholt, solange die Seite lebt (aufgegeben nur bei einer
  Abweisung); fällt das Mikrofon aus, endet die Aufnahme sauber. Bricht sie ab, gilt sie nach
  **30 Minuten Ruhe** als gestoppt – nichts bis dahin geht verloren. **Gemini** (Vertex AI, `ai.transcribe`, `gemini-3.5-flash`, dieselbe Tür
  und derselbe Deckel) schreibt je Abschnitt ab – Hochdeutsch in Schweizer Schreibweise, auch bei
  Mundart; der Text kommt **ans Ende des Feldes** (`recording.done.text`, die Stecknadel davor;
  währenddessen «schreibt ab …» im Feld) – die Person ergänzt und **schickt ihn selbst**; erst mit
  dem Senden gilt die Aufnahme als gesendet (`TalkIn.recordings`, im `talk`-Ereignis). Eine
  Aufnahme ist kein Gespräch: sie steht nicht unter «Offene Gespräche» und zählt nicht, ausser sie
  liess sich nicht abschreiben. Was sich nicht abschreiben lässt (kein Stück 0, über 15 MB, zweimal abgelehnt,
  sechsmal gescheitert), wird **mit Vermerk** «[Abschnitt n: …]» übersprungen. **Vom Gesprochenen
  bleibt nur der Text:** die Stücke
  (`recording_chunks`, Bytes über `attachments.put_object` in einem **eigenen Bucket ohne Soft
  Delete** `RECORDINGS_BUCKET`, sonst in der Zeile – nie im Datei-Bucket; nicht im Log) gehen nach
  der Abschrift, spätestens nach einem Tag (Takt `voice`; dazu die Regel im Bucket,
  `infra/setup-sprache.sh`) – was bis dahin abgeschrieben ist, kommt ins Gespräch. Gescheiterte
  Aufnahmen stehen sieben Tage mit Grund im «+». `recordings.advance` treibt eine Aufnahme so weit, wie
  die Zeit reicht – in der Anfrage («schreibt ab …») und im Takt. Eine Aufnahme sieht nur, wer
  aufnahm (und der Admin).

## Zeiterfassung

Verbindlich: **`docs/zeiterfassung-spezifikation.md`**. Kurz:
- **Vier Dienste, eine Richtung**: `time_book` (das Buch einer Person, Vertrag am Tag, Absenzen, das Ende
  der Anstellung) → `time_ledger` (das Konto) → `time_entries` (die Schreibstelle) · `employment` (Verträge).
  Die Zeit liest vom Lohn nur `pay_slips` (welche Monate in einer Zahlungsdatei stehen); eine Vorschau
  rechnet auf einer Kopie des Buchs (`time_book.trial`), nie auf dem geteilten.
- **Ein Abschnitt im Personendatensatz** («Zeit», zwischen Verlauf und den Stammdaten, EIN Abschnitt,
  `components/erp/time/`), sichtbar nur im eigenen Datensatz und für den Admin
  (`time_book.may_see`). Der Admin kann dasselbe wie die Person, dazu Verträge und Buchungen.
- **Gespeichert wird nur Eingegebenes**: `time_contracts` (Vertrag ab Stichtag – Wochenstunden,
  Arbeitstage, Ferienwochen, Lohn – **keine Gesellschaft**: angestellt ist die Person bei ihrer Firma,
  `time_book.company_id`; das Ende ist der Austrittstag A aus der Kündigung,
  `Book.ends`), `time_entries` (Stempel, Absenz,
  Buchung, Rücknahme – eine Änderung **ersetzt** per `replaces_id`), `holidays`,
  `company_settings.time_rules`. Verträge und Einträge sind **append-only per DB-Trigger**.
  Stundenkonto, Ferien, Hinweise und Aufgaben sind Ableitungen (`time_ledger.ledger`). **Ferien sind ein
  Jahresanspruch**: am 1. Januar (bzw. Eintritt) steht der ganze Anspruch da, anteilig bei Ein- oder
  Austritt im Jahr, je Vertragsabschnitt; frei = Übertrag aus dem Vorjahr (verfällt nicht) + Anspruch ±
  Buchungen − bezogen − geplant (`time_ledger.vacation_year`), gezeigt in Tagen, die Stunden im Hover.
- **Eine Schreibstelle** `time_entries.record` (Person gesperrt mit `core/locks.person` – dieselbe Sperre für Personalangaben und Zeilen von Hand, `entry_problem` ↔
  `assert_entry`, ein neuer Eintrag – eine Pause zwei); der Wisch `time_entries.swipe` (Serverzeit,
  Idempotenz-Schlüssel; eine Richtung, die schon gilt, schreibt nichts und sagt es); die Vorschau `time_entries.preview` prüft mit derselben
  Regel, ohne zu schreiben. Alles in **ganzen Minuten**, je Tag gerundet (`tk.whole`: Soll, Arbeit,
  Gutschrift; der Ferienanspruch erst in der Summe des Jahres), Tage in Europe/Zurich.
- **«Pause eintragen» ist EINE Handlung** (`kind = pause`, `time` – `until_time`, `time_entries._pause`): von–bis
  wird «Gehen» @ von und «Kommen» @ bis, zusammen geprüft (`stamp_problem` mit `also`), ganz oder gar nicht,
  in einer Anfrage; sie liegt in einem Block «Kommen»–«Gehen», sonst ein Satz am Feld. Eine Pause ist keine
  Eintragsart (`tk.PAUSE`). **Die Mindestpause wird abgezogen** (ArG Art. 15, Pausen sind nicht bezahlt):
  ist an einem vollständigen Tag weniger gestempelt, zieht `tk.pause_deduction` die Differenz von der Arbeit
  ab – nie unter die Schwelle, die sie verlangt (5:40 → 5:30); abgeleitet im Konto (`Day.pause_deducted`,
  am Tag «Pause abgezogen»), nie gespeichert; eine fehlende Pause ist weder Hinweis noch Aufgabe.
- Sieben Absenzarten mit je EINER Wirkung (Erfüllt · Ferien · Entfällt), Regeln Schweiz und
  die Reglement-Sätze (ⓘ) in `domain/timekeeping`; geschickt mit der Ansicht (`vocab`).
- **Abgeschlossen – für alle, auch den Admin**: **Stempel und Buchungen** nach 7 Tagen
  (`domain/timekeeping.closed`); **Absenzen, Verträge und Feiertage** erst, wenn die Abrechnung, die
  den Tag rechnet, sich nicht mehr ändert – in einer Zahlungsdatei oder ein späterer Monat
  freigegeben (`pay_slips.settled` → `timekeeping.paid_until`; Zeit von M rechnet M+1, den Lohn aus
  dem Vertrag M; Feiertage: irgendeine Abrechnung der Gesellschaft; `time_entries.absence_closed`,
  `employment.closed`). Ein Nachtrag macht eine freigegebene Abrechnung «veraltet» (Datei 409
  `stale`, neu freigeben). Ein Vertrag ändert sich danach nur durch einen neuen; die Vergangenheit
  korrigiert eine Buchung. Im Kalender **blass**, wenn beides zu ist (`DayOut.locked` ·
  `stamps_locked` · `absences_locked`). Ein Nachweis lässt sich jederzeit nachreichen. Nur online.
  Geprüft werden die Tage, die sich ändern: eine Absenz über die Grenze bekommt **«Ende ändern»**
  (Ersatz-Eintrag mit gleichem Beginn, `time_entries.end_from`), ihr abgeschlossener Teil bleibt; ein
  Feiertag im abgeschlossenen Zeitraum wird abgewiesen, nie still übergangen.
- Was eine Person zu tun hat (Zeiterfassung, eigene Pflichtangaben), ist eine Aufgabe nur für sie
  – siehe «Aufgaben». **Aufgabe ist, was sie noch richtigstellen kann** (`time_ledger.tasks`): ein
  Tag der letzten 7 Tage mit fehlendem «Gehen» oder ganz ohne Eintrag (Arbeitstag
  ohne Stempel und Absenz), dazu ein fälliger Nachweis; ab dem 5. Tag sieht ihn auch der Admin
  (`tk.ESCALATE_DAYS`), danach ist der Tag abgeschlossen. Gesetzliche Grenzen bleiben Hinweise.
  Eine Uhrzeit geht mit oder ohne Doppelpunkt («1340», `tk.clock_minute`); beim Tippen kommt er
  von selbst (`lib/clock.typeClock`).
- **Nachweis einer Absenz** ist nur ein Dokument (Feld `time.proof` an der Person, Teil
  `time:<Wurzel der Ersatzkette>`, `fields._proof`; «Nachreichen» öffnet den Entwurf) – kein
  Eintrag daneben; «Nachweis da» ist abgeleitet (`time_book.has_proof`), «Ende ändern» behält ihn.

## Lohn (im Bau – Bauplan `docs/konzept/lohn-bauplan.md`; gebaut sind Durchlauf 1 «Anstellung und Angaben», 2a «Lohnlauf Kern», 2b «Zeit im Lohn», 3 A «Austritt» und 3 B «Jahresende», je mit Oberfläche)

- **Anstellung = der Vertrag der Zeiterfassung** (`time_contracts`, Migration 207, `replaces_id`;
  `monthly_wage` Pflicht seit Migration 215): Wochenstunden, Monatslohn × 12/13, Funktion, Probezeit, Pauschalspesen. **Die
  Gesellschaft der Anstellung ist die Firma der Person** (`user_profiles.company_object_id`, gelesen an EINER
  Stelle `time_book.company_id` – Feiertage, Lohn-Sätze, Lohnlauf, QST, Jahreslisten; Inhaber 16.12.2026);
  wer einen Vertrag hat oder Personal ist, zeigt auf eine unserer Gesellschaften (`people.employment_problem`
  ↔ `assert_employment`, am Feld `company_object_id`, auch für den Vertrag). Wechselt sie, rechnet der Lohn ab
  da mit der neuen; freigegebene Abrechnungen behalten ihre (`wage_slips.company_object_id`). **Jeder
  Vertrag trägt den Lohn** («nur Zeit» gibt es nicht); eingegeben werden nur Wochenstunden (das Pensum ist
  abgeleitet, «= 80 % von 42.5 h»; vorbelegt mit der Normalarbeitszeit der Gesellschaft,
  `Rates.normal_weekly_minutes` → `TimeView.normal_minutes`). **Einen Austrittsvertrag gibt es nicht**: die
  Anstellung endet an A aus der Kündigung von selbst (`time_book.ends` → `Book.ends`, `contract_on` danach
  leer); ein Vertrag nach A ist ein **Wiedereintritt** mit «Dienstjahre ab» (`time_book.starts_anew`); alte
  Austrittsverträge (0 h) und Verträge ohne Lohn entfernte Migration 215. **Nach dem Gesetz, ohne Wahl**:
  Kündigungsfrist (OR 335c), Frist in der Probezeit 7 Tage (OR 335b), Probezeit leer = 3 Monate
  (`PROBATION_DEFAULT`) – ohne abgelegten unterschriebenen Vertrag gilt 1 Monat mit Hinweis
  (`payroll.probation_in_force`, auch im Austrittstag); Überstunden und Überzeit ausbezahlt immer mit 125 % in
  EINER Lohnart, ausgeglichen
  1:1 in Freizeit (fester Satz im Arbeitsvertrag). Den AHV-Verzicht zeigt die Maske nur, wenn die Person im
  Jahr das Referenzalter erreicht (`TimeView.ahv_waiver`).
  Abgeleitet (`domain/payroll`): Lohn bei 100 %, Stundensatz, Dienstbeginn, Probezeitende, Dienstjahr.
  **Berichtigen** (`replaces_id`), solange sein Stichtag nicht abgeschlossen ist (der Lohn seines Monats) – EINE Regel
  `employment.correction_problem` für Knopf und Tor; nach jeder Änderung muss die ganze Folge gelten.
- **Personalangaben** (`staff_facts`, append-only, Katalog `domain/staff_facts` – generiert nach
  `lib/vocab.ts`): die Person meldet (Konto, `/auth/me/staff-facts`), der Admin bestätigt; erst
  Bestätigtes zählt (`staff_facts.at`, EINE Lesefunktion). «Ändern ab» ↔ «Berichtigen» (`correction`:
  die ersetzte Zeile gilt nie) ↔ «Beenden»/«Entfernen» (`value=null`). AHV-Nr. EAN-13, IBAN `domain/iban`
  (EINE Prüfung, auch für Belege). Wohnkanton = `region` der privaten Anschrift (nur für QST).
- **Sätze der Gesellschaft** (`pay_rates`, append-only, je Stichtag der ganze Satz, `domain/payroll.Rates`;
  nur Admin) tragen nur, was die Gesellschaft wählt (Normalarbeitszeit, FAK, UVG/KTG, BVG, QST-Angaben …).
  **Die Bundeswerte stehen im Code** (`domain/payroll_federal`, je Jahr eine Tabelle mit Quelle: AHV/IV/EO, ALV,
  Plafonds, FAK-Mindestlohn, Freibetrag, geringer Lohn, BVG-Eintrittsschwelle; generiert als
  `lib/vocab.FEDERAL_RATES`, nur angezeigt) – fehlt das Jahr, hält der Lauf an («Bundeswerte JJJJ fehlen im
  Code», `payroll_federal.missing_problem`). Eine amtliche Schnittstelle dafür gibt es nicht – darum eine
  **Aufgabe «Bundeswerte JJJJ»** (`payroll_federal.due` → `payroll_qst._federal_due`, Schlüssel
  `pay-federal:<Gesellschaft>:<Jahr>`, an den Lohn-Sätzen jeder zahlenden Gesellschaft, nur Admin): wie die
  Feiertage – das laufende Jahr sofort, das nächste ab 1. Oktober (datiert 1. Dezember), wenn am 1.1. jemand
  mit Lohn angestellt ist.
- **Schloss**: Lohn sehen nur die Person und der Admin (`policy` `pay.see` · `pay.admin`); Dokumente der
  Anstellung (`staff.*`) tragen das Schloss der Person; private Routen tragen `policy.PRIVATE_ROUTE` –
  nie aus einer Mail vorbereitet, nie im Wissen; geheime Spalten im Log `domain/log.SECRET_BY_TABLE`,
  append-only aus EINER Liste `domain/log.APPEND_ONLY`. Die KI liest, was die Person sieht (`reader` nichts).
- **Arbeitsvertrag**: verfasst im gewöhnlichen Dokument-Entwurf mit den Fakten der Anstellung
  (`compose` `contract`, Regeln `assets/ai/arbeitsvertrag.md`); **unterschrieben erst, wenn das von
  Hand gezeichnete Papier abgelegt ist** (Scan löst das Original ab; Schriftform OR 321c/335b/335c),
  `staff_facts.contract_papers` – dieselbe Regel für Anzeige und Aufgabe.
- **Der Lohnlauf** (Durchlauf 2a, Soll `backend/tests/payroll_cases/d2a_soll.md`): **keine Lauf-Tabelle,
  kein Objekttyp**. Gerechnet wird rein in `domain/payroll.calc` (Lohnarten `WAGE_KINDS`, Teilmonat nach
  Kalendertagen, 13. nur im Dezember – seine Basis jede Zeile, deren Lohnart ihn trägt (`_base_13`: Grundlohn, Lohn entfällt, Nachzahlung laufendes Jahr, Korrektur; nicht Vorjahr, Bonus, Ferienentschädigung) –, Plafonds kumuliert, QST über `domain/qst_tariff` – die ESTV-Tarifdatei
  als Dokument im Pflichtfeld `company.qst_tariff`, Teil `qst:<Kanton>-<Jahr>`, Bezugsprovision aus der
  Datei; QST nach Wohnkanton, heute nur SG; Kantonsangaben in `Rates.qst`). Die **Vorschau** ist ein GET
  (`services/payroll.compute`, schreibt nichts; Halt = ein Satz je Person); **Freigeben** ab dem 8. unter
  `locks.PAYROLL` mit der Prüfsumme der Vorschau (409 `stale` · `halt` · `filed`) schreibt `wage_slips`
  (append-only, Neu-Freigeben ersetzt über `replaces_id` und `documents.replace`) und das Papier
  «Lohnabrechnung» (`services/payroll_docs`, A4, Feld `pay.slip`, Schloss der Person, keine Beträge in den
  Angaben), Ereignis `pay.released`. Zeilen von Hand `pay_lines` (append-only, Rücknahme = Gegenzeile).
  **Zahlungsdatei** pain.001.001.09 (`domain/pain001`, Feld `pay.file` je Datei `pay:<Monat>-<n>`, je Datei
  eine neue MsgId, EndToEndId je Person und Monat fest) → `pay.file`: **nur Abrechnungen, die noch in keiner
  Datei stehen** (keine Doppelzahlung; eine verlorene Datei lädt man als Dokument neu), 409 `stale`, solange
  eine freigegebene Abrechnung anders rechnet; **bezahlt** (die älteste offene Datei) → `pay.paid`.
  Neu-Freigeben nach einem späteren Monat derselben Person: 409 `later`. Zeilen von Hand unter
  `locks.PAYROLL`. **QST-Abrechnung** je Kanton und Periode (`services/payroll_qst.report`, Feld `pay.qst`,
  Spalten 51.2.11, Gemeinde aus der Abrechnung, eingefroren bei der Freigabe; Provision unter CHF 10 = 0),
  **erst nach dem Ende der Periode** (`report_problem` ↔ `assert_report`).
  Zahlungsdatei und QST-Abrechnung tragen das Schloss (nur Admin, `payroll.admin_only`), auch abgelöst.
  QST-pflichtig im Monat = an irgendeinem Tag (`payroll.liable_days`); ein Wechsel der privaten Anschrift im
  Monat hält an (`payroll.moved_in`). **Familienzulage je ganzer Monat** (`payroll_time.month_claim`, über die ganze Kette; Ende aus dem Geburtsdatum `staff_facts.allowance_end`; anteilig nur bei Ein- oder Austritt). **AHV-Akonto**
  bezahlt → `pay.akonto`, **je Periode einmal** (`akonto_problem` ↔ `assert_akonto`, sonst 409 `reported`);
  **QST-Anmeldung** = ein Dokument im Feld `staff.registration`, Teil `staff:qst-in` (wie EO und Suva; offen:
  `payroll_time.registrations_open`, EINE Lesart).
  Aufgaben an der Gesellschaft (nur Admin, ohne Beträge, `payroll_qst.due`): Lauf · Datei · bezahlt ·
  QST-Abrechnung · AHV-Akonto; die QST-Anmeldung (Beginn der Pflicht + 8 Tage) steht an der Person. Ansichten `services/payroll_view` (Lauf mit Zahlungsdateien, Tarifdatei und Abrechnung
  je Kanton, AHV-Akonto der Periode, offene Anmeldungen; Person mit zurückgenommenen Zeilen samt Grund; Lohnzahlungen);
  die Ereignisse `pay.*` zeigt der Verlauf nur dem Admin (`history.ADMIN_EVENT_PREFIX`).
- Oberfläche: Abschnitt «Lohnlauf» an der eigenen Gesellschaft (nur Admin), Lohnabrechnungen und Zeilen von
  Hand an der Person und im Konto (`components/erp/pay/`). Die Wörter der Lohnarten sind generiert
  (`lib/vocab.PAY_LINE_ARTS`).
- **Zeit im Lohn** (Durchlauf 2b, Soll `backend/tests/payroll_cases/d2b_soll.md`, Oberfläche in `components/erp/pay/pay-time` und `time/`): die Zeit des
  **Vormonats** (ab 2027) rechnet rein `domain/payroll_time` (`apply`, aus `calc`), zusammengetragen aus der
  Zeiterfassung von `services/payroll_time.time_in` – keine zweite Erfassung. Krankheit nach der Zürcher Skala
  (je Dienstjahr, Karenz 3 Monate – keine bei einer Befristung über drei Monate, `payroll_time.karenz_end` –, Rückfall < 7 Tage gleiche Kette), Unfall mit **Unfalltag** (`time_entries.event_day`,
  Migration 210, `time_entries.event_problem`): 2 Wartetage zu 80 %, dann Taggeld 80 % (VV ÷ 365) als
  Lohnart «Unfalltaggeld» – nie doppelt über den Monatswechsel; Militär und **Vaterschaft** (EO) bezahlt,
  **Mutterschaft** ein Halt (die alte Art `eltern` entfernte Migration 215); unbezahlter Urlaub mindert Lohn
  und 13. – um die Sollminuten × Stundensatz ohne 13. (`payroll_time._unpaid_line`), ein ganzer Monat um den
  Monatslohn, nie mehr; **Auszahlung von Stunden** = Buchung der Art `payout` (Arten `timekeeping.BOOKING_ARTS`: Übertrag ·
  Auszahlung · Korrektur, Pflicht an jeder Buchung), EINE Lohnart «Überstunden und Überzeit» mit 125 %, Ferien nie (OR 329d, `payout_problem`: die ganze Folge – Buchungen desselben Tages mit, eine
  rückdatierte bringt keine spätere ins Minus; das Konto je Tag aus `ledger.opening` · `booked`); eine
  Auszahlung nimmt man über die gewöhnliche Rücknahme zurück (7-Tage-Regel, ihre Abrechnung in keiner Datei,
  `BookingOut.voidable`); Überzeit (über 45 h je Woche) je Jahr nur als Anzeige in `TimeView.overtime` (≤ 170 h). **Spesen**: Quittung im
  Feld `pay.expense` (Teil `pay:expense-…`, Person oder Admin), «Bestätigen» (`payroll_time.confirm_expense`,
  `POST …/pay/expenses/{nr}/confirm`, nur Admin, genau einmal – Index Migration 211) schreibt eine
  `pay_lines`-Zeile (LA 13.1.1 · 13.1.2) in den frühesten Monat ab dem Vormonat mit Lohnvertrag und ohne
  Zahlungsdatei (sonst den nächsten) und `pay.expense_ok` ohne Betrag; Pauschale voll oder anteilig, LA 13.2.x. **Familienzulage** endet nach Monat des
  Beginns + 3 bei voller Verhinderung oder unbezahltem Urlaub (FamZV 10 Abs. 1 · 1bis, Warnung). **Der
  Reihe nach freigeben**: Monat M erst nach M−1, wenn die Person in M−1 einen Lohnvertrag hatte (409 `order`,
  `payroll.order_problem`). Die Ereignisse `pay.*` zeigt der Verlauf nur dem Admin – eine Regel über das Präfix
  (`history.ADMIN_EVENT_PREFIX`). Halt mit mehreren Sätzen (`Halt.sentences`). Block
  «Zeit (Vormonat)» in der Abrechnung (`slip.time`, ohne Beträge; auch an `SlipOut.time`). Aufgaben (Admin): EO anmelden,
  Unfall melden, QST anmelden (Dokument im Feld `staff.registration`, Teil `staff:eo-<Id>` · `staff:suva-<Id>` ·
  `staff:qst-in`; EINE Lesart
  `payroll_time.registrations_open` für Aufgabe und Ansicht `PersonPayView.registrations` mit Art und Spanne), Quittung
  bestätigen. **Eine Quittung wird in fester Form gelesen** (Hinweis `pay.expense:<Person>` → `requirements.expense`,
  Gesamtbetrag und Datum in `facts`, `payroll_time.expense_read` → `ExpenseOut.read`), «Bestätigen» ist damit vorbelegt.
- **Austritt** (Durchlauf 3 A, Soll `backend/tests/payroll_cases/d3_soll.md` · `d3_recht.md`): **die Kündigung ist
  eine Personalangabe** `notice` (nur Admin: wer – auch Aufhebung und Tod –, fristlos, Termin, «Sperrgründe geprüft», Dokument
  `staff.notice`, «Abzug bestätigt»), geprüft von `leaving.notice_problem` ↔ `assert_notice` (nichtig in einer
  Sperrfrist → abgewiesen mit dem ersten Tag, an dem neu gekündigt werden kann); **Vorschau**
  `POST …/staff-facts/notice/preview`. Der Austrittstag A rechnet rein `domain/leaving.compute` Schritt für Schritt
  (Probezeit, Frist, Monatsende, Sperrfristen OR 336c – **jede Absenzkette eine eigene Verhinderung**, nie
  überbrückt –, Vaterschaft, befristet, Aufhebung, Tod; Hinweise statt Halt: fehlt das Schreiben «Zugang der
  Kündigung beweisen», Missbrauch, Freistellung). **A kommt nur aus der Kündigung** (`leaving.exit_day`): dort
  endet die Anstellung, danach gibt es keinen Vertrag, keinen Stempel und keine Abrechnung mehr (ein Wiedereintritt
  ausgenommen); arbeitet eine befristet Angestellte weiter, berichtigt der Admin die Befristung.
  **Schlussabrechnung** (`services/payroll_final`, `wage_slips.kind = final`): Abschnitte bis A, Zeit M−1 und M bis
  A, Ferien ± (Übertrag + Anspruch pro rata bis A − bezogen) und Stundenkonto ± am Ende von A (Überzeit
  darin wie jede Auszahlung, 125 %) (`pr.final_lines`: Ferienentschädigung, Minusstunden `time_debit`),
  13. anteilig; **ein Abzug nur, wenn die Person kündigt oder fristlos entlassen wird, und erst mit «Abzug
  bestätigt»** (sonst ein Vorschlag in den Warnungen, `pr.PROPOSE`); freigegeben ab dem Zahltag A (409 `early`,
  am Werktag davor), in **eigener Zahlungsdatei** am Tag der Datei; Halt, wenn der Monat schon in einer Datei
  steht oder die Ferienkürzung offen ist. Lohn unter der Hälfte vor A → Warnung, N = Tag 31 danach
  (`pr.nbu_until`). **Ferienkürzung** OR 329b als Aufgabe (Buchungsart `vacation_cut`, `payroll_final.cut`).
  **Nachlauf offen** = eine abgelegte Schlussabrechnung rechnet heute anders (`payroll_exit.correction_open`,
  Aufgabe `pay-late`); die Differenz rechnet das ERP noch nicht. Aufgaben am Austritt (nur Admin,
  `payroll_exit.due`): Schlussabrechnung · PK-/FAK-/Suva-Abmeldung (`staff.registration`, Teile
  `staff:pk-out` …) · **Abredeversicherung** (Papier aus fester Vorlage, `POST …/pay/uvg`, Feld `staff.uvg`, ohne
  Betrag) · Rückgabe (ein Stück liegt bei der Person) · Zugang beenden (Rolle → `user`) · Arbeitszeugnis ·
  Lohnnachgenuss beim Tod (`leaving.death_due`, an `PersonPayView.death_pay`). **Arbeitszeugnis**: verfasst wie
  der Vertrag (`compose` `reference`: Person + Sorte, Fakten `composing.reference_facts` ohne Lohn, Absenzen und
  Grund, Regeln `assets/ai/arbeitszeugnis.md`), Feld `staff.reference`, unterschrieben = der Scan löst ab.
  **Nach dem Austritt** sieht die Person ihre Papiere weiter (`pay.see` ist `policy.OWN`: sie selbst in jeder
  Rolle; `SlipOut.url`) und meldet nur noch ihr Lohnkonto. Kassennamen optional in `Rates`.
- **Das Jahresende** (Durchlauf 3 B, Soll `backend/tests/payroll_cases/d3_soll.md` §3–§5): **Lohnausweis**
  (Formular 11, Wegleitung 2026) und **Jahreslisten** (AHV-Lohnbescheinigung mit FAK und Akonto-Abgleich,
  Suva-Lohnsummen mit erwarteter Lohnsumme des Folgejahres als Vorschlag, PK-Lohnmeldung) sind Ableitungen aus
  den gültigen Abrechnungen, gerechnet rein in `domain/payroll_year` (je Zeile entscheidet der LA-Schlüssel der
  Lohnart; Unfalltaggeld Ziffer 7, `back_pay_prior` und `death_pay` «Lohnnachgenuss» Ziffer 4, EO-Tage als
  Bemerkung; die Beiträge der Listen = Σ Abrechnungen, die Rechnung der Kasse nur als Hinweis). Vorschau (GET)
  → Freigeben mit Prüfsumme (`services/payroll_year`), erst wenn jede Abrechnung des Jahres in einer
  Zahlungsdatei steht (409 `not_filed` · `stale` · `released`); Papiere in den Feldern `pay.certificate` (an der
  Person, Teil `pay:<JJJJ>`, ihr Schloss, ein neuer ersetzt den alten als Rektifikat) und `pay.year` (an der
  Gesellschaft, `pay:<JJJJ>-ahv|suva|pk`, nur Admin); die Ereignisse `pay.certificate` · `pay.year` nennen nur
  die Nummern der Abrechnungen. Das AHV-Akonto trägt seinen Betrag (`pay_akontos`, Migration 212, geheim im Log,
  nicht im Ereignis). Aufgaben am Jahresende (Admin, ohne Beträge): Lohnausweis je Person (31.1.), AHV (30.1.),
  Suva (31.1.), ab 1.12. PK, Sätze und Tarifdatei des neuen Jahres. Der Lohnausweis wartet, solange ein
  Nachlauf offen ist (`payroll_exit.correction_open`). Invariante I16: Liste = Σ Abrechnungen.
- Noch nicht gebaut: Mutterschaft, der Nachlauf als Differenz, QST anderer Kantone, ELM, Rentenbescheinigung «Besoldungsnachgenuss».

## Aufgaben – wer macht was (Projektakte `docs/konzept/aufgaben.md`, gebaut)

- **Eine Aufgabe ist eine Stelle im ERP, an der jemand etwas tun muss** – abgeleitet, nie
  angelegt, nie abgehakt (`services/tasks.collect` über die Quellen in `tasks.SOURCES` – jeder Bereich
  meldet sich an, der Prozess-Kern in `services/kern.py`; ebenso `fields.HANDLERS` und
  `requirements.SOURCES`): Stücke warten an einem Schritt (nicht an der
  Zahlung, nicht bei offener Rückführung, am Verbrauch nur mit Material am Ort) · die Zahlung sagt
  «wir sind dran» (`voucher_view.situation` → `ours`: Offerte, Rechnung, Papier, Ausfuhrnachweis,
  Mahnen, Bezahlen, Erstatten) · offene Nachrichten (`communication.open_threads`) · aussortierte
  Anfragen der Website (`spam.open_held`, an der Gesellschaft) · Wiederholung ·
  Vorschläge aus Mails · ein Dokument ohne Referenz (nur wer es freigab, `tasks._unfiled`; eine abgelöste Fassung hängt man ans neue Dokument) · eigene Zeiterfassung und Pflichtangaben (nur die Person) · Feiertage und
  Rechtstexte (Admin). Der KI-Deckel ab 80 % ist eine gewöhnliche Aufgabe des Admins (`tasks._ai_cap`; einen «Hinweis» daneben gibt es nicht).
  Eine Aufgabe trägt keinen Satz: Schlüssel, Ort (`object_id` + `part` = `data-todo`), Kompetenz,
  Datum.
- **Kompetenz** (`domain/competences`, elf: Kommunizieren · Verrechnen · Bewegen · Bauen ·
  Prüfen · Schweissen · Elektrik · Kranprüfung · Büro · Lager · Konstruieren; der Wortschatz der
  Fähigkeiten `SKILLS`, die alten Schlüssel gelten weiter, `LEGACY`). **Sie folgt dem Ort**: am Schritt die des Schritts
  (`Module.competence`; im Editor tauschbar über `Module.clean_step` – Feld «Wer kann das?» – nur
  wo der Inhalt sagt, wer es kann: Datenerfassung und Verbrauch, `Module.choosable`; bei Zahlung,
  Bewegen und Aussondern steht sie fest), an
  einer fremden Person Kommunizieren, an mir nur ich, an der eigenen Gesellschaft das Recht Admin.
  Wer was kann: `user_profiles.competences`, nur am Personal, gesetzt vom Admin im Feld
  «Kompetenzen» der Stammdaten (dasselbe PATCH); **die letzte Person einer Kompetenz kann sie nicht
  verlieren** (`competences.drop_problem` ↔ `assert_drop`).
- **Eine Liste, kein Zuteilen** (Inhaber 06.12.2026, `tasks.view`): jedes Personal sieht **jede
  Aufgabe, die es darf und kann** (Recht und Kompetenz, `tasks.may`; Eigenes nur die Person, Admin-
  Rechtliches nur der Admin), **das früheste Datum zuerst** (Arztpraxis-Modell). **Wer eine nimmt,
  hat sie** («Nehmen», `POST /erp/tasks/{key}/take`, `tasks.take`): **eine Person, eine Aufgabe;
  eine Aufgabe, eine Person** (`task_focus`: eine Zeile je Person, `task_key` eindeutig) – eine
  neue ersetzt die bisherige, eine genommene wird anderen nicht mehr angeboten (409, wer zu spät
  kommt), eine erledigte zählt nicht mehr (`tasks._holders`: beim Lesen nur ausgeblendet,
  freigegeben beim nächsten «Nehmen»). **Lesen schreibt nichts** (`tasks.view`: keine Sperre).
  Sicher bei Gleichzeitigkeit: «Nehmen» unter `locks.TASKS`, dazu der eindeutige Schlüssel (ein Savepoint macht aus
  ihm 409). Keine Anwesenheit, kein Abgeben, nichts im Takt.
- **Was man sieht** (`GET /erp/tasks`): zuoberst im Feed (ohne Filter und Suche) **EINE
  Aufgabe** – meine, sonst die früheste, die ich nehmen kann (mit «Nehmen»); ihr Datensatz rückt
  mit **seiner eigenen Zeile** nach oben und steht darunter nicht noch einmal (keine Kopie;
  Inhaber 06.12.2026); das
  **rote Zeichen** am Symbol und an der Stelle (`TodoChip`, `TodoAt`, am Schritt `useTodoAt`) –
  Hover «Zu tun». Der Admin sieht jede Aufgabe, dazu wer sie genommen hat (im Hover); alle sehen
  «!», wo **niemand im Personal** sie kann (keine Kompetenz).
- **Das eine Datum am Auftrag** (`domain/order_date.py`, `orders.date_kind` · `date_on`): «bis» X
  (fertig bis, am Ende des Prozessbilds) oder «ab» X (nicht vor, am Start) – nie beide, leer = so
  schnell wie möglich. Gesetzt im Entwurf, verschoben mit `POST /erp/orders/{nr}/date` (solange im
  Prozess, nie in die Vergangenheit). **Arztpraxis-Modell**: eine Aufgabe am Auftrag (Schritt,
  Zahlung) hat als Datum X statt «seit wann»; bei «ab» gibt es sie vorher nicht
  (`tasks._dated`). Offerte und AB nennen es («Liefertermin» · «Ausführung ab»), verschoben ist
  eine gesendete Offerte überholt (`voucher.fingerprint`). Die Wiederholung gibt dem Nachfolger
  dasselbe Wort und denselben Abstand zu seinem Termin (nie vor heute, `loop._next_date`);
  «Nachschub» und «Holen lassen» am Verbrauch schlagen das Datum als «bis» vor.

## Website-Statistik (`services/site_stats` · `site_stats_view`, `domain/site_sources`)

- **Was bringt Anfragen?** Eine eigene Statistik statt Google Analytics – ohne Cookies, ohne
  Speicher im Browser, **ohne IP**, ohne Banner. Die statische Website meldet sich selbst
  (`website/src/scripts/stats.ts` → `POST /api/v1/public/page`, `sendBeacon`): nur, was die Frage
  braucht – Ansicht (mit Herkunft und `utm_*`) und Klick auf Telefon/Mail/Route
  (`site_stats.BEACON_KINDS`; Lesezeit, Ladezeit und Formular-Schritte gibt es nicht, `docs/attic.md`,
  ältere Zeilen liest die Auswertung nicht). **Die Anfrage zählt der Dienst**, wo sie entsteht
  (`site_stats.convert` in `routers/contact`, als Kür in einem Savepoint – scheitert sie, gilt die
  Anfrage trotzdem).
- **Ein Besuch = ein Besucher an einem Tag**: `visitor` ist eine Prüfsumme aus dem zufälligen
  Schlüssel des Tages (`site_salts`), IP und Browser; der Takt löscht den Schlüssel nach dem Tag
  (`site_stats.prune`). **Eine Anfrage trägt keine Kennung**, nur Einstieg und Quelle ihres
  Besuchs. Personal (`html[data-account="staff"]`), Roboter und `localhost` zählen nicht; nur
  Seiten mit `html[data-site]` (Kopf und Fuss reisen ins ERP, die Statistik nicht).
- **Eine Tabelle** `site_hits` (nicht im Log, `domain/log.EXEMPT`), Aufrufe 800 Tage; die
  Auswertung ist eine Ableitung. **Die Quelle wird beim Lesen benannt** (`site_sources.source_of`:
  Suchmaschinen, KI-Assistenten, soziale Medien, Mail, Kampagne) – **was keine Regel kennt, heisst
  wie sein Rechnername** (Verweis); eine Anfrage ohne gezählten Besuch ist «Ohne gezählten Besuch».
- **Gezeigt** im Abschnitt «Website» am Betreiber (`components/erp/site-stats.tsx`, jedes Personal,
  `GET /erp/site-stats?days=7|30|90|365`): Anfragen · Anrufe · Besuche · Quote mit
  Vorzeitraum, Verlauf, Quellen, Weltkarte (`components/erp/geo-map.tsx`, dieselbe wie die
  Gebietskarte; Ausschnitt Welt · Europa),
  Seiten nach Anfragen, Gerät und Sprache, die Anfragen mit Quelle.
- Offen: Suchbegriffe aus der Google Search Console (Etappe 3).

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
`people.search` hinter `GET /erp/people`) · `services/address_book.py` · `services/places.py`
(Orte, Halter) · `services/lookup.py` («welchen Datensatz meinst du», Nummer ODER Name) ·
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
stehen beide in EINEM Modul mit demselben Namensstamm (`release.pick_problem` ↔
`unpickable`, `voucher_rules.ask_problem` ↔ `assert_ask`, `articles.may_create`). So sagen
Oberfläche und Dienst garantiert dasselbe.

### Weitere Grundsätze
- **Ableitung statt Spalte** – eine gespeicherte Kopie ist die zweite Wahrheit (offen,
  fällig, Auftragsstatus, «inaktiv», Stückliste, Bild).
- **Nichtverfügbarkeit ist kein Zustand** – `StepNeed`/`DataGap` sind Zeilen; das System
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
  `lib/vocab.ts`: Instanz-Arten, Modulschlüssel und -farben, Erfassungstypen, `CapturePoint`,
  Aussondern-Modi, Geld-Richtungen, -Stufen und -Vorgaben, Incoterms, Versandarten, Kanal-Arten,
  Symbole der Zeiterfassung, Takte der Wiederholung, Länder mit Währung und Steuerkennungen
  `domain/countries`, Kantone, Anrede, die Personalangaben `domain/staff_facts`: Arten, Titel, Wörter jeder Auswahl); was die Oberfläche selbst hält (Symbol,
  Farbwert, Hover), ist gegen die generierten Schlüssel getippt (`Record<ModuleKey, …>`) – ein
  neuer Schlüssel ist ein Typfehler. Die CI prüft, dass alles Generierte aktuell ist. Jeder Aufruf in `lib/api.ts` trifft eine Backend-Route
  (`tests/test_api_routes.py`). **Die Kernwörter** stehen EINMAL in `domain/words.py`
  (`scripts/dump_words` → `lib/words.ts`); ein altes Wort in einer festen Zeichenkette macht den
  Wächter R83 rot (`tests/test_woerterbuch.py`, `frontend/scripts/words.test.mjs`, je mit
  Ausnahmeliste für den alten Kern).

## Konventionen
- DB-Felder snake_case, Englisch · API `/api/v1/{resource}` · Timestamps UTC in der DB.
- **Speichern am Ende der Anfrage** (`core/database.DB`, `scope="function"`): kein Router und
  kein Dienst einer Anfrage ruft `commit` (`flush` genügt für eine Nummer; Wächter
  `test_handgriff`); Hintergrundarbeit (Takt, Abgleich, Abschreiben) speichert je Einheit.
- **Soft-Delete**: nie hard delete, nur `is_active=false` – und `is_active` gibt es **nur, wo
  wirklich gelöscht wird** (`models/base.SoftDeleteMixin`: Adressen, Referenzen, Feiertage,
  Postfächer, Nachrichten, Belegzeilen und -angebote, Passkeys, Firmen). Append-only-Tabellen,
  Ableitungen und Belege tragen die Spalte nicht. `is_active` (Soft-Delete) und `status`
  (fachlich) sind zwei Achsen – nicht verwechseln.
- **Fehler**: eine Art aus `domain/errors` mit einem Satz, der die Sache **nennt** (Nummer oder
  Name in «»); Dienste und Fachschicht kennen kein HTTP (Wächter `test_errors`). Die Antwort ist
  überall `{detail, code, field?}` (bei 422 dazu `fields`); die Oberfläche liest sie als `ApiError`
  (`message`, `code`, `field`, `fields`).
- Max. Funktionslänge 80 Zeilen · TypeScript strict, kein `any` · ESLint `no-unused-vars`.
- **Autosave** überall (`lib/use-autosave.ts`, debounced 3 s, Enter sofort, Rückmeldung im
  Karten-Kopf). Kein Speichern-Knopf – Ausnahme: das Anlegen eines Prozessschritts.
- **Datum** nur über `lib/when.ts` (`when` = Auskunft, `day` = Tag auf dem Papier); eingegeben
  wird es mit oder ohne Punkte («3.12.26», «031226», «3.12» = dieses Jahr – `parseDay`), beim
  Tippen kommen die Punkte von selbst (`typeDay`).
- **Nummernkreis**: universell 9-stellig, 100'000'001–999'999'999, für ALLE Objekte;
  Registry `objects` (hält auch Nummern entfernter Typen). Einzelinstanz-Nummern und
  Belegnummern (`<Auftragsnummer>-<laufend>`) sind Namen, keine Objektnummern. **Ein Beleg
  (Zahlungsmodul) zieht seine Nummer mit dem ersten Papier** (`voucher_docs.issue`) – Offerte, AB,
  Rechnung, Quittung und Mahnung tragen dieselbe, ein zweites Modul im Auftrag `-2`; Beleg und
  Gutschrift ziehen aus **einer** Zählung je Auftrag (unter Sperre, je Nummer ein Unique-Index); die Gutschrift ist ein eigenes Papier und nennt die Originalrechnung mit
  Nummer und Datum.
- **MWST CH** (`domain/voucher.VAT_RATES`): 8.1 % · 2.6 % · 3.8 % · 0 % Export (Ware ins Ausland) ·
  0 % Reverse Charge (Dienstleistung an eine Firma im Ausland, mit ihrer MWST-Nr.) · 0 % nicht im
  Inland steuerbar (Dienstleistung an eine Privatperson im Ausland) – je mit Pflichtsatz auf dem Beleg;
  dazu «Ohne MWST» nur für eine Lieferantenrechnung.

## Design System (VERBINDLICH)
Grundlage ALLER Oberflächen (Website, Konto, ERP, E-Mail, Papiere). Regeln, wie sie gebaut sind:
**`docs/design-system/README.md`** (vor UI-Arbeit lesen), Skill `inexxio-design-system`; das
Artefakt «INEXXIO Design System» zeigt dasselbe zum Anschauen und folgt dem Code. Tokens **nur** in
`frontend/src/styles/design-system/colors_and_type.css` (zwei Schichten: Skalen → Rollen; die
Website generiert ihre daraus); **jedes Token wird gelesen** (Wächter `design.test.mjs`).
Farbe = Bedeutung: **kühle, neutrale Grautöne** (v4) tragen die Fläche, **Rot (`inexxio`) ist
der eine laute Akzent** (nie in Überschriften), **Slate (`accent`) die leise Stimme**. Radien 6 px
(Bedienelemente) · 8 px (Karten, Flächen, Dialoge). Website: eine Überschrift-Form, Rot nur für die
Anfrage, Glas nur, was schwebt (Kopfleiste, Handy-Leiste, Knöpfe auf Fotos), nie im ERP. Wörter: kein
«Fixpreis», keine «Werkstatt». ERP: Struktur vor Fläche (Haarlinien statt
Schatten), **ein Datensatz ist eine weisse Seite aus denselben Abschnitten wie das Konto** (`Card` =
`.kt-sec`, Felder grau ohne Rahmen; keine Reiter, die Sprungleiste des Kontos mittig darüber), **Art-Farben** `--type-*` (Symbol, Überschrift des Kopfs,
gewählte Feed-Zeile), Status als Etikett mit Wort, Lucide-Symbole statt Text, tabellarische Zahlen,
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
  (`statuses.terminal_guard_sql`, `log.append_only_sql` (Liste `log.APPEND_ONLY`), `log.triggers_sql` – die
  Funktionen des Logs und je Tabelle ihr Zeilen-Trigger; eine Tabelle, die `domain/log.OBJECT`
  nicht kennt, hält den Start an), den Betreiber als Datensatz
  und die Rechtstexte als Dokumente (`main.lifespan`). Er löscht nichts und ernennt niemanden
  – Admin wird nur `initial_admin_email`, beim Login (`core/auth`).
- **Neue Tabelle** = voller Spaltensatz in der Migration (inkl. geerbter `is_active`,
  `created_at`, `updated_at`); Datenänderungen stehen in der Migration selbst.
  **Zwei-Deploy-Regel für Drops**: erst das Mapping weg, im Folge-Deploy die Spalte (Liste in
  `docs/backlog.md`). Ein Wächter baut das Schema aus den Migrationen und verlangt beide
  Richtungen: alles, was ein Modell kennt (Tabelle, Spalte, Index, Fremdschlüssel), steht da,
  und nichts, was kein Modell kennt (Ausnahmen in `PENDING_DROP`).

## Tests und CI
- Das Gate steht **einmal** in `.github/workflows/quality.yml`: auf jedem Push eines
  Feature-Branches und vor Dev- **und** Prod-Deploy (nicht auf Pull Requests – der Release-PR
  wäre ein dritter Lauf desselben Codes); drei Jobs parallel
  (mit pip-/npm-Cache). Frontend `type-check` · `lint` (ESLint trägt die Hausregeln: Datum
  nur über `lib/when`, Rollen nur über `isStaff`, kein `disabled={busy}` an Feldern) ·
  `npm test` · Build; Backend `ruff check` (nur F-Regeln, `backend/ruff.toml`), `pytest
  tests/ -rs` mit `INEXXIO_REQUIRE_DB=1` (ohne DB ein Fehler, kein stiller Skip; das Schema
  baut der Testlauf aus den Migrationen), generierte Dateien (`openapi.json`, `api.ts`,
  `status-catalog.ts`) aktuell; Website `npm test`, `astro check`, `export-erp.mjs
  --check`, Build mit `check-site`. Aus dem Deploy baut das Gate nicht (`build: false`).
- **Tests prüfen Verhalten, nicht Quelltext** – Regeln der Oberfläche prüft die Oberfläche selbst
  (`frontend/scripts/*.test.mjs`, auf dem Syntaxbaum, `scripts/lib/source.mjs`); kein Backend-Test liest
  ihren Quelltext (Wächter `test_tests_read_behaviour`); Personen und Firmen kommen aus
  `tests/factories.py` (Fixtures `make_person`, `make_firm`, `own_company`), die
  Beleg-Szene aus `tests/scenes/voucher.py`.
- **Lokal testen wie die CI**: gegen ein Schema, das nur aus den Migrationen kommt
  (`tests/test_schema_is_built_by_the_migrations.py` baut es selbst).
- Die Matrix (`tests/matrix.py`, Soll vorher notiert) und die Invarianten
  (`tests/invariants.py`) prüfen, was wahr sein muss; Bericht:
  `python -m scripts.scenario_report`.
- **Jeder neue Wächter wird gegen seine Bug-Form gegengeprüft** – ein Wächter, der nie
  anschlägt, ist von einem kaputten nicht zu unterscheiden. Wächter prüfen die **Regel**,
  nicht die Form der heutigen Lösung.

## Website (`website/`)
Eigenes Teilprojekt (Astro 7, Node ≥ 22.12), getrennt vom ERP. **Zuerst lesen:**
`website/WEBSITE_PLAN.md` (geltende Entscheide), `website/START.md` (Start-Checkliste),
`website/OFFENE_PUNKTE.md` (generiert – nie von Hand ändern; «blockiert den Start» · «für
später»). Der ursprüngliche Auftrag liegt in `docs/history/2026-10-04-website-auftrag.md`.
- **Eine Quelle**: `website/src/config/site.mjs`; Texte setzen Werte mit `{{schlüssel}}` ein.
  Was nicht feststeht, steht nicht da (keine Platzhalter-Vermerke).
- **Gestaltung v4** (Regeln und Liste der Bausteine: `docs/design-system/README.md` §6):
  Startseite aus `components/home/*`. Die drei Bereiche, ihre Unterseiten, «Über uns», Service, Karriere und Ratgeber haben je ein
  eigenes Layout aus denselben Bausteinen (es gibt keine Bereichs-/Unterseiten-Vorlage mehr):
  `StageHero` (Kopf wie Porsche: grosses Wort, freigestelltes Bild mit weich auslaufenden Rändern) · `spezial/FieldCards`
  (Karten: Zeichnung, Titel, Satz, Pfeil) · `spezial/SolutionPath` (jeder Ablauf als Weg) ·
  `home/SpecialStage` (Bühne mit Umschalter, bis vier Felder) · `home/Stagger` (drei versetzte Karten,
  Überschrift dazwischen: `home/Guarantees`, Funk auf den Heukrananlagen) · `SeasonCalendar`
  (Wandkalender: Winter-Tausch, Saison-Check) · `PhotoCard` (Bildkarte; mit `illo` die Zeichnung, bis das Foto da ist) in `Magazine` (zwei Spalten
  versetzt, schmal zum Wischen: Katalog, Situationen) ·
  `ServiceTiers` (die drei Stufen als Treppe) · `FactGrid` (Sätze an Haarlinien) · `fahrzeug/*`, `kran/*`;
  Zeichnungen per Schlüssel über `lib/illustrations.ts`. Dazu `FaqStage` (höchstens 5 Fragen je
  Bereichsseite; links ein Bild zur offenen Frage, rechts die Fragen als Liste mit feinen Linien, alle
  zu → Grundbild; schmal steht das Bild direkt über der offenen Frage) und `ContactSection` (Karte als Grund, Anfrage in zwei
  Schritten, ohne Springen; auf Wunsch eine Foto-Hilfe `hint` unter dem Formular) und `CallPanel`
  (dunkle Karte für den direkten Weg: Notfall auf /service, Bewerbung auf /karriere). Auch Service,
  Karriere und Ratgeber (Übersicht und Artikel) haben ein eigenes v4-Layout; jeder Artikel nennt seine
  Zeichnung in den Kopfangaben (`illo`).
  Freigestellte Bilder (WebP mit Transparenz) liegen in `src/assets/illustrations/`, nicht in
  der Fotoliste.
  Glas nur unter `html[data-site]` – der exportierte Kopf bleibt im ERP deckend.
- **Bilder und Videos**: Foto nach `website/src/assets/photos/`, in `src/config/photos.mjs` bei
  `file` eintragen; Video (MP4) und sein erstes Bild als Standbild (gleicher Name, `.webp`) nach
  `website/public/video/`, beim Foto `video` eintragen – in Bühne und Seitenkopf steht dann ein
  gewöhnliches `<video autoplay muted loop playsinline poster>` statt des Fotos
  (`components/Media.astro`) – schmale Bildschirme bekommen die Hochkant-Fassung
  `<name>-schmal.mp4` (`VIDEO_NARROW`), bei «reduzierter Bewegung» bleibt das Standbild
  (`VIDEO_MOTION`); der Knopf der Bühne folgt dem echten Zustand des Videos (▶ auch, wenn der
  Browser das Abspielen verweigert, und auf Abruf). Schemata (Garantie, 365, Weg, Puls) spielen
  erst, wenn sie im Bild sind (`[data-play]`, `scripts/play.ts`). Der
  Bildrückfall ist WebP. Das Logo (`components/Logo.astro`) steht je Seite einmal als
  `<symbol>` (`<use>` in Kopf und Menü – die Wortmarke, 30 px –, im Fuss mit Unterzeile und
  «ehemals HS Steiner»). Wörter «Fixpreis» und «Werkstatt» bricht `check-site` ab;
  das Budget zählt das Video mit.
- **Dieselbe Hosting-Site wie das ERP** (`scripts/merge-hosting.mjs`, bricht bei Kollision
  ab). Die Website besitzt «/»; das ERP `/erp`, `/konto`, `/login`, `/abmelden`,
  `/dokument`, `/agb`, `/datenschutz`, `/impressum`, `/vendor`.
- **Rechtstexte**: **AGB und Datenschutz sind Dokumente jeder eigenen Gesellschaft**
  (Pflichtfelder `company.agb` · `company.privacy`, Karte «Rechtstexte», «Aus Vorlage
  übernehmen» nur Admin; `services/legal.py`). `/agb` zeigt die AGB der Gesellschaft zum Land des
  Besuchers, `/datenschutz` und `/impressum` die des Betreibers; das Impressum sind die Angaben des
  Betreibers in der Vorlage. Vorlage: `backend/app/assets/legal/<art>/<gültig ab>.md`; Name,
  Anschrift, Kontakt und UID setzt das ERP ein (`{{firma}}` …); ein PDF steht, wie es ist. Gezeigt als
  A4-Dokument aus derselben Vorlage wie jeder Beleg (`services/a4.py`), **in echte
  A4-Seiten geteilt** – der Download hat genau so viele Seiten, wie «Seite x von n» sagt; die Schrift
  steckt im Dokument (kein Abruf bei Google). Seite `components/beleg/legal-page.tsx`.
- **INEXXIO bricht nie**: jedes sichtbare INEXXIO steht beim Bauen in `<ix-brand>` (`hyphens: manual`,
  `src/lib/whole.mjs` über `src/middleware.ts`; `check-site` prüft es). Ein Ratgeber-Artikel nennt im
  Kopf «Name, Funktion · Datum» (`author:` in den Kopfangaben → `site.people`), Belege als Fussnote
  (`[^name]`).
- **Keine Beispielbilder, kein Bildnachweis**: ein fehlendes Foto ist der graue Rahmen «Foto
  fehlt» (`Photo.astro`).
- **Kopf-Menü = Mobil-Menü**: Hauptzeile Fahrzeugtechnik · Krantechnik · Speziallösungen · Service ·
  Unternehmen (Über uns · Ratgeber · Kontakt · Karriere); Kontakt ist kein eigener Punkt – Telefon und
  «Anfrage stellen» rechts sind der Weg zu uns. Ein Punkt mit Unterseiten beginnt mit seiner Übersicht
  («Alles zu …», hellgrau, Stapel der Bilder; bei «Unternehmen» die Kachel «Über uns»), dann die Unterseiten – EINE
  Liste (`Header.astro`, `tilesOf`). **Jede Kachel zeigt das Titelbild ihrer Seite, sonst die Zeichnung**;
  welche Seite welches Titelbild trägt, steht EINMAL in `src/lib/titles.ts` (auch der Seitenkopf liest
  dort). Die Menübilder laden erst, wenn der Kopf berührt wird (Kachelreihe vorher nicht im Layout).
  Das Konto-Symbol ist ein Link (abgemeldet → Anmelden, angemeldet → Konto); im Profil-Menü ist die
  erste Kachel (Bild, E-Mail, Firma) zugleich der Weg ins Konto, daneben nur «Abmelden».
- **Konto und ERP tragen DENSELBEN Kopf und Fuss** (`scripts/export-shell.mjs` →
  `frontend/scripts/site-shell.mjs`); der Anmeldezustand im Kopf ist ein **Anzeige-Cache**
  (`frontend/src/lib/account-cache.ts`).
- **Kontaktdaten kommen aus dem ERP** (`GET /api/v1/public/contact`, Gesellschaft zum Land
  des Besuchers über `sites.company_for_country`, sonst der Betreiber). Eine Telefonnummer
  für alles, keine Öffnungszeiten.
- **Das Formular** (`POST /api/v1/contact`) wird eine offene Nachricht im Postfach der
  Gesellschaft zum Besucherland, **Betreff immer «Anfrage»** (`inquiry.SUBJECT`; offen je Person, die
  Bestätigung trägt «Danke für Ihre Anfrage»); E-Mail Pflicht, Anhänge nur Bilder.
  **Spam erzeugt nichts**: Honigtopf, Mindestzeit, 5/h je Absender – und dann **liest die KI**
  (`services/spam`, schnelles Modell; davor die feste Regel `spam.seen`: **wer schon aussortiert ist, bleibt es** – gleiche E-Mail oder gleicher Name mit gleicher Firma, ohne «Kein Spam»): Spam wird **aussortiert** (`inquiry.held` im Log, keine Person,
  keine Nachricht, keine Bestätigung) und steht an der Gesellschaft im Abschnitt «Verlauf» unter
  «Aussortiert» und in «zu tun», bis jemand «Kein Spam» (wird angelegt wie eben gekommen, samt
  Bestätigung) oder «Spam» wählt – je Anfrage genau ein Entscheid (`ix_log_inquiry_decided`).
  **Je Absender eine Karte und eine Aufgabe** (`spam.sender`: Name + Firma, ohne Firma die E-Mail);
  **«Spam» gilt für den Absender** – alle seine offenen Anfragen, und was danach von ihm kommt,
  verwirft der Eingang still (`inquiry.discarded` mit `auto`, nur im Log); ebenso gilt «Kein Spam» für den Absender (alle seine aussortierten Anfragen; wer danach wieder aussortiert wird, steht neu da). Ohne KI
  geht jede Anfrage durch. Bei einem
  Tippfehler in der Domain eines grossen Anbieters fragt es «Meinten Sie …@gmail.com?»
  (`src/lib/mail-typo.mjs`, nur ein Hinweis).
  Gespeichert wird vor jedem Versand; geht das nicht → 503, die Seite zeigt Telefon und
  mailto (an die ERP-Adresse). Das Vokabular ist generiert (`scripts/export-erp.mjs` →
  `backend/app/assets/website_contact.json`).
- **Mehrsprachig – Deutsch ist die Quelle** (Entscheid 136, `src/config/languages.mjs`,
  `src/i18n/README.md`): **jeder Text der Website geht durch `t()`** (`src/i18n/t.mjs`; der deutsche
  Text ist der Schlüssel, das Wörterbuch je Sprache `src/i18n/<sprache>/*.json`), jede Sprache hat
  eigene Adressen `/<sprache>/…` (`pfade.json`), Ratgeber je Sprache `content/ratgeber/<sprache>/`.
  Gebaut wird je Sprache ein Durchlauf (`scripts/languages.mjs`), zusammengeführt in `dist/`.
  **Wer einen Text der Website ändert oder hinzufügt, übersetzt ihn im selben Zug in jede gebaute
  Sprache** – sonst bricht der Build ab (fehlt · verwaist · Werte · Pfad · Ratgeber, `npm run sprachen`),
  und `check-site` findet Deutsch, das an `t()` vorbeigeht. **Der Server spricht die Sprache der
  Seite** (`?lang=` an Formular und Newsletter, Wörter je Sprache in `website_contact.json` →
  `services/inquiry.words`): Meldungen, Bestätigungen, Danke-Seiten und der Wortlaut der Einwilligung
  in der Sprache, in der zugestimmt wurde; die eine 404-Seite wechselt unter `/<sprache>/…`.
  **Konto und Anmeldung folgen** (Kunden sehen sie): die Website verlinkt sie mit `?lang=`, sie zeigen
  Kopf, Fuss und Texte in der Sprache, die Anmeldemail ebenso (`frontend/CLAUDE.md`, `lib/lang.ts`);
  das ERP bleibt deutsch.
  Französisch, Englisch, Italienisch: `live` (gegengelesen und freigegeben November 2026; hreflang
  nur auf indexierten Seiten, die Organisation ist im JSON-LD EINE für alle Sprachen).
- **Suchmaschinen – eine Regel: was nicht in den Index soll, trägt `noindex`; robots.txt sperrt nur
  `/api/`** (eine gesperrte Seite kann Google nicht lesen, also auch ihr `noindex` nicht). Produktion
  `live` (indexierbar, Sitemap); Staging ganz `noindex` (X-Robots-Tag auf jeder Antwort, Meta auf jeder
  Seite). Der Kundenbereich (`/erp`, `/konto`, `/login`, `/abmelden`, `/dokument`, `site.noindexPages`)
  trägt überall den Kopf `noindex` (`firebase.json`, Wächter `seo.test.mjs`, `check-site`).
- **Jede Seite steht in `website/src/lib/pages.ts`** oder trägt `noindex`; `check-site.mjs`
  prüft Links, JSON-LD, Sitemap, Weiterleitungen alter hs-steiner.ch-Pfade, Budget.

## Sicherheit und Datenschutz
**Gebaut:** HTTPS/HSTS, CSP und Security-Header (`firebase.json`; Google nur mit den genauen
Adressen – Anmeldung, Karten; `connect-src` nennt den eigenen Cloud-Run-Dienst genau, der Deploy
setzt ihn statt `*.a.run.app` ein – dort läuft das Gespräch mit der KI live; `unsafe-inline`/
`unsafe-eval` bleiben, solange Next-Export, Google Maps und der Scanner sie brauchen); Firebase-Anmeldung,
Passkeys serverseitig (`services/passkey.py`); Secrets nur im Google Secret Manager. **Jede
Änderung** steht im Log (`log`, von der Datenbank selbst geschrieben, mit Handelndem und
Vorgang), jeder KI-Aufruf auch (`ai.call`, Handelnder `ai` im Namen der Person); geöffnete
Dokumente (`document.read`, `document.viewed`) ebenso. Das Log ist
unveränderlich und je Tag versiegelt; Schwärzen (Datenschutz) nur über `log.redact`. Hochgeladene Dateien, die nicht Bild oder PDF sind, kommen mit
`Content-Security-Policy: sandbox`.
**Vorgemerkt, nicht gebaut:** TOTP-MFA für Admins, Session-Timeout, Brute-Force-Sperre.
CH DSG + DSGVO: **keine Cookies, kein Einwilligungs-Dialog**; die **eigene Statistik der Website**
speichert keine IP und legt nichts auf dem Gerät ab (siehe «Website-Statistik»). Buchungsbelege unveränderlich (10 Jahre).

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
6. **CLAUDE.md beschreibt nur den Ist-Stand.** Nach einer Runde wird der Stand hier
   nachgezogen; der **Rundenbericht** (was, warum, gemessen, verworfen) gehört als
   `docs/history/<JJJJ-MM-TT>-<thema>.md` nach `docs/history/`, nie hierher.
7. **Zwei Stufen, ein Weg nach oben** (entschieden 21.11.2026): `develop` = **Staging**
   (inexxio-dev, jeder Push), `main` = **Produktion** (inexxio-prod). Ein **Release** ist ein Pull
   Request `develop` → `main`, eröffnet erst, wenn ein Stand live gehen soll, gemergt **nur mit
   Freigabe des Inhabers**, danach noch einmal die Freigabe im Environment `production`. Nie direkt
   auf `main` committen; kein PR, der offen liegen bleibt. **Ein Release = ein Lauf in Actions**
   («Deploy → Production»). `develop` bleibt nach dem Merge bestehen (GitHub löscht ihn nicht mehr,
   «Automatically delete head branches» ist aus, 28.11.2026); nach dem Release nichts auf `develop`
   schieben, nur um ihn nachzuziehen – sonst liefe Dev noch einmal mit demselben Stand.
8. **Website: jede Sprache mitdenken** – eine Änderung an einem Text der Website ist erst fertig,
   wenn sie in jeder gebauten Sprache (`website/src/config/languages.mjs`) nachgezogen ist (Glossar
   und Regeln: `website/src/i18n/README.md`); der Build erzwingt es.
9. **Rollback-Punkte als Commit-Hash nennen** – Git-Tags lassen sich aus der
   Cloud-Umgebung nicht pushen und sind auf dem Remote nicht nachweisbar.

## Lokale Entwicklung
```bash
# Backend
cd backend && pip install --require-hashes -r requirements.lock
uvicorn app.main:app --reload --port 8000

# Website, danach Frontend (ohne Website-Build sind Kopf/Fuss Platzhalter)
cd website && npm install && npm run build
cd frontend && npm install && npm run dev

# Datenbank
createdb inexxio_local
cd backend && alembic upgrade head
```

## Deployment
- **Ein Ablauf** `.github/workflows/deploy.yml` (Gate **und** Build von Website + Frontend als
  Artefakt **gleichzeitig** → erst wenn beide grün: Backend nach Cloud Run + `check-schema.sh` →
  Hosting genau dieses Artefakts); `deploy-dev.yml` und `deploy-prod.yml` rufen ihn nur mit den
  Werten ihrer Umgebung auf (Prod nach der Freigabe). Die umgerechneten Bilder der Website liegen
  im Zwischenspeicher (`actions/cache`, `website/node_modules/.astro`). Rund 4–5 Minuten.
- **Staging (Dev)**: Push auf `develop`. Cloud Run `inexxio-backend-dev` (europe-west6, min 0 / max 2),
  Firebase Hosting `inexxio-dev` → https://inexxio-dev.web.app; nie indexiert (X-Robots-Tag).
- **Produktion (Prod)**: Release-PR `develop` → `main` (Regel 7), dann manuelle Freigabe (Environment `production`); setzt den
  `/api/**`-Rewrite per `jq` auf den Prod-Dienst und bricht sonst ab (min 0 / max 2 bis zum
  Go-live; mehr Instanzen erst ab Cloud SQL `db-g1-small`).
- Erster Besuch nach einem Deploy: einmal Hard-Refresh (Ctrl+Shift+R).

## Status (Stand Dezember 2026) – aktuell halten
Phase 1 · Deployment develop → https://inexxio-dev.web.app

**Was heute steht** (Einzelheiten in den Abschnitten oben)
- **Website** INEXXIO (ehemals HS Steiner) in Gestaltung v4 (Glas-Kopf, Bühne mit Video), in
  Produktion **live** unter https://inexxio.com (seit 23.11.2026, Suchmaschinen erlaubt); Staging
  bleibt `preview` (noindex). Was noch aussen zu tun ist: `website/START.md`.
- **Anmeldung** (Magic Link · Google · Passkeys) als Pop-up bzw. `/login?from=…` – danach nie
  auf «/», sondern `?from=` oder der Startplatz der Rolle; das Pop-up ist Glas. **Der Anmeldelink
  kommt im Kleid des Hauses** (`services/login_link`, `POST /api/v1/auth/link`: Link von Firebase,
  Mail aus dem Postfach der Gesellschaft in der einen Vorlage); ohne Postfach schickt ihn Firebase. **Konto**: EINE Seite
  im Stil der Website (der Name als grosses Wort im Kopf, Sprungleiste, Person · Adressen · Firma ·
  Newsletter · Sicherheit; Auto-Save, Adressen, Firma und Passkeys als Karten). **Anmelde-E-Mail
  ändern**: Server prüft (`people.email_problem`), Firebase schickt den Link an die neue Adresse
  (`verifyBeforeUpdateEmail`), das Profil übernimmt sie aus dem nächsten Token. **Jede Telefonnummer
  ist international** («+41 52 378 22 47»): wo sie eingetippt wird (Konto, ERP, Gesellschaft, Formular,
  Adresse) speichert der Server sie so (`services/phone.tidy`, EINE Stelle), überall wird sie so gezeigt
  (Website, Mails, Papiere, ERP); bestehende Nummern zog Migration 190 nach.
- **Verlauf** an jedem Datensatz (Nachrichten, Notizen, Dokumente, Änderungen aus dem Log – in
  Seiten); Notiz an jedem Datensatz (ohne eigene Eingabe ausser an der Person).
- **ERP-Feed** (Master-Detail, eine Route `/erp`): Benutzer · Artikel · Aufträge · Instanzen
  · Unternehmen · Dokumente; Objektnummer, QR-Etikett und Kamera-Scan an jedem Datensatz. **Jeder
  Datensatz ist EINE Seite** (keine Reiter, mittig die Sprungleiste, `detail-frame.RecordPane`; ein Sprung
  bewegt nur die Fläche, die Überschrift landet 56 px unter der Leiste wie die erste in Ruhe). Ist
  nichts geöffnet, steht dort **unsere Haltung** («Qualität in allem, was wir tun.» als Bühne mit
  Funktioniert · Einfach · Günstig – `components/erp/haltung.tsx`; am Handy oben in der Liste, alle drei auf einmal).
- **Artikel** mit Spezifikation, Bestand in drei Ebenen, Reihe und gemeldeter Stückliste.
- **Wiederkehrende Aufträge**: die Schlaufe im Entwurf (Karte «Wiederholen» unter dem Ende, Linie
  links zurück zum Start), Nachfolger im Takt, Zahlung mit stiller Zusage, «zu tun», Beenden.
- **Prozess** mit fünf Modulen, Abweichungen, Prozessbild als Graph aus dem Log
  (`services/flow.py`) und Modul-Protokoll.
- **Beleg** (Modul «Zahlung») vollständig nach MWSTG Art. 26, Incoterms 2020, Gutschriften,
  Bezahlkarte, Swiss QR-Rechnung; Stücke ziehen von selbst weiter, am Ziel «Verkauft»; jedes
  Papier als Dokument (A4-HTML, AGB als letzte Seiten), vorher als Vorschau, per Mail mit Link
  auf die eine Dokumentseite `/dokument` (annehmen, ablehnen, bezahlen); Zahlungen-Liste an Person und
  Gesellschaft.
- **Lohn** im Personendatensatz, im Konto und an der Gesellschaft (siehe «Lohn»): Anstellung,
  Personalangaben, Lohn-Sätze, Arbeitsvertrag; Lohnlauf mit Zahlungsdatei und Quellensteuer; Zeit im
  Lohn; Austritt (Kündigung, Austrittstag, Schlussabrechnung, Aufgaben, Zeugnis) und Jahresende
  (Lohnausweis, Jahreslisten).
- **Zeiterfassung** im Personendatensatz: Wischknopf, Stundenkonto und Ferien in Stunden,
  Monat und Tag mit «Erfassen», Verträge und Buchungen (Admin), Feiertage mit Vorschlag
  (OpenHolidays) an der Gesellschaft, «zu tun» am Symbol.
- **Unternehmen** (eigene Gesellschaften mit Gebietskarte und Postfach, ein Betreiber;
  fremde Firmen als Identität) und **CRM** mit Kommunikation und Gmail; Versandarten Mail ·
  Rundschreiben · Newsletter, Einwilligung als Nachweis.
- **Dokumente** (`docs/dokumente.md`): eine Ablage für jede Datei; Entwurf mit Scannen
  (Blatterkennung, mehrere Seiten → PDF) · Datei · Verfassen (KI); Lesen (jedes Feld einer Anforderung mit seinem Leser: Datum,
  Betrag, MWST-Nr. in der Form der Maske, `reading.clean`), **jede Seite eines PDF als Text** (der
  Takt schreibt Seite für Seite ab, `services/pages`; die KI liest jede Seite über
  `GET …/documents/{nr}/pages/{n}`, auch eine, die noch fehlt), Stichworte und
  Zuordnung durch die KI als Vorschlag; Pflichtfelder in Zahlung, Zeiterfassung, Datenerfassung
  und Gesellschaft; Senden je Empfänger mit Link ohne Ablauf, Unterschreiben auf `/dokument` (gebeten
  wird erst beim Senden; gezeichnet oder mit der **hinterlegten Unterschrift** der
  angemeldeten Person – sie gehört ihr wie der Passkey, im Konto unter «Sicherheit»).
  **3D-Modell (STEP)** ist ein gewöhnliches Dokument (Art «3D-Modell», Sorte `model/step` an den
  ersten Bytes): der Betrachter (`components/erp/model-view`) zeichnet den Körper im Browser
  (OpenCascade) mit Hüllmass; **die Masse liest EIN Leser am Server** (`domain/step`, AP242-PMI:
  feste Kennung aus dem CAD, Art, Wert, Toleranz, Grafik – Einheit am Wert gelesen, alles mm;
  `GET …/documents/{nr}/model`, im Entwurf `POST …/documents/model`); ein Mass ist im Modell und
  in der Liste anklickbar. **Die KI liest nie die rohe Datei**, nur die Zusammenfassung
  (`step.summary`: Teil, Teile, Masse, weitere Angaben). **Onshape** ist ein Feld der
  Spezifikation im Artikel-Entwurf («+ Feld hinzufügen», kein eigener Knopf – `components/erp/onshape-field`,
  `services/onshape`): Link des Part Studios → Version (neueste; eine Version ändert sich nie) und
  Teil → «Übernehmen»: Name (wenn leer), Hüllmass als Abmessungen, Material; das Gewicht nur
  angekreuzt (ohne Material in Onshape keins). **Das 3D-Modell (STEP, AP242) wird sofort ein Dokument**
  (ohne Referenz, dieselbe Datei = dasselbe Dokument) – so ist es im Entwurf schon Unterlage eines
  Schritts; mit der Freigabe hängt es am Artikel (verworfen: «ohne Referenz» in «zu tun»). Ein Link
  auf eine Baugruppe oder einen anderen Reiter bekommt einen Satz (`onshape._part_studio`); echte
  Baugruppen übernehmen ist ein eigenes, nahes Projekt. **Einen CAD-Link gibt es nicht**: die
  Verbindung steht im Log (`onshape.linked` mit Version), am Artikel «In Onshape öffnen» auf genau
  diese Version (`onshape.opening`).
  **Nach der Freigabe geht die Artikelnummer ans Teil in Onshape** («Part number», im Arbeitsstand –
  eine Version ändert sich nie; Ereignisse `onshape.linked` · `onshape.numbered`); scheitert es, ist es
  eine Aufgabe für die Person, die freigab (`tasks._onshape`), mit «Nochmal» unter «In Onshape öffnen». Die KI
  kennt die Onshape-Routen nicht (`handgriff`).
- **Der Assistent** (Bauplan-Phasen 3–5): das «+» als Gespräch wie bei Claude (Schreiben, Aufnehmen im
  Feld, Foto, Datei, Stecknadel; auch auf der Website für Personal); die Antwort live, Wort für
  Wort, als Markdown; Diktieren ins Feld mit Auto-Stopp nach 30 s Stille; die KI bereitet Vorschläge vor – alles, was das ERP kann, mit Probelauf; im Gespräch nur
  «Öffnen», übernommen nur von der Person am Datensatz, genau einmal; Vorschläge aus Mails am
  Datensatz; «Auf einen Blick» mit dem Wissen, das jetzt zählt (auf Bedarf); im Wissen
  suchen nach Bedeutung; Deckel in Franken (siehe «Der Assistent»); Rückmeldungen zur Software
  als Notiz an der Betreiber-Gesellschaft («ERP» bzw. «Website» in der Zeile «Stelle»); **Claude über MCP** (lesen, vorbereiten) für
  jeden Claude-Client der Person.
- **Website-Statistik** (eigene, ohne Cookies und ohne IP) im Abschnitt «Website» am Betreiber:
  was Anfragen bringt, Quellen inkl. KI-Assistenten, Karte, Seiten, die Anfragen.
- **Speichern an einer Stelle**: jede Anfrage speichert einmal, am Ende (`core/database.get_db`,
  ganz oder gar nicht); was nach aussen geht (Mails, Dateien, Zahlung, KI), geschieht erst danach
  bzw. nie in einem Probelauf (`core/outside`).

**Nicht vorhanden** (entfernt, nicht abgeschaltet – `docs/attic.md`): Shop, Module
Beschaffen/Verkauf/Ausliefern, «Zahlung (alt)», das alte Dokumentmodul (neu gebaut, siehe
oben), der alte KI-Assistent (neu gebaut als «Der Assistent»), Versand-Anbindung, Ereignis-Strom, Feature-Schalter, Kontotyp,
Plausible (ersetzt durch die eigene Statistik). Nie gebaut: Typesense-Suche, Buchhaltung, HR.

**Offen**
- Prozess-Module nach Bedarf; ein Wiederaufbau beginnt bei der Modellfrage in
  `docs/attic.md`, nicht bei der alten Datei.
- Newsletter-Versand über einen Dienst (heute Gmail, 20 je Abgleich), Rückläufer;
  Google Workspace, zentrale Gmail-Signatur, persönliche Postfächer – verschoben.
- Zeiterfassung: Export für die Lohnbuchhaltung, Schichtpläne (`docs/zeiterfassung-spezifikation.md` §12).
- Dokumente: automatische Freigabe einzelner Papiere (nicht gebaut – heute gibt jedes ein Mensch frei); Zugriff von
  aussen auf Dokumente (heute nur über einen Link).
- Der Assistent: Lektionen (ab ~100 Fällen) · «Notiz gehört woandershin» als Handlung
  (`docs/attic.md`) · Massenänderungen
  (eine eigene Handlung im ERP, dann kann die KI sie) · Schwärzen der Bedeutungs-Zahlen.
- Bewusst offen: Werkzeug-/Prüfmittel-Nachweis (`SYSTEM_LOGIC.md` §5.9), Shop
  (`docs/backlog.md`), offene-Posten-Liste je Partner, TOTP-MFA.

## Phasenplan
| Phase | Zeitraum | Inhalt |
|-------|----------|--------|
| 1 – Fundament | Mt. 1–5 | Google Cloud, Firebase Auth, Website, ERP Kern |
| 2 – Kernprozesse | Mt. 6–10 | Einkauf + Lieferantenportal, Produktion, Verkauf + Kundenportal, Stripe |
| 3 – Erweiterungen | Mt. 11–16 | NCR/8D, CAPA, Audit, Risiko, ISO 9001, HR, Buchhaltung |
| 4 – KI & Auto | Mt. 17–22 | Bestellvorschlag KI, Semantische Suche, OCR |
| 5 – Advanced | Mt. 23+ | Bexio-Integration, Onshape API, ISO 14001 |
