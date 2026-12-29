# Stücke nach der Zusage, Lieferbedingung auf der Offerte (29.12.2026, U126)

**Anlass:** Ein Kran nach Mass für einen Händler im Ausland, durchgespielt in einer Testdatenbank von der Anfrage bis zur Lieferung.

**Gefunden**
- Die Lieferbedingung stand auf der Rechnung, nicht auf der Offerte. Aus «DAP Wels» liess sich nach der Offerte still «FCA Tuttwil» machen.
- Begann die Vorlage mit Stücken und steckte keines im Auftrag, liefen die Schritte am Auftrag selbst: Die Abnahme war erledigt
  und die Schlussrechnung kam an die Reihe, ohne dass ein Kran da war.
- «Neue Stücke» legte die Stücke mit dem Auftrag an, auch vor der Zusage. Wer absagte, liess ein Stück im Bestand zurück, das es nie gab.

**Gebaut** (keine Migration)
- Offerte: Zeile «Lieferbedingung» und Fingerabdruck; `offers.same` kennt die Form davor.
- `steps.Loaded.begin` hält Schritte, Aufgaben, Stand und «fertig»; die Aufgabe `pieces` gibt es nun auch mit Schritten. Wer früher
  ohne Stück einen Schritt erledigte, dessen Auftrag läuft weiter.
- `orders.make` legt die Stücke an: gleich mit dem Auftrag, bei Geld vorher erst danach, einmal je Auftrag.
- Zustand «Angefragt» (`order_states.ANGEFRAGT`); wer «zu Ende» meint, fragt `order_states.ended`.

**Zurückgestellt vom Inhaber:** ein eigenes unverbindliches Papier vor der Offerte. Der Vorschlag war: eine eigene Art Dokument am
Auftrag, ohne Annehmen, ohne «gültig bis», nie Grundlage von Zusage oder Anzahlung. Kein Häkchen an der Offerte: jede Stelle, die eine
Offerte liest, müsste es kennen.

**Soll:** `backend/tests/test_stuecke_nach_der_zusage.py`.

**Danach am selben Tag:** Auf jedem Papier mit Positionen heissen die Spalten «Einzelpreis» und «Gesamtpreis» statt «Preis EUR» und
«Betrag EUR» (Inhaber: das verstand niemand). Die Währung steht beim Total.
