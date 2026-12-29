# Papier am Handy (29.12.2026)

**Anlass:** Der Inhaber öffnete eine Rechnung am iPhone; im Zahlteil liefen die Zeilen ineinander. Das PDF war richtig.

**Ursache:** Das Papier verkleinerte sich am Handy selbst mit `zoom` (`a4.py`, `max-width` 820 … 370 px). Safari macht Schrift dabei
nie kleiner als 9 px, den Zeilenabstand aber schon. Nachgestellt in WebKit 26.0: 29 überlappende Texte im Zahlteil, die Fusszeile
brach um. In Chrome ist dieselbe Seite sauber. Die blauen Nummern sind die Telefon-Erkennung des iPhones.

**Gebaut (Variante A, Entscheid des Inhabers):** Der Rahmen steht mindestens 826 px breit und wird als Ganzes verkleinert
(`lib/paper-fit`). Kein `zoom` greift mehr, auch alte Papiere sind richtig. Dazu der Knopf «Als PDF speichern» mit Wort.
Nachher auf 320 und 390 px in WebKit 26.0: 0 überlappende Texte, kein seitliches Schieben, Höhe genau.

**Verworfen:** das PDF am Handy zeigen (Chromium je Aufruf, einer zur Zeit; fällt er aus, sieht der Kunde keine Rechnung) und eine
eigene Handyansicht (zweite Darstellung, die abweichen kann).

**Abnahme:** auf einem echten iPhone, eine alte und eine neue Rechnung.
