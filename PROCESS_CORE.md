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
| E1 · Alter Kern weg | gebaut – Code des alten Kerns entfernt |
| E2 · Rechnung stellen | gebaut – Tabellen des alten Kerns entfernt (Migration 216); **Vorlage** mit Fassungen (Start «ohne Stück», Schluss «Rechnung am Schluss» oder keine, Schritte noch nicht), **Auftrag** (Anlegen = Freigeben, Fassung fest), **Beleg** mit Positionen am Auftrag, **Rechnung** (Nummer = Objektnummer des Papiers, Geldereignis mit lückenloser Journalnummer, QR, per Mail aus der Eingabe), **Perioden** («abgeschlossen bis»), Tore T1, T7 (Teil), T13 |
| E3 – E15 | offen |

Es gibt heute **keinen Artikel, kein Stück und keine Schritte**. Die Regeln und Tore mit ihrem
Stand: `SYSTEM_LOGIC.md`.

## Was E2 gebaut hat – wo es steht

| Teil | Code |
|---|---|
| Vorlage und Fassung | `models/process.py` (Template, Version), `domain/template.py` (Inhalt: `clean`, `gaps`, T1 `release_problem` ↔ `assert_release`), `services/templates.py`, `services/versions.py` (`release` unter `locks.VERSION`, Recht `version.release` = Fähigkeit «Konstruieren» oder Admin), `routers/templates.py` |
| Auftrag | `models/process.Order` (Fassung fest per Trigger `trg_orders_version_fixed`, R24), `services/orders.py`, `routers/orders.py` |
| Nummer mit Fassung | `services/objects.version_nr` – «Nr-n», EIN Format (R4), wo eine Fassung von aussen genannt wird (Auftrag, Auswahl im neuen Auftrag, Papier); an der Vorlage selbst nur «Fassung n» (`VersionOut.n`, Inhaber 19.12.2026) |
| Tore | `domain/gates.py` (`gate` · `check` · `require` · `off`; Code `gate_<Tor>`); T1 in `domain/template`, T7 und T13 in `domain/money` |
| Geld (rein) | `domain/money.py`: Steuercodes mit Gültigkeit je Jahr (R63), Rundung je Satz auf der Summe (`tax_on`, auch für `domain/voucher`), Preis-0-Gründe (R68), T7, T13 |
| Beleg und Positionen | `models/money.py` (Voucher, VoucherLine), `services/money.py` (die einzige Schreibstelle für Positionen), `routers/money.py` |
| Rechnung | `services/invoices.py`: Vorschau ohne Nummer; Leistungsdatum = Rechnungsdatum, ausser am Auftrag («Rechnung stellen», die EINE Stelle) anders gewählt – die Mail zeigt es nur als Text; auf dem Papier die Frist nur als «Zahlbar bis»; Freigeben in einer Transaktion – Objektnummer ziehen → Papier → `documents.file(object_id=…)` → `money_events` + `money_lines` (die einzige Schreibstelle, R59); Papier nie ablösbar, nie löschbar (`documents.FROZEN`, R60); Mail «Freigeben und senden» über `MessageIn.invoice` (`sending.INVOICE`), die Vorschau der Mail zieht keine Nummer (`sending.PREVIEW`) |
| Journal und Perioden | `services/journal.py` (max+1 unter `locks.JOURNAL`, lückenlos je Gesellschaft, R5), `services/periods.py` (nur vorwärts, höchstens bis Ende des laufenden Monats, Buchungsperiode = Monat des Belegdatums oder der nächste offene, R66) |
| Invarianten | `tests/invariants.py`: I16 (Lohn), I17 Journal lückenlos, I18 Rechnungspapier ↔ Geldereignis 1:1 |

**Grenzen in E2:** nur Hauswährung CHF; Ware ins Ausland gesperrt («kommt mit E5»); eine Rechnung je
Auftrag und Partei (Einzelrechnung); kein Storno und keine Gutschrift (E5); keine Schritte (E3), keine
Stücke (E4).

## Lesen vor Arbeit am Kern

1. `docs/konzept/neubau/zielbild-fassung-9.md` – Glossar, Datenmodell, Regeln R1–R84, Tore T1–T13.
2. `docs/konzept/neubau/bauplan.md` – Etappen, Abnahme, Definition of Done (§8).
3. `docs/konzept/neubau/bestandsaufnahme-code.md` – was im Code war, Weg der Datenbank, Befunde.
