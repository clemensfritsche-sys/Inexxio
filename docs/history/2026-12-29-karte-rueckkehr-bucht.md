# Kartenzahlung auch bei der Rückkehr buchen (29.12.2026)

**Warum:** Eine online bezahlte Rechnung buchte nur der Webhook. Kam die Meldung nicht oder spät, blieb die Rechnung offen, und der
Kunde konnte sie über den Link ein zweites Mal bezahlen. Bestellungen der Website hatten das schon gelöst (`web_orders.arrive`).

**Was:**
- `stripe_pay.returned` bucht eine bei Stripe als bezahlt gelesene Sitzung über dieselbe Funktion wie der Webhook (`_book`). Die Route
  `…/{nr}/pay/{session}` ist darum `POST`. Der Kunde hört «eingegangen» auch, wenn unsere Buchung scheitert; der Fehler geht an uns.
- Der Bezahlknopf verlangt alle drei Schlüssel, auch `STRIPE_WEBHOOK_SECRET`.

**Bewusst nicht:** keine Aufgabe im Takt, keine Tabelle, keine neue Sperre (die eindeutige Referenz und die Sperre des Journals
genügen). Schliesst der Kunde den Browser vor der Rückkehr **und** kommt die Meldung nie an, bleibt die Rechnung weiter offen.
Erstattungen und Anfechtungen bleiben beim Webhook.
