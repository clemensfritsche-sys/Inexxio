# R10 · Expertenrunde «Nummer oder Fassung» (F3)

Stand 17.12.2026 · Repo nur gelesen.

## Kurz für den Inhaber

1. Deine Regel stimmt: Was man im Regal unterscheiden muss, braucht eine eigene Nummer, die man scannen kann. Im neuen Modell hat die schon **jedes Stück**: Es hat seine 9-stellige Nummer und weiss, nach welcher Fassung es gebaut ist.
2. Zwei Fassungen im selben Fach sind nur dann gefährlich, wenn sie **nicht** dasselbe können. Genau dann gibt es nach (b) sowieso eine neue Artikelnummer.
3. «Immer neue Nummer» kostet, und das sieht man heute schon: Ein Tippfehler in der Zeichnung des Lagerbocks ergibt eine neue Nummer. Weil ein Artikel nach der Freigabe unveränderlich ist, braucht dann jede Baugruppe darüber auch eine neue, bis hinauf zum Kran. Onshape, Offerten und Vorlagen müssen mit.
4. Die Runde empfiehlt **(b) mit deiner Sicherung**: Eine neue Fassung gibt es nur, wenn das neue Teil überall passt, wo das alte hinging. Im Zweifel gibt es eine neue Nummer.
5. Gegen deine Angst wirken zwei Dinge direkt. Die Fassung steht gross auf dem Etikett. Beim Scan prüft das System die Fassung und weist ein gesperrtes oder noch nicht gültiges Teil ab.
6. Die Runde bestätigt also **deinen Grundsatz**, aber nicht deinen Schluss: Eindeutig ist das Stück, nicht die Artikelnummer.
7. Werkstattmeister und Red Team tragen die Einigung mit, behalten aber je einen Vorbehalt (unten).

## 1 · Hat er recht? Wo das Risiko entsteht

**Lagerchef:** «Im Regal hängt am Fach ein Etikett, kein Datensatz. Liegen F2 und F3 im selben Fach und wirken gleich, ist egal, welches man packt. Wirken sie nicht gleich, darf es gar nicht dieselbe Nummer sein. Das Risiko liegt in einer **falschen Austauschbar-Entscheidung**, nicht in der Fassung selbst.»

| Stelle | Risiko bei Fassung | Grösse (10 Leute, ~1'000 Artikel) |
|---|---|---|
| Regal/Entnahme | F2 und F3 im selben Fach | klein, wenn austauschbar. Gross bei falschem Urteil oder gesperrtem F2 |
| Scan beim Verbauen | Stück F2, verlangt ist F3 | keines, wenn der Scan die Fassung prüft |
| Etikett | Fassung klein gedruckt, niemand liest sie | mittel, darum gross drucken |
| Bestellung beim Lieferanten | Fertigung nach alter Zeichnung | **real**: Die Bestellung nennt «Nr. · F3 · Zeichnung C», der Eingang bestätigt die Fassung |
| Ersatzteil an Kunden | Kunde bestellt 100000123 | klein. Jede Fassung passt, geliefert wird die neueste |
| Rückverfolgung | – | keines. Jedes Stück trägt seine Fassung |

**QS-Leiter:** «Ein Rückruf von F2 findet jedes Stück mit F2. Mit neuer Nummer ginge das genauso, nicht besser.» Geschätzt, nicht gemessen: 30 bis 80 Zeichnungsänderungen im Jahr, die meisten austauschbar. Schaden können nur die falsch beurteilten.

## 2 · Was «immer neue Nummer» kostet (heute so gebaut)

Im Code (`services/articles.py`, `services/bom.py`): Ein Nachfolger setzt `replaced_by_id`, und der alte Artikel erzeugt nichts Neues mehr (`may_create`). Die Stückliste jeder Baugruppe darüber meldet ihn als «ausser Betrieb» (`RetiredInput`). Ändern lässt sich die Baugruppe nicht, also braucht auch **sie** eine neue Nummer. Das ist die **Kaskade**.

| | heute (a) | (b) Fassung |
|---|---|---|
| Tippfehler in der Zeichnung | neue Nummer, Kaskade nach oben | F+1, nichts darüber ändert sich |
| Vorlage am alten Artikel | muss mit | bleibt |
| Bestand der alten Nummer | nur noch «ab Lager», die neue Stückliste nimmt ihn nicht | wird verbraucht (ausser gesperrt oder «gilt ab») |
| Onshape-«Part number» | wechselt | bleibt; die Fassung ist die Onshape-Version |
| Offerten, Ersatzteilliste | neue Nummer überall | bleibt |
| nach 10 Jahren | Familien aus 5 bis 8 Nummern je Teil | eine Nummer, n Fassungen |

**Gut an (a):** eine Regel ohne Urteil, schon gebaut. **Schlecht an (a):** Die Kaskade bestraft die kleinen, häufigen Änderungen. Wer die Kosten scheut, lässt die Zeichnung im ERP einfach alt. Das ist das grössere Qualitätsrisiko.

## 3 · Die Varianten

- **(a) Immer neue Nummer:** robust, einfache Regel, aber teuer im Betrieb (Kaskade).
- **(b) Fassung, neue Nummer nur bei «nicht austauschbar»:** keine Kaskade, dieselbe Mechanik wie bei der Vorlage. Die Schwachstelle ist das FFF-Urteil.
- **(c) Jede Fassung eine eigene Nummer, als Familie verbunden:** Das ist heute plus Anzeige, die **Kaskade bleibt**. Eine Familie, deren Glieder die Stückliste gleich behandeln darf, *ist* eine Fassung unter anderem Namen. (c) ist also (a) oder (b), nichts Drittes.
- **(d) Nummer mit Suffix (100000123-B), der Scan prüft:** Gescannt wird das Stück, und das hat seine eigene Nummer. Ein Suffix ist darum nur Anzeige. Wertvoll an (d) ist die Scan-Prüfung, und die gehört in (b).
- **(e) Idee der Runde, drei Sicherungen zu (b):**
  1. **Vorgabe «Nein».** «Austauschbar?» ist bei der Freigabe nicht vorbelegt. Wer unsicher ist, wählt «Nein» und bekommt eine neue Nummer. Das Urteil steht mit Name und Grund im Log; bei ⛨ entscheidet die zweite Person mit.
  2. **Scan prüft die Fassung.** Beim Verbauen und Bewegen wird abgewiesen: ein gesperrtes F2, ein F3 vor «gilt ab», ein F2 bei «auch laufende». Die Fassung ist ein **Tor**, keine Beschriftung.
  3. **Etikett:** «100000123 · **F3**». Das Fach zeigt «gültig F3» und darunter «F2 aufbrauchen bis …» oder «F2 gesperrt».

## 4 · Vorlage = Fassung, Artikel = Nummer?

**Chefarchitekt:** «Die Trennung klingt ehrlich, aber ob man etwas verwechseln kann, hängt am **Stück**, und das hat seine Nummer schon. Trennen wir, entstehen zwei Ablöse-Regeln für dieselbe Frage. Das wären zwei Wege, also ein Bug, und die Kaskade bliebe trotzdem.»
**Leiter Konstruktion:** «Mit der Trennung spart man die Fassungen am Artikel und das Urteil. Dafür wird jede Zeichnungsänderung teuer, Onshape und ERP laufen auseinander, und die Vorlage ‹HK-2 F4› zeigt auf einen Artikel, der eine Woche später ausser Betrieb ist.»
**Red Team:** «Eine falsche Vorlage-Fassung landet nie verwechselt im Regal. Darum braucht der Artikel ein **strengeres Tor** als die Vorlage: Scan und Vorgabe ‹Nein›.»

Ergebnis: **eine Mechanik, zwei Tore.** Bei der Vorlage friert der Auftrag die Fassung ein. Beim Artikel trägt das Stück seine Fassung, und der Scan prüft sie.

## 5 · Der Streit, wörtlich

**Werkstattmeister:** «Ich will nicht lesen, ich will scannen. Eine Nummer, ein Teil. Der Chef hat recht.»
**Lagerchef:** «Du scannst das Stück, nicht die Artikelnummer. Nimmst du das falsche, piepst es rot, bei (b) wie bei (a). Am Scanner ändert sich für dich nichts.»
**Werkstattmeister:** «Und die Schraube aus dem Fach, ohne Scan?»
**QS-Leiter:** «Ohne Nachweis gibt es kein Etikett je Stück. Dort ist eine Fassung nur zulässig, wenn sie austauschbar ist. Sonst gibt es eine neue Nummer und ein neues Fach, in beiden Modellen.»
**Leiter Konstruktion:** «Letzte Woche habe ich eine Fase an einer Lasche geändert. Bei (a) wären das 4 neue Nummern bis zum Kran HK-2. Das macht niemand freiwillig, also bleibt die Zeichnung falsch.»
**Red Team:** «Und wer entscheidet ‹austauschbar›? Unter Termindruck sagt jeder Ja. Darum Vorgabe ‹Nein›, das Urteil ins Log, bei ⛨ eine zweite Person.»
**Chefarchitekt:** «Einverstanden. Die Fassung eines Stücks ist eine Tatsache bei seinem Entstehen und steht im Log, keine Spalte daneben. Das Fach-Etikett ist eine Ableitung.»
**Werkstattmeister:** «Ich trage das mit. Mein Vorbehalt bleibt: Bei Teilen ohne Scan muss das Fach ehrlich beschriftet sein. Das hängt am Lager, nicht am System.»
**Red Team:** «Mein Vorbehalt: Das FFF-Urteil ist die einzige Stelle, an der (b) schwächer ist als (a). Nach einem Jahr zählen wir, wie oft eine ‹austauschbare› Fassung nachträglich gesperrt werden musste. Ist das mehr als selten, gilt für ⛨-Teile wieder (a).»

## 6 · Einigung

**(b) + (e): Fassung, neue Nummer nur bei «nicht austauschbar», Vorgabe «Nein», Scan prüft die Fassung, Fassung gross auf dem Etikett.**

- **Robust:** Eindeutig ist das Stück, mit eigener Nummer und Fassung. Können zwei Fassungen nicht dasselbe, gibt es eine neue Nummer. War das Urteil falsch, hält der Scan. Rückruf und Rückverfolgung sind so stark wie bei (a).
- **Einfach:** eine Mechanik für Artikel und Vorlage. Am Scanner ändert sich nichts, und es gibt keine Kaskade.
- **Günstig:** Eine kleine Änderung kostet eine Freigabe, nicht 4 Nummern, eine Umbenennung in Onshape und neue Offerten.

**Offen:** Das Red Team misst nach einem Jahr; Teile ohne Scan hängen in jeder Variante an der Lagerdisziplin. (b) hat mit dem FFF-Urteil eine Stelle mehr, an der ein Mensch irren kann.

## Was der Prototyp zeigen soll

- **Etikett:** Stück bzw. Gebinde mit QR (Stücknummer), Artikelnummer · **F3 gross** · Name, bei Charge dazu Los und Inhalt. Das Fach zeigt Nummer, Name, «gültig F3», darunter «F2 aufbrauchen bis 1.3.» oder rot «F2 gesperrt».
- **Am Artikel:** Kopf «100000123 · Lagerbock · **Fassung 3**». Darunter die Fassungen mit Grund, wer, zweite Person, «austauschbar: Ja», Vergleich zur Vorfassung und Bestand je Fassung. Gibt es eine neue Nummer, steht «ersetzt durch 100000456» als Zeile der Familie.
- **Freigabe einer Änderung:** «Passt das neue Teil überall, wo das alte hinging?», nicht vorbelegt. «Nein» oder «unsicher» ergibt eine neue Nummer; bei ⛨ kommt eine zweite Person dazu.
- **Scan:** grün «F3 ✓». Rot mit Satz, z. B. «Stück 100000789 ist Fassung 2, gesperrt seit 12.1. – nimm F3 aus Fach A4».
- **Bestellung beim Lieferanten:** Position «100000123 · F3 · Zeichnung C (PDF)». Der Wareneingang bestätigt die Fassung, sonst ist es eine Abweichung.
