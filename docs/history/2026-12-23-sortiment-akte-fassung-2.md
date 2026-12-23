# Projektakte «Sortiment» – Fassung 2 (neu aufgesetzt)

> **Abgelöst am 23.12.2026** durch die Projektakte `docs/konzept/produkte.md`. Dieser Text bleibt wörtlich stehen, er gilt nicht mehr.

> **Kopfstatus:** Konzept 2 · **Vorschlag der Expertenrunde vom 16.12.2026**, nicht entschieden ·
> Entscheid: Inhaber · Lead: Claude. Ersetzt die Akte bis Fassung 27 (archiviert:
> `docs/history/2026-12-16-sortiment-akte-fassung-27.md`). Wie es zu dieser Fassung kam (sechs Experten,
> zwei Runden, Papiere wörtlich): `docs/history/2026-12-16-sortiment-expertenrunde.md`.
> Geprüft von einem unabhängigen Prüfer gegen den Code (`develop` c5e1f22); seine Korrekturen sind eingearbeitet.
> **Regel dieser Akte:** eine Seite je Stufe · höchstens 3 neue Begriffe je Stufe · Ausnahme = Mensch ·
> eine Stufe wird erst gebaut, wenn ihr Auslöser gemessen ist.

## Das Ziel in einem Satz

**Ein Kunde findet sein Teil mit Preis und schickt uns mit einem Klick eine Liste – und im ERP
entsteht daraus mit einem Klick genau der Auftrag, den wir heute von Hand anlegen.**

## Warum so (gemessen, nicht vermutet)

Produktion, 25 Tage seit Go-live: **344 Besuche · ~4 echte Anfragen · 0 Anrufe**; die Seite
Verschleissteile **9 Besuche**. Der Engpass ist **Gefunden-werden und «passt das Teil?»**, nicht das
Bezahlen. Eine Kasse wäre Technik ohne Kunden.

## Was gleich bleibt (bestehend, nichts daran ändern)

Auftrag = Stücke + Module · Zahlung (Offerte → Zusage → Rechnung, Karte/QR) · Bewegen ·
`/dokument` (annehmen, bezahlen) · Eingangsbestätigung · Anfrage-Formular mit Spamprüfung ·
Rückführung und Abweichung · Seriennummer auf jedem Papier (`voucher.serials_of`) ·
**Prozesskern unverändert** (`_pass`, `_finish`, `_derive`).

---

## Stufe 1 · «Zeigen und anfragen» – jetzt

**Neue Begriffe (3): Verkauf · Katalog · Liste.**

| Baustein | Was | Wo im Code |
|---|---|---|
| **Verkauf** (Abschnitt am Artikel) | eine änderbare Zeile je Artikel: Preis netto CHF · «auf der Website» ja/nein · Titel + ein Satz in de/fr/en/it (die KI schlägt fr/en/it vor; das Tor lässt nur vollständige durch, so bricht der Website-Build nie an einem Produkt). Bild = ein Dokument im Pflichtfeld `article.photo`. Preis-Geschichte steht im Log (Trigger), keine zweite. | neue Tabelle `article_sales`, Route `PUT /erp/articles/{nr}/sale`, Tor `sales.public_problem` ↔ `assert_public` |
| **Preis in den Beleg** | `price_of`: Modul ≻ am Beleg eingetragen ≻ **Artikel** – nur bei einer **Einnahme** in **CHF** (ein Lieferant nennt seinen Preis selbst). «Anbieten» trägt den Artikelpreis als gewöhnliche Eingabe am Beleg ein (`line_input`) – sonst wäre eine Offerte nach einer Preisänderung «überholt». | `voucher_head.price_of`, `voucher_offer.offer` vor `offered_hash` |
| **Katalog** | eine öffentliche Leseroute; der Website-Build macht daraus die Karten, ein kleines Skript tauscht **Preis und «ab Lager»** live aus (wie heute die Telefonnummer). «Ab Lager» ist **ja/nein**, keine Zahl, aus **einer** Ableitung (frei = `Freigegeben`, in keinem offenen Auftrag, bei uns – dieselbe wie `consumption.free_numbers`). Neues Produkt erscheint mit dem nächsten Release. Kein nächtlicher Ablauf. | `GET /api/v1/public/catalog`, `website/scripts/erp-catalog.mjs`, `scripts/catalog.ts`; `catalog.mjs` von Hand fällt weg |
| **Liste** | «+ Liste» an jeder Karte; die Liste (Nummer + Menge) liegt im Browser und geht als Feld `items` mit dem **bestehenden** Formular. Server prüft jede Zeile; die Eingangsbestätigung nennt die Liste; die Liste reist durch die Spamprüfung mit (auch bei «Kein Spam»). | `POST /api/v1/contact` + `items`, `inquiry.read`, `spam` |
| **Auftrag aus Anfrage** | an der Anfrage im ERP ein Knopf: öffnet den Auftrags-Entwurf mit den Zeilen (ab Lager), Zahlung (Einnahme, Preise vom Artikel) und Bewegen. **Fest gerechnet, keine KI rät Artikel oder Menge.** Ein Mensch prüft «passt das?» und gibt frei → Offerte → Kunde nimmt auf `/dokument` an. | **eine** Rumpf-Funktion `orders.draft_of` (herausgehoben aus `loop._draft`, die heute schon einen Auftrag kopiert); geöffnet über das bestehende `openDraft` – Stufe 2 nutzt dieselbe |
| **Nochmal** | Knopf am Auftrag: neuer Entwurf mit denselben Zeilen und Schritten («dasselbe wie letztes Mal»). | dieselbe `orders.draft_of`, Freigabe über `create_order` |

**Recht und Grenzen:** Preis **brutto inkl. 8.1 % MWST (Lieferung Schweiz)** gezeigt, darunter netto;
«Versand laut Offerte». Vertrag entsteht mit der Annahme der Offerte – wie heute. Ins Ausland rechnet die
Offerte wie heute (Anschrift entscheidet Satz, Währung, Zoll). Die stellende Gesellschaft wählt der Beleg
wie heute (`default_issuer`). Offerte, AB und Rechnung bleiben deutsch – auch für einen Kunden von `/fr`.

**Kosten-Budget:** 1 Tabelle · 1 Pflichtfeld · 3 Routen (Verkauf, Katalog, Nochmal) · 1 Formularfeld ·
1 herausgehobene Funktion · 2 kleine Stellen im Beleg (`price_of`, Festschreiben) · Kopie beim Ersetzen ·
**0 Änderungen am Prozesskern** · kein neuer Ablauf.

**Pflege:** nur die Teile, die wir wirklich verkaufen (Start 20–50). Je Teil: Preis, 1 Foto, Satz
(KI schlägt die vier Sprachen vor, ein Mensch übernimmt) – 5–10 Minuten.

**Erfolg nach 3 Monaten:** ≥ 15 Anfragen mit Liste · ≥ 60 % werden Auftrag · Anfrage → Offerte im Median
< 1 Arbeitstag · kein Preisfehler auf einer Rechnung.

---

## Stufe 2 · «Direkt kaufen» – erst mit Auslöser

**Auslöser (aus dem Log gezählt):** ≥ 20 Anfragen mit Liste im Monat, davon ≥ 80 % unverändert zum
Listenpreis angenommen – oder Anfrage → Offerte im Median über 1 Arbeitstag.

**Neue Begriffe (2): Bestellen · Bestellschlüssel.**

- Knopf «Bestellen» neben «+ Liste»: nur ab Lager, nur Schweiz/FL, nur angemeldet (Magic Link reicht).
- **Auftrag zuerst, dann Geld:** dieselbe `sales.order_form` → `create_order` → System sagt zu und stellt die
  Rechnung (Muster der Wiederholung) → Bezahlkarte. **Nie Geld ohne Beleg.**
- Bestellschlüssel mit eindeutigem Index: Doppelklick = ein Auftrag. Preis gezeigt ≠ Preis gerechnet →
  keine Bestellung, neuer Preis gezeigt.
- Nicht bezahlt nach 1 Tag → Aufgabe; ein Mensch storniert. AB und Quittung gibt weiter ein Mensch frei.
- **Entscheid des Inhabers nötig:** im Direktkauf stellt das System die Rechnung selbst (Abkehr von
  «jedes Papier durch einen Menschen» nur für diese eine Stelle).

## Stufe 3 · «Gerät» – erst mit echten Stücklisten

Die Adresse auf dem Etikett zeigt eine **Geräteseite**: Typ, Baujahr, die passenden Teile mit «+ Liste»,
Anleitung, «Kran steht? Anrufen». Erst, wenn Geräte mit Stückliste im ERP stehen – eine leere Teileliste
ist schlechter als eine Anfrage. Dafür tragen Instanz-Etiketten eine Adresse `https://inexxio.com/i/<nr>-<code>`
(Prüfcode gegen Durchzählen; der Scanner liest die Nummer darin schon). Ob schon ab heute, entscheidet der
Inhaber (ein Etikett hält 20 Jahre).

---

## Bewusst NICHT (rote Linien der Runde)

- **Kein Geld vor dem Beleg** – keine Kasse `order.checkout`, kein «erfüllen», kein Abgleich im Takt.
- **Keine Kette** Bau → Verkauf → Lieferung, keine «Weitergabe», kein «erwartet». Nicht an Lager = Anfrage.
- **Ein Preis, eine Stelle** – nie ein zweiter im Build, im Korb oder im Feed.
- Kein Lieferschein-Automat, keine Märkte/Währungen, kein Abo/Miete mit gemerkter Karte, kein Google-Feed,
  kein 3D auf der Website, kein Gastkauf mit Sonderregeln – bis ein häufiger echter Fall es verlangt.

## Befunde nebenbei (gelten unabhängig vom Sortiment → `docs/backlog.md`)

1. **Website-Anfragen liest die KI nie**: `follow` verlangt eine Gmail-Kennung, das Formular hat keine.
2. **Zahlung ohne Beleg bleibt still**: der Webhook gibt `unknown` zurück, ohne Meldung; Rückbuchungen
   (`charge.dispute.created`) kennt er nicht.
3. **«Annehmen und gleich bezahlen» ist kein Klick**: Karte geht erst nach der Rechnung, die ein Mensch stellt.

## Offene Fragen an den Inhaber

1. Stufe 1 so freigeben? (Verkauf · Katalog · Liste · Auftrag aus Anfrage · Nochmal)
2. Etiketten schon ab heute mit Adresse `inexxio.com/i/…` (½ Tag), oder erst mit Stufe 3?
3. Auslöser für Stufe 2 so festlegen?
4. Für Stufe 2: darf das System im Direktkauf die Rechnung selbst stellen?

## Prüffälle Stufe 1 (Soll vorher notiert)

1. Lohnunternehmer: 2 Rinnen + 1 Trichter auf die Liste → Anfrage mit 3 Zeilen → «Auftrag aus Anfrage» →
   Preise vom Artikel → Offerte → Annahme → Rechnung 30 Tage.
2. Preis 120 → 135, Offerte über 120 ist draussen → Annahme zu 120 geht.
3. Am Beleg Kundenpreis 110 eingetragen → schlägt den Artikelpreis.
4. «Auf der Website» ohne italienischen Satz → abgewiesen am Feld `texts.it`.
5. Foto mit Schloss → abgewiesen.
6. Artikel ersetzt → Nachfolger hat Verkauf und Foto, der alte fällt aus dem Katalog.
7. Liste mit einer Nummer, die nicht öffentlich ist → abgewiesen am Feld `items`, Satz nennt die Nummer.
8. Website-Build, ERP antwortet 404 (erstes Release) → grün mit Warnung; ERP 500 → rot, alte Seite bleibt.
9. Kunde ruft an «dasselbe wie letztes Mal» → «Nochmal» am alten Auftrag → Entwurf → Freigabe.
10. Anfrage mit Liste wird als Spam aussortiert, dann «Kein Spam» → die Liste ist noch da.
11. Lieferantenbeleg (Ausgabe) mit einem Artikel, der einen Verkaufspreis hat → kein Preis vorbelegt.
