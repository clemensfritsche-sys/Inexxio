# Backlog

Nur, was bewusst wartet. Jede Zeile nennt den Auslöser: ohne Auslöser kein Eintrag. Erledigtes steht in
`docs/history/`, Entscheide in `docs/aenderungsakte.md`. Ein Befund (der Code widerspricht `SYSTEM_LOGIC.md`)
gehört hierher, bis er behoben ist.

## Drops (Zwei-Deploy-Regel, `PENDING_DROP`)
- Spalte `pieces.owner_object_id` (`PENDING_DROP`): sobald Produktion Migration 296 hat; der Inhalt steht in `piece_owners`.
- Spalten `messages.gmail_id`, `messages.thread_id`, `messages.read_marked` (`PENDING_DROP`): sobald Produktion Migration 274 hat; ihr Inhalt steht in `message_copies`. **Pflicht in derselben Migration, vor dem Drop**: das INSERT aus Migration 274 mit `ON CONFLICT DO NOTHING` wiederholen (während jenes Deploys schrieb der alte Code noch in die alten Spalten).
- Tabelle `recording_chunks` (`PENDING_DROP_TABLES`): sobald Produktion Migration 262 hat; sie ist leer.

## Wartet auf einen Auslöser
- «Ware fehlt» ohne gelernte Lieferzeit meldet sofort, beim Jahrestakt fast ein Jahr vorher (`services/supply._miss`): sobald eine
  Jahreswiederholung mit Material läuft, wie beim Auftrag auf 30 Tage davor begrenzen.
| Was | Auslöser |
|---|---|
| Google-Recht `userinfo.profile` weglassen (`mailbox.SCOPES`, niemand liest es mehr) – ändert den Zustimmungsdialog | die Postfächer werden ohnehin neu verbunden |
| HEIC lesen (iPhone-Fotos als Datei): braucht eine Bibliothek mit eigenem Maschinencode, die nur in einem eigenen Prozess laufen dürfte (wie PDFium) | wenn jemand HEIC-Dateien wirklich ablegt; der Scanner und das Foto im «+» liefern JPEG |
| Ein PDF, dessen erstes Lesen scheiterte, holt der Takt nicht nach (`pages._DUE` überspringt `text IS NULL`), erst das Öffnen | wenn ein Dokument deshalb nicht gefunden wird |
| Die erste Datei im Portal der ESTV hochladen und jede Ziffer mit dem ERP vergleichen, bevor man einreicht (Schema und Nummern sind gegen eCH-0217 geprüft, das Portal selbst nicht) | vor der ersten Einreichung (Q1 2027, bis 31.5.2027) |
| **Zeiterfassung, drittes Paket**: Monatsblatt zum Drucken | wenn eine Kontrolle oder die Treuhand es verlangt |
| Zeiterfassung: Wiedereintritt (ausbezahlte Ferien und Überstunden zählen beim zweiten Austritt sonst nochmals), ganzer unbezahlter Monat nach Arbeitstagen, zwei Absenzen am selben Tag, 45 Stunden in Wochen mit Feiertag | der erste Fall; der Wiedereintritt, bevor jemand im selben Jahr wieder eingestellt wird |
| Quellensteuer in einem anderen Kanton als St. Gallen (heute hält der Lohn an, auch im Thurgau); Wechsel des Wohnkantons im Monat | bevor eine quellensteuerpflichtige Person angestellt wird |
| Lohn: der 13. im Dezember bei Eintritt unter dem Jahr und Quellensteuer – wird er für den Satz auf ein Jahr umgerechnet? (KS 45 nennt kein Beispiel) | Frage ans Steueramt, bevor so ein Fall eintritt |
| Lohn: Nachlauf mit Quellensteuer oder nach einem Todesfall rechnet das ERP nicht, er wird von Hand geregelt | der erste Fall |
| Lohn: die Jahreslisten für AHV und Suva warten nicht auf einen noch offenen Nachlauf (danach kommt die Aufgabe wieder) | der erste Austritt im Dezember |
| Auto-Save mit mehreren Feldern, der noch alles schickt statt nur das Geänderte (`open-saves.changesSince`): Anschrift, Position, «Verkauf» am Artikel, «Direkt bestellen» – zwei Personen am selben Formular überschreiben sich | wenn es vorkommt, oder wenn eines dieser Formulare ohnehin geändert wird |
| Meldeverfahren (Ziffer 225) | der erste Kauf oder Verkauf damit |
| Offerte: der amtliche EU-Hinweis zur Gewährleistung, wenn Ware an Private in DE oder AT geht | vor der ersten solchen Offerte |
| Offerte an Private in der EU oder im EWR: eigenes Kästchen «Arbeit soll vor Ablauf der Widerrufsfrist beginnen»; bei Ware, die nicht mit normaler Post geht, der höchste Betrag für die Rücksendung (AGB Ziff. 12.3) | die erste solche Offerte; bis dahin von Hand (E-Mail des Kunden, Text der Position) |
| Vermietung: eigene Angaben an der Offerte (Mietzeitraum, wer versichert, Selbstbehalt), der Preis je Zeitraum neben dem Knopf zum Annehmen, bei Privaten Kündigung auf je drei Monate (AGB Ziff. 14.1) | die erste Vermietung; bis dahin im Text der Position |
| Persönliches Postfach: Übernahme durch den Admin mit Grund und Eintrag im Log, Übergabe beim Austritt, eine Seite Reglement für Mitarbeitende, Satz in der Personalinformation | bevor eine zweite Person ihr Postfach verbindet |
| Schreibt eine Person aus Gmail mit der Gesellschaft im Cc und holt deren Postfach zuerst ab, merkt sich die Nachricht nur das persönliche Postfach: Anhänge und Gmail-Link hängen dann an ihm | bevor eine Person mit eigenem Postfach austritt |
| Unterlagen am Schritt auf echtem iPhone und Android durchspielen: MP4, MOV, HEVC, PDF mit zwei Seiten, 3D-Modell, Video von 25 MB im Mobilnetz | bevor die erste Vorlage mit Video in die Halle geht |
| «Rechnungs-E-Mail» an der Geschäftsadresse wird gespeichert und angezeigt, beim Senden aber nicht verwendet: verwenden oder entfernen | Entscheid des Inhabers |
| Telefonnummer ohne Landesvorwahl gilt beim Anlegen immer als Schweizer Nummer, auch bei Anschrift im Ausland | die erste falsch erfasste Nummer |
| Abschluss-Ansicht: rund 15 Abfragen je Stück mit Prüfprotokoll | Lose mit sehr vielen Stücken |
| Auftrag am Handy: eigene Ansicht für den Schritt | nach dem Zuschauen in der Halle |
| Rechnung geht aus dem Postfach der richtigen Gesellschaft | bevor das zweite Postfach verbunden wird |
| Verlorene Rückbuchung (Stripe) buchen | die erste |
| Bankzeile: eine Zahlung an einen Lieferanten, der die Gutschrift aus einem anderen Auftrag abzog (heute: die Rechnung bleibt um die Gutschrift offen, der andere Auftrag im Plus) | die erste |
| Bankdatei: Gutschrift eines Lieferanten zuordnen | die erste |
| **Dokumente, zweite Runde (U51)**: Liste statt Kacheln an jedem Datensatz · Löschen räumt auch das Wissen und das Log · «Öffnen» am Handy, Rückfrage beim Verwerfen des Entwurfs · Index für die Suche (11 s bei 20'000) · verwaiste Dateien | gleich nach dem Release |
| **KI messen (U52)**: nach vier Wochen zählen, wie viele Vorschläge unverändert, geändert oder weggelegt endeten; unter zehn echten Anliegen oder unter 60 % übernommen wird das Gespräch zurückgebaut. Später: Zeichen «aus der KI» an der Blase, Notizen der Stücke am laufenden Auftrag (`docs/history/2026-12-22-ki-variante-b.md`) | Ende Januar 2027 |
| Lieferantenrechnung: «zahlbar innert 30 Tagen» als Fälligkeit; Positionen als «Ware» statt «Kosten» vorbelegen | zehn echte Rechnungen liegen vor |
| Geldsicht je Kunde (alle offenen Posten über seine Aufträge; eine Zahlung für mehrere Rechnungen geht seit U50) | erstes Quartal 2027 |
| Sammelrechnung (eine Rechnung über mehrere Aufträge) | drei Kunden wollen es regelmässig, oder jeder zehnte Auftrag entsteht nur, um eine Rechnung zu schreiben |
| Eigenes EUR-Konto | die Umrechnung der Bank kostet mehr als das Konto |
| E-Mail einer Person mit Anmeldekonto durch den Admin | jemand verliert sein Postfach |
| Stück «auf -n bringen» (R25) | erstes nachgerüstetes Gerät |
| Überzeit älter als 12 Monate (zuerst entscheiden, welche Freizeit welche Woche ausgleicht) | erste solche Überzeit |
| Newsletter über einen Dienst, Rückläufer | über 200 Empfänger |
| Schichtpläne | erste wechselnde Schicht |
| Assistent: Lektionen | rund 100 Fälle |
| Massenänderungen | erster echter Bedarf |
| Weg für ein Löschgesuch: Personalien an der Person, in den Nachrichten und im Log schwärzen (`log.redact`), Bedeutungs-Zahlen löschen; Belege bleiben zehn Jahre | erstes Löschgesuch |
| Geschenke über CHF 500 je Person und Jahr (`mwst-ort-und-codes.md` §7) | es gibt welche |
| Klick-Tests der Oberfläche | derselbe Fehler zum zweiten Mal |
| TOTP für Admins | ein Admin ohne Passkey |
| Tests, die mit dem Kalender rot werden und dann jeden Deploy blockieren: ab Januar 2028 voraussichtlich der EUR-Kurs (`test_rate_task_never_disappears`, `test_no_foreign_paper_without…`) und die MWST (`test_submitted_once_and_never…`, `test_what_is_missing_names…`, `test_a_change_after_submitting…`). Nur mit verstellter Uhr des Programms gemessen, nicht der Datenbank, also unsicher; die Probe für Februar 2027 lief nicht ganz durch | vor Ende 2027, oder der erste solche rote Lauf |

| Buchhaltung: Verkauf einer Anlage (heute Erlös auf 401, Umbuchen auf 841), Zins in einer Darlehensrate teilen | der erste Fall |
| Buchhaltung: Strafgebühr einer Kartenanfechtung, Skonto beim Spediteur (mindert heute auch die Einfuhrsteuer), Bezugsprovision der Quellensteuer, Bezugsteuer auf Kartengebühren | der erste Fall |
| Buchhaltung: Vorjahr neben dem Stand am Bildschirm | zweites Geschäftsjahr |
| Buchhaltung: eine Anlage, am Auftrag gekauft und umgebucht, bleibt in der MWST in Ziffer 400 statt 405 (Betrag gleich) | der erste Fall |
| Buchhaltung: Zins oder Busse in einer Zahlung an die ESTV bleibt auf 222 stehen; Kaution von Kunden (eigenes Konto); Gewinnausschüttung (Konten und Verrechnungssteuer) | der erste Fall |
| Jahresabschluss: Steuersatz Kanton Thurgau (Sitz der Gesellschaft; heute kennt `domain/year.TAX_RATE` nur SG) | vor dem ersten Abschluss (Anfang 2028) |
| Jahresabschluss: Unfall und unbezahlter Urlaub im Dezember als Vorschlag; andere Kantone für die Steuer | der erste Fall |
| MWST: eine Zahlung vor der Rechnung, danach eingelesen, dem Quartal der Zahlung zurechnen (heute ein Hinweis) | der erste grosse Fall |
| Bücher: eine veränderte Prüfsumme sofort melden (heute mit dem nächsten Abschluss oder beim Öffnen von «Bilanz und Gewinn») | nächste Runde am Takt |
| `TRUNCATE` auf append-only-Tabellen ausser dem Log ist in der Datenbank nicht gesperrt (nur mit direktem Zugriff) | nächste Runde an der Datenbank |

## Fachfragen
- **Arbeitsrecht oder Datenschutz:** Information «Stunden je Auftrag» (`docs/personalinfo-stunden-je-auftrag.md`) samt
  Aufbewahrung, bevor sie verteilt wird.
- **Treuhänder und ESTV** (TH1 bis TH18): Antworten der Expertenrunde vom 22.12.2026. Die Kostenarten
  (TH14, `domain/cost_kinds`) sind bis zum Entscheid vorläufig.
- **Garantieverlängerung** (U41, `docs/history/2026-12-21-garantieverlaengerung-expertenrunde.md`): ESTV, ob sie
  auch später verkauft 8.1 % trägt. Jurist: Wortlaut der AGB-Ziffer, keine Bewilligung als Versicherer (CH, LI).
  Steuerberatung in DE und AT nur, wenn dort verkauft wird.
- **Jurist:** Hallenkran als bewegliches Werk (sonst gelten seit 1.1.2026 zwingend 5 Jahre und 60 Tage);
  Werkvertrag mit Privaten in DE und AT (zwingende Mindestfrist).
- **Konformität:** Einbauerklärung (Baugruppe zum Einbau), wenn der erste Fall kommt · harmonisierte Normen zum neuen Recht nachsehen (Amtsblatt der EU) · Erklärung in der Sprache des Ziellands (heute von Hand übersetzen).

## Ausserhalb des Codes
- **Datenschutzerklärung vom 28.12.2026** (Ziffer 4, U120): in der Produktion gleich nach dem Release an der Gesellschaft übernehmen
  («Aus Vorlage»); der Admin hat dafür eine Aufgabe.
- Stripe, Dev und Prod: am Endpunkt die Ereignisse `charge.dispute.created` und `charge.dispute.closed`
  einschalten, dazu `refund.updated` und `refund.failed`; Zahlungsarten: TWINT an, unpassende aus.
- Prod: Sicherung der Datenbank einmal zurückspielen (eingeschaltet: täglich, 14 Stück, 7 Tage auf die Minute; angesehen am 27.12.2026); Meldungen per Mail einrichten
  (`infra/setup-meldungen.sh`); Onshape-Schlüssel mit «Write».

## Produkte: Befunde
Gefunden am 23.12.2026, in einer Kopie nachgestellt (`docs/history/2026-12-23-produkte-expertenrunde/8-pruefer-code.md`). Auslöser: vor dem
Direktkauf auf der Website (`docs/konzept/produkte.md`, Stufe 2).
- **Unverbindliches Papier vor der Offerte** im ERP: vom Inhaber zurückgestellt (29.12.2026, U126). Der Weg steht in
  `docs/history/2026-12-29-stuecke-nach-der-zusage.md`.
- **Bereitgelegt, nie abgeholt:** keine Erinnerung an den Kunden; bauen, wenn es vorkommt.
- **Sperrgut** rechnet mit höchstens 200 cm; ob die Post 250 cm nimmt, ist unbestätigt (`domain/parcel`).
- **`/produkte` ohne Teil** ist im Gebauten `index`; das Skript nimmt sie erst danach heraus. Nirgends verlinkt.
- **Domain `inexxio.com`** läuft am 3.5.2029 ab, DNSSEC ist aus: Halterin prüfen, verlängern (Inhaber).
- **Verkaufte Stücke eines Lieferanten im Monat**, mit Preis, an der Firma: eine Leseliste ohne Migration und ohne Prozentsatz.
  Erst bauen, wenn die Liste von Hand lästig wird (Projektakte Produkte, Runde 8, L4).

- **Schild:** Die Überwachung der Adresse ist ein (27.12.2026). Vor dem ersten Metallschild ein Muster mit iPhone und Android scannen.
- **Google Shopping:** hat der Hersteller eines Zukaufteils eine GTIN vergeben, verlangt Google sie. Beim ersten solchen Teil ein Feld «GTIN» am Artikel.
- **Fremdes Stück später selbst gekauft:** die Belegzeile lässt sich nur beim Eingang setzen, das Stück bleibt «ohne Preis». Bauen, wenn es vorkommt.
- **Besitzer vor dem Beginn einer Anlage:** `piece_owner._allowed` sperrt «Gehört» auch für eine Zeit vor der Inbetriebnahme und rät zu einem Abgang, den
  `assets.retire` dann abweist. Umweg: Anlage mit Grund entfernen, Besitzer setzen, Anlage neu eintragen. Bauen, wenn es vorkommt.
- **Bewusst nicht gebaut:** Teile im 3D-Bild antippen (braucht einen vollständig gepflegten Kran), Ansicht nur für den Besitzer, «Gehört jetzt mir», der
  Rahmen nach IEC 61406 um den QR, eigene Anbindung an Marktplätze.

## Eigene Akten
Produkte (Shop, Ersatzteile, Schild): `docs/konzept/produkte.md`. Buchhaltung: `docs/konzept/buchhaltung-start.md`.

## Aus der Linie, Schritt 1 (31.12.2026)
- **Zugesagt, aber nie angelegt:** Hat eine Position keine zugeordneten Stücke, hält die Schlussrechnung nicht an (`finish.short_many`). Kommt mit der Soll-Menge am Auftrag.
- **«Gab es nie» am Eingang:** nur im Auftrag Angelegtes; ein vertippter Eingang nicht.
- **8.1 % beim Abholen durch Kunden aus dem Ausland** ohne Ausfuhrnachweis: Entscheid des Inhabers offen.
- **Zahlung von Hand gegengebucht** nach Neujahr steht am heutigen Tag: bis dahin zählt die Bank im Dezember doppelt, die Bankabstimmung zeigt es.
- **Verrechnet, aber nie ein Stück darin:** der Auftrag bleibt «Läuft», ohne Aufgabe.
- **Rückruf, Grenze:** Läuft die Frist einer Fassung «aufbrauchen bis» ab, ist das keine Sperre für den Kunden: kein Rückruf. Wer einen will, sperrt mit der nächsten Fassung die bisherige.
- **Hinweis an der Vorlage** («nach der letzten Prüfung kommt noch …») kommt vom Server, also erst nach der Freigabe, nicht beim Tippen.
- **Umbau am Kern hinter der Linie** (mehrere Raten, Einkauf auf der Linie): erst, wenn der Inhaber die Linie an echten Aufträgen beurteilt hat.
