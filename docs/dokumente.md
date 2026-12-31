# Dokumente – die eine Ablage

> **Ist-Stand.** Wie es so wurde: `docs/history/2026-10-28-dokumente.md`. Im Zweifel gilt der Code
> (`backend/app/domain/documents.py`, `services/documents.py`, `services/fields.py`,
> `services/signing.py`, `services/ai.py`).

Ein **Dokument** ist **Datei + Art + Name + Referenz(en)**, mit eigener Objektnummer. Jede Datei
im Haus, die etwas belegt, ist eines: Lieferantenrechnung, Ausfuhrnachweis, Nachweis einer
Absenz, Zeugnis eines Stücks, Anhang einer Mail, Foto aus dem Kontaktformular, jedes Papier des Geldes
(Offerte, Rechnung, Quittung, Gutschrift, Mahnung), Lieferschein und Prüfprotokoll, AGB und Datenschutz, Verfasstes.

## Die neun Regeln

1. **Dieselbe Datei ist dasselbe Dokument** (SHA-256, partieller Unique-Index). Kommt sie ein
   zweites Mal, öffnet der Entwurf das vorhandene.
2. **Vorher gibt es nichts.** Der Entwurf lebt im Browser; «Freigeben» legt in EINEM `POST`
   Datei, Nummer, Art, Name und Referenzen an (`documents.file`, die einzige Stelle).
3. **Art und Name sind Pflicht**, beides freier Text. Ohne KI tippt sie der Mensch. Eine Referenz ist es nicht (ein 3D-Modell muss da sein, bevor ein Artikel-Entwurf es als
   Unterlage nimmt) – aber ein Dokument ohne Referenz ist eine **Aufgabe** für die Person, die es
   freigab (`tasks._unfiled`, an der Referenz der Dokumentseite), bis es irgendwo hängt oder gelöscht ist.
4. **Ein Dokument erscheint genau dort, wohin seine Referenz zeigt** – als Kachel unten am
   Datensatz (`DocumentTiles`), keine Vererbung (auch nicht Person → Firma). **Eine Referenz kann
   auf ein anderes Dokument zeigen** (Inhaber 06.12.2026): so hängt eine abgelöste Fassung (die alte
   AGB) am neuen Dokument, eine Anlage an ihrem Vertrag – sie steht dort als Kachel, ist keine
   Aufgabe und nicht löschbar, solange sie hängt. Nie auf sich selbst (`documents.add_refs`, die eine Schreibstelle einer Referenz). Ein
   eigenes «Ersetzt» gibt es nicht: man liest es aus der Referenz.
5. **Zuordnung als Vorschlag** (`services/reading`): eine wartende Anforderung geht vor
   (`services/requirements`), dann unsere Nummer auf dem Blatt, dann der Absender. Den Betrag
   vergleicht der Code (±5 %), nie die KI. Gesetzt wird erst mit der Freigabe.
6. **Ein Pflichtfeld ist änderbar, nie leer** (`documents.set_field`; Schloss statt × am Chip).
   Welche es gibt, steht an EINER Stelle: `domain/documents.FIELDS` (Zeit, Personalakte, Lohn, Gesellschaft, Geld,
   Artikel, Stück, Schluss; z. B. `time.proof`, `money.invoice`, `company.agb`), je mit
   seinem Auslöser in `services/fields.HANDLERS` – in derselben Transaktion wie die Freigabe.
7. **Gültig ist erst, was alle unterschrieben haben.** Zustand (abgeleitet): Freigegeben ·
   Unterschrift offen (ein Block auf dem Papier, um den noch niemand gebeten wurde; die Personen der
   Blöcke stehen seit Dezember 2026 in den Angaben, `facts.signers`) · Unterschrift angefragt · Abgelehnt (endgültig) · Gelöscht. **Um eine Unterschrift gebeten wird
   nur mit «Senden»** (nie bei der Freigabe) – und nur, wer eine E-Mail hat (`signing.recipient`,
   dieselbe Prüfung wie der Link).
8. **Gelöscht wird nur, was nirgends hängt** – mit Grund; Datei und Gelesenes sind weg, der
   Datensatz bleibt im Feed mit Art, Name, wer, wann, warum. Ein Papier des Geldes hängt immer
   (`money.*`) und ist damit nie löschbar (10 Jahre). Ein Prüfprotokoll des ERP wird nie gelöscht, nie von einem Scan
   ersetzt, und sein «gültig bis» steht auf dem Papier (`documents.validity_problem`): ein neues Protokoll gilt statt seiner.
   Löst ein Scan sonst ein Dokument ab, übernimmt er dessen «gültig bis» und Vorlauf, wenn er selbst keines hat (`documents.replace`).
   Wie viele Tage vorher das ERP erinnert, steht am Papier (`documents.lead_days`, leer = 30, am Stück der Vorlauf des Artikels).
9. **Wer die Referenz sehen darf, sieht das Dokument** (`services/access`): nur Personal; ein
   Teil `time:` nur die Person selbst und der Admin. **Dazu das Schloss** (`services/viewers`,
   Inhaber 05.12.2026, Änderungsakte U19): ein Dokument kann vertraulich sein – dann sehen es nur
   die gewählten Personen (zuerst nur, wer es freigibt; auch von aussen – im ERP sieht nur
   Personal, nach aussen öffnet der Link es nur, wer angemeldet darin steht, `viewers.may_open`,
   auch nachträglich) und der Admin – und die KI nur für eine dieser Personen (ihr Gespräch, ihr Claude); ändern
   dürfen nur, wer es freigegeben hat, und der Admin. Aus einer vertraulichen Mail erbt es das Schloss.
   Die Datei eines vertraulichen Dokuments (Schloss oder privater Teil) öffnet nur eine signierte, befristete
   Adresse (`attachments.sealed_url`), geprüft bei jedem Abruf.

## Wege hinein – alle in DENSELBEN Entwurf (`document-draft.tsx`)

- **«+» → Dokument**: Scannen · Datei · Verfassen.
- **Scannen** (`components/scan/doc-scanner.tsx`, `lib/doc-scan.ts`, `lib/scan-page.ts`): OpenCV.js
  (`public/vendor/opencv-<Version>.js`, geladen erst beim Scannen) findet das Blatt. Liegt es ruhig und gross genug im Bild,
  wird es **von selbst aufgenommen, ohne Rückfrage je Seite**; dasselbe Blatt kommt nicht zweimal (`watch` · `alike`). Die Seiten
  stehen unten als kleine Bilder. **«Prüfen» zeigt am Schluss jede Seite gross**: drehen, zuschneiden, neu, löschen, verschieben.
  Das ganze Foto bleibt bis zur Freigabe im Browser, «Seiten bearbeiten» am Entwurf öffnet es wieder; ins ERP kommt der
  Zuschnitt. Ein schräg fotografiertes A4 bekommt das Verhältnis A4, Schatten werden aufgehellt (`lift`, Farben bleiben), kein Schwarzweiss.
  Schliessen fragt nach, sobald es Seiten gibt. «Fotos wählen» nimmt mehrere Bilder vom Gerät – auch ohne Kamera. Ohne OpenCV
  bleibt es ein Fotoapparat (ohne Zuschneiden).
- **Mehrere Seiten werden EIN PDF** (`services/scan_pdf`): A4, das JPEG unverändert darin, dieselben Seiten = dieselben Bytes = dasselbe
  Dokument. Nur Bilder: mehrere andere Dateien auf einmal weist `documents.one_file` ab.
- **Verfassen** (`compose-chat.tsx`, `services/composing.py`): im Gespräch mit der KI, gesetzt
  in der Vorlage (`a4.written`): **auf jeder Seite derselbe Kopf** (das Wort blass und gross, das
  Logo klein, darunter Nummer und Datum – die Nummer setzt die Anzeige ein, `a4.NR_MARK`, die Datei
  bleibt dieselbe), am Ende **je Unterzeichner ein Block** (Partei, Firma, EINE Linie für Datum
  und Unterschrift – kein Ort; online unterschrieben steht dort das Datum in einer Zeile vor der
  Unterschrift –, Name, Funktion). **Die Seiten sind gerechnet, nicht geschätzt** (`a4._lines`: jede
  Zeile mit den im Browser gemessenen Breiten der Schrift) – geprüft an 68 Papieren: Bildschirm und
  PDF haben dieselben Seiten, keine läuft über. **Das Feld «Unterschreiben» ist der Meister** (`composing.who_signs`,
  nur beim Verfassen): Objektnummern von Personen, je Person ein Block. Die KI erfährt, wer darin
  steht, und ergänzt nur Partei, Firma, Funktion (`Signatory`: `object_id`, `party`, `firm`,
  `function`) – wen sie sonst nennt, steht nicht auf dem Papier; Namen werden nie zu Personen
  aufgelöst. Eine Änderung im Feld setzt das Papier neu, ohne KI. Am Bildschirm bleibt jedes Blatt A4
  und wird nur kleiner (`zoom`). Ohne KI antwortet eine Runde mit dem Grund.
  **Ein fertiges Papier** (ohne Gespräch, nur `current`: Art, Name, Titel, Einleitung, Abschnitte,
  Unterzeichner mit ihrer Objektnummer – eine unbekannte wird abgewiesen, Feld `current`) setzt
  dieselbe Route ohne KI – so bereitet Claude (MCP) oder das «+» einen ganzen
  Vertrag vor. Ein solcher Vorschlag öffnet den Dokument-Entwurf mit dem Papier; «Übernehmen» gibt es
  nicht (die Route speichert nichts, `x-draft` → `handgriff.Operation.draft`), angelegt wird mit «Freigeben».
  **Der Vorschlag bringt alles mit, was zum fertigen Papier gehört**: Unterzeichner (`signers`),
  Referenz (`refs`) und «vertraulich» (`viewers`, das Schloss) – geprüft wie beim Freigeben,
  gespeichert erst dort; «Öffnen» füllt Feld «Unterschreiben», Referenz und Schloss im Entwurf
  (`capture-context.draftFrom`). **Jedes verfasste Papier hat einen Titel** (Inhaber 08.12.2026): frei,
  aus dem Kontext oder mit der KI bestimmt, nie leer und nie nur die Art (`composing.title_problem` ↔
  `assert_title`; ein fertiges Papier ohne ihn wird abgewiesen, Feld `current.title`; in einer Runde
  mit der KI sagt es die Antwort). Er steht als Überschrift (fett, 17 px) unter dem blassen Wort im
  Kopf («Arbeitsvertrag mit Lea Muster»), so steht nichts doppelt. **Blocksatz** mit Trennung für
  Absätze und Aufzählungen (verfasste Papiere und Rechtstexte; Kopf, Überschriften, Unterschriften
  linksbündig, Belege unberührt). **Der Unterschriftsblock** in gewöhnlicher grauer Schrift (keine
  Grossbuchstaben); die Zeile «Partei · Firma» steht in jedem Block, auch leer – alle Linien auf einer Höhe;
  jeder Block nennt seine Partei, auch wer für sich selbst unterschreibt. **Keine Überschrift** über den
  Blöcken (Inhaber 09.12.2026): 12 mm Abstand trennen sie vom Text.
- **Die Sprache** (`documents.language`, Migration 273; de, fr, en, it): ein Papier hat genau eine, fest ab Freigabe. Beim
  Verfassen wählt man sie; ohne Wahl gilt die der ersten Person von aussen, die unterschreibt oder in der Referenz steht, sonst
  Deutsch (`composing.language_for`). Ihr folgen der Auftrag an die KI, Kopf, Beschriftung, Silbentrennung und «Datum, Unterschrift»;
  Art und Name bleiben deutsch. Arbeitsvertrag und Arbeitszeugnis entstehen immer deutsch. Ein Papier aus unserer Vorlage bringt
  seine Sprache selbst mit (`a4.written_in`); ein Scan hat keine, niemand muss sie angeben. Im ERP steht sie nur, wenn sie nicht
  Deutsch ist.
- **Übersetzen** (`services/translating`, Knopf am Dokument): nur für Verfasstes, nie für eine Übersetzung. Die KI schreibt aus dem
  eingefrorenen Papier einen Entwurf, ein Mensch liest und gibt ihn frei. Das neue Dokument nennt zuoberst das Original
  («Übersetzung. Massgebend ist Dokument Nr. …»), hängt an ihm (Regel 4), trägt keine Unterschriftsblöcke und ist nie offener als
  das Original (`lock_of`). Der Code zählt nach: jede Ziffernfolge so oft wie im Original, gleich viele Abschnitte, Absätze und
  Punkte; was abweicht, steht vor der Freigabe da (`differences`).
- **Ein Papier unserer Vorlage als HTML-Datei** (U127, aus einem Vorschlag): der Entwurf zeigt es ganz, wie nach der Freigabe
  (`document-draft.tsx`). Wo die Nummer hinkommt, steht bis dahin «Nr. folgt mit «Freigeben»» (`lib/draft-paper`, auch beim
  Verfassen) – nur in der Anzeige, die Datei behält ihre Marke.
- **Ein Pflichtfeld** (`document-field.tsx`): vorhandenes Dokument wählen oder «Neu».
- **Anhang einer Mail / Foto der Anfrage**: Klick öffnet den Entwurf
  (`GET /erp/messages/{id}/attachments/{i}`, aus Gmail geholt, wenn ein Mensch öffnet).
- **Papier des Geldes** (Offerte, Rechnung, Quittung, Gutschrift, Mahnung): es entsteht nicht im Entwurf, sondern mit
  der Handlung am Auftrag (`services/offers` · `invoices` · `payments` · `credits` · `reminders`), davor eine Vorschau
  (`offers.preview`, `invoices.preview`). Es ist danach eingefroren.

## Wege hinaus

- **Senden = eine Mail an der Person** (`services/sending`, Senden U20): eine Mail aus der Eingabe
  der Person; «Anfragen» in der Liste der Unterschriften legt sie an genau diese Person an und springt
  dorthin (`lib/mail-draft`); dort steht das Dokument unter «Dokumente» (weitere lassen sich dazusuchen), An, Cc und Text sind frei. Die Mail
  trägt **ihren Link** `/dokument?t=…` **ohne Ablauf** – **ein Link je Mail** (`services/mail_link`,
  Tabelle `mail_links`); die Seite zeigt die Dokumente der Mail (ihre «Betrifft»-Parteien, eins oder
  mehrere, mit Sprungleiste). Ein vertrauliches Dokument geht nur, wenn jeder Empfänger im Schloss
  steht (`sending.send_problem` ↔ `assert_send`, Feld `documents`); die Mail erbt das Schloss. **Um
  eine Unterschrift gebeten wird, wer einen Block auf dem Papier hat und die Mail bekommt**
  (`signing.ask`, die einzige Stelle; nur mit E-Mail). **Die Liste der Unterschriften** am Dokument
  (`DocumentDetail.signers` = `signing.signers`, aus den Marken `<!--sig:…-->`, `a4.signers_on`): je
  Block eine Zeile – offen · angefragt · unterschrieben · abgelehnt – mit der Handlung, die jetzt geht
  (`ask` «Anfragen» · `sign` «Unterschreiben» für meinen eigenen Block, gleich im ERP mit der
  hinterlegten Unterschrift, `signing.sign_here`). Die Blöcke SIND die Liste. Ein PDF ohne Blöcke
  bittet niemanden. Kein Erinnern, keine Sammelmail.
- **Von Hand unterschrieben** («Unterschriebenes Papier ablegen»): der Scan wird ein neues Dokument
  und **löst das Original ab** (`replaces` an `POST /documents`, `documents.replace`, in derselben
  Anfrage): er übernimmt die Referenzen ohne Pflichtfeld und das Schloss; das Original hängt an ihm
  (Regel 4) – «hängt an <Nr>», keine Handlung, offene Bitten zählen nicht mehr, alte Links
  unterschreiben nicht. Wird diese Referenz entfernt, gilt das Original wieder.
  **Senden ist Teilen, nicht Ausstellen**: ein Papier des Geldes ist mit seiner Handlung am Auftrag
  ausgestellt. Eine weitere Mail ist keine neue Mahnstufe und keine neue Fassung.
- **Wer auf `/dokument` handelt** (`mail_link.acting`): angemeldet die Person selbst; ohne Anmeldung
  die eine Person im «An» ohne Cc/Bcc – aber nur, wenn nichts davon vertraulich ist. Wen das Dokument
  nicht nennt, hat keinen Knopf (kein Hinweis). Ein vertrauliches Dokument fehlt ohne Anmeldung, die
  Seite bittet um sie (`login`) und kehrt danach zurück.
- **Unterschreiben ist eine Knopfreihe** (`beleg/consent.Consent`): grün «Als <Name> unterschreiben», rot «Ablehnen»
  (fragt einmal nach, mit Grund). Eine Offerte nimmt man dort mit dem eigenen Namen an («Zahlungspflichtig annehmen», direkt darüber das Total).
- **Unterschreiben** auf `/dokument`: ein Zug (PNG) oder Ablehnen mit Grund. Die Unterschrift
  steht auf dem Papier (`signing.signed_html` ersetzt die Marke `<!--sig:…-->`; das Papier
  selbst ändert sich nie). Gelöscht → 410 mit einem Satz.
- **Die hinterlegte Unterschrift** (Inhaber 07.12.2026): die Unterschrift gehört der Person
  (`user_profiles.signature`, ein PNG), wie ihr Passkey. Hinterlegen, ersetzen, entfernen nur sie
  selbst – im Konto unter «Sicherheit» (`signature-card`) oder beim Unterschreiben mit dem Häkchen
  «Für weitere Unterschriften merken» (nie vorgewählt); Routen `/api/v1/auth/me/signature`
  (`SelfOnly`). Angeboten wird sie nur, wer **angemeldet ist und für sich selbst unterschreibt**
  (`person` = wer auf der Seite handelt, `mail_link.acting`) – ein weitergeleiteter Link zeigt sie nie. Ein Foto
  der Unterschrift gibt es nicht (entfernt 15.12.2026): von Hand gezeichnet wird auf dem Papier, und
  der Scan löst das Original ab. Am
  Papier liegt immer eine **Kopie**: Ersetzen oder Entfernen ändert kein unterschriebenes Papier.
  Bei einem Prüfpunkt der Form «Unterschrift» wird sie nicht angeboten – dort unterschreibt oft
  jemand anderes auf dem Gerät. Rechtlich ist sie dasselbe wie die gezeichnete: eine einfache
  elektronische Signatur.

## Dateiname

**Beim Herunterladen aus dem ERP heisst die Datei nach dem Dokument**: «100000149 Rechnung Hydro AG.pdf» (Nummer, Art, Name;
`documents.download_name`, gesetzt vom Server über `?nr=` in der Adresse, `documents.erp_url`). Ein vertrauliches heisst nur
nach seiner Nummer. **Auf der Seite einer Mail** (`/dokument`) heisst sie nach dem Dokument ohne unsere Nummer: «Rechnung Hydro
AG.pdf», ein vertrauliches nur «Dokument.pdf» (`documents.outside_file`; in der Adresse steht nur eine Marke `?n=`, nie der Name,
und wer nur den Schlüssel der Datei hat, erfährt ihn nicht). Auf der Website und im Konto behält sie ihren Namen. Die Datei selbst ändert
sich nie (Prüfsumme); auf das Papier wird nichts gestempelt.

## Ein fremdes PDF ansehen

**Alle Seiten stehen untereinander, auf jedem Gerät** (U124, `components/beleg/pdf-pages`, gezeichnet von PDF.js, `lib/pdf-view`):
auf `/dokument`, bei den Rechtstexten und im ERP am Handy und Tablet (`lib/use-touch`), weil der Browser des iPhones ein
eingebettetes PDF nur mit der ersten Seite zeigt. Am Computer bleibt im ERP der Betrachter des Browsers (Zoom, Suchen, Kopieren).
Der Knopf darüber öffnet immer die Datei selbst. Zuerst zehn Seiten, der Rest auf einen Tipp; im Speicher ist nur, was in der Nähe
steht. Kommt die Datei nicht, steht ein Satz da; lässt sie sich nicht lesen (kaputt, Kennwort, Safari vor 16.4), ein Satz und der
Rahmen des Browsers; eine einzelne kaputte Seite nimmt die übrigen nicht mit.

## Ein Papier als PDF

**«Als PDF speichern» lädt ein PDF, das der Server macht** (`services/paper_pdf`, Inhaber 24.12.2026, Änderungsakte U85) –
auf jedem Gerät dasselbe, für jedes Papier aus unserer Vorlage: Geldpapiere, Verfasstes, Lohnabrechnung, Rechtstexte.
- **Der Beleg bleibt das eingefrorene HTML**; das PDF entsteht bei jedem Abruf daraus, mit den heutigen Unterschriften, und
  wird nirgends abgelegt. Eine ersetzte Rechnung hat darin keinen Zahlteil.
- **Dieselbe Adresse wie die Datei, dazu `pdf=1`** (`pdf_url` neben `html`): dasselbe Schloss, dieselbe Frist. Die
  Rechtstexte der Website: `GET /public/legal/{kind}/pdf`.
- **Name**: aus dem ERP wie oben, nach aussen der Titel des Papiers in seiner Sprache («Rechnung 100000149.pdf»).
- **Am Handy steht dasselbe Blatt, als Ganzes verkleinert** (`beleg/paper.Paper`, `lib/paper-fit`): der Rahmen ist nie schmaler als
  826 px, was nicht passt, verkleinert `transform`. Nie `zoom` oder kleinere Schrift: Safari hält dabei 9 px Schrift, aber nicht den
  Zeilenabstand. Es gilt auch für längst eingefrorene Papiere; das PDF berührt es nicht. Bis 860 px ist «Als PDF speichern» ein
  Knopf mit Wort über dem Blatt, bei einer offenen Rechnung mit Zahlteil steht der Weg über die Banking-App darunter.
- Chromium (Debian-Paket `chromium-headless-shell` im Image) als eigener Prozess: einer zur Zeit, höchstens vier warten, 20 s
  Zeitgrenze, ohne Netz, ohne Skripte, ohne die Umgebung des Dienstes. Scheitert es, sagt es ein Satz am Papier, und die
  Meldung geht an den Betrieb.
- An Mails hängt kein PDF: der Kunde öffnet den Link (Variante A). Etiketten druckt weiterhin der Browser.

## KI (optional)

Eine Tür (`services/ai.ask`), Aufgaben und Modelle in `TASKS` (Lesen: Haiku 5.5, Verfassen:
Sonnet 5.5), feste Antwortform (structured outputs), Tagesdeckel in Franken `AI_DAILY_CAP_CHF` (10), jeder
Aufruf ein Ereignis im Log (`ai.call`, Handelnder `ai` im Namen der Person). Ohne `ANTHROPIC_API_KEY` geht alles
ausser Verfassen; ein ohne KI freigegebenes Dokument wird beim Öffnen nachgelesen, sobald es
sie gibt. **Suchen** ist reine Datenbank: Nummer, Art, Name und Dateiname als Teil, dazu
jedes Wort über Art, Name, Dateiname und Gelesenes hinweg («Meldung 2026» findet «Meldung | Kanton TG 2026»).
**Welche Datei gelesen wird** (`ai.content_of`, dieselbe Regel für Entwurf und Gespräch): PDF und Bild (JPEG, PNG, WebP, GIF)
sieht die KI selbst. Den Text der übrigen holt das ERP ohne KI und ohne Bibliothek (`domain/file_text`): Excel, Word, PowerPoint, LibreOffice,
E-Mail (`.eml`), Text und CSV, DXF (Texte und Masse), ZIP (nur die Liste der Dateien), STEP – er ist auch ohne KI durchsuchbar.
Die Sorte sagt der Inhalt, nicht der Absender (`file_text.kind`). Nicht gelesen werden HEIC, PDF mit Passwort, Video und
die alten Formate `.doc`, `.xls`, `.msg`: der Entwurf sagt warum, schlägt den Namen aus dem Dateinamen vor, und die Felder stehen
vor dem Papier.
**Ein 3D-Modell (STEP)** geht nie roh an die KI: sie liest, was `domain/step` aus ihm zieht
(Teil, Stückliste mit Anzahl, Masse mit Toleranz, Angaben wie Schweisssymbol; nie die Form – die wäre geraten) – ein paar Zeilen statt Tausender
Koordinaten, genauer und unter einem Rappen.
**«Gültig bis» steht im Entwurf** (U122, neben Art und Name, freiwillig): die KI schlägt es vor, wenn es auf einem Papier steht,
das man erneuern muss (`reading._until`; nie die Gültigkeit einer Offerte, eine Zahlungsfrist oder ein vergangener Tag), sonst tippt
es der Mensch. Gesetzt wird es mit der Freigabe (`documents.set_valid_until`, dieselbe Stelle wie später am Dokument); gibt es die
Datei schon, füllt es nur ein leeres Datum. Die Frist daraus: `docs/stand/stueck-und-artikel.md`.

**Jede Seite eines PDF** (`services/pages`, Befund 06.12.2026): das Lesen im Entwurf schlägt Art,
Name und Angaben vor; den ganzen Text schreibt danach der Takt ab, **Seite für Seite** – der Text
der Seite selbst, wenn sie einen trägt (ohne KI), sonst liest Haiku ihr Bild (Aufgabe `page`). Der
Text trägt je Seite die Marke `[Seite n von m]`; was noch fehlt, heisst `…: noch nicht gelesen]` und
wird nachgeholt; eine leere Seite heisst «leer», eine, die dreimal scheiterte, «nicht lesbar» (beim Öffnen wird sie neu
versucht). Die nächste Seite kommt so oder so dran; ein Ausfall der KI (Deckel, Netz) zählt nicht als Versuch. Die KI (auch über MCP) liest jede Seite jederzeit über
`GET /erp/documents/{nr}/pages/{n}` – fehlt sie noch, wird sie gleich gelesen und gespeichert (auch im Probelauf von «abrufen»: `outside.errand`, das Gelesene ist eine Ableitung der Datei); geht das nicht (Deckel, Netz), sagt der Vermerk warum. Sofort beim Hochladen alle Seiten geht nicht: 15 Seiten brauchen über eine Minute, das Hosting gibt 60 s – darum der Takt (≤ 5 Min.).

## Speicher

Die Bytes liegen in **Cloud Storage**, je Umgebung ein eigener Bucket (`inexxio-dev-files` ·
`inexxio-prod-files`, Region europe-west6, privat, Objektname = Token), einmal von Hand
angelegt (unten); der Deploy setzt `FILES_BUCKET`. Ohne Bucket (lokal, Tests) oder wenn er
gerade nicht schreibbar ist, bleiben die Bytes in der Zeile (`attachments.data`) – eine Datei
geht nie verloren. Gelöscht
wird das Objekt erst nach dem Commit. Alles steht in `services/attachments` (`keep` ·
`bytes_of` · `discard`). Grenze 30 MB je Datei, EINE Regel für Lesen, Freigeben und das «+» (`attachments.size_problem` ↔ `assert_size`, geprüft in `documents.one_file`; Cloud Run nimmt 32 MB je Anfrage).
**Jede Anfrage hat eine Grenze** (`core/body_limit`, beim Empfangen gezählt, 413): 3 MB, eine Route mit Datei-Feld 32 MB – aus den Routen
gelesen, keine Liste; wer den Rumpf von Hand liest, sagt seine Grenze selbst (`body_max`). **Bilder** werden zuerst verkleinert,
dann gedreht und auf Weiss gelegt, nur eines zugleich, höchstens 40 Millionen Punkte (`attachments.one_picture` · `open_picture`, auch je
gescannter Seite).

Angelegt (Oktober 2026) in der Cloud Shell – für eine neue Umgebung dasselbe:

```bash
P=inexxio-dev   # bzw. inexxio-prod
gcloud storage buckets create gs://$P-files --project $P --location europe-west6 \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets add-iam-policy-binding gs://$P-files \
  --member serviceAccount:cloudrun-backend@$P.iam.gserviceaccount.com --role roles/storage.objectAdmin
```

## Rechtstexte

AGB und Datenschutz sind Pflichtfelder jeder eigenen Gesellschaft. **Kein Papier hängt die AGB an**
(Inhaber 20.12.2026): die Offerte nennt sie in einem Satz mit Fassung und Link auf `/agb` und hält das
Dokument fest (`offers.terms_document_id` – die Zusage belegt so, welche Fassung galt); Rechnungen und
Quittungen nennen keine AGB. Die
Website zeigt die AGB der Gesellschaft zum Land des Besuchers, Datenschutz und Impressum des
Betreibers. `app/assets/legal/` ist die Vorlage («Aus Vorlage übernehmen», nur Admin).
**Gespeichert ist der Text (Markdown), gezeigt wird immer das Papier**: im ERP, auf der Website und über den Link in einer
Mail derselbe Beleg mit PDF, benannt nach seiner Fassung («AGB, gültig ab …», `legal.name_of`). Die Angaben darin sind die der
Gesellschaft, an der das Dokument hängt. AGB, die eine Offerte nennt, lassen sich ersetzen, nie löschen (`documents.KEPT`).
