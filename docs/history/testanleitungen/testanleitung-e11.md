# Testanleitung E11 «Prüfen» (Dev)

Nur auf https://inexxio-dev.web.app. Baut auf E10a auf (`docs/history/testanleitungen/testanleitung-e10.md`): Vorlage mit Schritten, Auftrag
mit Stücken, «Nehmen».

Du brauchst:
- **A** (du, Admin) mit den Fähigkeiten «Schweissen», «Bauen», «Konstruieren»;
- **B** im Personal mit der Fähigkeit «Schweissen» (zweites Gerät oder privates Fenster);
- **C** im Personal mit nur «Bauen» – für die Gegenprobe der zweiten Person;
- den Artikel «Seilwinde» (Rückverfolgung «Einzeln») und einen Artikel mit Rückverfolgung **«Los»** (hier «Schraube
  M12 Los»), je mit einer freigegebenen Fassung und freien Stücken.

## A. Prüfpunkte an der Vorlage
1. Neue Vorlage «Träger schweissen», Start «Vorhandene Stücke».
2. «+ Schritt» → «Schweissen», Wer «Schweissen», «Immer». Darunter «+ Prüfpunkt»:
   - Frage «Naht i. O.?», Antwort «Ja/Nein», «Gut ist» **Ja**, «Wer prüft?» «Wer es macht», «Wenn nicht gut»
     **Nacharbeiten**, «Höchstens so oft» 1.
   - zweiter Prüfpunkt: «Spaltmass», «Zahl», Soll 2, Toleranz − 0.5, + 0.5, Einheit mm, «Wer prüft?» **«Jemand
     anderes»**, «Am Foto erlaubt», «Wenn nicht gut» **Sperren**, «Werte bei einem Los» 3.
3. «+ Schritt» → «Malen», Wer «Bauen», «Immer», ohne Prüfpunkt.
4. Beim ersten Prüfpunkt die Frage leeren → «Fassung 1 freigeben».
   - Erwartet: abgewiesen, der Satz steht **an der Frage** des Prüfpunkts.
5. Frage wieder eintragen → freigeben.
   - Erwartet: «Fassung 1» mit Etikett **«gilt»**.

## B. Erledigen mit Antworten
1. Auftrag nach «Träger schweissen», eine Seilwinde greifen. Abschnitt «Schritte»: unter «1. Schweissen» die Liste
   «Prüfpunkte» mit Soll und wer prüft.
2. Als **B**: «Nehmen», dann «Schweissen erledigen» → Stück scannen (oder «Ohne Scan» mit Grund).
   - Erwartet: nicht sofort erledigt – es erscheint die Eingabe **«Naht i. O.? | Soll Ja»** mit Ja · Nein.
3. Ohne Antwort «Erledigen».
   - Erwartet: abgewiesen «… ist noch nicht beantwortet – jeder Prüfpunkt ist Pflicht (R31)».
4. **Nein** wählen → «Erledigen».
   - Erwartet: Das Stück zeigt bei Schritt 1 **«Nacharbeit»** mit «Nacharbeit 1 von 1» (gelb); im Protokoll die
     Antwort «Naht i. O.? | Nein | Soll Ja | nicht gut | B» in Rot.
5. Noch einmal erledigen, **Nein**.
   - Erwartet: Das Stück ist **gesperrt** (rotes Etikett), am Stück selbst «gesperrt» mit Grund (T4).
6. Mit einem neuen Auftrag und Stück: **Ja** → «Erledigen».
   - Erwartet: Schritt 1 **«wartet auf Prüfung»**, Schritt 2 «wartet»; am Schritt 1 eine Aufgabe «Prüfen».

## C. Die zweite Person (T3)
1. Als **B** (hat es gemacht) den Auftrag öffnen.
   - Erwartet: kein «Prüfen» am Stück, sondern «prüft jemand anderes» (Hover: warum). Im Feed bietet sich B die
     Aufgabe «Prüfen» nicht an.
2. Als **C** (nur «Bauen»).
   - Erwartet: ebenfalls kein «Prüfen» – keine Fähigkeit des Schritts.
3. Als **A**: «Prüfen» → «Spaltmass» 2.2 eingeben → «Geprüft».
   - Erwartet: Schritt 1 «erledigt», Schritt 2 «ist dran». Im Protokoll «Spaltmass | 2.2 | Soll 2 mm −0.5 +0.5 | gut |
     zweite Person | A».
4. Variante: «Foto» → ein Bild wählen, «Am Foto geprüft, nicht vor Ort» anhaken → «Geprüft».
   - Erwartet: angenommen, im Protokoll «am Foto» und «Foto <Nr>»; das Foto ist ein Dokument am Auftrag.
5. Variante: ein Artikel **sicherheitsrelevant** → «Am Foto geprüft» → abgewiesen mit «sicherheitsrelevant».

## D. Los mit Stichprobe
1. Auftrag nach «Träger schweissen» mit einem Stück **«Schraube M12 Los»**, Schritt 1 mit Ja erledigen.
2. Als A «Prüfen».
   - Erwartet: **drei** Felder «Wert 1 · 2 · 3».
3. 2.0, 2.1, 2.9 → «Geprüft».
   - Erwartet: «nicht gut» (ein Wert ausserhalb), das Stück **gesperrt**.

## E. Vor der Prüfung gemacht (R34)
1. Neuer Auftrag, Schritt 1 als B mit Ja erledigen (wartet auf Prüfung).
2. Als C «Malen erledigen» an demselben Stück.
   - Erwartet: angenommen; unter «Abweichungen» «vor der Prüfung gemacht | 2. Malen | C». Der Auftrag ist erst fertig,
     wenn A geprüft hat.

## F. Berichtigen (R30)
1. Im Protokoll an einer Antwort «Berichtigen» → neuen Wert, Grund leer.
   - Erwartet: «Berichtigen» gesperrt, solange der Grund fehlt.
2. Grund «Falsch abgelesen» → «Berichtigen».
   - Erwartet: Die alte Antwort durchgestrichen, die neue darunter mit «Berichtigt: Falsch abgelesen».

## G. Weglassen und «nicht nötig» (R36, R37, T8)
1. Am Prüfpunkt «Naht i. O.?» eines offenen Schritts «Weglassen» → Grund «Kunde verzichtet» → «Weglassen» (als B).
   - Erwartet: «Weglassen wartet auf Bestätigung»; erledigen verlangt die Antwort weiterhin. Unter «Abweichungen» die
     Zeile ohne «Bestätigen» für B (der Satz des Servers).
2. Als A «Bestätigen».
   - Erwartet: der Prüfpunkt durchgestrichen; erledigen geht ohne diese Antwort.
3. Eine Vorlage mit einem «Manchmal»-Schritt mit Prüfpunkt: als B «Nicht nötig» mit Grund.
   - Erwartet: «wartet auf Bestätigung»; als B kein «Bestätigen», als A schon → danach «nicht nötig».

## H. Anders gemacht und «Verrechnen?» (R38)
1. Unter «Abweichungen» «Anders gemacht» → Woran «1. Schweissen», Grund «Zusätzliche Verstärkung», «Kostet es den
   Kunden etwas?» **«Ja, mit Geld»** → «Festhalten».
   - Erwartet: die Zeile mit «mit Geld» und **«Verrechnen?»**; im Feed eine Aufgabe für das Büro.
2. «Verrechnen?» → Arbeit, 2 h, Preis 0 → «Als Kulanz festhalten».
   - Erwartet: Abschnitt «Geld» → Positionen: eine Zeile mit Preis 0 (Kulanz); «Verrechnen?» ist weg, ein zweites Mal
     geht nicht.

## I. Fassung mit geänderter Prüfung (T9)
1. An «Träger schweissen» den Prüfpunkt «Naht i. O.?» in «Naht dicht?» ändern → «Fassung 2 freigeben» (als A).
   - Erwartet: Fassung 2 **«wartet auf Bestätigung»**, Fassung 1 **«gilt»**; als A kein «Bestätigen» («wartet auf die
     zweite Person», Hover: wer freigab, bestätigt nie). Ein neuer Auftrag läuft nach Fassung 1.
2. Eine Fassung nur mit anderem Namen eines Schritts → freigeben.
   - Erwartet: gilt sofort (keine Prüfung geändert).
3. Als eine Person mit «Konstruieren» (nicht A) «Bestätigen».
   - Erwartet: Fassung 2 «gilt», Fassung 1 «abgelöst».

## J. Neuere Fassung am laufenden Auftrag (R24)
1. Einen Auftrag nach Fassung 1 öffnen, an dem **noch nichts erledigt** ist.
   - Erwartet: oben im Abschnitt «Schritte» «Neue Fassung <Nr>-2 … – dieser Auftrag läuft nach <Nr>-1», Grund, «die
     Prüfungen sind anders», «Übernehmen» und «Bisherige behalten».
2. «Übernehmen».
   - Erwartet: die Prüfpunkte der neuen Fassung stehen am Schritt; unter «Abweichungen» «neue Fassung übernommen».
3. An einem Auftrag, an dem schon etwas erledigt ist: kein «Übernehmen» (der Satz des Servers), «Bisherige behalten»
   nur mit Grund.

## Was nicht geht (Grenzen)
- Am **Artikel** gibt es noch keine Aufgabe «Bestätigen» (die Vorlage hat sie).
- Ein Abschnitt «Prüfungen» am Stück fehlt – die Antworten stehen im Protokoll des Auftrags.
- Die zweite Person von aussen (per Link) gibt es nicht.
