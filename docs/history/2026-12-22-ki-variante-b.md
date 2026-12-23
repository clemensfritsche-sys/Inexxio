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

## Zweite Runde
Ohne Rückwärtskompatibilität: alte offene Ketten verfallen, es gibt keinen zweiten Leser für sie. Neuer Auftrag, neue Person mit Firma, Artikel und Dokument ganz vorbelegt, ein Klick; Offerte öffnet vorbereitet; ein Vorschlag lässt sich
ändern statt ersetzen; die Ketten («wartet auf») fallen weg; «Entwurf» direkt in der Mail-Eingabe. Danach vier Wochen messen: unter zehn
echten Anliegen oder unter 60 % übernommen heisst, das Gespräch wird zurückgebaut.

## Offen für Dev
Geprüft ist mit einer nachgestellten KI. Ob das echte Modell die neuen Betragsfelder richtig trennt und leere Seiten meldet, zeigt erst Dev.
