# Unterlagen je Artikel-Fassung (30.12.2026)

**Auftrag** (U128): An der Fassung liegt, wonach gebaut wird. Das 3D-Modell ist Pflicht, die Masse stehen darin; Zeichnung und
DXF sind freiwillig. Später kommen Fräsprogramme dazu.

**Gebaut**
- `content.step` bleibt das eine 3D-Modell. Daneben nur eine Liste `content.files` (Dokument, Rolle, Bezeichnung). Keine Migration:
  eine alte Fassung hat keine Liste und liest sich wie vorher.
- Pflicht nur für Einheiten mit Körper (`BODY_UNITS`: Stück). Bestehende Fassungen gelten weiter; verlangt wird es ab der nächsten.
- `stale`: ein anderes Modell mit einer Datei der Vorfassung sperrt die Freigabe bis «gilt weiter». Am Server, auch bei «Nein».
- Eingefroren über Pflichtfelder am Dokument (`article.file`, Teil `article:<n>-<Dokument>`), derselbe Weg wie beim STEP.
- Paket für den Lieferanten: das ZIP des MWST-Pakets, mit Nummer und Fassung in jedem Dateinamen.
- Betrachter: Farben aus dem CAD, Lineal blendet die Masse aus und ein.

**Verworfen**
- Das Modell als Eintrag der Liste: zwei Lesarten für alte und neue Fassungen, ohne Nutzen.
- Dateien lose am Artikel: niemand weiss, zu welchem Stand sie gehören.
- Eine eigene Rolle «Fräsprogramm»: «Weitere Datei» mit Bezeichnung genügt, bis eine Maschine angebunden ist.

**Grenze**: Das ERP verlangt das Modell, nicht die Masse darin. Ein STEP ohne PMI wird freigegeben; der Betrachter sagt «Keine Masse im
Modell».
