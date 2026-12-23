# Testanleitung E14 «Termine, Fristen, Kosten» (Dev)

Nur auf https://inexxio-dev.web.app. Baut auf E9 bis E13 auf.

Du brauchst: dich als Admin mit «Büro», «Bauen», «Lager», «Kranprüfung»; eine zweite Person **B** im Personal; einen
Kunden; ein Betriebsmittel **«Presse»** mit einem Stück, das uns gehört.

## A. Termin am Schritt und die Woche
1. Auftrag mit einem Schritt öffnen → am Schritt das Kalender-Symbol → Tag morgen, Person B → speichern.
   - Erwartet: «Termin <Tag> | B» am Schritt.
2. Zweiter Auftrag, Schritt am selben Tag, auch B.
3. Nichts geöffnet lassen («Jetzt») → **«Woche»**.
   - Erwartet: beide Schritte am Tag, bei beiden «B: doppelt belegt». Nichts ist gesperrt.
4. Für B an diesem Tag eine Absenz erfassen → Erwartet: Warnung «abwesend», **ohne Grund**.
5. Termin entfernen → der Schritt ist aus der Woche weg.

## B. «Fertig bis» vorbei
1. Am Auftrag «Fertig bis» auf gestern setzen → Erwartet: rotes Zeichen am Feld, Aufgabe im Feed.
2. Neues Datum → die Aufgabe ist weg.

## C. Gehört zu
1. Auftrag 2 → Stammdaten → «Gehört zu» = Auftrag 1. Erwartet: an Auftrag 1 der Abschnitt «Gehört dazu».
2. An Auftrag 1 «Gehört zu» = Auftrag 2 → Erwartet: abgewiesen mit einem Satz (Kreis).

## D. Fristen
1. Vorlage «Jahresprüfung»: Start «Vorhandene Stücke», ein Schritt «Prüfen» mit Prüfpunkt Zahl «Betriebsstunden»,
   **«Zählerstand»** gewählt.
2. Artikel «Presse» → Stammdaten: Prüfintervall 12 Monate, «Frist melden» 30, «Vorlage für «Starten»» = «Jahresprüfung».
3. Dokument «Prüfprotokoll» am Stück ablegen, «Gültig bis» in 10 Tagen.
   - Erwartet: am Stück «Fristen», «fällig», rotes Zeichen; darunter «Heute geprüft, gilt bis …».
4. **«Starten»** → Erwartet: neuer Auftrag mit Vorlage, Stück und dir vorbelegt. «Anlegen» → die Frist heisst «läuft».
5. Neues Prüfprotokoll mit «Gültig bis» in einem Jahr ablegen → die Aufgabe bleibt weg, die Frist ist «gültig».
6. An einer anderen fälligen Frist «Nicht mehr erinnern» mit Grund → keine Aufgabe mehr; neues Datum → wieder da.

## E. Ausbau
1. Vorlage «Ausbau» mit Start **«Aus einem Stück»**.
2. Auftrag danach, Gerät = ein Stück, in dem Material steckt (E12) → ankreuzen, was herauskommt → «Anlegen».
   - Erwartet: ein ganzes Stück mit seiner alten Nummer, ein Teil einer Menge mit einer neuen; beides im Auftrag.
3. Am Gerät im Abschnitt «Verbaut»: «Ausgebaut»; am Teil «Ausgebaut aus».
4. Mit «+» ein Teil, das nie erfasst wurde: Artikel und Anzahl → neues Stück «Ohne Preis».

## F. Anlage am Stück (nur Admin)
1. Stück der «Presse» → **«Anlage»** → «+»: Klasse «Maschine, Apparat», in Betrieb 01.12.2026, Wert 48000 → Eintragen.
   - Erwartet: Satz 15 %, Abschreibung im Monat CHF 600.00.
2. Satz 16 → abgewiesen. Satz 10 ohne Grund → abgewiesen, mit Grund angenommen («Berichtigen»).
3. An der Gesellschaft → **«Anlagen»**: die Presse mit Buchwert; der Stichtag lässt sich ändern.
4. «Abgang eintragen» mit Erlös → Gewinn oder Verlust.

## G. Kosten und Jahr (nur Admin)
1. Auftrag mit Position, Material und gestempelter Zeit → **«Kosten»**: Preis, Material, Fremdleistungen, Arbeit, «Bleibt».
   - Erwartet: Fehlt etwas (ein Stück ohne Preis, noch keine Lohnabrechnung), steht es als Satz da.
2. Gesellschaft → **«Jahr»**: Umsatz bis «Bleibt», dazu Stunden an Aufträgen und ohne.
3. Als B anmelden → weder «Kosten» noch «Jahr», «Anlagen», «Anlage» sind zu sehen.
