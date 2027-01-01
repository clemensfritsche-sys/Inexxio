# Änderungsakte – was entschieden ist, was umgesetzt wird, was offen ist

> **Der eine Ort für Entscheide des Inhabers.** Jeder Punkt hat eine Nummer, die bleibt. Ein
> Entscheid wird hier eingetragen, bevor oder während er umgesetzt wird; erledigt heisst: mit
> Commit. Grundlage: die Gesamtprüfung vom 09.11.2026 (`docs/history/2026-11-09-gesamtpruefung.md`).
> Grundsätze: funktioniert (robust) · so einfach wie möglich · so günstig wie möglich.

Stand: 09.11.2026

## 1. Entschieden: bleibt so

| Nr. | Thema | Entscheid |
|---|---|---|
| E1 | Gutschrift-Nummer (4a) | Bleibt am Beleg – dort sichert die Datenbank, dass keine Nummer doppelt vorkommt. |
| E2 | Lieferantenrechnung nach dem Buchen ersetzen (Befund F1) | ~~Bleibt vorerst, wie es ist.~~ **Überholt durch U134** (31.12.2026). |
| E3 | Arztzeugnis geht beim Nachreichen zur KI (Befund F3) | Bleibt so. |
| E4 | Umlagern und Inventur ohne Auftrag | ~~Bewusst nicht möglich. Jede Bewegung eines Stücks geht durch einen Auftrag.~~ **Überholt durch U89** (25.12.2026): «Umlagern» gibt es, zum Kunden bei offener Arbeit oder fehlendem Geld nur mit Grund. |
| E5 | Eine E-Mail-Adresse je Person | Bleibt so. |
| E6 | Verlauf einer Firma wandert mit der Person, wenn sie die Stelle wechselt | Bleibt so. |
| E7 | Zwei-Faktor-Anmeldung für den Admin | **Bewusst nicht.** |
| E8 | Ausführen über MCP | Kommt später (siehe `docs/konzept/mcp.md`). |
| E9 | Ereignis-Verzeichnis für das Log | **Nicht gewünscht.** Im Log steht, was passiert ist – keine zusätzlichen Regeln. |
| E10 | Belege ohne Ware (Leistungs-Artikel, V5) | **Nicht umsetzen.** |
| E11 | Lohn-Export der Zeiterfassung | **Nicht gewünscht.** |
| E12 | Mengen in m/kg/l als «Gebinde mit Menge» (V4) | **Nicht umsetzen** – die Logik Instanz · Charge · Einzelinstanz (Menge immer 1) bleibt. |
| E13 | Handgriffe aus fremden Mails (V9) | **Bleibt, wie es ist** – keine Sonderlogik. |
| E14 | Klick-Tests der Oberfläche (V8b) | **Nicht gewünscht.** |

## 2. Freigegeben: wird umgesetzt

| Nr. | Thema | Was genau | Stand |
|---|---|---|---|
| U1 | MCP härten (F7) | Rückkehr-Adressen nur Claude (claude.ai, claude.com) und der eigene Rechner (Claude Code); Erneuerung genau einmal und an den Client gebunden, 30 Tage; jeder Zugang nennt Umgebung und Empfänger; die volle Rückkehr-Adresse steht auf «Claude verbinden». | erledigt (Migration 180) |
| U2 | KI-Kosten zählen immer (F8, Teil) | Jeder KI-Aufruf wird sofort für sich gespeichert – der Deckel sieht ihn auch, wenn das Gespräch danach abbricht; kein zweites Bezahlen ohne Zählen. | **zurückgestellt** – geht nur, wenn das unveränderliche Log ausserhalb der Antwort geschrieben wird; das ist nicht einfach und elegant (Bedingung des Inhabers). Das Risiko ist klein (nur wenn der Dienst mitten in einer Antwort stirbt). |
| U3 | Beträge (F10) | EIN Betrags-Leser für alles; nimmt «1'234.50», «1’234.50», «1 234,50». | erledigt (`domain/number`) |
| U4 | Kundendaten | Jede Person mit ERP-Zugang (Mitarbeitende, Admin) darf Kundendaten ändern. Rollen und die Daten von Mitarbeitenden bleiben beim Admin. | erledigt (`policy` `person.edit` · `person.staff`, `may_edit`) |
| U5 | Rechte an EINER Stelle | `domain/policy.py`: «darf diese Person das – und wenn nicht, warum?» Alle verstreuten Rollenprüfungen (≈60 in 20 Dateien) dorthin; ein Wächter verbietet neue daneben. Im Frontend kommt «darf» vom Server statt aus der Rolle. | erledigt (`domain/policy`, Wächter `test_policy`) |
| U6 | Fehler: EIN Modell, überall gleich | Eine Fehlerart in der Fachschicht (`Rejected`: nicht gefunden · nicht erlaubt · passt nicht · Konflikt), EIN Übersetzer in die Antwort, überall dieselbe Form `{code, message, field?}`; im Frontend EINE Anzeige. Keine Web-Ausnahmen mehr in `domain/`. | erledigt (`domain/errors`, Wächter `test_errors`) |
| U7 | Frontend lädt überall gleich | Die ~26 Stellen, die noch von Hand laden, gehen über React Query (Cache, Neu-Laden nach jeder Änderung, Fehlermeldung); ein Wächter verbietet das Laden von Hand. | erledigt (Wächter `scripts/queries.test.mjs`; Konto mit demselben Query-Client) |
| U8 | Ein Dialog-Baustein | Die sechs eigenen Dialoge (Anmelden, Scannen, «+», Passkey-Hinweis, Rückkehr vom Link, `controls.Dialog`) auf EINEN Baustein (Fokus, Escape, Hintergrund). | erledigt (`lib/use-dialog.ts`, Wächter `scripts/dialog.test.mjs`) |
| U9 | Grosse Dateien teilen | Ohne Verhaltensänderung: `voucher_actions.py` (1'339 Zeilen) nach Stufen; die Logik aus `routers/orders.py` (962) in einen Dienst; `mailbox.py` (938) in Abgleich und Senden. | erledigt (Beleg in `voucher_rules` · `voucher_input` · `voucher_offer` · `voucher_billing` · `voucher_actions`; Auftragsansicht in `services/order_view` (Router 962 → 581 Zeilen); `mail_parse` aus `mailbox`) |
| U10 | Browser-Schutzregeln (CSP) | Was gefahrlos geht: kein `unsafe-eval`, keine Platzhalter-Domains (`*.a.run.app`, `*.googleapis.com`) – nur die genauen Adressen. | erledigt, soweit gefahrlos (genaue Google-Adressen, der eigene Dienst statt `*.a.run.app`); `unsafe-inline`/`unsafe-eval` bleiben – Next-Export, Google Maps und der Scanner brauchen sie, ohne Test im Browser nicht entfernbar |
| U11 | Prod-Backup | Vor dem Go-live: Point-in-Time-Recovery auf Prod einschalten, eine Rückspiel-Probe; der Deploy prüft, dass es an ist. | offen – bei Go-live |
| U12 | Ferien im unbezahlten Urlaub (V2) | Ein freier Tag mitten in einem ganztägigen unbezahlten Urlaub baut keine Ferien auf (`timekeeping._accrues`, `covering`). | erledigt |
| U13 | Mails nie doppelt, nie verloren (V3) | Gmail vergibt die Kennung selbst (eine eigene ersetzt es, 14.12.2026): Gmails Nummer wird nach dem Senden sofort festgehalten (`mail.sent`), der Abgleich holt eine eigene Mail nie herein; Gmails `Message-ID` steht an der Nachricht. Dasselbe Postfach neu verbunden macht weiter, wo es aufhörte; ist Gmails Stand zu alt, kommen alle Mails seit dem letzten Abgleich, seitenweise. | erledigt |
| U14 | Rechnungsdatum (F9) | Unsere Rechnung trägt immer den Tag, an dem sie gestellt wird; nur eine Lieferantenrechnung trägt das Datum auf ihrem Papier. | erledigt |
| U15 | Eine Meldestelle (V7) | `core/report.py`: `info` · `warn` · `error`, eine JSON-Zeile mit Stufe; auch `logging` geht dorthin. Mail bei ERROR: einmal `infra/setup-meldungen.sh PROJEKT EMAIL`. | erledigt (Mail-Alarm: Skript einmal ausführen) |
| U16 | Dienstleistung an Private im Ausland (V1) | Dritter 0-%-Satz «Nicht im Inland steuerbar» (Vermerk MWSTG Art. 8 Abs. 1). Geht die Rechnung an eine **Firma** im Ausland: Reverse Charge mit ihrer MWST-Nr.; an eine **Privatperson**: nicht im Inland steuerbar, ohne Nummer (`vo.vat_choices(business=…)`, `voucher_head.recipient_business`). | erledigt |
| U17 | 7-Tage-Regel für alles und alle (seit U63: Stempel trägt die Administration bis zur Lohnabrechnung nach) | Kein Stempel, keine Absenz, keine Buchung, kein Vertrag, kein Feiertag älter als 7 Tage – auch nicht durch den Admin (`domain/timekeeping.closed`). Ein Vertrag ändert sich nur durch einen neuen Vertrag; die Vergangenheit korrigiert eine Buchung im offenen Zeitraum. Ein Nachweis lässt sich jederzeit nachreichen (er ändert keine Zahl). | erledigt |
| U18 | Frontend schneller laden (V8a) | Die Detailansichten und das «+» laden erst beim Öffnen (`next/dynamic`): beim Öffnen des ERP 1'468 → 1'024 KB JavaScript. | erledigt |
| U19 | Das Schloss: vertrauliche Dokumente, Notizen und Mails (05.12.2026) | Im bestehenden Entwurf und im Verlauf ein Schloss: nur die gewählten Mitarbeitenden sehen es (zuerst nur, wer es anlegt), der Admin immer, die KI nie (auch nicht über MCP oder für den Admin). Wer nicht darin steht, sieht nichts – keine Kachel, keine Zeile, keine Aufgabe, keinen Treffer. Ändern nur, wer es angelegt hat, und der Admin; jede Änderung im Log. Eine Antwort im Faden und ein Dokument aus einer vertraulichen Mail erben das Schloss; eine neue Mail von aussen beginnt offen. Ersetzt «kein vertraulich-Schalter» (`docs/dokumente.md` Regel 9). Hinweis: das Auskunftsrecht (DSG Art. 25) gilt auch für Vertrauliches. | erledigt (Migration 195, `services/viewers`) |
| U19a | Die KI sieht, was ihre Person sieht (06.12.2026) | Ersetzt «die KI nie» aus U19: im Gespräch im «+» und in Claude über MCP sieht die KI hinter dem Schloss, was die Person sieht, der das Gespräch gehört bzw. die angemeldet ist; die KI einer anderen Person nicht. Wo andere die Antwort sehen (Vorschläge aus Mails, «Auf einen Blick», Wissen), nur Offenes. | erledigt (`viewers.on_behalf`) |
| U20 | Senden: ein Weg (13.12.2026) | Geschrieben wird nur an der Person; «Anbieten» und «Senden» springen dorthin (kein Pop-up). Eine Mail wie jede (An/Cc), ein Link je Mail, eine Seite für ein oder mehrere Dokumente, Knopf immer «… ansehen» nach dem Text. Annehmen = Unterschreiben (zustimmen), eine Knopfreihe; zustimmen nur die genannte Person (an mehrere: anmelden), bezahlen jeder. «Nur ablegen» = kein Link, ausgestellt mit der Freigabe. Vertraulich: auch Externe im Schloss, senden nur an Personen darin, öffnen nur angemeldet, gilt nachträglich. Dokumente einer Mail gelten als «Betrifft». Später: «geöffnet», Nachfassen, Link sperren. Plan: `docs/history/konzept/senden-bauplan.md`. | umgesetzt (13.12.2026) |
| U21 | Die Sparte fällt weg (19.12.2026, nach dem Test von E2) | Vorlage und Auftrag tragen keine Sparte mehr – weder Feld noch Angabe für die KI. Später prüfen, ob es sie braucht oder ob die KI das auswertet. Die Spalten `templates.branch` · `orders.branch` fallen im Folge-Deploy (Zwei-Deploy-Regel, `docs/backlog.md`). | erledigt (Mapping weg) |
| U22 | Die Fassung ist die Zahl (19.12.2026) | An der Vorlage selbst heisst sie nur «Fassung 2» (Kopf, Liste, «Fassung 2 freigeben»); «<Nr>-<n>» mit Strich nur, wo sie von aussen genannt wird (Auftrag, Auswahl im neuen Auftrag, Papier). | erledigt |
| U23 | Leistungsdatum an einer Stelle (19.12.2026) | Es gilt das Rechnungsdatum; anders gewählt wird es nur am Auftrag unter «Rechnung stellen» («Anderes Datum oder Zeitraum», ⓘ MWSTG Art. 26 – nicht dasselbe wie die Termine «nicht vor» · «fertig bis»). Die Mail zeigt es nur als Text. Auf dem Papier steht die Frist nur noch als «Zahlbar bis». | erledigt |
| U24 | Kopf der Papiere des Geldes (20.12.2026, endgültig – der Kopf wandert nicht ein drittes Mal) | Über der Haarlinie nur das grosse Wort und «Nr. <Nr> \| <Datum>». Darunter, rechts neben der Anschrift, zuoberst in den Angaben fett der rote Faden («Auftrag <Nr>», dazu die Offerte bzw. bei Quittung und Gutschrift die Rechnung oder Quittung), eine feine Linie, dann die übrigen Angaben. Eine Folgeseite mit nur dem Zahlteil trägt «Nr. \| Datum \| Auftrag <Nr>». Gross heisst jede Rechnung «Rechnung» (auch Anzahlungs-, Teil- und Schlussrechnung), die Art steht als fette erste Zeile über den Positionen; Betreff der Mail «Rechnung <Nr>»; im ERP bleibt die Art. Grundlage `docs/konzept/neubau/e5-runde2-entscheide.md` B1 · B2. | erledigt |
| U25 | Artikel: Spezifikation als Merkmale (21.12.2026, nach dem Test von E8) | Je Merkmal ein Etikett statt Text mit Kommas; vorgeschlagen werden Merkmale, die schon an Artikeln stehen; höchstens 40 zu je 120 Zeichen, leer oder doppelt wird am Merkmal abgewiesen, nie still geteilt. Alte Fassungen mit Text lesen sich als Merkmale (getrennt am Komma). | erledigt |
| U26 | «Passt das neue Teil überall?» nur Ja · Nein (21.12.2026) | «Unsicher» fällt weg – es tat dasselbe wie «Nein». Hinweis «Im Zweifel Nein – das gibt einen neuen Artikel.» | erledigt |
| U27 | Aufbrauchen in drei Formen (21.12.2026) | Heute: der Tag ist freiwillig («spätestens bis», danach gesperrt). Mit E9: ohne Tag gilt die Vorfassung, bis kein Stück mehr da ist. Mit E10: «ab Auftrag». Jede Form kommt mit der Etappe, die sie ohnehin baut. | Tag freiwillig erledigt; «bis kein Stück mehr frei ist» erledigt (E9, Zustand «aufgebraucht»); «ab Auftrag» erledigt (E10b: bis der Auftrag fertig ist) |
| U28 | «Ersetzt» grau (21.12.2026) | Ein ersetzter Artikel ist abgeschlossen, kein Fehler: grau statt rot. | erledigt |
| U29 | Onshape: Stand an der Fassung (21.12.2026) | Teil und STEP gelten erst mit der nächsten Fassung (Hinweis im Entwurf); an jeder Fassung steht, ob die Nummer in Onshape steht oder warum nicht, mit «Nummer nach Onshape» zum Nachholen. Ohne Schlüssel sagt es das, statt still nichts. | erledigt |
| U30 | Garantie und Gewährleistung (21.12.2026, Variante B, Expertenrunde) | Die Garantie am Artikel ist freiwillig und **zusätzlich** zur gesetzlichen Gewährleistung (AGB Ziff. 11) – keine Warnung, wenn sie kürzer ist. Beide laufen ab Lieferung bzw. Abnahme. Gewährleistung abgeleitet (`domain/warranty`): privat 24 Monate, gebraucht 12; Firma 12 nur mit angenommenen AGB, sonst 24. Eine Garantieverlängerung ist eine Nebenleistung mit dem Steuercode der Hauptleistung und wird vorerst nur in CH und LI verkauft (E10). **Korrigiert durch die Expertenrunde vom 21.12.2026 (U41):** fester Normalsatz statt des Codes der Hauptleistung. Offen beim Juristen, Treuhänder und der ESTV: `docs/backlog.md`. | Regel erledigt; Verkauf erledigt (E10b); Garantie am Stück mit E13 |
| U31 | Garantie: zweite Expertenrunde (21.12.2026, Variante C) | Nur festhalten, gebaut wird mit E9 · E10. **Entscheide des Inhabers:** der Hallenkran gilt als **bewegliches Werk** (keine 5 Jahre und 60 Tage Rügefrist nach OR 371 Abs. 3 · 367 Abs. 1bis aus diesem Grund); die **Pauschale von 1 % gilt nicht** (StP TG 30 Nr. 10 nur für den Bau) – eine Garantierückstellung nur aus Erfahrungswerten bzw. gemeldeten Fällen, dafür erfasst das ERP ab E10 jeden Garantiefall mit Grund, Kosten und Ursprungs-Stück. **Mit E9 nachziehen in `domain/warranty`:** Land des Kunden – gebraucht an Private in DE/AT/LI 24 Monate, ausser gesondert vereinbart (heute 12); «gebraucht» nie bei Arbeit an einer Sache. Bericht `docs/history/2026-12-21-garantie-expertenrunde-2.md`. | E9-Teil erledigt (`warranty.legal_months` mit `country` · `work` · `used_agreed`, Test DE · AT · LI); Garantiefall und Daten am Stück mit E10 |
| U32 | Stücke entstehen am Artikel (21.12.2026, E9) | Eingang vom Lieferanten, vom Kunden oder «gefunden» mit Grund am Artikel; später (E10) auch über den Auftrag (Start einer Vorlage) – über dieselbe Schreibstelle `pieces.receive`. | erledigt (E9) |
| U33 | Ein Lagerplatz ist ein Stück (21.12.2026, E9) | Ein Regal, Fach oder Behälter ist ein Stück eines Betriebsmittel-Artikels; ein Stück liegt «in» ihm. Kein eigener Ort-Typ. | erledigt (E9) |
| U34 | Zweite Person beim Verschrotten wie beim Lohn (21.12.2026, E9) | Dieselbe zweite Person der Gesellschaft wie für die Zahlungsdatei. Hinterlegt: ab CHF 500 Einstand oder ohne Preis nie allein – der «Auftrag zum Verschrotten» mit ihrer Unterschrift. Niemand hinterlegt: allein. | erledigt (E9, T12) |
| U35 | Mindestbestand als Aufgabe (21.12.2026, E9) | Liegt «frei bei uns» unter dem Mindestbestand, ist «Nachbestellen» eine Aufgabe (Büro) am Artikel. | erledigt (E9) |
| U36 | E10 in zwei Teilen (21.12.2026) | E10a: Schritte, Aufgaben am Datensatz, Zeit auf der Aufgabe, «Jetzt». E10b später: Garantie im Auftrag, Garantieverlängerung, Jahresauswertung, «aufbrauchen ab Auftrag». | erledigt (E10b ohne die Garantie im Auftrag – sie geht mit E13, U41) |
| U37 | Stunden aus «Nehmen» abgeleitet (21.12.2026, E10a) | Jede gestempelte Minute gehört der Aufgabe, die die Person gerade genommen hatte (bis zum nächsten «Nehmen» oder «Loslassen»). Stempel und Lohn bleiben unberührt; die Summe ist nie mehr als gestempelt. | erledigt (E10a) |
| U38 | Jede Person auf ihrem eigenen Gerät (21.12.2026, E10a) | Kein gemeinsames Tablet in der Halle; jede Person ist auf ihrem Telefon angemeldet wie heute. | erledigt (E10a) |
| U39 | «Jetzt» statt der leeren Seite (21.12.2026, E10a) | Ist nichts geöffnet, steht «Jetzt» (meine Aufgabe, die nächsten, meine Aufträge); am Handy oben in der Liste; ohne Aufgabe «Nichts für dich gerade» und die Haltung. «Nehmen» steht nur am Datensatz. | erledigt (E10a) |
| U40 | Eine Aufgabe je Auftrag und Schritt (21.12.2026, E10a, Vorschlag umgesetzt) | Nicht je Stück: zehn Stücke am selben Schritt sind EINE Aufgabe «Demontieren» am Auftrag, solange noch ein Stück dort steht. | erledigt (E10a) |
| U41 | E10b: Garantie mit E13, Verlängerung jetzt (21.12.2026) | **Garantie erst mit E13** (Lieferdatum, Garantiefall, Daten am Stück, Jahresauswertung). **Garantiefall an der Position** (Preis 0 mit Grund «Garantie» zeigt auf das Ursprungs-Stück, das ERP prüft die Frist, sonst Kulanz) – mit E13. **Aufbrauchen, bis der Auftrag fertig ist.** **Garantieverlängerung jetzt**, die offenen Punkte durch Experten: Normalsatz 8.1 % fest, nur CH und LI (ohne Büsingen), vorerst nur zusammen mit dem Stück im selben Auftrag (dann läuft seine Garantie sicher noch). *Abweichung offen gesagt:* statt eines Artikels «verlängert um n Monate» trägt die Position selbst Stück und Monate – Positionen haben heute keinen Artikel. Bericht `docs/history/2026-12-21-garantieverlaengerung-expertenrunde.md`. | erledigt (E10b) bis auf den Garantiefall (E13) |
| U42 | E14: Termine, Fristen, Kosten (21.12.2026) | Namen am Termin freiwillig · «Starten» mit der Vorlage am Artikel · Vorlauf je Artikel · Arbeitssatz echt aus Lohn ÷ gestempelte Stunden, Leerlauf bei der Firma · Kosten und Marge nur der Admin · «Gehört zu» jederzeit änderbar · Abschreibung linear je Stück nach Gutachten, gebucht mit «abgeschlossen bis». Offen: den ersten Jahresabschluss prüfen lassen (Rat des Gutachtens, gegen den Wunsch «ohne Treuhänder»). | erledigt (E14) |
| U43 | E15: Wiederholung und Miete (22.12.2026) | Lieferabo, Wartung und Miete · der Auftrag ist der Mietvertrag (kein Vertrags-Stück, keine zweite Vorlage) · Vorlauf aus den wirklichen Läufen gelernt plus eine Woche Reserve, kein Feld · Knopf «Bestellt» mit Menge, daraus die Lieferzeit · jede Rechnung gibt ein Mensch frei. | erledigt (E15) |
| U44 | Klickprüfung E11–E14 (22.12.2026) | Bedienung: zuerst Ordnung am Auftrag (was dran ist zuoberst, am Handy der Rest zu), das grosse Schritt-Blatt erst, wenn jemand aus der Halle dann noch hängen bleibt, nie eine eigene Hallen-Oberfläche · Offerte, Rechnung, Gutschrift und Mahnung stellt nur «Büro» oder der Admin, sehen darf jedes Personal · wer eine Antwort berichtigt, darf danach als zweite Person prüfen (so lassen) · die Strasse auf den Papieren kommt mit dem nächsten Release. | umgesetzt |
| U45 | Aufgaben, Kern (22.12.2026) | Mitmachen: eine zweite Person kann bei derselben Aufgabe mitarbeiten · Mitnehmen und bis 7 Tage nachtragen · zuerst, was heute nötig ist · hängt etwas, wird gerufen wie heute, kein Knopf «Geht nicht weiter». Bericht: `docs/history/2026-12-22-aufgaben-kern-expertenrunde.md`. | Runde R4 |
| U46 | Buchhaltung (22.12.2026) | Das ERP führt, ein Treuhänder prüft den Abschluss · MWST vierteljährlich, effektive Methode · keine zweite Buchhaltung zur Kontrolle · Bauplan `docs/konzept/buchhaltung-plan.md`, Start `docs/konzept/buchhaltung-start.md`. | wird gebaut, nach R4 |
| U47 | Widerruf, Sperre, Ausbuchung (22.12.2026) | «Vertrag widerrufen» auf der Offerte für Privatpersonen EU/EWR · die Sperre an sicherheitsrelevanten Artikeln hebt nur eine zweite Person auf, sonst allein mit Grund · eine verlorene Forderung bucht eine Person allein aus, mit Grund · Zahlungen in EUR auf das CHF-Konto wie bisher · die Gesellschaft sieht weiter jedes Personal. | erledigt (R4) |
| U48 | Kontenplan (22.12.2026) | Keine Person von aussen und keine Unterschrift mehr auf dem Kontenplan; ein Expertengremium hat ihn geprüft. Bericht: `docs/history/2026-12-22-kontenplan-und-release.md`. | umgesetzt |
| U49 | Konformitätserklärung (22.12.2026) | Variante B: eine Mappe am Stück, feste Sätze für die Erklärung, die KI entwirft nur Risikobeurteilung und Anleitung · gleich nach dem Recht ab 20.1.2027 · ob jemand von aussen nachrechnet, entscheidet der Inhaber selbst, das ERP hält dort nicht an. `docs/konzept/konformitaet.md`. | umgesetzt |
| U50 | Geld im Auftrag (22.12.2026) | Geld bleibt im Auftrag. Variante A: eine Zahlung für mehrere Rechnungen und eine Lieferantenrechnung für mehrere Aufträge jetzt · Geldsicht je Kunde im ersten Quartal 2027 · Sammelrechnung erst bei Bedarf. Bericht: `docs/history/2026-12-22-geld-im-auftrag.md`. | umgesetzt (die ersten zwei) |
| U51 | Dokumente (22.12.2026) | Variante B: zuerst der Absturz (PDF nur im eigenen Prozess, keine Vorschaubilder), dann die übrigen Lücken in einer zweiten Runde, mit einer Liste statt Kacheln. Rückwärtskompatibel, keine grosse Sicherungsaktion. Bericht: `docs/history/2026-12-22-dokumente-stabil.md`. | erster Teil umgesetzt |
| U52 | KI (22.12.2026) | Variante B «Die Maske ist der Vorschlag»: die KI findet alles, schlägt aber nur vor, was der Mensch ganz sieht und ändern kann · eine Firma darf in der Maske «Neue Person» entstehen (zweite Runde) · Vorschläge aus Mails aus, bis sie sicher sind · «die KI führt nie aus» bleibt. Nach vier Wochen wird gezählt, was übernommen wurde. Bericht: `docs/history/2026-12-22-ki-variante-b.md`. | erste Runde umgesetzt |
| U53 | Einfachheit und Altlasten (23.12.2026) | Aufräumen im Code: ja. Stempeln kommt nicht unter «Jetzt», dafür steht der eigene Datensatz zuoberst im Feed. Fachliche Änderungen erst nach einer neuen Bewertung und Freigabe. | umgesetzt (Aufräumen, Feed; die sechs Korrekturen, freigegeben 23.12.2026) |
| U54 | Vorschläge, die hängen bleiben (23.12.2026) | Variante B «Die Regel und Auswege»: fehlen darf etwas, falsch sein nichts · «Nicht mehr nötig» als Wort statt ✕ (ändert B17 «✕ genügt») · «Vorhandenes nehmen» · Claude räumt die offenen Vorschläge seiner Person auf · dazu weitere Dateitypen lesen; STEP: Text ja, Form nein. Nicht: automatisches Verfallen, Ketten, «Rückgängig». Bericht: `docs/history/2026-12-23-vorschlag-regel.md`. | umgesetzt |
| U55 | Diktieren live (23.12.2026) | Google Transcribe Live: der Text erscheint, während man spricht, gleich richtig statt einer Zwischenlösung · keine langen Aufnahmen, dafür Tondateien hochladen · die KI darf dem Admin Bank- und Buchhaltungszahlen nennen. Hört Google die Mundart zu schlecht, wird Azure geprüft (Schweizerdeutsch, Rechenzentrum Schweiz). Bericht: `docs/history/2026-12-23-diktieren-live.md`. | umgesetzt (Probe mit echten Diktaten auf Dev steht aus) |
| U56 | ERP am Handy und Details (23.12.2026, nach dem Artefakt «ERP am Handy und Details») | **Liste am Handy:** eine schwarze Wölbung am linken Rand auf Daumenhöhe, herausziehen oder antippen öffnet die Liste, zurückschieben schliesst sie; die Zurück-Geste des Handys führt ebenfalls zur Liste, «Zurück» fällt weg. **Scrollen:** am Handy scrollt senkrecht nur eine Fläche; der Website-Fuss fällt im ERP weg, der Verlauf wächst mit «Ältere zeigen», Schreiben öffnet ein Blatt über den ganzen Bildschirm, `overscroll-behavior` nur auf echten Scrollflächen (heute blockiert eine gekürzte Nachricht das Wischen in Chrome). **Kopf am Handy:** kompakt. **Liste und Kopf am PC:** Kacheln (grauer Grund, weisse Zeilen, die gewählte schwarz, zuoberst was zu tun ist). **Anwählbare Nummern:** Marke (Fläche), überall mit Fläche, auch in Tabellen (Farbe noch offen), Nummer in Dreiergruppen, kopiert ohne Abstände, die Suche findet beide Formen. **Karten** (Gebiete, Website-Analyse): randlos hell, eine Fläche. **IBAN:** überall in Vierergruppen, gespeichert ohne Abstände. | umgesetzt am 23.12.2026 (letzter Stand: U62) |
| U57 | Website-Griff, Wischen, Felder (23.12.2026, nach dem Artefakt «Griff, Gesten und Felder») | **Website am Handy:** Leiste unten bleibt, dazu eine Wölbung am rechten Rand mit dem Menü (die Form der Leiste ist offen). **Wölbung überall** (Website, ERP): eingefahren schwarz, die Fläche dahinter hell, der Griff verwandelt sich beim Ziehen (Form offen). **Plus im ERP:** der rote Kreis fällt weg (Ersatz offen). **Ziehen:** Blatt nach unten schliesst, Liste nach unten lädt neu, Zeile zur Seite zeigt ihre Knöpfe; Bilder blättern und Vorher-nachher-Regler nicht. **Felder:** alle gezeigten Zustände; in Ruhe leicht wie heute, ohne dauernden dunklen Rahmen (Form offen). **Idee:** einen Schritt am Auftrag durch Wischen erledigen. | umgesetzt am 23.12.2026 (letzter Stand: U62) |
| U58 | Formen zu U56 und U57 (23.12.2026, nach dem Artefakt «Wölbung, Plus und Felder») | **Wölbung:** beim Ziehen färbt sich die ganze Form von Schwarz nach Weiss; die Spitze ist durchgehend rund (kein gerades Stück). **Plus im ERP:** rote Wölbung von unten, immer über der Adresszeile des Browsers und dem Balken des Handys. **Liste:** Zeile zur Seite zeigt ihre Knöpfe. **Felder:** Beschriftung am Rahmen (Fläche und Linie offen). **Nummern:** graue Fläche. **Offen:** Leiste «Anrufen und Anfrage», Schritte erledigen. | umgesetzt am 23.12.2026 (letzter Stand: U62) |
| U59 | Schritte, Leiste, Felder (23.12.2026, nach dem Artefakt «Runde Wölbung und Leiste am Rand») | **Schritte erledigen:** Bahn mit Ziel, der Griff wird bis zum Haken geschoben, ein Tipp auf den Haken tut dasselbe; verlangt der Schritt einen Wert, ist die Bahn bis dahin gesperrt. **Wölbung und Plus:** wie gezeigt. **Leiste «Anrufen und Anfrage»:** bleibt vorerst wie heute; geprüft wird, ob sie mit der Menü-Wölbung zusammengeht. **Offen:** Fläche und Linie der Felder. | umgesetzt am 23.12.2026 (letzter Stand: U62) |
| U60 | Felder und Kontakt am Rand (23.12.2026, nach dem Artefakt «Kontakt am Rand und Felder») | **Felder** (ERP und Website): Beschriftung am Rahmen, weisse Fläche; gefüllt mit heller Linie, leer mit kräftigerer (3:1), aktiv schwarz; nur lesbar und gesperrt ohne Rahmen. **Website am Handy:** eine längere Wölbung am rechten Rand mit drei Symbolen, Mail oben, Menü in der Mitte, Anrufen unten und rot (Anrufen ist das Ziel, nicht die Anfrage); dazu im Kopf immer ein Menü-Symbol als bekannter Weg. **Offen:** wie das Rot in die Form kommt. | umgesetzt am 23.12.2026 (letzter Stand: U62) |
| U61 | Menü der Website am Handy (23.12.2026, nach dem Artefakt «Ein Körper, Anrufen in Rot») | **Entschieden:** «Roter Fuss» – der untere Teil der Wölbung ist rot, der Hörer steht weiss darin. **Offen:** wie das Menü innen aussieht (heute führt jeder Punkt zuerst in ein Untermenü; bei «Speziallösungen» und «Service» steht dort nur eine Karte) und ob auf der ganzen Website Anrufen statt der Anfrage rot wird. | umgesetzt am 23.12.2026 (letzter Stand: U62) |
| U62 | Menü innen, Umsetzung (23.12.2026, nach dem Artefakt «Das Menü innen») | **Entschieden:** «Hineingleiten» – vier Bereiche mit Bild, nur ein Bereich mit Unterseiten gleitet hinein. U56 bis U61 werden gebaut; wo sie sich widersprechen, gilt der jüngere Entscheid (die Leiste unten fällt weg, dafür der Körper am rechten Rand). **Offen:** ob auf der ganzen Website Anrufen statt der Anfrage rot wird – gebaut ist es nur unter 1200 px, im Körper und im Menü. Bericht: `docs/history/2026-12-23-handy-und-felder.md` | umgesetzt am 23.12.2026 |
| U63 | Vergessene Zeit (23.12.2026, Kombination) | Die Person ändert ihre Stempel 7 Tage zurück. Ab dem 5. Tag sieht die Administration den Tag als Aufgabe, behält ihn und trägt bis zur Lohnabrechnung nach. Buchungen bleiben bei 7 Tagen. Ändert U17. | umgesetzt am 23.12.2026 |
| U64 | Geschäftsführung ohne Stundenkonto, Kompensation (23.12.2026) | Am Vertrag «Überstunden im Lohn enthalten» (nur höhere leitende Tätigkeit, nur schriftlich, nur ab einem Stichtag). Dazu die Absenz «Kompensation» vom Stundenkonto. Die Klausel lässt der Inhaber von Anwalt oder Treuhand bestätigen. | umgesetzt am 23.12.2026 |
| U65 | Arztzeugnis: was gesetzlich gilt (23.12.2026) | Einen gesetzlichen Tag gibt es nicht. Verlangt wird es im Einzelfall, auch ab dem ersten Tag; das ERP macht daraus keine Aufgabe. | umgesetzt am 23.12.2026 |
| U66 | Stempeln bei schlechtem Netz (23.12.2026) | Kein selbsttätiges Wiederholen. Gebucht wird angezeigt; ohne Antwort liest die Seite nach und sagt gestempelt, nicht gestempelt oder nicht bestätigt. | umgesetzt am 23.12.2026 |
| U67 | Menü, Wölbung und Liste (23.12.2026, nach dem Artefakt «Menü, Wölbung und Liste») | **Liste im ERP am Handy:** die Wölbung bleibt links und ragt weiter herein (43 statt 28 px), damit man neben der Zone der Zurück-Geste zieht; wer ganz am Rand beginnt, löst weiterhin «Zurück» aus – das lässt sich in einer Webseite nicht zuverlässig abschalten. **Liste «Offen»:** weiss, ohne Kacheln, Auswahl hellgrau, ein roter Punkt nur für «zu tun», Etikett nur bei der Ausnahme, Filter als Wörter; am Handy kein doppeltes «Jetzt». **Untermenü der Website:** «Blatt darüber», «Alles zu …» als eigene Kachel zuoberst. **Unterseiten:** der Körper am Rand steht von Anfang an da, auch über Anfrage und Fuss, der Seitenkopf lässt ihm Platz; Startseite wie bisher. **Adresszeile:** fester Abstand von oben, kein Springen. **«+» der Website:** dieselbe rote Wölbung wie im ERP. Ersetzt in U56 bis U62, was dem widerspricht. | umgesetzt am 23.12.2026 |
| U68 | Liste, Datensätze und «+» (23.12.2026, nach dem Artefakt «Die Liste im ERP: die Mitte») | **Liste, Handy und PC gleich:** «Zu tun» in einer hellgrauen Kachel, Filter als Symbole, die gewählte Zeile nur grau; die Zeile sagt, was zu tun ist, statt der Nummer. **Benutzer, Dokument und Artikel** (samt «Neu anlegen» und Lade-Form) im Kachel-Design des Unternehmens. **Das «+»** in demselben Design; am PC wächst es wie am Handy aus der roten Wölbung. Bericht `docs/history/2026-12-23-kacheln-datensaetze.md` | umgesetzt am 23.12.2026 |
| U69 | Auftrag, Stück, Vorlage im Kachel-Design; Abstand; Start am Handy; «+» rechts (24.12.2026) | **Jeder Datensatz ist jetzt eine Kachelseite.** Zwischen den Kacheln 32 px Weiss. **Am Handy beginnt das ERP wie es weitergeht:** die Liste offen am Rand, dahinter der eigene Datensatz bei «Zeit» – keine Liste über die ganze Seite. **Das «+» sitzt am rechten Rand und kommt von rechts** (Handy, PC, Website): vom Inhaber freigestellt, nach Prüfung dreier Formen gewählt. Bericht `docs/history/2026-12-24-kacheln-auftrag-stueck-vorlage.md` | umgesetzt am 24.12.2026 |
| U70 | Lohn: Pakete 1 und 2 (24.12.2026) | Die Befunde der Rundum-Prüfung werden zusammen gebaut: Lauf, Aufgaben, Pensionskasse über das Jahr, 13., unbezahlter Urlaub, Datei und «bezahlt», Sozialversicherungen in der Buchhaltung, zweite Person, Papiere. **Eine zweite Person für die Zahlung wird vorerst nicht hinterlegt**, der Weg funktioniert aber. Bericht `docs/history/2026-12-24-lohn-pakete.md` | umgesetzt am 24.12.2026 |
| U71 | Quellensteuer im Thurgau (24.12.2026) | **Noch nicht** – niemand ist dort quellensteuerpflichtig; der Lohn hält bis dahin an | bleibt so |
| U72 | Nachzahlung nach dem Austritt (24.12.2026) | **Gebaut**: das ERP rechnet den Unterschied, der Admin gibt ihn frei; nie von selbst, nie bei Quellensteuer mit Lohnzeile oder Todesfall | umgesetzt am 24.12.2026 |
| U73 | Buchhaltung Pakete 1 bis 3 (24.12.2026) | **Gebaut**: 23 Punkte aus der Rundum-Prüfung, in einem Zug (`docs/history/2026-12-24-buchhaltung-pakete.md`) | umgesetzt am 24.12.2026 |
| U74 | Falsche Anschrift auf einer gestellten Rechnung | **«Rechnung ersetzen»** nach der Expertenrunde: ein Handgriff, eine Mail; Positionen, Preise, Steuer und Kurs bleiben | umgesetzt am 24.12.2026 |
| U75 | IBAN fehlt | **Anhalten**: keine Rechnung mit offenem Rest ohne IBAN der Gesellschaft, auch nicht mit Karte; Offerte, Gutschrift und Rest 0 gehen | umgesetzt am 24.12.2026 |
| U76 | Beginn der MWST-Pflicht und erstes Geschäftsjahr | MWST ab 1.1.2027 (von der ESTV bestätigt); das erste Geschäftsjahr endet am 31.12.2027 | umgesetzt am 24.12.2026 |
| U77 | Kern: Pakete nach der Rundum-Prüfung (24.12.2026) | **Bauen**: Paket 1 (Papiere ohne Skripte zeigen, kurze Wartezeiten, Produktion startet von Hand), Paket 2 soweit sinnvoll (`docs/history/2026-12-24-kern-pakete.md`) | umgesetzt am 24.12.2026 |
| U78 | Anmeldung am Handy (24.12.2026) | **Gebaut**: das Blatt lässt sich nach unten wegwischen (Griff, Bild und Titel); ein Griff steht nur, wo das geht | umgesetzt am 24.12.2026 |
| U79 | Rechtstexte neu (24.12.2026) | AGB, Datenschutzerklärung und Impressum vom Inhaber freigegeben, in vier Sprachen, massgebend ist die deutsche Fassung. Darin entschieden: Funktionsgarantie höchstens 25'000 Franken je Auftrag; späte Absage einer Miete oder eines Kraneinsatzes 50 %; Mahngebühr nur bei Geschäftskunden; der Anbieter der KI wird öffentlich nicht mit Namen genannt | umgesetzt am 24.12.2026 (`docs/history/2026-12-24-rechtstexte.md`) |
| U80 | Offerte online annehmen (24.12.2026) | Der Knopf heisst **«Zahlungspflichtig annehmen»**, direkt darüber das Total. Die AGB gehen **nicht** als PDF mit | umgesetzt am 24.12.2026 |
| U81 | Google und Bing (24.12.2026) | **Bauen**: Maps-Link und Öffnungszeiten (Mo–Fr 07:30–17:00) am Datensatz der Gesellschaft, sichtbar auf der Website und in den Angaben für Suchmaschinen; IndexNow beim Release. Die fünf alten Wix-Adressen werden **nicht** umgeleitet; das Google-Profil von HS Steiner wurde übernommen, es gibt nur eines | umgesetzt am 24.12.2026 |
| U82 | Logos und Bilder mit Text (24.12.2026) | **Variante A**: Unterzeile und «ehemals» je Sprache auf Papieren, in Mails, im Fuss und auf den Vorschaubildern | umgesetzt am 24.12.2026 |
| U83 | Nummer auf gescannten Dokumenten (24.12.2026) | **Variante A**: nur im Dateinamen beim Herunterladen, bei Vertraulichem nur die Nummer; die Datei selbst wird nie gestempelt | umgesetzt am 24.12.2026 |
| U84 | Sprache der Dokumente (24.12.2026) | **Variante C**: was an Kunden geht, gibt es in de, fr, en und it. Ein Papier hat genau eine Sprache, fest ab dem Ausstellen; Lohn, Bücher und Internes bleiben deutsch; Positionen übersetzt niemand von selbst; bei Rechtstexten gilt die deutsche Fassung. Der Inhaber liest die Übersetzungen gegen, bevor sie in Produktion gehen | umgesetzt am 24.12.2026, Gegenlesen offen |
| U85 | PDF eines Papiers (24.12.2026) | **Variante A**: «Als PDF speichern» lädt ein echtes PDF vom Server, auf jedem Gerät gleich; kein Anhang an der Mail (B) und kein eigener PDF-Dienst (C). Löst den Entscheid «kein PDF-Generator» vom 25.10.2026 ab | umgesetzt am 24.12.2026 |
| U86 | Alle Mails an einem Ort (25.12.2026) | **Variante B**: das ERP ist der eine Ort für Mails, auch für das persönliche Postfach einer Person. Kein Zeichen = alle sehen es; «Nur du» = nur persönliche Adressen waren beteiligt, auch weitere Admins sehen es nicht; «Vertraulich» = von Hand gewählte Personen und die Admins. **Beides lässt sich jederzeit wieder für alle öffnen**, danach steht es überall (Verlauf, Suche, Aufgaben, KI). Was der Filter aussortiert, ist unter «Übrige Mails» zu sehen, ohne gespeichert zu werden. Löst «Persönliche Postfächer gibt es nicht» ab | Umgesetzt am 25.12.2026 in zwei Paketen (`docs/history/2026-12-25-mail-reparieren.md`, `docs/history/2026-12-25-mail-ein-ort.md`) |
| U87 | Nachfassen (25.12.2026) | **Einmal nach 10 Tagen**: Ist die Offerte dann noch offen und gab es seither keinen Kontakt, steht am Auftrag eine Aufgabe «Nachfragen» für das Büro. Ein Kontakt vor dem zehnten Tag zählt nicht. An die Kundschaft geht nichts von selbst | umgesetzt am 25.12.2026 (`docs/history/2026-12-25-paket-elf-punkte.md`, wie U88 bis U93) |
| U88 | Kunden ohne E-Mail (25.12.2026) | Das Büro kann sie anlegen, wenn Telefon oder Anschrift da ist; Personal braucht immer eine E-Mail. Ohne E-Mail keine Anmeldung, keine Mail, kein Link: Papiere gehen gedruckt, die Zusage erfasst das Büro. Die erste E-Mail trägt das Büro nach, eine vorhandene ändert oder leert nur der Admin. Zusammengeführt wird nie | umgesetzt am 25.12.2026 |
| U89 | Umlagern zum Kunden (25.12.2026) | Bei offener Arbeit oder fehlendem Geld nur mit Grund und Namen. Gut abschliessen zum Kunden geht nicht, solange Zusage oder verlangte Anzahlung fehlt oder der Auftrag storniert oder widerrufen ist. Löst E4 ab | umgesetzt am 25.12.2026 |
| U90 | Unterlagen am Arbeitsschritt (25.12.2026) | PDF, Bild, 3D-Modell und Video (MP4) stehen an der Vorlage und öffnen sich am Schritt, immer nach der Fassung des Auftrags. Montage-Animationen sind Videos (**Variante 2**, als Versuch); eine Animation im ERP selbst erst nach dem Praxistest | umgesetzt am 25.12.2026, Praxistest offen |
| U91 | Prüfprotokoll (25.12.2026) | Je Stück ein eigenes, mit freiwilligem «gültig bis»; es gilt das jüngste | umgesetzt am 25.12.2026 |
| U92 | Fristen und Bezeichnung (25.12.2026) | An Person und Firma zählt jedes Papier mit «gültig bis» einzeln, bis ein Mensch «Abgelöst durch …» oder «Nicht mehr erinnern» wählt. Ein Stück darf eine freie Bezeichnung tragen, unsere Nummer bleibt | umgesetzt am 25.12.2026 |
| U93 | Service-Vertrag auf der Website (25.12.2026) | **Kürzen**: er nennt nur, was es gibt | umgesetzt am 25.12.2026 |
| U94 | Zweite Person an Vorlagen (25.12.2026) | **Lücke schliessen**: Eine Fassung wird mit der zuletzt gültigen verglichen, nicht mit der vorherigen. Eine geänderte Prüfung, die noch wartet, kommt mit der nächsten Fassung nicht mehr ohne Bestätigung durch. Bestehende Fassungen können dadurch auf «wartet» stehen | umgesetzt am 25.12.2026 (`template.version_states`) |
| U95 | Zweite Person am Artikel (25.12.2026) | **Bleibt so.** Nimmt eine Fassung «sicherheitsrelevant» weg und wartet noch, vergleicht die Freigabe der nächsten mit ihr statt mit der zuletzt gültigen (`articles.release`, `articles.check`); die nächste gilt dann ohne Bestätigung. Am Code gelesen, nicht nachgestellt; selten. An der Vorlage ist es behoben (U94) | bleibt so |
| U96 | Höchstbetrag der Funktionsgarantie (25.12.2026) | **Nur in den AGB** (Ziffer 11), nirgends auf der Website: dort steht «Sonst die Hälfte zurück», und die Frage zur Garantie verweist auf die AGB | umgesetzt am 25.12.2026 |
| U97 | Feinschliff Verlauf (25.12.2026) | Das Schloss-Zeichen vor dem Betreff ist der Knopf zum Öffnen. «Nehmen» steht überall in der Titelzeile, nie schwebend. Der Verlauf zeigt fünf Einträge und alles Offene. Die Sprungleiste ohne Glas. Intern beginnt als Notiz, «Jemanden fragen» holt das Feld dazu. AGB und Datenschutz gehen als Papier mit PDF hinaus | gebaut am 25.12.2026 auf Wunsch des Inhabers, Ausgestaltung durch die Expertenrunde (`docs/history/2026-12-25-verlauf-feinschliff.md`) |
| U98 | Bild der Unterschrift, Felder, «Original ansehen» (25.12.2026) | Das Bild gehört zur Adresse: persönliche Adresse das Foto der Person, sonst das bewegte Zeichen, beide in der Schräge (ändert den Entscheid vom 10.12.2026 «ein Bild für jede Mail»). In der Kachel eines Datensatzes ist ein gefülltes Feld grau, ein leeres weiss (ergänzt U60). «Original ansehen» zeigt Bilder von aussen auf Klick, geholt vom Server | gebaut am 25.12.2026 auf Wunsch des Inhabers (`docs/history/2026-12-25-bild-felder-original.md`) |
| U99 | Produkte: fünf Stufen, Betreuung, Rückgabe (25.12.2026) | Begonnen wird mit Stufe 1 der fünf Stufen; betreuen dürfen alle mit Zugang zum ERP; Rückgabe 14 Tage, unbenutzte Lagerware, für alle | entschieden, noch nicht gebaut (`docs/konzept/produkte.md`) |
| U100 | Produkte: Wann entsteht der Auftrag? (25.12.2026) | Zuerst das Geld, dann der Auftrag. Bezahltes Geld führt immer zu einem Auftrag. Vom Inhaber den Fachleuten übertragen | entschieden, noch nicht gebaut (`docs/history/2026-12-25-produkte-runde-2.md`) |
| U101 | Produkte: Schild (25.12.2026) | `id.inexxio.com/<Stück>/<sechs Zeichen>`, nicht geheim, nie geändert; alles Wichtige im Klartext auf Metall. Vom Inhaber den Fachleuten übertragen | gebaut, die Adresse nach U113; vor dem ersten Schild muss die Domain gesichert sein |
| U102 | Produkte, Runde 2 (25.12.2026) | «Glut und Frost» laut auf Startseite und Werbung, im Katalog ein warmer Schein; Kranpreis als Spanne; Besichtigung gratis in der ganzen Schweiz; Geld zurückgeben und Rechnungen freigeben dürfen alle mit Zugang zum ERP (jede Person erhält «Büro», ändert G9 vom 22.12.2026 in der Wirkung); Porto der Rückgabe zahlt der Kunde, bei unserem Fehler wir | entschieden, noch nicht umgesetzt (`docs/konzept/produkte.md`) |
| U103 | Produkte, Runde 3 (25.12.2026) | Stufe 1 wird gebaut, zuerst Krane und Fahrmischer-Trommel; Leitbild ist der Konfigurator von Tesla, gepaart mit der heutigen Website; die Preisspanne nennt der Inhaber; alle Sprachen; die Teileliste kommt aus dem, was am Artikel und Stück verbaut wird, nie aus Onshape (die Anbindung fällt demnächst weg) | entschieden, Stufe 1 im Bau (`docs/konzept/produkte.md`) |
| U104 | Dokumentscanner (25.12.2026) | **Variante B**: scharfe Bilder, die Seiten ohne Rückfrage nacheinander, am Schluss jede gross zur Kontrolle; das ganze Foto bleibt bis zur Freigabe; Schatten aufhellen in Farbe. Bewusst nicht: Filter, Schwarzweiss, eigene App, Ersatz für OpenCV | gebaut am 25.12.2026 auf Wunsch des Inhabers (`docs/history/2026-12-25-dokumentscanner.md`) |
| U105 | Produkte, Stufe 1 (25.12.2026) | Der Konfigurator ersetzt den Kopf der Seiten Heukrananlagen und Trommeltausch, keine neuen Seiten; die Website nennt dort erstmals einen Richtpreis als Spanne, gepflegt am Artikel. Bewusst nicht: drehbares 3D, erfundene Kranbilder, eine Frage nach der Breite (ändert weder Bild noch Preis), eine eigene Tabelle für die Wahl | gebaut am 25.12.2026 (`docs/history/2026-12-25-produkte-stufe-1.md`); die Spannen trägt der Inhaber ein |
| U106 | Produkte, Stufe 1: Teile (25.12.2026) | Was die Website von einem Teil zeigt, wird ganz im ERP gepflegt (Bild, Satz, Preis, «Passt zu», Übersetzungen) und braucht keine Auslieferung. Der Fahrmischer wird überall besichtigt. Die Trommel gibt es in Kundenfarbe, als Frage im Konfigurator. Grenzen der Trommel nach Fachprüfung: bis 7, 8 oder 9, 10 m³ und mehr. Beim Kran steht statt einer Liste, was nicht dabei ist, wovon der Preis abhängt: Kranschiene, Grösse, Ausstattung. Fehlende Bilder: Platzhalter aus vorhandenen Fotos | gebaut am 25.12.2026 (`docs/history/2026-12-25-produkte-teile.md`) |
| U107 | Produkte, Stufe 1: Anfrage wird Offerte (25.12.2026) | «Offerte erstellen» an einer Anfrage der Website öffnet den Entwurf des Auftrags mit Person, Titel und Position. Fester Preis eines Teils: netto eingesetzt. Richtpreis: das Preisfeld bleibt leer. Je Anfrage ein Auftrag; geht seine Offerte hinaus, gilt die Anfrage als beantwortet. Service: vorerst keine Sonderlösung, die normale Anfrage genügt | gebaut am 25.12.2026 (`docs/history/2026-12-25-produkte-anfrage-offerte.md`) |
| U108 | Produkte, Runde 4: Recht und Grenzen (26.12.2026) | Eine Regel für jeden Direktkauf: keine Rückgabe; direkt bezahlen darum nur Betriebe und Private mit Wohnsitz in der Schweiz, alle anderen per Offerte. Mängel, falsches Teil und der gesetzliche Widerruf an einer Offerte bleiben. AGB-Vorlage vom 26.12.2026 (Ziff. 10 und 12.1, vier Sprachen). Kein Höchstbetrag je Bestellung und kein Anruf vor dem Versand. Paketschaden: wir ersetzen, keine Police. Ersetzt die 14 Tage Rückgabe vom 25.12.2026 | AGB umgesetzt, der Rest kommt mit Stufe 2 (`docs/konzept/produkte.md`) |
| U109 | Produkte, Stufe 2: Direktkauf (26.12.2026) | «Ja, bitte mit diesen 4 Grundlagen beginnen, aber auch gleich weitermachen mit dem Direktkauf»: Artikel an der Position, «Zurückgenommen» am Stück, gescheiterte Kartenerstattung, «Versendet» als ein Knopf; dazu Bestellen und Bezahlen auf der Website, «Ihre Bestellung», Schalter am Betreiber | umgesetzt, **ausgeschaltet** (`docs/history/2026-12-26-produkte-stufe-2.md`) |
| U110 | Produkte: drei Reste (26.12.2026) | «Ja, gerne diese 3 Reste umsetzen.» Stornogebühr in zwei Teilen, breiterer Rand am QR, und «Gehört» am Stück: für Teile und Maschinen, die anderen gehören und bei uns liegen | gebaut, `docs/history/2026-12-26-produkte-stufe-3-bis-5.md` |
| U111 | Produkte, Stufen 3 bis 5 (26.12.2026) | «Einfach, ich will es gebaut haben, auch wenn noch nichts drauf steht.» Schild, Geräteseite, Teile am Gerät, 3D, Google Shopping, Euro-Preis. Die offenen Fragen der Runden 5 bis 7 sind nach Empfehlung angenommen und jederzeit änderbar | gebaut auf Test; vor dem ersten Schild: Domain verlängern |
| U112 | Produkte: Adresse am Schild (26.12.2026) | «Ja, bitte herausnehmen, aber davor bitte mit dem Expertenteam nochmal besprechen.» `inexxio.com/<Stück>/<sechs Zeichen>` statt `id.inexxio.com` (ersetzt den Teil in U101). Geprüft wird nach jedem Deploy | ersetzt durch U113 |
| U113 | Produkte: Adresse am Schild, endgültig (26.12.2026) | «Dann gehen wir wieder zurück, wenn das wirklich die richtige professionelle Art ist, auf id.» `id.inexxio.com/<Stück>/<sechs Zeichen>` | gebaut; Domain verbunden und eingeschaltet am 26.12.2026, wirkt ab dem nächsten Release |
| U114 | Produkte: «Gehört» am Stichtag (26.12.2026) | «Ist das jetzt fertig oder nicht? Wenn nicht, dann bitte richtig machen.» «Gehört» trägt ein «Seit»; das Inventar per 31.12. nennt den Besitzer von damals | gebaut |
| U115 | Produkte: Marke (26.12.2026) | «Die Marke soll überall Inexio stehen. … Das ist alles quasi White Labeling.» Auch bei Zukaufteilen INEXXIO, kein Feld «Marke». Ersetzt H8 | gebaut (`services/feed`); Folgen in `docs/history/2026-12-26-gehoert-am-stichtag.md` |
| U116 | Website: Kopf zurück, Konfigurator ausgeblendet (27.12.2026) | «Ich möchte, dass das schon wieder so ist, … dass oben eben das grosse Speziallösungen kommt, das Bild und darunter der Produktebereich», und: «diesen Produktebereich … nochmal kurz ausblenden». Heukrananlagen und Trommeltausch tragen wieder `StageHero`; der Konfigurator bleibt im Code, keine Seite zeigt ihn. Ersetzt U105, soweit er den Seitenkopf betrifft | gebaut; wie er wieder eingebunden ist: U118 |
| U117 | Konten bei Anbietern (27.12.2026) | «So bauen.» Je Anbieter: angemeldet mit, Anmeldung über, zweite Bestätigung, hinterlegte Telefonnummer. Keine Passwörter, keine Notfallcodes, nur der Admin sieht es | gebaut; `docs/history/2026-12-27-konten.md` |
| U118 | Website: Konfigurator auf eigener Seite (27.12.2026) | «Ich würde auf Option A gehen, wobei sich das in Zukunft wieder ändern kann.» Auf Heukrananlagen und Trommeltausch lädt weiter unten eine Bildkarte ein, die Fragen stehen auf einer eigenen Seite. **Das ERP schaltet beides ein:** erst wenn alle drei Plätze eines Produkts einen Preis haben | gebaut (`docs/history/2026-12-27-seitenkopf-zurueck.md`) |
| U119 | Mail: Kopf in einer Zeile, Übergabe neben der Unterschrift (28.12.2026) | «Mir gefällt es gut mit grauem Rand, Logo nebeneinander, beide gleich gross und unten neben der Signatur. Das ‹aus HS Steiner wird› … würde ich aber ins Bild setzen. Schön elegant.» Dazu am selben Tag: «Kranbau, Fahrzeugbau, Service» beim Logo, «dass man gleich sieht, um was es geht» (auch für Newsletter), und das weisse Schild im dunklen Modus schräg; zwischen den Tätigkeiten kein Komma (feine senkrechte Striche), im Bild statt «→» ein kleines weisses Schild mit Pfeil; in Rot war es «fast too much». Aus zehn Vorschlägen von vier Fachrollen gewählt: Vorschau im Posteingang ohne Anrede, Mahnung nennt im Betreff die Rechnung (vorher ihre eigene Nummer), mehr Luft um den Knopf, E-Mail nur in der Unterschrift und dort unter dem Telefon, Übergabe-Bild links heller, Offerte «online ansehen». Abgelehnt: «ehemals HS Steiner» im Absender, Schrift 16 am Handy, grössere Zeilen in der Unterschrift, ein Satz zur Telefonnummer. Löst den Briefkopf und das randlose Bild vom 07.12.2026 ab | gebaut; `docs/history/2026-12-28-mail-kopf.md` |
| U120 | Die KI liest, wer schreibt (28.12.2026) | «Lieber automatisch»: Name, Telefon, Firma und Anschrift aus einer Mail von aussen kommen von selbst als Vorschlag an die Person, statt auf Knopfdruck. Ändert U52 («Vorschläge aus Mails aus, bis sie sicher sind») für genau diese Angaben | gebaut (`docs/history/2026-12-28-absender-lesen.md`) |
| U121 | Mail: Logos klein und grau in der Fusszeile (28.12.2026) | «Das Logo oben, das stört mich unglaublich», dann zu grossen Logos unten: «viel zu dominant … Schau, dass es harmonischer wirkt.» Gewählt Option A: oben nur der Betreff, unter der Karte links INEXXIO, rechts «ehemals HS Steiner», dazwischen Tätigkeiten und Anschrift, alles grau. Löst den Kopf aus U119 ab | gebaut; `docs/history/2026-12-28-mail-kopf.md` |
| U122 | «Gültig bis» gleich beim Ablegen (28.12.2026) | «Ja, bitte.» Beim Durchspielen der Vignette ging das Datum fast vergessen; ohne Datum erinnert nichts. Es steht im Entwurf jedes Dokuments, die KI schlägt es vor | gebaut (`docs/history/2026-12-28-gueltig-bis.md`) |
| U123 | Bild der Unterschrift folgt dem Namen (29.12.2026) | «Wenn ich im Namen von info@ kommuniziere … und ich habe ein Google-Profilbild hinterlegt, dann hätte ich eigentlich gerne, dass das auch … dargestellt wird.» **Variante A**, ohne Schalter: jede Mail, die ein Mensch unterschreibt, trägt sein Google-Foto, sonst das Zeichen. Die Zustimmung klärt der Inhaber mit jeder Person selbst. Das ERP übernimmt ein neues Google-Bild von selbst und verweist am Postfach auf Google. Ändert U98 («das Bild gehört zur Adresse») | gebaut; `docs/history/2026-12-29-bild-folgt-dem-namen.md` |
| U124 | Ein PDF aus der Mail zeigt alle Seiten (29.12.2026) | «Man sieht eigentlich nur eine Seite und dann muss man nochmal klicken, um alles zu sehen.» Ein fremdes PDF zeigt auf `/dokument` und im ERP am Handy alle Seiten untereinander; die Datei heisst auf der Seite einer Mail nach dem Dokument («Rechnung Hydro AG.pdf» statt «scan.pdf»), ohne unsere Nummer; Vertrauliches heisst «Dokument.pdf» | gebaut; `docs/history/2026-12-29-pdf-seiten.md` |
| U125 | Jede Nachricht öffnet zum Ändern, auch die Notiz (29.12.2026) | «Warum kann ich eine Notiz, bevor ich sie ablege, nicht noch bearbeiten … eine Logik für alles». **Variante B**, überall: Notiz, Anruf und Intern aus einem Vorschlag öffnen wie eine Mail in der Eingabe; Artikel, Auftrag, Firma, Stück, Vorlage und Dokument haben dieselbe Eingabe statt der Zeile «Notiz». Preis: ein Tipp mehr beim unveränderten Ablegen. Eine Feldänderung bleibt «Übernehmen» an der Karte | gebaut; `docs/history/2026-12-29-notiz-aendern.md` |
| U126 | Stücke erst nach der Zusage (29.12.2026) | «Bitte das, was ihr baut, gerne umsetzen. Das der Knopf aber Richtpreis noch weglassen.» Verlangt die Vorlage Geld vorher, entstehen neue Stücke erst nach Zusage bzw. Anzahlung; ohne Stück ist kein Schritt dran; die Lieferbedingung steht auf der Offerte; ohne Zusage heisst der Auftrag «Angefragt». Das unverbindliche Papier im ERP wartet (Backlog) | gebaut; `docs/history/2026-12-29-stuecke-nach-der-zusage.md` |
| U127 | Ein Papier unserer Vorlage im Entwurf ganz sehen (29.12.2026) | «Das soll so sein, als ob ich das Dokument direkt im ERP verfasst hätte.» Für jetzt ein fertiges Papier unserer Vorlage aus einem Vorschlag, mit voller Vorschau und der Nummer auf dem Papier; das unverbindliche Papier am Auftrag kommt später | gebaut; `docs/history/2026-12-29-papier-im-entwurf.md` |
| U128 | Unterlagen je Artikel-Fassung (30.12.2026) | «STEP ist das Minimum … es ist ein Muss.» «Ich will eigentlich wegkommen von der Zeichnung, nämlich Masse sollen in der STEP-Datei vorhanden sein.» Das 3D-Modell (STEP) ist Pflicht für jeden Artikel in Stück (Stunden, Meter, Kilogramm usw. haben keinen Körper), ab der nächsten Fassung; Zeichnung (PDF), Zuschnitt (DXF) und weitere Dateien (Fräsprogramm, CAD-Quelle) sind freiwillig. Freigegeben ist fest: auch eine nachgereichte Datei gibt eine neue Fassung («Nur Unterlagen, Teil unverändert»). Ein neues Modell mit einer alten Unterlage ist gesperrt, bis jede «gilt weiter» trägt oder ersetzt ist. Falsche Sorte und Vertrauliches werden abgewiesen. Paket für den Lieferanten als ZIP, ohne die weiteren Dateien. Masse im Betrachter aus- und einblendbar. | umgesetzt (30.12.2026) |
| U130 | Der Ablauf ist der Auftrag: die Linie (31.12.2026) | Auftrag und Vorlage werden als eine Linie gezeigt; Dazugekommenes steht auf ihr, Schiefgegangenes daneben. 738 Fälle durchgespielt, Bau in Schritten: 1 Fehler von heute, 2 eine Kontrolle bevor etwas hinausgeht, 3 die Linie zeigen; erst danach der Umbau am Kern. Bericht: `docs/history/2026-12-31-linie-fehler-von-heute.md`. | Schritt 1 und 2 gebaut |
| U131 | Tragendes ohne gute Prüfung (31.12.2026) | Geht nur mit Grund und Name hinaus, bei jedem Empfänger, nie still. Die Prüfung steht zuletzt: jede Arbeit danach und jede Rückkehr öffnet sie wieder. Gesperrtes wird nie als gut geliefert, umgelagert nur mit Grund; das eigene Stück geht auch gesperrt zurück. Den Grund nennt ein Mensch, nie die KI. | Schritt 2 gebaut |
| U132 | Allein prüfen (31.12.2026) | Wer daran gearbeitet hat, darf auch prüfen, nur mit Grund; Grund und Name stehen an der Prüfung, im Verlauf und im Prüfprotokoll. T8, T9, T11, T12 bleiben zu zweit. | Schritt 1 |
| U133 | Mündliches Ja (31.12.2026) | Ja und Nein zu einer gestellten Offerte hält fest, wer es hört. Stellen bleibt beim Büro. | Schritt 1 |
| U134 | Vertipper zurücknehmen (31.12.2026) | Verschrottetes und eine falsch gebuchte Lieferantenrechnung lassen sich mit Grund zurücknehmen, sichtbar im Verlauf; wo zwei nötig waren, nimmt die zweite Person zurück; bezahlt: zuerst die Zahlung. Überholt E2. Losgelassen wird nur, was nicht begonnen ist; eine Rechnung zählt nie mehr, als zugeordnet gut geliefert ist. | Schritt 1 |
| U135 | 3D-Modell (31.12.2026) | Bleibt Pflicht für jeden Artikel in Stück, auch Gekauftes: der Betrieb soll später dreidimensional abgebildet werden. Bestätigt U128. | gilt |
| U136 | Es stockt (Expertenteam im Auftrag des Inhabers, 31.12.2026) | «Ich muss warten» am Schritt: worauf und weiter am (Pflicht). Ein Termin mit Grund, kein Zustand, sperrt nichts; angerufen wird weiterhin. Ändert U45. | Schritt 3 gebaut: Auftrag und Vorlage sind eine Linie; was schiefging, steht daneben |
| U137 | Rückruf (31.12.2026) | Wird ein Stück oder eine Fassung gesperrt und hat jemand ausserhalb etwas davon (auch verbaut; Kunde, Mieter, Lackierer), hat das Büro eine Aufgabe, bis jeder informiert ist oder die Sperre aufgehoben wurde. Informiert setzt ein Mensch, das ERP schreibt niemandem von selbst. Was abgeteilt wurde, ist beim Sperren wählbar, nie von selbst. Ein geliefertes Gerät einer gesperrten Fassung darf zur Reparatur. | gebaut |
| U138 | Schritt dazu, nur hier (1.1.2027) | Mitten im Auftrag lässt sich ein Schritt einfügen, der nur in diesem Auftrag gilt, mit Grund und Name; die Vorlage und der nächste Auftrag bleiben, wie sie sind. Eingefügt wird nur, wo danach noch nichts erledigt ist. Aus der Linie (U130, Paket 4/5), vom Inhaber am 1.1.2027 mit «Mach bitte weiter» ausgelöst. Bericht: `docs/history/2027-01-01-schritt-dazu.md`. | gebaut |

## 3. Vorschläge: Entscheid offen

### V1 – Dienstleistung an Privatkunden im Ausland (F2)
**Recht:** Eine Dienstleistung gilt dort als erbracht, wo der **Empfänger** seinen Sitz oder
Wohnort hat (MWSTG Art. 8 Abs. 1, «Empfängerortsprinzip») – für Firmen **und** Privatpersonen
(Ausnahmen Art. 8 Abs. 2, z. B. Arbeiten an einem Grundstück: dort, wo es liegt). Ist der
Empfänger im Ausland, ist die Leistung **in der Schweiz nicht steuerbar**: 0 %, mit Vermerk.
«Reverse Charge» (der Empfänger rechnet die Steuer selbst ab) gibt es nur bei **Firmen**; nur
dort braucht es seine MWST-Nummer. Eine Privatperson hat keine – heute lässt sich ihre Rechnung
darum nicht stellen. (Reparaturen an einer Maschine sind nach Schweizer Recht übrigens eine
**Lieferung**, MWSTG Art. 3 Bst. d – sie folgen dem Ort der Ware, nicht dieser Regel.)
**Vorschlag (klein):** ein Satz mehr im Katalog: «Nicht im Inland steuerbar» (0 %, Vermerk
«Ort der Leistung im Ausland, MWSTG Art. 8 Abs. 1»). Bei einer Dienstleistung ins Ausland
wählt das System selbst: **mit** MWST-Nr. der Gegenpartei → Reverse Charge, **ohne** → nicht im
Inland steuerbar. Die MWST-Nr. ist nur noch beim Reverse Charge Pflicht (wie heute).

### V2 – Ferien laufen im unbezahlten Urlaub am Wochenende weiter (F4)
**Was passiert:** Ferien wachsen jeden Kalendertag um 1/365 des Jahresanspruchs. An einem Tag
mit unbezahltem Urlaub wird dieser Anteil gekürzt – aber nur an Arbeitstagen; Samstag und
Sonntag mitten im Urlaub wachsen voll weiter (rund 2/7 zu viel).
**Vorschlag (klein):** Ein Kalendertag, der **innerhalb** eines ganztägigen unbezahlten Urlaubs
liegt (vom ersten bis zum letzten Tag), wächst nicht – auch am Wochenende. Ein halber Tag
unbezahlt kürzt wie heute nur diesen Tag.

### V3 – Mails: nie doppelt, nie verloren (F5, F6)
**Doppelt:** Heute wird erst gesendet, dann gespeichert. Stirbt der Dienst genau dazwischen,
sieht der nächste Abgleich «noch nicht gesendet» und schickt nochmals.
**Vorschlag:** Jede Mail bekommt **vor** dem Senden ihre eigene, feste Kennung (Message-ID aus
ihrer Nummer), und wir merken uns «Senden begonnen». Findet der nächste Abgleich eine Mail mit
«begonnen», fragt er Gmail zuerst: «gibt es eine gesendete Mail mit dieser Kennung?» – ja →
als gesendet vermerken, nein → senden. So geht jede Mail höchstens einmal hinaus.
**Verloren beim Neu-Verbinden:** Wird dasselbe Postfach neu verbunden, macht der Abgleich dort
weiter, wo der alte aufhörte (statt «ab jetzt»). Ist Gmails Stand zu alt, holt er alles seit dem
letzten Abgleich, seitenweise (statt nur 2 Tage / 200).

### V4 – Mengen in m, kg, l (und warum 10'000 Schrauben 40'000 Log-Zeilen machen)
Siehe **Abschnitt 5**. Entscheid: Ansatz «Gebinde mit Menge» ja/nein.

### V5 – Geld: Belege ohne Ware (Miete, Versicherung, eigene Dienstleistungen)
**Heute:** Jeder Auftrag bewegt Stücke; ein Beleg ganz ohne Ware geht nicht.
**Vorschlag (ohne die Grundregel zu brechen):** ein **Leistungs-Artikel** – ein Artikel mit
der Eigenschaft «Leistung» (Miete Halle, Versicherung, Montagestunde, Serviceeinsatz). Ein
Auftrag **erzeugt** davon ein Stück, das Zahlungsmodul rechnet es ab, und am Ziel wird es
«Erbracht» (endgültig, kein Bestand) statt «Freigegeben». Dazu:
- Monatsmiete = derselbe Auftrag mit **Wiederholung** (gibt es schon) – jeden Monat von selbst.
- Die Lieferantenrechnung nimmt **mehrere Steuersätze** (je Satz ein Betrag), wie unsere
  eigene Rechnung es schon kann.
- Nichts Neues an Prozess, Beleg, Log: nur eine Eigenschaft am Artikel und ein Zustand.

### V6 – Zeiterfassung: Monatsabschluss und Lohn
**Problem heute:** Alles wird ab dem ersten Vertrag neu gerechnet. Wer rückwirkend einen
Vertrag, einen Feiertag oder ein Geburtsdatum ändert, ändert still schon bezahlte Monate.
**Vorschlag – so sollte es laufen:**
1. Bis zum 7. des Folgemonats kann jede Person ihren Monat noch korrigieren (7-Tage-Regel gilt
   schon).
2. Danach **schliesst der Admin den Monat ab** (ein Knopf, für alle). Das System friert je
   Person die Zahlen ein: Soll, Ist, Saldo, Ferien, Absenzen, Überzeit – als Eintrag, der sich
   nie mehr ändert.
3. Ein abgeschlossener Monat ändert sich nie mehr. Rückwirkendes (Vertrag, Feiertag) wirkt erst
   ab dem ersten offenen Monat; eine Korrektur ist eine **Buchung im laufenden Monat** (gibt es
   schon).
4. **Lohn-Export:** pro abgeschlossenen Monat eine Datei (CSV) für die Lohnbuchhaltung.
5. **Überzeit** (ArG: über 45 bzw. 50 h/Woche, höchstens 170 h im Jahr) wird getrennt von den
   Überstunden gezählt und im Abschluss mitgeführt.
Nebeneffekt: die Berechnung beginnt beim letzten Abschluss – schnell, auch nach Jahren.

### V7 – Eine Meldestelle für den Betrieb («Warnungen mit Schweregrad»)
**Worum es geht:** nicht um Meldungen auf dem Bildschirm, sondern um das, was der Dienst
**für den Betreiber** notiert («Gmail nicht erreichbar», «Takt gescheitert»). Heute 28-mal von
Hand geschrieben, ohne Stufe – Google kann daraus keinen Alarm machen.
**Vorschlag:** EINE Stelle (`core/report.py`) für jede solche Meldung, mit Stufe (Info ·
Warnung · Fehler); bei «Fehler» schickt Google eine Mail (wie heute beim Takt). Entscheid:
ja/nein.

### V8 – Frontend: ein Paket von 2,2 MB, keine Klick-Tests
Siehe Abschnitt 4 (Erklärung). Vorschlag: (a) schwere Teile erst laden, wenn man sie öffnet;
(b) 5–8 automatische Klick-Tests gegen Dev. Entscheid: ja/nein je Teil.

### V9 – KI: Handgriffe aus fremden Mails
Siehe Abschnitt 4 (Erklärung). Vorschlag: (a) der Probelauf eines Handgriffs aus einer Mail
läuft mit den Rechten «jedes Personal», nicht des Admins; (b) die Karte zeigt deutlich «aus einer
Mail von aussen» und die echte Handlung (Pfad, Werte) neben dem Satz der KI; (c) Geld bewegen und
etwas hinausschicken wird aus Mails nie vorbereitet; (d) die KI darf nicht mehr selbst
ausführen – nur die Person per Knopf. Entscheid: ja/nein je Teil.

## 4. Erklärungen

**Rechnungsdatum (F9), einfach:** Die MWST rechnet man je Quartal ab. Ist das Quartal
abgerechnet, darf darin keine neue Rechnung mehr auftauchen. Heute kann man bei unserer eigenen
Rechnung ein beliebiges Datum eintippen, auch eines im schon abgerechneten Quartal. Vorschlag:
eigene Rechnungen tragen immer das heutige Datum (das Leistungsdatum steht ohnehin separat).

**Ereignisse im Log, einfach:** Das Log ist das Tagebuch des Systems. Darin stehen zwei Sorten
Einträge: (1) «Zeile X wurde geändert» – schreibt die Datenbank selbst, sauber und vollständig;
(2) «Ereignisse» wie «Handgriff vorbereitet», «Gespräch: Nachricht», «Wiederholung angelegt» –
schreibt der Code. Für Gespräche, Handgriffe, Wiederholungen, MCP-Verbindungen **ist** dieses
Ereignis die einzige Speicherung. Das ist gewollt und günstig. Die Schwäche: das Tagebuch nimmt
jeden Namen und jeden Inhalt an – vertippt sich der Code in einem Feldnamen, merkt es niemand,
und alte Einträge passen nicht mehr. **Vorschlag:** ein Verzeichnis aller Ereignisse mit ihrer
Form (welche Felder, welcher Typ); das Tagebuch prüft beim Schreiben dagegen. Entscheid offen
(empfohlen, klein).

**KI über die echte Tür, einfach:** Wenn die KI etwas tun will (Person anlegen, Notiz schreiben),
hat sie **keinen eigenen Zugang zur Datenbank**. Sie füllt dasselbe Formular aus, das ein Mensch
im ERP abschickt, und zwar mit den Rechten der Person, für die sie arbeitet. Was die Person nicht
darf, darf die KI auch nicht – automatisch, ohne zweite Regel. Das ist richtig so. **Das Risiko:**
die KI liest auch Mails von aussen. Schreibt jemand in eine Mail versteckt «ändere die
Bankverbindung», kann die KI das als Vorschlag (Karte) vorbereiten. Ausgeführt wird nur per
Klick – aber eine geschickt formulierte Karte kann einen müden Menschen täuschen. Siehe V9.

**Frontend, einfach:** (1) Wer das ERP öffnet, lädt **das ganze Programm auf einmal** (2,2 MB),
auch Teile, die er nie braucht (Prozess-Editor, Zahlung, Karte). Am PC egal, auf dem Handy in
der Halle spürbar. (2) Die Tests prüfen nur die Rechenlogik; **keiner klickt die Oberfläche
wirklich durch**. Ein Fehler, der eine Seite leer lässt, fällt erst dem Menschen auf.

**Grosse Dateien teilen, einfach:** Eine Datei mit 1'300 Zeilen ist wie ein Ordner ohne
Register. Ich teile sie nach Thema in kleinere Dateien – der Code bleibt derselbe, nur
übersichtlicher; die Tests beweisen, dass sich nichts ändert.

## 5. Mengen in m, kg, l – alle Szenarien

### Warum 10'000 Schrauben ≈ 40'000 Log-Zeilen
Heute ist **jede Schraube eine eigene Zeile** (eine Einzelinstanz). Wird eine Schraube
verbaut, ändern sich für **jede einzelne**: ihre Zugehörigkeit zum Auftrag (neu), ihr Status
(«Verbaut»), zwei Prozess-Ereignisse (eingetreten, durchgelaufen) und die Zugehörigkeit am Ende
– je ein Tagebuch-Eintrag. 10'000 × 4 ≈ 40'000. Das ist folgerichtig für Seriennummern-Teile
(Motoren, Steuerungen), aber unsinnig für Schüttgut.

### Der Vorschlag: «Gebinde mit Menge»
- **Stückartikel** (Seriennummer, `kind = einzeln`): bleiben **genau wie heute** – ein Stück =
  eine Zeile, Menge immer 1.
- **Chargenartikel** (`kind = batch`: Schrauben, Stangen, Blech, Kabel, Öl): eine Einzelinstanz
  ist ein **Gebinde** und trägt eine **Menge** in der Einheit des Artikels (Stk, m, kg, l), mit
  bis zu 3 Nachkommastellen. Eine Kiste mit 10'000 Schrauben = **1 Zeile** mit Menge 10'000.
- **Teilen statt Zählen:** Wird nur ein Teil gebraucht, entsteht aus dem Gebinde ein neues
  Gebinde mit genau dieser Menge (eigene Nummer `<Instanz>-<n+1>`); der Rest behält seine
  Nummer und Menge minus Teil. Das abgeteilte Gebinde ist ein ganz normales Arbeitsobjekt.
  → Die Einzelinstanz-Regel bleibt: **im Prozess wird nur mit Einzelinstanzen gearbeitet.**
- **Bestand** = Summe der Mengen (statt Anzahl Zeilen). Ein Stückartikel hat Menge 1 je Zeile –
  dieselbe Rechnung für beide.

### Szenarien
| # | Szenario | Heute | Mit «Gebinde mit Menge» |
|---|---|---|---|
| 1 | Wareneingang 3 Stangen à 6 m | 3 Stück, Länge unbekannt | 3 Gebinde à 6.000 m (oder 1 Gebinde 18 m, wie geliefert) |
| 2 | Wareneingang 10'000 Schrauben | 10'000 Zeilen | 1 Gebinde, Menge 10'000 Stk |
| 3 | Verbrauch 2.35 m Stange je Produkt | geht nicht | Teilen: 2.35 m werden ein eigenes Gebinde und «Verbaut» im Produkt; die Stange hat noch 3.65 m |
| 4 | Verbrauch 4 Schrauben je Produkt | 4 Zeilen ändern sich (×4 Log) | Teilen: 1 Gebinde à 4 Stk wird «Verbaut»; Kiste −4 |
| 5 | Bedarf grösser als ein Gebinde (5 m, Stange hat 3.65) | – | zwei Teile aus zwei Gebinden (FIFO), beide im Produkt vermerkt |
| 6 | Reststück 0.12 m | – | bleibt ein Gebinde mit 0.12 m; verschrotten mit Modul «Aussondern» (wie heute) |
| 7 | Verkauf 10 m Kabel | 10 «Stück»? | Zahlungsmodul: Position 10 m × Preis/m; beim Start des Auftrags werden 10 m abgeteilt |
| 8 | Prüfung (Datenerfassung) an einer Charge | 1 Scan je Instanz | unverändert – gescannt wird die Instanz |
| 9 | Bewegen eines Teils (5 kg aus einem 25-kg-Sack) | – | Auftrag mit Bewegen über 5 kg: 5 kg werden abgeteilt und bewegt (E4: nur über Auftrag) |
| 10 | Schwund/Messdifferenz (Sack hat 24.6 statt 25 kg) | – | Abweichungs-Auftrag mit Datenerfassung «Ist-Menge»; Differenz abteilen und aussondern – nachvollziehbar, nie still |
| 11 | Stückliste eines Produkts (Genealogie) | Zeile je Schraube | «4 Stk Schrauben aus Kiste 100000123-1», «2.35 m aus Stange …-2» – genauer als heute |
| 12 | Wiederholung (Abo) mit Material | wie heute | unverändert – die Menge steht in der Zeile |
| 13 | Preise | je Stück | je Einheit (CHF/m, CHF/kg); Betrag = Menge × Preis, gerundet auf Rappen |
| 14 | Verschrotten eines ganzen Gebindes | – | wie heute ein Stück |

### Was sich am Code ändert (ehrlich)
- Datenbank: `instance_units.amount` (Dezimalzahl, leer = 1), `order_lines.quantity` und die
  Mengen in der Stückliste (Verbrauch) werden Dezimalzahlen. Eine Migration, kein Datenverlust
  (heutige Zahlen bleiben gültig).
- **Der grosse Teil:** überall, wo heute «Anzahl Zeilen = Menge» gezählt wird (Bestand,
  Positionen im Beleg, Fortschritt im Prozessbild, Stichprobe, Verbrauch, FIFO), wird zu
  «Summe der Mengen». Das sind viele Stellen, aber jede ist gleich einfach. Tests über alle
  Szenarien oben vorher notiert (Matrix), dann umgebaut.
- **Teilen** ist EINE neue Schreibstelle (`instances.split`), sonst nichts Neues.
- Aufwand: gross (L), Risiko: mittel – weil Mengen überall vorkommen. Empfehlung: in einer
  eigenen Runde, mit der Szenario-Matrix zuerst.

### Was es nicht löst (bewusst)
Kein Umrechnen zwischen Einheiten (kg ↔ m) – ein Artikel hat genau eine Einheit. Keine
Reservierung (Material wird erst beim Erreichen des Moduls genommen, wie heute).

## 6. Aufräumen – Gesamtdurchsicht 09.11.2026 (Entscheid offen)

Gemessen mit `backend/scripts/deadcode.py` und drei unabhängigen Durchsichten (Schema, Backend,
Frontend); die wichtigsten Funde von Hand nachgeprüft. Entscheide E1–E14 nicht neu aufgerollt.

### A – Datenbank (klein, sicher)
- **A1 Tote Spalten**: `captures.note` (nie gelesen, nie geschrieben) ·
  `process_steps.source_article_id` (nur geschrieben) · `webauthn_credentials.transports`,
  `device_type` · `attachments.width`, `height` (niemand liest sie) · `log_seal.sealed_at` (prüfen).
  Zwei-Deploy-Regel.
- **A2 Doppelte Indizes**: `ix_vouchers_step_id` (neben `uq_vouchers_step`) ·
  `ix_time_contracts_person_object_id` · `ix_instance_units_instance_id` (je Anfang eines anderen) ·
  `ix_log_actor_at` (jede Abfrage filtert auch `event`). Weniger Schreibarbeit am Log.
- **A3 Kopie statt Ableitung**: `mailboxes.address` (die Adresse IST die Kontakt-E-Mail der
  Gesellschaft; Rest der persönlichen Postfächer in `mailbox.address_of`).
- **A4 (gross, nur prüfen)**: `article_process_steps` und `process_steps` haben dieselbe Form;
  `webauthn_challenges` könnte signiert werden wie MCP (ohne Tabelle). Nutzen klein → **nicht empfohlen**.

### B – Backend
- **B1 Eine Typ-Tabelle** «Typ → Tabelle, Wort» (heute an drei Stellen: `objects`, `ai_tools`,
  `records`); Namen auflösen über die Nummern-Registry statt sechs Abfragen.
- **B2 Die KI liest nur über die echten Routen** (`ai_tools.record` gibt heute rohe Spalten mit
  einer Ausschlussliste aus – eine neue Spalte ginge ungefragt an die KI). Datenschutz.
- **B3 Ein Zahlen-Leser**: `capture_types/measure._number` eigener Leser (`1'250` scheitert) →
  `domain/number`.
- **B4 Rechte ganz in `policy`**: `core/auth.require_role` prüft daneben; Literal `"admin"` an 3 Stellen.
- **B5 Sperren an einer Stelle** (`core/locks`: Verzeichnis der Schlüssel, eine API; heute 6
  magische Zahlen in 5 Dateien, 2 Arten).
- **B6 Zeit an einer Stelle**: `core/clock.utcnow()` (heute 4× `_now`, 22× `datetime.now`),
  ein `dd.mm.yyyy` statt 9× `strftime`.
- **B7 Reste**: unbenutzter Parameter `timekeeping.locked(actor)` · Altschlüssel in
  `core/signed` (Frist, dann `LINK_SECRET` Pflicht) · falsche Docstrings (`sites.operator`,
  `articles`) · `contact.py`: Prüfung und Telefon-Regel in den Dienst · Dateinamen
  `document.py`→`paper.py`, `records.py`→`record_labels.py` · KI-Kosten als `Decimal`.
- **B8 Imports oben, Schichten-Wächter** (domain → nichts, models → domain, services → models);
  ~160 Imports in Funktionen, echte Zyklen nur zwei.
- **B9 (gross)**: Beleg je Anfrage einmal laden, dann rein rechnen – der Lese-Cache mit globalen
  Listenern fällt weg.

### C – Frontend
- **C1 Tot**: `module-ui.Actions`, CSS `.btn-primary`, `.erp-partyrow`.
- **C2 Eine Handlung = `useAction`** überall (heute ~20× eigenes `busy` + `.catch`); Netzfehler als
  eigene Art statt Textvergleich.
- **C3 Ein Baustein je Muster**: Popover (5× von Hand), Pflicht-Label (3 Fassungen, 3 Farben),
  Vollbild-Blätter ohne `useDialog` (Entwurf, Scanner: kein Escape), Zeilen, `'—'` 25× als Text.
- **C4 `lib/api.ts` aus den Typen** (`openapi-fetch`): ~70 % der 1117 Zeilen fallen weg, Body und
  Antwort werden geprüft.
- **C5 Quelltext-Tests** (4'822 Zeilen Python lesen TSX per Text) → Spiegel generieren wie den
  Status-Katalog, Formregeln in ESLint.
- **C6 (gross, schrittweise)**: Stile – 1'037 Inline-Stile neben Klassen; grosse Bauteile
  (Composer, «+», Artikel) in Hook + Ansicht teilen.

### Empfehlung
Runde 1 (klein, sicher): A1, A2, A3, B3, B4, B6, B7, C1, C2, C3. Runde 2: B1, B2, B5, B8, C4, C5.
Später/nur bei Bedarf: B9, C6. Nicht: A4.

### Entscheid des Inhabers (09.11.2026) und Stand
- **Umgesetzt** (dev, Commits `bbeb8e6f` · `58a22e42` · `8de31580` · `f41a568d` · `fd126e1f`):
  B1–B7, C1–C5. Bericht: `docs/history/2026-11-09-aufraeumen-runde.md`; Urteil je alter Test:
  `docs/history/2026-11-09-tests-neu.md`.
- **Bewusst nicht** (aus B7): KI-Kosten als `Decimal` – eine Schätzung für den Deckel, kein
  gebuchtes Geld; die Umwandlung für das JSON des Logs brächte nur Aufwand. Der alte Schlüssel in
  `core/signed` bleibt: Abmeldelinks ohne Ablauf, die schon hinausgingen, müssen gültig bleiben.
- **B2 – zu wissen**: die KI sieht jetzt genau, was die Route einem Personal zeigt – an einer Person
  auch die technische Kennung `firebase_uid` (die Personen-Seite zeigt sie). Soll sie weg, dann
  aus der Seite – und damit auch für die KI.
- **A1–A3 umgesetzt** (Commits `9c2cd8ba` · Deploy 2 mit Migration 182): sechs tote Spalten und vier
  doppelte Indizes weg. **Bleiben bewusst:** `log_seal.sealed_at` (Nachweis, wann versiegelt wurde) und
  `mailboxes.address` (Kennung des Gmail-Kontos – «neu verbunden macht weiter» braucht sie, weil die
  Kontakt-E-Mail beim Trennen geleert wird).
- **Offen** (nicht entschieden): B8,
  B9 (Beleg einmal laden – später, wenn am Beleg gebaut wird), C6 (Stile, später). Fund aus C3:
  Inter wird im ERP zweimal geladen, mit Gewichten über 700.
