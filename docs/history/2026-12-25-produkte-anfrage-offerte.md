# Produkte, Stufe 1: Aus der Anfrage wird die Offerte (25.12.2026)

**Auslöser.** Der Inhaber: «anfrage wird offerte / beim service keine sonderlösungen jetzt im moment». Bisher stand die Wahl des Kunden nur als Text in der Nachricht, und jemand tippte sie in den Auftrag ab.

## Was gebaut ist
- Migration 292: `messages.wish` hält die Wahl als Schlüssel (Produkt und Antworten, oder Teil und gesehener Preis; `{}` = nur Text). Auch eine aussortierte Anfrage behält sie bis «Kein Spam».
- `services/wishes`: der Entwurf (`draft`), genau ein Auftrag je Anfrage (`take`), der Vorschlag für die Vorlage.
- `GET /erp/inquiries/{id}/order` und `OrderIn.inquiry`; im Verlauf «Offerte erstellen», im Entwurf die Kachel «Anfrage».
- «Beantwortet» kennt neu auch die Offerte: eine Mail an den Kunden, die den Auftrag aus seiner Anfrage betrifft.

## Entscheide mit Abwägung
- **Ein Entwurf, kein fertiger Auftrag.** Von selbst angelegt wird nichts; der Weg ist derselbe wie «Neuer Auftrag».
- **Ein Richtpreis wird nie ein Preis.** Auch nicht der tiefste: das stünde sonst irgendwann ungeprüft auf einer Offerte.
- **Es gilt der Preis, den der Kunde sah**, auch wenn er am Artikel inzwischen anders ist. Ändern kann man ihn im Entwurf.
- **Die Vorlage wird abgeleitet statt eingestellt**: die letzte, die aus einer solchen Anfrage gewählt wurde, sonst die einzige mit Offerte.
- **Die Regel «beantwortet» gilt nur für Anfragen der Website** so. Sonst schlösse eine beliebige Mail zu einem Auftrag eine Frage, die noch offen ist.
- **Keine Menge auf der Website**: sie steht im Text des Kunden und ist im Entwurf ein Feld.

## Bekannte Grenze
Der Preis der Website ist inkl. MWST, die Position netto auf Rappen gerundet. Bei grossen Mengen weicht das Total darum um einige Rappen ab (10 Stück zu 480: 4'799.96).

## Geprüft
13 neue Tests, fünf davon gegen ihre Bug-Form gegengeprüft; alle Tests von Backend, Frontend und Website. Im Labor-ERP: Anfrage über das echte Formular (Kran mit Foto, Teil auf Französisch), Knopf, Entwurf, Doppelklick auf «Anlegen» (ein Auftrag), Verlauf am Auftrag samt Foto, am PC und am Handy. Nicht im Labor geprüft: der Versand einer Offerte über Gmail, er ist nur in den Tests nachgestellt.
