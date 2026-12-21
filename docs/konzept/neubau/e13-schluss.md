# E13 «Schluss als Tor» – Bauplan der Etappe

> Stand 21.12.2026. Entscheide des Inhabers am selben Tag (alles in einem PR). Verbindlich bleibt das Zielbild
> Fassung 9 (R15, R26, R27, R41–R48, R62; T5, T6, T7, T10); hier steht nur, **wie** es gebaut wird.

## Entscheide des Inhabers (21.12.2026)

| # | Frage | Entscheid |
|---|---|---|
| S1 | Aufteilung | **Alles in einem** (ein PR, kein E13a/b). |
| S2 | Wohin am Schluss | **Die Vorlage gibt vor**: Schluss mit Pflichtwahl ohne Vorbelegung «ins Lager» · «zum Kunden»; am Auftrag je Stück «Abschliessen» mit Scan; gesperrte «bleibt» oder (nur vom Kunden) «zurück zum Kunden». |
| S3 | Rechnung ↔ Stück | **Die Position trägt Stücke.** Nach dem Schluss schlägt das ERP je Artikel die gelieferten guten Stücke vor (übernehmen von Hand); ein gesperrtes Stück steht nie auf einer Position; Stücknummern auf Lieferschein und Rechnung. |
| S4 | Wer unterschreibt die KE | **Hinterlegt je Gesellschaft** (wie die zweite Person beim Lohn), leer = nur der Admin. Im ERP oder per Link. |
| S5 | Inhalt der KE | **Am Artikel**: die Fassung trägt «Konformität» (Richtlinien und Normen als Liste). |
| S6 | Welche Papiere | **Die Vorlage wählt**: Lieferschein immer bei «zum Kunden»; Prüfprotokoll und KE wählt der Schluss der Vorlage; ein Prüfpunkt kann die KE zusätzlich verlangen (R48). Alles als Vorschlag, freigegeben vom Menschen. |
| S7 | Fähigkeit mit Nachweis | **An der Fähigkeit** (an der Gesellschaft, Admin): Fähigkeit + Dokumentart; gültig an Tagen, an denen ein solches Dokument mit «gültig bis» an der Person hängt. Sonst kein Angebot; eine Antwort trotzdem ist ein Befund, der Schluss hält. |
| S8 | Laufkunde | **Immer eine Person** (keine Sammelperson). |

## Datenform

### Vorlage: der Schluss (`content.finish`)

```json
"finish": {"good": "stock" | "customer", "papers": ["protocol", "conformity"]}
```

* `good` Pflichtwahl ohne Vorbelegung (Lücke T1), nur wenn der Start Stücke hat (`start.pieces != none`).
* `papers` freiwillig: `protocol` (Prüfprotokoll), `conformity` (Konformitätserklärung). Der Lieferschein ist
  keine Wahl: er gehört zu «zum Kunden».
* Ein Prüfpunkt Ja/Nein kann `paper_if` tragen (`true` · `false`): fällt die Antwort so aus, verlangt der Schluss
  die KE für dieses Stück (R48; Beispiel «Wesentliche Veränderung?» Ja → KE).
* **Übergang**: eine Fassung ohne `finish` (E10–E12) schliesst ab, als stünde dort: Stücke vom Kunden «zum
  Kunden», sonst «ins Lager»; keine Papiere. Keine Migration der Inhalte (Fassungen sind unveränderlich).

### Artikel: Konformität (`content.conformity`)

Liste von Zeilen (Richtlinie oder Norm, je ≤ 200 Zeichen, ≤ 20). Leer = keine KE möglich. Ändert sie sich, ist es
eine neue Fassung (wie jede Änderung am Inhalt).

### Der Schluss je Stück – Tabelle `order_finishes` (append-only, Migration 239)

| Spalte | |
|---|---|
| `order_id`, `piece_id` (leer = Auftrag ohne Stück) | |
| `outcome` | `good` · `blocked` |
| `target` | `stock` · `customer` · `stay` · `back` |
| `holder_object_id` | wohin es ging (Lagerplatz, Person des Auftrags); leer bei `stay` |
| `day` | der Tag – **bei `customer` das Lieferdatum** (Garantie, Gewährleistung) |
| `scanned`, `reason` | ohne Scan mit Grund (R57) |
| `undoes_id` | Zurücknehmen = eine neue Zeile (bis zur Schlussrechnung bzw. zum Lieferschein) |

«Abschliessen» schreibt die Zeile, bewegt das Stück (`pieces.move`) und lässt es aus dem Auftrag (`let_go`).
Zurücknehmen bewegt es an den vorigen Halter und greift es wieder.

### Position mit Stücken – Tabelle `voucher_line_pieces` (Migration 239)

`line_id` → `voucher_lines`, `piece_id` → `pieces`, eindeutig je (Zeile, Stück). Regeln (`domain/finish`):
das Stück ist gut zum Kunden abgeschlossen in diesem Auftrag, nie gesperrt (T5), nicht schon auf einer anderen
Position eines nicht stornierten Belegs; Σ Inhalt ≤ Menge (gleiche Einheit) bzw. Anzahl ≤ Menge. Zuordnen geht
auch nach der Zusage (es ändert kein Geld), nur bis zur Schlussrechnung. Ein Muster-Stück (R27) nur auf einer
Position mit Preis 0 und Grund «Muster».

### Eigentum (R15 vollständig)

`domain/piece.owned_by_us` liest zuerst den jüngsten nicht stornierten Beleg mit dem Stück (`ownership`
`party` → gehört der Partei, `us` → uns), sonst die Herkunft. **Der Schluss setzt nie Eigentum** (Test «Schluss
zum Kunden ohne Beleg bleibt unser»).

### Nachweis (R47)

* `documents.valid_until` (Migration 239): «gültig bis», eine Angabe am Dokument, auf der Dokumentseite änderbar
  (gebraucht ab E14 auch für Fristen).
* `company_settings.proof_skills` (JSONB, Liste `{skill, art}`): an der eigenen Gesellschaft, nur Admin.
* Gültig an Tag d: ein Dokument der Art, Referenz an der Person, nicht gelöscht, `valid_until ≥ d`, freigegeben
  am oder vor d. Eine Fähigkeit ohne Eintrag gilt immer.
* Aufgabe nicht angeboten: `tasks.may` fragt die gültigen Fähigkeiten (heute).
* Befund: eine Tatsache «erledigt» oder eine Antwort von jemandem, dem an diesem Tag jede passende Fähigkeit des
  Schritts fehlte → der Schluss hält (T6) mit Satz. Gelöst durch die Abweichung «ohne Nachweis gemacht –
  geprüft» (`order_deviations.kind = proof`), bestätigt von einer Person mit gültigem Nachweis dieser Fähigkeit
  (nie, wer es machte) oder dem Admin.

### Garantie (aus E10b, U41)

* Lieferdatum = `order_finishes.day` der gültigen Zeile `customer`. Am Stück: «Geliefert am», «Gewährleistung bis»,
  «Garantie bis» (`domain/warranty`, Verlängerungen = Positionen mit `warranty_piece_object_id` auf nicht
  stornierten Belegen).
* **Garantiefall**: eine Position mit Preis 0 und Grund «Garantie» nennt das Ursprungs-Stück
  (`voucher_lines.claim_piece_object_id`, Migration 239); das ERP prüft «Garantie bis» bzw. «Gewährleistung bis»
  am Tag der Position – abgelaufen: Grund «Kulanz».
* **Verlängerung separat**: geht auch für ein geliefertes Stück (Lieferdatum bekannt) in einem anderen Auftrag,
  solange die Garantie bzw. Gewährleistung noch läuft.
* **Jahresauswertung**: Garantiefälle eines Jahres an der Gesellschaft (Artikel, Stück, Auftrag, Tag, Stunden des
  Auftrags).

## Tore

| Tor | wo | Satz |
|---|---|---|
| T5 `gesperrt` | Schluss `customer`/`stock` mit gesperrtem Stück; Zuordnen zur Position | «Das Stück … ist gesperrt – es geht nicht als geliefert hinaus …» |
| T6 `hinaus` | Schluss `good`; Lieferschein, Prüfprotokoll, KE | erste offene Sache: Schritt offen, Prüfung offen, Befund, Nachweis, KE fehlt (R48 / Vorlage), Vorschlag einer neueren Fassung offen |
| T7 `rechnung` | Schlussrechnung | dazu: ein Stück ohne Schluss; ein gutes, unser, zum Kunden geliefertes Stück ohne Position (bei Eigentum «geht an die Partei») |
| T10 `fassung_scan` | Schluss `customer`, Greifen, Verbauen (Womit) | «Dieses Stück ist Fassung -2 und gesperrt – nimm -3 aus <Halter>.» |

## Papiere (A4, Dokument, freigegeben vom Menschen)

* **Lieferschein** (Feld `order.delivery`, Teil `lieferschein-<n>`): die gut zum Kunden abgeschlossenen Stücke, die
  auf keinem Lieferschein stehen – Nummer, Artikel «Nr-n», Name, Los, Inhalt, Lieferdatum.
* **Prüfprotokoll** (Feld `order.protocol`, Teil `protokoll-<n>`): je gutes Stück die Schritte mit Antworten,
  Werten, wer, wann, am Foto, Prüfmittel, Abweichungen und Befunde (ISO 9001 8.7).
* **Konformitätserklärung** (Feld `piece.conformity`, am Stück): Hersteller (Gesellschaft), Artikel «Nr-n», Name,
  Stücknummer, die Richtlinien und Normen der Artikel-Fassung, Ort und Datum, ein Block für die bevollmächtigte
  Person (`company_settings.conformity_signer_object_id`, leer = Admin). Gilt nur unterschrieben, auf genau diesem
  Papier (wie der Auftrag zum Verschrotten). Nie für ein Muster (R27), nie für ein nicht gutes Stück (R43).

## Verkauf ab Lager

**Gebaut anders als zuerst geplant** (21.12.2026): kein eigener Weg `POST /erp/orders/counter` und keine Vorlage,
die der Code anlegt (das System legt nie etwas von selbst an). Der Verkauf ab Lager ist ein gewöhnlicher Auftrag
nach einer **Vorlage, die der Betrieb selbst freigibt** – «Verkauf ab Lager»: Start vorhandene Stücke, keine
Schritte, Schluss «zum Kunden», Rechnung am Schluss. Dazu eine allgemeine Handlung am Stück: **«Abteilen»**
(`pieces.split`, `POST /erp/pieces/{nr}/split`): eine Menge kleiner als der Rest eines freien Stücks wird ein neues
Stück (`origin = split`, `parent_id`, gleicher Artikel, gleiche Fassung, gleiches Los, gleicher Ort, Einstand über
die Ware-Zeile der Wurzel); der Rest bleibt (`pieces.taken` zählt die Teile). Danach: Auftrag anlegen, Stück
greifen, abschliessen, Position mit dem Stück, Rechnung – je die gewöhnliche Handlung.

## Wächter

* «Nichts geht hinaus, ohne dass jeder Prüfpunkt gut ist» – Gegenprobe T6 aus → rot.
* «Schluss zum Kunden ohne Beleg bleibt unser».
* «Ein gesperrtes Stück steht nie auf einer Position» – Gegenprobe T5 aus → rot.
* T10: Stück einer gesperrten Fassung beim Schluss «zum Kunden» → abgewiesen mit Halter der gültigen.
* R47: ohne gültigen Nachweis keine Aufgabe; Antwort trotzdem → Schluss hält bis zur Bestätigung.
