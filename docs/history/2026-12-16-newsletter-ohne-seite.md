# 16.12.2026 – Newsletter ohne Anmeldeseite

**Anlass (Produktion):** Bots trugen auf der Seite «Newsletter» fremde und erfundene Adressen ein.
Jede Eingabe schickte eine Bitte um Bestätigung «Post von INEXXIO» hinaus (`newsletter.invite_address`
→ `mailbox.send_direct`); viele kamen als Rückläufer ins Postfach der Gesellschaft zurück – Hunderte.
Honigtopf und 5/h je Absender halfen nicht: die IPs wechseln.

**Entscheid des Inhabers (16.12.2026):** die Anmeldung von der Website fällt weg.

## Entfernt
- Website: `/newsletter` und `/newsletter/danke` (in jeder Sprache, `pfade.json`), der Link im Fuss,
  die Wörter nur dieser Seiten (`content/newsletter.ts`, `i18n/*/newsletter.json`, die Meldungen
  `newsletterTooMany` · `Unavailable` · `Back` · `Again` in `config/inquiry.mjs` und `i18n/*/inquiry.json`),
  `/api/v1/newsletter` als erlaubtes Formularziel in `check-site`.
- Backend: `POST /api/v1/newsletter` (`routers/newsletter.subscribe`, Begrenzung, Zählung),
  `newsletter.invite_address`, der Link mit blosser Adresse (`Link.email`, `sign(email=…)`), die Person
  beim Klick (`confirm` → `people.ensure`); `invite` ohne `channel` und `by_name` (nur noch das ERP).
- Statistik: die Art `newsletter` in `site_stats.convert` und die Kennzahl «Newsletter» (Schema, Ansicht,
  `site-stats.tsx`). Sie kam nur aus der entfernten Route; das Häkchen im Formular zählt als Anfrage.
  Ältere Zeilen bleiben in `site_hits`, die Auswertung liest sie nicht.

## Geblieben
Häkchen im Anfrage-Formular (durch die Spam-Prüfung), Konto, «Bitte schicken» und Abmelden im ERP,
Bestätigungs- und Abmeldelink mit Knopf, One-Click (RFC 8058), die Seiten `/newsletter/bestaetigt` und
`/newsletter/abgemeldet` (deren Knopf führt jetzt zur Startseite statt «Wieder anmelden»).
`mailbox.send_direct` und `newsletter.sending_channel` bleiben für den Anmeldelink (`login_link`).
Die Quelle «Website» bleibt lesbar für ältere Nachweise.

## Alte Links
- Eine Bitte der früheren Seite trug nur die Adresse im signierten Link (30 Tage gültig). Ein Klick
  darauf zeigt jetzt «Dieser Link ist abgelaufen oder unvollständig.» (400, kein Fehler, keine Person).
- `/newsletter`, `/newsletter/danke` und die Sprachfassungen leiten mit 301 auf die Startseite der
  Sprache (`firebase.json`).

## Wartende Bitten
Eine Bitte an eine blosse Adresse ging sofort hinaus – davon wartet nichts. Eine Bitte an eine
bekannte Person war eine Nachricht `outgoing`, die der Versand (`send_due`) hinausschickt; was davon
noch wartet, zieht Migration 214 zurück (`outgoing` aus, Soft-Delete – wie ein Newsletter, dessen
Einwilligung beim Senden fehlt). Erkannt an Betreff (jede Sprache) und Bestätigungslink im Text; die
Eingangsbestätigung einer Anfrage bleibt. Das Log hält die Änderung selbst fest. Die Rückläufer, die
schon im Postfach liegen, ändert das nicht.

## Geprüft
Tests: keine Anmeldung von der Website (404/405, keine Mail, keine Person), ein alter Adress-Link
antwortet sauber ohne Person, die französische Bitte aus dem Formular wird französisch bestätigt und
nachgewiesen.
