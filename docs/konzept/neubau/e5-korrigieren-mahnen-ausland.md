# E5 «Korrigieren, mahnen, Ausland» – Soll (Neubau, Zielbild Fassung 9)

> Status: Soll vor dem Bau, 20.12.2026. Entscheide des Expertenteams (Treuhand/MWST, Recht OR/MWSTG,
> Zoll/Export, Verkauf, UX, Architektur) nach den Vorgaben des Inhabers. Regeln: R5, R60, R63, R64, R66, R68,
> R75 (Hinweis), Tor T13; Zielbild §6.1–§6.3, Fälle 6, 7, 12, 54, 80, 82; MWST-Soll
> `backend/tests/money_cases/mwst_soll.md` (Gutschrift, Mahnung, Export, Proforma, Fremdwährung, Befund 3).
> Grundsätze des Inhabers: **einfach, robust, günstig**. Wo sie sich widersprechen, steht es unter «Zielkonflikte».

## Ziel

Ein Fehler wird **mit einer Gutschrift** berichtigt, nie durch Ändern. Ein Auftrag lässt sich **stornieren**.
Offene Rechnungen werden **von Hand gemahnt**. Ware geht **MWST-sauber ins Ausland**, auch in **EUR**. Alles am
Abschnitt «Geld» des Auftrags; kein neuer Datensatz.

## Teilung: E5a und E5b (Empfehlung)

| Teil | Inhalt | Schätzung | Migration |
|---|---|---|---|
| **E5a «Korrigieren und mahnen»** | Gutschrift, Storno mit Stornogebühr, Rückzahlung (auch Karte), Mahnung 1–3 | 4.5–5 AT | 222 |
| **E5b «Ausland»** | Währung je Beleg, Kurs, Export mit Zoll, Proforma, Ausfuhrnachweis, DDP und Montage im Ausland, Geschenk > 500 | 4–4.5 AT | 223 |

Zusammen 8.5–9.5 AT – mehr als die 5–8 AT des Bauplans. **Begründung der Teilung:** E5a braucht jeder Kunde im
Inland ab Januar 2027; E5b hängt an den Antworten des Treuhänders (Bauplan: Risiko U2) und am ersten
Exportauftrag. E5a kann auf Prod, während E5b auf die Antworten wartet. Dieses Dokument beschreibt beides.

## Abnahme auf Dev

**E5a**
1. **Teilgutschrift** zu einer Rechnung: Position 1 «1 von 3 Stück», Grund «Mängel an der Lieferung». Papier
   «Gutschrift» mit eigener Objektnummer, im Kopf «Nr. … | Datum», darunter «Auftrag …» und «Rechnung …»; in den
   Angaben «Rechnung vom 12. Januar 2027». Geldereignis `credit` mit Journalnummer (1:1). Eine zweite Gutschrift
   über mehr als den Rest wird abgewiesen (Satz nennt den Rest je Satz).
2. **Storno nach bezahlter Anzahlung**: «Auftrag stornieren» mit Stornogebühr CHF 500.00 → Gutschrift der
   Anzahlung + Rechnung «Stornogebühr»; der Auftrag zeigt «Storniert am …»; Saldo «überzahlt» → «Rückzahlung
   erfassen» → beglichen. Danach geht keine Offerte und keine Rechnung mehr.
3. **Mahnung 1–3 von Hand** an einer überfälligen Rechnung: je ein Papier (kein Geldereignis), gross die
   Rechnungsnummer, offener Betrag, neue Frist. Stufe 2 erst nach der Frist von Stufe 1. Der Satz steht in der Mail,
   Betreff «Zahlungserinnerung <Nr>» bzw. «2. Mahnung <Nr>» bzw. «Letzte Mahnung <Nr>».
4. **Karte zurück**: eine online bezahlte Rechnung wird im Zahlungsdienst erstattet; das ERP bucht die Rückzahlung
   selbst (Webhook), genau einmal.

**E5b**
5. **Lieferung nach DE in EUR**: Währung EUR aus der Anschrift vorbelegt, Kurs mit Quelle «ESTV-Monatsmittel» und
   Stichtag auf dem Papier und im Geldereignis; Zolltarifnummer und Ursprung je Ware; Incoterm mit Ort.
   **Proforma** bei Wert 0 mit «Wert für Zollzwecke». Ohne Ausfuhrnachweis bleibt die Aufgabe stehen, auch nach
   121 Tagen (Befund 3 behoben).
6. **Incoterm DDP und «Montage im Ausland»** gehen nur mit Bestätigung; danach steht die Aufgabe «Auslands-MWST
   prüfen», bis ein Dokument im Feld «Auslands-MWST» liegt.

## Begriffe

| Wort | Bedeutung |
|---|---|
| **Gutschrift** | Minderung **einer** gestellten Rechnung, ganz oder teilweise, mit Grund. Eigenes Papier, eigenes Geldereignis `credit`. |
| **Gutschreibbar** | je Steuercode einer Rechnung: ihre Zeile minus alle Gutschriften zu ihr (Netto und Steuer je für sich). |
| **Storno** | feste Handlung am Auftrag: jede Rechnung mit gutschreibbarem Rest wird ganz gutgeschrieben, auf Wunsch eine Rechnung «Stornogebühr»; danach ist der Auftrag **storniert** (Tatsache `cancellations`). |
| **Rückzahlung** | Geld geht an die Partei zurück (Geldereignis `refund`), nur bei «überzahlt». |
| **Mahnung** | Papier zu **einer** Rechnung, Stufe 1–3, mit neuer Frist. Kein Geldereignis, keine Journalnummer. |
| **Offen je Rechnung** | Betrag der Rechnung minus Gutschriften zu ihr minus die ihr der Reihe nach angerechneten Zahlungen und Ausbuchungen (E4: die älteste zuerst). |
| **Ausfuhrnachweis** | Veranlagungsverfügung Export (PDF aus Passar bzw. vom Spediteur) als Dokument im Feld `money.export_proof`. |
| **Proforma-Rechnung** | die Rechnung über 0 mit Ware ins Ausland (Wort heute schon `voucher.PROFORMA_WORD`). |
| **Kurs** | CHF für 1 Einheit der Fremdwährung, mit Quelle und Stichtag; eingefroren mit dem Papier. |

## Regeln

Jede Regel mit `x_problem` (Satz, sagt die Oberfläche als `why`) ↔ `assert_x` (Tor im Dienst), beide in einem
Modul. Abweisungen nennen ihr Feld.

### Gutschrift (E5a)

- **G1 – Bezug.** Eine Gutschrift bezieht sich auf **genau eine** gestellte Rechnung (Anzahlung, Teil, Schluss,
  Stornogebühr) desselben Belegs (`money_events.credits_id`). Keine Gutschrift zu Quittung, Proforma (Wert 0),
  Gutschrift oder Zahlung. `credit_problem` ↔ `assert_credit` in `services/credits`.
- **G2 – Drei Formen** (Segment, drei Knöpfe):
  «Ganze Rechnung» = alles Gutschreibbare je Code (Netto und Steuer genau der Rest – kein Rundungsrest bleibt);
  «Je Position» (nur an einer Rechnung mit Positionen, also Schluss bzw. Einzelrechnung) = je Position eine **Menge**
  (≤ Menge − schon gutgeschrieben) **oder** ein **Betrag netto** (≤ Netto − schon gutgeschrieben);
  «Betrag je Satz» (jede Rechnung, v. a. Anzahlung und Teil) = Brutto je Steuercode.
- **G3 – Nie mehr als gestellt.** Je Steuercode der Rechnung: Σ Gutschriften ≤ Zeile (Netto **und** Steuer). Über
  dem Rest → abgewiesen, der Satz nennt den Rest je Satz («Gutschreibbar sind noch CHF 320.00 netto zu 8.1 %»).
  An einer Schlussrechnung mit Abzügen gilt ihr eigener Rest je Code; reicht er für eine Position nicht, sagt der
  Satz, welche Anzahlungs- bzw. Teilrechnung den Rest trägt. Geprüft unter der Sperre des Belegs (`money.lock`).
- **G4 – Steuer.** Satz = der eingefrorene Satz der Rechnungszeile (nicht der heutige). Steuer = `tax_on(Netto)`;
  erreicht das Netto eines Codes den Rest ganz, ist die Steuer genau der Rest (Fall `gutschrift_rundung_rest`).
- **G5 – Grund Pflicht** (1–200 Zeichen, Vorschläge Mängel · Preisnachlass · Rücknahme · Falsch verrechnet, frei
  änderbar). Er steht auf dem Papier (der Kunde muss die Minderung verstehen; Teilgutschrift = Beleg für seine
  Vorsteuer).
- **G6 – Datum und Periode.** Belegdatum = Steuerpunkt = heute (Entgeltsminderung in der Periode der Gutschrift,
  MWSTG 41); Periode wie jede Buchung (R66), Tor T13.
- **G7 – Unveränderlich.** Papier im Feld `money.credit` meldet sich bei `documents.FROZEN` an: nie abgelöst, nie
  gelöscht (R60). Falsch gutgeschrieben = eine Rechnung über den Betrag (Teilrechnung von Hand ist dafür **nicht**
  gedacht – bewusst offen, Backlog).
- **G8 – Saldo.** `credit` mindert den Saldo (`SIGN[credit] = −1`, Zeilen positiv, wie die Zahlung). Wird der Beleg
  dadurch «überzahlt», bietet der Abschnitt «Rückzahlung erfassen» (Z1).
- **G9 – Fremdwährung (E5b).** Die Gutschrift trägt **den Kurs ihrer Rechnung** – so hebt sie in CHF genau auf,
  was die Rechnung gebucht hat.

### Storno (E5a)

- **S1 – Eine Handlung** «Auftrag stornieren» (Büro · Admin), Grund Pflicht (intern; auf dem Papier steht «Storno»).
  `cancel_problem` ↔ `assert_cancel`: nicht schon storniert; keine Fassung verlangt etwas anderes.
- **S2 – Was geschieht, in EINER Transaktion:** je Rechnung mit gutschreibbarem Rest eine Gutschrift «ganze Rechnung»
  (Grund «Storno»), dann optional eine **Rechnung «Stornogebühr»** (Text vorbelegt «Stornogebühr», Betrag netto,
  Steuercode als Knöpfe, vorbelegt Normalsatz), dann die Tatsache `cancellations` (genau eine je Beleg).
- **S3 – Danach** (abgeleitet aus `cancellations`): keine Offerte, keine Zusage, keine Anzahlungs-, Teil- oder
  Schlussrechnung, keine Positionen, keine Gutschrift (alles ist gutgeschrieben – ausser zur Stornogebühr, die
  bleibt gutschreibbar). Zahlung, Ausbuchung, Rückzahlung, Mahnung (der Stornogebühr) bleiben. Oben am Auftrag
  statt des Schlosses T2 der Satz «Storniert am 3. März 2027».
- **S4 – Auch ohne Rechnung.** Ein Auftrag mit Offerte, Zusage oder Quittung lässt sich stornieren; ohne Rechnung
  entsteht keine Gutschrift. Eine Quittung bleibt Geld beim Beleg → «überzahlt» → Rückzahlung.
- **S5 – Kein Zurück.** Ein Storno wird nicht zurückgenommen (ein neuer Auftrag ist der Weg).

### Rückzahlung (E5a)

- **Z1 – «Rückzahlung erfassen»** nur bei «überzahlt» (offen < −0.05), Betrag ≤ Überzahlung (vorbelegt), Datum,
  Weg (Überweisung · Bar · Karte am Terminal), Empfänger (vorbelegt der Zahler der letzten Zahlung, R67).
  Geldereignis `refund`, `SIGN = +1`, je Satz verteilt wie eine Zahlung (`money.allocate`). Gegenbuchbar wie eine
  Zahlung. `refund_problem` ↔ `assert_refund` in `services/payments`.
- **Z2 – Karte online.** Erstattet wird **im Dashboard des Zahlungsdienstes** (von Hand); gebucht wird nur durch
  den Webhook `charge.refunded`: je Erstattung `refund` / `online`, Referenz = Kennung der Erstattung (`re_…`,
  eindeutig je Gesellschaft), Beleg über die Metadaten der Zahlung. Von Hand gibt es `online` nie (wie E3).
  Der Abschnitt sagt bei einer Online-Zahlung: «Im Zahlungsdienst erstatten – das ERP bucht es selbst.»
- **Z3 – Behalten nur, was zu viel bezahlt ist.** «Überzahlung behalten» (E3) geht nur bis
  `max(0, bezahlt − gestellt)` – eine Überzahlung, die aus einer Gutschrift entsteht, gehört dem Kunden und wird
  zurückbezahlt (sonst würde die Gutschrift still aufgehoben). `keep_problem` sagt den Satz.

### Mahnung (E5a)

- **M1 – An einer Rechnung**, die überfällig ist («Zahlbar bis» vorbei, offen je Rechnung > 0.05). Stufe 1–3:
  «Zahlungserinnerung» · «2. Mahnung» · «Letzte Mahnung» (`voucher.REMIND_LEVELS`). `remind_problem` ↔
  `assert_remind` in `services/reminders`; die Stufe rechnet rein `voucher.next_reminder` (wird nach
  `domain/money` geholt).
- **M2 – Reihenfolge.** Stufe n erst, wenn Stufe n−1 besteht **und** ihre Frist vorbei ist. Frist = Tag der Mahnung
  + 10 Tage (`REMIND_DAYS`). Nach Stufe 3 keine weitere; ihre abgelaufene Frist ergibt die Aufgabe «Betreibung
  prüfen» (Fall 80; der Zahlungsbefehl wird ein Dokument im Feld `money.collection`).
- **M3 – Keine Gebühr, kein Verzugszins auf dem Papier** (Begründung unter «Entscheide»). Der Satz der Stufe 3
  nennt die Betreibung (Bibliothek).
- **M4 – Papier, kein Geldereignis.** Feld `money.reminder`, Teil `money:reminder-<Rechnungsnr>-<n>`, eingefroren
  wie die Rechnung (Beleg in einer Betreibung). Tabelle `reminders` (eine Zeile je Rechnung und Stufe).
- **M5 – Mahnen gehört dem Menschen.** Nichts geht von selbst (`R70`); die KI kann sie vorbereiten, gesendet wird
  aus der Eingabe.
- **M6 – Was eine Mahnung beendet:** offen je Rechnung ≤ 0.05 (bezahlt, gutgeschrieben, ausgebucht) – abgeleitet;
  die Aufgabe verschwindet, weil die Bedingung fällt, nie wegen des Alters.

### Ausland (E5b)

- **A1 – Ware ins Ausland** wird frei: `CODES["export"].closed` fällt. Der Code bleibt fest nach Lieferanschrift
  (`voucher.vat_choices`, unverändert).
- **A2 – Angaben je Ware-Position** mit Code `export`: **Zolltarifnummer** (`domain/hs`, Pflicht),
  **Ursprungsland** (ISO-2, vorbelegt CH, Pflicht), und bei Preis 0 der **Wert** (Zollwert je Einheit, Pflicht).
  Fehlt etwas → Lücke am Feld, «Rechnung stellen» sagt den Satz. `export_problem` ↔ `assert_export`.
- **A3 – Incoterm mit Ort** am Beleg, Pflicht sobald eine Export-Position da ist (`domain/incoterms`, Ort Pflicht
  wie dort festgehalten). Steht auf Offerte und Rechnung.
- **A4 – Proforma = die Rechnung über 0 mit Export-Positionen.** Derselbe Weg wie jede Rechnung (`_issue`):
  Objektnummer, Papier «Proforma-Rechnung», **Geldereignis ohne Zeilen** mit Journalnummer (1:1, R5 – wie die
  Rechnung über 0 im Inland), kein Zahlteil, unten «Wert für Zollzwecke» = Σ Menge × Wert. Tor T7 gilt wie
  immer (die Fassung muss «Rechnung am Schluss» sagen).
- **A5 – Ausfuhrnachweis.** Jede gestellte Rechnung bzw. Proforma mit Export-Zeilen erwartet ein Dokument im Feld
  `money.export_proof` am Auftrag, Teil `export:<Rechnungsnr>`. Bis es liegt: Aufgabe
  `money-export:<Rechnungsnr>` (Büro, Datum = Rechnungsdatum). **Die Quelle liest alle gestellten Export-Rechnungen
  ohne Alters- oder Kandidatenfilter** – eine Aufgabe verschwindet nur, weil der Nachweis liegt (Befund 3).
  Hinweistext aus `voucher.EXPORT_PROOF`.
- **A6 – DDP und «Montage im Ausland»** nur mit Bestätigung: `PUT …/money/abroad` mit `confirm: true` und dem Satz
  «Wir können im Zielland MWST schulden (Einfuhr bzw. Lieferung im Ausland). Ich lasse das prüfen.» Ohne
  `confirm` → 422 am Feld `incoterm` bzw. `assembly_abroad`. Danach Aufgabe `money-abroad:<Beleg>` (Admin), bis
  ein Dokument im Feld `money.vat_abroad` liegt (Abklärung des Treuhänders, Registrierung). Der Code der
  Positionen bleibt `export` (Ware verlässt die Schweiz) – Treuhänder-Frage TH6.
- **A7 – Geschenk über CHF 500.** Jede Position mit Grund «Geschenk» trägt Pflicht einen **Wert** (wie A2). Σ Wert
  der Geschenke an dieselbe Partei im Kalenderjahr (in CHF, zum Kurs des Papiers) > 500 → Aufgabe
  `money-gift:<Partei>:<Jahr>` (Büro) an der Person, bis ein Dokument im Feld `money.own_use`, Teil
  `gift:<Jahr>`, liegt (Beleg des Treuhänders). **Kein Geldereignis** in E5 – der Eigenverbrauch wird mit der
  Buchhaltung gebucht.

### Währung und Kurs (E5b)

- **W1 – Währung je Beleg**, vorbelegt beim Anlegen aus dem Land der **Rechnungsanschrift**
  (`countries.CURRENCY`); in E5 wählbar **CHF · EUR** (Segment). Ein anderes Land (USD, GBP …) → CHF vorbelegt.
  Heute liest `services/money.voucher_of` die Währung der Gesellschaft – das fällt.
- **W2 – Änderbar bis zum ersten Papier** (Offerte, Rechnung, Quittung). Die Preise bleiben Zahlen (keine
  Umrechnung); der Satz sagt es. `currency_problem` ↔ `assert_currency` (ersetzt das heutige «kommt mit E5»).
- **W3 – Kurs.** Tabelle `fx_rates`: je Währung und Monat **ein** Kurs mit Quelle «ESTV-Monatsmittel», eingetragen vom
  Admin; die jüngste Zeile je Monat gilt (append-only, eine Berichtigung ist eine neue Zeile). Fehlt der Kurs des
  Monats, hält jedes Papier in Fremdwährung mit dem Satz «Kurs EUR März 2027 fehlt» und es gibt die Aufgabe
  `money-rate:<Währung>:<Monat>` (Admin, wie «Bundeswerte JJJJ»).
- **W4 – Eingefroren.** Rechnung, Gutschrift (Kurs ihrer Rechnung, G9), Quittung: `rate`, `rate_source`,
  `rate_date` = erster Tag des Monats des Belegdatums (DB-Check `ck_money_events_rate` besteht schon).
- **W5 – Auf dem Papier** bei Fremdwährung unter den Summen: «Kurs 0.9400 CHF/EUR (ESTV-Monatsmittel März 2027)»,
  dazu je Satz mit Steuer > 0 «MWST in CHF». Die CHF-Steuer = Steuer in Fremdwährung × Kurs, kaufmännisch auf
  0.01 (eine Umrechnung, nicht neu gerechnet). Wir zeigen sie immer (günstig, sicher); ob Pflicht, klärt TH7.
- **W6 – Zahlung in Fremdwährung.** Erfasst in der **Währung des Belegs** (der Saldo bleibt in einer Währung);
  optional «Gutgeschrieben in CHF» (aus dem Bankauszug) → Kurs der Zahlung = CHF ÷ Betrag, Quelle «Bank», Stichtag
  Valuta; sonst der Monatskurs. Die **Kursdifferenz rechnet das ERP nicht** – sie folgt in der Buchhaltung aus den
  festgehaltenen Kursen (Fall 82). Die Bankdatei liest bei Fremdwährung den Betrag aus `AmtDtls/InstdAmt`; fehlt
  er, bleibt die Zeile «ohne Zuordnung» (wie heute).
- **W7 – QR-Zahlteil** in CHF und EUR auf **die eine IBAN der Gesellschaft, das CHF-Konto** (Inhaber 20.12.2026:
  kein EUR-Konto; die Bank rechnet um). Erfasst wird darum, was gutgeschrieben wurde: der CHF-Betrag aus dem
  Bankauszug ist der Normalfall von W6 (Kurs der Zahlung = CHF ÷ EUR, Quelle «Bank»). Ein eigenes EUR-Konto
  später ändert nur die IBAN, nicht das ERP. Karte online in der Währung des Belegs (heute schon).
- **W8 – Offene Posten** zeigen die Währung je Zeile; Summen je Währung, nie gemischt (Backlog «Aus E3» erledigt).

## Entscheide mit Begründung

| # | Entscheid | Warum |
|---|---|---|
| 1 | Gutschrift **je Rechnung**, nicht je Beleg | Das Papier nennt genau eine Originalrechnung (R60); die Schranke ist einfach prüfbar (I23); Storno nach Anzahlung + Schluss gibt einfach zwei Gutschriften. |
| 2 | Tabelle `credit_lines` für «je Position» | Ohne sie liesse sich dieselbe Position zweimal gutschreiben, solange der Code Platz hat. Kleine Tabelle, append-only. |
| 3 | Grund steht auf dem Papier | Der Kunde braucht ihn für seine Vorsteuer und versteht die Minderung; intern bleibt nur der Grund des Storno. |
| 4 | Rückzahlung als eigene Art `refund` | Geld hinaus ist kein «negatives Bezahlen»: klar im Journal, eigener Weg und Empfänger; gegenbuchbar wie eine Zahlung. |
| 5 | Karte: erstatten im Dashboard, buchen per Webhook | Kein ausgehender Aufruf, kein zweiter Schlüssel-Weg, Rollen und Rückfragen macht der Zahlungsdienst; das ERP bucht genau einmal (wie E3). |
| 6 | Storno als Tatsache `cancellations` | «Storniert» muss Handlungen sperren; aus Gutschriften allein nicht sicher ableitbar (eine Teilgutschrift kann zufällig alles decken). Wie die Zusage: eine Zeile je Beleg. |
| 7 | Stornogebühr eigene Art `fee` | Die Schlussrechnung ist «eine je Beleg» und rechnet die Positionen; die Gebühr hat eigene Zeile und eigenen Code. I22 bleibt unberührt. |
| 8 | Mahnung ohne Gebühr und ohne Verzugszins | Mahngebühren nur mit Vereinbarung (AGB nennen keine); Verzugszins 5 % (OR 104) gilt von Gesetzes wegen und wird erst in der Betreibung verlangt. Kein Rechnen, keine Buchung, kein Streit mit Kunden. |
| 9 | Lieferstopp (R75) in E5 nur als **Hinweis** | Ohne Lieferabo (E15) gibt es nichts selbsttätig zu stoppen; eine Aufgabe, die keine Handlung schliessen kann, ist Lärm. Ab der 2. Mahnung zeigt jeder andere offene Auftrag der Partei «2. Mahnung offen: Rechnung … – vor einer Lieferung klären». Die Aufgabe kommt mit E15. |
| 10 | Proforma = Rechnung über 0 mit Geldereignis | Ein Weg (`_issue`) statt zwei; R5 «1:1, auch über 0» gilt unverändert; Nummer und Journal belegen die Ausfuhr. |
| 11 | Kurs je Monat **von Hand** mit Aufgabe | 12 Einträge im Jahr je Währung; kein Netz, keine Abhängigkeit von einer nicht zugesicherten Schnittstelle, nie still falsch (Muster «Bundeswerte JJJJ»). Automatisch abrufen ist ein späterer Knopf «Kurs holen» (die BAZG/ESTV-Kurse gibt es als Download, eine verbindliche API kennen wir nicht – vor dem Bau prüfen, nie still). |
| 12 | Nur CHF und EUR | QR-Zahlteil kennt nur diese zwei; alle Nachbarn ausser LI rechnen in EUR. Weitere Währungen: Backlog. |
| 13 | DDP und Montage: Bestätigung im selben Aufruf, Aufgabe bis Dokument | Keine zusätzliche Spalte; die Tatsache steht im Log; die Aufgabe hat eine Handlung, die sie schliesst. |
| 14 | Geschenk > 500: Aufgabe statt Buchung | Den Wert (Einstand) kennt das ERP erst mit dem Artikel (E8); die Buchung gehört der Buchhaltung. |

## Datenmodell

**Migration 222 (E5a)**
- `money_events.kind`: Check um `refund` und `fee` erweitern (`credit` ist schon da). `SIGN`: `credit −1`,
  `refund +1`, `fee +1`. `INVOICE_KINDS` + `fee` («Rechnung Stornogebühr» – Papier heisst «Rechnung»).
- `money_events.credits_id` → `money_events.id` (die Originalrechnung); Check `(kind = 'credit') = (credits_id IS
  NOT NULL)`; Index. `ck_money_events_reason` um `credit` erweitern (Grund Pflicht). Check `kind <> 'refund' OR
  method IS NOT NULL`.
- `credit_lines` (append-only, `log.APPEND_ONLY`): `id`, `money_event_id` → Gutschrift, `voucher_line_id` →
  Position, `quantity` (Numeric 14,3, leer = Betrag), `net` (Numeric 14,2, > 0), `created_at`, `updated_at`.
- `cancellations` (append-only): `id`, `voucher_id` (eindeutig), `reason` (1–200), `fee_event_id` → money_events
  (leer = ohne Gebühr), `created_by`, `created_at`, `updated_at`.
- `reminders` (append-only): `id`, `money_event_id` → die Rechnung, `level` (1–3), `document_id` (eindeutig),
  `open_amount`, `currency`, `pay_until`, `created_by`, Zeitstempel; eindeutig `(money_event_id, level)`.

**Migration 223 (E5b)**
- `vouchers`: `incoterm` (Check auf die elf Kürzel), `incoterm_place` (≤ 80), `assembly_abroad` (bool, default
  false); Check: Ort Pflicht, wenn Incoterm.
- `voucher_lines`: `hs_code` (≤ 10), `origin` (ISO-2), `value` (Numeric 14,2, Wert je Einheit für Zoll bzw. Geschenk).
- `fx_rates` (append-only): `id`, `currency`, `month` (erster Tag), `rate` (Numeric 14,6, > 0), `source`
  (`ESTV-Monatsmittel`), `created_by`, Zeitstempel; Index `(currency, month, id)`.
- Keine Datenänderung nötig (es gibt keinen Beleg in Fremdwährung und keine Export-Position).

Alle Tabellen in `domain/log.OBJECT` (am Auftrag bzw. an der Gesellschaft); Felder des Dokuments in
`fields.HANDLERS`: `money.credit`, `money.reminder`, `money.collection`, `money.export_proof`, `money.vat_abroad`,
`money.own_use`.

## Routen

| Methode | Pfad | Recht | Zweck |
|---|---|---|---|
| POST | `/erp/orders/{nr}/money/credit/preview` · `/credit` | Büro · Admin | Gutschrift: `invoice` (Nummer), `mode` `whole` · `lines` · `rates`, `lines[]` (`line`, `quantity` oder `net`), `rates[]` (`code`, `gross`), `reason`. Vorschau `x-draft` ohne Nummer |
| POST | `/erp/orders/{nr}/money/cancel/preview` · `/cancel` | Büro · Admin | Storno: `reason`, `fee` (`text`, `net`, `tax_code`) optional. Vorschau zeigt die Papiere |
| POST | `/erp/orders/{nr}/money/refunds` | Büro · Admin | Rückzahlung: `amount`, `day`, `method` (ohne `online`), `payee`, `reference` |
| POST | `/erp/orders/{nr}/money/reminder/preview` · `/reminder` | wie «Rechnung stellen» | Mahnung zu `invoice`; die Stufe ergibt sich |
| PUT | `/erp/orders/{nr}/money/currency` | wie Positionen | `currency` CHF · EUR, bis zum ersten Papier (E5b) |
| PUT | `/erp/orders/{nr}/money/abroad` | wie Positionen | `incoterm`, `place`, `assembly_abroad`, `confirm` (E5b) |
| GET · POST | `/erp/money/fx-rates` | Personal · Admin | Kurse lesen · eintragen (E5b) |
| POST | `/payments/webhook` | Signatur | neu `charge.refunded` → `refund` / `online`, je Erstattung einmal |

Positionen (`POST/PATCH …/lines`) bekommen `hs_code`, `origin`, `value` (E5b). Senden: `POST /erp/messages` mit
`credit` · `cancel` · `reminder` in derselben Form wie `invoice` (`paper_for_mail` wie E4; Vorschau zieht keine
Nummer). `GET …/money` liefert je Rechnung `credit_left`, `may_credit`/`credit_why`, `reminder` (nächste Stufe, ab
wann, `may_remind`/`remind_why`), dazu `may_cancel`/`cancel_why`, `may_refund`, `keepable`, `cancelled`,
`currency_why` – jede Handlung mit `can` und Satz (R84).

## Papiere

Kopf wie heute: Wort, «Nr. … | Datum», darunter der rote Faden (`a4.Doc.refs`, mit `a4.SEP`/`joined`, nie «·»).

| Papier | Faden | Angaben | Inhalt | Zahlteil |
|---|---|---|---|---|
| **Gutschrift** | Auftrag · Rechnung `<Nr>` | «Rechnung vom» (Datum der Originalrechnung) · Grund | je Position Menge, Text, Preis, Betrag – bzw. je Satz eine Zeile «Gutschrift zu Satz …»; Netto, MWST je Satz, «Gutschrift total»; Pflichtsätze der Codes | keiner |
| **Rechnung Stornogebühr** | Auftrag · Offerte (falls angenommen) | Leistungsdatum, Zahlbar bis | eine Zeile, Steuer, Total | QR wie jede Rechnung |
| **Mahnung** (Wort der Stufe) | Auftrag · Rechnung `<Nr>` | **gross: «Rechnung <Nr> vom <Datum>»**, «Fällig seit», «Offen», «Neue Frist» | Brief: der Satz der Stufe (`letter`) | QR über den offenen Betrag, Referenz der Rechnung |
| **Proforma-Rechnung** (E5b) | Auftrag · Offerte | Incoterm mit Ort, Leistungsdatum | Positionen mit Zolltarifnummer und Ursprung, Wert je Einheit; Grund (Muster · Garantie · Geschenk); «Wert für Zollzwecke» | keiner |
| **Rechnung in EUR / Export** (E5b) | wie E2/E4 | dazu Incoterm mit Ort | Positionen mit Zolltarifnummer und Ursprung; Pflichtsatz «Steuerfreie Ausfuhrlieferung»; Kurs-Zeile, «MWST in CHF» (W5) | QR in EUR |

Name des Dokuments «<Wort> <Nr> <Name>» wie heute; die Mahnung «Zahlungserinnerung <Nr> <Name>».

## Mail

Betreff immer «<Wort> <Nr>» (`sending.paper_subject`), Wort und Nummer des Papiers. Sätze (Bibliothek
`voucher.PAPERS`/`REMINDER_LEADS`, geprüft und angepasst – Daten ausgeschrieben, `clock.written`):

- **Gutschrift:** «Gerne schicken wir Ihnen die Gutschrift über {amount} zu unserer Rechnung {invoice}.» + je
  nach Saldo: «Sie mindert den offenen Betrag auf {open}.» · «Was Sie zu viel bezahlt haben, überweisen wir Ihnen
  zurück.» · nichts. Die alte Zeile «Was Sie schon bezahlt haben, bekommen Sie zurück» gilt nicht immer – sie fällt.
- **Storno:** eine Mail mit allen Papieren (Gutschriften, Rechnung Stornogebühr), Betreff = das erste Papier;
  Satz «Wie besprochen haben wir den Auftrag storniert. Die Gutschrift liegt bei{fee}.»
- **Mahnung:** `REMINDER_LEADS` mit Rechnungsnummer: «Kann passieren: Unsere Rechnung {invoice} über {amount} war
  am {due} fällig …» (Stufe 1), entsprechend Stufe 2 und 3 – `{invoice}` wird eingefügt, «10 Tage» bleibt
  (= `REMIND_DAYS`). Betreff «Zahlungserinnerung 100000310».
- **Proforma:** `voucher.PROFORMA.lead` («… für den Zoll. Bezahlen müssen Sie nichts.»).

## Aufgaben (`tasks.SOURCES`)

| Schlüssel | Wann | Ort | Kompetenz | Datum | Weg weg |
|---|---|---|---|---|---|
| `money-due:<Beleg>` (heute «fällig») | wird **«mahnen»**: eine Rechnung kann die nächste Stufe bekommen | Auftrag, «Geld» | Büro | ab-Datum der nächsten Stufe | Mahnung gestellt (bis zur nächsten Frist) oder offen ≤ 0.05 |
| `money-collect:<Rechnungsnr>` | Frist der Stufe 3 vorbei, noch offen | Auftrag | Büro | Frist + 1 | Dokument im Feld `money.collection` oder beglichen |
| `money-refund:<Beleg>` | überzahlt aus Gutschrift (Z3: nicht behaltbar) | Auftrag | Büro | Tag der Gutschrift | Rückzahlung gebucht |
| `money-export:<Rechnungsnr>` (E5b) | Export gestellt, Nachweis fehlt | Auftrag | Büro | Rechnungsdatum | Dokument liegt (A5) |
| `money-abroad:<Beleg>` (E5b) | DDP oder Montage bestätigt | Auftrag | Admin-Recht | Tag der Bestätigung | Dokument `money.vat_abroad` |
| `money-gift:<Partei>:<Jahr>` (E5b) | Geschenke > CHF 500 | Person | Büro | Tag des Papiers, das die Grenze überschreitet | Dokument `money.own_use` |
| `money-rate:<Währung>:<Monat>` (E5b) | ein Papier braucht den Kurs | eigene Gesellschaft | Admin-Recht | 1. des Monats | Kurs eingetragen |

Jede Quelle ist EINE Abfrage ohne Altersfilter.

## Oberfläche (Abschnitt «Geld» am Auftrag)

- **Kopf:** Saldo und Zustand wie E3; bei Fremdwährung «EUR» am Betrag und die Kurs-Zeile. Storniert: Etikett
  «storniert» und der Satz oben am Auftrag (S3).
- **Währung** (E5b): Segment «CHF · EUR» über den Positionen, nur bis zum ersten Papier; danach Text.
- **Ausland** (E5b): sobald eine Export-Position da ist, ein Block «Ausland»: Incoterm (Suchblatt, 11 Werte – R82),
  Ort, Schalter «Montage im Ausland»; DDP oder Montage öffnet den Bestätigungssatz mit Knopf «Bestätigen». An der
  Position: Zolltarifnummer, Ursprung, bei Preis 0 «Wert».
- **Je Rechnung in der Liste** leise Knöpfe: «Gutschrift» (wenn `may_credit`), «Zahlungserinnerung» / «2. Mahnung» /
  «Letzte Mahnung» (wenn fällig; sonst grau mit «ab 14. März»), Nachweis «Ausfuhrnachweis ablegen» (öffnet den
  Entwurf im Feld).
- **Gutschrift-Dialog:** Segment «Ganze Rechnung · Je Position · Betrag je Satz»; je Position Menge **oder** Betrag
  (der Rest steht daneben); Grund mit Vorschlägen; «Vorschau» → «Freigeben» bzw. «Freigeben und senden» (Eingabe an
  der Partei mit dem Papier).
- **«Auftrag stornieren»** leise unten (nie der rote Hauptknopf, R79); Dialog: Grund, Schalter «Mit Stornogebühr»
  (Betrag, Text, Steuercode als Knöpfe), Vorschau aller Papiere, «Stornieren».
- **«Rückzahlung erfassen»** statt «Überzahlung behalten», wenn nichts behaltbar ist; bei Online-Zahlung nur der
  Satz (Z2).
- Andere offene Aufträge der Partei zeigen ab der 2. Mahnung den Hinweis (Entscheid 9).
- Keine `<select>`; jeder Knopf, der nicht geht, steht nicht da oder sagt seinen Satz (`can`/`why`).

## Invarianten (`tests/invariants.py`) mit Gegenprobe

- **I23 Gutschrift ≤ Rechnung**: je Rechnung und Code Σ Gutschriften (Netto und Steuer) ≤ ihre Zeile; je Position
  Σ `credit_lines` ≤ Menge bzw. Netto. *Gegenprobe:* Schranke im Dienst entfernt → zweite Gutschrift → rot.
- **I24 Gutschrift 1:1** (I18 erweitert): jede `credit` hat genau ein Papier im Feld `money.credit` und zeigt auf eine
  Rechnung desselben Belegs; das Papier ist nie abgelöst. *Gegenprobe:* `credits_id` auf fremden Beleg → rot.
- **I25 Saldo** (I19 erweitert um `credit`, `refund`, `fee`). *Gegenprobe:* `SIGN[refund] = −1` → rot.
- **I26 Storniert = alles gutgeschrieben**: je Beleg mit `cancellations` ist je Rechnung (ohne `fee`) und Code
  Σ Gutschriften = Zeile; danach keine Rechnung ausser `fee`. *Gegenprobe:* eine Anzahlung beim Storno ausgelassen → rot.
- **I27 Mahnstufen**: Stufe n ⇒ Stufe n−1 derselben Rechnung, und n am Tag nach der Frist von n−1 oder später;
  höchstens 3. *Gegenprobe:* Fristprüfung entfernt → rot.
- **I30 Minderungen ≤ gestellt** (im Bau dazu, E5a): je Beleg und Code Σ Gutschriften + Ausbuchungen (brutto, ohne
  gegengebuchte) ≤ Σ Rechnungen. *Gegenprobe:* Rest je Satz ohne Abzug der Ausbuchung → Storno nach voller
  Ausbuchung schreibt noch einmal gut → rot.
- **I31 Rückzahlungen ≤ Zahlungen** (im Bau dazu, E5a): je Beleg Σ Rückzahlungen ≤ Σ Zahlungen und Quittungen.
- **I32 Gutschrift zur Quittung** (E5 Runde 2, A2): eine Rückzahlung mit `credits_id` zeigt auf eine Zahlung mit
  Quittung desselben Belegs und hat ihr Papier im Feld `money.credit`; je Quittung und Satz Σ Rückzahlungen ≤ ihre
  Zeile; eine Rückzahlung vor jeder Rechnung an einem Beleg mit Quittung hat Papier. I24 lässt im Feld
  `money.credit` auch diese Papiere zu.
  *Gegenprobe:* Schranke «nur was eingegangen ist» entfernt → rot.
- **I28 Ausfuhrnachweis verschwindet nie still** (E5b): jede Rechnung mit Export-Zeilen ohne Dokument im Feld hat
  ihre Aufgabe. *Gegenprobe:* der alte Vorfilter (> 120 Tage, keine Geldzeile) → rot (Befund 3).
- **I29 Kurs** (E5b): jede Rechnung/Quittung in Fremdwährung trägt den Kurs ihres Monats aus `fx_rates` zum
  Zeitpunkt der Freigabe; jede Gutschrift den Kurs ihrer Rechnung. *Gegenprobe:* Gutschrift mit Tageskurs → rot.
- Webhook `charge.refunded` zweimal → eine Rückzahlung (eindeutige Referenz). Karte nie von Hand (`online`).

## MWST-Soll – neue Fälle (`mwst_soll.md` + `.json`, die Gutschrift- und Mahnfälle wandern von `alt.py` nach `neu.py`)

| Fall | Eingabe | Erwartet |
|---|---|---|
| `gutschrift_teil_position` | Rechnung 3 × 320.00 (8.1) + 2 × 45.50 (2.6) = 960.00/77.76 + 91.00/2.37 = 1131.13; Gutschrift Position 1, Menge 1 | 8.1: 320.00 / 25.92 → 345.92; offen 785.21 / teilweise gemindert |
| `gutschrift_rundung_rest` | Rechnung 2 × 0.55 (8.1) = 1.10 / 0.09; Gutschrift 1 Stück, dann noch 1 Stück | erste 0.55 / 0.04; zweite 0.55 / **0.05** (Rest), Σ = 1.10 / 0.09 |
| `gutschrift_nie_mehr` | wie `teil_position`, danach Gutschrift Position 1, Menge 3 | abgewiesen, Rest «2 Stück, 640.00 netto zu 8.1 %» |
| `storno_nach_anzahlung` | Total 10'000.00 netto (8.1) = 10'810.00; Anzahlung 30 % = 3'243.00 (3'000.00 / 243.00), bezahlt; Storno mit Gebühr 500.00 (8.1) | Gutschrift 3'000.00 / 243.00; Gebühr 500.00 / 40.50 = 540.50; offen −2'702.50 / überzahlt; Rückzahlung 2'702.50 → 0.00 / beglichen |
| `gutschrift_ganze_rechnung` (bestehend) | wie heute | bleibt; «Nach Erstatten» = Rückzahlung 500.00 |
| `gutschrift_rest_je_satz` (bestehend) | wie heute | im Neubau: offen = 318.80 − 54.05 − 264.75 = 0.00 / beglichen (die frühere Gutschrift gehört zum Beleg – die Fussnote * entfällt) |
| `export_eur` | Ware DE, EUR, 3 × 299.95, Kurs 0.9400 (März) | Export 0 %: 899.85 EUR / 0.00; CHF-Gegenwert 845.86; Pflichtsatz; Ausfuhrnachweis erwartet |
| `eur_mit_mwst` | Dienstleistung, Sitz CH, Beleg EUR (gewählt), 1 × 1000.00 (8.1), Kurs 0.9400 | 1000.00 / 81.00 EUR; «MWST in CHF» 76.14 (81.00 × 0.94) |
| `proforma_zollwert` | Ware DE, 2 × 0.00 Grund «Muster», Wert 150.00 je Stück, CHF | Total 0.00; «Wert für Zollzwecke» 300.00; Geldereignis ohne Zeilen; kein Zahlteil |
| `zahlung_eur_bank_chf` | Rechnung 899.85 EUR (Kurs 0.94); Zahlung 899.85 EUR, gutgeschrieben CHF 838.12 | Saldo 0.00 EUR / beglichen; Kurs der Zahlung 0.931400, Quelle «Bank»; keine Kursdifferenz im ERP |
| `mahnung_zweite_stufe` (angepasst) | Stufe 1 vor 3 Tagen | Stufe 2 ab Frist + 1 = in 7 Tagen (unverändert); vorher `remind_why` mit Datum |

## Was mit E5 fällt (heute «kommt mit E5»)

- `domain/money.LATER_E5`, `CODES[...].closed` für `export` (E5b), `currency_problem` (E5b → W2), der Satz in
  `schemas/money.LineIn.tax_code` («Ware ins Ausland kommt mit E5») und «Preis … NETTO in CHF» (→ «in der Währung
  des Belegs»).
- `services/money.voucher_of`: Währung aus der Gesellschaft → aus der Rechnungsanschrift (W1).
- Sätze «korrigiert wird mit einer Gutschrift (E5)» in `services/invoices` (`_common_problem`, `_frozen`) und
  `services/money` (Positionen nach Rechnung) – die Gutschrift gibt es dann; der Satz nennt den Knopf.
- `services/payments.reverse_problem` («erstattet wird über den Zahlungsdienst (E5)») → Z2; `_due_tasks` → «mahnen».
- `services/stripe_pay`: Webhook `charge.refunded`.
- `domain/log` Kommentar «Storno E5».
- `tests/money_cases/neu.py`: Gutschrift und Mahnung rechnet der neue Kern; `alt.py` nur noch Lieferantenrechnung (E6).

## Rechte

Gutschrift, Storno, Rückzahlung: Regel `money.payment` (Büro · Admin) – Geld wird gemindert bzw. geht hinaus. Mahnung:
wie «Rechnung stellen». Kurse: Admin. Auslandsangaben: wie Positionen; Bestätigung DDP/Montage: Büro · Admin.
**Zu zweit, wenn Geld hinausgeht (R69)** gilt für die Rückzahlung erst mit E7/E9 – bis dahin hält das Log, wer.

## Zielkonflikte (offen gezeigt)

- **Robust gegen einfach – Gutschrift je Position:** eine Tabelle mehr (`credit_lines`) gegen das Risiko doppelter
  Gutschrift. Gewählt: robust.
- **Günstig gegen sicher – Stripe:** Erstattung von Hand im Dashboard (kein Code, aber ein Schritt ausserhalb des ERP)
  statt API aus dem ERP. Gewählt: von Hand, das ERP bucht per Webhook – nichts geht doppelt, nichts still verloren.
- **Einfach gegen vollständig – Kurs:** von Hand (12× im Jahr) statt automatisch. Gewählt: von Hand mit Aufgabe.
- **Kunde gegen Geld – Mahnung:** keine Gebühr und kein Zins schont die Beziehung, kostet den Zins der Verspätung.
  Gewählt: keine (bis die AGB etwas anderes vereinbaren).
- **Umfang gegen Termin:** E5 in einem Stück 8.5–9.5 AT; geteilt kann E5a vor den Antworten des Treuhänders live.
- **Ein Weg gegen ein sauberes Journal – Proforma:** ein Geldereignis über 0 im Journal statt eines Sonderwegs.
  Gewählt: ein Weg (TH4).

## Entscheide des Inhabers (20.12.2026)

- E5 wird geteilt: **E5a** «Korrigieren und mahnen» zuerst, **E5b** «Ausland» danach (wartet teils auf TH1–TH10).
- Mahnung **ohne Gebühr und ohne Verzugszins** (Entscheid 8).
- Kurs **von Hand, je Monat, nur EUR** (Entscheid 11).
- **EUR-Zahlungen gehen auf das CHF-Konto** (W7); die Kursdifferenz bucht die Buchhaltung (Fall 82).

## Im Bau entschieden (E5a, 20.12.2026)

Wo dieses Soll dem Code oder sich selbst widersprach, gilt «einfach und robust»:

- **Mahnfrist und nächste Stufe:** jede Mahnung setzt die Frist «ihr Tag + 10»; die nächste Stufe geht ab dem Tag
  **nach** dieser Frist (wie Stufe 1 ab dem Tag nach «Zahlbar bis», M2). `mahnung_zweite_stufe` (gemahnt vor 3
  Tagen) ergibt darum «in 8 Tagen», nicht 7 – die Zeile oben («Frist + 1 = in 7 Tagen») rechnete falsch.
- **Aufgabe «mahnen»** (`money-due:<Beleg>`) steht erst, wenn die nächste Stufe **heute** gehen kann (Datum = ihr
  ab-Tag); vorher sagt `remind_why` das Datum. So ist jede Aufgabe eine, die man sofort lösen kann.
- **Lieferstopp-Hinweis** an jedem anderen Auftrag der Partei mit offener Rechnung ab der 2. Mahnung – ein Auftrag
  ohne Beleg zählt mit (Entscheid 9: Hinweis, keine Aufgabe).
- **Der Satz der Mahnung** (`REMINDER_LEADS` mit `{invoice}`) steht auf dem Papier und als `reminder.lead` in der
  Antwort; die Mail füllt ihn nicht selbst ein – die Oberfläche legt ihn in die Eingabe (der Mensch sendet, M5).
- **Ein Storno braucht einen Beleg** am Auftrag (ohne Positionen gibt es nichts zu stornieren, `cancel_why`).
- **Stornogebühr – Rechtsgrund Pflicht, ohne Vorbelegung** (E5 Runde 2, A1, ersetzt «ohne `tax_code` der erste
  Code»): `fee.kind` `remuneration` (Entgelt – Entschädigung für erbrachte Arbeit / einvernehmliche Auflösung, mit
  einem Steuercode einer Leistung, Pflicht) · `damages` (Schadenersatz – Annullierungsentschädigung nach AGB /
  Reugeld, MWSTG Art. 18 Abs. 2 Bst. i, MWST-Info 04 Ziff. 3.8): eigener Code **`damages`** «Nicht steuerbar
  (Schadenersatz)» in `domain/money.CODES` (`taxable=False`, Satz 0, nie an einer Position), auf dem Papier keine
  Zeile Netto/MWST, nur der Satz «Annullierungsentschädigung, nicht der MWST unterliegend». Regel
  `money.fee_problem` ↔ `assert_fee`, Abweisung an `fee.kind` · `fee.tax_code` · `fee.net`; der Grund steht am
  Storno (`cancellations.fee_kind`, Migration 223). MWST-Soll `storno_schadenersatz`. Die Rechnung der Gebühr
  trägt den Faden wie jede Rechnung.
- **Gutschrift zur Quittung** (E5 Runde 2, A2): eine Rückzahlung **vor jeder Rechnung** korrigiert die Quittung
  einer Vorauszahlung – die Rückzahlung selbst trägt das Papier «Gutschrift» mit der ersten Zeile «Gutschrift zur
  Quittung <Nr> vom <Datum>», Netto und Steuer je Satz (anteilig wie die Quittung, ihr ganzer Rest genau), Faden
  «Auftrag | Quittung», Feld `money.credit`, und zeigt mit `credits_id` auf die Zahlung (Migration 223: ein
  `credits_id` an `credit` oder `refund`, eine Rückzahlung hat genau dann ein Papier). **Kein eigenes
  Geldereignis `credit`**: es würde den Saldo doppelt mindern, die Zeilen der Rückzahlung tragen die Steuer schon.
  Mehrere Quittungen: die jüngste zuerst, keine über ihren Rest (`payments.receipt_left`); eine spätere Rechnung
  rechnet nur den Rest der Quittung an. Die Rückzahlung mit Papier wird nicht gegengebucht. Nach einer Rechnung
  (Gutschrift, doppelte Zahlung) bleibt sie ohne Papier. Invarianten I24 (erweitert) und **I32**.
- **Rückzahlung über den Webhook** wird auch gebucht, wenn das ERP keine Überzahlung sieht (die Erstattung ist
  im Dashboard schon geschehen – das ERP hält fest, was ist; der Saldo zeigt dann «offen» und I25 stimmt).
- **Behalten** (`keepable`) ist an einem stornierten Beleg 0 – zu viel Bezahltes geht zurück (Z3).
- **Der Rest einer Position** nennt das Zeichen der Einheit («2 Stk»), wie die Position selbst.
- **I25** ist als Erweiterung von **I19** gebaut (Schlüssel `I19`: der Saldo jedes Belegs, auch mit Gutschrift,
  Rückzahlung, Gebühr und Storno) – eine Prüfung, nicht zwei.
- **Ausbuchung mindert wie eine Gutschrift** (Prüfung 20.12.2026): der Rest je Satz einer Rechnung zieht die
  Ausbuchungen des Belegs ab (`money.writeoff_left`, die jüngste Rechnung zuerst, Netto und Steuer für sich); eine
  gegengebuchte Ausbuchung gibt ihn wieder frei. Ein Storno nach voller Ausbuchung schreibt nur gut, was übrig ist
  (oft nichts); eine ausgebuchte Rechnung lässt keine Gutschrift mehr zu («ganz gutgeschrieben bzw. ausgebucht»).
  An einem stornierten Beleg ist eine Ausbuchung nicht mehr gegenzubuchen (sonst entstünde wieder ein Rest, den
  niemand stellen darf). Invarianten I30 und I31.
- **Rückzahlbar** ist höchstens min(−offen, bezahlt − zurückbezahlt − behalten) (`money.refundable`) – nie Geld,
  das nicht hereinkam (eine Gutschrift auf eine unbezahlte Rechnung macht den Saldo negativ, aber nichts
  rückzahlbar). Dieselbe Zahl für die Aufgabe `money-refund`, `refund_amount` und die Schranke der Route.
- **Z2 von Hand nur, was nicht online kam** (`money.refund_by_hand`): solange der Teil der Überzahlung, der mit
  Karte kam, nicht erstattet ist, ist er nur im Zahlungsdienst zu erstatten; `may_refund` steht erst für den Rest,
  der darüber hinausgeht, sonst nur `refund_note` «… kam online mit Karte – …». Meldet der Zahlungsdienst eine
  gebuchte Erstattung später als `failed`/`canceled`, bucht das ERP nichts zurück und meldet einen Fehler
  (`report.error`) – ein Mensch klärt es.
- **Kein Geld neben einem Storno**: Zahlung (`payments.record`) und Position (`money.add_line`) nehmen die Sperre
  des Journals vor der Prüfung «storniert» – dieselbe, unter der der Storno läuft; was danach kommt, sieht ihn.
- **Ein Grund, eine Regel**: `money.reason_problem` ↔ `assert_reason` für Gutschrift, Storno und Ausbuchung.
  Eine Rückzahlung ≤ 0: «Eine Rückzahlung ist grösser als 0.»
- **Abweisung am Feld als Pfad**: `lines.<i>.quantity` · `lines.<i>.net` · `lines.<i>` · `rates.<i>.gross` ·
  `rates.<i>.code`; die Oberfläche schreibt sie an die Zeile bzw. den Satz.
- **Stand einer Rechnung** kommt vom Server (`IssuedOut.state`: überfällig · offen · beglichen · gutgeschrieben,
  `money.INVOICE_STATES`, generiert nach `lib/vocab`); die Oberfläche rechnet keine Toleranz.
- **Zahlungsbefehl** (Betreibung, nur das Dokument): nach der 3. Mahnung, sobald ihre Frist um ist und noch etwas
  offen ist (`money.collect_due`, dieselbe Regel wie die Aufgabe), steht an der Rechnung «Zahlungsbefehl ablegen»
  (`may_collect`) – der Entwurf im Feld `money.collection`, Teil `money:collect-<Nr>`.
- **Der Satz der Mail** einer Gutschrift kommt vom Server (`lead` der Vorschau, `money.credit_lead`): «… Sie mindert
  den offenen Betrag auf CHF x.» · «Was Sie zu viel bezahlt haben, überweisen wir Ihnen zurück.» · nichts; der
  eines Storno nennt, was beiliegt (`money.storno_lead`, `{papers}`). «Stornieren und senden» steht nur, wenn ein
  Papier entsteht (eine Gutschrift – `MoneyOut.cancel_credits` – oder die Stornogebühr).
- **MWST-Soll:** `gutschrift_nie_unter_null` wird **abgewiesen** (das Tor lässt keine Gutschrift über die Rechnung
  zu, der Satz nennt den Rest); `gutschrift_ganze_rechnung` nach der Rückzahlung «beglichen» statt «storniert» –
  storniert ist eine Stufe des Belegs (`cancelled`), kein Zustand des Saldos.

## Im Bau entschieden (E5 Runde 2 G «Ort der Leistung», 20.12.2026)

Soll: `mwst-ort-und-codes.md` und `e5-runde2-entscheide.md` §G/§H; Stand in `PROCESS_CORE.md`.

- **Ware ins Ausland ist offen** (bisher «kommt mit E5»): Code `export` aus der Entscheidungstabelle
  (`domain/vat_place.decide`), A5 als Feld `money.export_proof` am **Auftrag** (nicht je Rechnung) und Aufgabe
  `money-export-proof:<Auftrag>` ohne Altersfilter – I28 gilt damit je Auftrag. Keine Umbuchung auf 8.1 %.
- **Montage im Ausland** ist eine Pflichtwahl ohne Vorgabe am Beleg (`vouchers.assembly`), DDP eine
  Lieferbedingung (`vouchers.incoterm`): DDP nach DE/AT und Privatkunden mit Lieferung im Ausland halten an
  (Aufgabe `money-register`, nur Admin – Inhaber H3). Privat FR/IT mit Lieferung im Ausland hält **nicht** an
  (H3 nennt DE/AT) – vom Treuhänder zu prüfen.
- **Stornogebühr**: «Schadenersatz» heisst jetzt «Annullierungsentschädigung (AGB Ziff. 12.2)», ohne Vermerk, nur
  mit der Klausel in den AGB der angenommenen Offerte (H1); die Vergütung trägt den Code der Leistung des
  Auftrags (`credits.fee_codes`). Mahngebühr bleibt in AGB Ziff. 6, das ERP mahnt ohne Gebühr (H2).
- **Beherbergung** (3.8 %) bleibt wählbar (das Soll sagt «nicht angeboten»): bestehende Positionen und Tests
  tragen sie; Entfernen ist ein eigener Entscheid.
- **Geschenke > 500** nicht gebaut (kein Einstand vor E8) – `docs/backlog.md`.

## Nicht in E5

Buchhaltung (Kontierung, Kursdifferenz, Eigenverbrauch als Buchung, MWST-Abrechnung) · Lieferantenrechnung und
Gutschrift eines Lieferanten (E6) · Verrechnung eines Guthabens mit einer anderen Rechnung (`Verrechnung`, später) ·
Zahlungsdatei für Rückzahlungen (pain.001, E7) · zu zweit ab CHF 500 (E7/E9) · Artikel, Einstand, Gewicht (E8) ·
Eigentum zurück nach Rücktritt (Fall 54, E9) · Lieferstopp als Aufgabe und Miete (E15) · Währungen ausser CHF und EUR ·
Ursprungserklärung/EUR.1, Ausfuhrdeklaration aus dem ERP (Passar) · Mahngebühren, Verzugszins, Betreibung aus dem ERP
(nur das Dokument) · Storno zurücknehmen · Gutschrift einer Proforma · automatische Kurse.

## Offene Fragen an den Treuhänder (auch `docs/backlog.md`)

TH1 Teilgutschrift: Satz der Originalrechnung, Steuerpunkt = Tag der Gutschrift – richtig? · TH2 Stornogebühr:
Entgelt (8.1 %) oder Schadenersatz ohne Entgelt – und hängt es davon ab, ob schon gearbeitet wurde? · TH3
Rückzahlung einer Vorauszahlung (Quittung): Steuerkorrektur am Tag der Rückzahlung, je Satz verteilt? · TH4
Proforma: Geldereignis über 0 im Journal zulässig; wie die Ausfuhr ohne Entgelt deklarieren? · TH5 Geschenk über
CHF 500: Bemessung, Geschenk ins Ausland, Buchung · TH6 Montage im Ausland: Code «Export» oder «Lieferung im
Ausland»; Registrierung im Zielland; DDP: wer schuldet die Einfuhrsteuer · TH7 Fremdwährung: welcher Monatskurs
(Monat des Steuerpunkts?), CHF-Steuer = Steuer × Kurs gerundet, MWST in CHF auf dem Papier Pflicht? · TH8
Gutschrift in Fremdwährung zum Kurs der Originalrechnung · TH9 Kursdifferenz einer Zahlung erst in der Buchhaltung –
genügt der Kurs an der Zahlung? · TH10 Ausfuhrnachweis: welche Form, bis wann, was nach Ablauf.
