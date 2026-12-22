# Buchhaltung 1a – MWST rechnen (22.12.2026)

Auslöser: Entscheid U46 (das ERP führt, MWST vierteljährlich). Soll: `docs/konzept/buchhaltung-start.md` §5, Etappe 1a.

**Gebaut**
- `domain/vat_return` (rein), `services/vat_returns`, `routers/vat`, Abschnitt «MWST» an der Gesellschaft (nur Admin).
- Migration 250: `vat_entries` (410, 415, 420 von Hand, append-only) und `pay_lines.vat` (MWST einer Spesenquittung, von der KI abgelesen).
- Privatanteil Geschäftsauto: die Lohnart stand im Katalog, liess sich aber nirgends eingeben, und eine Gegenzeile fehlte – sie wäre
  ausbezahlt worden. Jetzt eine Personalangabe mit dem Kaufpreis; der Lohn rechnet 0.9 % (mindestens 150) hinein und nach dem Netto wieder ab.

**Entschieden beim Bauen**
- Das Auto ist eine Personalangabe, keine Zeile von Hand: einmal eingetragen, jeden Monat gerechnet, nie vergessen.
- Der Betrag und der Grund eines Eintrags von Hand stehen im Log als «[geheim]» wie der Lohn.

**Nicht geprüft:** Das amtliche Formular der ESTV liess sich nicht laden (404); Nummern und Wörter der Ziffern stammen aus einem
Fachartikel. Vor der ersten Einreichung vergleichen (`docs/backlog.md`). Die Ansicht sah nur erfundene Daten, noch kein echtes Quartal.

**Nächstes:** 1b – freigeben, einfrieren, Datei nach eCH-0217.
