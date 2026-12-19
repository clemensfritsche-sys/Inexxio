# r13 – Bau: neues Vorlagen-Modell, Schlösser, Lernpfad

Klickprototyp `erp-proto2.html` (gebaut aus `r10build/`, `python3 build.py`). Repo nicht berührt.

## Was gebaut ist

- **Vorlage = Start · Schritte · Schluss** (`vorlage.js`)
  - Es gibt keine Schritt-Typen.
  - **Start:** woher die Stücke kommen und das Geld vorher (nein · Offerte/Zusage · Anzahlung %).
  - **Schritt:** Was · Wer (sieben Fähigkeiten) · Prüfpunkte · Womit · Wo · immer/manchmal · Unterlagen.
  - **Prüfpunkt:** Ja/Nein · Zahl · Text · Foto · Unterschrift.
    - Ein Soll ist Pflicht (ohne Soll nie «nicht gut»).
    - «Wer prüft?»: wer es macht oder eine zweite Person.
    - «Wenn nicht gut?»: nacharbeiten ≤ n×, dann sperren, oder gleich sperren.
  - **Schluss:** gilt für jedes Stück.
    - gut → Lager/Kunde.
    - gesperrt → bleibt/zurück.
    - Papiere: Lieferschein · Prüfprotokoll · CE.
    - Die Rechnung kommt am Schluss.
  - **Bedienung:** Segmente statt `<select>`. Freigeben geht mit einem Satz «warum»; die Fassungen bleiben erhalten. Laufende Aufträge behalten ihre Kopie und bekommen einen Vorschlag.
- **Auftrag und Ausführung** (`prozess.js`, `arbeit.js`, `app.js`, `ui3.js`)
  - Das Verb ist «‹Schritt› erledigen» (V14).
  - Erfasst wird je Stück.
  - Nacharbeit und Sperre sind abgeleitet; der Ausgang auch (V4: erfüllt · teilweise).
  - Eine zweite Person bestätigt.
  - «nicht nötig» setzen Büro und die Person am Schritt, mit Name und Grund. Fallen dadurch Prüfpunkte weg, bestätigt eine zweite Person. Zurücknehmen geht bis zum Schluss.
  - «trotzdem weiter» wird als Abweichung mit Namen festgehalten; der Schluss hält bis zur Prüfung.
  - Offerte, Anzahlung, Rechnung und Mahnung erscheinen nur im Start und im Schluss.
- **Schlösser:** jedes Tor zeigt am Datensatz ein Schloss `.ex-lock` mit **einem Satz** und **der Person bzw. dem Datensatz, der es löst** (klickbar). Eine Liste findet und öffnet nur; gehandelt wird am Datensatz.
- **Lernpfad** (`lern.js`)
  - 8 Lektionen, je ein Satz und «Zeig mir»: Start · Geld · Schritt · Prüfpunkt · Wer prüft? · Wenn nicht gut? · Manchmal · Schluss.
  - Einstieg über die Vorlagen-Liste und die Suche.
  - Er endet mit **«Stücke laufen lassen»**: die echte Engine auf einem Übungsauftrag mit 4 Stücken:
    - A gut;
    - B gut nach Nacharbeit;
    - C gesperrt (nicht geliefert, nicht verrechnet);
    - D wartet bei «Papiere fehlen».
  - Der Lauf hat 11 Schritte, jeder sagt einen Satz.
- **Karte «Was das System für dich prüft»:** über die Lernpfad-Einstiege und die Suche. Jede Regel steht mit einem Satz und einem «Zeig mir» da.
  - **«Tor» ist nur ein Code-Wort** (`TORE` in `prozess.js`). Nach V12 erscheint es nie in der Oberfläche.
- **Konstanten oben in `prozess.js`:**
  - `ZWEITE_WARTET_JE_STUECK`
  - `NICHT_NOETIG_DURCH` = Büro + am Schritt
  - `FAEHIGKEITEN` = Büro · Lager · Bauen · Schweissen · Elektrik · Konstruieren · Kranprüfung
  - `TORE` (je Tor abschaltbar)

## Die Tore (Code-Schlüssel → Satz in der Oberfläche)

| Schlüssel | Satz | Wo es sichtbar wirkt | Gelöst durch |
|---|---|---|---|
| freigabe | Eine Vorlage mit Lücken lässt sich nicht freigeben. | Schloss im Editor, «Freigeben» gesperrt | Lücke füllen (Klick aufs Schloss springt hin) |
| geld | Steht im Start Geld vorher, beginnt die Arbeit erst mit Zusage bzw. Anzahlung. | Lauf 0, Auftrag | Kunde sagt zu / Anzahlung |
| zweite | Prüft eine zweite Person, wartet das Stück – nie prüft, wer es gemacht hat. | Lauf 3, 5; Auftrag: Schluss hält nach «weiter» | zweite Person bestätigt |
| nacharbeit | Nicht gut → nacharbeiten; nach dem letzten erlaubten Mal gesperrt. | Lauf 4, 6 | Nacharbeit gut, sonst Sperre |
| gesperrt | Ein gesperrtes Stück geht nicht als geliefert hinaus und wird nicht verrechnet. | Lauf 7–9 | Schluss «gesperrt → zurück», nicht in der Rechnung |
| papiere | Hinaus erst, wenn Prüfpunkte erfüllt und Papiere da sind. | Lauf 7 (Stück D) | Papiere erstellen |
| rechnung | Die Rechnung kommt erst am Schluss – nur für gute Stücke. | Lauf 1–8, Beleg «hold» | Schluss erreicht |
| manchmal | «manchmal» auslassen → warum und mit Namen; fallen Prüfpunkte weg, bestätigt eine zweite Person. | Vermerk im Lauf; Auftrag weist «ohne Grund» ab | Grund + zweite Person |
| fassung2 | Wer eine Prüfung ändert, braucht eine zweite Person – bis dahin gilt die alte Fassung. | Schloss an der Vorlage nach «Freigeben» | zweite Person bestätigt → Fassung gilt |

## Tests (alle grün, d = 1280 px, m = 390 px)

| Test | Ergebnis |
|---|---|
| test1 d/m | Tour bis Ende (Ausgang teilweise, Fassung 4) |
| test2 d/m | ganze Geschichte, Endstand `{closed, teilweise, bezahlt, verrechnet 2, f 4}` |
| test3 d/m | 71 Datensätze, keine Fehler |
| test4 d/m | Editor `{f:2, gilt, n:5, sel:0}` |
| test5 d/m | Fassungen 1 gesperrt · 2/3 aufbrauchen · 4 gilt, neuer Auftrag 100000701 |
| test6 d/m | Lernpfad und alle 9 Tore: jedes **wirkt sichtbar und wird gelöst**, 0 Fehler |
| r12feed/check.js | d/m 0 Verstösse, 0 Fehler |
| r12feed/scanflow.js | d/m keine Fehler |
| smoke13 / shots13 | ok |

- In jeder Ansicht gilt: keine JS-Fehler, scrollWidth = Breite, 0 `<select>`, höchstens ein sichtbarer roter Knopf (geprüft mit `elementFromPoint`).
- Die Screenshots liegen in `r13/`.
- **Gegenprobe:** `python3 build.py --tor-aus <k>` und dann `node test6.js d ../erp-proto2-gegen-<k>.html`. Für **alle 9 Tore schlägt test6 fehl** (exit 1), z. B. «Karte fassung2: wirkt nicht sichtbar», «GATE gesperrt: verrechnet 4» und «GATE manchmal: «nicht nötig» ohne Grund angelegt».
- Dabei gefunden und behoben: Die Demo für fassung2 setzte den Wartezustand vorher direkt, sodass die Gegenprobe nicht anschlug. Jetzt geht sie den echten Weg über «Freigeben».

## Ehrliche Schwächen

- Der «manchmal»-Schritt `kennzeichnen` in den Seed-Daten ist eine Test-Vorrichtung. Ein echtes Seed-Beispiel für «nicht nötig mit wegfallenden Prüfpunkten → zweite Person» gibt es nicht; test6 F baut es sich.
- Ist die Übungsvorlage des Lernenden unvollständig, läuft «Stücke laufen lassen» mit der Musterfassung. Das sagt der Lauf, aber es ist nicht «deine» Vorlage.
- Tour (test1) und Lauf treiben die Engine teils direkt (Zeitsprünge, Kundenzusage, Zahlung) statt über Klicks des Kunden.
- `r12feed/check.js` kennt die neue Tür `toreOpen` nicht in seiner DOORS-Liste. Das stört keine seiner Abfragen, prüft sie aber auch nicht.
- test5 fängt keine Konsolenfehler ab; das decken test3 und smoke ab.
- Die Lektionen sind auf einen Satz geprüft, aber nur mit einer Regex auf Satzgrenzen.
- Die Fähigkeiten sind nur ein Filter für «Wer?». Wer sie hat, ist fest im Seed hinterlegt; ein Editor dafür fehlt.
- Inventur ist als Vorlage angelegt, aber nur grob (kein Zählen gegen den Bestand).
