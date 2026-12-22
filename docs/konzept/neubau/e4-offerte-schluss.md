# E4 «Offerte, Zusage, Anzahlung, Schlussrechnung» – Soll (Neubau, Zielbild Fassung 9)

> Status: Soll vor dem Bau, 19.12.2026. Entscheide des Expertenteams (Treuhand, MWST, Verkauf, UX,
> Architektur) nach dem Go des Inhabers vom 19.12.2026. Regeln: R15 (Wahl), R45, R61, Tor T2; Zielbild §6.1,
> §6.2, §6.4. MWST nach **vereinbartem Entgelt** (Inhaber 19.12.2026, Backlog: «vereinnahmt» als Option).

## Ziel

Ein Projekt wie der Heukran läuft im Geld vollständig: **Offerte → Zusage per Link → Anzahlung → Teilrechnung →
Schlussrechnung mit Abzug je Satz.** Alles am Abschnitt «Geld» des Auftrags; kein neuer Datensatz.

## Stufen des Belegs (abgeleitet, nie gespeichert)

`Entwurf` (Positionen änderbar) → `offeriert` (gültige Offerte ohne Zusage) → `zugesagt` → `verrechnet`
(Schlussrechnung gestellt). Die Stufe liest EINE Funktion aus Offerten, Zusage und Geldereignissen.
**Positionen sind änderbar, bis es eine Zusage oder eine Rechnung gibt** – danach festgeschrieben
(Nachträge kommen mit E10 «verrechnen?»).

## Die Vorlage: die Verrechnung (R45, E5 Runde 2 D1)

EINE Frage in der Fassung, `billing` (Pflichtwahl ohne Vorbelegung, fehlt sie: Lücke – T1): `none` «Keine
Rechnung» · `at_end` «Rechnung am Schluss» · `offer` «Offerte → Schlussrechnung» · `deposit` «Offerte →
Anzahlung → Schlussrechnung» mit `deposit_percent` (ganze Zahl 1–100, Pflicht genau bei `deposit`). «Geld
vorher» (`money_before`) ist daraus abgeleitet (`domain/template.money_before`), nie gespeichert. Bei `none`
weist T7 jede Rechnung ab – auch Anzahlungs- und Teilrechnung –, und der Hauptknopf fehlt. Migration 224 hat
die frühere Form (`money_before` + `end.invoice`) in die eine Frage übertragen (ein Widerspruch «Offerte, aber
keine Rechnung» wurde Offerte). EINE Form in `domain/template`.

## Tor T2 «Geld vorher» (R45)

Steht in der Fassung `offer`, beginnt die Arbeit erst mit der Zusage; bei `deposit` erst, wenn die
Anzahlungsrechnung **bezahlt** ist (Saldo der Anzahlungsrechnungen ≤ 0.05). Eine **Ausbuchung** zählt dabei wie eine Zahlung: wer den
Rest der Anzahlung ausbucht (Skonto, Kulanz), öffnet T2 bewusst – der Saldo ist dann ≤ 0.05. EINE Regel
`domain/money.work_problem` ↔ `assert_work` (Gerüst `gates`, Code `gate_T2`). Arbeit (Schritte) gibt es
erst ab E10 – in E4 zeigt der Auftrag oben **ein Schloss mit dem Satz** («Wartet auf die Zusage» · «Wartet auf
die Anzahlung von CHF 3'000.00 (Rechnung 100000123)»), und die Schlussrechnung prüft das Tor ebenfalls
(ohne Zusage bzw. bezahlte Anzahlung keine Schlussrechnung bei `offer`/`deposit`).

## Eigentum (R15, Zielbild §6.4)

Am Beleg die **Pflichtwahl ohne Vorbelegung**: «geht an die Partei» · «bleibt bei uns» (`vouchers.ownership`
`party` · `us`). Pflicht, sobald der Beleg eine Position «Ware» hat; ohne Wahl **keine Offerte und keine
Rechnung** (Satz am Feld). Änderbar bis zur Zusage, danach eingefroren. Sie steht **nicht** auf dem Papier
(ein Eigentumsvorbehalt ist in der Schweiz ein Registereintrag, kein Satz); gelesen wird sie ab E9 (Stück).

## Offerte

- **«Offerte stellen»** (Vorschau → Freigeben wie die Rechnung): Papier «Offerte» als Dokument (Objektnummer =
  Offertnummer), Positionen, Total je Satz, **gültig bis** (vorbelegt heute + 30 Tage, Knöpfe 14 · 30 · 60
  Tage, daneben das Datum ausgeschrieben; auf dem Papier nur einmal, in den Angaben), Zahlungsbedingung,
  bei `deposit` **die Anzahlung der Offerte** (`offers.deposit_percent` ODER `deposit_amount`, vorbelegt mit dem
  Anteil der Fassung, `money.offer_deposit_problem` ↔ `assert_offer_deposit`) im Satz «Anzahlung 30 % nach
  Zusage (CHF …)» – sie gehört zum Fingerabdruck; die Anzahlungsrechnung übernimmt sie vorbelegt, änderbar
  (`offers.deposit_of`). Kein Geldereignis, keine Journalnummer (eine Offerte bucht nichts).
- Die Offerte trägt den **Fingerabdruck** der Positionen, der Eigentumswahl, der Zahlungsfrist, der Anschrift
  der Partei (wie sie aufs Papier kommt) und der Steuercodes mit ihrem Satz (Prüfsumme). Gilt nur, solange
  sich nichts geändert hat: wer danach Positionen ändert, sieht «Die Offerte 100000150 gilt nicht mehr – neu
  stellen». **Eine neue Offerte löst die alte ab** (`documents.replace`; die alte hängt an der neuen, ihr Link
  sagt «ersetzt durch 100000151»).
- Versand wie die Rechnung: eine Mail an der Person mit dem Papier und dem Link auf `/dokument`.
- **AGB** (Inhaber 20.12.2026): keine angehängten Seiten – im Papier ein Satz «Es gelten unsere Allgemeinen
  Geschäftsbedingungen (Fassung vom …): <Link auf /agb>». Die Offerte hält das AGB-Dokument der Gesellschaft
  fest (`offers.terms_document_id`); die Zusage gilt genau einer Offerte und zeigt so, welche Fassung galt
  (auch im Ereignis `money.accepted`). Rechnungen jeder Art und Quittungen nennen keine AGB.
- **Aufgabe** «Offerte nachfassen»: gültig bis vorbei, keine Zusage, nicht abgelehnt → am Auftrag, Büro, Datum = gültig bis.
- **Ablehnen** (E5 Runde 2 D5): auf `/dokument` («Offerte ablehnen», Name, Grund freiwillig: Preis · Termin ·
  anderer Anbieter · verschoben · anderer Grund, ein Satz bis 500 Zeichen) oder von Hand im ERP («Ablehnung
  erfassen», mit Weg). Genau einmal je Offerte (`offer_rejections`, eindeutig, append-only, Migration 224);
  danach keine Zusage, nach einer Zusage keine Ablehnung (`offers.reject_problem` ↔ `assert_reject`, 409
  `rejected` · `accepted`). Von aussen wird daraus eine **offene Nachricht an uns** (Betreff «Offerte <Nr>», im
  Postfach der Gesellschaft, = Aufgabe), von Hand eine Notiz; Ereignis `money.rejected`. Der Auftrag bleibt –
  nie still storniert; eine neue Offerte ist möglich.
- **Aufgabe am Geld** (`money-next:<Auftrag>:<offer|deposit|invoice>`, Runde A 22.12.2026, `services/order_next`):
  dieselbe Stufe wie der Hauptknopf (`offers.stage`) – Offerte stellen oder nachfassen, Anzahlungsrechnung stellen,
  Rechnung stellen (Arbeit fertig und abgeschlossen; ohne Arbeit nach «Fertig bis», sonst sofort) → Teil «Geld», Büro.
  Ersetzt `offer-due` und `final-due`.

## Zusage

- **Per Link** auf `/dokument` der aktuellen, gültigen Offerte: Knopf **«Offerte annehmen»**, Feld «Ihr Name»
  (Pflicht), Satz «Mit Ihrem Namen nehmen Sie die Offerte 100000150 über CHF … an» → Zusage. Danach steht dort
  «Angenommen von <Name> am <Datum>». Nur die aktuelle Fassung lässt sich annehmen (eine abgelöste, eine mit
  anderem Fingerabdruck oder eine abgelaufene nicht – der Satz sagt warum und nennt das Telefon).
- **Von Hand** im ERP («Zusage erfassen»): wer (Person, vorbelegt die Partei), wie (Mail · Telefon · Brief ·
  vor Ort) und optional ein Dokument (die unterschriebene Bestellung). Nur Büro/Admin.
- **Genau einmal je Beleg** (eindeutiger Index), append-only; eine Zusage wird in E4 nicht zurückgenommen
  (Storno kommt mit E5). Mit ihr sind Positionen und Eigentumswahl eingefroren.
- Ereignis im Log `money.accepted` (Offerte, Weg, Name). Interne Nachricht an der Partei: «Offerte 100000150
  angenommen von <Name>».

## Rechnungsarten (R61, Zielbild §6.2)

| Art (`money_events.kind`) | Wann | Betrag | Steuer |
|---|---|---|---|
| `deposit` «Anzahlungsrechnung» | nach der Zusage; bei `deposit` vorbelegt mit x % | brutto (Prozent oder Betrag) des Totals, nach `allocate` je Satz verteilt | mit der Rechnung (vereinbart) |
| `partial` «Teilrechnung» | von Hand, mit Leistungszeitraum (Baufortschritt) | wie Anzahlung | wie Anzahlung |
| `invoice` «Schlussrechnung» (allein: «Rechnung») | am Schluss, wie in E2 | ganze Leistung je Satz **minus** Anzahlungs- und Teilrechnungen je Satz | Rest je Satz |

- Anzahlung und Teil zusammen höchstens das Total (sonst abgewiesen, Satz nennt den Rest). Geprüft unter der Sperre des
  Belegs (dieselbe wie das Journal der Gesellschaft) – zwei gleichzeitige sehen einander; dieselbe Sperre nehmen
  Positionen, Eigentum, Frist, Offerte und Zusage.
- Steht in der Fassung `offer` oder `deposit`, gehen Anzahlungs- und Teilrechnung erst **nach der Zusage**; bei
  `deposit` ist die erste Rechnung danach die Anzahlung (eine Teilrechnung erst, wenn sie gestellt ist). Bei
  `nothing` geht die Teilrechnung von Hand jederzeit (die Anzahlung nach einer Zusage).
- Anzahlung und Teil werden **kumulativ** je Satz verteilt (alles bisher Gestellte samt dieser Rechnung nach der
  ganzen Leistung, minus das je Satz schon Gestellte, `money.allocate_part`): keine Zeile wird negativ, auch die
  der Schlussrechnung nicht; ist alles in Teilen gestellt, geht eine Schlussrechnung über 0 (mit Papier).
- Die Teilrechnung prüft ihren Leistungszeitraum wie die Rechnung (kein Satzwechsel darin); rechnet eine frühere
  einen Code mit einem anderen Satz, wird die spätere abgewiesen – es gilt der Satz am Tag der Leistung; der Satz nennt den Weg (Storno, neuer Auftrag).
- **Quittungen** (E3) werden der Reihe nach auf die gestellten Rechnungen angerechnet: jede zeigt die noch nicht
  angerechneten unter «Bereits erhalten», höchstens bis zu ihrem eigenen Betrag, der Rest geht zur nächsten –
  nie doppelt. Zahlteil = Betrag der Rechnung − hier angerechnete Quittungen.
- **Fällig** ist die älteste nicht gedeckte Rechnung (Zahlungen der Reihe nach angerechnet): offene Posten, die
  Aufgabe und «Zahlbar bis» nennen ihre Nummer und ihr Datum (EINE Abfrage).
- Die **Geldzeilen der Schlussrechnung** sind je Satz `ganz − Σ frühere` (Netto **und** Steuer je für sich) –
  so ist **Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung**, auf den Rappen (R61, I22).
- Das **Papier der Schlussrechnung** zeigt alle Positionen und das Total der ganzen Leistung je Satz, darunter
  «Abzüglich» je frühere Rechnung: Art, Nummer, Datum, Netto und MWST **je Satz**, dann «Noch zu bezahlen».
  Der QR-Zahlteil trägt den Rest (abzüglich Quittungen aus E3 wie bisher; ≤ 0 → kein Zahlteil). Gibt es
  keine früheren Rechnungen, heisst das Papier «Rechnung» wie in E2.
- Anzahlungs- und Teilrechnung: Papier mit Bezug auf die Offerte bzw. Zusage, Betrag je Satz, Steuer,
  QR-Zahlteil, Mail aus der Eingabe wie in E2. Journalnummer, Periode, T13 wie jede Rechnung.
- Eine Zahlung vor jeder Rechnung bleibt eine Quittung (E3). Nach einer Anzahlungsrechnung ist eine Zahlung
  eine gewöhnliche Zahlung auf den Beleg.

## Was man sieht

- **Auftrag, oben**: das Schloss mit Satz (T2), solange es gilt.
- **Abschnitt «Geld»**: die Stufen als Leiste (Offerte · Zusage · Rechnungen), darunter **ein Hauptknopf**
  je Stufe: «Offerte stellen» → (wartet auf Zusage, daneben «Zusage erfassen») → «Anzahlungsrechnung stellen»
  (bei `deposit`, vorbelegt) → «Rechnung stellen». «Teilrechnung» und eine Anzahlung von Hand als leiser Knopf.
  Eigentumswahl als zwei Knöpfe (keine Vorbelegung), nur wenn eine Ware-Position da ist. Keine `<select>`.
- **`/dokument` einer Offerte**: das Papier, «Offerte annehmen» mit Namensfeld; in der Sprache der Seite wie
  «Mit Karte bezahlen» (de · fr · en · it).

## Rechte

Offerte stellen, Zusage erfassen, Anzahlungs-/Teil-/Schlussrechnung: wie «Rechnung stellen» (E2). Annehmen per
Link: wer den Link hat (öffentlich, wie Bezahlen), höchstens 10 Versuche je Stunde und Link. Die Grenze über alle
Links zählt erst, wenn der Link gilt.

## Wächter und Invarianten

- **I22** Σ Steuer aller Rechnungen eines Belegs mit Schlussrechnung = Steuer der Gesamtleistung je Satz
  (Gegenprobe: Abzug netto ohne Steuer → rot).
- Eine Zusage je Beleg (eindeutiger Index; Gegenprobe ohne Index → rot).
- Eine abgelöste oder veränderte Offerte lässt sich nicht annehmen (Fingerabdruck; Gegenprobe ohne Prüfung → rot).
- T2 hält die Schlussrechnung ohne Zusage bzw. bezahlte Anzahlung.
- Positionen nach Zusage nicht änderbar.
- Anzahlung + Teil ≤ Total.

## Nicht in E4

Storno nach Anzahlung, Gutschrift, Mahnung, Fremdwährung (E5) · Nachträge nach der Zusage (E10) · Arbeit
(Schritte) hinter dem Schloss (E10) · Eigentum am Stück (E9) · Unterschrift statt Name bei der Zusage
(die bestehende Unterschrift auf `/dokument` reicht später, Option) · Form der Schlussrechnung vom Treuhänder
abgenommen (U7, vor dem Prod-Release).
