# 24.12.2026 – Papiere in vier Sprachen, Firma für Google und Bing

Entscheide U81–U84 (`docs/aenderungsakte.md`).

## Was und warum
- **Sprache der Papiere.** Ein Wörterbuch je Sprache mit dem deutschen Text als Schlüssel (`domain/tongue`), wie auf der Website und im
  Konto. Die Sprache liegt im Kontext (`speaking`), nicht als Parameter in jeder Stufe der Vorlage. Verworfen: Vorlagen je Sprache
  (vier Stellen je Regel) und eine Übersetzung durch die KI beim Ausstellen (niemand hätte sie gelesen).
- **Beleg** (`vouchers.language`, 272) und **Dokument** (`documents.language`, 273). Ein Wechsel ändert nichts Ausgestelltes und macht eine
  Offerte nicht «verändert».
- **Übersetzung eines verfassten Dokuments**: Entwurf der KI, Ziffern und Abschnitte nachgezählt, Verweis aufs Original, keine Unterschrift.
- **AGB, Datenschutz, Impressum**: gleichzeitig hier und auf `develop` übersetzt (`2026-12-24-rechtstexte.md`). Es gelten die dortigen, vom
  Inhaber freigegebenen Texte und ihre Ablage; die hiesigen sind weg. Die Wörter um den Text kommen aus dem einen Wörterbuch.
- **Eine Mail, eine Sprache**: beim Zusammenführen fiel auf, dass Betreff und Satz dem Beleg folgten, Kopf und Gruss aber der Person. Jetzt
  entscheidet `sending.mail_language` für alles.
- **Google und Bing**: Öffnungszeiten und Maps-Link am Datensatz der Gesellschaft (271), IndexNow nur in Produktion und nie ein roter Lauf.
- **Betriebsanleitung**: der Prüfpunkt nannte die Sprache des Kunden; verlangt ist die Amtssprache am Einsatzort (PrSV Art. 8).

## Geprüft
Deutsche Papiere vorher und nachher verglichen (Vorlage Zeichen für Zeichen; 21 Geldpapiere in Text und Aufbau). Jede Art in fr, en, it
gerendert und angesehen. Unabhängig geprüft: Übersetzungen und Code.

## Offen
Gegenlesen durch den Inhaber vor dem Release. Der Maps-Link fehlt noch im ERP. Amtliche Titel der MaschV vom 4.12.2026 in fr/it.
