# Runde 4 | Gegner

Fachliche Prüfung, kein Anwalt. Am Repo nichts geändert, nichts nach aussen gesendet.

## 1 Was gilt

**(1) Märkte: Jeder darf anfragen; direkt bezahlen dürfen Betriebe und Privatkunden mit Wohnsitz in der Schweiz, geliefert in die Schweiz oder nach Liechtenstein oder abgeholt; alle anderen erhalten auf derselben Seite eine Offerte.**
- Stärkstes Gegenargument: Ein Klick verkauft, eine Offerte kostet Zeit und Kunden. Bei hochgerechnet rund 22 echten Anfragen im Jahr trägt das die Pflichten im Ausland aber nicht.
- «Alle Märkte» bleibt damit wahr: Niemand wird abgewiesen, nur der Weg ist ein anderer.
- Auch per Offerte geht kein Paket nach DE, bevor LUCID, Systembeteiligung und Bevollmächtigter stehen. Bis dahin: Abholung oder Schweizer Adresse. Montagen in DE sind damit nicht geprüft.

**(2) Betrag: Kein Höchstbetrag; ab CHF 2'000 ruft vor dem Versand ein Mensch an.**
- Gegenargument: Unter 2'000 kann eine nicht bestätigte Karte durchrutschen. Dieser Schaden ist begrenzt.

**(3) Rückgabe: Keine Rückgabe, in der Schweiz erlaubt; ausgenommen Mängel, falsches Teil und der zwingende Widerruf.**
- Gegenargument: Wer unsicher ist, ob ein Teil passt, kauft nicht. Darum gehört «Unsicher? Fragen Sie uns vorher» neben den Preis.
- Kulanz bleibt intern und wird nirgends versprochen.

**(4) Paketschaden: A, wir ersetzen, für alle Direktkäufe; keine Police für Pakete.**
- Gegenargument: Eine Serie schlecht verpackter Stahlteile zahlt niemand ausser uns. Dagegen hilft Verpackung, keine Police.
- Krane und Paletten: je Fahrt versichern, Kosten in die Offerte.

## 2 Die Lücke bei «nur der Lieferort zählt»

**Privatkunde, Wohnsitz in DE, Lieferung an eine Schweizer Adresse oder Abholung: Ja, er hat einen Widerruf.**
1. **Aus unseren eigenen AGB.** Ziffer 12.3 knüpft an den Wohnsitz und den Vertrag aus der Ferne an, nicht an den Lieferort. Ziffer 16 gibt zusätzlich den Schutz des Wohnsitzlandes.
2. **Wohl auch aus dem Gesetz.** Unsere Website nennt Deutschland und Österreich ausdrücklich als Gebiet (`website/src/config/site.mjs:211`). Das spricht für «Ausrichten». Abholung hilft nicht: Der EuGH bejahte im Fall Mühlleitner (C-190/11) den Verbraucherschutz beim Gerichtsstand sogar bei Kauf und Abholung vor Ort (nur in Zusammenfassungen gelesen). Online bestellt bleibt Fernabsatz.
3. **Der Code sieht es gleich.** `services/withdrawal.py`, `period_of`, prüft «Betrieb?» und das Land der Rechnungsadresse. Er kennt aber nur Offerten.

**Was die Kasse wissen muss, drei Angaben:** Betrieb oder privat | Land der Rechnungsadresse (bei Privaten der Wohnsitz) | Lieferort oder Abholung. Der Server prüft das vor der Zahlung, auch bei Apple und Google Pay.

- Damit braucht der Direktkauf **keinen** Widerrufsknopf und keine zweite Belehrung.
- Gibt jemand seinen Wohnsitz falsch an, schützt ihn Ziffer 12.3 trotzdem. Er widerruft per E-Mail.

**Geoblocking:** Papier 1 verbietet uns die Unterscheidung nach Wohnsitz zu pauschal. Art. 4 Abs. 1 Bst. a betrifft Lieferung oder Abholung **in einem Mitgliedstaat** (Text gelesen). Die Schweiz ist keiner. Bei Lieferung nach LI bleibt ein kleiner Rest für den Anwalt. Eine IP-Sperre bleibt falsch.

## 3 Widersprüche der Papiere

| Thema | Widerspruch | Entscheid |
|---|---|---|
| Kunde oder Lieferort | Papier 1: nur Lieferadresse. Papier 3 und AGB: Wohnsitz | beides, wie oben |
| Höchstbetrag | Papier 2 sagt «keiner», aber über CHF 5'000 Warenwert «nur per Offerte» | Das wäre ein versteckter Höchstbetrag. Bestellung geht durch; Transport und Versicherung klären wir beim Anruf |
| Meldefrist Schaden | «innert 5 Tagen», «möglichst rasch», heute «sofort» | «möglichst rasch»; nur intern gilt: der Post sofort melden |
| Rückgabe | Papier 3 empfiehlt intern 14 Tage Kulanz, die Akte sagt 14 Tage für alle | Keine Rückgabe; E6 und E13 ersetzen, ebenso die Zeile «Kunde schickt zurück» in Kapitel 3 |
| Storno | Akte E5: Kunde storniert selbst bis zum Scan. AGB: kein Storno | Kulanz im Ablauf, kein Anspruch in den AGB |

## 4 Was zu viel ist

- **«Karte nicht bestätigt ODER über 2'000»:** Eine Regel genügt, der Betrag. Sie fängt jeden grossen Fall, auch ohne das Ergebnis der Bank zu lesen. 3-D Secure verlangen wir trotzdem immer; das ist eine Einstellung.
- **Signature für jedes Paket:** nein. Eine Regel: *Die Haftung der Post muss den Warenwert decken.* Bis 500 ohne Zusatz, bis 1'500 Signature, bis 5'000 Assurance. Das leitet das ERP ab. Preis: Unter 500 fehlt die Unterschrift, falls jemand «nicht erhalten» behauptet. Häuft sich das, Signature für alle.
- **Betrugswarnungen von Stripe automatisch verarbeiten:** nicht zum Start.
- **Knopf und Texte für Widerruf beim Direktkauf (Papier 3):** entfallen mit der Regel oben.
- **QR-Rechnung zuerst ab CHF 5'000:** Das betrifft heutige Rechnungen, nicht diese Runde. Die Sache ist echt: 94'000 mit Karte kosten 2'726. Separat fragen.

## 5 Quellenprüfung

| Aussage | Ergebnis |
|---|---|
| LUCID auch bei Betrieben in DE | **Bestätigt, sogar strenger.** ZSVR: Versandverpackungen sind «ausnahmslos systembeteiligungspflichtig», auch bei Industrie-Empfängern. Dazu technische Dokumentation und Konformitätserklärung der Verpackung; das fehlt in Papier 1. Registrieren müssen wir uns selbst, der Bevollmächtigte darf es nicht. Neuer Link: verpackungsregister.org/themen/versand-und-onlinehandel |
| Stripe CH 2.9 %, Ausland 3.25 %, TWINT 1.9 %, je + 0.30 | Bestätigt |
| Rückbelastung CHF 20 + 20 | Bestätigt. **Nur die zweiten 20** kommen zurück, wenn wir gewinnen, die ersten nie |
| «Bei Erstattung bleibt die Gebühr weg» | Missverständlich. Richtig: Stripe zahlt die Gebühr **nicht zurück** |
| 3-D Secure ohne Garantie; TWINT höchstens 5'000, nicht für B2B | Bestätigt |
| Post 500, 1'500, 5'000; Zuschläge 1.50 und 7.00 | Bestätigt (Preise 2026 und AGB der Post). Ergänzung: Ansprüche verfallen bei Annahme ohne Vorbehalt, ausser bei äusserlich nicht erkennbarem Schaden |
| Meldung an die Post innert 8 Tagen | In den AGB für Geschäftskunden, Ziffer 3.5, steht **keine** solche Frist. Hilfeseite nicht nachgeprüft |
| CH kein Widerruf online | Bestätigt. SECO: «Das Schweizer Recht sieht kein allgemeines Widerrufsrecht bei Internetkäufen vor.» Ausnahme Telefon und Haustür, OR 40b, gelesen |
| LI zwingend, Knopf «zahlungspflichtig bestellen» | Bestätigt (FAGG Art. 3 und 9) |
| Schwach belegt | Kosten Bevollmächtigter AT (Leserkommentar), Schadenquoten, 1 % Einzelversicherung (Vermittler), «7 bis 13 Bestellungen» (Annahme) |

## 6 Die AGB-Vorschläge als Gegenanwalt

- **12.1:** «Bei Mängeln … gilt diese Einschränkung nicht» öffnet bei jedem kleinen Mangel die freie Rückgabe. Das widerspricht Ziffer 10, wo wir zuerst nachbessern. Besser auf Ziffer 10 verweisen.
- **12.1:** «Ware ohne Arbeit von uns» ist unklar bei angefertigten Teilen. Besser «Ware, die wir nur liefern», wie in Ziffer 10.
- **10:** «für das wir es angegeben haben» lässt den Kunden mit falschem Gerätetyp gewinnen.
- **17, Einleitung:** «geht den Ziffern 1, 2, 5, 6 und 7 vor» hebt zu viel auf, etwa die Definition der Privatkunden und den Annahmeverzug.
- **17.1:** Es fehlt das Recht, bei Verdacht auf Betrug nicht zu liefern. Ohne das ist der Anruf ab 2'000 wertlos, denn der Vertrag steht schon.
- **17.4:** «ersetzen wir oder zahlen Geld zurück» sagt nicht, wer wählt. Es fehlt auch der Fall, dass die Post auf Wunsch des Kunden deponiert; dann haftet sie nicht.
- **17.6:** überflüssig, steht in 10.

### (a) Heute schon möglich

**Ziffer 10**, neuer Absatz nach «… bei erheblichen Mängeln vom Vertrag zurücktreten.»:

> Haben wir ein falsches Teil geliefert, melden Sie es uns möglichst rasch und bauen Sie es nicht ein. Wir liefern das richtige und zahlen Versand und Rückweg. Dasselbe gilt, wenn ein Teil nicht zu dem Gerät passt, für das wir es schriftlich oder auf unserer Website angegeben haben. Waren Ihre Angaben zum Gerät falsch, gilt Ziffer 12.1. Gelingt uns die richtige Lieferung nicht innert angemessener Frist, können Sie vom Vertrag zurücktreten und erhalten Ihr Geld zurück.

**Ziffer 12.1**, ganz:

> 12.1 Grundsatz. Eine Anlage, eine Reparatur oder eine andere Arbeit können Sie stornieren, solange sie nicht fertig ist. Montieren wir, zählt das Ende der Montage. Dann gilt Ziffer 12.2. Als Arbeit gilt auch, was wir eigens für Sie anfertigen. Ware, die wir nur liefern, können Sie weder stornieren noch zurückgeben, ausser wir stimmen vorher zu. Dann vereinbaren wir auch, wer die Kosten trägt. Bei Mängeln und falscher Lieferung gilt Ziffer 10, bei Verspätung Ziffer 7, beim Widerruf Ziffer 12.3 oder 12.4. Ihre gesetzlichen Rechte bleiben. Was Sie schon bezahlt haben, rechnen wir an; ein Rest geht zurück.

Rechtlich genügt schon der heutige Satz. Weil der Inhaber es klar haben will: jetzt ändern, als neue Fassung in vier Sprachen.

### (b) Erst mit dem Direktkauf

**Ziffer 7:** keine Änderung. Ziffer 17.4 geht vor, der Annahmeverzug bleibt.

**Ziffer 12.3**, nur der zweite Satz:

> Es gilt für Verträge, die aus der Ferne (etwa per E-Mail, über den Link der Offerte oder auf unserer Website) oder ausserhalb unserer Geschäftsräume geschlossen werden.

**Ziffer 17**, neu am Schluss:

> ## 17. Bestellung auf der Website
>
> Diese Ziffer gilt, wenn Sie ein Produkt auf unserer Website direkt bestellen und bezahlen. Sagt sie etwas anderes als die übrigen Ziffern, geht sie vor. Es gilt die Fassung dieser Bedingungen, die beim Bestellen verlinkt ist. Sie erhalten sie mit der Bestätigung.
>
> 17.1 Wer bestellen kann. Direkt bestellen können Geschäftskunden und Privatkunden mit Wohnsitz in der Schweiz. Wir liefern an Adressen in der Schweiz und in Liechtenstein, oder Sie holen die Ware bei uns ab. In allen anderen Fällen machen wir Ihnen gerne eine Offerte. Ihre Angaben müssen stimmen.
>
> 17.2 Vertrag. Bis zum letzten Klick können Sie alles prüfen und ändern. Mit «Zahlungspflichtig bestellen» bestellen Sie verbindlich. Der Vertrag entsteht, sobald Ihre Zahlung bestätigt ist. Wir bestätigen Ihnen die Bestellung sofort per E-Mail. Haben wir begründete Zweifel an der Zahlung oder an Ihren Angaben, fragen wir vor dem Versand nach. Lassen sie sich nicht innert angemessener Frist klären, dürfen wir vom Vertrag zurücktreten. Sie erhalten dann Ihr Geld zurück.
>
> 17.3 Preis. Es gilt der Preis, den Sie beim Bestellen sehen, mit Mehrwertsteuer. Die Versandkosten stehen daneben. Ist ein Preis offensichtlich falsch und mussten Sie das erkennen, sind wir nicht daran gebunden. Wir melden uns sofort. Sie wählen dann: der richtige Preis oder Ihr Geld zurück.
>
> 17.4 Lieferung und Gefahr. Die Gefahr geht auf Sie über, wenn Sie die Ware erhalten, auch bei Geschäftskunden. Lassen Sie die Ware an einem Ort Ihrer Wahl deponieren, gilt sie dort als erhalten. Kommt sie nicht oder beschädigt an, ersetzen wir sie kostenlos. Haben wir innert angemessener Frist keinen Ersatz, erhalten Sie Ihr Geld zurück. Melden Sie Transportschäden möglichst rasch, am besten mit Foto, und behalten Sie die Verpackung. Privatkunden verlieren keine Rechte, wenn sie das vergessen.
>
> 17.5 Nicht lieferbar. Können wir nicht wie angegeben liefern, melden wir uns sofort. Sie können warten oder vom Vertrag zurücktreten. Treten Sie zurück, erhalten Sie alles zurück, was Sie bezahlt haben.
>
> 17.6 Keine Rückgabe. Prüfen Sie vor dem Bestellen, ob das Teil passt, oder fragen Sie uns. Es gilt Ziffer 12.1. Ein Widerrufsrecht nach Ziffer 12.3 oder 12.4 bleibt.

## 7 Offen

- **Anwalt, vor Stufe 2:** Ziffer 17, besonders 17.1 (Wohnsitz) und 17.4 (deponieren).
- **Vor der Freigabe von (b):** Der Server prüft die drei Angaben; die AGB gehen mit der Bestätigung hinaus.
- **Achtung Rückruf:** Machen wir Privaten in der Schweiz am Telefon ein Angebot über CHF 100, kann der Widerruf nach 12.4 gelten, ausser sie wünschten das Gespräch ausdrücklich. Beim Kontrollanruf ab 2'000 also nichts Neues verkaufen.
