# Der Assistent (KI, «+», Claude über MCP)

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## Der Assistent (Bauplan-Phase 5 – nicht der Phasenplan unten –, Projektakte `docs/konzept/lernende-firma.md`, Bauplan `docs/konzept/phase5-bauplan.md`)

- **Zwei Dinge: Gespräch und Vorschlag** (Variante B «Die Maske ist der Vorschlag», Inhaber 22.12.2026, U52). Im «+»
  sagt die Person, was ist (Text, Sprache, Foto, Datei, Stecknadel); die KI findet alles, was die Person sehen darf, redet
  mit und bereitet **Vorschläge** vor (im Code: Handgriff). **Die KI führt nie aus, und sie schlägt nur vor, was der Mensch
  ganz sieht.** Wo entschieden wird, sagt EINE Regel (`handgriff.opens`): `take` – die Karte am Datensatz mit
  «Übernehmen» · `draft` – die Maske bzw. die Mail-Eingabe öffnet ausgefüllt (jede E-Mail, jedes «Neu anlegen») · `form` –
  das Formular mit Vorschau (Offerte, Rechnung, Gutschrift, Fassung, alles mit Prüfsumme – und alles, was die
  Karte nicht ganz zeigen kann: eine Handlung ohne Wert, ein Papier, eine Zeile, die nur ihre Kennung nennt,
  `_shows_all`); `run` weist `draft` bei Mail und
  Dokument und jedes `form` ab (409 `in_draft`). **Die Karte zeigt jeden Wert in Worten** (`services/proposal_view`:
  `values`, Datensätze mit Nummer und Name, alt → neu, wie es jetzt ist; `mail`; `missing` und `missing_fields` = was
  fehlt). Hat sich ein betroffenes Feld seit dem Vorschlag geändert, weist «Übernehmen» ab (409 `stale`).
  Was eine Maske nicht übernimmt, nennt sie oben. **Jede Maske kommt ganz ausgefüllt**: der Auftrag mit seinen Positionen
  (`OrderIn.lines`, höchstens 50, ganz oder gar nicht, mit ihrer Währung `currency` – nie still die der Anschrift),
  die Person mit ihrer neuen Firma, das Dokument mit Datei; die Offerte öffnet ihr
  Formular am Auftrag ausgefüllt (`lib/proposal.filledForm`, `order-form.proposeMoneyForm`) und erledigt den Vorschlag
  selbst. **Wissen** ist das Ergebnis: Notizen und Dokumente am richtigen Datensatz.
- **Ein Vorschlag ist die echte Route** (`services/handgriff.py`): Methode, Pfad, Werte; übernommen
  im selben Prozess über ASGI, **mit den Rechten der Person** (`core/auth.ACTING`) und denselben
  Prüfungen – kein zweiter Weg. Welche Handlungen es gibt, **folgt aus den Routen**
  (`handgriff.operations`: schreibt, verlangt Personal – auch eine ERP-Route, die jede angemeldete
  Person nimmt –, nimmt JSON; mit Datei → nur von Hand; nichts aus
  `routers/assistant`;
  was die KI weiss und ein Feld hat, gehört gleich hinein, mit Quelle in der Zeile – so sagt es
  «vorbereiten» selbst, für «+» und Claude) – **keine Liste, nur Rechte**. Nie ein Vorschlag
  ist, was selbst nichts tut oder die Hand braucht (Vorschau, Upload, Postfach verbinden, Geld auf eine Karte zurück –
  `handgriff._proposable`). Ein Feld oder ein Filter, den es nicht gibt, wird abgewiesen, mit den richtigen Namen
  (`unknown_field`). Die KI bekommt die
  häufigsten im Auftrag (`ai_tools.common`), alle findet sie mit `handlungen` (aus den Routen erzeugt, nie gepflegt);
  die Felder einer Handlung schlägt sie nach (`handlung`) – **jedes Feld sagt dort selbst,
  was es braucht** (siehe Leitbild «Das Feld erklärt sich»), keine Regel nur für die KI. **Lesen** ebenso: `abrufen` ruft
  jede lesende Route des Personals (auch die, die jede angemeldete Person sieht) (`handgriff.reads` · `look`), als die
  Person, für die sie arbeitet,
  hinter einem Sicherungspunkt, verworfen; den offenen Datensatz bekommt sie gleich mit der Nachricht.
- **Vorbereiten = Probelauf** in eigener Sitzung, dann verworfen (Regel 1: nach aussen erst nach
  dem Speichern, `core/outside`); was nicht geht, wird keine Karte, die KI erfährt den Satz der
  Route. Auch eine Handlung mit Datei wird geprobt, mit der Datei aus dem Korb (`handgriff._file_of`).
  **«Fehlen darf etwas, falsch sein nichts»** (Inhaber 23.12.2026, U54): fehlen nur Werte (400/422,
  `handgriff.incomplete`) und gibt es eine Maske, wird es trotzdem ein Vorschlag, die Karte sagt in den Worten der Maske, was
  fehlt; ohne Maske fragt die KI danach. **Trägt das abgewiesene Feld einen Wert, oder nennt der Vorschlag einen Datensatz,
  den es nicht gibt** (`handgriff._wrong`), entsteht keiner: die KI korrigiert sofort. Ebenso, wenn die Datei schon
  ein Dokument ist. Was die Person nicht darf, wird nie eine Karte. **Derselbe Vorschlag noch einmal** (die Antwort kam nicht an)
  ist derselbe, mit seiner Nummer. Er steht nur an einem Datensatz, den es gibt (`handgriff.target_of`, beim Dokument an
  dem, an dem es hängen soll). **Übernehmen genau einmal** (`handgriff.done`, eindeutiger Index
  `ix_log_handgriff_done`), ganz oder gar nicht. **Kein Vorschlag wartet auf einen
  anderen**: was zusammengehört, ist einer. **Ändern statt ersetzen** (`handgriff.change`, Ereignis
  `handgriff.changed`, Werkzeug `aendern`): dieselbe
  Nummer, dieselbe Handlung, neuer Probelauf; geht er nicht, bleibt der alte Stand; betrifft er danach einen anderen
  Datensatz, steht er dort. Die jüngste Fassung gilt; «Übernehmen» nennt die gesehene (`rev`,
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
  der KI als Markdown – sie formatiert, wie sie will; Vorschlag-Karten `handgriff-card.tsx` – **offene stehen
  gesammelt zuunterst**, übernommene und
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
  den Referenzen; mit der Freigabe ist der Vorschlag erledigt (`…/done`). Gibt es die Datei schon, erledigt ihn «Vorhandenes
  nehmen». **Was die KI nicht lesen kann** (HEIC, PDF mit Passwort, Video …), überspringt sie im Gespräch mit einem Satz
  (`ai.unreadable`), statt dass die Antwort scheitert. **Eine Notiz** aus dem Gespräch öffnet in
  der Eingabe ihres Datensatzes
  (Intern, an niemanden; `lib/open-message`, wie jede Nachricht) – dort ändern, «Speichern» erledigt den Vorschlag.
  Die Zahl am «+» = meine offenen Gespräche und
  Aufnahmen, die nicht abgeschrieben werden konnten (`lib/assistant.useUnfinished`) – im Rot der Aufgaben.
  **Ein Vorschlag hat genau einen Ort, den Datensatz, den er betrifft** – dort wird entschieden; ein offener
  eigener Vorschlag (aus dem «+» oder aus Claude) ist eine Aufgabe nur für die Person (`tasks._proposals`).
  **Jeder lässt sich erledigen**: zuoberst im Entwurf steht, was fehlt und was nicht hineinpasste
  (`capture/proposal-left`); Zurück lässt ihn offen, **«Nicht mehr nötig»** (dort und an der Karte) legt ihn weg.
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
  über MCP –, und als Aufgabe nur für die Person (`tasks._proposals`); im «+» steht er nicht. Claude sieht
  mit «vorschlaege» alle offenen der Person, auch aus früheren Gesprächen, und ändert oder legt weg nur solche dieser Person
  (`ai_tools.erp_tools`); das Gespräch selbst führt die Person in Claude. Anmelden ist OAuth
  2.1 über die bestehende Anmeldung, **ohne Tabelle**:
  Client-Kennung, Code und Zugang sind signiert (`core/signed`), der Code (PKCE S256) gilt genau
  einmal (`mcp.grant`, eindeutiger Index), getrennt ist getrennt (`mcp.revoked`); nur Personal.
  **Offen** ist eine Verbindung, solange sie nicht getrennt und zuletzt (Erlauben oder jüngste
  Erneuerung) vor höchstens 30 Tagen benutzt ist (`mcp._OPEN`, dieselbe Abfrage für Liste und jede
  Anfrage) – trennt jemand in Claude selbst, fällt sie so von selbst weg. Gesehen und getrennt im
  Konto (Sicherheit) und am ERP-Datensatz (Abschnitt «Sicherheit», selbst · Admin). Erlauben auf `/erp/verbinden`; das Hosting leitet
  `/.well-known/oauth-*` an den Dienst. Protokoll: JSON-RPC über einen `POST`, ohne SDK. **Jedes Werkzeug sagt, ob es nur liest**
  (MCP `annotations`, `ai.Tool.reads`, `mcp._schema`): alle lesen ausser «vorbereiten», «aendern», «weglegen» und «datei_ablegen»; keines ändert etwas
  unwiderruflich – so gruppiert der Client sie und fragt bei «liest nur» nicht bei jedem Aufruf nach.
  **Eine Datei hinein** (`datei_ablegen`, nur über MCP): nie als Text im Aufruf, sondern ein **Link zum
  Hochladen** – signiert, für die Person und ihre offene Verbindung, 15 Minuten, genau einmal (`mcp.upload`,
  eindeutiger Index); der Client lädt mit einem Befehl hoch (`PUT /api/v1/mcp/upload/{link}`, ≤ 30 MB), die
  Datei liegt im Korb wie aus dem «+», mit ihrem Schlüssel bereitet Claude das Dokument vor. Claude.ai im
  Browser braucht dafür die Domain in der erlaubten Netzwerkliste seiner Code-Ausführung.
- **Aus Mails bereitet die KI nichts vor** (aus seit 22.12.2026, `docs/attic.md`): der Vorschlag lief mit den Rechten dessen,
  dem das Postfach gehört, aus dem Text eines Fremden. Einen Vorschlag sieht immer nur die Person, die ihn vorbereiten
  liess (und der Admin).
- **Vorschläge am Datensatz** (`components/erp/pinned.tsx`, `GET …/assistant/pins/{nr}`) unten im Verlauf: nur meine offenen; ohne
  einen steht nichts da. Eine Zusammenfassung des Wissens durch die KI gibt es nicht (`docs/attic.md`); gesucht wird in den Notizen selbst.
- **«Entwurf» in der Mail** (`services/mail_write`, `POST /erp/messages/write`): die KI schreibt den Text aus
  Stichworten, Verlauf und der Mail, auf die
  geantwortet wird – liest als die schreibende Person, nie Notizen, Internes, Stücke oder Artikel, speichert und
  sendet nichts; «Vorheriger Text» holt das Getippte zurück. Was sie nicht weiss,
  steht als «[prüfen: …]», und so geht keine Mail hinaus (`mail-draft.openGap`). Nie ein Vorschlag.
- **«Was haben wir für … gemacht, zu welchem Preis?»**: `GET /erp/records/{nr}/orders` – die Aufträge einer Person oder Firma mit
  Positionen, Total netto und Zustand in einer Abfrage.
- **Im Wissen suchen** (`services/memory.py`, Migration 174): Notizen, Dokumente und entschiedene
  Handgriffe (aus Gesprächen nur ausgeführte, nie eine Nachricht – die Notiz steht selbst da) bekommen
  Bedeutungs-Zahlen (Vertex AI, `ai_memory`,
  pgvector; der Takt holt nach). Werkzeug `wissen` der KI; gefunden wird nur, was jedes Personal
  sehen darf. Ohne Vertex keine Suche nach Bedeutung, sonst nichts.
- **Die KI liest genau als die Person, für die sie arbeitet – EINE Regel** (Inhaber 06.12.2026,
  07.12.2026: wer die Antwort sieht, dessen Sicht gilt; sehen sie alle, nur Offenes): ihre
  Werkzeuge bekommen diese Person ausdrücklich (`ai_tools.tools_for(db, person)` ·
  `erp_tools(db, person, home=…, source=…)` – Lesen, Abrufen, Probelauf, Weglegen aus EINER Stelle),
  mit ihren Rechten und ihrem Schloss: im «+» wem das Gespräch gehört (auch wenn der Admin
  hineinschreibt), in Claude die angemeldete Person. Was jedes Personal sieht – der Index des Wissens – liest als
  `ai_tools.reader` (Rolle `employee`, ohne eigene Nummer: nur Offenes); ein
  Werkzeug ohne Person ebenso, nie «alles». Wächter `test_schloss` (`…reads_exactly_as_its_person`,
  `…every_door_binds…`). **Einen Datensatz liest sie über die Route, die ihn einem
  Menschen zeigt** (`ai_tools.ROUTES` → `handgriff.look`): dieselben Felder, dieselben Rechte; ein
  Dokument dazu mit seinem gelesenen Text (nach `access`). Eine Tür: `services/ai.py` (`converse` mit Werkzeugen,
  Aufgaben `talk` · `read` · `compose` · `mail`, je Zug ein `ai.call` mit Kosten und Dauer
  `ms`; Anleitung und Werkzeuge im Zwischenspeicher des Anbieters, `cache_control`; `ai.until` hält
  jede Anfrage über das Hosting unter 60 s). Ist der Anbieter überlastet, versucht das Gespräch es zweimal neu; die Antwort ist,
  was die KI zuletzt sagt; ein gekürztes Ergebnis und eine abgebrochene Antwort sagen es. Der Auftrag steht wörtlich
  in `backend/app/assets/ai/auftrag.md`.
  Fällt die KI aus, bleibt das Gespräch Text; der Takt antwortet nach (`talk.catch_up`).
- **Deckel in Franken** (`AI_DAILY_CAP_CHF`, 10 je Schweizer Tag, Preise in `ai.PRICES`); ab 80 %
  eine Aufgabe für den Admin am Betreiber (`tasks._ai_cap`, Schlüssel `ai-cap:<Betreiber>`).
- **Sprache** (Bauplan-Phase 4, `docs/konzept/phase4-bauplan.md`, `services/recordings.py`,
  `components/erp/capture/recorder.tsx`): «Aufnehmen» im «+» – dezent in der Leiste der Eingabe
  (Punkt, Zeit, Pegel von rechts nach links, ■; Bildschirm bleibt an); **30 s Stille halten von
  selbst an** (`lib/recorder.silence`). Der Browser schickt **alle 30 s ein Stück**, je **5 Minuten ein Abschnitt** (eine
  eigene Datei); ein Stück wird wiederholt, solange die Seite lebt (aufgegeben nur bei einer
  Abweisung); fällt das Mikrofon aus, endet die Aufnahme sauber. Bricht sie ab, gilt sie nach
  **30 Minuten Ruhe** als gestoppt – nichts bis dahin geht verloren. **Gemini** (Vertex AI, `ai.transcribe`,
  `gemini-3.5-flash`, dieselbe Tür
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
