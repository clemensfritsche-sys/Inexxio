# INEXXIO – Enterprise Central System

> **Diese Datei beschreibt den IST-STAND – sonst nichts.** Wie das System so geworden ist
> (die Runden, Testnotizen, Messungen, verworfenen Anläufe), steht in
> **`docs/history/2026-10-claude-md-chronik.md`** (die frühere CLAUDE.md, wörtlich).
> **Ein Rundenbericht gehört nach `docs/history/`, nicht in CLAUDE.md.**
>
> **Der Kern ist im Neubau** (Prozess, Artikel, Stück, Auftrag, Geld): Zielbild
> `docs/konzept/neubau/zielbild-fassung-9.md` (verbindlich), gebaut in Etappen nach
> `docs/konzept/neubau/bauplan.md` (E0 Vorarbeiten und E1 «Alter Kern weg» sind gebaut).
>
> **Lesereihenfolge:** `CLAUDE.md` (Kontext, Regeln, was gebaut ist) → `PROCESS_CORE.md`
> (Verweis auf das Zielbild, was davon gebaut ist) → `SYSTEM_LOGIC.md` (Regeln R1–R84 und Tore
> T1–T13 mit Stand – das Soll der Tests) → `docs/attic.md` (was entfernt ist und
> welche Entscheidung darin steckt) → `docs/history/` (warum es so wurde). Dazu
> `backend/CLAUDE.md`, `frontend/CLAUDE.md`, `website/WEBSITE_PLAN.md` für die Teilprojekte.
> Anforderungen (Zielbild, mit Kopfstatus): `docs/Lastenheft_v1.0.md`.
> **Entscheide des Inhabers** (bleibt so · wird umgesetzt · offen): `docs/aenderungsakte.md`.

## Was ist Inexxio?
Zentrales Unternehmenssystem für ein produzierendes Schweizer KMU (GmbH, Maschinenbau,
ca. 10 Mitarbeitende, ca. 1'000 Artikel). Ziel ist Website + ERP + Buchhaltung + HR +
Qualitätsmanagement; **gebaut sind heute das Fundament, das
CRM mit Kommunikation, die Zeiterfassung, die Dokumente (eine Ablage) und die öffentliche
Website** (siehe «Status»); der Kern (Prozess, Artikel, Stück, Auftrag, Geld) wird neu gebaut.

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
Zahlung:   Stripe Embedded Checkout (services/stripe_pay): «Mit Karte bezahlen» auf /dokument
           einer offenen Rechnung setzt das Zahlfeld auf unsere Seite (Stripe.js erst beim Klick); gebucht wird nur durch den Webhook (checkout.session.completed,
           signaturgeprüft, genau einmal über payments.record; danach genau eine Zahlungsbestätigung
           über payments.confirm (dieselbe Stelle wie «Bestätigung senden» im ERP); docs/stripe-setup.md). Schlüssel eingeschränkt (rk_…).
           «Mit Karte erstatten» im ERP (stripe_pay.card_refund: Refund API, Idempotency-Key je
           Dialog; money.refund_requested VOR dem Aufruf in eigener, sofort gespeicherter Sitzung, danach
           money.refund_sent bzw. money.refund_failed; höchstens der Rest DIESER Zahlung,
           payments.card_left – gebucht nur durch charge.refunded). Bankdatei
           camt.054/053 (domain/camt, services/bank_file) ordnet Gutschriften über die Referenz zu,
           Belastungen nur über die Zahlungsreferenz der Lieferantenrechnung (E6-3)
E-Mail:    Gmail API – je eigener Gesellschaft ein Postfach, Abgleich + Versand.
           OPTIONAL: ohne OAuth-Client wird eine Mail nur erfasst (docs/gmail-setup.md)
KI:        Claude API (Anthropic SDK) – EINE Tür services/ai.py: Lesen (Haiku 5.5),
           Verfassen, Gespräch (Sonnet 5.5, mit Werkzeugen), Spam-Prüfung (Haiku 5.5), Deckel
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
           Manager). services/onshape liest ein Teil und holt seine STEP-Datei
           (GET /erp/onshape · POST /erp/onshape/step); am Artikel (E8): Teil wählen, «STEP holen»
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
│                       same-code.mjs (hat sich nur Text geändert, nie Code? – Prüfung für
│                       Arbeiten an Kommentaren)
└── docs/             ← adr/ (gültige, mit Kopfstatus; historische in history/adr/) · attic.md · backlog.md (offen, auch die Befunde)
                         · design-system/ (README = Regeln, reference/assets/logo) · konzept/neubau/ (Zielbild, Bauplan) · gmail-setup.md · stripe-setup.md
                         · passkeys.md · dokumente.md · verfahrensdokumentation.md (wie gebucht wird, GeBüV) · history/
```
Messwerkzeug: `backend/scripts/deadcode.py` – «was liest eigentlich niemand mehr?» für
Backend und Frontend (Erreichbarkeit + Exporte ohne Leser).

## Datenmodell (gültig)

**Der Kern ist im Neubau** (Prozess, Artikel, Stück, Auftrag, Geld): verbindlich ist das Zielbild
`docs/konzept/neubau/zielbild-fassung-9.md`, gebaut wird nach `docs/konzept/neubau/bauplan.md`; was davon
steht, sagen `PROCESS_CORE.md` und `SYSTEM_LOGIC.md`. **Gebaut sind E2 «Rechnung stellen», E3 «Geld kommt herein», E4 «Offerte, Zusage, Anzahlung, Schlussrechnung», E5a «Korrigieren und mahnen», E5b-1 «Währung und Kurs», E5b-2 «Zoll, Proforma, Ausfuhrnachweis», E6-1 «Lieferantenrechnung», E6-2 «Einfuhr, Bezugsteuer, Einstand», E6-3 «Belastungen aus der Bankdatei», E7 «Lohn als Geldereignis», E8 «Artikel mit Fassung», E9 «Stück, Ort, Lager», E10a «Schritte, Aufgaben, Zeit, Jetzt», E10b «aufbrauchen bis Auftrag, Jahresstunden, Garantieverlängerung», E11 «Prüfen», E12 «Womit» E13 «Schluss als Tor», E14 «Termine, Fristen, Kosten» und E15 «Wiederholung: Lieferabo und Miete»** (E15: **ein Auftrag wiederholt sich** (Takt, erster Termin, bis; `order_loops` append-only, je Termin genau ein Auftrag, die Zusage des ersten trägt die Kette); der nächste entsteht im Takt so früh, wie die letzten Läufe wirklich dauerten plus eine Woche (`domain/loop.RESERVE`), nie ein gepflegtes Feld; fehlt Ware, wartet er, und am Artikel steht früh genug «bestellen» oder «produzieren» mit «Bestellt» und Menge – daraus lernt das ERP die Lieferzeit; **mit einer Position «Vermietung» ist der Auftrag der Mietvertrag**: je Zeitraum ein Auftrag ohne Schritte nur mit der Rechnung, das Gerät heisst «vermietet» (abgeleitet, ohne Gewährleistung), Ende nur am Ende eines Zeitraums; Aufgaben `article-supply` · `loop-missed` · `loop-stop` (ab der 2., Miete ab der 3. Mahnung) · `loop-return`; jede Rechnung gibt ein Mensch frei – `services/loops` · `leadtime` · `supply`, Migration 241; E14: **Termin je Schritt** mit freiwilligen Namen (`step_dates` append-only), **die Woche** unter «Jetzt» – Warnungen (doppelt belegt, abwesend, ohne Nachweis, Betriebsmittel), nie eine Sperre; «Fertig bis» vorbei → Aufgabe `order-due:<Auftrag>`; **Fristen** aus `documents.valid_until` (je Ding und Art das längste, Vorlauf und Vorlage am Artikel, Aufgabe `deadline:<Dokument>:<Ding>`, «Starten» füllt den Auftrag vor und greift das Stück, «Nicht mehr erinnern» mit Grund nur für dieses Datum), Vorschlag aus dem Prüfintervall (Monate oder Zählerstand); **«Gehört zu»** jederzeit änderbar, ohne Kreis, Stunden und Kosten rechnen hinauf; **Ausbau** als Start «Aus einem Stück» (`piece_removals`; ein ganzes Stück behält seine Nummer, das Eigentum folgt dem Gerät); **die Anlage am Stück** (`piece_assets`: linear, höchstens der halbe Satz des Merkblatts der ESTV, gebucht mit «abgeschlossen bis» als `depreciation`); **Kosten nur für den Admin** – Arbeitssatz = Lohnkosten ÷ gestempelte Stunden der letzten 12 Monate, je Auftrag Preis − Material − Fremdleistungen − Arbeit, je Gesellschaft die Stunden im Jahr, eine Lücke wird genannt, nie 0 – `services/planning` · `deadlines` · `removals` · `assets` · `costing`, Migration 240; E13: **der Schluss je Stück** – gute nach der Vorlage «ins Lager» oder «zum Kunden» (`content.finish.good`, Pflichtwahl), gesperrte «bleibt» oder «zurück zum Kunden»; hinaus nur durch und gut (T6), nie gesperrt (T5), nie eine gesperrte oder noch nicht gültige Fassung (T10, auch beim Greifen und Entnehmen); `order_finishes` append-only, Zurücknehmen mit Grund, Aufgabe `finish:<Auftrag>` (Lager, Teil `schluss`); **Papiere** Lieferschein (`order.delivery`), Prüfprotokoll (`order.protocol`), Konformitätserklärung am Stück (`piece.conformity`, siehe «Konformität», unterschrieben von der hinterlegten Person der Gesellschaft, sonst dem Admin; ein Ja/Nein-Prüfpunkt kann sie verlangen, `paper_if`); **Positionen tragen Stücke** (`voucher_line_pieces`, Schlussrechnung nur über abgeschlossene gute Stücke, T7); **Nachweis einer Fähigkeit** (`company_settings.proof_skills`, `documents.valid_until`: ohne gültigen Nachweis kein Angebot der Aufgabe, eine Antwort trotzdem ist ein Befund, der den Schluss bis zur Bestätigung hält, `services/proofs`); **Garantie am Stück** (Lieferdatum, Gewährleistung bis, Garantie bis, Garantiefall `claim_piece` an der Position, Liste je Jahr an der Gesellschaft); **«Abteilen»** am Stück (`pieces.split`) – `services/finish` · `finish_papers`, Migration 239, `PROCESS_CORE.md`; E12: **«Womit» am Schritt** der Vorlage – Material mit Menge je Stück, ein Betriebsmittel ohne (`content.steps.<i>.uses`, `domain/uses`, beim Freigeben geprüft `uses.assert_release`); jedes «erledigt» nimmt aus **gescannten** Stücken (ohne Scan mit Grund; ein Betriebsmittel ist vorbelegt, wenn es genau eines gibt), als Tatsache in `step_uses` (append-only, gilt mit ihrem «erledigt», zurückgenommen ist das Material wieder da); **der Rest bleibt im Stück** – abgeleitet `pieces.taken`, bei 0 «aufgebraucht» (R11); fehlt Material, weist es ab mit der Zeile «gebraucht | frei | fehlt» (R39), die ältesten schlägt der Server vor (R40, «am Ort» = frei bei uns oder im Auftrag gegriffen); ein Betriebsmittel wird belegt, nie verbraucht (R18); **wechselt das Eigentum** (R16): unser Material im Stück des Kunden hält bei «Rechnung am Schluss» die Schlussrechnung, bis je Entnahme «Verrechnen» (Position, vorbelegt mit dem Einstand, R72) oder «Im Preis enthalten» entschieden ist – bei Offerte und ohne Rechnung keine Frage –, Material des Kunden in unserem Stück ist immer eine Aufgabe für das Büro (`material:<Auftrag>`: «Anrechnen» mit Minus oder «Beigestellt»), gespeichert in `order_deviations.use_id`; am Stück «Steckt in», «Enthält», «Wo steckt das Los» – `services/uses`, Migration 238, `PROCESS_CORE.md`; E11: **Prüfpunkte am Schritt** der Vorlage – Frage, Form Ja/Nein · Zahl · Text · Foto · Unterschrift, Soll mit Toleranz, wer prüft (wer es macht · jemand anderes, am Foto erlaubt), wenn nicht gut (nacharbeiten höchstens n-mal · sperren), am Los n Werte (Stichprobe) – `domain/checks`; erledigt nur mit den Antworten (`check_answers`, append-only, Berichtigen mit Grund), nicht gut → «Nacharbeit k von n» bzw. das Stück gesperrt (T4); **die zweite Person** (T3: eine Fähigkeit aus «Wer» oder der Admin, nie wer es machte; Aufgabe `check:<Auftrag>:<n>`); **Abweichungen** mit Grund und Namen (`order_deviations`, append-only: vor der Prüfung gemacht · Prüfpunkt weggelassen · nicht nötig mit Prüfpunkten – beides gilt erst mit der zweiten Person, T8 – · anders gemacht mit «Verrechnen?» → Position, 0 = Kulanz); **die Fassung einer Vorlage, die Prüfpunkte ändert, gilt erst mit der zweiten Person** (T9, `templates.confirm`), eine neuere gültige Fassung erscheint am Auftrag als Vorschlag – übernehmen nur vor dem ersten «erledigt», sonst behalten mit Grund (R24) – `services/checking`, Migration 237, `PROCESS_CORE.md`; E10b: «aufbrauchen, bis Auftrag N fertig ist» (`articles.use_up_order_problem`, abgeleitet über `steps.finished`), die Stunden je Auftrag auch für ein Jahr (`task_time.year`, `?year=`), die **Garantieverlängerung** als Position mit Stück und Monaten – nur mit dem Stück im selben Auftrag, nur CH und LI, immer 8.1 % (`domain/warranty.extension_problem`, `money.extension_problem`, Migration 236, Änderungsakte U41); die Garantie selbst mit E13; E10a: **die Vorlage mit Start** – ohne Stück · neue Stücke (am Auftrag Artikel und Anzahl, `pieces.receive` mit Herkunft «gemacht») · vorhandene Stücke – **und Schritten** (Was, Text, Wer = Fähigkeiten, Wo, immer · manchmal, `domain/template`); am Auftrag je Stück der Reihe nach «‹Schritt› erledigen» mit Scan oder ohne Scan mit Grund (bei Rückverfolgung), «Nicht nötig» an «manchmal» mit Grund, Zurücknehmen (60 s ohne Grund, sonst mit), alles als Tatsache in `step_facts` (append-only), «fertig» abgeleitet (`domain/steps` – nicht `domain/step`, der STEP-Leser); **je Auftrag und Schritt EINE Aufgabe** `step:<Auftrag>:<n>` (eine Fähigkeit aus «Wer» genügt, T2 hält sie zurück), **«Nehmen» nur am Datensatz** (R78, `detail-frame.TakeTask`, Wächter `nehmen.test.mjs`); jedes «Nehmen» und «Loslassen» mit Zeitpunkt (`task_takes`) – **die Stunden je Auftrag sind abgeleitet**: jede gestempelte Minute gehört der Aufgabe, die die Person gerade hatte (`domain/steps.assign`, Stempel und Lohn unberührt), am Auftrag und in der Zeitkarte; **«Jetzt»** statt der leeren Seite (meine Aufgabe mit «Loslassen», die nächsten drei, meine Aufträge; ohne Aufgabe die Haltung) – `services/steps` · `task_time` · `now`, Migration 235, `PROCESS_CORE.md`; E9: **das Stück** mit eigener Nummer (R2), entstanden am Artikel – vom Lieferanten mit Los und Zeugnis nach der Rückverfolgung und der Ware-Zeile seiner Lieferantenrechnung (Einstand, `pieces.costs`), vom Kunden (bleibt seins) oder «gefunden» mit Grund –, nur nach einer freigegebenen Fassung, die es trägt (R25, R27); EINE Schreibstelle `pieces.receive` (auch für den Start einer Vorlage, E10); **der Ort** ist ein Zeiger auf einen Halter – ein Stück (Lagerplatz = ein Stück eines Betriebsmittels), eine Person, eine Firma –, ohne Kreis; «frei bei uns» abgeleitet (`domain/piece.state`, R14, R18), gespeichert nur Tatsachen (`pieces` · `piece_moves` · `piece_marks` append-only, verschrottet endgültig per Trigger `piece_final`); im Auftrag greifen und loslassen, nie in zwei laufenden (`order_pieces`, R8), ein gesperrtes nur mit Grund (R17); **Verschrotten ab CHF 500 oder ohne Preis** mit der zweiten Person des Lohns (T12, Papier «Auftrag zum Verschrotten» im Feld `piece.scrap`); Aufgabe «Nachbestellen» (`article-stock:<Artikel>`, Büro) unter dem Mindestbestand; «aufbrauchen» ohne Tag endet als «aufgebraucht», wenn kein Stück der Fassung mehr frei ist; der Scan eines Stücks in einem laufenden Auftrag öffnet den Auftrag; gesucht wird ein Stück über seine Nummer oder Nummer und Name seines Artikels (`pieces.search`, `GET /erp/pieces?for=grip|place`: zum Greifen die freien zuerst, zum Umlagern die Lagerplätze, je mit Zustand, verschrottete nie); das Stück nennt seine Lieferantenrechnung (`PieceOut.bill`) – `services/pieces`, Migration 234, `PROCESS_CORE.md`; E8: der Artikel mit Fassungen `<Nr>-<n>` in derselben Tabelle `versions` wie die Vorlage – Rückverfolgung, sicherheitsrelevant und Reifegrad Pflichtwahl ohne Vorbelegung (R9), Freigabe mit Grund und ohne Lücke (T1), «Passt das neue Teil überall?» (R20: Ja → nächste Fassung, Vorfassung «aufbrauchen» (Tag freiwillig, «spätestens bis») oder «gesperrt»; Nein → ein neuer Artikel – «unsicher» heisst «Nein», der den alten ersetzt, `articles.replaces_object_id`), **die zweite Person** bei sicherheitsrelevant und «Ja» (T9: eine andere interne Person mit «Konstruieren» oder der Admin, nie wer freigab; bis dahin gilt die vorherige – `version_confirmations`), die Spezifikation als Merkmale (Liste, Vorschläge aus den Merkmalen im Gebrauch), der STEP-Abzug aus Onshape je Fassung eingefroren (Feld `article.step`), an jeder Fassung ob die Nummer in Onshape steht (sonst warum, «Nummer nach Onshape» holt nach), Stammdaten (Mindestbestand, Prüfintervall, Vorlauf und Vorlage einer Frist, Garantie – freiwillig und zusätzlich zur gesetzlichen Gewährleistung, beide ab Lieferung bzw. Abnahme, `domain/warranty`), Etikett 62 × 29 mm mit QR «Nr-n» – `services/articles`, `domain/article`, Migration 233, `PROCESS_CORE.md`; E7: siehe «Lohn»; E6-3: die Lieferantenrechnung trägt ihre **Zahlungsreferenz** (`money_events.pay_reference`, QR-Referenz oder `RF…`, kompakt; die KI liest sie im Feld «Zahlungsreferenz», der Code prüft die Prüfziffer – EINE Stelle `domain/pay_reference`, Migration 231); die Bankdatei liest auch **Belastungen** (`camt.debits`, `DBIT`) und zeigt sie als eigene Gruppe «Belastungen»: zugeordnet **nur über die Referenz** (`expenses.bills_by_reference`: genau eine Lieferantenrechnung der Gesellschaft, nie über Betrag oder Name), sonst «ohne Zuordnung» mit Satz – bezahlt wird dann von Hand; gebucht über `payments.record` am Ausgabe-Beleg **an genau die Rechnung der Referenz** (`money_events.pays_id`; eine Zahlung von Hand bleibt der Reihe nach angerechnet), Invariante I38; E6-2: **die Einfuhr** ist ein eigenes Geldereignis `import` aus dem Dokument «Veranlagungsverfügung Einfuhr» (Feld `money.import`, Teil `money:import-<Journalnr>`, danach eingefroren) am Beleg dessen, der sie belastet (Spediteur oder BAZG) – EINE Zeile `import`, Netto 0, Steuer = Einfuhrsteuer, immer CHF (`money.import_rows` ↔ `assert_import`, am Beleg in fremder Währung `expenses.import_problem` am Feld `party`; `POST …/money/imports` an Auftrag und Gesellschaft, an der Gesellschaft mit Kostenart; die KI liest Nummer, Datum und Einfuhrsteuer, `reading.IMPORT_FIELDS`); **die Bezugsteuer** (`acquisition`, Leistung aus dem Ausland) wird nie gespeichert – Steuer 0 an der Zeile, gedruckte Steuer abgewiesen, abgeleitet `money.acquisition_tax` und gezeigt «Bezugsteuer 8.1 % CHF 178.20, gleich hoch als Vorsteuer»; Zahlung und Ausbuchung verteilen je Code über `money.held_tax` (ohne Steuer · ganz Steuer · aus dem Brutto); Lieferant im Ausland: Ware nur `none`, sonst `acquisition` oder `none` (`money.purchase_choices`); **Bezugskosten** (`landed`, nur am Auftrag) und **der Einstand je Ware** – Netto in Franken (Kurs ihrer Rechnung) + Anteil der Bezugskosten aller Lieferanten des Auftrags nach Wert, Rest an die grösste, bei Gleichstand an die erste (`money.landed`, gelesen `expenses.landed_of`, abgeleitet, nie gespeichert; die Einfuhrsteuer nie darin); jede Position kennt ihre Rechnung (`voucher_lines.money_event_id`, Migration 230); Invarianten I36 · I37; E6-1: Geld geht hinaus – der Ausgabe-Beleg (`direction = out`) am Auftrag je Lieferant oder an der eigenen Gesellschaft je Lieferant und **Kostenart** (`domain/cost_kinds`, 15 Arten, vorläufig bis zum Treuhänder, generiert als `vocab.COST_KINDS`); eine Lieferantenrechnung entsteht nur aus einem Dokument der Art «Lieferantenrechnung» (die KI liest Nummer, Datum, Fälligkeit, Betrag, MWST je Satz in `facts`, `reading.BILL_FIELDS`; **der Code rechnet nach** (`domain/bill_reading`, je Satz und gegen das Total, 0.05): geht genau eine Lesart auf, gilt sie, sonst bleibt das Feld leer mit «Bitte prüfen»; Lieferant (MWST-Nummer, dann IBAN früherer Rechnungen, dann exakter Name – nur wenn es genau einer ist, `services/bill_supplier`) und die Kostenart seiner letzten Rechnung sind vorbelegt, die Vorschau steht beim Öffnen da, gebucht wird nie von selbst), Steuer je Satz **wie gedruckt** (Hinweis über 0.05, `money.bill_rows`), Codes `money.PURCHASE_CODES` (Lieferant im Ausland nur «Ohne MWST»), Positionen Ware · Kosten, eine Gutschrift des Lieferanten mit Minus und Grund, Nummer je Gesellschaft und Lieferant einmal (409 `duplicate`), Journal, Periode, Kurs; das Dokument danach eingefroren im Feld `money.bill`; Aufgaben `money-bill:<Dokument>` (ab Dokumenten vom 1.1.2027) und `money-pay:<Geldereignis>`; Zahlung von Hand, Ausbuchung (Skonto), Gegenbuchung über `services/payments` – nie online, nie vor der Rechnung; Teil «Ausgaben» an Auftrag und Gesellschaft, «Offene Lieferantenrechnungen» – `services/expenses`, `routers/expenses`, Migration 229, Invarianten I34 · I35; E5b-2: Ware mit Code `export` trägt Zolltarifnummer, Ursprung und – bei Preis 0 – den Zollwert je Einheit (`voucher_lines.hs_code` · `origin` · `customs_value`, `money.customs_problem`; Halt nur an Schlussrechnung und Proforma, am Feld `lines.{i}.…`), jedes Papier mit Export verlangt Lieferbedingung und Ort (`vat_place.incoterm_problem`); **die Proforma** ist eine Rechnung über 0 mit Export: Papier «Proforma-Rechnung» mit «Wert für Zollzwecke», ohne Zahlteil und MWST-Summen, Geldzeile `export` 0.00/0.00, Knopf «Proforma stellen»; die Aufgabe `money-export-proof` kommt auch nach ihr, die KI liest Nummer und Datum der Veranlagungsverfügung (Anforderung `money.export_proof:<Auftrag>`), Invariante I28; dazu der Betrag der Bank in CHF höchstens 10 % neben dem Monatskurs (`money.bank_rate_problem` in `payments.chf_problem`, Feld `chf`) und bar mit CHF die Kursquelle «Kasse» – Migration 228; E5b-1: verkauft wird in CHF oder EUR – vorbelegt aus dem Land der Rechnungsanschrift (`money.sale_currency`), änderbar bis zum ersten Papier (`PUT …/money/currency`, `money.currency_change_problem`); jedes Geldereignis in EUR friert seinen Kurs ein (`rate` · `rate_source` · `rate_date`: Monatsmittel der ESTV aus `fx_rates` – nur der Admin trägt ein, im Teil «Kurse» am Betreiber, `GET · POST /erp/rates`; eine Zahlung mit dem Betrag der Bank in CHF, Pflicht bei Überweisung; die Gutschrift mit dem Kurs ihrer Rechnung, die den Rest nimmt mit dem Rest in Franken – `credits.francs`), jede Geldzeile ihre Franken (`net_chf` · `tax_chf`, kaufmännisch über `money.to_chf`), das Papier «Kurs … CHF/EUR | ESTV-Monatsmittel MM.JJJJ» und «MWST 8.1 % in CHF …»; fehlt der Kurs, hält das Papier mit Satz und der Admin hat die Aufgabe `money-rate:<Währung>:<Monat>`; Bankdatei mit `InstdAmt`, Karte online nur mit dem Kurs des Monats, offene Posten je Währung – `services/fx`, Migration 227, Invarianten I29 · I33; E5a: Gutschrift ganz · je Position · je Satz, Storno mit Stornogebühr – **Rechtsgrund Pflicht, ohne Vorbelegung**: Vergütung mit dem Code der Leistung oder Annullierungsentschädigung ohne MWST und ohne Vermerk (`money.fee_problem` ↔ `assert_fee`, `cancellations.fee_kind`; eine Prüfung der AGB gibt es nicht, Inhaber 20.12.2026) –; eine Gutschrift auf eine Rechnung mit Restbetrag (mehr als `money.TOLERANCE`, `credits.carries_slip`) trägt auf ihrem Papier einen QR-Zahlteil über den neuen offenen Betrag mit der Referenz der Rechnung (`credits.paper`, Betrag aus `reminders.open_after_credit`); `credits.credit_note` baut nur den Satz auf `/dokument` der Rechnung – und nur, solange der offene Rest dem Zahlteil der jüngsten Gutschrift entspricht (sonst «Offen sind noch …» ohne Zahlteil, ohne Zahlteil kein Satz) –, Rückzahlung – Karte ausgelöst im ERP mit «Mit Karte erstatten» (`stripe_pay.card_refund`, Obergrenze ohne ausgelöste `payments.card_refundable`, an der Zahlung «Erstattung ausgelöst, wird gebucht»), gebucht nur über den Webhook `charge.refunded`; an einer Vorauszahlung «Quittung senden» (die Mail mit dem Papier, die Quittung mit MWST gibt es nur bei Vorauszahlung); **an jeder Zahlung und Rückzahlung «Bestätigung senden»** – eine Mail ohne MWST über `outbox` (`payments.confirm` ↔ `confirm_problem`, Ereignis `money.confirmed`, `POST /erp/money/events/{id}/confirm`; die Karte bestätigt von selbst); vor jeder Rechnung je Quittung ein Papier «Gutschrift zur Quittung <Nr> vom <Datum>» mit Netto und Steuer je Satz (`payments.refund`, `money_events.credits_id` → die Zahlung, I32) –, Mahnung 1–3 ohne Gebühr und Zins, Lieferstopp als Hinweis; **Ort der Leistung** (E5 Runde 2 G): Positionsart Ware · Arbeit (der Ort «Wo und woran?» nur mit Auslandsbezug, sonst ein Halt mit Satz am Feld, `vat_place.where_problem`; «Dienstleistung» ist keine Wahl der Bedienung mehr, Migration 226), Lieferbedingung und Montage am Beleg (`PUT …/money/abroad`), Codes nach `domain/vat_place`, Halt mit Satz, Aufgaben `money-register` · `money-export-proof` (`services/place`), Quittung mit Pflichtzeile «Für: … gemäss Offerte <Nr> vom <Datum>», AGB-Vorlage `2027-01-01` mit Ziff. 12.2 (ältere Rechtstexte: Admin-Aufgabe, die neue Vorlage zu übernehmen – `legal.outdated`) – `services/credits`, `reminders`, `place`, Migrationen 222 · 223 · 225, Oberfläche im Abschnitt «Geld» des Auftrags – Stand mit Stufenleiste · «Als Nächstes» mit genau einer Handlung, der Rest unter «Weitere» · Papiere und Zahlungen als Zeitlinie · Positionen · Summen · Bedingungen (`order/order-money.tsx`), `docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`; Offerte mit Zusage oder Ablehnung per Link (oder von Hand, genau eins je Offerte, eine Ablehnung von aussen wird eine offene Nachricht, `offer_rejections`), «gültig bis» mit 14 · 30 · 60 Tagen, die Anzahlung in der Offerte (im Fingerabdruck, vorbelegt in der Anzahlungsrechnung), **die Verrechnung als EINE Frage der Vorlage** (`billing`: keine Rechnung · Rechnung am Schluss · Offerte → Schlussrechnung · Offerte → Anzahlung x % → Schlussrechnung; «Geld vorher» daraus abgeleitet, Tor T2; bei «keine Rechnung» weist T7 jede Rechnung ab – Migration 224), Aufgabe «Schlussrechnung stellen», Anzahlungs-, Teil- und Schlussrechnung mit Abzug je Satz, Eigentumswahl – `services/offers`, `docs/konzept/neubau/e4-offerte-schluss.md`; E3: Zahlung, Ausbuchung je Satz, Überzahlung, Gegenbuchung, Quittung vor der Rechnung, offene Posten, Bankdatei camt.054/053, Karte über Stripe Checkout – `services/payments`, `bank_file`, `docs/konzept/neubau/e3-geld-herein.md`). E2: Vorlage mit
Fassungen (eine neue nur mit einer Änderung, `template.same_problem` ↔ `assert_changed`; `<Nr>-<n>`, `objects.version_nr` – an der Vorlage selbst nur «Fassung n», sonst überall nur «Nr-n»; **der Name gehört zur Fassung**: frei nur vor der ersten, danach nur mit einer neuen, `templates.name_problem` ↔ `assert_name`, `versions.name`), Auftrag (Anlegen = Freigeben, Fassung fest; **für die Firma oder privat** `orders.business`, vorbelegt «Firma», fest ab dem ersten Papier – `money.buyer_problem` ↔ `assert_buyer`, `billing` liest es), Beleg mit Positionen
am Auftrag (Einheit aus der festen Liste `domain/money.UNITS` mit UN/ECE-Code, als Knöpfe), Rechnung (Nummer = Objektnummer des Papiers, Geldereignis mit lückenloser Journalnummer je
Gesellschaft, QR, Mail aus der Eingabe), Perioden («abgeschlossen bis»), Tore `domain/gates` (T1, T7, T13).
**Die Papiere des Geldes** (Inhaber 20.12.2026, Änderungsakte U24, `services/a4`): über der Haarlinie nur das grosse
Wort und «Nr. <Nr> | <Datum>»; unter der Linie zuoberst in den Angaben fett **der rote Faden** (`Doc.refs`: «Auftrag
<Nr>», dazu die angenommene Offerte bzw. bei Quittung und Gutschrift die Rechnung oder Quittung), eine feine Linie,
dann die übrigen Angaben; eine Folgeseite mit nur dem Zahlteil trägt «Nr. | Datum | Auftrag <Nr>». **Jede Rechnung
heisst gross «Rechnung»** (auch Anzahlungs-, Teil- und Schlussrechnung), ihre Art steht als fette erste Zeile
(`Doc.lead`), Betreff «Rechnung <Nr>» (`money.paper_title`); im ERP bleibt die Art. Getrennt
wird mit einem senkrechten Strich (`a4.SEP` · `joined`), nie mit «·»; **AGB hängen an keinem Papier** – nur die
Offerte nennt sie in einem Satz mit Fassung und Link auf `/agb` und hält das Dokument fest
(`offers.terms_document_id`, Migration 221; die Zusage zeigt die Fassung). Name eines Papiers «<Wort> <Nr>
<Name>», Betreff seiner Mail «<Wort> <Nr>» (`sending.paper_subject`; die Eingabe zeigt keinen Betreff).
Die Schritte gibt es seit E10a, den Artikel seit E8 neu, das Stück seit E9. Der alte Kern ist mit E1 (Code) und E2
(Tabellen, Migration 216) entfernt. Der alte Stand: `docs/history/2026-12-neubau-e1-process-core.md`
und `…-system-logic.md`; was darin entschieden war: `docs/attic.md` («Der alte Kern»).

- **Das Log** (`log`, Projektakte `docs/konzept/lernende-firma.md` §1): **eine** Tabelle,
  append-only, für alles, was geschieht. **Die Datenbank schreibt es selbst**: ein Trigger
  (`domain/log.log_row`) an jeder Tabelle hält jede Änderung fest – wer (`actor_kind`
  person · ai · system · external, `actor_id` = Objektnummer), woher (`source`, `request_id`
  je Anfrage), an welchem Ding (`object_id`, `domain/log.OBJECT`), nur das Geänderte
  (`changes`); Geheimes und Binäres nie im Klartext. **Wer handelt**, setzt `core/actor.act`
  an einer Stelle (Anmeldung, `public(…)` an öffentlichen Routen, Start, Migration) – **ohne
  Handelnden scheitert jedes Schreiben**. Fachliche Ereignisse ohne Zeilen-Änderung schreibt
  `services/log.event` (z. B. `ai.call`, `mail.send_failed`, `document.read`). Unveränderlich per
  Trigger (auch `TRUNCATE`); einzige Ausnahme die Schwärzung `log.redact`, die sich selbst einträgt.
  Je abgeschlossenem Tag ein verkettetes Siegel (`log_seal`, `log.seal_due` beim Start und im Takt,
  `log.verify`). Alte `process.*`-Ereignisse bleiben im Log; keine neue Ableitung liest sie
  (Bauplan L5).
- **Ein PDF öffnet nur `services/pdf`** (Seiten zählen, Text, Bild einer Seite): ein kleiner Prozess je Frage, einer zur Zeit, mit Zeit-
  und Speichergrenze – PDFium im Dienst liess den ganzen Server abstürzen. Vorschaubilder gibt es nicht. Im Browser geht ein `POST` nie von
  selbst zweimal hinaus (`lib/api`, ausser der Wisch mit Schlüssel).
- **Dokument** (`docs/dokumente.md`): Datei + Art + Name + Referenz(en), eigene
  Objektnummer. Neun Regeln; die wichtigsten: dieselbe Datei ist dasselbe Dokument, vorher gibt
  es nichts (Entwurf im Browser, «Freigeben» legt an), es erscheint genau dort, wohin seine
  Referenz zeigt – **auch an einem anderen Dokument** (die abgelöste Fassung am neuen, die Anlage
  an ihrem Vertrag; nie an sich selbst), ein **Pflichtfeld** (`domain/documents.FIELDS`) ist änderbar, nie leer,
  gelöscht wird nur, was nirgends hängt; die Angaben (`facts`) sind ein JSON-Objekt bis 64 KB
  (`domain/documents.clean_facts`). Zustand abgeleitet: Freigegeben · Unterschrift offen · Unterschrift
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
  gespeichert wird (das Wissen), liest nur Offenes (`ai_tools.reader`). Eine Nachricht
  ohne Schloss im Faden einer abgeschlossenen (Gmail-Faden, oder Anliegen + gemeinsame Person)
  erbt es (`communication._inherited`, in `write`); ein Dokument aus dem Anhang einer
  abgeschlossenen Mail ebenso. Oberfläche: `components/erp/lock.tsx` (Knopf, Personen, Zeichen)
  in Entwurf, Eingabe, Dokumentseite, Kachel und Blase.
- **Zustände eines Dokuments** sind ein eigener Katalog (`domain/document_states`, generiert nach
  `frontend/src/lib/status-catalog.ts` als `DOCUMENT_STATE_CATALOG`).
- **Person, Firma, Adressbuch, Nachricht** – siehe «CRM».

## Die Module

Im Neubau: der Schritt mit Start und Schluss (Zielbild Teil 5), gebaut ab E2. Die fünf Module des alten
Kerns (Datenerfassung, Aussondern, Verbrauch, Bewegen, Zahlung), der Arbeitsschritt, die Stichprobe,
die Kette, die Wiederholung, der Beleg und die Zahlungen-Liste sind entfernt (`docs/attic.md`).
**Papiere, die Geld fordern oder mindern** (Offerte, jede Rechnung samt Proforma, Gutschrift, Storno, Mahnung) stellt nur
«Büro» oder der Admin (`policy` `money.issue`, Inhaber 22.12.2026); sehen und Positionen erfassen darf jedes Personal.
**Der Ablauf kennt den Schluss und die Sperre von Hand** (`Progress.ended` · `barred`): beide halten den Auftrag nie auf; wo
erledigt werden kann, sagt der Server je Stück (`UnitOut.may_do`, auch Nacharbeit); fällt der Befund einer Prüfung weg, fällt
ihre Sperre (`checking.lift_if_gone`). Eine Nachweis-Regel gilt ab dem Moment, in dem sie eingetragen wird (`since`). **Der Entwurf
einer Fassung** (Vorlage, Artikel) bleibt im Browser bis «Freigeben» oder «Verwerfen» (`lib/version-draft`); kam inzwischen eine
Fassung dazu, heisst er veraltet. Eine Offerte von vor dem 22.12.2026 gilt mit dem alten Fingerabdruck weiter (`offers.same`).
**Geld und Auftrag, Einzelheiten:** Der Auftrag trägt seinen Zustand aus EINER Ableitung (`services/order_status`,
`domain/order_states`): Storniert, Rechnung offen, Zahlung offen, Abgeschlossen. **Widerruf** (RL 2011/83/EU Art. 11a, `domain/withdrawal`,
`services/withdrawal`, Migration 247): Privatpersonen mit Rechnungsanschrift EU/EWR, die per Link annahmen, sehen auf
`/dokument` «Vertrag widerrufen» → «Widerruf bestätigen»; append-only `withdrawals`, genau einmal, Bestätigung mit Datum und
Uhrzeit über `outbox`, offene Nachricht ans Büro; das ERP führt nichts aus, Personal hat den Knopf nicht. **Links, die für die
Kundschaft handeln**, stehen nie im Verlauf, bei der KI oder in Claude; Personal sagt über den Link nie für sie zu. **Eine Zahlung
von Hand** nennt ihre Lieferantenrechnung (`pays`); die Bankdatei fragt nach, wenn dieselbe Zahlung schon erfasst sein könnte
(`maybe`); eine angefochtene Kartenzahlung meldet sich, gebucht wird nichts. **Eine Vorauszahlung in EUR mit Schweizer MWST**
rechnet zum ESTV-Kurs (`money.official_rate`), der Bankbetrag steht im Ereignis; ohne Steuer gilt der Bankkurs. **Eine Einfuhr**
wird mit Grund gegengebucht (bezahlt: zuerst die Zahlung), danach ist ihr Papier neu buchbar (`booking_no`, Migration 246); eine
Lieferantenrechnung nicht. **Die Sperre an einem sicherheitsrelevanten Stück** hebt eine zweite Person auf
(`domain/piece.release_problem` ↔ `assert_release`, `services/piece_release`; Fähigkeit des Schritts oder Admin, bei einer Sperre von
Hand jedes andere Personal; nie wer sperrte oder den Befund gab), Aufgabe `piece-release:<Stück>`; sonst allein mit Grund. Ein
zurückgenommener Schluss lässt die Sperre stehen. Ein verlangtes Weglassen lässt sich zurückziehen (`withdraw`, Migration 243).
Arbeit ohne gestempelte Zeit ist eine Kostenlücke. **Uneinbringlich ausbuchen** darf eine Person allein, mit Grund.
**Eine Lieferantenrechnung für mehrere Aufträge**: gebucht und bezahlt an EINEM Auftrag, jede Position trägt auf Wunsch ihren eigenen
(`voucher_lines.order_id`, Migration 258; dieselbe Gesellschaft, auch nachträglich: «Anderer Auftrag», `expenses.move_line`). Es wandern nur die Kosten. Kosten,
Einstand und Inventar lesen EINE Stelle (`expenses.order_lines`); Bezugskosten ohne eigenen Auftrag folgen der Ware ihrer Rechnung nach Wert.
Eine Rechnung stellt seit E2 der Auftrag (`services/invoices`, `PROCESS_CORE.md`), Offerte, Zusage, Anzahlungs-, Teil- und
Schlussrechnung seit E4 (`services/offers`); Zahlungseingang steht seit E3 (`services/payments`); Gutschrift, Storno, Rückzahlung und Mahnung seit E5a (`services/credits`, `reminders`). Als Bibliothek bleiben `services/a4.py` (A4-Vorlage), `qrbill`,
`domain/currency`, `domain/incoterms` und der Kern von `stripe_pay`.

## CRM

- **Die Rolle ist der Zugang**: `admin` · `employee` · `user` (`policy.ROLES`). Ins ERP darf
  genau `policy.STAFF_ROLES` (admin, employee), im Frontend **nur** über `isStaff()` · `isAdmin()`
  (`lib/record-status.ts`). **Wer was darf, steht in `domain/policy.RULES`** (Wächter
  `test_policy`: kein Rollenvergleich daneben). **Kundendaten ändert jedes Personal**, Rollen und
  Mitarbeitende nur der Admin (`person.edit` · `person.staff`; die Oberfläche fragt `may_edit`). **Lieferant ↔ Kunde ist eine Eigenschaft des Vorgangs**, nicht
  der Person. **Admin wird nur `initial_admin_email`** (beim Login), nie «wer zuerst
  kommt». Personen werden nicht deaktiviert; die E-Mail eines nie angemeldeten Kontakts berichtigt der Admin (`person.email`); Personal kann eine Person anlegen
  (`POST /erp/records`; die Anlegemaske hat **dieselben Abschnitte wie der Datensatz** – Person,
  Adressen, Firma mit Geschäftskonto, Rolle –, Pflicht nur Name und E-Mail, alles andere kommt mit
  «Anlegen» in einem Aufruf, die Anschriften über `address_book.add`; das Anmeldekonto
  entsteht bei der ersten Anmeldung; eine neue Firma zeigt denselben Abschnitt «Allgemeine Angaben»
  wie ihr Datensatz, `organization-detail.CompanyIdentity`). **Eine neue Firma lässt sich in derselben Maske angeben**
  («Neue Firma», `PersonCreate.new_company`: Name, Rechtsform, UID; mit einer Nummer zusammen abgewiesen) – sie geht durch dieselbe
  Erkennung (`sites.resolve`), eine Dublette entsteht nie; ein Feld, das es an einer Handlung nicht gibt, ist `unknown_field` und wird
  kein Vorschlag.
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
- **Es bestellt immer eine Person**; die Firma ist höchstens Rechnungsempfänger «z. H.». Personal einer eigenen Gesellschaft bestellt privat (`people.buying_firm`: nur eine fremde Firma bestellt mit).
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
  je Konto genau ein Standard je Art.
- **Kommunikation** (`domain/communication.py`, `services/communication.py`,
  `components/erp/communication.tsx`): **Alles ist eine Nachricht** (E-Mail, Anruf, intern,
  Notiz, Erinnerung) – ohne Objektnummer, ohne Status, ohne Typfeld. **Jede Nachricht hat einen
  Betreff (nur eine Notiz braucht keinen), und das Anliegen IST der Betreff** (ohne «Re:» usw.; als Spalte `messages.topic` mit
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
  nie offen (`asks` aus, `quiet`), nie hinaus, **nie eine Antwort** (schliesst kein Anliegen). **Der Server entscheidet**: eine interne Nachricht an niemanden mit Text IST eine Notiz (`dc.NOTE`); ohne Text bleibt sie intern («Erledigt ohne Antwort» schliesst das Anliegen). **Ein Betreff ist
  freiwillig** (`dc.is_note`). An jedem Datensatz ausser der Person steht unter dem Verlauf EINE Zeile dafür
  (`components/erp/note-line`). **Zurücknehmen** kann sie, wer sie schrieb, und der Admin (`communication.retract_problem` ↔
  `assert_retract`): sie steht dann nirgends mehr, auch nicht im Wissen; berichtigen = neu schreiben. An der Blase steht, welche
  anderen Datensätze sie betrifft. **Die Suche des Feeds liest Betreff und Text der Nachrichten mit** (`services/message_search`,
  alle Wörter, ab drei Zeichen, unter dem Schloss; ein Klick springt zur Nachricht).
  «Notiz gehört woandershin» gibt es noch nicht (`docs/attic.md`).
- **Der Verlauf** (`services/history.py`, `GET /erp/history/{nummer}`,
  `components/erp/history.tsx`): **ein Verlauf für jeden Datensatz** – Person, Firma, Dokument –, gemischt nach Zeit und **in Seiten** (30, Cursor `before` =
  Zeit · Art · Nummer; nie alles): Nachrichten (`communication.page`, Rundschreiben einmal),
  Dokumente an ihm (`access.visible`) und Änderungen aus dem Log an seiner Nummer – **je Handlung
  (`request_id`) ein Block**, technisch `feld: alt → neu`, Ereignisse mit Name und einfachen
  Angaben; übersetzt nur die Tabellennamen (`domain/log.TABLE_WORDS`). Nicht gezeigt: die
  Log-Zeilen von Nachrichten und die Nummernvergabe (`history.HIDDEN`, EINE Liste); die
  Zeiterfassung einer Person nur ihr selbst und dem Admin. An Person und Firma ist er die Liste
  der Kommunikation; die volle Eingabe steht nur an der Person, sonst die Zeile «Notiz». Am Handy sagt die zugeklappte
  Zeile, was zuletzt kam.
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
  Gesellschaft**: automatische Mails (Bestätigung, Newsletter-Bitte) und was direkt
  in Gmail hinausging, haben die Gesellschaft als Absenderin, nicht den Admin des Postfachs. Ist
  das Postfach einer Mail getrennt, wählt die Antwort ihres von Hand – nie still ein anderes.
  **Eine eigene Mail mit Anmelde-Code holt der Abgleich nie herein** (`login_link.carries_code`, Migration 242).
  **Nie verloren**: dasselbe Postfach neu verbunden macht weiter, wo es aufhörte; ist Gmails Stand zu
  alt, kommen alle Mails seit dem letzten Abgleich (seitenweise). Erledigt im ERP =
  gelesen in Gmail. **Ein Anhang** bleibt in Gmail, bis ihn jemand öffnet – dann geht er in den
  Entwurf eines Dokuments (`mailbox.attachment`); ebenso die Fotos des Kontaktformulars. Mit der
  Freigabe merkt sich das Ereignis `document.origin`, aus welcher Mail und welchem Anhang die Datei
  kam (`communication.note_origin`): an der Mail steht dann **das Dokument statt des Anhangs**
  (Nummer, «Art | Name», ein Klick öffnet es – `communication.filed`).
- **Eine Stelle für jede Mail des Hauses** (`services/outbox.py`): `deliver` (anlegen, bauen, zum
  Versand geben – Dokument, Eingangsbestätigung, Newsletter-Bitte), `build` (auch die
  Antwort aus dem Verlauf), `firm`, `signer`. **Gebaut beim Anlegen, nie beim Versand.**
- **Eine Mail-Vorlage – wie ein Brief** (`services/mail_layout.py`, `compose`; Inhaber 28.11.2026,
  **Richtung E «Leicht»** 07.12.2026): eine weisse Karte (4 px wie der Kopf der Website, Knopf ebenso) mit Haarlinie auf hellem Grau, kein
  Kasten im Kasten · **Briefkopf = ein weisses Band, randlos** (EIN Bild wie unten: links INEXXIO mit
  «Kranbau · Fahrzeugbau · Service», rechts «ehemals HS Steiner»; 64 px hoch, ein Klick führt zur Website; in jedem Modus lesbar), darunter eine Haarlinie so breit wie der Text · Betreff als Überschrift · **drei Schriftgrössen** (Betreff 20 · alles andere 14 wie eine gewöhnliche Gmail-Mail · Fusszeile 12, `mail_layout.TEXT_SIZE`) · Inhalt und
  «Beste Grüsse aus <Ort der Gesellschaft>» **in derselben Schrift**, gleich darunter (ohne Strich) die **Unterschrift**
  (das Zeichen in der Schräge, Name des Menschen im Namen der Gesellschaft – ohne Funktion –, darunter die E-Mail des
  Postfachs und das Telefon der Gesellschaft; eine automatische Mail unterschreibt die Gesellschaft)
  · **ein Knopf** («… ansehen» aus `mail_link.button`, «Anmelden» …), ohne Adresse darunter · **keine Tabelle in der Mail**
  (Inhaber 10.12.2026): was zählt, steht im Satz, Daten ausgeschrieben («9. Januar 2027»,
  `core/clock.written`), der Rest auf dem Papier hinter dem Knopf; Sätze nahbar, wie man schreibt
  (die Sätze der alten Belegmails liegen nur noch als Bibliothek in `domain/voucher.PAPERS` ·
  `REMINDER_LEADS` · `UNCLEAR`; keine Mail liest sie heute)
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
  es mit (im Verlauf) – bei einer Weiterleitung steht dort die eigentliche Sache;
  eine Grussformel-Erkennung (`domain/communication.is_greeting`). **Ein Unterzeichner**
  für jede Mail (`mail_layout.as_signer`: der Name; im «Von» «Name | INEXXIO», eine automatische Mail nur «INEXXIO», `sender_name`). **Die Eingangsbestätigung** grüsst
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
(`services/tick.TASKS`): Siegel des Logs · Website-Statistik aufräumen (`site`: Schlüssel des Vortags weg) · fällige Wiederholungen anlegen (`loop`, E15) · Mails holen und senden · Aufnahmen
(`voice`) · die KI (Gespräche nachholen, auf die sie nicht antwortete,
jede Seite gescannter PDF abschreiben (`services/pages`), Bedeutungs-Zahlen für «im Wissen suchen»; alles unter 50 s, `ai.until`) · Prüfsummen der Dateien (`files`, `services/file_check`, jede einmal im Monat; verändert oder weg → Fehlermeldung). Je Aufgabe eigene Sitzung
(das System, `job`), Advisory-Lock (läuft sie anderswo: übersprungen), Zeitgrenze, ein
Fehlschlag hält die übrigen nicht auf (Antwort 500 → Alarm); **ein kaputter Eintrag auch nicht**:
jede Schleife über Einträge läuft durch `tick.each` (je Eintrag gespeichert, eine Ausnahme wird
gemeldet und gezählt – `talk.failed` · `tick.item_failed` –, nach drei
Versuchen gibt der Eintrag auf, statt jeden Lauf vorne zu stehen). Getanes steht im Log
(`tick.<name>`), Leerlauf nicht. Anmeldung: Google-Token (OIDC) des Dienstkontos `inexxio-tick@`, geprüft
in `core/oidc` (`TICK_AUDIENCE`, `TICK_SERVICE_ACCOUNT`; ohne sie 503). Eingerichtet im Deploy
(Job «Takt»), einmal je Projekt `infra/setup-takt.sh` (Dienstkonto, Rechte, Alarm per Mail).

## Der Assistent (Bauplan-Phase 5 – nicht der Phasenplan unten –, Projektakte `docs/konzept/lernende-firma.md`, Bauplan `docs/konzept/phase5-bauplan.md`)

- **Zwei Dinge: Gespräch und Vorschlag** (Variante B «Die Maske ist der Vorschlag», Inhaber 22.12.2026, U52). Im «+»
  sagt die Person, was ist (Text, Sprache, Foto, Datei, Stecknadel); die KI findet alles, was die Person sehen darf, redet
  mit und bereitet **Vorschläge** vor (im Code: Handgriff). **Die KI führt nie aus, und sie schlägt nur vor, was der Mensch
  ganz sieht.** Wo entschieden wird, sagt EINE Regel (`handgriff.opens`): `take` – die Karte am Datensatz mit
  «Übernehmen» · `draft` – die Maske bzw. die Mail-Eingabe öffnet ausgefüllt (jede E-Mail, jedes «Neu anlegen») · `form` –
  das Formular mit Vorschau (Offerte, Rechnung, Gutschrift, Fassung, alles mit Prüfsumme – und alles, was die
  Karte nicht ganz zeigen kann: eine Handlung ohne Wert, ein Papier, eine Zeile, die nur ihre Kennung nennt, `_shows_all`); `run` weist `draft` bei Mail und
  Dokument und jedes `form` ab (409 `in_draft`). **Die Karte zeigt jeden Wert in Worten** (`services/proposal_view`:
  `values`, Datensätze mit Nummer und Name, alt → neu, wie es jetzt ist; `mail`; `missing` und `missing_fields` = was
  fehlt). Hat sich ein betroffenes Feld seit dem Vorschlag geändert, weist «Übernehmen» ab (409 `stale`).
  Was eine Maske nicht übernimmt, nennt sie oben. **Jede Maske kommt ganz ausgefüllt**: der Auftrag mit seinen Positionen
  (`OrderIn.lines`, höchstens 50, ganz oder gar nicht, mit ihrer Währung `currency` – nie still die der Anschrift), die Person mit ihrer neuen Firma, das Dokument mit Datei; die Offerte öffnet ihr
  Formular am Auftrag ausgefüllt (`lib/proposal.filledForm`, `order-form.proposeMoneyForm`) und erledigt den Vorschlag selbst. **Wissen** ist das Ergebnis: Notizen und Dokumente am richtigen Datensatz.
- **Ein Vorschlag ist die echte Route** (`services/handgriff.py`): Methode, Pfad, Werte; übernommen
  im selben Prozess über ASGI, **mit den Rechten der Person** (`core/auth.ACTING`) und denselben
  Prüfungen – kein zweiter Weg. Welche Handlungen es gibt, **folgt aus den Routen**
  (`handgriff.operations`: schreibt, verlangt Personal – auch eine ERP-Route, die jede angemeldete
  Person nimmt –, nimmt JSON; mit Datei → nur von Hand; nichts aus
  `routers/assistant`;
  was die KI weiss und ein Feld hat, gehört gleich hinein, mit Quelle in der Zeile – so sagt es
  «vorbereiten» selbst, für «+» und Claude) – **keine Liste, nur Rechte**. Nie ein Vorschlag
  ist, was selbst nichts tut oder die Hand braucht (Vorschau, Upload, Postfach verbinden, Geld auf eine Karte zurück –
  `handgriff._proposable`). Ein Feld oder ein Filter, den es nicht gibt, wird abgewiesen, mit den richtigen Namen (`unknown_field`). Die KI bekommt die
  häufigsten im Auftrag (`ai_tools.common`), alle findet sie mit `handlungen` (aus den Routen erzeugt, nie gepflegt); die Felder einer Handlung schlägt sie nach (`handlung`) – **jedes Feld sagt dort selbst,
  was es braucht** (siehe Leitbild «Das Feld erklärt sich»), keine Regel nur für die KI. **Lesen** ebenso: `abrufen` ruft
  jede lesende Route des Personals (auch die, die jede angemeldete Person sieht) (`handgriff.reads` · `look`), als die Person, für die sie arbeitet,
  hinter einem Sicherungspunkt, verworfen; den offenen Datensatz bekommt sie gleich mit der Nachricht.
- **Vorbereiten = Probelauf** in eigener Sitzung, dann verworfen (Regel 1: nach aussen erst nach
  dem Speichern, `core/outside`); was nicht geht, wird keine Karte, die KI erfährt den Satz der
  Route. **Fehlen nur Werte** (400/422, `handgriff.incomplete`) und gibt es eine Maske, wird es trotzdem
  ein Vorschlag, die Karte sagt, was fehlt; ohne Maske fragt die KI danach. Was die Person nicht darf,
  wird nie eine Karte. **Übernehmen genau einmal** (`handgriff.done`, eindeutiger Index
  `ix_log_handgriff_done`), ganz oder gar nicht. **Kein Vorschlag wartet auf einen
  anderen**: was zusammengehört, ist einer. **Ändern statt ersetzen** (`handgriff.change`, Ereignis `handgriff.changed`, Werkzeug `aendern`): dieselbe
  Nummer, dieselbe Handlung, neuer Probelauf; geht er nicht, bleibt der alte Stand; betrifft er danach einen anderen Datensatz, steht er dort. Die jüngste Fassung gilt; «Übernehmen» nennt die gesehene (`rev`,
  sonst 409 `stale`). **Was im Entwurf entsteht** (mit Datei, oder `x-draft` an der Route wie
  Verfassen – sie speichert nichts) hat kein «Übernehmen» (409 `in_draft`), nur «Entwurf öffnen»;
  ein fertiges Papier (Vertrag) bringt Claude als `POST …/documents/compose` mit `current`.
- **Alles sind Ereignisse im Log**, keine Tabelle: `talk` (eine Nachricht, `by` person · ai; die
  erste IST das Gespräch), `handgriff`, `handgriff.changed`, `handgriff.done`, `handgriff.dropped`, `talk.failed`,
  `talk.stop`. **Offen ist abgeleitet.** Ein Gespräch ist **privat** (wer es führt, und der Admin), offen,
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
  der Datei in `file` trägt, dazu Art, Name und `refs`. «Öffnen» öffnet den Dokument-Entwurf mit Datei, Art, Name und
  den Referenzen; mit der Freigabe ist der Vorschlag erledigt (`…/done`). **Eine Notiz** aus dem Gespräch öffnet in der Eingabe ihres Datensatzes
  (Intern, an niemanden; `lib/open-message`, wie jede Nachricht) – dort ändern, «Speichern» erledigt den Vorschlag. Die Zahl am «+» = meine offenen Gespräche und
  Aufnahmen, die nicht abgeschrieben werden konnten (`lib/assistant.useUnfinished`) – im Rot der Aufgaben.
  **Ein Vorschlag hat genau einen Ort, den Datensatz, den er betrifft** – dort wird entschieden; ein offener
  eigener Vorschlag (aus dem «+» oder aus Claude) ist eine Aufgabe nur für die Person (`tasks._proposals`).
- **Die Stecknadel = Rückmeldung zur Software** (`lib/pin-point.ts`): auf eine Stelle zeigen →
  «Stelle: ERP | Seite | Datensatz | Herkunft (`data-where-*`) | Element» vor dem Text («ERP» auf
  `/erp`, sonst «Website»); der Hinweis ist die **Betreiber-Gesellschaft** (`is_operator`) – dort
  hängt die Rückmeldung als Notiz. Ältere hingen an den Artikeln «ERP» und «Website»; diese
  Datensätze gibt es seit E1 nicht mehr, die Nachrichten bleiben in der Datenbank.
- **Das «+» auf der Website** (`website/src/scripts/capture.ts`): nur für angemeldetes Personal;
  öffnet `/erp/erfassen` (dasselbe «+») in einem Rahmen – das Gespräch läuft dort, die Stecknadel
  zeigt auf die Website, «Neu anlegen» und «Öffnen» springen ins ERP (`?neu=…&handgriff=…`, `?open=…`).
- **Claude über MCP** (`services/mcp.py`, `routers/mcp.py`, Projektakte `docs/konzept/mcp.md`):
  der eigene Claude der Person (Claude.ai, Desktop, Code) verbindet sich mit `/api/v1/mcp` und
  arbeitet **als die Person** – mit denselben Werkzeugen wie das «+» (`ai_tools.tools_for` ·
  `erp_tools`, dazu `gespraeche` = ihre früheren Gespräche im «+», `talk.past`), aber mit ihren Rechten. Der Server
  sagt selbst, wo er läuft (`mcp.title`: «INEXXIO ERP» bzw. «… – Testumgebung», aus `APP_ENV`), auch auf
  der Seite «Claude verbinden» (gestaltet wie die Anmeldung). Er liest und bereitet vor; ein Vorschlag aus Claude ist
  privat (`payload.mcp`) und steht **nur am Datensatz**, unten im Verlauf, dort übernommen – nie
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
- **Aus Mails bereitet die KI nichts vor** (aus seit 22.12.2026, `docs/attic.md`): der Vorschlag lief mit den Rechten dessen,
  dem das Postfach gehört, aus dem Text eines Fremden. Einen Vorschlag sieht immer nur die Person, die ihn vorbereiten liess (und der Admin).
- **Vorschläge am Datensatz** (`components/erp/pinned.tsx`, `GET …/assistant/pins/{nr}`) unten im Verlauf: nur meine offenen; ohne
  einen steht nichts da. Eine Zusammenfassung des Wissens durch die KI gibt es nicht (`docs/attic.md`); gesucht wird in den Notizen selbst.
- **«Entwurf» in der Mail** (`services/mail_write`, `POST /erp/messages/write`): die KI schreibt den Text aus Stichworten, Verlauf und der Mail, auf die
  geantwortet wird – liest als die schreibende Person, nie Notizen, Internes, Stücke oder Artikel, speichert und sendet nichts; «Vorheriger Text» holt das Getippte zurück. Was sie nicht weiss,
  steht als «[prüfen: …]», und so geht keine Mail hinaus (`mail-draft.openGap`). Nie ein Vorschlag.
- **«Was haben wir für … gemacht, zu welchem Preis?»**: `GET /erp/records/{nr}/orders` – die Aufträge einer Person oder Firma mit
  Positionen, Total netto und Zustand in einer Abfrage.
- **Im Wissen suchen** (`services/memory.py`, Migration 174): Notizen, Dokumente und entschiedene
  Handgriffe (aus Gesprächen nur ausgeführte, nie eine Nachricht – die Notiz steht selbst da) bekommen Bedeutungs-Zahlen (Vertex AI, `ai_memory`,
  pgvector; der Takt holt nach). Werkzeug `wissen` der KI; gefunden wird nur, was jedes Personal
  sehen darf. Ohne Vertex keine Suche nach Bedeutung, sonst nichts.
- **Die KI liest genau als die Person, für die sie arbeitet – EINE Regel** (Inhaber 06.12.2026,
  07.12.2026: wer die Antwort sieht, dessen Sicht gilt; sehen sie alle, nur Offenes): ihre
  Werkzeuge bekommen diese Person ausdrücklich (`ai_tools.tools_for(db, person)` ·
  `erp_tools(db, person, home=…, source=…)` – Lesen, Abrufen, Probelauf, Weglegen aus EINER Stelle),
  mit ihren Rechten und ihrem Schloss: im «+» wem das Gespräch gehört (auch wenn der Admin
  hineinschreibt), in Claude die angemeldete Person. Was jedes Personal sieht – der Index des Wissens – liest als `ai_tools.reader` (Rolle `employee`, ohne eigene Nummer: nur Offenes); ein
  Werkzeug ohne Person ebenso, nie «alles». Wächter `test_schloss` (`…reads_exactly_as_its_person`,
  `…every_door_binds…`). **Einen Datensatz liest sie über die Route, die ihn einem
  Menschen zeigt** (`ai_tools.ROUTES` → `handgriff.look`): dieselben Felder, dieselben Rechte; ein
  Dokument dazu mit seinem gelesenen Text (nach `access`). Eine Tür: `services/ai.py` (`converse` mit Werkzeugen,
  Aufgaben `talk` · `read` · `compose` · `mail`, je Zug ein `ai.call` mit Kosten und Dauer
  `ms`; Anleitung und Werkzeuge im Zwischenspeicher des Anbieters, `cache_control`; `ai.until` hält
  jede Anfrage über das Hosting unter 60 s). Ist der Anbieter überlastet, versucht das Gespräch es zweimal neu; die Antwort ist,
  was die KI zuletzt sagt; ein gekürztes Ergebnis und eine abgebrochene Antwort sagen es. Der Auftrag steht wörtlich in `backend/app/assets/ai/auftrag.md`.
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
  Stundenkonto, Ferien, Hinweise und Aufgaben sind Ableitungen (`time_ledger.ledger`). Ein Tag ohne Vertrag behält seine Stempel, zählt aber nie aufs Konto (Hinweis «Ohne Vertrag – zählt nicht»). **Ferien sind ein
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
  nie im Wissen; geheime Spalten im Log `domain/log.SECRET_BY_TABLE`,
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
  Betrag) · Rückgabe (ein Stück liegt bei der Person – `payroll_exit.HOLDS`, seit E9 meldet sich `pieces` dort an) · Zugang beenden (Rolle → `user`) · Arbeitszeugnis ·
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
- **Lohn im Journal** (E7, `services/pay_journal`, Migration 232): Freigeben schreibt je Gesellschaft und Freigabe EIN
  Geldereignis `payroll` (Zahltag, Journalnummer, Periode), die Zahlungsdatei `payment_file`, die bestätigte Quittung
  `expenses` – **ohne Beträge** (keine Geldzeilen; die Beträge bleiben in `wage_slips` · `pay_lines`), die Abrechnung
  zeigt auf ihr Ereignis (`wage_slips.money_event_id`). **Die zweite Person** (Tor T11, R69; Inhaber 21.12.2026: wählbar)
  hinterlegt der Admin an der Gesellschaft (`company_settings.pay_checker_object_id`, mit E-Mail, auch von aussen,
  `PUT /erp/pay/companies/{nr}/checker`); **hinterlegt = nie allein**: vor jeder Datei der Zahlungsauftrag (Papier mit
  jeder Auszahlung, Feld `pay.order`, `POST …/runs/{JJJJ-MM}/order`), unterschrieben von ihr – veraltet, sobald sich die
  Abrechnungen oder die Person ändern; wer sie ist, macht die Datei nie selbst (`domain/pay_check.second_problem`, 409
  `gate_T11`); **niemand hinterlegt = allein** wie bisher. Oberfläche `pay/pay-second.tsx` im Lohnlauf.
- Noch nicht gebaut: Mutterschaft, der Nachlauf als Differenz, QST anderer Kantone, ELM, Rentenbescheinigung «Besoldungsnachgenuss».

## MWST-Abrechnung (Buchhaltung 1a – Plan `docs/konzept/buchhaltung-start.md` §5)

- Abschnitt «MWST» an der eigenen Gesellschaft (`components/erp/company-vat`, **nur Admin**, `GET /erp/companies/{nr}/vat?quarter=`):
  je Quartal die Ziffern des Formulars der ESTV mit den Papieren dahinter, zu bezahlen mit Frist, «Was noch fehlt». **Alles
  abgeleitet.** Rein gerechnet in `domain/vat_return`, zusammengetragen in `services/vat_returns`; massgebend ist
  Umsatz × Satz, der Unterschied zu den Papieren ist Runden (über CHF 1: ein Fehler). Eine Vorauszahlung zählt in ihrem Quartal,
  die Rechnung danach nur mit dem Rest.
- Von Hand nur 410, 415 und 420 (`vat_entries`, append-only, Grund und Beleg Pflicht, Migration 250). Die MWST einer Spesenquittung
  steht an ihrer Lohnzeile (`pay_lines.vat`).
- **Privatanteil Geschäftsauto**: Personalangabe `company_car` (Kaufpreis ohne MWST, nur Admin) → im Lohn 0.9 % je Monat, mindestens
  CHF 150 (`payroll.car_benefit`): im Bruttolohn (`benefit_car`), nach dem Netto wieder ab (`benefit_back`, kein Geld); Lohnausweis
  Ziffer 2.2 und Feld F.
- **Freigeben** (1b, `services/vat_release`, `vat_releases` append-only, Migration 251; 409 `early` · `stale` · `released` · `halt`): unter der
  Sperre des Journals mit der Prüfsumme der Ansicht; schliesst die Bücher bis Quartalsende (`periods.close` – Späteres steht im nächsten
  Quartal), friert die Ziffern ein und legt die Datei der ESTV ab (`domain/vat_file`, eCH-0217 2.0.0, geprüft gegen das amtliche Schema in
  `tests/ech0217`; Feld `vat.return`, Teil `vat:<JJJJ>-Q<n>-<k>`, eingefroren, nur Admin). Hochladen tut ein Mensch; «Eingereicht» mit Tag
  (`vat.submitted`, nur die letzte, genau einmal). Rechnet das Quartal danach anders, gibt man neu frei; war die vorige eingereicht, ist es eine
  **Korrekturabrechnung mit allen Zahlen** (ersetzt ganz, nie eine Differenz).
- Aufgabe `vat-return:<Gesellschaft>:<Quartal>` (Admin, Teil `mwst`, Frist der ESTV) bis «Eingereicht»; ohne Wahl zeigt die Ansicht das älteste
  offene Quartal. **Paket** (ZIP, `services/vat_package`): Datei, Abrechnung, Posten, Journal, Belege, Prüfsummen; Löhne ohne Betrag, Fehlendes heisst «fehlt».
- Noch nicht gebaut: Jahresabstimmung, Zahlung an die ESTV.

## Konformität (Variante B, Inhaber 22.12.2026, U49 – `docs/konzept/konformitaet.md`)

- **Die Mappe am Stück** (`domain/conformity` rein, `services/conformity`, `piece/piece-conformity.tsx`, `conformity_entries` append-only, Migration 257): einordnen
  (selbst gebaut, umgebaut mit den drei Fragen des Gesetzes, fertige Maschine eines anderen, Reparatur, Baugruppe, keine Maschine) → Angaben → je Punkt ein Dokument oder ein
  Satz. Der Code sagt, was fehlt, und vergleicht Prüflasten, Traglast auf dem Schild und Normen (nur mit Ausgabe). «Weiss nicht» hält an.
- **Recht ab 20.1.2027** (`LAW_FROM`; MaschV, SR 819.14, mit der Verordnung (EU) 2023/1230): es zählt der Tag der Lieferung, bis dahin fragt die Einordnung danach. Vorher geliefert, bei Anhang I und bei einer Baugruppe entsteht die Erklärung
  ausserhalb und wird abgelegt; bei der fertigen Maschine eines anderen gehört die des Herstellers hinein.
- **Die Erklärung schreibt nie die KI**: feste Sätze nach Anhang V Teil A, Werte nur aus der Mappe (`finish_papers.make_conformity`, am Schluss des Auftrags),
  erst wenn nichts fehlt und die Funktion der unterschreibenden Person hinterlegt ist. Ändert sich die Mappe, ist sie «veraltet» (`Folder.stamp`) und
  lässt sich nicht mehr unterschreiben (`documents.SPENT`); eine wartende ersetzt kein Scan. Ändern sich Last, Moment, Einbau oder Normen, sind Zeichnung, Rechnung,
  Risikobeurteilung und Anleitung neu zu bestätigen (`conformity.basis`). Geliefert =
  eingefroren; ein neuer Auftrag am Stück öffnet die Mappe wieder.
- **Die KI entwirft Risikobeurteilung und Betriebsanleitung** (`compose` `machine`, direkt am Dienst, `assets/ai/risikobeurteilung.md` · `betriebsanleitung.md`), nur aus
  der Mappe. Jede Norm, Zahl und Bezeichnung, die in keiner Quelle steht (Angaben, Dokumente, was der Mensch schreibt), wird zu «[prüfen: …]», ein fehlender Teil zu «[fehlt: …]»; so ein Papier kommt nicht in die Mappe.
  Einordnen und Beantworten ist keine Handlung der KI. Der Entwurf liegt im Browser (`lib/machine-draft`).
- Von einem gleichen Stück übernehmen: jede Antwort danach einzeln bestätigen. Das ERP sagt nie «in Ordnung», nur «vollständig». Ob jemand von aussen nachrechnet,
  entscheidet der Inhaber, das ERP hält dort nicht an.

## Bank (Buchhaltung 2a · 2b – Plan `docs/konzept/buchhaltung-start.md` §5)

- **Ein Kontoauszug (camt.053) wird ganz übernommen**, mit derselben Handlung «Bankdatei einlesen» (`services/bank_file` → `services/bank`,
  rein `domain/bank`, Migration 252): jede gebuchte Zeile und der Stand. Anfangsstand + Zeilen ≠ Schlussstand, ein fremdes Konto (auch bei camt.054) oder ein
  Auszug, der nicht zu den früheren passt, wird abgewiesen; eine Lücke ist ein Satz, kein Halt. Dieselbe Buchung steht je Konto einmal (`bank_lines.entry`).
- `bank_statements` · `bank_lines` append-only, Beträge und Namen geheim im Log; die Datei eingefroren. Ein Storno der Bank ist eine eigene Zeile und bucht nie.
- **Konten** nur CHF und EUR: das mit der IBAN der Gesellschaft entsteht mit dem ersten Auszug, weitere fügt der Admin hinzu; entfernt = von vorn einlesen.
- Einlesen darf, wer Zahlungen erfasst; Stand und Zeilen sieht nur der Admin (`policy` «bank», Teil «Bank» im Abschnitt «Geld», `company-bank.tsx`).
- **Jede Zeile wird erklärt** (2b, `services/bank_explain`, rein `domain/bank_words`, `bank_explanations` append-only, Migration 253): der Mensch wählt ein
  **Wort**, nie ein Konto. Schon Gebuchtes wird nur verknüpft (Zahlung, Lohnlauf – EINE Zeile ohne Namen), eine offene Rechnung über `payments.record`
  bezahlt; Kartenauszahlung (die Gebühr ist der Unterschied), Übertrag und freie Buchung geben ein Geldereignis `bank` ohne Geldzeilen.
  **Höchstens ein Vorschlag je Zeile, gebucht erst mit «Bestätigen».** Zurücknehmen mit Grund = Gegenbuchung.
- **Eine Bankzeile bezahlt eine oder mehrere offene Rechnungen** (`Ask.pays`, `bank_words.fill`): der gewählten Reihe nach gefüllt, an der letzten bleibt
  der Rest offen; mehr als offen nur mit Haken «bleibt als Guthaben» (`over`). Ergeben die offenen Rechnungen EINER Partei genau den Betrag, schlägt das ERP sie
  zusammen vor. Ihre Zahlungen nimmt man nur mit der Erklärung zurück. **Die Bankdatei ordnet nie still zu, wenn mehr kommt, als an der Rechnung offen ist**
  (`bank_file.more_than_open`; ausser es ist genau der gedruckte Betrag: dann eine Überzahlung).
- **Neben der Bank**, abgeleitet: Kasse, Kartengeld unterwegs, Kreditkarte, privat Bezahltes (Weg `private`, nur beim Lieferanten, mit Person), Restkaufpreis.
- **Kauf des Betriebs** (`services/takeover`): einmal, mit Vertrag, die Aufteilung ergibt genau den Preis; nur Meldeverfahren (ohne MWST).
- **«Abschliessen» hält an**, solange ein Auszug oder eine Erklärung fehlt (`bank_explain.close_problem`); die MWST-Freigabe wartet nicht darauf, sie zeigt es
  unter «Was noch fehlt». Aufgaben (Admin, Teil `bank`): `bank-statement:<Konto>:<Monat>` ab dem 5. Tag, `bank-lines:<Gesellschaft>`.
- Ein Geldereignis ohne Geldzeilen entsteht nur in `journal.event`. Invarianten I39 (Stand = Summe der Zeilen), I40 (nichts doppelt erklärt).
- Noch nicht gebaut: Lieferanten aus dem ERP bezahlen, Kreditkarten-Datei.

## Bilanz und Gewinn (Buchhaltung 3a · 3b – Plan `docs/konzept/buchhaltung-start.md` §3, §5)

- **Niemand bucht: das ERP übersetzt.** Konten und Tabellen stehen im Code (`domain/accounts`, Kostenart/Steuercode/Bankwort/Lohnart → Konto; was
  keine Tabelle kennt, hält an, nie still auf «Übriges»), gerechnet rein in `domain/ledger` (Plus = Soll, Minus = Haben), zusammengetragen von
  `services/ledger.Book` aus Journal, Bank, Lohn, Handeinträgen der MWST und Umbuchungen. Bis zum Festschreiben ist alles eine Ableitung.
- **190 «Unterwegs zur Bank oder zu klären»**: eine erfasste Überweisung und ihre Bankzeile treffen sich dort und heben sich auf; 101/102 sind immer der Auszug.
- **Abschnitt «Bilanz und Gewinn»** an der eigenen Gesellschaft (`company-ledger.tsx`, `services/ledger_view`, nur Admin, Routen privat): verdient, auf der
  Bank, eigenes Geld; darunter Gruppen → Konto → Buchungen → Beleg, ohne Soll und Haben. Was fehlt (Lager, Ferien, 13., Steuern), nicht aufgeht oder nach
  OR 725a/b warnt, steht als Satz da. Eine zweite Gewinnrechnung gibt es nicht («Stunden im Jahr» zeigt nur Stunden und Arbeitssatz).
- **Umbuchen** (`ledger_moves`, Ereignis `rebook`, append-only): von Zeile zu Zeile mit Grund, nie an Bank, offenen Rechnungen oder MWST
  (`accounts.hand_problem`); zurück nur mit Gegenbuchung.
- **Festschreiben** (`services/ledger_close.post_due`, `ledger_closings` · `ledger_posts` append-only, Migration 254): mit «Abschliessen» und der MWST-Freigabe,
  Monat für Monat ohne Lücke, je Monat eine Prüfsumme über den Monat davor. **Hält nie das Abschliessen oder die MWST auf**; was fehlt, steht als Satz. Was
  danach kommt, steht im nächsten Monat. Halt: Bank nicht vollständig, Soll ≠ Haben, Festgeschriebenes rechnet heute anders.
- **Der Kontenplan braucht keine Unterschrift** (Inhaber 22.12.2026). Seine Prüfsumme (`ledger_plan.checksum` über Konten, Tabellen und Beispielfirma; ein Test hält sie
  fest; wer nur eine Regel in `domain/ledger` ändert, zählt `RULES` hoch) steht an jedem Monat, der Plan selbst im Log (`books.plan`). **Gleicher Plan, anderes Ergebnis:
  Halt. Geänderter Plan: das ERP berichtigt den Unterschied im nächsten Monat** (`Book.corrected`, Quelle `<Quelle>:c<Monat>`) und sagt es.
- **EUR-Konto**: am Monatsende zum Kurs des Monats, der Unterschied auf Kursdifferenzen; der Kurs eines festgeschriebenen Monats bleibt, ein fehlender ist
  eine Aufgabe. **Anlagen**: weicht 161 von den Anlagen an den Stücken ab, steht es da; ist ein Kauf als Aufwand gebucht, hält das Festschreiben.
- **Ein festgeschriebenes Bankkonto** wird aufgelöst statt entfernt (`bank_accounts.closed_on`, letzter Auszug mit Stand 0). **Zahlt ein Lieferant zurück**,
  erklärt man die Bankzeile (`payments.refund` nur aus der Bank). Eine zurückgenommene Spesenquittung lässt sich neu bestätigen (`booking_no`).
- Die MWST-Freigabe ist ein Geldereignis `vat` (222); ein Handeintrag der MWST trägt eine Kostenart. Export je Jahr als ZIP (Soll und Haben, Salden, Konten, Prüfsummen).
- Invarianten I41 (Soll = Haben, offene Posten, Bank), I42 (Festgeschriebenes unverändert). Noch nicht gebaut: das Vorjahr neben dem Stand am Bildschirm (auf der Jahresrechnung steht es).

## Jahresabschluss (Buchhaltung 4 – Bericht mit Soll `docs/history/2026-12-22-buchhaltung-4.md`)

- **Eine eigene Schicht neben der Monatskette** (`year_entries` append-only, Migration 255; rein gerechnet `domain/year`, `Book.layers` · `Book.shown`):
  festgeschriebene Monate ändern sich nie. Rechnungen über Neujahr gehen am 1. Januar zurück, Lager und Rückstellungen bleiben bis zum nächsten Abschluss.
- **Eine Liste, ein Punkt nach dem andern** (`services/year_close`, `company-year-end.tsx`, nur Admin, Routen privat): Lager und angefangene Aufträge am
  31.12. (`services/inventory`, abgeleitet, mit Zählliste), Rechnungen über Neujahr, Ferien und Stunden, Sozialversicherungen, Garantie, unsichere Kunden,
  EUR-Kurs, Buchungen des Treuhänders, Steuern. «Stimmt» übernimmt den Vorschlag, «Ändern» nimmt einen Betrag mit Grund; ändern = neue Zeile mit `replaces_id`.
  Rechnet das ERP danach anders, heisst der Punkt «Noch einmal ansehen».
- **Jahresrechnung und Inventar** (`services/year_paper`, OR 957a bis 959c, Felder der Gesellschaft, nur Admin): erst, wenn alle Monate festgeschrieben, die vier
  MWST-Quartale freigegeben, das Vorjahr unterschrieben und jeder Punkt samt Anhang entschieden ist. Von Hand unterschrieben (der Scan löst ab) → alles
  gesperrt. **Unterschrieben ist ein geprüftes Ereignis** (`books.year_signed`, `documents.ON_REPLACE`), nie eine Referenz: nur für genau die Zahlen von
  heute; Papier und Scan bleiben für immer; «Neu öffnen» mit Grund nur vor der Genehmigung und solange kein späteres Jahr unterschrieben ist. **Genehmigt** (OR 804) bucht 5 % in die
  Reserve; bei Kapitalverlust nur mit dem Bericht des Revisors (OR 725a).
- Das erste Geschäftsjahr darf länger sein (`company_settings.first_year_start` · `_end`). Aufgabe `books-year:<Gesellschaft>:<Jahr>` (Admin, Teil `abschluss`).
  Der Export des Jahres trägt Jahresabschluss, offene Rechnungen, Anlagen, MWST-Abgleich und jeden Beleg. Invariante I43.

## Aufgaben – wer macht was (Projektakte `docs/konzept/aufgaben.md`, gebaut)

- **Eine Aufgabe ist eine Stelle im ERP, an der jemand etwas tun muss** – abgeleitet, nie
  angelegt, nie abgehakt (`services/tasks.collect` über die Quellen in `tasks.SOURCES` – jeder Bereich
  meldet sich an; ebenso `fields.HANDLERS` und `requirements.SOURCES`): offene Nachrichten
  (`communication.open_threads`) · aussortierte Anfragen der Website (`spam.open_held`, an der
  Gesellschaft) · eigene Vorschläge der KI · ein Dokument ohne Referenz (nur wer es freigab, `tasks._unfiled`; eine abgelöste Fassung hängt man ans neue Dokument) · eigene Zeiterfassung und Pflichtangaben (nur die Person) · Feiertage und
  Rechtstexte (Admin). Der KI-Deckel ab 80 % ist eine gewöhnliche Aufgabe des Admins (`tasks._ai_cap`; einen «Hinweis» daneben gibt es nicht).
  Eine Aufgabe trägt keinen Satz: Schlüssel, Ort (`object_id` + `part` = `data-todo`), Kompetenz,
  Datum.
- **Kompetenz** (`domain/competences`, sieben Fähigkeiten: Büro · Lager · Bauen · Schweissen ·
  Elektrik · Konstruieren · Kranprüfung; die alten Wörter bildete Migration 216 ab). **Sie folgt dem
  Ort**: an einer fremden Person Büro, an mir nur ich, an der eigenen Gesellschaft das Recht Admin.
  Wer was kann: `user_profiles.competences`, nur am Personal, gesetzt vom Admin im Feld
  «Fähigkeiten» der Stammdaten (`components/erp/competences.tsx`; im Code heissen sie Kompetenzen) (dasselbe PATCH); **die letzte Person einer Kompetenz kann sie nicht
  verlieren** (`competences.drop_problem` ↔ `assert_drop`).
- **Eine Liste, kein Zuteilen** (Inhaber 06.12.2026, `tasks.view`): jedes Personal sieht **jede
  Aufgabe, die es darf und kann** (Recht und Kompetenz, `tasks.may`; Eigenes nur die Person, Admin-
  Rechtliches nur der Admin), **was heute nötig ist, zuerst** (EINE Reihenfolge `domain/task_order` für
  Feed und «Jetzt», mit Grund im Hover; fehlt die Dauer, zählt das Datum). **Wer eine nimmt,
  hat sie** («Nehmen», `POST /erp/tasks/{key}/take`, `tasks.take`): **eine Person, eine Aufgabe**
  (`task_focus`). An einem Schritt (`step:…`) dürfen mehrere sein («Mitmachen», auch ohne die Fähigkeit; allein nehmen nicht),
  an jeder anderen Aufgabe eine Person (Teilindex, Migration 249). Wer mitmachte, prüft den Schritt nicht. «Erledigt» ohne
  Aufgabe nimmt den Schritt mit (`tasks.along`, nur eingestempelt). **Zuordnen** (`POST /erp/time/{nr}/work`): nur die Person
  selbst, 7 Tage, nur gestempelte Zeit, `task_takes.until` append-only; der Lohn bleibt unberührt, die Kosten folgen. Eine
  neue Aufgabe ersetzt die bisherige, eine genommene wird anderen nicht mehr angeboten (409, wer zu spät
  kommt), eine erledigte zählt nicht mehr (`tasks._holders`: beim Lesen nur ausgeblendet,
  aufgeräumt an EINER Stelle beim Speichern, `tasks.settle`). **Lesen schreibt nichts** (`tasks.view`: keine Sperre).
  Sicher bei Gleichzeitigkeit: «Nehmen» unter `locks.TASKS`, dazu der eindeutige Schlüssel (ein Savepoint macht aus
  ihm 409). Keine Anwesenheit, kein Abgeben, nichts im Takt.
- **Was man sieht** (`GET /erp/tasks`): zuoberst im Feed (ohne Filter und Suche) **EINE
  Aufgabe** – meine, sonst die früheste, die ich nehmen kann (mit «Nehmen»); ihr Datensatz rückt
  mit **seiner eigenen Zeile** nach oben und steht darunter nicht noch einmal (keine Kopie;
  Inhaber 06.12.2026); das
  **rote Zeichen** am Symbol und an der Stelle (`TodoChip`, `TodoAt`) –
  Hover «Zu tun». Der Admin sieht jede Aufgabe, dazu wer sie genommen hat (im Hover); alle sehen
  «!», wo **niemand im Personal** sie kann (keine Kompetenz).
- **Kein Auftrag verstummt** (`services/order_next`, `unsent`): EINE Aufgabe am Geld aus der Stufe der Verrechnung (`money-next`), «gestellt, aber
  nicht gesendet» am Papier, «Konformitätserklärung unterschreiben» für die Person des Blocks.
- **Aufgaben am Kern** (E10a): je Auftrag und Schritt eine (`step:<Auftrag>:<n>`, Fähigkeit aus «Wer», Teil `step:<n>`); E11 dazu «Prüfen» (`check:<Auftrag>:<n>`), eine Abweichung bestätigen (`deviation:<Id>`), «Verrechnen?» (`deviation-bill:<Id>`, Büro), eine neuere Fassung (`order-version:…`, Büro) und eine Fassung der Vorlage bestätigen (`template-confirm:…`, Konstruieren); E12 Material des Kunden anrechnen oder beigestellt (`material:<Auftrag>`, Büro, Teil `material`); E13 «Abschliessen» (`finish:<Auftrag>`, Lager, Teil `schluss`) und ein Befund ohne Nachweis (`proof:<Auftrag>:<Tatsache>`); E14 «Fertig bis» vorbei (`order-due:<Auftrag>`, Büro) und eine Frist (`deadline:<Dokument>:<Ding>`, Büro); E15 «Ware fehlt» (`article-supply:<Artikel>`) und an der Wurzel `loop-missed` · `loop-stop` · `loop-return` (alle Büro); endet eine genommene Aufgabe, endet ihre Zeit (`tasks.settle`) – eine Aufgabe kann Personen ausnehmen (`tasks.Task.not_for`: nie, wer es machte oder verlangte); «Nehmen» steht nur am Datensatz, am roten Zeichen der Stelle (R78) – der Feed und «Jetzt» öffnen nur. Die alten Aufgaben am Kern (Zahlung, Wiederholung, das Datum am Auftrag) sind mit E1 entfernt; sie
  kommen, wo der Neubau sie braucht.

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
  `test_handgriff`); Hintergrundarbeit (Takt, Abgleich, Abschreiben) speichert je Einheit.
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
  Registry `objects` (hält auch Nummern entfernter Typen, `objects.TYPES`). Im Neubau ist die
  Rechnungsnummer die Objektnummer des Rechnungspapiers, und ein Strich nach einer Nummer heisst
  Fassung (Zielbild R1, R4; E2).
- **MWST CH** (Steuercodes `domain/money.CODES` aus `domain/voucher.VAT_RATES`, mit Gültigkeit, R63): 8.1 % ·
  2.6 % · 3.8 % · 0 % Export «Steuerfreie Ausfuhr (Art. 23 Abs. 2 MWSTG)» (Ware ins Ausland, Ausfuhrnachweis
  im Feld `money.export_proof`, sonst 8.1 % im Hundert – keine Umbuchung) · 0 % `abroad` «Ort der Lieferung im
  Ausland» (Ziff. 221: Arbeit oder Montage mit Einbau beim Kunden im Ausland; an Unternehmer DE/AT dazu
  «Steuerschuldnerschaft des Leistungsempfängers» und UID) · 0 % Reverse Charge (Dienstleistung an eine Firma
  im Ausland) · 0 % nicht im Inland steuerbar (Dienstleistung an eine Privatperson im Ausland) · `damages`
  ohne MWST und ohne Vermerk (nur die Annullierungsentschädigung) – je mit Pflichtsatz auf dem Papier; in EUR dazu die Steuer in CHF (E5b-1). **Der
  Code folgt dem Ort der Leistung** (E5 Runde 2 G): EINE reine Funktion `domain/vat_place.decide` aus der Art
  der Position (Ware · Arbeit an einem Gegenstand mit Ort «bei INEXXIO» · «beim Kunden» – gefragt nur mit Auslandsbezug; Dienstleistung nur noch in alten Positionen),
  Lieferadresse, Sitz, Firma/privat, UID, Lieferbedingung (Incoterm) und «Montieren wir dort?» (`vouchers.assembly`, ohne
  Vorgabe, bei Ware ins Ausland): nur geliefert | dort nur aufgestellt → `export`; erst beim Kunden zusammengebaut → in DE/AT ein
  Halt; fest verbunden → `abroad` – Pflicht nur mit Arbeit beim Kunden (Migration 248); Inland = CH, LI, Büsingen 78266; gewählt wird nur bei mehr
  als einem Code. Was in DE/AT eine Registrierung verlangte (privat mit Lieferung im Ausland, DDP), hält an
  (Satz am Feld, Aufgabe `money-register`, Admin); Unternehmer in AT ohne UID ebenso. Die Entscheidungstabelle
  steht als Fälle im MWST-Soll; dazu «Ohne MWST», «Bezugsteuer» (`acquisition`, Steuer 0, abgeleitet) und «Einfuhrsteuer» (`import`, nur mit der Veranlagungsverfügung) nur im Einkauf.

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
  (`log.append_only_sql` (Liste `log.APPEND_ONLY`), `log.triggers_sql` – die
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
  `tests/factories.py` (Fixtures `make_person`, `make_firm`, `own_company`).
- **Lokal testen wie die CI**: gegen ein Schema, das nur aus den Migrationen kommt
  (`tests/test_schema_is_built_by_the_migrations.py` baut es selbst).
- Das Soll steht vor dem Test: `SYSTEM_LOGIC.md` (R1–R84, T1–T13) und das MWST-Soll
  (`backend/tests/money_cases/mwst_soll.md` + `.json`). `tests/invariants.py` prüft heute nur I16
  (Lohn); die Invarianten des Neubaus entstehen je Etappe (Bauplan §8, D3).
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
  A4-Dokument aus derselben A4-Vorlage wie jedes Papier (`services/a4.py`), **in echte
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
  Seiten); eine Zeile «Notiz» an jedem Datensatz.
- **ERP-Feed** (Master-Detail, eine Route `/erp`): Benutzer · Unternehmen · Dokumente; Objektnummer und Kamera-Scan an jedem Datensatz. **Jeder
  Datensatz ist EINE Seite** (keine Reiter, mittig die Sprungleiste, `detail-frame.RecordPane`; ein zweiter Klick auf die gewählte Zeile schliesst ihn wieder – `feed.rowClick`; findet die Suche nichts und ist sie eine Objektnummer, bietet der Feed «<Nr> öffnen» an, solange sie läuft, steht die graue Form; ein Sprung
  bewegt nur die Fläche, die Überschrift landet 56 px unter der Leiste wie die erste in Ruhe). **Der Auftrag beginnt mit der
  Arbeit** (`lib/order-sections`: Schritte, Stücke, Schluss, Geld, Ausgaben, Kosten, dann Nachschlagen; ist jeder Schritt
  fertig, rücken Schluss bzw. Geld nach oben; einmal beim Öffnen bestimmt); am Handy steht nur dieser Abschnitt offen, die
  übrigen sind eine Zeile mit Stand. Eine Seite für alle, keine eigene Oberfläche für die Halle. Ist
  nichts geöffnet, steht dort **«Jetzt»** (meine Aufgabe, die nächsten – je Stelle EINE Zeile mit der Zahl ihrer Aufgaben –, meine Aufträge, die Woche – `components/erp/now.tsx`, E10a;
  am Handy oben in der Liste); ohne Aufgabe **unsere Haltung** («Qualität in allem, was wir tun.» als Bühne mit
  Funktioniert · Einfach · Günstig – `components/erp/haltung.tsx`).
- **Der Kern im Neubau** (Zielbild Fassung 9, `docs/konzept/neubau/`): E0 Vorarbeiten, E1 «Alter
  Kern weg», E2 «Rechnung stellen», E3 «Geld kommt herein», E4 «Offerte bis Schlussrechnung», E5a «Korrigieren und mahnen», E5b-1 «Währung und Kurs» (CHF · EUR), E5b-2 «Zoll, Proforma, Ausfuhrnachweis», E6-1 «Lieferantenrechnung», E6-2 «Einfuhr, Bezugsteuer, Einstand», E6-3 «Belastungen aus der Bankdatei», E7 «Lohn als Geldereignis», E8 «Artikel mit Fassung», E9 «Stück, Ort, Lager», E10a «Schritte, Aufgaben, Zeit, Jetzt», E10b «aufbrauchen bis Auftrag, Jahresstunden, Garantieverlängerung», E11 «Prüfen», E12 «Womit», E13 «Schluss als Tor», E14 «Termine, Fristen, Kosten» und E15 «Wiederholung: Lieferabo und Miete» sind gebaut – Artikel, Vorlagen und Aufträge im Feed, Offerte mit Zusage per Link, Anzahlung, Teil- und Schlussrechnung, eine Rechnung aus dem
  Auftrag per Mail mit QR, Journalnummer lückenlos, Perioden; Zahlungen von Hand, aus der Bankdatei und mit
  Karte, Saldo je Auftrag, offene Posten je Gesellschaft; Lieferantenrechnungen aus dem abgelegten Papier am Auftrag oder an der Gesellschaft mit Kostenart, bezahlt von Hand oder aus der Bankdatei über ihre Zahlungsreferenz; Einfuhr aus der Veranlagungsverfügung, Bezugsteuer abgeleitet, Einstand je Ware (siehe `PROCESS_CORE.md`); der alte Kern ist
  ganz weg (alter Stand `docs/history/2026-12-neubau-e1-*.md`, Entscheide `docs/attic.md`).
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
  Takt schreibt Seite für Seite ab, `services/pages`; eine leere heisst «leer», nach drei Versuchen «nicht lesbar», die nächste kommt trotzdem dran; die KI liest jede Seite über
  `GET …/documents/{nr}/pages/{n}`, auch eine, die noch fehlt), Stichworte und
  Zuordnung durch die KI als Vorschlag; Pflichtfelder in Zeiterfassung, Lohn und Gesellschaft; Senden je Empfänger mit Link ohne Ablauf, Unterschreiben auf `/dokument` (gebeten
  wird erst beim Senden; gezeichnet oder mit der **hinterlegten Unterschrift** der
  angemeldeten Person – sie gehört ihr wie der Passkey, im Konto unter «Sicherheit»).
  **3D-Modell (STEP)** ist ein gewöhnliches Dokument (Art «3D-Modell», Sorte `model/step` an den
  ersten Bytes): der Betrachter (`components/erp/model-view`) zeichnet den Körper im Browser
  (OpenCascade) mit Hüllmass; **die Masse liest EIN Leser am Server** (`domain/step`, AP242-PMI:
  feste Kennung aus dem CAD, Art, Wert, Toleranz, Grafik – Einheit am Wert gelesen, alles mm;
  `GET …/documents/{nr}/model`, im Entwurf `POST …/documents/model`); ein Mass ist im Modell und
  in der Liste anklickbar. **Die KI liest nie die rohe Datei**, nur die Zusammenfassung
  (`step.summary`: Teil, Teile, Masse, weitere Angaben). Am Artikel holt «STEP holen» das Teil aus
  **Onshape** als solches Dokument (E8).
- **Der Assistent** (Bauplan-Phasen 3–5): das «+» als Gespräch wie bei Claude (Schreiben, Aufnehmen im
  Feld, Foto, Datei, Stecknadel; auch auf der Website für Personal); die Antwort live, Wort für
  Wort, als Markdown; Diktieren ins Feld mit Auto-Stopp nach 30 s Stille; die KI bereitet Vorschläge vor – alles, was das ERP kann, mit Probelauf; im Gespräch nur
  «Öffnen», übernommen nur von der Person am Datensatz, genau einmal; «Entwurf» in der Mail; im Wissen
  suchen nach Bedeutung; Deckel in Franken (siehe «Der Assistent»); Rückmeldungen zur Software
  als Notiz an der Betreiber-Gesellschaft («ERP» bzw. «Website» in der Zeile «Stelle»); **Claude über MCP** (lesen, vorbereiten) für
  jeden Claude-Client der Person.
- **Website-Statistik** (eigene, ohne Cookies und ohne IP) im Abschnitt «Website» am Betreiber:
  was Anfragen bringt, Quellen inkl. KI-Assistenten, Karte, Seiten, die Anfragen.
- **Speichern an einer Stelle**: jede Anfrage speichert einmal, am Ende (`core/database.get_db`,
  ganz oder gar nicht); was nach aussen geht (Mails, Dateien, Zahlung, KI), geschieht erst danach
  bzw. nie in einem Probelauf (`core/outside`).

**Nicht vorhanden** (entfernt, nicht abgeschaltet – `docs/attic.md`): Shop, Module
Beschaffen/Verkauf/Ausliefern, «Zahlung (alt)», der alte Kern (Artikel, Auftrag, Instanz, fünf Module,
Beleg; E1), das alte Dokumentmodul (neu gebaut, siehe
oben), der alte KI-Assistent (neu gebaut als «Der Assistent»), Versand-Anbindung, Ereignis-Strom, Feature-Schalter, Kontotyp,
Plausible (ersetzt durch die eigene Statistik). Nie gebaut: Typesense-Suche, HR.

**Offen**
- Der Kern: die Buchhaltung nach `docs/konzept/buchhaltung-plan.md` und `buchhaltung-start.md` (Weg entschieden: das ERP führt, ein Treuhänder prüft; MWST vierteljährlich) (Stand je Regel in `SYSTEM_LOGIC.md`); die Einbauerklärung für eine Baugruppe zum Einbau entsteht noch ausserhalb des ERP.
- Newsletter-Versand über einen Dienst (heute Gmail, 20 je Abgleich), Rückläufer;
  Google Workspace, zentrale Gmail-Signatur, persönliche Postfächer – verschoben.
- Zeiterfassung: Export für die Lohnbuchhaltung, Schichtpläne (`docs/zeiterfassung-spezifikation.md` §12).
- Dokumente: automatische Freigabe einzelner Papiere (nicht gebaut – heute gibt jedes ein Mensch frei); Zugriff von
  aussen auf Dokumente (heute nur über einen Link).
- Der Assistent: Lektionen (ab ~100 Fällen) · «Notiz gehört woandershin» als Handlung
  (`docs/attic.md`) · Massenänderungen
  (eine eigene Handlung im ERP, dann kann die KI sie) · Schwärzen der Bedeutungs-Zahlen.
- Bewusst offen: Shop
  (`docs/backlog.md`), offene-Posten-Liste je Partner, TOTP-MFA.

## Phasenplan
| Phase | Zeitraum | Inhalt |
|-------|----------|--------|
| 1 – Fundament | Mt. 1–5 | Google Cloud, Firebase Auth, Website, ERP Kern |
| 2 – Kernprozesse | Mt. 6–10 | Einkauf + Lieferantenportal, Produktion, Verkauf + Kundenportal, Stripe |
| 3 – Erweiterungen | Mt. 11–16 | NCR/8D, CAPA, Audit, Risiko, ISO 9001, HR, Buchhaltung |
| 4 – KI & Auto | Mt. 17–22 | Bestellvorschlag KI, Semantische Suche, OCR |
| 5 – Advanced | Mt. 23+ | Bexio-Integration, Onshape API, ISO 14001 |
