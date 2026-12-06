# Etappe 3 von «3D statt Zeichnung»: Aus Onshape übernehmen (05.12.2026)

**Was:** Im Artikel-Entwurf ein Knopf (Würfel im Kopf der Spezifikation) → Link des Part Studios →
Version (neueste) und Teil → Name (wenn leer), Abmessungen aus dem Hüllmass (aufsteigend, mm),
Material, CAD-Link auf genau diese Version; Gewicht nur angekreuzt; STEP (AP242) wird mit der
Freigabe ein Dokument «3D-Modell» am Artikel.

**Warum so:**
- Immer eine **Version**, nie der Arbeitsstand – sie ändert sich nie, der Artikel auch nicht.
- Gewicht nur als Vorschlag: ohne Material rechnet Onshape keins, mit falschem Material ein falsches.
- Nichts wird gespeichert, bevor der Artikel freigegeben ist (Entwurf im Browser).
- Die KI kennt die Onshape-Routen nicht (Datei-Export, nicht als Handgriff gedacht).

**Test auf Dev (Inhaber):** Werte, Freigabe und STEP stimmen. Zwei Fehler behoben: der Betrachter
war auf dem Mac (Retina) abgeschnitten (Leinwand ohne CSS-Grösse), Umlaute im STEP-Namen kamen als
`\X2\…\X0\` (jetzt `step._unescape`).

## Nachtrag: DXF und Artikelnummer zurück

- **DXF** nur als Häkchen, nur bei einem Blechteil (Onshape kennt einen abgewickelten Körper,
  `includeFlatParts`); Export zuerst über die Übersetzung der v10-API, sonst über den älteren
  Export-Weg (beide in Foren beschrieben, nicht in der offiziellen Doku – darum der Rückfall).
- **Artikelnummer** nach der Freigabe ans Teil («Part number»). Geschrieben wird in den
  **Arbeitsstand** – eine Version ändert sich nie; die nächste Version trägt die Nummer.
- **Scheitern bricht die Freigabe nie**: Meldung, und die Nummer ist eine Aufgabe für die Person,
  die freigab, mit «Nochmal» (Ereignisse `onshape.linked` · `onshape.numbered`, abgeleitet – keine Spalte).
- Nicht gegen die echte API getestet (aus der Cloud-Umgebung antwortet Onshape 401); Test auf Dev.
