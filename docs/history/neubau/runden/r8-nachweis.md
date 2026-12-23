# R8 · Nachweis bis zum Einzelteil – was der Inhaber eigentlich will

Stand 17.12.2026 · Konzept, Repo nicht berührt.

## 1 · Das Ziel dahinter

Nicht 500 Datensätze für 500 Schrauben, sondern **jede Frage zu einem verbauten Teil mit einem Namen
beantworten**: welches Hubwerk (Seriennummer), welche Lieferung Schrauben (Los). So fein, wie man das
Teil physisch unterscheiden kann – nicht feiner.

Fragen, die das System in 10 Jahren beantworten muss:

| # | Richtung | Frage |
|---|---|---|
| 1 | aufwärts | Der Lieferant ruft Los H-2231 zurück: in welchen Kranen steckt es, bei wem, seit wann? |
| 2 | aufwärts | Hubwerk SN 4711 ist defekt gemeldet: in welchem Kran, wo steht er heute? |
| 3 | aufwärts | Was vom Los liegt noch bei uns, wo? (sperren) |
| 4 | abwärts | Kran 100000600 hat einen Schaden: woraus ist er gebaut, welche Lose, welche Zeugnisse? |
| 5 | abwärts | Für Kunde/Behörde: sicherheitsrelevante Teile mit Herkunft und Zeugnis 3.1. |
| 6 | abwärts | Wer hat die Schrauben eingebaut, wann, mit welchem Werkzeug/Drehmoment? |
| 7 | Herkunft | Von welchem Lieferanten, welche Bestellung, welcher Lieferschein, welcher Preis? (Garantie) |
| 8 | Zeit | Was steckte am 1.3.2030 im Kran – vor dem Tausch des Hubwerks? |

## 2 · Heutiges Modell gegen Prototyp

**Gleich stark beim Ziel.** Heute: Instanz `batch` mit 500 Einzelinstanzen, verbaut 4, `payload.into` sagt
worin. Prototyp: Los = Stück mit Inhalt 500, verbaut «4 aus Los X». **Beide wissen dasselbe**: 4 Schrauben aus Charge X in Kran
123. Welche der 500 es waren, weiss keines – heute ist «Einzelinstanz 237» eine Nummer, die auf keine
physische Schraube zeigt. Der Status einer einzelnen Mutter war schon heute eine Fiktion.

| Fall | heute (Charge mit Einzelinstanzen) | Prototyp (Los mit Inhalt) | Urteil |
|---|---|---|---|
| Teilrücksendung 100 Stk | 100 Einzelinstanzen zur Partei | Teilmenge → neues Stück «aus Los X» | gleich; Prototyp verlangt ein Etikett |
| Eine defekte Schraube | Einzelinstanz verschrotten (welche? egal) | 1 Stk aus Los → Verlust, Grund Pflicht | gleich |
| Inventur | 500 Zeilen korrigieren | Rest ↔ gezählt, Differenz buchen | Prototyp einfacher |
| Mischcharge | unsichtbar | «Los A oder B» | beide verlieren; nur Lagerdisziplin hilft |
| Los an zwei Orten | Ort je Einzelinstanz, ein Etikett | Kind mit eigener Nummer, erbt das Los | Prototyp ehrlicher |
| 5 von 500 sperren | 5 Einzelinstanzen sperren – physisch nicht trennbar | 5 abteilen → Stück «Gesperrt» | Prototyp zwingt zur Trennung |
| 50'000 Muttern | geht nicht (`MAX_NEW` = 1'000) | ein Stück | Prototyp |

**Der eigentliche Unterschied** liegt woanders:
1. **Zwei Wege heute.** Eine Schachtel Schrauben geht heute als `batch` (500 Einzelinstanzen) *oder* als
   «Material mit Inhalt» (`content`, Schachtel = Stück). Zwei Wege für dieselbe Sache – nach dem Leitbild ein
   Bug. Der Prototyp lässt nur einen.
2. **Herkunftsangaben.** Soweit ich im Code sehe, kennt die Instanz heute kein Pflichtfeld für Los des
   Herstellers, Lieferschein und Zeugnis; es ginge über eine Datenerfassung, erzwungen ist es nicht. Der
   Prototyp macht sie **je Nachweisstufe zur Pflicht beim Eingang**. *Das* ist der Gewinn für sein Ziel –
   nicht die Frage Einzelinstanz oder Inhalt.
3. **Prozess (offen, grösste Unsicherheit).** Der Prozess arbeitet heute nur mit Einzelinstanzen
   (Stichprobe, `held_units`, Exklusivität). Ein eigengefertigtes Los (200 Laschen) wäre *ein* Stück –
   Stichprobe und «nicht bestanden» müssten abteilen. Im Prototyp **nicht durchgespielt**. Zudem sagt das
   Zielbild #einfach «Instanz (Charge) → Los, nur der Name» – das widerspricht dem Prototyp.

**Urteil:** Für Zukaufteile ohne eigene Geschichte reicht «Menge aus Los» voll für sein Ziel und ist
einfacher. Für eigengefertigte Lose ist es noch nicht bewiesen.

## 3 · Vorschlag: Nachweisstufe je Artikel

| Stufe | Was eine Nummer bekommt | Beispiele | Beim Verbauen |
|---|---|---|---|
| **einzeln** | jedes Teil, eigenes Etikett | Hubwerk, Motor, Steuerung, Kran | Teil scannen, ganz; Teilmenge verboten |
| **Charge** | jede Lieferposition bzw. jedes Herstellerlos (Gebinde: Schachtel, Rolle, Bund, Tafel) | Schrauben, Muttern, Bleche aus einer Schmelze, Kordel | Gebinde scannen + Menge eingeben |
| **ohne Nachweis** | das Gebinde nur für Lager und Einkauf | Kabelbinder, Schutzkappen | kein Scan nötig; Herkunft nur «Kandidaten» im Zeitfenster |

- **Wer legt fest?** Wer den Artikel freigibt, Pflicht wie die HS-Nummer; Vorschlag: was in ein tragendes
  Produkt geht, mindestens Charge.
- **Ändern?** Wie jede Artikeländerung (neuer Artikel ersetzt den alten); wirkt nur für künftige Eingänge.
- **Wareneingang:** einzeln: jedes Teil etikettiert, Seriennummer des Herstellers Pflicht. Charge: je Los ein
  Etikett aufs Gebinde; Pflicht Lieferschein, Los des Herstellers, Zeugnis (wo verlangt, als Dokument).
  Ohne Nachweis: Lieferschein genügt.
- **Etikett:** QR mit Objektnummer · Artikelname · Los des Herstellers bzw. Seriennummer · Zeugnis-Nr. ·
  Eingangsdatum · Inhalt bei Eingang. Ein abgeteiltes Gebinde: eigene Nummer, dazu «aus 100000702 · Los H-2231».
- **Rolle Kordel 50'000 mm:** genau derselbe Fall wie die Schachtel – die Rolle ist das Gebinde der Stufe
  Charge, ihre Länge der Inhalt. Verbaut wird «540 mm aus Rolle 100000710». Es gibt also nur **ein**
  Konzept: Gebinde mit Inhalt; ein Einzelteil ist ein Gebinde mit Inhalt 1.

## 4 · Für den Inhaber

Jedes Hubwerk, das du kaufst, bekommt bei uns eine eigene Nummer und ein Etikett – genau wie du es willst.
Bei Schrauben bekommt die **Schachtel** aus einer Bestellung die Nummer, mit Lieferschein, Herstellerlos und
Zeugnis. Baut jemand 24 Schrauben in den Kran, scannt er die Schachtel und tippt «24» – das System merkt
sich: 24 Schrauben aus dieser Schachtel stecken in diesem Kran. Mehr wüsste man auch mit einer Nummer je Schraube
nicht – niemand kann eine Schraube von der anderen unterscheiden. Ruft der
Lieferant ein Los zurück, zeigt das System jeden Kran, in dem Schrauben daraus stecken, und was noch im
Lager liegt. Für Kleinkram wie Kabelbinder kannst du sagen: keine Nummer nötig.

| Schritt | Was geschieht | Was das System festhält |
|---|---|---|
| 12.3. Eingang | Hubwerk SN 4711, Schachtel 500 Schrauben M16 Los H-2231, Zeugnis 3.1 | Hubwerk 100000701; Schachtel 100000702, Inhalt 500, Lieferschein, Bestellung, Zeugnis-Dokument |
| 2.4. Bau Kran A | Hubwerk scannen; Schachtel scannen, «24» | Kran 100000750: Hubwerk 701, 24 Stk aus 702 (L. Brunner, 2.4.) – Rest 476 |
| 5.4. Bau Kran B | Schachtel scannen, «16» | Kran 100000760: 16 Stk aus 702 – Rest 460 |
| 14.4. Auslieferung | Kran A an Meier, Kran B an Keller | Kran A «Verkauft», Ort Meier; Kran B Ort Keller |
| 2029 Rückruf Los H-2231 | Suche nach dem Los | Kran 750 bei Meier (24 Stk) · Kran 760 bei Keller (16 Stk) · Schachtel 702 Lager A1, 460 Stk → sperren |
| 2030 Hubwerk 4711 defekt | Suche nach der Seriennummer | steckt in Kran 750 bei Meier seit 2.4.2027, Lieferant, Garantie ab 12.3. |

## 5 · Bedingungen und Risiken

1. **Scan-Disziplin ist alles** – in jedem Modell. Das System wählt nie selbst ein Los (`StepNeed.plan`
   schlägt die älteste Kiste vor; zählen darf nur der Scan).
2. **Nie zwei Lose in eine Kiste** – sonst «A oder B», im Rückruf gelten beide als betroffen.
3. **Abteilen = neues Etikett** – ohne Drucker am Lager wird es umgangen.
4. **Einzelteile nie als Menge** (Prototyp §5.2): sonst verschwindet ein Hubwerk ohne Identität im Kran.
5. **Herkunft beim Eingang erzwingen** (Lieferschein, Los, Zeugnis je Stufe) – sonst ist die Kette leer.
6. **Eigengefertigte Lose im Prozess** (Stichprobe, Halt) sind ungeklärt – vor einem Umbau durchspielen.
7. **Normen, vorsichtig:** Die Maschinenverordnung (EU) 2023/1230 gilt ab 20.1.2027 und verlangt, die
   technischen Unterlagen mindestens 10 Jahre aufzubewahren; einen Nachweis auf Ebene der Schraubencharge
   verlangt sie nach meinem Wissen **nicht** – das ist Sorgfalt und Rückrufschutz. EN 1090-2 verlangt
   je nach Ausführungsklasse die Rückverfolgbarkeit der Werkstoffe und Prüfbescheinigungen (strenger ab
   EXC3); die genaue Abstufung bitte am Normtext prüfen. Schweizer Umsetzung und Produktehaftpflicht
   (Fristen) habe ich nicht verifiziert – Rechtsprüfung.
8. **Migration:** bestehende `batch`-Instanzen werden Gebinde mit Inhalt; alte Log-Einträge bleiben lesbar.

## Was der ERP-Prototyp zeigen soll (für den Designer)

- **Artikel-Entwurf:** Feld «Nachweis» (einzeln · Charge · ohne), je ein Satz, mit Vorschlag.
- **Wareneingang:** je Position Gebinde anlegen, Pflicht Lieferschein · Herstellerlos · Zeugnis (Dokument);
  Etikett-Vorschau mit QR, Los, Inhalt; bei «einzeln» ein Etikett je Teil mit Seriennummer.
- **Verbauen:** Scan des Gebindes → Feld Menge mit Rest daneben («noch 476 Stk»); bei «einzeln» kein
  Mengenfeld. Falsches Los gescannt → Satz am Feld.
- **Abteilen:** «Teilmenge abteilen» mit Ziel-Ort und neuem Etikett («aus 100000702 · Los H-2231»).
- **Kran «Herkunft»:** Baum Kran → Baugruppe → «24 Stk aus 702» → Lieferung, Los, Zeugnis; Stichtag wählbar.
- **Los-Suche «Wo steckt es?»:** Tabelle oberstes Ding · gehört · liegt · Menge · Rest im Lager, Knopf «Rest sperren».
- **Lücken sichtbar** (Frage «wo ist der Nachweis unvollständig?»): «ohne Zeugnis», «Los A oder B», «ohne Nachweis».
