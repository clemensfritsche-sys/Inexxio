# Runde 4 | zahlung und transport

## FRAGE 1: Höchstbetrag

**Empfehlung: Kein Höchstbetrag, er muss nicht eingrenzen. Dafür eine Regel vor dem Versand:** Die Bestellung geht immer durch. Ein Mensch prüft aber, bevor das Paket hinausgeht, wenn
1. die Bank die Karte nicht sauber bestätigt hat, **oder**
2. die Bestellung über CHF 2'000 liegt (unsere Setzung, nicht von Stripe).

Prüfen heisst: Firma oder Person selbst nachschlagen, dort anrufen (nicht die Nummer aus der Bestellung), Lieferadresse vergleichen. Passt es nicht: Geld zurück.

**Umsetzung ohne Aufpreis**
- Bei der Bezahlung `request_three_d_secure: any` setzen. `challenge` ist nur ein Wunsch, die Bank entscheidet [1].
- Nach der Zahlung `three_d_secure.result` und `wallet` der Belastung lesen. `authenticated` oder Apple Pay: versandbereit. Alles andere, auch Google Pay ohne 3-D Secure: prüfen.
- Eigene Radar-Regeln und die Prüfliste von Stripe gibt es erst ab Radar Plus (ab CHF 14 im Monat) [2][3]. Mit der Prüfung im ERP nicht nötig.
- Auf `radar.early_fraud_warning.created` hören und den Versand stoppen. Das fehlt heute.

**Lücken der Haftungsverschiebung**
- Stripe schreibt ausdrücklich: **keine Garantie**, auch nicht bei bestätigter Karte [1].
- Kann die Karte kein 3-D Secure, läuft die Zahlung normal durch, das Risiko bleibt meist bei uns [1].
- Apple Pay: Verschiebung bei allen grossen Netzen, Visa erst ab iOS 16.2 (ältere nur bei europäischen Karten) [4]. Google Pay: ja bei Karten auf dem Handy; bei Karten im Google-Konto nur mit 3-D Secure; bei «E-Commerce-Tokens» gar nicht [5].
- Sie gilt nur bei Betrug. «Nicht erhalten» oder «defekt» bleibt unser Streit [1].
- Rückfragen der Bank muss man beantworten, sonst kann der Schutz wegfallen [1].
- Rückbelastung: CHF 20, Bestreiten nochmals CHF 20 (zurück, wenn wir gewinnen) [6]. Üblich bis 120 Tage nach der Zahlung [7].

**Zahlen**

| Betrag | Gebühr CH-Karte (2.9 % + 0.30) [8] |
|---|---|
| 400 | 11.90 |
| 2'000 | 58.30 |
| 10'000 | 290.30 |
| 94'000 | 2'726.30 |

Ausländische Karten 3.25 %, TWINT 1.9 %, je + 0.30 [8]. Bei Erstattung bleibt die Gebühr weg. TWINT: höchstens CHF 5'000, laut Stripe nicht für B2B [9]. Karten technisch bis mindestens CHF 999'999.99 [10].

**Verworfen**
- *Erst reservieren, später belasten:* hält nur 7 Tage, geht nicht mit TWINT [9][11] und braucht einen neuen Buchungsweg.
- *Nur Zahlungen mit Haftungsverschiebung annehmen:* braucht Radar Plus und sperrt gute Kunden aus.

**Code heute:** Für «Mit Karte bezahlen» gilt **kein Limit**. `stripe_pay._payable` prüft nur Rechnung, Währung, Kurs und offenen Betrag. Auch 3-D Secure wird nicht verlangt. Eine Kranrechnung über 94'000 ist also mit Karte zahlbar, die 2'726 zahlen wir. Vorschlag: ab CHF 5'000 die QR-Rechnung zuerst zeigen, die Karte darunter.

**Was er unterschätzt**
- Die Gebühr ist sicher, der Betrug nur möglich.
- Neue Konten mit plötzlich hohen Zahlungen: Stripe kann eine verdächtige Zahlung 14 Tage zurückhalten [12] oder eine Reserve verlangen.
- Das Risiko steckt in der Menge: zehn Teile zu 2'000 sind 20'000.

**Unsicher:** Zu Firmenkarten fand ich keine eigene Regel, zu Amex mit 3-D Secure nichts Eindeutiges. Weil wir das Ergebnis je Zahlung lesen, ist beides abgefangen. Offen ist, ob der eingeschränkte Stripe-Schlüssel die Belastung lesen darf.

---

## FRAGE 2: Paket verloren oder beschädigt

**Empfehlung: A, wir ersetzen. Keine Jahrespolice für Pakete, dafür jedes Paket mit Unterschrift.**

| Warenwert (exkl. MWST) | Versand | Haftung der Post [13][14] |
|---|---|---|
| bis 1'500 | «Signature», + CHF 1.50 | bis 1'500 |
| 1'500 bis 5'000 | «Assurance», + CHF 7.00 | bis 5'000 |
| darüber, Palette, Kran | nur per Offerte, **einzeln versichert** | – |

Ohne Zusatz haftet die Post bis CHF 500, auch bei Sperrgut [13]. DPD: bis CHF 700, je nach Dienst [15]. Planzer: keine Angabe gefunden.

**Beispiel: 100 Pakete zu 400 CHF im Jahr (Warenwert 40'000)**

Annahme: 1 Schaden im Jahr (1 %), bewusst hoch. Eine amtliche Quote fand ich nicht. Ein Medienbericht nennt 0.12 % beschädigte Pakete in einem Sortierzentrum (nur im Suchtreffer gelesen) [16].

| Weg | Kosten im Jahr |
|---|---|
| A mit Signature | 150 fest. Schaden rund 415 mit neuem Porto; zahlt die Post, bleibt fast nur das Porto. **Rund 165 bis 565** |
| Assurance für alle | 700 |
| Einzelversicherung, üblich 1 %, mindestens CHF 20 [17] | **2'000** |
| Jahrespolice | Preis nicht öffentlich, nur per Offerte |

Selbst bei drei unbezahlten Schäden (rund 1'400) ist A günstiger als die Einzelversicherung. Beispiel Police: Allianz deckt online bis CHF 20'000 mit CHF 200 Selbstbehalt und **schliesst Pakete ohne Unterschrift des Empfängers aus** [18]. Bei 400 CHF Schaden kämen also höchstens 200 zurück.

**Recht**
- Nach OR 185 Abs. 2 geht die Gefahr über, sobald die Ware zum Versand übergeben ist [19]. Eine Sonderregel für Private fand ich nicht. Man darf es anders vereinbaren.
- Unsere AGB Ziffer 7: Private ab Erhalt, Betriebe schon ab Übergabe an den Transporteur. **A für alle braucht dort eine Änderung**, zum Beispiel:

> «Bei Bestellungen auf der Website tragen wir das Risiko, bis Sie die Ware erhalten, auch bei Geschäftskunden. Geht sie verloren oder kommt sie beschädigt an, ersetzen wir sie. Haben wir keinen Ersatz, erhalten Sie Ihr Geld zurück. Melden Sie Schäden bitte innert 5 Tagen mit Foto und behalten Sie die Verpackung. Privatkunden verlieren keine Rechte, wenn sie das vergessen.»

Für Lieferungen per Offerte bleibt die heutige Regel.

**Ablauf und Beweis**
- Beim Packen zwei Fotos (Inhalt mit Polster, geschlossenes Paket mit Etikett), am Auftrag ablegen.
- Beschädigt: Ersatz nach dem Foto des Kunden. Meldung an die Post innert **8 Tagen**, mit Verpackung [20].
- Verloren: Nachforschung, sobald die Laufzeit um mehr als 2 Tage überschritten ist, möglich bis 1 Jahr [20]. Dann Ersatz.
- Rückweg bei unserem Fehler: wir senden die Etikette, ebenfalls mit Signature.

**Was er unterschätzt**
- Die Post zahlt nur bei **geeigneter Verpackung**, höchstens den Kaufpreis exkl. MWST [14]. Schwere Stahlteile in dünnem Karton sind das echte Risiko.
- Hat der Empfänger der Post eine Zustellgenehmigung erteilt, ersetzt sie die Unterschrift [13]. Abweichend deponiert: keine Haftung [14].
- Die Unterschrift hilft auch gegen «nicht erhalten» bei der Kartenbank.
- **Die grosse Lücke ist nicht das Paket, sondern der Kran.** Laut Projektakte besteht keine Transportversicherung. Frachtführer begrenzen ihre Haftung oft nach Gewicht (Schweizer Sätze nicht belegt). Bei 28'000 bis 94'000 jede Fahrt versichern, Kosten in die Offerte.

**Für den Inhaber:** Beim Versicherer zwei Fragen stellen: Ist eigene Ware unterwegs irgendwo mitversichert? Eine Haftpflicht deckt das in der Regel nicht. Was kostet eine Transportdeckung nur für Krane und Paletten?

**Wechsel zu C,** wenn mehr als drei Schäden im Jahr unbezahlt bleiben oder oft Ware über CHF 5'000 verschickt wird.

**Nebenbefund:** `docs/stripe-setup.md` nennt veraltete Gebühren (Karte 1.5 bis 2.9 %, TWINT 1.3 %).

---

**Quellen (26.12.2026):**
[1] https://docs.stripe.com/payments/3d-secure/authentication-flow
[2] https://docs.stripe.com/radar/how-radar-works
[3] https://stripe.com/en-ch/radar/pricing
[4] https://docs.stripe.com/apple-pay/disputes-refunds
[5] https://docs.stripe.com/google-pay.md?platform=web
[6] https://support.stripe.com/questions/june-2025-pricing-updates-for-disputes
[7] https://docs.stripe.com/disputes/how-disputes-work
[8] https://stripe.com/en-ch/pricing
[9] https://docs.stripe.com/payments/twint
[10] https://docs.stripe.com/currencies
[11] https://docs.stripe.com/payments/place-a-hold-on-a-payment-method
[12] https://support.stripe.com/questions/payout-availability-delays
[13] Post, Preise Geschäftskunden Januar 2026: https://digital-commerce.post.ch/-/media/post/gk/dokumente/Angebote-und-Preise-fuer-Geschaeftskunden.pdf
[14] AGB Post Geschäftskunden: https://www.post.ch/-/media/post/agb/agb-postdienstleistungen-gk.pdf
[15] https://www.dpd.com/ch/en/sending/national-parcel-shipping
[16] https://www.paketda.de/news-kurznachrichten-20230323.html
[17] Angabe eines Versandvermittlers: https://www.letmeship.com/ch/blog/transportversicherung/
[18] https://www.allianz.ch/content/dam/onemarketing/azch/allianz/transport/offerte.html
[19] https://law.ch/lawinfo/kaufvertrag/gefahrtragung/gefahrtragung-beim-versendungskauf/ (Gesetzestext bei Fedlex nicht abrufbar)
[20] https://www.post.ch/de/pakete-versenden/schaden-oder-verlust
