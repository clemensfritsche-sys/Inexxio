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

## Bewusst nicht
Kein neues Modell, keine neue Tabelle, kein Formular aus dem Schema, keine automatische Buchung. Schon gelesene Dokumente werden nicht
neu gelesen.

## Zweite Runde
Neuer Auftrag, neue Person mit Firma, Artikel und Dokument ganz vorbelegt, ein Klick; Offerte öffnet vorbereitet; ein Vorschlag lässt sich
ändern statt ersetzen; die Ketten («wartet auf») fallen weg; «Entwurf» direkt in der Mail-Eingabe. Danach vier Wochen messen: unter zehn
echten Anliegen oder unter 60 % übernommen heisst, das Gespräch wird zurückgebaut.

## Offen für Dev
Geprüft ist mit einer nachgestellten KI. Ob das echte Modell die neuen Betragsfelder richtig trennt und leere Seiten meldet, zeigt erst Dev.
