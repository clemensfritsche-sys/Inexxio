# Prompts für Claude in Chrome – E9 E, E9 F, E10 B, E10 G (Dev)

Je Abschnitt ein Prompt zum Kopieren. **Erst laufen lassen, wenn die Korrektur der Stück-Suche auf Dev ist**
(sonst findet die Suche ein Stück nur mit der vollen 9-stelligen Nummer – genau der Fehler aus «Umlagern 00248 →
00250»). Jeder Prompt arbeitet nur auf https://inexxio-dev.web.app und schreibt ein Protokoll.

---

## Gemeinsamer Vorspann (gehört vor jeden Prompt)

```text
Du testest das ERP INEXXIO auf der TESTUMGEBUNG https://inexxio-dev.web.app/erp (Testdaten, nichts ist echt).
Niemals https://inexxio.com oder eine andere Umgebung öffnen. Ich bin angemeldet (Admin).

Regeln:
- Arbeite mit dem, was schon da ist, wenn es passt; sonst lege es neu an. Benenne alles, was du neu anlegst,
  mit dem Präfix «CT-» und dem heutigen Datum (z. B. «CT-21.12. Schraube M12»), damit man es wiederfindet.
- Nenne jeden Datensatz immer mit Nummer UND Name.
- Lies jeden Satz, den das ERP zeigt (Abweisungen am Feld, Hover ⓘ, Etiketten). Schreibe ihn wörtlich ab.
- Klicke nichts, was eine Mail an einen echten Menschen schickt: bei Papieren immer «Ohne Mail» bzw. nicht senden.
  Keine Zahlung mit Karte. Nichts im Bereich Lohn.
- Wenn ein Schritt nicht geht: 2 Versuche (anders angefasst, z. B. Nummer tippen statt kürzen), dann weiter
  und im Protokoll festhalten. Rate nie, wie etwas gemeint ist – beschreibe, was du siehst.
- Mach bei jedem «Erwartet» einen Screenshot, bei jeder Abweichung zusätzlich.

Am Ende ein Protokoll als Tabelle: Schritt | Was ich tat | Erwartet | Gesehen (wörtlich) | OK / ABWEICHUNG.
Darunter: (1) alle Abweichungen mit Nummer und Name der Datensätze, (2) alles, was dir sonst auffiel
(unklare Wörter, Knöpfe ohne Wirkung, Fehlermeldungen unten rechts «Nicht geladen …», lange Ladezeiten,
Darstellung am schmalen Fenster), (3) die Liste aller Datensätze, die du angelegt hast.
```

---

## E9 E – Vom Lieferanten mit Einstand

```text
[Vorspann einfügen]

Ziel: prüfen, ob ein Stück vom Lieferanten seinen Einstand aus der Lieferantenrechnung bekommt und eine Belegzeile
nie mehr Stücke hergibt, als sie zählt.

Vorbereiten:
A1. Einen Artikel suchen oder anlegen: «CT-<Datum> Schraube M12», Einheit «Stk», Rückverfolgung «Ohne»,
    Sicherheitsrelevant «Nein», Betriebsmittel «Nein», Reifegrad «Serie»; Fassung 1 freigeben (Grund «Test»).
A2. Einen Lieferanten bestimmen: eine Person ausserhalb des Personals, am besten mit Firma (suchen; sonst neue Person
    «CT-<Datum> Lieferant» mit E-Mail ct-lieferant@example.com anlegen).
A3. Einen Auftrag öffnen oder anlegen (beliebige Vorlage, Kunde beliebig). Notiere Nummer und Name.

Lieferantenrechnung:
E1. Im Auftrag Abschnitt «Ausgaben» → eine Lieferantenrechnung buchen. Sie braucht ein Dokument der Art
    «Lieferantenrechnung». Wenn dort schon ein abgelegtes Papier auf das Buchen wartet: nimm es. Sonst lege eins an
    über «Neues ablegen» → «Verfassen» (Art «Lieferantenrechnung», Name «CT Rechnung Schrauben») und gib es frei.
    Ein verfasstes Papier liest die KI nicht – das Buchen ist dann nicht vorbelegt; trag die Werte von Hand ein.
    Geht das nicht, STOPP für E1–E4 und protokolliere genau, woran es scheitert (Wortlaut, Screenshot).
E2. Buchen: Lieferant = A2, Nummer «CT-<Datum>-1», Datum heute, eine Position Art «Ware», Text «Schraube M12»,
    Menge 10, Einheit «Stk», Preis 6.00, Steuer wie angeboten (8.1 %), MWST wie gedruckt (4.86). Vorschau, dann buchen.
    Erwartet: Die Rechnung steht unter «Ausgaben» beim Lieferanten mit Betrag 64.86.

Eingang am Artikel:
E3. Artikel A1 → Abschnitt «Bestand» → «Eingang» → Woher «Vom Lieferanten», Lieferant = A2.
    Erwartet: Unter «Belegzeile» die Zeile «Rechnung <Nr> | Schraube M12 | noch 10 Stk».
E4. Diese Belegzeile, «Wie viele Stücke» 8 → «Eingang buchen».
    Erwartet: 8 neue Zeilen, je eigene Nummer, Einstand «CHF 6.00» (mit Bezugskosten am Auftrag etwas mehr).
    Öffne ein Stück: unter «Stück» Herkunft vom Lieferanten, Einstand, die Rechnung.
E5. Nochmals «Eingang», dieselbe Belegzeile, 3 Stücke.
    Erwartet: Abweisung am Feld «Wie viele Stücke»: «Auf dieser Belegzeile sind noch 2 Stk offen – nicht mehr.»
E6. Dieselbe Belegzeile mit 2 Stücken → buchen. Erwartet: geht; danach bietet «Eingang» die Zeile nicht mehr an.

Rückverfolgung Los:
E7. Einen Artikel «CT-<Datum> Draht» mit Rückverfolgung «Los» anlegen und Fassung 1 freigeben.
E8. «Eingang» → «Vom Lieferanten» ohne Los → buchen.
    Erwartet: Am Feld «Los / Charge-Nr.» ein Satz, dass das Los dazugehört; ohne abgelegtes Zeugnis ein Satz am Zeugnis.

Erkläre am Schluss in 3 Sätzen, wie du den Zusammenhang Lieferantenrechnung → Belegzeile → Stück → Einstand
verstanden hast, und wo dich die Oberfläche in die Irre geführt hat.
```

---

## E9 F – Sperren, im Auftrag greifen

```text
[Vorspann einfügen]

Ziel: Sperren, Greifen eines gesperrten Stücks mit Grund, nie in zwei laufenden Aufträgen, Loslassen.

Vorbereiten:
A1. Einen Artikel mit Rückverfolgung «Ohne» und mindestens 2 freien Stücken nehmen (z. B. «Schraube M12»); sonst
    am Artikel «Eingang» → «Gefunden», 2 Stücke, Grund «Anfangsbestand».
A2. Zwei laufende Aufträge bestimmen oder anlegen (Vorlage mit Start «Vorhandene Stücke» oder «Ohne Stück»).
    Notiere beide.

F1. Stück 1 öffnen → Grund «Gewinde beschädigt» → «Sperren».
    Erwartet: Etikett «gesperrt» (rot), «Gesperrt: Gewinde beschädigt»; am Artikel zählt es nicht mehr «frei bei uns».
F2. Auftrag 1 → Abschnitt «Stücke» → «Stück greifen» → in das Feld die LETZTEN 5 Ziffern der Nummer von Stück 1
    tippen (so wie sie im ERP kurz angezeigt wird). Erwartet: das Stück erscheint in der Liste. Wählen → «Greifen».
    Erwartet: Das Feld «Grund» erscheint mit dem Satz des Servers.
    (Erscheint es mit 5 Ziffern nicht: mit der vollen 9-stelligen Nummer probieren und BEIDES protokollieren.)
F3. Grund «Nachgeschnitten, geht» → «Greifen».
    Erwartet: Stück 1 steht im Auftrag «im Auftrag»; am Stück ist die Sperre aufgehoben.
F4. Auftrag 2 → «Stück greifen» → Stück 1.
    Erwartet: Abgewiesen – es steckt schon in Auftrag 1 (Satz wörtlich).
F5. Auftrag 2 → Stück 2 greifen (frei). Erwartet: geht ohne Grund.
F6. Auftrag 1 → bei Stück 1 «Loslassen». Erwartet: Stück 1 wieder «frei bei uns», am Artikel zählt es wieder frei.
F7. Auftrag 2 → Stück 1 greifen. Erwartet: geht jetzt.
F8. Aufräumen: Auftrag 2 → Stück 1 und Stück 2 loslassen.

Erkläre am Schluss in 3 Sätzen, was «greifen» und «loslassen» bewirken, so wie die Oberfläche es dir zeigte.
```

---

## E10 B – Auftrag mit vorhandenen Stücken (mit Schritten)

```text
[Vorspann einfügen]

Ziel: Ein Auftrag nach einer Vorlage mit Schritten; Stücke greifen; der Stand je Schritt und Stück; die Aufgabe am
Schritt mit «Nehmen» – und «Nehmen» NUR am Datensatz, nie im Feed oder unter «Jetzt».

Vorbereiten:
A1. Artikel mit Rückverfolgung «Einzeln», z. B. «Seilwinde», mit mindestens 2 freien Stücken. Fehlt er: Artikel
    «CT-<Datum> Seilwinde» anlegen (Einheit «Stk», Rückverfolgung «Einzeln», Sicherheitsrelevant «Nein»,
    Betriebsmittel «Nein», Reifegrad «Serie»), Fassung 1 freigeben, «Eingang» → «Gefunden», 2 Stücke,
    Grund «Anfangsbestand».
A2. Vorlage «Winde überholen» suchen. Fehlt sie: neue Vorlage «CT-<Datum> Winde überholen», Abschnitt «Ablauf»:
    Start «Vorhandene Stücke»; Schritte
      1 «Demontieren», Wer «Bauen», Wo «Bei uns», «Immer»;
      2 «Entrosten», Wer «Bauen», Wo «Bei uns», «Manchmal»;
      3 «Montieren», Wer «Bauen» und «Schweissen», Wo «Bei uns», «Immer».
    Verrechnung «Keine Rechnung» (damit T2 nichts sperrt). Fassung 1 freigeben, Grund «Test».
A3. Prüfe, dass ich (Admin) die Fähigkeit «Bauen» habe (eigener Personendatensatz → Stammdaten → «Fähigkeiten»);
    sonst nur protokollieren, nichts ändern.

B1. Neuer Auftrag nach A2, Kunde beliebig → «Anlegen». Notiere Nummer.
B2. Abschnitt «Stücke» → zwei Seilwinden greifen (Nummer tippen, letzte 5 Ziffern genügen).
    Erwartet: beide stehen «im Auftrag».
B3. Abschnitt «Schritte».
    Erwartet: «0 von 6 erledigt»; Schritt 1 «Demontieren» mit beiden Stücken «ist dran» (gelb), Schritte 2 und 3
    «später» (grau); am Schritt 1 das rote Zeichen der Aufgabe und daneben «Nehmen».
B4. Feed links (ohne Suche und Filter) und «Jetzt» (Datensatz schliessen, siehe unten).
    Erwartet: Die Aufgabe steht zuoberst als Zeile des Auftrags – OHNE Knopf «Nehmen». Unter «Jetzt» ebenfalls kein
    «Nehmen». (Hinweis: einen Datensatz schliesst man heute mit «←» bzw. indem man ein leeres Feld wählt – notiere,
    wie es dir gelang und ob es umständlich war.)
B5. Zurück im Auftrag → Schritt 1 «Nehmen». Erwartet: «Du bist dran.»
B6. «Demontieren erledigen» → «Ohne Scan» → Seilwinde 1, Grund leer → «Erledigen».
    Erwartet: abgewiesen am Feld «Grund». Dann Grund «Test ohne Kamera» → «Erledigen».
    Erwartet: Seilwinde 1 bei Schritt 1 «erledigt», bei Schritt 2 «ist dran»; Protokollzeile mit «Rückgängig».
B7. Innerhalb einer Minute «Rückgängig». Erwartet: Zeile durchgestrichen, Stück wieder «ist dran» bei Schritt 1.

Erkläre am Schluss in 3 Sätzen, wie Stücke, Schritte und die Aufgabe zusammenhängen, so wie die Oberfläche es zeigt,
und was daran für einen neuen Mitarbeiter unklar wäre.
```

---

## E10 G – Stunden

```text
[Vorspann einfügen]

Ziel: Gestempelte Minuten gehören der Aufgabe, die ich gerade habe; sie stehen am Auftrag und in meiner Zeitkarte;
das Stundenkonto ändert sich dadurch nicht.

Vorbereiten:
A1. Meinen eigenen Personendatensatz öffnen → Abschnitt «Zeit». Prüfen, dass es einen Vertrag gibt (sonst STOPP:
    protokollieren «kein Vertrag», nichts anlegen).
A2. Notiere das Stundenkonto (Saldo) und den heutigen Tag im Kalender, BEVOR du etwas tust.
A3. Einen laufenden Auftrag mit Schritten und gegriffenen Stücken nehmen (z. B. den aus «E10 B»); dort darf ich eine
    Aufgabe «Nehmen».

G1. Zeitkarte: «Kommen» wischen/klicken. Notiere die Uhrzeit.
G2. Auftrag → Abschnitt «Schritte» → an einem Schritt «Nehmen» (falls ich ihn schon habe: so lassen).
G3. 4 Minuten warten (nichts anklicken).
G4. Zeitkarte: «Gehen». Notiere die Uhrzeit.
G5. Auftrag → Abschnitt «Schritte» → «Stunden».
    Erwartet: meine Zeit unter meinem Namen, etwa 4 Minuten (ganze Minuten).
G6. Zeitkarte unter dem Kalender «Stunden je Auftrag | <Monat>».
    Erwartet: der Auftrag mit derselben Zeit; Zeit ohne Aufgabe als «Ohne Aufgabe»; «Total gestempelt» = die gestempelte
    Zeit des ganzen gezeigten Monats (nicht nur von heute). Schalte auf «Jahr» um: dieselben Zeilen fürs ganze Jahr, «Total gestempelt».
G7. Stundenkonto erneut ablesen. Erwartet: es ändert sich nur durch die gestempelte Arbeitszeit selbst, nicht doppelt
    durch den Auftrag.
G8. «Loslassen» meiner Aufgabe (unter «Jetzt» oder am Auftrag), damit nichts offen bleibt.

Protokolliere die Uhrzeiten von «Kommen», «Nehmen», «Gehen» und die Minuten, die jede Stelle anzeigt. Erkläre am
Schluss, ob die Zahlen zusammenpassen, und rechne nach.
```
