# Einfachheit und Altlasten (23.12.2026)

**Auftrag des Inhabers:** Ist das ERP trotz seiner Breite einfach zu bedienen? Und: keine Altlasten im Code.

## Vorgehen
Fünf spielten das ERP durch (Büro, Halle, Buchhaltung, Technik, Gesamtbild), drei durchsuchten den Code, eine Kritik prüfte
den Entwurf. Der erste Vorschlag (drei Runden) war zu gross: er fragte zu wenig, **warum** etwas so ist. Auf Einwand des
Inhabers bewerteten zwei Gremien jeden Fund neu, mit den Entscheiden und mit Proben im Testsystem. Die meisten Funde fielen.

## Was die Neubewertung ergab
- **Fehler:** Stück nach der Zusage nicht zuordenbar (nur Oberfläche: `LinePieces` steckt im gesperrten Editor) ·
  Zielbild Fall 2 nennt die Einzelanfertigung «Muster», R27 verbietet deren Verkauf (Hinweistext fehlt) · die Liste an der
  Gesellschaft lädt nach dem Ablegen nicht nach (`lib/feed.ts`, Bereich `company`) · Fristen stehen als `since` statt als
  `due` (`vat_release`, `year_close`, `payroll_qst`, `payroll_year`) · Pflichtangaben am ersten Tag führen an die gesperrte
  Stelle · veralteter Satz der Bankdatei. Freigegeben und gebaut am 23.12.2026 (unten).
- **Dazugekommen beim Bauen:** dieselbe falsche Frist trugen auch die Lohn-Zahlungsdatei, die Schlussabrechnung und die
  Anmeldung zur Quellensteuer («Erst ab 22.01.» für eine Datei, die am 22.01. ausgeführt sein muss).
- **Absicht, bleibt:** Eigentum als Pflichtwahl (R15) · zweite Person (R22, T9) · Halt bei Adresse im Ausland nach der Zusage ·
  Schritt ohne Stück · Prüfpunkt ohne Soll (R31) · «1 Stk» fasst ein Stück · Aufgabe ohne Satz · Ziel nach dem Senden (U20).
- **Verworfen:** «Serie» und «Gut ist: Ja» vorbelegen · Sperre ohne Stück · Buchen an der Bankzeile (zweiter Weg, Doppelbuchung) ·
  Steuerwahl hinter «Mehr» · Betrag je Feed-Zeile · Kopieren von Vorlagen.
- **Januar:** Aufträge am Kunden (U50), Kundenname und Suche im Feed. Danach Betrieb und zählen.

## Gebaut
- Der eigene Datensatz steht zuoberst im Feed (`lib/feed.pinnedRows`); Stempeln unter «Jetzt» lehnte der Inhaber ab.
- `domain/voucher.py` ist weg (1'028 Zeilen, rund 100 lebten): Steuersätze in `domain/money`, Wörter der Papiere in
  `domain/papers`. Dazu rund 45 tote Namen, sechs Schriften, totes CSS und TypeScript.
- Migration 261: sechs Spalten und drei Indizes ohne Leser. `mailboxes.picture` wartet auf den zweiten Schritt.
- Monatsrechnung nur noch in `core/clock`; Abweisung am Feld in `lib/use-action`, Suchen in `lib/find`.
- Neu im Takt: `seals` rechnet jedes Siegel des Logs einmal im Monat nach (vorher prüfte es niemand).
- `uses.value_of` rundet kaufmännisch (vorher zur geraden Zahl, höchstens ein Rappen).
- CLAUDE.md von 158'000 auf 35'000 Zeichen; der Stand je Modul in `docs/stand/`, Wächter `test_doku`.

## Die sechs Korrekturen
1. Stücke zuordnen geht nach der Zusage bis zur Schlussrechnung; fehlt eines, stehen die Positionen von selbst offen.
2. «Serie: Wird verkauft – auch ein Einzelstück.» · «Muster: … wird nie verkauft.» Ein Muster im Auftrag mit einer bezahlten
   Ware sagt es vor der Offerte (`finish.sample_hint`). Zielbild Fall 2 nennt jetzt «Serie».
3. Ein abgelegtes Dokument lädt die Gesellschaft nach (`lib/feed.ts`).
4. Der Satz der Bankdatei zeigt auf «Bank»; «Nachträge kommen mit E10» heisst jetzt «ein Nachtrag ist ein neuer Auftrag».
5. Am eigenen Datensatz ohne Recht: «Ergänzen im Konto» statt «Nehmen».
6. Fristen: `task_order.deadline`, 14 Tage davor «heute nötig»; `since` ist der erste Tag, an dem es geht. Feiertage und
   Bundeswerte blieben: ihr Datum (1. Dezember) ist bewusst «ab dann dringend».

## Bewusst stehen gelassen
Rückfälle für alte Daten (erst zählen) · vier Rundungsstellen, aus denen der Jahresabschluss rechnet · `money_events.tax_point` ·
alte Mail-Bilder · grosse Dateien (`payments`, `money`, `Composer`), bis dort ohnehin gearbeitet wird · neue Migrations-Basis.
