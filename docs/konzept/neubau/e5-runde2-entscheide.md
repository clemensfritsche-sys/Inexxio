# E5 Runde 2 – Entscheide des Inhabers (20.12.2026)

> Status: entschieden, Bau beginnt. Grundlage: vier Expertenrunden am 20.12.2026 nach dem Test von E3/E4 auf
> Dev (Rückmeldungen zu E4 · Karte/Kurs/Quittung · Treuhand TH1–TH10 · UX Abschnitt «Geld»). Grundsätze:
> robust · einfach · günstig – alle zusammen. Wo diese Datei einem älteren Soll widerspricht, gilt sie.

## A – Korrekturen an E5a (MWST)

- **A1 Stornogebühr:** Pflichtwahl **ohne Vorbelegung**: «Entschädigung für erbrachte Arbeit / einvernehmliche
  Auflösung» (Entgelt, mit Steuercode) oder «Annullierungsentschädigung nach AGB / Reugeld» (Schadenersatz, ohne
  MWST, kein MWST-Hinweis auf dem Papier; MWSTG 18 Abs. 2 Bst. i, MWST-Info 04 Ziff. 3.8). Der Rechtsgrund wird
  gespeichert. Ersetzt «ohne `tax_code` der erste Code» aus «Im Bau entschieden (E5a)».
- **A2 Rückzahlung einer Vorauszahlung:** Wird Geld einer Vorauszahlung (Quittung mit MWST, E3) zurückbezahlt,
  entsteht ein Papier **«Gutschrift zur Quittung <Nr> vom <Datum>»** mit Netto und Steuer je Satz (MWSTG 27 Abs. 2/4,
  41; MWST-Info 09 Ziff. 1.11). Nur so hat eine Rückzahlung Steuerwirkung. Eine Rückzahlung nach einer Gutschrift
  oder einer Doppelzahlung hat keine (kein Papier).

## B – Papierkopf und Titel

- **B1 Kopf** (Entscheid mit Datum – der Kopf wandert nicht ein drittes Mal): über der Haarlinie nur das grosse
  Wort und «Nr. <Nr> | <Datum>». Unter der Linie, rechts neben der Anschrift, **zuoberst in den Fakten fett**
  «Auftrag <Nr>» und – wo es eine gibt – «Offerte <Nr>» (bei der Quittung/Gutschrift die Rechnung bzw. Quittung),
  dann eine feine Linie, dann die übrigen Fakten. Auf einer Folgeseite (nur Zahlteil) «Nr. | Datum | Auftrag <Nr>».
- **B2 Titel der Papiere:** gross immer **«Rechnung»** für Rechnung, Anzahlungs-, Teil- und Schlussrechnung; die Art
  als fette erste Zeile über den Positionen («Anzahlung 30 % auf das Total von CHF … gemäss Offerte …»,
  «Teilrechnung …», «Schlussrechnung – abzüglich Anzahlung …»). Mail-Betreff «Rechnung <Nr>». Im ERP bleibt die
  Art (Listen, Saldo, `Document.art`). Gutschrift, Mahnung, Quittung, Offerte behalten ihr Wort.
- **B3 Titel des Auftrags:** bleibt **intern** (nicht auf dem Papier) und **frei änderbar** (Inhaber: «für uns
  intern»). Keine Änderung.

## C – Abschnitt «Geld» (UX)

Aufbau von oben nach unten (Variante A der UX-Runde):
1. **Stand:** offen CHF … von … · bezahlt … · fällig seit …; Stufenleiste Offerte → Zusage → Rechnung → **Bezahlt**.
2. **Als Nächstes:** genau eine Handlung, **schwarz** (`primary`); alles in dieser Stufe Mögliche hinter
   «Weitere ▾»; Handlungen späterer Stufen stehen nicht da; ein Formular zugleich, jedes mit «Zurück».
   **Rot nur im Kopf** des Auftrags; «Endgültig …» ist kein Rot.
3. **Papiere und Zahlungen:** eine Zeile je Ereignis, Stand als Etikett; Klick auf eine Rechnung klappt Stand,
   Mahnungen und ihre Handlungen auf; Zahlung + Gegenbuchung als eine durchgestrichene Zeile; Offerten und Zusage
   in dieser Zeitlinie (keine doppelte Nummer).
4. **Positionen:** eine Zeile je Position, Editor nur für die angeklickte, «+ Position» als Zeile, Steuer nur
   zeigen, wenn es mehr als eine Wahl gibt; nach der Zusage zugeklappt.
5. **Summen** je Satz nur bei mehr als einem Satz. **Bedingungen** als eine Zeile mit «ändern».
6. Am Handy: Objektnummern nie kürzen, nur Zusätze.

## D – Vorlage und Offerte

- **D1 Verrechnung:** eine Frage statt «Geld vorher» + «Schluss»: keine Rechnung · Rechnung am Schluss · Offerte →
  Schlussrechnung · Offerte → Anzahlung x % → Schlussrechnung. Widersprüchliche Paare weist T1 ab (`gaps`).
  Teilrechnung und Hauptknopf achten T7.
- **D2 Aufgabe «Schlussrechnung stellen»:** «Fertig bis» vorbei, Zusage oder Anzahlung da, keine Schlussrechnung.
- **D3 Gültig bis:** Datumsfeld mit Knöpfen 14 · 30 · 60 Tage, daneben das ausgeschriebene Datum; auf dem Papier
  das Datum nur einmal (OR 3).
- **D4 Anzahlung:** Prozent in der Vorlage (Regel des Betriebs); die **Offerte trägt die Anzahlung** (vorbelegt aus
  der Vorlage, wahlweise als Betrag), Teil des Fingerabdrucks; die Anzahlungsrechnung übernimmt sie, bleibt änderbar.
- **D5 Offerte ablehnen:** auf `/dokument` und von Hand im ERP, Grund freiwillig (Preis · Termin · anderer
  Anbieter · verschoben · Freitext); Zustand «abgelehnt», genau einmal, danach keine Zusage mehr; eine offene
  Nachricht an uns (= Aufgabe); «nachfassen» entfällt; der Auftrag bleibt (nie automatisch storniert).

## E – Karte und Quittung

- **E1 Eingeschränkter Stripe-Schlüssel** (`rk_…`) statt `sk_…`: nur Checkout Sessions Write, Charges Read, Refunds
  Write (Doku `docs/stripe-setup.md`, Inhaber legt ihn an).
- **E2 «Mit Karte erstatten» im ERP** (ersetzt E5-Entscheid 5): Stripe Refund API, Teilbetrag, Idempotency-Key je
  Dialog, Obergrenze wie heute (`online_left`, `refundable`), synchron mit deutscher Abweisung; **gebucht nur durch
  den Webhook** (eine Quelle); Ereignis `money.refund_requested`, Anzeige «ausgelöst, wird gebucht». Recht
  `money.payment`.
- **E3 Zahlungsbestätigung nach Kartenzahlung:** genau einmal (nur bei «booked»), kurze Mail im Kleid des Hauses
  über `outbox`, kein neues Papier. Stripe-eigene Quittungen («Successful payments») aus.
- **E4 «Quittung senden»** nach einer Vorauszahlung: ein Klick öffnet die Mail mit dem Papier.

## F – Kurs (E5b)

Von Hand je Monat, nur EUR; Aufgabe **ab dem 25. des Vormonats** (dann publiziert die ESTV); auf dem Papier
«ESTV-Monatsmittelkurs gültig für MM.JJJJ»; Netto in CHF je Satz speichern; «MWST in CHF» freiwillig. Ein Knopf
«Kurs holen» (BAZG-XML, nur als Vorschlag mit Bestätigung) erst, wenn der Abruf aus europe-west6 belegt ist.

## G – Treuhand und MWST

Alle Empfehlungen der Treuhand-Runde gelten (Liste «Was das Soll ändern muss» in
`docs/history/2026-12-20-e5-runde2-experten.md`). Die offenen Punkte (Einordnung Service/Reparatur/Prüfung als
werkvertragliche Lieferung, Montage DE/AT, Stornogebühr in den AGB, Form der Schlussrechnung U7) beantwortet ein
eigenes Expertenteam **final**; dessen Antworten werden umgesetzt.

Die finalen Antworten des Gremiums: `mwst-ort-und-codes.md` (Soll für Teil G).

## H – Entscheide zu den Antworten des Gremiums (20.12.2026)

1. **AGB Ziff. 12.2 «Rücktritt vor Fertigstellung»** kommt in die AGB, Wortlaut wie in `mwst-ort-und-codes.md` §3,
   **Annullierungsentschädigung 10 %** des Nettopreises der nicht ausgeführten Leistungen. Neue Fassung der Vorlage
   (`backend/app/assets/legal/agb/<gültig ab>.md`). Die Stornogebühr «Annullierungsentschädigung» (`damages`) ist nur
   wählbar, wenn die AGB-Fassung der angenommenen Offerte die Klausel trägt.
   *Nachtrag 20.12.2026 (R1):* diese Prüfung ist entfernt; die Annullierungsentschädigung ist immer wählbar
   (`r1-korrekturen-entscheide.md` Punkt 9). Die Klausel bleibt in der Vorlage.
2. **Mahngebühr bleibt in den AGB** (Ziff. 6, CHF/EUR 20) als Möglichkeit; in aller Regel wird sie nicht verlangt.
   Das ERP mahnt weiter **ohne Gebühr**; kein Schalter. Soll sie einmal verlangt werden, ist das eine Position auf
   einer eigenen Rechnung von Hand.
3. **Privatkunde in DE/AT** (Arbeit beim Kunden, Werklieferung) **und DDP mit Ware nach DE/AT: anhalten** – Halt mit
   Aufgabe `money-register` «Registrierung DE/AT nötig»; keine Registrierung geplant.
