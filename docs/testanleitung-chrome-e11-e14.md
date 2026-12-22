# Prompts für Claude in Chrome – E11 bis E14 und Bedienung (Dev)

Drei Prompts, **der Reihe nach**. Jeder ist vollständig: alles im grauen Kasten kopieren und einfügen.

| Teil | Angemeldet als | Fenster | Was |
|---|---|---|---|
| 1 | du (Admin) | normal | Vorlage, Aufträge, Termine, Fristen, Anlage |
| 2 | «Mitarbeiter Inexxio» (100000243) | **so schmal wie möglich** | ein Tag in der Halle: nehmen, erledigen, prüfen |
| 3 | du (Admin) | normal | zweite Person, Schluss, Papiere, Geld, Ausbau, Gesamturteil |

**Vorher:** Für Teil 2 in Chrome ein zweites Profil anlegen (Profilbild oben rechts → «Hinzufügen»), dort die Erweiterung
installieren und das ERP als «Mitarbeiter Inexxio» öffnen. Ohne zweites Profil: nach Teil 1 abmelden, als Mitarbeiter
anmelden, nach Teil 2 zurück. Das Anmelden machst immer du, nie Claude.

**Nachher:** die drei Protokolle hierher in den Chat kopieren.

---

## Teil 1 – Vorbereiten und planen (als Admin)

```text
Du testest das ERP INEXXIO auf der TESTUMGEBUNG https://inexxio-dev.web.app/erp (Testdaten, nichts ist echt).
Ich bin angemeldet als Clemens Fritsche (Admin). Prüfe das zuerst; stimmt es nicht, STOPP.

REGELN
- Nur inexxio-dev.web.app. Nie inexxio.com öffnen. Nie selbst an- oder abmelden.
- Nichts senden: keine Mail, keine Zahlung mit Karte, nichts im Bereich Lohn. Bei Papieren nur «Vorschau» oder
  «Ohne Mail …».
- Ändere nur, was du selbst angelegt hast oder was unten ausdrücklich steht. Alles Neue heisst «CT2-…».
- Kein Scanner: immer «Ohne Scan» mit Grund «Test ohne Kamera».
- Eine Abweisung ist oft das erwartete Ergebnis. Schreib den Satz wörtlich ab.
- Geht ein Schritt nicht: höchstens 2 Versuche, dann festhalten und weiter. Nie raten, nie schönreden.
- Schreib das Protokoll laufend mit. Musst du abbrechen, gib aus, was du hast, und sag, wo du stehst.

ACHTE BEI JEDER NEUEN ANSICHT AUF DIE BEDIENUNG (nicht nur, ob es geht)
- 5 Sekunden: Ist sofort klar, wo ich bin und was ich als Nächstes tun soll?
- Wie viele Knöpfe und Felder sind gleichzeitig sichtbar? Welche davon braucht es für diese Aufgabe nicht?
- Zähle Klicks und Scrollen bis zum Ziel. Wo hast du gesucht oder falsch geklickt?
- Welches Wort oder Symbol versteht jemand am ersten Arbeitstag nicht?
- Ausrichtung, Abstände, abgeschnittener oder überlappender Text, zu kleine Schrift, uneinheitliche Knöpfe.
Nenne immer die Stelle («Auftrag <Nr>, Abschnitt Schritte»), nie nur «wirkt unruhig». Sag auch, was gut ist.

A. STAMMDATEN
A1. Person «Mitarbeiter Inexxio» (100000243) → «Fähigkeiten»: notiere die heutige Liste, lass dann nur «Bauen» und
    «Schweissen» stehen. (Teil 3 stellt sie zurück.)
A2. Neue Person «CT2-Kunde Muster», E-Mail ct2-kunde@example.com, Privatadresse Bahnhofstrasse 1, 9000 St. Gallen, Schweiz.
A3. Drei Artikel, je Fassung 1 freigeben, Grund «Test», nicht sicherheitsrelevant, Reifegrad «Serie»:
    - «CT2-Flachstahl 40x8»: Einheit m, Rückverfolgung «Los», kein Betriebsmittel.
      «Eingang» → «Gefunden», 3 Stücke, Inhalt je Stück 6, Los «CT2-L1», Grund «Anfangsbestand».
    - «CT2-Presse»: Einheit Stk, «Einzeln», Betriebsmittel «Ja». «Eingang» → «Gefunden», 1 Stück, Grund «Halle 1».
    - «CT2-Konsole»: Einheit Stk, «Einzeln», kein Betriebsmittel, Konformität «Maschinenrichtlinie 2006/42/EG» und
      «EN 1090-2». Noch kein Eingang.

B. VORLAGE (E11, E12, E13)
B1. Neue Vorlage «CT2-Konsole fertigen», Start «Neue Stücke», Verrechnung «Rechnung am Schluss». Schritte, alle «Immer»,
    «Bei uns»:
    1 «Zuschneiden», Wer «Bauen», Anleitung «Auf 600 mm ablängen, entgraten.»
      Womit: CT2-Flachstahl, Menge je Stück 0.6; CT2-Presse, Menge 1 (absichtlich falsch).
    2 «Schweissen», Wer «Schweissen». Zwei Prüfpunkte:
      a) Frage zuerst LEER lassen; Ja/Nein, Gut ist «Ja», prüft, wer es macht, wenn nicht gut «Nacharbeiten»,
         höchstens 1.
      b) «Spaltmass», Zahl, Soll 2, Toleranz − 0.5 und + 0.5, Einheit mm, prüft «Jemand anderes», am Foto erlaubt, wenn
         nicht gut «Sperren».
    3 «Grundieren», Wer «Bauen».
    «Schluss» noch nicht wählen.
B2. Freigeben. Erwartet: abgewiesen, der Satz steht an der Stelle, die fehlt. Behebe EINE Lücke nach der anderen und gib
    jedes Mal wieder frei: Frage a) «Naht i. O.?», Menge der Presse leeren, Schluss «Zum Kunden» mit Papieren
    «Prüfprotokoll» und «Konformitätserklärung». Notiere jeden Satz und ob du ihn ohne Suchen gefunden hast.
B3. Erwartet am Ende: «Fassung 1» gilt.

C. ZWEI AUFTRÄGE UND DIE WOCHE (E14)
C1. Auftrag 1 «CT2-Auftrag 1» nach B1, Kunde A2, CT2-Konsole, 3 Stücke, «Fertig bis» in 7 Tagen.
C2. Auftrag 2 «CT2-Auftrag 2» gleich, aber 1 Stück.
C3. In beiden am Schritt «Zuschneiden» → «Termin setzen»: morgen, Person «Mitarbeiter Inexxio».
C4. Den Datensatz schliessen, sodass «Jetzt» erscheint, Bereich «Woche».
    Erwartet: beide Schritte am selben Tag mit Warnung «doppelt belegt». Nichts ist gesperrt.
C5. Auftrag 2 → «Termin entfernen». Erwartet: weg aus der Woche, die Warnung ebenso.
C6. Auftrag 2 → «Fertig bis» auf gestern. Erwartet: rotes Zeichen am Feld und eine Aufgabe. Danach wieder in 7 Tagen:
    Zeichen und Aufgabe weg.
C7. Auftrag 2 → «Gehört zu» = Auftrag 1. Erwartet: an Auftrag 1 «Gehört dazu». Dann an Auftrag 1 «Gehört zu» = Auftrag 2.
    Erwartet: abgewiesen mit einem Satz.

D. FRISTEN (E14)
D1. Vorlage «CT2-Jahresprüfung»: «Vorhandene Stücke», «Keine Rechnung», Schritt «Prüfen», Wer «Kranprüfung», Prüfpunkt
    «Betriebsstunden», Zahl, «Zählerstand», ohne Soll, prüft, wer es macht; Schluss «Ins Lager». Freigeben.
D2. Artikel CT2-Presse → Stammdaten: Prüfintervall 12 Monate, «Frist melden» 30 Tage, Vorlage «CT2-Jahresprüfung».
D3. Am STÜCK der Presse ein Dokument über «Verfassen», Art «Prüfprotokoll», Name «CT2-Prüfung Presse», freigeben, dann am
    Dokument «Gültig bis» in 10 Tagen. Geht das nicht: Abschnitt D abbrechen, Grund festhalten.
    Erwartet am Stück: Abschnitt «Fristen», «fällig», rotes Zeichen.
D4. «Starten». Erwartet: Auftragsentwurf mit Vorlage und Stück schon ausgefüllt. «Anlegen» → am Stück heisst die Frist
    «läuft».

E. ANLAGE UND KOSTEN (E14, nur Admin)
E1. Stück der Presse → «Anlage» → «+»: «Maschine, Apparat», in Betrieb 01.12.2026, Wert 48000.
    Erwartet: Satz 15 %, Abschreibung im Monat CHF 600.00.
E2. Berichtigen auf Satz 16. Erwartet: abgewiesen. Satz 10 ohne Grund. Erwartet: abgewiesen. Brich danach ab.
E3. Eigene Gesellschaft INEXXIO GmbH → «Anlagen» (Presse mit Buchwert) und «Stunden im Jahr». Fehlt eine Zahl: steht es als Satz da,
    oder steht irgendwo eine 0, die keine ist?

PROTOKOLL (genau so, zum Kopieren)
1. Kopf: Datum, Uhrzeit von–bis, Teil 1, Browser, Fensterbreite.
2. Tabelle: Schritt | Erwartet | Gesehen (Sätze wörtlich) | OK / ABWEICHUNG / NICHT GEPRÜFT (warum).
3. Fehler, schwerste zuerst: Stelle, Nummer und Name, wie man es wiederholt, wie schlimm (blockiert / stört / Kosmetik).
4. Bedienung je Ansicht (Vorlage bauen, Auftrag anlegen, Auftrag, Woche, Stück mit Fristen und Anlage):
   Ansicht | verständlich | schlicht | elegant | ohne Erklärung nutzbar (je 1–5) | was genau stört | was weg könnte.
   3 heisst «geht so». Gib keine 5 ohne Begründung.
5. Übergabe an Teil 2 und 3: Nummer und Name von allem, was du angelegt hast, und die frühere Liste der Fähigkeiten.
```

---

## Teil 2 – Ein Tag in der Halle (als Mitarbeiter)

```text
Du testest das ERP INEXXIO auf der TESTUMGEBUNG https://inexxio-dev.web.app/erp (Testdaten, nichts ist echt).
Ich bin angemeldet als «Mitarbeiter Inexxio» (100000243). Prüfe das zuerst; stimmt es nicht, STOPP.
Mach das Fenster so schmal wie möglich (Ziel: wie ein Handy, 390 px) und notiere die erreichte Breite.

ROLLE: Du bist Schlosser, erster Tag mit dieser Software, Handschuhe an, wenig Zeit. Du kennst keine Fachwörter des ERP.
Sprich mit, was du denkst: «Ich suche …», «Ich verstehe nicht …». Das ist hier das wichtigste Ergebnis.

REGELN
- Nur inexxio-dev.web.app. Nie selbst an- oder abmelden. Nichts senden, nichts im Bereich Lohn.
- Kein Scanner: immer «Ohne Scan» mit Grund «Test ohne Kamera».
- Eine Abweisung ist oft das erwartete Ergebnis. Schreib den Satz wörtlich ab.
- Geht etwas nicht: höchstens 2 Versuche, dann festhalten und weiter. Nie raten, nie schönreden.
- Schreib das Protokoll laufend mit; musst du abbrechen, gib aus, was du hast.

A. ANKOMMEN
A1. ERP öffnen, 5 Sekunden schauen, dann beantworten, OHNE zu klicken: Was soll ich jetzt tun? Woran sehe ich es?
A2. Finde die Arbeit an «CT2-Auftrag 1», Schritt «Zuschneiden», nur über das, was dir angeboten wird. Erst wenn das nicht
    geht: über die Suche. Zähle Klicks und Scrollen, bis du bei «Nehmen» bist. «Nehmen». Erwartet: «Du bist dran.»
A3. Zähle im Auftrag alle Abschnitte. Welche brauchst du als Schlosser für diese Arbeit, welche nicht? Siehst du Preise?
A4. Erwartet: KEIN Abschnitt «Kosten» am Auftrag, kein «Anlage» am Stück der CT2-Presse, kein «Stunden im Jahr» und keine «Anlagen» an
    der Gesellschaft INEXXIO GmbH. Siehst du etwas davon: schwerer Fehler.

B. ZUSCHNEIDEN (Material, E12)
B1. Lies die Zeile unter «Womit». Verstehst du ohne Hilfe, wie viel du brauchst und ob genug da ist?
B2. «Zuschneiden erledigen» für Stück 1. Falls eine Stange schon eingetragen ist, nimm sie heraus → «Erledigen».
    Erwartet: abgewiesen, die Quelle fehlt.
B3. Eine Stange CT2-Flachstahl wählen, «Grund ohne Scan» leer. Erwartet: abgewiesen. Dann mit Grund → erledigt.
    Die Presse war von selbst eingetragen.
B4. Die Stange öffnen. Erwartet: «Rest 5.4», «Verbaut» nennt das Stück. Zurück; wie viele Klicks?
B5. Stück 2 und 3 genauso erledigen. Stoppe die Zahl der Klicks und Eingaben für EIN Stück. Das machen die Leute 20 Mal am
    Tag.

C. SCHWEISSEN (Prüfen, E11)
C1. «Schweissen» nehmen, Stück 1 erledigen, ohne «Naht i. O.?» zu beantworten. Erwartet: abgewiesen.
C2. Antwort «Ja». Erwartet: Stück 1 «wartet auf Prüfung».
C3. Stück 2: «Nein». Erwartet: «Nacharbeit 1 von 1». Noch einmal «Nein». Erwartet: Stück 2 «gesperrt».
C4. Stück 3: «Ja».
C5. Kannst du bei Stück 1 selbst «Prüfen» (Spaltmass)? Erwartet: nein, «prüft jemand anderes». Ist klar, warum und wer?
C6. Stück 1 «Grundieren» erledigen, obwohl es auf Prüfung wartet. Erwartet: geht, unter «Abweichungen» steht
    «vor der Prüfung gemacht».

D. ETWAS LIEF ANDERS
D1. «Anders gemacht»: Woran «Schweissen», Grund «Zusätzliche Verstärkung», «Ja, mit Geld» → «Festhalten».
D2. Am letzten «erledigt» «Rückgängig» bzw. «Zurücknehmen» suchen. Findest du es, und verstehst du, was passiert? Nicht
    ausführen, nur beschreiben.
D3. Genommene Aufgabe «Loslassen».

PROTOKOLL (genau so, zum Kopieren)
1. Kopf: Datum, Uhrzeit von–bis, Teil 2, Fensterbreite.
2. Tabelle: Schritt | Erwartet | Gesehen (Sätze wörtlich) | OK / ABWEICHUNG / NICHT GEPRÜFT (warum).
3. Fehler, schwerste zuerst: Stelle, Nummer und Name, wie man es wiederholt, wie schlimm (blockiert / stört / Kosmetik).
4. Hallen-Test:
   a) Klicks und Eingaben: bis «Nehmen», je Stück «Zuschneiden», je Stück «Schweissen».
   b) Abschnitte im Auftrag: Anzahl, davon nötig für diese Arbeit.
   c) Stellen, an denen du gezögert, gesucht oder falsch geklickt hast, mit deinem Gedanken dabei.
   d) Knöpfe, die für Handschuhe zu klein oder zu nah beieinander sind; Symbole ohne Wort, die du erraten musstest.
   e) Was könnte ein Neuer aus Versehen falsch machen? Warnt das ERP davor?
   f) Würde ein Schlosser das ohne Schulung schaffen? Ja / Mit Hilfe / Nein, in zwei Sätzen begründet.
5. Bedienung je Ansicht (Start, Auftrag, Schritt erledigen, Prüfen):
   verständlich | schlicht | elegant | ohne Erklärung nutzbar (je 1–5) | was genau stört | was weg könnte.
   3 heisst «geht so». Gib keine 5 ohne Begründung.
```

---

## Teil 3 – Prüfen, abschliessen, verrechnen, urteilen (als Admin)

```text
Du testest das ERP INEXXIO auf der TESTUMGEBUNG https://inexxio-dev.web.app/erp (Testdaten, nichts ist echt).
Ich bin angemeldet als Clemens Fritsche (Admin). Prüfe das zuerst; stimmt es nicht, STOPP.
Teil 1 und 2 sind gelaufen: Es gibt «CT2-Auftrag 1» mit drei Stücken «CT2-Konsole» (Stück 1 geschweisst und grundiert,
Stück 2 gesperrt, Stück 3 geschweisst) und «CT2-Auftrag 2» mit einem Stück. Ist der Stand anders, beschreib ihn und mach mit
dem weiter, was geht.

REGELN
- Nur inexxio-dev.web.app. Nie inexxio.com öffnen. Nie selbst an- oder abmelden.
- Nichts senden: keine Mail, keine Zahlung mit Karte, nichts im Bereich Lohn. Bei Papieren nur «Vorschau» oder
  «Ohne Mail …».
- Ändere nur Datensätze «CT2-…» und was unten ausdrücklich steht. Alles Neue heisst «CT2-…».
- Kein Scanner: immer «Ohne Scan» mit Grund «Test ohne Kamera».
- Eine Abweisung ist oft das erwartete Ergebnis. Schreib den Satz wörtlich ab.
- Geht ein Schritt nicht: höchstens 2 Versuche, dann festhalten und weiter. Nie raten, nie schönreden.
- Schreib das Protokoll laufend mit; musst du abbrechen, gib aus, was du hast.
- Achte bei jeder neuen Ansicht auf die Bedienung: Ist in 5 Sekunden klar, was ich tun soll? Was ist zu viel? Welches Wort
  ist unklar? Was ist schief, abgeschnitten oder uneinheitlich? Immer mit genauer Stelle.

A. ZWEITE PERSON (E11), CT2-Auftrag 1
A1. Stück 1, «Schweissen» → «Prüfen», Spaltmass 2.2 → «Geprüft». Erwartet: erledigt.
A2. Stück 3 → 2.9. Erwartet: nicht gut, Stück 3 gesperrt.
A3. «Abweichungen»: an «Zusätzliche Verstärkung» → «Verrechnen?» → Arbeit, 2 h, Preis 0 → «Als Kulanz festhalten».
    Erwartet: eine Position mit Preis 0 im Abschnitt «Geld», «Verrechnen?» ist weg.
A4. Protokoll: an der Antwort 2.2 «Berichtigen» auf 2.1 ohne Grund. Erwartet: gesperrt. Mit Grund «Falsch abgelesen»:
    alte Antwort durchgestrichen, neue darunter.

B. SCHLUSS UND PAPIERE (E13), CT2-Auftrag 1
B1. Abschnitt «Schluss»: Stück 2 und 3. Erwartet: gesperrt, als Ziel nie «Zum Kunden» als gute Lieferung.
B2. Stück 1 «Abschliessen». Erwartet: abgewiesen, Prüfprotokoll fehlt → «Prüfprotokoll erstellen».
B3. Wieder. Erwartet: abgewiesen, Konformitätserklärung fehlt → erstellen. Erwartet: «KE wartet auf Unterschrift».
B4. Das Papier öffnen, NICHT unterschreiben. Prüfe: Hersteller, Artikel mit Fassung, Stücknummer, beide Richtlinien, Block für
    Clemens Fritsche. Dann bitte MICH zu unterschreiben und warte. Antworte ich nicht: Rest von B und C2 «NICHT GEPRÜFT».
B5. «Abschliessen» → «Zum Kunden». Danach «Lieferschein erstellen». Prüfe das Papier: Stücknummer, Adresse, Ausrichtung.
B6. Stück 1 öffnen. Erwartet: «Geliefert» heute und «Gewährleistung bis».

C. GELD, CT2-Auftrag 1
C1. Position Ware «CT2-Konsole», Menge 1, Preis 1200. Position anklicken → «Stücke» → Stück 1 dazu.
C2. Schlussrechnung nur als VORSCHAU. Erwartet: Stücknummer an der Position, MWST 8.1 %, Total nachrechnen.
C3. Abschnitt «Kosten». Erwartet: Fehlt etwas (Flachstahl ohne Preis, keine Lohnabrechnung), steht es als Satz da, nie als 0.

D. REPARATUR MIT UNSEREM MATERIAL (E12, E14)
D1. Artikel CT2-Konsole → «Eingang» → «Vom Kunden», CT2-Kunde Muster, 1 Stück.
D2. Vorlage «CT2-Reparatur»: «Vorhandene Stücke», «Rechnung am Schluss», Schritt «Flicken», Wer «Bauen», Womit CT2-Flachstahl
    0.6; Schluss «Zum Kunden», keine Papiere. Auftrag «CT2-Reparatur 1» für den Kunden, das Stück aus D1 greifen, «Flicken»
    erledigen.
D3. Position Arbeit «Flicken», 1 h, 120. Schlussrechnung stellen wollen («Ohne Mail»). Erwartet: angehalten, weil über unser
    Material noch nicht entschieden ist.
D4. Abschnitt «Material» → «Verrechnen», Preis 10. Erwartet: neue Position, kein Halt mehr wegen des Materials.
    Rechnung NICHT stellen, nur Vorschau.
D5. Stück abschliessen «Zum Kunden». Dann Vorlage «CT2-Ausbau»: Start «Aus einem Stück», «Keine Rechnung», Schluss «Ins Lager»,
    ohne Schritte. Auftrag danach, Gerät = das Stück aus D1, den Flachstahl ankreuzen, «Anlegen».
    Erwartet: ein neues Stück 0.6 m im Auftrag, am Gerät «Ausgebaut». Wird es abgewiesen: Satz notieren, weiter.
D6. Eine freie Stange CT2-Flachstahl → «Abteilen» 2. Erwartet: neues Stück mit 2 m, das alte 2 m weniger. Dann den ganzen Rest
    abteilen. Erwartet: abgewiesen.

E. NACHWEIS EINER FÄHIGKEIT (E13)
E1. INEXXIO GmbH → «Nachweise und Konformität»: Steht dort schon etwas zu «Schweissen», überspring E. Sonst «Schweissen», Art
    «Schweisszeugnis» → «Hinzufügen».
E2. CT2-Auftrag 2: «Zuschneiden» und «Schweissen» mit «Ja» selbst erledigen.
    Erwartet: Im Schluss «Ohne Nachweis gemacht» mit Clemens Fritsche; selbst bestätigen geht nicht.
E3. Den Eintrag aus E1 wieder entfernen.

F. NEUE FASSUNGEN (E11, E13) – zuletzt
F1. Vorlage CT2-Konsole fertigen: Frage «Naht i. O.?» in «Naht dicht?» ändern, Fassung 2 freigeben.
    Erwartet: Fassung 2 «wartet auf Bestätigung», Fassung 1 gilt weiter, ich selbst kann nicht bestätigen.
F2. Artikel CT2-Konsole: zuerst «Eingang» → «Gefunden», 1 Stück, Grund «Test». Dann Fassung 2 mit einem weiteren Merkmal, «Passt das
    neue Teil überall?» Ja, Vorfassung «gesperrt», Grund «Test».
F3. Neuer Auftrag «CT2-Reparatur 2» nach CT2-Reparatur → das Stück der alten Fassung greifen.
    Erwartet: abgewiesen, der Satz nennt die gültige Fassung.

G. AUFRÄUMEN
G1. Person «Mitarbeiter Inexxio» (100000243) → «Fähigkeiten» wieder: Büro, Lager, Bauen, Schweissen, Elektrik, Konstruieren,
    Kranprüfung.
G2. Eigene genommene Aufgabe «Loslassen».

H. GESAMTURTEIL ZUR BEDIENUNG (nimm dir Zeit)
H1. Rundgang ohne etwas zu ändern: «Jetzt», ein Auftrag, ein Stück, ein Artikel, eine Vorlage, eine Person, die Gesellschaft.
    Sehen sie aus wie EIN Programm? Wo weicht etwas ab?
H2. Derselbe Auftrag noch einmal im schmalsten Fenster.
H3. Lies den Auftrag aus drei Sichten: Schlosser («was muss ich tun?»), Büro («was fehlt bis zur Rechnung?»),
    Chef («läuft es, verdiene ich?»). Wer findet seine Antwort in 5 Sekunden, wer nicht, und was steht im Weg?

PROTOKOLL (genau so, zum Kopieren)
1. Kopf: Datum, Uhrzeit von–bis, Teil 3, Browser, Fensterbreite.
2. Tabelle: Schritt | Erwartet | Gesehen (Sätze wörtlich) | OK / ABWEICHUNG / NICHT GEPRÜFT (warum).
3. Fehler, schwerste zuerst: Stelle, Nummer und Name, wie man es wiederholt, wie schlimm (blockiert / stört / Kosmetik).
4. Bedienung je Ansicht: verständlich | schlicht | elegant | ohne Erklärung nutzbar (je 1–5) | was genau stört | was weg könnte.
   3 heisst «geht so». Gib keine 5 ohne Begründung.
5. Die drei Sichten aus H3, je zwei Sätze.
6. Die fünf Änderungen mit der grössten Wirkung, wichtigste zuerst: was, wo, warum. Lieber weglassen als hinzufügen.
7. Was gut ist und so bleiben soll (höchstens fünf Punkte).
8. Alle angelegten Datensätze mit Nummer und Name.
```

---

## Nicht dabei

- **Scannen, Foto, Unterschrift zeichnen**: am Handy von Hand prüfen, das kann Claude im Browser nicht zuverlässig.
- **Absenz in der Woche**, **Einstand mit echter Lieferantenrechnung**, **Los mit Stichprobe**, **Material des Kunden in unserem
  Stück**, **Garantiefall**, **Abgang einer Anlage**: Schritte in `testanleitung-e11.md` bis `-e14.md`.
- **Die Bestätigung einer neuen Fassung** durch die zweite Person (F1 prüft nur, dass sie verlangt wird).
