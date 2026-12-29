# Schneller ausrollen (29.12.2026, U124)

**Gemessen** an neun Läufen: Prüfung vor dem Mergen 8 Minuten, Dev 10, Produktion 10, zusammen rund 28. Davon rund 21 Minuten dieselben
Backend-Tests, dreimal für denselben Baum-Hash. Mitte November dauerte ein Dev-Lauf 4.8 Minuten; gewachsen sind die Tests (rund 3460),
nicht das Ausrollen (2 bis 3 Minuten).

| Entscheid | Warum, und was verworfen wurde |
|---|---|
| Der Deploy lässt das Gate aus, wenn genau dieser Inhalt eben bestand | Verglichen wird der Baum-Hash, nicht der Commit: ein Merge ohne fremde Änderung hat denselben |
| Nur ein Lauf, in dem die Tests wirklich liefen, zählt, höchstens 24 Stunden alt | sonst verlängerte ein übersprungener Lauf den Nachweis endlos; manche Tests hängen am Tag |
| Im Zweifel wird geprüft | fällt die Frage aus (GitHub antwortet nicht, kein Recht), läuft alles wie bisher |
| Vier Teile statt zwei | mehr Teile bringen wenig: je Teil rund 45 Sekunden Einrichtung. Verteilt wird nach Dateigrösse ausgeglichen statt reihum: der längste Teil fiel lokal von 337 auf 249 Sekunden |
| Nicht: weniger testen | die Tests schützen Geld, Lohn und Buchhaltung |

**Preis:** vor der Produktion läuft kein zusätzlicher Testlauf mehr. Gebaut wird weiterhin je Umgebung, und `check-schema.sh` prüft danach.
