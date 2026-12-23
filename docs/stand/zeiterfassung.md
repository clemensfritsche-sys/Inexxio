# Zeiterfassung

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## Zeiterfassung

Verbindlich: **`docs/zeiterfassung-spezifikation.md`**. Kurz:
- **Vier Dienste, eine Richtung**: `time_book` (das Buch einer Person, Vertrag am Tag, Absenzen, das Ende
  der Anstellung) → `time_ledger` (das Konto) → `time_entries` (die Schreibstelle) · `employment` (Verträge).
  Die Zeit liest vom Lohn nur `pay_slips` (welche Monate in einer Zahlungsdatei stehen); eine Vorschau
  rechnet auf einer Kopie des Buchs (`time_book.trial`), nie auf dem geteilten.
- **Ein Abschnitt im Personendatensatz** («Zeit», zwischen Verlauf und den Stammdaten, EIN Abschnitt,
  `components/erp/time/`), sichtbar nur im eigenen Datensatz und für den Admin
  (`time_book.may_see`). Der Admin kann dasselbe wie die Person, dazu Verträge und Buchungen.
- **Gespeichert wird nur Eingegebenes**: `time_contracts` (Vertrag ab Stichtag – Wochenstunden,
  Arbeitstage, Ferienwochen, Lohn – **keine Gesellschaft**: angestellt ist die Person bei ihrer Firma,
  `time_book.company_id`; das Ende ist der Austrittstag A aus der Kündigung,
  `Book.ends`), `time_entries` (Stempel, Absenz,
  Buchung, Rücknahme – eine Änderung **ersetzt** per `replaces_id`), `holidays`,
  `company_settings.time_rules`. Verträge und Einträge sind **append-only per DB-Trigger**.
  Stundenkonto, Ferien, Hinweise und Aufgaben sind Ableitungen (`time_ledger.ledger`). Ein Tag ohne Vertrag behält
  seine Stempel, zählt aber nie aufs Konto (Hinweis «Ohne Vertrag – zählt nicht»). **Ferien sind ein
  Jahresanspruch**: am 1. Januar (bzw. Eintritt) steht der ganze Anspruch da, anteilig bei Ein- oder
  Austritt im Jahr, je Vertragsabschnitt; frei = Übertrag aus dem Vorjahr (verfällt nicht) + Anspruch ±
  Buchungen − bezogen − geplant (`time_ledger.vacation_year`), gezeigt in Tagen, die Stunden im Hover.
- **Eine Schreibstelle** `time_entries.record` (Person gesperrt mit `core/locks.person` – dieselbe Sperre für
  Personalangaben und Zeilen von Hand, `entry_problem` ↔
  `assert_entry`, ein neuer Eintrag – eine Pause zwei); der Wisch `time_entries.swipe` (Serverzeit,
  Idempotenz-Schlüssel; eine Richtung, die schon gilt, schreibt nichts und sagt es); die Vorschau `time_entries.preview` prüft mit derselben
  Regel, ohne zu schreiben. Alles in **ganzen Minuten**, je Tag gerundet (`tk.whole`: Soll, Arbeit,
  Gutschrift; der Ferienanspruch erst in der Summe des Jahres), Tage in Europe/Zurich.
- **«Pause eintragen» ist EINE Handlung** (`kind = pause`, `time` – `until_time`, `time_entries._pause`): von–bis
  wird «Gehen» @ von und «Kommen» @ bis, zusammen geprüft (`stamp_problem` mit `also`), ganz oder gar nicht,
  in einer Anfrage; sie liegt in einem Block «Kommen»–«Gehen», sonst ein Satz am Feld. Eine Pause ist keine
  Eintragsart (`tk.PAUSE`). **Die Mindestpause wird abgezogen** (ArG Art. 15, Pausen sind nicht bezahlt):
  ist an einem vollständigen Tag weniger gestempelt, zieht `tk.pause_deduction` die Differenz von der Arbeit
  ab – nie unter die Schwelle, die sie verlangt (5:40 → 5:30); abgeleitet im Konto (`Day.pause_deducted`,
  am Tag «Pause abgezogen»), nie gespeichert; eine fehlende Pause ist weder Hinweis noch Aufgabe.
- Sieben Absenzarten mit je EINER Wirkung (Erfüllt · Ferien · Entfällt), Regeln Schweiz und
  die Reglement-Sätze (ⓘ) in `domain/timekeeping`; geschickt mit der Ansicht (`vocab`).
- **Abgeschlossen – für alle, auch den Admin**: **Stempel und Buchungen** nach 7 Tagen
  (`domain/timekeeping.closed`); **Absenzen, Verträge und Feiertage** erst, wenn die Abrechnung, die
  den Tag rechnet, sich nicht mehr ändert – in einer Zahlungsdatei oder ein späterer Monat
  freigegeben (`pay_slips.settled` → `timekeeping.paid_until`; Zeit von M rechnet M+1, den Lohn aus
  dem Vertrag M; Feiertage: irgendeine Abrechnung der Gesellschaft; `time_entries.absence_closed`,
  `employment.closed`). Ein Nachtrag macht eine freigegebene Abrechnung «veraltet» (Datei 409
  `stale`, neu freigeben). Ein Vertrag ändert sich danach nur durch einen neuen; die Vergangenheit
  korrigiert eine Buchung. Im Kalender **blass**, wenn beides zu ist (`DayOut.locked` ·
  `stamps_locked` · `absences_locked`). Ein Nachweis lässt sich jederzeit nachreichen. Nur online.
  Geprüft werden die Tage, die sich ändern: eine Absenz über die Grenze bekommt **«Ende ändern»**
  (Ersatz-Eintrag mit gleichem Beginn, `time_entries.end_from`), ihr abgeschlossener Teil bleibt; ein
  Feiertag im abgeschlossenen Zeitraum wird abgewiesen, nie still übergangen.
- Was eine Person zu tun hat (Zeiterfassung, eigene Pflichtangaben), ist eine Aufgabe nur für sie
  – siehe «Aufgaben». **Aufgabe ist, was sie noch richtigstellen kann** (`time_ledger.tasks`): ein
  Tag der letzten 7 Tage mit fehlendem «Gehen» oder ganz ohne Eintrag (Arbeitstag
  ohne Stempel und Absenz), dazu ein fälliger Nachweis; ab dem 5. Tag sieht ihn auch der Admin
  (`tk.ESCALATE_DAYS`), danach ist der Tag abgeschlossen. Gesetzliche Grenzen bleiben Hinweise.
  Eine Uhrzeit geht mit oder ohne Doppelpunkt («1340», `tk.clock_minute`); beim Tippen kommt er
  von selbst (`lib/clock.typeClock`).
- **Nachweis einer Absenz** ist nur ein Dokument (Feld `time.proof` an der Person, Teil
  `time:<Wurzel der Ersatzkette>`, `fields._proof`; «Nachreichen» öffnet den Entwurf) – kein
  Eintrag daneben; «Nachweis da» ist abgeleitet (`time_book.has_proof`), «Ende ändern» behält ihn.
