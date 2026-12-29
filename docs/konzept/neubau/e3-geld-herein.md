# E3 «Geld kommt herein» – Soll (Neubau, Zielbild Fassung 9)

> Status: Soll vor dem Bau, 19.12.2026. Entscheide des Expertenteams (Treuhand, MWST, Bank, UX, Architektur)
> nach der Freigabe des Inhabers vom 19.12.2026 («Empfehlungen grundsätzlich frei, camt in E3»).
> Regeln: R59, R64–R67, MWSTG 24/41, MWST-Soll `backend/tests/money_cases/mwst_soll.md` (Saldo, Ausgleich, Skonto).

## Ziel

Jede Zahlung zu einem Beleg ist ein **Geldereignis** (Journalnummer, Periode, Beträge je Steuercode).
Der Beleg weiss, was offen ist. Bezahlt wird per Überweisung (QR-Referenz), bar, Karte am Terminal oder online
mit Karte über `/dokument` (Stripe). **Zahlungen aus der Bank kommen als Datei** (camt.054/camt.053) und werden
über die QR-Referenz selbst zugeordnet – von Hand erfasst wird nur, was keine Referenz trägt.

## Geldereignisse (bestehende Arten aus E2, `money_events.kind`)

| Art | Wann | Beträge (`money_lines` je Steuercode) | Pflicht |
|---|---|---|---|
| `payment` | Geld kam herein | anteilig nach dem Beleg verteilt (siehe «Verteilen») | Datum (Valuta), Betrag > 0, Weg, Zahler (vorbelegt: Partei) |
| `writeoff` | «Rest ausbuchen» | der offene Rest, **je Satz** (M14, MWSTG 41) | Grund |
| `overpayment` | «Überzahlung behalten» | das Zuviel, je Satz (Entgelt, MWSTG 24) | – |
| `offset` | «Gegenbuchen» einer falsch erfassten Zahlung, Ausbuchung oder Überzahlung | die Zeilen des Originals mit umgekehrtem Vorzeichen | Grund; genau einmal je Original |

Neue Spalten an `money_events` (eine Migration): `method` (`bank` · `cash` · `card` · `online`), `reference`
(Bank-Referenz der Gutschrift bzw. Stripe-Kennung; **eindeutig je Gesellschaft**, wo gesetzt), `reverses_id`
(→ `money_events.id`, **eindeutig**), `reason` (Text ≤ 200). `payer_object_id` gibt es schon (R67).

- **`online` nur über den Zahlungsdienst** (Webhook oder Rückkehr) – die Route «Zahlung erfassen» weist `online` ab («Was niemand verifiziert,
  steht nicht als von Hand»). Eine Online-Zahlung wird nicht von Hand gegengebucht (Erstatten kommt mit E5).
- Jede Art geht durch dieselbe Stelle wie die Rechnung: Journalnummer unter Sperre (`journal.next_number`),
  Periode nach Datum, gesperrte Periode → nächste offene (R66), Tor T13.
- Alles append-only; nichts wird geändert oder gelöscht – falsch ist eine Gegenbuchung.

## Saldo (abgeleitet, nie gespeichert)

`offen = Σ Rechnungen − Σ Gutschriften (E5) + Σ behalten − Σ Zahlungen − Σ Ausbuchungen`, eine Gegenbuchung hebt
ihr Original auf. **Toleranz 0.05** (Rundung): |offen| ≤ 0.05 gilt als beglichen, ohne Buchung.
Zustand des Belegs: `offen` (nichts bezahlt) · `teilweise` · `beglichen` · `überzahlt` (offen < −0.05) ·
dazu `fällig seit <Datum>`, wenn «Zahlbar bis» vorbei und offen > 0.05.
EINE Funktion in der Fachschicht (`domain/money.balance`) rechnet Saldo und Zustand aus den Ereignissen.

## Verteilen auf die Steuercodes

Eine Zahlung, Ausbuchung oder Überzahlung wird **anteilig nach den Brutto-Beträgen je Steuercode** des Belegs
verteilt (aus den gestellten Rechnungen; vor jeder Rechnung aus den Positionen). Rundung je Satz auf 0.01,
die Differenz geht an den grössten Satz, Σ stimmt genau. Steuer je Satz aus dem Brutto heraus gerechnet
(`brutto × Satz / (100 + Satz)`, gerundet). Fall `skonto_je_satz` des MWST-Solls wird damit grün.

## Zahlung vor jeder Rechnung = Quittung (R65)

Gibt es am Beleg noch keine Rechnung, ist eine Zahlung eine **Vorauszahlung**: ihr Steuerpunkt ist ihr Datum,
sie bekommt ein **Papier «Quittung»** (Dokument, Objektnummer = Quittungsnummer, A4 aus derselben Vorlage,
Beträge je Satz, Steuer ausgewiesen), Ereignis ↔ Papier 1:1. Verteilt wird nach den Positionen; **ohne
Positionen keine Vorauszahlung** («Zuerst Positionen erfassen – die Steuer richtet sich nach ihnen»).
Eine spätere Rechnung zeigt unter dem Total «Bereits erhalten» (Quittung Nr., Datum, je Satz) und
«Noch zu bezahlen»; der QR-Zahlteil trägt den Rest (≤ 0 → kein Zahlteil). Die Rechnung bleibt die ganze
Leistung (ihre Geldzeilen wie in E2); die MWST-Abrechnung (später) rechnet Vorauszahlungen am Steuerpunkt
der Quittung ab und zieht sie an der Rechnung ab. **Punkt für den Treuhänder** (Backlog).

## Bankdatei (camt.054 / camt.053)

- An der eigenen Gesellschaft, Abschnitt «Geld» (heute «Bücher»): **«Bankdatei einlesen»** (XML, ≤ 5 MB,
  kein DOCTYPE). Gelesen werden nur **Gutschriften** (CRDT) mit Betrag, Buchungs-/Valutadatum, Referenz der
  Bank (`AcctSvcrRef`, sonst `NtryRef` + Index) und der strukturierten Referenz (`RF…` oder QRR).
- **Vorschau** (schreibt nichts): je Zeile *zugeordnet* (Rechnung Nr., Partei, offen), *schon erfasst*
  (Referenz kennt das ERP), *ohne Zuordnung* (Referenz fehlt oder unbekannt, Fremdwährung).
- **«Übernehmen»** bucht alle zugeordneten in einer Anfrage als `payment` / `bank` mit der Bank-Referenz.
  Dieselbe Datei zweimal = nichts doppelt (eindeutige Referenz). Die Datei selbst wird ein Dokument
  (Art «Bankauszug») an der Gesellschaft – der Beleg der Buchung.
- *Ohne Zuordnung*: «Zahlung erfassen» am richtigen Auftrag, Betrag, Datum und Referenz vorbelegt.
- Zuordnung über die Referenz: `RF..` → Rumpf = Nummer des Rechnungspapiers (Objektnummer) → die Rechnung →
  ihr Beleg. QR-Referenz (QRR) erzeugen wir nicht; eine QRR wird ebenso über die Rechnungsnummer gesucht
  (die letzten Stellen vor der Prüfziffer), sonst *ohne Zuordnung*.

## Online mit Karte (Stripe)

- Auf `/dokument` einer Rechnung (offen > 0.05, Zahlungsdienst bereit): Knopf **«Mit Karte bezahlen»** →
  das Zahlfeld von Stripe auf unserer Seite (Embedded Checkout, Entscheid Inhaber 20.12.2026, «Variante B»;
  bis dahin die gehostete Bezahlseite) über den offenen Betrag, Metadaten: Gesellschaft, Beleg, Rechnung.
- Gebucht wird durch den Webhook (`checkout.session.completed`, bezahlt) **oder bei der Rückkehr** (seit 29.12.2026: der Server
  liest die Sitzung bei Stripe), beide über dieselbe Funktion (`stripe_pay._book`): `payment` / `online`,
  Referenz = Kennung der Zahlung bei Stripe → wer als Zweiter kommt, bucht nichts doppelt.
- Fehlt einer der drei Schlüssel (geheim, öffentlich, Webhook): kein Knopf, der Webhook antwortet 404.

## Was man sieht

- **Auftrag, Abschnitt «Geld»**: Saldo und Zustand oben (Etikett mit Wort), die Ereignisse als Liste
  (Rechnung, Quittung, Zahlung, Ausbuchung, Überzahlung, Gegenbuchung – Datum, Betrag, Weg, Zahler, Papier),
  Handlungen: **«Zahlung erfassen»** (Betrag = offen vorbelegt, Datum heute, Weg als Knöpfe, Zahler,
  Referenz), **«Rest ausbuchen»** (nur bei teilweise; Grund mit Vorschlägen Skonto · Rundung · Kulanz ·
  Uneinbringlich, frei änderbar), **«Überzahlung behalten»** (nur bei überzahlt), **«Gegenbuchen»** je Zeile.
  Keine Auswahllisten (R82), Knöpfe statt `<select>`.
- **Eigene Gesellschaft, Abschnitt «Geld»**: Perioden (wie heute) · **Offene Posten** (je Beleg mit
  Rechnung: Rechnung Nr., Partei, Datum, fällig, offen; die ältesten fälligen zuerst, in Seiten) ·
  Bankdatei einlesen.
- **Aufgabe** (`tasks`-Quelle): eine Rechnung über «Zahlbar bis» hinaus und offen > 0.05 → am Auftrag,
  Kompetenz Büro, Datum = fällig. (Mahnen kommt mit E5; bis dahin ist die Aufgabe «nachfassen».)

## Rechte

Zahlung erfassen, ausbuchen, behalten, gegenbuchen, Bankdatei: jedes Personal mit «Büro» oder der Admin
(Regel `money.payment` in `domain/policy.RULES`, wie `version.release` mit Fähigkeit). Bar und Ausbuchung
über CHF 500 zu zweit (R69) kommt mit E9 – in E3 steht es im Backlog.

## Wächter und Invarianten

- I19 Saldo: Σ der Geldzeilen eines Belegs = Saldo aus `domain/money.balance` (Gegenprobe: eine Zeile anders).
- Eine Referenz gehört zu genau einer Zahlung (eindeutiger Index; Gegenprobe ohne Index → rot).
- Eine Gegenbuchung je Original (eindeutig); eine Gegenbuchung wird nicht gegengebucht.
- `online` nie von Hand (Route weist ab; Test).
- Verteilen: Σ je Satz = Betrag, auf den Rappen (Eigenschaftstest über viele Beträge).
- MWST-Soll: `ausbuchung`, `ueberzahlung`, `innerhalb_toleranz`, `skonto_saldo`, `skonto_je_satz` grün.

## Nicht in E3

Erstatten (Stripe-Refund) und Gutschrift (E5) · Mahnung (E5) · Fremdwährung (E5) · Anzahlungsrechnung,
Teil- und Schlussrechnung (E4) · zu zweit ab CHF 500 (E9) · Kassenbuch (Buchhaltung).
