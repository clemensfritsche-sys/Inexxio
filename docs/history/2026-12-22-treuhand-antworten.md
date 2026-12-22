# Runde T – Treuhand-Fragen beantwortet (22.12.2026)

Fachrollen: MWST-Expertin | Treuhänder KMU | Wirtschaftsprüferin | Zollfachmann | Unternehmenssteuer SG | Gegenleserin.
Es sind Rollen, keine Personen. Die Antworten stützen sich auf Gesetz und ESTV-/BAZG-Texte, die ich selbst abgerufen habe
(Ausnahmen sind markiert). Sie ersetzen keinen Treuhänder dort, wo jemand haftet: Abschluss, Steuererklärung, Ausland.

**Kurz:** 40 Fragen (mehrere Teilfragen je Nummer). Der grösste Teil ist geklärt und passt zum Bau. An 8 Stellen fehlt etwas oder ist
der Bau falsch, alles klein (rund 18–25 h, davon 4–6 h Verfahrensdokumentation). 3 Fragen brauchen eine Auskunft von aussen.
Nichts davon hält den Start am 1.1.2027 auf.

## Quellen (Kürzel)
| Kürzel | Text | URL |
|---|---|---|
| G | MWSTG | https://www.fedlex.admin.ch/eli/cc/2009/615/de |
| V | MWSTV, Stand 1.1.2027 | https://www.fedlex.admin.ch/eli/cc/2009/828/de |
| OR | OR | https://www.fedlex.admin.ch/eli/cc/27/317_321_377/de |
| GB | GeBüV | https://www.fedlex.admin.ch/eli/cc/2002/216/de |
| DBG | DBG | https://www.fedlex.admin.ch/eli/cc/1991/1184_1184_1184/de |
| ZG | Zollgesetz, Stand 1.9.2023 | https://www.fedlex.admin.ch/eli/cc/2007/249/de |
| I04 I06 I07 I08 I09 I14 I15 I16 I19 | MWST-Infos der ESTV | https://www.gate.estv.admin.ch/mwst-webpublikationen/public/pages/taxInfos/cipherDisplay.xhtml?publicationId=P&componentId=C – P: 04=1003047, 06=1016479, 07=1007607, 08=1000609, 09=1014743, 14=1001238, 15=1013189, 16=1002536, 19=1003601; C steht je Zeile in [ ] |
| B04 B16 | Branchen-Infos Bau (P=1000849), Versicherung (P=1013662) | gleiche Adresse mit `sectorInfos` statt `taxInfos` |
| MA | Merkblatt A 1995 der ESTV (Kopie SZ; estv.admin.ch lieferte es nicht) | https://www.sz.ch/public/upload/assets/58667/Merkblatt%20A_1995%20Gesch%C3%A4ftliche%20Betriebe.pdf?fp=1 |
| R10 | BAZG Richtlinie R-10-10 Ausfuhr | https://www.bazg.admin.ch/dam/de/sd-web/GG3PGE3cNfaq/R-10-10_Ausfuhrzollveranlagungsverfahren_d.pdf |
| PA | BAZG Checkliste Ausfuhr mit Passar | https://www.bazg.admin.ch/de/checkliste-ausfuhr-mit-passar |
| EV | BAZG eVV im Export | https://www.bazg.admin.ch/de/elektronische-veranlagungsverfuegung-export-evv |

Pfade im Code: `backend/app/…`. «Sicher» = wie sicher die Antwort ist.

---

## 1 Geklärt – und der Bau passt

### Nummern und Papiere
**1 Lücken in Objektnummern, Sprünge in der Rechnungsnummer, Prüfweg Journal ↔ Registry (E-1).** Zulässig. G 26 Abs. 2 zählt die
Angaben einer Rechnung abschliessend auf, eine fortlaufende Nummer ist nicht dabei; ebenso I16 Ziff. 2.2 [1002626]. Verlangt sind
Vollständigkeit und Nachprüfbarkeit (OR 957a Abs. 2 Ziff. 1, 5) und eine Prüfspur in beide Richtungen (I16 Ziff. 1.5 [1002566]).
Das leistet die lückenlose Journalnummer je Gesellschaft. Sicher: hoch. Gebaut: `services/journal.py`, `invoices.py:593`. PASST.
*Gegenleserin: «Ein Revisor sucht die Rechnungslücke.»* → Darum gehört der Prüfweg in die Verfahrensdokumentation (Teil 2, Nr. 6).

**2 Journalnummer aufs Papier?** Nicht verlangt (I16 Ziff. 2.2). Weglassen; das Papier trägt seine Objektnummer, das ERP verbindet
beide. Sicher: hoch. PASST.

**3 Probelauf zieht eine Objektnummer.** Unbedenklich, im Journal fehlt nichts (wie 1). Sicher: hoch. PASST.

**4 Rechnung über 0 im Inland.** Zulässig; ohne Entgelt keine Steuer. In Ziffer 200 gehören nur Entgelte (I15 Ziff. 1.3 [1028053]).
Sicher: hoch. PASST.

**5 Form der Schlussrechnung (U7).** Ganze Leistung zeigen, frühere Rechnungen je Satz mit Netto und Steuer abziehen, Steuer nur auf
dem Rest. Genau so rechnet das Beispiel der ESTV (B04 Ziff. 5.5 [1000944]). Sicher: hoch.
Gebaut: `invoices.py:101` (`final_rows`), `:252`. PASST.

### Zeitpunkt der Steuer
**6 Vereinbart oder vereinnahmt?** Vereinbart ist die Regel, vereinnahmt gibt es auf Antrag und für mindestens eine Steuerperiode (G 39;
I15 Ziff. 3 [1028784]). Vereinnahmt schont die Kasse nur, wenn Kunden spät zahlen; mit Anzahlungen ist der Vorteil klein.
Empfehlung: bei vereinbart bleiben, wie angemeldet. Sicher: hoch. PASST.

**7 Vorauszahlung vor der Rechnung.** Die Steuer entsteht mit dem Geldeingang (G 40 Abs. 1 Bst. c). Bei Ausfuhr entsteht sie nicht, die
Leistung ist befreit. Die spätere Rechnung zeigt die ganze Leistung, die Abrechnung zieht ab, was mit der Quittung schon deklariert ist.
Sicher: hoch. Gebaut: `payments.py:1129`, `money.py:1014`. PASST. **Vorgabe für die MWST-Abrechnung (Buchhaltung):** Steuer der Rechnung minus Steuer der angerechneten Quittungen, sonst
wird sie doppelt bezahlt; bei EUR behält der bezahlte Teil den Kurs seines Tages.

**8 Positionen oder Satz ändern sich zwischen Quittung und Rechnung.** Dann wird korrigiert, wenn die Änderung verbucht wird, nicht
rückwirkend (G 41 Abs. 1). Mit Vorgabe 7 geschieht das von selbst: es zählt die Differenz je Satz. Sicher: hoch. PASST.

**9 Steuerpunkt einer Zahlung nach der Rechnung.** Bei vereinbart ohne Bedeutung: die Steuer entstand mit der Rechnung (G 40 Abs. 1
Bst. a). Eine Anzahlungs- oder Teilrechnung zählt, wenn sie gestellt wird (Bst. b; B04 Ziff. 6). Sicher: hoch. PASST.

**10 Gegenbuchung mit Datum heute.** Richtig: Korrektur im Zeitpunkt der Verbuchung (G 41 Abs. 1). Der Jahresabgleich folgt
spätestens in der Periode mit dem 180. Tag nach Geschäftsjahresende (G 72 Abs. 1; I15 Ziff. 7 [1028865]). Sicher: hoch. PASST.

**11 «Uneinbringlich» ausbuchen, ohne dass etwas bezahlt wurde.** Zulässig, ein Verlust ist eine Entgeltsminderung (G 41 Abs. 1;
I19 Ziff. 2.5.1 [1003706] nennt «Verluste» ausdrücklich), Ziffer 235. Den Grund und die Mahnungen aufbewahren. Sicher: hoch.
Gebaut: `payments.py:571`, `money.py:602`. PASST.

**12 TH1 Teilgutschrift.** Satz der ursprünglichen Leistung, Periode der Gutschrift (G 41 Abs. 1; I19 Ziff. 2.5.1). Die Gutschrift muss auf
die Rechnung verweisen und beim Kunden ankommen (G 27 Abs. 2 und 4; I16 Ziff. 2.5.1 [1057764]). Sicher: hoch. PASST.

**13 TH2 Stornogebühr.** Zwei Fälle, beide belegt: Eine in den AGB vorgesehene Pauschale beim einseitigen Rücktritt ist Schadenersatz
ohne MWST. Bezahlt der Kunde für geleistete Arbeit und Material, damit wir ihn aus dem Vertrag lassen, ist es ein Entgelt mit
MWST (I04 Ziff. 3.8.2.1 [1003381], Beispiele 1–3). Schadenersatz gehört in Ziffer 910, nicht in 200 (I15 Ziff. 1.5 [1028765]). Sicher:
hoch. Gebaut: `money.py:1200–1227`, Pflichtwahl ohne Vorbelegung. PASST. Zusatz: Zahlen wir selbst eine Terminbusse, ist das eine Entgeltsminderung, also eine
Gutschrift mit dem Satz der Rechnung (Ziff. 3.8.2.2 [1003386]).

**14 TH3 Rückzahlung einer Vorauszahlung.** Korrektur am Tag der Rückzahlung, je Satz wie an der Quittung (G 41 Abs. 1). Sicher: hoch.
Gebaut: `payments.py:839–907`. PASST in CHF; in EUR siehe Teil 2, Nr. 1.

### Ausland
**15 TH4 Proforma und Ausfuhr ohne Entgelt.** Proforma über 0 im Journal ist zulässig. Deklariert wird nichts: Ziffern 200 und 220 sammeln
Entgelte, hier gibt es keines (I15 Ziff. 1.3). Die Vorsteuer bleibt bei unternehmerischem Grund. Zollpapier trotzdem aufbewahren
(I04 Ziff. 8.2.2.4 [1004529]). Sicher: hoch. Gebaut: `money.py:450–505`. PASST.

**16 TH5 Geschenke über CHF 500.** Die Grenze ist keine Steuer, nur eine Vermutung: bis 500 je Person und Jahr gilt der unternehmerische
Grund als gegeben, darüber muss man ihn zeigen (G 31 Abs. 2 Bst. c; I08 Ziff. 6 [1001186]). Fehlt er, wird nur die Vorsteuer
zurückgenommen, bei eigener Herstellung plus 33 % (V 69 Abs. 3). Ins Ausland gilt dasselbe. Sicher: hoch.
Der Code hat nur den Grund «Geschenk» (`money.py:130`), keine Aufgabe. PASST. **Weglassen:** Entscheid D8 (Aufgabe bauen) streichen,
ein Satz am Grund genügt. Aufwand 0.

**17 TH6 Montage im Ausland, DDP.** Fertige Maschine, die nur angeschlossen wird: Montage ist Nebenleistung, die Lieferung beginnt in der Schweiz,
also befreite Ausfuhr (Ziffer 220). Fest eingebaut oder angepasst: Ort im Ausland (Ziffer 221). Beides mit vollem Vorsteuerabzug
(I06 Teil II Ziff. 2.3, 3.3; I15 Ziff. 1.3). Für die Schweizer Steuer ist eine Verwechslung ohne Franken-Folge, im
Ausland nicht (Teil 3, A). Der Halt bei DDP nach DE/AT ist richtig vorsichtig. Sicher: hoch (CH).
Gebaut: `domain/vat_place.py` (`decide`, `_halt`). PASST.

**18 TH7 Kurs und Fall 763.83.** Massgebend ist der Kurs, wenn die Steuer entsteht, bei der Rechnung also ihr Datum; Monatsmittel oder Tageskurs
(Verkauf), einheitlich für Umsatz, Bezugsteuer und Vorsteuer, mindestens eine Steuerperiode lang (V 45 Abs. 1, 3, 5; I07 Ziff.
1.3.2.1 [1007740]). Jede Teilrechnung hat ihren eigenen Kurs: 230.85 + 532.98 = 763.83 ist richtig. «MWST in CHF» ist auf einer
EUR-Rechnung nicht Pflicht («kann ergänzend», I16 Ziff. 2.4.5 [1002661]), schadet aber nicht: lassen. Sicher: hoch.
Gebaut: `services/fx.py:168`. PASST. Achtung beim Eintragen: Die ESTV veröffentlicht am 25. den Kurs, der im *folgenden* Monat gilt.

**19 TH8 Gutschrift in EUR.** Regel ist der Kurs am Tag der Gutschrift. Der Kurs der ursprünglichen Rechnung ist erlaubt, wenn das Programm
automatisch darauf zurückgreift (I07 Ziff. 1.3.2.2 [1007746]). Das tut es. Sicher: hoch. PASST (`credits.francs`).

**20 TH9 Kursdifferenz.** Kein MWST-Thema: das Entgelt richtet sich nach der Rechnung, die Zahlungswährung ist ohne Bedeutung (V 45 Abs. 2). Sie ist
Finanzaufwand oder -ertrag und lässt sich aus Rechnung und Zahlung rechnen. Sicher: hoch. PASST; Buchung in der Buchhaltung (Buchhaltung).

**21 TH10 Ausfuhrnachweis.** Die Veranlagungsverfügung Ausfuhr aus Passar ist der sichere Nachweis; andere Beweise sind möglich (G 81 Abs. 3;
I04 Ziff. 8.2.1 [1004477]). Das MWST-Recht nennt keine Frist, der Zoll schon: Korrektur innert 60 Tagen (PA), nachträgliche
Anmeldung bis 60 Tage nach der Ausfuhr (R10 Ziff. 2.1). Fehlt jeder Nachweis, ist die Lieferung im Inland steuerbar, im
Hundert gerechnet. Bei e-dec ist die signierte XML-Datei das Original, nicht der Ausdruck (EV; I16 Ziff. 1.3 [1057836]).
Sicher: hoch (Beleg, Zollfrist) | mittel («im Hundert», nicht eigens nachgelesen). Gebaut: `services/place.py:42`, `vat_place.py:90`. PASST.
Verbessern: im Hinweis «spätestens 60 Tage nach der Ausfuhr, danach geht es beim Zoll nicht mehr» und «XML-Datei mit ablegen» (0.5 h).

### Einkauf
**22 TH11 Vorsteuer wie gedruckt.** Richtig. Abziehbar ist die in Rechnung gestellte Steuer (G 28 Abs. 1 Bst. a), prüfen muss der Empfänger sie nicht
(V 59 Abs. 2; I09 Ziff. 1.1 [1014845]). «inkl. MWST» ohne Satz und Betrag genügt nicht. Sicher: hoch. Gebaut: `money.py:1763`. PASST.
Wird eine Rechnung nie bezahlt, ist der Abzug ganz zurückzunehmen (Ziff. 1.7.1 [1014865]); dafür gibt es die Ausbuchung.

**23 TH12 Einfuhrsteuer.** Beleg ist die Veranlagungsverfügung, nicht die Rechnung des Spediteurs. Lautet sie auf jemand anderen, darf der wirkliche
Importeur trotzdem abziehen (I09 Ziff. 1.3 [1014855]). Abzug in der Periode, in der die Steuer festgesetzt wurde (G 40 Abs. 4). Ein eigenes
Zollkonto (ZAZ) ist nicht nötig, solange Spediteure verzollen; es gäbe 60 Tage Zahlungsfrist (G 56 Abs. 2). Sicher: hoch.
Gebaut: `money.py:1834–1854`. PASST. Massgebend ist das Datum der Verfügung, nicht das Buchungsdatum.

**24 TH13 Bezugsteuer.** Geschuldet auf Dienstleistungen eines ausländischen Anbieters, der nicht im Schweizer MWST-Register steht (G 45 Abs. 1
Bst. a). Normalsatz auf das Netto in CHF, Kurs beim Empfang der Rechnung, gleich hoch abziehbar (I14 Ziff. 3 [1001420], 4.1
[1001450]). Welche Anbieter registriert sind (U4), sagt die Rechnung: steht eine CHE-…-MWST-Nummer mit Schweizer
MWST darauf, ist es Vorsteuer, sonst Bezugsteuer; im Zweifel uid.admin.ch (Ziff. 2.1.5 [1001345]). Sicher: hoch.
Gebaut: `money.py:1656`. PASST. Eine Lizenz gehört in Ziffer 405, eine Drittleistung für einen Auftrag in 400.

**25 TH14 Kostenarten, 400 ↔ 405, CHF 1'000.** Ziffer 400 = Material und Drittleistungen (Kontenklasse 4), 405 = Investitionen und übriger
Aufwand (I15 Ziff. 1.4 [1028652]). Also `material`, `subcontract` und alles am Auftrag → 400, die übrigen 13 → 405. Die
Zuordnung im Konzept (e5b-e6 §4.3) stimmt. CHF 1'000 ist eine Hausregel: im Merkblatt steht keine Grenze. Sicher: hoch
(Ziffern) | mittel (1'000). PASST; im Code steht die Ziffer noch nicht, sie kommt mit der Abrechnung (Buchhaltung).

**26 TH15 Einstand.** Anschaffungskosten = Netto plus Bezugskosten, ohne abziehbare MWST; höher als die Anschaffungskosten darf nicht bewertet werden
(OR 960a Abs. 1). Verteilung nach Wert ist üblich; das Gesetz schreibt keine vor. Sicher: hoch | Verteilung mittel. PASST (`money.py:1866`).

**27 TH16 Gutschrift des Lieferanten | TH17 Skonto.** Die Vorsteuer sinkt im Zeitpunkt der Verbuchung bzw. Zahlung (G 41 Abs. 2; I09 Ziff. 1.11
[1014890]: nie mehr abziehen, als bezahlt wurde). Sicher: hoch. PASST.

**28 TH18 Rechnungen von 2026.** Rechnungen des alten Betriebs gehören nicht in INEXXIO. Rechnungen an INEXXIO selbst aus dem Dezember 2026 schon: sie
werden von Hand gebucht (es sind wenige). Ihre Vorsteuer kommt bei Beginn der Steuerpflicht am 1.1.2027 als
Einlageentsteuerung in Ziffer 410, mit Aufstellung (G 32; I09 Ziff. 1.8 [1014770]; I15 Ziff. 1.4). Sicher: mittel (hängt am Datum der
Eintragung). Gebaut: `expenses.py:65`, die Aufgabe kommt erst ab 2027, buchen geht. PASST.

**29 E6-3 Steuer einer Zahlung an eine bestimmte Rechnung.** Bei vereinbart zählt sie nicht (G 40 Abs. 1). Nichts ändern. Nur bei Skonto auf eine
Rechnung mit mehreren Sätzen zählt die Verteilung; dort wird sie je Satz gemacht. Sicher: hoch. PASST.

### Garantie, Miete, Occasion
**30 Garantieverlängerung.** Gegen Aufpreis versprochen ist sie Nebenleistung der Lieferung, keine Versicherung (B16 Ziff. 2.1 [1014496]), also 8.1 %.
Später verkauft ist der Text nicht eindeutig; 8.1 % ist dann die vorsichtige Wahl: Bund und Firmenkunde verlieren nichts. Keine Anfrage an die
ESTV nötig. Der Ertrag gehört in die Jahre der Verlängerung (OR 958b Abs. 1): beim Verkauf passiv abgrenzen, linear ab
Beginn der Verlängerung auflösen. Ein eigenes Ertragskonto ist praktisch, nicht Pflicht. Sicher: hoch | später verkauft mittel. PASST (`warranty.py:92`).
Ob es eine Bewilligung der FINMA braucht, ist eine Frage für den Juristen, nicht für den Treuhänder.

**31 Rückstellung für Garantiefälle.** Handelsrechtlich zulässig (OR 960e Abs. 3 Ziff. 1), steuerlich nur, was geschäftlich begründet ist (DBG 63 Abs. 1
Bst. a). Ohne Erfahrungswerte 2027: konkrete Fälle einzeln, keine Pauschale. Sicher: hoch. PASST (Jahresliste der Garantiefälle).

**32 Inzahlungnahme eines Altkrans.** Zwei Leistungen: Verkauf neu und Ankauf alt, der angerechnete Betrag gilt als Entgelt (G 24 Abs. 5; I07 Ziff. 1.3.1
[1007707]). Margenbesteuerung gibt es nur noch für Sammlerstücke: im Zielbild (Zeile 595) streichen. Beim Ankauf ohne MWST, etwa vom nicht steuerpflichtigen Landwirt, darf man eine
**fiktive Vorsteuer** abziehen: 8.1/108.1, bei CHF 12'000 sind das CHF 899.17 (G 28a; I09 Ziff. 1.5 [1015335]). Nicht bei Alteisen. Sicher: hoch.
Gebaut: noch nichts. Beim ersten Fall bauen (Code im Einkauf, rund 3 h).

### Bücher und Abschluss
**33 Eröffnungswerte 1.1.2027.** Die Firma ist neu. Dann gibt es keine Saldenübernahme: Eröffnung = Stammkapital plus
gekaufte Sachen zum Kaufpreis, höchstens zu Anschaffungskosten (OR 960a Abs. 1), belegt mit einem Inventar (OR 958c Abs. 2). Der alte Buchwert
des Verkäufers zählt nicht. Sicher: hoch (Regel) | Aufteilung des Kaufpreises: Teil 3, C.

**34 Abschreibungssätze.** Halbe Sätze des Merkblatts A auf dem Anschaffungswert: Maschinen und Anhänger 15, Fahrzeuge, EDV und Messgeräte 20, Werkzeug 22.5,
Mobiliar 12.5, Gebäude 4 (MA Ziff. 1, Fussnote 3). SG: Das Steuerbuch StB 41 Nr. 1 verweist auf die Bundessätze und kürzt nicht
nach Monaten – **nur aus einem Suchauszug**, sg.ch war gesperrt. Monatsgenau zu rechnen ist also höchstens zu vorsichtig. Sicher: hoch
(Bund) | mittel (SG). Gebaut: `domain/assets.py:40`. PASST.
Achtung: Eine vergessene Anlage lässt sich steuerlich nur schwer nachholen (MA Ziff. 3). Das Verzeichnis je Jahresende durchsehen.

**35 Pflicht-Kontierung.** Ja: Das Hauptbuch besteht aus Konten und Journal (GB 1 Abs. 2). Das Journal gibt es, die Konten noch nicht. Ein bestimmter
Kontenplan ist nicht vorgeschrieben. Ein Abdruck auf dem Beleg ist nicht nötig, wenn die Buchung zum Beleg führt und zurück (I16 Ziff. 1.5).
Sicher: hoch. Kommt mit der Buchhaltung; bis dahin bucht jemand ausserhalb aus Journal und Papieren.

**36 Aufbewahrung.** Zehn Jahre ab Ende des Geschäftsjahres für Bücher und Belege (OR 958f Abs. 1; DBG 126 Abs. 3). Zu eigenen Liegenschaften: das Gesetz nennt 20 Jahre (G 70), die ESTV
26 (I16 Ziff. 1.4.2 [1002581]); 26 nehmen. Elektronisch genügt (OR 958f Abs. 3; V 122), nur Geschäfts- und Revisionsbericht schriftlich und
unterschrieben (Abs. 2). Sicher: hoch. Das ERP löscht keine gebuchten Papiere. PASST; Schutz des Speichers: Teil 2, Nr. 5.

**37 Lohnbuchungen.** Beiträge des Arbeitgebers sind Aufwand des Monats; der 13. gehört zeitlich auf die Monate, im Zwischenabschluss abgrenzen, Ende Jahr geht
er auf null (OR 958b Abs. 1). Lohnbuchhaltung ist ein Hilfsbuch (GB 1 Abs. 3), eine Summenbuchung ist zulässig, wenn die Einzelwerte prüfbar bleiben
(I16 Ziff. 1.5). Sicher: hoch. Gebaut: Lohn im Journal ohne Beträge, Beträge in den Abrechnungen. PASST.

**38 Angefangene Arbeiten, Warenreserve, Delkredere (A2, U5).** Zu Herstellkosten, höchstens zum Nettoerlös (OR 960c). Pauschale Reserven sind kantonale Praxis: für SG
**nicht belegt**. Das betrifft nur den Abschluss, nicht das ERP; der Prüfer des Abschlusses setzt sie. Sicher: hoch | Pauschalen tief.

**39 Revision (U6).** Verzicht bis zehn Vollzeitstellen im Jahresschnitt mit Zustimmung aller (OR 727a Abs. 2). Er ist bei der Gründung
erklärt; er gilt weiter (Abs. 4). Erst nahe zehn Stellen wieder ansehen. Sicher: hoch.

**40 MWST-Satz 2027.** 8.1 | 2.6 | 3.8 bleiben; die Erhöhung für die 13. AHV wurde am 29.11.2026 abgelehnt
(https://www.srf.ch/news/abstimmungssonntag-die-finanzierung-der-13-ahv-wird-von-volk-und-staenden-abgelehnt). Sicher: hoch. PASST.
Erste Abrechnung Q1 2027: elektronisch (V 123), bis 31.5.2027 (G 71: 60 Tage).

---

## 2 Geklärt – aber der Code ist falsch oder es fehlt etwas

| Nr. | Was | Recht | Heute | Kleinste Korrektur | h |
|---|---|---|---|---|---|
| 1 | **EUR-Vorauszahlung mit Schweizer MWST rechnet die Steuer zum Bankkurs**, ebenso die Gutschrift zur Quittung | V 45 Abs. 1, 3, 5: Monatsmittel der ESTV (oder Tageskurs Verkauf), überall gleich. Der Bankkurs ist keiner davon. Sicher: hoch | `payments.py:331` (`pay_rate`), `:426`, `:886`. FALSCH | Mit Steuer: Quittung zum ESTV-Kurs des Tages, Gutschrift dazu zum Kurs der Quittung (I07 Ziff. 1.3.2.2). Den Bankbetrag in CHF daneben behalten, die Differenz ist Kursdifferenz. Ohne Steuer (Ausfuhr) bleibt alles | 3–4 |
| 2 | **Einfuhr falsch getippt, nicht korrigierbar** | Zu viel verlangte Einfuhrsteuer holt man nicht beim Zoll zurück, man zieht sie ab (G 59 Abs. 2; I09 Ziff. 1.3); auch zu wenig verlangte muss nicht gemeldet werden, wenn sie abziehbar wäre (G 56 Abs. 5). Sicher: hoch | `money.py:569`: Einfuhr nicht in `REVERSIBLE`. LÜCKE | Gewöhnliche Gegenbuchung mit Grund erlauben, danach aus demselben Papier neu buchen. **Keine Einfuhr mit Minus** wie im Backlog: L12 bleibt | 2–3 |
| 3 | **Satzwechsel zwischen Anzahlung und Schluss** hält mit «Treuhänder klären» | Der Tag der Leistung entscheidet, nicht Rechnung oder Zahlung (I19 Ziff. 2.1 [1003638]). Teile vor und nach dem Stichtag getrennt ausweisen; steht der neue Satz schon fest, darf ihn die Vorausrechnung tragen (Ziff. 2.3 [1003649]). Sicher: hoch | `money.py:997`. NICHT GEBAUT, heute aber kein Fall | Jetzt nur den Satz des Halts ändern: «Frühere Rechnung gutschreiben und mit dem Satz des Leistungstags neu stellen» (0.5 h). Richtig bauen erst, wenn ein neuer Satz beschlossen ist (6–8 h) | 0.5 |
| 4 | **Fracht über die Grenze** wird mit Bezugsteuer vorbelegt | Einfuhrfracht ist befreit, darauf gibt es keine Bezugsteuer (G 23 Abs. 2 Ziff. 5, 45a; I04 Ziff. 8.4 [1004543]). Franken-Folge null (geschuldet = abgezogen). Sicher: hoch | `money.py:1684`: für Bezugskosten steht `acquisition` vorn | Bei Bezugskosten «Ohne MWST» zuerst, bei Kosten bleibt es | 0.5 |
| 5 | **Schutz der Belege im Speicher** | Änderungen müssen feststellbar sein (GB 3), dazu Zeitpunkt und Protokolle (GB 9 Abs. 1 Bst. b), regelmässig auf Integrität prüfen (GB 10 Abs. 1). Sicher: hoch | Prüfsumme je Datei (`documents.py:272`), Log mit Siegel, Lesen protokolliert: gut. Aber der Dienst darf löschen (`infra/README.md`, `objectAdmin`), eine Aufbewahrungssperre ist nicht beschrieben, niemand vergleicht die Prüfsummen. Der wirkliche Stand des Speichers ist **nicht geprüft** | Versionierung am Datei-Speicher einschalten (1 h, Inhaber in der Cloud Shell) und im Takt monatlich Prüfsummen vergleichen (3 h) | 4 |
| 6 | **Verfahrensdokumentation fehlt** | Pflicht (GB 4), gleich lang aufbewahren. Sicher: hoch | Kein solches Papier in `docs/`, nur Hinweise darauf | Ein Papier von 3–4 Seiten: wer bucht was, Nummern und Prüfweg, Steuercodes, Korrekturen, Sicherung, Zugriff. Als Dokument an der Gesellschaft, bei Änderung neue Fassung | 4–6 |
| 7 | **Vorsteuer auf Spesenquittungen geht verloren** | Abziehbar, auch wenn die Rechnung auf Mitarbeitende lautet (I09 Ziff. 1.6 [1014840]); Kassenzettel bis CHF 400 ohne Namen (V 57). Ein Recht, keine Pflicht. Sicher: hoch | Quittungen stehen ohne Geldzeilen im Journal (`pay_journal.py`), die Steuer wird nicht festgehalten | MWST-Betrag beim Bestätigen mitlesen und speichern, in Ziffer 405 zählen. Mit der MWST-Abrechnung bauen | 3–4 |
| 8 | **Ausländischer Lieferant mit Schweizer MWST-Nummer** | Er stellt Schweizer MWST, das ist Vorsteuer, keine Bezugsteuer (I14 Ziff. 2.1.5) | Geht nur, wenn an der Firma die CHE-Nummer steht (`expenses.py:166`). Mit der deutschen Nummer weist es ab: «ein Lieferant im Ausland stellt keine Schweizer MWST», das ist so nicht wahr | Satz ergänzen: «… ausser er hat eine Schweizer MWST-Nummer, dann diese an der Firma eintragen.» | 0.5 |

**Reihenfolge:** 6 und die Versionierung aus 5 vor den ersten echten Belegen | 4, 8, Satz aus 3 und Hinweis aus Nr. 21 in einem Zug (2 h) | 2 vor der
ersten Einfuhr | 1 vor der ersten EUR-Vorauszahlung eines Kunden im Inland | 7 mit der MWST-Abrechnung.

*Gegenleserin zu 1: «Bei EUR 10'000 und 1 % Differenz sind das rund CHF 8.»* → Stimmt. Es ist trotzdem ein klarer Regelverstoss mit einheitlicher Folge; darum bauen, aber nicht dringend.
*Gegenleserin zu 2: «Das Papier ist eingefroren.»* → Die Gegenbuchung muss es für die neue Buchung wieder freigeben; das ist der Kern der 2–3 h.

---

## 3 Ohne Auskunft von aussen nicht verbindlich

**A Steuerberater DE/AT – vor dem ersten Kran mit fester Montage dort.**
«Wir sind eine Schweizer GmbH, liefern und montieren Heukrane und Schwenkkrane bei Landwirten und Firmen in Deutschland und Österreich, der Kunde meldet die
Einfuhr an. Müssen wir uns je Land registrieren, oder schuldet der Kunde die Umsatzsteuer – auch der pauschalierende Landwirt und die
Privatperson? Brauchen wir in Deutschland eine Freistellungsbescheinigung nach § 48b EStG?»
Risiko: Der Kunde muss 15 % vom Preis einbehalten, wenn die Bescheinigung fehlt und die Bauleistungen über EUR 5'000 im Jahr liegen (§ 48 EStG,
https://www.gesetze-im-internet.de/estg/__48.html, nur über eine Zusammenfassung gelesen); bei Fehlern zur Umsatzsteuer Nachzahlung und Busse. § 13b UStG und das AT-Recht konnte ich
nicht abrufen. Bis dahin: Privatpersonen und DDP hält das ERP an, reine Lieferung DAP ist unkritisch.

**B Zoll (BAZG) – vor dem ersten Aufbau auf ein unverzolltes Fahrzeug.**
«Wir bauen einen Kran auf ein neues, noch unverzolltes Lastwagenfahrgestell eines Kunden und geben es ihm zurück, einmal ins Ausland, einmal ins Inland.
Welches Zollverfahren gilt, und fällt Automobilsteuer an?»
Risiko: Abgaben auf dem ganzen Fahrzeug statt auf unserer Arbeit, dazu Busse. **Nicht belegt**, das Automobilsteuergesetz habe ich nicht gelesen.
Bis dahin: nur Fahrzeuge annehmen, die verzollt sind. Schriftlich verbindlich ist nur Tarif und Ursprung (ZG 20).

**C Treuhänder der Übernahme – jetzt, wirkt auf die Abrechnung Q1 2027.**
«Wurde beim Kauf des Betriebs MWST in Rechnung gestellt oder das Meldeverfahren (Formular 764) angewendet, und wie verteilt sich der
Kaufpreis auf Maschinen, Fahrzeuge, Waren und Goodwill?»
Risiko: Bei einem Teilvermögen und mehr als CHF 10'000 Steuer ist das Meldeverfahren Pflicht (G 38 Abs. 1). Dann darf ausgewiesene MWST in der
Regel nicht abgezogen werden (I09 Ziff. 1.1) – ein zu Unrecht gemachter Abzug käme mit Zins zurück. Ohne Aufteilung gibt es
keine Abschreibung. 

**Haftung, ehrlich:** Unterschrieben wird die Jahresrechnung von der Geschäftsführung (OR 958 Abs. 3), auch wenn jemand prüft. Diese Datei ist
keine Auskunft im Sinn von G 69; verbindlich ist nur die schriftliche Antwort der ESTV auf den konkreten Fall.

---

## 4 Entscheide des Inhabers

1. **Abschluss 2027 prüfen lassen?** Empfehlung: ja, einmal, auch wenn das ERP bucht. Pflicht ist es nicht (OR 727a, Verzicht). Ein ganzes Parallel-Jahr
   ist nicht vorgeschrieben; es genügt, wenn ein zweites System die MWST Q1 und den Abschluss nachrechnet. Einzelheiten: `docs/konzept/buchhaltung-plan.md` §8.
2. **Vereinbart lassen?** Empfehlung: ja. Neu ansehen, wenn Kunden regelmässig spät zahlen.
3. **EUR-Konto?** Kein Steuerthema. Empfehlung: erst, wenn regelmässig EUR eingehen und hinausgehen.
4. **Aufgabe «Geschenk über CHF 500» weglassen?** Empfehlung: ja (Nr. 16).

## Für das Repo (macht der Koordinator, ich habe nichts geändert)
- Backlog: TH1–TH18 und die Treuhand-Zeilen aus E2–E4, E5b-1, E6-2, E6-3 und Garantie als beantwortet schliessen; offen bleiben Teil 2 und A–C.
- Zielbild Zeile 595: Margenbesteuerung → fiktive Vorsteuer (G 28a). Zielbild §10 Nr. 6: Antwort Nr. 1.
- Soll `mwst_soll.md`: Fall «EUR-Vorauszahlung Inland zum ESTV-Kurs» und «Einfuhr gegengebucht» vor dem Bau ergänzen.

## Was ich nicht lesen konnte
sg.ch (Steuerbuch, nur Suchauszug) | gesetze-im-internet.de § 13b UStG, § 48b EStG | österreichisches Recht | Automobilsteuergesetz | der Übernahmevertrag
(bewusst nicht) | der wirkliche Zustand der Speicher in der Cloud.
