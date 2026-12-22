# Buchhaltung 1b – MWST freigeben und einreichen (22.12.2026)

Auslöser: «Mit 1b weitermachen». Soll: `docs/konzept/buchhaltung-start.md` §5, Etappe 1b (B-a bis B-e).

**Gebaut**
- `domain/vat_file` (Datei eCH-0217 2.0.0), `services/vat_release` (freigeben, eingereicht, Aufgabe), `services/vat_package` (ZIP),
  drei Routen, Migration 251 `vat_releases`, `components/erp/vat-release.tsx`.
- `backend/tests/ech0217`: das amtliche Schema und das amtliche Beispiel, unverändert, mit einem kleinen Prüfer ohne Bibliothek.
  Gegengeprüft: das Beispiel besteht, sechs kaputte Formen fallen auf; dieselbe Datei bestand lokal auch `xmllint`.

**Entschieden beim Bauen**
- **Der Plan war an einer Stelle falsch:** eine Korrekturabrechnung trägt keine Differenz, sie ersetzt die erste ganz (Ziff. 3.1). Nur die
  Jahresabstimmung trägt Differenzen.
- **Freigeben schliesst die Bücher.** So braucht es keine eigene Zuordnung «dieses Ereignis gehört zu jener Abrechnung»: in ein
  freigegebenes Quartal kann nichts mehr gebucht werden, Späteres steht sichtbar im nächsten.
- 410, 415 und 420 bleiben nach der Freigabe möglich – sie sind der einzige Weg zu einer Korrektur.
- Was noch fehlt (unverbuchte Rechnung, Ausfuhrnachweis), ist ein Hinweis, kein Halt.
- Kein automatisches Hochladen: vier Dateien im Jahr, ein Mensch prüft im Portal ohnehin.

**Nicht geprüft:** Das Portal der ESTV hat noch keine Datei von uns gesehen. Vor der ersten echten Einreichung dort hochladen und die Zahlen
vergleichen, bevor man einreicht (`docs/backlog.md`).

**Nächstes:** 2a – Bankauszug vollständig.
