# Testanleitung E13 «Schluss als Tor» (Dev)

Nur auf https://inexxio-dev.web.app. Baut auf E9 (Stück), E10a (Schritte), E11 (Prüfen) und E12 (Womit) auf.

Du brauchst:
- **A** (du, Admin) mit den Fähigkeiten «Bauen», «Büro», «Lager», «Konstruieren», «Schweissen»;
- **B**, eine zweite Person des Personals mit «Schweissen» (für den Nachweis);
- den Artikel **«Konsole»** mit freigegebener Fassung, Rückverfolgung «Einzeln»;
- einen Kunden (Person).

## A. Schluss in der Vorlage
1. Neue Vorlage «Konsole fertigen», Start **«Neue Stücke»**, Verrechnung **«Rechnung am Schluss»**, ein Schritt
   «Schweissen», Wer «Schweissen», «Immer», ein Prüfpunkt «Naht i. O.?» Ja/Nein, Gut ist «Ja», wer es macht.
2. Unter den Schritten: **«Schluss»** – nichts gewählt → «Fassung 1 freigeben».
   - Erwartet: abgewiesen, der Satz steht unter «Schluss».
3. «Zum Kunden» wählen, Papiere **«Prüfprotokoll»** und **«Konformitätserklärung»** → freigeben.
   - Erwartet: «Fassung 1» gilt.
4. Mit Start «Ohne Stück» ist «Schluss» gar nicht da.

## B. Konformität am Artikel
1. Artikel «Konsole» → Entwurf → Feld **«Konformität»**: «Maschinenrichtlinie 2006/42/EG», neue Zeile «EN 1090-2»
   → nächste Fassung freigeben.
   - Erwartet: die neue Fassung gilt (ggf. mit der zweiten Person, wie in E8).

## C. Schluss am Auftrag (T6, T5)
1. Auftrag nach «Konsole fertigen» für den Kunden, 1 Stück «Konsole».
2. Abschnitt **«Schluss»** (unter «Schritte»).
   - Erwartet: das Stück mit dem Satz, warum es noch nicht hinausgeht («Schweissen» ist noch offen).
3. «Schweissen erledigen» mit «Naht i. O.?» = **Nein** → das Stück ist gesperrt (E11).
   - Erwartet im Schluss: «gesperrt», als Ziel nur **«Bleibt bei uns»**.
4. Im Abschnitt «Schritte» das Erledigen zurücknehmen (mit Grund), Sperre am Stück aufheben (mit Grund), dann
   «Schweissen erledigen» mit **Ja**.
   - Erwartet im Schluss: «Abschliessen: Zum Kunden» – aber erst nach den Papieren (D).

## D. Papiere (R48, R43)
1. «Abschliessen» → das Stück scannen (oder «Ohne Scan» mit Grund).
   - Erwartet: abgewiesen «Das Prüfprotokoll mit dem Stück … fehlt – «Prüfprotokoll erstellen»».
2. Unten «Prüfprotokoll erstellen».
   - Erwartet: «Prüfprotokoll 1 | 1 Stück» mit Nummer; das Papier zeigt den Prüfpunkt und die Antwort.
3. Wieder «Abschliessen».
   - Erwartet: abgewiesen «Die Konformitätserklärung des Stücks … fehlt».
4. Am Stück «Konformitätserklärung erstellen».
   - Erwartet: Etikett «KE wartet auf Unterschrift», das Papier mit Hersteller, Artikel «Nr-n», Stücknummer, den
     beiden Richtlinien und einem Block für dich (niemand hinterlegt = der Admin).
5. Das Dokument öffnen → «Unterschreiben». Zurück am Auftrag: «KE unterschrieben».
6. «Abschliessen».
   - Erwartet: das Stück «Zum Kunden | <heute>»; darunter «Lieferschein erstellen».
7. «Lieferschein erstellen».
   - Erwartet: «Lieferschein 1 | 1 Stück»; das Papier nennt die Stücknummer. Der Knopf ist danach weg.

## E. Zurücknehmen
1. Am abgeschlossenen Stück «Zurücknehmen» ohne Grund → der Knopf bleibt gesperrt.
2. Mit Grund «falsch gebucht» → das Stück ist wieder im Auftrag; danach wieder abschliessen.

## F. Position mit Stück (S3, R62, T7)
1. Abschnitt «Geld» → «+ Position», Ware «Konsole», Menge 1, Preis 1200 → Hinzufügen; die Position anklicken.
   - Erwartet: Zeile **«Stücke»** mit «+ <Stücknummer>» (geliefert, auf keiner Position).
2. Den Vorschlag anklicken → das Stück steht an der Position (mit ✕); in der Zeile «| 1 Stück».
3. Schlussrechnung (Vorschau) → das Papier nennt die Stücknummer an der Position.
4. Gegenprobe: das Stück an der Position mit ✕ wegnehmen, Eigentum «an den Kunden» → Schlussrechnung stellen.
   - Erwartet: angehalten mit dem Satz, dass das gelieferte Stück auf keiner Position steht.

## G. Garantie am Stück
1. Das Stück öffnen.
   - Erwartet: **«Geliefert»** (heute), **«Gewährleistung bis»** und, wenn der Artikel eine Garantie hat, **«Garantie
     bis»**.
2. Neuer Auftrag (Rechnung am Schluss) für denselben Kunden, Position Arbeit «Reparatur» → «Garantiefall» → das
   Stück wählen.
   - Erwartet: in der Zeile «| Garantiefall <Nr>».
3. An der eigenen Gesellschaft, Abschnitt **«Garantiefälle»**, Jahr 2026: der Auftrag mit dem Stück und den Stunden.

## H. Nachweis einer Fähigkeit (R47)
1. Eigene Gesellschaft → **«Nachweise und Konformität»**: «Schweissen» wählen, Art «Schweisszeugnis» → Hinzufügen.
2. B hat kein Schweisszeugnis.
   - Erwartet: in «Jetzt» bzw. «zu tun» von B erscheint der Schritt «Schweissen» eines neuen Auftrags **nicht**.
3. Ein Dokument «Schweisszeugnis» an B ablegen, am Dokument **«Gültig bis»** z. B. 31.12.2027.
   - Erwartet: B sieht die Aufgabe wieder.
4. «Gültig bis» auf gestern setzen; B erledigt «Schweissen» trotzdem (Schritt direkt am Auftrag).
   - Erwartet: im Schluss **«Ohne Nachweis gemacht»** mit B; «Abschliessen» hält mit einem Satz.
5. Als B «Bestätigen» → abgewiesen («Nie bestätigt, wer es machte …»). Als A mit Grund «Zeugnis liegt vor,
   verlängert» → bestätigt; der Schluss geht weiter.

## I. Unterzeichner der KE
1. «Nachweise und Konformität» → «Unterschreibt die Konformitätserklärung»: B wählen.
2. Neue KE (C–D an einem neuen Auftrag).
   - Erwartet: der Block auf dem Papier ist für B; du kannst nicht unterschreiben.

## J. Verkauf ab Lager mit «Abteilen»
1. Ein freies Stück mit Inhalt grösser 1 (z. B. «Flachstahl 40×8», 6 m) öffnen → Abschnitt **«Abteilen»**, Menge 2.
   - Erwartet: «Abgeteilt als <neue Nr>»; das alte zeigt Rest 4 m, das neue 2 m am selben Ort, gleiches Los.
2. Menge 4 (= der Rest) → abgewiesen am Feld «Menge».
3. Vorlage «Verkauf ab Lager»: Start «Vorhandene Stücke», keine Schritte, Schluss «Zum Kunden», Rechnung am Schluss.
   Auftrag dazu, das neue Stück greifen, «Abschliessen», Position mit dem Stück, Rechnung.

## K. Fassung beim Scan (T10)
1. Am Artikel «Konsole» eine neue Fassung mit «Ja, passt überall» und Vorfassung **«gesperrt»** freigeben.
2. Ein Stück der alten Fassung in einem Auftrag greifen.
   - Erwartet: abgewiesen mit dem Satz, welche Fassung gilt, und wo ein freies Stück davon liegt.
