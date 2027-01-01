# Frontend – Next.js 16 (TypeScript)

> **Ist-Stand.** Wie das Frontend so geworden ist (Testnotizen, Messungen in Chromium,
> verworfene Anläufe), steht in `docs/history/2026-10-frontend-claude-md-chronik.md`. Im
> Zweifel gilt der Code.

## Technologie
Next.js 16 (statischer Export, Turbopack), React 19, TypeScript 5.9 strict, Tailwind CSS 3,
App Router, ESLint 9 (Flat Config `eslint.config.mjs`), Node 22. Dazu: React Query 5
(`@tanstack/react-query`) für **alles, was das ERP vom Server liest** – die Listen des Feeds
und die Detailansichten (siehe «Datenfluss») – und im Konto (`konto/page.tsx`,
`profile-section.tsx`, eigener Client); Firebase 12 (Auth); SimpleWebAuthn 14 (Passkeys,
`lib/passkey.ts`); ZXing (nur als dynamisch geladener Rückfall des Scanners); `clsx` (`lib/utils.cn`,
setzt Klassen zusammen, mischt keine).
- **Firebase bleibt auf 12**: 13 verlangt Node ≥ 24.12, die Workflows bauen mit Node 22.
- **`@grpc/grpc-js` ist per `overrides` gehoben** (kommt nur über Firestore für Node herein,
  das das Frontend nie lädt) – `npm audit` meldet 0 Lücken.
- `next-env.d.ts` ist erzeugt (`next typegen` vor `type-check`, `next build`) und nicht im
  Repo; `npm run lint` ist `eslint .` (`next lint` gibt es nicht mehr).

## Die Website ist NICHT hier – aber Kopf und Fuss kommen von ihr
- Startseite und alle öffentlichen Seiten liefert `website/` (Astro); die CI kopiert dessen
  Ausgabe in `frontend/out`. Hier bleiben die ERP-Pfade – welche, steht EINMAL in
  `website/src/config/site.mjs` (`erpPaths`: `/erp`, `/konto`, `/login`, `/abmelden`,
  `/dokument`, `/agb`, `/datenschutz`, `/impressum`, `/vendor`). Links auf
  Website-Seiten sind schlichte `<a>`.
- **Kopf und Fuss SIND die der Website** (WEBSITE_PLAN Entscheid 60). Der Website-Build legt
  HTML, Skript und ein auf `.ix-shell` beschränktes Stylesheet nach `website/dist/_shell/`;
  `scripts/site-shell.mjs` (läuft vor `dev`, `build`, `lint`, `type-check`, `test`) übernimmt
  es nach `src/generated/site-shell.json` (nicht im Repo; ohne Website-Build ein leerer
  Platzhalter, im Deploy Pflicht über `SHELL_REQUIRED=1`). `components/layout/site-shell.tsx`
  setzt es ein. Wer Kopf oder Fuss ändern will, ändert `website/src/components/Header.astro`
  bzw. `Footer.astro`. **Gleich bis aufs Glas** (gemessen in Chromium, 1440/390 px): Tailwinds
  Preflight wird in `.ix-shell` zurückgenommen (`globals.css`: Laufweite der Knöpfe,
  `vertical-align` der Symbole), `<html lang="de-CH">` wie die Website. Gewollt verschieden:
  Glas und Schleier nur unter `html[data-site]`; im ERP ist die Kopf-Karte deckend weiss mit
  Haarlinie (`--line`).
- Das Frontend schreibt nur den **Anzeige-Cache** (`lib/account-cache.ts`: vier Schlüssel,
  gelesen und geschrieben nur über `cachedRole`/`rememberRole`/`rememberName`/
  `rememberContact`/`rememberPhoto`/`clearAccountCache`; Name, Kontakt und Bild schreibt
  `components/layout/account-sync.tsx`) und ruft `window.inexxioShell.account()`. Die
  Kopfhöhe kommt als `--site-header-h` – nie als Zahl. `lib/site-meta.json` (Name,
  Metadaten) ist generiert von `website/scripts/export-erp.mjs`.

## Starten
```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
npm run build      # next build
npm test           # node --test scripts/*.test.mjs
npm run lint       # eslint .
```
Ausgeliefert wird der statische Export (`out/`) über Firebase Hosting – `next start` gibt es
nicht, ein Frontend-Bild auch nicht.

## Struktur
```
src/app/
├── (public)/agb/        ← AGB (B2B + B2C) – der Anmeldedialog verweist darauf
├── (auth)/login/        ← Magic Link · Google · Passkey (Pop-up ODER Route); verify/ = Magic-Link-Rückkehr
├── (auth)/abmelden/     ← Abmelde-Weg für die Website (ruft logout(), räumt den Anzeige-Cache)
├── (account)/konto/     ← «Mein Konto»: EINE Seite (Person · Adressen · Firma · Newsletter · Sicherheit) – Spiegel des eigenen Benutzer-Datensatzes
└── (erp)/erp/           ← Universal Feed (Master-Detail) – die EINZIGE ERP-Oberfläche;
                           erfassen/ = dasselbe «+» zum Einbetten (die Website zeigt es Personal
                           in einem Rahmen, `html[data-embed]`: ohne Kopf und Fuss);
                           verbinden/ = «Claude verbinden» (MCP: erlauben → zurück zum Client)
src/components/
├── erp/       ← alle ERP-Bauteile (siehe unten)
├── account/   ← account-shell (Kopf mit dem Namen als grossem Wort, Sprungleiste), sections/ (profile, security – Passkeys und Claude kommen aus `erp/person-access`)
├── auth/      ← login-dialog, passkey-nudge, auth-gate (Schutz von /erp und /konto, `staffOnly`)
├── scan/      ← scan-provider (useScan), scan-dialog, use-camera, use-barcode-scanner,
│                doc-scanner (Dokumentscanner) · doc-camera (Bild, Auslöser) · doc-pages (Streifen, Kontrolle, Zuschneiden) – `lib/doc-scan.ts`, `lib/scan-page.ts`
├── form/      ← field + use-field (**der Feld-Baustein**, siehe unten), save-status, kt-section (Konto: Abschnitt, Feld, Datum «TT.MM.JJJJ»; Stile `.kt-*` – Adressbuch und Firmenfeld tragen sie über `cards`/`look`)
└── layout/    ← site-shell, account-sync
src/lib/       ← api.ts · scan.ts · when.ts (auch `NOTHING`) · status-catalog.ts · vocab.ts (beide generiert) ·
                 status-tone.ts · record-status.ts (isStaff) · account-cache.ts ·
                 login-target.ts · legal-forms.ts · feed.ts (was ein Pfad ändert, `TOUCHES`) ·
                 queries.ts (Schlüssel der Detailansichten, `useDebouncedQuery`) ·
                 saver.ts (Kern des Auto-Saves) · web-link.ts · notice.ts · draft.ts (der Entwurf im «+», nur im Browser) · dictation.ts (Diktieren ohne
                 Browser: die Leitung, Text fest und vorläufig – Wächter `scripts/dictation.test.mjs`) ·
                 use-dictation.ts (Mikrofon, Ton-Faden, Sicherheitskopie) · assistant.ts (Gespräche,
                 Vorschläge am Datensatz – die Queries des Assistenten) · pin-point.ts (die
                 Stecknadel: auf eine Stelle zeigen, «Stelle: ERP | …» bzw. «Website | …»; Heimat ist der Betreiber) ·
                 proposal.ts (was ein Vorschlag sagt: jeder Wert `rowsOf`, was fehlt, wo er entschieden wird
                 `planOf`, seine Nachricht `messageOf`, was ein Entwurf nicht übernimmt `leftOver`) ·
                 mail-draft.ts (ein fertiger Entwurf bis in die Eingabe der Person) · open-message.ts (die
                 Nachricht eines Vorschlags mit Namen dorthin – Mail, Anruf, Intern, Notiz)
                 … und **alle Hooks** als `use-*.ts`
                 (use-action, use-dialog, use-outside, use-autosave, use-search, use-profile-completion, use-google-maps,
                 use-maps-key, use-feed, use-feed-lists, use-mail-sync, use-url-params,
                 use-dictation = Mikrofon, Ton-Faden, Sicherheitskopie, Pegel, Wake Lock);
                 nur Kamera und Decoder liegen beim Scanner (components/scan/)
src/types/api.ts ← generiert aus backend/openapi.json – NICHT editieren
```

### `components/erp/` – eine Zeile je Datei
| Datei | Rolle |
|---|---|
| `skeleton.tsx` | **Laden = die graue Form dessen, was kommt**: `Skeleton` (`lines` · `rows` · `block`) und `DetailSkeleton` (ganzes Fenster) – an jeder Stelle, die auf den Server wartet; kein «Lädt …», kein Kreisel. Der Schimmer ist `.erp-skel` (still bei «weniger Bewegung») |
| `fields.tsx` | Grundtöne (das Mikro-Label ist die Klasse `.ix-micro`): `StatusDot` (der eine Zustandspunkt, 6 px), `StatusBadge`, `Row` |
| `detail-frame.tsx` | Anatomie eines Datensatz-Fensters: `DetailHeader`, `RecordIcon` (+ `IconMark`, rotes Zeichen der Aufgaben aus `lib/todo`; «!» = niemand im Personal kann es), `TodoChip` (das Zeichen an der Stelle, Hover «Zu tun»; daneben **«Nehmen»** `TakeTask`, wenn mir eine angeboten ist und ich keine dort habe – das einzige «Nehmen», R78), `TodoAt` (dasselbe Zeichen für einen Block ohne Kachel, in seiner Titelzeile – nie eine Hülle, Wächter `scripts/nehmen.test.mjs`), `HeaderAction`, `DetailBody`/`DETAIL_MAXW`, `RecordPane` (die Seite mit Sprungleiste), `WhenSeen`, `Card` (`info`, `extra`, `todo` = Stelle der Aufgabe mit Zeichen im Titel, `anchor`, `wide`, `jump`, `icon` · `dark` · `dashed` für die Kachelseite), `TileIcon`, `TileRow`, `TileStack`, `SPEC` (Werteraster), `SpecSection`, `ReadField` (Link nur ins Web, `lib/web-link`), `SectionSep`, `TodoChip` |
| `controls.tsx` | Bedienelemente: **die Zelle ohne Beschriftung** `inputCls` (`kt-input kt-cell`), **die eine Beschriftung** `Label` (13 px, `fg-2`, Satzschreibung; Pflicht zeigt das Feld selbst als «| fehlt», nur solange leer – kein `*`), `IconSwitch`, `Segmented`, `Dialog` (modal; das Verhalten aus `lib/use-dialog`), `FieldAction` |
| `search-select.tsx`, `hints.tsx` | `SearchSelect`/`OptionRow` (Liste per Portal am `body`) · **die eine Hover-Blase** `TipHost` (Wurzel-Layout) + `InfoHint`, `ErrorText` |
| `feed-panel.tsx`, `detail-pane.tsx` | Die zwei Hälften der Feed-Seite: Liste (Suche, Filter als Symbole, «Zu tun» als Kachel – ohne Filter wartet die graue Form höchstens 1 s auf die Aufgaben, `feed.feedWaits`, damit nichts springt –, Zeilen, darunter die Fundstellen in Nachrichten `MessageHits`) · Detail (was angelegt wird oder ausgewählt ist, im `ErrorBoundary`; **jede Ansicht und das «+» laden erst beim Öffnen**, `next/dynamic` mit `DetailSkeleton`) |
| `now.tsx` | **«Jetzt»** (E10a) – statt der leeren Seite: meine Aufgabe mit «Loslassen», «Als Nächstes» (drei), «Meine Aufträge» mit n/m; eine Zeile öffnet den Datensatz, **kein «Nehmen» hier** (R78, Wächter `scripts/nehmen.test.mjs`); am Handy oben in der Liste (`compact`), ohne Aufgabe die Haltung (`qk.now`) |
| `haltung.tsx` | **Unsere Haltung** (ohne Aufgabe unter «Jetzt») – «Qualität in allem, was wir tun.» mit Funktioniert · Einfach · Günstig, Bilder freigestellt `public/brand/haltung-<art>-<prüfsumme>.webp` (neue Fassung = neuer Name, sonst zeigt der Browser bis zu 8 Tage die alte): im leeren Detailbereich eine **Bühne** (links Satz und Grundsätze, rechts EIN Bild, alle 6 s der nächste, Klick wählt); am Handy oben in der Liste alles auf einmal (`compact`: drei Zeilen, Bild links, derselbe Takt hebt eine nach der anderen hervor; nur ohne Suche und Filter) |
| `ui/` | **Allgemeine Bauteile** (Tabelle unten): `action.tsx` (`ACT_H`, `ActionButton`, `Steady`, `RowActions`, `StageAction`) · `ledger.tsx` (`LedgerRow`, `Amount`) – Lohn, Zeit und Feed lesen sie von hier |
| `object-select.tsx` | **Jedes Referenzfeld** («welchen Datensatz meinst du?»), Kamera im Feld |
| `address-field.tsx`, `address-book.tsx` | Jede Adress-Eingabe (Google Places; EINE Suche je Feld, `lib/use-place-search` – ein Neuzeichnen setzt sie nie neu auf, sonst geht der gewählte Vorschlag verloren) · das Adressbuch einer Person (zwei Konten) |
| `company-field.tsx` | Firmenzuordnung einer Person (Konto und ERP) |
| `person-access.tsx` | **Der Zugang einer Person** (Konto «Sicherheit» und ERP-Abschnitt «Sicherheit», `owner` und `cards` wie `AddressBook`): `PasskeyList` (entfernen; einrichten nur im Konto) · `ClaudeList` (erlaubt, zuletzt benutzt, trennen) · `SignOutEverywhere` (überall abmelden, mit Dialog); Schlüssel `qk.access` |
| `history.tsx` | **Der Verlauf** – EINE Komponente an jeder Detailansicht: `useHistory` (`useInfiniteQuery`, Seiten vom Server, «ältere laden» beim Rollen), oben die Filter Alles · Nachrichten · Dokumente · Änderungen (der Server filtert, der Filter ist Teil von `qk.history`), je Tag eine Linie, je Eintrag die eine Zeile `communication/timeline.Entry` (Symbol, was, wer, Nummer, Uhrzeit, Inhalt); Änderungen je Handlung technisch (`feld: alt → neu`, Festbreite); der Abschnitt «Verlauf» für jeden Datensatz ausser Person und Firma: `HistoryCard` (am Handy zugeklappt mit dem letzten Eintrag, `lastLine`), oben `communication/record-composer.tsx` (dieselbe Eingabe wie an der Person, nur intern, auch an der Firma, U125). Stile `.erp-hist` · `.erp-ev*` · `.erp-fil` |
| `communication.tsx` + `communication/` | Kommunikation an Person (oben auf der einen Seite, kein Reiter) und Firma (Abschnitt «Verlauf»): die Ansicht (`communication.tsx`: Postfach, `History`, Eingabe) · `timeline` (die eine Zeile `Entry`, die Nachricht, die Tageslinie, die wartende Mail) · `composer` (einzeilige Eingabe, **ein** Zustand `Draft`, «Rückgängig»; nimmt jeden fertigen Entwurf aus `lib/mail-draft`: eine Mail mit Dokumenten oder die Nachricht eines Vorschlags mit Schloss, Cc, Bcc, «Betrifft» und Zeitpunkt – «aus Vorschlag – mit «Senden» erledigt»; «Entwurf» lässt die KI den Text schreiben, «[prüfen: …]» hält das Senden auf) · `attached` (die Zeilen «Betrifft» – `Concerns`, auch die Person des Datensatzes, wenn sie nicht Empfänger ist, mit ✕ – und «Dokumente» einer Mail) · `people` (Personen als Chips: «An», «Cc», «Bcc», das Schloss) · `mailboxes` (Postfach) · `shared` (Person, Arten, Versand Mail · Rundschreiben · Newsletter – `DELIVERIES` aus `lib/vocab`) |
| `user-detail.tsx`, `user-overview.tsx`, `organization-detail.tsx` | Die Detail-Ansichten von Person und Firma (das Dokument: `document-detail.tsx`) |
| `new-record.tsx` | Person und Firma anlegen (Entwurf; `initial` = vorausgefüllt aus einem Handgriff). Die Person mit **denselben Abschnitten wie ihr Datensatz** (Person · Adressen · Firma · Rolle); das Adressbuch läuft im Entwurf (`AddressBook.draft`: dieselbe Maske, die Anschriften bleiben im Browser bis «Anlegen») |
| `capture/` | **«+» = der Assistent – EIN Gespräch wie bei Claude** (Phase 5): `plus` (die Wölbung, aus der das Blatt wächst – ERP und Website-Rahmen, überall am rechten Rand) · `capture-sheet` (die Eingabe: **das Feld bleibt immer stehen**, Enter = senden; 📷 = der Dokumentscanner (`DocScanner`; mehrere Seiten → EIN PDF am Server), 📄 eine Datei – beide hängen sie an die Nachricht (Korb), auch mit Ctrl+V oder hineinziehen; 📌 Stecknadel als Chip «📍 …» (`lib/pin-point`); 🎤 Diktieren: der Text erscheint im Feld, während man spricht (`useSpoken`; das Vorläufige nur in der Anzeige), in der Leiste ✕, Zeit, Pegel, ■; eine Tondatei wird ebenso Text («schreibt ab …» im Feld); gesendet von der Person; was im Feld steht, ist der Entwurf `lib/draft` (nur im Browser, bleibt beim Schliessen) – **vor dem Senden entsteht nichts**; darüber das Gespräch – Blasen (die KI als Markdown, `markdown.tsx`) und Vorschlag-Karten; während die KI antwortet, live jeder ihrer Schritte, dann ihr Text Wort für Wort, und ➤ wird zum Stopp (`api.stopTalk`); «←» zurück zur Übersicht: «Offene Gespräche», «Neu anlegen», «Zuletzt»; nicht schliessbar, solange eine Aufnahme noch nicht Text ist; `host` = wo die Stecknadel zeigt) · `handgriff-card` (**ein Vorschlag** – Zeile, Datensatz, Quelle, **jeder Wert in Worten** (`proposal-values`; alt → neu, ein langer Text klappt auf, die Abweisung des Servers steht am Wert) und «Fehlt noch: …»; was der Knopf tut, sagt `lib/proposal.planOf`; im Gespräch nur **Öffnen** (Entwurf über `DRAFTS` – ein Dokument mit Datei, Art, Name und Referenzen; jede Nachricht in die Eingabe einer Person, `lib/open-message`; sonst der Datensatz über `useErpNav` – die Karte dort scrollt ins Bild und leuchtet, `want` ↔ `useWanted`) und ✕; am Datensatz (`at="record"`) **Übernehmen** (gesperrt, solange etwas fehlt – daneben «Von Hand erledigt»), «Entwurf öffnen» (eine E-Mail immer) oder «Öffnen» am Formular mit seiner Vorschau – die Offerte ausgefüllt, `order-form.proposeMoneyForm`) · `dictation-bar` (✕, Punkt, Zeit, Pegel, ■) · `markdown` (Markdown als React-Elemente, nie HTML; Wächter `scripts/markdown.test.mjs`) · `capture-context` (`openDraft` – der Entwurf, gehalten von der Feed-Seite bzw. `/erp/erfassen`) · `proposal-left` (was aus einem Vorschlag nicht in den Entwurf oder die Eingabe passte, oben genannt – gerechnet von `lib/proposal.leftOver`) |
| `pinned.tsx` | **Meine offenen Vorschläge** im Verlauf (`History`): dieselbe Karte, hier mit alt → neu und «Übernehmen»; ohne einen steht nichts da; Sprungziel `data-todo="handgriffe"` |
| `signature-pad.tsx` | Die Fläche zum Unterschreiben (Dokumentseite, Dokument im ERP, hinterlegte Unterschrift im Konto) |
| `documents.tsx`, `document-detail.tsx`, `document-overview.tsx`, `document-draft.tsx`, `document-field.tsx`, `compose-chat.tsx`, `legal-texts.tsx` | **Dokumente** (`docs/dokumente.md`): Kacheln unten an jedem Datensatz · die Seite eines Dokuments (ein Etikett vom Server `stamp`, z. B. «gebucht als Lieferantenrechnung …» – E6-1; Unterschriften: je Block «Anfragen» · «Unterschreiben» · «Unterschriebenes Papier ablegen», Löschen) · **der eine Entwurf** (Scannen · Datei · Verfassen) · ein Pflichtfeld mit Dokument · Verfassen im Chat · AGB/Datenschutz der Gesellschaft |
| `model-view.tsx`, `lib/model.ts`, `lib/model-scene.ts`, `lib/model-controls.ts` | **3D-Betrachter** (STEP; Szene ohne React, wiederverwendbar), Navigation wie im CAD (drehen um den angefassten Punkt, schieben mit rechter Taste/Shift/zwei Fingern, zoomen zum Zeiger, «Einpassen» und Doppelklick), Höhe folgt der Breite: Körper aus OpenCascade (`/vendor/occt-import-js-<Version>/`, `scripts/vendor-occt.mjs`, geladen beim ersten Modell), Masse vom Server (`documentModel` · `modelOfDraft`, nie im Browser gelesen), anklickbar im Modell und in der Liste (`picked`, `glow`, `onPick`), Hüllmass; in `DocumentPaper` für jedes 3D-Modell |
| `lock.tsx` | **Das Schloss** (`services/viewers`): `LockButton` (abschliessen – zuerst nur ich – ↔ öffnen), `LockPeople` (wer es sieht – jede Person, auch von aussen; über `communication/people.People`), `LockMark` (das Zeichen, im Hover wer) – in Dokument-Entwurf, Eingabe einer Nachricht, Dokumentseite, Kachel und Nachricht |
| `held-inquiries.tsx` | **Aussortiert** – Spam aus dem Formular der Website über dem Verlauf einer eigenen Gesellschaft, mit «Kein Spam» · «Spam» (`qk.held`, Sprungziel `data-todo="aussortiert"`) |
| `obj-id.tsx`, `ident-text.tsx`, `iban-field.tsx` | **Kennungen lesbar** (`lib/ident`, Server `services/lookup.plain`): eine Nummer, die sich öffnen lässt, ist eine graue Marke; Nummern in Dreier-, IBAN in Vierergruppen – der Abstand ist CSS, gespeichert und kopiert wird ohne; gesucht wird in beiden Formen (`identMatch`) |
| `erp-shell.tsx`, `ui/wave-sheet.tsx`, `feed-gestures.tsx`, `communication/compose-frame.tsx` | **Die Hülle am Handy**: nach unten ziehen lädt neu, in der Liste und am offenen Datensatz (`PullRefresh`, dort in `RecordPane`; nur ganz oben, Getipptes bleibt); Liste hinter der Wölbung links (vom Start an, dahinter der eigene Datensatz: `erp/page` `home`), «+» in der rechts – dieselbe `FeedPanel`-Instanz, Scrollstand und Suche bleiben (`WaveSheet` = React-Hülle um `lib/wave`, den Kern ohne React, den auch die Website liest) · Zeile zur Seite, Liste neu laden · Schreiben als Blatt über den ganzen Bildschirm (`lib/use-visual-frame` misst über der Tastatur) |
| `ui/slide-rail.tsx`, `lib/use-slide.ts` | **Die Bahn mit Ziel** – einen Schritt erledigen, löst genau einmal aus; dieselbe Grundlage wie Kommen und Gehen (`time/time-swipe`) |
| `template/` | **Vorlage** (E2, Kachelseite mit `template-overview`; `TemplateLine`, `TemplateRelease`): `template-detail` (Kopf mit der jüngsten Fassung als «Nr-n»; «Fassung n» nur in der Liste der Fassungen; der Name frei nur vor der ersten Fassung, danach im Feld «Name» beim Freigeben der nächsten (`template-flow`); die Auswahl im neuen Auftrag zeigt «Nr-n Name der Fassung» (`ObjectSelect` mit `nr`); Abschnitte Grundlage · Ablauf · Fassungen · Verlauf), `template-line` (**dieselbe Linie wie am Auftrag, zum Bearbeiten**: Punkte rein in `lib/template-line`, «+» fügt einen Schritt ein, der Editor steckt im Punkt, der Anteil an «Anzahlung», `FinishChoice` an «Ware hinaus»), `template-steps` (E10a: Start als drei Kacheln Ohne Stück · Neue Stücke · Vorhandene Stücke, die Schritte mit Was, Anleitung, «Wer kann das?» als Knöpfe der Fähigkeiten, Wo, Immer · Manchmal ohne Vorbelegung, verschieben, entfernen; E11 je Schritt die **Prüfpunkte**: Frage, Antwort als Knöpfe aus `CHECK_WORDS.form`, «Gut ist» Ja · Nein bzw. Soll, Toleranz und Einheit, «Wer prüft?» mit «Am Foto erlaubt», «Wenn nicht gut» nur mit Soll, «Werte bei einem Los»; die Form rein in `lib/template-draft` (`checkOut`: nur die Teile der Form); die Abweisung am Feld `content.steps.<i>.<feld>` bzw. `….checks.<j>.<feld>`; E12 je Schritt «Womit» in `template-uses` – Artikel und Menge je Stück, leer beim Betriebsmittel, Abweisung `….uses.<j>.<feld>`); in `template-detail` je Fassung der Zustand (gilt · abgelöst · wartet auf Bestätigung · nie gültig) und «Bestätigen» (T9) am Teil `fassungen`, `template-flow` (die Grundlage: Name, Start, Verrechnung; «Fassung n freigeben» erst nach einer Änderung – dann das Band «Geändert. Gilt erst, wenn Sie Fassung n freigeben.» mit «Verwerfen», Zustand aus `lib/template-draft`; sonst `GateLock` mit dem Satz des Servers), `new-template` |
| `article/` | **Artikel** (E8): `article-detail` (Kachelseite: Überblick mit «Ersetzt durch» · «Ersetzt» (`article-overview`), Bestand – drei Stücke, der Rest auf einen Klick (`ArticlePieces`) –, Inhalt, Fassungen, Stammdaten, Verlauf; die Freigabe ist eine eigene Kachel neben dem Inhalt; vor der ersten Fassung steht der Inhalt vorne; der Name autospeichert nur vor der ersten Fassung, danach geht er mit der Freigabe; je Fassung Zustand als Etikett («aufbrauchen, spätestens bis …»), Onshape-Link, STEP mit «3D ansehen», der Stand der Nummer in Onshape mit «Nummer nach Onshape» (`may_rewrite`), «bestätigt von», «Bestätigen» nach `may_confirm` sonst `confirm_problem`, «Etikett» druckt `api.articleLabel` über einen verborgenen Rahmen, `lib/print-paper.printHtml`; gibt die Freigabe einen neuen Artikel, springt es dorthin), `article-content` (Einheit als Knöpfe, Rückverfolgung · sicherheitsrelevant · Reifegrad · Betriebsmittel als Wahl ohne Vorbelegung mit Erklärung im Hover, Spezifikation als Merkmale (`article-tags`: Etiketten mit ✕, Enter oder Komma fügt an, Vorschläge über `api.articleTags`, die Abweisung am Merkmal `content.spec.<i>`), Zolltarifnummer, Ursprung; Onshape: Link (öffnet Onshape), «Lesen», Version und Teil, «STEP holen» (mit «3D ansehen»), «Ohne Onshape», Hinweis «gilt erst mit der nächsten Fassung»), `article-release` (die Frage «Passt das neue Teil überall?» Ja · Nein («Im Zweifel Nein»), bei Ja aufbrauchen («Spätestens bis» und «Bis Auftrag fertig ist» freiwillig) · gesperrt; Vergleich, Folge neue Nummer bzw. zweite Person; Prüfen über `useDebouncedQuery` → `api.checkArticle`, sonst `GateLock`), `article-books` (Stammdaten mit Auto-Save, «Aktiviert» mit Wert, Tag und `DocumentField` `article.purchase`), `new-article`; der Zustand rein in `lib/article-draft` (Wächter `scripts/article-draft.test.mjs`) |
| `piece/` | **Stück** (E9, Kachelseite mit `piece-overview`): `piece-detail` (Kopf mit «Etikett»; Abschnitte Stück (Herkunft, Los, Zeugnis als `DocumentField` `piece.certificate`, Einstand) · Ort (die Kette der Halter, «Umlagern nach» über `ObjectSelect`) · Sperren und verschrotten (Grund; ab CHF 500 oder ohne Preis «Auftrag zum Verschrotten erstellen», sonst `GateLock` mit `scrap_problem`) · Verlauf), `article-stock` (Abschnitt «Bestand» am Artikel, `TodoAt part="bestand"`: je Fassung, «Eingang» mit Herkunft ohne Vorbelegung, Lieferant, Los, Zeugnis, offene Ware-Zeile `api.openLines`, Grund, Halter; die Abweisung am Feld), E12: der Rest im Abschnitt «Stück» und in `PieceLine`, der Abschnitt «Verbaut» (Steckt in · Enthält · Wo steckt das Los), `order-pieces` (Abschnitt «Stücke» im Auftrag: greifen, loslassen, ein gesperrtes nur mit Grund), `piece-ui` (Zustand als Etikett, Zeile `PieceLine`; `findPiece` · `findHolder` über `api.searchPieces` – Stück greifen mit Zustand im Namen, Umlagern mit den Lagerplätzen zuerst, dann Personen und Firmen). Am Stück die Lieferantenrechnung (`PieceOut.bill`); `ObjectSelect.error` zeigt die Abweisung am Feld. Der Scan eines Stücks im laufenden Auftrag öffnet den Auftrag (`ObjectResolution.opens`, `erp/page.openByObjectId(…, scanned)`) |
| `order/` | **Auftrag** (E2–E5): `order-detail` (Kopf mit EINEM roten Hauptknopf nach `next` – er springt zum Geldpunkt und öffnet dort das Formular, `order-form.openMoneyForm`; Band, Linie, darunter zugeklappt Stücke · Ausgaben · Kosten · Gehört dazu · Kunde · Wiederholen · Stammdaten · Verlauf), `order-overview` (das schwarze Band `.erp-gist`), **`order-line`** (die Linie: `useOrderLine` rechnet einmal über `lib/order-line` für Band und Linie; je Punkt der bestehende Baustein `StepBody`, `FinishBody`, `MoneyBody`, `PiecesBody`; Bausteine in `components/erp/flow-line`), `order-steps` (E10a, `StepBody` am Punkt; «Geht nicht?» = «Ich muss warten» (`order-dates.WaitForm`) oder «Nicht nötig»: je Schritt Was, Wer, Wo, wer dran ist, der Stand je Stück aus `STEP_WORDS`, das Zeichen der Aufgabe mit «Nehmen» (`TodoAt part="step:<n>"`); «‹Schritt› erledigen» mit dem Scanner (nur die Stücke, die dort dran sind, `restrict`), «Ohne Scan» mit Stück und Grund, «Nicht nötig» mit Grund; Protokoll mit «Rückgängig» bzw. «Zurücknehmen» mit Grund; Stunden je Person; `qk.orderSteps`; E11: hat der Schritt Prüfpunkte «wer es macht», kommt nach der Wahl des Stücks die Eingabe der Antworten (`DoneForm`), an einer wartenden Einheit «Prüfen» für die zweite Person (sonst im Hover warum nicht), «Nacharbeit k von n», je Antwort im Protokoll mit «Berichtigen»), `order-uses` (E12: je Schritt «Womit» mit der Zeile «gebraucht \| frei \| fehlt», beim Erledigen die Quellen – «Stück wählen», «Weiteres Stück», Vorschlag der ältesten, ohne Scan ein Grund (ein vorbelegtes Betriebsmittel ohne) –, die Entnahmen im Protokoll, der Abschnitt «Material» am Teil `material`: «Verrechnen» bzw. «Anrechnen» vorbelegt mit dem Einstand, «Im Preis enthalten» bzw. «Beigestellt», «Alle im Preis enthalten»), `order-checks` (E11: die Eingabe je Form – Ja/Nein, Zahl(en) am Los, Text, Foto als Dokument am Auftrag, Unterschrift auf der Fläche, Prüfmittel freiwillig über `findPiece`, «Am Foto geprüft» nur wo erlaubt; die Prüfpunkte eines Schritts mit «Weglassen»; rein in `lib/check-answers`, Wächter `scripts/check-answers.test.mjs`), `order-deviations` (E11: Abweichungen am Teil `abweichungen` mit «Bestätigen» (T8) oder dem Satz des Servers, «Anders gemacht» mit «Kostet es den Kunden etwas?» ohne Vorbelegung, «Verrechnen?» mit Menge, Einheit, Preis – 0 = Kulanz; der Vorschlag einer neueren Fassung am Teil `fassung` mit «Übernehmen» bzw. `adopt_problem` und «Bisherige behalten» mit Grund), `order-buyer` (Abschnitt «Kunde»: die Person, mit Firma «Firma <Name>» · «Privat», gesperrt mit `why_buyer`), `new-order` (bei Start «Neue Stücke» Artikel und Anzahl). **Das Geld** (`order-money.MoneyBody` je Geldpunkt; Stand, Als Nächstes und Positionen am Punkt `line.money`, die Papiere an ihrem; Rot nur im Kopf des Auftrags): `MoneyNotes` («storniert», Lieferstopp `delivery_hint`) · `order-stand` (**Stand**: «Offen X von Total» mit Zustand als Etikett aus `MONEY_STATES`, bezahlt, «fällig seit …» fett, nie rot) · `order-next` (**Als Nächstes**: genau EINE schwarze Handlung – die nach `MoneyOut.next`, sonst die erste mögliche, nie Ablehnen, Teilrechnung, Ausbuchen, Behalten, Stornieren oder eine Zahlung ohne Offenes –, alles andere dieser Stufe unter «Weitere ▾» (`.erp-menu`); ein gesperrter nächster Schritt ist `GateLock` mit `why_*`; Handlungen späterer Stufen stehen nicht da) · `order-form` (`MoneyFormHost`/`useMoneyForm`: **nur ein Formular offen**, jedes mit «Zurück»; offen ersetzt es die Knöpfe) · `order-timeline` (`MoneyRows`: **Papiere und Zahlungen** eines Punkts, `placeOfEvent`, je Ereignis eine Zeile mit Stand als Etikett – Offerten (`OfferOut.doc_date`), Ablehnung, Zusage, Rechnungen, Quittungen, Zahlungen, Ausbuchung, Gutschrift; eine gegengebuchte Zahlung steht mit ihrer Gegenbuchung als EINE durchgestrichene Zeile; ein Klick klappt auf: an der Rechnung fällig, offen, gutgeschrieben, Mahnungen, die nächste Mahnstufe, «Zahlungsbefehl ablegen» (`money.collection`), «Gutschrift»; an der Zahlung «Quittung senden», «Mit Karte erstatten», «Gegenbuchen» – je nach `can_*` · `may_*` vom Server) · `order-lines` (**Positionen**: Art Ware · Arbeit, «Wo und woran?» nur mit Auslandsbezug (`money.abroad`) oder wenn der Server es am Feld verlangt; `LineList`, je Position eine Zeile, der Editor nur für die angeklickte, «+ Position» als Zeile; Einheit aus `MONEY_UNITS` als Knöpfe, Steuer nur bei mehr als einer Wahl; bei Ware mit Export (E5b-2) Zolltarifnummer (Regel `vocab.HS_RULE` im ⓘ), Ursprung als Knöpfe aus `vocab.ORIGIN_FIRST` und «andere …», Zollwert je Einheit bei Preis 0, der Satz des Servers an `problem_field`; «Garantieverlängerung» (E10b) als Link, offen Stück (`ObjectSelect` mit `piece-ui.findPiece`) und Monate; nach der Zusage zugeklappt) · Summen je Satz nur bei mehr als einem Satz · **Bedingungen** als eine Zeile mit «ändern» (Zahlungsfrist, Eigentum ohne Vorbelegung – offen, solange es fehlt; im Ausland Lieferbedingung aus `vocab.INCOTERMS` und Montage aus `vocab.ASSEMBLY`, Pflichtwahl ohne Vorgabe, mit Export Lieferbedingung und Ort Pflicht mit dem Satz `incoterm_need` – `order-place`, darunter Halt und Hinweise zum Ort der Leistung und «Ausfuhrnachweis ablegen» im Feld `money.export_proof`). Eine Position trägt ihre Art (Ware · Arbeit · Dienstleistung) und bei Arbeit den Ort (`vocab.WORK_PLACES`); die Codes kommen je Art und Ort (`money.codes['work:site']`). Die Formulare: `order-offer` (Offerte mit «gültig bis» und Anzahlung, Zusage, Ablehnung, Anzahlungs-/Teil-/Schlussrechnung `IssueForm` – über 0 mit Export «Proforma stellen» (`issueLabel`, Wort vom Server `invoice_word`); `PaperButtons` – Senden schwarz, Vorschau und «Ohne Mail» leise, «Endgültig …» nie rot; `BackButton`), `order-payments` («Bestätigung senden» an jeder Zahlung und Rückzahlung nach `can_confirm`, Zahlung, Ausbuchung, Rückzahlung mit `refund_note`, Überzahlung behalten, Gegenbuchen, Karte erstatten), `order-correct` (Gutschrift ganz · je Position · je Satz aus `vocab.CREDIT_MODES`, Mahnung mit `lead`, Storno mit Gebühr – Rechtsgrund aus `vocab.FEE_KINDS` ohne Vorbelegung, Erklärung im Hover, keine Prüfung der AGB; `invoiceCfg`: überfällig gelb, nie rot), `order-paper` (Leistungsdatum `ServiceDate`, Mail eines Papiers `useOfferPaper` über `lib/mail-draft`), **Der Abschnitt «Ausgaben»** (E6-1, eigener Abschnitt unter «Geld» mit Eintrag in der Sprungleiste, `order-money.OrderSpend` → `order-expenses`; «Geld» = was der Kunde zahlt, «Ausgaben» = was der Auftrag kostet, je im ⓘ): je Lieferant ein Beleg `out` mit seinen Rechnungen (offen je Rechnung, Zahlung, Ausbuchung, Behalten, Gegenbuchen über `/money/vouchers/{id}/…` – nie online, keine Bestätigung), darüber die abgelegten Papiere «Lieferantenrechnung», die auf die Buchung warten; `bill-sheet` (**Lieferantenrechnung buchen** als Blatt, vorbelegt über `bill-seed`; geht alles auf, steht die Vorschau beim Öffnen da, sonst springt es zum ersten fehlenden Feld: Lieferant, Nummer, Datum, Fälligkeit, Positionen Ware · Kosten · Bezugskosten (je mit Erklärung im Hover) mit Code aus `purchase_codes` – der Satz mit Prozent am Tag der Rechnung aus `vocab.PURCHASE_RATES` (nur Anzeige), die MWST je Satz wie gedruckt, Vorschau des Servers mit Hinweis über 0.05; Gutschrift des Lieferanten mit Grund; E6-3 die **Zahlungsreferenz** (QRR oder RF…, vorbelegt aus dem Gelesenen, geprüft am Server, Abweisung am Feld `pay_reference`), an der Rechnung im Teil «Ausgaben» als «Ref. …»; die Abweisung am Feld `lines.<i>.…` · `taxes.<i>.…`; Bezugsteuer gerechnet, nie gedruckt – E6-2); `import-sheet` (E6-2: **Einfuhr buchen** als Blatt – Papier links, «Belastet von», an der Gesellschaft die Kostenart, Nummer, Datum, Fällig, Einfuhrsteuer CHF, Buchen ohne Vorschau; `LandedTable` = der Einstand je Ware unter den Ausgaben des Auftrags); in `order-expenses` dazu die wartenden Verfügungen und der Knopf «Einfuhr buchen». `order-currency` (E5b-1: Segment «CHF · EUR» aus `vocab.SALE_CURRENCIES` bis zum ersten Papier, danach nicht mehr da; die Kurszeile unter dem Stand, Quelle im Hover; das Zahlungsformular fragt in EUR «Gutgeschrieben» bzw. «Belastet» in CHF). Eine Abweisung steht am Feld ihres Pfads (`lines.<i>.…` · `rates.<i>.…`). Am Handy wird eine Objektnummer nie gekürzt, nur die Zusätze brechen um (`.erp-tl-*`, Container-Abfrage). **R82:** kein `<select>` in `order/` und `template/` (ESLint, Gegenprobe in `scripts/house.test.mjs`) |
| `order/order-finish.tsx`, `company-finish.tsx` | **Der Schluss** (E13): Abschnitt «Schluss» am Auftrag (`TodoAt part="schluss"`, `qk.orderFinish`): je Stück das Ziel als Knöpfe aus `vocab.FINISH_WORDS`, «Abschliessen» mit dem Scanner (`expected`) oder ohne Scan mit Grund, sonst der Satz des Servers; «Zurücknehmen» mit Grund; Konformitätserklärung erstellen (Etikett ihres Stands); Befunde ohne Nachweis mit «Bestätigen»; Lieferschein und Prüfprotokoll. An der eigenen Gesellschaft: Fähigkeiten mit Nachweis, wer die KE unterschreibt, Garantiefälle je Jahr (`qk.companyFinish` · `qk.claims`). Dazu: Schluss in der Vorlage (`template-steps.FinishChoice`, «Konformitätserklärung, wenn» am Ja/Nein-Prüfpunkt, rein in `lib/template-draft`), Konformität am Artikel (je Zeile eine), Stücke und Garantiefall an der Position (`order-lines.LinePieces` · `ClaimField`), Garantie und «Abteilen» am Stück, «Gültig bis» am Dokument |
| `piece/piece-conformity.tsx`, `lib/machine-draft.ts` | **Konformität**: die Mappe am Stück (einordnen, Angaben, je Punkt ein Dokument oder ein Satz; was fehlt, sagt der Server) · der Entwurf von Risikobeurteilung und Betriebsanleitung im Browser, bis das Papier in der Mappe ist (`ComposeSeed.machine`, direkt am Dienst, nie still wiederholt) |
| `week.tsx`, `deadlines.tsx`, `company-year.tsx`, `order/order-dates.tsx` · `order-parts` · `order-costs` · `new-order-removals`, `piece/piece-asset.tsx` | **E14**: die Woche unter «Jetzt» (`useWeek`; am Handy zugeklappt) · «Fristen» an Stück, Person, Firma (`TodoAt part="fristen"`, «Starten» über `capture.startOrder` in den Auftrags-Entwurf) · Jahr und Anlagen der Gesellschaft (nur Admin) · Termin am Schritt · «Gehört zu» und «Gehört dazu» · Kosten (nur Admin) · was aus dem Gerät kommt (`lib/removal-draft`) · die Anlage am Stück (Klassen `vocab.ASSET_CLASSES`). Summenzeilen: `ui/ledger.SumLine` |
| `order/order-add-step.tsx` | **«Schritt dazu, nur hier»** (R86): das Formular am «+» der Linie, `StepEditor` der Vorlage ohne `place`, dazu «Warum?»; wo das «+» steht, sagen `order-line.slotsOf` und `StepsOut.places` |
| `lib/order-line.ts`, `lib/jump.ts`, `detail-frame.useFold` | **Ordnung am Auftrag**: die Punkte der Linie, was dran ist, was daneben steht (rein, `order-line.test.mjs`) · der eine Sprung (`jumpTo`, `jumpToPart`, `jumpWhenThere`) – öffnet zuerst alles mit `data-fold`, nie `scrollIntoView` · `Card fold={{line, parts}}` + `FoldPage` = Zuklappen, der Inhalt bleibt im Baum. `ActionButton worded` = Wort am Knopf · `.erp-box` = grauer Kasten mit weissen Feldern · `DetailClose` = ✕ im Kopf ab 768 px · ohne Maus 44 px (`@media (hover: none)`) |
| `lib/version-draft.ts`, `use-version-draft.ts`, `version-draft-note.tsx` | **Der Entwurf einer Fassung** (Vorlage, Artikel) im Browser, mit Band, «Verwerfen» und «veraltet» |
| `company-move-preview.tsx` | **Was eine Umbuchung ändert** (`api.previewLedgerMove`, je Zeile vorher → nachher) – beim Umbuchen und bei der Buchung des Treuhänders |
| `gate-lock.tsx` | **Das Schloss eines Tors** (R84): `GateLock({ sentence })` – der Satz des Servers statt eines toten Knopfs |
| `company-books.tsx`, `company-money.tsx`, `company-rates.tsx`, `company-expenses.tsx` | Abschnitt «Geld» an der eigenen Gesellschaft (E3, jedes Personal): **Ausgaben** (E6-1, `company-expenses`: Lieferantenrechnungen und – E6-2 – Einfuhren ohne Auftrag je Lieferant und Kostenart – dieselben Bauteile wie am Auftrag, das Zeichen der Aufgaben `money-bill:…` · `money-pay:…` am ganzen Teil `ausgaben`) · **Offene Lieferantenrechnungen** (`qk.payables`, Summe je Währung, ein Klick öffnet Auftrag oder Gesellschaft) · **Offene Posten** (`OpenItems`, `qk.openItems`, 30 je Seite mit «Mehr laden», fällig rot, ein Klick öffnet den Auftrag; je Posten seine Währung, oben die Summe je Währung – E5b-1) · **Bankdatei einlesen** (`BankFile`: XML wählen → Vorschau des Servers gruppiert zugeordnet · schon erfasst · ohne Zuordnung mit Grund → «<n> Zahlungen übernehmen» mit derselben Datei, danach «<n> gebucht» und der Bankauszug als Dokument; eine Zeile ohne Zuordnung bucht man am Auftrag; E6-3: darunter die eigene Gruppe **«Belastungen»** (`Debits`, `BankDebitRow` – je Zeile die Lieferantenrechnung mit Lieferant und Ort, zugeordnet nur über die Zahlungsreferenz; der Betrag mit «−»; «<n> Zahlungen übernehmen» zählt beide Seiten)) · **Bücher** «Abgeschlossen bis», Abschliessen nur der Admin, nur vorwärts · **Kurse** (E5b-1, `company-rates`, nur am Betreiber und nur der Admin, `qk.rates`): je fremde Währung zwölf Monate und der nächste als `LedgerRow`, «Kurs eintragen» · «Berichtigen» an der Zeile, dort das Zeichen der Aufgabe `money-rate:…` (Teil `geld`) |
| `pay/` | **Lohn** (Durchläufe 1–3): `pay-card` (Bereich «Lohn» im Personendatensatz, Kacheln Anstellung, Abrechnungen, Personalangaben – Anstellung = die Verträge aus `time/time-contracts`, der Stand des Arbeitsvertrags steht am Vertrag (`contract_document` · `contract_signed`, auch für die Person), «Vertrag verfassen» öffnet den Entwurf mit Art «Arbeitsvertrag»; Personalangaben), `staff-facts` (je Art eine Zeile mit Stand gemeldet · bestätigt, «Ändern ab …» · «Berichtigen» · «Beenden ab …» (Ausweis, Ehegatte, weitere Stelle) · «Entfernen»; Länder und Kantone als Auswahl, Ausweis und Verfügung als `DocumentField` (nur im ERP); dieselbe im Konto; Arten, Titel und Wörter generiert aus `lib/vocab` (`STAFF_FACT_*`), übersetzt über `lib/lang.useWords`), `pay-rates` (Lohn-Sätze je Stichtag an der eigenen Gesellschaft, nur Admin; Quellensteuer als Liste je Kanton, die Abweisung am genauen Feld `rates.qst.<i>.<feld>`), **Lohnlauf 2a**: `pay-run` (Abschnitt «Lohnlauf» an der eigenen Gesellschaft, nur Admin: Monat → Vorschau je Person, «Freigeben» mit Prüfsummen – 409 `stale`/`halt`/`filed`/`later` steht am Knopf und lädt die Vorschau neu –, jede Zahlungsdatei des Monats (409 `stale` am Knopf), «Als bezahlt markieren» für die älteste offene; dazu `PayPayments` «Lohnzahlungen»), `pay-qst` (alles aus der Ansicht des Laufs: je Kanton die Tarifdatei als `DocumentField` `company.qst_tariff`, QST-Abrechnung je Periode mit dem Grund vom Server, offene QST-Anmeldungen mit «Angemeldet» an ihrer `TodoAt`-Stelle `lohn:qst-reg:<Nr>`, AHV-Akonto – gemeldet steht als Etikett), `pay-slips` (die eigenen Lohnabrechnungen und Zeilen von Hand – ERP und Konto; zurückgenommene durchgestrichen mit Grund), `pay-lines` (Zeilen von Hand im Personendatensatz, Admin: erfassen, zurücknehmen = Gegenzeile; Lohnarten aus `lib/vocab.PAY_LINE_ARTS`), **Zeit im Lohn 2b**: `pay-time` (`TimeBlock` = Block «Zeit (Vormonat)» aus `slip.time` in der Vorschau des Laufs; `PayExpenses` – Spesen: «Quittung ablegen» öffnet den Entwurf im Feld `pay.expense` (Teil `pay:expense-<frei>`), ERP und Konto, «Bestätigen» mit Betrag, Art, Tag, Wort nur Admin; `PayRegistrations` – EO-Anmeldung und Unfallmeldung aus `PersonPayView.registrations` (Art, Spanne, Teil; das Zeichen ist die Aufgabe), abgelegt im Feld `staff.registration`; die Quittung liest mit Hinweis `pay.expense:<Person>`, «Bestätigen» belegt mit `read` vor; `pay-slips` klappt je Abrechnung den Block «Zeit» auf), **Austritt und Jahresende 3**: `pay-notice` (Kündigung als Personalangabe `notice` in `staff-facts`: nur die Felder, die zur Art gehören – `noticeShows` –, Vorschau des Servers `api.noticePreview` mit Austrittstag, Schritten, Hinweisen, «nichtig – frühestens ab …», `too_early` als Satz; die Abweisung am Feld), `pay-leaving` (Abschnitt «Austritt»: Austrittstag aus der Vorschau, Austrittsvertrag 0 h mit Grund, wenn der Tag abweicht; je Aufgabe des Austritts eine Zeile – Abmeldungen im Feld `staff.registration`, Abredeversicherung `api.payUvg`, Zeugnis verfassen mit `reference` (Sorte im Verfassen, `compose-chat`), Lohnnachgenuss; «Ferienkürzung» als Buchung `vacation_cut`, «Nicht kürzen» = 0), `pay-year` (`PayCertificate` an der Person, `PayYearEnd` an der Gesellschaft – AHV · Suva mit `expected` · PK = Jahr + 1; Vorschau → «Prüfen und freigeben» mit Prüfsumme, die Abweisung am Knopf; ein Jahr, das der Server nicht rechnet, ist ein Satz), im Lauf die Schlussabrechnung (vor ihrem Zahltag der Satz `RunPersonOut.early`, übersprungen, der übrige Lauf geht durch; ihre Datei trägt `RunFileOut.final`; «Nachlauf offen»); «Ferienkürzung» belegt Stunden und Tag aus `PersonPayView.vacation_cut` vor; die Aufgaben `pay-void` · `pay-exit-contract` · `pay-fixed-over` je eine Zeile in `pay-leaving`; die Lohnausweise (`PersonPayView.certificates`) stehen in `pay-slips` unter «Lohnausweise», ERP und Konto; nach dem Austritt sieht der Admin «Lohn» weiter (`pay-card.useFormerPay`), das Konto zeigt die Papiere über `SlipOut.url` und lässt nur das Lohnkonto melden (`StaffFacts only`), `pay-ui` (`YesNo`, `FactLine`, `rejection`, `DocLink` mit `url`); Felder und Beschreibungen aus `lib/pay-schema.ts` (generiert von `scripts/pay-schema.mjs` aus `openapi.json`) |
| `time/` | **Zeiterfassung**: `time-card` (`TimeToday` = Kachel «Zeit» mit der Bahn, Anker `stempeln`, der geltende oder nächste geplante Vertrag `lib/contract-shown`; `TimeMonth` = Kalender, Anker `zeiterfassung`), `time-swipe` (Kommen ↔ Gehen), `time-calendar` (Monat, abgeschlossene Tage blass), `time-day` (Tag + «Erfassen», Vorschau vom Server), `time-contracts` (Anstellung = Verträge, gezeigt unter «Lohn»; Buchungen mit Art aus `vocab.booking_arts` – Auszahlung negativ, ohne Ferien –, die Abweisung am Feld; «Zurücknehmen» an einer Buchung mit `voidable`, die Abweisung an ihr), Überzeit je Jahr in `time-card`, Absenzarten nur `selectable` (alte bleiben lesbar), Unfall mit «Unfalltag» (`event_day`), `company-time` (Feiertage, Absenzarten, Regeln an der Gesellschaft), `time-orders` (E10a: Stunden je Auftrag im gezeigten Monat, E10b umschaltbar Monat | Jahr, `qk.timeOrders`), `time-ui` (Formate in Minuten, Symbole – getippt gegen `TimeIconName`) |
| `geo-map.tsx`, `territory-map.tsx` | **Die eine Weltkarte** (`lib/world-map.ts`, erzeugt von `scripts/world-map.py` aus Natural Earth 1:50m, Equal Earth; Ausschnitt Welt · Europa): Länder als Umrisse, Farbe/Hover/Klick je Land vom Aufrufer · die Gebietskarte darauf (jedes Land in der Farbe der Gesellschaft, die es fakturiert; Klick wählt seine Region) |
| `site-stats.tsx` | **Website-Statistik** – Abschnitt «Website» am Betreiber (lädt erst, wenn er ins Bild kommt): Kennzahlen mit Vorzeitraum, Verlauf, Quellen, Weltkarte (`geo-map.tsx`, umschaltbar auf Europa), Seiten, Gerät und Sprache, Anfragen; `qk.siteStats` |
| `error-boundary.tsx` | Hilfe |

## Design System (VERBINDLICH)
Alle UI baut auf dem Inexxio Design System – Regeln: **`../docs/design-system/README.md`**,
Skill `inexxio-design-system`.
- **Tokens** nur in `src/styles/design-system/colors_and_type.css` (erstes CSS-Modul in
  `app/layout.tsx`). Tailwind-Utilities daraus (`bg-bg-1/2/3`, `text-fg-1…4`, `text-accent`,
  `text-inexxio`, `border-border-1/2`, `rounded-ds`, `shadow-ds-md`, `font-display`),
  Zahlen `.ix-tnum`.
- **Farbe = Bedeutung**: kühle, neutrale Grautöne (v4) = Fläche · Rot (`inexxio`) = der eine laute Akzent
  · Slate (`accent`) = Info/aktiv/Links im ERP.
- **ERP**: Haarlinien + Weissraum statt Schatten; Status mit Wort (Etikett `fields.StatusBadge`, in
  Zeilen `StatusDot`); ein Eingabefeld hat EINE Form (weiss, die Beschriftung in der oberen Linie; `useField` setzt `data-empty`, `data-soft`,
  `aria-invalid`, das Aussehen steht in `globals.css` «Das Feld»); Lucide-Symbole; 8-px-Raster.
- **Ein Datensatz = EINE weisse Seite (`RecordPane`) mit Abschnitten wie im Konto**: `Card` rendert
  `.kt-sec` (Titel links, Sache rechts, Haarlinie; `wide` = Titel darüber), `SectionSep` einen Titel
  über voller Breite; `DetailBody` ist der Behälter `.erp-secs` (Container-Abfrage: schmal gestapelt).
  **Keine Reiter**: die Sprungleiste steht **im Kopf des Datensatzes** unter dem Namen (`DetailHeader` →
  `.erp-head-jump`, `RecordPane` setzt sie per Portal dorthin; ohne Kopf mittig über der Fläche,
  `.kt-nav.erp-jump`; wischbar, wenn sie nicht passt); ihre Einträge stehen an den Abschnitten (`Card jump` · `SectionSep jump` →
  `data-jump`), `RecordPane` findet sie – kein zweites Verzeichnis. **Abstand oben gehört der
  Fläche** (`DETAIL_PANE`, `PAGE_TOP` 56 px), der erste Abschnitt trägt oben nichts; ein Sprung
  scrollt nur die Fläche (nie `scrollIntoView` – das schöbe das Fenster mit) und setzt die Überschrift
  genau dorthin. Teures weit unten lädt erst im
  Bild (`WhenSeen`, die Statistik der Website). Keine Karte in der Karte, kein Untertitel. Eine Detail-Ansicht hat **eine**
  Breite (`detail-frame.DETAIL_MAXW`, 1040 = Konto); eine Kürzungsgrenze an einer Zeile ist etwas
  anderes. **Senkrecht scrollt am Handy eine Fläche** (`.erp-scroll`, nur sie trägt `overscroll-behavior`), das ERP hat keinen Fuss.
- **Jeder Datensatz (samt Entwurf): die Kachelseite** (`RecordPane tiles` + `DetailBody tiles`, 1240 px; `TileRow cols` · `TileStack`,
  `Card icon` · `dark` · `dashed`; Design-System §7). Die Sprungleiste klebt hier weiss am Anfang der Fläche
  (`.erp-jumpbar`), ein Sprung setzt das Ziel darunter (`lib/jump` misst sie). Die Bereiche (`company-*`, `pay/*`, `time/company-time`)
  liefern ihre `TileRow`s selbst; das Aussehen steht einmal in `globals.css` «Die Kachelseite» – in den Bausteinen keine Weiche.
  `company-overview.tsx` steht an einer eigenen Gesellschaft zuoberst (Überblick, was kommt und geht – `lib/money-weeks` –, zu tun,
  MWST, Lohn, Bank); Benutzer `user-overview`, Dokument `document-overview`, Artikel `article/article-overview`, Auftrag `order/order-overview`, Stück `piece/piece-overview`, Vorlage `template/template-overview`; was alle teilen, `overview-ui` (`Go` · `Jump` ·
  `TodoTiles`): nur Auskunft aus den Abfragen der Abschnitte, ein Klick springt (`jumpToPart`). Laden: `DetailSkeleton tiles`.
- **Keine Farbe je Art**: Symbole stehen schwarz bzw. weiss auf Schwarz.
- **Alt-Palette: 0 Vorkommen** (`slate-*`, `blue-*`, `gray-*`, `brand-*`, `#2563eb`, auch
  als Hex – Ausnahme Gebietskarte).
- **Eine unbekannte Tailwind-Klasse oder CSS-Variable erzeugt still nichts** (`bg-dark` gibt
  es nicht, `bg-bg-dark` schon; `var(--x)` ohne Rückfall muss definiert sein – ein Wächter
  prüft es). Nach einer Farbänderung hinsehen, nicht nur bauen.
- **Scrollbalken sind unsichtbar** (`*`-Regel in `globals.css`); seitwärts scrollen ist
  verboten.
- **Am Handy trägt jede Seite** (360–430 px, gemessen in Chromium): **jede Rasterspur `fr` ist
  `minmax(0, …fr)`**, eine Kachelreihe `repeat(auto-fit, minmax(min(100%, Npx), 1fr))`, und
  **keine feste Breite ab 200 px ohne `maxWidth` bzw. `min(100%, …)`** (auch `w-[…px]` nur mit
  Breakpoint) – Wächter `scripts/narrow.test.mjs`, in TSX und CSS. Ein Raster ohne Vorlage hat eine
  `auto`-Spur, die ebenso mit dem Inhalt wächst – `.kt-body` und `.kt-f` (jedes Feld) tragen darum `minmax(0, 1fr)`. Was schmal
  anders steht, entscheidet eine Container-Abfrage in `globals.css` (`.erp-head-*` Kopf eines
  Datensatzes), keine Weiche im Bauteil.

## Typen und generierte Quellen
- `src/types/api.ts` – aus `backend/openapi.json` (`npm run generate:types`). Gelesen wird er
  über die Aliase in `src/types/index.ts` (z. B. `CompanySettings` =
  `CompanySettingsResponse`, `CompanySettingsUpdate`, `PublicDocument`) – kein
  `components['schemas'][…]` an der Aufrufstelle, kein handgeschriebener Typ oder Mapper
  daneben: das Frontend spricht die Feldnamen des Backends (`street_nr`, `zip_code`,
  `uid_number`). `lib/api.ts` liest `paths` direkt (siehe «API-Client»); ein Alias, den niemand
  mehr liest, fällt weg.
- `src/lib/status-catalog.ts` – aus `backend/app/domain/document_states.py`
  (`python -m scripts.dump_statuses`). Eine **Quelle, kein Spiegel**: die Zustände eines Dokuments
  (`DOCUMENT_STATE_CATALOG`, Typ `DocumentState`) mit Beschriftung und Ampelton, gelesen über
  `record-status.documentStatus`. Die Zustände der Stücke und Aufträge sind mit dem alten Kern
  gegangen (E1).
- `src/lib/words.ts` – die Kernwörter aus `backend/app/domain/words.py`
  (`python -m scripts.dump_words`); Wächter R83 `scripts/words.test.mjs`: kein altes Wort
  (`NEVER_WORDS`) in einer festen Zeichenkette; die Ausnahmeliste ist seit E1 leer.
- `src/lib/vocab.ts` – Schlüssel und Wörter aus `backend/app/domain/…`
  (`python -m scripts.dump_vocab`): Kompetenzen (`COMPETENCES`), Versandarten, Kanal-Arten,
  Symbole der Zeiterfassung, Bundeswerte des Lohns (`FEDERAL_RATES`), Rollen (`ROLES`, `STAFF_ROLES` – gelesen von `isStaff`),
  **Länder** (`domain/countries`: `COMPANY_COUNTRIES` – Klarname der Firma –, `ADDRESS_COUNTRIES`,
  `COUNTRY_ALIASES` → `address-field.toIso2`, `COUNTRY_CURRENCY`, `TAX_IDS`), Anrede `GREETING`, **Personalangaben** (`STAFF_FACT_KINDS` · `_TITLES` · `_CHOICES`, `STAFF_FACT_WORDS` = was das Konto übersetzt), Lohnarten von Hand `PAY_LINE_ARTS`, `COUNTRIES` (ISO-2, Namen aus `Intl.DisplayNames`), `CANTONS` und
  `REPLY_PREFIX` («Re:» …, `composer.bare`). **Keine Spiegel von Hand**: was die Oberfläche
  selbst hält (Symbol, Farbwert, Hover-Satz), ist gegen die Schlüssel getippt
  (`TIME_ICONS: Record<TimeIconName, …>`, …) – ein neuer oder entfernter
  Schlüssel ist ein Typfehler. Gelesen wird mit einem Schlüssel von aussen über
  `vocab.lookup(table, key)` (unbekannt → `undefined`, nie ein Prototyp-Eintrag).
- **Quelltext-Wächter** in Node lesen den Syntaxbaum über `scripts/lib/source.mjs` (`files`,
  `parse`, `walk`/`find`, `calls`, `jsx`, `imports`, `exports`, `strings`, `stripComments`);
  was kein Typ prüfen kann, steht so. **Kein Backend-Test liest den Quelltext
  der Oberfläche** (Wächter `backend/tests/test_tests_read_behaviour.py`; Urteile je alter Test:
  `docs/history/2026-11-09-tests-neu.md`); jeder Aufruf in `lib/api.ts` muss eine Backend-Route
  treffen (Compiler über `paths`, dazu `test_api_routes.py`).

## Datenfluss (`lib/feed.ts`, `lib/use-feed.ts`, `lib/queries.ts`, `lib/use-feed-lists.ts`)
- **Ein `QueryClient` im ERP-Layout** (`app/(erp)/layout.tsx` → `useFeedClient`), dieselbe Bauart
  im Konto (`lib/use-feed.newQueryClient`: Fehler über `tell`, kein zweiter Wiederholungsweg). Was
  das ERP vom Server liest, ist eine Query – **die einzige Datenquelle**; ein `api.…` in einem
  `useEffect` gibt es nur für Handlungen, öffentliche Seiten und die Anmeldung, je mit Grund
  (Wächter `scripts/queries.test.mjs`, für das ganze Frontend).
- **Nach einer Handlung lädt niemand von Hand alles nach** (Wächter `scripts/take-proposal.test.mjs`): die Invalidierung tut es,
  ein `refetchQueries` dazu lüde doppelt. Nach einem übernommenen Vorschlag beginnt die Ansicht seines Datensatzes neu,
  sobald sie neue Werte hat und nichts Getipptes offen ist (`lib/detail-fresh`, `lib/open-saves`).
- **Feed** (`app/(erp)/erp/page.tsx` → `lib/use-feed-lists.ts`): **alle Listen seitenweise** (`useInfiniteQuery`, `lib/feed.FEED_PAGE` = 100, `nextOffset`;
  «Mehr laden» = `fields.MoreButton`), der Suchparameter heisst überall `search`; dazu `['me']` und
  die Aufgaben `todo`. Firmen, Dokumente und Aufgaben (`GET /erp/tasks`, Schlüssel `todo`; `mine` = meine Aufgabe, `offered` = die ich nehmen kann – zuoberst im Feed EINE davon – meine, sonst die früheste –, als die eigene Zeile ihres Datensatzes, nicht als Kopie) fragen erst, wenn die Rolle feststeht. Die Suche ist
  entprellt (300 ms) und Teil des Schlüssels.
- **Detailansichten**: Schlüssel aus `lib/queries.qk` (`[<Bereich>, …]`, Bereiche in
  `feed.DETAILS`): Dokument (mit 3D-Modell `qk.model`), Dokumente an einem Datensatz
  (`useDocumentsOf`), Verlauf (`qk.history`, `useInfiniteQuery` – jeder Schreibvorgang lädt ihn nach), Absender, Postfach, Newsletter, Gesellschaft,
  Zeiterfassung (`qk.time` · `qk.companyTime`), Lohn (`qk.pay*`), Aussortiert (`qk.held`), Website-Statistik
  (`qk.siteStats`), Zugang (`qk.access`), Seltenes (`qk.catalog`);
  **Phase 4/5** `qk.talks` · `qk.talk` · `qk.pins` (`lib/assistant.ts`; `feed.LOGGED` =
  Verlauf + Vorschläge lädt jede Änderung am Datensatz nach – offen ist abgeleitet; ein
  übernommener Vorschlag lädt **alles** nach, er kann alles, was das ERP kann). Die Antwort einer Handlung
  geht per `setQueryData` in den Cache. **Prüfen und Vorschau** (Zeiterfassung,
  Kündigung) über `useDebouncedQuery`: Eingabe 250 ms entprellt und Teil des Schlüssels,
  `keepPreviousData`, überholte Anfragen brechen ab (die Methoden von `api` nehmen `{ signal }`).
- **Invalidiert wird an EINER Stelle**: `lib/api.ts` meldet jede erfolgreiche Anfrage, die
  kein GET ist, mit ihrem Pfad (`DATA_CHANGED`); `useFeedClient` invalidiert die Bereiche aus
  `touchedBy(path)` – Listen des Feeds **und** Detailansichten (Tabelle `TOUCHES` in
  `lib/feed.ts`, erster Treffer gilt, `*` = ein Pfadteil; **unbekannt → alle**,
  Prüfen/Lesen/leerer Abgleich/Abschreiben → keine). Neue Nachrichten (`MESSAGES_CHANGED`) laden «zu tun», Personen und den Verlauf,
  `TODO_CHANGED` «zu tun». Wächter: `scripts/feed.test.mjs`.
  **Kein Patchen von Hand daneben**: nach einer Anlage ruft das Bauteil nur `onCreated(type, id)`
  (`detail-pane.DetailHandlers`: Handgriff erledigt, Datensatz gewählt); bis die Liste die Zeile
  bringt, steht die graue Form, ein Datensatz ausserhalb der Liste (andere Suche) wird
  über seinen Detail-Schlüssel geholt. Ein Schreibpfad, der eine Liste nicht auffrischt, wird in
  `TOUCHES` ergänzt, nie an der Aufrufstelle.
- **Query-Daten treiben nie ein Formular**: ein Formular mit Auto-Save (Person,
  Gesellschaft, Konto) wird einmal befüllt; ein anderer Datensatz ist ein neues Bauteil
  (`key`). Was am Server gleich bleibt, behält seine Identität (`structuralSharing`) – darum
  setzt ein Nachladen keinen Entwurf zurück.
- **Veraltet nach 60 s**: kehrt man nach einer Pause zurück, lädt eine Query einmal nach –
  kein Polling. Kein eigener Wiederholungsweg (`retry: false`, `lib/api.ts` wiederholt
  selbst; ein Abbruch wird nicht wiederholt).
- **Nichts scheitert still**: jede Query trägt `meta.what`, der `QueryCache` meldet ihren
  Fehler über `tell()` («Nicht geladen: Dokumente – …»); der alte Stand bleibt stehen.

## API-Client (`lib/api.ts`)
**Getippt aus dem Backend**: jede Methode (`api.getCompany(id)`) ist eine Zeile über **eine**
Anfrage `call(method, '/api/v1/admin/companies/{object_id}', { path, query, body }, { signal })`;
Pfad (mit den Namen des Backends), Methode, Pfad-Parameter, Query, JSON-Rumpf und Antwort kommen
aus `paths` in `src/types/api.ts` – ein Pfad oder eine Methode, die es nicht gibt, ein falsches
Feld im Rumpf, ein fehlender Pflicht-Parameter ist ein **Typfehler**. Rückgabetypen werden nicht
von Hand geschrieben; Parameter, die den Rumpf durchreichen, heissen `In<'post', '<pfad>'>`.
`fill` setzt die Parameter ein (kodiert) und baut die Query (leere Werte fallen weg, eine Liste
wiederholt den Schlüssel). Verengt wird an EINER Stelle (`Narrowed`): die Rolle der Person (`UserProfile` aus
`types/index.ts`). **Von Hand**
bleibt nur, was kein JSON ist, je mit Pfad als `Route<…>` und Antwort als `Res<…>`: Dateien
(`upload` – multipart; `uploadAttachment` einmal versucht, ohne Wiederholung), Blobs
(`messageAttachment`, `attachmentBlob`), der NDJSON-Stream `say` (Rumpf getippt), die Optionen der
Passkeys (Backend sagt nur «Objekt») und `getMapsKey` (Route ohne Antwortform). Der Wächter
`backend/tests/test_api_routes.py` prüft jedes Paar Methode + Pfad zusätzlich gegen die
registrierten Routen und weist einen `/api/v1/`-Pfad ab, der an den Typen vorbei gebaut wird.
Fetch-Wrapper mit Bearer-Token (Firebase). **Den Token setzt niemand**: `request()` fragt
ihn je Anfrage beim Provider, den `lib/firebase.ts` registriert (Firebase hält ihn vor und
erneuert ihn selbst; nach einem 401 einmal erzwungen frisch); ohne Anmeldung geht die
Anfrage ohne Token. **Gilt die Anmeldung nicht mehr** (401 mit `login_again`), meldet `apiError` es an EINE Stelle
(`setLoginEnded`): `lib/firebase.ts` meldet ab, `AuthGate` führt zu `/login?from=…` (`login-target.toLogin`; im Rahmen der
Website das ganze Fenster), der Dialog sagt «Bitte neu anmelden». **`getMe()` teilt eine Antwort** (laufend oder höchstens 10 s alt) – jede
schreibende Anfrage, `logout()` und ein Wechsel der Person verwerfen sie (`forgetMe`).
**`ApiClient` bindet alle Methoden im
Konstruktor über den Prototyp** – eine als Wert weitergereichte Methode
(`search={api.searchPeople}`) behält ihr `this`. Die Personensuche heisst `searchPeople`
(`GET /erp/people`), die Firmensuche `searchCompanies`. Auth-Schutz: `/erp` und `/konto`
prüfen die Anmeldung in ihren Layouts über **ein** Bauteil, `components/auth/auth-gate.tsx`
(Redirect auf `/login?from=…`; `staffOnly` am ERP schickt Nicht-Personal ins Konto), das
Backend prüft jede Anfrage. Personal ist **nur** `isStaff(role)`, Admin nur `isAdmin(role)`
(`lib/record-status.ts`, liest `STAFF_ROLES` aus `lib/vocab`, generiert aus `domain/policy`; ESLint verbietet Rollenvergleiche daneben) –
ob man etwas **darf**, sagt der Server (`can`, `may_edit`). Ein Fehler ist ein `ApiError`
(`message` = Satz des Servers, `code` = Art oder eigener Code wie `stale`, `field`, bei 422
`fields` = je Feld der Satz). **Feldregeln baut die Oberfläche nicht nach**: eine Abweisung steht
an ihrem Feld (`field` · `fields`); eine abgewiesene Prüfung (`['check', …]`, 422) ist
eine Antwort, keine Meldung «Nicht geladen» (`lib/use-feed`).

## Regeln, die jede Oberfläche erbt
- **Zurück schliesst die oberste Ebene** (`lib/use-back`, ein Eintrag im Verlauf je Ebene; `useDialog` meldet sich selbst an;
  Wächter `scripts/back.test.mjs`).
- **Ein Dialog verhält sich überall gleich** (`lib/use-dialog.ts`, `useDialog(onClose, {focus})`):
  Fokus hinein und zurück, Escape schliesst **den obersten** (liegt der Scanner über dem Entwurf,
  nur den Scanner), Tab bleibt im Dialog; das Aussehen bleibt beim Dialog (Anmelden, Scannen,
  Dokumentscanner, «+», Passkey-Hinweis, `controls.Dialog`, das Blatt `document-draft.Sheet` für
  Entwurf und Papier-Vorschau – **es liegt im Detailfenster** (`detail-frame.DETAIL_HOST`), nur ohne
  Detailfenster über der ganzen Seite). Eine Liste in einem Dialog (`SearchSelect`) fängt ihr Escape selbst.
  Wächter `scripts/dialog.test.mjs`.
- **Ein Klick daneben schliesst – über `lib/use-outside.ts`** (`useOutside(open, close, [refs],
  ignore?)`, Maus `pointerdown`, **ein Finger erst mit einem Tipp** – `onTap`: Scrollen am Handy ist
  kein «daneben»): jedes Aufklapp-Menü und jede Liste; kein eigener Lauscher am
  Dokument (Wächter `scripts/hints.test.mjs`, Ausnahme die Stecknadel).
- **Eine Hover-Blase** (`components/erp/hints.tsx`): wer etwas erklärt, setzt `data-tip="…"`
  (oder `InfoHint` – das ⓘ, mit der Tastatur erreichbar); gezeigt wird sie von `TipHost` im
  Wurzel-Layout – **am `body`**,
  aus dem Rechteck des Auslösers, kippt am Fensterrand, erbt nichts (keine Grossschreibung einer
  Überschrift), Satzschreibung wie geschrieben; die innere gewinnt; `data-tip-pos`
  (`bottom|left|right`), `data-tip-list` (Zeilen), `data-tip-hidden`. **Am Handy öffnet ein Tipp**
  die Blase (ein zweiter Tipp, ein Tipp daneben oder Scrollen schliessen sie); auf einem Knopf, Link
  oder Feld handelt der Tipp und zeigt keine Blase. **Kein natives `title=`**
  (ausser `iframe`: dort ist es der Name), kein `role="tooltip"`, kein `content: attr(…)` daneben
  – Wächter `scripts/hints.test.mjs`. `.ix-tuck` (Name klappt am Symbol aus) und `.ix-seg-label`
  sind kein Hinweis, sondern der Name des Knopfs – auch sie in Satzschreibung.
- **Leer ist `NOTHING`** (`lib/when.ts`, «—») – kein Strich als Literal (Wächter
  `scripts/hints.test.mjs`); `formatAmount` und `day`/`when` geben ihn selbst.
- **Im ERP wird gespeichert, nicht abgeschickt**: `lib/use-autosave.ts`
  (`useAutosaveValue` für einen Wert, `useAutosaveSignature` für einen Satz Werte; debounced
  `AUTOSAVE_DELAY` = 3 s, Enter sofort, Rückmeldung im Karten-Kopf). Kein Speichern-Knopf.
  Person, Firma und Auftrag schicken **nur die geänderten Felder** (`open-saves.changesSince`) – sonst schriebe das
  Formular zurück, was inzwischen ein Vorschlag oder jemand anderes geändert hat.
  **Eine Logik für beide** (`lib/saver.ts`): beim Verlassen und beim Wechsel des Datensatzes
  geht der offene Stand sofort an den Datensatz, für den er getippt wurde; gespeichert wird
  hintereinander, nie überholt ein älterer PATCH einen neueren; ein Fehler meldet sich über
  `tell()`. Wächter: `scripts/autosave.test.mjs` (in echtem React).
- **`busy` sperrt Handlungen, nie Geometrie und nie Werte**: kein `disabled={busy}` an einem
  Eingabefeld, nichts verschwindet während eines Auto-Saves; was erst mit der Serverantwort
  entsteht, hat seinen Platz von Anfang an.
- **Ein Feld = der Feld-Baustein** (`components/form/use-field.ts` + `field.tsx`): die Logik
  steht EINMAL in `useField` (Wert, Pflicht, weiche Format-Prüfung, Meldung, Enter = fertig;
  was die KI an einem Feld ändern will, ist ein Vorschlag im Verlauf – das Feld trägt kein
  Zeichen); `Field` · `SelectField`
  sind die Standardform, `Input` · `Select` · `TextArea` dieselbe Logik in freiem Aussehen (Konto,
  Zeit, Lohn). Ein loses `<input>`/`<select>`/`<textarea>` unter
  `components/{erp,account,beleg}` weist ESLint ab (`RAW_FIELD`); die Ausnahmen (Suchfelder,
  Nachrichten-Eingabe, Kästchen, Dateiwahl) stehen dort mit Grund. **Ein Betrag** trägt `currency`
  («CHF» im Feld, rechtsbündig, ausserhalb des Tippens «1'250.00» – `amountShown` über `lib/utils.formatAmount`, **nur die Anzeige**: das Verlassen ändert den Wert nicht, kein zweites Auto-Save; `numericOnly` liest Apostroph und Komma; `.kt-amount`); die
  Währung steht nie in der Beschriftung (ESLint, `house.test.mjs`).
- **Eine Handlung am Server = `useAction`** (`lib/use-action.ts`): `useAction(fallback?)`,
  `run(fn, onError?)` setzt `busy`, leert den Fehler, gibt das Ergebnis zurück oder den Satz des
  Servers in `error` (`onError` darf ihn ersetzen, z. B. «ohne Netz»); der Fehlertext steht EINMAL
  in `errorText(e, fallback?)`. Ein eigenes `[busy, setBusy]` um einen `api.…`-Aufruf weist
  `scripts/action.test.mjs` ab (Ausnahmen mit Grund dort). (Ausnahme: Module, die ein Test einzeln
  übersetzt – `use-autosave` – können keine Nachbarn importieren.)
- **Kein Netz ist eine eigene Art Fehler**: `lib/api.ts` wirft dann `ApiError` mit `code:
  'offline'` (Status 0) – gefragt wird `e.code === 'offline'`, nie der Wortlaut.
- **Ein gescheiterter Abruf ist nie stumm** (`lib/notice.ts`): wer bei einem Fehler nichts
  anderes zu tun hat, schreibt `.catch(tell('Dokumente'))` – unten rechts steht dann «Nicht
  geladen: Dokumente – <Grund>» (`components/layout/notice-host.tsx`, im Wurzel-Layout),
  dieselbe Meldung einmal je fünf Minuten; was stehen bleiben muss, trägt `sticky` (eine
  Nachricht, die nicht gespeichert wurde), eine Auskunft `tone: 'info'` – es gibt EINE
  Meldezeile. Verboten sind alle Formen des Schweigens (`.catch(() => {} | [] | null |
  false | undefined)`, `set…([] | null)` im catch, leeres `catch {}`) – `scripts/notice.test.mjs`
  mit einer Liste begründeter Ausnahmen. Eine Frage nach einer Nummer trennt 404 vom Ausfall
  (`api.absentOn404`).
- **Datum nur über `lib/when.ts`**: `when()` = Auskunft («vor 3 Tagen», «gerade eben»),
  `day()` = Tag auf dem Papier, `formatWhen()` gibt beides (Hover). Die Wörter stehen im Modul, nicht im ICU. Wächter:
  `scripts/when.test.mjs`.
- **Ein Stichtag = «Gilt ab heute | ändern»** (`components/form/valid-from.tsx`, `ValidFrom`): der
  vorgeschlagene Tag als Satz (heute, `nextMonthFirst()`, der Tag der Kündigung), ein anderer
  ausgeschrieben («1. Februar 2027», `when.dayWritten`); «ändern» bzw. eine Abweisung am Stichtag
  öffnet das Datumsfeld. Gebraucht an Vertrag, Personalangaben, Lohn-Sätzen und Austrittsvertrag.
- **Beträge** über `ui/ledger.Amount` (Währung als Kind der Zahl, gleiche Farbe, Stellenzahl
  der Währung, Vorzeichen über `sign`).
- **Ein Knopf, der nie etwas tun kann, steht nicht da**; ein Knopf, der *noch nicht* kann,
  ist gesperrt und nennt den **Grund vom Server** im Hover. Ob man kann, sagt `can`.
- **Kein natives `<select>` über Datensätze** – dafür `ObjectSelect`; Aufzählungen (Währung,
  Land) dürfen eins sein.
- **Objektnummer = Kennung** (`.erp-objid`, ruhend ohne Link-Auszeichnung). Ein Name steht
  nie ohne seine Nummer.
- **Ein Symbol-Knopf besitzt seine Form in der Klasse** (`.erp-actbtn` / `.erp-actbtn-icon`,
  `.ix-tuck`), keine Inline-Breiten.

## Die allgemeinen Bauteile (`components/erp/ui/`)
| Bauteil | Was es ist |
|---|---|
| `ActionButton` | Ein Knopf ist ein Symbol, beim Zeigen klappt der Name daneben auf (`.ix-tuck`) – in einer eigenen, nicht umbrechenden Zeile (`.ix-actions`). **Die eine schwarze Handlung (`tone="primary"`) trägt ihr Wort immer** (`.erp-actbtn-worded`, auch in einer Zeile; Wächter `scripts/action.test.mjs`). |
| `StageAction` | Die Handlung, die eine Sache weiterbringt (volle Breite, 42 px) – Zeiterfassung. |
| `LedgerRow` · `RowActions` | Zeilen-Grammatik `[Identifikator] [Meta] … [Aktion] [Datum] [Betrag]`, strikt einreihig; Zeilenaktionen am Ende, im Ruhezustand unsichtbar, auf Touch dauerhaft – und **in einer Zeile klappt kein Name aus** (Blase statt `.ix-tuck`). |
| `Amount` | EIN Betrag – Zahl, Vorzeichen, Währung, Zustandsfarbe; leer `NOTHING`. |
| `ACT_H` | Knopfhöhen an einer Stelle. |

## Dokumentseite, Mail mit Papier, Scanner
- **Eine Mail aus der Eingabe** (Senden U20): «Vorschau» zeigt die Mail selbst vom Server, ein Papier
  darunter (`communication/preview.tsx`); Gruss (änderbar) und Unterschrift stehen unter dem Text
  (`composer.Closing`); die Zeile «Dokumente» bietet Vertrauliches nur an, wenn alle Empfänger im
  Schloss stehen, und hat «Neues ablegen» (`communication/attached.tsx`). Ein Dokument im Feld
  (`document-field.tsx`): vorhandenes wählen oder «Neu» über den Entwurf – **als Blatt im
  Detailfenster** (`document-draft.Sheet` → `DETAIL_HOST`), nie Vollbild.
- `/agb` zeigt das A4-Dokument vom Server (`api.publicLegal('agb')`; ebenso `/datenschutz`, `/impressum`).
- **Die eine Seite nach aussen** (`app/(public)/dokument`, `components/beleg/document-page.tsx`):
  ein Link gehört zu einer Mail und zeigt ihre Dokumente – eins oder mehrere (dann mit Sprungleiste
  `kt-nav`, je Dokument ein Block; gehandelt wird je Dokument, `api.signDocument(token, nr, …)`) – das Papier (A4-HTML im **einen Betrachter**
  `components/beleg/paper.Paper`: Rahmen so hoch wie der Inhalt, alle Seiten untereinander, «Als
  PDF speichern» = das PDF vom Server (`pdf_url`, `api.readyPdf`: erst holen, dann öffnet der Browser die Adresse); derselbe im
  ERP über `document-detail.DocumentPaper` – Datensatz, Entwurf, Vorschau, speichern nur
  gespeichert –, fremdes PDF (`pdf-pages.PdfPages`: alle Seiten; im ERP nur mit `useTouch`, am Computer der Betrachter des Browsers), Bild),
  Unterschreiben (dieselbe Fläche wie `signature-pad.tsx`, `onSigned`; nur zeichnen – ein Foto der
  Unterschrift gibt es nicht –, fürs Papier nur die Tinte `lib/signature-ink.paperSignature`, Wächter
  `scripts/signature-ink.test.mjs`; gilt der Link der angemeldeten Person, `offer` = ihre hinterlegte Unterschrift)
  oder Ablehnen; gelöscht → ein Satz (410). **Mit Karte bezahlen** (E3): trägt ein Dokument `pay` (offen, Währung), steht der Knopf mit der Karte (`beleg/pay-sheet.CardButton`) → `api.payDocument` → das **Zahlblatt** (`pay-sheet.PaySheet`, `lib/pay-field`: Stripe Elements, `@stripe/stripe-js` erst beim Klick geladen; Zeichen und Knöpfe der Zahlarten zeichnet Stripe, nie wir; am Handy von unten, am Kopf nach unten ziehbar, am Computer ein Fenster; während des Bezahlens nicht schliessbar). Karte und Apple Pay bleiben auf der Seite; TWINT kommt mit `?bezahlt=<Rechnung>&sitzung=<Kennung>` zurück. In beiden Fällen liest `api.payState` den Stand und sagt ihn in einem Satz (eingegangen · wird bestätigt · nicht abgeschlossen; gebucht wird nur über die Meldung des Dienstes; übersetzt über `useT`). **Zustimmen ist EINE Knopfreihe**
  (`beleg/consent.Consent`, Senden U20): grün «Als <Name> … unterschreiben» (dann die Fläche),
  rot «Ablehnen» (fragt einmal nach, beim Unterschreiben mit
  Grund); der Name kommt vom Server (`person_name`). **Vertraulich** (`view.login`): ohne Anmeldung
  fehlt das Dokument, die Seite bittet um die Anmeldung (`/login?from=/dokument?t=…`); angemeldet
  geht das Token mit jeder Anfrage mit.
- **Scanner** (`components/scan/doc-scanner.tsx`): OpenCV.js unter `/vendor/opencv-<Version>.js`
  (`scripts/vendor-opencv.mjs` legt es vor `dev`/`build` ab, nicht im Repo), erst beim Scannen
  geladen; ohne OpenCV ein Fotoapparat. Die Blatterkennung (`lib/doc-scan.detect`): drei Karten
  (hell · Kanten · Kanten fein), konvexe Hülle, ein Viereck zählt nur, wenn sein Rand trägt
  (innen heller als aussen, an allen vier Seiten). Wann er auslöst, sagt `watch`; ob es noch dasselbe Blatt ist, `alike`
  (gemessen: dasselbe ab 0.77, ein anderes bis 0.59, dasselbe Formular anders ausgefüllt nur von Hand – die Anzeige sagt es). Die Kamera läuft hinter der Kontrolle
  weiter (`paused`), im Speicher liegen JPEGs. `useCamera(…, edge)`: Blatt 3840, Barcode 1280. Wächter `scripts/doc-scan.test.mjs`
  (nachgebildete Kamerabilder, echtes OpenCV.js).

## Referenz-Eingabe und Kamera-Scan
- **`ObjectSelect`** ist auf `SearchSelect` gebaut: tippen sucht auf dem Server (Nummer ODER
  Name), die **Kamera sitzt im Feld** (`SearchSelect.action`), beides führt zur selben Wahl.
  «Nichts» ist eine Zeile der Liste (`emptyOption`). **Ist mit «leer» ein bestimmter Datensatz gemeint, steht er
  da** (Nummer und Name, `emptyOption` = der Datensatz; nach aussen bleibt der Wert `null`), nie ein Wort wie «Uns»
  (Wächter `reference-field.test.mjs`). An einem gespeicherten Datensatz öffnet der Pfeil neben der Beschriftung ihn (`opens`). Die Vorschlagsliste hängt per Portal an
  `document.body` (kein Vorfahr kann sie abschneiden). **Am Handy** (`hover: none`) rückt das Feld
  beim Fokus unter den oberen Rand des Sichtbaren, die Liste misst am `visualViewport` (endet über
  der Tastatur), Scrollen schliesst sie nicht; ein Tipp auf eine Zeile nimmt dem Feld den Fokus
  nicht (`onMouseDown`), nach der Wahl gibt es ihn ab.
- **Scanner** (`lib/scan.ts` + `components/scan/`): Logik/Deutung (`ScanReading`,
  `objectCodes`) · Kamera (`use-camera.ts`, `pickCamera`) · Decoder
  (`use-barcode-scanner.ts`, nativer `BarcodeDetector` zuerst, ZXing dynamisch) · Dialog –
  strikt getrennt. Aufruf über `useScan()` (Provider im Wurzel-Layout). Ein Vorgang ist eine
  Sequenz von Schritten (`expected` = Verifikation · `restrict`+`candidates` · sonst freier
  Lookup mit `exists`/`suggest`). Der Scanner bietet an, was er annimmt (`offersFor`);
  `label` ist die **Sorte**, nie eine Nummer.

## Anmelden (`components/auth/login-dialog.tsx`, `lib/login-target.ts`)
EIN Bauteil: als Pop-up über der Seite oder als Route `/login?from=…`. Danach **nie auf «/»**
(das ist die Website): Ziel ist `?from=` · das gemerkte Ziel · sonst der Startplatz der
Rolle (Personal → `/erp`, alle anderen → `/konto`); navigiert wird hart (`window.location`).
Ein Ziel gilt nur, wenn es – so aufgelöst, wie der Browser es auflöst (`new URL`) – auf
derselben Herkunft bleibt (`isSafeTarget`, auch für «daneben klicken»). Die Rückkehr vom
Magic Link (`/login/verify`) ist dieselbe Lightbox (`.ix-login-scrim` + `.ix-login-card`).
Zentriert über `margin: auto` an der Karte. Wächter: `scripts/login-target.test.mjs`; jede
`ix-`-Klasse im Markup hat einen Stil (`scripts/design.test.mjs`).
- **Ohne Anmeldung spricht keine Seite mit Google** (`lib/firebase.ts`): Firebase startet erst
  mit einer Handlung (anmelden, abmelden, Token) oder wenn jemand angemeldet sein kann
  (`firebase:authUser:…` in localStorage oder `cachedRole`); sonst antwortet `onAuthChange`
  selbst «niemand». Der Pop-up-Helfer (`browserPopupRedirectResolver`: Rahmen von
  `*.firebaseapp.com`, apis.google.com) startet erst mit dem offenen Anmeldedialog
  (`prepareSignIn`) – er muss vor dem Klick bereitstehen, sonst sperrt Safari/iOS das Pop-up.
- **Die Schrift ist selbst gehostet** (`public/fonts/`, dieselben Dateien wie
  `website/src/assets/fonts/`; `@font-face` in `colors_and_type.css`) – kein Google Fonts.

## Konventionen
- `'use client'` nur, wo nötig. Lucide React für alle Icons. TypeScript strict, kein `any`.
- **`@typescript-eslint/no-unused-vars` ist scharf** (`eslint.config.mjs`, CI; kennt auch
  ungenutzte Typen; `scripts/house.test.mjs` prüft an Beispielen, dass ESLint abweist) – ein ungenutzter Zustand
  ist die Form, in der ein Knopf ohne Wirkung auftritt. Von den Hook-Regeln gelten die beiden
  von vorher (`rules-of-hooks`, `exhaustive-deps`); die Compiler-Regeln von
  `eslint-plugin-react-hooks` 7 sind aus, weil das Projekt den React Compiler nicht einsetzt. Ein `export`, den keine andere Datei liest, gibt es nicht
  (`backend/scripts/deadcode.py --frontend`; was bleibt, liest ein Wächter oder Test).
- **Das ERP ist deutsch; Konto und Anmeldung sprechen die Sprache der Website** (`lib/lang.ts`):
  welche, sagt EINE Regel im ausgelieferten HTML (`site-shell.ShellLanguage`, nur in den Layouts
  `(account)` und `(auth)`): `?lang=fr` (so verlinkt die Website jeder Sprache Konto, Anmelden,
  Abmelden), sonst die Sprache des Ziels `?from=`, sonst Deutsch; sie setzt `html[data-lang]` und
  tauscht Kopf und Fuss gegen die der Sprache (`shell.json` → `langs`, aus der Fehlerseite jeder
  Sprache); **die Sprachwahl im Kopf bleibt auf der Seite** (`/konto?lang=it`). Texte: `const t = useT()` bzw. `t` ausserhalb von Bauteilen, **der deutsche Text ist der
  Schlüssel**, Wörterbücher `src/i18n/<sprache>.json`; Links innerhalb über `withLang`. Wächter
  `scripts/i18n.test.mjs`: jeder Schlüssel eine feste Zeichenkette, jede Sprache der Website
  vollständig, nichts verwaist, dieselben Werte `{…}`. Die Anmeldemail kommt in derselben Sprache
  (`POST /auth/link` mit `lang`). Was der Server sagt (Abweisungen, Newsletter-Wortlaut), bleibt deutsch.
- **Eine Abhängigkeit ohne Import ist Altlast** – auf Unterpfade und dynamische Importe
  achten (`await import('@zxing/browser')` ist echte Nutzung).
- Rechtliches: AGB, Datenschutz und Impressum hier (`/agb`, `/datenschutz`, `/impressum`, eine
  Komponente `components/beleg/legal-page.tsx`, Text vom Server `api.publicLegal`). Kein
  Cookie-Dialog; die Statistik der Website ist eigen (ohne Cookies, Abschnitt «Website», `site-stats.tsx`).

- **Widerruf**: `document-page.Withdraw` zeigt, was der Server sagt (`offer.withdrawal`), und rechnet keine Frist.
- **Listen im Feed** blättern über `usePaged`. **Getippt ist nicht gewählt**: ein Referenzfeld mit Text ohne Wahl sagt es
  und hält das Speichern an (`lib/unchosen`).

## Diktieren (Stand: `docs/stand/assistent.md`)
- **Logik ohne Browser** in `lib/dictation.ts` (`LiveText`): Ton vor `ready` wird aufgehoben und geht nach; `end()` wartet höchstens
  12 s; jeder Abriss heisst `complete: false`. Die Laufzeit steht EINMAL dort (`runtime` – eine Dauer, kein Datum).
- **Anschluss** `lib/use-dictation.ts`: Mikrofon und Leitung gehen miteinander auf; Ton-Faden `public/dictation-<n>.js` (AudioWorklet
  auf 16 kHz, je 100 ms ein Stück; **bei jeder Änderung `<n>` hochzählen**), daneben die Sicherheitskopie (`MediaRecorder`, Opus/WebM →
  MP4, 24 kbit/s, nur im Speicher); Pegel, Wake Lock, `beforeunload`. Ein ausgefallenes Mikrofon hält an wie ■. Mikrofon, `AudioContext`
  und Wake Lock werden in jedem Fall freigegeben.
