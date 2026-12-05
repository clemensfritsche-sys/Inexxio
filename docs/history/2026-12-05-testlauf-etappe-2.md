# Testlauf «Kundengeschenk Bogenbrücke» – Etappe 2 (05.12.2026)

Befunde aus dem Testprotokoll (Claude Doc «Testlauf», B1–B55). Etappe 2 = die klaren Fehler,
nach dem Grundsatz: **die Ursache finden, eine allgemeine Regel bauen, keine Einzelkorrektur.**
Freigabe des Inhabers: «Etappe 2 neu» (B51 gegen meine Empfehlung als Pflicht bei Ware).

| Befund | Ursache | Regel |
|---|---|---|
| B30 | Zuschlag verlangte unsere MWST-Nr. auch beim Einkauf; der Knopf fehlte, statt gesperrt zu sagen warum | Unsere MWST-Nr. braucht nur ein Papier, das wir stellen (`voucher_rules.gaps`); `next_action` kennt «agree», der Knopf steht gesperrt mit dem Satz (`gapsWord`) |
| B35 | «Offerte erfassen» mit Papierflieger bei einer Ausgabe | ein Symbol aus `paper_verbs` (`paperIcon`) für alle Knöpfe |
| B48 | Ein Beleg ohne Stücke und ohne Angebot wollte storniert werden | «Entfällt» als Ableitung (`voucher.lapsed`): kein Knopf, keine Aufgabe |
| B29 | Die Zahlung fehlte im Katalog der KI (Route offen für alle Angemeldeten) | eine ERP-Route, die jede angemeldete Person nimmt, ist für das Personal eine Handlung |
| B43 | Ein Vorschlag, der auf einen wartenden wartet, probte ohne die Kette | der Probelauf nimmt die ganze Kette davor (`handgriff._chain`, das Tiefste zuerst) |
| B46 · B51 | Dienstleistung verlangte Grösse und Gewicht; Zolldaten fehlten erst beim Export | Pflicht zur Freigabe: Ware = Abmessungen, Gewicht, HS, Ursprung; Dienstleistung nichts davon |
| B40 | Datum nur mit Punkten | `parseDay` nimmt «031226», «3.12» …; `typeDay` setzt die Punkte |
| B37 | Zahlung ohne Datum | Feld «Datum» (vorbelegt heute) an der Zahlung |
| B52 | Jedes freigegebene Papier ging per Mail | «Mail an Partei senden» / «Nur ablegen» (`mail: false`) |
| B39 · B41 · UID | Die Dokumenten-KI las Felder «wie gedruckt», ohne die Regel des Feldes; aus dem Modul geöffnet, las sie die Felder oft gar nicht | je Art eines Feldes EIN Satz für die KI und EIN Leser (`reading.clean`: Datum, Betrag, MWST-Nr.); aus dem Modul geöffnet sagt der Auftrag, zu welcher Anforderung es gehört |

**Verworfen:** B47 (schon behoben, `e3e9b4a6`); B43 Teil 1 (Suche nach Name) nicht
nachvollziehbar; Storno im Entwurf (B48) – es ging nichts hinaus, also gibt es nichts zu
stornieren.

**Offen für Thema 4/Arbeitsschritt:** B51 trifft auch Ware, die nie die Grenze sieht (z. B. ein
Artikel «Lagerplatz», B38) – sie braucht dann Platzhalter. Gehört zur Frage nach einer dritten
Art (Betriebsmittel, B4).

**Gemessen:** jede neue Regel hat einen Test, der an ihrer Bug-Form scheitert (gegengeprüft:
B30, B48, B52, B29, B46/B51, Lesen). Backend 960 grün; lokal rot nur
`test_the_seal_notices_a_later_change` – auch ohne diese Änderungen (Reste der lokalen DB).
