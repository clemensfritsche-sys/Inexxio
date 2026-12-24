# Auftrag an die Expertenrunde «Produkte» (23.12.2026)

INEXXIO GmbH (Schweiz, Maschinenbau, ca. 10 Leute): Kranbau (Heukrane, Hallenkrane), Fahrzeugbau (Fahrmischer, Trommeltausch,
Verschleissteile), Service. Eigene Website (Astro, `website/`) und eigenes ERP (`backend/`, `frontend/`) in diesem Repo.

## Was der Inhaber will (sinngemäss, nichts davon weglassen)
1. Ein universeller Bereich auf der Website für Produkte: eigene Seite, in den Bereichen, überall. Detailseiten. Robust, einheitlich, flexibel.
2. Bestellen mit minimalen Klicks. Vorbild Tesla (komplexes Produkt, wenige Klicks), auch Amazon.
3. Produkte für alle und Produkte nur für eine Person oder Firma, mit derselben Oberfläche («für Sie zugeschnitten»).
4. Gefunden werden: Google Shopping, später Amazon usw.; breite Schnittstelle vorbereiten. SEO, Marketing, perfekte Präsentation.
5. ERP ist Master: Bilder, Texte, Preise, Rabatte, alles im ERP gepflegt, wohl am Artikel.
6. Verfügbarkeit, Lieferzeit, Preise, Währungen, Kaufkraft je Markt (vielleicht automatisch), Kauf, Miete, Abo, Lager, auf Anfrage.
7. Lebenszyklus: neu, ersetzt, aus dem Sortiment, Preisänderung. Kleine interne Änderung (z. B. neue Prüfung) = neue Fassung: was merkt der Kunde?
8. **Der Knackpunkt für ihn:** Jemand bestellt. Was passiert im ERP? Wer legt den Ablauf fest? Ist Verkaufen immer gleich? Logistik, Spedition
   als Ausgabe, Lieferzeit, Vorauszahlung, Teilzahlung, Storno.
9. Bilder, Videos, 3D-Ansicht: Onshape direkt einbinden oder exportieren und selbst zeigen? Soll schön aussehen.
10. Anleitung, Sicherheitsnachweise, Zertifikate, Konformität: wie zeigen, wie verknüpfen.
11. Kunde sieht seine Seriennummer (Stück).
12. Herzensthema Ersatzteile: Kunde oder Servicetechniker hat in Sekunden das richtige Teil und kann es anfragen oder bestellen. Digitaler Zwilling:
    das 3D-Modell seines Krans, Teil anklicken. Wie fein (Schraube, Rolle, ganzer Rollenträger, beides)? Vorbild Liebherr.
13. QR auf der Maschine führt auf eine Webseite mit allem zu diesem Stück; auch QR auf Komponenten (Motor).
14. Fotos: er liefert ordentliche, keine Profi-Fotos. KI bereitet sie dezent und einheitlich auf (Gemini Bildmodell). Auffallende Bildsprache, Idee «Bogner Fire+Ice».
15. «Meine Gedanken sind nur Gedanken. Macht daraus ein viel besseres Konzept, und denkt an das, woran ich nicht denke.»

## Seine drei Grundsätze (alle zugleich, Zielkonflikte offen benennen)
Funktioniert extrem stabil | so einfach wie möglich | so günstig wie möglich, so teuer wie nötig.

## Gemessene Tatsachen
- Produktion heute: **0 Artikel im ERP**. Website live seit 23.11.2026: 454 Besuche in 33 Tagen, davon 85 aus der Schweiz, 2 echte gezählte Anfragen, 0 Anrufe,
  Google-Suche 29 Besuche, Seite Verschleissteile 13 Besuche.
- Der ERP-Kern wurde seit der letzten Runde (16.12.) **komplett neu gebaut** (E0 bis E15). Alte Papiere reden vom alten Kern (Module, Einzelinstanz). Der gibt es nicht mehr.
- Schon da: Artikel mit Fassungen, Stück mit Nummer, Ort, «Enthält/Steckt in», Vorlage mit Schritten und Verrechnungsart, Offerte mit Zusage per Link, Anzahlung,
  Schlussrechnung, Karte (Stripe), QR-Rechnung, CHF und EUR, MWST nach Ort der Leistung, Zoll, Lieferschein, Lieferabo und Miete (E15), Konformitätsmappe am Stück,
  Widerruf (`domain/withdrawal`), Onshape-Anbindung mit STEP, 3D-Betrachter im ERP, Etikett mit QR, Lieferzeit aus echten Läufen (`services/leadtime`), Konto, Magic Link,
  vier Sprachen, KI-Tür mit Tagesdeckel.

## Pflichtlektüre
`CLAUDE.md`, `docs/stand/stueck-und-artikel.md`, `docs/stand/geld-und-auftrag.md`, `docs/stand/website.md`, `PROCESS_CORE.md` (nur Teile zu deinem Thema),
`docs/konzept/sortiment.md` (Fassung 2) und in `docs/history/2026-12-16-sortiment-akte-fassung-27.md` nur Kapitel 4 (Themenkarte) und 6 (64 Entscheide des Inhabers).
Frühere Entscheide des Inhabers gelten, bis du **begründet** eine Änderung vorschlägst; nenne dann die Nummer (E…).

## Form deines Papiers
- Datei `docs/history/2026-12-23-produkte-expertenrunde/<deine Nummer>-<thema>.md`, höchstens 170 Zeilen, Deutsch, Schweizer Schreibweise (nie ß), einfache Sätze.
- Aufbau: 1 Kernaussage in drei Sätzen | 2 Konzept (konkret: Felder, Abläufe, Zustände, was der Mensch sieht) | 3 Anknüpfung im Code (`datei:zeile`, selbst nachgesehen) mit «gibt es» und «fehlt» |
  4 Woran der Inhaber nicht gedacht hat | 5 Entscheide, die er treffen muss (je 2–3 Varianten, deine Empfehlung) | 6 Was bewusst nicht | 7 Risiken und wo du unsicher bist |
  8 was in einem klickbaren Bild gezeigt werden muss.
- Tatsachen von aussen nur mit Quelle (URL) und Abrufdatum. Was du nicht belegen kannst, als Annahme kennzeichnen. Nicht raten.
- Du änderst keinen Code und committest nichts. Rückmeldung an den Lead: höchstens 25 Zeilen mit den wichtigsten Aussagen und offenen Entscheiden.
