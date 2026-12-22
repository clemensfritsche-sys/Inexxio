# Runde B – Backlog (22.12.2026)

Stand: develop 1a67c3b9 (Migration 242), Produktion origin/main b0459591 (Migration 231). Nur gelesen; keine Tests gelaufen, kein Browser.
Am Tisch: Architektur, Betriebsleitung, Büro/Verkauf, QM, Sicherheit/Datenschutz, UX, Betrieb (Kosten).
Pfade: B = `backend/app`, F = `frontend/src`. Aufwand in Stunden mit Test, geschätzt.
«Nicht geprüft» steht dort, wo der Code es nicht zeigt (Dashboards, Cloud-Einstellungen).

## Kurz
- Das Backlog hat rund 60 Einträge. Etwa die Hälfte ist gebaut, überholt oder betrifft den alten Kern: streichen.
- **Eine Frist:** AGB-Knopf vor dem 1.1.2027 auf Produktion (der Stand dort ist E6-3; es braucht also einen Release).
- **Schwerster Befund:** Links im Verlauf. Wer im ERP liest, kann abgemeldet «als Kunde» zusagen oder unterschreiben. Dieselbe Lücke hat der Newsletter-Link.
- **Fünf neue Funde:** ein stornierter Auftrag heisst «Abgeschlossen» | ein fertiger Auftrag ohne «Fertig bis» oder ohne Offerte bekommt keine Aufgabe «Schlussrechnung» | der Newsletter-Bestätigungslink steht ebenso im Verlauf | Drops sind auf Produktion schon fällig | U11 (Prod-Sicherung) heisst «bei Go-live», live ist sie seit 23.11.2026.
- Paket «jetzt bauen»: 16 Punkte, rund 25 h. Entscheide des Inhabers: 3.

---

## 1. Schwerpunkte

### S1 Dokument-Links im Klartext im Verlauf – jetzt bauen, 4 h
1. **Tatsache.** Der Text der Mail enthält «Offerte ansehen: https://…/dokument?t=<Schlüssel>» (`B/services/mail_layout.py:211 _content_text`, gespeichert in `outbox.build`). Der Schlüssel hat 32 Zeichen und läuft nie ab. `mail_link.acting` (`:124`): angemeldet handelt man als man selbst, ohne Anmeldung als die eine Empfängerin (ausser bei Vertraulichem). `offers.accept_by_link` (`:488`) nimmt jeden getippten Namen.
2. **Wo der Link heute lesbar ist**

| Stelle | Code | Link da? |
|---|---|---|
| Verlauf im ERP (Text, Zitat, Signatur, klickbar) | `communication._out` 725–755, F `communication/timeline.tsx` `linkify` | ja |
| KI im «+», `history` über MCP | `ai_tools.entry_line` 137–150 | ja |
| MCP und KI «abrufen» | dieselbe Route `/erp/history` | ja |
| Vorschläge aus Mails | `follow._content` 102–113 (Antwort mit Zitat, Weiterleitung) | ja, wenn das Zitat Klartext ist |
| Im Wissen suchen | `memory._NOTES` | nur, wenn jemand den Link in eine Notiz kopiert |
| Vorschau der Mail | `communication.preview` | Schlüssel wird zurückgerollt, gilt nie |
| Suche im Feed | liest keinen Mail-Text | nein |
| Log | Spalte `token` geheim, aber `messages.body` und `html` im Klartext; Verlauf blendet sie aus (`history.HIDDEN`) | nur mit Datenbankzugang |
| Gmail «Gesendet» | ausserhalb | nur mit Zugang zum Postfach |
| Newsletter-Bitte (Knopf «bestätigen») | `newsletter._ask` 203, `inquiry` 172 | ja – Personal könnte eine Einwilligung bestätigen |

3. **Bester Grund für heute.** Im Verlauf steht Wort für Wort, was hinausging. Der Text wird auch gebraucht: «Neu senden» schickt genau ihn (`mailbox._mime` ab 966).
4. **Gegenrede.** Sicherheit: Eine Zusage «vom Kunden» muss vom Kunden sein, sonst ist sie als Beweis wertlos. Dasselbe gilt für die Einwilligung. Büro: Ich will nur das Papier sehen, das geht im ERP. Architektur: Den gespeicherten Text ändern hiesse eine Migration und ein kaputtes «Neu senden».
5. **Urteil: Fehler. Lösung an der Ausgabe, nicht am Speicher.** Der Entscheid im Backlog («verliert auch der gespeicherte Text den Link?») ist damit beantwortet: nein.
   - Eine Funktion `mail_link.without_link(text)`: ersetzt die ganze Adresse durch nichts, der Name des Knopfs bleibt («Offerte ansehen»). Muster `dokument(?|%3F)t(=|%3D)…` samt Hülle (Outlook-Safelink) und `…/newsletter/confirm?t=…`, `…/unsubscribe?t=…`. Vorbild: `login_link.without_code`.
   - Aufrufe: `communication._out` (Text, Zitat, Signatur), `follow._content`, der Text in `memory`. Damit sind ERP, «+» und MCP gedeckt, auch der Altbestand.
   - Das Papier steht an der Mail als «Betrifft» mit Nummer; ein Klick öffnet es im ERP.
   - Zweite Hürde, klein: Wer als Personal **angemeldet** ist, kann auf `/dokument` nicht zusagen, ablehnen oder für jemand anderen unterschreiben; der Satz verweist auf «Zusage erfassen». Der eigene Unterschriftsblock bleibt. Vorher prüfen: Personal, das privat bestellt, muss seine eigene Offerte annehmen können (Bedingung: Person ≠ Partei).
   - Tests: Verlauf, KI-Zeile, MCP, Zitat, Safelink, Altbestand; Gegenprobe «Neu senden enthält den Link».
6. **Bleibt bewusst:** Leitet der Kunde die Mail selbst weiter, handelt, wer den Link hat. Das ist der Sinn eines Links ohne Konto. Dafür steht der getippte Name und der Zeitpunkt da.

### S2 AGB veraltet, kein Knopf – jetzt bauen, 1 h, Frist 1.1.2027
1. **Tatsache.** F `components/erp/legal-texts.tsx` zeigt «Aus Vorlage übernehmen» nur bei leerem Feld. Die Aufgabe kommt trotzdem (`tasks._companies` 239–243, `legal.outdated`). Die Vorlage `agb/2027-01-01.md` gilt ab 1.1.2027.
2. **Grund.** Ein Klick soll eigene, verhandelte AGB nicht überschreiben.
3. **Gegenrede.** Büro: Eine Aufgabe ohne Knopf ist eine Sackgasse. Der Server kann es schon (`legal.from_template` löst das alte Papier ab).
4. **Urteil: Fehler.** Knopf «Neue Vorlage vom 01.01.2027 übernehmen», gezeigt genau dann, wenn `legal.outdated` ein Datum nennt; der Server gibt es je Art mit. Nichts Neues am Schreiben. Notlösung ohne Bau: das neue Papier von Hand im Feld ablegen.

### S3 «Abgeschlossen» vor der Rechnung – jetzt bauen, 2 h (+ 1 h Aufgabe)
1. **Tatsache.** `planning.closed` (`:193`) = storniert oder Arbeit und Schluss fertig. Geld zählt nicht. Das Etikett «Abgeschlossen» steht in F `order/order-detail.tsx:114`. **Neu:** auch ein stornierter Auftrag heisst so.
2. **Grund.** Für «Fertig bis» und Kosten ist die Arbeit das richtige Mass. «Abgeschlossen» heisst auch der Schluss am Stück.
3. **Gegenrede.** Büro: Wer «Abgeschlossen» liest, stellt keine Rechnung mehr. Betriebsleitung: Für die Halle ist er wirklich fertig.
4. **Urteil: Fehler im Wort.** `closed` bleibt für Frist und Kosten. Der Server gibt ein Wort: «Storniert» | «Fertig, Rechnung offen» | «Fertig, Zahlung offen» | «Abgeschlossen» (bei «keine Rechnung» direkt).
5. **Dazu:** Die Aufgabe «Schlussrechnung stellen» (`offers._FINAL_SQL`) verlangt «Fertig bis» vorbei **und** eine Zusage oder Anzahlung. Ein fertiger Auftrag ohne Datum oder mit «Rechnung am Schluss» ohne Offerte bleibt still. Lösung: Aufgabe, sobald fertig, verrechenbar und ohne Schlussrechnung, 1 h. **Mit Runde A abstimmen**, dort nicht doppelt bauen.

### S4 Unterschrift der Konformitätserklärung ohne Aufgabe – jetzt bauen, 1 h
1. **Tatsache.** `finish_papers.conformity_of` kennt «wartet», `finish._tasks` hat dafür keine Aufgabe.
2. **Grund.** Eine Bitte um Unterschrift ist sonst eine Mail an die Person.
3. **Gegenrede.** QM: Ohne Unterschrift geht das Stück nicht hinaus; das Lager wartet, ohne zu wissen, dass niemand Bescheid weiss.
4. **Urteil: Lücke.** `conformity:<Dokument>`, nur für die Person mit dem offenen Block, am Papier bzw. am Schluss. Verallgemeinern auf jeden offenen Block nur, wenn Runde A es will.

### S5 Stripe: Zahlung ohne Beleg, Rückbuchung
1. **Tatsache.** Zahlung ohne Beleg: meldet sich heute als Fehler mit Mail (`stripe_pay._book` um 445). **Erledigt.** Rückbuchung (`charge.dispute.*`): «ignored».
2. **Grund.** Kam noch nie vor; wer das Stripe-Konto führt, bekommt vermutlich eine Mail von Stripe (nicht geprüft).
3. **Gegenrede.** Betrieb: Das Geld ist weg, das ERP sagt «bezahlt», und eine Frist läuft. Architektur: Automatisch buchen lohnt nicht.
4. **Urteil: jetzt melden, nicht buchen, 1 h.** `charge.dispute.created` und `.closed` → `report.error` mit Auftrag, Betrag, Frist. Endpunkt und `docs/stripe-setup.md` ergänzen (Inhaber im Dashboard).
5. **Grenze.** Eine verlorene Rückbuchung lässt sich heute nicht buchen: Online-Zahlungen werden nicht von Hand gegengebucht (`payments.reverse_problem:618`). Später, Auslöser: erste verlorene Rückbuchung.

### S6 Zahlung von Hand und Bankdatei doppelt – jetzt bauen, 3 h
1. **Tatsache.** Halb gelöst: Ist genau die Rechnung schon beglichen, sagt die Bankdatei «schon bezahlt» und bucht nichts. Doppelt bucht sie, wenn die Zahlung von Hand an der **älteren** Rechnung desselben Lieferanten gelandet ist, oder bei Teilbeträgen. `PaymentIn` (`B/schemas/money.py:393`) kennt keine Rechnung; `payments.record` kann `pays` schon.
2. **Grund.** «Älteste zuerst» ist die übliche Anrechnung.
3. **Gegenrede.** Büro: Ich zahle eine bestimmte Rechnung, nicht «den Lieferanten».
4. **Urteil: Fehler an der Wurzel beheben.** Im Dialog der Ausgaben die Rechnung wählen (vorbelegt: die der Aufgabe, sonst die älteste offene), 2 h. Dazu in der Vorschau der Bankdatei: gleicher Betrag, Zahlung von Hand ohne Bankreferenz, höchstens 7 Tage daneben → «vielleicht schon von Hand erfasst», nicht vorgewählt, 1 h. Nie still verwerfen.

### S7 Widerrufsfunktion EU – Entscheid des Inhabers
1. **Quelle (selbst gelesen).** Richtlinie (EU) 2023/2673, Art. 1 Ziff. 3 (neuer Art. 11a der RL 2011/83/EU): Wird ein Fernabsatzvertrag über eine Online-Benutzeroberfläche geschlossen, stellt das Unternehmen eine Funktion «Vertrag widerrufen» bereit, während der ganzen Frist, mit «Widerruf bestätigen» und sofortiger Eingangsbestätigung mit Inhalt, Datum und Uhrzeit. Anzuwenden ab 19.6.2026. Erwägungsgrund 37 nennt als Oberfläche «eine Website oder eine Anwendung». Text: http://publications.europa.eu/resource/celex/32023L2673
   Ausnahme: RL 2011/83/EU Art. 16 Bst. c, Waren nach Kundenspezifikation. Text: http://publications.europa.eu/resource/celex/02011L0083-20220528
2. **Bei uns.** «Offerte annehmen» auf `/dokument` ist eine Website. AGB Ziff. 12.3 geben Privaten aus EU und EWR schon ein Widerrufsrecht, aber nur per Brief oder E-Mail. Betroffen sind nur **Private** mit nicht massgefertigter Ware oder Arbeit. Eine Lieferung an Private im Ausland hält das ERP heute ohnehin an (`vat_place`, Registrierung); es bleiben Abholung und Arbeit bei uns.
   **Unsicher:** ob ein einzeln verhandelter Auftrag ein «für den Fernabsatz organisiertes Vertriebssystem» ist (Art. 2 Ziff. 7); wie DE und AT es umgesetzt haben (die deutsche Gesetzesseite war nicht erreichbar); ob es in Liechtenstein schon gilt.
3. **Gegenrede.** Sicherheit/Recht: Die Pflicht gilt seit einem halben Jahr. Betriebsleitung: Wie viele Private aus der EU nehmen online an? Vermutlich fast keine (nicht belegt).
4. **Varianten.** A nichts tun, Risiko tragen, 0 h. B Private mit Wohnsitz in EU oder EWR nehmen nicht per Link an; die Seite bittet um eine Antwort per E-Mail, das Büro erfasst die Zusage von Hand, 1.5 h. Das Widerrufsrecht bleibt, die Funktion braucht es dann nach dem Wortlaut nicht, weil der Vertrag nicht über eine Website zustande kommt (Lesart der Runde, nicht bestätigt). C die Funktion bauen, rund 5 h.
   **Empfehlung B.** C, wenn solche Aufträge regelmässig kommen oder das Sortiment (Shop) gebaut wird.

### S8 Anmelde-E-Mail durch den Admin – jetzt der einfache Teil, 1.5 h
1. **Tatsache.** Kein ERP-Weg (`policy.SELF_SERVICE`, `SelfOnly`).
2. **Grund.** Die Adresse ist der Schlüssel zum Konto. Wer sie ändert, übernimmt es.
3. **Gegenrede.** Büro: Meist ist es ein Tippfehler bei einer Person, die sich nie angemeldet hat. Dort gibt es gar kein Konto: `firebase_uid = mail:<adresse>` (`people.contact_uid`), Firebase ist nicht im Spiel (der Vorschlag im Backlog, das Admin SDK, ist unnötig).
4. **Urteil: teilen.** Ohne Anmeldekonto: Admin ändert E-Mail und Kennung zusammen, dieselbe Prüfung wie heute (`people.email_problem`), im Log. Mit Konto: weiter nur die Person selbst; der Satz am Feld sagt es. Später, Auslöser: jemand verliert sein Postfach und kommt nicht mehr hinein.

### S9 Website-Anfragen liest die KI nie – jetzt bauen, 1 h
1. **Tatsache.** `follow._CANDIDATES` (`follow.py:69–79`) verlangt `gmail_id IS NOT NULL`; `inquiry.record` (`:234`) schreibt ohne.
2. **Grund.** Die Bedingung hält eigene und interne Nachrichten draussen. Das tun aber schon `created_by IS NULL`, `inbound` und der Kanal der Gesellschaft.
3. **Gegenrede.** Kosten: ein kleiner Aufruf je Anfrage, bei rund vier Anfragen im Monat unter dem Deckel ohne Belang. Büro: Gerade die Anfragen brauchen Firma, Telefon und Auftrag.
4. **Urteil: Fehler.** Bedingung streichen. Dann liest die KI auch die Ablehnung einer Offerte über den Link (`offers.py:584–586`, gleiche Form). Das ist in Ordnung: sie kann den Storno vorbereiten, übernehmen tut ein Mensch. Gegentest: Interne, eigene und vertrauliche bleiben draussen.

### S10 Einfuhr nicht berichtigbar – jetzt bauen nach Runde T, 3 h
1. **Tatsache.** Nicht in `money.REVERSIBLE` (`:570`), und `import_problem` (`:1834`) verlangt Steuer > 0. Eine vertippte Einfuhr bleibt für immer in der Vorsteuer.
2. **Grund.** Eine Verfügung des BAZG ist ein amtliches Papier; man korrigiert sie nicht selbst.
3. **Gegenrede.** Büro: Vertippen kann ich mich trotzdem.
4. **Urteil: Lücke.** Derselbe Weg wie die Lieferantenrechnung (Gutschrift mit Minus und Grund): Einfuhr mit Minus und Grund, höchstens so viel wie gebucht; I36 und L12 nachziehen. Periode und Steuer bestätigt Runde T.

### S11 Proforma-Sackgasse – jetzt bauen, 1 h
1. **Tatsache.** Offerte über 0 mit Anzahlungsvorlage: `invoices.part_problem` sagt «das ganze Total schon gestellt», `money.work_problem` (`:835`) wartet auf die Anzahlung. Ausweg heute: Storno.
2. **Grund.** Die Expertenrunde vom 21.12. nannte es selten.
3. **Gegenrede.** Selten, aber ein Tor ohne Ausgang.
4. **Urteil: Fehler.** `invoices.work_state` sagt bei Total 0 «beglichen». Eine Stelle, T2 selbst bleibt. Gegentest: Total > 0 wartet weiter.
   Dazu das Wort «beglichen» nach einer Proforma: so lassen, es stimmt (offen ist 0). Streichen.

### S12 Wartende Fassung ablehnen – nicht bauen
1. **Tatsache.** Es gibt nur Bestätigen (`articles.confirm:446`, `templates.confirm:177`). Eine neue Fassung ersetzt die wartende.
2. **Gegenrede.** QM: Ein Nein mit Grund wäre sauber. Betriebsleitung: Bei zehn Leuten sagt man es sich.
3. **Urteil: streichen.** Wartend gilt nie, die alte Fassung gilt weiter; sicher ist es also. Das Nein ist eine Nachricht, die Korrektur eine neue Fassung mit Grund. Die Aufgabe bleibt bis dahin stehen, zu Recht. Auslöser für später: ein Audit verlangt das dokumentierte Nein.

### S13 Zweite Person von aussen (R23) – streichen
Der Inhaber entschied am 21.12.2026 «intern, immer». Lohn und Verschrotten können die Person von aussen schon. R23 in `SYSTEM_LOGIC.md` und im Zielbild nachziehen.

### S14 Listen über 200 – jetzt bauen, 2 h (letzter Platz)
`orders.listing` (`orders.py:42–45`) und `templates.listing` schneiden bei 200 ohne ein Wort ab. Die Suche findet ältere Aufträge. Grund: reicht für das erste Jahr. Gegenrede: Lieferabo und Miete (E15) legen je Zeitraum einen Auftrag an, 200 kommen früher als gedacht. Lösung: `offset`/`limit` wie bei den Artikeln. Die Suche nach Stücken mit 200 (`routers/pieces.py:199`) bleibt: es ist eine Suche.

### S15 Gebraucht an Private in DE, AT, LI – erledigt
`domain/warranty.py` rechnet je Land (`USED_FULL_COUNTRIES`, `legal_months`), `finish.py:512` übergibt das Land. Streichen.

### S16 Zwei-Deploy-Drops – jetzt bauen, 1 h
- **Auf Produktion schon entmappt, also jetzt mit Migration 243 droppen:** `time_contracts.notice_months`, `probation_notice_days`, `no_overtime_surcharge`, `exit_kind`, `exit_reason`, `arg_group`, `company_object_id` | `site_hits.value` samt alter Zeilen (`leave`, `lcp`, `cls`, `form_view`, `form_start`, `form_step`) | `templates.branch`, `orders.branch` | Tabelle `document_links`.
- **Erst nach dem nächsten Release:** `articles.activated`, `acquisition_value`, `acquisition_date` (Mapping weg erst mit 240).
- **Entmappen:** `user_profiles.notification_email`, `notification_inapp`. Kein Leser in der Oberfläche; nur noch `schemas/admin.py:273`. Im selben Zug.
- `articles.safety_stock`, `min_order_qty`: gibt es nicht mehr (heute `min_stock`). Eintrag streichen.
- Die Liste «zuletzt gefallen» und «Drop in E2» streichen: das ist Geschichte.

---

## 2. Alle übrigen Einträge

| Eintrag | Tatsache heute | Urteil |
|---|---|---|
| «Erledigen» nimmt nicht mit (H2) | stimmt | **Runde A** |
| Handy Variante B (H15) | Variante A gebaut (R3) | später: nach dem Zuschauen in der Halle |
| Prüfintervall h/km | gebaut mit E14 (Zählerstand) | streichen |
| Onshape-Schlüssel «Write» auf Prod | nicht geprüft | Handlung Inhaber, vor dem Release |
| Bitte zur Unterschrift des Zahlungsauftrags von Hand | stimmt; R70 will einen Menschen | streichen: ein Klick im Monat, gewollt |
| Postfach einer Rechnung | stimmt, mit einer Gesellschaft ohne Folge | später: vor dem zweiten verbundenen Postfach, 1 h |
| Eine Rechnung je Auftrag | seit E4 mehrere | streichen |
| Probelauf verbraucht eine Objektnummer | stimmt; Journal bleibt lückenlos | streichen: so gewollt, ein Satz an Runde T |
| R23/R24 nicht gebaut | R24 mit E11 gebaut | streichen |
| Vorauszahlung, vereinnahmt, Steuerpunkt, Gegenbuchung heute, Satzwechsel, TH1–TH18 | – | **Runde T** |
| «Rest ausbuchen» ohne Zahlung, zu zweit ab 500 | erlaubt, Grund Pflicht, allein (T12 gilt nur fürs Verschrotten) | **Entscheid E2** unten |
| Stripe-Webhook auf Dev/Prod umstellen | nicht geprüft; eine Sandbox-Zahlung zeigt es | Handlung Inhaber, zusammen mit S5 |
| Bankdatei-Knopf ohne `may` | stimmt (`company-money.tsx`) | **jetzt, 0.5 h** |
| Offene Posten ohne Währung | gebaut (`OpenItemOut.currency`, Summen je Währung) | streichen |
| Bankauszug abgeschlossen | gebaut, eine Feststellung | streichen |
| Zahlung, wenn alles beglichen ist | entschieden und gebaut | streichen |
| E5b-1 Kurs der Gutschrift zur Quittung in EUR | Rappen | **Runde T** |
| E5b-1 Plausibilität CHF | gebaut | streichen |
| E6-3 Lieferanten-Gutschrift in der Bankdatei | stimmt | später: wenn ein Lieferant zurückzahlt (mit der nächsten Zeile) |
| E6-1 Rückzahlung durch den Lieferanten fehlt | stimmt | **Runde F** (braucht ein Konto-Gegenstück), 3 h |
| E6-3 Steuer je Rechnung statt je Beleg | nur bei vereinnahmt wichtig | **Runde T** |
| E6-3 Bankspesen, Zinsen | «ohne Zuordnung» | **Runde F** |
| E6-3 Sammelbelastung ohne Einzelposten | liegt an der Bank | streichen: E-Banking auf Einzelbuchung stellen |
| E6-3 Zahlungsreferenz nicht nachtragbar | stimmt | streichen: von Hand bezahlen genügt (mit S6 an die richtige Rechnung) |
| E6-2 keine Aufgabe für eine nicht gebuchte Verfügung | stimmt; `expenses._unbooked` kann die Art schon | **jetzt, 1 h**: sonst verfällt Vorsteuer still |
| E6-2 keine Vorschau der Einfuhr | ein Feld, ein Betrag | streichen; mit S10 berichtigbar |
| E6-2 Einfuhr in fremder Währung | die Schweiz verfügt in Franken; Abweisung mit Satz | streichen |
| E6-2 Altbestand zurückgefüllt | einmalig, geschehen | streichen |
| E6-2 Einstand am Stück mit E12 | gebaut | streichen |
| E6-1 Anlage an einem anderen Dokument wird nie Aufgabe | gewollt: sie ist eine Anlage | streichen |
| E6-1 Lesen über den Hinweis statt Anforderung | keine Folge für jemanden | streichen |
| E6-1 Lieferant ohne Land gilt als Inland | stimmt; Bezugsteuer geht so vergessen | **jetzt, 0.5 h**: Hinweis am Feld «Lieferant», keine Sperre |
| E6-1 Etikett liest alle wartenden Papiere | bei wenigen Papieren egal | streichen; Auslöser misst Google Cloud |
| EUR-Zahlungen auf das CHF-Konto | Frage an die Bank | **Entscheid E3** unten |
| Mahngebühren, Verzugszins | entschieden: keine | streichen |
| Audit 1–4 (S94, `article_name`, `sample_of`, S63) | alter Kern, Dateien weg | streichen |
| Audit 7 | siehe S5 | streichen nach S5 |
| Shop | eigene Akte `docs/konzept/sortiment.md`; der Text beschreibt den alten Kern | auf eine Zeile kürzen; Akte braucht einen Abgleich mit E8–E15, bevor jemand baut |
| Zahlungsarten bei Stripe | Schalter im Dashboard | Handlung Inhaber: TWINT an, Klarna, BLIK, Pix u. a. aus |
| Offene-Posten-Liste je Partner | `payment_list` gibt es nicht mehr; offene Posten je Gesellschaft stehen | **Runde F** (Debitoren) |
| Sammelzahlung eines Kunden | zwei Zahlungen von Hand, keine falsche Zahl | streichen |
| Teilkorrektur ohne Ware, Beleg ohne Ware | gebaut (E5a Gutschrift je Position; Auftrag ohne Stück) | streichen |
| Geschenke über CHF 500 | Begründung «kein Einstand» ist überholt (E9, E12) | **Runde T** sagt, ob; später: wenn überhaupt solche Geschenke gemacht werden. Bis dahin genügt der Grund «Geschenk» an der Position |
| Löschfrist, EU-Vertreter | entschieden 21.11.2026 | streichen |
| Rechtstexte FR, EN, IT | deutsch, deutsch ist massgebend | später: erster Vertrag mit einem Kunden, der kein Deutsch liest |
| Garantie: Jurist, ESTV, Treuhänder | Fachfragen | **Runde T**, übrig bleibt eine Zeile «Jurist: AGB-Ziffer Garantie, Hallenkran beweglich» |
| Garantie «mit E13» (später verkaufen, Garantie bis, Garantiefall, Jahresliste) | gebaut | streichen |
| Überzeit älter als 12 Monate | Inhaber 15.12.2026: ohne | später: jemand hat zum Jahresende Überzeit über einem Jahr |
| Website-Sprachen, Antworten deutsch | drei Sprachen live | auf die Zeile «Rechtstexte» kürzen |
| Automatische Freigabe einzelner Papiere | widerspricht R70; Code weg | streichen |

### «Offen» in CLAUDE.md
| Punkt | Urteil |
|---|---|
| Buchhaltung B1–B6 | **Runde F** |
| Konformitätserklärung durch die Fachstelle | Handlung Inhaber, hält den Prod-Release von E13 |
| Newsletter über einen Dienst | später: über 200 Empfänger (20 je Takt = 240 je Stunde genügt bis dahin) |
| «Rückläufer» | gebaut (`mail.bounced`), Wort streichen |
| Google Workspace, Gmail-Signatur, persönliche Postfächer | streichen, bis jemand fragt |
| Zeit: Export für die Lohnbuchhaltung | überholt, der Lohn läuft im ERP: streichen, auch in der Spezifikation §12 Punkte 1 und 4 |
| Zeit: Schichtpläne | später: erste Person mit wechselnder Schicht |
| Dokumente: automatische Freigabe | streichen (R70) |
| Dokumente: Zugriff von aussen | streichen: der Link ist die Antwort |
| Assistent: Lektionen | später: rund 100 Fälle |
| «Notiz gehört woandershin» | streichen: neu schreiben, alte entfernen |
| Massenänderungen | später: erster echter Bedarf |
| Bedeutungs-Zahlen schwärzen | später: das erste Löschgesuch; dann muss es gehen (2 h) |
| TOTP-MFA | später; Passkeys sind da. Vorher ohne Bau: Admins melden sich nur mit Passkey an |

### SYSTEM_LOGIC.md
R10, R44, R69: Stand veraltet (E11 und E13 stehen), nur nachziehen. R12: der zweite Satz («ohne Zeugnis nichts in ein sicherheitsrelevantes Produkt») – nicht abschliessend geprüft, beim Nachziehen am Code von E12 prüfen. R23: siehe S13. R25: «auf -n bringen» fehlt weiterhin; später, Auslöser: das erste ausgelieferte Gerät, das nachgerüstet wird und einen neuen Stand tragen muss. R80, R81 stehen auf «offen»: es sind Regeln der Oberfläche ohne Wächter; der Sache nach heute eingehalten (am Code gelesen, nicht im Browser), entweder je einen kleinen Wächter (1 h) oder den Stand «eingehalten, kein Wächter» schreiben – Empfehlung: das Zweite. Nachzug zusammen 1 h.

### Änderungsakte
E8 (Ausführen über MCP) später, bewusst | U2 (KI-Kosten bei Abbruch) zurückgestellt: streichen, solange der Deckel 10 CHF am Tag ist | **U11 Prod-Sicherung: überfällig** | V4, V5, V6, V7 erledigt oder überholt | V8 Klick-Tests: später, Auslöser zweite Runde mit demselben Fehlerbild; R3 zeigt, dass Tests nur am Server die Oberfläche nicht decken | V9 Vorschläge aus fremden Mails: Teil (d) erledigt; Rest streichen, denn übernommen wird nur durch eine Person | Ereignis-Verzeichnis, B8, B9, C6, Inter doppelt: streichen, kein Nutzen für jemanden | Abschnitt 6: als erledigt kennzeichnen.

---

## 3. Paket «jetzt bauen»

| Nr | Was | h |
|---|---|---|
| 1 | AGB-Knopf (S2) – **vor 1.1.2027 auf Produktion** | 1 |
| 2 | Links aus dem Verlauf, KI und MCP; Personal sagt nicht als Kunde zu (S1) | 4 |
| 3 | Etikett am Auftrag: Storniert, Rechnung offen, Zahlung offen (S3) | 2 |
| 4 | Aufgabe «Schlussrechnung» für jeden fertigen Auftrag (S3, mit Runde A) | 1 |
| 5 | Aufgabe «Konformitätserklärung unterschreiben» (S4, mit Runde A) | 1 |
| 6 | Rechnung wählen bei Zahlung von Hand, Warnung in der Bankdatei (S6) | 3 |
| 7 | Rückbuchung bei Stripe melden (S5) | 1 |
| 8 | Aufgabe für nicht gebuchte Veranlagungsverfügung | 1 |
| 9 | Hinweis «Lieferant ohne Land» | 0.5 |
| 10 | Einfuhr mit Minus und Grund (S10, nach Runde T) | 3 |
| 11 | Proforma-Sackgasse (S11) | 1 |
| 12 | KI liest Website-Anfragen (S9) | 1 |
| 13 | E-Mail ohne Anmeldekonto ändern (S8) | 1.5 |
| 14 | Bankdatei-Knopf nur mit Recht | 0.5 |
| 15 | Drops, Migration 243 (S16) | 1 |
| 16 | Blättern bei Aufträgen und Vorlagen (S14) | 2 |
| – | **Summe Code** | **24.5** |
| – | Papiere nachziehen (Backlog, SYSTEM_LOGIC, CLAUDE.md, Akte) | 1.5 |

Reihenfolge: 1–5 zuerst (Frist, Beweis, vergessenes Geld), dann 6–11 (Geld), dann 12–16. Wird es knapp: 16, 13 und 9 zuletzt.
Zu 15: `document_links` und die Vertragsspalten dürfen nur fallen, wenn Produktion beim Release noch mindestens den Stand 231 hat. Das ist der Fall.

## 4. Entscheide des Inhabers
- **E1 Widerruf für Private aus EU/EWR** (S7): A nichts | **B nicht per Link zusagen, 1.5 h (Empfehlung)** | C Funktion bauen, 5 h.
- **E2 Forderung ausbuchen**, heute allein mit Grund: **A so lassen (Empfehlung)** – es steht im Journal mit Name und Grund, ein Admin sieht es | B ab CHF 500 mit der hinterlegten zweiten Person wie beim Verschrotten, 2–3 h. Das Zielbild (R69) sagt eher B («ab CHF 500 Wert verloren geht»); mit A gehört R69 angepasst.
- **E3 EUR-Zahlungen**: **A auf das CHF-Konto, die Bank rechnet um (Empfehlung, heute gebaut)** | B eigenes EUR-Konto, sobald die Umrechnung mehr kostet als das Konto; Zahlen dazu fehlen.

## 5. Handlungen ausserhalb des Codes
1. **Prod-Sicherung prüfen** (`infra/README.md:98–100`: tägliche Sicherung, Wiederherstellung auf die Minute) und einmal zurückspielen. Ob sie an ist: nicht geprüft.
2. Stripe: Ereignisse des Endpunkts auf Dev und Prod abgleichen, `charge.dispute.*` dazu; Zahlungsarten (TWINT an, unpassende aus).
3. Onshape-Schlüssel auf Prod mit «Write».
4. Fehlermeldungen per Mail auf Prod eingerichtet? (`infra/setup-meldungen.sh`) Ohne sie ist auch S5 still. Nicht geprüft.
5. Fachstelle: Konformitätserklärung vor dem Release von E13.
6. Release develop → main vor dem 1.1.2027 (nur mit Freigabe).

## 6. Vorschlag: `docs/backlog.md` nach dem Paket

```markdown
# Backlog
Nur, was bewusst wartet. Jede Zeile nennt den Auslöser. Kein Auslöser, kein Eintrag. Erledigtes steht in `docs/history/`.

## Drops (Zwei-Deploy-Regel)
- `articles.activated` · `acquisition_value` · `acquisition_date` – sobald Produktion Migration 240 hat.
- `user_profiles.notification_email` · `notification_inapp` – sobald Produktion das Entmappen hat.

## Wartet auf einen Auslöser
| Was | Auslöser |
|---|---|
| Auftrag am Handy: eigene Ansicht für den Schritt | nach dem Zuschauen in der Halle |
| Rechnung geht aus dem Postfach der richtigen Gesellschaft | bevor das zweite Postfach verbunden wird |
| Verlorene Rückbuchung (Stripe) buchen | die erste |
| Bankdatei: Gutschrift eines Lieferanten zuordnen | die erste (Rückzahlung: Buchhaltung) |
| E-Mail einer Person mit Anmeldekonto durch den Admin | jemand verliert sein Postfach |
| Stück «auf -n bringen» (R25) | erstes nachgerüstetes Gerät |
| Überzeit älter als 12 Monate | erste solche Überzeit |
| Rechtstexte FR, EN, IT | erster Vertrag ohne Deutsch |
| Newsletter über einen Dienst | über 200 Empfänger |
| Schichtpläne | erste wechselnde Schicht |
| Assistent: Lektionen | rund 100 Fälle |
| Massenänderungen | erster echter Bedarf |
| Bedeutungs-Zahlen löschen | erstes Löschgesuch |
| Geschenke über CHF 500 | es gibt welche (Antwort der Runde Treuhand) |
| Klick-Tests der Oberfläche | derselbe Fehler zum zweiten Mal |
| TOTP für Admins | ein Admin ohne Passkey |

## Fachfragen
Treuhänder: `docs/konzept/…` (Runde T). Jurist: AGB-Ziffer Garantie und Verlängerung; Hallenkran als bewegliches Werk.

## Eigene Akten
Shop: `docs/konzept/sortiment.md` · Buchhaltung: Bauplan B1–B6.
```
Die Punkte aus §3 stehen hier nicht mehr, weil sie gebaut sind. Wird einer nicht gebaut, bleibt er als Zeile mit Auslöser.

## 7. Was nicht geprüft ist
Kein Browser, keine Tests, keine Daten auf Dev oder Prod, keine Cloud- und Stripe-Einstellungen. Alle Stunden sind geschätzt. Die Umsetzung von RL 2023/2673 in DE, AT und LI ist nicht gelesen.
