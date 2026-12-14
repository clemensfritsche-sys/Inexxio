# Lohn · Durchlauf 1 · Soll (Tor 1)

> Fachexperte Lohn, 14.12.2026. Grundlage: `docs/konzept/lohn-bauplan.md` (freigegeben), §6.1–6.3,
> §6.2 Wohnkanton. **Dieses Soll gilt vor dem Code**: widerspricht der Bau einem Satz hier, ist das
> ein Befund, keine Doku-Korrektur.
>
> Herkunft: **[Q]** an einer amtlichen Quelle geprüft · **[G]** Gesetz (OR, AHVG, DBG …) ·
> **[A]** Annahme/Festlegung des Fachexperten – darf der Inhaber ändern, der Bau folgt dem Text hier.
> Alle Beispielnummern sind **Musterwerte** (ZAS, SIX), keine realen Personen.

---

## 0 · Gemeinsame Regeln für alle Angaben

| Regel | Soll |
|---|---|
| Speicher | `staff_facts(kind, key, valid_from, value JSONB, confirmed_by, replaces_id)`; `value` hat **genau** die Felder der Tabelle unten – unbekannte Felder 422 `unknown_field` (nie still verwerfen). |
| `valid_from` | Datum der Tatsache (Heirat, Geburt, «gilt ab»). Nicht in der Zukunft um mehr als 366 Tage; nicht vor dem Geburtsdatum der Person. Die 7-Tage-Regel (§3.8) gilt für Einträge, die einen **freigegebenen** Monat ändern würden – im Durchlauf 1 gibt es noch keinen, also nur die Datumsprüfung. |
| Wer meldet | **Person** = über das Konto (gilt erst mit Bestätigung, `confirmed_by` leer); **Admin** = im ERP, gleich bestätigt. Was die Person meldet, darf der Admin auch direkt eintragen (dann bestätigt). |
| Lohnrelevant | **Jede** Art in diesem Katalog ist lohnrelevant → eine Meldung der Person gilt erst nach Bestätigung (Entscheid 14). Bis dahin gilt die vorige bestätigte Zeile. |
| Sicht | Person (nur eigene) + Admin. `value` ist geheime Spalte (Log «[geheim]»). |
| Normalisieren | Leerzeichen am Rand weg; Grossbuchstaben bei Codes (IBAN, Land, Tarif). Sonst **nie still korrigieren** – was nicht passt, wird mit Satz am Feld abgewiesen. |
| Fehlerform | 422 mit `field` = `value.<feld>` und einem Satz, der den Wert nennt («Die AHV-Nummer «756.9217.0769.84» hat eine falsche Prüfziffer.»). |

### 0.1 Pflicht je Lage (wer ohne die Angabe nicht in den Lohnlauf darf)

| Angabe | jede Anstellung mit Lohn | zusätzlich nur bei QST-Pflicht | Bemerkung |
|---|---|---|---|
| Geburtsdatum (`user_profiles.date_of_birth`) | **Pflicht** | – | gibt es |
| `ahv_nr` | **Pflicht** | – | |
| `sex` | **Pflicht** | – | Referenzalter AHV 21 |
| `civil_status` | **Pflicht** | – | entscheidet bei Ausländern über die QST-Pflicht (Ehegatte CH/C) |
| `nationality` | **Pflicht** | – | |
| `permit` | **Pflicht, wenn keine Staatsangehörigkeit CH** | – | verboten bei CH |
| `iban` | **Pflicht** | – | |
| `church` | – | **Pflicht** | Tarifbuchstabe Y/N |
| `other_employment` | – | **Pflicht** | 0 = keine weitere Stelle |
| `spouse` | – | **Pflicht, wenn verheiratet / eingetragene Partnerschaft** | ohne Ehegatte-Angaben kein Tarif B/C |
| `child` | – | **so viele, wie die Ziffer im Tarifcode sagt** (mindestens) | Warnung bei weniger |
| `qst_tariff` (Admin) | – | **Pflicht** | |
| `bvg` (Admin) | Warnung, wenn AHV-Jahreslohn ≥ Eintrittsschwelle und kein Betrag (§6.3) | – | kein Anhalten, nur Aufgabe |
| `allowance` (Admin) | – | – | nur, wo die FAK verfügt hat |
| `sick_days_taken` (Admin) | – | – | nur Übernahme, Standard 0 |

**QST-Pflicht (abgeleitet, `qst.liable` am Tag X)** [G] Art. 83 DBG, [Q] StP 122 TG:
keine Staatsangehörigkeit CH **und** keine Bewilligung C **und nicht** (verheiratet/eingetragen **mit**
`spouse.swiss_or_c = true`). Wohnsitz im Ausland oder Bewilligung G → Person hält an (§5.2).

---

## A · Katalog der Personalangaben (`domain/staff_facts.py`)

### A.1 `ahv_nr` – AHV-Nummer (Person meldet)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung (am Feld) |
|---|---|---|---|---|
| `number` | Text | ja | Eingabe mit oder ohne Punkte/Leerzeichen; nach Entfernen genau **13 Ziffern**, beginnt mit **756**; Prüfziffer **EAN-13** stimmt. Gespeichert **mit Punkten** `756.XXXX.XXXX.XC`. | «Die 13-stellige AHV-Nummer von der Krankenkassen- oder AHV-Karte, z. B. 756.9217.0769.85.» |

`key` = leer, `valid_from` = Tag der Meldung (die Nummer ändert sich praktisch nie).

**EAN-13-Prüfziffer** [Q] ZAS (Aufbau AHVN13):
ziffern d1…d12 (von links); Summe S = Σ dᵢ × gᵢ mit gᵢ = 1 für ungerade i (1., 3., …) und 3 für gerade
i (2., 4., …); Prüfziffer = (10 − S mod 10) mod 10 = d13.
Rechenweg 756.9217.0769.85: 7·1+5·3+6·1+9·3+2·1+1·3+7·1+0·3+7·1+6·3+9·1+8·3 = 155 → (10−5) mod 10 = **5** ✓.

| # | Eingabe | Erwartet | Grund |
|---|---|---|---|
| 1 | `756.9217.0769.85` | gültig, gespeichert `756.9217.0769.85` | Musternummer ZAS |
| 2 | `7569217076985` | gültig, gespeichert `756.9217.0769.85` | ohne Punkte |
| 3 | `756.1234.5678.97` | gültig | Prüfziffer 7 |
| 4 | `756.9217.0769.84` | 422 «falsche Prüfziffer» | d13 ≠ 5 |
| 5 | `757.9217.0769.85` | 422 «beginnt nicht mit 756» | Präfix |
| 6 | `756.9217.0769.8` | 422 «muss 13 Ziffern haben» | 12 Ziffern |

### A.2 `sex` – Geschlecht (Person meldet)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `sex` | Enum `female` · `male` | ja | genau einer der Werte | «Geschlecht wie im AHV-Register – es bestimmt das Referenzalter (Frauen Jahrgang 1961–1963: 64 Jahre plus 3, 6 oder 9 Monate), z. B. female.» |

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `female` | gültig |
| 2 | `male` | gültig |
| 3 | `w` | 422 (nur `female`/`male`) |

### A.3 `civil_status` – Zivilstand (Person meldet)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `status` | Enum | ja | `single` (ledig) · `married` (verheiratet) · `registered` (eingetragene Partnerschaft) · `separated` (getrennt) · `divorced` (geschieden) · `dissolved` (aufgelöste Partnerschaft) · `widowed` (verwitwet) | «Zivilstand ab dem Datum des Ereignisses (Heirat, Scheidung …), z. B. married ab 12.6.2026.» |

`valid_from` = Datum des Ereignisses; bei `single` = Geburtsdatum zulässig.
Regel: `separated` nur nach einer Zeile `married`/`registered` [A] (sonst 422 «getrennt setzt eine Ehe voraus»).

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `married`, ab 12.6.2026 | gültig |
| 2 | `single`, ab Geburtsdatum | gültig |
| 3 | `married`, ab einem Datum vor dem Geburtsdatum | 422 (`valid_from`) |
| 4 | `separated` ohne vorige Ehe | 422 |
| 5 | `verheiratet` | 422 (Wert) |

### A.4 `nationality` – Staatsangehörigkeit (Person meldet)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `countries` | Liste ISO-3166-1 alpha-2 | ja | 1–3 Einträge, je ein Land aus `domain/countries`, keine Doppelten | «Alle Staatsangehörigkeiten, die erste ist die, die im Pass steht – mit Schweizer Pass ist keine Bewilligung nötig, z. B. [\"CH\", \"IT\"].» |

Abgeleitet: **Schweizer** = `CH` in der Liste.

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `["CH"]` | gültig, Schweizer |
| 2 | `["de", "CH"]` | gültig, gespeichert `["DE","CH"]`, Schweizer |
| 3 | `["DE"]` | gültig, nicht Schweizer → `permit` Pflicht |
| 4 | `[]` | 422 (mindestens ein Land) |
| 5 | `["XX"]` | 422 (kein Land) |

### A.5 `permit` – Ausländerausweis (Person meldet, mit Dokument)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `kind` | Enum | ja | `B` (Aufenthalt) · `C` (Niederlassung) · `Ci` (Aufenthalt mit Erwerb, Familie von Diplomaten) · `L` (Kurzaufenthalt) · `G` (Grenzgänger) · `F` (vorläufig aufgenommen) · `N` (Asylsuchende) · `S` (Schutzstatus) [Q] SEM-Ausweisarten | «Art des Ausländerausweises, wie auf der Karte, z. B. B.» |
| `valid_until` | Date | ja ausser bei `C` (dort freiwillig = Kontrollfrist) | ≥ `valid_from` | «Gültig bis laut Ausweis, z. B. 30.6.2029.» |
| `document_id` | Dokument | nein (Aufgabe, wenn leer) | Dokument im Feld `staff.permit` | «Foto oder Scan beider Seiten des Ausweises.» |

Regeln: verboten (422), wenn die Person Schweizer ist. `G` → Person hält an (Grenzgänger, §5.2).
`valid_until` überschritten → Aufgabe «Ausweis abgelaufen» (kein Anhalten) [A].
QST-frei nur mit `C`; alle anderen Arten → QST-pflichtig (ausser Ehegatte CH/C).

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `B`, bis 30.6.2029 | gültig, QST-pflichtig |
| 2 | `C`, ohne Ablauf | gültig, nicht QST-pflichtig |
| 3 | `B` ohne `valid_until` | 422 (`value.valid_until`) |
| 4 | `B` bei Nationalität `["CH"]` | 422 «Schweizer brauchen keine Bewilligung» |
| 5 | `G`, bis 2029 | gültig gespeichert; Lauf: Person hält an (Grenzgänger) |
| 6 | `X` | 422 |

### A.6 `church` – Kirchensteuer (Person meldet; nur QST)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `member` | Bool | ja (QST) | – | «Mitglied einer Landeskirche (evangelisch-reformiert, römisch-katholisch, christkatholisch) – das ergibt bei der Quellensteuer den Buchstaben Y, sonst N, z. B. true.» |

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `true` | gültig → Tarifbuchstabe muss `Y` sein |
| 2 | `false` | gültig → `N` |
| 3 | `"ja"` | 422 (Bool) |

### A.7 `iban` – Lohnkonto (Person meldet)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `iban` | Text | ja | Leerzeichen weg, Grossbuchstaben; Land **CH oder LI**; Länge **21**; Zeichen 5–21 alphanumerisch; **mod 97 = 1** (ISO 13616: erste 4 Zeichen ans Ende, Buchstaben → 10…35, Zahl mod 97); **keine QR-IBAN**: IID = Zeichen 5–9 als Zahl, **30000–31999 abweisen**. Gespeichert kompakt, gezeigt in Vierergruppen. | «IBAN des eigenen Lohnkontos in der Schweiz oder in Liechtenstein, z. B. CH93 0076 2011 6238 5295 7.» |
| `holder` | Text ≤ 70 | nein | 1–70 Zeichen (pain.001 `Nm`); leer = Name der Person | «Kontoinhaber, wenn es nicht dein eigener Name ist, z. B. Anna Muster-Keller.» |

Prüfung an **einer** Stelle `domain/iban.py` (ersetzt `voucher_input.iban_of`). Eine ausländische IBAN → 422
«nur Konten in der Schweiz oder in Liechtenstein» [A] (Fremdwährung/Grenzgänger halten an, §5.2).

| # | Eingabe | Erwartet | Grund |
|---|---|---|---|
| 1 | `CH93 0076 2011 6238 5295 7` | gültig, gespeichert `CH9300762011623852957` | Musterwert SIX |
| 2 | `ch5604835012345678009` | gültig, gespeichert `CH5604835012345678009` | klein geschrieben |
| 3 | `LI21 0881 0000 2324 013A A` | gültig | Liechtenstein, mit Buchstaben |
| 4 | `CH93 0076 2011 6238 5295 8` | 422 «Prüfziffer stimmt nicht» | mod 97 ≠ 1 |
| 5 | `CH44 3199 9123 0008 8901 2` | 422 «QR-IBAN ist kein Lohnkonto» | IID 31999 |
| 6 | `DE89 3704 0044 0532 0130 00` | 422 «nur CH/LI» | Ausland |
| 7 | `CH93 0076 2011 6238 5295` | 422 «21 Zeichen» | 20 Zeichen |

### A.8 `child` – Kind (Person meldet; `key` = laufende Nummer 1, 2, …)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `first_name` · `last_name` | Text ≤ 60 | ja | nicht leer | «Vorname und Name des Kindes, z. B. Lea Muster.» |
| `born` | Date | ja | nicht in der Zukunft; nicht vor dem Geburtsdatum der Person + 12 Jahre [A] | «Geburtsdatum, z. B. 4.5.2015.» |
| `country` | ISO-2 | ja | Land aus `domain/countries` | «Land, in dem das Kind wohnt – für die Familienzulagen, z. B. CH.» |
| `ahv_nr` | Text | nein | wie A.1 | «AHV-Nummer des Kindes (für den Antrag an die Familienausgleichskasse), z. B. 756.1234.5678.97.» |
| `relation` | Enum `own` · `step` · `foster` | ja | – | «Eigenes Kind, Stiefkind oder Pflegekind, z. B. own.» |

`valid_from` = `born` (eigenes Kind) bzw. Beginn der Beziehung. Ein Kind «endet» nicht: was zählt
(Zulage, Tarif), sagen `allowance` und `qst_tariff`.

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | Lea Muster, 4.5.2015, CH, own | gültig |
| 2 | dasselbe mit `ahv_nr` 756.1234.5678.97 | gültig |
| 3 | `born` = morgen | 422 |
| 4 | `ahv_nr` 756.1234.5678.98 | 422 (Prüfziffer) |
| 5 | ohne `country` | 422 |

### A.9 `spouse` – Ehegatte/Partner (Person meldet; nur bei `married`/`registered`)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `swiss_or_c` | Bool | ja | – | «Hat dein Ehegatte den Schweizer Pass oder die Niederlassung C? Dann entfällt deine Quellensteuer, z. B. false.» |
| `employed` | Bool | ja | – | «Ist dein Ehegatte erwerbstätig (auch Teilzeit, auch im Ausland)? Das unterscheidet Tarif B und C, z. B. true.» |
| `work_country` | ISO-2 | ja, wenn `employed` | Land | «Land der Arbeit des Ehegatten, z. B. CH.» |
| `work_canton` | Kantonskürzel | ja, wenn `work_country = CH` | 26 Kürzel | «Kanton der Arbeit, z. B. SG.» |

`valid_from` = Datum, ab dem es gilt (Heirat, Stellenantritt des Ehegatten, Erteilung C).
Regel: nur zulässig, wenn `civil_status` am `valid_from` `married` oder `registered` ist (sonst 422).

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `swiss_or_c=false, employed=true, CH, SG` | gültig → Tarif C möglich |
| 2 | `swiss_or_c=false, employed=false` | gültig → Tarif B |
| 3 | `swiss_or_c=true, employed=false` | gültig → Person nicht QST-pflichtig (ab Folgemonat) |
| 4 | `employed=true` ohne `work_country` | 422 |
| 5 | bei `civil_status = single` | 422 «nur bei Ehe oder eingetragener Partnerschaft» |

### A.10 `other_employment` – weitere Erwerbstätigkeit (Person meldet; Pflicht bei QST)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `pensum` | Ganzzahl % | ja | 0–100 | «Pensum bei anderen Arbeitgebern zusammen – 0, wenn du keine weitere Stelle hast, z. B. 20.» |
| `replacement_pensum` | Ganzzahl % | ja | 0–100 | «Anteil eines Ersatzeinkommens (z. B. IV-Rente, Taggeld einer anderen Versicherung) in Prozent eines Vollpensums – 0, wenn keines, z. B. 0.» |

Bedeutung für die QST [Q] StP 112 Nr. 2 Ziff. 2: Gesamtbeschäftigungsgrad = eigenes Pensum + `pensum` +
`replacement_pensum`. Beide 0 → **keine Umrechnung** (satzbestimmend = tatsächlicher Lohn). Fehlt die
Angabe bei QST-Pflicht → Person hält an (nicht «auf 100 % umrechnen», das wäre die Folge einer
**verweigerten** Angabe).

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | `0 / 0` | gültig, keine weitere Stelle |
| 2 | `20 / 0` | gültig |
| 3 | `120 / 0` | 422 (≤ 100) |
| 4 | `-5 / 0` | 422 |

### A.11 `allowance` – Familienzulage (nur Admin; `key` = Kind-Schlüssel)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `kind` | Enum `child` · `education` · `difference` · `none` | ja | `none` beendet die Zulage ab `valid_from` | «Art laut Verfügung der Familienausgleichskasse, z. B. child.» |
| `amount` | CHF | nur bei `difference` | 0.05–1'000, Vielfaches von 0.05 | «Differenzbetrag je Monat laut Verfügung, z. B. 15.00.» |
| `until` | Date | nein | ≥ `valid_from`; `child`: ≤ Ende des Monats des **16.** Geburtstags (ausser `disabled`); `education`: Kind am `valid_from` ≥ 15 Jahre und `until` ≤ Ende des Monats des **25.** Geburtstags | «Letzter Tag laut Verfügung, z. B. 31.5.2031.» |
| `disabled` | Bool | nein | nur bei `child`; erlaubt `until` bis Ende des Monats des 20. Geburtstags | «Kind ist erwerbsunfähig (Kinderzulage bis 20).» |
| `document_id` | Dokument | nein (Aufgabe) | Feld `staff.allowance` | «Verfügung der FAK.» |

Betrag für `child`/`education` kommt **nicht** von hier, sondern aus den Sätzen (B) [Q] TG FamZG §1a,
AHV 6.08. Der Schlüssel muss ein bestehendes `child` der Person sein (sonst 422).

| # | Eingabe (Kind geb. 4.5.2015) | Erwartet |
|---|---|---|
| 1 | `child` ab 1.1.2027 bis 31.5.2031 | gültig |
| 2 | `child` bis 30.6.2031 | 422 (nach dem 16. Geburtstag) |
| 3 | `education` ab 1.1.2027 | 422 (Kind 11 Jahre) |
| 4 | `difference` ohne `amount` | 422 |
| 5 | `none` ab 1.6.2027 | gültig, keine Zulage ab Juni |

### A.12 `bvg` – Beitrag Pensionskasse (nur Admin)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `employee` | CHF/Monat | ja | 0–5'000.00, 2 Nachkommastellen (genau wie in der Liste, **nicht** auf 0.05 runden) | «Anteil der Person je Monat laut Beitragsliste der Pensionskasse, z. B. 312.40.» |
| `employer` | CHF/Monat | ja | 0–10'000.00 | «Anteil der Firma je Monat laut Beitragsliste, z. B. 368.15.» |
| `provisional` | Bool | ja | – | «Vorläufig (Liste fehlt noch, z. B. Betrag 2026 übernommen) – die Aufgabe bleibt, bis der echte Betrag eingetragen ist, z. B. true.» |

Warnung (kein 422): `employer < employee` («Die Firma trägt mindestens die Hälfte, Art. 66 BVG –
gilt für alle zusammen, bitte prüfen») [G].

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | 312.40 / 368.15 / false | gültig |
| 2 | 0 / 0 / false | gültig (unter der Eintrittsschwelle) |
| 3 | 400.00 / 300.00 | gültig mit Warnung |
| 4 | −10 / 0 | 422 |

### A.13 `qst_tariff` – Quellensteuer-Tarif (nur Admin)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `code` | Text 3 | ja | Muster `^[ABCH][0-9][YN]$` (Durchlauf 1/2 nur die Tarife für Ansässige ohne Sonderfall; D, E, F, G, L–Q → 422 «nicht unterstützt» bzw. Anhalten) [Q] ESTV Recordformat | «Tarifcode laut Verfügung oder eigener Einstufung: Buchstabe, Anzahl Kinder, Kirche, z. B. A0N.» |
| `canton` | Kantonskürzel | ja | = Kanton der Gesellschaft (sonst Anhalten §5.2) | «Kanton, mit dem abgerechnet wird, z. B. TG.» |

**Stimmigkeit mit den Angaben** (Warnung beim Speichern, Anhalten im Lauf erst ab Durchlauf 2) [G] KS 45:
- `A`: ledig, geschieden, getrennt, verwitwet, aufgelöst – ohne Kind im Haushalt; `H`: dieselben **mit** Kind
  (Ziffer ≥ 1); `B`: verheiratet/eingetragen und `spouse.employed = false`; `C`: verheiratet/eingetragen und
  `spouse.employed = true`.
- Buchstabe 3 = `Y` genau dann, wenn `church.member = true`.
- Ziffer ≤ Anzahl `child` der Person [A] (welche Kinder zählen, entscheidet der Admin).

| # | Lage | Eingabe | Erwartet |
|---|---|---|---|
| 1 | ledig, keine Kinder, keine Kirche | `A0N`, TG | gültig |
| 2 | verheiratet, Ehegatte erwerbstätig, 2 Kinder, Kirche | `C2Y`, TG | gültig |
| 3 | ledig, keine Kirche | `A0Y` | gültig mit Warnung (Kirche) |
| 4 | – | `L0N` | 422 «Grenzgänger-Tarif nicht unterstützt» |
| 5 | – | `A10N` | 422 (Muster) |
| 6 | – | `A0N`, ZH (Gesellschaft TG) | gültig gespeichert; Lauf hält an (§5.2) |

### A.14 `sick_days_taken` – Krankheitstage bei Steiner (nur Admin, Übernahme)

| Feld | Typ | Pflicht | Prüfregel | Beschreibung |
|---|---|---|---|---|
| `days` | Dezimal | ja | 0–730, höchstens 2 Nachkommastellen (Kalendertage × Grad) | «Krankheitstage mit Lohnfortzahlung im laufenden Dienstjahr bei Steiner bis 31.12.2026, in Kalendertagen, halbe Arbeitsunfähigkeit zählt halb, z. B. 12.5.» |

`valid_from` = **1.1.2027** fest (anderes Datum → 422). Nur bei Personen mit `service_from` < 1.1.2027.

| # | Eingabe | Erwartet |
|---|---|---|
| 1 | 12.5, ab 1.1.2027 | gültig |
| 2 | 0, ab 1.1.2027 | gültig |
| 3 | 5, ab 1.2.2027 | 422 (`valid_from`) |
| 4 | 3.333 | 422 (2 Nachkommastellen) |

---

## B · Sätze der Gesellschaft (`domain/payroll.Rates`, `pay_rates.rates`)

Je Stichtag der **ganze** Satz. Prozente als Dezimal mit 2–3 Nachkommastellen (`5.30` = 5.30 %).
Bereich = Plausibilität (ausserhalb → 422 mit Satz). Beispielwerte 2027: **[Q]** = öffentlich geprüft,
**[Bsp]** = nur Beispiel, Wert kommt aus der Verfügung.

| Feld | Typ/Einheit | Bereich | Pflicht | Beschreibung für den Admin (mit Quelle) | Beispiel 2027 |
|---|---|---|---|---|---|
| `normal_weekly_minutes` | Minuten/Woche | 2'100–2'700 (35–45 h) | ja | «Normalarbeitszeit bei 100 % laut Arbeitsverträgen bzw. Personalreglement; Höchstarbeitszeit ArG 45 h.» | 2'550 (42.5 h) – Entscheid 2 |
| `ahv_employee_pct` | % | 4.00–7.00 | ja | «AHV/IV/EO-Anteil der Person – Merkblatt AHV 2.01, Ziffer 3.» | 5.30 [Q] |
| `ahv_employer_pct` | % | 4.00–7.00 | ja | «AHV/IV/EO-Anteil der Firma – Merkblatt AHV 2.01.» | 5.30 [Q] |
| `admin_cost_pct` | % der **gesamten** AHV/IV/EO-Beiträge (Person + Firma) | 0.00–5.00 | ja | «Verwaltungskosten aus der Beitragsverfügung der Ausgleichskasse (in Prozent der AHV/IV/EO-Beiträge, nicht des Lohns).» | 1.80 [Bsp] |
| `admin_cost_tiered` | Bool | – | ja | «Die Kasse staffelt die Verwaltungskosten nach der Lohnsumme (dann hält der Lauf an, §5.2).» | false [Bsp] |
| `alv_employee_pct` | % | 0.50–2.00 | ja | «ALV-Anteil der Person – Merkblatt AHV 2.08.» | 1.10 [Q] |
| `alv_employer_pct` | % | 0.50–2.00 | ja | «ALV-Anteil der Firma – Merkblatt AHV 2.08.» | 1.10 [Q] |
| `alv_ceiling_year` | CHF/Jahr | 100'000–250'000 | ja | «Höchster ALV-pflichtiger Jahreslohn je Arbeitsverhältnis – Merkblatt AHV 2.08; darüber keine ALV.» | 148'200 [Q] |
| `fak_pct` | % des AHV-Lohns | 0.00–4.00 | ja | «Beitrag an die Familienausgleichskasse (nur Firma) aus deren Verfügung.» | 1.60 [Bsp] |
| `uvg_bu_pct` | % (Firma) | 0.00–15.00 | ja | «Berufsunfall-Prämie aus der Prämienverfügung der Suva.» | 0.90 [Bsp] |
| `uvg_nbu_pct` | % (Person) | 0.00–5.00 | ja | «Nichtberufsunfall-Prämie aus der Prämienverfügung der Suva; zieht der Lohn der Person ab (Entscheid 7).» | 1.25 [Bsp] |
| `uvg_nbu_pct_female` | % | 0.00–5.00 | nein | «Nur wenn die Suva für Frauen einen eigenen NBU-Satz verfügt; leer = derselbe Satz.» | leer [Bsp] |
| `uvg_ceiling_year` | CHF/Jahr | 100'000–250'000 | ja | «Höchster versicherter Verdienst UVG – Suva.» | 148'200 [Q] |
| `allowance_child` | CHF/Monat | 200–500 | ja | «Kinderzulage im Kanton der Gesellschaft – Familienzulagengesetz TG / Merkblatt FAK.» | 215 [Q] |
| `allowance_education` | CHF/Monat | 250–600 | ja | «Ausbildungszulage – TG FamZG §1a.» | 280 [Q] |
| `allowance_min_wage_month` | CHF/Monat | 500–1'000 | ja | «Mindestlohn für den Anspruch auf Familienzulagen (halbe minimale AHV-Rente) – BSV/Merkblatt 6.08.» | 640 [Q] |
| `retiree_allowance_month` | CHF/Monat | 1'000–2'000 | ja | «AHV-Freibetrag für Personen über dem Referenzalter je Monat – Merkblatt AHV 2.01, Ziffer 15–17.» | 1'400 [Q] |
| `low_wage_year` | CHF/Jahr | 1'000–5'000 | ja | «Grenze geringfügiger Lohn je Arbeitsverhältnis – Merkblatt AHV 2.01, Ziffer 19 (darunter hält die Person an, §5.2).» | 2'500 [Q] |
| `bvg_entry_threshold_year` | CHF/Jahr | 15'000–35'000 | ja | «BVG-Eintrittsschwelle – nur für die Warnung «BVG-Betrag fehlt», BSV.» | 23'040 [Q] |
| `ahv_akonto_monthly` | Bool | – | ja | «Akonto monatlich laut Verfügung der Ausgleichskasse (bei Lohnsumme über 200'000 im Jahr), sonst vierteljährlich.» | true [Bsp] |
| `ahv_account_number` | Text ≤ 30 | – | ja | «Abrechnungsnummer bei der Ausgleichskasse, aus der Anschlussverfügung.» | «100.123» [Bsp] |
| `suva_customer_number` | Text ≤ 30 | – | ja | «Kundennummer der Suva, aus der Police.» | «1234-56789.0» [Bsp] |
| `pk_contract_number` | Text ≤ 30 | – | nein | «Vertragsnummer der Pensionskasse.» | [Bsp] |
| `qst_debtor_number` | Text | Muster `^CHE[0-9]{9}$` | ja, sobald eine QST-Person | «Abrechnungsnummer Quellensteuer (ID SSL) = UID ohne Satzzeichen, erteilt von der Steuerverwaltung TG – StP 122 Ziff. 4.2.» | CHE123456789 [Bsp] |
| `qst_commission_pct` | % der QST | 0.00–5.00 | ja, sobald eine QST-Person | «Bezugsprovision nach Einreichungsart: 2 % elektronisch, 1 % sonst – StP 122 Ziff. 6.5; was gilt, sagt die Steuerverwaltung TG.» | 2.00 oder 1.00 [Q] |
| `expense_rules_approved_on` | Date | ≤ heute | nein | «Datum der Genehmigung des Spesenreglements durch die Steuerverwaltung TG – nur dann sind Pauschalspesen möglich.» | leer [Bsp] |
| `expense_rules_document_id` | Dokument | – | ja, wenn Datum gesetzt | «Die Genehmigung als Dokument.» | – |

Regeln: `valid_from` = 1. eines Monats [A] (Sätze wechseln nie mitten im Monat). Fehlt für einen Monat ein
gültiger Satz → Person hält an. `ahv_employee_pct + ahv_employer_pct` ≠ 10.60 → Warnung (kein 422) [A].

---

## C · Anstellung (`time_contracts`, neue Spalten)

### C.1 Spalten

| Spalte | Prüfregel | Abhängigkeit | Beschreibung (am Feld) |
|---|---|---|---|
| `monthly_wage` | 2 Nachkommastellen, Vielfaches von 0.05; > 0 und ≤ 100'000 bei `weekly_minutes > 0`; **leer oder 0 beim Austritt** (`weekly_minutes = 0`). Warnung, wenn Lohn bei 100 % < 3'500 oder > 30'000 [A] | Pflicht für jeden neuen Vertrag mit Lohn (`contract_problem`) | «Effektiver Monatslohn brutto beim vereinbarten Pensum, ohne 13., z. B. 5'360.00.» |
| `function` | 1–80 Zeichen, nicht nur Leerzeichen | Pflicht mit Lohn | «Funktion laut Vertrag, z. B. Fahrzeugschlosser.» |
| `thirteenth` | Bool, Standard true | – | «Vertraglicher 13. Monatslohn (im Dezember, anteilig bei Ein- und Austritt).» |
| `no_overtime_surcharge` | Bool, Standard false | true nur, wenn der unterschriebene Vertrag es sagt (OR 321c Abs. 3 verlangt Schriftlichkeit) – die Vorgabe ins Verfassen trägt den Satz | «Zuschlag von 25 % auf Überstunden schriftlich ausgeschlossen (nicht für Überzeit nach ArG).» |
| `arg_group` | `industry` · `office` · `executive`; Pflicht mit Lohn | `executive` nur für eine höhere leitende Tätigkeit (ArG Art. 3 lit. d) | «Gruppe nach Arbeitsgesetz: industry = Werkstatt/Betrieb, office = Büro und technisches Personal, executive = höhere leitende Tätigkeit (ohne Überzeit), z. B. industry.» |
| `flat_expenses` | leer oder 0.05–5'000.00, Vielfaches von 0.05 | **nur, wenn an den Sätzen `expense_rules_approved_on` gesetzt ist** (sonst 422 «Pauschalspesen nur mit genehmigtem Spesenreglement»); verlangt `flat_expenses_kind` | «Pauschalspesen je Monat laut genehmigtem Spesenreglement, z. B. 150.00.» |
| `flat_expenses_kind` | `small` (Ziffer 13.2.1) · `car` (13.2.2) · `other` (13.2.3) | nur mit Betrag, mit Betrag Pflicht | «Art der Pauschale für den Lohnausweis: small = Klein- und Repräsentationsspesen, car = Auto, other = übrige (z. B. Homeoffice).» |
| `probation_months` | 0–3 (Ganzzahl); Standard **1** (Gesetz) | nur am **ersten** Vertrag eines Arbeitsverhältnisses (der mit `service_from`), an späteren leer; Übernahme **0** | «Probezeit in Monaten (Gesetz: 1, höchstens 3; 0 nur schriftlich vereinbart), z. B. 3.» |
| `notice_months` | leer oder 1–12 | gilt nach der Probezeit für **beide** Seiten (OR 335a); leer = Gesetz | «Schriftlich vereinbarte Kündigungsfrist in Monaten auf Monatsende, leer = Gesetz (1/2/3 Monate nach Dienstjahr), z. B. 2.» |
| `probation_notice_days` | leer oder 0–30 [A] | nur wenn `probation_months > 0`; leer = 7 | «Kündigungsfrist in der Probezeit in Tagen, leer = 7 Tage (Gesetz), z. B. 14.» |
| `service_from` | Datum ≤ `valid_from` | nur am ersten Vertrag; dort Pflicht; bei Übernahme = Eintritt bei Steiner | «Dienstjahre zählen ab – bei Übernahme der Eintritt bei Steiner, z. B. 1.6.2015.» |
| `ahv_allowance_waived` | Bool, Standard false | wirkt ab dem 1.1. des Jahres von `valid_from` bzw. ab dem Monat nach dem Referenzalter; gilt fort, bis ein Vertrag es ändert | «Verzicht auf den AHV-Freibetrag nach dem Referenzalter (Beiträge auf dem ganzen Lohn), z. B. false.» |
| `exit_kind` | `employee` · `company` · `mutual` · `fixed_end` · `death` | Pflicht genau dann, wenn `weekly_minutes = 0`; sonst leer | «Wie das Arbeitsverhältnis endet, z. B. employee (Kündigung durch die Person).» |
| `exit_reason` | ≤ 500 Zeichen, freiwillig | nur mit `exit_kind` | «Grund, freiwillig – erscheint nicht im Zeugnis.» |
| `replaces_id` | FK, eindeutig | nur innert 7 Tagen nach `created_at` und solange kein Monat mit dem Vertrag freigegeben ist | – |

### C.2 Abgeleitete Werte (Formeln, `N` = `normal_weekly_minutes` der Sätze am Stichtag)

**Pensum** = `weekly_minutes ÷ N × 100`, gezeigt auf 1 Nachkommastelle. Eingabe in % → `weekly_minutes =
round_half_up(% × N ÷ 100)` auf ganze Minuten; die gespeicherten Minuten sind die Wahrheit.
**Lohn bei 100 %** = `monthly_wage × N ÷ weekly_minutes`, gezeigt auf 0.05 gerundet (nur Anzeige).
**Stundensatz** = `monthly_wage × F ÷ (weekly_minutes ÷ 60 × 52)` mit F = 13 bei `thirteenth`, sonst 12;
nie gerundet gespeichert, auf der Abrechnung 4 Nachkommastellen, der Betrag erst wird auf 0.05 gerundet.

| # | Eingabe | weekly_minutes | Pensum | Lohn bei 100 % | Stundensatz |
|---|---|---|---|---|---|
| 1 | 100 %, 6'700.00, 13. ja | 2'550 | 100.0 % | 6'700.00 | 6'700 × 13 ÷ (42.5 × 52) = **39.4118** |
| 2 | 80 %, 5'360.00, 13. ja | 2'040 | 80.0 % | 6'700.00 | 5'360 × 13 ÷ (34 × 52) = **39.4118** |
| 3 | 50 %, 3'100.00, 13. **nein** | 1'275 | 50.0 % | 6'200.00 | 3'100 × 12 ÷ (21.25 × 52) = **33.6652** |
| 4 | 47 %, 2'900.00, 13. ja | 1'199 (1'198.5 aufgerundet) | 47.0 % (47.02) | 6'167.65 (6'167.6397) | 2'900 × 13 ÷ (19.9833 × 52) = **36.2802** |

**Dienstjahr an einem Tag D** = 1 + Anzahl voller Jahre von `service_from` bis D. Jahrestag = gleiches Datum;
`service_from` 29.2. → Jahrestag in Nicht-Schaltjahren der **1.3.** [A].

| # | service_from | Tag D | Dienstjahr |
|---|---|---|---|
| 1 | 1.6.2015 | 1.1.2027 | **12** (12. DJ vom 1.6.2026 bis 31.5.2027) |
| 2 | 1.3.2027 | 29.2.2028 | **1** |
| 3 | 1.3.2027 | 1.3.2028 | **2** |
| 4 | 29.2.2024 | 28.2.2027 | **3** (3. DJ ab 1.3.2026); am 1.3.2027 **4** |

**Ende der Probezeit** (Grundregel; Verlängerung um Krankheit/Unfall nach OR 335b Abs. 3 erst in 2b) =
Tag vor dem gleichen Datum `probation_months` Monate nach `service_from`; gibt es dieses Datum im Zielmonat
nicht, der letzte Tag des Zielmonats. Bei 0 Monaten: keine Probezeit.

| # | service_from | Monate | Ende |
|---|---|---|---|
| 1 | 1.3.2027 | 1 | **31.3.2027** |
| 2 | 15.1.2027 | 3 | **14.4.2027** |
| 3 | 31.1.2027 | 1 | **28.2.2027** (31.2. gibt es nicht) |
| 4 | 1.1.2027 (Übernahme) | 0 | keine Probezeit |

**Kündigungsfrist und frühester Austrittstag** bei Zugang der Kündigung am Tag Z [G] OR 335b/335c:
- **In der Probezeit** (Z ≤ Ende der Probezeit): Austritt = Z + (`probation_notice_days` oder 7) Tage, an
  jedem Wochentag – auch wenn das Ende nach der Probezeit liegt.
- **Danach**: Frist n Monate = `notice_months`, sonst nach dem Dienstjahr **am Tag Z** [A: Zugang massgebend]:
  1. DJ → 1, 2.–9. DJ → 2, ab 10. DJ → 3. Austritt = **letzter Tag des Monats (Monat von Z + n)**.
- Gesperrte Zeiten (OR 336c) erst in Durchlauf 3.

| # | Lage | Zugang Z | Frist | Frühester Austritt |
|---|---|---|---|---|
| 1 | Eintritt 1.3.2027, Probezeit 1 Mt, Gesetz | 10.3.2027 | 7 Tage | **17.3.2027** |
| 2 | Eintritt 1.3.2027, nach Probezeit, Gesetz (1. DJ) | 15.6.2027 | 1 Monat | **31.7.2027** |
| 3 | Übernahme, service_from 1.6.2015 (12. DJ), Gesetz | 20.1.2027 | 3 Monate | **30.4.2027** |
| 4 | Eintritt 1.3.2027, `notice_months = 2` | 31.5.2027 | 2 Monate | **31.7.2027** |
| 5 | service_from 1.6.2025, Gesetz, Zugang im 1. DJ | 31.5.2026 | 1 Monat | **30.6.2026** (Zugang im 1. DJ zählt) [A] |

---

## D · Wohnkanton (Entscheid Bauleitung 14.12.2026, ersetzt «PLZ → Kanton»)

Gemessen: die PLZ allein ist für 24 Paare mit TG-Bezug mehrdeutig (8355 Aadorf TG/ZH, 9220 Bischofszell
TG/SG, 9500 Wil SG/TG …). Eine PLZ-Tabelle im Repo löst das nicht und bringt eine Lizenzfrage. **Einfacher
und genauer:** die Anschrift kennt ihren Kanton schon – `addresses.region`, gesetzt von der Adress-Suche
(Google Places `administrative_area_level_1`, Kantonskürzel).

| Punkt | Soll |
|---|---|
| Quelle | `region` der **privaten Standardanschrift** der Person (Adressbuch), Land CH. Keine eigene Tabelle, kein `domain/swiss_zip`. |
| Gültig | genau eines der 26 Kantonskürzel (AG AI AR BE BL BS FR GE GL GR JU LU NE NW OW SG SH SO SZ TG TI UR VD VS ZG ZH), Gross-/Kleinschreibung egal. |
| Wer braucht ihn | **nur eine Person mit Quellensteuer** (Tarif der QST-Datei des Kantons). Für alle anderen ist er nie ein Halt. |
| Fehlt / ungültig | Person mit QST hält an (§5.2): «Wohnkanton fehlt – private Anschrift über die Suche wählen» bzw. «… liegt im Ausland» (Land ≠ CH → Grenzgänger, nicht gebaut: Halt). |
| Testfälle | region «TG» → TG · «tg» → TG · leer + QST → Halt · leer ohne QST → kein Halt · «Bayern»/Land DE + QST → Halt · keine private Standardanschrift + QST → Halt |
