# Sortiment – Expertenrunde (16.12.2026)

**Anlass.** Die Akte «Sortiment» war nach 27 Fassungen gross geworden (64 Entscheide, fünf Änderungen am
Prozesskern, Auftragskette Bau → Verkauf → Lieferung, eigene Kasse). Der Inhaber fürchtete, dass sich das
Konzept in Komplexität verliert, und bat um eine Runde von Experten mit verschiedenen Standpunkten, die
gegeneinander diskutieren und mit einem neuen Konzept kommen – mit mindestens einer Stimme, die auf
Einfachheit, Passung ins Bestehende und Korrektheit achtet.

**Ablauf.**
1. **Runde 1 – sechs Positionspapiere** (je gegen den Code geprüft, `datei:zeile`):
   Hüter des Kerns · Red Team (Robustheit, Geld, Recht) · Kunde & Verkauf · Inhaber & Betrieb ·
   Order-to-Cash-Profi · Produktdaten & Auffindbarkeit.
2. **Runde 2 – Streitgespräch in drei Gruppen:** A «Direkt kaufen ab Lager» (Kern, Red Team, O2C) ·
   B «Anfrage zuerst» (Kunde, Inhaber) · C Datenfragen (Produktdaten, Kern).
3. **Synthese** zu `docs/konzept/sortiment.md` Fassung 2.
4. **Unabhängige Prüfung** gegen den Code durch einen Prüfer, der die Papiere nicht kannte (D).

Alle Papiere wörtlich: `docs/history/2026-12-16-sortiment-expertenrunde/`.

## Was die Runde entschied (als Vorschlag an den Inhaber)

- **Messung schlägt Annahme:** 25 Tage Produktion – 344 Besuche, ~4 echte Anfragen, 0 Anrufe, Seite
  Verschleissteile 9 Besuche. Engpass ist Gefunden-werden und «passt das Teil?», nicht Bezahlen.
- **Stufe 1 = «Zeigen und anfragen»**: Verkauf am Artikel (eigene Zeile, Preis, Satz, Foto) · Katalog
  (eine öffentliche Leseroute, Website-Build + Preis live) · Liste im Browser → bestehendes Formular ·
  «Auftrag aus Anfrage» und «Nochmal» aus einer Rumpf-Funktion · 0 Änderungen am Prozesskern.
- **Stufe 2 = «Direkt kaufen»** nur mit gemessenem Auslöser; Auftrag zuerst, dann Geld, nie umgekehrt.
- **Stufe 3 = Geräteseite** erst mit echten Stücklisten.
- **Fallen gelassen** aus der alten Akte: Kasse vor dem Beleg (`order.checkout`), Weitergabe-Kette,
  «erwartet», Lieferauftrag, Lieferschein-Automat, Seriennummer nur auf dem Lieferschein (E63),
  Märkte, Abo/Miete mit gemerkter Karte, Gastkauf mit Sonderregeln.

## Streitpunkte und wie sie ausgingen

| Streit | Seiten | Ausgang |
|---|---|---|
| Kasse jetzt oder später | A (Kauf ab Lager) ↔ B (Anfrage) | B: Stufe 1 ohne Kasse; A setzt den Auslöser für Stufe 2 durch |
| Geld zuerst (Autorisieren, dann Auftrag) oder Auftrag zuerst | O2C ↔ Kern, Red Team | Auftrag zuerst: keine Zahlung ohne Beleg |
| KI liest die Anfrage oder fester Entwurf | B ↔ A | fest gerechnet aus der Liste, keine KI rät Artikel oder Menge |
| Preis: am Artikel · append-only je Stichtag · eigene Tabelle | B ↔ Kern ↔ Daten | eigene änderbare Zeile; die Geschichte schreibt das Log, der Beleg friert ein |
| Geräteseite jetzt | Kunde ↔ Inhaber | später – die installierte Basis hat keine Stückliste |
| Etikett mit Adresse jetzt | Daten, Kunde ↔ Prüfer | offen beim Inhaber |
| Seriennummer nur Lieferschein (E63) | alte Akte ↔ alle | bleibt auf jedem Papier |

## Befunde nebenbei (in `docs/backlog.md` übernommen)

1. Website-Anfragen liest die KI nie (`follow` verlangt eine Gmail-Kennung).
2. Eine Zahlung ohne Beleg bleibt still (`stripe_pay` gibt `unknown` ohne Meldung); Rückbuchungen kennt der
   Webhook nicht.
3. «Annehmen und gleich bezahlen» ist kein Klick: online bezahlen geht erst nach der Rechnung.

## Was der Prüfer korrigierte

«Nochmal» ist keine reine Oberfläche – die Kopie eines Auftrags gibt es schon (`loop._draft`), also eine
gemeinsame Rumpf-Funktion; Etikett aus Stufe 1 genommen; «ab Lager» als eine Ableitung (ja/nein);
die Liste muss durch den Spam-Halt reisen; Artikelpreis nur für Einnahmen in CHF; Grenzen bei MWST,
Ausland und Sprache offen benannt.
