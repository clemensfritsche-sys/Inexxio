# 7 | Der Gegner: Widersprüche, Streichliste, Löcher, Kern

Stand 23.12.2026, Code `d58f5327`, nur gelesen, nichts ausgeführt. P1 bis P6 = die sechs Papiere. «Annahme» heisst: nicht belegt.
## 1 Kernaussage
1. **Die Papiere sind je für sich gut, zusammen aber zu viel.** Sechs erste Stufen nebeneinander sind keine erste Stufe. So starb schon «Sortiment».
2. **Zuerst Teile mit Preis zeigen und die Anfrage mit einem Klick zum Auftrag machen.** Der Rest der Kette ist gebaut: Offerte, Zusage per Link, Karte, Rechnung.
3. **Beim Direktkauf mit Karte ist P1 (Auftrag vor Geld, 30 Minuten greifen, automatisch stornieren) nicht der einfachste Weg.** Besser: Bestellzettel speichern, zahlen, dann entsteht der Auftrag. Das ist E54 und E60, die der Inhaber schon entschieden hat.
## 2 Widersprüche und Urteile
| Nr. | Widerspruch | Urteil und Grund |
|---|---|---|
| 1 | P2: Backend füllt die Seite. P5: Katalog-Lauf baut feste Seiten | **P5.** Steht das ERP still, bleibt der Katalog da. Am Anfang genügt der normale Deploy, dazu Preis und «ab Lager» live. Der eigene Lauf kommt, wenn das Warten stört. |
| 2 | «Nur für Sie»: P2 eigene Seite per Link, P5 live nach Anmeldung | **Beides, nacheinander.** Zuerst die Offerte auf `/dokument` (gibt es), später dieselbe Karte im Konto. Nie im festen Bau, sonst liest jeder mit. |
| 3 | QR: P3 `id.inexxio.com/<Nr>/<Code>`, P4 `inexxio.com/i/<Nr>-<Code>` | **P3.** E32 gilt, und ein Strich nach der Nummer heisst im Haus Fassung. |
| 4 | Nur die Gerätenummer eintippen: P2 zeigt passende Teile, P3 eine neutrale Seite | **P3.** Nummern laufen fortlaufend, sonst blättert jeder durch alle Geräte. Die Suche sagt: «Bitte den Code vom Schild scannen.» |
| 5 | Konformitätserklärung am QR: P2 nur Besitzer, P4 offen | **P4.** Der Betreiber braucht sie, sie nennt Seriennummer, nicht Preis. Steht ein Käufername darauf, bleibt sie beim Besitzer. |
| 6 | 3D: P2 auf der Produktseite, P3 mit Teilen nur für Besitzer | **P3.** Öffentlich Bild oder grobe Hülle, die Teile nur am Gerät. |
| 7 | Kauf auf Rechnung: P1 freigegebene Firma, P2 «hat schon bezahlt» (und zählt dafür 2 Klicks) | **P1, und nur angemeldet.** Sonst tippt ein Fremder die E-Mail eines guten Kunden und lässt an seine eigene Adresse liefern. «Hat schon bezahlt» ist nur ein Hinweis fürs Büro. |
| 8 | Knopf: P1 und P4 «Zahlungspflichtig bestellen», P2 «Verbindlich bestellen», P5 «+ Liste» | **Drei Orte, drei Wörter.** Produktseite «Bestellen», letzter Knopf «Zahlungspflichtig bestellen», ohne Direktkauf «Anfragen». Der strengste Text gilt überall. |
| 9 | Mischkorb: P1 sagt «je Vorlage ein Auftrag» und zugleich «genau ein Auftrag» | **Ein Korb, eine Vorlage, eine Gesellschaft, nur Lagerware zum festen Preis.** Alles andere geht einzeln als Anfrage. E23 (Abo im Korb) ruht. |
| 10 | Ware fehlt: P1 mit Zahlung bestellbar, P2 nur ab Lager, P4 Vertrag erst nach Prüfung | **P2 und P4.** Bei 0 Artikeln ist keine Lieferzeit gelernt. Fehlt etwas, wird es eine Anfrage. |
| 11 | Private in Liechtenstein: P4 Tabelle «ab Stufe 1», P4 Kapitel 7 «erst klären» | **Kapitel 7.** Private in LI gehen über die Offerte per Link. Dort ist der Widerruf schon gebaut. |
| 12 | Rückgabe: P2 nur bei geprüfter Passung, P4 14 Tage für Private, P1 nach Prüfung | **14 Tage, unbenutzte Lagerware, für alle.** Eine Regel, ein Satz (E4). Haben wir die Passung bestätigt und lagen falsch, zahlen wir den Rückweg. Nie bei Anfertigungen. |
| 13 | Versand: P1 drei Stufen, P2 CHF 18, P5 «laut Offerte», E61 keine Transportarten | **Beim Direktkauf eine Paketpauschale, dazu Abholung.** Palette und Spedition bleiben Offerte. E61 hält. |
| 14 | Preis: P1 ein Feld, P5 Tabelle mit sieben Angaben, P2 rund brutto, P5 rund netto | **Ein Feld netto, eine Funktion `price_of`.** Das Log hält die Geschichte. Das Büro darf brutto eintippen (420.–), das ERP rechnet 388.53. Die Tabelle kommt mit dem ersten Kundenpreis. |
| 15 | Seitenadresse: P2 Name friert ein, P5 Name darf ändern | **P2.** Feste Seiten kennen keine Umleitung nur nach Nummer. |
| 16 | «Passt zu»: P6 Feld am Verkauf, P3 abgeleitet aus Teilelisten | **Zuerst das Feld, später die Ableitung.** Mit den Teilelisten fällt das Feld weg, nie beides zugleich. |
| 17 | Ersetzt: P2 «Passend ist die neue», P3 nie von selbst | **P3.** Die Seite sagt: «Nachfolger 100 … Wir prüfen, ob er bei Ihnen passt.» |
| 18 | Nachfolger erbt «Verkauf» sofort (E10) oder als Entwurf (P6) | **P6.** Ein neuer Artikel entsteht gerade, wenn etwas nicht mehr passt. |
| 19 | Sicherheitsteile: P3 bestellbar mit Satz, P4 tragende nur als Anfrage | **P4.** Kein Haken, kein Seil, keine Bremse im Direktkauf, bis Erklärung und Anleitung da sind. |
| 20 | Freigabe: P6 jedes Personal, P5 Preis nur Büro und Admin | **Beides.** Text und Bild jedes Personal, Preis und Kaufweg nur `money.issue`. Ohne Preisfreigabe keine Seite. |
| 21 | Gewicht und Masse: P6 Pflicht an der Fassung, E30 ruht | **Freiwillig.** Für eine Pauschale braucht es sie nicht, und jede Korrektur gäbe eine neue Fassung. |
| 22 | Beginn: P3 «QR jetzt», P5 acht Seiten, P1 Position, P6 zehn Teile, P2 Direktkauf | **Siehe Kapitel 4.** «QR jetzt» geht nicht: Ein Stück braucht einen Artikel, und davon gibt es 0. |
| 23 | KI-Bild: Wunsch Gemini, P4 Licht und Grund erlaubt, P6 Freistellen | **P6.** Das Teil bleibt echt. Gemini nur für Bühne und Kampagne. |
## 3 Streichliste
**Weglassen, das Ziel leidet nicht:** Katalog nach P2 Entscheid 6a | Preisregeln mit Rangfolge, Staffel und Prozent auf Vorrat | eigener Cloud-Dienst zum Freistellen (der Laptop reicht für 50 Teile) | Reservation mit Frist und automatischem Storno | automatische Untergrenze nach Kosten (zuerst nur «Stimmt der Preis? Er ist halb so hoch wie vorher») | Kontrollaufruf je Übersetzung für einfache Teile.

**Später, mit Auslöser** (nichts aus dem Wunsch fällt weg):
| Was | Erst wenn |
|---|---|
| Direktkauf mit Karte und TWINT | 8 Teile sauber, 5 echte Anfragen durchgelaufen, AGB geprüft |
| Geräteseite und Schild | erste Stücke mit Anleitung stehen im ERP |
| Teileliste, Bild mit Punkten, danach 3D | ein Vorzeigekran ist vollständig gepflegt |
| Google Shopping | Direktkauf läuft, Versandpauschale steht |
| Richtpreis für Krane mit vier Fragen | drei Anlagen sind nachgerechnet |
| Kundenpreise, «Nur für Sie» im Konto | der erste Kunde mit eigenem Preis |
| EUR, DE und AT, Amazon, agropool | die erste echte Anfrage von dort |
| Miete und Abo auf der Website | der zweite gleiche Fall im ERP |
| Automatischer Katalog-Lauf | mehr als zwei neue Produkte im Monat |
| Foto-Erkennung mit KI | 50 Fotos sind beantwortet, erst dann gibt es etwas zum Messen |

Der alte Auslöser für Direktkauf («20 Anfragen mit Liste im Monat») ist falsch. Bei 2 Anfragen in 33 Tagen kommt er nie. Er wäre ein stilles Nein.
## 4 Die kleinste erste Stufe
**«Acht Teile mit Preis, und die Anfrage wird mit einem Klick zum Auftrag.»** Ziel zwei Wochen. Ob das reicht, ist eine Annahme.

| Baustein | Umfang |
|---|---|
| Karte «Verkauf» am Artikel | Titel, Satz, Bild, Preis, passt zu, auf der Website ja oder nein. Vier Sprachen wie heute Pflicht |
| Artikel an der Position | die wichtigste Lücke aus P1; nützt auch ohne Website |
| Seite je Teil und Karten im Bereich Verschleissteile | aus dem ERP beim Deploy, Preis und «ab Lager» live. `catalog.mjs` fällt weg |
| Knopf «Anfragen», Menge, Foto freiwillig | durch das bestehende Formular, samt Spamprüfung |
| Knopf «Auftrag aus Anfrage» im ERP | Entwurf mit Artikel, Menge und Preis; ein Mensch prüft «passt das?» |

**Danach alles wie gebaut:** Bekannte Firma: Auftrag, Lieferung, Rechnung. Neuer Kunde: Offerte per Link, Zusage, Anzahlung 100 %, Karte auf der Seite. Die Vorlage erlaubt 1 bis 100 % (`domain/template.py:186`); der ganze Weg mit 100 % muss einmal durchgespielt werden.
**Warum so:** kein neuer Geldweg, keine neue AGB-Ziffer, kein Widerruf im Shop, kein greifender Bot. **Der Preis dafür, ehrlich:** Es ist noch kein Tesla. Der Kunde wartet auf eine Antwort, Ziel ein Arbeitstag.
**Nicht enthalten:** Suche, Menüpunkt, Korb, QR, 3D, Bilddienst, Preistabelle, Feed, Konto.
**Vorher, ohne Code:** 8 Teile bestimmen (nichts Tragendes), zählen, fotografieren, Preis setzen | das KI-Bild der Auslaufrinne ersetzen | Google-Unternehmensprofil | AGB-Nachtrag zum Anwalt, TWINT bei Stripe beantragen | `id.inexxio.com` reservieren.
**Stufe 2:** Direktkauf für diese Teile, Kapitel 5. **Stufe 3:** Schild und Geräteseite an einem Vorzeigekran. **Stufe 4:** Teileliste, Bild, 3D. Das Herzensthema steht hinten, weil es Artikel braucht. Im klickbaren Bild soll es trotzdem ganz vorne stehen.
## 5 Der Kern, hart geprüft
**Weg A (P1):** Auftrag, Stück greifen, 30 Minuten Zahlfeld, sonst schliessen, loslassen, stornieren.
**Weg B (Gegner):** Der Server prüft alles, legt den Auftrag **zur Probe** an und verwirft ihn wieder. Er speichert einen **Bestellzettel** (Schlüssel, Artikel, Menge, Preis, Adresse, AGB-Fassung) und öffnet das Zahlfeld. Meldet Stripe «bezahlt», entstehen in **einem** Zug Person, Auftrag, gegriffenes Stück, Zahlung, Quittung und Mail. Kauf auf Rechnung nutzt dieselbe Funktion, nur sofort beim Klick.

| Nr. | Ablauf | Weg A | Weg B |
|---|---|---|---|
| 1 | Alles gut | geht | geht, die Nummer kommt Sekunden nach der Zahlung |
| 2 | Kunde schliesst das Fenster, ohne zu zahlen | toter, stornierter Auftrag, Stück bis zu 35 Minuten weg (Takt alle 5 Minuten) | Zettel verfällt, sonst nichts |
| 3 | Kunde zahlt am Handy und schliesst das Fenster | Webhook bucht | Webhook legt an und bucht |
| 4 | TWINT bestätigt nach Ablauf | **gefährlich:** Ist der Auftrag storniert, weist `payments.record` die Zahlung ab (`assert_not_cancelled`). Der Webhook antwortet trotzdem 200, Stripe fragt nicht nochmals. Geld da, nichts gebucht, nur eine Meldung | kein Problem: Der Zettel gilt noch, der Auftrag entsteht einfach später |
| 5 | Webhook kommt nie | der Takt müsste vor dem Storno fragen; vergisst man es, wird Bezahltes storniert | der Takt fragt Stripe zu jedem offenen Zettel und holt nach |
| 6 | Backend mit 0 Instanzen oder gerade im Deploy | erster Aufruf langsam; Stripe versucht es bis zu drei Tage [1] | gleich |
| 7 | Zwei Käufer, letztes Stück | **besser:** der zweite sieht es vor dem Zahlen | beide können zahlen. Beim zweiten entsteht der Auftrag ohne Stück, Aufgabe «sofort anrufen», neuer Termin oder Geld zurück (E52) |
| 8 | Preis wechselt während des Zahlens | Preis am Auftrag fest | Preis am Zettel fest, höchstens 30 Minuten |
| 9 | Doppelklick, zwei Fenster | Bestellschlüssel | gleich, dazu eine Sperre je Zettel |
| 10 | Bot greift alles | **Lager leer für alle**, dazu tote Aufträge und Personen. Die Bremse zählt nur im Arbeitsspeicher je Instanz (`visitor.py`) | nur Zettel, kein Stück weg |
| 11 | Takt steht still | Stücke bleiben hängen, Teile sind unverkäuflich, niemand merkt es | bezahlte Fälle laufen über den Webhook weiter |
| 12 | Anlegen scheitert nach der Zahlung | **besser:** der Auftrag steht schon | Zettel «bezahlt, kein Auftrag»: rote Aufgabe, Takt versucht es wieder, sonst Geld zurück. Die Probe vorher macht es selten |
| 13 | Rückbuchung durch die Bank | Meldung per Mail gibt es, Aufgabe fehlt | gleich |

**Empfehlung: Weg B.** A ist in den Fällen 7 und 12 besser, B in 2, 4, 5, 10 und 11. Bei heutigem Verkehr kommt Fall 7 fast nie vor, Bots kommen sicher. B braucht zudem kein neues Schloss «wartet auf die Zahlung» am Auftrag und keinen automatischen Storno. Er bleibt bei E52, E54 und E60.
**Der Preis von B:** eine kleine neue Tabelle und eine rote Linie der Fassung 2 («kein Geld vor dem Beleg»). Der Zettel erfüllt ihren Sinn: Nie Geld, von dem wir nicht wissen, wofür.
**Vier Bedingungen:** 1. Direktkauf nur bei mindestens zwei freien Stücken; das letzte und jedes Einzelstück ist Anfrage. 2. Der Webhook antwortet erst 200, wenn die bezahlte Bestellung **gespeichert** ist (heute immer 200, `routers/payments.py`). 3. Zettel ohne Zahlung werden nach 30 Tagen geschwärzt. 4. Fälle 1 bis 13 stehen als Tests, bevor gebaut wird.
**Wechsel zu A,** wenn Fall 7 öfter als einmal im Monat eintritt.
**Unabhängig davon:** Der Befund aus P1, dass «Abschliessen» das Tor T2 nicht fragt, stimmt im gelesenen Code (`services/finish.py`). Er gehört in `docs/backlog.md`.
## 6 Weitere Gegenvorschläge
| Papier | Empfehlung dort | Gegenvorschlag |
|---|---|---|
| P1 | fünf Verkaufsfelder, vier bis sechs Vorlagen | mit **einer** Vorlage «Verkauf ab Lager» beginnen, der Zeiger kommt mit der zweiten |
| P2 | Menüpunkt ab 10 Produkten | ab 8, dieselbe Zahl wie Stufe 1; eine Schwelle genügt |
| P2 | «Bei Ihnen am Freitag» | «Versandbereit in 2 Arbeitstagen»; den Transport kennen wir nicht |
| P3 | zehn Jahre Ersatzteile zusagen | erst zusagen, wenn Lieferanten es tragen; vorher «wir helfen auch bei alten Anlagen» |
| P4 | «Für die Firma oder privat?» fragen | keine Frage: Steht ein Firmenname da, ist es die Firma |
| P5 | der tiefste Preis gilt immer | gut, aber Kundenpreis nur mit Enddatum, sonst gewinnt ein vergessener Rabatt für immer |
| P5 | Erfolg = 15 Anfragen in drei Monaten | 6 wären heutiges Tempo; 10 echte und davon 4 bezahlt zählt mehr |
| P6 | alles in vier Sprachen, eigene Prüfung | bleibt (E3), aber Freigabe mit einem Klick; 452 von 454 Besuchen waren deutsch |
## 7 Löcher: was in allen sechs fehlt oder nur gestreift ist
1. **Wer ist verantwortlich?** Es braucht einen Namen je Aufgabe: antworten, packen, Preise, Bilder. Dazu eine Stellvertretung. Ohne Namen bleibt alles liegen.
2. **Ein Not-Aus und Betriebsferien.** Ein Schalter «Bestellen aus» mit Satz und Datum. Heute müsste man deployen.
3. **Welche Gesellschaft verkauft?** Das ERP kennt mehrere eigene. AGB, Rechnung und Eigentum am Stück müssen dieselbe nennen. Regel: eine Gesellschaft verkauft, nur ihre Stücke sind «ab Lager».
4. **Inventur vor dem Start.** Heute ist der Bestand im ERP null. Jedes der acht Teile zählen, Etikett, Einstand. Wie dieser Anfangsbestand gebucht wird, muss der Treuhänder sagen, **bevor** jemand Eingänge erfasst.
5. **Bestand stimmt nur, wenn jeder scannt.** Nimmt jemand ein Teil ohne Auftrag, lügt «ab Lager». Die acht Teile monatlich zählen; bei Abweichung Seite auf Anfrage.
6. **Missbrauch mit gestohlenen Karten.** Bots testen Karten an offenen Kassen. Stripe Checkout hat Schutz [2], trotzdem: Obergrenze je Bestellung (Vorschlag CHF 2'000), Aufgabe bei vielen Fehlversuchen, bei Verdacht nicht versenden.
7. **Bestellung mit fremder E-Mail.** Sie landet an der Person des Opfers. Nie alte Daten zeigen, abweichende Lieferadresse fürs Büro markieren.
8. **TWINT braucht Vorlauf und nimmt keine Firmenkunden** [3]. Im Testkonto ist es aus. Start mit Karte planen.
9. **Occasionen.** Preis, Zustand und Foto gehören zum **Stück**, nicht zum Artikel. Nur eines da, also immer Anfrage. MWST und kürzere Gewährleistung vorher klären.
10. **Handelsware.** Bilder des Lieferanten nur mit Erlaubnis. Einkaufspreis steigt, Verkaufspreis nicht: Aufgabe. Wer trägt die Garantie des Herstellers?
11. **Rabatt am Telefon.** Wer darf wie viel? Vorschlag: Büro bis 10 % mit Grund an der Position, darüber der Admin.
12. **Händler.** Prozent allein genügt nicht. Wer gibt dem Endkunden Garantie, wer erscheint als Besitzer am QR?
13. **Tippfehler im Preis** (48.– statt 480.–). In Stufe 1 fängt ihn der Mensch. Für den Direktkauf: Warnung, zweite Bestätigung, Satz in den AGB.
14. **Paket weg oder beschädigt.** Ab wann trägt der Kunde das Risiko, wer meldet, sind wir versichert? Dazu die Abholung: wer gibt heraus, gegen welche Nummer?
15. **Buchhaltung.** Stripe zahlt gesammelt und abzüglich Gebühr aus; das ERP kennt die «Kartenauszahlung». Den Weg einmal bis zum Bankabgleich durchspielen, auch über das Jahresende mit bezahlter, nicht gelieferter Ware.
16. **Kunden ohne E-Mail.** Mancher Landwirt will telefonieren und eine Rechnung auf Papier. Das Büro muss diesen Weg gleich schnell gehen können.
17. **Prod und Test.** Artikel aus Staging sind Testdaten. Gepflegt wird nur in der Produktion, sonst doppelt.
18. **Abbruchregel.** Nach drei Monaten entscheiden. Unter 5 echten Anfragen: nicht mehr bauen, sondern Kunden anrufen.
19. **Der Prozess selbst.** 64 Entscheide haben nichts gebaut. Darum jetzt höchstens fünf Fragen, der Rest gilt als Vorschlag, bis der Inhaber widerspricht.
## 8 Die fünf Fragen an den Inhaber
1. Stufe 1 so, mit «Anfragen», und Direktkauf gleich danach? (Empfehlung: ja)
2. Welche acht Teile, und wer pflegt, antwortet und packt?
3. Kartenkauf: erst zahlen, dann Auftrag, wie E54 und E60? (Empfehlung: ja)
4. Unbenutzte Lagerware 14 Tage zurück, für alle? (Empfehlung: ja)
5. Schild mit `id.inexxio.com/<Nummer>/<Code>`? (Empfehlung: ja, vor dem ersten Metallschild)
## 9 Wo ich unsicher bin
- Ob Stripe eine am Handy offene TWINT-Zahlung beim Schliessen sicher abbricht, sagt die gelesene Seite nicht [4]. Weg B braucht die Antwort nicht.
- Dass Bots kommen und Fall 7 selten ist, ist eine Annahme aus den kleinen Zahlen.
- Recht (Vertragsschluss, Rückgabe, Preisirrtum, Risiko beim Versand) habe ich nicht geprüft.

Quellen, abgerufen am 23.12.2026: [1] https://docs.stripe.com/webhooks | [2] https://docs.stripe.com/disputes/prevention/card-testing | [3] https://docs.stripe.com/payments/twint | [4] https://docs.stripe.com/api/checkout/sessions/expire
