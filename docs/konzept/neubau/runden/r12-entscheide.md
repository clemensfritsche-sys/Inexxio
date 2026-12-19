# Runde 12 – Entscheide des Inhabers (18.12.2026)

1. **Umbau ohne Rückwärtskompatibilität.** Prod (gelesen 18.12.2026): 0 Aufträge, 0 Artikel, 0 Instanzen.
   Was besteht und aufrufbar bleiben muss: Personen, Firmen, eigene Gesellschaften, ~55 Dokumente
   (Versicherungsofferten, Fahrzeugausweise, Personaldaten, Arbeitsvertrag Th. Stämpfli 2027, AGB/Datenschutz),
   Kommunikation, Zeit/Lohn-Angaben. Dev: Datenverlust egal. → Prozess/Artikel/Instanz/Beleg dürfen grob neu gebaut werden.
2. **Selbstprüfung offen lassen**: mal prüft der Schweisser selbst, mal jemand anderes → Einstellung je Schritt,
   keine feste Regel «nicht dieselbe Person».
3. **EU-Maschinenverordnung (2023/1230) gleich beachten**, obwohl Schweiz.
4. **Stunden je Person auswerten: erlaubt.**
5. **Test mit den eigenen Leuten**: ja, gut vorbereitet.
6. **Treuhänder/Steuerberater** als Experte dazu.
8. **(Runde 13)** Neues Prozessmodell (Start · Schritte · Schluss) übernehmen und in den Prototyp einbauen, Tore und
   «wenn – dann» zeigen. **Buchhaltung wird selbst gebaut** (gegen den Rat des Teams) – jetzt vorsehen, noch nicht bauen.
   Offene Fragen zum Prozessmodell → Expertenteam. Frage: warum sind Arbeiten und Zuschneiden verschiedene Elemente?
9. **(Runde 13, Antworten)** Schweissaufsicht/Prüfung nimmt der Inhaber ab; Fähigkeiten sollen frei zuordenbar sein.
   Fristen nach Betriebsstunden (Kompressor 500 h) wären «perfekt», Daten anzapfen schwierig → offen, Vorschlag: Ablesen von Hand.
   MWST: **effektive Methode**, nicht Saldosteuersatz.
10. **Fassung = Objektnummer mit Strich** («100000245-3»), keine Buchstaben in Nummern (kein «F3»). Erste Fassung
   trägt «-1». Damit ist F3 (Nummer vs. Fassung) entschieden: Fassung, geschrieben als Nummer-Strich.
11. **Betriebsstunden**: Ablesen beim Service (D), eigene Wartung und Händler beide abbildbar (Wahl der Service-Vorlage).
12. **Abos** (r13-abo.md): überall die Empfehlung – verpasste Lieferungen nur die älteste + Aufgabe; Lieferstopp als
   Aufgabe, Mensch entscheidet; Miete **monatlich** (kann sich ändern), Kaufoption zum Restwert ohne Anrechnung.
13. **Grundsatz Wörter (18.12.2026):** Das System ist allgemeingültig, nicht auf INEXXIO/Werkstatt zugeschnitten.
   Kernwörter allgemein; Spezifisches (Fähigkeiten usw.) sind Daten des Betriebs. W34 (Wort für Anlagegut) entscheidet
   das Expertenteam. Rechnungsnummer (Inhaber: alte Logik = Auftragsnummer) und W19 → Expertenteam.
14. **Entscheid 4 (Bauplan):** Das alte System wird auf Prod nicht für Rechnungen genutzt, bis der Neubau steht.
15. **Entscheid 5 (Bauplan):** Release-Fenster offen lassen, kein fester Rhythmus. (Hinweis Claude: nur um den Lohnlauf
   keine Umbauten auf Prod.)
7. **Unzufrieden**: (a) Prozess planen/definieren ist «völlig chaotisch und wirr» – er weiss nicht, was was ist und wie
   die Steps zu definieren sind. Beispiel Screenshot: Satz «Rechnung · Rechnung – Antwort erledigt. Macht jemand mit
   Verrechnen. ⛨ Pflicht · einmal · ohne Termin · immer ✕ Entfernen»; «Lieferschein · Bewegen».
   (b) ERP-Feed: er will **one single source of truth and interaction** – eine Handlung steht nur an ihrem Datensatz
   («Scannen» links im Feed stört: Auftrag öffnen, dort ist der Scan-Knopf). Immer dieselben Muster.
