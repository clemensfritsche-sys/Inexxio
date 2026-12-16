# Lohn · Durchlauf 1 «Anstellung und Angaben» (14.12.2026)

Bauplan `docs/konzept/lohn-bauplan.md` (freigegeben 14.12.2026). Soll vorher notiert:
`backend/tests/payroll_cases/d1_soll.md` (Fachexperte) · `d1_vertrag.md` (Rechtsprüfer).

## Gebaut
- Migration 207: `time_contracts` mit Lohnfeldern + `replaces_id`; `staff_facts`, `pay_rates`
  (append-only aus EINER Liste `log.APPEND_ONLY`, geheime Spalten `log.SECRET_BY_TABLE`).
  Migration 208: `staff_facts.correction`.
- `domain/iban` (ersetzt `voucher_input.iban_of`), `domain/staff_facts` (Katalog, Prüfregeln,
  generiert nach `vocab.ts`), `domain/payroll` (`Rates`, abgeleitete Werte der Anstellung).
- Routen: Personalangaben ERP + Konto, Bestätigen, Lohn-Sätze, Vertrag mit Lohnfeldern, Verfassen
  mit `contract`. Aufgaben: fehlende Angaben, Bestätigen, Arbeitsvertrag unterschreiben.
- Oberfläche: Abschnitt «Lohn» am Personendatensatz, im Konto (4 Sprachen), «Lohn-Sätze» an der
  eigenen Gesellschaft.

## Entscheide in der Runde
- **Wohnkanton aus der Anschrift** (`region`, Google Places), keine PLZ-Tabelle: die PLZ ist für
  24 Thurgauer Paare mehrdeutig (Aadorf TG/ZH, Bischofszell TG/SG …); nur bei QST gebraucht.
- **Vertrag gilt erst mit Papier von Hand als unterschrieben** (Rechtsprüfer B1: Schriftform für
  Überstundenzuschlag-Ausschluss, Probezeit > 1 Mt., abweichende Kündigung, Pauschalspesen).
- Berichtigen eines Vertrags, solange sein **Stichtag** nicht abgeschlossen ist (nicht: Tag der
  Erfassung – sonst wäre ein Vertrag ab 1.1. nach 7 Tagen unberichtigbar).
- «Ändern ab» ↔ «Berichtigen» (gab es nie) ↔ «Beenden ab» – drei Wege, ein Feld `correction` + `null`.

## Prüfung (unabhängig) – Befunde, alle behoben
1. kritisch: der unterschriebene Scan war für jedes Personal sichtbar (kein Schloss am `staff.*`).
2. Knopf «Berichtigen» und Server prüften verschieden.
3. ausgeführte Vorschläge auf Lohnrouten kamen ins «Wissen»; Vorschläge aus Mails konnten sie
   vorbereiten → Marke `policy.PRIVATE_ROUTE`.
4. Lohnspalten am Vertrag teils im Klartext im Log. 5. fremdes Dokument liess sich privat machen.
6. Berichtigung prüfte die spätere Vertragsfolge nicht. 7. Berichtigung nach hinten unmöglich.

## Offen (für später)
Hover-Beschreibungen nur deutsch; Kantonsnamen unübersetzt; Wörter der Vertrags-Auswahlfelder
noch von Hand im Frontend; `pay:`-Dokumente ohne Pflichtfeld-Handler (kommt mit D2).
