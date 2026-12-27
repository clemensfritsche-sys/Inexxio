# Ein Vorschlag steht zuoberst (27.12.2026)

**Befund (Inhaber):** Am Stück «Citroën Jumper» lag ein Vorschlag (als Anlage eintragen). Er war auf der Seite nicht zu finden.

**Ursache:** Die Karte mit «Übernehmen» stand unten im Verlauf, am Stück nach Ort, Sperren, Schild und Anlage. Gemessen:
2'278 px von oben am Computer (Fenster 900 px), 3'157 px am Handy. Oben stand nur eine Kachel «Vorschlag prüfen» mit «Öffnen».
Server, Aufgabe und Karte selbst waren in Ordnung (nachgestellt mit echter Datenbank und echter Seite).

**Gebaut:** `Pinned` ist auf jeder Datensatz-Seite das erste Element, als Kachel mit Eintrag in der Sprungleiste. Im Verlauf steht
sie nicht mehr, und die Kachel «Vorschlag prüfen» entfällt: sie führte nur zur Karte. Wächter: `record-page.test.mjs`, Regel 3.
Dazu nennt die Karte die Klasse einer Anlage in ihrem Wort («Motorfahrzeug» statt «vehicle»).
