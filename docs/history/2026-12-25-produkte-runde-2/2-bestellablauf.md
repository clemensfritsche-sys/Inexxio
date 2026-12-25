# 2 | Bestellablauf: wann der Auftrag entsteht, und wie wenig wir dafür tun
Geprüft am 25.12.2026 am Code von develop `165f3605` (letzte Migration 279). «Ausgeführt» heisst: in einer Kopie gegen PostgreSQL laufen lassen. «Gelesen» heisst: nur im Code gelesen. Quellen Q1 bis Q14 am Schluss.
## 1 Urteil in fünf Sätzen
1. **Endgültig: zuerst Geld, dann Auftrag.** Wer sofort bezahlt, bekommt den Auftrag im Moment der Zahlung; eine Firma auf Rechnung bekommt ihn beim Klick.
2. So machen es Shopify und Stripe; WooCommerce und Adobe legen vorher eine unbezahlte Bestellung an und müssen sie wieder aufräumen.
3. Aus fünf Fällen werden **zwei Wege: «Sofort» und «Mit Offerte»**. Alles andere ist Inhalt, nicht Ablauf.
4. Beim Teil ab Lager bleiben für uns **drei Handgriffe statt rund 24** (dazu das Etikett der Post): Aufgabe öffnen, Stück scannen, «Versendet».
5. Zwei Lücken muss Stufe 2 schliessen: Ein zurückgegebenes Stück wird heute **nie wieder frei**, und die AGB kennen nur den Kauf über eine Offerte.
## 2 Befunde, nach Gewicht
**B1 Der Standard.** Gemeinsam ist den Shops: Geliefert wird erst, was bezahlt ist oder auf Rechnung geht. Verschieden ist nur, ob es schon «Bestellung» heisst.
| Wer | Bestellung entsteht | Bestand gehalten | Abgebucht | Rechnung | Vertrag |
|---|---|---|---|---|---|
| Shopify (Q1 bis Q3) | wenn die Zahlung bestätigt ist, vorher «abgebrochener Checkout» | ab Bestellung | sofort (Voreinstellung) | nicht geprüft | Sache des Händlers |
| Stripe Checkout (Q4, Q5) | «Erfüllen» nach der Zahlung, genau einmal | Sitzung läuft ab, frühestens nach 30 Min. | sofort | nicht geprüft | Sache des Händlers |
| WooCommerce (Q6) | beim Absenden, «Pending payment» | X Minuten, abgezogen bei Zahlung | mit der Zahlung | nicht geprüft | Sache des Händlers |
| Adobe Commerce (Q7) | beim Absenden, «Pending» | ab Absenden, Storno gibt frei | nicht geprüft | je Bestellung, auch von selbst | Sache des Händlers |
| Digitec, Galaxus AT/DE (Q8) | beim Absenden | nicht belegt | nicht belegt | nicht belegt | Digitec mit der Bestellung, Galaxus AT/DE erst mit der Versandbestätigung |
| Würth (Q9), Bossard (Q10) | beim Absenden | nicht belegt | auf Rechnung, 25 bzw. 30 Tage netto | nicht belegt | Würth: wenn nicht innert 5 Tagen abgelehnt; Bossard: Auftragsbestätigung massgebend |

- **B2 Warum nicht «Auftrag zuerst».** Unser Auftrag trägt eine Nummer für immer, wird nie gelöscht und greift ein Stück. Jeder Abbrecher hinterliesse einen stornierten Auftrag. Preis dafür: In 30 Minuten können zwei Leute dasselbe letzte Stück bezahlen. Darum gibt es «Sofort» nur **ab 2 freien Stücken**. Kommt es trotzdem öfter als einmal im Monat vor, halten wir das Stück am Zettel, der Auftrag bleibt nach dem Geld.
- **B3 Ein zurückgegebenes Stück bleibt für immer verkauft (ausgeführt).** Umlagern und Gutschrift gehen, danach ist es «bei uns», aber nicht frei. Von der Position lösen lehnt das ERP ab: «Die Schlussrechnung ist gestellt». Das Versprechen «14 Tage Rückgabe» braucht also Code.
- **B4 Der ganze Weg läuft schon auf dem heutigen Kern (ausgeführt).** Auftrag durch das System, Zahlung 540.50 mit Quittung, Abschliessen, Lieferschein, Rechnung, offen 0.00, «abgeschlossen». Zwei Dinge hielten an, die das Bestellen selbst setzen muss: Eigentum «geht an die Partei» und das Stück auf der Position.
- **B5 Was sich seit dem 23.12. geändert hat.** (a) Tor T2 gilt jetzt auch beim Abschliessen: Ohne Zusage oder Anzahlung geht nichts gut zum Kunden (ausgeführt); das Loch aus Papier 8 ist zu. (b) Das Zahlfeld lebt 31 Minuten, ein neues schliesst das alte (gelesen). (c) Eine nicht buchbare Zahlung antwortet 500, Stripe stellt erneut zu. **Aber:** Eine Zahlung ohne passende Rechnung antwortet 200: Es gibt eine Fehlermeldung, aber kein Nachholen. Der Bestellzettel braucht im Webhook seinen eigenen Zweig davor. (d) Kunden ohne E-Mail legt nur das Büro an; online bleibt die E-Mail Pflicht. (e) Mails, Nachfassen und PDF (U85 bis U98) ändern den Entscheid nicht.
- **B6 Kein vierter Verrechnungswert.** Papier 8 wollte «vorausbezahlt». Unnötig: Der Auftrag entsteht erst nach dem Geld, also genügt «Rechnung am Schluss» (ausgeführt: keine Sperre). Mit «Anzahlung» oder «Offerte» bliebe ein voll bezahlter Auftrag gesperrt (ausgeführt).
- **B7 Wer darf.** Packen, antworten und versenden darf jedes Personal (`erp`). Rechnung, Gutschrift und Erstattung verlangen die Fähigkeit «Büro» (`money.issue`, `money.payment`; ausgeführt: ohne sie abgewiesen). Ihr Entscheid «alle» ist also eine **Einstellung an der Person, kein Code**. Zielkonflikt: Damit darf auch jeder Geld zurückgeben. Bei zehn Leuten vertretbar, das Log nennt den Namen.
- **B8 Die Erstattung bei TWINT.** Wir hören auf `charge.refund.updated`; Stripe schreibt, das gelte nur für gewisse Zahlarten, für alle sei es `refund.updated` (Q11). Beide und `refund.failed` abonnieren, sonst bliebe eine gescheiterte Erstattung unbemerkt.
## 3 Was wegfällt oder zusammenfällt
| Weg | Dafür |
|---|---|
| Fünf Fälle | «Sofort» (Paket, Schweiz, ab 2 frei, fester Preis) und «Mit Offerte» (Bauen, Kran, Service, schwer, Ausland) |
| Schritte «Packen» und «Versenden», Knopf «Abschliessen», «Lieferschein», Stück auf Position, «Rechnung stellen» | **ein** Handgriff «Versendet» |
| Status «Verpackt» beim Kunden | nur «Bestellt» und «Unterwegs»; mehr wissen wir nicht sicher. Storno geht bis zum Scan |
| Eigene Mails für Quittung und Rechnung | zwei Mails: Bestätigung mit Quittung; «Unterwegs» mit Sendungsnummer und Rechnung |
| Teilzahlung, Teillieferung und Anzahlung online | gibt es nur mit Offerte |

**Geht es mit einem Papier weniger?** Für den Kunden fast: zwei Mails, je ein Papier. Das Gesetz verlangt eine Rechnung nur auf Wunsch, und jedes Abrechnungspapier gilt als Rechnung (MWSTG Art. 26, Art. 3 Bst. k). Die Steuer entsteht schon mit der Vorauszahlung (Art. 40), darum bleibt die Quittung. Unser ERP braucht die Schlussrechnung für Leistungsdatum, Ertrag und Abschluss. Sie ganz zu streichen hiesse, die Buchhaltung umzubauen: teuer, ohne Nutzen für den Kunden.
**Zielkonflikt mit «Kein Papier entsteht von selbst»:** Die Rechnung über offen 0.00 hängt am Knopf «Versendet und Rechnung freigeben». Ein Mensch gibt sie frei, nur nicht mit einem eigenen Klick. Hat er «Büro» nicht, geht die Ware trotzdem hinaus, und die Rechnung wird eine Aufgabe fürs Büro.

**Handgriffe bei uns** (Klick, Feld oder Scan je 1; an den Masken gezählt, nicht gestoppt, Genauigkeit rund 3; ohne Bauschritte und ohne Etikett der Post):
| Fall | Heute | Neu | Was bleibt |
|---|---|---|---|
| Teil ab Lager | 24 (auf Rechnung 18) | **3** | Aufgabe, Scan, «Versendet» |
| Teil, das wir bauen | 22 | **9** | Auftrag aus Anfrage 1, Preis und Termin 2, Offerte senden 2, Versand 3, Rest freigeben 1 |
| Kran nach Mass | 30 | **13** | Auftrag 1, Preise 4, Offerte 2, Anzahlung 2, Übergabe 2, Schlussrechnung 2 |
| Service, Prüfung | 17 | **8** | Auftrag 1, Termin 1, Gerät scannen 1, Aufwand 2, Abschluss 1, Rechnung 2 |
| Schwer oder Ausland | 26 | **12** | wie Bauen, dazu Fracht anfragen 1, Frachtposition 2 |

Die 24 von heute: Anfrage öffnen und Auftrag anlegen 8, Eigentum 1, Offerte 3, Anzahlung 3, Schritt 2, Abschliessen 2, Lieferschein 1, Position 1, Rechnung 3.
## 4 Konkreter Vorschlag
### 4.1 Ablauf zum Zeichnen
| Nr. | Kunde tut | Kunde sieht | System tut | Wir tun |
|---|---|---|---|---|
| 1 | «Bestellen» | Preis, Versand, Total | nichts | nichts |
| 2 | «Zahlungspflichtig bestellen» | Zahlfeld, 30 Minuten | prüft Preis und Bestand, schreibt den **Bestellzettel** (kein Auftrag, kein Griff) | nichts |
| 3 | bezahlt | «Danke, Bestellung 100 000 016» | **in einem Zug:** Person, Auftrag, Eigentum, Griff, Zahlung, Quittung, Mail 1 | nichts |
| 4 | wartet | «Bestellt», Knopf «Stornieren» | Aufgabe «Versenden» für alle mit «Lager» | Aufgabe öffnen |
| 5 | wartet | dasselbe | Etikett kommt aus dem Drucker | Stück scannen (ab jetzt kein Storno) |
| 6 | wartet | «Unterwegs», Sendungsnummer | **in einem Zug:** Abschliessen, Position, Lieferschein, Rechnung offen 0.00, Mail 2 | «Versendet und Rechnung freigeben» |
| 7 | erhält | «Zurückgeben» bis Tag 14 | Auftrag ist abgeschlossen | nichts |

**Auf Rechnung** (Firma am ERP-Datensatz freigeschaltet, mit Höchstbetrag): Nr. 2 löst sofort Nr. 3 aus, ohne Zahlung und Quittung. In Nr. 6 fordert die Rechnung 30 Tage netto; die Bankdatei ordnet zu.
**Mit Offerte:** Anfrage, «Auftrag daraus» (Artikel, Person und Gerät sind schon drin), Offerte, Zusage per Link, allenfalls Anzahlung, dann Nr. 4 bis 6.
### 4.2 Bauen
1. **Eine Funktion «erfüllen»**, genau einmal je Zettel (Sperre am Zettel). Drei rufen sie: Webhook, Rückkehr auf die Seite, Takt alle 5 Minuten. Stripe empfiehlt Webhook **und** Rückkehrseite (Q4); so sieht der Kunde seine Nummer sofort.
2. **Bezahlt heisst immer: Es gibt einen Auftrag.** Fehlt nur das Stück, entsteht er trotzdem, mit roter Aufgabe. Nur ein technischer Fehler rollt alles zurück; dann antwortet der Webhook 500, und Takt und Stripe versuchen es weiter. Das ändert den Satz im Muster «Klappt eines nicht, entsteht nichts».
3. **Neu in der Datenbank** (ab Migration 280): `web_orders` (Zettel, Preis eingefroren, Stripe-Sitzung, Auftrag) und die Tatsache «zurückgenommen» am Stück. Unbezahlte Zettel werden nach 30 Tagen geschwärzt.
4. **Eine Vorlage** «Verkauf ab Lager»: ohne Schritte, «Rechnung am Schluss». Ohne Schritte steht die Aufgabe sofort da (ausgeführt). Mehrere Stücke greift «erfüllen» einzeln (`orders.create` nimmt heute nur eines).
5. **AGB ergänzen, vor Stufe 2, durch eine Juristin oder einen Juristen:** «Mit der Bestellung bieten Sie den Kauf an. Der Vertrag entsteht mit unserer Bestätigung, sofort nach der Zahlung.» Dazu Storno bis zum Versand und 14 Tage Rückgabe; Ziffer 12.1 verlangt heute für Ware immer unsere Zustimmung.
### 4.3 Der einfachste robuste Weg je Thema
| Thema | Weg |
|---|---|
| Anzahlung, Teilzahlung | nur mit Offerte, wie gebaut (Prozent oder Betrag) |
| Teillieferung | online eine Bestellung, eine Sendung. Mit Offerte: Lieferschein je Schub, die Rechnung am Schluss (das ERP hält vorher an, ausgeführt); wer früher verrechnen will, stellt eine Teilrechnung oder macht zwei Aufträge |
| Storno vor dem Scan | Der Kunde klickt, Auftrag storniert, Stück frei. Die Erstattung ist **ein** Klick eines Menschen: Geld verlässt das Haus. Auch Shopify verlangt die Zustimmung des Händlers (Q12). Die Gutschrift bucht danach der Webhook, wie heute |
| Rückgabe, 14 Tage | Der Kunde klickt und schickt auf eigene Kosten zurück (Vorschlag). Bei uns **ein** Knopf «Zurückgenommen»: Scan, «wieder verkaufen» oder «sperren», Gutschrift und Erstattung. Versand geben wir nicht zurück (Vorschlag) |
| Etikett | Start: Onlinedienst der Post «Paketetiketten Inland», Nummer in ein Feld scannen. Ab rund 5 Paketen je Woche (Annahme) die Schnittstelle der Post, laut Post gratis (Q13). Unser Scanner kennt heute nur 9-stellige Nummern, das Feld ist neu |
| Spedition, Ausland | nie «Sofort». Fracht als Position in der Offerte, die Rechnung des Spediteurs als Ausgabe auf denselben Auftrag |
| Betreuung | allen mit ERP-Zugriff «Büro» und «Lager» geben. Die Aufgabe steht bei allen, «Nehmen» macht sie zu einer. Liegt sie über einen Arbeitstag, wird sie rot |
### 4.4 Störfälle
| Störung | Kunde sieht | ERP sieht |
|---|---|---|
| Abbruch, Fenster zu | nichts, keine Mail | nichts; der Zettel läuft ab |
| Karte abgelehnt | «Nicht bezahlt. Versuchen Sie es nochmals.» | nichts |
| Preis geändert | vor dem Zettel «Der Preis ist neu CHF …», neu bestätigen; danach gilt der alte | Auftrag zum Preis des Zettels |
| Ausverkauft vor dem Zahlen | «Gerade ausverkauft», Knopf «Anfragen» | nichts |
| Bezahlt, Stück weg | «Bestellt. Das letzte Stück ging gerade weg, wir melden uns heute.» | Auftrag ohne Stück, rote Aufgabe: anderes greifen, bauen oder erstatten |
| Browser zu, Webhook verspätet oder verloren | «Zahlung wird bestätigt», dann Nummer und Mail 1 | nach höchstens rund 5 Minuten durch den Takt erledigt |
| Unser Server antwortet nicht | «Ihre Zahlung ist angekommen, die Bestätigung folgt per Mail» | ERROR per Mail an den Betrieb, nachgeholt |
| Doppelt geklickt, zwei Fenster | eine Bestellung | ein Zettel, ein Auftrag; das alte Zahlfeld ist geschlossen |
| E-Mail falsch getippt | die Nummer auf dem Bildschirm | Aufgabe «Mail kam nicht an» |
| Storno im gleichen Moment wie der Scan | «Schon unterwegs. Sie können es zurückgeben.» | wer zuerst speichert, gilt (Sperre am Auftrag) |
| Erstattung scheitert | «Wir kümmern uns darum» | rote Aufgabe, Überweisung an die Bank |
| Kunde bestreitet die Zahlung | nichts | rote Aufgabe mit Frist (heute nur eine Meldung) |
| Paket verloren oder beschädigt | «Wir klären es», Ersatz | neuer Auftrag gratis, der alte bleibt |
## 5 Was am Muster zu ändern ist
| Station | Vorher | Nachher |
|---|---|---|
| Bestellen (`web.html#bestellen`) | «solange es nicht verpackt ist» | «solange es nicht unterwegs ist» |
| Bestellt (`#bestellt`) | vier Schritte, «Verpackt» | «Bestellt» und «Unterwegs»; nach dem Scan der Knopf «Zurückgeben» |
| Auftrag (`erp.html#demo`) | zwei Schritte schieben, dann «Rechnung stellen» | ein Feld «Stück scannen», ein Knopf «Versendet und Rechnung freigeben» |
| Auftrag, Hinweis und Storno | «Klappt eines nicht, entsteht nichts»; «Gutschrift ausstellen» | «Ist das Geld da, gibt es immer einen Auftrag»; «CHF 540.50 erstatten», die Gutschrift folgt |
| Wenn etwas schiefgeht (14) | «Gerade ausverkauft» einmal | zwei Fälle: vor und nach dem Zahlen |
| Wer macht was (15) | fünf Abläufe | zwei Wege, dazu die Handgriffe heute und neu |
| Reihe (16), Entscheide | Entscheid 2 und 3 offen | entfallen, sie sind entschieden |
## 6 Unsicher oder Annahme
- Nicht ausgeführt: Bestellzettel, Webhook-Zweig und zwei gleichzeitige Käufer (noch kein Code), TWINT bei Stripe. TWINT gilt laut Stripe nur für Private und bis CHF 5'000 (Q14). Rechtstexte sind Vorschläge.
- Shopify: Der Satz «misslungene Zahlung, keine Bestellung» und Q12 stammen aus Suchauszügen, ebenso Digitec (Seite gesperrt, Alter unklar) und Q13. Ob Shopify im Checkout Bestand hält, ist nicht belegt.
- Vor dem 1.1.2027 stellt das ERP Papiere ohne MWST aus. Stufe 2 startet am besten danach.

**Quellen, abgerufen 25.12.2026:** Q1 help.shopify.com/en/manual/payments/payment-authorization | Q2 help.shopify.com/en/manual/products/inventory/managing-inventory-quantities/inventory-states | Q3 help.shopify.com/en/manual/promoting-marketing/create-marketing/abandoned-checkouts | Q4 docs.stripe.com/checkout/fulfillment | Q5 docs.stripe.com/payments/checkout/managing-limited-inventory | Q6 woocommerce.com/document/managing-orders/order-statuses und …/configuring-woocommerce-settings/products | Q7 experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/order-status und …/selection-reservations | Q8 digitec.ch/wiki/478, galaxus.at/wiki/6031 | Q9 wuerth-ag.ch/de/ch/footer/allgemeine_geschaeftsbedingungen/agb | Q10 AGB Bossard Schweiz, September 2025 (PDF, assets.eu.ctfassets.net), Ziffern 1.5, 2.4, 12.1 | Q11 docs.stripe.com/api/events/types | Q12 help.shopify.com/en/manual/fulfillment/managing-orders/returns/self-serve-returns/management | Q13 post.ch/de/geschaeftsloesungen/digital-commerce/digital-commerce-api | Q14 docs.stripe.com/payments/twint | MWSTG: lexfind.ch/tolv/250732/de
