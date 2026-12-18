# R9 · Kann das Modell alles abbilden? 105 Fälle aus dem Alltag

Stand 17.12.2026 · Konzept, Repo nur gelesen. Prüfgrundlage: Zielbild 7.2, r7-proto, r8-werkstatt, r8-nachweis,
r8-erp-proto, CLAUDE.md (heutiger Stand). Blick: Betriebsleiter · Finanzen · Service · Generalist.

**Kürzel der Werkzeuge:** N Neues Stück/Eingang · A Arbeiten/Verbauen (inkl. Zuschneiden, Ausbauen) · B Bringen
(inkl. Auswärts) · E Prüfen/Fragen (Weiche) · D Dokument/Papier · V Rechnung · T Teilauftrag · S Aussondern ·
I Zählen. **Bewertung:** ✓ geht ohne Neues · R mit Regel/Voreinstellung · L Lücke · A gehört nicht ins ERP.

## Urteil vorweg

Das Modell trägt den **Fluss von Dingen** (Stück, Los, Eigentum, Ort, Prüfung, Nachweis) ausgezeichnet – dort ist
es stärker als jedes KMU-ERP, das wir kennen. Es hat drei **blinde Flecken**, die keine Vorlage heilen kann, weil
sie keine Abläufe sind: **Zeit und Kosten am Auftrag** (wer hat wie lange woran gearbeitet, was hat es gekostet),
**Kalender und Ressourcen** (wer/was ist wann belegt) und **Fristen an Dingen** (Prüffrist, MFK, Kalibrierung,
Zertifikat, Garantie, Haltbarkeit). Wer diese drei in Aufträge zwängt, bekommt genau das Verkrampfte, das der
Inhaber nicht will. Zusammen 105 Fälle: **43 ✓ · 35 R · 23 L · 4 A** – und 11 der 23 L fallen auf die drei Formen L1–L4.

## 1 · Verkauf / Offerte

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 1 | Anfrage per Mail für Heukran mit Optionen | Mail → Person (KI-Vorschlag) → Auftrag aus Vorlage HK, Startwerte Funk/Spannweite → D Offerte → E «angenommen?» per Link | ✓ | Kernfall, im Prototyp durchgespielt. |
| 2 | Einzelanfertigung, Artikel gibt es noch nicht | Vorlage «Projekt» ohne Artikel, V mit Leistungsbeschreibung; Artikel erst vor N | R | Regel: Offerte braucht keinen freigegebenen Artikel, erst «Neues Stück» – sonst muss man HS-Nr. und Gewicht kennen, bevor der Kunde Ja sagt. |
| 3 | Offerte ohne Antwort / abgelehnt | Frist am E 30 Tage, Weiche → Ausgang «gescheitert» | ✓ | Trefferquote ist Ableitung aus Ausgängen. |
| 4 | Kunde will mitten im Bau Funk (Nachtrag) | Fall A: Schritt einfügen mit Grund, Vereinbarung F2 per Link | ✓ | Sauber gelöst. |
| 5 | Stammkunde bekommt 10 % Rabatt, Preisliste | Heute: Preis aus Modul oder am Beleg je Artikel; kein Kundenpreis | L | Klein, aber täglich; Rabatt als Angabe an Firma/Person, Vorbelegung im Beleg. |
| 6 | Kunde storniert nach Anzahlung | Abbruch → Schritte «auch am Ende»: Stornogebühr V, Gutschrift Rest, Material zurück | R | Geht nur, wenn die Vorlage es hat; Probestart warnt. |
| 7 | Offerte in EUR, Lieferung nach DE | Anschrift entscheidet Währung/Export | ✓ | Heute gebaut. |
| 8 | Inzahlungnahme Altkran beim Neukauf | Zwei Belege im Auftrag (Einnahme, Ausgabe), N «vom Kunden übernommen» | L | Es fehlt «Zahlung durch Verrechnung» zweier Belege; sonst zahlt man sich gegenseitig. |

## 2 · Einkauf / Lieferanten

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 9 | Material für Kranbahn bestellen | T «Einkauf» je fehlende Position, V Ausgabe, N bei Lieferung | ✓ | Im Zielbild so vorgesehen. |
| 10 | Drei Lieferanten-Offerten vergleichen | Drei Anfragen als D am Einkaufsauftrag, nur die gewählte wird V | R | Drei Belege in drei Teilaufträgen wäre verkrampft; Anfragen sind Dokumente, kein Geld. |
| 11 | Teillieferung, Rest in 3 Wochen | N je Lieferposition mit Menge; Rest bleibt offen, Frist am T | R | Regel «Bestellmenge − Eingänge = offen» als Ableitung am Beleg nötig. |
| 12 | Lieferant liefert falschen Artikel | E Eingang «nein» → S sperren → B zurück an Lieferant → V Gutschrift oder neues N | ✓ | Nur Werkzeuge, nichts Neues. |
| 13 | Überlieferung 120 statt 100 | E Eingang: Weiche «behalten» (Beleg nachtragen) / «zurück» | R | Eingang über Bestellmenge braucht eine Frage statt still anzunehmen. |
| 14 | Lieferverzug | «erst wenn» + Frist am T → Aufgabe «nachfragen» | ✓ | Ableitung. |
| 15 | Streckengeschäft: Lieferant liefert direkt zum Kunden | N und B in einem Zug (Lieferant → Partei), Eigentum kurz bei uns | R | Voreinstellung «Direktlieferung»; Nachweis ohne Lagerscan, Bestätigung durch Kunde. |
| 16 | Abrufvertrag 2'000 Stk übers Jahr | V Ausgabe mit Restmenge, Abrufe als T | L | Beleg kennt heute keine Rahmenmenge; selten, aber bei Kaufteilen üblich. |
| 17 | Lieferantenrechnung weicht ab | Abweichung mit Grund am Beleg | ✓ | Heute gebaut. |

## 3 · Lager

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 18 | Umlagern A1 → B3 | B, Ziel scannen | ✓ | Trivial. |
| 19 | Mindestbestand unterschritten | Angabe am Artikel, Pflicht aus Tatsache → KI schlägt Einkauf vor | R | Ableitung, kein Auftrag nötig bis jemand bestellt. |
| 20 | Jahresinventur | I je Lagerort, Differenz nur zu zweit | ✓ | Prototyp Fall 1. |
| 21 | Zwei Lose in einer Kiste | System sagt «Los A oder B» | R | Ehrlich, aber nur Lagerdisziplin hilft. |
| 22 | Stück ohne Etikett gefunden | N «gefunden» zu zweit, Etikett neu | ✓ | Ort-Art «Fund». |
| 23 | Hydrauliköl/O-Ringe mit Haltbarkeit | Verfallsdatum am Los | L | Frist an einem Ding (siehe L3). |
| 24 | Falsches Stück gescannt, Wochen später bemerkt | Berichtigung der Tatsache mit Grund; Herkunftskette folgt | R | Berichtigen muss Ort und «steckt in» nachziehen, sonst lügt der Rückruf. |
| 25 | Diebstahl im Lager | S verschrotten (Verlust), Grund, zu zweit; D Anzeige | ✓ | Versicherung siehe 88. |
| 26 | Eigenes Fahrzeug/Werkzeug erscheint im Bestand | Stück mit Status «Freigegeben» zählt als Ware | L | Betriebsmittel ≠ Handelsware; ein Kennzeichen am Artikel fehlt (siehe L6). |

## 4 · Fertigung

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 27 | Serie 50 Konsolen, Verzinker | Fall B | ✓ | Durchgespielt. |
| 28 | Zuschnitt aus 6-m-Stange, Rest | A Zuschneiden, Stange «noch 0,3 m» | ✓ | r8. |
| 29 | Naht nicht gut | E «nacharbeiten, dann nochmals prüfen ≤ 2×, danach sperren» | ✓ | r8 Variante (c). |
| 30 | 200 Laschen aus einer Tafel als Los, Stichprobe | Los = ein Stück mit Inhalt; «nicht bestanden» müsste abteilen | L | Offen seit r8; vor dem Umbau durchspielen. |
| 31 | Zeichnung ändert während Fertigung | Dokument ersetzt, neue Vorlagen-Fassung; laufender Auftrag: ⛨ muss, Rest Angebot; Fertiges: E «austauschbar?» → Abweichungsauftrag | R | Funktioniert, wenn die Austauschbarkeitsfrage wirklich gestellt wird. |
| 32 | Abkantpresse fällt eine Woche aus | Auftrag hat nur «bis/ab»-Datum | L | Keine Ressource → niemand sieht, welche Aufträge daran hängen. |
| 33 | Wer arbeitet nächste Woche woran? | Aufgabenliste «früheste zuerst» | L | Arztpraxis-Modell kennt keine Kapazität; für 10 Leute ein Wochenplan. |
| 34 | Nachkalkulation: Stunden am Kran | Zeiterfassung kennt nur Tage je Person | L | Grösste Lücke (L1). |
| 35 | Schweisser ohne gültiges Zertifikat | Eigenschaft «Nachweis gültig am Tag» am Schritt | R | Setzt Kompetenz mit Ablauf voraus (L4). |
| 36 | Auswärts lackieren, kommt nicht zurück | B Auswärts mit «zurück bis», Frist → Aufgabe | ✓ | Fall B. |

## 5 · Montage beim Kunden

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 37 | Heukran montieren, 2 Monteure, 3 Tage | B zum Kunden + A Montieren + E Abnahme mit Unterschrift; Eigentum geht über → V | ✓ | Ablauf ja; Stunden siehe 34. |
| 38 | Material vor Ort im Baumarkt gekauft | Spesen-Quittung (Lohn) + Nachbuchung «ohne Nachweis» am Auftrag | R | Zwei Fakten zu einem Kauf; Regel «Quittung zeigt auf Auftrag». |
| 39 | Abnahme mit Mängelliste | E Abnahme Weiche «mit Mängeln» → je Mangel Nacharbeit; Schlussrechnung «erst wenn» | R | Zurückbehalt der Schlusszahlung als Startwert. |
| 40 | Kein Netz auf der Alp | Erfassen offline | L | Im Zielbild als Gegenmittel genannt, nirgends gebaut. |
| 41 | Kran des Kunden muss für Montage gemietet werden | T Einkauf «Miete Autokran», Termin | ✓ | Gewöhnlicher Einkauf. |

## 6 · Service / Reparatur / Wartungsverträge

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 42 | Zylinder reparieren | Prototyp-Tour | ✓ | Durchgespielt. |
| 43 | «Bis CHF 800 ohne Rückfrage» | Startwert Limit; E Kostenschätzung, Soll ≤ Limit, sonst Kunde per Link | R | Soll als Formel aus Startwert – erlaubt, Weiche bleibt an der Antwort. |
| 44 | Wartungsvertrag mit Jahrespauschale | Vertrag als D, Wiederholung jährlich, Zahlung mit stiller Zusage | ✓ | Heute gebaut (Wiederholung). |
| 45 | Jährliche Kranprüfung beim Kunden ohne Vertrag | «Zuletzt geprüft» + 12 Mt am Stück beim Kunden → Aufgabe Kommunizieren, KI bereitet Offerte vor | L | Gehört als Frist ans Ding, nicht als Auftrag in Wiederholung (L3). Umsatzquelle! |
| 46 | Teile im Servicewagen | Ort = Fahrzeug (Stück) | ✓ | Halter-Kette. |
| 47 | Teil verbaut ohne Scan (Eile, Nacht) | Nachbuchen mit Grund, Nachweis «ohne Scan» sichtbar | R | Muss erlaubt sein, sonst lügt man. |
| 48 | Kran kommt nach 8 Jahren zurück | «Verkauft» = regulärer Start, ganze Akte da | ✓ | Stärke des Modells. |
| 49 | Fremdgerät (nicht von uns) zur Reparatur | N «vom Kunden übernommen», generischer Artikel «Fremdgerät», Hersteller/SN als Erfassung | R | Ohne generischen Artikel bräuchte jedes Fremdgerät einen freigegebenen Artikel mit HS-Nr. – absurd. |

## 7 · Garantie / Reklamation

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 50 | Reklamation innert Garantie | «Garantie bis» = Verkauft-Datum + Frist am Artikel; V über 0 | R | Ableitung, keine Spalte; Garantiedauer als Angabe am Artikel. |
| 51 | Kulanz halbe Kosten | V mit Minderung, Grund | ✓ | Teilbetrag je Position heute gebaut. |
| 52 | Bedienfehler, nicht Garantie | E Befund Weiche → V Befundpauschale | ✓ | Prototyp. |
| 53 | Hubwerk defekt → Garantie beim Lieferanten | A Ausbauen, B an Lieferant, Gutschrift; Herkunft nennt Bestellung | ✓ | Nachweis zahlt sich aus. |
| 54 | Kunde tritt vom Kauf zurück | Gutschrift ganze Rechnung, Retoure «an uns» | ✓ | Eigentum als Ableitung trägt es. |

## 8 · Qualität

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 55 | Abweichungsmeldung intern | Abweichung = Auftrag, Vorlage «Abweichung» | ✓ | PROCESS_CORE §12. |
| 56 | Massnahme mit Wirksamkeitsprüfung nach 3 Mt | Vorlage «Massnahme», Schritt «erst wenn» Datum | ✓ | Frist ist Eigenschaft. |
| 57 | Drehmomentschlüssel/Kranwaage kalibrieren | Frist am Stück + Vorlage «Kalibrieren» (B extern, D Zertifikat) | R | Geht, aber Auslöser ist die Frist am Ding (L3). |
| 58 | Prüfmittel bei Kalibrierung ausser Toleranz | Rückwärts: alle Prüfungen «womit = 100000077» seit letzter Kalibrierung | ✓ | Fällt aus «womit» als Tatsache – stark, wenn konsequent erfasst. |
| 59 | EN 1090/ISO 3834 läuft ab, Überwachungsaudit | D mit «gültig bis» | L | Frist am Dokument (L3). |
| 60 | Internes Audit jährlich | Pflicht-Vorlage aus Kalender, Feststellungen → T Massnahmen | R | «Pflicht startet von selbst» braucht den Kalender-Auslöser. |
| 61 | Fehlerkosten im Jahr | Summe Abweichungsaufträge | L | Ohne Kosten am Auftrag keine Zahl (L1/L5). |

## 9 · Eigene Maschinen und Fahrzeuge

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 62 | Lieferwagen MFK | Stück (Betriebsmittel) mit Frist; Vorlage «MFK» (B Strassenverkehrsamt, D Prüfbericht) | R | Gut, sobald L3 und L6 da sind. |
| 63 | Kompressor-Service alle 500 Betriebsstunden | Zählerstand als Tatsache, Frist am Zähler | L | Frist nach Zähler statt Datum – gleiche Form, anderer Massstab. |
| 64 | Stapler: Jahresprüfung + Fahrausweis des Fahrers | Frist am Stapler + Kompetenz mit Ablauf | L | L3 + L4. |
| 65 | Abkantpresse extern reparieren | Auftrag Reparatur, B Auswärts | ✓ | Wie Kundenreparatur, Eigentum uns. |

## 10 · Werkzeuge und Leihgeräte

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 66 | Bohrmaschine an Mitarbeiter ausgeben | B, Ort = Person; Austritt → Aufgabe Rückgabe | ✓ | Heute schon (Rückgabe am Austritt). |
| 67 | Werkzeug verloren | S verschrotten mit Grund | ✓ | — |
| 68 | Ersatzgerät an Kunden während Reparatur | B an Partei, «zurück bis»; Miete je Tag in V | R | Tagespreis × Tage als Zeile; Rückkehr-Frist ist da. |
| 69 | Hebebühne beim Vermieter gemietet | N «gemietet», Eigentum Vermieter; V Ausgabe; B zurück | R | Fremdes Eigentum im Haus wie Kunden-LKW (Fall A). |

## 11 · Personal

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 70 | Einarbeitung neuer Monteur | Vorlage «Einarbeitung» je Auftrag, ohne Stück; Kompetenz erst nach E | R | Geht; eine Checkliste als Auftrag ist etwas schwer, aber nachweisbar. |
| 71 | Schweisser ISO 9606: 2 Jahre, halbjährlich bestätigen | Kompetenz mit Nachweis (D) und Ablauf | L | Kompetenz ist heute eine blosse Liste (L4). |
| 72 | Sicherheitsunterweisung, PSA abgeben | Vorlage je Person, Unterschrift; PSA B an Person | ✓ | — |
| 73 | Betriebsunfall in der Halle | Suva-Meldung (Lohn) + Abweichung → Massnahme | ✓ | Beides gebaut bzw. vorgesehen. |
| 74 | Monteur kündigt mitten im Auftrag | Aufgaben folgen Kompetenz, nicht Person; Vorlagen-Verantwortung übertragen | R | Regel nötig: Austritt verlangt neue Verantwortliche je Vorlage; «letzte Person einer Kompetenz» blockiert sichtbar. |
| 75 | Ferienantrag und Bewilligung | — | L | Bekannt aus r5 (HR). |
| 76 | Pikett nachts, Zuschlag im Lohn | — | L | Lohn kennt keine Pikett-/Nachtzulage (ArG 17b). |

## 12 · Finanzen

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 77 | Anzahlung 30 % + Schlussrechnung | V mehrmals unter einer Vereinbarung | R | Heute «eine Rechnung je Modul»; die Klammer «Vereinbarung» ist ein eigenes Teilsystem (Risiko 3). |
| 78 | Teilrechnungen nach Baufortschritt | wie 77, Prozent je Halt | R | dito. |
| 79 | Skonto 2 % 10 Tage | Konditionen auf dem Papier; «Rest ausgleichen» = Entgeltsminderung | R | Ausgleich gebaut, Skonto als Kondition nicht. |
| 80 | Mahnung bis Betreibung | 3 Stufen gebaut; Zahlungsbefehl/Verlustschein als D | R | Betreibung selbst über eSchKG/Amt: Teil A. |
| 81 | Kunde in Konkurs | Ausbuchung mit Grund (MWSTG 41), Forderungseingabe als D, Frist | ✓ | Geht ohne Neues; Eigentumsvorbehalt ist in CH selten. |
| 82 | Kunde zahlt EUR auf CHF-Rechnung | Zahlung in Fremdwährung, Kursdifferenz | A | Differenz gehört in die Buchhaltung, ERP nimmt den CHF-Betrag. |
| 83 | Schalterkasse, Kassensturz | Bar-Zahlung gebaut, Kassenbuch nicht | A | Kassenbuch in die Buchhaltung; ERP liefert die Bar-Zahlungen. |
| 84 | Versicherung zahlt, Kunde den Selbstbehalt | Ein Beleg = eine Partei | L | Aufteilen auf zwei Rechnungsempfänger fehlt. |
| 85 | MWST-Abrechnung, Abschluss, Lagerwert | Export an Buchhaltung; Einstandspreis je Los | A | Buchhaltung bleibt extern; aber ohne Einstandspreis am Los gibt es keinen Lagerwert (L5). |

## 13 · Behörden / Zoll

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 86 | Import Hubwerk aus IT, Einfuhrsteuer via Spediteur | V Ausgabe Lieferant + V Ausgabe Spediteur | ✓ | Gewöhnliche Einkäufe. |
| 87 | Aufbau: Abnahme Strassenverkehrsamt | Vorlage-Schritte B + D (Prüfbericht, Fahrzeugausweis) | ✓ | — |
| 88 | Ursprungserklärung für Zollpräferenz | Text auf V, Lieferantenerklärungen als D am Artikel | R | Ursprungsland je Artikel ist da; Präferenzursprung ist eine Regel mehr. |

## 14 · Projekte und Neuentwicklung

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 89 | Gesamtanlage: 5 Teilaufträge + Elektro-Subunternehmer | T-Baum, Fortschritt als Ableitung | R | Ablauf ✓; Budget vs. Ist fehlt (L1/L5). |
| 90 | Terminplan mit Abhängigkeiten | Nur «bis/ab» je Auftrag | A | Gantt für 2–3 Projekte im Jahr: externes Werkzeug genügt. |
| 91 | Neuer Krantyp: CAD, Revisionen, Prototyp | Onshape (A), Revisionen = Dokument ersetzt, Prototyp = Auftrag | ✓ | Heute schon so verbunden. |
| 92 | Stückliste je Variante (Kolben-Ø → Dichtsatz) | «nur wenn» je Stücklistenzeile | R | Im Prototyp angezeigt, nicht gerechnet; «nur wenn» reicht, keine Formeln. |

## 15 · Vermietung, Occasion, Schalter, Notfall, Kundenmaterial, Konsignation, Rückruf, Versicherung

| # | Szenario | Abbildung | B | Warum |
|---|---|---|---|---|
| 93 | Mietkran 2 Wochen vermieten, nächste Miete schon reserviert | B an Partei mit «zurück bis», V Tage × Tarif | L | Exklusivität gilt nur jetzt; Reservation in der Zukunft fehlt (L2). |
| 94 | Mietgerät kommt beschädigt zurück | E Rückgabeprüfung Weiche → V Schaden | ✓ | Nur Werkzeuge. |
| 95 | Occasion-Ladekran von Privat ankaufen und weiterverkaufen | N «vom Kunden übernommen», V Ausgabe; Aufbereitung als Auftrag; V Einnahme | L | Margenbesteuerung fehlt (L8); Ablauf sonst ✓. |
| 96 | 4 Schrauben + Öl am Schalter, bar | Auftrag aus Vorlage «ab Lager», Charge Teilmenge, Bar-Zahlung | R | Geht, aber zu schwer ohne Schnellverkauf-Maske (siehe unten). |
| 97 | Heukran blockiert, Anruf 22 Uhr | Anruf als Nachricht → Auftrag «Notfall» (kurz), Startwert Nachtzuschlag, Rest morgen nachtragen | R | Vorlage muss «unvollständig starten, später ergänzen» erlauben. |
| 98 | Kunde liefert Stahl für seinen Anbau | N Eigentum Kunde, A in unser Produkt | L | Eigentum wechselt still, Folge «Verrechnen» fehlt (L7). |
| 99 | Rest des Kundenmaterials zurück | B an Partei | ✓ | — |
| 100 | Ersatzteillager beim Grosskunden, monatlich melden | Ort Partei, Eigentum uns; I → Teilung mit Rechtsgrund → V | R | Prototyp Fall 6: Voreinstellung «Verbrauch beim Kunden melden». |
| 101 | Lieferant ruft Schrauben-Los zurück | Fall C | ✓ | Hält, wenn Los und Zeugnis beim Eingang Pflicht sind. |
| 102 | Wir rufen eigene Krane zurück (Konstruktionsfehler) | Suche «gebaut nach Vorlage X Fassung ≤ 3», Vorlage Rückruf, Rundschreiben | ✓ | «Vorlage · Fassung» am Stück macht es möglich. |
| 103 | Kunden-LKW in unserer Halle beschädigt | Abweichungsauftrag, D Fotos/Schadenmeldung, Mail an Haftpflicht | ✓ | Kommunikation + Dokumente reichen. |
| 104 | Brand im Lager, Liste für die Versicherung | S je Stück (Massen-Aussondern), Liste als Ableitung | R | Massen-Handlung nötig; Wert fehlt ohne Einstandspreis (L5). |
| 105 | Datenbank muss zurückgespielt werden | — | L | Seit r6 offen (L9). |

## Die Lücken, nach Wichtigkeit

| # | Lücke | Fälle | Einfachste Lösung im Modell |
|---|---|---|---|
| L1 | **Zeit am Auftrag** (Stunden je Auftrag/Schritt) | 34, 37, 61, 89, 91 | Keine neue Erfassung: der **Stempel bekommt einen Ort** – «Kommen» bzw. «Wechseln» am Tablet nennt den Schritt, den man gerade nimmt (die genommene Aufgabe gibt es schon, `task_focus`). Stunden je Auftrag = Ableitung aus Stempel × Aufgabe. Damit Regie-Rechnung (V-Zeile aus Stunden) und Nachkalkulation. Modell-Erweiterung: eine Spalte am Stempel. |
| L2 | **Kalender/Ressource** (Monteure, Presse, Hallenplatz, Mietgerät) | 32, 33, 93 | Keine Planungssoftware. **Belegung = Tatsache an einem Ding oder einer Person** («belegt von–bis durch Auftrag X»); die Exklusivität der Stücke gilt dann auch für die Zukunft. Ansicht: eine Wochenliste je Person/Ressource. Minimal: eine Tatsachen-Art + eine Ansicht. |
| L3 | **Frist an einem Ding** (Prüffrist, MFK, Kalibrierung, Zertifikat, Garantie, Haltbarkeit, Zähler) | 23, 45, 57, 59, 62–64 | **Eine** Form statt zehn Wiederholungen: am Artikel (oder an der Kompetenz/Dokumentart) «alle n Monate/Stunden, Tatsache X setzt zurück, Vorlage Y». Fällig = letzte Tatsache + Intervall (Ableitung) → Aufgabe, «Starten» legt den Auftrag an. Die Wiederholung bleibt für Verträge mit Geld. |
| L4 | **Kompetenz mit Nachweis und Ablauf** | 35, 64, 71 | Kompetenz = Dokument (Zertifikat) an der Person mit «gültig bis»; «hat Kompetenz am Tag» ist Ableitung; gleiche Frist-Form wie L3. Ohne das ist «Schweisser mit gültigem Nachweis» Dekoration. |
| L5 | **Einstandspreis und Kosten** | 61, 85, 89, 104 | Preis der Belegzeile an das Los/Stück beim Eingang knüpfen (Ableitung, keine Spalte); Kosten eines Auftrags = Material (Verbrauch × Einstand) + Stunden (L1) × Satz. Bewertung, Abschreibung: Buchhaltung (A). |
| L6 | **Betriebsmittel ≠ Ware** | 26, 62 | Kennzeichen am Artikel «Betriebsmittel»: zählt nicht als Bestand, nie in Offerte, darf Fristen tragen. Hilfsmittel (B51) ist heute «gewöhnliche Ware» – für den Lagerwert falsch. |
| L7 | **Kundenmaterial geht in unser Produkt** (Akzession) | 98 | Ableitung aus r7-proto §5.1: Eigentümerwechsel durch Verbinden → Aufgabe «Verrechnen» (gutschreiben oder Preis senken). Lesbar, nicht gebaut. |
| L8 | **Gebrauchtwaren: Margenbesteuerung** (MWSTG 24a) | 95 | Nur nötig, wenn Occasionen regelmässig verkauft werden: Kennzeichen am Stück «margenbesteuert», Satz auf dem Papier. Sonst Treuhänder. |
| L9 | **Datenbank zurückspielen** | 105 | Seit r6 offen: Ablauf festschreiben (was nach dem Stand geschah – Mails, Zahlungen –, wird aus Gmail/Stripe nachgeholt). Kein Modell-, ein Betriebsthema. |
| L10 | **Offline-Erfassen** | 40, 97 | Auf Montage nur Prüfen/Fotos/Unterschrift offline puffern, Freigabe beim nächsten Netz; keine Rechnung offline. |
| L11 | **Eigengefertigtes Los** in Prüfung/Stichprobe | 30 | Vor dem Umbau entscheiden: Los wird in der Fertigung als Einzelstücke geführt und erst am Lager zum Gebinde – oder «nicht bestanden» teilt ab. |
| L12 | Kleinere: Kundenrabatt (5), Verrechnung zweier Belege (8), Rahmenmenge (16), Rechnung an zwei Parteien (84), Pikett/Ferienbewilligung (75, 76) | | Je eine Angabe bzw. ein Verb am bestehenden Beleg; Personal-Themen gehören in die Lohn-Planung, nicht ins Prozessmodell. |

**Ehrlich:** L1–L4 sind keine Vorlagen-Probleme, sondern drei andere Formen (Zeit, Belegung, Frist). Das Modell muss
dafür erweitert werden – je um **eine Tatsachen-Art und eine Ableitung**, nicht um neue Werkzeuge. Wer sie als
Vorlagen baut («Auftrag MFK alle 12 Monate», «Auftrag Wochenplan»), bekommt Hunderte leerer Aufträge.

## Wo das Modell zu kompliziert ist

1. **Schalterverkauf** (4 Schrauben und Öl, bar). Ein Auftrag aus einer Vorlage mit Offerte, Zusage, Lieferschein
   für 30 Sekunden Geschäft ist zu schwer. → **Schnellverkauf**: eine Maske «Kunde · Artikel scannen · bar/Rechnung»,
   die im Hintergrund einen Auftrag aus der festen Vorlage «ab Lager» anlegt und abschliesst. Der Mensch sieht nur die Kasse.
2. **Drei Wortschätze**: 13 Werkstattwörter, 7 Werkzeuge, 3 oder 6 Code-Bausteine. Für den Vorlagenbauer zählen
   nur die 13 Wörter; die 7 Werkzeuge sollten aus der Oberfläche und der Doku für Nutzer verschwinden.
3. **Vier-Augen in drei Stufen je Recht.** Bei 10 Leuten reichen zwei feste Regeln: Bank/Zahlungsdatei «vorher»,
   ⛨ lockern/überspringen «vorher». Alles andere «aus mit Grund». Die Stufe «nachher» erzeugt Kenntnisnahmen, die
   niemand liest.
4. **Jede kleine interne Arbeit als Auftrag** (Werkzeug schleifen, Regal reparieren). → Eintrag von Hand an einem
   Ding mit Grund («Notiz mit Tatsache»), Auftrag erst, wenn Material oder Prüfung im Spiel ist.
5. **Nachweisstufe überall.** Vorgabe muss «ohne» sein; «Charge» nur für tragende Teile und Zeugnis-Pflicht, sonst
   tippt das Lager «24» an Kabelbindern.
6. **Jedes Stück mit eigener Nummer und Etikett** (Prototyp §9): richtig für Krane und Hubwerke, zu viel für
   100 gleiche Laschen aus einer Serie. Etikett nur bei Nachweis «einzeln»; Serienstücke laufen als Los.
7. **Fassung auch für einen Tippfehler, mit Probestart und Freigabe.** Konsequent, aber nur tragbar, wenn der
   Werkstattleiter selbst freigibt und der Probestart in Sekunden läuft. Sonst Schattenzettel in der Halle.
8. **Zahlungsmodul als Werkzeug zwischen Prüf-Schritten.** Ein Beleg über mehrere Halte (Offerte vorne, Rechnung
   hinten) ist im Prozessbild verwirrend; besser: der Beleg ist eine Spur neben dem Ablauf, die Halte zeigen auf ihn.

## Fragen an den Inhaber

1. **Stunden am Auftrag – wie genau?** (a) gar nicht, Pauschalen · (b) Wechsel am Tablet zwischen Aufträgen, Stunden
   je Auftrag · (c) Tagesrapport, am Abend verteilt. **Empfehlung (b)** – ohne Stunden keine Nachkalkulation und keine
   Regie-Rechnung; der Stempel existiert schon.
2. **Wochenplan im ERP?** (a) Google Kalender bleibt · (b) Belegung im ERP für Monteure und 3–5 Ressourcen · (c) nichts
   planen. **Empfehlung (b)** schlank; Termine beim Kunden gehören zum Auftrag, nicht in einen fremden Kalender.
3. **Fristen an Dingen – alles ins ERP?** (a) nur Kundenkrane (Umsatz) · (b) auch eigene Fahrzeuge, Prüfmittel,
   Zertifikate · (c) Excel bleibt. **Empfehlung (b)**, eine Form für alles (L3).
4. **Jährliche Kranprüfung bei Kunden aktiv anbieten?** (a) nur intern erinnern · (b) KI bereitet Offerte/Termin vor,
   Mensch sendet. **Empfehlung (b)** – planbarer Umsatz.
5. **Buchhaltung?** (a) Bexio/Treuhänder mit Export · (b) eigene im ERP. **Empfehlung (a)**; das ERP liefert Belege,
   Zahlungen, Einstandspreise.
6. **Schalterverkauf und Kasse?** (a) jede Abgabe als gewöhnlicher Auftrag · (b) Schnellverkauf-Maske · (c) externe
   Kasse (SumUp o. ä.). **Empfehlung (b)**, Bar-Zahlung gibt es schon.
7. **Vermietung und Occasionen – Geschäftszweig oder Ausnahme?** (a) Ausnahme, von Hand · (b) gelegentlich: Leihgerät
   mit Rückkehr, Occasion über Treuhänder · (c) Geschäftszweig mit Tarifen, Kalender, Margenbesteuerung.
   **Empfehlung (b)**, bis mehr als ~10 Fälle im Jahr.
8. **Wie viel Nachweis zum Start?** (a) Charge für alles Tragende, sonst «ohne» · (b) Charge für fast alles ·
   (c) nur Seriennummern der Hauptkomponenten. **Empfehlung (a)** – deckt Rückruf und EN 1090, ohne das Lager zu lähmen.
