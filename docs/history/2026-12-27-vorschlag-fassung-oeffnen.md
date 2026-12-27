# «Öffnen» an einem Vorschlag für eine Fassung (27.12.2026)

**Befund (Inhaber):** Am neuen Artikel «Lieferwagen Citroën Jumper» lag der Vorschlag für die erste Fassung. «Öffnen» tat nichts.

**Ursache:** Der Klick sprang zum Abschnitt «Fassungen». Den gibt es erst ab der ersten Fassung, der Sprung suchte 10 Sekunden
und gab wortlos auf. Auch mit Sprungziel wäre das Formular leer gewesen: nur die Offerte füllte sich aus einem Vorschlag aus.
Dasselbe galt für Vorlagen.

**Gebaut:** Der Vorschlag füllt den Entwurf der nächsten Fassung aus (`lib/version-draft`, `lib/use-version-draft`), springt zu
«Freigeben» und ist mit der Freigabe erledigt. Der Bezug zum Vorschlag und der Grund liegen im behaltenen Entwurf und überleben
ein Neuladen.

**Aus der Gegenprüfung nachgezogen:** ein eigener Entwurf und ein inzwischen geänderter Vorschlag überschreiben nichts, der Satz
steht an der Karte; kam seit dem Vorschlag eine Fassung dazu, gilt der Entwurf als veraltet; gibt es nichts freizugeben oder fehlt
das Recht, steht die Kachel mit dem Grund da; ein eben getippter Name und Grund bleiben; eine Zolltarifnummer als Zahl geht nicht verloren.

**Bewusst offen:** Vom «+» der Website aus lädt «Öffnen» das ERP neu und zeigt nur den Datensatz (auch bei der Offerte). Dort steht
die Karte, ihr «Öffnen» füllt aus.

**Release-Gate:** Der erste Lauf in die Produktion war rot (`test_portrait`): der Test zählte Dateien nach dem Muster «p…-…», und ein
zufälliger Name eines anderen Tests passte darauf. Er zählt jetzt nur die Fotos seiner eigenen Person.
