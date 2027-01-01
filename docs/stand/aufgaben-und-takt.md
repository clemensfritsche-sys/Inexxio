# Aufgaben und Takt

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## Aufgaben – wer macht was (Projektakte `docs/konzept/aufgaben.md`, gebaut)

- **Eine Aufgabe ist eine Stelle im ERP, an der jemand etwas tun muss** – abgeleitet, nie
  angelegt, nie abgehakt (`services/tasks.collect` über die Quellen in `tasks.SOURCES` – jeder Bereich
  meldet sich an; ebenso `fields.HANDLERS` und `requirements.SOURCES`): offene Nachrichten
  (`communication.open_threads`; wer von uns im «An» steht, hat sie, bei Abwesenheit alle; eine persönliche Mail nur ihre
  Personen, sie steht auch in der Übersicht des Admins nicht: `Task.asked`, `Task.personal`) · aussortierte Anfragen der Website (`spam.open_held`, an der
  Gesellschaft) · eigene Vorschläge der KI · ein Dokument ohne Referenz (nur wer es freigab, `tasks._unfiled`; eine
  abgelöste Fassung hängt man ans neue Dokument, und der Scan, der ein Papier in einem Pflichtfeld ablöst, ist damit zugeordnet) · eigene Zeiterfassung und Pflichtangaben (nur die Person) ·
  Feiertage und
  Rechtstexte (Admin). Der KI-Deckel ab 80 % ist eine gewöhnliche Aufgabe des Admins (`tasks._ai_cap`; einen «Hinweis»
  daneben gibt es nicht).
  Eine Aufgabe trägt keinen Satz: Schlüssel, Ort (`object_id` + `part` = `data-todo`), Kompetenz,
  Datum.
- **Kompetenz** (`domain/competences`, sieben Fähigkeiten: Büro · Lager · Bauen · Schweissen ·
  Elektrik · Konstruieren · Kranprüfung; die alten Wörter bildete Migration 216 ab). **Sie folgt dem
  Ort**: an einer fremden Person Büro, an mir nur ich, an der eigenen Gesellschaft das Recht Admin.
  Wer was kann: `user_profiles.competences`, nur am Personal, gesetzt vom Admin im Feld
  «Fähigkeiten» der Stammdaten (`components/erp/competences.tsx`; im Code heissen sie Kompetenzen) (dasselbe PATCH); **die
  letzte Person einer Kompetenz kann sie nicht
  verlieren** (`competences.drop_problem` ↔ `assert_drop`).
- **Eine Liste, kein Zuteilen** (Inhaber 06.12.2026, `tasks.view`): jedes Personal sieht **jede
  Aufgabe, die es darf und kann** (Recht und Kompetenz, `tasks.may`; Eigenes nur die Person, Admin-
  Rechtliches nur der Admin), **was heute nötig ist, zuerst** (EINE Reihenfolge `domain/task_order` für
  Feed und «Jetzt», mit Grund im Hover; fehlt die Dauer, zählt das Datum; eine **Frist** – MWST, Lohn, Jahresende – steht als `task_order.deadline`, 14 Tage
  davor «heute nötig»; das Datum der Aufgabe ist der erste Tag, an dem es geht, nie die Frist). Den Zahlungsauftrag der Löhne
  (`pay-order`) bekommt nur die hinterlegte zweite Person, ohne Betrag. **Wer eine nimmt,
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
- **Was man sieht** (`GET /erp/tasks`): zuoberst im Feed der eigene Datensatz (dort wird gestempelt; am Handy vor «Jetzt», `lib/feed.pinnedRows`), darunter (ohne Filter und Suche) **EINE
  Aufgabe** – meine, sonst die früheste, die ich nehmen kann (mit «Nehmen»); ihr Datensatz rückt
  mit **seiner eigenen Zeile** nach oben und steht darunter nicht noch einmal (keine Kopie;
  Inhaber 06.12.2026). Darunter **jeder andere Datensatz mit einer Aufgabe, auch ohne geladene Zeile** (ein Stück, ein Auftrag
  hinter der ersten Seite: Art und Name kommen aus der Aufgabe), in der Reihenfolge des Servers; drei stehen da, «… weitere
  zeigen» öffnet alle und bleibt offen. Die Zahl oben ist genau das, was die Liste zeigen kann. Das
  **rote Zeichen** am Symbol und an der Stelle, **immer in der Titelzeile gleich nach dem Titel, mit «Nehmen» oder
  «Loslassen» daneben, nie schwebend** (`Card todo`, `TodoChip`; ein Block ohne Kachel: `TodoAt`; U97) –
  Hover «Zu tun». Der Admin sieht jede Aufgabe, dazu wer sie genommen hat (im Hover); alle sehen
  «!», wo **niemand im Personal** sie kann (keine Kompetenz).
- **Was eine Aufgabe heisst, steht einmal** (`domain/task_words`, Wächter `tests/test_task_words.py`): je Art ein Wort für eine und für
  mehrere, die Antwort trägt `what` und `what_many`; ein Schritt heisst wie der Schritt, eine Angabe trägt ihren Namen (`Task.name`).
  Liste, «Jetzt» und die Kacheln «Zu tun» (`overview-ui.TodoTiles`) lesen nur das.
- **Kein Auftrag verstummt** (`services/order_next`, `unsent`): EINE Aufgabe am Geld aus der Stufe der Verrechnung
  (`money-next`), «gestellt, aber
  nicht gesendet» am Papier, «Konformitätserklärung unterschreiben» für die Person des Blocks.
- **Nachfragen** (`offer-ask:<Dokument>` am Auftrag, Büro, `unsent.asks`): 10 Kalendertage nach dem ersten Versand (Mail, die
  ankam, oder «Von Hand übergeben») der geltenden, offenen Offerte – bis zum ersten Kontakt ab diesem Tag
  (`docs/stand/geld-und-auftrag.md` «E4»). Rein abgeleitet, zwei Abfragen für alle Offerten.
- **Aufgaben am Kern** (E10a): je Auftrag und Schritt eine (`step:<Auftrag>:<n>`, Fähigkeit aus «Wer», Teil
  `step:<n>`); E11 dazu «Prüfen» (`check:<Auftrag>:<n>`), eine Abweichung bestätigen (`deviation:<Id>`), «Verrechnen?»
  (`deviation-bill:<Id>`, Büro), eine neuere Fassung (`order-version:…`, Büro) und eine Fassung der Vorlage bestätigen
  (`template-confirm:…`, Konstruieren); E12 Material des Kunden anrechnen oder beigestellt (`material:<Auftrag>`,
  Büro, Teil `material`); E13 «Abschliessen» (`finish:<Auftrag>`, Lager, Teil `schluss`) und ein Befund ohne Nachweis
  (`proof:<Auftrag>:<Tatsache>`); E14 «Fertig bis» vorbei (`order-due:<Auftrag>`, Büro) und eine Frist
  (`deadline:<Dokument>:<Ding>`, Büro); E15 «Ware fehlt» (`article-supply:<Artikel>`) und an der Wurzel `loop-missed`
  · `loop-stop` · `loop-return` (alle Büro); eine Bestellung der Website: «Bestellung versenden» (`ship:<Auftrag>`, Lager) oder, wenn ein Stück fehlt,
  «Ware fehlt, Kunden anrufen» (`ship-short:<Auftrag>`, Büro, heute) statt «Abschliessen» (`services/shipping`); der Rückruf
  (`recall:<Sperre>`, Büro, heute, Teil `rueckruf`; ohne offene Sperre zwei kurze Abfragen, sonst je Ebene eine Handvoll, nie je Stück); endet eine genommene Aufgabe, endet ihre Zeit (`tasks.settle`) – eine
  Aufgabe kann Personen ausnehmen (`tasks.Task.not_for`: nie, wer es machte oder verlangte); «Nehmen» steht nur am
  Datensatz, am roten Zeichen der Stelle (R78) – der Feed und «Jetzt» öffnen nur. Die alten Aufgaben am Kern (Zahlung,
  Wiederholung, das Datum am Auftrag) sind mit E1 entfernt; sie
  kommen, wo der Neubau sie braucht.

## Der Takt

Cloud Scheduler ruft alle 5 Minuten, Tag und Nacht, `POST /api/v1/internal/tick` – was nicht
von einem offenen Browser abhängen darf. **Die Aufgaben stehen an einer Stelle**
(`services/tick.TASKS`): Siegel des Logs · Website-Statistik aufräumen (`site`: Schlüssel des Vortags weg, dazu die
Zähler der automatischen Mails) · Zugang nach einem Austritt beenden (`leave`, `leaving.end_access`: ab dem Folgetag,
einmal je Austritt) · fällige
Wiederholungen anlegen (`loop`, E15) · bezahlte Bestellungen der Website nachholen, alte Zettel schwärzen (`shop`) · Mails holen und senden · die KI (Gespräche nachholen, auf die sie nicht antwortete,
jede Seite gescannter PDF abschreiben (`services/pages`), Bedeutungs-Zahlen für «im Wissen suchen»; alles unter 50 s,
`ai.until`) · Foto der Unterschrift holen, das von Ausgetretenen löschen (`portrait`) · Siegel des Logs nachrechnen (`seals`, `services/log_check`, jedes einmal im Monat; stimmt eines nicht → Fehlermeldung) · Prüfsummen der Dateien (`files`, `services/file_check`, jede einmal im Monat; verändert oder weg →
Fehlermeldung). Je Aufgabe eigene Sitzung
(das System, `job`), Advisory-Lock (läuft sie anderswo: übersprungen), Zeitgrenze, ein
Fehlschlag hält die übrigen nicht auf (Antwort 500 → Alarm); **ein kaputter Eintrag auch nicht**:
jede Schleife über Einträge läuft durch `tick.each` (je Eintrag gespeichert, eine Ausnahme wird
gemeldet und gezählt – `talk.failed` · `tick.item_failed` –, nach drei
Versuchen gibt der Eintrag auf, statt jeden Lauf vorne zu stehen). Getanes steht im Log
(`tick.<name>`), Leerlauf nicht. Anmeldung: Google-Token (OIDC) des Dienstkontos `inexxio-tick@`, geprüft
in `core/oidc` (`TICK_AUDIENCE`, `TICK_SERVICE_ACCOUNT`; ohne sie 503). Eingerichtet im Deploy
(Job «Takt»), einmal je Projekt `infra/setup-takt.sh` (Dienstkonto, Rechte, Alarm per Mail).
