# R8 · Nacharbeit · Aussondern/Zuschneiden · Selbstprüfung

Bewertung: R robust · E einfach · G günstig (+ / o / –).

## 1 · Nacharbeit

**Kurz für den Inhaber.** Ist eine Naht nicht gut, kann man sie nochmals machen, gezielt flicken, mit
Unterschrift trotzdem verwenden oder wegwerfen. Heute kennt die Vorlage nur «zurück zu Schweissen» – in der
Akte steht dann zweimal «geschweisst», nie «geflickt». Neu sagst du an der Prüfung, wie du redest: «Wenn nicht gut: **nacharbeiten, dann nochmals
prüfen, höchstens 2-mal; danach sperren**.»

**Fachlich** (ISO 9001 8.7): *Wiederholen* und *Nacharbeit* (eigene Arbeit nach Anweisung, dann dieselbe
Prüfung) sind planbar, der Prüfer stellt fest. *Sonderfreigabe* (Schweissaufsicht/QS, bei Vertragsabweichung +
Kunde; «Vier-Augen nachher») und *Ausschuss* sind Menschenentscheide nach der Grenze. Nachweis: **Fehler** (was, wo, Wert/Foto) · **Massnahme** (was, wer) ·
**Wiederholprüfung** (gleiche Methode, Ergebnis, wer – nicht der Nacharbeiter) · **Runde**.

**Varianten**
- **(a) «zurück zu X ≤ n×»** (R o · E + · G +): richtig für *Wiederholen*; als Nacharbeit falsch – die Akte sagt es
  nicht, und alles ab X läuft nochmals, auch Material (Test: 3 Dichtsätze).
- **(b) Weiche «Umweg» an jeder Antwort** (R + · E – · G o): Goto mit Rückkehr, umgeht «nur wenn».
- **(c) an der Prüfung «nicht bestanden → nacharbeiten, dann nochmals prüfen ≤ n×»** (R + · E + · G +): (b), aber nur
  an «nicht bestanden» und nur zurück zur selben Prüfung – die Enge macht es einfach.
- **(d) Teilauftrag «Naht reparieren»** (R + · E – · G –): je Fehler ein Auftrag ist zu schwer; gut **nach** der Grenze (= Abweichungsauftrag §12).
- **(e) «Schritt einschieben» zur Laufzeit** (R o · E o · G +): ungeplant – Notweg.
- **(f) Bastelweg des Tests** (R –): «nur wenn» auf einen *späteren* Schritt – bleibt verboten.

**Widerspruch.** (c) ist eine neue Regel (gegen «einfach»), ersetzt aber 7 Minuten Basteln. Zwei ähnliche
Folgen an «nicht bestanden» – *nochmals machen ab X* und *flicken* – sind nur tragbar, wenn die Wörter klar trennen.

**Empfehlung: (c), (a) bleibt, (d)/(e) nach der Grenze.**
Die Grenze zählt die **Nacharbeiten** (höchstens 2 → Prüfung höchstens 3-mal), überall gleich, auch bei (a) –
das beendet die Dreifach-Zählung (r7 Befund 4). Danach Vorgabe **Stück sperren** + Aufgabe an die Verantwortliche:
Sonderfreigabe, Verschrotten oder Abweichungsauftrag.

**Änderungen**
- In der Weiche `max` überall → `hoechstens`. Neue Folge:
  ```json
  {"wenn":"nicht bestanden","dann":"nacharbeit","hoechstens":2,
   "nacharbeit":{"titel":"Naht nachschweissen","wer":{"k":"Schweissen"},"antwort":{"typ":"text"}},
   "sonst":{"dann":"ende","ausgang":"gescheitert","stueck":"gesperrt"}}
  ```
- «Nicht bestanden» verlangt einen **Befund** (Text, Foto möglich). Nacharbeit hat die Kennung `<id>.n`; die
  Wiederholprüfung erbt `nicht_wie` + `<id>.n`. `run`: zählen → `<id>.n` → dieselbe Prüfung; über der Grenze
  `sonst`. `sonst:"weiter"` ist an einer Prüfung verboten.
- Durchspielen, Meldungen:
  - ✕ «‹Naht prüfen›: Ist die Naht nach der letzten Nacharbeit immer noch nicht gut, geht es einfach weiter.
    Wähle, was dann mit dem Stück geschieht: sperren oder verschrotten.»
  - ✕ «‹Naht prüfen› liegt in einer Gruppe ‹gleichzeitig› – dort geht Nacharbeit nicht.»
  - ! (Vermutung am Wort *nacharb/flick/nachschweiss/reparier*, Schritt ohne «nur wenn» vor einer Prüfung) «‹Nacharbeiten› läuft bei **jedem** Stück, auch wenn die Naht
    gut ist. Gemeint nur bei ‹nicht gut›? → Schritt löschen, in ‹Naht prüfen› ‹nacharbeiten, dann nochmals prüfen› wählen.»
  - Statt «Alles schlüssig.»: «**Keine Fehler gefunden.** Geprüft ist, dass jeder Ablauf endet und nichts
    liegen bleibt – nicht, ob jeder Schritt so gemeint ist.»
- Protokoll: «Naht prüfen – nicht gut: Einbrandkerbe links · M. Brunner» → «Nacharbeit 1 von höchstens 2:
  Naht nachschweissen – ‹ausgeschliffen, nachgeschweisst› · R. Kunz» → «Naht prüfen (2. Mal) – gut · M. Brunner». Grenze: «Nach 2 Nacharbeiten immer noch nicht gut → Konsole gesperrt. Aufgabe für S. Steiner:
    freigeben wie besehen, verschrotten oder neuer Auftrag.»

## 2 · Aussondern und Zuschneiden

**Kurz für den Inhaber.** Bisher hiess Verschrotten «Verbauen in den Verlust» und Zuschneiden «Verbauen mit
Rest» – für den Rechner richtig, in der Halle unverständlich. Neu hat jeder Vorgang einen Knopf mit **eurem**
Wort; dahinter steckt oft dieselbe Mechanik «Menge von A nach B». Beispiel: Aus einer 6-m-Stange schneidest du drei Laschen à 1,9 m. Mit «Zuschneiden» entstehen drei
Laschen, und die Stange zeigt «noch 0,3 m».

**Stimmte die alte Abbildung?** Nur zum Teil. *Verschrotten = Menge an den Ort «Verlust»*: richtig.
*Sperren* ist **keine** Bewegung – das Stück bleibt, wo es ist; «Prüfen → gesperrt» deckt «Charge X sperren»
(Rückruf) nicht ab. «Alles ist `move`» hält hier nicht: Es braucht die Tatsache `sperre` (Grund, wer), die
endet, wenn ein Auftrag das Stück greift. *Zuschneiden* ist zweierlei: ins Stück = Verbrauch (stimmt); auf
Lager = neues Stück (r7-proto Fall 3), kein «Verbauen». **Verständlich?** Nein («Zuschneiden: welches
Werkzeug?», «Aussondern fehlt»).

**Varianten:** 7 Wörter + Hilfstext (findet er nicht) · Unterwahl (Familie muss man kennen) · **Werkstattwörter,
Farbe = Familie, Suche** (E + · R + · G +; jedes Wort nur Voreinstellung).

**Widerspruch.** 13 Wörter statt 7 – aber man findet sie am Namen; verstehen muss man nur die 7 Farben.
Gegen Wuchern: ein neues Wort nur, wenn ein Vorgang sonst nicht am Namen zu finden ist; Wächter: kein Code
liest `vorgang` ausser für Beschriftung und Vorbelegung.

**Empfehlung: die Palette unten.** Oben stehen 7, unter «Mehr» 6.

| Bst. | Name | Ein Satz · wann | Code |
|---|---|---|---|
| A | Arbeiten | Am Stück arbeiten, Teile als Material. Schweissen, Montieren. | `verbauen` move(Teil→Stück) |
| P | Prüfen | Messen, kontrollieren, fragen. | `erfassen` |
| Z | Zuschneiden | Abschneiden, der Rest bleibt. | move(Teilmenge→Stück · →Lager = neues Stück) |
| B | Bringen | Anderer Ort, zum Kunden. Ausliefern. | `bringen` move(Stück→Ort/Partei) |
| E | Eingang | Kommt zu uns. Wareneingang, Rücknahme. | `zugang` move(Lieferant/Partei/Fund→Lager) |
| R | Rechnung | Geld verlangen oder zurückgeben. | `verrechnen` |
| D | Dokument | Papier ausstellen, unterschreiben lassen. | `papier` |
| N | Neues Stück | Hier beginnt, was wir bauen. | `zugang` move(Fertigung→Halle) |
| X | Auswärts | Zum Externen, zurück bis Tag X. Lackieren. | `bringen` + `rueckkehr`, zurück per Scan |
| U | Ausbauen | Teil kommt heraus. Service. | move(Teil→Ort des Trägers) |
| S | Aussondern | **sperren** oder **verschrotten**, Grund Pflicht. | `sperre` · move(→Verlust) |
| I | Zählen | Inventur; Differenz nur zu zweit. | `erfassen` + Vorschlag move |
| T | Teilauftrag | Andere Vorlage, auf ihr Ende warten. | `teilauftrag` |

**Synonyme der Suche:** ausliefern → B · Wareneingang, Rücknahme → E · schweissen, montieren → A · Schrott → S · Inventur → I · lackieren → X.

**Montage beim Kunden** = B «Zum Kunden» + A «Montieren»; geht unser Material in seine Anlage über, folgt
«Verrechnen» (r7-proto §5.1).

**Änderungen**
- `typ` bleibt die Familie, neu `vorgang` (Wort der Palette). Ehrlich: Aussondern ist ein **achter Code-Typ**
  `{"typ":"aussondern","wie":"sperren|verschrotten","grund":"…"}`, weil `sperren` kein `move` ist.
- Das Ende einer Weiche trägt `stueck:"bleibt|gesperrt|verschrottet"` (dieselbe Tatsache wie S; nach einer
  Prüfung Vorgabe `gesperrt`). Neue Meldungen:
  - ✕ «‹Aussondern› ohne Grund – warum kommt das Stück weg?»
  - ✕ «‹Zuschneiden› ohne Material – wovon wird abgeschnitten?»
  - ! «Art ‹Herstellung›, aber kein Schritt ‹Neues Stück› – es entsteht keine Konsole.»
  - ! «‹Auswärts› ohne Frist – bis wann kommt die Konsole zurück?»

## 3 · Der Schweisser prüft seine eigene Naht

**Kurz für den Inhaber.** Die eigene Naht anschauen ist üblich und, soweit ich weiss, nicht verboten. Wo es
zählt (tragende Naht, Kran), braucht es ein zweites Paar Augen. Vorschlag: Der Schweisser prüft selbst, die
Arbeit geht weiter – die Konsole verlässt das Haus aber erst, wenn eine zweite Person bestätigt hat. Ist
niemand da, wartet sie; eine Hintertür gibt es nicht, auch nicht für dich.

**Fachlich (*kursiv* = nicht sicher)**
- **ISO 3834-2/-3:** Prüfen vor/während/nach dem Schweissen durch geeignetes Personal unter der Schweissaufsicht
  (ISO 14731). *Ein Verbot der Selbstprüfung kenne ich dort nicht.*
- **EN 1090-2 (Abschn. 12, *Nummer nicht geprüft*):** Sichtprüfung aller Nähte, ZfP je Ausführungsklasse; ZfP-Personal (ausser Sicht) nach
  ISO 9712 Stufe 2. *Ob Unabhängigkeit vom Schweisser verlangt ist, weiss ich nicht sicher*; Zertifizierer erwarten
  bei EXC2 oft mindestens die Freigabe durch die Schweissaufsicht – mit der Zertifizierungsstelle klären.
- **ISO 17637**: *wie* sichtgeprüft wird, nicht *wer*. **ISO 9712**: ZfP-Zertifikat, kein Schweissverbot;
  MT/PT/UT macht bei 10 Leuten ein Externer. **Maschinenverordnung (EU) 2023/1230** (ab 20.01.2027; *CH-Übernahme
  offen*): Risikobeurteilung, nichts zum Schweisser. Krane: Prüfung vor Inbetriebnahme durch eine sachkundige Person.

**Realistisch.** 2–3 Schweisser, eine Schweissaufsicht (Inhaber/Meister); samstags und auf Montage oft nur
einer. Ein starres Verbot lässt Arbeit liegen, eine blosse Warnung wird nach einer Woche weggeklickt.

**Varianten:** erzwingen (R + · G –, Wartezeit) · nur warnen (E + · R –) · **je Prüfung mit den drei Stufen der
Vier-Augen-Regel** (R + · E o · G +; keine neue Regel, «aus · nachher · vorher» gibt es schon).

**Empfehlung: die dritte Variante.**
- **Stufen an `nicht_wie`:** *aus* = Selbstprüfung erlaubt, im Nachweis «Selbstprüfung» · *nachher*
  (**Vorgabe**) = zählt sofort für die Arbeit, eine zweite Person mit der Kompetenz bekommt «gegenprüfen»
  (7 Tage) · *vorher* = die Antwort derselben Person wird nicht angenommen.
- **Vorbelegung:** «Prüfen» direkt nach «Arbeiten» bekommt `nicht_wie` auf diesen Schritt, Stufe «nachher».
  Bei ⛨ heisst «aus» stellen ⛨ lockern = nur zu zweit.
- **Eine Regel «gilt»:** Eine ⛨-Prüfung gilt erst, wenn gemacht, bestanden und – falls verlangt –
  gegengeprüft. Bis dahin halten alle späteren Schritte, die das Haus verlassen oder Papier ausstellen, und
  der Auftrag endet höchstens «teilweise». Das behebt auch r7 Befund 1 (übersprungen → «erfüllt»).
- **Nur eine qualifizierte Person da:** (1) warten; (2) zweite Person von aussen per Link (Schweissaufsicht
  eines Partners, ZfP-Prüfer); (3) bei «nachher» Gegenprüfung an Foto und Messwert, im Nachweis «gegengeprüft
  am Bild, nicht vor Ort». Keine Admin-Ausnahme; «vorher» ändert nur eine neue Fassung – zu zweit.
- **Mit Nacharbeit:** Die Wiederholprüfung macht weder Schweisser noch Nacharbeiter.

**Änderungen**
- JSON: `"wer":{"k":"Prüfen","nicht_wie":["b2"],"stufe":"aus|nachher|vorher"}`. Neue Tatsache
  `gegenpruefung` (wer, wann, `vor_ort|am_bild`).
- Durchspielen:
  - ! «‹Naht prüfen› kann dieselbe Person machen wie ‹Schweissen›. Darf der Schweisser seine eigene Naht prüfen?»
  - ! «‹Naht prüfen› braucht eine andere Person als ‹Schweissen›. Prüfen können nur M. Brunner und R. Kunz.
    Schweisst R. Kunz und fehlt M. Brunner, wartet die Konsole.»
  - ✕ «‹Naht prüfen› verlangt vorher eine zweite Person, aber ausser R. Kunz kann niemand ‹Prüfen› – jede
    Naht würde für immer warten. → Kompetenz geben oder Prüfstelle von aussen eintragen.»
  - ✕ «‹Prüfprotokoll an Kunde› kann ausgestellt werden, obwohl ‹Druckprüfung› übersprungen oder nicht
    gegengeprüft ist.»
- Protokoll: «Naht prüfen – gut · R. Kunz (Selbstprüfung) · Gegenprüfung offen: M. Brunner bis 24.12.» →
  «Zum Kunden bringen wartet: Gegenprüfung von ‹Naht prüfen› offen.»

## Was die Oberfläche des ERP-Prototyps zeigen soll

1. **Palette:** 13 Wörter, Buchstabe, Farbe = Familie, Satz sichtbar (kein Hover), 7 oben + «Mehr», Suchfeld
   «Was passiert? (z. B. zuschneiden)».
2. **«Wenn nicht gut:»** an Prüfen: nochmals machen ab … · **nacharbeiten, dann nochmals prüfen** (Was? · wer ·
   höchstens [2]-mal) · Auftrag endet; darunter immer «Danach: Stück [sperren ▾]».
3. **Eine Zählung** in Etikett, Protokoll, Meldung: «↺ nacharbeiten, höchstens 2-mal → sperren».
4. **Nacharbeit** eingerückt, gestrichelt unter der Prüfung.
5. **Selbstprüfung als Satz:** «Prüft nicht, wer ‹Schweissen› gemacht hat – [nachher bestätigen ▾]».
6. **Durchspielen:** Kopfzeile Stück · Ort · Zustand · verbraucht/Rest; «Nacharbeit 1 von 2»; «Gegenprüfung offen»;
   jeder Halt mit Grund.
7. **Ergebnis:** «Keine Fehler gefunden» + Grenze der Prüfung; ✕ und ! getrennt; Klick öffnet den Schritt, an dem
   man handeln muss.
8. **Aussondern:** sperren/verschrotten, Grund Pflicht, bei verschrotten «Für immer». **Zuschneiden:** Material,
   Länge × Anzahl, Rest, «für dieses Stück · auf Lager». **Mobile:** «Wenn nicht gut» als vollbreites Blatt.
