# E14 «Termine, Woche, Fristen, gehört zu, Kosten» – Bauplan der Etappe

> Stand 21.12.2026. Verbindlich bleibt das Zielbild Fassung 9 (R46, R52–R56, 6.7, 6.9); hier steht nur, **wie** es
> gebaut wird.

## Entscheide des Inhabers (21.12.2026)

| # | Frage | Entscheid |
|---|---|---|
| P1 | Aufteilung | **Alles in einem** PR, mit Ausbau (P8). |
| P2 | Wer ist durch einen Termin belegt | **Namen freiwillig**: am Termin eines Schritts kann man Personen eintragen. Mit Namen: Woche und Warnung bei Doppelbelegung oder Absenz; ohne: «noch niemand». Nehmen kann die Aufgabe weiterhin jeder, der sie kann. |
| P3 | «Starten» einer Frist | **Vorlage am Artikel**: öffnet den neuen Auftrag vorausgefüllt mit Vorlage und Stück; angelegt wird er vom Menschen. Ohne Vorlage wählt er sie. |
| P4 | Vorlauf der Aufgabe | **Je Artikel einstellbar.** |
| P5 | Stundensatz | **Echt statt gesetzt** (nach drei Fachberichten): Lohnkosten ÷ gestempelte Stunden der letzten 12 Monate, ein Satz je Gesellschaft. Miete, Büro und Leerlauf stehen bei der Firma, nie im Auftrag. Weicht vom Zielbild 6.9 ab (dort zwei Sätze von Hand). |
| P5a | Zeit des Inhabers | **Er stempelt wie alle**, keine Ausnahme im ERP. |
| P5b | Abschreibung | «Definiere es mit Experten, korrekt ohne externen Treuhänder und richtig für die Buchhaltung.» Festgelegt unten («Abschreibung»), nach einem Gutachten. |
| P6 | Wer sieht Kosten und Marge | **Nur Admin.** |
| P7 | «Gehört zu» nachträglich | **Jederzeit änderbar**, ohne Kreis, mit Verlauf. |
| P8 | Ausbau eines verbauten Stücks | **In E14 mitbauen.** |

## Termine (R52, R53)

* Am Auftrag bleiben «nicht vor» und «fertig bis». Dazu je Schritt ein Termin: Tabelle `step_dates` (append-only,
  der jüngste je Schritt gilt; ohne Tag = entfernt): `order_id`, `step`, `day`, `until`, `people` (Objektnummern des
  Personals, darf leer sein).
* **Der Termin steuert die Reihenfolge, nie den Zugang**: die Aufgabe des Schritts trägt den Tag des Termins, vor
  «nicht vor» den Tag «nicht vor». Nehmen kann sie weiterhin jeder, der sie kann (P2).
* «Fertig bis» überschritten und nicht fertig → Aufgabe `order-due:<Auftrag>` (Büro).
* **Warnungen** (rein in `domain/planning`, nie eine Sperre): eine Person an zwei Schritten am selben Tag · abwesend ·
  ohne gültige Fähigkeit · ein Betriebsmittel öfter verplant, als es Stücke davon gibt.
* **Die Woche** (`services/planning.week`, unter «Jetzt»): je Tag die Schritte mit Termin, «noch niemand», wer abwesend ist
  (nie der Grund – den sehen nur die Person und der Admin), was fertig sein muss.
* **Wächter:** kein Tor liest die Belegung.

## Fristen (R54–R56)

* Eine Frist ist `documents.valid_until`. Je Ding und Art zählt nur das Dokument, das am längsten gilt.
* Am Artikel: Vorlage zum Starten, Vorlauf in Tagen (leer = 30), Prüfintervall in Monaten **oder** Betriebsstunden.
* Aufgabe `deadline:<Dokument>:<Ding>` am Ding ab «gültig bis» minus Vorlauf. «Starten» öffnet den Auftrags-Entwurf mit
  Vorlage und Stück; beim Anlegen greift der Auftrag das Stück gleich (`OrderIn.piece`, nur bei «Vorhandene Stücke»). Der Auftrag merkt sich das Dokument; solange er läuft, ruht die Aufgabe.
* «Nicht mehr erinnern» mit Grund ist ein Ereignis und gilt nur für dieses Datum.
* Der Zählerstand ist ein Prüfpunkt «Zahl» mit dem Merkmal «Zählerstand»; daraus der Vorschlag nach R55.

## Gehört zu (R46)

* Jederzeit änderbar, unter einer Sperre geprüft: nie er selbst, nie einer darunter (kein Kreis).
* Am Auftrag die Aufträge darunter mit Fortschritt; Stunden (und Kosten) rechnen über alle Ebenen hoch.

## Ausbau (P8)

* Wie im Zielbild (W15) ein **Start der Vorlage**: «Aus einem Stück» (`start.pieces = from`). Beim Anlegen nennt man das
  Gerät und was herauskommt: eine Entnahme aus «Enthält» (ganz oder teilweise) oder ein nie erfasstes Teil als Artikel
  mit Anzahl. Das Ausgebaute steckt danach im Auftrag und läuft durch Schritte und Schluss wie jedes Stück.
* **Ein ganz verbautes Stück kommt mit seiner Nummer zurück** (R11: ein gescanntes Stück entsteht nie neu); ein Teil
  einer Menge oder ein nie erfasstes Teil wird ein neues Stück (Herkunft «Ausgebaut»).
* Tabelle `piece_removals` (append-only): Auftrag, Gerät, Stück, Entnahme, Menge, **wem es gehört**. Das Eigentum folgt
  dem Gerät (R16) – auch wenn das Teil ursprünglich unseres war.
* Einstand: anteilig aus der Entnahme; nie erfasst → «ohne Preis».

## Abschreibung (P5b, nach dem Gutachten)

* **Die Anlage steht am Stück**, nicht am Artikel (OR 960: Einzelbewertung). Nur ein Betriebsmittel, das uns gehört.
  Tabelle `piece_assets` (append-only: Anschaffung, spätere Investition, Abgang; Berichtigen ersetzt, Entfernen mit Grund).
* **Linear vom Anschaffungswert**, je Klasse höchstens der halbe Normalsatz des Merkblatts A 1995 der ESTV, monatsgenau
  ab «in Betrieb», bis 0.00. Ein tieferer Satz braucht einen Grund, ein höherer wird abgewiesen.
* Kumuliert nach m Monaten = min(Wert, gerundet(Wert × Satz × m ÷ 12)). Der erste Monat zählt ganz, der des Abgangs nicht.
* **Hausgrenze CHF 1'000 netto** je selbständig nutzbarem Stück, darunter Aufwand. Eine Investition ist eine eigene
  Zeile, eine Reparatur Aufwand (das entscheidet ein Mensch). Leasing ist Aufwand.
* **Anfangsbestand 1.1.2027**: der Buchwert der letzten Bilanz ist die Obergrenze, gerechnet wird vom ursprünglichen Wert.
* **Abgang**: Erlös minus Buchwert; Verschrotten ist ein Abgang mit Erlös 0, von selbst.
* **Gebucht mit «abgeschlossen bis»**: je Gesellschaft und Jahr ein Geldereignis `depreciation`, die Beträge je Stück in
  `asset_bookings`. Danach fest – eine Berichtigung geht in die nächste offene Periode.
* Die Kostenart «Anschaffung» zählt nie als Aufwand, nur ihre Abschreibung. Kein kalkulatorischer Zins.

**Was das ERP nicht entscheidet:** Reparatur oder Investition; ob der Anfangsbestand mit der unterschriebenen Bilanz 2026
stimmt; ob die Steuerverwaltung einen Restwert akzeptiert. Das St. Galler Steuerbuch (StB 41 Nr. 1 und 2) lag nicht im
Original vor – beim Kantonalen Steueramt schriftlich nachfragen.

**Offener Widerspruch:** Der Inhaber will ohne externen Treuhänder auskommen; das Gutachten rät, mindestens den ersten
Jahresabschluss einmal prüfen zu lassen, und das Zielbild 6.8 sieht ein Parallel-Jahr vor. Entscheid des Inhabers,
spätestens mit B1.

## Kosten (6.9, nur Admin)

* **Arbeitssatz** = Lohnkosten ÷ gestempelte Stunden der letzten 12 ganzen Monate, ein Satz je Gesellschaft. Lohnkosten =
  Bruttolohn ohne durchgereichte Zulagen, mit Arbeitgeberbeiträgen, Spesen und dem 13. anteilig. Unter 12 Monaten «vorläufig».
* **Am Auftrag**: Preis − Material (Entnahmen und gelieferte Stücke zum Einstand, dazu gekaufte Ware ohne Stück) −
  Fremdleistungen − Arbeit = was bleibt, auch je Stunde. Aufträge darunter zählen mit, je Stück einmal.
* **Was fehlt, ist eine Zeile, nie eine 0**: «ohne Preis», «Stunden ohne Arbeitssatz», «selbst gemacht in einem anderen Auftrag».
* **An der Gesellschaft je Jahr**: Umsatz − Einkauf für Aufträge − Lohn − Kostenarten − Abschreibung − Buchwert der
  Abgänge; dazu die Stunden an Aufträgen und ohne. Keine Lagerveränderung, keine Zinsen und Steuern – eine Übersicht,
  keine Jahresrechnung.
* Alles abgeleitet, nichts gespeichert; private Routen (nie aus einer Mail, nie im Wissen).
