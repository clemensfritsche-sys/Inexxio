# 26.12.2026 – «Übernehmen» hing

**Gemeldet:** beim Übernehmen von fünf Ferien-Vorschlägen drehte der Knopf lange. Gebucht waren alle, je genau einmal.

**Ursache:** `handgriff-card.take` wartete nach dem Buchen auf `refetchQueries({ type: 'active' })`, also auf die langsamste
Abfrage der ganzen Seite. Die Invalidierung nach dem Schreiben hatte dieselben Abfragen schon gestartet: alles ging doppelt
hinaus. Das Warten hatte einen Grund (B13: ein Formular füllt sich nur einmal, die Ansicht muss mit neuen Werten beginnen).

**Der lange Stillstand (rund 30 s), am Server nachgestellt:** FastAPI gibt höchstens 40 Anfragen zugleich einen Thread, die
Datenbank 10 Verbindungen. Kommen etwa 50 Anfragen zugleich, halten zehn alle Verbindungen und warten auf einen Thread,
vierzig halten alle Threads und warten auf eine Verbindung, bis die Wartezeit von 30 s abläuft. Das doppelte Laden brachte
genau diese Menge. Dazu rechnete die erste Übernahme nach jedem Start 2 bis 3 s am Bauplan der Schnittstelle, und jede
hielt zwei Verbindungen statt einer. Ob es am 26.12. in Dev genau das war, ist nicht belegt (kein Zugriff auf die
Protokolle; Suchwort «QueuePool limit»).

**Dabei gefunden, schlimmer als das Warten:** wer kurz vor oder während der Übernahme ein Feld tippte, schrieb die
Übernahme wieder zurück, weil das Formular immer alle Felder schickt.

**Jetzt:** Getipptes speichern → buchen → «Übernommen» → die Seite lädt einmal → die Ansicht dieses Datensatzes beginnt neu,
wenn ihre Werte da sind und nichts Getipptes offen ist. Person, Firma und Auftrag schicken nur geänderte Felder. Geht die
Antwort verloren, sieht die Karte nach, ob gebucht ist.

Am Server: 100 Threads (mehr als die 80 zugelassenen Anfragen), der Bauplan wird gelesen statt gerechnet, und während der
Handlung hält die Anfrage keine Verbindung.

**Gemessen am Server** (1 CPU, 50 Abfragen und eine Übernahme zugleich, frisch gestartet): vorher 32–33 s, jetzt 0.4–1.2 s.

**Gemessen im Browser** (echte Personenseite in Chromium, Server nachgebaut: Buchen 0.3 s, jede Abfrage 2.5 s):

| | Knopf fertig | Name nach Übernahme mit getippter Telefonnummer |
|---|---|---|
| vorher | 3.0 s | zurück auf den alten |
| jetzt | 0.4–0.5 s | der übernommene, Telefonnummer auch |

**Verworfen:** mehr Verbindungen (die kleine Datenbank trägt sie nicht); eine immer laufende Instanz (kostet); ein grösserer Server (kostet laufend, verdeckt nur das doppelte Laden); die Ansicht sofort neu beginnen
(das Formular füllte sich mit alten Werten).
