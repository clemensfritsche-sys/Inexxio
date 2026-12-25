# Paket mit elf Punkten (25.12.2026)

Auftrag: die Lücken aus der Frage «Was fehlt dem System?» schliessen, einfach und ohne neue Module (Änderungsakte U87 bis U93).
Gebaut in vier Teilen, jeder von jemand anderem geprüft, danach auf den Stand mit den Mail-Paketen zusammengeführt.

## Was dazukam
| Nr. | Punkt | Kern |
|---|---|---|
| 1 | Aufträge an Person und Firma | Kachel mit den jüngsten, «Neuer Auftrag» mit vorbelegter Person (`party-orders.tsx`) |
| 2 | Suche | Aufträge auch über Person und Firma, Personen auch über Telefon, Firma, Ort und ganzen Namen; «%» und «_» sind überall gewöhnliche Zeichen |
| 3 | Person ohne E-Mail | Ein Tor vor jeder Mail (`sending.address_problem`), gefragt beim Schreiben und nochmals beim Hinausgehen; Rückfrage bei möglicher Dublette (Migration 279) |
| 4 | Nachfragen | Zehn Tage nach dem Versand der offenen Offerte eine abgeleitete Aufgabe (`unsent.asks`) |
| 5 | Senden und Erinnern | jeder künftige Tag um 09:00 Ortszeit (`lib/later.ts`), ohne Empfänger an mich |
| 6 | Bezeichnung am Stück | frei, im Namen voran; `log.CHANGEABLE` lässt an `pieces` nur diese Spalte ändern (Migration 276) |
| 7 | Prüfprotokoll | je Stück ein eigenes, mit «gültig bis» (Migration 278 hängte frühere Sammelpapiere an ihre Stücke) |
| 8 | Fristen | jedes Papier zählt, bis «Abgelöst durch …» (Migration 275 legte nur verdeckte, schon abgelaufene still) |
| 9 | Schluss und Umlagern | gut zum Kunden nie bei geschlossenem Schloss, Umlagern dorthin mit Grund (Migration 277) |
| 10 | Unterlagen am Schritt | PDF, Bild, 3D-Modell, MP4 nach der Fassung des Auftrags |
| 11 | Website | der Service-Vertrag nennt nur, was es gibt, in vier Sprachen |

## Was die Prüfer fanden und behoben
- Aufträge von Leuten im Ort verdrängten den Auftrag, der selbst so heisst: Nummer und Titel stehen jetzt zuerst.
- Freigeben einer Vorlage und Löschen ihrer Unterlage sperrten sich nicht.
- Fristen und Prüfprotokolle nannten Art und Datum von Papieren, die die Person nicht sehen darf.
- Die Rückfrage bei einer Dublette übersah Nummern der Form «+41 (0)79 …».

## Bewusst so
- Ein Video wird ganz geholt und aus dem Speicher gespielt, weil Safari eine Adresse nur mit einzelnen Bereichen spielt. Kann das Gerät
  das Format nicht, steht ein Satz mit «Herunterladen» da, nie ein schwarzes Feld.
- Nachfragen: Eine Mail aus einem persönlichen Postfach zählt als Kontakt. Die Aufgabe zeigt sie nicht, sie verschwindet nur.
- Nicht gebaut: 2D-Zeichnung je Artikelfassung, Umrechnen von Videos, Unterlagen je einzelnem Auftrag, Laden langer Videos in Teilen.
