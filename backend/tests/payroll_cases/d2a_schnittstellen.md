# Lohn · Durchlauf 2a · Schnittstellen (Zahlungsdatei, Quellensteuer SG, AHV)

> Fachexperte Lohn, 15.12.2026. Grundlage: `docs/konzept/lohn-bauplan.md` §6.4, §7.5, §8.2, §8.11,
> §15–§17; Form wie `d1_soll.md`. **Dieses Soll gilt vor dem Code**: widerspricht der Bau einem Satz
> hier, ist das ein Befund, keine Doku-Korrektur.
>
> Herkunft: **[Q]** an einer amtlichen bzw. normgebenden Quelle geprüft (Link + Abrufdatum unten) ·
> **[G]** Gesetz/Verordnung · **[A]** Annahme/Festlegung des Fachexperten – darf der Inhaber ändern,
> der Bau folgt dem Text hier. Alle Namen, IBAN und Beträge sind **Musterwerte**.
> Firma: GmbH im Kanton TG, Bank noch offen (CH-IBAN). Erster QST-Fall wohnt im Kanton **SG**.

### Quellen (alle abgerufen am 15.12.2026)

| Kürzel | Dokument | Link |
|---|---|---|
| IG | SIX, Swiss Payment Standards, *Implementation Guidelines Customer Credit Transfer Initiation (pain.001)*, SPS 2026 Version 2.3 vom 20.02.2026, gültig ab 14.11.2026 | https://www.six-group.com/dam/download/banking-services/standardization/sps/ig-credit-transfer-sps-2026-de.pdf |
| XSD | SIX, XML-Schema `pain.001.001.09.ch.03.xsd` (ZIP «SPS 2026», Datei datiert 07.03.2022, sha256 `8daf0973bc1d8eaec5b494214d843d1dd4ccfe10b2bf61739004fa0c9f30d675`) | https://www.six-group.com/dam/download/banking-services/standardization/sps/ig-credit-transfer-xml-schema-sps-2026-en.zip (Übersicht: https://www.six-group.com/de/products-services/banking-services/payment-standardization/standards/iso-20022.html) |
| REC | ESTV, *Aufbau und Recordformate der Quellensteuer-Tarife … (Löhne)*, gültig ab 1.1.2027 (Vorgänger ab 2025) | https://www.estv.admin.ch/dam/de/sd-web/RstQtKFUkAUH/qst-tarife-recordformate-loehne-2027-de.pdf · https://www.estv.admin.ch/dam/de/sd-web/AvojuyFCZY95/qst-tarife-recordformate-loehne-2025-de.pdf |
| TAR | ESTV, Tarifdateien Löhne (Seite) · SG 2026 `tar26sg.zip` (Stand 11.12.2025, sha256 ZIP `2e6ab24c730780912542a01f09c6ff9449a96fb311ba723bd1c73055aeafe99d`, TXT `e705cfec655b4484291d374c1543543d343038b16d9ab24bf64b334be5122582`) | https://www.estv.admin.ch/de/quellensteuertarife-import-in-lohnbuchhaltungssysteme · https://www.estv2.admin.ch/qst/2026/loehne/tar26sg.zip |
| SG-F | Kanton SG, Formular 51.2.11 «Abrechnung über die Quellensteuern …» (PDF, geändert 29.08.2022) | https://www.sg.ch/content/dam/sgch/steuern-finanzen/steuern/formulare-und-wegleitungen/quellensteuer/abrechnungsformulare-quellensteuer/51.2.11_Abrechnung_Quellensteuer_blank.pdf |
| SG-FAQ | Kanton SG, Quellensteuer – häufig gestellte Fragen | https://www.sg.ch/steuern-finanzen/steuern/steuerarten/quellensteuer/haeufig-gestellte-fragen.html |
| SG-Q | Kanton SG, Quellensteuer (Übersicht, Anmeldung) | https://www.sg.ch/steuern-finanzen/steuern/steuerarten/quellensteuer.html · Formulare: https://www.sg.ch/steuern-finanzen/steuern/formulare-wegleitungen/quellensteuern.html |
| SG-E | Kanton SG, eQuellensteuer | https://www.sg.ch/steuern-finanzen/steuern/steuerarten/quellensteuer/equellensteuer.html |
| SG-2021 | Kanton SG, «Information zur Quellenbesteuerung ab 1. Januar 2021» | https://www.sg.ch/content/dam/sgch/steuern-finanzen/steuern/formulare-und-wegleitungen/quellensteuer/quellensteuern-2021/Information%20zur%20Quellenbesteuerung%20ab%201.%20Januar%202021.pdf |
| AHV | Merkblatt 2.01 «Lohnbeiträge an die AHV, die IV und die EO», Stand 1.1.2026 | https://ahv-iv.ch/p/2.01.d |

---

## 1 · Zahlungsdatei pain.001.001.09 (SPS 2026) – Bauplan §8.11

### 1.1 Regeln für die Lohndatei

| Punkt | Soll | Herkunft |
|---|---|---|
| Meldung | ISO 20022 `pain.001.001.09`, Namespace `urn:iso:std:iso:20022:tech:xsd:pain.001.001.09`. Seit Ende der Parallelphase (Nov. 2026) die einzige Version, die die Banken nehmen. | [Q] IG §1, XSD |
| Kodierung | **UTF-8 ohne BOM**. Erlaubt nur: Basic-Latin U+0020–U+007E, Latin-1-Supplement U+00A0–U+00FF, Latin Extended-A U+0100–U+017F, dazu Ș ș Ț ț €. Anderes Zeichen → die Bank weist die **ganze** Meldung ab. `&` und `<` nur escaped. Keine leeren Elemente, keine Elemente nur aus Leerzeichen, kein CDATA. | [Q] IG §3.1, §3.3–3.5 |
| Nicht erlaubtes Zeichen in Name/Adresse | **Nie still ersetzen** (CLAUDE.md «nie still korrigieren»): die Person hält an mit Satz «Der Name «…» enthält das Zeichen «…», das die Bank nicht annimmt.» | [A] |
| Referenz-Zeichensatz | `MsgId`, `PmtInfId`, `InstrId`, `EndToEndId`: nur `A–Z a–z 0–9`, Leerzeichen und `' ( ) + , - . / : ?`; nicht mit Leerzeichen oder `/` beginnen, nicht mit `/` enden, nie `//`. Je **höchstens 35 Zeichen**. | [Q] IG §3.2, XSD `Max35Text_pain001_ch` |
| `MsgId` (A) | eindeutig, Banken prüfen ≥ 90 Tage auf Dubletten; so lange wie möglich eindeutig halten. **Form** `LOHN-<JJJJ>-<MM>-<Nummer der Gesellschaft>-<n>`, `n` = 1, 2 … je neu erstellter Datei (Bauplan §8.2.5: «Datei neu erstellen» → neue `MsgId`). | [Q] IG §3.8 · Form [A] |
| `CreDtTm` (A) | Zeitpunkt der Erstellung, mit Zone (`2027-01-20T09:15:00+01:00`). Für den deterministischen Bauer: der Zeitpunkt des Ereignisses `pay.file`, nie «jetzt» beim Lesen. | [Q] IG Tab. 14 · [A] |
| `NbOfTxs`, `CtrlSum` (A) | Anzahl C-Level, Summe aller `InstdAmt`; falsch → ganze Meldung abgewiesen. Höchstens 99'999 Zahlungen. `CtrlSum` immer liefern. | [Q] IG Tab. 14 |
| `InitgPty` (A) | `Nm` = rechtlicher Name der Gesellschaft. Software-Angaben in `CtctDtls/Othr` (`NAME` · `PRVD` · `SPSV` = `0203`) – freiwillig, empfohlen. | [Q] IG §3.9 |
| B-Level | **genau ein** `PmtInf` je Datei (eine Gesellschaft, ein Lohnkonto, CHF). `PmtInfId` innerhalb der Meldung eindeutig, Form `LOHN-<JJJJ>-<MM>`. `PmtMtd` = `TRF`. | [Q] IG Tab. 15 · [A] |
| `BtchBookg` | `true` (Sammelbuchung je B-Level). | [Q] IG Tab. 15 |
| `CtgyPurp/Cd` | `SALA` **auf B-Level** (nie C-Level). | [Q] IG Tab. 15/16 |
| Vertraulich | `DbtrAcct/Tp/Prtry` = `CND` (Collective Advice No Details). **`SALA` + `BtchBookg=true` + `CND`/`NOA` ⇒ vertrauliche Zahlung**: eine Sammelbuchung auf dem Firmenkonto ohne Einzelheiten. Ob die Bank es kann, sagt die Bank (§15 Nr. 9) – ohne Zusage trotzdem so liefern (die Elemente sind im Standard erlaubt), aber die Aufgabe «Bank fragen» bleibt offen. | [Q] IG Tab. 15 · [A] |
| `ReqdExctnDt/Dt` | `execution_day` (Tag, ohne Zeit; `DtTm` nur, wenn die Bank es kann → nie). Ein Nicht-Bankwerktag wird von der Bank auf den nächsten verschoben – darum rechnet das ERP den Tag selbst mit dem Bankkalender (Bauplan §17), damit der Lohn nicht zu spät kommt. | [Q] IG Tab. 15 · [A] |
| `Dbtr` | `Nm` + strukturierte Adresse der Gesellschaft (Bank liest nur `DbtrAcct`, Name/Adresse werden ignoriert, aber geliefert). | [Q] IG Tab. 15 |
| `DbtrAcct/Id/IBAN` | Lohnkonto der Gesellschaft (CH/LI-IBAN, `domain/iban`). Fehlt → keine Datei, Satz. | [A] |
| `DbtrAgt` | Pflicht (1..1). BIC **oder** IID in `ClrSysMmbId` (`ClrSysId/Cd` = `CHBCC`, `MmbId` = Stellen 5–9 der IBAN), nie beide. Wir nehmen die IID aus der eigenen IBAN – keine weitere Angabe nötig. | [Q] IG §3.12, Tab. 15 · Wahl [A] |
| `ChrgBr` | `SLEV` auf **B-Level** (nicht zugleich auf C). Für Inland (Zahlungsart D) dürfen auch DEBT/CRED/SHAR stehen; weglassen ginge auch. | [Q] IG Tab. 15 · Wahl [A] |
| Zahlungsart | **D** (Inland, CHF, IBAN CH/LI). `CdtrAgt` entfällt bei CH/LI-IBAN. Eine Lohn-IBAN ist nie eine QR-IBAN (`domain/iban`, gibt es). Eine Auslands-IBAN (Grenzgänger) ist §5.2 – Halt. | [Q] IG §3.12 Option 1, §3.15 · [A] |
| `InstrId` (C) | empfohlen, eindeutig im B-Level: `LOHN-<JJJJ>-<MM>-<laufend>`. | [Q] IG Tab. 16 · Form [A] |
| `EndToEndId` (C) | Pflicht; `LOHN-<JJJJ>-<MM>-<Objektnummer der Person>` (≤ 35). **Bleibt gleich**, wenn die Datei neu erstellt wird (dieselbe Abrechnung) – nur `MsgId` ändert. | [Q] IG Tab. 16 · Form [A] |
| `Amt/InstdAmt` | `Ccy="CHF"`, Nettolohn, Punkt als Trennzeichen, höchstens 2 Nachkommastellen, ohne führende Nullen (`5987.3` oder `5987.30`; nie `.30`). Betrag ≤ 0 → keine Zahlung (Halt mit Satz). | [Q] IG §3.7 · [A] |
| `Cdtr/Nm` | **≤ 140 Zeichen** (SPS 2026: die frühere Grenze 70 gilt nur noch für SEPA). Bauplan §8.11 «≤ 70» ist damit strenger als nötig – zulässig, aber nicht verlangt. | [Q] IG Rev. 2.2, XSD `Max140Text` · **Befund** zum Bauplan |
| `Cdtr/PstlAdr` | **strukturiert**. Pflicht seit Nov. 2026: **`TwnNm` (≤ 35) und `Ctry` (ISO-2, gross)**; empfohlen `StrtNm` (≤ 70), `BldgNb` (≤ 16), `PstCd` (≤ 16). Kein `AdrTp`. Hausnummer in `StrtNm` ist «bis auf Weiteres» zugelassen – unser Adressbuch hat `street1` = Strasse **mit** Nummer, also `StrtNm` = `street1`, `BldgNb` weglassen. `street1` > 70 Zeichen → Halt mit Satz (nie kürzen). `street2` (c/o) → höchstens eine `AdrLine` (hybride Form) oder weglassen. | [Q] IG §3.11 · Abbildung [A] |
| Ort/Land fehlen | Person hält an («Wohnort fehlt in der privaten Anschrift»). **Das XSD prüft das nicht** (`TwnNm`, `Ctry` sind im Schema `minOccurs=0`, gemessen) – die Regel gehört in den Bauer, der Test prüft sie eigens. | [Q] IG §3.11 · gemessen |
| `RmtInf/Ustrd` | genau einmal, ≤ 140: «Lohn Januar 2027» (Monat ausgeschrieben). Keine strukturierte Referenz. | [Q] IG Tab. 16 · Text [A] |
| Nicht liefern | `PmtTpInf` auf C-Level, `SvcLvl` (nur SEPA), `LclInstrm` (Instant – nicht für Löhne), `UltmtDbtr`, `Purp`. | [A] |

### 1.2 Vollständiges Beispiel (2 Lohnzahlungen, Musterwerte)

Gegen `pain.001.001.09.ch.03.xsd` validiert am 15.12.2026 (`xmllint --schema … --noout` → «validates»;
ebenso `lxml`). Gegenproben (gemessen): `MsgId` mit `_` → abgewiesen (pattern) · `Ustrd` 141 Zeichen →
abgewiesen · `Ctry` «ch» → abgewiesen · `EndToEndId` 36 Zeichen → abgewiesen · **ohne `TwnNm` → gültig**
(siehe oben: eigene Regel).

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>LOHN-2027-01-100000123-1</MsgId>
      <CreDtTm>2027-01-20T09:15:00+01:00</CreDtTm>
      <NbOfTxs>2</NbOfTxs>
      <CtrlSum>11234.55</CtrlSum>
      <InitgPty>
        <Nm>Muster Maschinenbau GmbH</Nm>
        <CtctDtls>
          <Othr>
            <ChanlTp>NAME</ChanlTp>
            <Id>INEXXIO ERP</Id>
          </Othr>
          <Othr>
            <ChanlTp>PRVD</ChanlTp>
            <Id>INEXXIO</Id>
          </Othr>
          <Othr>
            <ChanlTp>SPSV</ChanlTp>
            <Id>0203</Id>
          </Othr>
        </CtctDtls>
      </InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>LOHN-2027-01</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <BtchBookg>true</BtchBookg>
      <PmtTpInf>
        <CtgyPurp>
          <Cd>SALA</Cd>
        </CtgyPurp>
      </PmtTpInf>
      <ReqdExctnDt>
        <Dt>2027-01-25</Dt>
      </ReqdExctnDt>
      <Dbtr>
        <Nm>Muster Maschinenbau GmbH</Nm>
        <PstlAdr>
          <StrtNm>Industriestrasse</StrtNm>
          <BldgNb>12</BldgNb>
          <PstCd>8500</PstCd>
          <TwnNm>Frauenfeld</TwnNm>
          <Ctry>CH</Ctry>
        </PstlAdr>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <IBAN>CH9300762011623852957</IBAN>
        </Id>
        <Tp>
          <Prtry>CND</Prtry>
        </Tp>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <ClrSysMmbId>
            <ClrSysId>
              <Cd>CHBCC</Cd>
            </ClrSysId>
            <MmbId>00762</MmbId>
          </ClrSysMmbId>
        </FinInstnId>
      </DbtrAgt>
      <ChrgBr>SLEV</ChrgBr>
      <CdtTrfTxInf>
        <PmtId>
          <InstrId>LOHN-2027-01-1</InstrId>
          <EndToEndId>LOHN-2027-01-100000201</EndToEndId>
        </PmtId>
        <Amt>
          <InstdAmt Ccy="CHF">5987.30</InstdAmt>
        </Amt>
        <Cdtr>
          <Nm>Anna Beispiel</Nm>
          <PstlAdr>
            <StrtNm>Rorschacher Strasse 15</StrtNm>
            <PstCd>9000</PstCd>
            <TwnNm>St. Gallen</TwnNm>
            <Ctry>CH</Ctry>
          </PstlAdr>
        </Cdtr>
        <CdtrAcct>
          <Id>
            <IBAN>CH5604835012345678009</IBAN>
          </Id>
        </CdtrAcct>
        <RmtInf>
          <Ustrd>Lohn Januar 2027</Ustrd>
        </RmtInf>
      </CdtTrfTxInf>
      <CdtTrfTxInf>
        <PmtId>
          <InstrId>LOHN-2027-01-2</InstrId>
          <EndToEndId>LOHN-2027-01-100000202</EndToEndId>
        </PmtId>
        <Amt>
          <InstdAmt Ccy="CHF">5247.25</InstdAmt>
        </Amt>
        <Cdtr>
          <Nm>Marco Müller-Muster</Nm>
          <PstlAdr>
            <StrtNm>Bahnhofstrasse</StrtNm>
            <BldgNb>3a</BldgNb>
            <PstCd>8570</PstCd>
            <TwnNm>Weinfelden</TwnNm>
            <Ctry>CH</Ctry>
          </PstlAdr>
        </Cdtr>
        <CdtrAcct>
          <Id>
            <IBAN>CH3880808001234567890</IBAN>
          </Id>
        </CdtrAcct>
        <RmtInf>
          <Ustrd>Lohn Januar 2027</Ustrd>
        </RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>
```

Die erste Zahlung zeigt `StrtNm` mit Hausnummer (so liefert es unser Adressbuch), die zweite die
empfohlene getrennte Form; beide sind gültig. Die IBAN sind Muster mit stimmender Prüfziffer
(CH93 … ist das gängige Beispiel der Banken).

### 1.3 Das XSD – wo, Lizenz, Test

| Punkt | Soll | Herkunft |
|---|---|---|
| Wo | ZIP «SPS 2026» bei SIX (Link XSD oben), enthält genau `pain.001.001.09.ch.03.xsd` (74'674 Bytes). Die IG nennt als Fundort `www.iso-payments.ch` (leitet zu SIX). | [Q] IG Anhang A |
| Lizenz | Kopf der Datei: «(C) Copyright 2021, SIX, www.iso-payments.ch». **Keine Lizenz**, keine Erlaubnis zur Weitergabe genannt; die Nutzungsbedingungen von SIX regeln es nicht ausdrücklich. Das ESTV-/SIX-Material ist zur Umsetzung gedacht, aber Weitergabe in einem (privaten) Repo ist nicht geregelt. | [Q] XSD-Kopf · Bewertung [A] |
| Empfehlung | Das XSD **unverändert** (mit Copyright-Kopf) nach `backend/tests/payroll_cases/xsd/` legen – das Repo ist privat, es wird nicht weitergegeben, nur im Test gelesen. Vorher eine Zeile an SIX (Kontakt: https://www.six-group.com/payment-standards/contact) «dürfen wir das XSD unverändert in unser privates Repo für Tests legen?». Bis zur Antwort **nicht** eingecheckt (dieser Durchlauf legt es nicht ab). Kein Laden aus dem Netz im Test (die CI ist sonst vom Netz abhängig). | [A] |
| Test (Wächter) | `tests/test_pain001.py`: der Bauer erzeugt aus einer Szene (2 Personen) die Datei → **gegen das XSD validiert** → dazu die Regeln, die das XSD **nicht** prüft: `TwnNm`/`Ctry` an jeder Adresse, `MsgId` neu bei «Datei neu erstellen», `EndToEndId` gleich, `CtrlSum` = Summe, `SALA`/`BtchBookg`/`CND` auf B-Level, kein Zeichen ausserhalb von §1.1, deterministisch (zweimal bauen = gleiche Bytes). Gegenprobe je Regel (Bug-Form: Ort weg, `_` in `MsgId`, 141 Zeichen Mitteilung, «ch»). | [A] |
| Werkzeug | Validieren braucht `lxml` (gemessen: lokal 6.1.3) **oder** `xmllint` (auf den Ubuntu-Läufern von GitHub vorhanden, lokal `/usr/bin/xmllint`). Beides ist **nicht** in `requirements.lock`. Bauplan §8.11: keine neue Abhängigkeit im Dienst. Da Test- und Dienst-Abhängigkeiten in **einer** `requirements.txt` stehen, entscheidet die Bauleitung: (a) `lxml` als Testabhängigkeit in die Sperrdatei (sauber, aber im Image) oder (b) `xmllint` per `subprocess` im Test, **ohne Skip** – fehlt er, ist der Test rot (CLAUDE.md: kein stiller Skip). Empfehlung (b). | [A] |

---

## 2 · Quellensteuer SG – Bauplan §6.4, §7.5

### 2.1 Die Tarifdatei

| Punkt | Soll | Herkunft |
|---|---|---|
| Woher | ESTV-Seite «Quellensteuertarife – Import in Lohnbuchhaltungssysteme» (Link TAR). Je Kanton `tar<JJ><kt>.zip` mit `tar<JJ><kt>.txt`, `kt` = Kantonskennzeichen klein. **SG 2027: `https://www.estv2.admin.ch/qst/2027/loehne/tar27sg.zip`** (Muster des Pfads von 2026). | [Q] REC §2, TAR |
| Stand 15.12.2026 | **2027 ist noch nicht aufgeschaltet** (`tar27sg.zip` → 404; Seite listet unter 2027 nichts; ESTV-Mitteilung 23.10.2026: «voraussichtlich im Dezember 2026»). Die Kantone liefern bis 30. November, die ESTV schaltet «in der Regel anfangs Dezember» auf. 2026 liegt vor (`tar26sg.zip`, Stand 11.12.2025). | [Q] TAR, REC §6 |
| Format 2027 | Recordformat **unverändert** gegenüber 2025/2026 für SG; neu nur die Tarifcodes **W X Y Z** (nur Kanton TI, Wohnsitz im Ausland). Der Leser darf einen unbekannten Tarifbuchstaben nicht still verwerfen, aber SG braucht ihn nie. | [Q] REC 2027 §4.2 |
| Nutzung | Die Seite richtet die Dateien an «Arbeitgeber, Softwarehersteller …»; Haftung für Inhalt beim Kanton; keine Lizenz genannt. Amtliche Daten, zum Einlesen veröffentlicht – ein **kleiner Auszug** für Tests ist unbedenklich. | [Q] TAR · Bewertung [A] |
| Testauszug | **`backend/tests/payroll_cases/qst_sg_auszug.txt`** (30 Zeilen) aus `tar26sg.txt` **2026** (2027 fehlt noch): Zeilen unverändert ausser dem Endrecord, dessen Zähler auf **00000030** gesetzt ist (sonst stimmt die Prüfung «Anzahl Records» nicht). ASCII, **CRLF**, ohne Zeilenende nach dem Endrecord – wie das Original. Sobald `tar27sg.txt` da ist: Auszug mit denselben Zeilen neu ziehen, Soll-Werte unten neu notieren. | gemessen |

### 2.2 Zeilenformat (feste Breite, ASCII, CRLF; Positionen 1-basiert)

**Vorlauf 00** (110 Zeichen, eine Zeile): 1–2 `00` · 3–4 Kanton · 5–19 leer · 20–27 Erstellungsdatum `JJJJMMTT` · 28–110 leer.

**Tarif 06 · Kategorie 11 · Bezugsprovision 12 · Median 13** (je **62 Zeichen**):

| Feld | Pos | Länge | Inhalt | Lesen |
|---|---|---|---|---|
| Recordart | 1–2 | 2 | `06` progressiv · `11` vordefinierte Kategorie (HE, ME, NO, SF) · `12` Bezugsprovision · `13` Medianwert | Text |
| Transaktionsart | 3–4 | 2 | `01` Neuzugang · `02` Mutation · `03` Löschung | in der Jahresdatei immer `01`; anderes → abweisen [A] |
| Kanton | 5–6 | 2 | `SG` | muss zum Teil `qst:SG-2027` passen |
| Code | 7–16 | 10 | Tarifcode, links bündig, Rest Leerzeichen: `A0N` = Gruppe (A B C D E G H L M N P Q; R–V nur GR/TI/VS; W–Z nur TI ab 2027) + Kinder 0–9 + Kirche `Y`/`N`; Kategorien `HEN` `HEY` `MEN` `MEY` `NON` `NOY` (`SFN` nur Sondervereinbarung F); `PEL` `PPA` `PSP`; `MED` | Zeichen 1/2/3 nach Stelle lesen (wegen `Y` als Gruppe in TI) |
| Gültig ab | 17–24 | 8 | `JJJJMMTT` | Datum |
| Einkommen ab | 25–33 | 9 | Rappen, ohne Komma (`000595100` = 5'951.00) | int ÷ 100 |
| Tarifschritt | 34–42 | 9 | Rappen (`000005000` = 50.00) | int ÷ 100 |
| Geschlecht | 43 | 1 | leer | – |
| Kinder | 44–45 | 2 | `00`–`09` (wiederholt die Ziffer im Code) | prüfen: gleich Code[2] |
| Mindeststeuer | 46–54 | 9 | Rappen; bei `13 MED` = Höchstbetrag Ehegatteneinkommen Tarif C | int ÷ 100 |
| Satz | 55–59 | 5 | Prozent × 100 (`01001` = 10.01 %) | int ÷ 100 |
| Status | 60–62 | 3 | leer | – |

**Endrecord 99** (39 Zeichen): 1–2 `99` · 3–17 leer · 18–19 Kanton · 20–27 Anzahl Records **inkl.** 00 und 99 · 28–39 leer.
Sortierung: Recordart, Tarifgruppe, Kirche (N vor Y), Kinder, Einkommen ab.
Alle Tarife sind **Monatseinkommen**. [Q] REC §3, §4, §5 – am echten `tar26sg.txt` gemessen (55'472 Zeilen = Endrecord, 55'460 × `06`, 6 × `11`, 3 × `12`, 1 × `13`).

**SG-Eigenheiten (gemessen 2026):** Bereich von 1.00 bis **1'000'000.00** (REC nennt nur 100'000 als Mindestbereich);
Schritt 50.00 bis 25'000.00, dann 500.00 bis 125'000.00, dann eine Zeile ab 125'001.00 über 875'000.00;
lückenlos (je Code: ab + Schritt = nächstes ab); **Mindeststeuer 5.00** in jeder `06`-Zeile der Codes
A B C G H (0.00 bei E und den Grenzgänger-Codes L M N P Q);
kein Satz 0.00 in `06`; Codes A B C (0–9 Kinder, Y/N), H (1–9), G9N, E0N/E0Y, L M N P (Grenzgänger D), Q9N;
`E0N` eine Zeile ab 1.00, Schritt 1'000'000.00, 5.00 %.

### 2.3 Lesen: Tarifcode + Einkommen → Satz → Steuer

| Schritt | Soll | Herkunft |
|---|---|---|
| Zeile | die `06`-Zeile mit dem **Code der Person** (`A0N` …), Gültig-ab ≤ Monat, und dem **grössten «Einkommen ab» ≤ satzbestimmendes Einkommen**. (Gleichwertig: Einkommen auf ganze Franken abschneiden, dann ab ≤ x ≤ ab + Schritt − 1.) So fallen Rappen zwischen zwei Stufen (z. B. 6'000.40) in die untere Stufe. | Bereich [Q] REC §4.3 · Rappen [A] → Frage SG 1 |
| Kein Treffer | Code nicht in der Datei (z. B. `H0N`, `B3Y` ohne Y-Tarif) → Person hält an mit Satz, nie ein Ersatzcode. Einkommen über dem letzten Bereich → letzte Zeile [A]. | [A] |
| Steuer | `QST-Lohn × Satz`, aber **nicht unter der Mindeststeuer**: `wenn Einkommen × Satz < Mindeststeuer, dann Mindeststeuer`. SG: Fr. 5.– je Monat. | [Q] REC §4.4, SG-F Fussnote 6 |
| Wann die Mindeststeuer nicht gilt | QST-Lohn = 0 → keine Steuer (keine 5.– auf nichts). | [A] → Frage SG 2 |
| Runden | Steuer auf **5 Rappen**? Die Quellen sagen es nicht. Bis zur Antwort: kaufmännisch auf 0.05 (Geldbetrag der Abrechnung, wie die Lohnabrechnung). | [A] → Frage SG 3 |
| Kirche | `Y`/`N` aus `church` (d1_soll); SG führt beide. | [Q] TAR |
| Tarif C | Höchstbetrag satzbestimmendes Ehegatteneinkommen = `13 MED` (SG 2026: 5'875.00) – nur für C. | [Q] REC §4.7 |
| Bezugsprovision | aus `12` (`PEL` elektronisch · `PPA` Papier · `PSP` vereinfacht); **SG 2026: PEL 1.00 %, PPA 1.00 %, PSP 10.00 %**. | [Q] TAR (gemessen) |

**Soll-Werte am Auszug** (Datei 2026, Monat Januar 2026; für 2027 neu notieren):

| Fall | Code | satzbest. Einkommen | Zeile ab | Satz | QST-Lohn | Steuer (vor Rundung) |
|---|---|---|---|---|---|---|
| 1 | A0N | 6'000.00 | 5'951.00 | 10.01 % | 6'000.00 | 600.60 |
| 2 | A0N | 6'000.40 | 5'951.00 | 10.01 % | 6'000.40 | 600.64 |
| 3 | A0N | 6'001.00 | 6'001.00 | 10.07 % | 6'001.00 | 604.30 |
| 4 | A0Y | 6'000.00 | 5'951.00 | 10.94 % | 6'000.00 | 656.40 |
| 5 | B2Y | 6'000.00 | 5'951.00 | 0.85 % | 6'000.00 | 51.00 |
| 6 | A0N | 51.00 | 51.00 | 6.67 % | 51.00 | 3.40 → **5.00** (Mindeststeuer) |
| 7 | A0N | 25'000.00 | 24'951.00 | 22.08 % | 25'000.00 | 5'520.00 |
| 8 | A0N | 25'001.00 | 25'001.00 | 22.16 % | 25'001.00 | 5'540.22 |
| 9 | A0N | 200'000.00 | 125'001.00 | 26.05 % | 200'000.00 | 52'100.00 |
| 10 | H0N | 6'000.00 | – | – | – | **Halt** «Tarif H0N gibt es in SG nicht» |
| 11 | Datei `ZH` für Person in SG | – | – | – | – | **Halt** «Tarifdatei passt nicht zum Wohnkanton SG» |
| 12 | Endrecord-Zähler ≠ Zeilen | – | – | – | – | Datei abgewiesen beim Ablegen (Satz, Feld `company.qst_tariff`) |

### 2.4 Abrechnung SG, Frist, Provision, Meldung neuer Personen

| Punkt | Soll | Herkunft |
|---|---|---|
| Wege | (1) **Papier/PDF-Formular 51.2.11** (Spalten: Geburtsdatum, Name, BG/GBG %, Gemeinde, Mut. E/A/TW, Zahltagsperiode von–bis, Bruttolohn, Zulagen/Nebenleistungen, satzbestimmender Lohn, Tarif, Kinder, Satz %, QST Fr.; unten Total, «abzüglich 1 % Bezugsprovision», ablieferungspflichtig). (2) **eQuellensteuer «Allgemeiner Zugang SG»** – Web-Portal (Abraxas, `eservices.abraxas.ch/websslsg`) für Firmen **ohne** ELM-zertifizierte Lohnsoftware; Anmeldung mit unterschriebenem Formular «Anmeldung eQuellensteuer», Zugang per Mail. (3) **ELM-QST über Swissdec** – nur mit zertifizierter Software. | [Q] SG-F, SG-E |
| Für uns | **Weg (2), sonst (1).** Das ERP erzeugt je Abrechnungsperiode das Dokument `pay.qst` mit **genau den Spalten von 51.2.11** (Bauplan §7.5 passt), der Admin überträgt es ins Portal bzw. reicht es als Formular ein. ELM ist für INEXXIO nicht erreichbar (Zertifizierung) – bewusst nicht. | [A] |
| Periode | **Formular 51.2.11: unter 10 quellensteuerpflichtigen Arbeitnehmenden vierteljährlich** (Zahltagsperioden einzeln aufführen), sonst Kalendermonat. Die FAQ spricht bei elektronischer Abrechnung von «monatlicher Abrechnung». → Periode als Einstellung der Gesellschaft je Kanton (`monthly` · `quarterly`), Vorgabe **vierteljährlich** bis zur Antwort. | [Q] SG-F, SG-FAQ · Vorgabe [A] → Frage SG 4 |
| Frist | **innert 15 Tagen nach Ende der Abrechnungsperiode** einreichen (Q1 → 15. April), Bezahlung nach Rechnung des Steueramts. **Befund zum Bauplan §7.5** («Frist 20. des Folgemonats»): für SG gilt 15 Tage; die Frist gehört je Kanton in die Sätze, nicht in den Code. | [Q] SG-F, SG-FAQ |
| Bezugsprovision | **Widerspruch in den Quellen:** SG-2021 schreibt «1 Prozent bei papiermässiger und 2 Prozent bei elektronischer Einreichung» (seit 1.1.2020); die Tarifdatei SG 2026 hat `PEL` = `PPA` = **1.00 %**, das Formular 51.2.11 «abzüglich 1 %». Rahmen DBG Art. 88 Abs. 4: 1–2 %. Unter Fr. 10 Abrechnungsbetrag keine Gebühr (FAQ). → Satz **aus der Tarifdatei** lesen (`12`), nicht aus `pay_rates` – **Befund zum Bauplan §7.5** («2 % elektronisch, 1 % sonst»); ob das Portal als «elektronisch» zählt, ist offen. | [Q] SG-2021, TAR, SG-F · Lesen [A] → Frage SG 5 |
| Schuldnernummer | SG nennt sie «Pers.-Nr.» der Firma bzw. der Person: wird **mit der ersten Tarifeinstufung bekannt gegeben** und ist auf allen Abrechnungen anzugeben. Bis dahin leer – die erste Abrechnung geht ohne. | [Q] SG-F «Pers.-Nr.» |
| Meldung neue QST-Person | **innert 8 Tagen ab Stellenantritt** auf dem Formular (online «Anmeldung Quellensteuer» oder PDF «Anmeldeformular quellensteuerpflichtige Arbeitnehmer», Stand 01.02.2022); bei elektronischer Abrechnung auch über die monatliche Abrechnung. Änderungen (Zivilstand, Kinder …) mit dem **Mutationsformular**; sie wirken ab dem Folgemonat. | [Q] SG-Q, SG-FAQ |
| Für eine Übernahme per 1.1.2027 | Die Personen sind neu bei **dieser** Firma → Anmeldung bis **8.1.2027** (passt zu Bauplan §15 Nr. 6). Aufgabe «QST-Anmeldung SG» je Person mit QST-Pflicht, Datum = Eintritt + 8 Tage, erledigt durch ein Dokument `staff.qst_registration` (Teil `staff:qst-SG`) – Bau nach Bauplan §10. | [Q] · Aufgabe [A] |
| Korrektur | eine falsche Abrechnung korrigiert der Arbeitgeber **bis Ende März des Folgejahres** selbst (beantwortet die offene Frage aus §17 für SG). | [Q] SG-FAQ |
| Wohnkanton ≠ Sitzkanton | Der Arbeitgeber rechnet **direkt mit dem Wohnkanton** ab (Wohnsitz in CH). | [Q] SG-FAQ |
| Kontakt | Kantonales Steueramt SG, Quellensteuer, ksta.quest@sg.ch, +41 58 229 48 22 (Mo–Fr 8–11.30). | [Q] SG-Q |

### 2.5 Fragen an die Steuerverwaltung SG (vor dem ersten Lauf, Inhaber)

1. Satzbestimmendes Einkommen mit Rappen zwischen zwei Stufen (6'000.40): untere Stufe (= auf Franken abschneiden)?
2. Gilt die Mindeststeuer Fr. 5.– auch in einem Monat mit QST-Lohn 0 (z. B. unbezahlter Urlaub)?
3. Wird die Steuer je Person auf 5 Rappen oder auf 1 Rappen gerundet?
4. Abrechnungsperiode bei 1–2 QST-Personen: vierteljährlich (Formular 51.2.11) oder monatlich (eQuellensteuer)?
5. Bezugsprovision 2027: 1 % oder 2 % – und zählt das Portal «Allgemeiner Zugang SG» als elektronisch (PEL)?
6. Gibt es im Portal einen Datei-Import (ohne ELM), oder wird je Person von Hand erfasst?
7. Schuldnernummer: erhalten wir sie mit der Anmeldung des ersten Arbeitnehmers, oder braucht die Firma eine eigene Anmeldung als Schuldner der steuerbaren Leistung?

---

## 3 · AHV-Ausgleichskasse TG – was 2a braucht

**Nur die Akonto-Zahlung als Aufgabe** (Betrag und Periode aus der Verfügung 2027, §15 Nr. 4; bis
Lohnsumme 200'000/Jahr **vierteljährlich**, sonst monatlich; fällig **am 10. Tag nach Quartals- bzw.
Monatsende**, also 10.4. für Q1) – die Lohndeklaration (bis **30. Januar** nach dem Beitragsjahr) gehört
zum Jahresende (Durchlauf 3). [Q] AHV Merkblatt 2.01 Ziff. 4–5 (Stand 1.1.2026) · Aufgabe [A]

---

## 4 · Befunde zum Bauplan (für die Bauleitung)

| Stelle | Bauplan | Quelle sagt | Vorschlag |
|---|---|---|---|
| §7.5 Frist | 20. des Folgemonats | SG: 15 Tage nach Ende der Abrechnungsperiode | Frist und Periode je Kanton als Satz der Gesellschaft |
| §7.5 Periode | je Monat | SG: unter 10 QST-Personen vierteljährlich | Einstellung je Kanton, Vorgabe vierteljährlich |
| §7.5 Provision | 2 % elektronisch / 1 % sonst aus den Sätzen | Tarifdatei SG 2026: PEL = PPA = 1 %; Infoblatt 2021: 2 %/1 % | aus der Tarifdatei (`12`) lesen; Frage SG 5 |
| §8.11 Name | ≤ 70 | SPS 2026: ≤ 140 (70 nur SEPA) | 140 zulassen oder 70 als bewusste Festlegung vermerken |
| §8.11 Adresse | `StrtNm` = Strasse und Nr. | zulässig «bis auf Weiteres»; `TwnNm` + `Ctry` Pflicht, **vom XSD nicht geprüft** | eigene Regel im Bauer + eigener Test |
| §8.11 XSD | prüft im Test | XSD ohne Lizenz; `lxml`/`xmllint` nicht im Lock | §1.3: XSD nach Rückfrage bei SIX einchecken, `xmllint` ohne Skip |
