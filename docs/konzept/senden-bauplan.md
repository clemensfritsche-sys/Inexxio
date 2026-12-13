# Senden · Bauplan

> **Kopfstatus:** gebaut (Durchläufe 1–3, 13.12.2026, Änderungsakte U20); offen nur, was §7 nennt.
> Vorher: freigegeben, nicht gebaut. Mockup und Konzept:
> https://claude.ai/artifact/6s328hwA22SFLywADsZuHa (Version 8). Gilt, bis es gebaut ist; danach
> gilt CLAUDE.md, und dieser Plan bekommt «gebaut» in den Kopf.

## 1 · Ziel

Was hinausgeht, geht **auf einem Weg**: als Mail aus dem Verlauf einer Person. Papiere, Verträge
und beliebige Dokumente reisen als **ein Link je Mail**; gehandelt wird auf **einer Seite**. Es
fallen weg: das Pop-up «Senden» am Dokument, die Wahl «Mail an Partei / Nur ablegen» im Blatt des
Belegs und der eigene Senden-Weg in `signing.send`.

## 2 · Entscheide des Inhabers (alle 13.12.2026)

1. **Kommuniziert wird mit Personen.** Geschrieben wird nur im Verlauf einer Person (wie heute).
   «Anbieten» am Beleg und «Senden» am Dokument springen zur Person und füllen dort den Entwurf –
   mit «Betrifft» (Auftrag bzw. Dokument). Kein Pop-up.
2. **Eine Mail wie jede andere:** An und Cc sehen einander, alle bekommen dieselbe Mail und
   denselben Link. Keine Mail je Person (ausser Rundschreiben/Newsletter, wie heute).
3. **Ein Link gehört zur Mail**, nicht zum Dokument. Die Seite zeigt die Dokumente der Mail – eins
   oder mehrere, dieselbe Seite. Keine Rückwärts-Verträglichkeit: es ging nie ein Link hinaus.
4. **Wer zustimmt, sagt das Dokument:** Offerte → die Partei des Belegs; Vertrag → die Personen der
   Unterschriftsblöcke. **Annehmen und Unterschreiben sind dasselbe (zustimmen)** – ein Ablauf,
   eine Knopfreihe (grün zustimmen · rot «Ablehnen»), nur das Wort wechselt: «Als Anna Keller
   annehmen» · «… unterschreiben».
5. **Anmelden statt Code.** Ging die Mail an genau eine Person (An, ohne Cc/Bcc) und ist nichts
   vertraulich, handelt sie direkt. Sonst meldet sie sich an (bestehende Anmeldung). Meldet sie sich
   mit einer anderen Adresse an, sieht sie die Seite ohne Knopf – **kein Hinweis**.
6. **Bezahlen darf jeder mit dem Link**, ohne Anmeldung. Zustimmen und Ablehnen nur die genannte
   Person.
7. **Fehlt die Partei im «An»**, ist das erlaubt (keine Sperre); der Entwurf zeigt «Annehmen: …».
8. **«Nur ablegen» = kein Link.** Das Papier ist ausgestellt, sobald es freigegeben ist (nicht mehr
   «mit dem ersten Link»). Die Zusage holt man dann im ERP.
9. **Vertraulich ist vertraulich.** Im Schloss dürfen auch Personen von aussen stehen. Senden geht
   nur, wenn **alle** in An, Cc und Bcc im Schloss stehen; sonst erscheint das Dokument in der
   Auswahl gar nicht, und der Server weist ab. Ein vertrauliches Dokument öffnet nur, wer sich
   anmeldet. **Das Schloss gilt auch nachträglich:** wer herausgenommen wird, dessen Link öffnet
   nichts mehr. Die Mail erbt das Schloss.
10. **Wo eine Mail im Verlauf steht:** bei jedem Datensatz, den sie nennt (Absender, An, Cc, Bcc,
    Betrifft). **Jedes Dokument in der Mail gilt als «Betrifft».** Eine Firma zeigt, was ihre
    Personen betrifft. Eine Mail, keine Kopie.
11. **Der Knopf in der Mail** steht immer nach dem Text, vor dem Gruss, linksbündig; ohne Dokument
    keiner. Wortlaut: ein Papier → «<Art> ansehen», sonst «n Dokumente ansehen». Keine Liste darunter.
12. **Gruss sichtbar und änderbar** im Entwurf (vorbelegt «Beste Grüsse aus <Ort>»); die
    Unterschrift darunter aus den Stammdaten. «Freigeben und senden» ist ein Schritt, «Nur ablegen»
    daneben, «Vorschau» zeigt die Mail.
13. **Später, nicht jetzt:** «geöffnet» sehen · Nachfassen nach 7 Tagen · «Link sperren» für offene
    Dokumente.

## 3 · Datenmodell

- **`mail_links`** ersetzt `document_links` (neue Tabelle, alte im Folge-Deploy weg –
  Zwei-Deploy-Regel): `token` (eindeutig) · `message_id` (eindeutig, die Mail) · Zeitstempel. Je
  Mail höchstens ein Link; Rundschreiben: je Nachricht einer.
- **Die Dokumente einer Mail** sind ihre Parteien mit Rolle `about` auf ein Dokument
  (`message_parties`) – keine eigene Liste. Damit gilt Entscheid 10 von selbst.
- **Wer zustimmt** steht am Dokument, nicht am Link: Beleg-Papier → Partei in `facts` (heute am
  Link: `party_id`), Vertrag → `document_signatures` (wie heute).
- **Papier ohne Link** (Entscheid 8): `voucher.documents_of` / `Paper` lesen das Dokument
  (`facts`: Art, Stufe, Nummer, Partei) statt des ersten Links; `issued_link` entfällt.
  Mahnstufe, Gutschrift und «ausgestellt» zählen Dokumente.
- **Schloss:** `viewers.clean` nimmt jede Person (nicht nur Personal); `viewers.sees` bleibt fürs
  ERP Personal-only. Neu `viewers.may_open(doc, person)` für die Seite: offen → jeder mit Link;
  vertraulich → nur angemeldet und im Schloss.

## 4 · Backend

1. **Migration**: `mail_links`; `facts.party` für bestehende Papiere aus `document_links`
   nachtragen (Testdaten).
2. **`services/outbox`**: jede Mail mit Dokumenten bekommt beim Anlegen ihren Link und den einen
   Knopf (Entscheid 11) – gebaut beim Anlegen, wie heute.
3. **`services/communication.write`**: nimmt Dokumente (`documents: list[int]`), schreibt sie als
   `about`, prüft das Schloss (Entscheid 9: `send_problem` ↔ `assert_send`, Feld `documents`),
   erbt das Schloss in die Mail.
4. **Beleg** (`voucher_docs.issue`): legt nur das Papier an; mit `mail` legt es dazu die Mail im
   Verlauf der Partei an (Betrifft: Auftrag, Dokument: Papier, Text aus `domain/voucher.PAPERS`,
   Gruss) – derselbe `write`. Ohne `mail` kein Link.
5. **Entwurf statt Versand für den Menschen**: «Anbieten» u. a. geben den Entwurf zurück
   (`x-draft`, wie Verfassen) – die Mail entsteht erst mit «Freigeben und senden» (Papier + Mail in
   einer Anfrage). Die stillen Wege (Wiederholung `loop.agreed`) bleiben ohne Mail.
6. **`signing.send` entfällt**; «Unterschrift angefragt» entsteht, wenn eine Mail mit dem Vertrag
   an eine Person seines Unterschriftsblocks hinausgeht.
7. **Öffentliche Seite** (`routers/public_documents` → `/mail/{token}`): eine Antwort = Liste der
   Dokumente (Name, Art, Datei-URL, Art der Ansicht) + je Dokument die Handlungen der Person.
   Handlungen `agree` · `reject` · `sign` · `decline` mit `document`; `payment` ohne Person.
   Person: aus der Anmeldung, sonst die eine Empfängerin (Entscheid 5).
8. **Herunterladen**: dieselbe Datei-URL mit `Content-Disposition: attachment` (`?download=1`);
   A4-Papiere als PDF wie heute. Kein ZIP.

## 5 · Frontend

1. **Eingabe im Verlauf** (`communication/composer.tsx`): Zeile «Dokumente» (Büroklammer, Suche
   nach Nummer/Name, ihre zuerst, «Neues ablegen»; vertrauliche nur, wenn alle Empfänger im Schloss
   stehen), Zeile «Betrifft», Gruss änderbar, Unterschrift aus den Stammdaten, «Vorschau»,
   «Freigeben und senden» · «Nur ablegen» bei einem Papier.
2. **Sprung**: «Anbieten» (Beleg) und «Senden» (Dokument) öffnen die Person mit gefülltem Entwurf
   (`lib/draft`); Pop-up am Dokument und Wahl im Blatt (`beleg/paper-sheet.tsx`) entfallen.
3. **Eine Seite** `/dokument?t=…`: Kopf «<Art>» bzw. «Dokumente», bei mehreren die Sprungleiste
   (`kt-nav`), je Dokument ein Abschnitt (`kt-sec`): Name, Art · Nummer, Datei, Ansicht (Bild ·
   PDF · A4 · 3D-Modell), «Herunterladen». Bilder `loading="lazy"`, das 3D-Modell lädt erst im Bild.
4. **Eine Knopfreihe** (`beleg/deal.tsx` und `Signing` in `document-page.tsx` zusammen): grün
   «Als <Name> annehmen/unterschreiben», rot «Ablehnen» (fragt nach dem Grund); Unterschreiben
   öffnet danach das Feld bzw. nimmt die hinterlegte Unterschrift.
5. **Schloss** (`lock.tsx`): Personen-Auswahl auch für Externe.

## 6 · Wächter und Tests

- Schloss: vertrauliches Dokument an jemanden ausserhalb → 400 mit Feld `documents`; danach
  herausgenommen → Seite 404 (gegen die Bug-Form geprüft: ohne Prüfung schlägt er an).
- Zustimmen nur die genannte Person; Bezahlen jeder; Mail an mehrere ohne Anmeldung → kein Knopf.
- Eine Mail mit drei Dokumenten steht im Verlauf jedes Dokuments genau einmal.
- Papier ohne Link: Mahnstufe, Gutschrift, «ausgestellt» stimmen (Beleg-Szene `tests/scenes`).
- Der Knopf steht genau einmal, nach dem Text (Mail-Vorlage).
- `test_erp_master`, `test_felder_erklaert`, `test_api_routes` grün; generierte Dateien aktuell.

## 7 · Reihenfolge (drei Durchläufe, jeder auf develop lauffähig)

1. **Papier ohne Link** (Entscheid 8) + `mail_links` + Seite für mehrere Dokumente – das Fundament.
2. **Eine Eingabe**: Dokumente in der Mail, «Anbieten»/«Senden» springen zur Person, Pop-up und
   Blatt-Wahl weg, `signing.send` weg. **Gebaut 13.12.2026** (`services/sending`, `lib/mail-draft`,
   `communication/attached`). Nachgezogen 13.12.2026: «Neues ablegen» in der Zeile «Dokumente»,
   Gruss und Unterschrift im Entwurf (`MessageIn.closing`, `ChannelOut.signature`), «Vorschau» zeigt
   die Mail selbst (`POST /erp/messages/preview`).
3. **Schloss für Externe** + Anmelden, wo nötig + eine Knopfreihe; danach `document_links` weg
   (Folge-Deploy), CLAUDE.md und `docs/dokumente.md` nachziehen. **Gebaut 13.12.2026**
   (`viewers.may_open`, `mail_link.opens` · `acting`, `core/auth.maybe_user`, `beleg/deal.Consent`).
   Nachgezogen 13.12.2026: vertrauliche Dokumente stehen in der Auswahl nur, wenn alle Empfänger im
   Schloss stehen; **ein Weg** – die Tür des Belegs legt ein Papier nur ab (auch für KI und API,
   `VoucherUpdate.mail` entfällt), hinaus geht es allein aus der Eingabe. Offen: `document_links`
   fällt, sobald Produktion Migration 205 hat (sonst träfe der Drop die noch laufende Revision).

## 8 · Risiken

- **Papier-Ableitung** hängt heute am ersten Link (`voucher.issued_link`, `Paper.id = link.id`):
  der grösste Eingriff; zuerst, mit der Beleg-Szene abgesichert.
- **Gmail-Fehler** nach «Freigeben und senden»: das Papier ist ausgestellt, die Mail wartet bzw.
  ist «nicht gesendet» mit «Neu senden» – wie jede Mail heute. Kein zweites Papier.
- **Anmeldung Externer** legt ein Konto mit Rolle `user` an (wie heute beim Konto) – kein Zugang
  zum ERP.
