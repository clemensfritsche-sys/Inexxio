# Diktieren live (23.12.2026)

**Auftrag des Inhabers:** auf Google Transcribe Live wechseln, gleich richtig, mit Experten; keine langen Aufnahmen, dafür Tondateien
hochladen; die KI darf dem Admin Bank- und Buchhaltungszahlen nennen (U55).

## Warum es langsam war
Vor dem Stopp wurde nichts abgeschrieben. Danach schrieb ein Modell ab, das zuerst überlegt, mit bis zu sechs Versuchen zu 50 s, und
das Mikrofon ging erst auf, wenn der Server den Beginn bestätigt hatte.

## Was gebaut ist
- Ein WebSocket am Dienst reicht den Ton an Google weiter und den Text zurück; der Browser behält eine Sicherheitskopie und schickt sie
  nur, wenn live etwas fehlte. Kein Wiederverbinden, kein Zwischenspeicher, keine Tabelle: weniger Teile als vorher.
- Tondateien auf demselben Weg (bis 14 MB).
- Verwerfen; gesendet wird erst, wenn der letzte Text dasteht.
- Gespräche der letzten sieben Tage (fünf) bleiben im «+» erreichbar. Vorher verschwand ein Gespräch, in dem die KI etwas gefragt hatte.
- Was die KI vor einer Websuche zu sich selbst sagte, steht nicht mehr in der Antwort: der Anbieter führt die Suche in derselben Antwort
  aus, und der Code nahm allen Text daraus.
- Die KI liest für den Admin die Routen von Bank, MWST, Bilanz, Jahresabschluss, Kosten und Ergebnis (`handgriff.BOOKS`), als er selbst
  und nur Zahlen, keine Dateien. Der Lohnlauf bleibt zu; die eigene Lohnseite einer Person las die KI schon vorher, für die Person und
  den Admin.

## Geprüft
Gegen einen nachgebauten Google-Server (`tests/test_dictation.py`), der Ton-Faden mit echten Sinustönen aus 44,1 und 48 kHz
(`scripts/dictation.test.mjs`).

## Was die unabhängige Prüfung fand (Server)
Der erste Bau meldete zu leicht «vollständig»: schloss Google nach dem Ende, oder kam nach dem ersten festen Satz ein zweiter, fehlte er
still. Jetzt gilt es nur, wenn Google noch da ist und 1,5 s lang nichts mehr kam (länger, wenn der Ton auf einen Schlag kam); sonst
schreibt der Server die Sicherheitskopie ab. Dazu: nur ein sauberes Ende zählt als ganze Abschrift · eine Pause des Anbieters zerteilt
keine Antwort mehr · eine Abweisung nach dem Verbinden meldet sich und pausiert · Anklopfen ohne Anmeldung löst keinen Alarm aus ·
höchstens zwei Aufnahmen am Stück zugleich.

## Was die Prüfung im Browser fand
In Chromium mit künstlichem Mikrofon, 360 px breit, vor und nach der Korrektur durchgespielt. Der Browser zählt jetzt die Sekunden, die
wirklich hinausgingen (`lib/dictation.gap`): startet der Ton-Faden spät oder setzt er aus, zählt die Sicherheitskopie – vorher galt der
lückenhafte Text als vollständig. Solange eine Aufnahme noch nicht Text ist, sind auch Kacheln, Gesprächsliste und Vorschläge gesperrt,
auch für die Tastatur (`inert`) – vorher ging sie mit einem Tipp auf «Auftrag» verloren. Eine Datei während des Diktats wird mit einem
Satz abgewiesen. Tippt jemand während «schreibt ab», steht nichts mehr doppelt. Enter hält das Diktat an (der Fokus bleibt im Feld). ■
bleibt am Handy im Bild. Leises Sprechen hält nicht mehr nach 30 s an.

**Zu wissen:** in Bank und Büchern steht der Lohnlauf als eine Zeile; eine Lohnzahlung, die jemand von Hand überweist, steht mit Namen im
Kontoauszug, und die KI des Admins liest sie wie er. Eine Aufnahme, die genau während des Rollouts läuft, geht verloren.

## Nicht geprüft
Der echte Google-Dienst: von hier gibt es keinen Zugang. Wie schnell der Text kommt und wie gut Google Mundart hört, zeigen erst echte
Diktate auf Dev; `first_ms` und `tail_ms` im `ai.call` messen es mit.

## Verworfen
- **Nur schneller abschreiben** (kürzere Stücke, anderes Modell): der Text käme weiter erst nach dem Stopp.
- **Der Browser spricht direkt mit Google**: das bräuchte einen Schlüssel im Browser und ginge am Deckel vorbei.
- **Azure, obwohl es Schweizerdeutsch als eigene Sprache kennt**: ein neuer Anbieter mit Vertrag und Schlüssel – erst, wenn Google nicht genügt.
