# Runde 21.12.2026 – Rückmeldungen E9/E10 (zweiter Teil)

> Rundenbericht (kein Ist-Stand). Grundlage: die Entscheide des Inhabers zu den Fragen 1–7 und das Protokoll der
> zweiten Expertenrunde `2026-12-21-expertenrunde-chrome-befunde.md` (B1–B36, N1). Gebaut wurde, was dort «Fehler» oder
> «lohnt» heisst; «so lassen» blieb so, «Anleitung» änderte die Testanleitungen.

## Gebaut (je mit Test, die neuen Wächter gegen ihre Bug-Form geprüft)

| Nr | Was | Wo |
|---|---|---|
| B34 | Ein Tag ohne Vertrag behält seine Stempel, zählt aber nie aufs Konto (Hinweis «Ohne Vertrag – zählt nicht») | `time_ledger`, `timekeeping.HINTS` |
| B2 | Die Einheit der Lieferantenrechnung als Knöpfe aus `MONEY_UNITS` | `bill-sheet.tsx` |
| B19 · B11 | Der Auftrag aus dem Feed zeigt nie den dünnen Stand der Liste (kein `initialData`); Personal einer eigenen Gesellschaft bestellt privat (`people.buying_firm`) | `order-detail`, `money`, `orders`, Wächter `queries.test.mjs` |
| N1 | Zwei Browser derselben Person drehen den letzten Login nie zurück (nur ein neueres `auth_time` schreibt) | `core/auth` |
| B24 | Der Ort eines Schritts als Wort, nicht «here» | `order-steps`, `OrderStepOut.where` |
| B5 | Eine Menge hat EINE Textform (`money.qty_text`): «2 Stk», nie «2.000» | `domain/money`, Papiere, `pieces` |
| Frage 2 | Stück-Suche über Nummer oder Artikel, Zweck greifen · umlagern, Zustand im Namen, ohne verschrottete | `pieces.search`, `GET /erp/pieces`, `piece-ui` |
| B7 | Kein Durchscrollen hinter dem ERP (`overscroll-behavior: contain`) | `globals.css`, Wächter `design.test.mjs` |
| B30 · B32 | «Du hast diesen Schritt.»; «Loslassen» am Zeichen der eigenen Aufgabe | `order-steps`, `detail-frame` |
| B22 | Ein zweiter Klick auf die gewählte Zeile schliesst den Datensatz (nach 500 ms, sonst ist es ein Doppelklick) | `feed.rowClick`, `erp/page` |
| B27 | «Jetzt»: je Stelle EINE Zeile mit der Zahl ihrer Aufgaben | `services/now` |
| B26 | Die Personensuche findet über die Nummer der Firma | `people.search` |
| B6 | Die Abweisung am Referenzfeld (`ObjectSelect.error`) | `object-select`, `article-stock` |
| B4 | Das Stück nennt seine Lieferantenrechnung (Dokument und Nummer des Lieferanten) | `PieceOut.bill`, `piece-detail` |
| B14 | Solange die Suche läuft, die graue Form statt «Keine Treffer»; eine getippte Objektnummer bekommt «<Nr> öffnen» | `feed.typedNumber`, `feed-panel` |
| B15 (1) | Der Hinweis am Grund sagt, wo er steht | `piece-detail` |

Nebenbei: ein Import-Kreis `offers → documents → record_labels → articles` (schon auf `develop`, nur sichtbar in
bestimmter Testreihenfolge) – `record_labels` importiert `articles` und `templates` erst in der Funktion.

## Nicht gebaut

- **B15 Schritt 2** – ein eigener Abschnitt «Lebenslauf» am Stück (Bewegungen, Sperren, Aufträge). Der Verlauf mit
  «Änderungen zeigen» trägt es heute; der Abschnitt kommt, wenn E13 (Garantie) das Stück ohnehin erweitert.
- **B8** – ob die eine schwarze Handlung eines Blocks ihr Wort trägt: Entscheid des Inhabers offen (Designregel 4).
- Was das Protokoll «so lassen» nennt.

## Offen bei den Dev-Daten

Person 100000005 hat Stempel vor ihrem Vertrag; sie zählen seit B34 nicht mehr. Ob der Vertrag auf den 1.12. rückt,
entscheidet der Inhaber.
