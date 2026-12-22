# Backlog

Nur, was bewusst wartet. Jede Zeile nennt den Auslöser: ohne Auslöser kein Eintrag. Erledigtes steht in
`docs/history/`, Entscheide in `docs/aenderungsakte.md`. Ein Befund (der Code widerspricht `SYSTEM_LOGIC.md`)
gehört hierher, bis er behoben ist.

## Drops (Zwei-Deploy-Regel, `PENDING_DROP`)
- `articles.activated`, `acquisition_value`, `acquisition_date`: sobald Produktion Migration 240 hat.
- `user_profiles.notification_email`, `notification_inapp`: sobald Produktion Migration 244 hat.

## Wartet auf einen Auslöser
| Was | Auslöser |
|---|---|
| Die erste Datei im Portal der ESTV hochladen und jede Ziffer mit dem ERP vergleichen, bevor man einreicht (Schema und Nummern sind gegen eCH-0217 geprüft, das Portal selbst nicht) | vor der ersten Einreichung (Q1 2027, bis 31.5.2027) |
| Meldeverfahren (Ziffer 225) | der erste Kauf oder Verkauf damit |
| Der Satz zum Knopf «Vertrag widerrufen» in AGB Ziff. 12.3 (bis dahin läuft die Frist 12 Monate länger, `domain/withdrawal`) | Freigabe des Inhabers |
| Auftrag am Handy: eigene Ansicht für den Schritt | nach dem Zuschauen in der Halle |
| Rechnung geht aus dem Postfach der richtigen Gesellschaft | bevor das zweite Postfach verbunden wird |
| Verlorene Rückbuchung (Stripe) buchen | die erste |
| Bankdatei: Gutschrift eines Lieferanten zuordnen | die erste |
| Offene Posten und Sammelzahlung je Kunde | ein Kunde zahlt mehrere Rechnungen in einem Betrag |
| Eigenes EUR-Konto | die Umrechnung der Bank kostet mehr als das Konto |
| E-Mail einer Person mit Anmeldekonto durch den Admin | jemand verliert sein Postfach |
| Stück «auf -n bringen» (R25) | erstes nachgerüstetes Gerät |
| Überzeit älter als 12 Monate (zuerst entscheiden, welche Freizeit welche Woche ausgleicht) | erste solche Überzeit |
| Rechtstexte FR, EN, IT | erster Vertrag ohne Deutsch |
| Newsletter über einen Dienst, Rückläufer | über 200 Empfänger |
| Schichtpläne | erste wechselnde Schicht |
| Assistent: Lektionen | rund 100 Fälle |
| Massenänderungen | erster echter Bedarf |
| Bedeutungs-Zahlen löschen | erstes Löschgesuch |
| Geschenke über CHF 500 je Person und Jahr (`mwst-ort-und-codes.md` §7) | es gibt welche |
| Klick-Tests der Oberfläche | derselbe Fehler zum zweiten Mal |
| TOTP für Admins | ein Admin ohne Passkey |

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
- **Fachstelle:** Konformitätserklärung (EN 1090, Maschinenverordnung), vor dem Release von E13.

## Ausserhalb des Codes
- Stripe, Dev und Prod: am Endpunkt die Ereignisse `charge.dispute.created` und `charge.dispute.closed`
  einschalten; Zahlungsarten: TWINT an, unpassende aus.
- Prod: Sicherung der Datenbank prüfen und einmal zurückspielen; Meldungen per Mail einrichten
  (`infra/setup-meldungen.sh`); Onshape-Schlüssel mit «Write».

## Eigene Akten
Shop: `docs/konzept/sortiment.md`. Buchhaltung: Bauplan B1 bis B6 (`docs/konzept/neubau/bauplan.md`).
