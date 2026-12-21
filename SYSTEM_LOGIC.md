# SYSTEM_LOGIC — die Regeln, wie sie sein sollen

> **Das vorher notierte Soll der Tests.** Jede Zeile ist ein prüfbarer Satz aus dem Zielbild
> `docs/konzept/neubau/zielbild-fassung-9.md` (Teil 4 Regeln, Teil 5.3 Tore) – dort steht der volle
> Wortlaut mit der Durchsetzung; hier steht er gekürzt, mit Etappe (`docs/konzept/neubau/bauplan.md` §6)
> und Stand. Bei Widerspruch gilt das Zielbild.
>
> Widerspricht der Code einem Satz, ist das ein **Befund** (`docs/backlog.md`), keine Korrektur
> dieser Datei. Nach jeder Etappe wird die Spalte «Stand» nachgezogen (Bauplan §8, D6):
> **offen** · **Gerüst Ex** · **gebaut in Ex**.
>
> Die Regeln des alten Kerns (vor E1) stehen in `docs/history/2026-12-neubau-e1-system-logic.md`.

## Regeln R1–R84

| Nr | Regel (gekürzt) | Etappe | Stand |
|---|---|---|---|
| R1 | Jedes Ding hat genau eine 9-stellige Objektnummer ohne Buchstaben; die Rechnungsnummer ist die Objektnummer des Rechnungspapiers, vergeben mit «Freigeben». | E2 | gebaut in E2 |
| R2 | Jedes Stück, auch eines mit Inhalt, ist ein Ding mit eigener Nummer; keine Gruppe über Stücken, kein Suffix. | E9 | gebaut in E9 – je Stück eine Objektnummer (`objects.TYPES["piece"]`, Tabelle `pieces`, Migration 234), der Inhalt als Zahl am Stück; Wächter «kein Suffix-Feld» (`test_e9_stueck`) |
| R3 | Eine Fassung heisst `<Nummer>-<n>`, n ab 1, lückenlos je Artikel bzw. Vorlage. | E2 | gebaut in E2 (Vorlage) |
| R4 | Ein Strich nach einer Objektnummer bedeutet überall Fassung, sonst nichts. | E2 | gebaut in E2 |
| R5 | Jedes Geldereignis trägt eine lückenlose Journalnummer je eigener Gesellschaft; Rechnung bzw. Gutschrift und Geldereignis stehen 1:1. | E2 | gebaut in E2; Gutschrift und Rechnung Stornogebühr in E5a (I18) |
| R6 | Am Stück gespeichert sind nur Tatsachen; als Zustand nur «gesperrt» (mit Grund) und «verschrottet». | E9 | gebaut in E9 – gespeichert nur Tatsachen (`pieces` · `piece_moves` · `piece_marks` append-only); der Zustand ist abgeleitet (`domain/piece.state`), als Marke nur gesperrt · aufgehoben · verschrottet, je mit Grund (`reason NOT NULL`) |
| R7 | Verschrottet ist endgültig. | E9 | gebaut in E9 – Trigger `piece_final` weist jede Zeile nach «verschrottet» ab (Ort, Marke, Auftrag), Gegenprobe im Test |
| R8 | Ein Stück ist in höchstens einem laufenden Auftrag. | E9 | gebaut in E9 – Index `uq_order_pieces_running` (ein laufender je Stück) und `pieces.grip` mit 409 `running`; Gegenprobe: die Datenbank allein weist ab |
| R9 | Rückverfolgung (einzeln · Los · ohne) und «sicherheitsrelevant» sind am Artikel Pflichtwahl ohne Vorbelegung. | E8 | gebaut in E8 (`domain/article.gaps`, Lücke am Feld `content.trace` · `content.safety`, dazu Reifegrad) |
| R10 | «einzeln» wird ganz gescannt, «Los» als Stück plus Menge, «ohne» braucht keinen Scan. | E10 | Teil E10a – «‹Schritt› erledigen» je Stück mit Scan; ohne Scan braucht ein Stück mit Rückverfolgung «einzeln» oder «Los» einen Grund, «ohne» nicht (`domain/steps.scan_problem`); die Menge eines Loses mit E13 |
| R11 | Eine Menge kleiner als der Inhalt lässt den Rest im Stück; ein gescanntes Stück entsteht nie neu. | E12 | offen |
| R12 | Der Eingang verlangt Los und Zeugnis nach Rückverfolgung und hält den Einstand fest; ohne Zeugnis nichts in ein sicherheitsrelevantes Produkt. | E9 | Teil E9 – der Eingang vom Lieferanten verlangt Los bei Rückverfolgung «Los» und ein Zeugnis bei «Los» oder «Einzeln» mit sicherheitsrelevant (`pieces.trace_needs`, am Feld `lot` · `certificate`, Pflichtfeld `piece.certificate`), der Einstand aus der Ware-Zeile (`line`); «nichts in ein sicherheitsrelevantes Produkt» offen bis E10/E11 (Schritte) |
| R13 | Ort ist ein Zeiger auf genau einen Halter (Stück, Person, Firma), ohne Zyklen; jedes Stück ausser verschrottetem hat einen Ort. | E9 | gebaut in E9 – der Ort ist der jüngste Halter (`piece_moves`): ein Stück (Lagerplatz), eine Person oder Firma; ohne Zyklus (`domain/piece.move_problem` ↔ `assert_move`, am Feld `holder`); ohne Angabe die Gesellschaft |
| R14 | «Frei bei uns» = unser Eigentum, Halter-Kette bei uns, nicht gesperrt, in keinem laufenden Auftrag. | E9 | gebaut in E9 – `domain/piece.where` · `state`: Eigentum, Kette bei uns (Wurzel eine eigene Gesellschaft), nicht gesperrt, in keinem laufenden Auftrag, kein Betriebsmittel; Wächter «Mietgerät beim Kunden ist nie Bestand» mit Gegenprobe |
| R15 | Eigentum folgt dem jüngsten nicht stornierten Beleg mit dem Stück, sonst der Herkunft; der Schluss setzt nie Eigentum. | E4 · E9 | Gerüst E4 (die Pflichtwahl am Beleg, `vouchers.ownership`); E9: Eigentum aus der Herkunft – vom Kunden bleibt es seins (`domain/piece.owned_by_us`); «jüngster Beleg mit dem Stück» offen bis E13 (Lieferung) |
| R16 | Verbautes gehört dem Eigentümer des Trägers; ändert sich dadurch Eigentum, entsteht «Verrechnen». | E12 | offen |
| R17 | Eine Sperre endet, wenn ein Auftrag das Stück greift; wer Gesperrtes, Verbautes oder Verkauftes greift, nennt einen Grund. | E9 | gebaut in E9 – `pieces.grip`: ein gesperrtes Stück greift nur, wer einen Grund nennt (am Feld `reason`), das schreibt die Marke «aufgehoben»; Verbautes und Verkauftes mit E10/E13 |
| R18 | Ein Betriebsmittel zählt nie als Lager und wird belegt, nie verbraucht. | E9 | gebaut in E9 – ein Stück eines Betriebsmittels ist nie «frei bei uns» (Zustand «bei uns, nicht frei»), zählt nie zum Bestand; belegen mit E10 |
| R19 | Artikel und Vorlage ändern sich nur durch eine neue Fassung; eine freigegebene Fassung ändert sich nie. | E2 · E8 | gebaut in E2 (Vorlage) und E8 (Artikel: `versions` append-only, eine neue nur mit einer Änderung, `article.same_problem` ↔ `assert_changed`) |
| R20 | Bei einer neuen Artikel-Fassung ist «austauschbar?» Pflichtwahl; «Nein»/«unsicher» gibt eine neue Nummer, «Ja» die nächste Fassung. | E8 | gebaut in E8 (`article.change_gaps` · `needs_new_number`; zur Wahl nur Ja · Nein – «unsicher» ist seit 21.12.2026 «Nein», U26; «Ja» fragt die Vorfassung: aufbrauchen (Tag freiwillig) · gesperrt; der neue Artikel zeigt auf den alten, `articles.replaces_object_id`) |
| R21 | Eine Freigabe braucht einen Grund und keine Lücke. | E2 · E8 | gebaut in E2 (Vorlage) und E8 (Artikel, `article.release_problem` ↔ `assert_release`) |
| R22 | Ändert eine Fassung eine Prüfung (oder ist ein sicherheitsrelevanter Artikel «austauschbar: Ja»), gilt sie erst nach einer zweiten Person. | E8 · E11 | Teil E8: sicherheitsrelevant (vorher oder jetzt) und «austauschbar: Ja» → wartet auf die zweite Person (`article.needs_second`); Prüfungen kommen mit E11 |
| R23 | Freigeben darf, wer die Fähigkeit dafür hat; die zweite Person ist eine andere, auch extern per Link. | E2 · E8 | Teil E8: freigeben und bestätigen mit Fähigkeit «Konstruieren» oder Admin, bestätigen nie, wer freigab (`article.confirm_problem`, Inhaber 21.12.2026: intern, immer); extern per Link offen (E11) |
| R24 | Ein Auftrag läuft nach der Fassung beim Anlegen; eine neue erreicht ihn nur als vorgeschlagene Abweichung. | E2 · E11 | Gerüst E2 (Fassung fest; Abweichung offen) |
| R25 | Jedes Stück trägt die Artikel- und Vorlage-Fassung, nach der es entstand; nur «auf -n bringen» ändert sie. | E9 | Teil E9 – jedes Stück trägt die Artikel-Fassung `version_n`, nach der es entstand (nie geändert); E10a: neue Stücke am Start eines Auftrags (Herkunft «gemacht») – ihre Vorlage-Fassung ist die des Auftrags (fest, R24); «auf -n bringen» offen |
| R26 | Der Scan weist ein Stück einer gesperrten oder noch nicht gültigen Fassung beim Verbauen und Hinausgeben ab. | E13 | offen |
| R27 | «Entstehen neu» braucht eine freigegebene Artikel-Fassung; ein Muster wird nie verkauft. | E9 · E13 | gebaut in E9 – ohne freigegebene Fassung entsteht kein Stück (`pieces._version_for`, am Feld `n`); Muster mit E13 |
| R28 | Eine Vorlage ist Start · Schritte · Schluss; die Schritte laufen der Reihe nach, je Stück. | E2 · E10 | gebaut in E10a – Start ohne Stück · neue Stücke · vorhandene Stücke, Schritte mit Was, Text, Wer (Fähigkeiten), Wo, immer · manchmal (`domain/template`); je Stück der Reihe nach (`domain/steps.done_problem`, 409 `order`), Stand abgeleitet aus `step_facts` (append-only, Migration 235) |
| R29 | Ein Schritt ist erledigt, wenn alle Prüfpunkte beantwortet sind; ein Verb «‹Schritt› erledigen», ein Endpunkt. | E10 · E11 | Teil E10a – ein Verb, ein Endpunkt `POST …/steps/{n}/done`; Prüfpunkte mit E11 |
| R30 | Je Auftrag, Schritt, Stück, Prüfpunkt und Durchlauf gilt genau eine Antwort; Berichtigen mit Grund. | E11 | offen |
| R31 | Jeder Prüfpunkt ist Pflicht für jedes Stück; ohne Soll kann er nie «nicht gut» sein. | E11 | offen |
| R32 | Nicht gut ist ein Befund: nacharbeiten höchstens n-mal, danach gesperrt; «sperren» sperrt sofort. | E11 | offen |
| R33 | Prüft «jemand anderes», bestätigt eine Person, die den Schritt am Stück nicht erledigt hat; bis dahin wartet das Stück. | E11 | offen |
| R34 | Wer einen wartenden Schritt trotzdem erledigt, wird nicht abgewiesen: Abweichung mit Namen, der Schluss hält das Stück. | E11 | offen |
| R35 | Prüfen am Foto ist erlaubt, ausser bei sicherheitsrelevanten Artikeln und «nur vor Ort»; vermerkt. | E11 | offen |
| R36 | «Nicht nötig» an einem «manchmal»-Schritt mit Namen und Grund; fallen Prüfpunkte weg, bestätigt eine zweite Person. | E10 · E11 | Teil E10a – «Nicht nötig» nur an «manchmal», mit Grund, für alle Stücke, die ihn noch nicht erledigt haben (`domain/steps.skip_problem`); die zweite Person mit E11 (T8) |
| R37 | Ein Prüfpunkt fällt nur als Abweichung mit Grund und zweiter Person weg. | E11 | offen |
| R38 | Jede Abweichung hat Grund und Namen; berührt sie Geld, fragt das System «verrechnen?». | E11 | offen |
| R39 | Ein Schritt wartet auf sein Material ohne Zustand; fehlendes Material ist eine Zeile. | E12 | offen |
| R40 | Material liegt dort, wo das Stück liegt; aus welchen Stücken genommen wird, sagt der Server (älteste zuerst). | E12 | offen |
| R41 | Der Schluss gilt für jedes Stück: gute → Lager oder Kunde, gesperrte → bleiben oder zurück. | E13 | offen |
| R42 | Hinaus und Papiere nur für Stücke mit allen Prüfpunkten gut, ohne offene Prüfung oder Befund, mit gültiger Fähigkeit. | E13 | offen |
| R43 | Die Konformitätserklärung nur für gute Stücke, unterschrieben von einer bevollmächtigten Person, nie von der KI. | E13 | offen |
| R44 | Der Ausgang ist abgeleitet; ein Auftrag ohne Stück ist erfüllt, wenn jeder Schritt erledigt oder «nicht nötig» ist. | E2 · E10 | Teil E10a – «fertig» abgeleitet (`domain/steps.Progress.finished`, `services/steps.finished`), auch mit Stücken; der Ausgang je Stück mit E11/E13 |
| R45 | Steht im Start «Geld vorher», beginnt die Arbeit erst mit Zusage bzw. bezahlter Anzahlung. | E4 | gebaut in E4 (`money_before`, seit Migration 224 abgeleitet aus der Verrechnung `billing` der Fassung, Offerte, Zusage per Link und von Hand, Anzahlungsrechnung; Tor T2) – die Arbeit hinter dem Schloss kommt mit E10 |
| R46 | «Gehört zu» zeigt auf höchstens einen Auftrag, ohne Zyklus; Stunden, Kosten, Fortschritt rechnen hoch. | E14 | offen |
| R47 | Eine Fähigkeit «mit Nachweis» gilt nur an Tagen mit gültigem Nachweis-Dokument. | E13 | offen |
| R48 | Ein Prüfpunkt kann ein Papier im Schluss verlangen; welche, steht in der Vorlage des Betriebs. | E13 | offen |
| R49 | Aufgaben sind abgeleitet; eine Person, eine genommene Aufgabe; genommen am Datensatz. | E10 | gebaut in E10a – je Auftrag und Schritt EINE Aufgabe `step:<Auftrag>:<n>`, solange ein Stück dort steht und T2 offen ist, Fähigkeit: eine der Liste «Wer» genügt; «Nehmen» am Zeichen der Stelle (`TakeTask`) |
| R50 | Gestempelte Zeit gehört der genommenen Aufgabe; Zuordnen ändert nie die Arbeitszeit. | E10 | gebaut in E10a – jedes «Nehmen» und «Loslassen» mit Zeitpunkt (`task_takes`), jede gestempelte Minute gehört dem jüngsten davor (`domain/steps.assign`), die Stempel bleiben unberührt; Summe = gestempelt (I39, Test) |
| R51 | Stunden je Person und Auftrag sind auswertbar – für die Person und den Admin. | E10 | gebaut in E10a – am Auftrag (der Admin alle, sonst die eigenen) und in der Zeitkarte je Monat (`GET /erp/time/{nr}/orders`, selbst · Admin); die Jahresauswertung mit E10b |
| R52 | Ein Termin liegt am Start, an einem Schritt oder am Schluss und gehört dem Auftrag, nie der Vorlage. | E2 · E14 | Gerüst E2 (Termine am Auftrag) |
| R53 | Ein Schritt mit Termin belegt Personen und Betriebsmittel; Konflikte warnen, sperren nie. | E14 | offen |
| R54 | Eine Frist ist «gültig bis» an einem Dokument; fällig wird eine Aufgabe «Starten», nie still ein Auftrag. | E14 | offen |
| R55 | Ein Prüfintervall am Artikel füllt «gültig bis» nur vor (Datum oder Betriebsstunden, das frühere). | E14 | offen |
| R56 | «Nicht mehr erinnern» an einer Frist ist eine Tatsache mit Grund. | E14 | offen |
| R57 | Kein Offline-Arbeiten; Nachgetragenes trägt Grund und «ohne Scan». | E10 | gebaut in E10a – jede Tatsache trägt `scanned`, ohne Scan an einem rückverfolgten Stück mit Grund; Zurücknehmen gleich danach (60 s) ohne Grund, sonst mit Grund, nie gelöscht |
| R58 | Ein Beleg hat genau eine Partei und Richtung und hängt an einem Auftrag oder einer eigenen Gesellschaft (mit Kostenart). | E2 · E6 | Gerüst E2 (Beleg am Auftrag); gebaut in E6 (E6-1: der Ausgabe-Beleg `out` je Auftrag und Lieferant bzw. je Gesellschaft, Lieferant und Kostenart aus `domain/cost_kinds`; ein Beleg `in` nur am Auftrag – Checks `ck_vouchers_one_place` · `ck_vouchers_in_order`, Index `uq_vouchers_company_party_kind`, Migration 229; Invarianten I34 «ein Ort je Beleg» und I35 «jede Lieferantenrechnung mit ihrem Dokument im Feld `money.bill` und einer Nummer, eindeutig je Gesellschaft und Lieferant»; E6-2: die Einfuhr steht am Beleg der belastenden Partei – Spediteur oder Zollverwaltung –, Dokument im Feld `money.import`, I35 auch für sie; Bezugskosten nur am Auftrag, I36; E6-3: eine Belastung der Bankdatei bucht am Ausgabe-Beleg der Lieferantenrechnung, deren Zahlungsreferenz sie nennt – nur über die Referenz, und bezahlt genau diese Rechnung (`pays_id`), Migration 231, I38) |
| R59 | Geld ändert nur der Beleg. | E2 | gebaut in E2; E3: Geldereignisse schreiben nur `services/invoices` und `services/payments` (Wächter `test_geld.test_r59…`); E6-1: dazu `services/expenses` (die Lieferantenrechnung) – Geldereignisse und -zeilen nur in diesen drei, Positionen nur in `services/money` (Verkauf) und `services/expenses` (Einkauf) |
| R60 | Eine gestellte Rechnung ändert sich nie; Korrektur nur durch Storno bzw. Gutschrift mit Nummer und Datum des Originals. | E2 · E5 | gebaut in E5a (`services/credits`: Gutschrift je Rechnung – ganz, je Position, Betrag je Satz – höchstens der Rest je Satz und je Position, Invarianten I23 · I24 · I30 (eine Ausbuchung mindert wie eine Gutschrift); Papier «Gutschrift» mit «Auftrag | Rechnung <Nr>» und «Rechnung vom», eingefroren wie die Rechnung; Storno als feste Handlung mit Gutschriften und optionaler Stornogebühr mit Pflicht-Rechtsgrund Entgelt · Schadenersatz, I26) |
| R61 | Die Schlussrechnung zieht Anzahlungs- und Teilrechnungen je Satz ab; Σ Steuer = Steuer der Gesamtleistung. | E4 | gebaut in E4 (`money.final_rows`: Netto und Steuer je Satz für sich; Invariante I22, Gegenprobe «nur netto» rot) |
| R62 | Als Lieferung verrechnet wird nur ein gutes Stück, ein gesperrtes nie (die Arbeit ist eine Leistungszeile). | E13 | offen |
| R63 | Steuer je Position, Steuercode mit Gültigkeit nach Leistungsdatum, gerundet je Satz auf der Summe. | E2 | gebaut in E2; E5 Runde 2 G: der Code folgt dem Ort der Leistung (`domain/vat_place.decide` aus Art, Ort der Arbeit, Anschrift, Firma/UID, Lieferbedingung, Montage; Codes `abroad` · `damages`; Halt mit Feld; die Entscheidungstabelle als Fälle im MWST-Soll); R1: der Ort der Arbeit nur mit Auslandsbezug gefragt, sonst Halt am Feld `lines.{i}.work_place`, Ergebnisse unverändert; E5b-2: Ware mit Code `export` trägt Zolltarifnummer und Ursprung (Zollwert bei Preis 0), Halt an Schlussrechnung und Proforma am Feld `lines.{i}.…`; jedes Papier mit Export verlangt Lieferbedingung und Ort; die Proforma ist eine Rechnung über 0 (Geldzeile `export` 0.00/0.00, «Wert für Zollzwecke») und löst wie jede Ausfuhr die Aufgabe Ausfuhrnachweis aus (I28) |
| R64 | Jedes Geldereignis trägt Gesellschaft, Gegenpartei, Daten, Periode, Beträge je Steuercode, Währung (mit Kurs), Dokument, Bezug. | E2 · E5 | gebaut in E5b (E5b-1: Verkauf in CHF oder EUR aus dem Land der Rechnungsanschrift, änderbar bis zum ersten Papier; jedes Geldereignis in EUR mit `rate` · `rate_source` · `rate_date` – Monatsmittel der ESTV aus `fx_rates`, eine Zahlung mit dem Betrag der Bank, die Gutschrift mit dem Kurs ihrer Rechnung; jede Geldzeile mit `net_chf` · `tax_chf`; ohne Kurs hält das Papier mit Satz, Aufgabe `money-rate:<Währung>:<Monat>` – `services/fx`, Migration 227, Invarianten I29 · I33; E5b-2: der Betrag der Bank in CHF höchstens 10 % neben dem Monatskurs – sonst abgewiesen am Feld `chf` (in der Bankdatei steht die Zeile «ohne Zuordnung» mit dem Satz, die übrigen buchen), ohne Monatskurs keine Prüfung; bar mit CHF hat die Quelle «Kasse» – Migration 228; E6-2: die Einfuhr ist ein eigenes Geldereignis `import` mit genau einer Zeile Code `import` – Netto 0, die Einfuhrsteuer aus der Veranlagungsverfügung, immer CHF; Bezugsteuer `acquisition` mit Netto aus der Rechnung und Steuer nur abgeleitet (`money.acquisition_tax`), nie gespeichert und nie gedruckt – Invariante I36) |
| R65 | Eine Zahlung vor jeder Rechnung erzeugt den Steuerpunkt an ihrem Datum (Quittung). | E3 | gebaut in E3 (`payments.record`: Papier «Quittung», `tax_point` = Valuta; die Rechnung danach zeigt «Bereits erhalten» und trägt im Zahlteil den Rest; eine Rückzahlung davon vor der Rechnung korrigiert die Steuer mit «Gutschrift zur Quittung», I32); E5 Runde 2 G: Pflichtzeile «Für: … gemäss Offerte <Nr> vom <Datum>», 0 % ohne Steuerzeile mit Pflichtsatz – `payments.receipt_for`) |
| R66 | In einer gesperrten Periode entsteht kein Geldereignis; ein verspätetes bekommt die nächste offene Periode. | E2 | gebaut in E2 |
| R67 | Der Zahler darf eine andere Partei sein als der Rechnungsempfänger. | E3 | gebaut in E3 (`payer_object_id`: Person oder Firma, vorbelegt die Partei) |
| R68 | Preis 0 verlangt einen Grund: Garantie · Kulanz · Muster · Geschenk. | E2 | gebaut in E2 |
| R69 | Zu zweit, wenn Geld hinausgeht, eine Prüfung wegfällt oder sich ändert, oder ab CHF 500 Wert verloren geht. | E7 · E9 | Teil E7 (Zahlungsdatei der Löhne): **wählbar je Gesellschaft** (Inhaber 21.12.2026) – der Admin hinterlegt eine zweite Person (`company_settings.pay_checker_object_id`); hinterlegt = nie allein, niemand hinterlegt = allein. Teil E9 (Verlust): **dieselbe zweite Person** (Inhaber 21.12.2026, «wie beim Lohn») – Verschrotten ab CHF 500 Einstand oder ohne Preis braucht den unterschriebenen «Auftrag zum Verschrotten» (Feld `piece.scrap`), wer verschrottet, ist nie sie selbst (T12); «eine Prüfung fällt weg oder ändert sich» offen bis E11 |
| R70 | Ein Papier geht nur durch einen Menschen hinaus; die KI bereitet vor und zählt nie als Person. | E2 | gebaut in E2 |
| R71 | Ein Buchungsbeleg ist nie löschbar; der Datei-Bucket hält ≥ 11 Jahre. | E0 · E2 | Gerüst E0 · E2 (Rechnungspapier nie löschbar) |
| R72 | Der Einstand in CHF hängt am Stück aus der Belegzeile; fehlt er, heisst es «ohne Preis», nie 0. | E6 · E12 | Gerüst E6 (der Einstand je Ware einer Lieferantenrechnung am Auftrag, `money.landed`, I37); E9: am Stück aus seiner Ware-Zeile (`pieces.costs`: Einstand der Zeile ÷ Menge × Inhalt bei gleicher Einheit, sonst je Stück), sonst «ohne Preis» (`None`, nie 0); nur Ware am Auftrag – an der Gesellschaft tragen Lieferantenrechnungen nur Kosten |
| R73 | Miete hat den Steuercode «Vermietung», nur Inland, Zahlungsfrist > 0. | E15 | offen |
| R74 | Ein Auftrag hat höchstens einen Nachfolger; nach einem Halt nur die älteste verpasste Lieferung plus Aufgabe; Miete holt nach. | E15 | offen |
| R75 | Ein Lieferstopp ist eine Aufgabe ab der 2. Mahnung, nie selbsttätig; Miete ab der 3. «Gerät zurückholen?». | E15 | Gerüst E5a: nur der Hinweis an jedem anderen offenen Auftrag der Partei ab der 2. Mahnung (`reminders.hint`, `MoneyOut.delivery_hint`); die Aufgabe kommt mit E15 |
| R76 | «Kündigen zum <Datum>» lässt die Kette bis dahin laufen; «sofort» = heute. | E15 | offen |
| R77 | Der Kern kennt keine Kontonummer; Buchungen entstehen später aus Geldereignissen. | E2 | gebaut in E2 |
| R78 | Eine Handlung steht nur an ihrem Datensatz; Liste, Feed und «Jetzt» haben keinen Knopf. | E2 · E10 | gebaut in E10a für «Nehmen» – nur am Datensatz (`detail-frame.TakeTask`), Feed und «Jetzt» öffnen nur; Wächter `frontend/scripts/nehmen.test.mjs` mit Gegenprobe |
| R79 | Ein Datensatz hat höchstens einen roten Hauptknopf; fehlt er, sagt eine Zeile, wer dran ist. | E2 | Gerüst E2 (Auftrag) |
| R80 | Ein Etikett zeigt einen Zustand und handelt nie. | E2 | offen |
| R81 | Die Suche findet und öffnet; das «+» legt an und spricht. | E2 | offen |
| R82 | Kein `<select>`: ≤ 3 Werte Segment, ≤ 7 Etiketten-Reihe, mehr Suchblatt. | E2 | Gerüst E2 (ESLint für Vorlage und Auftrag) |
| R83 | Jedes Wort der Oberfläche kommt aus dem Wörterbuch; verbotene Wörter kommen nie vor. | E0 · E2 | Gerüst E0 |
| R84 | Jedes Tor zeigt sich am Datensatz als Schloss mit einem Satz und dem, der es löst. | E2 | Gerüst E2 (T1, T7, T13) |

## Tore T1–T13

| Nr | Tor (`TORE`) | Satz | Etappe | Stand |
|---|---|---|---|---|
| T1 | `freigabe` | Eine Fassung mit Lücken oder ohne Grund lässt sich nicht freigeben. | E2 · E8 | gebaut in E2 (Vorlage) und E8 (Artikel, Code `gate_T1`, Feld der ersten Lücke) |
| T2 | `geld` | Steht im Start «Geld vorher», beginnt die Arbeit erst mit Zusage bzw. Anzahlung. | E4 | gebaut in E4 (`money.work_problem` ↔ `assert_work`, Code `gate_T2`): Schloss oben am Auftrag (`OrderOut.lock`), hält die Schlussrechnung |
| T3 | `zweite` | Prüft eine zweite Person, wartet das Stück – nie prüft, wer es gemacht hat. | E11 | offen |
| T4 | `nacharbeit` | Nicht gut → nacharbeiten; nach dem letzten erlaubten Mal ist das Stück gesperrt. | E11 | offen |
| T5 | `gesperrt` | Ein gesperrtes Stück geht nicht als geliefert hinaus und wird nicht als Lieferung verrechnet. | E13 | offen |
| T6 | `hinaus` | Hinaus und Papiere nur, wenn alles gut, geprüft, ohne Befund und mit gültigem Nachweis. | E13 | offen |
| T7 | `rechnung` | Rechnung am Schluss nur über gute Stücke; Preis 0 nur mit Grund; Miete nur Inland, Frist > 0. | E2 · E13 · E15 | Gerüst E2 (Preis 0, Rechnung nur am Schluss) |
| T8 | `manchmal` | «Nicht nötig» braucht Namen und Grund; fallen Prüfpunkte weg, bestätigt eine zweite Person. | E11 | offen |
| T9 | `fassung2` | Wer eine Prüfung ändert, braucht eine zweite Person – bis dahin gilt die alte Fassung. | E8 · E11 | Teil E8: `domain/article.pending_problem` – die wartende Fassung gilt nicht, die vorherige bleibt gültig (`article.states`); Prüfungen mit E11 |
| T10 | `fassung_scan` | Ein Stück einer gesperrten oder noch nicht gültigen Fassung wird beim Scan abgewiesen. | E13 | offen |
| T11 | `zahlungsdatei` | Eine Zahlungsdatei geht erst hinaus, wenn eine zweite Person sie freigibt. | E7 | gebaut in E7 – `domain/pay_check.second_problem` (Tor, `gates.require`, 409 `gate_T11`); offen nur, solange an der Gesellschaft niemand hinterlegt ist (Entscheid des Inhabers, siehe R69) |
| T12 | `verlust` | Ein Verlust ab CHF 500 bestätigt eine zweite Person. | E9 | gebaut in E9 – `domain/piece.loss_problem` (Tor, `gates.require`, 409 `gate_T12`): ab CHF 500 oder ohne Preis mit hinterlegter zweiter Person nur nach ihrer Unterschrift auf dem Papier «Auftrag zum Verschrotten»; niemand hinterlegt = allein (wie T11) |
| T13 | `periode` | In einer abgeschlossenen Periode entsteht nichts mehr. | E2 | gebaut in E2 |
