# Runde C – Chrome-Protokoll 3 (Teil 1 Admin, Teil 2 Schlosser) – 22.12.2026

Stand Code: develop `1a67c3b9`. Nur gelesen: Code, Änderungsakte, dazu Lese-Aufrufe auf Dev (Verläufe 100000311 und 100000312, Person 100000243, Schritte 100000319, Wiederholung 100000328). Kein Test, kein Browser. Was daraus nicht folgt, heisst «nicht belegt».
Pfade: FE = `frontend/src/components/erp`, BE = `backend/app`. Stunden sind geschätzter Umfang samt Test.
Runde: UX, Halle, Büro, Datenschutz, QM, Architektur.

## Kurzfassung

- Der schwerste Fund ist der Datenverlust bei der Adresse (C1). Er ist echt und kein Skript-Effekt. Ursache: eine Wartezeit von 1.2 s, die beim Anlegen niemand abwartet. **Auch die Adresssuche ist betroffen**, dazu zwei weitere Stellen.
- Fünf weitere Fehler: Kosten ohne Zeit (C2), getippte Person verschwindet still (C5), Termin auslassen ohne Datum (C4), Kamera bei «Ohne Scan» (C7), falscher Satz in «Jetzt» (C10).
- «Weglassen» am Prüfpunkt ist kein Loch: ohne zweite Person fällt nichts weg (C8). Ein verlangtes Weglassen lässt sich aber nicht zurückziehen.
- Die eigene Sperre lässt sich auf drei Wegen allein aufheben, nicht nur durch Berichtigen (C9): Entscheid Inhaber.
- Dass der Schlosser Postfach und Lieferantenrechnungen sieht, hat der Inhaber heute so entschieden (U44, «sehen darf jedes Personal»). Neu ist nur, dass es jemand ohne «Büro» getestet hat (C6): Entscheid Inhaber.

| Nr | Punkt | Urteil | h |
|---|---|---|---|
| C1 | Adresse beim Anlegen verloren | **Fehler** | 2 |
| C2 | Kosten ohne gestempelte Zeit | **Fehler** | 1 |
| C3 | Lohnblöcke ohne Vertrag | lohnt | 0.75 |
| C4a | «Termin auslassen» ohne Datum | **Fehler** | 1 |
| C4b | «Kündigen» nach der Kündigung | lohnt | 0.25 |
| C4c | Vorschau auf mehrere Termine | lohnt | 0.75 |
| C5 | Getippte Person still verworfen | **Fehler** | 2 |
| C6 | Schlosser sieht Postfach und offene Rechnungen | **Entscheid Inhaber** | 0 / 4–5 / 16+ |
| C7 | Kamera trotz «Ohne Scan», Vorschlag nicht antippbar | **Fehler** | 2 |
| C8a | «weglassen» an jedem Prüfpunkt | lohnt (umplatzieren) | 0.5 |
| C8b | Verlangtes Weglassen nicht zurückziehbar | lohnt | 2 |
| C8c | «Termin setzen» beim Schlosser | so lassen | 0 |
| C9 | Eigene Sperre selbst aufheben | **Entscheid Inhaber** | 0.5 / 4 |
| C10 | «Nichts für dich gerade» | **Fehler** (Satz) | 0.25 |
| C11 | Pfeil ohne Wort (zwei Bedeutungen) | lohnt | 0.25 |
| C12 | «—» unter jedem Stück | lohnt | 0.25 |
| C13 | «Arbeitsgänge» | lohnt | 0.25 |
| C14 | Zwei schwarze Knöpfe | lohnt | 0.5 |
| C15 | Keine Warnung vor dem letzten «Nein» | lohnt | 0.75 |
| C16 | Abschnitt heisst immer «Entwurf» | lohnt | 0.25 |
| C17 | Zeichen für offene Entwürfe in der Liste | so lassen | 0 |
| C18 | Elf Abschnitte am Auftrag, auch leere | so lassen | 0 |
| C19 | Vorlage bei drei Schritten sehr lang | so lassen | 0 |
| C20 | «Weiteres Stück», «Stück wählen» | in C7 | – |
| C21 | «Ich suche einen Knopf Nacharbeit» | lohnt | 0.25 |
| C22 | «Wer es macht \| Nacharbeiten» | lohnt | 0.25 |
| C23 | «Stück greifen» | so lassen | 0 |
| C24 | «Berichtigen» nennt das Stück nicht | lohnt | 0.25 |
| C25 | Loslassen war nicht nötig | Anleitung falsch | 0 |
| C26 | Start-Satz (gezögert) | so lassen (unsicher) | 0 |

Summe ohne die Entscheide C6 und C9: rund 15.5 h.

---

## C1 – Adresse geht beim Anlegen verloren
**Tatsache.** `FE/address-book.tsx`, `NewAddress`: Die Anschrift geht erst 1200 ms nach der letzten Eingabe in den Entwurf (`setTimeout`). Verschwindet die Maske vorher, löscht `clearTimeout` sie ohne Meldung. `FE/new-record.tsx` `create` schickt nur, was schon im Entwurf steht. Wer innert 1.2 s «Anlegen» klickt, verliert sie. Die Sperre `missing` kennt nur Name, E-Mail und Ähnliches, nicht die angefangene Adresse.
**Beleg Dev.** 100000312: im Verlauf nur die Person, keine Adresse. 100000311: Person 08:00, Adresse erst 08:01 als eigene Handlung, also nachgetragen.
**Echt?** Ja. Der Tester hat es auch von Hand getippt; die Ursache steht im Code. Im Browser nicht nachgestellt.
**Suche und GPS auch?** Ja, nach dem Code: Ein Treffer geht durch dieselben 1.2 s. Der Kommentar «ein Treffer der Adresssuche ist es sofort» stimmt nicht. Es fällt seltener auf, weil man nach dem Treffer meist noch hinsieht.
**Gleicher Fehler anderswo:**
1. Unvollständige Anschrift (z. B. PLZ fehlt): fällt beim Anlegen auch nach Minuten still weg.
2. Im Entwurf eine Anschrift ändern und gleich «Anlegen»: die alte geht hinaus (`AddressRow` wartet 3 s).
3. Am gespeicherten Datensatz **und im Konto des Kunden**: neue Anschrift tippen und innert 1.2 s wegklicken – weg.
**Nicht betroffen.** Neue Firma (hat keine Adresse: nur Name, Rechtsform, UID). Eigene Gesellschaft am Datensatz (speichert beim Verlassen). Der Server legt an, was er bekommt, und weist Unvollständiges mit Satz ab. Andere Wartezeiten dieser Art gibt es im Frontend nicht (alle `setTimeout` durchgesehen).
**Bester Grund.** Die Pause verhindert am gespeicherten Datensatz eine Adresse nach dem ersten Buchstaben des Orts.
**Gegenrede.** Büro: Man merkt es erst bei der Rechnung. Architektur: Im Entwurf gibt es nichts zu schonen, dort schreibt niemand in die Datenbank.
**Urteil: Fehler.** Als Erstes.
**Lösung.** (a) Im Entwurf ohne Wartezeit: jede Änderung sofort in den Entwurf, auch unvollständig; «Anlegen» ist dann gesperrt mit «Es fehlt: PLZ» (leer bleibt erlaubt). (b) Am Datensatz und im Konto beim Verlassen speichern, wenn vollständig, wie `lib/saver` es schon tut. (c) Kommentar berichtigen. Prüfung in `frontend/scripts/address.test.mjs`: sofort anlegen, Treffer der Suche, unvollständig, Verlassen. **2 h.**

## C2 – Kosten ohne gestempelte Zeit wirken vollständig
**Tatsache.** `BE/services/costing.py` `_labour`: ohne Stunden 0 und keine Lücke. Die Seite zeigt «Arbeit 0:00 h 0.00» und nach dem Abschluss «Bleibt». Fehlt sonst etwas (Preis, Arbeitssatz), heisst es «Bleibt (unvollständig)».
**Vorrunde.** Dort stand: «0:00 h ist wahr: nichts gestempelt». Das stimmt, aber das Ergebnis darunter führt trotzdem in die Irre.
**Gegenrede.** Büro: Der Gewinn ist zu hoch, und nichts warnt. UX: Ein Auftrag ohne eigene Arbeit (Handel, Miete) darf nicht warnen.
**Urteil: Fehler.**
**Lösung.** Lücke «Arbeit ohne gestempelte Zeit», wenn mindestens ein gültiges «erledigt» steht und keine Minute. Die Oberfläche zeigt Lücken schon richtig. Einzelne Personen ohne Zeit nennt das nicht (bewusst weggelassen). Test in `test_e14_kosten.py`, je mit und ohne «erledigt». **1 h.**

## C3 – Lohn ohne Vertrag: fünf Blöcke statt einer Zeile
**Tatsache.** `FE/pay/pay-card.tsx`: Ohne Vertrag ist nur «Personalangaben» eine Zeile. «Anstellung», «Lohnabrechnungen», «Zeilen von Hand» (für den Admin immer), «Spesen» und «Lohnausweis» stehen da. Die Vorrunde hat nur die Angaben gekürzt.
**Bester Grund.** «Anstellung» muss bleiben, dort legt man den Vertrag an. Spesen kann es auch ohne Vertrag geben; bezahlt werden sie aber erst in einem Monat mit Lohnvertrag.
**Gegenrede.** UX: Vier leere Blöcke sagen viermal dasselbe. Büro: Nach einem Austritt müssen die alten Papiere sichtbar bleiben.
**Urteil: lohnt.**
**Lösung.** Ohne Vertrag **und** ohne vorhandene Papiere, Zeilen, Quittungen oder Aufgaben: nur «Anstellung» mit einem Satz («Abrechnungen, Spesen und Lohnausweis beginnen mit dem ersten Vertrag») und der Verweis «Schon eintragen». Sobald etwas da ist, wie heute. **0.75 h.**

## C4 – Wiederholung
**C4a Auslassen ohne Datum.** `FE/order/order-loop.tsx`: Knopf «Termin auslassen», Formular «Auslassen», kein Datum. `BE/services/loops.py` `skip` nimmt still den nächsten Termin.
Zusatzfund: Legt der Takt den angezeigten Termin zwischen Ansicht und Klick an, fällt der **übernächste** aus.
**Urteil: Fehler** (der Tester dachte an den falschen Tag; auf Dev steht 05.02.2027 als ausgelassen).
**Lösung.** Knopf und Titel «05.02.2027 auslassen». Das Datum geht mit; stimmt es nicht mehr, 409 mit Satz. Test in `test_e15_wiederholung.py`. **1 h.**

**C4b «Kündigen» nach der Kündigung.** Der Knopf bleibt, bis das Ende vorbei ist. **Grund:** Ein früheres Ende ist erlaubt (`domain/loop.end_problem`). Steht aber «Kein weiterer Termin», ändert ein früheres Ende nichts mehr (Stand auf Dev: Ende 31.01.2027, kein nächster Termin).
**Urteil: lohnt.** Bei einer Lieferung nur zeigen, solange es einen nächsten Termin gibt; ist schon gekündigt, heisst er «Früher kündigen». Miete unverändert (dort gelten die Enden der Zeiträume). **0.25 h.**

**C4c Vorschau.** Der Server kennt die Termine (`open_slots`), schickt aber nur den nächsten.
**Urteil: lohnt.** Eine leise Zeile «danach 05.03.2027, 05.04.2027», zwei genügen. Fällt weg, wenn C4a allein reicht. **0.75 h.**

## C5 – Getippter Name wird still verworfen
**Tatsache.** `FE/search-select.tsx`: Beim Klick daneben oder mit Esc wird der Text gelöscht, ohne Wort. Enter wählt nichts. Am Termin (`FE/order/order-dates.tsx`) speichert «Speichern» dann ohne Person.
**Überall?** Ja, an jedem Referenzfeld, weil es EIN Bauteil ist. Bei Pflichtfeldern merkt man es («fehlt», Knopf gesperrt). **Still** ist es bei freiwilligen und mehrfachen: Termin «Wer», Prüfmittel, «Bis Auftrag fertig ist», Vorlage der Frist, «Gehört zu», Firma an der Person, Dokumente an der Mail, Referenzen am Dokument, Unterschreibende, Garantie-Stück.
**Bester Grund.** Ein Name ohne Nummer ist keine Person; frei gespeicherter Text wäre falsch.
**Gegenrede.** Halle: «Ich habe den Namen doch geschrieben.» Architektur: genau darum an einer Stelle lösen.
**Urteil: Fehler.**
**Lösung.** Nur in `SearchSelect`: Der Text bleibt stehen, darunter rot «‹Meier› ist nicht gewählt – aus der Liste wählen»; Leeren oder Esc räumt auf. Enter wählt, wenn es genau einen Treffer gibt (nie bei mehreren raten). «Speichern» bleibt möglich, der Hinweis steht aber sichtbar da. Prüfung in `reference-field.test.mjs`. **2 h.**

## C6 – Schlosser sieht das Postfach und offene Lieferantenrechnungen
**Tatsache.** Alle Lese-Routen verlangen nur «Personal». Das Postfach steht im Verlauf der Gesellschaft (`FE/organization-detail.tsx` `CompanyHistory`), die offenen Rechnungen in `CompanyBooks`. Zu sind nur Lohn, Kosten, Jahr, Anlagen, Kurse und Perioden. Die KI liest über dieselben Routen als die Person; eine Regel am Server gilt also auch für «+» und Claude.
**Absicht?** Ja. U44 von heute: «stellt nur Büro oder der Admin, **sehen darf jedes Personal**». U4: Kundendaten ändert jedes Personal. Die Variante «Geld ganz verbergen» stand schon zur Wahl und wurde nicht gewählt.
**Verteidigung.** Zehn Personen, jeder springt ein. Heikles trägt das Schloss.
**Gegenrede.** Datenschutz: Bewerbungen, Reklamationen und Löhne in Mails liest heute jeder, solange niemand das Schloss setzt. Halle: Der Schlosser braucht nichts davon. Architektur: Dieselbe Mail steht auch am Kunden, dieselbe Rechnung am Auftrag und als Dokument. Nur die Gesellschaft zu sperren ist **Ordnung, kein Schutz**.
**Urteil: Entscheid Inhaber.**
- **A – so lassen** (0 h). Heikle Mails abschliessen.
- **B – die Ansicht der eigenen Gesellschaft nur für «Büro» und Admin** (4–5 h): eine Regel in `domain/policy`, geprüft an den Routen für ihren Verlauf (samt «Aussortiert»), offene Posten und Ausgaben. Am Kunden und am Auftrag bleibt alles sichtbar. Wirkt auch für die KI, soweit sie über diese Routen liest; `wissen` und `find` wären eigens zu prüfen.
- **C – Geld und Mails ohne «Büro» überall verbergen** (16 h und mehr): jede Ansicht, Suche, Dokumente, Wissen der KI, Aufgaben.
**Empfehlung: A.** Der Entscheid ist wenige Stunden alt, und B löst nur das Unordnungs-Gefühl. B lohnt, wenn der Inhaber sagt: «Bewerbungen im Postfach soll die Halle nicht lesen»; dann aber mit dem Wissen, dass die Mail an der Person sichtbar bleibt.

## C7 – «Ohne Scan» startet die Kamera
**Tatsache.** `FE/order/order-uses.tsx`: Der Vorschlag ist blosser Text. Der einzige Knopf öffnet den Scan-Dialog mit Kamera. Dort stehen die Vorschläge erst nach dem ersten Buchstaben, der Cursor ist nicht im Feld.
**Echt?** Ja, am Code. Dass die Kamera im Test nicht ging, liegt am Gerät.
**Bester Grund.** Material soll gescannt werden (R39, R40); der bequeme Weg soll der richtige sein.
**Gegenrede.** Halle: «Ohne Scan» habe ich schon gesagt und begründet. QM: Der Grund bleibt Pflicht, das reicht.
**Urteil: Fehler.**
**Lösung.** Vorschläge als antippbare Zeilen (Nummer, Rest, Los, Ort), eingetragen als «nicht gescannt», der Grund bleibt Pflicht. Daneben ein Knopf «Scannen». Findet sich nichts, das gewöhnliche Suchfeld statt der Kamera. Der Knopf nennt den Artikel: «CT3-Flachstahl wählen» statt «Stück wählen» (Zögern: «meine Konsole oder die Stange?»). «Weiteres Stück» nur, wenn der Rest der gewählten Stücke nicht reicht (Zögern: «muss ich noch eines nehmen?»). Spart nach dem Tester 2 von 6 Klicks. Dazu Test in `step-work.test.mjs`. **2 h.**

## C8 – «weglassen» und «Termin setzen»
**C8a weglassen.** `BE/services/checking.py` `drop`: Jedes Personal darf es **verlangen**, der Grund ist Pflicht. Es gilt erst, wenn eine andere Person mit der Fähigkeit oder der Admin bestätigt (T8, R37), nie wer es verlangte. **Wegklicken geht also nicht.** Der Tester hat es nicht angeklickt; die Seite sagt es nur im Hover.
**Bester Grund.** Wer am Stück steht, merkt als Erster, dass ein Prüfpunkt nicht passt.
**Gegenrede.** UX: Eine seltene Handlung steht an jeder Zeile neben der täglichen.
**Urteil: lohnt (umplatzieren).** Aus der Zeile in den Abschnitt der Abweichungen, neben «Anders gemacht»: «Prüfpunkt weglassen – eine zweite Person bestätigt». Kein neues Recht. **0.5 h.**

**C8b Zurückziehen fehlt.** Es gibt nur `drop` und `confirm`, keine Route für «doch nicht» oder «abgelehnt». Verlangt jemand es irrtümlich, bleibt die Aufgabe `deviation:<Id>` offen, bis jemand bestätigt. Der bequeme Weg ist damit das Bestätigen.
**Urteil: lohnt.** Neue Zeile «zurückgezogen» (wer es verlangte oder wer bestätigen dürfte) mit Grund, append-only. Braucht eine kleine Migration: die erlaubten Arten stehen in der Tabelle fest (`237_pruefen.py:66–68`). **2 h.**

**C8c Termin setzen.** Jedes Personal darf (`planning.set_date`). Ein Termin ordnet nur, er sperrt nie; jede Änderung steht mit Namen da.
**Urteil: so lassen.** «Schaffe ich erst morgen» sagt am besten, wer es macht.

## C9 – Eigene Sperre durch Berichtigen aufheben
**Tatsache.** Auf Dev (100000319, Stück 100000322): zweimal «Nein», gesperrt, dann «Ja» mit Grund «Verklickt» durch dieselbe Person, Sperre weg. Danach wartet das Stück hier auf die zweite Prüfung, weil der Schritt auch einen Punkt «jemand anderes» hat. **Ohne einen solchen Punkt wäre es frei.**
**Drei Wege, nicht einer:**
1. `checking.correct`: bei «wer es macht» darf jedes Personal, mit Grund.
2. `steps.undo`: Zurücknehmen hebt sie ebenso auf, die eigene Eingabe in den ersten 60 s **ohne Grund**.
3. `pieces.unblock` und das Greifen (R17): jedes Personal, mit Grund.
**Bester Grund.** Verklickt gibt es wirklich. Alles steht mit Name, Grund und der alten Antwort im Protokoll. U44 liess Verwandtes bewusst so (wer berichtigt, darf danach prüfen).
**Gegenrede.** QM: Eine Sperre, die der Betroffene selbst löst, ist nur ein Hinweis. Halle: Um 17 Uhr ist keine zweite Person da. Architektur: Nur das Berichtigen zu regeln wäre Schein, man nähme Weg 2 oder 3.
**Urteil: Entscheid Inhaber.**
- **A – so lassen**, dazu ein Satz im Formular: «Hebt die Sperre auf – steht mit deinem Namen im Protokoll» (0.5 h). Was zählt, bekommt in der Vorlage einen Prüfpunkt «Jemand anderes»; dort greift T3 schon heute.
- **B – jede Sperre aus einer Prüfung hebt nur eine zweite Person auf**, auf allen drei Wegen (rund 4 h, Tests in `test_e11_pruefen.py`). Sperren von Hand bleiben wie heute.
- **C – wie B, nur bei sicherheitsrelevanten Artikeln** (rund 4.5 h).
**Empfehlung: C**, spätestens bevor eine Konformitätserklärung in der Produktion gilt; bis dahin A. Im Alltag keine Bremse, bei tragenden Teilen vier Augen. Ob EN 1090 das verlangt, ist **nicht belegt** (die Fachstelle prüft E13 ohnehin).

## C10 – «Nichts für dich gerade» trotz Termin auf meinen Namen
**Tatsache.** `FE/now.tsx` `Mine`: Der Satz heisst nur «du hast keine Aufgabe genommen». Darunter steht richtig die Aufgabe mit «Termin heute».
**Urteil: Fehler (Satz).** Mit nächsten Aufgaben: «Du hast noch keine Aufgabe genommen – tippe unten eine an.» Ohne: «Nichts für dich gerade.» **0.25 h.** Ob ein Termin auf meinen Namen mehr bewirken soll: Runde A.

## C11 – Pfeil ohne Wort
**Tatsache.** Dasselbe Zeichen steht für zwei Dinge: Aufgabe loslassen (`FE/detail-frame.tsx` `LetGoTask`) und Stück loslassen (`FE/piece/order-pieces.tsx`), dazu für «Rückgängig». In «Jetzt» steht das Wort dabei.
**Urteil: lohnt.** An beiden Stellen das Wort zeigen (`worded`). **0.25 h.**

## C12 – «—» unter jedem Stück
**Tatsache.** `FE/piece/piece-ui.tsx` `PieceLine`: Der Strich ist der fehlende Einstand; die Erklärung steht nur im Hover, am Handy also nie.
**Bester Grund.** Am Artikel ist die Lücke eine Auskunft fürs Büro.
**Urteil: lohnt.** Im Auftrag die Spalte weglassen, wenn kein Einstand da ist; am Artikel bleibt sie. **0.25 h.**

## C13 – «Arbeitsgänge»
**Tatsache.** `lib/step-work.ts` `progressText` und `FE/order/order-parts.tsx`: «0 von 9 Arbeitsgängen» = 3 Schritte mal 3 Stücke. Das Wort kam mit der letzten Runde und wurde wieder geraten.
**Urteil: lohnt.** Bei mehreren Stücken «0 von 9 erledigt (3 Stück, je 3 Schritte)», bei einem «0 von 3 Schritten erledigt». Das Wort fällt weg, an beiden Stellen aus einer Funktion. **0.25 h.**

## C14 – Zwei schwarze Knöpfe untereinander
**Tatsache.** `FE/order/order-steps.tsx`: Jeder offene Schritt hat einen Hauptknopf. Mit drei Stücken sind zwei Schritte echt gleichzeitig offen.
**Bester Grund.** Zwei Leute können gleichzeitig arbeiten.
**Urteil: lohnt.** Schwarz ist nur der Schritt meiner Aufgabe, sonst der erste offene; der andere bleibt bedienbar, aber leise. **0.5 h.**

## C15 – Das letzte «Nein» sperrt ohne Warnung
**Tatsache.** `DoneForm` und `PointInput` sagen nichts. Der Server weiss es (`if_bad`, `rework_max`, Stand der Nacharbeit).
**Gegenrede.** QM: Die Warnung darf nicht zum «Ja» drängen, also kein roter Dialog.
**Urteil: lohnt.** Sobald «Nein» gewählt ist, ein ruhiger Satz: «Danach ist das Stück gesperrt» bzw. «Danach Nacharbeit 1 von 1». Bei einer Zahl ausserhalb des Solls gleich. Nimmt auch C9 den häufigsten Anlass. **0.75 h.**

## C16 und C17 – «Entwurf»
**C16.** `FE/article/article-detail.tsx`: Der Abschnitt heisst fest «Entwurf», auch ohne Änderung; das Zeichen für einen echten Entwurf heisst gleich. An der Vorlage heisst er «Ablauf». **Urteil: lohnt.** «Inhalt»; «Entwurf» sagt nur noch das Zeichen. **0.25 h.**
**C17.** Der Entwurf liegt nur in diesem Browser (`lib/version-draft`). Ein Zeichen in der Liste hiesse für jede Person etwas anderes. **Urteil: so lassen.** Am Datensatz steht es; ein Entwurf am Server wäre viel mehr Aufwand für wenig.

## C18 und C19 – Länge
**C18 Auftrag, elf Abschnitte.** Heute entschieden (U44, «zuerst Ordnung»): Die Arbeit steht oben, am Handy ist der Rest zu. Der Tester gibt 4/3/4. **Urteil: so lassen.** Leere Abschnitte tragen oft die Handlung («Greifen», «Position dazu»).
**C19 Vorlage, drei Schritte sehr lang.** Man baut sie einmal. Die Vorrunde hat Prüfpunkte schon hinter «Mehr» gelegt. **Urteil: so lassen**, erst bei fünf und mehr Schritten in echten Vorlagen wieder ansehen.

## C21 bis C26 – Zögern und Wörter
- **C21 «Knopf Nacharbeit?»** Den gibt es nicht: Man erledigt denselben Schritt noch einmal. **Lohnt:** Am Schritt mit Nacharbeit heisst der Knopf «Nacharbeit erledigen». 0.25 h.
- **C22 «Wer es macht | Nacharbeiten».** Zwei Einstellungen der Vorlage, dem Schlosser ohne Zusammenhang gezeigt. **Lohnt:** Am Auftrag nur das Abweichende, als Satz: «prüft jemand anderes», «bei Nein gesperrt». 0.25 h.
- **C23 «Stück greifen».** Kernwort des Zielbilds, am Abschnitt erklärt. Der Schlosser braucht es bei neuen Stücken nicht. **So lassen.**
- **C24 «Berichtigen» nennt das Stück nicht.** Es steht nur in der Zeile darüber. **Lohnt:** «Berichtigen, Stück 100 000 322». 0.25 h.
- **C25 Loslassen war nicht nötig.** Das ERP gibt die Aufgabe frei, sobald nichts mehr zu tun ist (`tasks.settle`). Richtig so. **Anleitung falsch.**
- **C26 Start-Satz.** Der Tester zögerte und fand es selbst. **So lassen**; ob ein anderes Wort hilft, ist unsicher.

## Was ein Neuer falsch machen könnte
Zweites «Nein» → C15. Falschen von zwei Schritten erledigen → C14 (und «Rückgängig»). Prüfpunkt wegklicken → geht nicht, C8a.

## Die drei Änderungen des Testers
1. Vorschlag antippbar, keine Kamera: **ja** (C7). 2. Postfach und Geld weg für den Schlosser: **Entscheid** (C6). 3. «weglassen» und «Termin setzen» weg: **halb**, weglassen umplatzieren, Termin bleibt (C8).

## Test selbst
Rahmen mit 390 px statt Handy, teils Skript: Klickzahlen und Grösse der Knöpfe sind brauchbar, Kamera, Tastatur und Handschuhe sind **nicht geprüft**. Nächster Test: ein echtes Handy mit einem Etikett in der Halle.

## Reihenfolge
1. C1 (Datenverlust), C5, C2, C4a – 6 h
2. Halle: C7, C15, C14, C10, C11, C13, C21, C22, C24, C12 – rund 5 h
3. C8a, C8b, C3, C4b, C4c, C16 – 4.5 h
4. Nach Entscheid: C9, C6
