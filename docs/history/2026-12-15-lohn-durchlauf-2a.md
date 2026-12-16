# Lohn – Durchlauf 2a «Lohnlauf Kern» (15.12.2026)

**Ziel:** Lohnlauf eines Monats: Vorschau, Freigabe, Lohnabrechnung, Zahlungsdatei, Quellensteuer SG, AHV-Akonto, Aufgaben.

**Ablauf:** Soll (`backend/tests/payroll_cases/d2a_soll.md`, 17 Fälle) und Schnittstellen (`d2a_schnittstellen.md`) zuerst → Backend → unabhängige Prüfung → Korrekturen → Oberfläche → zweite Runde → Staging.

**Entscheide**
- Kein GAV; Quellensteuer nach Wohnkanton (Art. 107 DBG), erster Fall SG; Angaben je Kanton in `Rates.qst`, Bezugsprovision aus der Tarifdatei (unter CHF 10 keine).
- Keine Lauf-Tabelle: Vorschau = GET, Freigabe schreibt `wage_slips` + Papier mit Schloss der Person; Ereignisse `pay.*`.
- Zahlungsdatei pain.001.001.09 (SALA, CND); jede Abrechnung steht in genau einer Datei – nie zwei Mal, kein Ablösen (keine Doppelzahlung). Gegen die SIX-XSD lokal validiert; die XSD liegt nicht im Repo (Lizenz offen).
- QST-pflichtig im Monat, wer an irgendeinem Tag pflichtig ist; Wohnkanton und Gemeinde werden bei der Freigabe eingefroren; Umzug im Monat = Halt.

**Prüfung (Review 15.12.):** Rechnung F3, F6, F7, F10 auf den Rappen bestätigt. Befunde und Behebung:
- K1 abgelöste Zahlungsdatei/QST-Abrechnung für jedes Personal sichtbar → beide mit Schloss (`viewers=[]`), Wächter inkl. Gegenprobe.
- Familienzulage bei Änderung im Monat, Datei aus veralteter Abrechnung, Doppelzahlung, QST im Monat der C-Bewilligung, fehlende Aufgabe «QST-Anmeldung», Wohnkanton zum Stichtag.
- Rentner-Freibetrag verrechnete Einkommen vor dem Referenzalter (AHVV 6quater) – das Soll war falsch und ist berichtigt.

**Gemessen:** Backend 1281 Tests grün; Frontend type-check, lint, 201 Tests, Build grün; CI grün.

**Offen (2b–3):** Austritt/Korrekturlauf, QST anderer Kantone, ELM, Lohnausweis; Pers.-Nr. von SG in der QST-Abrechnung; Bank: SALA/CND unterstützt?
