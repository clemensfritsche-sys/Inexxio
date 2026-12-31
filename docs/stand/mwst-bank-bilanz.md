# MWST, Bank, Bilanz, Jahresabschluss

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## MWST-Abrechnung (Buchhaltung 1a – Plan `docs/konzept/buchhaltung-start.md` §5)

- Abschnitt «MWST» an der eigenen Gesellschaft (`components/erp/company-vat`, **nur Admin**, `GET /erp/companies/{nr}/vat?quarter=`):
  je Quartal die Ziffern des Formulars der ESTV mit den Papieren dahinter, zu bezahlen mit Frist, «Was noch fehlt». **Alles
  abgeleitet.** Rein gerechnet in `domain/vat_return`, zusammengetragen in `services/vat_returns`; massgebend ist
  Umsatz × Satz, der Unterschied zu den Papieren ist Runden (über CHF 1: ein Fehler). Eine Vorauszahlung zählt in ihrem Quartal (eine
  ersetzte Schlussrechnung ändert daran nichts, `vat_return.Prepaid.final`; eine ganz gutgeschriebene Anzahlung beansprucht nichts mehr, `Prepaid.early`),
  die Rechnung danach nur mit dem Rest.
- Von Hand nur 410, 415 und 420 (`vat_entries`, append-only, Grund und Beleg Pflicht, Migration 250). Die MWST einer Spesenquittung
  steht an ihrer Lohnzeile (`pay_lines.vat`).
- **Privatanteil Geschäftsauto**: Personalangabe `company_car` (Kaufpreis ohne MWST, nur Admin) → im Lohn 0.9 % je Monat, mindestens
  CHF 150 (`payroll.car_benefit`): im Bruttolohn (`benefit_car`), nach dem Netto wieder ab (`benefit_back`, kein Geld); Lohnausweis
  Ziffer 2.2 und Feld F.
- **Freigeben** (1b, `services/vat_release`, `vat_releases` append-only, Migration 251; 409 `early` · `stale` ·
  `released` · `halt`): unter der
  Sperre des Journals mit der Prüfsumme der Ansicht; schliesst die Bücher bis Quartalsende (`periods.close` – Späteres steht im nächsten
  Quartal), friert die Ziffern ein und legt die Datei der ESTV ab (`domain/vat_file`, eCH-0217 2.0.0, geprüft gegen das amtliche Schema in
  `tests/ech0217`; Feld `vat.return`, Teil `vat:<JJJJ>-Q<n>-<k>`, eingefroren, nur Admin). Hochladen tut ein Mensch; «Eingereicht» mit Tag
  (`vat.submitted`, nur die letzte, genau einmal). Rechnet das Quartal danach anders, gibt man neu frei; war die
  vorige eingereicht, ist es eine
  **Korrekturabrechnung mit allen Zahlen** (ersetzt ganz, nie eine Differenz).
- Aufgabe `vat-return:<Gesellschaft>:<Quartal>` (Admin, Teil `mwst`, Frist der ESTV) bis «Eingereicht», danach
  `vat-pay:<Gesellschaft>:<Quartal>` bis zur Bankzeile «MWST bezahlt oder erhalten» (`vat_release.unpaid`: offen ist höchstens die Summe
  aller eingereichten Quartale minus alles Bezahlte, ein Guthaben verrechnet sich, zuerst offen ist das jüngste; unter CHF 1 nichts). Die Datei für die ESTV lädt man an der Freigabe direkt herunter; ohne Wahl
  zeigt die Ansicht das älteste
  offene Quartal. **Paket** (ZIP, `services/vat_package`): Datei, Abrechnung, Posten, Journal, Belege, Prüfsummen;
  Löhne ohne Betrag, Fehlendes heisst «fehlt».
- Noch nicht gebaut: Jahresabstimmung.
- **Zahlung vor der Rechnung, danach eingelesen**: nur ein Hinweis (`early`) – die Steuer gehörte ins Quartal der Zahlung (MWSTG 40).

## Bank (Buchhaltung 2a · 2b – Plan `docs/konzept/buchhaltung-start.md` §5)

- **Ein Kontoauszug (camt.053) wird ganz übernommen**, mit derselben Handlung «Bankdatei einlesen» (`services/bank_file` → `services/bank`,
  rein `domain/bank`, Migration 252): jede gebuchte Zeile und der Stand. Anfangsstand + Zeilen ≠ Schlussstand, ein
  fremdes Konto (auch bei camt.054) oder ein
  Auszug, der nicht zu den früheren passt, wird abgewiesen; eine Lücke ist ein Satz, kein Halt. Dieselbe Buchung steht
  je Konto einmal (`bank_lines.entry`).
- `bank_statements` · `bank_lines` append-only, Beträge und Namen geheim im Log; die Datei eingefroren. Ein Storno der
  Bank ist eine eigene Zeile und bucht nie.
- **Der Schlüssel einer Buchung** entsteht an einer Stelle (`camt.numbered`): die Referenz der Bank und eine Prüfsumme über Richtung,
  Buchungstag, Betrag und Währung. Zahlung und Bankzeile tragen denselben, in jeder Datei und Reihenfolge (Tagesauszug, Monat, camt.054);
  nur ganz gleiche Buchungen einer Datei zählt er. Nennt eine spätere Datei eine schon gebuchte Referenz mit anderem Tag oder Betrag, fragt
  das ERP («Vielleicht schon erfasst»), statt zu buchen. Es fragt auch, wenn an derselben
  Rechnung am selben Tag derselbe Betrag schon aus einer anderen Bankdatei gebucht ist (eine verteilte Sammelzeile, dann ihre
  Einzelheiten). Ohne Referenz der Bank zählen Valuta, Zahlungsreferenz, Name und Konto, nie die laufende Nummer (`NtryRef`). Gezeigt wird die Referenz ohne Prüfsumme (`camt.shown_key`).
- **Konten** nur CHF und EUR: das mit der IBAN der Gesellschaft entsteht mit dem ersten Auszug, weitere fügt der Admin
  hinzu; entfernt = von vorn einlesen.
- Einlesen darf, wer Zahlungen erfasst; Stand und Zeilen sieht nur der Admin (`policy` «bank», Teil «Bank» im
  Abschnitt «Geld», `company-bank.tsx`).
- **Jede Zeile wird erklärt** (2b, `services/bank_explain`, rein `domain/bank_words`, `bank_explanations` append-only,
  Migration 253): der Mensch wählt ein
  **Wort**, nie ein Konto. Schon Gebuchtes wird nur verknüpft (Zahlung, Lohnlauf – EINE Zeile ohne Namen, die Lohndatei bis 60 Tage
  davor, bei gleichem Betrag die jüngste schon ausgeführte), «Lohnvorschuss oder Lohn zurück» geht in beide Richtungen auf 125, eine offene
  Rechnung über `payments.record`
  bezahlt; Kartenauszahlung (die Gebühr ist der Unterschied), Übertrag und freie Buchung geben ein Geldereignis `bank` ohne Geldzeilen.
  **Höchstens ein Vorschlag je Zeile, gebucht erst mit «Bestätigen».** Zurücknehmen mit Grund = Gegenbuchung.
- **Zurückgekommen** (`bank_words.RETURNED`): schreibt die Bank eine Zahlung zurück (IBAN falsch), erklärt man die Zeile mit der
  früheren (dasselbe Konto, derselbe Betrag, höchstens 90 Tage davor). Was die frühere bezahlte, wird gegengebucht und ist wieder
  offen; beide Zeilen stehen in EINER Erklärung. Vorgeschlagen beim Storno der Bank und bei einer Gutschrift desselben Namens.
- **Der Vorschlag vergleicht den Namen** (`bank_words.same_name`, ohne Rechtsform, «ü» = «ue»): von mehreren gleich hohen Rechnungen die mit
  dem Namen der Bankzeile; nennt die Bank einen anderen, kommt der Vorschlag zuletzt und sagt es (`other_name`). «Wie letztes
  Mal» nur, wenn der Betrag passt (höchstens das Zehnfache), sonst mit dem früheren Betrag («damals 80.00»).
- **Die Gebühr einer Kartenauszahlung** misst sich an dem, was die Kundschaft zahlte, ohne die Erstattungen darin (höchstens ein Zehntel).
- **Belastungen mit Empfänger, aber ohne Vorschlag**: einmal über den Zeilen steht der Weg (`BillHint`): zuerst die Rechnung oder Quittung unter «Ausgaben» buchen, mit Sprung dorthin.
- **Eine Bankzeile bezahlt eine oder mehrere offene Rechnungen** (`Ask.pays`, `bank_words.fill`): der gewählten Reihe
  nach gefüllt, an der letzten bleibt
  der Rest offen; mehr als offen nur mit Haken «bleibt als Guthaben» (`over`). Ergeben die offenen Rechnungen EINER
  Partei genau den Betrag, schlägt das ERP sie
  zusammen vor. Ihre Zahlungen nimmt man nur mit der Erklärung zurück. **Die Bankdatei ordnet nie still zu, wenn mehr
  kommt, als an der Rechnung offen ist**
  (`bank_file.more_than_open`; ausser es ist genau der gedruckte Betrag: dann eine Überzahlung).
- **Neben der Bank**, abgeleitet: Kasse, Kartengeld unterwegs, Kreditkarte, privat Bezahltes (Weg `private`, nur beim
  Lieferanten, mit Person), Restkaufpreis. Ein kleines Minus der Firmenkarte bei Käufen in fremder Währung ist der Kurs, nicht
  eine fehlende Rechnung (`_pocket_warning`); «Belastet» beim Erfassen nimmt den Betrag der Kartenabrechnung.
- **Kauf des Betriebs** (`services/takeover`): einmal, mit Vertrag, die Aufteilung ergibt genau den Preis; nur Meldeverfahren (ohne MWST).
- **«Abschliessen» hält an**, solange ein Auszug oder eine Erklärung fehlt (`bank_explain.close_problem`); die
  MWST-Freigabe wartet nicht darauf, sie zeigt es
  unter «Was noch fehlt». Aufgaben (Admin, Teil `bank`): `bank-statement:<Konto>:<Monat>` ab dem 5. Tag, `bank-lines:<Gesellschaft>`.
- Ein Geldereignis ohne Geldzeilen entsteht nur in `journal.event`. Invarianten I39 (Stand = Summe der Zeilen), I40
  (nichts doppelt erklärt).
- Noch nicht gebaut: Lieferanten aus dem ERP bezahlen, Kreditkarten-Datei.

## Bilanz und Gewinn (Buchhaltung 3a · 3b – Plan `docs/konzept/buchhaltung-start.md` §3, §5)

- **Niemand bucht: das ERP übersetzt.** Konten und Tabellen stehen im Code (`domain/accounts`,
  Kostenart/Steuercode/Bankwort/Lohnart → Konto; was
  keine Tabelle kennt, hält an, nie still auf «Übriges»), gerechnet rein in `domain/ledger` (Plus = Soll, Minus =
  Haben), zusammengetragen von
  `services/ledger.Book` aus Journal, Bank, Lohn, Handeinträgen der MWST und Umbuchungen. Bis zum Festschreiben ist alles eine Ableitung.
- **190 «Unterwegs zur Bank oder zu klären»**: eine erfasste Überweisung und ihre Bankzeile treffen sich dort und
  heben sich auf; 101/102 sind immer der Auszug.
- **Abschnitt «Bilanz und Gewinn»** an der eigenen Gesellschaft (`company-ledger.tsx`, `services/ledger_view`, nur
  Admin, Routen privat): verdient, auf der
  Bank, eigenes Geld; darunter Gruppen → Konto → Buchungen → Beleg, ohne Soll und Haben. Was fehlt (Lager, Ferien,
  13., Steuern), nicht aufgeht oder nach
  OR 725a/b warnt, steht als Satz da. Eine zweite Gewinnrechnung gibt es nicht («Stunden im Jahr» zeigt nur Stunden und Arbeitssatz).
- **Umbuchen** (`ledger_moves`, Ereignis `rebook`, append-only): «Von» (wo der Betrag heute steht) «Auf» (wo er hingehört), was Soll und Haben ist, sagt
  `accounts.hand_sides`; vorher zeigt der Server je Zeile «vorher → nachher» (`ledger_view.preview_move`), auch bei der Buchung des
  Treuhänders. Mit Grund, nie an Bank, offenen Rechnungen oder MWST
  (`accounts.hand_problem`); zurück nur mit Gegenbuchung.
- **Festschreiben** (`services/ledger_close.post_due`, `ledger_closings` · `ledger_posts` append-only, Migration 254):
  mit «Abschliessen» und der MWST-Freigabe,
  Monat für Monat ohne Lücke, je Monat eine Prüfsumme über den Monat davor. **Hält nie das Abschliessen oder die MWST
  auf**; was fehlt, steht als Satz. Was
  danach kommt, steht im nächsten Monat. Halt: Bank nicht vollständig, Soll ≠ Haben, Festgeschriebenes rechnet heute anders.
  Solange ein abgeschlossener Monat wartet, steht die Aufgabe `books-post:<Gesellschaft>` (Teil `buecher`).
- **Der Kontenplan braucht keine Unterschrift** (Inhaber 22.12.2026). Seine Prüfsumme (`ledger_plan.checksum` über
  Konten, Tabellen und Beispielfirma; ein Test hält sie
  fest; wer nur eine Regel in `domain/ledger` ändert, zählt `RULES` hoch) steht an jedem Monat, der Plan selbst im Log
  (`books.plan`). **Gleicher Plan, anderes Ergebnis:
  Halt. Geänderter Plan: das ERP berichtigt den Unterschied im nächsten Monat** (`Book.corrected`, Quelle `<Quelle>:c<Monat>`) und sagt es.
- **EUR-Konto**: am Monatsende zum Kurs des Monats, der Unterschied auf Kursdifferenzen; der Kurs eines
  festgeschriebenen Monats bleibt, ein fehlender ist
  eine Aufgabe. **Anlagen**: weicht 161 von den Anlagen an den Stücken ab, steht es da; ist ein Kauf als Aufwand
  gebucht, hält das Festschreiben (ohne
  erfassten Kauf des Betriebs mit dem Satz «zuerst den Kauf des Betriebs erfassen»).
- **Ein festgeschriebenes Bankkonto** wird aufgelöst statt entfernt (`bank_accounts.closed_on`, letzter Auszug mit
  Stand 0). **Zahlt ein Lieferant zurück**,
  erklärt man die Bankzeile (`payments.refund` nur aus der Bank). Eine zurückgenommene Spesenquittung lässt sich neu
  bestätigen (`booking_no`).
- Die MWST-Freigabe ist ein Geldereignis `vat` (222); ein Handeintrag der MWST trägt eine Kostenart. Export je Jahr
  als ZIP (Soll und Haben, Salden, Konten, Prüfsummen).
- Invarianten I41 (Soll = Haben, offene Posten, Bank), I42 (Festgeschriebenes unverändert). Noch nicht gebaut: das
  Vorjahr neben dem Stand am Bildschirm (auf der Jahresrechnung steht es).

## Jahresabschluss (Buchhaltung 4 – Bericht mit Soll `docs/history/2026-12-22-buchhaltung-4.md`)

- **Eine eigene Schicht neben der Monatskette** (`year_entries` append-only, Migration 255; rein gerechnet
  `domain/year`, `Book.layers` · `Book.shown`):
  festgeschriebene Monate ändern sich nie. Rechnungen über Neujahr gehen am 1. Januar zurück, Lager und Rückstellungen
  bleiben bis zum nächsten Abschluss.
- **Eine Liste, ein Punkt nach dem andern** (`services/year_close`, `company-year-end.tsx`, nur Admin, Routen privat):
  Lager und angefangene Aufträge am
  31.12. (`services/inventory`, abgeleitet, mit Zählliste), Rechnungen über Neujahr, Ferien und Stunden,
  Sozialversicherungen, Garantie, unsichere Kunden,
  EUR-Kurs, Buchungen des Treuhänders, Steuern. «Stimmt» übernimmt den Vorschlag, «Ändern» nimmt einen Betrag mit
  Grund; ändern = neue Zeile mit `replaces_id`.
  Eine Rechnung, die am 31.12. stand und erst danach gegengebucht ist, zählt am Stichtag weiter, auch im Lager; von der neuen
  Buchung ist nur das Mehr ein Vorschlag für das alte Jahr (`Inventory.corrected`, `Year._there`). Ein verkauftes Gerät kostet den
  Auftrag, der es verkaufte, nie die Reparatur (`finish.sale_of`).
  Steht in den Büchern ein Lager, ergeben die Stücke aber 0, bietet die Karte zuerst «Ändern» an (`doubt`).
  Rechnet das ERP danach anders, heisst der Punkt «Noch einmal ansehen».
- **Jahresrechnung und Inventar** (`services/year_paper`, OR 957a bis 959c, Felder der Gesellschaft, nur Admin): erst,
  wenn alle Monate festgeschrieben, die vier
  MWST-Quartale freigegeben, das Vorjahr unterschrieben und jeder Punkt samt Anhang entschieden ist. Von Hand
  unterschrieben (der Scan löst ab; im ERP und über den Link gibt es dafür kein «Unterschreiben», `documents.BY_HAND`) → alles
  gesperrt. **Unterschrieben ist ein geprüftes Ereignis** (`books.year_signed`, `documents.ON_REPLACE`), nie eine
  Referenz: nur für genau die Zahlen von
  heute; Papier und Scan bleiben für immer; «Neu öffnen» mit Grund nur vor der Genehmigung und solange kein späteres
  Jahr unterschrieben ist. **Genehmigt** (OR 804) bucht 5 % in die
  Reserve; bei Kapitalverlust nur mit dem Bericht des Revisors (OR 725a).
- **Ohne Wert im Inventar**: Stücke ohne Einkaufspreis und Eigentum anderer («Gehört») stehen je in einem eigenen Abschnitt, mit Menge und Name
  (`year_paper._unvalued`). Es gilt der Besitzer am 31.12. (`piece_owner.at`); ändert er sich nach dem Entscheid, ist «Lager» noch einmal anzusehen und
  ein wartendes Papier gilt nicht mehr (`Year.theirs`). Das Inventar einer unterschriebenen Jahresrechnung bleibt wie sie (`_frozen`).
- **Rückfrage**: stehen Maschinen in den Büchern, die an keinem Stück als Anlage geführt sind, fragt die Jahresrechnung einmal nach
  (`Year.ask`, 409 `ask`, weiter mit `sure`). Die Umsatzabstimmung meldet sich ab CHF 1, Gutschriften mit Vorzeichen.
- Das erste Geschäftsjahr darf länger sein (`company_settings.first_year_start` · `_end`). Aufgabe
  `books-year:<Gesellschaft>:<Jahr>` (Admin, Teil `abschluss`).
  Der Export (zuerst angeboten: das Jahr, das abzuschliessen ist) trägt Jahresabschluss, offene Rechnungen, Anlagen, MWST-Abgleich und jeden Beleg. Invariante I43.
