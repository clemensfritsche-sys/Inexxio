# E8-Korrektur nach dem Test (21.12.2026)

Anlass: sieben Rückmeldungen des Inhabers zum Test von E8 auf Dev.

## Was geändert ist

| Nr. | Rückmeldung | Entscheid | Umsetzung |
|---|---|---|---|
| 1 | Spezifikation ist Fliesstext mit Kommas | Je Merkmal ein Etikett | `content.spec` ist eine Liste (≤ 40, je ≤ 120 Zeichen), abgewiesen am Merkmal `content.spec.<i>` (`domain/article.clean_tags`), nie still geteilt; alte Fassungen mit Text liest `article.tags` am Komma (die Tabelle `versions` ist append-only, darum keine Migration). Vorschläge aus den Merkmalen im Gebrauch (`GET /erp/articles/tags`). Oberfläche `article/article-tags.tsx`. |
| 2 | «Unsicher» tut dasselbe wie «Nein» | Weg | `INTERCHANGE = {yes, no}`; «unsure» wird am Feld `interchangeable` abgewiesen; Hinweis «Im Zweifel Nein». |
| 3 | Aufbrauchen: bis Tag · bis Bestand weg · ab Auftrag | Alle drei, je mit ihrer Etappe | Heute: Tag freiwillig («spätestens bis», danach gesperrt). E9: ohne Tag bis kein Stück mehr da ist. E10: ab Auftrag. Bauplan nachgetragen. |
| 4 | «Ersetzt» rot | Grau | `TONE.closed`, `record-status.REPLACED`. |
| 5 | Onshape nach F5 weg, Nummer nicht in Onshape | Kein Fehler, aber unsichtbar | Befund auf Dev: Link und STEP lebten nur im Entwurf (Browser), es wurde keine Fassung freigegeben – ohne Freigabe schreibt das ERP nichts. Neu: Hinweis im Entwurf, an der Fassung Link, STEP mit «3D ansehen», Stand der Nummer (`article.onshape` · `article.onshape_failed`, auch «nicht eingerichtet»), «Nummer nach Onshape» zum Nachholen (`POST …/versions/{n}/onshape`). Kein Speichern des Entwurfs am Server (bewusst, kein Mehraufwand). |
| 6 | Prüfintervall | Später | nichts |
| 7 | Garantie vs. Gewährleistung | Variante B: Garantie zusätzlich | Expertenrunde, siehe unten. |

## Expertenrunde Garantie (Recht, MWST, Buchhaltung)

- **Gewährleistung** (gesetzlich, immer): ab Lieferung bzw. Abnahme, nicht ab Verkauf. Private 24 Monate, gebraucht
  12 nur durch Abrede; Firmen 12 nur mit angenommenen AGB (Ziff. 10), sonst 24. DE/AT Private: dieselbe Mindestfrist.
  Gebaut als reine Funktion `domain/warranty` (Tests `test_e8_garantie.py`).
- **Garantie** am Artikel: freiwillig und zusätzlich (AGB Ziff. 11) – keine Warnung, wenn kürzer. Beschreibung am
  Feld `warranty_months` und im ⓘ.
- **Garantieverlängerung**: Nebenleistung mit dem Steuercode der Hauptleistung (ESTV MBI 16 Ziff. 2.1), keine
  Versicherung im Sinn der MWST; in DE/AT droht Versicherungsteuer (BFH XI R 16/17) → vorerst nur CH und LI (E10).
- **Reparatur in Garantie** zum Preis 0: keine zusätzliche MWST, Vorsteuer bleibt (MBI 05 Ziff. 1.1.4); «Geschenk»
  über CHF 500 ist Eigenverbrauch → Hinweis (E10).
- **Buchhaltung**: Verlängerung auf eigenes Ertragskonto mit Abgrenzung; Rückstellung pauschal 1 % – in TG nur für Bau
  genannt, Treuhänder entscheidet.
- Zielbild korrigiert: Z. 98 und Fall 50 «ab Lieferung bzw. Abnahme».
- Offen: Jurist (Hallenkrane 5 Jahre?, AGB-Ziffer, Rom I), Treuhänder, ESTV → `docs/backlog.md`.

## Geprüft
- Backend: `test_e8_artikel.py` 35, `test_e8_garantie.py` 7, ganze Suite (siehe PR).
- Frontend: Typen, ESLint, `npm test`.
- Nicht auf Dev geprüft: F5 muss mit einer echten Freigabe neu getestet werden (`docs/history/testanleitungen/testanleitung-e8.md` F).

## Zweite Expertenrunde und Entscheid (21.12.2026)

Bericht: `2026-12-21-garantie-expertenrunde-2.md`. Inhaber wählt **Variante C** (nur festhalten, bauen mit E9 · E10):
Hallenkran = bewegliches Werk; die 1-%-Pauschale gilt nicht. Der Fehler «gebraucht an Private in DE/AT = 12 Monate»
bleibt bis E9 in `domain/warranty` – unschädlich, weil heute nichts die Regel liest (es gibt noch kein Stück).
Änderungsakte U31, Bauplan E9 · E10, Backlog.
