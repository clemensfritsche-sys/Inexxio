# Aufräumen – Doppelspurigkeiten, eine Form, Doku (06.12.2026)

Auftrag des Inhabers: «Doppelspurigkeiten finden, vereinfachen, konsolidieren – grabe tief.»
Danach: «alles umsetzen, wie empfohlen», mit vier Entscheiden.

## Entscheide des Inhabers
- **16** «Freigeben» bleibt das Wort (Artikel, Auftrag, Dokument).
- **17** Die Wahl «Per Mail senden · Nur ablegen» bleibt am Modul (Vorbelegung); das Freigeben
  eines Papiers bleibt, wie es ist. → nichts geändert.
- **21** `vouchers.stage` als Ableitung statt Spalte → später.
- **22** Zuteilung der Aufgaben: erst ein Vorschlag (Ist ↔ Plan), nichts gebaut.
- **23** `safety_stock` · `min_order_qty` bleiben, als reine Info (nichts rechnet damit).

## Was geändert ist
**Oberfläche**
- Ein Feld für alles (`form/field.tsx`: `Field`, `SelectField`, `DayField`, `FieldFrame`);
  `KtField`/`KtSelect`/`KtDate`, `RequiredMark`, `Palette`, `numericOnly` weg. Pflicht = «· fehlt»,
  nur solange leer, kein `*`. Die Schalter `look`/`cards` an Firma, Adressbuch, Adressfeld weg.
  Wächter `scripts/field.test.mjs`.
- Alle vier Listen des Feeds seitenweise (100), Suchparameter überall `search`.
- `MoreButton`, `ErrorText`, `Quiet`, `.ix-micro` (Token `--micro`) statt Nachbauten.
- Abweichung: die Oberfläche warnt nur, wenn im Modul schon begonnen wurde (Hover).

**Dienst**
- `units_may_leave` und `release._assert_may_leave` weg (kein Modultyp setzte ihn).
- KI-Deckel ab 80 % ist eine gewöhnliche Aufgabe des Admins (`tasks._ai_cap`), kein «Hinweis».
- «Kein Spam» gilt für den Absender wie «Spam».
- Intern an niemanden mit Text ist eine Notiz – der Server entscheidet.
- Eine Liste versteckter Ereignisse (`domain/log.EVENTS_HIDDEN`; das Gespenst `voucher.viewed` weg).
- `PAPER_VERBS` aus `Verb.paper`; `proof_missing` an einer Stelle; `clock.local_day`,
  `people.by_object_id`, `currency.shown`, `number.grouped`, `schemas/common.NamedRef`.
- `/auth/me/mcp` weg – das Konto nimmt dieselbe Route wie das ERP (`/erp/records/{nr}/mcp`).

**Doku**: veraltete Sätze in CLAUDE.md, SYSTEM_LOGIC (R7, §13, T8, Termin), PROCESS_CORE §12.7,
dokumente.md, design-system README, backlog korrigiert.

## Bewusst nicht zusammengelegt
- `SignerOut`, `StepDocument`, `IssuerOut` – ihre Felder unterscheiden sich.
- `domain/loop._day` – rechnet im Takt der Wiederholung, nicht «heute».
- Varianten von `Segmented` (IconBar, Kompetenzen) – andere Bedienung.
