# Überblick: was heute steht, was fehlt

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.
>
> Ein Satz je Bereich; die Einzelheiten stehen in der Datei des Moduls daneben.

## Status (Stand Dezember 2026)
Phase 1 · Deployment develop → https://inexxio-dev.web.app

**Was heute steht** (Einzelheiten in den Abschnitten oben)
- **Website** INEXXIO (ehemals HS Steiner) in Gestaltung v4 (Glas-Kopf, Bühne mit Video), in
  Produktion **live** unter https://inexxio.com (seit 23.11.2026, Suchmaschinen erlaubt); Staging
  bleibt `preview` (noindex). Was noch aussen zu tun ist: `website/START.md`.
- **Anmeldung** (Magic Link · Google · Passkeys) als Pop-up bzw. `/login?from=…` – danach nie
  auf «/», sondern `?from=` oder der Startplatz der Rolle; das Pop-up ist Glas. **Der Anmeldelink
  kommt im Kleid des Hauses** (`services/login_link`, `POST /api/v1/auth/link`: Link von Firebase,
  Mail aus dem Postfach der Gesellschaft in der einen Vorlage); ohne Postfach und für Personal schickt ihn Firebase. **Konto**: EINE Seite
  im Stil der Website (der Name als grosses Wort im Kopf, Sprungleiste, Person · Adressen · Firma ·
  Newsletter · Sicherheit; Auto-Save, Adressen, Firma und Passkeys als Karten). **Anmelde-E-Mail
  ändern**: Server prüft (`people.email_problem`), Firebase schickt den Link an die neue Adresse
  (`verifyBeforeUpdateEmail`), das Profil übernimmt sie aus dem nächsten Token. **Jede Telefonnummer
  ist international** («+41 52 378 22 47»): wo sie eingetippt wird (Konto, ERP, Gesellschaft, Formular,
  Adresse) speichert der Server sie so (`services/phone.tidy`, EINE Stelle), überall wird sie so gezeigt
  (Website, Mails, Papiere, ERP); bestehende Nummern zog Migration 190 nach.
- **Verlauf** an jedem Datensatz (Nachrichten, Notizen, Dokumente, Änderungen aus dem Log – in
  Seiten); dieselbe Eingabe (Notiz, Frage, Erinnerung) an jedem Datensatz.
- **ERP-Feed** (Master-Detail, eine Route `/erp`): Benutzer · Unternehmen · Dokumente · Vorlagen · Aufträge · Artikel · Stücke; Objektnummer und Kamera-Scan an
  jedem Datensatz. **Jeder
  Datensatz ist EINE Seite** (keine Reiter, mittig die Sprungleiste, `detail-frame.RecordPane`; ein zweiter Klick auf
  die gewählte Zeile schliesst ihn wieder – `feed.rowClick`; findet die Suche nichts und ist sie eine Objektnummer,
  bietet der Feed «<Nr> öffnen» an, solange sie läuft, steht die graue Form; ein Sprung
  bewegt nur die Fläche, die Überschrift landet 56 px unter der Leiste wie die erste in Ruhe). **Das Unternehmen ist eine
  Seite aus Kacheln** (23.12.2026): an einer eigenen Gesellschaft zuoberst Überblick, was kommt und geht, zu tun, MWST, Lohn und
  Bank (`company-overview`, die Überblick-Kachel mit Foto und Glas; ohne Adminrechte ohne Gewinn, MWST, Lohn, Bank und Gebiete), dann Verlauf, Stammdaten, Bereiche. **Der Auftrag ist
  eine Linie** (`lib/order-line`, `order/order-line`): oben ein Band (was, für wen, wie viel, bis wann, der Stand in einem Satz), dann
  Offerte und Ja, Anzahlung, Schritte, Ware hinaus, Rechnung, Bezahlt; was schiefging, steht daneben; offen ist, was dran ist, alles
  Übrige zugeklappt darunter. Eine Seite für alle, keine eigene Oberfläche für die Halle. Ist
  nichts geöffnet, steht dort **«Jetzt»** (meine Aufgabe, die nächsten – je Stelle EINE Zeile mit der Zahl ihrer
  Aufgaben –, meine Aufträge, die Woche – `components/erp/now.tsx`, E10a;
  am Handy oben in der Liste); ohne Aufgabe **unsere Haltung** («Qualität in allem, was wir tun.» als Bühne mit
  Funktioniert · Einfach · Günstig – `components/erp/haltung.tsx`).
- **Der neue Kern** (Zielbild Fassung 9, `docs/konzept/neubau/`): E0 Vorarbeiten, E1 «Alter
  Kern weg», E2 «Rechnung stellen», E3 «Geld kommt herein», E4 «Offerte bis Schlussrechnung», E5a «Korrigieren und
  mahnen», E5b-1 «Währung und Kurs» (CHF · EUR), E5b-2 «Zoll, Proforma, Ausfuhrnachweis», E6-1 «Lieferantenrechnung»,
  E6-2 «Einfuhr, Bezugsteuer, Einstand», E6-3 «Belastungen aus der Bankdatei», E7 «Lohn als Geldereignis», E8 «Artikel
  mit Fassung», E9 «Stück, Ort, Lager», E10a «Schritte, Aufgaben, Zeit, Jetzt», E10b «aufbrauchen bis Auftrag,
  Jahresstunden, Garantieverlängerung», E11 «Prüfen», E12 «Womit», E13 «Schluss als Tor», E14 «Termine, Fristen,
  Kosten» und E15 «Wiederholung: Lieferabo und Miete» sind gebaut – Artikel, Vorlagen und Aufträge im Feed, Offerte
  mit Zusage per Link, Anzahlung, Teil- und Schlussrechnung, eine Rechnung aus dem
  Auftrag per Mail mit QR, Journalnummer lückenlos, Perioden; Zahlungen von Hand, aus der Bankdatei und mit
  Karte, Saldo je Auftrag, offene Posten je Gesellschaft; Lieferantenrechnungen aus dem abgelegten Papier am Auftrag
  oder an der Gesellschaft mit Kostenart, bezahlt von Hand oder aus der Bankdatei über ihre Zahlungsreferenz; Einfuhr
  aus der Veranlagungsverfügung, Bezugsteuer abgeleitet, Einstand je Ware (siehe `PROCESS_CORE.md`); der alte Kern ist
  ganz weg (alter Stand `docs/history/2026-12-neubau-e1-*.md`, Entscheide `docs/attic.md`).
- **Lohn** im Personendatensatz, im Konto und an der Gesellschaft (siehe «Lohn»): Anstellung,
  Personalangaben, Lohn-Sätze, Arbeitsvertrag; Lohnlauf mit Zahlungsdatei und Quellensteuer; Zeit im
  Lohn; Austritt (Kündigung, Austrittstag, Schlussabrechnung, Aufgaben, Zeugnis) und Jahresende
  (Lohnausweis, Jahreslisten).
- **Zeiterfassung** im Personendatensatz: Wischknopf, Stundenkonto und Ferien in Stunden,
  Monat und Tag mit «Erfassen», Verträge und Buchungen (Admin), Feiertage mit Vorschlag
  (OpenHolidays) an der Gesellschaft, «zu tun» am Symbol.
- **Unternehmen** (eigene Gesellschaften mit Gebietskarte und Postfach, ein Betreiber;
  fremde Firmen als Identität) und **CRM** mit Kommunikation und Gmail; Versandarten Mail ·
  Rundschreiben · Newsletter, Einwilligung als Nachweis.
- **Dokumente** (`docs/dokumente.md`): eine Ablage für jede Datei; Entwurf mit Scannen
  (Blatterkennung, mehrere Seiten → PDF) · Datei · Verfassen (KI); Lesen (jedes Feld einer Anforderung mit seinem Leser: Datum,
  Betrag, MWST-Nr. in der Form der Maske, `reading.clean`), **jede Seite eines PDF als Text** (der
  Takt schreibt Seite für Seite ab, `services/pages`; eine leere heisst «leer», nach drei Versuchen «nicht lesbar»,
  die nächste kommt trotzdem dran; die KI liest jede Seite über
  `GET …/documents/{nr}/pages/{n}`, auch eine, die noch fehlt), Stichworte und
  Zuordnung durch die KI als Vorschlag; Pflichtfelder in Zeiterfassung, Lohn und Gesellschaft; Senden je Empfänger mit
  Link ohne Ablauf, Unterschreiben auf `/dokument` (gebeten
  wird erst beim Senden; gezeichnet oder mit der **hinterlegten Unterschrift** der
  angemeldeten Person – sie gehört ihr wie der Passkey, im Konto unter «Sicherheit»).
  **3D-Modell (STEP)** ist ein gewöhnliches Dokument (Art «3D-Modell», Sorte `model/step` an den
  ersten Bytes): der Betrachter (`components/erp/model-view`) zeichnet den Körper im Browser, in den Farben aus dem CAD (ohne Farbe grau); das Lineal blendet die Masse aus und ein
  (OpenCascade) mit Hüllmass; **die Masse liest EIN Leser am Server** (`domain/step`, AP242-PMI:
  feste Kennung aus dem CAD, Art, Wert, Toleranz, Grafik – Einheit am Wert gelesen, alles mm;
  `GET …/documents/{nr}/model`, im Entwurf `POST …/documents/model`); ein Mass ist im Modell und
  in der Liste anklickbar. **Die KI liest nie die rohe Datei**, nur die Zusammenfassung
  (`step.summary`: Teil, Teile, Masse, weitere Angaben). Am Artikel holt «STEP holen» das Teil aus
  **Onshape** als solches Dokument (E8).
- **Der Assistent** (Bauplan-Phasen 3–5): das «+» als Gespräch wie bei Claude (Schreiben, Diktieren im
  Feld, Foto, Datei, Stecknadel; auch auf der Website für Personal); die Antwort live, Wort für
  Wort, als Markdown; beim Diktieren steht der Text da, während man spricht, Tondateien werden Text; die KI bereitet Vorschläge vor – alles, was
  das ERP kann, mit Probelauf; im Gespräch nur
  «Öffnen», übernommen nur von der Person am Datensatz, genau einmal; «Entwurf» in der Mail; im Wissen
  suchen nach Bedeutung; Deckel in Franken (siehe «Der Assistent»); Rückmeldungen zur Software
  als Notiz an der Betreiber-Gesellschaft («ERP» bzw. «Website» in der Zeile «Stelle»); **Claude über MCP** (lesen, vorbereiten) für
  jeden Claude-Client der Person.
- **Website-Statistik** (eigene, ohne Cookies und ohne IP) im Abschnitt «Website» am Betreiber:
  was Anfragen bringt, Quellen inkl. KI-Assistenten, Karte, Seiten, die Anfragen.
- **Speichern an einer Stelle**: jede Anfrage speichert einmal, am Ende (`core/database.get_db`,
  ganz oder gar nicht); was nach aussen geht (Mails, Dateien, Zahlung, KI), geschieht erst danach
  bzw. nie in einem Probelauf (`core/outside`).

**Nicht vorhanden** (entfernt, nicht abgeschaltet – `docs/attic.md`): der alte Shop, Module
Beschaffen/Verkauf/Ausliefern, «Zahlung (alt)», der alte Kern (Artikel, Auftrag, Instanz, fünf Module,
Beleg; E1), das alte Dokumentmodul (neu gebaut, siehe
oben), der alte KI-Assistent (neu gebaut als «Der Assistent»), Versand-Anbindung, Ereignis-Strom, Feature-Schalter, Kontotyp,
Plausible (ersetzt durch die eigene Statistik). Nie gebaut: Typesense-Suche, HR.

**Offen**
- Buchhaltung: MWST, Bank, Bilanz und Jahresabschluss sind gebaut (das ERP führt, ein Treuhänder prüft; MWST
  vierteljährlich); was je Teil fehlt, steht in `mwst-bank-bilanz.md` unter «Noch nicht gebaut» (Stand je Regel in
  `SYSTEM_LOGIC.md`); die Einbauerklärung für eine Baugruppe zum Einbau entsteht noch ausserhalb des ERP.
- Newsletter-Versand über einen Dienst (heute Gmail, 20 je Abgleich), Rückläufer;
  Google Workspace, zentrale Gmail-Signatur – verschoben.
- Zeiterfassung: Export für die Lohnbuchhaltung, Schichtpläne (`docs/zeiterfassung-spezifikation.md` §12).
- Dokumente: automatische Freigabe einzelner Papiere (nicht gebaut – heute gibt jedes ein Mensch frei); Zugriff von
  aussen auf Dokumente (heute nur über einen Link).
- Der Assistent: Lektionen (ab ~100 Fällen) · «Notiz gehört woandershin» als Handlung
  (`docs/attic.md`) · Massenänderungen
  (eine eigene Handlung im ERP, dann kann die KI sie) · Schwärzen der Bedeutungs-Zahlen.
- Direktkauf auf der Website: gebaut, ausgeschaltet; was dafür fehlt, steht in `docs/konzept/produkte.md`.
- Bewusst offen: offene-Posten-Liste je Partner, TOTP-MFA.
