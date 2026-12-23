# Konformitätserklärung – Expertenrunde und Vorschlag (22.12.2026)

> **Status: Variante B entschieden (Inhaber 22.12.2026, U49) und gebaut.** Ist-Stand: `docs/stand/konformitaet.md`; Bericht
> `docs/history/2026-12-22-konformitaet.md`, dort auch, was anders wurde als hier vorgeschlagen. Gremium aus KI-Fachpersonen (Maschinenrecht · Kran- und Stahlbau · Fahrzeugbau · Skeptiker).
> Es ersetzt keine Prüfstelle und haftet nicht.
> Quellen und Artikel: §7.

## 1 Das Ergebnis in vier Sätzen
1. Fast alles darf die Firma selbst: prüfen, erklären, unterschreiben (Modul A). Krane, Greifer und Aufbauten brauchen keine Prüfstelle.
2. Die Erklärung ist nur das Deckblatt. Die Arbeit steckt in der **Mappe** davor: Risiken, Rechnung, Lastprobe, Anleitung.
3. Das Deckblatt ist fester Pflichttext – das schreibt nie eine KI. Individuell ist die Mappe – dort hilft die KI.
4. Ab 20.1.2027 gilt neues Recht (MaschV AS 2026 774, verweist auf die EU-Verordnung 2023/1230). Gebaut wird nur dafür.

## 2 Welches Papier wann

| Fall | Papier von uns |
|---|---|
| Reparatur, gleiches Teil, Service, Prüfung | Bericht, keine Erklärung |
| Fertige Maschine eines anderen montiert (Ladekran, Hubladebühne) | Montagebestätigung und Prüfprotokoll; die Erklärung kommt vom Hersteller |
| Selbst gebaut: Kran, Heukran, Greifer, Spezialmaschine, Aufbau **mit Antrieb** (Kipper, Mischer; eine starre Brücke wohl nicht) – auch für uns selbst | **eigene Konformitätserklärung** |
| Baugruppe zum Einbau in eine fremde Maschine | Einbauerklärung |
| Umbau, der die Maschine wesentlich verändert (z. B. mehr Traglast) | **eigene Konformitätserklärung** |
| Kranbahn, Konsole, Stütze | Baurecht, keine Konformitätserklärung (§4) |

**Wann ist ein Umbau wesentlich?** Nur wenn alle drei zutreffen (Art. 3 Nr. 16): (1) vom Hersteller nicht vorgesehen, **und** (2) neue Gefahr
oder höheres Risiko, **und** (3) dadurch braucht es eine Schutzeinrichtung mit Eingriff in die Sicherheitssteuerung **oder** eine Massnahme für
Festigkeit oder Standsicherheit. «Weiss nicht» hält an. Der Entscheid steht mit Grund und Name da.

**Dazu:** Kranbuch ab 1000 kg oder 40 000 Nm (motorisches Hubwerk, Haken horizontal verfahrbar). CE-Zeichen: in der Schweiz nicht Pflicht, für
Deutschland und Österreich schon. Weitere Erlasse (z. B. elektromagnetische Verträglichkeit) stehen auf derselben Erklärung.

## 3 Umsetzung im ERP – mit dem, was es schon gibt, ohne neue Tabelle

1. **Einordnen** – die Fragen aus §2 als Ja/Nein-Prüfpunkte der Vorlage; ein Prüfpunkt kann die Erklärung schon heute verlangen (`paper_if`).
2. **Mappe** – gewöhnliche Dokumente am Artikel und am Stück, eine feste Punkteliste im Code. Nicht nötig heisst: ein Satz mit Grund.
   Punkte: Beschreibung und Verwendung · Risikobeurteilung · Zeichnungen und Schema · Rechnung (Festigkeit, Ermüdung, Standsicherheit, Prüflast) ·
   Normen · Papiere der Zukaufteile · Schweissen und Material · Elektroprüfung · Tragfähigkeit am Einbauort bestätigt · Lastprobe (in der Regel
   statisch 1.25, von Hand betrieben 1.5, dynamisch 1.1) · Anleitung · Foto Typenschild.
3. **Einzelstücke** – die letzte ähnliche Mappe lässt sich als Entwurf übernehmen; alles Übernommene gilt als «nicht bestätigt».
4. **KI bereitet vor** – sie fragt nach, entwirft Risikobeurteilung und Anleitung (`compose`, wie das Arbeitszeugnis), liest Lieferantenpapiere.
5. **Das ERP füllt die Erklärung** – Pflichtsätze nach Anhang V im Code, Werte aus Artikel, Stück, Gesellschaft, Einbauort. Keine KI.
6. **Ein Mensch unterschreibt.** Danach ist die Mappe eingefroren, 10 Jahre aufbewahrt. Das ERP sagt nie «alles in Ordnung», sondern:
   «Unterlagen vollständig. Ob sie richtig sind, sagt das ERP nicht.» Prüft nur eine Person, steht «allein geprüft» in der Mappe.

**Sperren gegen Fehler der KI (im Code, nicht im Auftrag an die KI)**
| Fehler | Sperre |
|---|---|
| Norm erfunden oder veraltet | nur aus unserer Liste (Norm, Ausgabe, gekaufter Text); der Code prüft jedes «EN …» und «ISO …» im Text |
| Zahl erfunden | eine Zahl ohne Dokument und Seite wird abgewiesen |
| Gefahr vergessen | feste Liste aus Anhang III, jede Zeile beantwortet |
| Traglast widersprüchlich | der Code vergleicht Schild, Rechnung und Erklärung |
| Umbau verharmlost | die KI fragt, sie schlägt nie «nicht wesentlich» vor |

Eine Erklärung ohne Norm ist möglich (Normen sind freiwillig): dann steht in der Mappe, wie die Anforderung sonst erfüllt ist.
Übergabe vor dem 20.1.2027: altes Recht, das ERP weist ab, von Hand. **Eigene Sperre:** Hebebühnen für Fahrzeuge, Heben von Personen, Handpressen.

### Varianten
| | Inhalt | Urteil |
|---|---|---|
| A | Liste und festes Papier, ohne KI | funktioniert, die Schreibarbeit bleibt |
| **B** | A, dazu bereitet die KI Risikobeurteilung und Anleitung vor | **Empfehlung** |
| C | die KI schreibt auch die Erklärung | nein: beim festen Text kein Gewinn, dafür das Risiko erfundener Normen über deiner Unterschrift |

### Reihenfolge
1. Erste echte Maschine: Mappe von Hand, im ERP abgelegt – so zeigt sich, was die Liste wirklich braucht.
2. Punkteliste, Pflichttext und Sperre am Schluss (A); `CONFORMITY_OFF` fällt weg.
3. KI-Entwürfe mit den Sperren (B).
4. Einbauerklärung, wenn der erste Fall kommt.

## 4 Wo ein Dritter bleibt
| Fall | Warum | Ausweg |
|---|---|---|
| Hebebühne für Fahrzeuge | Prüfstelle gesetzlich, immer | nicht selbst bauen |
| Personen über 3 m heben, Pressen mit Handbeschickung | Prüfstelle, ausser harmonisierte Normen decken alles ab | nicht anbieten |
| **Rechnung einer neuen tragenden Bauart** | kein Gesetz, Empfehlung: die Lastprobe zeigt Ermüdung nicht | einmal je Bauart von einem unabhängigen Ingenieur nachrechnen lassen – **Entscheid des Inhabers** |
| Kranbahn, Konsole, Stütze | SIA 263/1 verlangt eine zertifizierte Fertigung (EN 1090), meist hohe Klasse | beim zertifizierten Stahlbauer kaufen, wir bauen den Kran |
| Gebäude und Fundament | trägt es den Kran? | der Bauherr bringt die Bestätigung seines Ingenieurs, wir geben die Lasten |
| MFK, höheres Gewicht, Rahmen, schwere Anhänger | Strassenverkehrsamt, Prüfstelle | Freigabe des Fahrzeugherstellers; Anhänger vorerst nicht |
| Schweisserprüfung, Nahtprüfung mit Magnetpulver oder Ultraschall | Prüfer | einmal je Schweisser bzw. nur an den wichtigen Nähten |

## 5 Versicherung
Vor der ersten Lieferung schriftlich bestätigen lassen: Herstellung und Umbau von Kranen, eigene Berechnung, Lastprobe beim Kunden, Ein- und
Ausbau, Export, Deckungssumme. Übliche Bedingungen schliessen Schäden an bearbeiteten Sachen und Rückrufe aus; die eigene Police ist nicht geprüft.

## 6 Was offen ist
Normtexte kaufen (zuerst EN ISO 12100, EN 16851, EN 15011, EN 60204-32) · ob im Amtsblatt schon Normen zum neuen Recht stehen (Ende Dezember
erwartet) · Heukran auf einem Hof ohne Angestellte (agriss) · Kranbahn als Bauprodukt (BBL) · Aufbaubestätigung in Thurgau. Alles Behörden, keine Berater.

## 7 Quellen
MaschV AS 2026 774 · VO (EU) 2023/1230 Art. 3 Nr. 16, 10, 18, 21, 25, Anhänge I, III (4.1.2.3, 4.1.3, 4.2.2), IV, V · PrSG Art. 2, 10, 16, 17 ·
PrHG Art. 8 · THG Art. 28 · KranV SR 832.312.15 Art. 2, 3, 15 · EKAS 6511 · BauPG Art. 5 · SZS steelcomment zu EN 1090 und SIA 263/1 ·
VTS Art. 30a, 34, 41 · TGV Art. 4 · asa-Richtlinie 2a · MRA-Beschluss 1/2026 (EU-Export ohne Vertreter bis 31.12.2028)
