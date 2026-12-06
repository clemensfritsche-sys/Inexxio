# Aufgaben: eine Liste statt der Zuteilung (06.12.2026)

**Entscheid des Inhabers (06.12.2026):** die automatische Zuteilung wird durch eine einfache
Liste ersetzt. Jede Person sieht jede Aufgabe, die zu ihren Kompetenzen passt (und die sie darf),
das früheste Datum zuerst; wer eine nimmt, hat sie.

## Was gebaut ist

- **`tasks.view`** (`GET /erp/tasks`): je Aufgabe `mine` (ich habe sie), `offered` (frei, ich darf und
  kann sie – «Nehmen»), `orphan` (niemand im Personal darf und kann sie), beim Admin `holder` und
  `holder_name`; dazu `since` (das Datum), `type` und `name` des Datensatzes für die Liste.
  Sichtbar ist: meine · angebotene · verwaiste · beim Admin alle. Eine genommene sehen andere nicht
  mehr.
- **`tasks.take`** (`POST /erp/tasks/{key}/take`): unter `locks.TASKS`; erledigte oder nicht mehr
  erlaubte Zuordnungen geben sich vorher frei (`_holders`, auch beim Lesen); gibt es die Aufgabe
  nicht (mehr) → 404, darf oder kann ich sie nicht → 403, hat sie jemand → 409 `task_taken`. Eine
  neue ersetzt meine bisherige (eine Zeile je Person in `task_focus`). Der eindeutige Schlüssel an
  `task_key` steht hinter der Sperre; ein Savepoint macht aus ihm 409 statt 500.
- **Oberfläche**: zuoberst im Feed (ohne Filter und Suche) `feed-panel.TaskList` – «Meine Aufgabe»,
  darunter «Zu tun» mit den angebotenen (Symbol, Name, Nummer, Datum, «Nehmen»; drei, der Rest hinter
  «Alle zeigen»). Das rote Zeichen bleibt (Hover «Zu tun», «!» = «Niemand im Personal kann das»;
  beim Admin «genommen von …»). «Abgeben» am Zeichen ist weg.

## Was entfiel

`tasks.dispatch`, `tasks.presence` (die Zeiterfassung brauchte sie nicht; ihre Funktionen
`running`, `covering`, `contract_on` bleiben dort in Gebrauch), `tasks.hand` und die Route
`…/hand`, die Aufgabe `tasks` im Takt, das Mapping `task_focus.handed_key` (Zwei-Deploy-Regel:
`PENDING_DROP`, `docs/backlog.md`). Vermerk in `docs/attic.md`.

## Bewusst nicht

- **Kein «Zurücklegen».** Wer eine Aufgabe hat, gibt sie ab, indem er eine andere nimmt, oder sie
  erledigt sich. Folge: wer in die Ferien geht, behält seine eine Aufgabe; der Admin sieht, wer sie
  hat. Kommt das vor, ist «Zurücklegen» eine kleine Route neben `take`.
- Kein Hinweis «wer hat sie» für Mitarbeitende (nur der Admin).

## Geprüft

`tests/test_tasks.py`: jede sieht, was sie kann, früheste zuerst · wer nimmt, hat sie, andere sehen
sie nicht, der Admin sieht wer, eine neue ersetzt die alte, ohne Kompetenz 403, schon genommen 409 ·
eine erledigte gibt sich frei (404 beim Nehmen) · «!» nur, wenn niemand im Personal sie kann ·
zwei nehmen zugleich (zwei Sitzungen, die zweite wartet an Sperre bzw. Schlüssel) → genau eine,
die andere 409. Gegengeprüft gegen die Bug-Formen (je eine Mutation am Dienst, je ein roter
Test): angeboten trotz Halter · weder Sperre noch Savepoint (IntegrityError statt 409) · erledigte
nicht freigegeben · «!» nie · Nehmen ohne Kompetenz. Allein ohne Sperre bleibt grün – der
Savepoint trägt dann; gewollt.
