# Website und Website-Statistik

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## Website (`website/`)
Eigenes Teilprojekt (Astro 7, Node ≥ 22.12), getrennt vom ERP. **Zuerst lesen:**
`website/WEBSITE_PLAN.md` (geltende Entscheide), `website/START.md` (Start-Checkliste),
`website/OFFENE_PUNKTE.md` (generiert – nie von Hand ändern; «blockiert den Start» · «für
später»). Der ursprüngliche Auftrag liegt in `docs/history/2026-10-04-website-auftrag.md`.
- **Eine Quelle**: `website/src/config/site.mjs`; Texte setzen Werte mit `{{schlüssel}}` ein.
  Was nicht feststeht, steht nicht da (keine Platzhalter-Vermerke).
- **Menü und Kontakt unter 1200 px – EINE Fläche** (`components/MobileMenu.astro`, `scripts/menu.ts`; Form und Bewegung aus
  `frontend/src/lib/wave.ts`, demselben Kern wie im ERP): das Menü-Symbol im Kopf (Striche werden zum Kreuz) und der **Körper am
  rechten Rand** (`scripts/rim.ts`, nur Website: Mail, Menü, Anrufen im roten Fuss) öffnen dasselbe Menü. Auf Unterseiten
  steht der Körper von Anfang an und überall, der Seitenkopf lässt ihm rechts Platz; auf der Startseite (`data-hero="stage"`) erst nach
  der Bühne und nicht über Anfrage und Fuss. Beim Tippen weicht er immer. Seine Höhe steht im Stylesheet (`52svh`), darum bewegt ihn
  die Adresszeile nicht. Innen: vier Bereiche mit Bild; einer mit Unterseiten legt sich wie ein Blatt darüber, die erste Ebene schaut
  links hervor (zurück: dorthin tippen, Pfeil, Wischen, Esc), zuoberst «Alles zu …» als Kachel; unten fest Anfrage und Anrufen. Alles
  aus `navigation`; ohne JavaScript über `#menue` (`:target`). Wächter `scripts/menu-rules.mjs` (in `check-site`).
- **Gestaltung v4** (Regeln und Liste der Bausteine: `docs/design-system/README.md` §6):
  Startseite aus `components/home/*`. Die drei Bereiche, ihre Unterseiten, «Über uns», Service, Karriere und Ratgeber haben je ein
  eigenes Layout aus denselben Bausteinen (es gibt keine Bereichs-/Unterseiten-Vorlage mehr):
  `StageHero` (Kopf wie Porsche: grosses Wort, freigestelltes Bild mit weich auslaufenden Rändern) · `spezial/FieldCards`
  (Karten: Zeichnung, Titel, Satz, Pfeil) · `spezial/SolutionPath` (jeder Ablauf als Weg) ·
  `home/SpecialStage` (Bühne mit Umschalter, bis vier Felder) · `home/Stagger` (drei versetzte Karten,
  Überschrift dazwischen: `home/Guarantees`, Funk auf den Heukrananlagen) · `SeasonCalendar`
  (Wandkalender: Winter-Tausch, Saison-Check) · `PhotoCard` (Bildkarte; mit `illo` die Zeichnung, bis das Foto da ist)
  in `Magazine` (zwei Spalten
  versetzt, schmal zum Wischen: Katalog, Situationen) ·
  `ServiceTiers` (die drei Stufen als Treppe) · `FactGrid` (Sätze an Haarlinien) · `fahrzeug/*`, `kran/*`;
  Zeichnungen per Schlüssel über `lib/illustrations.ts`. Dazu `FaqStage` (höchstens 10 Fragen je
  Seite; links ein Bild zur offenen Frage, rechts die Fragen als Liste mit feinen Linien, alle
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
  «ehemals HS Steiner» in der Sprache der Seite, ebenso im Konto). Die Vorschaubilder (og:image) stehen je Sprache:
  deutsch `og/<name>.png`, sonst `og/<sprache>/<name>.jpg` (`seo.mjs` `ogPath`, `make-assets.mjs`). Das der Startseite
  (`default`, auch für Seiten ohne eigenes) heisst `drei-bereiche.jpg`: Fahrmischer, Heukran, Zange und das Logo mit Unterzeile, ohne Text; im
  mittleren Quadrat (x 285–915) stehen Logo, Trommel und Heukran ganz. Heukrane und Kranservice haben je eines im gleichen Stil
  (`heukrane.jpg` · `kranservice.jpg`, `STAGES` in `make-assets.mjs`). Ein neues Bild braucht einen neuen Namen (Messenger behalten das alte). Wörter «Fixpreis» und «Werkstatt» bricht `check-site` ab;
  das Budget zählt das Video mit.
- **Dieselbe Hosting-Site wie das ERP** (`scripts/merge-hosting.mjs`, bricht bei Kollision
  ab). Die Website besitzt «/»; das ERP `/erp`, `/konto`, `/login`, `/abmelden`,
  `/dokument`, `/agb`, `/datenschutz`, `/impressum`, `/vendor`.
- **Rechtstexte**: **AGB und Datenschutz sind Dokumente jeder eigenen Gesellschaft**
  (Pflichtfelder `company.agb` · `company.privacy`, Karte «Rechtstexte», «Aus Vorlage
  übernehmen» nur Admin; an einem eigenen Dokument steht der Knopf auch, die Aufgabe kommt nur bei einem Text aus
  der Vorlage; `services/legal.py`). `/agb` zeigt die AGB der Gesellschaft zum Land des
  Besuchers, `/datenschutz` und `/impressum` die des Betreibers; das Impressum sind die Angaben des
  Betreibers in der Vorlage. Vorlage: `backend/app/assets/legal/<art>/<gültig ab>.md`; Name,
  Anschrift, Kontakt und UID setzt das ERP ein (`{{firma}}` …); ein PDF steht, wie es ist. Gezeigt als
  A4-Dokument aus derselben A4-Vorlage wie jedes Papier (`services/a4.py`), **in echte
  A4-Seiten geteilt** – der Download hat genau so viele Seiten, wie «Seite x von n» sagt; die Schrift
  steckt im Dokument (kein Abruf bei Google). Seite `components/beleg/legal-page.tsx`. **Vier Sprachen** (ab der Vorlage
  vom 24.12.2026): neben `<Datum>.md` liegen `<Datum>.fr.md`, `.it.md` und `.en.md`; die Seiten zeigen die Sprache aus `?lang=`
  (jeder Link der Website gibt sie mit, `website/scripts/languages.mjs`), wenn das geltende Dokument aus genau dieser Vorlage stammt
  (`legal.translation`), sonst Deutsch. Massgebend ist die deutsche Fassung, ein Satz darüber sagt es mit dem Weg dorthin. Eine
  Übersetzung ist kein Dokument und keine Fassung. Wer eine Vorlage ändert, legt alle vier an (`tests/test_rechtstexte.py`: gleicher Aufbau).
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
  für alles. **Anschrift, Öffnungszeiten und Google-Maps-Profil ebenso** (Kachel «Kontakt» der eigenen Gesellschaft;
  eine Lesart `domain/opening`: «Mo–Fr 07:30–17:00», mehrere Teile mit Komma). Die Öffnungszeiten stehen im
  Kontaktbereich (Wochentage je Sprache, `lib/hours.mjs`, zur Laufzeit getauscht; ohne Zeiten im ERP keine Zeile). In die
  Angaben für Suchmaschinen (JSON-LD `openingHoursSpecification`, `hasMap`, `sameAs`, Anschrift) kommen sie **beim
  Build**, also mit der nächsten Auslieferung. `site.mjs` trägt nur die Vorgabe, wenn das ERP nicht erreichbar ist –
  für Anschrift, Telefon und Zeiten, nie für das Profil; Gemeinde, Kanton und Koordinaten stehen nur dort. Es gibt EIN Google-Profil (von HS Steiner übernommen, `alternateName` bleibt).
- **Der Konfigurator** (`Konfigurator.astro`, Produkte Stufe 1) steht auf **eigener Seite** (`<Angebot>/zusammenstellen`,
  `noindex`; Akte U118). Heukrananlagen und Trommeltausch behalten ihren grossen Kopf; weiter unten lädt eine Bildkarte dorthin ein
  (`ProductCard.astro` · `scripts/product-card.ts`). **Das ERP schaltet beides ein:** erst wenn jeder Platz des Produkts einen Preis hat,
  erscheint die Karte; fehlt einer, führt die eigene Seite zum Angebot zurück. Ohne Antwort des ERP bleibt die Karte weg. Welcher Preis
  noch fehlt, sagt die Kachel «Verkauf» (`sales.waiting_for`). Fragen,
  Antworten, Bilder und Texte stehen einmal in `config/products.mjs`; welches Bild und welche Spanne gilt, rechnet
  `lib/choice.mjs` (Test `scripts/products.test.mjs`), die Seite bedient `scripts/products.ts`.
  **Der Richtpreis kommt zur Laufzeit** aus `GET /api/v1/public/prices` (höchstens 4 s), je **Platz** eine Spanne, gepflegt am
  Artikel in der Kachel «Verkauf». Nur die erste Frage bestimmt ihn. Fehlt er, antwortet das ERP nicht oder ist die Antwort
  «nach Mass» (`custom`), steht «Preis nach der Besichtigung» – die Seite funktioniert gleich. Ohne Antwort gilt die weite
  Spanne, und nur, wenn jeder Platz einen Preis hat. Vorausgewählt ist nichts.
  **Die Wahl geht mit der Anfrage**: `product` und `choice_<frage>`; der Server schreibt sie auf Deutsch in die Nachricht, dazu
  den Richtpreis von heute (`inquiry.read_choice` · `with_price`, Liste `assets/website_products.json`, erzeugt von
  `export-erp.mjs`). Unbekanntes fällt weg, ein Fehler beim Preis hält die Anfrage nie auf. Mit einer Wahl ist das Anliegen freiwillig.
  Im ERP wird daraus mit einem Knopf der Entwurf einer Offerte (`docs/stand/geld-und-auftrag.md` E4).
  Eine Antwort mit `paint` färbt das Bild um (Trommel in Kundenfarbe): ein SVG-Filter trifft nur, was rot ist, das graue Fahrgestell bleibt.
- **Teile aus dem ERP** (`PartShelf.astro` · `scripts/parts.ts` · `lib/parts.mjs`): Der Katalog auf Verschleissteile und der Abschnitt
  «Ersatzteile für Ihren Kran» auf Kranservice holen `GET /api/v1/public/parts?lang=`; was im ERP gespeichert ist, steht wenige
  Minuten später da, ohne Auslieferung. Liefert das ERP nichts, bleibt der feste Katalog (`config/catalog.mjs`) stehen, bei den Kranen
  fehlt der Abschnitt. **Eine gebaute Seite für alle Teile**: `/produkte/<name>-<nummer>` (`pages/produkte.astro`), je Sprache in
  `firebase.json` hierher geleitet; gefunden wird über die Nummer, der Name darf wechseln. Bild links, rechts Name, Preis, «Passt zu»
  und die Anfrage (`part` = Artikelnummer; Name und Preis schreibt der Server dazu). Unbekannt oder keine Antwort: ein Satz und der Weg
  zum Katalog. Die Seite ist `noindex`, Google findet die Teile über die Katalogseite. Bilder gibt es in 700 und 1400 px
  (`/api/v1/public/parts/<nr>/<ansicht>-<breite>-<marke>.jpg`, einen Tag im Zwischenspeicher, die Marke wechselt mit der Datei).
- **Direkt bestellen** (`PartBuy.astro` · `scripts/shop.ts`, `/api/v1/public/shop`, nie im Zwischenspeicher): der Block auf der Teileseite steht nur da,
  wenn das ERP das Teil jetzt verkauft: Menge, Versand oder Abholen, Total, «Bestellen». Das Zahlfeld (Stripe.js, erst beim Klick, dieselbe Fassung wie
  im ERP, Wächter `frontend/scripts/stripe.test.mjs`) öffnet sich an derselben Stelle; nur diese Seite erlaubt es in der CSP (`Base pay`). Die Anfrage
  bleibt darunter. **«Ihre Bestellung»** (`pages/bestellung.astro`, `/fr/commande` · `/en/order` · `/it/ordine`) ist `noindex` und zählt nicht in der
  Statistik: der Schlüssel in der Adresse gehört nur dem Kunden. Neben Beträgen macht die Lasche am Rand Platz (`data-rim-away`).
- **Das Formular** (`POST /api/v1/contact`) wird eine offene Nachricht im Postfach der
  Gesellschaft zum Besucherland, **Betreff immer «Anfrage»** (`inquiry.SUBJECT`; offen je Person, die
  Bestätigung trägt «Danke für Ihre Anfrage»); E-Mail Pflicht, Anhänge nur Bilder.
  **Spam erzeugt nichts**: Honigtopf, Mindestzeit, 5/h je Absender (`services/visitor`; über 60/h insgesamt wird niemand
  abgewiesen: die Anfrage steht ungeprüft unter «Aussortiert», ohne KI und Bestätigung, `spam.crowded`) – und dann **liest die KI**
  (`services/spam`, schnelles Modell; davor die feste Regel `spam.seen`: **wer schon aussortiert ist, bleibt es** –
  gleiche E-Mail oder gleicher Name mit gleicher Firma, ohne «Kein Spam»): Spam wird **aussortiert** (`inquiry.held`
  im Log, keine Person,
  keine Nachricht, keine Bestätigung) und steht an der Gesellschaft im Abschnitt «Verlauf» unter
  «Aussortiert» und in «zu tun», bis jemand «Kein Spam» (wird angelegt wie eben gekommen, samt
  Bestätigung) oder «Spam» wählt – je Anfrage genau ein Entscheid (`ix_log_inquiry_decided`).
  **Je Absender eine Karte und eine Aufgabe** (`spam.sender`: Name + Firma, ohne Firma und bei einer Person im ERP die E-Mail);
  **«Spam» gilt für den Absender** – alle seine offenen Anfragen, und was danach von derselben E-Mail kommt,
  verwirft der Eingang still (`inquiry.discarded` mit `auto`, nur im Log) – nie allein nach Name und Firma, nie, wer im ERP
  schon eine Person ist (das steht unter «Aussortiert»); ebenso gilt «Kein Spam» für den Absender
  (alle seine aussortierten Anfragen, höchstens eine Bestätigung je Adresse und Tag; wer danach wieder aussortiert wird, steht neu da). Ohne KI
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
- **Die Geräteseite** (`/geraet`, `scripts/device.ts`, `services/device`): was der QR am Schild öffnet, `/<Nummer>/<sechs Zeichen>`, von Firebase
  ohne Weiterleitung ausgeliefert (`firebase.json`); wer scannt, landet in der Sprache des Handys. Der Satz zur Sicherheit und das Telefon stehen im
  Gebauten und brauchen keinen Server. Darunter Teile, Anleitung, Konformitätserklärung (nur unterschrieben), Bild und 3D, Foto schicken.
  **Nie** Kunde, Ort oder Bezeichnung des Stücks. Falscher Code und unbekannte Nummer klingen gleich; gebremst wird nur, wer falsch rät
  (`visitor`). `noindex`, nicht gezählt, Antwort `no-store`. Die Teile (`device.parts_of`) sind, was im Stück verbaut ist, sonst in einem Zwilling desselben
  Artikels, dazu früher Bestelltes, nur was auf der Website steht. Anfrage und Bestellung tragen das Gerät mit (`web_orders.device_object_id`).
- **3D am Teil und am Gerät**: am Artikel rechnet das ERP aus dem STEP der gültigen Fassung eine grobe Hülle (GLB, höchstens 1.5 MB,
  `lib/model.toWebModel`), ein Mensch sieht sie an und gibt sie frei. Das STEP geht nie hinaus. three.js lädt erst beim Tippen.
- **Jedes Teil steht einzeln bei Google** (Base `filled`): gebaut ist eine Seite, `scripts/part-index.ts` setzt Adresse und Produktangaben und nimmt
  heraus, was es nicht gibt; robots.txt lässt dafür `site.openApi` offen. **Google Shopping** liest `/feeds/google-<sprache>.xml` (`services/feed`): nur, was
  gerade direkt bestellbar ist und versendet wird; ohne eingeschalteten Direktkauf leer. **Euro**: ein Preis ohne MWST am Artikel steht als zweite Zeile,
  Vorschlag zum Monatskurs, bestellt wird in Euro per Anfrage.
- **Suchmaschinen – eine Regel: was nicht in den Index soll, trägt `noindex`; robots.txt sperrt nur
  `/api/`** ohne die Teile (eine gesperrte Seite kann Google nicht lesen, also auch ihr `noindex` nicht). Produktion
  `live` (indexierbar, Sitemap); Staging ganz `noindex` (X-Robots-Tag auf jeder Antwort, Meta auf jeder
  Seite). Der Kundenbereich (`/erp`, `/konto`, `/login`, `/abmelden`, `/dokument`, `site.noindexPages`)
  trägt überall den Kopf `noindex` (`firebase.json`, Wächter `seo.test.mjs`, `check-site`).
- **Neue Seiten sofort an Bing** (IndexNow, `scripts/indexnow.mjs` im Job «Hosting», nur Produktion): die Sitemap vor
  und nach dem Deploy verglichen, gemeldet in EINEM Aufruf, was neu, geändert (`lastmod`) oder entfallen ist; ohne
  Änderung keiner. Ein Fehler ist eine Warnung, nie ein roter Lauf. Schlüsseldatei `public/<schlüssel>.txt`. Die
  meisten Seiten tragen das gemeinsame `seo.contentUpdated`: wer es nachzieht, meldet sie alle, wer es vergisst, keine.
- Die alten Adressen der Wix-Website sind bewusst nicht umgeleitet (Inhaber 24.12.2026).
- **Jede Seite steht in `website/src/lib/pages.ts`** oder trägt `noindex`; `check-site.mjs`
  prüft Links, JSON-LD, Sitemap, Weiterleitungen alter hs-steiner.ch-Pfade, Budget.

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
