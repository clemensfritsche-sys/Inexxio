# Backlog

Offene Themen, die bewusst **nicht** sofort umgesetzt werden. Jeder Eintrag nennt Ziel,
Vorschlag und – wichtig – was dagegen spricht bzw. noch zu entscheiden ist. Erledigtes
steht nicht hier, sondern in `docs/history/` (zuletzt `2026-10-backlog-erledigt.md`).

---

## Zwei-Deploy-Regel: vorgemerkte Drops

Die Spalten `time_contracts.notice_months`, `probation_notice_days` und `no_overtime_surcharge`
(Mapping weg am 15.12.2026: Kündigungsfristen nach Gesetz, Überstunden immer mit 125 % –
`docs/history/2026-12-15-vertrag-ferien-ueberstunden.md`) – fallen mit der nächsten Migration,
**sobald Produktion diesen Stand hat**. Ebenso `site_hits.value` (Mapping weg am 15.12.2026:
die Website-Statistik misst keine Lesezeit und Ladezeit mehr; mit dem Drop dürfen auch die alten
Zeilen der Arten `leave` · `lcp` · `cls` · `form_view` · `form_start` · `form_step` gehen – die
Auswertung liest sie nicht). Ebenso `time_contracts.exit_kind`, `exit_reason` und `arg_group` (Mapping weg am
15.12.2026: kein Austrittsvertrag mehr, die Anstellung endet an A aus der Kündigung; eine Lohnart für
Überstunden und Überzeit – `docs/history/2026-12-15-lohn-einfach.md`). Ebenso `time_contracts.company_object_id` (Mapping weg am 16.12.2026: die Anstellung ist bei der Firma der Person, `time_book.company_id` – `docs/history/2026-12-16-firma-eine-quelle.md`; die Spalte ist nullbar, ein neuer Vertrag schreibt sie nicht mehr). Ebenso `templates.branch` und `orders.branch` (Mapping weg am 19.12.2026: die Sparte fällt weg, Inhaber – später prüfen, ob es sie braucht oder ob die KI das auswertet; beide Spalten sind nullbar seit Migration 217, **im Folge-Deploy droppen**). Ebenso `articles.activated`, `acquisition_value` und `acquisition_date` (Mapping weg mit Migration 240, E14: die Anlage steht am Stück; **im Folge-Deploy droppen**, sobald Produktion 240 hat). Die Tabelle `document_links` (Mapping weg mit Migration 205: der Link gehört zur Mail, `mail_links`; ein Papier ist mit der Freigabe ausgestellt, die Partei steht in `facts.party` – fällt mit der nächsten Migration, **sobald Produktion 205 hat**). Zuletzt gefallen (Migration 206): `task_focus.handed_key`, `time_entries.proof_url`, `vouchers.stage`. Davor (Migration 199): `articles.cad_url` (die Verbindung zu Onshape steht im Log, T3 Befund 8), `articles.supplier_article_number` und `voucher_quotes.link`; davor `documents.replaced_by_id` (Migration 198); davor (Aufräumen A1, Migration 182): `captures.note`, `process_steps.source_article_id`, `webauthn_credentials.transports` · `device_type`, `attachments.width` · `height`; davor die Tabelle `voucher_documents` (Migration 178, die Papiere
sind gewöhnliche Dokumente mit `document_links`); davor (Aufräumen 1, Migration 176): `is_active` an 23 Tabellen, an
denen nie gelöscht wird; `created_by` an `attachments`, `document_refs`, `document_links`,
`holidays`; `captures.captured_by`; `articles.process_version`, `process_steps.source_version`;
`orders.name`; `instances.label`; `vouchers.original_id`, `export_photo_id`. Davor: `message_parties.person_object_id` samt Brücke und Index
(Migration 169, ersetzt durch `object_id`); davor die Tabellen `audit_log` und `process_events` (Migration 167,
durch das Log ersetzt); davor `orders.end_status`, `user_profiles.department`, `job_title`
(Migration 165).
Wer eine Spalte entmappt, trägt sie in `PENDING_DROP`
(`backend/tests/test_schema_is_built_by_the_migrations.py`) **und** hier ein; der Eintrag geht mit
dem Drop.
Bewusst gemappt geblieben (Entscheid E7): `articles.safety_stock`, `min_order_qty` (reine Info am
Artikel, nichts rechnet damit – Inhaber 06.12.2026), `notification_email`,
`notification_inapp`. Die beiden `notification_*` nimmt seit November 2026 keine Route mehr an
(`docs/history/2026-11-11-erp-master-pruefung.md`) – Kandidaten für die Zwei-Deploy-Regel.

## Drop in E2: der alte Kern – erledigt (Migration 216)

Die 13 Tabellen des alten Kerns, die Sicht `process_log`, die Funktionen `instance_units_terminal_guard`
und `log_process`, die Log-Indizes `ix_log_process_unit` · `ix_log_process_step` und die
`task_focus`-Zeilen des Kerns fielen mit Migration 216 (sie bricht auf Produktion ab, wenn eine
Kern-Tabelle Zeilen hat). Die Nummern des alten Kerns bleiben in `objects` als `article_alt` ·
`order_alt` · `instance_alt` (`objects.GONE`). **Reihenfolge der Releases:** Produktion bekommt E1
zuerst allein, E2 erst danach – sonst fehlt die Rückfallrevision ohne Wiederherstellung (Bauplan §7.3).

---

## Offene Befunde

**Aus der Klickprüfung (22.12.2026):**
- **Dokument-Links stehen im Klartext im Verlauf**: Jedes Personal kann den Link einer gesendeten Mail öffnen. Wer dabei
  nicht angemeldet ist, handelt als die Empfängerin (`mail_link.acting`, ausser bei Vertraulichem) – eine Zusage oder
  Unterschrift hiesse dann «vom Kunden» und wäre es nicht. Vorschlag: Im Verlauf steht der Knopf ohne Adresse und
  öffnet das Dokument im ERP; aussen bleibt alles, wie es ist. Zu entscheiden: ob auch der gespeicherte Text der Mail
  den Link verliert (heute steht dort Wort für Wort, was hinausging).
- **Die Unterschrift der Konformitätserklärung hat keine Aufgabe** (N5): Wer sie unterschreibt (die hinterlegte Person,
  sonst der Admin), erfährt es nicht vom ERP – nur das Lager sieht «Abschliessen» und dort den Satz, auf wen gewartet
  wird. Eine Aufgabe an genau diese Person, solange ihr Block offen ist, wäre rund eine Stunde Arbeit.

- **«Erledigen» nimmt den Schritt nicht mit** (H2): Wer einen Schritt erledigt, ohne ihn vorher zu nehmen, hat danach keine
  Zeit auf dem Auftrag – die Stunden folgen dem «Nehmen» (R50). Vorschlag: Das erste «erledigt» an einem Schritt, den
  niemand hat, nimmt ihn für die Person, die es macht. Dagegen spricht: Sie verliert damit still ihre bisherige Aufgabe, und
  gezählt würde erst ab dem Ende der Arbeit. Zu entscheiden, nachdem jemand in der Halle zugeschaut hat.
- **Der Auftrag am Handy, Variante B** (H15): eine eigene Ansicht nur mit dem aktuellen Schritt. Zurückgestellt, bis wir in
  der Halle zugeschaut haben, wie Variante A (Ordnung und Zuklappen) genügt.

**Aus E8 (21.12.2026):**
- **Wartende Fassung ablehnen**: Eine Fassung, die auf die zweite Person wartet, lässt sich nicht ablehnen. Heute
  ersetzt sie eine neue Fassung (die wartende gilt dann nie). Ein «Ablehnen» mit Grund käme mit E11 (Prüfungen).
- **Prüfintervall «oder x h/km»** (Zielbild §5.5): Gebaut ist nur «alle n Monate». Betriebsstunden und Kilometer
  kommen mit dem Stück (E9), weil sie am Stück gezählt werden.
- **Zweite Person von aussen** (R23): Heute nur intern. Per Link kommt sie mit E11.
- **Onshape-Schlüssel auf Prod**: Er braucht das Recht «Write», sonst steht nach jeder Freigabe
  `article.onshape_failed` im Verlauf.

**Aus E7 (21.12.2026):**
- **AGB veraltet ohne Knopf**: Ab 1.1.2027 steht für den Admin die Aufgabe «Rechtstexte – neue Vorlage übernehmen»
  (`legal.outdated`). An der Stelle fehlt der Knopf «Aus Vorlage übernehmen», wenn schon ein Dokument im Feld
  `company.agb` hängt. Heute hilft nur das neue Papier (verfasst) im Feld ablegen.
- **Die Bitte um die Unterschrift des Zahlungsauftrags** sendet der Admin von Hand («Anfragen» am Papier). Eine Mail
  von selbst gäbe es nur mit einem Entscheid zu R70.

**Aus E2 (19.12.2026):**
- **Postfach einer Rechnung**: «Rechnung stellen» öffnet die Eingabe an der Partei; steht sie bei mehreren
  Gesellschaften mit Postfach, wählt die Eingabe das erste – nicht das der Gesellschaft des Auftrags. Heute mit
  einer Gesellschaft ohne Folgen; vor einer zweiten Gesellschaft mit Postfach beheben (die Mail mit `invoice`
  geht aus dem Postfach der Gesellschaft des Auftrags, sonst abgewiesen).
- **Eine Rechnung je Auftrag** (`uq_document_refs_field` + `uq_vouchers_order_party`): passt zur Einzelrechnung;
  Teil- und Schlussrechnungen (E3/E5) brauchen eine Änderung.
- **Probelauf eines Vorschlags «Rechnung stellen»** zieht eine Objektnummer und verwirft sie: eine Lücke in den
  Objektnummern (nie im Journal). Zulässig (R1 verlangt Lückenlosigkeit nur im Journal); dem Treuhänder nennen.
- **Listen ohne Blättern**: `GET /erp/templates` und `/erp/orders` liefern höchstens 200.
- **R23 zweite Person** und **R24 Abweichung an laufenden Aufträgen** sind nicht gebaut (E8 · E11).

**Aus E3 (19.12.2026, Kern «Geld kommt herein»):**
- **Für den Treuhänder – Vorauszahlung**: die Quittung bucht die Steuer am Steuerpunkt der Zahlung (verteilt nach
  den Positionen am Tag der Zahlung); die spätere Rechnung bleibt die ganze Leistung, ihre Geldzeilen wie in E2.
  Die MWST-Abrechnung (später) muss die Vorauszahlung an der Rechnung abziehen. Ändern sich die Positionen
  zwischen Quittung und Rechnung (anderer Satz), stimmt die Steuer der Quittung nicht mehr mit dem Anteil der
  Rechnung überein – vom Treuhänder bestätigen lassen.
- **MWST «vereinnahmt» als Option** (Inhaber 19.12.2026: heute **vereinbart**, der Standard ohne Antrag):
  «vereinnahmt» (Steuer erst bei Zahlungseingang, Vorsteuer erst bei eigener Zahlung) schont die Liquidität und
  erspart Korrekturen bei Verlusten; braucht einen Antrag bei der ESTV, bindet eine Steuerperiode. Das Journal
  liefert beides (`tax_point` je Zahlung). Vor der ersten MWST-Abrechnung 2027 mit dem Treuhänder prüfen.
- **Steuerpunkt einer Zahlung nach der Rechnung** = ihr Datum (`tax_point`); bei vereinbartem Entgelt zählt er
  nicht – nur für die Abrechnung nach vereinnahmtem Entgelt. Treuhänder fragen, welche Methode gilt.
- **Gegenbuchung** bucht heute (Belegdatum und Steuerpunkt heute, nicht das des Originals) – eine Korrektur in
  der laufenden Periode; vom Treuhänder bestätigen lassen.
- **«Rest ausbuchen» auch ohne jede Zahlung** (ganz offen, «Uneinbringlich») ist erlaubt; das Soll nennt den
  Knopf «nur bei teilweise». Zu zweit ab CHF 500 (R69) kommt mit E9.
- **Stripe-Webhook auf Dev und Prod umstellen** (Dashboard, der Inhaber): Endpunkt hört neu auf
  `checkout.session.completed` (`docs/stripe-setup.md`); vorher bleibt eine bezahlte Rechnung «offen».
- **Bankdatei-Knopf ohne `may`**: jedes Personal sieht ihn; ohne «Büro» kommt die Abweisung erst nach der
  Dateiwahl. Die Ansicht der Gesellschaft sollte `may_pay` mitgeben.
- **Offene Posten ohne Währung** in der Antwort (heute nur CHF; mit E5 nötig).
- **Bankauszug ist abgeschlossen** (nur wer ihn einlas und der Admin): camt.053 enthält auch Löhne.

**Aus E4 (19.12.2026, «Offerte, Zusage, Anzahlung, Schlussrechnung»):**
- **Satzwechsel zwischen den Rechnungen eines Belegs** – mit dem Treuhänder klären: rechnet eine Anzahlungs- oder
  Teilrechnung einen Code mit einem anderen Satz als eine spätere (Leistung vor und nach einem Stichtag), weist das
  ERP die spätere ab («… Satzwechsel zwischen den Rechnungen – mit dem Treuhänder klären»,
  `domain/money.rate_change_problem`); die Schlussrechnung lässt sich dann nur mit einem Leistungszeitraum im Satz
  der früheren stellen. Wie die Gesamtleistung über einen Satzwechsel abgerechnet wird (Abzug je Satz, R61), ist offen.
- **Zahlung, wenn alles beglichen ist** (Entscheid im Bau): «Zahlung erfassen» bleibt auch bei beglichenem Saldo –
  Geld, das eingeht (bar, Bank), muss sich buchen lassen; es ist dann eine Überzahlung (behalten, zurück mit E5),
  keine Quittung. Die Oberfläche belegt den Betrag dort nicht mit 0.00 vor.

**Aus dem Soll E5 (20.12.2026, `docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`) – Fragen an den Treuhänder:**
- **TH1 Teilgutschrift**: Steuer mit dem eingefrorenen Satz der Originalrechnung, Steuerpunkt und Periode = Tag der
  Gutschrift (MWSTG 41) – bestätigen.
- **TH2 Stornogebühr**: Entgelt (Vorschlag 8.1 %) oder Schadenersatz ohne Entgelt? Hängt es davon ab, ob schon
  gearbeitet wurde? Bis zur Antwort ist der Normalsatz vorbelegt (lieber zu viel als zu wenig Steuer).
- **TH3 Rückzahlung einer Vorauszahlung** (Quittung, R65): Steuerkorrektur am Tag der Rückzahlung, je Satz verteilt wie
  die Zahlung?
- **TH4 Proforma** = Rechnung über 0 mit Geldereignis und Journalnummer – zulässig? Wie wird eine Ausfuhr
  ohne Entgelt (Muster, Garantie, Geschenk) in der MWST-Abrechnung deklariert? **Gebaut in E5b-2 so:** das
  Geldereignis trägt je Ware eine Geldzeile `export` 0.00/0.00 (sie zählt in Ziff. 220 nichts), das Papier heisst
  «Proforma-Rechnung» mit «Wert für Zollzwecke» und ohne Pflichtsatz «Steuerfreie Ausfuhr»; der Ausfuhrnachweis wird
  auch hier verlangt (Fall `proforma_zollwert`) – **abnicken**.
- **TH5 Geschenk über CHF 500** je Empfänger und Jahr: Bemessung (Einstand?), Geschenk ins Ausland, Buchung des
  Eigenverbrauchs. Das ERP stellt nur die Aufgabe.
- **TH6 Montage im Ausland**: Code «Export» (Ware verlässt die Schweiz) oder «Lieferung im Ausland» mit anderem
  Pflichtsatz; Registrierung im Zielland. **DDP**: wer schuldet die Einfuhrsteuer, Registrierung nötig?
- **TH7 Fremdwährung**: welcher ESTV-Monatsmittelkurs (Monat des Steuerpunkts?), oder Tageskurs; CHF-Steuer = Steuer ×
  Kurs, kaufmännisch gerundet; ist «MWST in CHF» auf dem Papier Pflicht (das ERP zeigt sie immer)? **Gebaut in E5b-1
  so:** Monatsmittel der ESTV des Monats des Papierdatums, je Zeile kaufmännisch gerundet, «MWST 8.1 % in CHF …» auf
  jedem Papier in EUR; jede Teilrechnung zu ihrem Kurs (Fall `kurs_anzahlung_schluss`: Σ CHF-Steuer 763.83, nicht
  810.00 × 0.94 = 761.40) – **abnicken**.
- **TH8 Gutschrift in Fremdwährung** zum Kurs der Originalrechnung (nicht des Gutschrifttags) – richtig? **Gebaut in
  E5b-1 so** (I29, Fall `kurs_gutschrift_rechnung`) – abnicken.
- **TH9 Kursdifferenz** einer Zahlung in EUR: das ERP hält nur den Kurs der Zahlung fest (Bank oder Monatskurs),
  die Differenz bucht später die Buchhaltung – genügt das? **Gebaut in E5b-1 so** (`kurs_zahlung_bank`): die
  Zahlung trägt den Betrag der Bank in CHF und den Kurs daraus; eine Kursdifferenz rechnet das ERP nicht.
- **E5b-1 Prüfung (offen):** Gutschrift zur Quittung in EUR bucht die Steuer zum Bank-Kurs der Rückzahlung, nicht zum Kurs der Quittung (Rappen MWST bleiben); ~~Betrag «in CHF» einer Zahlung ohne Plausibilität gegen den Monatskurs~~ – gebaut in E5b-2 (±10 % zum Monatskurs, `money.bank_rate_problem`, am Feld `chf`; bar heisst die Quelle «Kasse»).
- **E5b-2:** am Auftrag heisst der Zustand nach einer Proforma «beglichen» (Rechnung über 0) – ein eigenes Wort fehlt. (Rabatt auf 0 hält seit E5b-2 am Preis des Abzugs.)
- **TH10 Ausfuhrnachweis**: welche Form genügt (Veranlagungsverfügung Export aus Passar), bis wann, was gilt, wenn er
  fehlt? **E5b-2:** abgelegt im Feld `money.export_proof`, die KI liest «Nummer der Veranlagungsverfügung» und
  «Datum» als Vorschlag; eine Frist oder Umbuchung auf 8.1 % gibt es nicht.
- **Treuhänder zu E6** (Soll `docs/konzept/neubau/e5b-e6-ausland-ausgaben.md` §9, abnicken): **TH11** Vorsteuer wie
  gedruckt – **gebaut in E6-1 so** (je Satz eine Zeile, Hinweis ab 0.05 Abweichung, `money.bill_rows`) · **TH14**
  Kostenarten – **gebaut in E6-1** als feste Liste `domain/cost_kinds.KINDS` (15), Ziffer 400 ↔ 405 offen · **TH16**
  Lieferanten-Gutschrift – **gebaut in E6-1** als Lieferantenrechnung mit Minus und Grund · **TH17** Skonto als Ausbuchung
  je Satz (gebaut über die gewöhnliche Ausbuchung am Beleg `out`) · **TH18** Rechnungen von 2026: die Aufgabe «buchen»
  kommt erst für Papiere ab 1.1.2027 (`expenses.TASKS_FROM`) · **TH12** Einfuhrsteuer – **gebaut in E6-2** als Geldereignis «Einfuhr» aus der Veranlagungsverfügung
  (eine Zeile Code `import`, Netto 0, CHF, am Beleg der belastenden Partei) · **TH13** Bezugsteuer – **gebaut in E6-2**
  abgeleitet (Code `acquisition`, 8.1 % auf das Netto in CHF, nie gedruckt; Ware aus dem Ausland nie, nur Kosten und
  Bezugskosten) · **TH15** Einstand – **gebaut in E6-2** als Ableitung je Ware am Auftrag (Bezugskosten nach Wert, Rest an
  die grösste Ware; Einfuhrsteuer nie im Einstand).
- **E6-3 (offen):** eine Gutschrift des Lieferanten an uns (CRDT mit seiner Referenz) ordnet die Bankdatei nicht
  zu (Gutschriften suchen nur unsere Rechnungen) – von Hand · eine Belastung bezahlt die Rechnung ihrer Referenz
  (`money_events.pays_id`, Befund der Prüfung) – eine Zahlung **von Hand** bleibt der Reihe nach angerechnet (älteste
  zuerst); wer von Hand die jüngere zahlt, sieht die ältere bezahlt (eine Wahl der Rechnung im Dialog fehlt) · die
  Steuer einer Zahlung an eine bestimmte Rechnung verteilt sich wie jede Zahlung nach dem Rest des ganzen Belegs je
  Code, nicht nach den Codes dieser Rechnung (Treuhänder: zählt das bei vereinbartem Entgelt?) · erfasst jemand eine
  Zahlung von Hand UND liest danach die Belastung derselben Zahlung ein, bucht die Bankdatei sie ein zweites Mal
  (Überzahlung am Beleg; die Zahlung von Hand trägt keine Referenz der Bank) ·
  Bankspesen und Zinsen (Belastungen ohne Lieferantenrechnung) bleiben «ohne Zuordnung» bis zu den B-Etappen · eine
  Sammelbelastung (mehrere Rechnungen in einer Buchung) ordnet nur zu, wenn die Bank je Rechnung ein `TxDtls` mit
  Referenz liefert · die Referenz einer schon gebuchten Lieferantenrechnung lässt sich nicht nachtragen (das
  Geldereignis ist unveränderlich – gegenbuchen und neu buchen) · **Treuhänder:** keiner (eine Zahlung wie bisher).
- **Proforma unter einer Vorlage mit Anzahlung (Sackgasse, gefunden im Test 21.12.2026, Auftrag 100000233 auf Dev):**
  Vorlage «Offerte → Anzahlung → Schlussrechnung», Offerte über 0.00 (Muster) angenommen → die Anzahlung lässt sich
  nicht stellen («ganze Total schon gestellt», `invoices` billable ≤ 0), und «Proforma stellen» wartet auf sie
  (`domain/money.py` «Wartet auf die Anzahlung», fragt nicht, ob es etwas anzuzahlen gibt). Ausweg heute: Storno, neu
  mit einer Vorlage ohne Anzahlung. **Einschätzung Expertenrunde:** selten – entsteht nur bei falsch gewählter Vorlage
  (ein Muster oder Gratis-Ersatzteil läuft als eigener Auftrag mit einfacher Vorlage); kein Hindernis für den Start.
  Verbessern, wenn `money` wieder angefasst wird: bei Total 0 entfällt die Anzahlung (eine Stelle, mit Gegentest).
- **E6-2 Prüfung (offen):** keine Aufgabe für eine abgelegte, nicht gebuchte Veranlagungsverfügung (sie steht nur
  wartend unter «Ausgaben») · keine Vorschau der Einfuhr (gebucht direkt) · die Einfuhr in einer fremden Währung gibt
  es nicht (ein Beleg in EUR mit Geldereignissen weist sie am Feld `party` ab) · `voucher_lines.money_event_id` für
  Altbestand nach der zeitlich nächsten Lieferantenrechnung zurückgefüllt · die Bezugsteuer ist nur abgeleitet und
  noch in keiner Abrechnung (MWST-Abrechnung kommt später) · der Einstand am Stück kommt mit E12 (R72).
  **Befund der Prüfung E6-2 (Soll-Lücke, Treuhänder):** eine falsch gebuchte Einfuhr lässt sich nicht berichtigen –
  sie wird nicht gegengebucht (`money.REVERSIBLE`), und L12 verlangt Steuer > 0 (keine Einfuhr mit Minus); das
  eingefrorene Papier sagt das jetzt (`invoices._frozen`). Vorschlag: eine Berichtigung des BAZG als Einfuhr mit Minus
  und Grund, wie die Gutschrift des Lieferanten (D18) – braucht eine Änderung an L12 und I36.
- **E6-1 Prüfung (offen):** eine Gutschrift des Lieferanten ohne Rechnung bietet «Zuviel behalten» an, eine Rückzahlung
  durch den Lieferanten gibt es nicht (Rückzahlung am Beleg `out` gesperrt) · ein Papier «Lieferantenrechnung», das an
  einem anderen Dokument hängt (Anlage), wird nie Aufgabe · gelesen wird über den Hinweis in `facts`, nicht über eine
  Anforderung `money.bill:<Ort>` (Soll §4.7) · ein Lieferant ohne Land und ohne UID gilt als Inland · das Etikett der
  Dokumentseite liest alle wartenden Papiere (Leistung).
- **Für den Inhaber (E5)**: EUR-Zahlungen auf das CHF-Konto (QR in EUR, die Bank rechnet um) oder ein eigenes
  EUR-Konto? Mahngebühren/Verzugszins bleiben weg, solange die AGB keine vereinbaren.

Aus dem Audit vom August 2026 (`docs/history/2026-08-findings.md`, dort mit Ursache).

1. **S94 – «Noch nicht erfasst: OK.» nennt den Punkt, aber nicht das Stück.**
   `capture_types.check_values` kennt die Einzelinstanz nicht; bei 1500 gezogenen Stücken
   sucht der Mensch. In der Matrix als `open_finding` an S94 – wer es behebt, entfernt die Markierung.
2. **Zwei Fallback-Anzeigen im Auftrags-Detail** (`components/erp/order-detail.tsx`):
   `ln.article_name ?? 'Artikel'` (ein erfundenes Wort) und `…?.action ?? ''` (ein leerer
   Knopf). Heute unerreichbar; im Fehlerfall lügen sie statt zu melden (SYSTEM_LOGIC G3.6).
3. **`modules.sample_of` fällt auf «alle» zurück**, wenn die Stichprobe in einer
   gespeicherten Definition fehlt – ein dokumentierter Rückfall für Alt-Definitionen
   (SYSTEM_LOGIC §5 Punkt 2), heute unerreichbar. Stehen lassen, nicht zum Standard werden lassen.
4. **Der Verlierer einer echten Nebenläufigkeit sieht eine rohe Datenbankmeldung** (S63):
   die Exklusivität hält, aber statt des Satzes aus `_assert_as_picked` kommt ein
   `IntegrityError`. Erst angehen, wenn mehrere Personen gleichzeitig freigeben.
5. **Die Anmelde-E-Mail einer Person kann das ERP nicht korrigieren** («ERP ist Master»,
   `docs/history/2026-11-11-erp-master-pruefung.md`, Vorschlag 1): heute nur die Person im Konto
   (`policy.SELF_SERVICE`, `SelfOnly`). Vorschlag: Admin-Handlung – ohne je eine Anmeldung direkt
   über das Firebase Admin SDK, sonst der Bestätigungslink an die neue Adresse.
6. **Website-Anfragen liest die KI nie** (Expertenrunde Sortiment, 16.12.2026): `follow._CANDIDATES`
   verlangt `m.gmail_id IS NOT NULL` (`services/follow.py:72`), die Formular-Anfrage hat keine
   (`services/inquiry.py`). Der Docstring von `follow` sagt anderes.
7. **Eine Zahlung ohne Beleg bleibt still**: der Stripe-Webhook gibt `unknown` zurück, ohne Meldung über
   `core/report` (`services/stripe_pay.py:340`); `charge.dispute.created` (Rückbuchung) kennt er nicht.

## Shop

> **In Arbeit als Projekt «Sortiment»:** `docs/konzept/sortiment.md` (Fassung 2 nach der Expertenrunde
> vom 16.12.2026, nichts entschieden). Sie ersetzt die Vorschläge unten: Preis als eigene Zeile je Artikel,
> keine Herkunft am Auftrag in Stufe 1.

**Offen.** Das Zahlungsmodul trägt einen Shop (ein Aufruf legt den Auftrag samt Beleg an,
`can` ist Auskunft und Tor auch für einen Shop-Server, Karte und QR-Rechnung sind da). Was
fehlt, liegt **vor** dem Beleg:

- ein **Verkaufspreis** am Artikel (Vorschlag: Tabelle Artikel · gültig ab · Preis ·
  Währung – ohne das Abo-Feld des Vorgängers),
- **Konditionen je Partner** als Kaskade Haus → Partner → Vorgang (leer = Stufe darüber),
- eine **Herkunft** am Auftrag (`source_reference`, eindeutig) gegen doppelte Bestellungen.

Nicht nötig: ein eigener Endpunkt, ein Warenkorb im ERP, eine Reservierung. Wortlaut und
Begründung: `docs/history/2026-09-13-konzept-beleg-shop-besitz.md` (Frage 1; Frage 2 und 3
sind umgesetzt).

## Die Zahlungsarten sind eine Konto-Entscheidung

Keine Code-Frage — unser Code fragt `automatic_payment_methods` und führt bewusst **keine
eigene Liste**. Gemessen im Sandbox-Konto (`payment_method_configurations`, 05.09.2026):

- **TWINT ist aus** (`available: false` — Stripe schaltet es frei, wenn das Konto
  aktiviert ist). Karte ist an, bezahlen funktioniert also.
- **An sind daneben** Klarna, Link, Amazon Pay, Bancontact, EPS, BLIK, MB Way, Pix,
  Satispay, Apple Pay — für ein Schweizer B2B-ERP kaum passend, und sie stehen dem
  Zahlenden alle im Formular.

Beides ist ein Schalter unter **Settings → Payments → Payment methods**.

## Die offene-Posten-Liste je Partner (und mit ihr die Sammelzahlung)

**Benannt, nicht versteckt** (PROCESS_CORE §9.15). Eine Rechnung ist *der Beleg*; zwei
Rechnungen desselben Kunden liegen damit zwingend in **verschiedenen Modulen** – meist in
verschiedenen Aufträgen. Zwei Fragen haben keinen Ort an *einem* Modul:

1. **«Was schuldet mir dieser Kunde insgesamt?»** Die Summe über alle Module ist
   **Debitorenbuchhaltung**. Die Zahlungen-Liste an Person und Gesellschaft
   (`services/payment_list`) zeigt die Zeilen, rechnet aber nicht gegeneinander auf.
2. **Eine Überweisung über mehrere Rechnungen.** Auf dem Kontoauszug steht eine Zeile; im
   ERP sind es zwei erfasste Zahlungen – eine Zeile mehr auf dem Bildschirm, **keine
   falsche Zahl**.

## Teilkorrektur ohne Ware und ein Beleg ganz ohne Ware

«Stornieren» nach der Rechnung erzeugt die Gutschrift über die **ganze** Rechnung von
selbst. Eine **Teil**korrektur (ein reiner Rechnungsfehler nach dem Versand) braucht einen
eigenen Korrekturbeleg in einem Auftrag über die betroffenen Stücke – das dokumentiert,
worauf sie sich bezieht, fühlt sich aber schief an. Es ist derselbe offene Punkt wie
**«ein Beleg ganz ohne Ware»** (Miete, Lohn, Gebühr): `assert_releasable` verlangt
mindestens eine Einzelinstanz. Fällt die Regel eines Tages, fällt sie für beide.

## Geschenke über 500 je Person und Jahr (MWST-Soll §7, E5 Runde 2 G – nicht gebaut)

Soll: `docs/konzept/neubau/mwst-ort-und-codes.md` §7 – Einstand ohne MWST je Person und Jahr, über 500 eine
Aufgabe `money-gift` «unternehmerischen Grund belegen oder Vorsteuer korrigieren (Ziff. 415)». **Nicht
gebaut, weil es keinen Ort gibt**: ein Geschenk ist eine Position zu Preis 0 mit Grund (R68), aber der
**Einstand** fehlt – es gibt noch keinen Artikel, kein Stück und keine Kosten (kommt mit E8 «Artikel mit
Fassung»). Ohne Einstand lässt sich die Grenze nicht rechnen; eine Aufgabe ohne Betrag wäre geraten. Mit E8
neu ansetzen: Summe Einstand der Preis-0-Positionen mit Grund «Geschenk» je Empfänger und Jahr.

## Recht: offen nach der Prüfung vom November 2026

Umgesetzt am 21.11.2026: neue Fassungen von AGB, Datenschutz und Impressum (Vorlagen
`backend/app/assets/legal/*/2026-11-21.md`; AGB und Datenschutz übernimmt der Admin an jeder eigenen
Gesellschaft mit «Aus Vorlage übernehmen»), Schriften selbst ausgeliefert, Firebase erst bei
Anmeldung (Datenschutz am 16.12.2026 neu gefasst, `2026-12-16.md`: die Statistik ohne Lesezeit, Ladezeit und Formular-Schritte), Garantie mit Bedingungen (AGB Ziff. 11, nicht für reine Teilelieferungen), Satz am
Formular, keine Newsletter-Einladung ohne Häkchen, Knopf «Offerte zahlungspflichtig annehmen».
Offen:
- ~~Löschfrist Anfragen ohne Auftrag~~ und ~~EU-Vertreter (DSGVO Art. 27)~~: **entschieden
  21.11.2026 – beides nicht**, auf eigenes Risiko des Inhabers. Die Datenschutzerklärung verspricht
  keine feste Frist mehr (Ziff. 4: aufbewahren, solange nützlich; auf Wunsch sofort löschen).
- **Widerrufsfunktion (Richtlinie 2023/2673, ab 19.6.2026)**: für Endkunden aus der EU, die über
  `/dokument` annehmen, ein Knopf «Vertrag widerrufen». Heute nur Widerruf per Brief oder E-Mail
  (AGB Ziff. 12 mit Muster-Formular).
- **Rechtstexte in FR · EN · IT**: siehe «Website in weiteren Sprachen»; massgebend bleibt Deutsch.

## Garantie und Gewährleistung: Fragen an Jurist, Treuhänder, ESTV (21.12.2026, E8-Korrektur, Änderungsakte U30)

Die Regel ist gebaut (`domain/warranty`); offen ist, was nur Fachleute entscheiden:
- **Zweite Expertenrunde 21.12.2026** (`docs/history/2026-12-21-garantie-expertenrunde-2.md`, Änderungsakte U31):
  Hallenkran = bewegliches Werk (Inhaber), Pauschale 1 % gilt nicht (Inhaber). **Fehler der heutigen Regel, mit E9
  beheben:** gebraucht an Private in DE/AT/LI sind 24 Monate, ausser gesondert vereinbart (`legal_months` braucht das Land).
- **Jurist:** Bestätigen, dass ein Hallenkran ein bewegliches Werk ist (sonst gelten seit 1.1.2026 zwingend 5 Jahre und
  60 Tage, auch gegenüber Firmen – AGB Ziff. 10 wäre dort unwirksam). Eine eigene AGB-Ziffer
  für Garantie und Garantieverlängerung (Inhalt, Ausschlüsse, Übertragbarkeit). Rom I bei Kunden in DE/AT
  (zwingende Mindestfrist für Private). Werkvertrag mit Privaten: 24 Monate unabdingbar?
- **Treuhänder:** Garantieverlängerung auf eigenes Ertragskonto mit passiver Abgrenzung (Beginn der Auflösung). Die
  Pauschale 1 % gilt nicht (Inhaber); eine Rückstellung nur aus Erfahrungswerten (StP TG 30 Nr. 9).
- **ESTV:** Eine Garantieverlängerung, später getrennt von der Ware verkauft – bleibt sie Nebenleistung (MBI 16
  Ziff. 2.1) oder wird sie eine eigene Leistung?
- **Vorerst:** Verlängerung nur in CH und LI (Versicherungsteuer DE/AT, BFH XI R 16/17); **gebaut mit E10b** (U41).
- **Expertenrunde zur Garantieverlängerung 21.12.2026** (`docs/history/2026-12-21-garantieverlaengerung-expertenrunde.md`):
  gebaut mit Normalsatz 8.1 % fest, nur CH und LI (ohne Büsingen), nur mit dem Stück im selben Auftrag. **Offen für
  verbindliche Antworten:** ESTV (Auskunft nach Art. 69 MWSTG: Nebenleistung bzw. 8.1 % auch später verkauft) ·
  Aufsichtsrecht (Jurist, FINMA bzw. FMA in LI: keine Bewilligung als Versicherer, BGE 114 Ib 244 – Sicherheit mittel) ·
  Treuhänder (eigenes Ertragskonto, passive Abgrenzung linear ab Beginn der Verlängerung) · Jurist (Wortlaut der
  AGB-Ziffer) · Steuerberater DE/AT nur, wenn dort verkauft werden soll.
- **Mit E13:** die Verlängerung auch später separat verkaufen (dann steht das Lieferdatum fest und das ERP prüft «Garantie
  läuft noch»), «Garantie bis» am Stück, der Garantiefall an der Position (Preis 0 «Garantie» → Ursprungs-Stück,
  Frist geprüft, sonst Kulanz) und die Jahresauswertung der Garantiefälle (U31, U41).

## Überzeit älter als 12 Monate (ArGV 1 Art. 25 Abs. 2)

Der Arbeitsvertrag verlängert die Frist für den Ausgleich von Überzeit auf 12 Monate; was dann
nicht ausgeglichen ist, wird mit 25 % ausbezahlt. Eine Aufgabe dafür gibt es nicht (Inhaber
15.12.2026: vorerst ohne). Grund: das Stundenkonto weiss nicht, welche Freizeit welche
Überzeit-Woche ausgleicht. Ein Bau beginnt mit dem Entscheid, wie zugeordnet wird (z. B. älteste
Überzeit zuerst) – danach ist es eine Ableitung aus `overtime_due` und dem Stundenkonto.

## Website in weiteren Sprachen: was noch deutsch ist

Die Website baut jede Sprache vollständig, und der Server antwortet in der Sprache der Seite
(WEBSITE_PLAN Entscheid 136: Meldungen, Eingangsbestätigung, Newsletter mit Wortlaut der
Einwilligung, 404). Deutsch bleiben AGB, Datenschutz und Impressum: sie sind Dokumente der
Gesellschaft im ERP – je Sprache ein Dokument (Pflichtfeld je Sprache), `/agb` usw. wählt nach der
Sprache der Seite. Ebenso schreibt das ERP von Hand deutsch (Antworten auf Anfragen); die Sprache
einer Anfrage steht an ihrer Seite (`Seite: /fr/…`). Vor dem Start einer Sprache: eine Fachperson
liest gegen (Status `preview` → `live`).

## Automatische Freigabe einzelner Papiere

Nicht gebaut: Auftragsbestätigung und Quittung gibt immer ein Mensch frei («Prüfen und
freigeben», Verb `release`). Wer ein Papier von selbst freigeben will, entscheidet zuerst,
welches – WANN es ansteht, sagt schon `voucher_money.papers_due`; der leere Haken
`AUTO_RELEASE` ist im November 2026 entfernt worden.
