# Log, Dokumente, Schloss

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.
>
> Die Ablage im Einzelnen: `docs/dokumente.md`.

- **Die Seite eines Dokuments ist eine Kachelseite** (`document-overview`, `.erp-docgrid`): Überblick, Bezug, Unterschriften, Schloss, darunter das
  Papier (sehr breit: daneben), Verlauf; am Handy das Papier gleich nach dem Überblick. Der Entwurf ist dieselbe Seite, die Angaben stehen vor dem Papier.
- **Das Log** (`log`, Projektakte `docs/konzept/lernende-firma.md` §1): **eine** Tabelle,
  append-only, für alles, was geschieht. **Die Datenbank schreibt es selbst**: ein Trigger
  (`domain/log.log_row`) an jeder Tabelle hält jede Änderung fest – wer (`actor_kind`
  person · ai · system · external, `actor_id` = Objektnummer), woher (`source`, `request_id`
  je Anfrage), an welchem Ding (`object_id`, `domain/log.OBJECT`), nur das Geänderte
  (`changes`); Geheimes und Binäres nie im Klartext, ebenso Betreff und Text einer Nachricht (`SECRET_BY_TABLE`): das Log kennt kein Schloss. **Wer handelt**, setzt `core/actor.act`
  an einer Stelle (Anmeldung, `public(…)` an öffentlichen Routen, Start, Migration) – **ohne
  Handelnden scheitert jedes Schreiben**. Fachliche Ereignisse ohne Zeilen-Änderung schreibt
  `services/log.event` (z. B. `ai.call`, `mail.send_failed`, `document.read`). Unveränderlich per
  Trigger (auch `TRUNCATE`); einzige Ausnahme die Schwärzung `log.redact`, die sich selbst einträgt.
  Je abgeschlossenem Tag ein verkettetes Siegel (`log_seal`, `log.seal_due` beim Start und im Takt,
  `log.verify`). Alte `process.*`-Ereignisse bleiben im Log; keine neue Ableitung liest sie
  (Bauplan L5).
- **Welche Sorte Datei es ist, sagt ihr Inhalt** (`domain/file_text.sniff`), erst danach die Angabe des Absenders – beim Ablegen
  (`attachments.store_raw`) wie beim Öffnen eines Mail-Anhangs (`mailbox._file`). Danach richten sich Vorschau und Lesen der KI.
- **Am Server öffnet ein PDF nur `services/pdf`** (Ansehen im Browser: `docs/dokumente.md` «Ein fremdes PDF ansehen»; Seiten zählen, Text, Bild einer Seite): ein kleiner Prozess je Frage, einer zur Zeit, mit Zeit-
  und Speichergrenze, ohne die Umgebung des Dienstes – PDFium im Dienst liess den ganzen Server abstürzen. Vorschaubilder gibt es nicht. Im Browser geht ein `POST` nie von
  selbst zweimal hinaus (`lib/api`, ausser der Wisch mit Schlüssel).
- **Ein Papier als PDF macht nur `services/paper_pdf`** (Chromium als eigener Prozess, einer zur Zeit, ohne Netz und Skripte;
  nichts wird abgelegt): `docs/dokumente.md` «Ein Papier als PDF».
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
  Papier hat und die Mail bekommt** (`signing.ask`, nur mit E-Mail); **Am Dokument steht EINE Liste der Blöcke**
  (`signing.signers`: offen · angefragt · unterschrieben · abgelehnt, je Zeile die Handlung): «Anfragen» legt eine
  Mail an genau diese Person an (das Dokument darin), «Unterschreiben» ist mein eigener Block gleich im ERP (`POST
  /auth/me/documents/{nr}/sign`, nie ein Vorschlag der KI); wer über den Link der Mail unterschreibt, bekommt gleich eine
  Bestätigung an die hinterlegte Adresse (`services/acknowledge`, mit dem Schloss des Dokuments); «Unterschriebenes Papier ablegen» scannt das von Hand
  gezeichnete Papier – **der Scan löst das Original ab** (`replaces`, `documents.replace`): er übernimmt dessen
  Referenzen (ausser Pflichtfeldern) und Schloss, das Original hängt an ihm («hängt an <Nr>», keine Handlung mehr,
  offene Bitten zählen nicht, alte Links unterschreiben nicht); wird diese Referenz entfernt, ist alles wie vorher.
  Ein Papier, das nur von Hand unterschrieben gilt (`documents.BY_HAND`, die Jahresrechnung), hat weder «Anfragen» noch
  «Unterschreiben». Ein Senden-Knopf am Dokument gibt es nicht. Beim
  Verfassen ist das Feld «Unterschreiben» die Liste der Blöcke (Objektnummern); die KI ergänzt nur
  Partei, Firma, Funktion, nie eine Person. **Jedes verfasste Papier hat einen Titel** – frei, nie leer,
  nie nur die Art (`composing.title_problem` ↔ `assert_title`), als Überschrift unter dem Kopf; Text im
  Blocksatz (auch Rechtstexte), Unterschriftsblöcke ohne Überschrift, in gewöhnlicher Schrift auf einer Höhe; die
  Unterschrift selbst ist nur Tinte, eng zugeschnitten, bis 16 mm hoch (eine breite begrenzt die Spalte), sitzt mit
  dem Datum davor auf der Linie und deckt sie nie (`lib/signature-ink.paperSignature`).
- **Sprache und Übersetzung**: `documents.language` (leer = Deutsch bzw. unbekannt beim Scan), gewählt beim Verfassen, sonst von der
  Person, an die es geht; eine Übersetzung ist ein eigenes Dokument, das am Original hängt und es nennt (`services/translating`).
  Einzelheiten: `docs/dokumente.md`.
- **Persönlich ist nicht vertraulich**: eine Mail nur an persönliche Adressen (`messages.personal`) sieht auch kein Admin; geöffnet
  wird sie mit «Für alle öffnen» (`docs/stand/crm-und-mail.md`). Ein Anhang daraus wird als Dokument vorbelegt abgeschlossen; ab
  dann gelten die Regeln des Schlosses, der Admin sieht es also.
- **Das Schloss** (`services/viewers`, Migration 195, Änderungsakte U19): Dokument und Nachricht
  tragen `viewers` (Objektnummern von Personen, auch von aussen; `NULL` = offen). Abgeschlossen sehen
  es im ERP nur das Personal darin und der Admin; **nach aussen öffnet der Link es nur, wer angemeldet
  darin steht** (`viewers.may_open`, bei jedem Aufruf – wer herausgenommen wird, dessen Link öffnet es
  nicht mehr; Senden U20). Sonst keine Kachel, keine Zeile im Verlauf, keine Aufgabe, kein
  Treffer, der Name eines Dokuments heisst «vertraulich» (`record_labels.LOCKED`) – ebenso der eines Dokuments an
  einem privaten Teil (`access.closed`: Schloss oder privater Teil). **Seine Datei hat keine feste Adresse**: jeder
  Abruf verlangt die signierte, die das Dokument nach der Leseprüfung ausgibt (`documents.file_urls` →
  `attachments.sealed_url`, 8 bis 16 Stunden gültig, `no-store`; ändert sich das Schloss, gilt sie sofort nicht mehr –
  410, neu öffnen); Gespräch und Vorschlag nehmen ihren Schlüssel nicht (`documents.basket_file`). Offene Dokumente, Bilder und Rechtstexte behalten ihre feste. **Eine Nummer eines vertraulichen
  Dokuments nimmt das ERP nur von dem, der es sehen darf** (Zeugnis am Stück, STEP-Datei, Antwort beim Prüfen, Frist am
  Auftrag, Lieferantenrechnung); was schon gesetzt ist, bleibt gültig. Wer es anlegt,
  steht immer darin; ändern (`POST …/documents/{nr}/viewers` · `…/messages/{id}/viewers`) nur er
  und der Admin (`policy` «lock»). **Die KI liest genau als die Person, für die sie arbeitet**
  (Inhaber 06.12.2026, siehe «Der Assistent») – ihr Schloss gilt; was ohne Person für alle
  gespeichert wird (das Wissen), liest nur Offenes (`ai_tools.reader`). Eine Nachricht
  ohne eigenes Schloss trägt das der Nachricht, auf die sie antwortet (`communication._inherited`, in `write`): im ERP die gewählte
  (`MessageIn.answers`), bei einer Mail der wirkliche Faden (`References`, sonst Gmails Unterhaltung); fehlt beides, dasselbe Anliegen mit
  derselben Person von aussen – von aussen nur eine Antwort («Re:»). Ein gleicher Betreff allein schliesst nichts ab. Ist die Nachricht
  wieder für alle offen, sind es auch die Antworten darauf; ein Dokument aus dem Anhang einer
  abgeschlossenen Mail ebenso. Oberfläche: `components/erp/lock.tsx` (Knopf, Personen, Zeichen)
  in Entwurf, Eingabe, Dokumentseite, Kachel und Nachricht. **Eine Ausnahme beim Lohn**: den Zahlungsauftrag der Löhne
  öffnet auch die zweite Person, die in seinem Schloss steht (`domain/documents.SIGNED_PART`, `access._by_name`) – sonst kein Lohnpapier.
- **Im Browser öffnen sich Bilder, PDF und Papiere in HTML** (`attachments.INLINE_SAFE` · `PAPER`: Rechnung, Lohnabrechnung,
  AGB der Website), jede andere Datei wird heruntergeladen (`Content-Disposition: attachment`). **Eine abgelegte Datei führt nie
  Skripte aus**: `firebase.json` gibt `/api/v1/attachments/**` eine eigene Richtlinie, weil Hosting die des Dienstes ersetzt
  (Wächter `frontend/scripts/hosting.test.mjs`). 3D-Modell, Video und eingebettete Bilder zeigt das ERP trotzdem.
- **Ein Video wird ganz geholt und aus dem Speicher gespielt** (`video-view`, `blob:`; Safari spielt eine Adresse nur mit einzelnen
  Bereichen). Kennt das Gerät das Format nicht, steht ein Satz da, mit «Herunterladen». MP4 und MOV erkennt der Inhalt (`file_text.kind`);
  sagt der Absender Ton, bleibt es Ton. Umgerechnet wird nichts, die Grenze ist 30 MB wie für jede Datei.
- **Unterlagen einer freigegebenen Fassung** werden nie gelöscht, abgelöst oder vertraulich (`services/step_documents`, siehe
  «Unterlagen am Schritt» in `stueck-und-artikel.md`).
- **Der Speicher darf höchstens rund 10 Sekunden schweigen** (`attachments._PATIENCE`), Stripe rund eine halbe Minute
  (`stripe_pay.PATIENCE`): danach bleibt die Datei in der Datenbank, eine Erstattung gilt als offen.
- **Ein Fehler der Datenbank nennt nie Werte** (`core/database`, `hide_parameters`): Löhne, AHV-Nummern und Mails stehen in keiner Meldung.
- **Zustände eines Dokuments** sind ein eigener Katalog (`domain/document_states`, generiert nach
  `frontend/src/lib/status-catalog.ts` als `DOCUMENT_STATE_CATALOG`).
- **Person, Firma, Adressbuch, Nachricht** – siehe «CRM».
