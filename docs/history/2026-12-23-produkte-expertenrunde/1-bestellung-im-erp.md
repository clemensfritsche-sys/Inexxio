# 1 | Bestellung im ERP: was geschieht, und wer legt den Ablauf fest

Stand 23.12.2026, Code `d58f5327`, nur gelesen, nichts ausgeführt. Pfade ohne Vorsatz liegen unter `backend/app/`.
## 1 Kernaussage
1. **Den Ablauf legt ein Mensch fest, einmal und im Voraus: in der Vorlage.** Am Artikel steht nur ein Zeiger, «so verkaufen wir ihn»; die Bestellung wählt nichts, sie legt den Auftrag nach dieser Vorlage an.
2. **Der Zeiger ist richtig, reicht aber nicht allein.** Es fehlen fünf Dinge: Preis am Artikel, Artikel an der Position, zweiter Zeiger «so bauen wir ihn», Zahlweg der Bestellung und eine Regel für gemischte Körbe.
3. **Der Direktkauf braucht kein neues Papier von selbst.** Der Kunde zahlt voraus, die Quittung entsteht dabei schon heute automatisch; die Rechnung stellt nach der Lieferung weiter ein Mensch.
## 2 Konzept
### 2.1 Was neu am Artikel steht (Karte «Verkauf»)

| Feld | Beispiel | Wozu |
|---|---|---|
| Verkaufsvorlage | «Verkauf ab Lager» | Ablauf des Verkaufsauftrags |
| Bauvorlage (leer = wir kaufen ihn ein) | «Rollenträger bauen» | Vorschlag, wenn Ware fehlt |
| Preis netto CHF | 480.00 | Vorgabe der Position (E40), brutto wird gerechnet |
| Kaufweg | direkt, Offerte oder nur zeigen | steuert den Knopf auf der Website |
| Versandart und Versandpreis | Paket, CHF 20.00 | eine Position, keine Rechnung mit Zonen |

**Vier bis sechs Verkaufsvorlagen genügen** (ab Lager, Anlage nach Mass, Service beim Kunden, Miete, Wartung). Wer für jeden Artikel eine eigene baut, hat Pflege statt Ordnung. Der Code kennt keine Produktart (E24 bleibt).
### 2.2 Fall, was entsteht, wer klickt
| Fall | Was entsteht | Welcher Mensch klickt was |
|---|---|---|
| **An Lager** | 1 Auftrag, Start «vorhandene Stücke», Stück sofort gegriffen | Lager: «Packen» mit Scan, «Abschliessen», Lieferschein. Büro: Rechnung stellen |
| **Wird gebaut, Serienteil** | Verkaufsauftrag ohne Stück, dazu 1 Bauauftrag («gehört zu») | Büro: Vorschlag Bauauftrag übernehmen, Termin bestätigen. Bau: Schritte. Lager: Stück greifen, liefern |
| **Konfiguration, Projekt** | **1** Auftrag «neue Stücke», Offerte, Anzahlung, Schlussrechnung | Büro: Offerte freigeben. Kunde: annehmen. Büro: Anzahlung und Schlussrechnung stellen. Bau: Schritte |
| **Reine Dienstleistung** | 1 Auftrag ohne Stück | Büro: Termin setzen. Service: Schritte. Büro: Rechnung |
| **Miete** | Kette, je Zeitraum ein Auftrag | Büro: Gerät und Beginn, danach jede Rechnung. Lager: Ausgabe und Rücknahme |
| **Abo, Wartung** | Kette, je Termin ein Auftrag | Büro: Kette einmal starten, je Termin die Rechnung. Service: Schritte |
| **Ersatzteil mit Montage** | 1 Auftrag, Position Ware und Position Arbeit, «Montieren» als Schritt | Büro: Termin. Lager: Teil greifen. Service: Schritt. Büro: Rechnung |
| **Mehrere Artikel im Korb** | Gleiche Verkaufsvorlage: 1 Auftrag, mehrere Positionen. Andere Vorlage: eigener Auftrag | wie oben, je Auftrag |

**Regel für den Korb:** Sofort bezahlt wird nur, was Ware zum festen Preis ist, also genau **ein** Auftrag. Miete, Abo und Montage gehen als eigener Auftrag auf Rechnung oder Offerte (E29 bleibt; E57 «ein Klick, zwei Belastungen» kommt später). Grund: Eine Zahlung gehört zu genau einem Beleg.
Der Kunde sieht trotzdem eine Seite «Ihre Bestellung» mit allen Nummern.
### 2.3 Bauen und verkaufen: ein Auftrag oder zwei?
- **Einer**, wenn das Stück **nur für diesen Kunden** entsteht (Heukran). Start «neue Stücke», Schluss «zum Kunden».
- **Zwei**, wenn das Stück **auch ein anderer nehmen könnte** (Serienteil). Der Bau endet «ins Lager», der Verkauf startet mit «vorhandenen Stücken». Das bestätigt E20 und E43.
- Der Bauauftrag hängt mit «gehört zu» am Verkauf, Stunden und Kosten rechnen hinauf. **Die Verbindung ist aber keine Reservierung:** Am Schluss des Baus fragt das ERP «Für Auftrag N greifen?», ein Klick. E34 (keine Vormerkung) bleibt.
- Der Bauauftrag ist ein **Vorschlag, nie automatisch**. Der Mensch sieht zuerst: gebraucht 3, frei 1, fehlt 2.
### 2.4 Geld
| Weg | Wer | Ablauf |
|---|---|---|
| **Karte, TWINT sofort** | alle bei Ware zum festen Preis | Auftrag, Zahlung, Quittung. Rechnung nach Lieferung «Bereits erhalten, offen 0.00» |
| **Rechnung** | Firmen, die das Büro dafür freigab | Auftrag, Lieferung, Rechnung mit Frist |
| **Anzahlung, Teilzahlung** | nur mit Offerte | heute gebaut, unverändert |
| **Vorauszahlung per Bank** | auf Wunsch über das Büro | Offerte mit Anzahlung 100 %; die Vorlage lässt es zu, nicht getestet |

**Der Konflikt, ehrlich.** «Kein Papier entsteht von selbst» (R70, E58) und «sofort bezahlen» schliessen sich heute aus: Online bezahlen kann man nur eine **gestellte Rechnung**, und die Schlussrechnung verlangt abgeschlossene Stücke. Vier Auswege:

| | Weg | Gut | Schlecht |
|---|---|---|---|
| A | Mensch gibt eine Rechnung frei, Kunde zahlt per Link | keine Regel verletzt | nicht sofort, am Wochenende tot |
| B | System stellt die Rechnung selbst | klassischer Shop | bricht R70, Rechnung vor Lieferung, Fehler nur per Gutschrift heilbar |
| **C** | **Kunde zahlt auf den Auftrag voraus, Quittung entsteht (wie heute), Rechnung stellt der Mensch** | sofort, keine neue Ausnahme, Mensch prüft vor dem Versand | Kunde erhält Quittung und Rechnung |
| D | Karte nur reservieren, Mensch gibt frei, dann abbuchen | kein Geld vor der Prüfung | TWINT kann es nicht, Kartenreservation gilt 7 Tage [1][2] |

**Empfehlung C.** Die Regel gilt schon heute nicht ganz wörtlich: Bei jeder Vorauszahlung schreibt das ERP die Quittung selbst. Sauber formuliert: **«Was wir fordern, gibt ein Mensch frei. Was wir erhalten haben, bestätigt das System.»**

**Reihenfolge: Auftrag zuerst, dann Geld.** Das ändert E54 und E60 («erst zahlen, dann Aufträge»). Grund: So gibt es nie Geld ohne Auftrag, und das letzte Stück ist während des Zahlens gehalten.

Ablauf in einer Sekunde nach «Zahlungspflichtig bestellen»: Server rechnet den Preis neu | Person finden oder anlegen | Auftrag anlegen | Stück greifen | Zahlfeld für 30 Minuten öffnen. Bezahlt: «Wartet auf die Zahlung» fällt weg, das Lager sieht die Aufgabe. Nicht bezahlt: Zahlfeld schliessen, **erst dann** Stück loslassen und Auftrag stornieren.

| Was schiefgeht | Lösung |
|---|---|
| Doppelklick, Netz weg | Bestellschlüssel aus dem Browser, eindeutig in der Datenbank: der zweite Aufruf zeigt dieselbe Bestellung |
| Preis inzwischen geändert | Server rechnet. Abweichung: neuer Preis steht da, nochmals bestätigen, noch kein Auftrag |
| Zwei Käufer, letztes Stück | Greifen ist gesperrt und eindeutig. Der zweite sieht die Lieferzeit, bevor er zahlt |
| Zahlung ohne Auftrag | durch die Reihenfolge ausgeschlossen. Passt trotzdem etwas nicht: Aufgabe im ERP, nicht nur Meldung |
| Storno vor Versand | «Auftrag stornieren», «Mit Karte erstatten», Stück loslassen: heute drei Handlungen, künftig ein Dialog |
| Widerruf (Private, EU und EWR) | Knopf auf «Ihre Bestellung», danach offene Nachricht ans Büro wie heute. Muss auch ohne Offerte greifen |
| Retoure | Stück kommt zurück und wird geprüft, dann Gutschrift und Erstattung. Nie Geld vor der Prüfung, ausser das Gesetz verlangt es |
| Rückbuchung durch die Bank des Kunden | heute nur eine Meldung, künftig eine Aufgabe am Auftrag |
### 2.5 Logistik
- **Versand ist eine Position** («Versand Paket», «Lieferung mit Spedition»), nie im Stückpreis versteckt. Der Kunde sieht ihn **vor** dem letzten Knopf.
- **Drei Stufen am Artikel genügen:** Paket (fester Preis) | Palette (fester Preis Schweiz) | Transport nach Offerte. Dazu immer «Abholung», gratis. Im Korb gilt die grösste Stufe, einmal verrechnet. Feste Masse und Gewichtsgrenzen (E30, E35) bleiben zurückgestellt (E61).
- **Spedition:** Schritt «Spedition bestellen» (manchmal). Ihre Rechnung wird als Ausgabe am **gleichen** Auftrag gebucht. So zeigt der Auftrag, ob der Versandpreis reicht.
- **Sendungsnummer:** als Textantwort am Schritt «Versenden». Keine Carrier-Anbindung.
- **Montage:** Position Arbeit und Schritt «Montieren», kein eigener Auftrag.
- **Teillieferung:** Mehrere Lieferscheine an einem Auftrag gehen heute. Die Schlussrechnung wartet, bis alles geliefert ist; dazwischen hilft die Teilrechnung.
### 2.6 Liefertermin, ehrlich
| Lage | Anzeige | Rechnung |
|---|---|---|
| Stück frei | «An Lager, versandbereit bis Do 7. Januar» | fester Satz: 2 Arbeitstage |
| Wir bauen, mindestens 3 Läufe | «Lieferbar ca. Kalenderwoche 6» | gelernte Dauer plus 5 Arbeitstage Reserve |
| Wir kaufen ein, Zeiten bekannt | ebenso | gelernte Zeit des Lieferanten plus Verkauf |
| Weniger als 3 Läufe | «Termin bestätigen wir nach der Bestellung» | nichts wird geraten |

Beispiel, Annahme: letzte acht Läufe 12, 14, 15, 15, 16, 18, 19, 27 Arbeitstage. Das ERP nimmt den zweitlängsten, 19, plus 5 = **24 Arbeitstage**.
**Die Grenze:** Das ERP kennt die Auslastung nicht. Darum eine Woche statt eines Tages, und ein Mensch bestätigt mit «Fertig bis». Erst das ist der Termin.
### 2.7 Neue Fassung während offener Bestellung
| Änderung | Offene Bestellung | Was der Kunde merkt |
|---|---|---|
| Vorlage neu (z. B. zusätzliche Prüfung) | behält ihre Fassung, die neue ist ein Vorschlag bis zum ersten «erledigt» | nichts |
| Artikel neu, «passt überall: Ja» | nimmt ein gutes Stück der alten oder neuen Fassung | nichts, die Fassung steht am Stück |
| Alte Fassung gesperrt | gesperrte Stücke gehen nie hinaus, es braucht Ersatz | höchstens ein neuer Termin |
| «Passt überall: Nein» = neuer Artikel | bleibt beim alten; das Büro fragt, Wechsel nur mit Zusage (E8, E53) | Frage per Mail, sonst Geld zurück |
| Preis neu | bleibt beim bestellten Preis, er steht an der Position | nichts |
### 2.8 Von Hand gerechnet
**Lagerteil CHF 480 netto**, Paket CHF 20.00 (Annahme), 8.1 %:

| | Netto | MWST | Brutto |
|---|---|---|---|
| Teil | 480.00 | 38.88 | 518.88 |
| Versand | 20.00 | 1.62 | 21.62 |
| **Bestellung** | **500.00** | **40.50** | **540.50** |

Karte 540.50, Quittung 540.50 mit MWST 40.50. Nach der Lieferung: Rechnung 540.50, bereits erhalten 540.50, **offen 0.00**. Die MWST zählt einmal. Ohne Versand (Abholung) sind es 518.88. Klicks: Kunde drei (in den Korb, zur Kasse, bestellen und zahlen), Lager drei, Büro einer.

**Heukran**, Preis CHF 60'000 netto ist eine Annahme, Anzahlung 40 %:

| | Netto | MWST | Brutto |
|---|---|---|---|
| Offerte | 60'000.00 | 4'860.00 | 64'860.00 |
| Anzahlung 40 % | 24'000.00 | 1'944.00 | 25'944.00 |
| **Schlussrechnung, Rest** | **36'000.00** | **2'916.00** | **38'916.00** |

Probe: 25'944 + 38'916 = 64'860. Der Bau beginnt erst, wenn die 25'944 da sind. Dazu Spedition als Ausgabe CHF 1'400 (Annahme) am gleichen Auftrag: Der Kunde sieht sie nie, die Kosten schon.
**Storno mittendrin** nach AGB 12.2, Arbeit und Material für 18'000 netto: Vergütung 18'000.00 + 1'458.00 MWST = 19'458.00; Entschädigung 10 % von 42'000 = 4'200.00 ohne MWST; zusammen 23'658.00; zurück an den Kunden 25'944.00 − 23'658.00 = **2'286.00**.
## 3 Anknüpfung im Code
**Gibt es:** Auftrag anlegen mit Positionen in einem Zug `services/orders.py:182` | System als Handelnder `orders.py:220` | «gehört zu» `orders.py:131` | Start none, new, existing, from `domain/template.py:40`, Verrechnung `:45` | Greifen, nie in zwei laufenden `services/pieces.py:791` | Vorauszahlung mit Quittung von selbst `services/payments.py:477`, `:1091` | Abzug in der Rechnung `services/invoices.py:332` | Zahlfeld und Webhook, genau einmal gebucht `services/stripe_pay.py:221`, `:390` | Karte erstatten `:323` | Lieferschein je Schub `services/finish_papers.py:122` | Ausgabe am Auftrag `services/expenses.py` | gelernte Dauer je Vorlage und Artikel `services/leadtime.py:95`, Reserve `domain/loop.py:32` | Aufgaben, damit kein Auftrag verstummt `services/order_next.py:89` | Person zur E-Mail, bestehende nie überschrieben `services/people.py:433`.

**Fehlt:**
1. Verkaufsangaben am Artikel (`models/process.py:55`), Vorbild `deadline_template_id`.
2. **Artikel an der Position** (`models/money.py:80`): Heute ist sie nur Text. Ohne ihn weiss das ERP nicht, was bestellt ist, und kann keinen Bedarf rechnen. **Wichtigste Lücke, hilft auch ohne Shop.**
3. «Neue Stücke» kennt nur **einen** Artikel (`orders.py:267`). Darum braucht ein gemischter Korb je Artikel einen Bauauftrag.
4. Bedarf aus offenen Bestellungen: `services/supply.py` liest nur Wiederholungen.
5. Bezahlen auf den Auftrag: `stripe_pay.py:169` und `:428` kennen nur eine gestellte Rechnung.
6. Zahlweg am Auftrag und Tor T2 dazu: `invoices.py:173` und `domain/money.py:865` kennen nur Zusage und Anzahlungsrechnung.
7. Öffentliche Bestellroute mit Bestellschlüssel, Herkunft «Website», Seite «Ihre Bestellung» (Ausbau von `/dokument`, E39).
8. Widerruf ohne Offerte: `services/withdrawal.py:71` verlangt eine Offerte.

**Befund, unabhängig vom Shop:** «Abschliessen» prüft Tor T2 nicht (`services/finish.py:231` bis `:272`); nur die Aufgabe wird ausgeblendet (`:470`). Bei einem Auftrag ohne Schritte könnte Ware hinausgehen, obwohl die Anzahlung fehlt. Gelesen, nicht getestet. Vor dem Direktkauf schliessen.
**Zu prüfen:** Der Storno-Entwurf trägt **eine** Gebühr mit **einem** Rechtsgrund (`services/credits.py:478`). AGB 12.2 verlangt zwei, wie oben gerechnet.
## 4 Woran der Inhaber nicht gedacht hat
- **Wer packt am Samstag?** Sofort zahlen heisst nicht sofort liefern. Die Zusage muss Arbeitstage meinen.
- **Fremde können das Lager blockieren.** Eine öffentliche Bestellung greift Stücke. Nötig: Grenze je Absender, höchstens 30 Minuten, nie über Anfrage-Formulare.
- **TWINT ist laut Stripe nur für Private, höchstens CHF 5'000** [2]. Firmen zahlen mit Karte oder Rechnung.
- **Pflichten im Online-Handel** [3]: Identität und Adresse, Bestellschritte zeigen, Eingaben vor dem Absenden korrigieren, Bestellung sofort elektronisch bestätigen. Diese Mail darf nicht auf einen Menschen warten.
- **Die AGB passen nicht zum Direktkauf:** Ziffer 2 kennt nur die Offerte. Es braucht eine neue Fassung mit Vertragsschluss, Versand und Rückgabe.
- **0 Artikel im ERP.** Der teuerste Teil ist nicht die Kasse, sondern 20 gute Artikel mit Preis und Bestand. Falscher Bestand ist schlimmer als kein Shop.
- **Rechnung ist ein Kredit.** Unbekannte Firmen zahlen zuerst mit Karte.
## 5 Entscheide
| Nr. | Frage | Varianten | Empfehlung |
|---|---|---|---|
| 1 | Papier beim Direktkauf | A Mensch zuerst, B System stellt Rechnung, C Vorauszahlung mit Quittung, D nur reservieren | **C** |
| 2 | Reihenfolge (ändert E54, E60) | Geld zuerst, oder Auftrag zuerst mit 30 Minuten Frist | **Auftrag zuerst** |
| 3 | Unbezahlt nach 30 Minuten | System storniert, oder Aufgabe fürs Büro | **System storniert**, es gibt noch kein Papier |
| 4 | Kauf auf Rechnung | alle, freigegebene Firmen, niemand | **freigegebene Firmen**, Haken an der Firma |
| 5 | Ware fehlt | nicht bestellbar, bestellbar mit Zahlung, bestellbar mit Offerte | **mit Zahlung, wenn die Lieferzeit gelernt ist**, sonst Offerte |
| 6 | Bauauftrag aus Bestellung | automatisch, Vorschlag, von Hand | **Vorschlag** |
| 7 | Versandpreis | im Preis, fest je Stufe, nach Gewicht | **fest je Stufe** |
| 8 | Wann bauen | sofort alles, oder in Stufen | **Stufen:** erst Artikel an der Position und «Verkauf» am Artikel, dann Bestellen auf Rechnung und Offerte, zuletzt Karte |

Zu 8: In 33 Tagen kamen 2 Anfragen und 13 Besuche auf Verschleissteile. Die erste Stufe spart sofort Tipparbeit, auch ohne einen einzigen Online-Kauf.
## 6 Was bewusst nicht
Kein eigener Objekttyp «Bestellung» (E14) | keine zweite Kasse neben dem ERP (E38) | keine Vormerkung ohne Stück (E34) | keine Produktarten im Code | keine Versandzonen und Carrier-Anbindung | keine automatische Rechnung | kein automatischer Bauauftrag | keine gemerkte Karte für Abos in der ersten Stufe (E57 gilt, kommt danach) | kein genauer Tag, wo das ERP nur schätzt.
## 7 Risiken und Unsicheres
- **Rennen am Ende der Frist:** TWINT kann bestätigen, während wir loslassen. Darum zuerst das Zahlfeld bei Stripe schliessen. Eine Sitzung lebt 30 Minuten bis 24 Stunden [4]. Braucht einen Test mit echtem Webhook.
- **Zahlung hängt am Schloss T2.** Ein Fehler dort liefert unbezahlt oder blockiert Bezahltes. Vorher als Fälle notieren, dann bauen.
- **Annahmen ohne Beleg:** MWST des Versands folgt der Ware | die Steuer der Vorauszahlung entsteht mit dem Zahlungseingang (so bucht das ERP heute) | Privatpreise müssen inkl. MWST und Versand vor dem Bestellen stehen. Treuhänder bzw. Fachstelle bestätigen.
- Widerruf bei Lagerware an Private in der EU ist juristisch nicht geprüft. Empfehlung: Direktkauf zuerst nur Schweiz und Liechtenstein.
- Preis, Versand, Läufe und Speditionskosten in den Beispielen sind erfunden.

Quellen, alle abgerufen am 23.12.2026: [1] https://docs.stripe.com/payments/place-a-hold-on-a-payment-method | [2] https://docs.stripe.com/payments/twint | [3] https://www.seco.admin.ch/de/onlinehandel | [4] https://docs.stripe.com/api/checkout/sessions/create
## 8 Was das klickbare Bild zeigen muss
1. **Zweigeteilt:** links der Kunde, rechts das ERP im selben Moment. Klick links, rechts entsteht der Auftrag. Das beantwortet seine Hauptfrage in zehn Sekunden.
2. Umschalter mit drei Fällen: Lagerteil | Serienteil fehlt | Heukran. Je Fall die Zeitlinie «wer klickt was».
3. Karte «Verkauf» am Artikel mit den fünf Feldern und dem Zeiger auf die Vorlage.
4. Kasse auf einer Seite: Positionen, Versand, Liefertermin, Zahlweg, ein Knopf «Zahlungspflichtig bestellen».
5. Störfälle zum Anklicken: letztes Stück weg | Preis geändert | nicht bezahlt | Storno.
6. Seite «Ihre Bestellung»: Stand, Termin, Papiere, Seriennummer nach dem Versand, Widerruf.
