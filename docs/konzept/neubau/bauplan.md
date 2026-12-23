# Bauplan – Neubau des Kerns (Prozess, Artikel, Stück, Auftrag, Geld)

> **Status: Vorschlag vom 18.12.2026; die fünf Entscheide in §10.1 hat der Inhaber am 18.12.2026 getroffen** (Nr. 1 und 3
> anders als empfohlen, Nr. 5 offener; Zielbild nachgezogen als E-1 bis E-4, hier E-5 und E-6). Offen bleibt §10.2.
> Grundlage sind das Zielbild `zielbild-fassung-9.md` (eingefroren und verbindlich; Regeln R1–R84, Tore T1–T13) und
> `docs/history/neubau/bestandsaufnahme-code.md` (Code heute, Weg der Datenbank, Befunde 1–12). Dazu `docs/history/neubau/prod-bestand.md`,
> `docs/history/neubau/runden/r12-entscheide.md` (13–15), `docs/history/neubau/runden/r12-treuhand.md`, `docs/history/neubau/runden/r13-abo.md`, `docs/history/neubau/runden/r14-nummer-w19.md` und
> `docs/history/neubau/runden/r14-objektnummer.md`.
> Am Tisch sassen: Lead-Entwickler (**LE**), Release- und Betriebsverantwortlicher (**RB**), Werkstattmeister (**WM**),
> Treuhänder (**TH**), Produkt-Designer (**PD**) und Red Team (**RT**).
> **AT** = Arbeitstag (Lead mit Claude), inklusive Tests, Wächter, Doku und Einarbeitung der Stecknadel-Rückmeldungen.

---

## 0 · Das Wichtigste

1. **Zuerst kommen die Vorarbeiten (E0) und das Entfernen des alten Kerns (E1).** Danach folgt als erste Scheibe für
   Januar **«Rechnung stellen» (E2)**: Vorlage, dünner Auftrag ohne Stück und Beleg. Dazu gehören schon die
   endgültige Form der Geldereignisse, die Journalnummer (im Hintergrund), die Rechnungsnummer als Objektnummer des
   Papiers und die Steuercodes.
2. **Der alte Beleg wird auf Prod nie für eine echte Rechnung benutzt** (Entscheid des Inhabers). Das Journal beginnt
   mit E2 auf Prod (siehe §2).
3. **Ab E2 laufen zwei Spuren nebeneinander:** die Geld-Spur (E3–E7) und die Werkstatt-Spur (E8–E13). Danach folgen
   Planung und Wiederholung (E14–E15) und am Ende die Buchhaltung (B1–B6).
4. **`develop` ist nach jeder Etappe releasefähig.** Es gibt kein festes Release-Fenster und keinen festen Rhythmus
   (Entscheid des Inhabers); einzige Regel: **rund um einen Lohnlauf kein grosser Umbau auf Prod** (§7).
5. **Aufwand des Kerns:** rund **100–145 AT**, mit zwei Spuren **etwa 6–7 Monate** Kalenderzeit. Dazu kommt die
   Buchhaltung mit **50–80 AT**. Der kritische Pfad läuft durch die Werkstatt-Spur.

---

## 1 · Leitplanken für jede Etappe

| # | Leitplanke | Folge |
|---|---|---|
| L1 | **Dünne Scheibe:** Jede Etappe ist auf Dev mit echten Fällen nutzbar und für sich vollständig. Es gibt keine halbe Oberfläche und keinen Feature-Schalter (beides ist in CLAUDE.md entfernt). | Ein Knopf, der noch nicht kann, steht nicht da. Was später kommt, ist eine Zeile mit Satz (R79/R84), kein Platzhalter. |
| L2 | **Logik eingefroren, Oberfläche geformt:** Regeln und Tore stehen im Zielbild. Die Form der Oberfläche entsteht am echten System, aus den Stecknadel-Rückmeldungen. | Eine Rückmeldung ändert Wörter, Anordnung und Gewicht. Eine Regel ändert sie nur über einen Entscheid des Inhabers. |
| L3 | **Wörter an EINER Stelle:** `domain/words` wird nach `lib/vocab.ts` generiert (R83). | Eine Wortänderung ist eine Zeile und ein Generatorlauf (gebaut in E0). |
| L4 | **Keine Rückwärtskompatibilität für den Kern.** Personen, Firmen, Gesellschaften, Dokumente (mit Schloss und Referenzen), Kommunikation, Log, Zeit und Lohn bleiben unberührt und aufrufbar. | Jede Etappe prüft genau diese Bereiche mit (Gate und Abnahmeschritt «Lohn und Dokumente unverändert»). |
| L5 | **Neue Ereignisse tragen ein neues Präfix** (`piece.*`, `step.*`, `money.*`, `version.*`). Keine Ableitung liest `process.*`. | Das verhindert, dass alte Ereignisse von Dev oder Reste auf Prod neue Bilder verfälschen (Wächter in E2). |
| L6 | **Jedes Tor ist eine Konstante in `TORE`, einzeln abschaltbar** für die Gegenprobe (Zielbild 5.3). | Jede Etappe, die ein Tor baut, zeigt im PR die Gegenprobe: Tor aus → Test rot. |
| L7 | **Die Geldereignis-Form steht ab E2 fest** (Zielbild 6.8 = «Buchhaltung E0»). | Jede spätere Geld-Etappe füllt nur Arten aus. Eine Form ändert sich nicht nachträglich. |

---

## 2 · Entscheid: Rechnungen, bis der neue Kern steht (entschieden 18.12.2026)

**Frage:** Bleibt der alte Beleg bis zu seinem Ersatz nutzbar, oder ist die erste Scheibe die Rechnung?

**Entscheid des Inhabers (18.12.2026, auf Empfehlung des Tischs): Die erste Scheibe nach den Vorarbeiten ist die
Rechnung (E2). Das alte System wird auf Prod nicht für Rechnungen benutzt, bis der Neubau steht.** Was vor E2 auf Prod hinaus muss, schreibt der Treuhänder ausserhalb, mit
klarem Stichtag. Das Journal des ERP beginnt mit der ersten Rechnung aus E2.

| Grund | Wer |
|---|---|
| Eine echte Rechnung im alten Beleg ist ein **Buchungsbeleg** (R71, GeBüV 10 Jahre). Ihre Zeilen in `vouchers` dürften nie mehr gelöscht werden. Damit wäre der Drop in E2 blockiert, oder es bräuchte eine Übernahme alter Belege. Beides kostet mehr als E2. | TH, RB |
| Es gäbe zwei Nummernreihen in einem Geschäftsjahr: `<Auftrag>-n` (mit Strich, im Widerspruch zu R4/W3) und die Objektnummer des Papiers (E-1). Das Journal wäre für Januar nicht vollständig (R5). | TH |
| Für eine Rechnung braucht der alte Beleg einen Artikel, einen Auftrag und einen Prozess mit dem Modul «Zahlung». Genau dieses Planen nennt der Inhaber «chaotisch und wirr» (r12-entscheide 7a). | PD, WM |
| Die Werkstatt kann einige Wochen auf Papier laufen (Zielbild R57: Papier, Nachtrag mit Grund). Geld kann das nicht: Liquidität, MWST-Quartal und der Parallelbetrieb mit dem Treuhänder brauchen ab der ersten Rechnung ein sauberes Journal. | LE, TH |
| E2 legt die Form der Geldereignisse fest. Jede spätere Etappe füllt sie nur noch (bestandsaufnahme §6.2). E2 baut ausserdem das ganze Gerüst einmal durch, also Vorlage-Fassung → Auftrag → Beleg → Papier → Mail → `/dokument`. So formt sich die Oberfläche früh an einem echten Datensatz. | LE, PD |

**Gegenstimme RT:** «E2 ist mit 10–13 AT keine dünne Scheibe.» Die Antwort darauf: Der reine Fachteil
(Steuercodes, Rundung, Journal, Rechnungsarten) hat keine Datenbank und keine Oberfläche. Er wird ab KW 52 neben E0
gebaut (§9). Die sichtbare Scheibe kommt damit rechtzeitig vor dem Lohnlauf im Januar.

**Notweg**, falls eine Rechnung vor E2 auf Prod hinaus muss: Der Treuhänder schreibt sie in seiner Software. Das
ERP legt sie nur als Dokument an der Person ab (Art «Rechnung (extern)»), ohne Geldereignis. Der Stichtag wird in
`docs/history/` festgehalten.

---

## 3 · Übersicht

| E | Etappe | Ziel in einem Satz | Spur | AT | hängt ab von | Prod frühestens |
|---|---|---|---|---|---|---|
| E0 | Vorarbeiten | Prod sichern, Start robust machen, bleibende Teile vom Kern lösen und MWST-Soll festhalten – ohne fachliche Änderung. | Fundament | 5–7 | – | KW 1 |
| E1 | Alter Kern weg (D1) | Code, Oberfläche und Tests des alten Kerns entfernen; die Tabellen bleiben. | Fundament | 2–3 | E0 | KW 2 |
| E2 | **Rechnung stellen** (D2) | Drop der alten Tabellen; Vorlage mit Fassung, dünner Auftrag ohne Stück, Beleg mit Geldereignis, Journalnummer und Steuercodes; Rechnungsnummer = Objektnummer des Papiers; Rechnung per Mail mit QR. | Fundament | 10–13 | E1 | **18.–19.1.2027** |
| E3 | Geld kommt herein | Zahlungen (bar, Überweisung, Karte), Saldo, Rest ausgleichen, Zahler ≠ Partei, Quittung. | Geld | 5–7 | E2 | Feb. |
| E4 | Offerte, Anzahlung, Schluss | Offerte → Zusage per Link, «Geld vorher», Anzahlung, Teil- und Schlussrechnung mit Abzug je Satz. | Geld | 7–10 | E3 | März |
| E5 | Korrigieren, mahnen, Ausland | Gutschrift ganz und teilweise, Storno nach Anzahlung, Mahnung, Export und Proforma, Fremdwährung mit Kurs. | Geld | 5–8 | E3 | März/April |
| E6 | Ausgaben | Lieferantenrechnung am Auftrag und an der Gesellschaft (Kostenart), Einfuhr, Bezugsteuer, Einstand. | Geld | 5–7 | E2 | April |
| E7 | Lohn als Geldereignis | Lohnlauf, Zahlungsdatei und Spesen schreiben ins Journal; Zahlungsdatei zu zweit. | Geld | 4–6 | E2, nach dem Lohnlauf Januar | März (nicht um den Lohnlauf) |
| E8 | Artikel mit Fassung | Artikel, Fassung «-n», Freigabe mit Grund, «austauschbar?», Onshape-Abzug je Fassung, Etikett. | Werkstatt | 6–9 | E2 | Feb. |
| E9 | Stück, Ort, Lager | Jedes Stück ein Ding; Eingang mit Los und Zeugnis, Bewegen, Bestand «frei bei uns», sperren und verschrotten. | Werkstatt | 8–12 | E8 | März |
| E10 | Schritte, Aufgaben, Zeit | Schritt erledigen je Stück, Aufgaben am Datensatz nehmen, Stempel auf der Aufgabe, «Jetzt». | Werkstatt | 8–11 | E9 | April |
| E11 | Prüfen | Prüfpunkte in fünf Formen, Befund, Nacharbeit, zweite Person, «manchmal», Abweichung. | Werkstatt | 9–13 | E10 | Mai |
| E12 | Womit | Material mit Inhalt und Rest, Los, Plan «älteste zuerst, am Ort», Betriebsmittel belegen, «steckt in». | Werkstatt | 7–10 | E10 | Mai |
| E13 | Schluss als Tor | Hinaus nur Gutes; Lieferschein, Prüfprotokoll, Konformitätserklärung; Rechnung über gute Stücke; Fassung beim Scan. | Werkstatt | 7–10 | E11, E12, E4 | Juni |
| E14 | Termine, Fristen, Kosten | Termin an Start, Schritt und Schluss, Woche, «gültig bis» → «Starten», «gehört zu», Kosten und Marge. | Planung | 7–10 | E10 (E13 für Fristen am Stück) | Juni/Juli |
| E15 | Wiederholung | Lieferabo und Miete; der Auftrag ist der Mietvertrag (gebaut 22.12.2026). | Planung | 7–10 | E13, E14 | Juli/Aug. |
| B1–B6 | Buchhaltung | Journal-Export bis Archiv (Zielbild 6.8 «E1–E6»), nicht detailliert. | Buchhaltung | 50–80 | E2–E7 | ab Q3 |

---

## 4 · Die Etappen

### E0 · Vorarbeiten (ohne fachliche Änderung)

**Ziel:** Prod ist gesichert. Ein Drop kann den Rückfallweg nicht mehr zerstören. Die bleibenden Teile hängen nicht
mehr am Kern. Das MWST-Wissen der alten Tests liegt als Tabelle vor.

**Abnahme durch den Inhaber auf Dev:**
1. Die Vorschau des Lohnlaufs Januar 2027 zeigt **dieselbe Prüfsumme** wie vor E0 (der Wert steht im Rundenbericht).
2. Ein Dokument freigeben und per Mail aus der Eingabe senden: Das funktioniert wie bisher.
3. Eine Stecknadel-Rückmeldung zum ERP landet an ihrer neuen Heimat (siehe unten) und ist dort im Verlauf sichtbar.
4. Im Rundenbericht steht, dass Prod gesichert ist (Backup-Kennung, `pg_dump` mit Grösse, PITR an) und wie viele
   Zeilen jede Tabelle hat (Kern = 0).

**Umfang:**

| Teil | Inhalt |
|---|---|
| Betrieb (RB, Inhaber mit Prod-Rechten) | `scripts/dump-db.sh` mit `PROJECT` als Parameter (Befund 10). On-demand-Backup und `pg_dump` von Prod. PITR auf Prod prüfen und einschalten. Retention des Bucket `inexxio-prod-files` gegen R71 (≥ 11 Jahre) prüfen. Prüfabfrage V0 (bestandsaufnahme §3.2) und Zählstand nach `docs/history/`. |
| Backend | `to_regclass`-Schutz in `statuses.terminal_guard_sql` und `log.triggers_sql` (Befund 6). `uid_of` → `services/sites` (Befund 7). Status-Katalog teilen, die Dokument-Achse in einen eigenen Katalog (Befund 8). `tasks`, `fields` und `requirements` als Registry: jede Quelle meldet sich an. Fähigkeiten werden **Daten des Betriebs** (E-4): die 7 Startdaten werden angelegt und gelesen, die 8 alten Kompetenzen gelten weiter (Expand für E2). `domain/words` als Wörterbuch mit Generator. |
| Frontend | `module-ui.tsx` → neutraler Ort `components/erp/ui/` (Befund 9; Lohn, Zeit, Zahlungen, Feed). **Neue Heimat der Stecknadel:** Heute landet sie als Notiz an den Artikeln «ERP» und «Website» (`lib/pin-point.PIN_HOMES`). Diese Artikel fallen in E1/E2 weg. Neu ist die Notiz an der Betreiber-Gesellschaft, mit «ERP» bzw. «Website» in der Stelle-Zeile. Ohne das gehen ab E1 alle Rückmeldungen ins Leere. |
| Tests | **MWST-Soll herausschreiben:** `backend/tests/money_cases/mwst_soll.md` und dieselben Fälle maschinenlesbar (Eingabe → Netto, Steuer je Satz, Rundung), aus `test_voucher_module` und `test_zahlung_ablauf`. Fälle: Inland gemischt, Export, Reverse Charge, nicht steuerbar, Proforma, Ausbuchung, Überzahlung, Gutschrift, Mahnung, Skonto je Satz (M14). Die Tabelle wird **heute gegen den alten Code gefahren**. Damit ist bewiesen, dass sie stimmt. Ab E2 läuft sie gegen den neuen Code. Befund 3 (Aufgabe Ausfuhrnachweis verschwindet) wird als Testfall festgehalten. |
| Migration | keine |

**Regeln/Tore:** R71 (Betrieb), R83 (Wörterbuch und Wächter, vorerst mit Ausnahmeliste der alten Kern-Dateien).

**Wächter und Gegenprobe:**
- Start-Test: In einem Testschema fehlt eine gemappte Tabelle, und der Start läuft trotzdem durch. Gegenprobe: ohne
  `to_regclass` → rot.
- Import-Wächter: Bleibende Module (Lohn, Zeit, Dokumente, Kommunikation, Rechtstexte) importieren keinen Kern-Dienst,
  auch nicht innerhalb von Funktionen. Gegenprobe: `legal → voucher_head` zurücksetzen → rot.
- Wörterbuch-Wächter R83: Ein verbotenes Wort ausserhalb der Ausnahmeliste → rot.

**Risiken:** Für die Prod-Sicherung braucht es Rechte des Inhabers (gcloud). Der Status-Katalog wird auch von
`document-detail` und `record-status` gelesen; ein Bruch dort zeigt sich im Typecheck.
**Schätzung:** 5–7 AT. **Abhängigkeiten:** keine.

### E1 · Alter Kern weg (D1 – Code weg, Tabellen bleiben)

**Ziel:** Das ERP läuft ohne den alten Kern. Die alten Tabellen stehen unberührt. Damit ist der Drop in E2
rückfallsicher.

**Abnahme auf Dev:**
1. Im Feed stehen Personen, Firmen und Dokumente. Artikel, Aufträge und Instanzen gibt es nicht mehr.
2. Lohn-Vorschau, Kommen/Gehen, Abrechnung und Zeitkalender funktionieren unverändert (gleiche Prüfsumme).
3. Im «+» bereitet die KI für «Lege Person X an» einen Vorschlag vor. Er lässt sich übernehmen.
4. Eine Stecknadel-Rückmeldung landet an der Betreiber-Gesellschaft.

**Umfang:**

| Teil | Inhalt |
|---|---|
| Backend | Router, Dienste, Modelle und Schemas des Kerns und des Belegs entfernt (Liste: bestandsaufnahme §1.2/§1.3, die wiederverwendbaren Teile bleiben als Bibliothek: `currency`, `incoterms`, `qrbill`, `a4`, `stripe_pay`-Kern, Sätze aus `domain/voucher`). Der Kern ist raus aus `log.OBJECT`/`TABLE_WORDS`, die alten Tabellen stehen in `PENDING_DROP_TABLES` und `docs/backlog.md`. `tick.loop` ist aus. `ai_tools.ROUTES` ohne Kern. |
| Frontend | Prozess-Editor, Prozessbild, Ausführung, Datensätze Artikel/Auftrag/Instanz, Beleg-Karte entfernt; Feed ohne diese Typen; `lib/api.ts` und generierte Typen neu erzeugt. |
| Doku | `PROCESS_CORE.md` und `SYSTEM_LOGIC.md`: Der alte Inhalt geht nach `docs/history/`. Neu ist ein Verweis auf das Zielbild plus die Soll-Liste R1–R84 mit Status «offen · gebaut in Ex». `docs/attic.md` bekommt Modultypen, Stichprobe, Kette, «eine Rechnung je Modul» und den alten Beleg. CLAUDE.md: Abschnitte «Datenmodell», «Module» und «Zahlung» werden auf «im Neubau» gekürzt. |
| Migration | keine |

**Regeln/Tore:** keine neuen.

**Wächter und Gegenprobe:**
- `test_removed` um die entfernten Begriffe erweitert. Gegenprobe: eine alte Route wieder einhängen → rot.
- Die Ausnahmeliste des Wörterbuch-Wächters ist **leer**. Gegenprobe: «Instanz» in einer Datei → rot.
- `test_api_routes` ist grün, der Schema-Wächter mit `PENDING_DROP` ebenso.

**Risiken:** Unerwartete Kanten aus dem Zyklus, wenn E0 eine übersehen hat (dann bricht der Typecheck). Auf Dev gehen
die Testaufträge verloren; das ist bewusst so.
**Schätzung:** 2–3 AT. **Abhängigkeiten:** E0 (MWST-Soll muss vor dem Löschen der Tests stehen).

### E2 · Rechnung stellen (D2 – Drop und erste neue Tabellen) – **die Januar-Scheibe**

**Ziel:** Der Inhaber stellt eine echte Rechnung aus einem Auftrag: mit eigener Nummer (Objektnummer des Papiers),
lückenlos im Journal, mit Steuercode, als Papier
per Mail mit QR-Rechnung.

**Abnahme auf Dev (mit echten Fällen):**
1. Vorlage «Service Regie» anlegen (Start «ohne Stück», Schluss «Rechnung am Schluss») und Fassung «-1» mit Grund
   freigeben. Ohne Grund erscheint ein Schloss mit Satz (T1).
2. Auftrag für einen echten Kunden anlegen (Termin «fertig bis»). Auf dem Datensatz steht genau ein roter Hauptknopf:
   «Rechnung stellen».
3. Positionen eintragen (Leistung und Ware, Inland 8.1 % und 2.6 %), dazu eine Position zu Preis 0 mit Grund
   «Kulanz». Vorschau → «Freigeben und senden» aus der Eingabe. Die Mail kommt an, `/dokument` zeigt das Papier, der
   QR-Schein ist lesbar.
4. Die Rechnungsnummer ist die 9-stellige Objektnummer des Rechnungspapiers, ohne Strich, vergeben erst bei
   «Freigeben» (die Vorschau sagt «wird bei der Freigabe vergeben»). Darunter steht «Auftrag <Nr>»; die QR-Referenz
   enthält die Rechnungsnummer. Das Geldereignis dazu trägt die nächste Journalnummer der Gesellschaft (1:1); eine
   zweite Rechnung bekommt ihre eigene Objektnummer und die nächste Journalnummer. Das Rechnungspapier lässt sich nicht
   ablösen. Eine Rechnung über 0 im Inland (Grund «Kulanz») bekommt ebenfalls ein Papier mit Nummer.
5. Periode bis 31.12.2026 sperren. Eine Rechnung mit Belegdatum Dezember bekommt die Buchungsperiode Januar (T13).

**Umfang:**

| Teil | Inhalt |
|---|---|
| Migration 216 | **Prüfung zuerst:** Hat eine Kern-Tabelle auf Prod Zeilen, bricht die Migration ab. Der Dienst startet dann nicht, die alte Revision bleibt. Danach `DROP VIEW process_log` und `DROP TABLE` der 13 Kern-Tabellen (Reihenfolge nach bestandsaufnahme §3.2), `DROP FUNCTION instance_units_terminal_guard` und die `task_focus`-Zeilen des Kerns. In `objects` werden die alten Typen umbenannt (`*_alt`). `user_profiles.competences` wird auf die 7 Fähigkeiten abgebildet (Konstruieren beim Admin). |
| Migration 217 | `templates`, `versions` (eine Tabelle Fassung für Vorlage **und** später Artikel; unique (Ding, n); append-only nach der Freigabe), `orders` (Fassung, Partei, Termin, «gehört zu», Sparte), `vouchers`, `voucher_lines`, `money_events` mit Zeilen je Steuercode (append-only), Zähler je Gesellschaft für die Journalnummer (unter Sperre, keine Postgres-Sequenz), Unique beidseitig Rechnungs-/Gutschriftspapier ↔ Geldereignis, `periods` («abgeschlossen bis» je Gesellschaft). Volle Spaltensätze; `OBJECT`, `TABLE_WORDS` und `APPEND_ONLY` im selben Deploy. |
| Backend | `domain/money`: Steuercodes mit `gilt ab` (Tabelle je Jahr wie `payroll_federal`, R63), Rechnungsart (in E2 «Einzel»), Rundung je Satz auf der Summe (aus `domain/voucher` übernommen), Preis-0-Gründe (R68). `services/journal`: Nummer unter Sperre, Periode (R5, R66). «Freigeben» in einer Transaktion: Objektnummer ziehen → Papier mit dieser Nummer rendern → Dokument (Art «Rechnung») anlegen → Geldereignis mit Journalnummer schreiben (R1, R5); `documents.replace` gesperrt für Rechnung und Gutschrift (R60); QR-Referenz aus der Rechnungsnummer. `services/versions.release` (R21, R23), `orders.create` (Anlegen = Freigeben, R24). Beleg: Gesellschaft wählen/vorwählen und Anschrift einfrieren (aus `voucher_head`), Papier aus `a4`, Vorschau → Freigeben, Mail aus der Eingabe (`sending`, `mail_draft`), Link `/dokument`, QR. Leistungsdatum **oder Zeitraum** (L4). In E2: Hauswährung CHF, Inland und Dienstleistung ins Ausland. Ware ins Ausland und Fremdwährung sind gesperrt mit Satz «kommt mit E5». `TORE`-Gerüst mit T1, T7 (Preis 0) und T13. |
| Frontend | Datensatz-Aufbau nach Zielbild 7.3 (Kopf, ≤ 4 Zahlen, ein Hauptknopf, Schloss mit Satz, Abschnitte), Vorlage mit Start und Schluss (Schritte noch nicht), Auftrag, Abschnitt «Geld», «+» → Auftrag und Vorlage. Feed: Aufträge und Vorlagen. `R82`: kein `<select>` (ESLint, zunächst für die neuen Verzeichnisse). |

**Regeln/Tore:** R1, R3, R4, R5, R19 (Vorlage), R21, R23, R24, R28 (Start/Schluss), R44 (ohne Stück), R52 (Schluss),
R58 (am Auftrag), R59, R60, R63, R64, R66, R68, R70, R71, R77, R78–R84 (Wächter), T1, T7 (Teil), T13.

**Wächter und Gegenprobe:**
- MWST-Soll aus E0 läuft gegen `domain/money`.
- Invariante «Journalnummer lückenlos je Gesellschaft». Gegenprobe: eine Nummer ohne Sperre ziehen → im
  Nebenläufigkeitstest rot.
- R4: Eine Formatierfunktion für «Nr-n» und ein Test über alle Papiere. Gegenprobe: ein Strich in der
  Rechnungsnummer → rot.
- E-1: 1:1 Rechnung ↔ Geldereignis (Invariante «Registry = Journal»). Gegenprobe: Rechnungspapier ohne Geldereignis
  bzw. Geldereignis «Rechnung» ohne Papier → rot; Ablösen eines Rechnungspapiers → abgewiesen.
- R59/R77: Es gibt keine Schreibstelle für Beträge ausser dem Beleg und kein Kontofeld im Kern.
- L5: Ein `process.*`-Ereignis im Log ändert kein neues Bild.
- R84: Für jedes gebaute Tor ein sichtbarer Satz. Je Tor die Gegenprobe (Tor aus → rot).
- `test_log`: jede neue Tabelle in `OBJECT`. Schema-Wächter in beiden Richtungen.

**Risiken:**
- **Grösster Einzelpunkt des Plans:** Drop und Neubau in einem Release. Abgesichert ist das durch E1 als
  Rückfallrevision, die Prüfung in 216 und das Backup am Tag des Release (§7.3).
- Die Form der Geldereignisse muss beim ersten Mal stimmen (L7). Darum liest der Treuhänder das Feldschema vor dem
  Merge gegen.
- Der Treuhänder bestätigt den Prüfweg der Nummern (Journal ↔ Registry, Sprünge) in der Verfahrensdokumentation vor
  dem Prod-Release (§10.2).
- Termin 19.1. verpasst → nach dem Lohnlauf Januar (Notweg §2).

**Schätzung:** 10–13 AT, davon 3–4 AT Fachteil ohne Datenbank, parallel ab KW 52. **Abhängigkeiten:** E1; Entscheide
1, 4 und 5 aus §10 (getroffen 18.12.2026).

### E3 · Geld kommt herein

**Ziel:** Jede Zahlung zu einer Rechnung wird ein Geldereignis. Der Beleg weiss, was offen und was erledigt ist.

**Abnahme auf Dev:**
1. Zur Rechnung aus E2 eine Überweisung mit QR-Referenz erfassen. Der Beleg ist erledigt.
2. Eine Teilzahlung erfassen und den Rest mit Grund ausbuchen (Steuerminderung je Satz). Eine Überzahlung behalten.
3. Auf `/dokument` mit Karte bezahlen (Stripe-Testmodus). Gebucht wird erst durch den Webhook.
4. Eine Zahlung «durch Versicherung X» (Zahler ≠ Partei). Eine falsch erfasste Zahlung gegenbuchen.
5. Eine Zahlung vor jeder Rechnung erzeugt eine Quittung mit Steuerpunkt.

**Umfang:** Backend: Geld-Zeilen aus `voucher_money` als Geldereignisse (Zahlung, Ausbuchung, Überzahlung,
Gegenbuchung), `stripe_pay` und Webhook umgehängt, Quittung, Zahlungen-Liste, Aufgabenquelle «Beleg: wir sind dran».
Frontend: Abschnitt «Geld» mit Saldo und Zeilen, Bezahlkarte. Migration: höchstens Spalten an `money_events`
(Zahler, Referenz eindeutig).
**Regeln/Tore:** R65, R67, R59; MWSTG 41/24 aus dem MWST-Soll.
**Wächter:** Eine Referenz gehört zu genau einer Zahlung (Unique). Gegenprobe ohne Index → rot. «Was niemand
verifiziert, steht nicht als von Hand» (Karte nur über den Webhook). Ausbuchung je Satz (M14).
**Risiken:** Der Stripe-Webhook in zwei Umgebungen (Schlüssel). **Schätzung:** 5–7 AT. **Abhängigkeiten:** E2.

### E4 · Offerte, Zusage, Anzahlung, Schlussrechnung

**Ziel:** Ein Projekt wie der Heukran läuft im Geld vollständig: Offerte → Zusage per Link → Anzahlung →
Teilrechnung → Schlussrechnung mit Abzug je Satz.

**Abnahme auf Dev:**
1. Offerte an einen echten Kunden. Er nimmt per Link als «<Name>» an. Angenommen wird nur die aktuelle Fassung.
2. Die Eigentumswahl ist Pflicht ohne Vorbelegung. Ohne Wahl gibt es keine Offerte.
3. Vorlage mit «Geld vorher: + Anzahlung 30 %»: Der Auftrag zeigt ein Schloss mit Satz, bis die Anzahlung bezahlt ist
   (T2).
4. Teilrechnung, dann Schlussrechnung. Sie zieht Anzahlung und Teil je Satz mit Nummer und Datum ab. Σ Steuer stimmt.

**Umfang:** Rechnungsarten Anzahlung · Teil · Schluss (R61), Steuerpunkt je Art, Positionen bis zur Zusage gerechnet
und mit ihr festgeschrieben, `offered_hash`/`fingerprint` aus `voucher_offer`, Start «Geld vorher». Frontend:
Offerte, Stufen, Zusage auf `/dokument`.
**Regeln/Tore:** R45, R61, R15 (Wahl eingefroren), T2.
**Wächter:** Invariante «Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung», auch über alle Belege.
Gegenprobe: Abzug netto ohne Steuer → rot.
**Risiken:** Die Form der Schlussrechnung (U7) muss der Treuhänder vor dem Prod-Release abnehmen (§10, später
fällig). **Schätzung:** 7–10 AT. **Abhängigkeiten:** E3.

### E5 · Korrigieren, mahnen, Ausland

**Ziel:** Fehler werden mit Gutschrift berichtigt. Offene Rechnungen werden gemahnt. Ware geht MWST-sauber ins
Ausland.

**Abnahme auf Dev:**
1. Teilgutschrift über eine Position mit Grund. Das Papier hat seine eigene Objektnummer und nennt die
   Rechnungsnummer und das Datum der Originalrechnung.
2. Storno nach bezahlter Anzahlung: Gutschrift der Anzahlung plus Rechnung über die Stornogebühr.
3. Mahnung Stufe 1–3 von Hand. Das Papier nennt gross die Rechnungsnummer. Der Satz steht in der Mail.
4. Lieferung nach DE in EUR: Kurs mit Quelle und Stichtag, Zollwert, Proforma bei 0. Ohne Ausfuhrnachweis bleibt die
   Aufgabe stehen (Befund 3 behoben).
5. Incoterm DDP und «Montage im Ausland» sind nur mit Bestätigung möglich, dazu die Aufgabe «Auslands-MWST prüfen».

**Umfang:** Gutschrift ganz und teilweise (aus `voucher_billing`), Storno als feste Handlung, Mahnstufen, Export,
Zollwert, Proforma, Ausfuhrnachweis als Pflichtdokument, Fremdwährung mit Kurs, Quelle (ESTV-Monatsmittel) und
Stichtag, Geschenk > 500 → Eigenverbrauch.
**Regeln/Tore:** R60, R64 (Kurs), M3/M4/M8–M10.
**Wächter:** MWST-Soll Export und Gutschrift. Die Aufgabe Ausfuhrnachweis verschwindet nie still. Gegenprobe: alter
Vorfilter → rot.
**Risiken:** Die Auslandsfälle hängen an den Antworten des Treuhänders (U2). **Schätzung:** 5–8 AT.
**Abhängigkeiten:** E3.

### E6 · Ausgaben (Lieferantenrechnung, Kosten an der Gesellschaft)

**Ziel:** Jede Eingangsrechnung liegt als Geldereignis mit Dokument im ERP, am Auftrag (Einkauf) oder an der
Gesellschaft (Kostenart).

**Abnahme auf Dev:**
1. Eine echte Versicherungsrechnung als Dokument ablegen. Die KI liest Nummer, Datum, Betrag und MWST-Nr. Der Beleg
   steht an der Gesellschaft mit Kostenart.
2. Eine Onshape-Rechnung bekommt den Steuercode «Bezugsteuer».
3. Einfuhr eines Hubwerks mit Veranlagungsverfügung: Einfuhrsteuer als Vorsteuer, Zoll und Fracht im Einstand.
4. Eine Lieferantenrechnung weicht von der Zusage ab. Der Grund ist Pflicht und bleibt als Nachweis.

**Umfang:** Ausgabe-Beleg an Auftrag **oder** Gesellschaft (R58 vollständig), `reading`/`requirements` an
Geldereignis «Lieferantenrechnung», Steuercodes Einfuhr, Bezugsteuer und «ohne MWST», Einstand je Zeile in CHF (für
E9).
**Regeln/Tore:** R58, R72 (Quelle des Einstands).
**Wächter:** Genau ein Ort je Beleg (DB-Check). Gegenprobe: Beleg mit beiden Orten → rot.
**Risiken:** Die Kostenarten-Liste braucht den Treuhänder. **Schätzung:** 5–7 AT. **Abhängigkeiten:** E2.

### E7 · Lohn und Spesen als Geldereignis

**Ziel:** Lohnlauf, Zahlungsdatei und Spesen stehen im selben Journal. Eine Zahlungsdatei geht nur zu zweit hinaus.

**Abnahme auf Dev:** (1) Ein Lohnlauf März mit denselben Prüfsummen wie vorher. (2) Die Freigabe schreibt
Geldereignisse «Lohnlauf» ohne Beträge im Log. (3) Die Zahlungsdatei verlangt eine zweite Person; der Treuhänder per
Link ist erlaubt. (4) Bestätigte Spesen erscheinen im Journal.
**Umfang:** Lohn → `money_events` (Arten Lohnlauf, Zahlungsdatei, Spesen), T11.
**Regeln/Tore:** R69, T11.
**Wächter:** Alle Lohn-Tests unverändert grün. Gegenprobe T11 aus → rot.
**Risiken:** Berührt den Lohn. Darum **nie** rund um einen Lohnlauf nach Prod (§7). Mit einem Admin
und einer Mitarbeiterin ist die zweite Person knapp; der Weg «extern per Link» muss stehen.
**Schätzung:** 4–6 AT. **Abhängigkeiten:** E2, nach dem Januar-Abschluss.

### E8 · Artikel mit Fassung

**Ziel:** Ein Artikel entsteht und ändert sich nur über freigegebene Fassungen «100000245-n».

**Abnahme auf Dev:**
1. Einen echten Artikel aus Onshape anlegen (z. B. Konsole). Rückverfolgung und «sicherheitsrelevant» sind Pflicht
   ohne Vorbelegung. Fassung «-1» freigeben; der STEP-Abzug liegt als Dokument bei.
2. Zeichnung ändern → Entwurf «-2», Vergleich zur Vorfassung, «austauschbar: Ja», Vorfassung «aufbrauchen» (Tag freiwillig, «spätestens bis …»).
3. Ist der Artikel sicherheitsrelevant und «austauschbar: Ja», gilt die Fassung erst nach Bestätigung durch die zweite Person
   (T9).
4. «austauschbar: Nein» → neue Nummer, die alte zeigt «ersetzt durch».
5. Etikett drucken: QR, gross «100000245-2» und Name.

**Umfang:** `articles` (Einheit, Rückverfolgung, sicherheitsrelevant, Betriebsmittel; «aktiviert» der Buchhaltung mit
Anschaffungswert/-datum/Beleg, Prüfintervall,
Garantie, Mindestbestand), Fassung über dieselbe `versions`-Tabelle, Reifegrad Muster/Serie, `missing_for_release`
und HS übernommen, Onshape je Fassung. Frontend: Artikel-Datensatz, Entwurf, Vergleich, Etikett.
**Regeln/Tore:** R9, R19–R23, T1, T9 (Artikel-Teil).
**Wächter:** Eine freigegebene Fassung ist unveränderlich (DB-Trigger). Gegenprobe: UPDATE → rot. R3: n lückenlos
unter Sperre.
**Risiken:** Die zweite Person extern per Link nutzt den Mechanismus von `/dokument`. Wird er zu schwer, kommt er in
E11 nach. **Schätzung:** 6–9 AT. **Abhängigkeiten:** E2.

### E9 · Stück, Ort, Lager

**Ziel:** Jedes Stück hat eine eigene Nummer, einen Ort und einen Lebenslauf. Bestand heisst «frei bei uns».

**Abnahme auf Dev:**
1. Eine echte Lieferung eingehen lassen (Start «vom Lieferanten»): Los und Zeugnis nach Rückverfolgung, Einstand aus
   der Belegzeile (fehlt sie: «ohne Preis»).
2. Etikett kleben und scannen. Die Suche öffnet das Stück bzw. seinen laufenden Auftrag. Umlagern mit Ziel-Scan.
3. Am Artikel ist der Bestand «frei bei uns». Ein Gerät, das zum Kunden bewegt wird, zählt nicht mehr (Befunde 1/2
   behoben).
4. Ein Stück mit Grund sperren. Ein Auftrag, der es greift, verlangt einen Grund. Verschrotten ab CHF 500 (oder
   «ohne Preis») geht nur zu zweit.
5. Anfangsbestand mit Start «gefunden», Grund «Anfangsbestand».

**Umfang:** `pieces`, `lots`, `order_pieces` (partieller Unique), Ereignisse `piece.*`, gesperrt/verschrottet als
Tatsachen (Trigger «endgültig»), Ort-Zeiger und Halter-Kette (aus `places`), Ableitungen Zustand, Ort, Eigentum aus
Herkunft und «frei bei uns» (eine Lesestelle), Start neu · vom Lieferanten · vom Kunden · aus dem Lager · gefunden,
Schluss gute → Lager | Kunde, Scan in der Suche (Zielbild 7.1.3), `payroll_exit`-Aufgabe «Rückgabe» auf die neue
Ort-Abfrage.
**Regeln/Tore:** R2, R6–R8, R12 (Eingang), R13, R14, R15 (Herkunft), R17, R18 (nie Lager), R25, R27 (freigegebene
Fassung), T12.
**Wächter:** Projektion = Neuberechnung aus dem Log. «Ein Mietgerät beim Kunden ist nie Bestand». Gegenprobe: Filter
nur auf Status → rot. Kein Stück in zwei laufenden Aufträgen. Kein Suffix-Feld.
**Nachtrag 21.12.2026 (E8-Korrektur):** «Aufbrauchen» ohne Tag endet, wenn kein Stück der Vorfassung mehr frei bei uns
ist – dann gilt die neue von selbst (abgeleitet). Am Stück abgeleitet «Gewährleistung bis» und «Garantie bis» ab Lieferung
bzw. Abnahme (`domain/warranty.legal_until` · `warranty_until`; privat oder Firma, gebraucht, AGB angenommen) – dazu das
Land des Kunden: gebraucht an Private in DE/AT/LI 24 Monate, ausser gesondert vereinbart; «gebraucht» nie bei Arbeit an
einer Sache (Änderungsakte U31).
**Risiken:** «Frei bei uns» trifft Bestand, FIFO und später Verbrauch; diese Gegenprobe ist Pflicht (r13-abo R4).
Die Leistung der Halter-Kette bei vielen Stücken; Wächter gegen N+1. **Schätzung:** 8–12 AT. **Abhängigkeiten:** E8
(E6 für Einstand, sonst «ohne Preis»).

### E10 · Schritte, Aufgaben, Zeit

**Ziel:** Die Werkstatt arbeitet einen Auftrag Schritt für Schritt je Stück ab. Die Zeit läuft auf der genommenen
Aufgabe.

**Abnahme auf Dev (Hallen-Tablet):**
1. Vorlage «Konsole schweissen» mit drei Schritten (Was, Wer, Wo) freigeben und einen Auftrag mit drei Stücken
   anlegen.
2. Unter «Jetzt» die Aufgabe nehmen, Stück scannen, «Zuschneiden erledigen», 5 s «Rückgängig».
3. Kommen/Gehen stempeln. Die Stunden stehen am Auftrag und bei der Person (nur selbst und Admin).
4. «Nicht nötig» an einem «manchmal»-Schritt, mit Name und Grund.
5. Etwas ohne Scan nachtragen: mit Grund, sichtbar «ohne Scan».

**Umfang:** Schritt in der Vorlage (Was, Wer mit Fähigkeiten, Wo, immer/manchmal, Unterlagen über `step.document`),
**ein** Verb und ein Endpunkt `steps.done` (Tipp ohne Prüfpunkt), Aufgaben je Stück und Schritt (Registry aus E0),
«Nehmen» am Datensatz, Startseite «Jetzt» (7.2), Zuordnung des Stempels (eine Spalte an `time_entries`, additiv),
Prozessbild als gerade Linie, Hallen-Bedienung (7.4).
**Regeln/Tore:** R10 (einzeln/ohne), R28, R29, R36 (ohne Prüfpunkte), R44, R49–R51, R57.
**Wächter:** Σ zugeordnet ≤ gestempelt (Invariante). R78: kein Knopf in Liste, Feed oder «Jetzt». Gegenprobe:
«Nehmen» in der Feed-Zeile → rot. Kopf auf 390 × 844 ohne Scrollen.
**Nachtrag 21.12.2026 (E8-Korrektur):** «Aufbrauchen ab Auftrag» (die Vorfassung gilt bis zu einem gewählten Auftrag).
Garantie im Auftrag: Preis 0 mit Grund «Garantie» nur innerhalb der Gewährleistung oder Garantie des Stücks, sonst
«Kulanz»; ein Geschenk über CHF 500 gibt einen Hinweis (Eigenverbrauch); die **Garantieverlängerung** ist ein Artikel,
dessen Position auf das Stück zeigt und den Steuercode der Hauptleistung erbt – nur CH und LI, sonst ein Halt mit Satz
(Versicherungsteuer DE/AT); dazu jeder Garantiefall mit Grund (Gewährleistung · Garantie · Verlängerung · Kulanz), Kosten und Ursprungs-Stück
und eine Jahresauswertung (garantiepflichtiger Umsatz, Garantiekosten, Quote über die Jahre, Abgrenzung) – die
Grundlage einer Rückstellung aus Erfahrungswerten (keine Pauschale, U31).
**Risiken:** Berührt `time_entries` (append-only, Lohn liest sie). Darum ist die Spalte additiv, die Lohn-Prüfsummen
bleiben gleich, und kein Release rund um einen Lohnlauf. **Schätzung:** 8–11 AT. **Abhängigkeiten:** E9.

### E11 · Prüfen

**Ziel:** Jede Prüfung ist ein Nachweis je Stück, mit Befund, Nacharbeit und zweiter Person.

**Abnahme auf Dev:**
1. Prüfpunkt «Naht i. O.?» mit «prüft: jemand anderes». Das Stück wartet am nächsten Schritt, die anderen nicht.
2. Ein Mass mit Soll ± ist nicht gut → «Nacharbeit 1 von 2 an …» → gut. Beim dritten Mal ist das Stück gesperrt.
3. Wer trotzdem weiterarbeitet, erzeugt die Abweichung «vor der Prüfung gemacht»; der Schluss hält.
4. Prüfpunkt in der Vorlage ändern → die neue Fassung gilt erst nach der zweiten Person. Laufende Aufträge sehen eine
   vorgeschlagene Abweichung.
5. Protokoll am Auftrag und Lebenslauf am Stück lesen: wer, womit, am Foto oder vor Ort.

**Umfang:** Prüfpunkte in fünf Formen (aus `capture_types`, `measure`, Foto, Unterschrift; 3D-Masse aus
`model-points`), Antwort unique je (Auftrag, Schritt, Stück, Prüfpunkt, Durchlauf), Berichtigen mit Grund, Befund,
Nacharbeit n×, zweite Person (am Foto nur, wenn nicht sicherheitsrelevant und nicht «nur vor Ort»), «manchmal» mit Prüfpunkten zu zweit,
Abweichung mit «verrechnen?» → Beleg (E4).
**Regeln/Tore:** R22 (Prüfung), R24 (Vorschlag), R30–R38, T3, T4, T8, T9.
**Wächter:** je Tor die Gegenprobe. «Nie prüft, wer es gemacht hat». Gegenprobe: dieselbe Person → rot.
**Risiken:** Offener Punkt 1 (Messen an einem Stück mit Inhalt) muss vorher entschieden sein (§10.2). Die zweite
Person ist bei der kleinen Belegschaft oft der Inhaber selbst, ein Engpass im Betrieb. **Schätzung:** 9–13 AT.
**Abhängigkeiten:** E10 (E4 für «verrechnen?»).

### E12 · Womit (Material und Betriebsmittel)

**Ziel:** Material wird aus dem richtigen Stück am richtigen Ort genommen. Ein Betriebsmittel wird belegt, nie verbraucht.

**Abnahme auf Dev:**
1. Konsole aus einer 6-m-Stange: 0.6 m je Stück. Die Stange zeigt den Rest.
2. Schrauben aus der Schachtel. Der Server sagt, aus welcher (älteste zuerst, am Ort).
3. Fehlt Material am Ort, erscheint eine Zeile «gebraucht · frei · am Ort» statt eines Zustands.
4. Die Abkantpresse (Betriebsmittel) wird am Schritt belegt und taucht nie im Bestand auf.
5. «Wo steckt Los X?» → Liste der Produkte. Kundenmaterial verbaut → Aufgabe «Verrechnen».

**Umfang:** «Womit» am Schritt, `need`/`plan` (aus `consumption`, korrigiert), Inhalt und Rest, Verbaut/«steckt in»
als Ableitung aus dem Log (aus `genealogy`), Start «aus einem Stück» (Ausbau), Einstand am Stück.
**Regeln/Tore:** R11, R16, R18, R39, R40, R72.
**Wächter:** Rest = Inhalt − Σ entnommen (Invariante). Gegenprobe: Mietgerät beim Kunden als FIFO-Kandidat → rot.
**Risiken:** Die Leistung des Plans bei vielen kleinen Stücken. **Schätzung:** 7–10 AT. **Abhängigkeiten:** E10
(parallel zu E11 möglich).

### E13 · Schluss als Tor und Papiere

**Ziel:** Hinaus geht nur, was geprüft gut ist. Die Papiere dazu entstehen von selbst als Vorschlag, die Rechnung
geht über die guten Stücke.

**Abnahme auf Dev:**
1. Ein vereinfachter Heukran-Auftrag bis zum Schluss. Eine Konformitätserklärung entsteht nur, wenn alles gut ist,
   und wird von einer bevollmächtigten Person unterschrieben.
2. Ein gesperrtes Stück bleibt (oder geht zurück zum Kunden) und steht nicht als Lieferung auf der Rechnung; die
   Arbeit daran steht als gewöhnliche Leistungszeile (Pauschale aus der Vorlage des Betriebs) – E-2.
3. Ein Stück einer gesperrten Fassung scannen → Schloss mit Satz «… nimm -3 aus Fach A4».
4. Eine Person ohne gültiges Nachweis-Dokument (Beispiel: Schweisser mit abgelaufenem Zeugnis) bekommt die Aufgabe
   nicht angeboten. Antwortet er trotzdem, entsteht ein
   Befund und der Schluss hält.
5. «Verkauf ab Lager» im «+» in einem Zug (Schrauben am Schalter).

**Dazu aus E10b verschoben (Inhaber 21.12.2026, Änderungsakte U41):** das Lieferdatum am Stück, «Garantie bis» (mit
einer verkauften Verlängerung), der Garantiefall an der Position (Preis 0 «Garantie» → Ursprungs-Stück, Frist geprüft,
sonst Kulanz), die Verlängerung auch separat und die Jahresauswertung der Garantiefälle.

**Umfang:** `finish` je Stück, Eigentum aus dem Beleg (R15 vollständig), Lieferpositionen aus Stücken, Papiere
Lieferschein, Prüfprotokoll und Konformitätserklärung (A4, Dokument), «gültig bis» als Angabe eines Dokuments
(Fähigkeit mit Nachweis), Fassungsprüfung beim Scan, Prüfpunkt verlangt Papier im Schluss (R48; «wesentliche Veränderung?» nur als Prüfpunkt in
der Vorlage des Betriebs), feste Vorlage «Verkauf ab Lager».
**Regeln/Tore:** R26, R27, R41–R43, R47, R48, R62, T5, T6, T7, T10.
**Wächter:** «Nichts geht hinaus, ohne dass jeder Prüfpunkt gut ist» (Invariante). Gegenprobe T6 aus → rot. «Schluss
zum Kunden ohne Beleg bleibt unser».
**Risiken:** Die Fachstelle (Offener Punkt 2: EN 1090, MaschVO) muss vor dem Prod-Release antworten.
**Schätzung:** 7–10 AT. **Abhängigkeiten:** E11, E12, E4.

### E14 · Termine, Woche, Fristen, «gehört zu», Kosten

**Ziel:** Planen, erinnern und nachrechnen, ohne dass etwas still angelegt wird.

**Abnahme auf Dev:**
1. Termin «am» an einem Montageschritt mit zwei Monteuren. Die Woche zeigt die Belegung, eine Doppelbelegung warnt
   und sperrt nicht.
2. Einen Kalibrierschein mit «gültig bis» ablegen → bei Fälligkeit die Aufgabe «Starten».
3. Den Zählerstand eines Kompressors beim Service eintragen → Vorschlag «gültig bis» nach «12 Monate oder 500 h».
4. Ein Teilauftrag «gehört zu» rechnet Stunden und Kosten hoch; fehlt ein Preis, steht «ohne Preis».
5. Mindestbestand unterschritten → Aufgabe «Nachschub».

**Umfang:** Termin an Start, Schritt und Schluss, Woche, Fristen, Prüfintervall-Vorbelegung, «nicht mehr erinnern»,
«gehört zu» ohne Zyklus, zwei Sätze der Gesellschaft (Herstellkosten-, Verrechnungssatz), Kosten und Marge (mit
Recht).
**Regeln/Tore:** R46, R52–R56; Zielbild 6.7, 6.9.
**Wächter:** Kein Tor liest die Belegung (R53). Gegenprobe: Belegung im Tor → rot. Kein Zyklus in «gehört zu».
**Schätzung:** 7–10 AT. **Abhängigkeiten:** E10 (E13 für Fristen an Prüfprotokollen).

### E15 · Wiederholung: Lieferabo und Miete

**Gebaut 22.12.2026** nach `e15-wiederholung-miete.md`; geändert: der Auftrag selbst ist der Mietvertrag, die Vorwarnung
folgt der gelernten Liefer- und Bauzeit statt fest 14 Tagen.

**Ziel:** Ein Auftrag mit vereinbartem Geld legt seinen Nachfolger im Takt an, für Lieferabo und Miete.

**Abnahme auf Dev:**
1. Lieferabo Öl quartalsweise: Die Zusage gilt einmal, je Periode nur die Rechnung.
2. Ware fehlt → der Nachfolger wartet, 14 Tage vorher kommt die Vorwarnung.
3. Mietbeginn Funkfernsteuerung: Das Gerät liegt im Mietvertrag, der Mietvertrag beim Kunden. Die Monatsrechnung trägt
   Zeitraum, Frist > 0 und den Steuercode «Vermietung».
4. 2. Mahnung → Aufgabe «Lieferstopp?». Bei Miete ab der 3. Mahnung «Gerät zurückholen?».
5. «Kündigen zum 30.6.»: Die Kette läuft bis dahin.

**Umfang:** Takt (aus `domain/loop`, `_next_date`), `tick.loop` wieder an, nur die älteste verpasste Lieferung plus
Aufgabe (Miete holt nach), Kündigen zum Datum, Mietvertrag als Halter (r13-abo M1–M7).
**Regeln/Tore:** R73–R76, T7 (Miete).
**Wächter:** Höchstens ein Nachfolger (Unique). Miete ins Ausland wird abgewiesen.
**Schätzung:** 7–10 AT. **Abhängigkeiten:** E13, E14.

---

## 5 · Buchhaltung (B1–B6, am Ende, noch nicht detailliert)

Im Zielbild 6.8 heissen diese Etappen «E1–E6». Hier heissen sie **B1–B6**, damit sie nicht mit den Kern-Etappen
verwechselt werden. Sie lesen nur die Geldereignisse aus E2–E7 und ändern keine.

| B | Inhalt | grob AT |
|---|---|---|
| B1 | Journal-Export je Gesellschaft und Periode, Belegpaket (PDF), Format mit dem Treuhänder | 5–8 |
| B2 | Kontenplan, Kontierungstabelle (ausserhalb des Kerns), Buchungen festgeschrieben, Saldenliste | 10–15 |
| B3 | MWST-Abrechnung (effektiv, vereinbart/vereinnahmt) | 8–12 |
| B4 | camt-Import, Kreditoren-Zahlungslauf (QR der Lieferantenrechnung lesen, zu zweit) | 10–15 |
| B5 | Abschluss: Lagerwert am Stichtag, angefangene Arbeiten, OP-Listen, Abgrenzungen | 10–20 |
| B6 | Archiv-Export, Verfahrensdokumentation | 5–8 |

Zur Einführung gehört **ein Jahr Parallelbetrieb mit dem Treuhänder**. **Hinweis TH:** Die erste MWST-Abrechnung (Q1
2027) ist am 31.5.2027 fällig. Bis dahin arbeitet der Treuhänder aus den Papieren; B1 nach vorn zu ziehen (nach E6)
wäre der billigste Gewinn (§10, später fällig).

---

## 6 · Abdeckung: Regel bzw. Tor → Etappe

| Etappe | Regeln | Tore |
|---|---|---|
| E0 | R71 (Betrieb), R83 (Gerüst) | – |
| E2 | R1, R3, R4, R5, R19, R21, R23, R24, R28, R44, R52 (Schluss), R58 (Auftrag), R59, R60, R63, R64, R66, R68, R70, R71, R77, R78–R84 | T1, T7 (Preis 0), T13 |
| E3 | R65, R67 | – |
| E4 | R15 (Wahl), R45, R61 | T2 |
| E5 | R60 (Gutschrift), R64 (Kurs) | – |
| E6 | R58 (Gesellschaft), R72 (Quelle) | – |
| E7 | R69 (Zahlungsdatei) | T11 |
| E8 | R9, R19–R23 | T1, T9 (Artikel) |
| E9 | R2, R6–R8, R12, R13, R14, R15 (Herkunft), R17, R18, R25, R27, R69 (Verlust) | T12 |
| E10 | R10, R29, R36 (ohne Prüfpunkte), R49–R51, R57 | – |
| E11 | R22, R24 (Vorschlag), R30–R38 | T3, T4, T8, T9 |
| E12 | R11, R16, R39, R40, R72 | – |
| E13 | R26, R27, R41–R43, R47, R48, R62 | T5, T6, T7, T10 |
| E14 | R46, R52–R56 | – |
| E15 | R73–R76 | T7 (Miete) |

Jede Regel und jedes Tor ist genau einer Etappe als «gebaut» zugeordnet (bei geteilten die letzte). Den Stand führt
`SYSTEM_LOGIC.md` nach jeder Etappe nach.

---

## 7 · Release-Plan

### 7.1 Regeln

| # | Regel |
|---|---|
| RP1 | Nach Prod nur über den Release-PR `develop` → `main`, gemergt mit Freigabe des Inhabers, dann Freigabe im Environment `production` (CLAUDE.md Regel 7). |
| RP2 | **Kein festes Release-Fenster, kein fester Rhythmus** (Entscheid des Inhabers 18.12.2026). Einzige Regel: **rund um einen Lohnlauf kein grosser Umbau auf Prod** – von der Vorschau bis Freigabe und Zahlungsdatei gehen nur Lohn-Korrekturen und kleine Änderungen hinaus. Im Januar 2027 gehören Lohnausweis (31.1.), AHV (30.1.) und Suva (31.1.) dazu. |
| RP3 | **Eine Etappe mit Migration kommt erst nach `develop`, wenn sie fertig gebaut ist und abgenommen werden kann.** Bis dahin lebt sie auf ihrem Feature-Branch; das Gate läuft dort bei jedem Push. |
| RP4 | **Rückzug auf Dev ist billig:** Wird eine Etappe vor einem Lohnlauf nicht abgenommen und braucht der Lohn ein Release, wird ihr Merge auf `develop` zurückgenommen (`git revert -m 1`). Dev-Daten dürfen verloren gehen (`scripts/reset-dev-db.sql`), die neuere DB startet mit Warnung. |
| RP5 | Abgenommene Etappen gehen nach Prod, **wann der Inhaber es will** (einzeln oder gebündelt), jedes Mal mit dem Commit-Hash als Rollback-Punkt im Rundenbericht. |
| RP6 | Lohn-Etappen des Neubaus (E7, die Spalte in E10) nie rund um einen Lohnlauf. |

### 7.2 Kalender (Ziel, nicht Zusage)

| Wann | Dev | Prod |
|---|---|---|
| KW 52 (21.–23.12.) | E0 Betrieb und Entkoppeln; parallel Fachteil `domain/money` für E2 | – |
| KW 1 (4.–8.1.) | E0 abnehmen; E1 bauen | R1 = E0 (Do 7.1.) |
| KW 2 (11.–15.1.) | E1 abnehmen; E2 fertig bauen | R2 = E1 (Di 12.1.) |
| KW 3 (18.–19.1.) | E2 abnehmen (Mo 18.1.) | **R3 = E2 (bis Di 19.1.)**; sonst nach dem Lohnlauf Januar |
| um den Lohnlauf Januar (ca. 20.1.–5.2.) | Kern-Arbeit nur auf Feature-Branches (E3, E8) | nur Lohn |
| Feb. | E3, E8 | R4 = E3 + E8 |
| März | E4, E9, E7 | R5 = E4 + E9 + E7 |
| April | E5, E6, E10 | R6, R7 |
| Mai | E11, E12 | R8 |
| Juni | E13, E14 | R9 |
| Juli/Aug. | E15 | R10 |
| ab Q3 | B1–B6 | je Etappe |

### 7.3 Rückfallweg je Drop-Etappe

| Etappe | Was fällt weg | Vorher | Rückfall nach dem Release |
|---|---|---|---|
| E1 (D1) | Code des alten Kerns; **keine Tabelle** | Backup aus E0 | Cloud Run auf die Revision von R1 (Traffic umschalten) bzw. Revert-PR. Die DB ist unberührt, die alte Revision startet dank `to_regclass` und den unveränderten Tabellen. |
| E2 (D2) | 13 Kern-Tabellen, Sicht, Trigger-Funktion | On-demand-Backup und `pg_dump` **am Tag des Release**; Zählstand V0 erneut; 216 bricht ab, wenn eine Kern-Tabelle Zeilen hat (dann startet R3 nicht, R2 läuft weiter) | Rückfall **auf R2 (E1)**: Diese Revision mappt keine Kern-Tabelle und startet. Neue Tabellen und Rechnungen bleiben stehen, sind aber bis zum Vorwärts-Fix nicht sichtbar. **Nie** eine Wiederherstellung der Datenbank, ausser im Katastrophenfall: Sie verlöre Mails, Stempel und Log seit dem Backup. Nach der ersten echten Rechnung gilt nur noch der Vorwärts-Fix. |
| spätere Etappen | nur Spalten oder Indizes, **immer nach der Zwei-Deploy-Regel** (erst Mapping weg, im nächsten Release die Spalte; Liste in `PENDING_DROP` und `docs/backlog.md`) | – | vorige Revision |

---

## 8 · Arbeitsweise je Etappe (Definition of Done)

| # | Erledigt, wenn … |
|---|---|
| D1 | Feature-Branch `claude/neubau-eX` ab aktuellem `develop` (Pflichtregeln 1–3). |
| D2 | **Gate grün** (`quality.yml`: Frontend type-check · lint · test · build; Backend ruff · pytest mit DB · generierte Dateien aktuell; Website). |
| D3 | **Je neue Regel ein Wächter mit Gegenprobe**: Die Bug-Form ist im PR beschrieben, Tor aus bzw. Regel umgangen → rot. Die Invarianten der Etappe laufen über den ganzen Bestand (`tests/invariants.py` neu). |
| D4 | Hausregeln: Funktionen ≤ 80 Zeilen; jedes Feld beschrieben (`test_felder_erklaert`), damit KI und MCP die neuen Routen von selbst kennen; Fehler `{detail, code, field}`; jede Sperre über `core/locks`; neue Tabellen mit `OBJECT`/`TABLE_WORDS`/`APPEND_ONLY` im selben Deploy. |
| D5 | Oberfläche nach Design System (Skill `inexxio-design-system`, `docs/design-system/README.md`); jedes Wort aus `domain/words`; ein roter Hauptknopf; Schloss mit Satz; geprüft am Handy (390 px) und am Tablet. |
| D6 | **CLAUDE.md nachgezogen** (Ist-Stand: was jetzt gebaut ist), `SYSTEM_LOGIC.md` (Status der R-Nummern), `docs/attic.md` (was entfiel, mit Entscheid). |
| D7 | **Rundenbericht** `docs/history/<JJJJ-MM-TT>-neubau-eX.md`: was, warum, gemessen, verworfen, Rollback-Punkt als Commit-Hash. |
| D8 | Merge nach `develop` mit Freigabe des Inhabers, Deploy Dev grün, `check-schema.sh` grün. |
| D9 | **Abnahme durch den Inhaber auf Dev** mit den Prüfschritten der Etappe und echten Fällen; dazu immer «Lohn-Vorschau und ein Dokument unverändert». |
| D10 | **Stecknadel-Rückmeldungen eingearbeitet**: Jede ist umgesetzt oder mit Entscheid des Inhabers in `docs/backlog.md`. Erst dann ist die Etappe releasefähig. |

---

## 9 · Gesamtschätzung, kritischer Pfad, Parallelisierung

**Summe Kern E0–E15:** 100–145 AT. Davon Fundament E0–E2 17–23 AT, Geld-Spur E3–E7 26–38 AT, Werkstatt-Spur E8–E13
45–65 AT und Planung E14–E15 14–20 AT. **Buchhaltung B1–B6:** 50–80 AT.

Die Bestandsaufnahme rechnete mit 10–13 Wochen. Diese Zahl galt für Fassung 8 ohne Prüfpunkte mit zweiter Person,
Fassungen, mehrere Rechnungen je Beleg, Ausgaben und Wiederholung. Fassung 9 enthält das alles. Wiederverwendet werden
geschätzt 50–60 % des Belegs und die Ideen aus Ort, Verbrauch und Erfassung; das ist eingerechnet.

**Kritischer Pfad:** E0 → E1 → E2 → E8 → E9 → E10 → E11 (∥ E12) → E13 → E15. Das sind rund **70–95 AT** reine Arbeit.
Mit Abnahmen und Lohnfenstern ergibt sich: **Werkstatt mit Prüfen und Papieren ab etwa Juni 2027, Kern vollständig
Juli/August 2027.**

**Parallel möglich** (zweite Claude-Sitzung auf eigenem Branch; die Schranke ist die Abnahme, etwa 1–2 Etappen je
Woche):

| parallel | warum es geht |
|---|---|
| Fachteil `domain/money` (Steuercodes, Rundung, Journal-Logik) ∥ E0/E1 | reine Funktionen, ohne DB und Oberfläche, gegen das MWST-Soll |
| Geld-Spur E3–E7 ∥ Werkstatt-Spur E8–E13 | eigene Tabellen und Dienste; sie berühren sich erst in E13 (Rechnung über Stücke) und E11 («verrechnen?») |
| E11 ∥ E12 | beide hängen nur an E10 |
| E14 ∥ E11–E13 (Termine, Woche) | Fristen am Prüfprotokoll erst nach E13 |
| B1 ∥ Werkstatt-Spur | liest nur Geldereignisse |

**Nicht parallel:** E1 und E2 (Rückfallweg), alles mit Lohn-Berührung rund um einen Lohnlauf, zwei Etappen mit
Migration im selben Release ohne gemeinsame Abnahme.

---

## 10 · Entscheide

### 10.1 Vor E1 – entschieden vom Inhaber am 18.12.2026

| # | Frage | Entscheid des Inhabers (18.12.2026) |
|---|---|---|
| 1 | **W3 – Auflösung CA:** Die Rechnung trägt als Nummer ihre Journalnummer. Gilt das? Und in welcher Form? | **Entschieden – anders als empfohlen (E-1):** Die **Rechnungsnummer ist die 9-stellige Objektnummer des ausgestellten Rechnungspapiers** (Dokument Art «Rechnung»), vergeben bei «Freigeben» in derselben Transaktion wie die Journalnummer. Kein zweiter Nummernkreis auf Papieren; jedes Papier (Anzahlung, Teil, Schluss, Gutschrift, Mahnung, Offerte, AB) hat seine eigene Objektnummer und nennt «Auftrag <Nr>»; die Mahnung nennt gross die Rechnungsnummer, die Gutschrift die Originalrechnung mit Datum. Die Journalnummer bleibt lückenlos je Gesellschaft im Hintergrund, 1:1 Rechnung ↔ Geldereignis – auch eine Rechnung über 0 im Inland bekommt ein Papier mit Nummer. Ein Rechnungspapier wird nie abgelöst. QR-Referenz aus der Rechnungsnummer; die Nummer einer Lieferantenrechnung bleibt Feld am Geldereignis. Der Startwert der Empfehlung entfällt. Offen: der Treuhänder bestätigt den Prüfweg (§10.2). *(Empfehlung war: Journalnummer als Rechnungsnummer.)* Gebraucht in E2, E5. |
| 2 | **W19 – Auflösung CA:** Ein gesperrtes Stück wird nie als Lieferung verrechnet. Die Arbeit daran geht als Leistungszeile. | **Bestätigt (E-2).** Die Arbeit ist eine gewöhnliche Leistungszeile; eine Pauschale dafür legt der Betrieb in seiner Vorlage an (kein Kernwort). «Wie besehen» verkaufen nur nach Aufheben der Sperre mit Grund. Gebraucht in E13. |
| 3 | **W34 – Wort für das Merkmal am Artikel** (Dinge, die wir selbst nutzen oder vermieten). | **Entschieden – anders als empfohlen (E-3):** Das Merkmal heisst **«Betriebsmittel»** («wir nutzen oder vermieten es selbst – nie verkauft, nie verbraucht»); ob es aktiviert ist (Anlagevermögen), ist ein eigenes Merkmal der Buchhaltung. Zusammen mit E-4: Kernwörter allgemein (Rückverfolgung, sicherheitsrelevant), Fähigkeiten und Pauschalen sind Daten des Betriebs. Gebraucht ab E8. |
| 4 | **Übergang der Rechnungen:** Das Journal beginnt mit E2 auf Prod (Ziel 19.1.). Der alte Beleg wird auf Prod nie für echte Rechnungen benutzt. Was vorher hinaus muss, schreibt der Treuhänder mit festem Stichtag. | **Entschieden: Ja (E-5).** Das alte System wird auf Prod nicht für Rechnungen genutzt, bis der Neubau steht (Begründung §2). Dazu den Treuhänder jetzt über den Stichtag informieren. |
| 5 | **Release-Rhythmus und Lohnzeit:** Migrationen nur vom 6. bis zum 19. nach Prod, im Januar Schutz vom 20.1. bis zum 5.2., gebündelt etwa alle zwei Wochen, die Abnahme durch den Inhaber jeweils innert 1–2 Arbeitstagen. | **Entschieden – offener als empfohlen (E-6):** Release-Fenster offen, kein fester Rhythmus. Einzige Regel: rund um einen Lohnlauf kein grosser Umbau auf Prod (§7, RP2). Eine zügige Abnahme bleibt der grösste Zeithebel. |

### 10.2 Später fällig (mit Termin, nicht vor E1)

| Frage | spätestens vor |
|---|---|
| Treuhänder bestätigt den Prüfweg der Nummern (E-1): Vollständigkeit über Journal ↔ Registry, Sprünge in der Rechnungsnummer, Journalnummer klein auf dem Papier?, festgehalten in der Verfahrensdokumentation (Zielbild Teil 10 Nr. 6) | Prod-Release E2 |
| Treuhänder wählen; Form der Schlussrechnung (U7), Kostenarten, Steuercodes abnehmen | Prod-Release E4 bzw. E6 |
| Offener Punkt 1: Messen an einem Stück mit Inhalt (200 Laschen) | Bau von E11 |
| Offener Punkt 2: Fachstelle EN 1090 / MaschVO / Kranprüfung | Prod-Release E13 |
| Offener Punkt 4: Laufkundschaft über eine Sammelperson | Bau von E13 («Verkauf ab Lager») |
| B1 (Journal-Export) vor die MWST-Abrechnung Q1 (31.5.2027) ziehen | April 2027 |

### 10.3 Lesart, ohne Entscheid (das Zielbild ändert sich nur über einen Entscheid des Inhabers)

- **R66** nennt «Tor T14». Gemeint ist **T13 `periode`** (die Tabelle 5.3 hat 13 Tore).
- **R69** nennt «Tore T9, T12, T13». Gemeint sind **T9** (Prüfung ändert sich), **T11** (Zahlungsdatei) und **T12**
  (Verlust). So steht es in 5.3.
- Die Buchhaltungs-Etappen des Zielbilds «E1–E6» heissen hier **B1–B6**.
