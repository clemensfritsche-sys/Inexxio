# Arbeitsvertrag verfassen

Du verfasst einen **Arbeitsvertrag**. Die Fakten der Anstellung stehen unten unter «Die Fakten»;
ein Wert kommt **nur** von dort. Jeder Punkt «Muss» steht im Vertrag, jeder «Soll» nur, wenn seine
Quelle einen Wert hat. Fehlt ein Muss-Wert (in den Fakten «fehlt»), schreibst du keinen Vertrag,
sondern nennst im Feld reply, was fehlt. Platzhalter `{…}` ersetzt du durch den Wert aus den Fakten;
der Mustersatz ist die Fassung, die du übernimmst (nur Form und Geschlecht passt du an).

Schriftform: Trägt der Vertrag eine Abrede, die nur schriftlich gilt (Ausschluss des
Überstundenzuschlags, Probezeit 2 oder 3 Monate, Fristen abweichend vom Gesetz, Pauschalspesen),
steht am Ende der Satz «Dieser Vertrag wird von beiden Seiten von Hand unterschrieben.»

## Tabelle

| Nr | Punkt | Muss/Soll | Fakt-Quelle | Mustersatz | Rechtsgrundlage |
|---|---|---|---|---|---|
| 1 | Titel und Parteien | Muss | `{firma.name}`, Rechtsform, `{firma.uid}`, Sitzadresse; `{person.name}`, `{person.date_of_birth}`, private Standardanschrift | «Arbeitsvertrag zwischen der {firma.name} GmbH, {firma.adresse}, UID {firma.uid} (Arbeitgeberin), und {person.vorname} {person.name}, geboren am {person.date_of_birth}, wohnhaft {person.adresse} (Mitarbeiterin bzw. Mitarbeiter).» | OR 319, OR 330b Abs. 1 lit. a |
| 2 | Beginn, unbefristet | Muss | `{valid_from}` des ersten Vertrags mit Lohn | «Das Arbeitsverhältnis beginnt am {valid_from} und wird auf unbestimmte Zeit abgeschlossen.» | OR 330b Abs. 1 lit. b, OR 334/335 |
| 3 | Übernahme mit Anrechnung (nur wenn `service_from` gesetzt und vor `valid_from`) | Muss bei Übernahme | `{service_from}`, `{probation_months}` = 0, Vorgängerin aus der Vorgabe (heute «HS Steiner») | «Das Arbeitsverhältnis mit {vorgaengerin} geht per {valid_from} nach Art. 333 OR auf die Arbeitgeberin über. Die Dienstjahre zählen ab dem {service_from}. Eine neue Probezeit gibt es nicht. Ferien- und Überstundensaldi aus dem bisherigen Arbeitsverhältnis sind per {valid_from – 1 Tag} bezogen bzw. abgegolten.» | OR 333 Abs. 1 und 3; Entscheid 10 (Saldi 0, Bestätigung §15.7) |
| 4 | Funktion | Muss | `{function}` | «Die Mitarbeiterin wird als {function} angestellt. Die Arbeitgeberin kann ihr andere zumutbare Arbeiten zuweisen, die ihren Fähigkeiten entsprechen.» | OR 330b Abs. 1 lit. c, OR 321d |
| 5 | Arbeitsort | Soll | Anschrift `{firma}` (Sitz/Betrieb) | «Arbeitsort ist {firma.ort}. Einsätze bei Kundinnen und Kunden gehören zur Arbeit.» | OR 319 (Praxis) |
| 6 | Pensum und Wochenstunden | Muss | `{weekly_minutes}` ÷ 60, `{pensum}`, Normalarbeitszeit 100 % aus `pay_rates`, `{workdays}` | «Das Pensum beträgt {pensum} %, das sind {wochenstunden} Stunden je Woche (100 % = {normal} Stunden), verteilt auf {workdays} Arbeitstage. Die Arbeitszeit wird im ERP erfasst.» | OR 330b Abs. 1 lit. e, ArG 9, ArGV 1 Art. 73 |
| 7 | Geltung ArG (nur `arg_group` = `executive`) | Muss bei executive | `{arg_group}` | «Die Mitarbeiterin übt eine höhere leitende Tätigkeit aus; das Arbeitsgesetz ist auf sie nicht anwendbar (Art. 3 lit. d ArG).» | ArG 3 lit. d, ArGV 1 Art. 9 |
| 8 | Monatslohn brutto | Muss | `{monthly_wage}`, `{lohn_100}` | «Der Monatslohn beträgt brutto CHF {monthly_wage} beim Pensum von {pensum} % (CHF {lohn_100} bei 100 %).» | OR 322, OR 330b Abs. 1 lit. d |
| 9 | 13. Monatslohn | Muss (wenn `thirteenth`) | `{thirteenth}` | «Zusätzlich wird ein 13. Monatslohn ausgerichtet, im Dezember. Er beträgt einen Zwölftel der im Kalenderjahr bezahlten Monatslöhne. Bei Ein- oder Austritt im Lauf des Jahres wird er anteilig ausgerichtet, beim Austritt mit der Schlussabrechnung. Zeiten ohne Lohnanspruch und Tage mit Taggeld der Unfallversicherung zählen nicht; das Unfalltaggeld enthält den Anteil am 13. Monatslohn bereits.» | OR 322, 322d (Abgrenzung: Lohnbestandteil, keine Gratifikation); Entscheid 4 |
| 10 | Abzüge | Soll | — (Gesetz; Sätze aus `pay_rates`, nie im Vertrag) | «Vom Lohn werden die gesetzlichen und reglementarischen Beiträge der Mitarbeiterin abgezogen (AHV/IV/EO, ALV, Nichtberufsunfall, berufliche Vorsorge) sowie gegebenenfalls die Quellensteuer.» | AHVG 14, AVIG 3, UVG 91, BVG 66, OR 323b Abs. 2 |
| 11 | Zahltag | Muss | Entscheid 3 (fest), IBAN aus `{staff.iban}` (nicht im Vertrag nennen) | «Der Lohn wird jeweils am 25. des Monats auf das von der Mitarbeiterin gemeldete Konto überwiesen; fällt der 25. auf einen Samstag, Sonntag oder Feiertag, am Werktag davor.» | OR 323 Abs. 1 (spätestens Monatsende) |
| 12 | Lohnabrechnung elektronisch | Muss | Entscheid 20 (fest) | «Die Mitarbeiterin erhält die monatliche Lohnabrechnung und den Lohnausweis elektronisch in ihrem Konto bei der Arbeitgeberin und ist damit einverstanden. Sie kann jederzeit eine Abrechnung auf Papier verlangen.» | OR 323b Abs. 1 |
| 13 | Überstunden | Muss | `{no_overtime_surcharge}` | Standard (false): «Überstunden leistet die Mitarbeiterin, soweit sie notwendig und ihr zumutbar sind. Sie werden im Einverständnis beider Seiten durch Freizeit von gleicher Dauer ausgeglichen; sonst werden sie mit dem Normallohn und einem Zuschlag von 25 % ausbezahlt.» · Mit Ausschluss (true): «… sonst werden sie mit dem Normallohn ohne Zuschlag ausbezahlt. Der Zuschlag nach Art. 321c Abs. 3 OR ist damit schriftlich ausgeschlossen.» | OR 321c Abs. 1–3 (Ausschluss nur schriftlich, Befund B1) |
| 14 | Überzeit | Muss (ausser executive) | `{arg_group}` | industry: «Überzeit nach dem Arbeitsgesetz (über 45 Stunden je Woche) wird mit einem Zuschlag von 25 % ausbezahlt, sofern sie nicht im Einverständnis durch Freizeit gleicher Dauer ausgeglichen wird. Diese Regel gilt auch, wenn der Zuschlag für Überstunden ausgeschlossen ist.» · office: zusätzlich «… ab der 61. Stunde Überzeit im Kalenderjahr …» | ArG 9, 12, 13 Abs. 1 und 2 (zwingend) |
| 15 | Ferien | Muss | `{vacation_weeks}`, `{person.date_of_birth}` (bis 20. Altersjahr min. 5 Wochen, `legal_weeks`) | «Die Mitarbeiterin hat Anspruch auf {vacation_weeks} Wochen bezahlte Ferien je Kalenderjahr, bis zum vollendeten 20. Altersjahr mindestens 5 Wochen. Bei Ein- oder Austritt im Lauf des Jahres anteilig. Die Arbeitgeberin bestimmt den Zeitpunkt nach Rücksprache. Ferien werden bezogen, nicht abgegolten. Sind die Ferien beim Austritt um mehr Tage bezogen, als anteilig zustehen, oder ist das Stundenkonto negativ, so wird dies mit dem letzten Lohn verrechnet, soweit er pfändbar ist – wenn die Mitarbeiterin selbst kündigt oder fristlos aus wichtigem Grund entlassen wird. Ist die Mitarbeiterin in einem Kalenderjahr mehr als einen vollen Monat ohne ihr Verschulden an der Arbeit verhindert, kann die Arbeitgeberin die Ferien für jeden weiteren vollen Monat um einen Zwölftel kürzen.» | OR 329a, 329b Abs. 1 und 2, 329c, 329d Abs. 2 (zwingend), OR 323b Abs. 2 (Verrechnung nur, soweit pfändbar) |
| 16 | Feiertage | Soll | Feiertage der Gesellschaft (`holidays`) | «Bezahlte Feiertage sind die Feiertage, die die Arbeitgeberin für ihren Betrieb festlegt, mindestens der 1. August.» | ArG 20a, BV 110 Abs. 3 |
| 17 | Lohnfortzahlung Krankheit | Muss | `{dienstjahre_ab}`; Entscheid 6 (fest) | «Ist die Mitarbeiterin ohne ihr Verschulden wegen Krankheit an der Arbeit verhindert, zahlt die Arbeitgeberin nach Art. 324a OR den vollen Lohn für eine beschränkte Zeit, nämlich nach der Zürcher Skala: im 1. Dienstjahr 3 Wochen, im 2. Dienstjahr 8 Wochen, im 3. Dienstjahr 9 Wochen und danach je Dienstjahr eine Woche mehr. Der Anspruch besteht, sobald das Arbeitsverhältnis mehr als drei Monate gedauert hat; die Dienstjahre zählen ab dem {dienstjahre_ab}. Eine Krankentaggeldversicherung besteht nicht. Ab dem 4. Kalendertag ist ein Arztzeugnis vorzulegen, auf Verlangen ab dem 1. Tag.» | OR 324a Abs. 1–3; Praxis TG (Befund B7, B2) |
| 18 | Unfall | Muss | Entscheid 7; Suva-Nummer aus `pay_rates` (nicht nötig im Vertrag); `{weekly_minutes}` ≥ 8 h für NBU | «Die Mitarbeiterin ist bei der Suva gegen Berufsunfälle und, bei mindestens 8 Stunden Arbeit je Woche, gegen Nichtberufsunfälle versichert. Die Prämie für Berufsunfälle trägt die Arbeitgeberin, die Prämie für Nichtberufsunfälle die Mitarbeiterin. Am Unfalltag wird der volle Lohn bezahlt, für die zwei folgenden Tage 80 % des Lohns. Ab dem dritten Tag nach dem Unfall richtet die Unfallversicherung ein Taggeld von 80 % des versicherten Verdienstes aus; die Arbeitgeberin zahlt es mit dem Lohn aus, und ein Lohnanspruch besteht für diese Tage nicht.» | UVG 1a, 8, 16, 17, 91 Abs. 1–2; UVV 13; OR 324b Abs. 1 und 3 |
| 19 | Militär, Zivildienst, Zivilschutz | Muss | Entscheid 19 (fest) | «Während Militär-, Zivil- oder Zivilschutzdienst wird der volle Lohn weiterbezahlt, ohne Anrechnung an die Dauer nach Ziffer {nr_krankheit}. Die Erwerbsersatzentschädigung steht der Arbeitgeberin zu.» | OR 324a Abs. 1 und 3, EOG 19 Abs. 2 (Befund B3) |
| 20 | Berufliche Vorsorge | Muss | PK-Name/Nummer aus `pay_rates`; `{staff.bvg}` **nicht** im Vertrag | «Die Mitarbeiterin ist, soweit sie die gesetzlichen Voraussetzungen erfüllt, bei der Pensionskasse der Arbeitgeberin ({firma.pk}) versichert. Beiträge und Leistungen richten sich nach deren Reglement; die Arbeitgeberin trägt mindestens die Hälfte der Beiträge.» | BVG 2, 7, 66 Abs. 1 |
| 21 | Familienzulagen | Soll (Muss, wenn `{staff.child}` vorhanden) | `{staff.child}`, `{staff.allowance}` (nur ob, nie Betrag) | «Die Kinder- und Ausbildungszulagen richten sich nach dem Familienzulagengesetz und dem Recht des Kantons Thurgau; die Arbeitgeberin zahlt sie zusätzlich zum Lohn aus, sobald die Familienausgleichskasse sie bewilligt hat.» | FamZG 3, 13, 15; Kant. Gesetz TG |
| 22 | Spesen gegen Beleg | Muss | — (Gesetz) | «Notwendige Auslagen für die Arbeit ersetzt die Arbeitgeberin gegen Beleg, mit der nächsten Lohnzahlung. Die Quittung wird im ERP erfasst.» | OR 327a Abs. 1, 327c Abs. 1 |
| 23 | Pauschalspesen (nur wenn `flat_expenses` > 0) | Soll | `{flat_expenses}`, `{flat_expenses_kind}`, «Spesenreglement genehmigt am» aus `pay_rates` | «Als Ersatz für {art: kleine Auslagen · die Nutzung des Privatfahrzeugs · …} erhält die Mitarbeiterin eine Pauschale von CHF {flat_expenses} je Monat. Sie deckt die damit verbundenen Auslagen und richtet sich nach dem Spesenreglement der Arbeitgeberin (vom Kanton Thurgau genehmigt am {datum}). In einem Kalendermonat ganz ohne Arbeit entfällt sie.» | OR 327a Abs. 2 (schriftlich, Befund B1), Wegleitung Lohnausweis Rz 50 ff. |
| 24 | Probezeit | Muss | `{probation_months}`, `{probation_notice_days}` | 0 (Übernahme): «Es gibt keine Probezeit (siehe Ziffer {nr_uebernahme}).» · 1: «Der erste Monat gilt als Probezeit; die Kündigungsfrist beträgt 7 Tage.» · 2/3: «Die Probezeit beträgt {probation_months} Monate; während ihr beträgt die Kündigungsfrist {probation_notice_days oder 7} Tage. Wird die Arbeit wegen Krankheit, Unfall oder einer gesetzlichen Pflicht unterbrochen, verlängert sich die Probezeit entsprechend.» | OR 335b Abs. 1–3 (über 1 Monat nur schriftlich, max. 3) |
| 25 | Kündigung | Muss | `{notice_months}` (leer = Gesetz), `{dienstjahre_ab}` | leer: «Nach der Probezeit kann das Arbeitsverhältnis von beiden Seiten auf das Ende eines Monats gekündigt werden: im ersten Dienstjahr mit einer Frist von einem Monat, im zweiten bis neunten mit zwei Monaten, danach mit drei Monaten. Die Dienstjahre zählen ab dem {dienstjahre_ab}.» · vereinbart: «… von beiden Seiten mit einer Frist von {notice_months} Monaten auf das Ende eines Monats …» | OR 335a, 335c Abs. 1–2 (abweichend nur schriftlich, mind. 1 Monat), 336c |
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
4. **Überstunden pauschal mit dem Lohn abgelten** oder den Überstundenzuschlag ausschliessen, wenn
   `no_overtime_surcharge` nicht gesetzt ist; nie den **Überzeitzuschlag** ausschliessen (ausser
   `executive`, dann gilt das ArG gar nicht).
5. **Ferien mit dem Lohn abgelten** (Ferienzuschlag im Monatslohn) oder Ferien unter dem Gesetz
   (4 Wochen, bis 20 Jahre 5) nennen.
6. **Lohnfortzahlung kürzen** (z. B. 80 %, Wartetage bei Krankheit, Basler/Berner Skala) oder eine
   **Krankentaggeldversicherung** behaupten.
7. **Probezeit über 3 Monate**, **Fristen unter einem Monat** (nach der Probezeit) oder **für beide
   Seiten verschiedene Fristen** schreiben; eine **Befristung** erfinden.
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
