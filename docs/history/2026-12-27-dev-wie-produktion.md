# Dev auf den Inhalt der Produktion bringen (27.12.2026)

**Auftrag (Inhaber):** Neues soll künftig immer zuerst auf Dev und dann in der Produktion eingespielt werden. Dafür soll Dev
inhaltlich gleich stehen; abweichen dürfen nur die E-Mail-Adressen (Personal, Kommunikation).

**Befund:** Beide Umgebungen tragen denselben Code, aber andere Nummern, Personen und Dokumente; auf Dev waren rund 40 Aufgaben an
Testdatensätzen offen. Gebuchtes ist unveränderlich – Datensatz für Datensatz lässt sich Dev nicht angleichen.

**Gebaut:** `scripts/copy-prod-to-dev.sh` (mit `dev-keep.sql`, `dev-adapt.sql`, dem bestehenden `reset-dev-db.sql`; die Verbindung
neu einmal in `scripts/lib/db.sh`, auch für `dump-db.sh`). Dazu der Riegel `mailbox.may_reach`: eine Testumgebung schreibt nur, wer
sich dort selbst angemeldet hat.

**Geprüft:** mit zwei echten Datenbanken lokal, Google nachgestellt: guter Lauf, gescheiterte Dateikopie, gescheitertes Einspielen
(Dev blieb, wie es war), Produktion danach Zeile für Zeile gleich. Danach vom Inhaber gegen Cloud SQL
ausgeführt (27.12.2026): der Lauf war erfolgreich. Tests:
`tests/test_dev_wie_prod.py`.

**Verworfen:** Angleichen über Vorschläge (MCP) oder im Browser – hunderte Handgriffe, andere Nummern, und das Gebuchte bliebe.
