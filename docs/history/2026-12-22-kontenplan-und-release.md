# Kontenplan ohne Unterschrift, Expertengremium, Vorbereitung des Release (22.12.2026)

**Auftrag des Inhabers:** Die Unterschrift einer Person von aussen auf dem Kontenplan fällt weg. Stattdessen prüft ein
Expertengremium. Dazu: was für das nächste Release auf die Produktion zu tun ist.

**Gremium (vier getrennte KI-Prüfungen):** Treuhänder · Revisor · Recht und Einsatz · Betrieb und Datenbank. Es ersetzt keinen
Treuhänder und haftet nicht. Den ersten Jahresabschluss prüft weiterhin ein Treuhänder.

## 1 Darf die Unterschrift weg?
Ja, ohne Ersatz. Kein Gesetz verlangt eine Bestätigung des Kontenplans von aussen (OR 957a, GeBüV). Sie band nur eine Person, die es
noch nicht gibt, und hätte ab März 2027 jedes Festschreiben aufgehalten.

## 2 Was das Gremium fand

| Befund | Entscheid |
|---|---|
| Eine späte Zeile auf dem EUR-Konto änderte die Kursdifferenz eines festgeschriebenen Monats: Halt für immer | behoben – der Monat behält seinen Betrag, der Rest fällt in den nächsten |
| Ein Fehler der Übersetzung auf einem Kontrollkonto liess sich nach dem Festschreiben nicht mehr berichtigen | behoben – ist der Plan geändert, bucht das ERP den Unterschied im nächsten Monat (`<Quelle>:c<Monat>`) |
| Der Vergleich mit dem Festgeschriebenen schaltete sich nach jeder Änderung am Plan still ab, auch nach einem neuen Hinweistext | behoben – gleicher Plan: Halt; geänderter Plan: Berichtigung und ein Satz; Hinweistexte zählen nicht mehr; ein Test hält die Prüfsumme fest |
| Der alte Plan ist nach einer Änderung nicht mehr zu finden (GeBüV Art. 4) | behoben – Ereignis `books.plan` im Log mit Konten und Tabellen |
| Rest einer Rechnung in EUR landete als Skonto statt als Kursdifferenz | behoben (Konto 822) |
| Kein Wort für Versicherungszahlung, Förderbeitrag, Rückvergütung | neues Wort «Übriger Ertrag» (403), mit Satz |
| Zuschuss: 1 % Emissionsabgabe; Zins: 35 % Verrechnungssteuer | Hinweis am Wort |
| Restkaufpreis fehlt im Anhang der Jahresrechnung | behoben – steht mit dem Namen aus dem Kauf |
| Überstunden im Abschluss 1:1, ausbezahlt kosten sie 125 % | Hinweis am Punkt |
| Auftrag mit Verlust: noch anfallende Kosten | Hinweis am Punkt «Angefangene Aufträge» → «Garantie und Verluste» |
| Beispielfirma: Abgrenzung der Versicherung am falschen Konto | behoben |
| Zins oder Busse in einer Zahlung an die ESTV bleibt auf 222 | `docs/backlog.md` |
| Kaution von Kunden, Gewinnausschüttung, höherer Abschreibungssatz | `docs/backlog.md`, der erste Fall |

**Richtig befunden:** Verkauf mit Anzahlung, Gutschrift, Verlust; Einkauf mit Einfuhr, Bezugsteuer, EUR; Lohn; Goodwill fünf Jahre;
direkte Abschreibung; Teilrechnung wie Anzahlung; Reserve 5 %. Offen bleibt der Steuersatz SG für 2027 (vor dem Abschluss nachsehen).

## 3 Konformitätserklärung gesperrt
Der heutige Text genügt nicht (es fehlen Funktion oder Typ, Ort, Funktion der unterschreibenden Person, Person für die technischen
Unterlagen, Verfahren, Ausgabe der Normen); ab 20.1.2027 gilt dazu die neue Maschinenverordnung. Eine Vorlage kann sie darum nicht
verlangen (`domain/template.CONFORMITY_OFF`, EINE Stelle für Vorlage, Schluss und Oberfläche). **Die Pflicht bleibt:** wer eine Maschine
in Verkehr bringt, erstellt sie ausserhalb und legt sie am Stück ab. Stahlbau nach EN 1090 braucht eine Leistungserklärung, keine KE.

## 4 Nebenbei gefunden
Der Widerruf hätte unsere eigenen AGB nie als Belehrung erkannt: aus der Vorlage übernommen sind sie Markdown ohne gelesenen Text. Die Frist
wäre immer zwölf Monate länger gewesen. Behoben (`withdrawal._informed`).

## 5 Das Release
Geprobt: Migration 231 bis 255 (dazu 256) auf einer Kopie, 5 Sekunden mit Start; der alte Code läuft auf dem neuen Schema weiter. Kein
Hindernis im Code, EIN Release. `alembic downgrade` geht nicht, darum nie auf `main` zurücksetzen; zurück geht es über die alte Revision.
Migration 244 löscht alte Zeilen und Spalten der Website-Statistik endgültig.

**Vorher (Inhaber, Cloud Shell)**
1. Sicherung ansehen: `gcloud sql instances describe inexxio-prod-db --project inexxio-prod --format='yaml(databaseVersion,settings.tier,settings.backupConfiguration)'`. Ist sie aus: `infra/README.md` «Betrieb absichern».
2. Eine Sicherung einmal in eine Wegwerf-Instanz zurückspielen, zählen, löschen.
3. Meldungen: `bash infra/setup-meldungen.sh inexxio-prod <MAIL>`. Fassungen der Dateien: `gcloud storage buckets update gs://inexxio-prod-files --versioning`.
4. Stripe live: am bestehenden Endpunkt `charge.dispute.created` und `charge.dispute.closed`. Onshape-Schlüssel mit «Write».
5. `develop` einfrieren, Staging grün, Pull Request `develop` → `main`.

**Am Tag, in einer ruhigen Stunde**
6. Alte Revision notieren: `gcloud run revisions list --service inexxio-backend-prod --region europe-west6 --project inexxio-prod`.
7. `gcloud sql backups create --instance inexxio-prod-db --project inexxio-prod --description vor-release` und `PROJECT=inexxio-prod ./scripts/dump-db.sh vor-release`.
8. Pull Request mergen, Environment `production` freigeben, rund 10 Minuten. Wird das Backend rot, läuft die alte Fassung weiter.
9. `/health` sagt `current`, der Takt ist grün, einmal hart neu laden, alten Auftrag mit Geld, offene Posten, Lohn-Vorschau, MWST und Bank nur ansehen. 24 Stunden auf Fehlermails achten.

**Zurück:** `gcloud run services update-traffic inexxio-backend-prod --to-revisions <ALT>=100 --region europe-west6 --project inexxio-prod`, dazu in der
Firebase Console → Hosting → Rollback. Vor dem nächsten Deploy `--to-latest`. Rückfall-Stand: `b0459591`.
