# Testlauf T3 – Paket 1 (06.12.2026)

Bericht des Inhabers aus dem geführten Testlauf (Präfix «T3», 41 Befunde). Beurteilt nach der
Logik des Systems; hier nur, was in Paket 1 gebaut wurde und warum.

## Entscheide des Inhabers
- E-Mail einer neuen Person bleibt **Pflicht** (Nr. 4).
- Das 3D-Modell aus Onshape entsteht **sofort** als Dokument (Nr. 11, Paket 3).
- Der Kopf eines Schritts zeigt **nur den Modulnamen** (Nr. 12) – ersetzt «Der Schritt heisst wie
  sein erster Punkt» aus Testlauf 1 (B4/B23).
- AB und Quittung gehen **immer** durch «Prüfen und freigeben»; das Modul legt nur die Vorwahl
  Mail/Ablegen fest (Nr. 32/33, Paket 4).

## Gebaut
| Nr | Was |
|---|---|
| 1 | Fehlt der Prozess, sagt die Freigabe «ein Prozessschritt – wie entsteht der Artikel?» (`articles.NO_STEP`; kein vorgegebener Weg – ein Beispiel passte nie für alle, z. B. nicht für eine Dienstleistung) |
| 12 | Schrittkopf = Modulname; `modules.name_of` und `ModuleFacts.name` entfernt |
| 14 | «Wie bestellen?» leer: Warnfarbe und Stern |
| 20 | Linie der Wiederholung erst, wenn sie eingeschaltet ist (`loopLine`) |
| 21 | «Lager» gesperrt, wenn es kein greifbares Stück gibt (`ArticleOption.existing`; Verbautes und Verkauftes zählen – Ausbau, Retoure) |
| 24 | Sichtbarer Hinweis, während die KI ein gewähltes Dokument abliest |
| 25 | Eine doppelte Angabe nennt ihre Spalte (aus «Key (…)» von Postgres) – Ursache selbst nicht nachgestellt |
| 26 | Hinweis der Typ-Filter oben statt über der Liste |
| 27 | Verbrauch je Stück zuerst, Summe klein dahinter |
| 28 | Protokoll am Modul mit Namen und «540 mm entnommen für …» (`RecordEntry.name` · `into_name` · `amount`) |
| 30 | Zolltarifnummer in einer Form «8306.29» (`domain/hs`, Migration 196 zieht nach); Summe 0.00 statt «—»; Leistungsbeschreibung nicht abgeschnitten |
| 31 | Gesperrter Hauptknopf der Zahlung nennt den Grund sichtbar darunter |
| 37 | **Dokumente werden ersetzt wie Artikel** (Inhaber: «die Logik vom Artikel übernehmen»): «Ersetzt ein Dokument» im Entwurf, das alte wird «Inaktiv» (`replaced_by_id`, Migration 197), **nichts wandert** (Inhaber: heikel, eingefrorene Nachweise bleiben, wie sie sind), Reihe auf der Dokumentseite, nicht löschbar, keine Aufgabe; «Aus Vorlage übernehmen» ersetzt die bisherige AGB. Verworfen: der erste Flicken (abgelöst im Pflichtfeld = keine Aufgabe) und «abgelöst durch / frühere Fassungen am Feld» |
| 38 | Zeiterfassung: Wisch zählt ab 60 % |
| 39 | Mail an eine Person: «Guten Tag Vorname Name» steht beim ersten Klick im Text |

## Nicht gebaut (mit Grund)
- Nr. 2 (Partner leer = «beim Ausführen»), 7 (Erlauben im Claude-Client), 10 (Materialname aus der
  Onshape-Bibliothek), 15 (Nummer stand im Log als geschrieben – `onshape.numbered`), 18 (Onshape),
  23 (kein Codeweg gefunden), 36 (die KI übernahm den Text der Person).
- Nr. 13: gemessen 56 px – kein Befund am Code.
