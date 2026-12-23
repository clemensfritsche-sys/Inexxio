# KI Variante B, erste Runde: Wahrheit und Sicherheit (22.12.2026)

**Auftrag des Inhabers:** «Das ganze Vorschlagsthema passt mir nicht … funktioniert auch nicht immer reibungslos, gerade wenn etwas
falsch ist.» Ein Expertenteam (Praxis, Architektur, Sprachmodelle, Bedienung, Hintergrund, Zukunft) analysierte und stritt; gewählt
wurde **Variante B «Die Maske ist der Vorschlag»** (Änderungsakte U52).

## Was falsch war

| Befund | Behoben durch |
|---|---|
| Ein Feld, das es nicht gibt, wurde still verworfen: die KI meldete Erfolg, der Wert fehlte | Abweisung mit den richtigen Namen (`handgriff.unknown`), auch bei Filtern |
| Die Karte zeigte nicht jeden Wert, Datensätze nur als Zahl | `services/proposal_view`: jeder Wert in Worten, was fehlt, wohin eine Mail geht |
| Eine Mail oder ein Papier liess sich mit einem Klick auslösen, ohne es gesehen zu haben | `handgriff.opens`: Karte, Maske oder Formular; `run` weist die beiden letzten ab |
| Ein alter Vorschlag überschrieb, was inzwischen jemand geändert hatte | 409 `stale` am Feld |
| Vorschläge aus Mails liefen mit den Rechten des Postfach-Inhabers, aus dem Text eines Fremden | aus (`docs/attic.md`) |
| «Früher so entschieden, richte dich danach»: ein alter Fall übersteuerte den Datensatz | weg |
| Überlast beim Anbieter: die Antwort fiel aus; ein Abbruch mitten im Stream trägt Status 200 und hiess «weist die Anfrage ab» | bis zwei Wiederholungen, der wahre Status aus dem Rumpf (`ai.status_of`) |
| Lange Ergebnisse still gekürzt, abgebrochene Antworten sahen fertig aus | beides sagt es |
| Bei einer Rechnung wurde das Nettototal als «ohne MWST» gelesen | getrennte Felder, nachgerechnet, sonst leer mit «Bitte prüfen» |
| Eine leere Seite hielt alle folgenden Seiten auf | «leer» bzw. nach drei Versuchen «nicht lesbar» |

## Was die unabhängige Prüfung noch fand

| Befund | Behoben durch |
|---|---|
| Newsletter-Bitte, Zahlungsbestätigung, «Neu senden» und «Kein Spam» gingen mit einem Klick hinaus; auch Firma schliessen, Zahlungsdatei, Lieferschein | `handgriff._shows_all`: direkt übernehmen lässt sich nur, was die Karte ganz zeigt |
| Ein ausdrücklich leerer Wert stand nicht da (Schloss weg, ohne ein Wort); Ziel nur im Pfad | leer heisst «leer» bzw. «alle (offen, ohne Schloss)», dazu «Was geschieht» vom ERP selbst, Datensatz, Schritt, Zeile |
| Ein Limit beim Anbieter machte Seiten für immer «nicht lesbar» | nur eine Abweisung des Bildes zählt der Seite |
| Dichte Seite: der Hinweis fürs Gespräch stand im Seitentext | eigener Vermerk |
| Netto = Total ohne Steuer: widersprüchlicher Satz | gilt als «Ohne MWST» |
| Wiederholung konnte über die Zeitgrenze laufen; «Antworten» erledigte einen fremden Vorschlag | Restzeit je Versuch; der Vorschlag bleibt offen |

Bewusst offen: zwei aufeinander wartende Änderungen am selben Feld melden «inzwischen geändert» (die Ketten fallen in der zweiten Runde
weg); wo es keine lesende Route mit denselben Feldern gibt, fehlt «alt → neu»; die Kosten eines mitten in der Antwort abgebrochenen Aufrufs zählen nicht unter dem Deckel.

## Bewusst nicht
Kein neues Modell, keine neue Tabelle, kein Formular aus dem Schema, keine automatische Buchung. Schon gelesene Dokumente werden nicht
neu gelesen.

## Ohne Rücksicht auf alte Vorschläge (Inhaber 23.12.2026)
Was nur für alte Vorschläge da war, ist weg: das Weglegen im Takt, die Sicht jedes Personals auf Vorschläge aus Mails, «Mail» als Quelle
und im Wissen, der Notbehelf der Karte ohne Angaben des Servers. Ein alter offener aus einer Mail erscheint einfach nirgends mehr.

## Ablage im Verlauf und Tempo, nachträglich begutachtet (23.12.2026)
Beides fehlte in der ersten Begutachtung.
- **Ablage, sofort behoben:** «Öffnen» am Auftrag führte nicht bis zum Vorschlag (der Verlauf scrollt in der Seite, `lib/jump` bewegt jetzt jede Fläche);
  «Guten Tag …» blieb in der internen Notiz stehen; nach «Ablegen» begann die Ansicht neu und klappte am Handy zu; «Auf einen Blick» las die Zeilen der Maschine mit.
- **Tempo, sofort behoben** (gemessen lokal, 320'000 Log-Zeilen, 4'000 Vorschläge): `OPEN_SQL` und `PLACE_SQL` trafen keinen Index: «Auf einen Blick»
  2.7 s → 13 ms, Zahl am «+» 3.5 s → 45 ms; die Muster privater Handlungen im Wissen sind eines statt 44 (Takt 3.2 s → 0.25 s); frühere
  Antworten werden beim Schreiben der KI nicht mehr neu gezeichnet.
- **Bleibt, wie es ist:** Verlauf, Datensatz öffnen, Aufgaben, Grösse der Oberfläche, Katalog; keine neuen Indizes.
- **Zweite Runde dazu:** offene Gespräche ohne Ist-Werte. Eigene Runde: die Listen im Feed (Artikel 23 Abfragen je Zeile).

## Zweite Runde, Teil 1: Notizen (gebaut 23.12.2026)
- Eine Zeile «Notiz» unter dem Verlauf an Auftrag, Artikel, Stück, Vorlage, Dokument und Firma. Kein Betreff, keine Empfänger.
- Zurücknehmen mit einer Rückfrage, nur die eigene (und der Admin). Keine Versionen: berichtigen heisst neu schreiben.
- «Betrifft …» an der Blase, der letzte Eintrag am zugeklappten Verlauf.
- Die Suche im Feed findet auch, was in Nachrichten und Notizen steht. Gewöhnliche Wörter, keine KI, kein Index (bei einigen tausend
  Nachrichten unnötig; danach `pg_trgm`).
- Eine übernommene Notiz steht im Wissen nur noch einmal.
- **Bewusst so gelassen:** das Schloss erbt auch eine Notiz, wenn ihr Betreff derselbe ist wie der einer vertraulichen Nachricht. Zu viel verschlossen
  ist harmloser als zu wenig; ohne Betreff geschieht es nie.
- **Später:** Zeichen «aus der KI» an der Blase, Notizen der Stücke am laufenden Auftrag.

Im Browser geprüft (390 und 1440 px, eigene Datenbank): ablegen, zurücknehmen, suchen, zur Nachricht springen.

## Zweite Runde, Teil 2: die Masken (gebaut 23.12.2026)
- **Was zusammengehört, ist ein Vorschlag.** Neue Person mit neuer Firma, Auftrag mit Positionen: eine Maske, ein Klick, ganz oder gar nicht. Offene Ketten
  legte Migration 260 weg.
- **Ändern statt ersetzen:** dieselbe Nummer, neuer Probelauf. Wer eine ältere Fassung vor sich hat, kann sie nicht übernehmen.
- **Die Offerte öffnet ausgefüllt** am Auftrag; geht sie noch nicht, steht dort, was fehlt. Gestellt (mit oder ohne Mail) ist der Vorschlag erledigt.
- **«Entwurf» in der Mail:** Text aus Stichworten und Verlauf; mit «[prüfen: …]» geht sie nicht hinaus.
- **Aufträge eines Kunden mit Preisen** in einer Abfrage.
- **Weg:** das Wissen in «Auf einen Blick», die Ketten, der ganze Katalog im Auftrag der KI (nur noch die häufigsten Handlungen, der Rest auf Nachfrage).
- Jeder Wert einer Karte hat ein deutsches Wort (Wächter), eine Position liest sich wie auf der Rechnung.
- **Nebenbei behoben:** ein Sicherungspunkt im Probelauf galt als «speichert zwischendurch» und machte eine Handlung fälschlich zur Handarbeit.

**Unabhängige Prüfung (23.12.2026)** – kein Datenverlust, kein doppeltes Übernehmen, kein Rechteleck; behoben:
- Aus CHF 1000 wurde bei Kundschaft in DE still EUR 1000: die Währung steht jetzt in der Maske (`OrderIn.currency`); ohne sie fragt die Route danach.
- «Falscher Kunde» geändert → der Vorschlag steht danach am richtigen Datensatz (Karte, Aufgabe, Link).
- Mail-Entwurf: Fremdes steht in einer zufälligen Marke, Notizen, Internes, Stücke und Artikel bekommt die KI gar nicht; ein Entwurf gilt nur für die
  Nachricht, für die er bestellt war; bei Rundschreiben und Newsletter gibt es ihn nicht.
- Papier aus der Mail genommen → der Offerten-Vorschlag bleibt offen. «Weg» und «erledigt» warten höchstens 8 s. `aendern` meldet nur, was geschrieben wurde.
- Beim Ausbau wird die Menge eines nie erfassten Teils nicht mehr zur Stückzahl.
- Bewusst gelassen: `outside` erkennt ein `commit` in einem offenen Sicherungspunkt erst an der Wurzel – abgewiesen wird es, kein Pfad ruft es so.

Artikel und Dokument brauchten nichts: ihre Masken zeigen schon jedes Feld. Im Browser geprüft (390 und 1440 px, nachgestellte KI): Person mit Firma,
Auftrag, Offerte, gesperrte Offerte, Mail-Entwurf.

## Offen für Dev
Geprüft ist mit einer nachgestellten KI. Ob das echte Modell die neuen Betragsfelder richtig trennt und leere Seiten meldet, zeigt erst Dev.
