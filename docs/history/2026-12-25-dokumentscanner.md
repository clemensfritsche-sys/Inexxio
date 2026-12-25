# Dokumentscanner, Variante B (25.12.2026, U103)

**Auftrag:** Drei Fachleute (Bild und Technik, Bedienung, Kritik) prüften den Scanner. Der Inhaber entschied «Variante B bauen».

## Was sie fanden
- Die Kamera lief mit 720p: rund 75 dpi auf A4, kleine Schrift unsicher. Mit 4K und einem Deckel von 3508 px sind es rund 225 dpi bei 0.6 MB je Seite.
- Jede Seite brauchte «Übernehmen», die Kamera startete je Seite neu, dasselbe Blatt wurde nach zwei Sekunden noch einmal aufgenommen.
- Schliessen warf alles ohne Rückfrage weg; ein Fehler beim Hochladen im «+» ebenso.
- Ein dunkler Briefkopf ohne Rand auf dunklem Tisch wird abgeschnitten (30 von 30), und niemand sah es.
- Das PDF hatte kein A4, komprimierte die Bilder ein zweites Mal, hielt alle Seiten entpackt im Speicher (20 Seiten: 500 MB) und trug ein Datum
  (derselbe Scan war ein anderes Dokument).

## Was gebaut ist
Stand: `docs/dokumente.md` «Wege hinein», `frontend/CLAUDE.md` «Scanner».

## Gemessen
- Dasselbe Blatt in anderer Lage, mit Schatten und Rauschen: Ähnlichkeit 0.77 bis 0.99. Ein anderes Blatt: höchstens 0.59 (Text), aber 0.87 bis 0.97 bei
  gleichen Formularen mit anderen Zahlen. Die Schwelle steht bei 0.68: ein fast gleiches Formular löst man von Hand aus. Das ist die
  bessere Seite des Irrtums, sonst kämen Blätter doppelt.
- Kamerafilm in Chromium, drei Blätter, eines davon verschoben: drei Aufnahmen, eine Kamera. Eine 4K-Seite auf viermal gebremstem Rechner: 2.6 s.
- Für die KI wird eine Seite jetzt mit 2240 statt 1600 px gezeichnet (`pages.IMAGE_EDGE`).

## Unabhängige Prüfung
Zehn Befunde, alle behoben. Die wichtigsten: «Neu» nahm sofort das Blatt auf, das noch dalag; aus «Neu» kam man nicht zurück; ein
Rechenfehler warf das Foto weg; ein unlesbares Foto brach die übrigen ab; eine besetzte Kamera (Anruf) blieb tot; der Streifen hielt
alle Seiten in voller Grösse im Speicher; 16-Bit-Grau wurde eine weisse Seite.

## Verworfen
Filter, Schwarzweiss, Nachschärfen, 12-MP-Fotos, eine eigene App. OpenCV ersetzen ginge (ein Muster bestand alle Prüfungen), bringt aber dem, der
scannt, nichts.

## Offen
- Auf einem echten Telefon nicht geprüft: Schärfe des Kamerastroms am iPhone. Reicht sie nicht, nimmt man dort ein Foto statt eines Einzelbilds.
- Ob die Papiere nach dem Scannen weg dürfen, bestätigt der Treuhänder. Bis dahin werden sie aufbewahrt.
