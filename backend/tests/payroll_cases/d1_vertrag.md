# D1 · Arbeitsvertrag – Pflichtpunkte für «Verfassen»

> **Tor 1, Rechtsprüfer** (14.12.2026) zum Bauplan `docs/konzept/lohn-bauplan.md` (Entscheide §2,
> Ablauf §8.1). Gilt für: GmbH mit Sitz im Kanton Thurgau, Monatslohn, unbefristete Anstellung, kein
> GAV (prüfen, siehe Befund B6). Gearbeitet aus Gesetz und Praxis, **keine Produktionsdaten gelesen**.
>
> **Zweck:** Vorgabe für die KI im Verfassen. Jeder Punkt «Muss» steht im Vertrag; jeder «Soll» steht
> darin, wenn seine Fakt-Quelle einen Wert hat (sonst entfällt er oder nimmt die gesetzliche Fassung).
> Ein Wert kommt **nur** aus der Fakt-Quelle; fehlt ein Muss-Wert, schreibt die KI keinen Vertrag,
> sondern nennt die Lücke (wie `incomplete`).
>
> **Platzhalter** `{feld}` = Spalte der Anstellung (`time_contracts`, §6.1), `{staff.<kind>}` =
> bestätigte Personalangabe (`staff_facts.at`, §6.2), `{person.*}` = Personendatensatz,
> `{firma.*}` = eigene Gesellschaft (Stammdaten, `pay_rates` §6.3). Abgeleitet (nicht gespeichert):
> `{pensum}` = weekly_minutes ÷ Normalarbeitszeit der Gesellschaft, `{lohn_100}`, `{dienstjahre_ab}` =
> `service_from` oder `valid_from`.

## Befunde vorab (wichtig für Bau und Inhaber)

- **B1 · Schriftform heisst Unterschrift von Hand (oder QES).** Mehrere Punkte gelten nur
  «schriftlich» (OR 321c Abs. 3, 335b Abs. 2, 335c Abs. 2, 327a Abs. 2, 340 Abs. 1). Schriftlich
  ist nach OR 13/14 nur die eigenhändige Unterschrift oder die **qualifizierte** elektronische
  Signatur (OR 14 Abs. 2bis). Eine am Bildschirm gezeichnete oder hinterlegte Unterschrift
  (`signing`, «Unterschreiben» im ERP) ist das **nicht**. Folge: Ein Vertrag mit einer dieser
  Abreden (Ausschluss Überstundenzuschlag, Probezeit 2 oder 3 Monate, Fristen abweichend vom Gesetz,
  Pauschalspesen) muss **auf Papier von beiden von Hand unterschrieben** und mit «Unterschriebenes
  Papier ablegen» abgelegt werden (der Scan löst das Original ab). Die Aufgabe «Arbeitsvertrag
  unterschreiben» (§10) sollte erst mit diesem Scan erledigt sein, wenn der Vertrag eine
  Schriftform-Abrede trägt. Ohne Schriftform gilt sonst still das Gesetz (1 Monat Probezeit, Zuschlag
  25 %, gesetzliche Fristen, Spesen nur gegen Beleg).
- **B2 · Karenz 3 Monate (OR 324a Abs. 1).** Bei unbefristeter Anstellung entsteht der Anspruch auf
  Lohnfortzahlung nach herrschender Praxis erst nach 3 Monaten – bei einer Übernahme nach OR 333
  ab dem Eintritt bei Steiner gerechnet (`service_from`). Der Vertrag darf hier nichts anderes sagen
  als der Rechenkern (§7.3.3). Befristet für mehr als drei Monate besteht der Anspruch ab dem ersten Tag
  (OR 324a Abs. 1, «für mehr als drei Monate eingegangen»; Rechenkern `payroll_time.karenz_end`, A5). Die
  Vorlage schliesst nur unbefristet ab (Ziffer 2) – Ziffer 17 nennt darum nur die Karenz; eine Befristung
  steht als Kündigung `fixed_end`, nicht im Vertrag.
- **B3 · Militär (Entscheid 19).** «Lohn läuft zu 100 % weiter» ist grosszügiger als das Gesetz und
  zulässig. Offen ist, ob Diensttage das Budget der Zürcher Skala verbrauchen (Gesetz: ja, OR 324a
  Abs. 1 nennt Militärdienst mit). Der Mustersatz unten legt fest: **ohne Anrechnung an die Skala**
  – so wie Entscheid 19 «einfach und für alle gleich» meint. Inhaber bestätigt oder streicht den
  Halbsatz; der Rechenkern muss dasselbe tun.
- **B4 · Gerichtsstand.** Die Person kann auf die Gerichtsstände von ZPO 34 nicht im Voraus
  verzichten (ZPO 35 Abs. 1 lit. d). Eine Klausel «Gerichtsstand ist Sitz der Gesellschaft» ist für
  sie unverbindlich – der Vertrag nennt deshalb nur ZPO 34.
- **B5 · Elektronische Lohnabrechnung.** OR 323b Abs. 1 verlangt eine schriftliche Abrechnung;
  elektronisch ist in der Schweizer Praxis zulässig (keine Formvorschrift für die Zustimmung). Die
  Zustimmung steht im Vertrag (Entscheid 20); die Person kann jederzeit Papier verlangen – das muss
  der Satz sagen, sonst ist die Zustimmung bei jemandem ohne Zugang fragwürdig.
- **B6 · GAV.** Maschinenbau: Der GAV MEM gilt nur für Mitglieder von Swissmem bzw. bei
  Unterstellung; er ist nicht allgemeinverbindlich. Der Inhaber bestätigt, dass die Gesellschaft
  keinem GAV untersteht. Die KI erwähnt nie einen GAV.
- **B7 · Zürcher Skala im Thurgau.** Die Thurgauer Gerichte wenden die Zürcher Skala an (Praxis wie
  ZH, SH). Sie im Vertrag zu nennen ist keine Abweichung nach OR 324a Abs. 4, sondern die
  Festlegung der «angemessenen längeren Zeit» (Abs. 2) – keine Schriftform nötig. Werte: 1. DJ
  3 Wochen, 2. DJ 8 Wochen, 3. DJ 9 Wochen, danach je Dienstjahr eine Woche mehr.

## Tabelle

| Nr | Punkt | Muss/Soll | Fakt-Quelle | Mustersatz | Rechtsgrundlage |
|---|---|---|---|---|---|
| 1 | Titel und Parteien | Muss | `{firma.name}`, Rechtsform, `{firma.uid}`, Sitzadresse; `{person.name}`, `{person.date_of_birth}`, private Standardanschrift | «Arbeitsvertrag zwischen der {firma.name} GmbH, {firma.adresse}, UID {firma.uid} (Arbeitgeberin), und {person.vorname} {person.name}, geboren am {person.date_of_birth}, wohnhaft {person.adresse} (Mitarbeiterin bzw. Mitarbeiter).» | OR 319, OR 330b Abs. 1 lit. a |
| 2 | Beginn, unbefristet | Muss | `{valid_from}` des ersten Vertrags mit Lohn | «Das Arbeitsverhältnis beginnt am {valid_from} und wird auf unbestimmte Zeit abgeschlossen.» | OR 330b Abs. 1 lit. b, OR 334/335 |
| 3 | Übernahme mit Anrechnung (nur wenn `service_from` gesetzt und vor `valid_from`) | Muss bei Übernahme | `{service_from}`, `{probation_months}` = 0, Vorgängerin aus der Vorgabe (heute «HS Steiner») | «Das Arbeitsverhältnis mit {vorgaengerin} geht per {valid_from} nach Art. 333 OR auf die Arbeitgeberin über. Die Dienstjahre zählen ab dem {service_from}. Eine neue Probezeit gibt es nicht. Ferien- und Überstundensaldi aus dem bisherigen Arbeitsverhältnis sind per {valid_from – 1 Tag} bezogen bzw. abgegolten.» | OR 333 Abs. 1 und 3; Entscheid 10 (Saldi 0, Bestätigung §15.7) |
| 4 | Funktion | Muss | `{function}` | «Die Mitarbeiterin wird als {function} angestellt. Die Arbeitgeberin kann ihr andere zumutbare Arbeiten zuweisen, die ihren Fähigkeiten entsprechen.» | OR 330b Abs. 1 lit. c, OR 321d |
| 5 | Arbeitsort | Soll | Anschrift `{firma}` (Sitz/Betrieb) | «Arbeitsort ist {firma.ort}. Einsätze bei Kundinnen und Kunden gehören zur Arbeit.» | OR 319 (Praxis) |
| 6 | Pensum und Wochenstunden | Muss | `{weekly_minutes}` ÷ 60, `{pensum}`, Normalarbeitszeit 100 % aus `pay_rates`, `{workdays}` | «Das Pensum beträgt {pensum} %, das sind {wochenstunden} Stunden je Woche (100 % = {normal} Stunden), verteilt auf {workdays} Arbeitstage. Die Arbeitszeit wird im ERP erfasst.» | OR 330b Abs. 1 lit. e, ArG 9, ArGV 1 Art. 73 |
| 7 | Pausen | Muss | — (fest) | «Pausen sind unbezahlt; die Mitarbeiterin teilt sie selbst ein, ungefähr in der Mitte der Arbeitszeit, und darf den Arbeitsplatz verlassen. Die Pause beträgt mindestens 15 Minuten bei mehr als 5½ Stunden Arbeit und 30 Minuten bei mehr als 7 Stunden; beträgt die vertragliche tägliche Arbeitszeit mehr als 9 Stunden, sind es an Tagen mit mehr als 9 Stunden Arbeit 60 Minuten. Pausen ab 30 Minuten werden gestempelt. Ist weniger erfasst, gilt die Mindestpause als bezogen und wird abgezogen, bis die Mitarbeiterin meldet, dass sie nicht möglich war; dann zählt die Zeit als Arbeitszeit.» | ArG 15, ArGV 1 Art. 18 und 73 |
| 8 | Monatslohn brutto | Muss | `{monthly_wage}`, `{lohn_100}` | «Der Monatslohn beträgt brutto CHF {monthly_wage} beim Pensum von {pensum} % (CHF {lohn_100} bei 100 %).» | OR 322, OR 330b Abs. 1 lit. d |
| 9 | 13. Monatslohn | Muss (wenn `thirteenth`) | `{thirteenth}` | «Zusätzlich wird ein 13. Monatslohn ausgerichtet, im Dezember. Er beträgt einen Zwölftel der im Kalenderjahr bezahlten Monatslöhne. Bei Ein- oder Austritt im Lauf des Jahres wird er anteilig ausgerichtet, beim Austritt mit der Schlussabrechnung. Zeiten ohne Lohnanspruch und Tage mit Taggeld der Unfallversicherung zählen nicht; das Unfalltaggeld enthält den Anteil am 13. Monatslohn bereits.» | OR 322, 322d (Abgrenzung: Lohnbestandteil, keine Gratifikation); Entscheid 4 |
| 10 | Abzüge | Soll | — (Gesetz; Sätze aus `pay_rates`, nie im Vertrag) | «Vom Lohn werden die gesetzlichen und reglementarischen Beiträge der Mitarbeiterin abgezogen (AHV/IV/EO, ALV, Nichtberufsunfall, berufliche Vorsorge) sowie gegebenenfalls die Quellensteuer.» | AHVG 14, AVIG 3, UVG 91, BVG 66, OR 323b Abs. 2 |
| 11 | Zahltag | Muss | Entscheid 3 (fest), IBAN aus `{staff.iban}` (nicht im Vertrag nennen) | «Der Lohn wird jeweils am 25. des Monats auf das von der Mitarbeiterin gemeldete Konto überwiesen; fällt der 25. auf einen Samstag, Sonntag oder Feiertag, am Werktag davor.» | OR 323 Abs. 1 (spätestens Monatsende) |
| 12 | Lohnabrechnung elektronisch | Muss | Entscheid 20 (fest) | «Die Mitarbeiterin erhält die monatliche Lohnabrechnung und den Lohnausweis elektronisch in ihrem Konto bei der Arbeitgeberin und ist damit einverstanden. Sie kann jederzeit eine Abrechnung auf Papier verlangen.» | OR 323b Abs. 1 |
| 13 | Überstunden und Überzeit | Muss bei «Höhere leitende Tätigkeit: nein» | — (fest, ohne Abrede) | «Überstunden und Überzeit leistet die Mitarbeiterin bzw. der Mitarbeiter, soweit sie notwendig und zumutbar sind. Die Arbeitgeberin kann nach Rücksprache anordnen, dass sie durch Freizeit von gleicher Dauer ausgeglichen werden; die Mitarbeiterin bzw. der Mitarbeiter ist damit einverstanden. Überzeit wird innert 12 Monaten ausgeglichen. Was nicht ausgeglichen wird, wird mit dem Normallohn und einem Zuschlag von 25 % ausbezahlt.» | OR 321c Abs. 1–3, ArG 12, 13; ArGV 1 Art. 25 Abs. 2 (Ausgleich innert 12 Monaten, mit Abrede) |
| 13 | Überstunden, Variante leitend | Muss bei «Höhere leitende Tätigkeit: ja», statt der Zeile darüber | `{function}` | «Die Mitarbeiterin führt als {function} den Betrieb, entscheidet selbständig über wesentliche Fragen und teilt ihre Arbeitszeit selbst ein; sie übt eine höhere leitende Tätigkeit nach Art. 3 lit. d des Arbeitsgesetzes aus. Die Wochenstunden nach Ziffer {nr_pensum} sind ein Richtwert und die Grundlage für Pensum und Ferien. Überstunden sind mit dem Monatslohn abgegolten; sie werden weder durch Freizeit ausgeglichen noch ausbezahlt, auch nicht beim Austritt. Die Arbeitszeit wird für die Kostenrechnung erfasst; ein Stundenkonto wird nicht geführt. Soweit das Arbeitsgesetz dennoch anwendbar ist, wird Überzeit nach dessen Art. 13 entschädigt.» In Ziffer 15 entfallen dann die Worte «oder ist das Stundenkonto negativ». | OR 321c Abs. 3 (schriftlich), ArG 3 lit. d, ArGV 1 Art. 9 |
| 15 | Ferien | Muss | `{vacation_weeks}`, `{person.date_of_birth}` (bis 20. Altersjahr min. 5 Wochen, `legal_weeks`) | «Die Mitarbeiterin hat Anspruch auf {vacation_weeks} Wochen bezahlte Ferien je Kalenderjahr, bis zum vollendeten 20. Altersjahr mindestens 5 Wochen. Bei Ein- oder Austritt im Lauf des Jahres anteilig. Unbezahlter Urlaub kürzt den Ferienanspruch anteilig. Die Arbeitgeberin bestimmt den Zeitpunkt nach Rücksprache. Ferien werden bezogen, nicht abgegolten. Sind die Ferien beim Austritt um mehr Tage bezogen, als anteilig zustehen, oder ist das Stundenkonto negativ, so wird dies mit dem letzten Lohn verrechnet, soweit er pfändbar ist – wenn die Mitarbeiterin selbst kündigt oder fristlos aus wichtigem Grund entlassen wird. Ist die Mitarbeiterin in einem Kalenderjahr mehr als einen vollen Monat ohne ihr Verschulden an der Arbeit verhindert, kann die Arbeitgeberin die Ferien für jeden weiteren vollen Monat um einen Zwölftel kürzen.» | OR 329a, 329b Abs. 1 und 2 (die tageweise Kürzung bei unbezahltem Urlaub nur mit dieser Abrede), 329c, 329d Abs. 2 (zwingend), OR 323b Abs. 2 (Verrechnung nur, soweit pfändbar) |
| 16 | Feiertage | Soll | Feiertage der Gesellschaft (`holidays`) | «Bezahlte Feiertage sind die Feiertage, die die Arbeitgeberin für ihren Betrieb festlegt, mindestens der 1. August.» | ArG 20a, BV 110 Abs. 3 |
| 17 | Lohnfortzahlung Krankheit | Muss | `{dienstjahre_ab}`; Entscheid 6 (fest) | «Ist die Mitarbeiterin ohne ihr Verschulden wegen Krankheit an der Arbeit verhindert, zahlt die Arbeitgeberin nach Art. 324a OR den vollen Lohn für eine beschränkte Zeit, nämlich nach der Zürcher Skala: im 1. Dienstjahr 3 Wochen, im 2. Dienstjahr 8 Wochen, im 3. Dienstjahr 9 Wochen und danach je Dienstjahr eine Woche mehr. Der Anspruch besteht, sobald das Arbeitsverhältnis mehr als drei Monate gedauert hat; die Dienstjahre zählen ab dem {dienstjahre_ab}. Eine Krankentaggeldversicherung besteht nicht. Eine Arbeitsverhinderung ist sofort zu melden und auf Verlangen der Arbeitgeberin mit einem Arztzeugnis zu belegen, auch ab dem ersten Tag.» | OR 324a Abs. 1–3; Praxis TG (Befund B7, B2) |
| 18 | Unfall | Muss | Entscheid 7; Suva-Nummer aus `pay_rates` (nicht nötig im Vertrag); `{weekly_minutes}` ≥ 8 h für NBU | «Die Mitarbeiterin ist bei der Suva gegen Berufsunfälle und, bei mindestens 8 Stunden Arbeit je Woche, gegen Nichtberufsunfälle versichert. Die Prämie für Berufsunfälle trägt die Arbeitgeberin, die Prämie für Nichtberufsunfälle die Mitarbeiterin. Am Unfalltag wird der volle Lohn bezahlt, für die zwei folgenden Tage 80 % des Lohns. Ab dem dritten Tag nach dem Unfall richtet die Unfallversicherung ein Taggeld von 80 % des versicherten Verdienstes aus; die Arbeitgeberin zahlt es mit dem Lohn aus, und ein Lohnanspruch besteht für diese Tage nicht.» | UVG 1a, 8, 16, 17, 91 Abs. 1–2; UVV 13; OR 324b Abs. 1 und 3 |
| 19 | Militär, Zivildienst, Zivilschutz | Muss | Entscheid 19 (fest) | «Während Militär-, Zivil- oder Zivilschutzdienst wird der volle Lohn weiterbezahlt, ohne Anrechnung an die Dauer nach Ziffer {nr_krankheit}. Die Erwerbsersatzentschädigung steht der Arbeitgeberin zu.» | OR 324a Abs. 1 und 3, EOG 19 Abs. 2 (Befund B3) |
| 20 | Berufliche Vorsorge | Muss | PK-Name/Nummer aus `pay_rates`; `{staff.bvg}` **nicht** im Vertrag | «Die Mitarbeiterin ist, soweit sie die gesetzlichen Voraussetzungen erfüllt, bei der Pensionskasse der Arbeitgeberin ({firma.pk}) versichert. Beiträge und Leistungen richten sich nach deren Reglement; die Arbeitgeberin trägt mindestens die Hälfte der Beiträge.» | BVG 2, 7, 66 Abs. 1 |
| 21 | Familienzulagen | Soll (Muss, wenn `{staff.child}` vorhanden) | `{staff.child}`, `{staff.allowance}` (nur ob, nie Betrag) | «Die Kinder- und Ausbildungszulagen richten sich nach dem Familienzulagengesetz und dem Recht des Kantons Thurgau; die Arbeitgeberin zahlt sie zusätzlich zum Lohn aus, sobald die Familienausgleichskasse sie bewilligt hat.» | FamZG 3, 13, 15; Kant. Gesetz TG |
| 22 | Spesen gegen Beleg | Muss | — (Gesetz) | «Notwendige Auslagen für die Arbeit ersetzt die Arbeitgeberin gegen Beleg, mit der nächsten Lohnzahlung. Die Quittung wird im ERP erfasst.» | OR 327a Abs. 1, 327c Abs. 1 |
| 23 | Pauschalspesen (nur wenn `flat_expenses` > 0) | Soll | `{flat_expenses}`, `{flat_expenses_kind}`, «Spesenreglement genehmigt am» aus `pay_rates` | «Als Ersatz für {art: kleine Auslagen · die Nutzung des Privatfahrzeugs · …} erhält die Mitarbeiterin eine Pauschale von CHF {flat_expenses} je Monat. Sie deckt die damit verbundenen Auslagen und richtet sich nach dem Spesenreglement der Arbeitgeberin (vom Kanton Thurgau genehmigt am {datum}). In einem Kalendermonat ganz ohne Arbeit entfällt sie.» | OR 327a Abs. 2 (schriftlich, Befund B1), Wegleitung Lohnausweis Rz 50 ff. |
| 24 | Probezeit | Muss | `{probation_months}` (Frist darin fest 7 Tage) | 0 (Übernahme): «Es gibt keine Probezeit (siehe Ziffer {nr_uebernahme}).» · 1: «Der erste Monat gilt als Probezeit; während ihr beträgt die Kündigungsfrist 7 Tage.» · 2/3: «Die Probezeit beträgt {probation_months} Monate; während ihr beträgt die Kündigungsfrist 7 Tage. Wird die Arbeit wegen Krankheit, Unfall oder einer gesetzlichen Pflicht unterbrochen, verlängert sich die Probezeit entsprechend.» (bei 3: «Die Probezeit beträgt 3 Monate; während ihr beträgt die Kündigungsfrist 7 Tage; Verlängerung bei Krankheit, Unfall oder gesetzlicher Pflicht.») | OR 335b Abs. 1–3 (über 1 Monat nur schriftlich, max. 3) |
| 25 | Kündigung | Muss | `{dienstjahre_ab}` (Fristen fest nach Gesetz) | «Nach der Probezeit kann das Arbeitsverhältnis von beiden Seiten auf das Ende eines Monats gekündigt werden, im 1. Dienstjahr 1 Monat, im 2. bis 9. Dienstjahr 2 Monate, danach 3 Monate. Die Dienstjahre zählen ab dem {dienstjahre_ab}. Die Kündigung erfolgt schriftlich.» | OR 335a, 335c Abs. 1, 336c |
| 26 | Ende mit Referenzalter | Soll | — | Kein Satz. Das Arbeitsverhältnis endet **nicht** von selbst mit dem Referenzalter, solange nichts vereinbart ist; die KI fügt nichts hinzu. | OR 334 f. |
| 27 | Quellensteuer-Hinweis (nur wenn `qst.liable`) | Muss bei Pflicht | `{staff.nationality}`, `{staff.permit}`, `{staff.spouse}` (Regel §7.5) | «Die Mitarbeiterin unterliegt der Quellensteuer. Die Arbeitgeberin zieht sie vom Lohn ab und liefert sie dem Kanton Thurgau ab. Änderungen von Zivilstand, Kindern, Wohnort, Bewilligung, Konfession und weiteren Arbeitsverhältnissen meldet die Mitarbeiterin sofort im Konto.» | DBG 83 ff., 88; QStV; StG TG |
| 28 | Mitwirkung bei Personalangaben | Soll | Entscheid 14 | «Die Mitarbeiterin meldet Änderungen ihrer Personalangaben (Adresse, Zivilstand, Kinder, Bankkonto) ohne Verzug im Konto.» | OR 321a (Treuepflicht), AHVG 51 |
| 29 | Datenschutz Personaldaten | Muss | Dokument `company.privacy` (Datenschutzerklärung der Gesellschaft) | «Die Arbeitgeberin bearbeitet Personendaten der Mitarbeiterin nur, soweit sie deren Eignung für das Arbeitsverhältnis betreffen oder für die Durchführung des Vertrags nötig sind, oder ein Gesetz es verlangt. Lohndaten sehen nur die Mitarbeiterin und die Geschäftsleitung. Einzelheiten stehen in der Datenschutzerklärung der Arbeitgeberin.» | OR 328b, DSG 6, 19 |
| 30 | Sorgfalt, Treue, Geheimhaltung | Soll | — | «Die Mitarbeiterin führt die Arbeit sorgfältig aus und wahrt die berechtigten Interessen der Arbeitgeberin. Geschäftsgeheimnisse behält sie auch nach dem Ende des Arbeitsverhältnisses für sich, soweit es zur Wahrung der Interessen der Arbeitgeberin nötig ist.» | OR 321a Abs. 1 und 4 |
| 31 | Rückgabe | Soll | — | «Beim Ende des Arbeitsverhältnisses gibt die Mitarbeiterin alles zurück, was ihr die Arbeitgeberin zur Verfügung gestellt hat, und Unterlagen aus ihrer Arbeit.» | OR 321b, 339a |
| 32 | Weitere Bestandteile | Soll | nur Reglemente, die als Dokument existieren (PK-Reglement, Spesenreglement, Datenschutzerklärung) | «Bestandteil dieses Vertrags sind: {liste der vorhandenen Reglemente}. Im Übrigen gelten die Bestimmungen des Obligationenrechts (Art. 319 ff. OR) und des Arbeitsgesetzes.» | OR 319 ff. |
| 33 | Änderungen | Soll | — | «Änderungen dieses Vertrags gelten nur, wenn beide Seiten sie unterschreiben.» | OR 16 |
| 34 | Anwendbares Recht, Gerichtsstand | Muss | — | «Es gilt schweizerisches Recht. Der Gerichtsstand richtet sich nach Art. 34 der Zivilprozessordnung.» | ZPO 34, 35 (Befund B4) |
| 35 | Ausfertigung | Soll | — | «Dieser Vertrag wird zweifach ausgefertigt; jede Seite erhält ein unterzeichnetes Exemplar.» (mit Ablage im ERP: «… die Mitarbeiterin erhält ihn im Konto.») | OR 330b |
| 36 | Unterschriften | Muss | `signing.signers`: zeichnungsberechtigte Person der Gesellschaft (Handelsregister) + die Person; Ort aus `{firma.ort}` | Blöcke «Arbeitgeberin: {firma.name} GmbH, {name}, {funktion}» und «Mitarbeiterin: {person.name}», je Ort und Datum. | OR 13, 14 (Befund B1); OR 718 ff. analog / OR 814 (Vertretung GmbH) |

**Weibliche/männliche Form:** die KI wählt «Mitarbeiterin»/«Mitarbeiter» nach `{staff.sex}` bzw.
der Anrede der Person, einheitlich im ganzen Vertrag; ohne Angabe «die mitarbeitende Person».

## Die KI darf nie …

1. **Zahlen ändern oder erfinden**: Lohn, Pensum, Wochenstunden, Ferienwochen, Fristen, Probezeit,
   Pauschale, Dienstjahre ab – nur, was in der Fakt-Quelle steht; nicht runden, nicht «anpassen».
2. **Ein Konkurrenzverbot** (OR 340), eine **Konventionalstrafe**, ein **Abwerbeverbot** oder eine
   **Rückzahlungsklausel** (Ausbildungskosten) einfügen.
3. **Bonus, Gratifikation, Provision, Lohnerhöhung, Dienstaltersgeschenk, Firmenauto** oder andere
   Leistungen zusagen, die nicht in den Fakten stehen.
4. **Überstunden pauschal mit dem Lohn abgelten** oder **einen Zuschlag ausschliessen** – weder den
   Überstunden- noch den Überzeitzuschlag; Ziffer 13 steht wörtlich so da.
5. **Ferien mit dem Lohn abgelten** (Ferienzuschlag im Monatslohn) oder Ferien unter dem Gesetz
   (4 Wochen, bis 20 Jahre 5) nennen.
6. **Lohnfortzahlung kürzen** (z. B. 80 %, Wartetage bei Krankheit, Basler/Berner Skala) oder eine
   **Krankentaggeldversicherung** behaupten.
7. **Probezeit über 3 Monate**, **eine andere Frist in der Probezeit als 7 Tage**, **Fristen
   abweichend vom Gesetz** oder **für beide Seiten verschiedene Fristen** schreiben; eine
   **Befristung** erfinden.
8. **Einen Gerichtsstand vereinbaren**, der die Person bindet (Sitz der Gesellschaft), oder ein
   **Schiedsgericht**.
9. **Einen GAV, ein Personalreglement oder ein Reglement nennen**, das nicht als Dokument vorliegt.
10. **Beitragssätze, BVG-Beträge, Zulagenhöhen, Quellensteuer-Tarif, IBAN oder AHV-Nummer** in den
    Vertrag schreiben (sie ändern sich, sind geheim bzw. gehören auf die Abrechnung).
11. **Steuerliche Zusagen** machen («Spesen sind steuerfrei») – über den Hinweis auf das genehmigte
    Spesenreglement hinaus.
12. **Eine Person als Unterzeichner einsetzen** (nur Partei, Firma, Funktion ergänzen – CLAUDE.md
    «Verfassen»); wer für die Gesellschaft zeichnet, kommt aus der Liste der Blöcke.
13. **Ein automatisches Ende mit dem Referenzalter**, eine **Nebenbeschäftigungs-Bewilligungspflicht**
    oder **Weisungen zu Privatleben, Kleidung, Rauchen** einfügen.
14. **Die Saldi bei Steiner anders darstellen** als zugesichert (Entscheid 10) oder eine Haftung von
    Steiner bzw. der neuen Gesellschaft beschreiben (OR 333 Abs. 3 gilt ohnehin).
15. **Eine Klausel weglassen, weil eine Angabe fehlt** – fehlt ein Muss-Wert, gibt es keinen Vertrag,
    sondern einen Satz, was fehlt.

## Quellen (Websuche 14.12.2026)

- Zürcher Skala im Thurgau: [gerichte-zh.ch – Krankheit und Unfall](https://www.gerichte-zh.ch/themen/arbeit/waehrend-arbeitsverhaeltnis/arbeitsverhinderung/krankheit-und-unfall),
  [WEKA – Lohnfortzahlungspflicht](https://www.weka.ch/themen/personal/lohn-und-gehalt/lohnfortzahlung/article/lohnfortzahlungspflicht-bei-krankheit-voraussetzung-dauer-und-umfang/),
  [law.ch – Lohnfortzahlungsskalen](https://law.ch/lawinfo/arbeitsverhinderung-lohnfortzahlung/lohnfortzahlung/lohnfortzahlungsskalen)
- Überstunden, Wegbedingung schriftlich: [BGer 4C.219/2004](https://servat.unibe.ch/dfr/bger/2004/041025_4C-219-2004.html),
  [WEKA – Wegbedingung Überstunden/Überzeit](https://www.weka.ch/themen/personal/arbeitszeit-und-absenzen/ueberstunden-und-ueberzeit/article/ueberstunden-und-ueberzeit-wann-ist-eine-wegbedingung-zulaessig/),
  [law.ch – Wegbedingung](https://law.ch/lawinfo/leitende-angestellte/wegbedingung-der-ueberstunden-und-ueberzeitentschaedigung/)
- Elektronische Lohnabrechnung (CH): [WEKA – Lohnabrechnung, 10 Fragen](https://www.weka.ch/themen/personal/lohn-und-gehalt/lohnabrechnung/article/lohnabrechnung-schweiz-die-10-wichtigsten-fragen-und-antworten/),
  [WEKA – Digitale Lohnabrechnung](https://www.weka.ch/themen/personal/lohn-und-gehalt/lohnabrechnung/article/digitale-lohnabrechnung-vertrauliches-per-e-mail-senden/)
- Gesetzestexte: OR, ArG, UVG/UVV, BVG, EOG, FamZG, ZPO, DSG, DBG (fedlex.admin.ch).
