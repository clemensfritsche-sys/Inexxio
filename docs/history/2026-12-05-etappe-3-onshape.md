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

**Offen:** Test gegen die echte Onshape-API auf Dev (Feldnamen des STEP-Exports, PMI im STEP);
DXF-Häkchen; Artikelnummer zurück nach Onshape.
