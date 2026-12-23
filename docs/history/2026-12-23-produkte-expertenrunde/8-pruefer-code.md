# 8 | Prüfer: Was sagt der Code wirklich?

Stand geprüft: `develop`, `d58f5327`, Migration 263. Gelesen: die Papiere 1 bis 6, `docs/stand/` (Geld und Auftrag, Stück und Artikel, Dokumente und Log) und der Code.
Dazu Tests in einer Kopie mit eigener Datenbank. Am Repo ist ausser diesem Papier nichts geändert. Pfade ohne Anfang liegen unter `backend/app/`.
**«Getestet»** heisst: wirklich ausgeführt. Sonst ist es nur gelesen.

## 1. Das Wichtigste in fünf Sätzen

1. **Die Grundlagen stimmen.** Von 15 Aussagen stimmen 11, vier stimmen nur teilweise (c, k, m, n), keine ist ganz falsch.
2. **Das Loch am Schluss ist grösser als beschrieben.** Ohne Schritte geht ein Stück hinaus ohne Zusage, ohne Anzahlung und **sogar nach dem Storno**.
3. **Volle Vorauszahlung geht heute schon**, mit Quittung, Rechnung «Noch zu bezahlen 0.00» und MWST nur einmal. Aber: Sie öffnet das Tor «Geld vorher» nicht.
4. **Papier 5 irrt in einem Punkt:** Bei Privaten in der EU hält das ERP beim Versand **nicht** an.
5. **Der Direktkauf ist der grosse Brocken.** Verkauf, Preis, Artikel an der Position, Teileliste und Schild sind je klein bis mittel.

## 2. Urteile a bis o

| | Aussage | Urteil | Beleg |
|---|---|---|---|
| a | Position kennt keinen Artikel | **stimmt** | `models/money.py:80` ff. Es gibt nur Text, Menge, Preis, Code. Erst am Schluss kommen gelieferte **Stücke** dazu (`services/finish.assign`), darüber indirekt der Artikel. |
| b | Online zahlbar ist nur eine Rechnung | **stimmt, getestet** | `services/stripe_pay.py:169`. Satz: «… ist keine Rechnung – online bezahlt wird nur eine Rechnung.» Auch der Webhook sucht eine Rechnung (`:428`). Eine Anzahlungsrechnung geht. |
| c | Vorauszahlung schreibt selbst eine Quittung, Rechnung danach offen 0.00, MWST einmal | **teilweise, getestet** | `services/payments.py:477`, `:1091`. Alles richtig, aber sie geht **nicht** selbst hinaus. Siehe 3.1. |
| d | «Abschliessen» prüft «Geld vorher» nicht | **stimmt, getestet** | `services/finish.py:231`. Siehe 3.2. |
| e | Storno: nur eine Gebühr, AGB verlangen zwei Teile | **stimmt, getestet** | `schemas/money.py:239` ein Feld, `models/money.py:467` eine Spalte. AGB Ziffer 12.2 a) **und** b). Eine Liste wird abgewiesen, ein zweites Storno auch (`cancelled`). |
| f | Widerruf nur über eine Offerte | **stimmt** | `services/withdrawal.py:117` (`not_offer`), `:54` verlangt die Zusage über den Link. Tabelle: `acceptance_id` ist Pflicht (`models/money.py:422`). |
| g | «Passt nicht mehr» gibt eine neue Nummer | **stimmt** | `domain/article.py:225`, `services/articles.py:323`. «Ersetzt durch» ist abgeleitet (`:93`). Jeder Artikel hat höchstens einen Nachfolger. |
| h | Onshape: Baugruppe abgewiesen, Nummer in den Arbeitsstand | **stimmt** | `services/onshape.py:144`, `:208`. |
| i | Ein neuer Auftrag startet genau einen Artikel | **stimmt** | `services/orders.py:267`: ein Artikel, 1 bis 500 Stück. Vorhandene Stücke verschiedener Artikel lassen sich danach einzeln greifen. |
| j | «Womit» nur aus der Vorlage | **stimmt** | `services/uses.py:139-153`. Mehr Einträge werden abgewiesen. Der Ausbau («Aus einem Stück») ist ein eigener Weg. |
| k | Private DE/AT: Export ohne Halt | **teilweise, getestet** | `domain/vat_place.py:222-239`. Bei **DAP** kommt `export` ohne Halt. Bei **DDP** hält es an, ebenso bei Arbeit oder Montage vor Ort (gelesen). Ort der Lieferbedingung und Zollangaben bleiben Pflicht. |
| l | Etikett trägt die nackte Nummer | **stimmt** | `services/pieces.py:869`. Am **Artikel** steht «Nummer-Fassung» (`services/articles.py:492`). Unser Scanner liest die Nummer auch aus einer Web-Adresse (`frontend/src/lib/scan.ts:13`). |
| m | «System» kann Aufträge anlegen | **teilweise, getestet** | `services/orders.py:220`. Heute nutzt es nur die Wiederholung. `orders.create` lief im Test aber auch für eine frische Bestellung mit Partei, Stück und Position. Es fehlt die öffentliche Route, nicht der Dienst. |
| n | Lieferzeit gelernt, ab drei Läufen | **teilweise, getestet** | `domain/loop.py:90`, `services/leadtime.py:95`, `:177`. Schon **ein** Lauf gibt einen Wert. Siehe 3.3. |
| o | Zwei Aufträge greifen nie dasselbe Stück | **stimmt, getestet** | `models/piece.py:93` (eindeutiger Index), `services/pieces.py:791`. Zehn Wettläufe mit je zwei Zugriffen: immer genau einer gewinnt, der andere bekommt `running`. |

## 3. Was die Tests zeigten

### 3.1 Vorauszahlung (c)
480 Ware und 20 Versand, 8.1 %. Im Test eine Position zu 500.00 netto, 540.50 bezahlt, noch keine Rechnung:
- Es entsteht das Dokument «Quittung». **Keine Mail geht hinaus.** Dem Kunden schickt sie ein Mensch («Quittung senden»).
- Von selbst geht nur nach einer Kartenzahlung eine **Bestätigung per Mail**, ohne Papier und ohne MWST (`stripe_pay._thank`).
- Die Rechnung lässt sich erst stellen, wenn das Stück abgeschlossen **und** seiner Position zugeordnet ist.
- Rechnung: Total 540.50, bereits erhalten 540.50, **noch zu bezahlen 0.00**, kein Zahlteil.
- MWST-Abrechnung: Ziffer 303 zeigt Steuer **40.50, einmal** (Quittung, Rechnung, Gegenzeile «schon abgerechnet», `domain/vat_return.py:249`).
- **Haken:** Das Tor «Geld vorher» kennt nur Zusage und Anzahlungsrechnung (`services/invoices.py:173`, `domain/money.py:865`). Eine blosse Vorauszahlung öffnet es nicht. Mit «Offerte» oder «Anzahlung» bliebe eine bezahlte Bestellung also stehen. Mit «am Schluss» wartet gar nichts.

### 3.2 Schluss ohne Tor (d)

| Fall | Schloss am Auftrag | «Abschliessen, zum Kunden» |
|---|---|---|
| Anzahlung verlangt, **ohne** Schritte | «Wartet auf die Zusage.» | **geht hinaus**, Lieferschein auch |
| Offerte verlangt, **ohne** Schritte | «Wartet auf die Zusage.» | **geht hinaus**, Lieferschein auch |
| Anzahlung verlangt, ein Schritt | «Wartet auf die Zusage.» | abgewiesen (T6, der Schritt ist noch dran) |
| **storniert**, ohne Schritte | «Storniert am …» | **geht hinaus** |

- Nur die Aufgabe verschwindet (`finish.py:470`). Der Dienst selbst fragt nicht. Eine Vorlage ohne Schritte ist erlaubt (`domain/template.py:192`).
- **Zweiter Weg, bisher nirgends erwähnt:** «Umlagern» setzt den Kunden als Ort, auch wenn der Schritt offen ist und das Geld fehlt (`services/pieces.py:636`, getestet). Der Auftrag bleibt dabei offen.
- Das ist ein **Befund von heute**, nicht erst beim Direktkauf. Kleinste Behebung: `finish.finish` fragt `offers.order_lock`, sobald das Stück an die Partei geht. Lieferschein gleich. Aufwand klein. Umlagern: der Inhaber entscheidet.

### 3.3 Gelernte Lieferzeit (n)
Regel: ohne Lauf nichts, bei einem oder zwei der längste, ab drei der **zweitlängste der letzten acht**. Test: 12 gibt 12, 12 und 20 gibt 20, 12, 20 und 14 gibt 14.
Die Schwelle «mindestens 3» für die Website gibt es nicht. Sie ist neu, aber eine Zeile. **Achtung Einheit:** eigene Läufe zählen Arbeitstage, Lieferanten Kalendertage.

## 4. Was die Papiere falsch oder zu stark sagen

| Papier | Satz | Richtig |
|---|---|---|
| 5, Zeile 135 | Private in der EU: «Das ERP hält dort schon an.» | **Falsch beim Versand** (k). Papier 4 hat recht. Der Halt für die Kasse muss gebaut werden. |
| 4, Zeile 66 | QR `…/i/<Nummer>-<Code>` | **Ein Strich nach der Nummer heisst Fassung** (R4). Mit Schrägstrich wie in Papier 3: `/<Nummer>/<Code>`. |
| 1, Zeile 56 | Die Regel «ein Mensch gibt frei» gelte schon heute nicht ganz | Zu stark. Das ERP **legt** die Quittung an, **hinaus** schickt sie ein Mensch. Beim Direktkauf wäre das Verschicken neu. |
| 1, Empfehlung C | keine neue Ausnahme | Nicht ganz: Kasse, Webhook und das Tor «Geld vorher» müssen eine Zahlung **ohne Rechnung** lernen. |
| 1, Bedarf | liest nur Wiederholungen | Teilweise: Laufende Aufträge zählt `services/supply.py` mit. Positionen ohne Artikel kennt es nicht. |
| 3, Position | Gerät nur beim Garantiefall | Auch bei der **Garantieverlängerung** (`warranty_piece_object_id`). |

Die übrigen Datei- und Zeilenangaben habe ich nachgeschlagen: Die Dateien gibt es, die Zeilen passen oder liegen knapp daneben.

## 5. Die kleinste saubere Änderung

Für alle gilt: eine Migration ab 264, neue Tabellen in `domain/log.OBJECT`, Felder mit Beschreibung, generierte Dateien neu, Tests zuerst als Soll in `SYSTEM_LOGIC.md`.

| | Datenmodell | Dienst und Regel | Betroffen | Aufwand |
|---|---|---|---|---|
| **1 Verkauf mit Preis** | `article_sales`: **eine** Zeile je Artikel (Titel, Satz, Kaufweg, Vorlage, Versandart). `article_prices`: **nur anfügen** (Artikel, netto, Währung, gültig ab, wer). | `services/sales.py` als einzige Schreibstelle. Geltender Preis und «öffentlich» sind **abgeleitet**: `public_problem` und `assert_public`. Kein Feld «online». | `models/process.py`, `domain/log.py`, `domain/policy.py`, Artikel-Route und -Schema, `article-detail.tsx`. Beim Ersatz (`articles._replace`) den Verkauf **nicht** still mitnehmen. | **mittel** |
| **2 Artikel an der Position** | `voucher_lines.article_object_id`, leer erlaubt, nur bei Ware. **Keine** Fassung speichern, die steht am Stück. | Artikel wählen füllt Text, Preis, Einheit, Zolltarif und Ursprung **vor**, danach gilt die Position. Zuordnen am Schluss: Artikel des Stücks muss passen. | `models/money.py`, `schemas/money.py`, `services/money.py`, `finish.assign`, `supply.py`, `order-lines.tsx`. **Fingerabdruck der Offerte** nur mit Artikel erweitern (wie bei `deposit`), sonst verfallen offene Offerten. | **klein**, mit Bedarf mittel |
| **3 Bestellung von der Website** | **Kein** neuer Objekttyp, der Auftrag ist die Bestellung. `web_orders`, nur anfügen: Schlüssel (eindeutig), Auftrag, Zeit, bestätigte AGB, Sprache. `withdrawals.acceptance_id` leer erlaubt, dazu Bezug zur Bestellung. | `services/web_orders.py`: Preis **vom Server**, `people.ensure`, `orders.create` als System, `pieces.grip`. Gebucht nur über `payments.record`. Halt für Länder ausser CH und LI. Unbezahltes gibt der Takt frei. | `stripe_pay.py` (`_payable`, `checkout`, `_voucher_of`), `invoices.work_state`, `domain/money.py`, `finish.py`, `withdrawal.py`, `visitor.py`, `tick.py`, `firebase.json`, Website in vier Sprachen | **gross** |
| **4 Teileliste an der Fassung** | **Keine Tabelle.** Feld `parts` im Inhalt der Fassung: Artikel, Menge, Bild-Nummer, einzeln lieferbar. So ist sie von selbst eingefroren. | Prüfen beim Freigeben: Artikel gibt es, kein Kreis, keine Zeile doppelt. «Passt zu» und «steckt in» sind **abgeleitet**. Alte Fassungen ohne `parts` bleiben gültig. | `domain/article.py`, `services/articles.py`, `schemas/article.py`, `article-detail.tsx` | **mittel** von Hand, **gross** mit Onshape-Import |
| **5 Schild mit Code** | `piece_tags`, nur anfügen: Stück, Zufallscode (eindeutig), ersetzt welchen. Gültig ist der jüngste. | `services/tags.py`. `label_html` druckt die Adresse, Nummer lesbar daneben. Bremse wie beim Dokument-Link (`visitor.allow_link`). Unbekannter und ersetzter Code: gleiche Antwort. | `models/piece.py`, `services/pieces.py`, neue öffentliche Route, `firebase.json`. Der Scanner versteht es schon. | **klein** fürs Schild, **mittel** mit Geräteseite |

**Zu 3, drei Entscheide zuerst:**
- **Mehrere Artikel im Korb:** Ein Auftrag startet einen Artikel (i). Für Lagerware genügt «vorhandene Stücke» und je Stück einmal Greifen. Für Gebautes je Artikel ein eigener Bau-Auftrag, mit «gehört zu».
- **Tor «Geld vorher»:** Ein vierter Wert der Verrechnung («vorausbezahlt») ist klarer, als eine Vorauszahlung still mitzählen zu lassen. Auf der Fassung steht dann, was gilt.
- **Reservieren:** Das Stück wird **vor** der Zahlung gegriffen, sonst zahlen zwei Kunden dasselbe Stück. Der Index (o) trägt das schon.

## 6. Reihenfolge

1. **Sofort, ohne Shop:** Schluss und Lieferschein prüfen Zusage, Anzahlung und Storno. Storno mit zwei Teilen nach AGB. Beides sind Lücken von heute.
2. Verkauf mit Preis (1) und Artikel an der Position (2). Das nützt schon jeder Offerte.
3. Schild mit Code (5): **vor** den ersten Schildern, denn ein geklebtes Schild ändert man nicht mehr.
4. Teileliste von Hand (4). Danach die Bestellung von der Website (3), zuerst nur Lagerware, nur Schweiz und Liechtenstein.

## 7. Nicht geprüft

- Kein echter Aufruf an Stripe, Onshape oder Gmail. Die Oberfläche nicht im Browser geöffnet.
- Rechtsfragen (EU-Widerruf, Maschinenrecht, Produktsicherheit) nur gegen den Code gehalten, nicht gegen das Gesetz.
- Storno mit Vorauszahlung und Gebühr zusammen nicht durchgespielt. Vor dem Direktkauf testen.
