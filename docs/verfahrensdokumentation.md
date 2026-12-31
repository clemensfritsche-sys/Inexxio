# Verfahrensdokumentation – wie INEXXIO Belege erfasst, bucht und aufbewahrt

> **Fassung 4, 22.12.2026.** Verlangt von der Geschäftsbücherverordnung (GeBüV Art. 4). Sie beschreibt nur, was
> heute gebaut ist; was fehlt, steht als **noch nicht**. Ändert sich ein Ablauf, entsteht eine neue Fassung mit
> Datum; die alte bleibt so lange aufbewahrt wie die Bücher (10 Jahre). Abgelegt wird jede Fassung als Dokument an
> der Gesellschaft im ERP.

## 1 Worum es geht

Das ERP von INEXXIO ist ein eigenes Programm (Internet-Anwendung, Rechenzentrum Google Cloud in Zürich). Darin
entstehen die **Belege** (Offerten, Rechnungen, Gutschriften, Quittungen, Lohnabrechnungen) und das **Journal der
Geldereignisse** je Gesellschaft. Es gibt zwei getrennte Umgebungen: die Testumgebung mit erfundenen Daten und die
Produktion mit den echten Büchern.

**Das ERP ist das Hauptbuch:** Aus den Belegen entstehen Buchungen, Bilanz, Erfolgsrechnung und Jahresrechnung (Ziff. 6). Festgeschrieben
wird mit dem Abschluss jedes Monats. Die Jahresrechnung prüft ein Treuhänder.

## 2 Wer was darf

Angemeldet wird mit persönlichem Konto (Link per Mail, Google oder Passkey). Jede Handlung trägt den Namen der Person.

| Handlung | Wer |
|---|---|
| Aufträge und Positionen erfassen, Belege ansehen (ohne Vertrauliches) | alle Mitarbeitenden |
| Offerte, Rechnung, Gutschrift, Storno, Mahnung freigeben | Fähigkeit «Büro» oder Admin |
| Zahlung, Lieferantenrechnung und Einfuhr buchen, Rest ausbuchen, gegenbuchen | Fähigkeit «Büro» oder Admin |
| Kurse eintragen, Monate abschliessen | nur Admin |
| Lohn rechnen, freigeben, Zahlungsdatei erstellen | nur Admin; ist an der Gesellschaft eine zweite Person hinterlegt, erst nach ihrer Unterschrift auf dem Zahlungsauftrag |

Die KI bereitet Eingaben vor und liest Papiere vor. **Sie bucht nie**: jeder Eintrag entsteht erst, wenn eine Person
ihn bestätigt. Ausnahme ohne Person: Zahlungen und Erstattungen mit Karte bucht die gesicherte Meldung des
Zahlungsdienstes (Stripe); eine Zahlung auch die Rückkehr des Kunden, nachdem der Server ihren Stand beim Dienst gelesen hat.

## 3 Was ein Eintrag im Journal ist

Ein Geldereignis entsteht zusammen mit seinem Papier: entweder ganz oder gar nicht. Es trägt Journalnummer,
Gesellschaft, Gegenpartei, Art, Belegdatum, Buchungsmonat, Währung mit Kurs, die Beträge je MWST-Satz, das Dokument
und wer es wann freigab.

| Art | Beleg dahinter |
|---|---|
| Rechnung (auch Anzahlung, Teil, Schluss), Rechnung Stornogebühr | das Rechnungspapier, erzeugt vom ERP (Webseite im Format A4, unverändert abgelegt; das PDF zum Herunterladen erzeugt der Server bei jedem Abruf aus genau diesem Papier) |
| Gutschrift | das Papier der Gutschrift mit Grund und Nummer der Rechnung |
| Zahlung, Rückzahlung | Eingabe von Hand, Bankdatei (camt.053/054) oder Meldung des Kartendienstes; bei Vorauszahlung eine Quittung |
| Ausbuchung, Überzahlung behalten, Gegenbuchung | der Grund am Ereignis |
| Lieferantenrechnung | das abgelegte Papier des Lieferanten |
| Einfuhr | die Veranlagungsverfügung des Zolls |
| Lohn, Lohn-Zahlungsdatei, Spesen | Lohnabrechnungen, Zahlungsdatei, Quittungen; im Journal **ohne Betrag** (Vertraulichkeit), der Betrag steht im Lohnteil |
| Abschreibung | die Anlage am Gerät, gebucht mit dem Abschluss des Monats |

**Bankzeilen ohne Beleg im ERP** (Stammkapital, Gebühren, Steuern, Privatbezüge): Der Admin sagt zu jeder Zeile mit einem festen
Wort, was sie ist; daraus entsteht eine Bankbuchung im Journal, ihr Betrag steht an der Bankzeile. Ist die Zahlung schon erfasst,
wird die Zeile nur mit ihr verknüpft. Vorschläge des ERP gelten erst, wenn der Admin sie bestätigt. **Kauf des Betriebs:** einmal
erfasst, mit Vertrag und Aufteilung des Preises.

**Spesen:** Beim Bestätigen einer Quittung hält der Admin die Vorsteuer fest; sie steht in Ziffer 405 der MWST und auf dem
Vorsteuer-Konto. Wird eine Bestätigung zurückgenommen und neu gemacht, zählt nur die neue.

## 4 Nummern und Prüfweg

Es gibt zwei Nummern, und sie bedeuten nicht dasselbe:

- **Objektnummer (neunstellig).** Jedes Ding im ERP hat eine: Kunde, Auftrag, Dokument, Gerät. Die Rechnungsnummer
  ist die Objektnummer des Rechnungspapiers. Weil alle Dinge dieselbe Reihe teilen, liegen zwischen zwei Rechnungen
  andere Nummern, und eine abgebrochene Eingabe kann eine Nummer verbrauchen. **Lücken sind hier gewollt und
  bedeuten keine fehlende Rechnung.**
- **Journalnummer (1, 2, 3 …).** Je Gesellschaft fortlaufend und **lückenlos**. Sie wird im selben Schritt vergeben,
  in dem das Ereignis gespeichert wird; scheitert dieser, ist auch die Nummer nicht vergeben. Die Datenbank lässt
  keine Nummer zweimal zu. **Die Vollständigkeit prüft man an ihr.**

**So prüft man:**

1. *Ist alles da?* Journal der Gesellschaft nach Journalnummer sortieren. Es beginnt bei 1, und die höchste Nummer ist
   gleich der Anzahl Einträge.
2. *Vom Journal zum Beleg:* Der Eintrag nennt sein Dokument; dieses öffnet sich im ERP über seine Objektnummer.
3. *Vom Beleg zum Journal:* Die Nummer auf dem Papier im ERP suchen; das Dokument führt zum Auftrag, dort steht das
   Ereignis im Abschnitt «Geld» oder «Ausgaben».
4. *Fehlt eine Rechnungsnummer?* Die Nummer im ERP öffnen: sie zeigt, welches andere Ding sie trägt, oder dass es sie
   nicht gibt.

**Als Tabelle:** Der Export eines Jahres («Für den Treuhänder», Abschnitt 8) nennt in `Buchungen.csv` zu jeder Buchung ihre
Journalnummer, das Paket einer MWST-Abrechnung in `Journal.csv` alle Ereignisse des Quartals.

**Noch nicht:** eine Liste des ganzen Journals am Bildschirm. Die Journalnummer steht heute an Lieferantenrechnungen, Einfuhren
und am Lohnlauf, nicht aber an den eigenen Rechnungen. Schritt 1 geht darum nur über eine Abfrage der Datenbank:

```sql
SELECT company_object_id, count(*) AS anzahl, min(journal_no) AS erste, max(journal_no) AS letzte
FROM money_events GROUP BY company_object_id;   -- in Ordnung: erste = 1 und letzte = anzahl
```

## 5 Mehrwertsteuer und Kurse

- Abgerechnet wird nach **vereinbartem Entgelt** (so angemeldet).
- Jede Position trägt einen Steuercode; das ERP lässt nur zu, was zu Ware oder Arbeit, Ort und Kunde passt.
  Entscheidend ist der **Tag der Leistung**. Die Steuer wird je Satz auf der Summe gerechnet und auf Rappen gerundet.

| Code | Satz | Wofür |
|---|---|---|
| Normal, reduziert, Beherbergung | 8.1 %, 2.6 %, 3.8 % | Lieferungen und Leistungen im Inland |
| Steuerfreie Ausfuhr | 0 % | Ware ins Ausland; der Ausfuhrnachweis wird am Auftrag verlangt |
| Lieferung im Ausland, Reverse Charge, nicht im Inland steuerbar | 0 % | Ort der Leistung im Ausland, mit Pflichtsatz auf dem Papier |
| Vermietung | 8.1 % | Miete von Geräten, nur im Inland |
| Ohne MWST | – | Schadenersatz; im Einkauf Rechnungen ohne MWST |
| Bezugsteuer (Einkauf) | abgeleitet 8.1 % | Leistungen aus dem Ausland; angezeigt, nicht als Betrag gespeichert |
| Einfuhrsteuer (Einkauf) | laut Zoll | nur aus der Veranlagungsverfügung |

- **Vorauszahlung vor der Rechnung:** Die Steuer entsteht am Tag des Geldeingangs, der Kunde bekommt eine Quittung. Geht sie vor dem Beginn
  der Steuerpflicht (1.1.2027) ein, trägt die Quittung ihren Tag und weist keine MWST aus; gebucht wird sie in der
  ersten Periode der Steuerpflicht.
  Die spätere Rechnung zeigt die ganze Leistung und darunter, was schon bezahlt ist.
- **Fremdwährung (EUR):** Es gilt das Monatsmittel der ESTV; Kurs und Frankenbeträge werden mit dem Ereignis fest
  gespeichert. Eine Vorauszahlung mit Schweizer MWST rechnet ebenfalls mit diesem Kurs, der Betrag der Bank in Franken
  steht daneben im Protokoll. Übrige Zahlungen tragen den Betrag der Bank. Eine Gutschrift nimmt den Kurs ihrer Rechnung.
- **Lieferantenrechnung:** Die Steuer wird übernommen, wie sie gedruckt ist; weicht sie ab, erscheint ein Hinweis.

- **MWST-Abrechnung je Quartal:** Das ERP rechnet jede Ziffer des Formulars aus den Belegen in Franken; hinter jeder
  Ziffer stehen ihre Papiere. Einlageentsteuerung, Korrektur und Kürzung der Vorsteuer (410, 415, 420) trägt der Admin
  von Hand ein, mit Grund und Beleg; zurückgenommen wird mit einer Gegenzeile. Der Privatanteil eines Geschäftsautos kommt
  aus der Lohnabrechnung (0.9 % des Kaufpreises ohne MWST je Monat, mindestens CHF 150). Runden zwischen Formular und Belegen wird gezeigt.

- **Freigabe der MWST-Abrechnung:** Der Admin gibt ein abgelaufenes Quartal frei. Dabei stehen die Ziffern mit ihren Belegen
  fest (nur anfügen, nie ändern), die Datei für die ESTV (eCH-0217, Version 2.0.0) liegt unveränderlich im ERP, und die Bücher
  sind bis zum Quartalsende abgeschlossen. Was danach kommt, steht im nächsten Quartal mit Hinweis auf das Belegdatum.
  Eingereicht wird von Hand im Portal der ESTV; der Tag wird vermerkt. Ändert sich das Quartal nach dem Einreichen, entsteht eine
  Korrekturabrechnung mit allen Zahlen; sie ersetzt die erste.
- **Paket je Freigabe:** eine ZIP-Datei mit Abrechnung, Posten, Journal des Quartals, allen Belegen und den Prüfsummen (SHA-256).
  Löhne stehen darin ohne Betrag; ein fehlender Beleg wird genannt.

**Noch nicht:** die Jahresabstimmung (Finalisierung) und die Zahlung an die ESTV.

## 6 Korrekturen und Abschluss eines Monats

**Ein gespeicherter Eintrag wird nie geändert und nie gelöscht.** Die Datenbank selbst weist jeden solchen Versuch ab.
Korrigiert wird mit einem neuen Eintrag, der auf den alten zeigt:

| Falsch ist | Korrektur |
|---|---|
| eine eigene Rechnung | Gutschrift (ganz, je Position oder je Satz) mit Grund, Storno des Auftrags, oder «Ersetzen»: ganze Gutschrift und neue Rechnung mit derselben Leistung in einem Zug |
| eine Zahlung, Rückzahlung oder Ausbuchung | Gegenbuchung mit Grund, danach neu erfassen |
| eine Einfuhr | Gegenbuchung mit Grund, danach dasselbe Papier neu buchen; ist sie bezahlt, zuerst die Zahlung. Beides steht in der Periode des Belegs, ist sie zu, in der nächsten offenen |
| eine Lieferantenrechnung, falsch gebucht | Gegenbuchung mit Grund, danach dasselbe Papier neu buchen; ist sie bezahlt oder ausgebucht, zuerst diese Buchung. Beides steht in der Periode des Belegs, ist sie zu, in der nächsten offenen |
| eine Lieferantenrechnung, das Papier selbst falsch | die Gutschrift des Lieferanten mit Minus |
| eine Kostenart | Umbuchung mit Grund |
| eine Lohnabrechnung | neu freigeben, solange sie in keiner Zahlungsdatei steht; die neue löst die alte ab |

**Bankauszug:** Jede Zeile eines Kontoauszugs wird mit der Datei der Bank gespeichert und nie geändert. Der Auszug wird nur
angenommen, wenn Anfangsstand und Zeilen den Schlussstand ergeben. Fehlt ein Auszug dazwischen, sagt es das ERP.
Eine falsche Erklärung nimmt der Admin mit Grund zurück: sie wird gegengebucht, das Original bleibt.

**Monate abschliessen:** Der Admin schliesst je Gesellschaft bis zum Ende eines Monats ab – erst, wenn jeder Kontoauszug bis dahin
eingelesen und jede Bankzeile erklärt ist. Nur die Freigabe der MWST schliesst auch ohne das; offene Bankzeilen zeigt sie als Hinweis. Ein abgeschlossener Monat
geht nie wieder auf. Kommt später ein Beleg mit altem Datum, behält er sein Datum und wird im nächsten offenen
Monat gebucht.

**Von den Belegen zur Bilanz:** Niemand gibt Buchungssätze ein. Das ERP übersetzt jeden Eintrag im Journal, jede Bankzeile und jede
Lohnabrechnung nach einer festen Tabelle in Soll und Haben. Kontenplan und Tabelle stehen im Programm. Kennt die Tabelle etwas nicht,
hält das ERP an. Eine Umbuchung macht nur der Admin, mit Grund; Bank, offene Rechnungen und MWST lassen sich nicht umbuchen.

**Kontenplan ändern:** Jeder festgeschriebene Monat trägt eine Prüfsumme seines Kontenplans, und der Plan selbst steht im Log. Ändert
sich der Plan, bleiben die alten Monate, wie sie sind; das ERP bucht den Unterschied sichtbar im nächsten Monat.

**Monate festschreiben:** Ist ein Monat abgeschlossen, speichert das ERP seine Buchungen endgültig. Jeder Monat bekommt eine Prüfsumme,
die auf dem Vormonat aufbaut. Die Datenbank weist jede Änderung ab. Vor jedem neuen Monat rechnet das ERP die alten nach; weicht
etwas ab, hält es an. Was später dazukommt, steht im nächsten Monat.

**Jahr abschliessen:** Sind alle Monate festgeschrieben und die MWST des Jahres freigegeben, geht der Admin eine Liste durch: Lager,
angefangene Aufträge, Rechnungen über Neujahr, Ferien, Rückstellungen, Steuern. Das ERP rechnet vor, wo es kann; ein anderer Betrag
braucht einen Grund. Diese Buchungen stehen neben den Monaten und ändern sie nicht. Danach entstehen Jahresrechnung und Inventar als
Papier. Mit der Unterschrift von Hand ist das Jahr gesperrt. Bis zur Genehmigung durch die Gesellschafterversammlung lässt es sich mit
Grund neu öffnen, danach nicht mehr; Fehler gehören dann ins nächste Jahr.

## 7 Aufbewahrung und Schutz

- **Papiere aus dem ERP** sind nach der Freigabe eingefroren. **Papiere von aussen** (Lieferant, Zoll) werden so
  abgelegt, wie sie kamen: als Datei oder als Scan. Ein Dokument an einem Beleg lässt sich nicht löschen.
- **Gescannte Papiere:** Vor dem Ablegen sieht die Person jede Seite gross und bestätigt sie. Abgelegt wird das Blatt in Farbe,
  gerade gezogen und mit aufgehelltem Schatten. Die Originale werden aufbewahrt, bis der Treuhänder das Wegwerfen bestätigt hat.
- **Prüfsumme:** Jede Datei bekommt beim Ablegen eine Prüfsumme (SHA-256). Einmal im Monat liest das ERP jede Datei und
  vergleicht. Stimmt sie nicht oder fehlt sie, entsteht eine Fehlermeldung an den Betreiber und ein Eintrag am Dokument.
- **Protokoll:** Die Datenbank schreibt jede Änderung selbst in ein Protokoll: wer, wann, woran, von welchem auf
  welchen Wert. Auch das Öffnen eines Dokuments steht darin. Das Protokoll ist unveränderlich; jeder Tag bekommt ein
  Siegel, das auf dem Vortag aufbaut. Eine nachträgliche Änderung fällt dadurch auf. Einzige Ausnahme ist das Schwärzen
  von Personendaten, das sich selbst einträgt.
- **Zeit:** gespeichert in Weltzeit, gezeigt in Schweizer Zeit, gesetzt vom Server, nie vom Gerät.
- **Orte:** Die Daten liegen in der Datenbank, die Dateien in einem privaten Speicher, beides in Zürich.
- **Sicherung:** Vorgesehen sind in der Produktion tägliche Sicherungen (14 Stück) und die Wiederherstellung auf die
  Minute (`infra/README.md`, «Betrieb absichern»).

**Noch nicht oder nicht bestätigt:** ob die Sicherung in der Produktion eingeschaltet ist (vor den ersten echten Belegen
nachsehen und hier mit Datum eintragen); frühere Versionen der Dateien im Speicher (Anleitung `infra/README.md`,
«Belege schützen»); eine technische Sperre gegen das Löschen im Speicher selbst; eine geprobte Wiederherstellung.
Was nach einer Wiederherstellung zu tun ist (Nummern, Karten, Bankdateien), steht in `infra/README.md`, «Nach einer Wiederherstellung».

## 8 Einsicht für Treuhänder und Behörden

Belege lassen sich im ERP öffnen, herunterladen und drucken, auch nach Jahren. **Noch nicht:** ein eigener Zugang nur
zum Lesen. Bis dahin zeigt eine Person der Firma die Unterlagen oder gibt sie
als Datei heraus. Die Buchhaltung eines Jahres gibt es als Tabellen: alle Buchungen mit Soll und Haben, Salden, Kontenplan, Jahresabschluss, offene Rechnungen, Anlagen, Prüfsummen, dazu jeden Beleg.

## 9 Änderungen am Programm

Jede Änderung am Programm ist mit Datum, Grund und Urheber festgehalten (Versionsverwaltung Git) und durchläuft
automatische Prüfungen, auch die der Buchungsregeln. Zuerst kommt sie in die Testumgebung, in die Produktion erst mit
Freigabe des Inhabers.

| Thema | Wo es im Einzelnen steht |
|---|---|
| Regeln des Geldes, Stand je Regel | `SYSTEM_LOGIC.md` (R58–R73, T7, T11, T13), `PROCESS_CORE.md` |
| Steuerfälle mit erwartetem Ergebnis | `backend/tests/money_cases/mwst_soll.md` |
| Dokumente und Unterschrift | `docs/dokumente.md` |
| Umgebungen, Sicherung, Wiederherstellung | `infra/README.md` |

| Fassung | Datum | Was sich änderte |
|---|---|---|
| 1 | 22.12.2026 | erste Fassung |
| 2 | 22.12.2026 | Buchungen, Umbuchung, Kontenplan gegenlesen, Monate festschreiben (Ziff. 6 und 8) |
| 3 | 22.12.2026 | Jahresabschluss, Jahresrechnung, Inventar (Ziff. 6 und 8) |
| 4 | 22.12.2026 | Kontenplan ohne Unterschrift; Änderungen am Plan werden im nächsten Monat berichtigt (Ziff. 1 und 6) |
