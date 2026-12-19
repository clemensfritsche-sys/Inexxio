# Experte 4 · Inhaber & Betrieb – Positionspapier Runde 1

## 1 · Kurzurteil

Die Akte baut einen Amazon-Shop für eine Firma, die heute Trommeln tauscht, Heukrane betreut und Rinnen verkauft –
64 Entscheide, fünf Kern-Änderungen und eine Auftragskette (Bau → Verkauf → Lieferung) für einen Fall, der bei uns
vielleicht zehnmal im Jahr vorkommt. Das ERP kann **heute schon** fast alles, was ein Verkauf braucht: Offerte mit
Preis, Mail mit Link, «Annehmen» und **mit Karte bezahlen** auf `/dokument`, Rechnung, QR, Mahnung – es fehlt
nur der **Preis am Artikel** und eine **Liste mit Preisen auf der Website**. Stufe 1 ist darum kein Shop, sondern
«Preis zeigen, Bestellwunsch annehmen, mit dem bestehenden Auftrag abwickeln» – baubar in wenigen Wochen, ohne
eine Zeile im Prozesskern.

## 2 · Kosten-Nutzen je Baustein

Schätzungen (keine Umsatzzahlen im Repo; Annahme: Ersatz-/Verschleissteile CHF 100–2'000 je Bestellung,
Maschinen/Krane/Trommeltausch fünfstellig und immer Beratung).

| Baustein (Akte) | Nutzen | Bau | laufend | Urteil |
|---|---|---|---|---|
| Preis am Artikel (`price_of` hat die Lücke schon: «Ein Preis am Artikel … kommt hier als nächste Quelle dazu», `services/voucher_head.py:94`) | Offerte in 2 statt 10 Min., Preis auf der Website = weniger Rückfragen | klein (1 Feld, 1 Quelle) | Preise 1×/Jahr nachziehen | **jetzt** |
| Teile-Katalog aus dem ERP statt `website/src/config/catalog.mjs` (heute 4 Teile, von Hand) | Website zeigt, was wir haben, mit Preis | klein–mittel (Export beim Build, wie `export-erp.mjs`) | null, ERP ist Master | **jetzt** |
| «Bestellen» → Anfrage mit Artikel + Menge (heute «Teil anfragen» mit Name im Text, `PartCatalog.astro:22`) | strukturierte Anfrage; die KI bereitet den Auftrag vor (`services/follow.py` liest jede Formular-Mail) | klein | – | **jetzt** |
| Korb im Browser, Mehrfach-Bestellung | erst nötig bei vielen Positionen | mittel | – | später |
| Kasse «erst zahlen, dann Aufträge» (E54, Fassung 27: Checkout-Ereignis, Erfüllen, Abgleich im Takt) | Bestellung ohne Mensch – lohnt erst ab ~20 Bestellungen/Monat | gross, heikel (Geld ohne Auftrag) | Support bei Fehlfällen | **später**, Auslöser unten |
| Kette Bau → Verkauf → Lieferung, Weitergabe, «erwartet» (E43–E47, E64) | ein Mensch legt heute 2 Aufträge in 3 Minuten an | gross, Kern | jede Ausnahme eine neue Regel | **nie** (so wie beschrieben) |
| Lieferschein (E51/E59, Fassung 27) | Spediteur, Export, Garantie brauchen ihn | mittel (ein Papier mehr aus `a4.py`) | – | **später**, wenn Pakete regelmässig gehen |
| «Ihre Bestellung» `/bestellung` | Stand für den Kunden | mittel | – | später; `/dokument` reicht in Stufe 1 |
| Preise je Markt, Währungen, Kaufkraft (C2/C3, E26) | Ausland ist heute ein Einzelfall | mittel | **hoch**: Kurse, Rundung, je Markt pflegen | **nie** als Regel – Fremdwährung macht der Beleg schon aus der Anschrift |
| Miete, Abo mit gespeicherter Karte (E42, E57) | INEXXIO 365 ist ein Servicevertrag, kein Warenkorb-Abo | gross (Stripe Customer, Belastung im Takt, Mahnlauf) | Ausfälle, abgelaufene Karten | **später**; 365 läuft heute als Wiederholung mit QR-Rechnung |
| Übersetzung jedes Produkts in 4 Sprachen (E3, E13) | FR/IT-Kunden für Verschleissteile? unbelegt | klein (KI) | **hoch**: Gegenlesen je Text, je Preis- oder Textänderung | Stufe 1: nur die Website-Sprachen, die eh gebaut werden – also ja, aber **nur für die ~30 Teile** auf der Liste |
| Fotos/KI-Bildaufbereitung für ~1'000 Artikel | Verkauft ohne Foto nichts | Foto ~15–20 Min./Teil → 1'000 Teile ≈ 300 h | jedes neue Teil | **nur die Renner** (30), Rest ohne Bild = nicht auf der Website |
| QR → Geräteseite (E16, E32) | Wiederkauf Ersatzteile, Service-Anfragen am Kran | mittel | Etiketten drucken, kleben | **Stufe 3** – guter Hebel, aber erst wenn Teile bestellbar sind |
| Teilebaum/digitaler Zwilling, 3D | schön | gross | Stücklisten aller Stufen pflegen | **nie**, bis ein Kunde danach fragt |
| Google Shopping, Amazon, GTIN | B2B-Nische, Konkurrenz zeigt Preise | mittel | GS1-Gebühr, Feed-Pflege, Retouren-Regeln | **nie** in Sicht |
| «Nur für» (persönliche Produkte, E12/E18) | Projekte laufen heute über Offerte von Hand – das *ist* «nur für» | mittel | – | **nicht nötig** |

## 3 · Mein Konzept

**Ziel in einem Satz:** *Ein Kunde, der sein Verschleiss- oder Ersatzteil kennt, sieht den Preis und bestellt es
mit einem Formular – und wir wickeln es mit dem Auftrag ab, den es schon gibt.*

**Stufe 1 – «Preis und Bestellwunsch»** (3 neue Begriffe: *Verkaufspreis*, *auf der Website*, *Bestellwunsch*)
1. **Verkaufspreis am Artikel** (netto CHF, eine Zahl, ändern = neuer Wert mit Datum im Log; kein Markt, keine
   Staffel). Er wird die zweite Quelle in `voucher_head.price_of` (Modul-Vorgabe ≻ Artikelpreis ≻ eingetragen).
2. **«Auf der Website»** = Ja/Nein am Artikel; ja geht nur mit Preis, Foto, Text (Pflicht wie
   `articles.missing_for_release`). Der Build der Website liest diese Artikel und ersetzt `catalog.mjs`. Brutto
   für Private wird angezeigt (Preisbekanntgabe), gerechnet bleibt im Beleg.
3. **Bestellwunsch** = das bestehende Kontaktformular mit Artikelnummer und Menge als Feldern (nicht im Freitext).
   Es bleibt eine Anfrage (Spamprüfung, Person, Eingangsbestätigung – alles gebaut, `services/inquiry`). Die KI
   bereitet daraus den Auftrag mit Zahlungsmodul vor (`services/follow.py`); ein Mensch übernimmt.

Kein Korb, keine Kasse, keine neue Auftragsart, keine Kern-Änderung.

**Was der Betrieb je Bestellung tut (ab Lager):**
1. *Kunde*: Teil gewählt, Menge, Name/Mail/Adresse → «Bestellen». Bestätigungs-Mail kommt sofort (gebaut).
2. *Innendienst (Kompetenz Verrechnen)*: sieht in «zu tun» die Anfrage mit dem fertigen Vorschlag «Auftrag
   anlegen», prüft Adresse/Lieferbarkeit, «Übernehmen» – Auftrag mit Zahlung (Preis kommt vom Artikel),
   Bewegen. **~3 Min.**
3. *Innendienst*: «Anbieten» → Offerte geht aus der Eingabe als Mail an die Person, mit Link (gebaut).
   Für Bekannte mit Kondition direkt Zusage + Rechnung. **~2 Min.**
4. *Kunde*: auf `/dokument` «Annehmen» und **mit Karte bezahlen** oder QR-Rechnung (gebaut).
5. *Lager (Kompetenz Bewegen)*: Aufgabe erscheint, sobald zugesagt/bezahlt; packen, Instanz scannen, Ziel
   scannen; Paket aufgeben (Post von Hand, Kosten als Position). **~15–20 Min.**
6. *Innendienst*: Rechnung bzw. Quittung «Prüfen und freigeben» (gebaut). **~2 Min.**
Total ≈ 25 Min. Personalzeit je Bestellung; ab ~CHF 150 Warenwert rentiert das, darunter Mindermengenzuschlag
als eigener Artikel «Versand und Bearbeitung» (keine neue Logik, ein Artikel mit Preis).

«Auf Bestellung» (nicht an Lager): derselbe Auftrag, davor ein **gewöhnlicher Bauauftrag**, den der Mensch anlegt;
das fertige Stück greift er im Verkaufsauftrag. Kein Automatismus – bei uns ist das selten und meist Beratung.

**Erfolgsmass nach 3 Monaten** (alles im ERP messbar, Website-Statistik «Seiten nach Anfragen» gibt es):
- ≥ 15 Bestellwünsche über die Teileseiten, davon ≥ 60 % Auftrag geworden.
- Zeit Anfrage → Offerte im Median < 1 Arbeitstag (aus Log: Nachricht → Papier).
- Personalzeit je Bestellung ≤ 30 Min. (Stichprobe von Hand).
- Kein Preisfehler auf einer Rechnung (Preis kam aus dem Artikel).
Wird das nicht erreicht: nicht weiterbauen, sondern Sortiment/Fotos/Preise prüfen – das Problem ist dann der
Markt, nicht die Software.

**Weitere Stufen, je mit Auslöser:**
- **Stufe 2 «Selbst bezahlen»** – erst, wenn **> 20 Bestellwünsche/Monat** oder der Innendienst > 1 Tag
  Rückstand hat: Bestellung ohne Offerte, der Klick ist die Zusage (Vorbild `loop.agreed`), Karte zuerst. Dann
  auch Mehr-Positionen-Korb.
- **Stufe 3 «QR am Gerät»** – erst, wenn Stufe 1 Teile wirklich verkauft: Etikett mit Link auf eine Seite mit
  den passenden Teilen dieses Geräts (von Hand zugeordnet, keine Stückliste aller Stufen) und «Service anfragen».
  Zuerst nur für Heukrane und Trommeln, die wir selbst liefern.
- **Stufe 4 Lieferschein** – wenn regelmässig an Spediteure/ins Ausland geliefert wird.
- **Miete/Abo mit Karte, Märkte, Kanäle, 3D** – nur auf ausdrücklichen, wiederholten Kundenwunsch.

## 4 · Fünf Einwände an die anderen Sichten – und meine Antwort

1. **Hüter des Kerns:** «Ein Preis am Artikel verletzt ‹ein Artikel wird nicht mehr geändert›.» – Antwort: der
   Preis ist kein Teil der Spezifikation, sondern eine Verkaufsangabe mit Datum, wie eine Notiz; sonst wäre jede
   Preisänderung ein neuer Artikel mit neuer Nummer – das kann niemand pflegen. Die Lücke ist im Code schon
   vorgesehen (`price_of`).
2. **Red Team:** «Ohne Kasse bestellt keiner, Formular ist 2005.» – Antwort: unsere Kunden sind Bauunternehmen
   und Landwirte, die ohnehin anrufen; sie wollen den Preis sehen und die Sicherheit, dass das Teil passt. Ein
   Mensch, der «passt zu Ihrem Liebherr Baujahr 2014?» fragt, verkauft mehr als ein Checkout. Die Kasse kommt,
   wenn das Volumen es zeigt.
3. **Kunde/UX:** «Zwei Schritte (Formular, dann Offerte-Mail) sind zu viele.» – Antwort: für den Kunden ist es ein
   Klick mehr («Annehmen und bezahlen» auf `/dokument`), dafür keine Fehlbestellung. Messen: wenn Offerten
   unangenommen liegen bleiben, ist das der Auslöser für Stufe 2.
4. **Order-to-Cash-Profi:** «Ohne automatische Kette gehen Bestellungen verloren.» – Antwort: es geht nichts
   verloren – die Anfrage ist offen und nach 2 h überfällig, der Auftrag hat Aufgaben, die Zahlung sagt «wir sind
   dran». Das Netz besteht; eine Kette mit «erwartet» und Weitergabe wäre neue Fehlerfläche für 10 Fälle im Jahr.
5. **Produktdaten/Auffindbarkeit:** «1'000 Artikel brauchen Kategorien, Feed, strukturierte Daten.» – Antwort:
   nicht 1'000, sondern die **30 Renner** zuerst, je mit gutem Foto und Satz. Product-Schema auf der Seite ja
   (kostet beim Build nichts), Merchant-Feed nein. Was niemand sucht, muss nicht gefunden werden.

## 5 · Prüffälle aus dem Betrieb

1. **Betonwerk bestellt 2 Verlängerungsrinnen** (an Lager, Inland, Firma mit Kondition): Bestellwunsch → KI-
   Vorschlag → Auftrag → direkt Zusage + Rechnung (QR) → Lager packt → Post. Muss ohne neue Logik gehen.
2. **Privater Landwirt bestellt eine Funk-Handsender-Batterie für CHF 45**: Mindermengen-Artikel «Versand und
   Bearbeitung» kommt dazu; Offerte, Karte auf `/dokument`. Rechnet es sich? (Prüft Mindermenge.)
3. **Teil nicht an Lager, Lieferzeit 3 Wochen**: Mensch legt Bauauftrag an, setzt Datum «bis» am Verkaufsauftrag,
   Offerte nennt den Liefertermin (gebaut). Kein Automatismus.
4. **Preis wurde erhöht, Kunde hat die alte Offerte**: angenommen wird nur die aktuelle Fassung (`offered_hash`);
   der alte Preis gilt, solange die Offerte gilt. Kein Sonderfall.
5. **Kunde aus Vorarlberg (AT)**: Anschrift → Export 0 %, EUR aus dem Land, Zollwert (gebaut). Kein «Markt»
   nötig; Preis in CHF umgerechnet am Beleg.
6. **Falsches Teil bestellt, Retoure**: Mensch legt einen Rückauftrag mit Zahlung «an uns» an, Gutschrift
   (gebaut). Kommt das häufiger als 1×/Monat, braucht die Produktseite bessere «passt zu»-Angaben – nicht die
   Software eine Retourenlogik.
7. **Spam/Bot füllt 50 Bestellwünsche aus**: Spamprüfung + 5/h je Absender (gebaut); kein Auftrag ohne Mensch.
8. **Heukran-Kunde ruft an statt zu bestellen**: Innendienst legt denselben Auftrag von Hand an – der Weg ist
   derselbe, nur der Eingang ein anderer. Prüft, dass Stufe 1 keinen zweiten Prozess erfindet.
