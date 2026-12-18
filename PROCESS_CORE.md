# PROCESS_CORE — die Prozesslogik

> **Im Neubau.** Verbindlich ist ab jetzt das Zielbild
> **`docs/konzept/neubau/zielbild-fassung-9.md`** (eingefroren 18.12.2026, Änderungen nur über einen
> Entscheid des Inhabers). Gebaut wird in Etappen nach **`docs/konzept/neubau/bauplan.md`**.
> Diese Datei sagt nur, was davon heute gebaut ist.
>
> Der alte Kern (Artikel, Auftrag, Instanz und Einzelinstanz, fünf Module, Abweichungsauftrag,
> Wiederholung, Beleg) ist mit Etappe E1 entfernt. Seine Prozesslogik steht wörtlich in
> `docs/history/2026-12-neubau-e1-process-core.md`; was darin entschieden war, in `docs/attic.md`.

## Was vom Zielbild gebaut ist

| Etappe | Stand |
|---|---|
| E0 · Vorarbeiten | gebaut – nur Gerüst, keine fachliche Änderung: Start robust (`to_regclass`), Registries für Aufgaben, Pflichtfelder und Anforderungen, Wörterbuch `domain/words` mit Wächter (R83), Fähigkeiten als Wortschatz, MWST-Soll `backend/tests/money_cases/` |
| E1 · Alter Kern weg | gebaut – Code des alten Kerns entfernt, die Tabellen stehen noch (Drop in E2) |
| E2 – E15 | offen |

Es gibt heute **keinen Prozess, keinen Artikel, kein Stück, keinen Auftrag und keinen Beleg**. Die
Regeln und Tore mit ihrem Stand: `SYSTEM_LOGIC.md`.

## Lesen vor Arbeit am Kern

1. `docs/konzept/neubau/zielbild-fassung-9.md` – Glossar, Datenmodell, Regeln R1–R84, Tore T1–T13.
2. `docs/konzept/neubau/bauplan.md` – Etappen, Abnahme, Definition of Done (§8).
3. `docs/konzept/neubau/bestandsaufnahme-code.md` – was im Code war, Weg der Datenbank, Befunde.
