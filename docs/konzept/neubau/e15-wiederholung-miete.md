# E15 – Wiederholung: Lieferabo und Miete (Soll)

Stand 22.12.2026, gebaut. Grundlage: Zielbild Fassung 9 (6.5, 6.6, R73–R76), Bauplan E15.

## 1 Entscheide des Inhabers (22.12.2026)
1. Umfang: Lieferabo, Wartungsvertrag **und** Miete.
2. Die Rechnung jeder Periode gibt ein Mensch frei; nie automatisch.
3. Vorlaufzeit: aus den wirklichen Läufen gemessen, kein Feld zum Pflegen. Keine Kapazitätsplanung.
4. Knopf «Bestellt» mit Menge an der Meldung «Ware fehlt»; daraus lernt das ERP die Lieferzeit.
5. Miete: **der Auftrag mit seiner Wiederholung ist der Mietvertrag** und kennt das vermietete Gerät.
   Kein Miet-Artikel, kein Vertrags-Stück, keine zweite Vorlage (Zielbild 6.6 ist nachgezogen).

## 2 Die Kette
- Der Auftrag, an dem «Wiederholen» beginnt, ist die **Wurzel**: er deckt den ersten Termin selbst ab. Je weiterem
  Termin entsteht genau ein Auftrag (eindeutig je Wurzel und Termin, R74), mit Positionen und Bedingungen der Wurzel.
- Takt: wöchentlich · monatlich · vierteljährlich · halbjährlich · jährlich, immer vom ersten Termin aus gerechnet.
- Beginnen vor der Zusage: die Offerte nennt die Wiederholung, **die Zusage der Wurzel trägt die Kette**.
- Kündigen zum Datum (R76) mit Grund; was angelegt ist, bleibt. Auslassen eines Termins mit Grund.

- Auch ohne Rechnung und Position (eigene Arbeit). Jeder Termin ist geschuldet: ein offener Auftrag hält den nächsten nicht
  auf, abgesagt wird mit Grund (Inhaber 28.12.2026).

## 3 Wann entsteht der nächste Auftrag
- Z = zweitlängster der letzten 8 Läufe, bei ein bis zwei Läufen der längste.
- Lauf = Arbeitstage vom ersten «Nehmen» (sonst erstem «erledigt») bis zum letzten Schluss, beide Tage zählen.
  Nie ab dem Anlegen, sonst schaukelt es sich auf.
- S = der (Z + Reserve)-te Arbeitstag vor dem Termin, nie vor dem Termin des Vorgängers.
- Arbeitstag: Mo–Fr ohne Feiertag, an dem jede nötige Fähigkeit da ist.
- Ohne Lauf: S = 30 Tage vor dem Termin, nie vor dem Termin des Vorgängers (Inhaber 28.12.2026). Ohne Schritte und Stücke: S = Termin.
- **Reserve = 5 Arbeitstage** (`domain/loop.RESERVE`). Herkunft: Vorschlag aus der Frage an den Inhaber, von ihm so
  bestätigt. Die Expertenrunde hatte **keine** Reserve vorgesehen.
- Fehlt Ware, wartet der Auftrag; «Jetzt anlegen» geht immer. Nach einem Halt entsteht nichts von selbst nach: die
  älteste verpasste Lieferung wird eine Aufgabe (nachliefern oder auslassen). Eine Miete holt jeden Monat nach.

## 4 Ware fehlt
- Bestand minus offener Bedarf laufender Aufträge plus Bestelltes; Termine aller Ketten nach Datum abziehen.
- Beim ersten Minus eine Aufgabe je Artikel (Büro): gekauft ab S minus Lieferzeit, selbst gebaut ab S minus Lauf.
- Ohne Erfahrung sofort, nur für den nächsten Termin.
- «Bestellt» mit Menge: die Meldung ruht bis zum erwarteten Eingang (ohne Erfahrung 30 Tage), dann heisst sie
  «müsste da sein». Der erste Eingang danach lehrt die Lieferzeit.

## 5 Miete
- Eine Position mit dem Steuercode **«Vermietung»** (Ware, Einheit «Monat», 8.1 %, nur Inland, Frist > 0) macht die
  Wiederholung zur Miete (R73). Es wiederholen sich nur diese Positionen; Transport und Inbetriebnahme waren einmal.
- Jeder weitere Zeitraum ist ein **eigener Auftrag ohne Schritte und Stücke**, der nur seine Rechnung trägt (Zeitraum
  vorbelegt, Verweis auf den Mietvertrag). Er entsteht am ersten Tag des Zeitraums.
- Das Gerät ist «vermietet», solange es zuletzt unter dem Mietvertrag (oder einem Auftrag, der zu ihm gehört) zum
  Kunden ging und noch dort ist – abgeleitet. Tausch = ein Auftrag mit «Gehört zu» dem Mietvertrag. Keine
  Gewährleistung: vermietet ist nicht verkauft.
- Ende nur am Ende eines Zeitraums; 14 Tage vorher die Aufgabe «Rückgabe».
- Mietkauf: ein gewöhnlicher Auftrag zum Restwert, 8.1 %, Eigentum «geht an die Partei».

## 6 Mahnung (R75)
Ab der 2. Mahnung fragt eine Aufgabe «weiter liefern?», bei Miete ab der 3. «Gerät zurückholen?». Nie selbsttätig; «Weiter
liefern» bzw. «Gerät bleibt» mit Grund gilt bis zur nächsten Mahnung.

## 7 Von Hand gerechnet
Termin 01.06.2027, Z = 3, Reserve 5: der achte Arbeitstag davor ist der **20.05.2027** (ohne Reserve 27.05.). Weitere Fälle stehen
in `backend/tests/test_e15_wiederholung.py`.

## 8 Grenzen (offen gesagt)
- Anstehende Arbeit wird nicht vorausgerechnet: es gibt keine geplanten Stunden je Schritt.
- Die Menge zählt nicht: zehn Stück gelten als so lang wie eines.
- Wer «Bestellt» vergisst, lehrt das ERP keine Lieferzeit. Selbst Gebautes wird nur eine Stufe tief betrachtet.
- Nicht gebaut: Kaution, Index, Miete ins Ausland, Anzahlung über eine Kette, «nach Anzahl», automatische Rechnung.
