# R1b – ein Trennzeichen (21.12.2026)

**Entscheid des Inhabers**: Der Mittelpunkt «·» ist nirgends mehr sichtbar – nicht im ERP, nicht in
Mails, nicht auf Papieren, nicht auf der Website, nicht in Abweisungssätzen.

## Die Regel (Experten-Bericht)

1. **Nebeneinander getrennt** (Nummer | Datum, Wer | Wann, Art | Name, Absender): « | ».
   EINE Konstante im Backend `domain/words.SEP` mit `words.joined(parts)` (Leeres fällt weg),
   generiert über `scripts/dump_words` nach `frontend/src/lib/words.ts` (`SEP`, `joined`). Auf Papier
   und in HTML-Mails bleibt der Strich `a4.SEP` / `a4.joined`.
2. **Aufzählung von Möglichkeiten** im Satz: Komma, zuletzt «oder» – `words.either` («Stk, h oder kg»,
   «(ahv, suva oder pk)»). Das ist Sprache, kein Trenner.
3. Kommentare, Docstrings und Texte nur für die KI (`ai_tools.py`, `talk.py`, `memory.py`,
   `assets/ai/*`, `description=` an Feldern) bleiben unberührt – ausser eine Beschreibung erscheint
   als Hover in der Oberfläche (siehe unten).

## Was geändert ist

- **Backend**: Absender «Clemens Fritsche | INEXXIO» (`mail_layout.sender_name`, automatische Mails
  «INEXXIO»); `HEAD_ALT` und der Titel von `assets/logo-unterzeile.svg` «Kranbau | Fahrzeugbau |
  Service»; Titel eines Dokuments «Art | Name» (`domain/documents.title`, `record_labels`,
  `communication.filed`, `reading`); Währung «EUR | Euro»; Zeilen der Lohnabrechnung (Notizen in
  `domain/payroll`, `domain/payroll_time`), Pensum, Quellensteuer, Abredeversicherung, Lohnausweis
  (Felder «C AHV-Nr.» …, «15. Bemerkungen», Zeile I mit `a4.joined`); Regeln der Zeiterfassung
  («15, 30 oder 60 min ab 5½, 7 oder 9 h»); Abweisungen: Einheit, Verrechnung, Teile der Anmeldung,
  Jahresliste, Personalangaben («<Art>, <Feld>: …»). **Mehrere 422-Sätze** (`main.rejected_handler`)
  stehen jetzt als Sätze hintereinander (`_sentence` setzt den Punkt), nicht mehr mit «·».
  Die Beschreibungen von Zivilstand, Ausweis, Zulage und Kündigung (`domain/staff_facts`) sind
  `description=`, stehen aber als Hover am Feld (`lib/pay-schema.ts`) – darum mit Komma und «oder».
- **Frontend**: alle Stellen über `SEP` bzw. `joined` aus `lib/words` (keine neue Komponente);
  ein allein stehender Trenner (`<span aria-hidden>`) trägt `SEP.trim()`. Wo der Punkt Sprache war:
  «im Konto unter «Sicherheit»», «unter «Lohn» bei der Anstellung», «Regeln der Schweiz»,
  «Name, Start, Verrechnung und Schritte», «Rechnung und Lieferung», «Passkey, synchronisiert»,
  «Mit Karte bezahlen: CHF …». Übersetzungen nachgezogen; Französisch «marié(e)» statt «marié·e».
- **Website**: Eyebrows «Krantechnik | Kranservice» …, «Seit 1982 | Tuttwil», die Kachel «Kontakt»
  im Menü, «Name, Funktion | Datum» am Ratgeber, Rückblick im Formular, `llms.txt`; Listen mit
  Komma («Standort, Telefonnummer und Service für HS-Anlagen»). Jede Sprache (fr, en, it) nachgezogen
  – `npm run sprachen`: vollständig und aktuell.

## Gemessen (sichtbare Stellen mit «·», vorher → nachher)

| Bereich | vorher | nachher |
|---|---|---|
| Backend: feste Zeichenketten ohne Docstrings, `description=` und KI-Dateien (AST) | 49 in 19 Dateien | 0 |
| Backend: Feldbeschreibungen, die als Hover erscheinen (`staff_facts`) | 6 | 0 |
| Backend: sichtbare Vorlagen (SVG-Titel `logo-unterzeile.svg`) | 1 | 0 |
| Frontend: Zeichenketten und JSX-Text (Syntaxbaum, mit `pay-schema.ts`) | 156 in 51 Dateien | 0 |
| Frontend: Übersetzungen `src/i18n/*.json` (Zeilen) | 15 in 3 Dateien | 0 |
| Website: Quelltext (ohne Kommentare) | 16 Zeilen in 11 Dateien | 0 |
| Website: Wörterbücher `src/i18n/<sprache>/*.json` | 24 Zeilen | 0 |
| Website: gebautes HTML ausserhalb von Kommentaren und Stilen (81 Seiten) | nicht gemessen | 0 (`check-site`) |

## Wächter (je gegen seine Bug-Form gegengeprüft)

- **Backend** `tests/test_kein_punkt.py`: AST-Scan aller Zeichenketten in `backend/app/` ohne
  Docstrings, `description=` und KI-Dateien; dazu die sichtbaren Vorlagen in `assets/` (Rechtstexte,
  SVG, JSON, ohne `assets/ai/` und die Schriftbreiten); dazu `words.SEP` · `joined` · `either`.
  Gegenprobe: «·» zurück in `mail_layout.sender_name` → rot (`services/mail_layout.py:169`); «·» im
  Titel von `logo-unterzeile.svg` → rot. Dazu ein Beispieltext im Test selbst.
- **Frontend** `scripts/sep.test.mjs`: Syntaxbaum (`scripts/lib/source.mjs`) aller TS/TSX plus der
  sichtbaren generierten Dateien (`vocab.ts`, `status-catalog.ts`), dazu Schlüssel und Werte jeder
  Übersetzung. Gegenprobe: «Zu tun · genommen von» in `lib/todo.ts` → rot.
- **Website** `scripts/check-site.mjs` (`checkDot`): das gebaute HTML ohne Kommentare und Stile
  (Text, Attribute, JSON-LD, Skripte) und jeder Text, den `checkWords` liest (Mails, `llms.txt`).
  Gegenprobe: «Kontakt · » in die Überschrift von `dist/kontakt.html` → «check-site: 2 Fehler».

## Bewusst geblieben

- **Bilder**: Die Vektorgrafik der Wortmarke mit Unterzeile (`logo-unterzeile.svg`, `public/logo/…`,
  `docs/design-system/reference/assets/logo/*`) zeichnet die Unterzeile als Pfade – geändert ist nur
  der `<title>`; ob die gezeichnete Unterzeile Punkte trägt, ändert diese Runde nicht. Die
  Vorschaubilder `website/public/og/default.png` und `og/uebergabe.png` tragen das Stichwort
  «Tuttwil-Wängi TG · seit 1982» im Bild; die Quelle in `make-assets.mjs` sagt jetzt « | », die
  Bilder sind nicht neu erzeugt. Briefkopf und Werbebild der Mail (`frontend/public/mail/`) sind
  Bilder aus derselben Quelle und nicht neu erzeugt.
- **Kommentare im ausgelieferten HTML**: `layouts/Base.astro` trägt «(16 · 32 · 48)» in einem
  HTML-Kommentar – unsichtbar, `check-site` liest Kommentare nicht.
- **Eingefrorene Papiere**: was schon als Dokument abgelegt ist (Lohnabrechnungen, Lohnausweise,
  Rechnungen mit «·»), bleibt so; nur neue Papiere tragen « | ». Ebenso Nachrichten im Verlauf
  (Wort für Wort, was hinausging) und Kontexte alter Aufnahmen («Stelle: …»).
- **Texte nur für die KI** und die Beschreibungen der Felder, die nur die KI liest (`openapi.json`,
  `types/api.ts`), Skript-Ausgaben in der Konsole (`check-content`, `export-shell`).
