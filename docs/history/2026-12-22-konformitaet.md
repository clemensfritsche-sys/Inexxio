# Konformität, Variante B (22.12.2026)

**Ziel:** Keine Maschine geht ohne vollständige Unterlagen und richtige Konformitätserklärung hinaus. Das ERP führt, der Mensch entscheidet,
die KI entwirft nur Risikobeurteilung und Betriebsanleitung. Vorschlag und Rechtsgrundlagen: `docs/konzept/konformitaet.md`.

## Gebaut
- **Rein:** `domain/conformity` (Einordnung, Angaben, Punkte, Prüflasten, Prüfung der KI-Texte). **Dienst:** `services/conformity` (die Mappe),
  `finish_papers` (die Erklärung nach Anhang V Teil A). Migration 257 (`conformity_entries`, Funktion der unterschreibenden Person).
- **Oberfläche:** Abschnitt «Konformität» am Stück (`piece-conformity.tsx`), Funktion an der Gesellschaft.
- **KI:** `compose` mit `machine`, zwei Vorgaben in `assets/ai/`, danach prüft der Code jede Norm, jede Zahl und jeden Pflichtteil.

## Anders als vorgeschlagen
- Eine append-only Tabelle statt mehrerer. Alles steht am Stück, nichts am Artikel: Jede Maschine hat eine eigene Mappe, übernommen wird mit
  Bestätigung je Punkt.
- Ob jemand von aussen nachrechnet, entscheidet der Inhaber. Das ERP hält dort nicht an.
- Erklärungen, die das ERP nicht schreibt (altes Recht, Anhang I, Baugruppe), legt man ab.

## Unabhängig geprüft (Rechtsprüfung und Skeptiker)
| Befund | Lösung |
|---|---|
| Der Tag des Papiers entschied, welches Recht gilt | Es zählt der Tag der Lieferung; bis zum 20.1.2027 fragt die Einordnung danach |
| Schweizer Recht stand unter «Recht der Union» | Zwei Absätze |
| Der Satz fehlte, dass Anhang III erfüllt ist | Steht unter Nummer 6 |
| Greifer und Traverse mit 1.25 geprüft statt 1.5 | Eigene Frage in den Angaben |
| «Fest eingebaut» war leicht zu übersehen | Pflichtfrage, dann die Anschrift |
| Überlastsicherung liess sich wegreden | Dokument Pflicht ab 1000 kg oder 40'000 Nm |
| Risikobeurteilung für 400 kg galt nach dem Ändern auf 500 kg weiter | Zeichnung, Rechnung, Risikobeurteilung und Anleitung neu bestätigen |
| Eine veraltete Erklärung liess sich unterschreiben | Gesperrt, am Papier steht es |
| Ein Scan konnte die wartende Erklärung ersetzen | Abgewiesen |
| Ein Dokument der Mappe liess sich vertraulich machen | Abgewiesen |
| Zahlen mit unbekannter Einheit gingen ungeprüft durch («230VAC», «6 mois», «M12») | Umgekehrt: markiert wird alles, was in keiner Quelle steht |
| Die Anleitung sah nur den Anfang der Risikobeurteilung | Bekommt sie ganz; ein gekürztes Dokument sagt es |
| Ein Abbruch der Leitung startete den KI-Aufruf ein zweites Mal | Nie still wiederholt |

## Bewusst nicht gebaut
- **Übersetzung der Erklärung:** Bei einer Lieferung in die EU kann das Land seine Sprache verlangen. Heute von Hand.
- **Einbauerklärung:** wenn der erste Fall kommt.
- **Liste harmonisierter Normen zum neuen Recht:** Am 22.12.2026 noch keine gefunden. Die Erklärung sagt darum «angewandte Normen», nicht mehr.
- **Marke zu viel statt zu wenig:** Auch ein richtiger Wert kann markiert werden. Der Mensch schreibt ihn hin, dann gilt er.

## Grenze
«Vollständig» heisst nicht «richtig». Ob Festigkeit, Risiken und Anleitung stimmen, prüft, wer unterschreibt.
Rollback: `1ec76e04`.
