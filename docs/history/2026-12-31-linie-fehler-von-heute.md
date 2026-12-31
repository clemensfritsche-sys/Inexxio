# Die Linie, Schritt 1: Fehler von heute (31.12.2026)

**Warum.** Der Inhaber will Aufträge, Bestellungen und Verrechnung als eine Linie sehen. Dafür wurden 738 Fälle
durchgespielt (638 direkt auf der Linie, 33 mit Umweg, 53 auf einer anderen Seite, 14 gehen nicht). Dabei kamen Fehler
des heutigen Stands heraus. Sie sind hier zuerst behoben, ohne die Linie selbst.

## Behoben
- **Stück:** Angefangenes lässt sich nicht mehr loslassen (es wurde frei und verkaufbar); «gab es nie» für zu viel
  Angelegtes; Verschrottetes zurücknehmen; ein Los im laufenden Auftrag teilen; Nacharbeit bucht Material nicht zweimal.
- **Rechnung und Zustand:** Mit 18 von 20 (oder 0 von 20) hält die Schlussrechnung an und der Auftrag läuft weiter
  (`finish.short_many`). Auswege: nachliefern oder «Nur Geliefertes verrechnen» mit Grund, auch wenn eine Position ganz entfällt.
- **Einkauf:** Der Rest einer Teillieferung bleibt bestellt; «Kommt nicht mehr»; bei Bestelltem zuerst der Eingang der
  Lieferung statt «gefunden»; abgelaufene Betriebsmittel werden abgewiesen; Vorlauf am Papier; Einstand nachtragen;
  Lieferantenrechnung gegenbuchen und neu buchen.
- **Geld und Prüfung:** Doppelt gesendeter Auftrag und Teilrechnung fragen nach; Garantie zählt ab Verkauf, eine Reparatur
  deckt nur ihre Arbeit; die Rücknahme eines reparierten Geräts gehört zum Verkaufsauftrag; mündliches Ja durch jedes
  Personal; allein prüfen mit Grund.

## Geprüft und nicht geändert
- **Abholer aus dem Ausland:** Der vermutete Fehler «8.1 %» ist keiner. Bei Lieferadresse im Ausland ist nur die steuerfreie
  Ausfuhr wählbar, so verlangt es `mwst_soll.md`. Offen ist, ob 8.1 % wählbar sein soll, wenn der Nachweis fehlt.

## Folgen nach dem Ausrollen
- Alte, nur teilweise gelieferte Bestellungen erscheinen wieder als offen, bis jemand «Kommt nicht mehr» sagt.
- Frühere Rücknahmen an einem Reparaturauftrag bleiben, wie sie gebucht sind.

## Was die unabhängige Prüfung fand (alles vor dem Mergen behoben)
- Gegenbuchen über Neujahr zählte Vorsteuer und Aufwand in einer Periode doppelt; die Gegenbuchung trägt jetzt den Tag des Belegs.
- Nach «Nur Geliefertes verrechnen» konnte eine andere Position die Rechnung aufhalten.
- «Gab es nie» umging die zweite Person beim Verschrotten; es geht nur noch, wenn am Stück nie etwas erledigt war.
- Abgeteilt wird nur, wovon mehr als eines da ist, nie Verkauftes; nach der Schlussrechnung Zurückgenommenes bleibt gesperrt.
- Lieferzeit bei Teillieferungen, behaltene Überzahlung, Einstand eines reparierten Geräts, abgelaufenes Prüfmittel beim Prüfen.

## Schritt 2: eine Kontrolle, bevor etwas hinausgeht
Schluss, Versand, Umlagern und Eingang beim Kunden fragen dieselbe Stelle (`services/going_out`). Die erste Fassung riet, wer
Kunde, Lieferant oder unbekannt ist, und liess zehn Wege offen (Kiste mit gesperrtem Inhalt, Kunde A zu Kunde B, Schweissen nach der
Prüfung). Sie wurde nicht geflickt, sondern vereinfacht: als geliefert nie Gesperrtes, sonst alles Offene nur mit Grund, bei jedem
Empfänger gleich. Der Gang zu einem Schritt «Auswärts» braucht keinen Grund, er ist die Arbeit.

## Schritt 3: die Linie zeigen
Auftrag und Vorlage zeigen eine senkrechte Linie statt Schrittliste, Stufenleiste und Geld-Zeitlinie. Auf der Linie steht, was
dazukommt (Offerte und Ja, Anzahlung, Schritte, Ware hinaus, Rechnung, Bezahlt), daneben mit Grund und Name, was schiefging; ein Schloss
steht dort, wo etwas aufhält. Es ist eine Ansicht des Heutigen: mehrere Raten, freie Punkte und die Einkaufslinie sind nicht gebaut.
Dazu «Ich muss warten» (U136): ein Termin mit Grund, Migration 300. Im Browser geprüft mit 16 erfundenen Aufträgen bei 1280 und 390,
auf Seitwärts-Rollen bei 360 Pixel; ebenso die Fragen nach dem Grund aus Schritt 2 (Schluss, Umlagern, Eingang).
Die erste Fassung rechnete den Stand selbst nach und sagte in Sonderfällen Falsches (Haken ohne Ja, Storno ohne die Überzahlung, «Zahlung
erfassen» am falschen Punkt). Seither sagt der Server, was dran ist (`MoneyOut.turn`); Linie, Aufgaben und roter Knopf folgen ihm, und
Invarianten halten es fest. Zweite unabhängige Prüfung mit rund 60 Aufträgen: freigegeben.
