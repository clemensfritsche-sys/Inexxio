# 20.12.2026 – E5 Runde 2: vier Expertenrunden nach dem Test von E3/E4

Nach dem Test von E3/E4 auf Dev und der Frage, ob die Karten-Erstattung «professioneller» geht, liefen vier
Expertenrunden (nur lesend). Entscheide des Inhabers: `docs/konzept/neubau/e5-runde2-entscheide.md`.

## 1. Rückmeldungen zu E4

- Anzahlung: Prozent gehören in die Vorlage (Regel), ein Betrag in die Offerte (Abmachung).
- «Geld vorher» + «Schluss» liessen sich widersprüchlich freigeben (Anzahlung ohne Schlussrechnung) – der Inhaber
  hatte recht. Eine Frage «Verrechnung» mit vier Antworten.
- «Gültig bis»: auf dem Papier immer ein Datum (OR 3: Frist bindet bis zum Ablauf); Eingabe mit Tages-Knöpfen.
- Papierkopf: der rote Faden stand seit f54f718d oberhalb der Haarlinie (11 px grau); neu unter der Linie, fett,
  zuoberst in den Fakten.
- Offerte ablehnen fehlte (Zielbild verlangt es) – Lücke, nicht Absicht.
- Titel der Papiere: «Rechnung» mit der Art als erste Zeile ist üblich und nach MWSTG 26 zulässig.
- Titel des Auftrags steht auf keinem Papier; der Inhaber lässt ihn intern und frei.

## 2. Karte, Kurs, Quittung

- Die Begründung «keine geheime Schreibberechtigung für Erstattungen» stimmte nicht: der Dienst hatte einen
  vollen `sk_…`. Darum: eingeschränkter Schlüssel und Erstattung aus dem ERP, gebucht weiter nur per Webhook.
- Kurs: ESTV verlangt ihr Monatsmittel oder den Tageskurs (MWSTV 45), Methode je Steuerperiode fest. BAZG-XML
  `backend-rates.bazg.admin.ch/api/xmlavgmonth` ist «unverbindlich», aus den USA heute nicht erreichbar (503/403);
  SNB `devkum` ist ein Kalendermonat-Mittel, nicht der ESTV-Kurs. Bleibt von Hand.
- Quittung: Karte nach Rechnung (207) → kein Papier, keine Mail (so gebaut); 208 war eine Barzahlung vor der
  Rechnung → Quittung 209 ohne Mail (Quittung war kein Papier mit Mail). OR 88: Quittung auf Verlangen.

## 3. Treuhand und MWST (TH1–TH10, U7)

Richtig im Soll: TH1 Teilgutschrift (Satz der Rechnung, Periode der Gutschrift), TH4 Proforma über 0, TH8
Gutschrift zum Kurs der Rechnung (erlaubte Ausnahme, MWST-Info 07 Ziff. 1.3.2.2), TH9 Kursdifferenz nur
Buchhaltung, TH10 Ausfuhrnachweis (elektronische Veranlagungsverfügung als Originaldatei, 10 Jahre).

Was das Soll ändern muss:
1. Dritte Art der Position «Arbeit an einem Gegenstand» (werkvertragliche Lieferung, MWSTG 3 Bst. d Ziff. 2,
   Ort = wo gearbeitet wird, MWSTG 7 Abs. 1 Bst. a). Heute bietet das ERP für eine Reparatur in Thurgau an einen
   deutschen Kunden nur Reverse Charge 0 % – richtig wären 8.1 % (ausser Wiederausfuhr mit Nachweis).
2. Montage im Ausland nicht pauschal `export`: Nebenleistung → `export`; Werklieferung → «Lieferung im Ausland»
   (Ziffer 221) mit Ort, dazu Ausfuhrnachweis für das Material (MWST-Info 06 Ziff. 2.3, 3.1, 3.3).
3. Stornogebühr: Pflichtwahl Entgelt (mit Code) oder Schadenersatz nach AGB/Reugeld (ohne MWST).
4. Rückzahlung einer Quittung: Papier «Gutschrift zur Quittung …» mit Steuer je Satz.
5. Geschenk: Muster und Werbegeschenke zählen nicht; Bemessung = Vorsteuer auf den Einstand (+33 % bei
   Selbstgemachtem, MWSTV 69), nicht der Zollwert; Aufgabe «prüfen».
6. Kurs: «ESTV-Monatsmittelkurs gültig für MM.JJJJ», Aufgabe ab dem 25. des Vormonats, Netto CHF je Satz,
   «MWST in CHF» freiwillig, dieselbe Methode für die Vorsteuer, Bankkurs nie für die MWST.
7. G9: Kurs der Rechnung als erlaubte Ausnahme dokumentieren, auch für Ausbuchungen.
8. Ausfuhrnachweis: Originaldatei, nie durch Scan ablösen; Nummer und Datum der Ausfuhr speichern.
9. «MWST-Info 22 Ausfuhr» gibt es nicht – massgebend MWST-Info 04 Ziff. 8.2 und MWST-Info 06.

Offen für eine finale Runde: Einordnung Service/Reparatur/Prüfung/Aufbau; Montage DE/AT (mit deutschem Recht);
Stornogebühr in den AGB; Form der Schlussrechnung (U7); Steuer bei fehlendem Ausfuhrnachweis; Kursmethode 2027
und Rundung; Geschenke über 500.

## 4. UX Abschnitt «Geld»

13 Blöcke ohne Gruppen, Handlungen an vier Stellen, zwei rote Knöpfe gleichzeitig, dieselbe Nummer dreimal,
«Rechnung ✓» über offenem Geld, Positionen als Wand (drei Positionen 2'656 px), gesperrte Knöpfe späterer Stufen.
Entwurf: Stand → Als Nächstes (+ Weitere) → Zeitlinie → Positionen → Bedingungen.
