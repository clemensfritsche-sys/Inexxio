# Produkte: Expertenrunde und klickbares Muster (23.12.2026)

**Anlass.** Der Inhaber will Produkte auf der Website verkaufen, vom Trichter bis zum Kran, mit Ersatzteilen in 3D und einem QR-Code an jedem
Gerät. Er will zuerst sehen, wie es aussieht, und durch alle Themen geführt werden.

**Ablauf.**
1. **Sechs Fachleute** schrieben je ein Papier, gegen den Code geprüft: Bestellung im ERP | Kauferlebnis | Ersatzteile und QR | Recht und MWST |
   Preise und Märkte | Bilder und Pflege.
2. **Der Gegner** (Papier 7) las alle sechs, entschied 23 Widersprüche, strich zusammen und stellte die kleinste erste Stufe auf.
3. **Der Prüfer** (Papier 8) kontrollierte 15 Aussagen am Code, die wichtigen mit Tests in einer Kopie. Dabei kamen Lücken zum Vorschein, die schon
   heute bestehen (`docs/backlog.md` «Produkte: Befunde»).
4. **Zusammenführung** zur Projektakte `docs/konzept/produkte.md`.
5. **Muster:** Artefakt «INEXXIO Produkte» (https://claude.ai/artifact/ArU5QB9nLGawcTZzKmVMwL). Kopf, Fuss, Stylesheet und Rubrikseite stammen aus dem
   gebauten Stand der Website, der ERP-Bildschirm aus einer Aufnahme des laufenden ERP mit erfundenen Daten. Neu gezeichnet sind nur die neuen Teile.

Papiere und Auftrag wörtlich: `docs/history/2026-12-23-produkte-expertenrunde/`.

## Der strittigste Punkt
Auftrag zuerst oder Geld zuerst. Papier 1 wollte den Auftrag vor der Zahlung und 30 Minuten Frist, der Prüfer das Stück vor der Zahlung greifen, der
Gegner einen Bestellzettel. Gewählt: **Bestellzettel, dann Geld, dann alles in einem Schritt.** Kommt eine TWINT-Zahlung nach dem automatischen
Storno, weist `payments.record` sie heute ab, und das Geld wäre da, ohne gebucht zu sein. Den Nachteil (zwei Käufer, ein letztes Stück) deckt die Regel
«Direktkauf erst ab zwei freien Stücken».

## Verworfen
- Auffälliger Funken-Look für den ganzen Katalog: unruhig, und Kaufbilder brauchen einen ruhigen Grund.
- KI malt das Teil neu: Das Bild muss zeigen, was geliefert wird.
- Onshape einbetten: Die Seite erlaubt keine Einbettung. Darum Export und eigener Betrachter.
- Preise nach Kaufkraft des Landes.
- Zehn Bausteine gleichzeitig beginnen. Daran starb die Akte «Sortiment».

## Nicht geprüft
Kein echter Aufruf an Stripe oder Onshape, keine Rechtsberatung, kein Test mit Kunden. Das 3D-Modell im Muster ist vereinfacht gezeichnet.
