# Runde A – Ist das Aufgaben-System im Kern richtig? (22.12.2026)

## Eine Seite für den Inhaber

**Urteil: Der Kern ist richtig und bleibt. Aber er hält sein Versprechen an fünf Stellen nicht.**
Richtig ist: Eine Aufgabe entsteht aus der Sache selbst, niemand hakt sie ab, und wer sie nimmt, hat sie. Das Versprechen heisst «Was zu tun ist, steht da». Genau dort hat es Lücken, eine davon kostet Geld.

**Was falsch ist (alles nachgestellt, nicht vermutet):**
1. **Fertig, geliefert, nicht verrechnet: Das ERP schweigt.** Bei «Rechnung am Schluss» kommt nie eine Aufgabe «Rechnung stellen», auch nicht 30 Tage nach «Fertig bis». Auch «Offerte stellen» und «Anzahlungsrechnung stellen» fehlen; der Auftrag wartet dann still.
2. **Zu zweit bricht die zweite Prüfung.** Der Schlosser schweisst, der Chef muss prüfen und darf es auch. Das ERP bietet es ihm nicht an und sagt beiden «Niemand im Personal kann das».
3. **Die Reihenfolge kennt «Fertig bis» nicht.** Ein Auftrag auf morgen steht hinter einem älteren ohne Datum. «Nachbestellen» steht mit dem Alter des Artikels da, also oft zuoberst.
4. **Zwei an einem Schritt geht nicht.** In der Woche kann man zwei Leute einplanen, nehmen kann nur einer. Die Zeit des zweiten fehlt am Auftrag. Fehlt der eine wegen Krankheit, ist die Aufgabe für alle anderen unsichtbar und nicht frei zu bekommen.
5. **Die Stunden stimmen nur, wenn jeder an «Nehmen» denkt.** Wer es vergisst, bucht auf den letzten Auftrag. Bei vielen Büro-Aufgaben läuft die Zeit weiter, obwohl sie erledigt sind.
Dazu: Mit 100 laufenden Aufträgen braucht die Liste im Test rund 3 Sekunden, bei jedem Öffnen und jedem «erledigt».

**Was wir vorschlagen** (zusammen rund 5 bis 6 Arbeitstage, Reihenfolge = Wirkung):
A. Geld-Lücke schliessen, zweite Prüfung zu zweit, falsche Daten (rund 1 Tag, ohne Entscheid, sofort).
B. Schneller machen (1 bis 1½ Tage) – vor den ersten 50 laufenden Aufträgen, nicht erst danach.
C. Entscheide 1 bis 4 (rund 3 Tage).

**Vier Entscheide:**
| | Frage | Varianten | Empfehlung |
|---|---|---|---|
| 1 | **Dürfen mehrere an derselben Aufgabe sein?** Beispiel: Ueli und Nico heben zusammen den Träger ein. | A nur einer (heute). B **«Mitmachen»**: jede Person hat eine Aufgabe, eine Aufgabe darf mehrere haben. C Der Vorarbeiter teilt zu. | **B.** Löst auch Krankheit, Übergabe und Vergessenes mit einer Regel. |
| 2 | **Was gilt, wenn jemand «Nehmen» vergisst?** Beispiel: Ueli schweisst zwei Stunden und tippt nur «erledigt». | A nichts, die Zeit fehlt (heute). B **Hat er gerade keine Aufgabe, nimmt «erledigt» sie mit; Fehlendes ordnet er selbst zu, 7 Tage lang.** C Das ERP rechnet die Zeit rückwärts und rät. | **B.** Nie raten, nie still umbuchen. |
| 3 | **Was steht zuoberst?** Beispiel: Konsole, fertig bis morgen, gegen eine Nachfrage ohne Datum vom 1. Dezember. | A nur das älteste Datum (heute). B **Zuerst, was heute dran sein muss, dann was am längsten wartet, zuletzt was erst später fällig ist.** C Prioritäten 1 bis 3 von Hand. | **B.** C wird überall innert Wochen «alles 1». |
| 4 | **Wie sagt der Schlosser «es geht nicht weiter»?** Beispiel: Die Zeichnung passt nicht, das Blech ist krumm. | A Er ruft jemanden (heute). B **Ein Knopf «Geht nicht weiter» am Schritt schickt dem Büro eine interne Nachricht mit Auftrag und Schritt.** C Ein eigener Zustand «blockiert» mit Freigabe. | **B.** Es ist eine gewöhnliche Nachricht, nichts Neues. C erst, wenn B nicht reicht. |

**Bewusst nicht:** freie Aufgaben mit Häkchen, Zuteilen durch den Chef, Prioritäten, Push aufs Handy, Auswertung «wer war schnell».

**Eine Sache ohne Code:** Bevor jemand Neues damit arbeitet, dem Personal kurz schriftlich sagen, dass Stunden je Auftrag entstehen, wozu und wer sie sieht (Abschnitt 6).

---

## 1 · Alle Aufgabenarten heute (vollständig: jede angemeldete Quelle, `tasks.SOURCES`)

Nehmen lässt sich **jede**. «Büro» = Fähigkeit. **Admin** = Recht. **R** = trägt eine Reihe fort. Alle verschwinden, wenn die Sache erledigt ist; «verschwindet durch» nennt sie.

### Arbeit am Auftrag
| Schlüssel | Ort (Stelle) | Wer | Ab wann | Datum | Verschwindet durch | Sinnvoll? |
|---|---|---|---|---|---|---|
| `step:<Auftrag>:<n>` | Auftrag, Schritt | eine Fähigkeit aus «Wer», mit gültigem Nachweis | ein Stück steht dort, Geld-Tor offen | Termin des Schritts, sonst seit wann dran, nie vor «nicht vor»; **«Fertig bis» zählt nicht** | jedes Stück erledigt, «nicht nötig» oder gesperrt | ja, das Herz |
| `check:<Auftrag>:<n>` | Auftrag, Schritt | Fähigkeit des Schritts, nie wer es machte; **Admin ohne Fähigkeit: nicht angeboten (Fehler)** | «jemand anderes» prüft | erste wartende Tatsache | Prüfung | ja |
| `deviation:<Id>` | Schritt | wie oben, nie wer es wollte; gleicher Fehler | Prüfpunkt weggelassen | Entstehen | Bestätigung | ja |
| `deviation-bill:<Id>` | Abweichungen | Büro | «anders gemacht» mit Geld | Entstehen | Position oder Kulanz | ja |
| `proof:<Auftrag>:<Tatsache>` | Schluss | Fähigkeit des Schritts, nie wer es machte; gleicher Fehler | Arbeit ohne gültigen Nachweis | Tatsache | Bestätigung | ja |
| `order-version:<Auftrag>:<n>` | Fassung | Büro | neuere Fassung gilt | Freigabe der Fassung | übernehmen oder behalten | ja; bei vielen Aufträgen je Fassung eine Welle |
| `material:<Auftrag>` | Material | Büro | Kundenmaterial in unserem Stück | Entnahme | anrechnen, beigestellt | ja |
| `finish:<Auftrag>` | Schluss | Lager | ein Stück ist durch | jüngste Tatsache | Abschliessen | ja |
| `order-due:<Auftrag>` | Termine | Büro | «Fertig bis» vorbei, nicht zu Ende | «Fertig bis» | Ende oder neues Datum | ja |

### Geld
| Schlüssel | Ort | Wer | Ab wann / Datum | Verschwindet durch | Sinnvoll? |
|---|---|---|---|---|---|
| `offer-due:<Beleg>` | Auftrag, Geld | Büro | Offerte abgelaufen / gültig bis | Zusage, Absage, neue Offerte, Rechnung | ja; erst nach Ablauf eher spät |
| `final-due:<Beleg>` | Auftrag, Geld | Büro | «Fertig bis» vorbei **und** Zusage oder Anzahlung / Tag danach | Schlussrechnung | **falsche Bedingung** (Befund 1) |
| `money-due:<Beleg>` | Auftrag, Geld | Büro | nächste Mahnstufe möglich | Mahnung, Zahlung | ja |
| `money-collect:<Rechnung>` | Auftrag, Geld | Büro | Frist der letzten Mahnung + 1 | Zahlungsbefehl abgelegt, Zahlung | ja |
| `money-refund:<Beleg>` | Auftrag, Geld | Büro | überzahlt nach Gutschrift | Rückzahlung | ja |
| `money-export-proof:<Auftrag>` | Auftrag, Geld | Büro | Rechnung mit Ausfuhr | Dokument | ja; kommt sofort, der Beleg erst Tage später |
| `money-register:<Beleg>` | Auftrag, Geld | Admin | Position verlangt Registrierung | Position geändert | ja |
| `money-bill:<Dokument>` | Auftrag oder Gesellschaft, Ausgaben | Büro | Lieferantenrechnung abgelegt | buchen | ja |
| `money-pay:<Ereignis>` | dito | Büro | 5 Tage vor Fälligkeit | bezahlt | ja |
| `money-rate:<Währung>:<Monat>` | Betreiber, Kurse | Admin | Kurs fehlt / 25. des Vormonats | Kurs erfasst | ja |

### Artikel, Vorlage, Frist, Wiederholung
| Schlüssel | Ort | Wer | Ab wann / Datum | Verschwindet durch | Sinnvoll? |
|---|---|---|---|---|---|
| `article-stock:<Artikel>` | Bestand | Büro | unter Mindestbestand / **Anlegedatum des Artikels (Fehler)** | Eingang, «Bestellt» | ja |
| `article-supply:<Artikel>` | Bestand | Büro | Ware fehlt für ein Abo / Tag zum Handeln | Eingang, «Bestellt» | ja |
| `template-confirm:<Vorlage>:<n>` (auch Artikel) | Fassungen | Konstruieren, nie wer freigab; gleicher Fehler wie `check` | Fassung wartet | Bestätigung | ja |
| `deadline:<Dokument>:<Ding>` | Fristen | Büro | Vorlauf erreicht | Auftrag läuft, neues Papier, «nicht mehr erinnern» | ja |
| `loop-missed` · `loop-stop` · `loop-return` | Auftrag, Wiederholung | Büro | verpasst · 2./3. Mahnung · 14 Tage vor Ende | Entscheid | ja |

### Menschen, Post, Betrieb
| Schlüssel | Ort | Wer | Ab wann / Datum | Verschwindet durch | Sinnvoll? |
|---|---|---|---|---|---|
| `msg:<Person>:<Anliegen>` | Person, Kommunikation | von aussen Büro; intern nur die Angesprochene | Eingang bzw. gewählter Zeitpunkt | Antwort, «Erledigt ohne Antwort» | ja; **das ist die freie Aufgabe** |
| `held:<Id>` | Gesellschaft | Büro | Anfrage aussortiert | Spam / kein Spam | ja |
| `proposal:<Ding>[:<Person>]` | Auf einen Blick | aus Mails Büro, eigene nur ich | Vorschlag offen | übernehmen, weglegen | ja |
| `unfiled:<Dokument>` | Referenz | nur wer freigab | ohne Bezug | Bezug | ja |
| `time:<Person>:<Art>:<Tag>` | Zeiterfassung | nur ich | Tag mit Lücke, Nachweis | nachtragen; nach 7 Tagen von selbst | ja |
| `time-admin:…` | Zeiterfassung | Admin | ab dem 5. Tag | dito | ja; Doppel, gewollt |
| `field:<Person>:<Feld>` · `pay-admin:…` · `pay-confirm:<Id>` · `pay-contract:<Id>` | Person, Lohn | ich · Admin | Angabe fehlt, gemeldet, Vertrag nicht unterschrieben | ausfüllen, bestätigen, Scan | ja; je Feld eine, in «Jetzt» richtig zusammengefasst |
| `legal:…` · `holidays:…` · `ai-cap:<Betreiber>` | Gesellschaft | Admin | Text fehlt oder veraltet · Feiertage · Tageslimit KI 80 % | erledigen; `ai-cap` um Mitternacht | `ai-cap` ist **keine Aufgabe** (niemand kann etwas tun), sondern eine Meldung |
| `pay-run` · `pay-file` · `pay-paid` · `pay-qst` · `pay-akonto` · `pay-federal` · `pay-rates` · `pay-tariff` · `pay-year` (R) | Gesellschaft, Lohn | Lohn-Admin | Lohnkalender | je die Handlung | ja |
| `pay-cert` · `pay-expense` · Anmeldungen EO, Suva, QST | Person, Lohn | Lohn-Admin | 31.1. · Quittung · Absenz | Papier, Bestätigung | ja |
| `pay-final` · `pay-pk-out` · `pay-fak-out` · `pay-suva-out` · `pay-uvg` · `pay-return` · `pay-access` · `pay-reference` · `pay-death` · `pay-cut` · `pay-void` · `pay-late` | Person, Lohn | Lohn-Admin | Austritt | je die Handlung | ja; `pay-late` kann heute niemand im ERP erledigen (Nachlauf nicht gebaut) |

**Was fehlt:** Offerte stellen · Anzahlungsrechnung stellen · Rechnung am Schluss · Offerte oder Rechnung gestellt, aber nie gesendet (keine Quelle; die Mahnung kommt trotzdem) · Unterschrift der Konformitätserklärung (Backlog N5) · Veranlagungsverfügung abgelegt, nicht gebucht (Backlog E6-2).

## 2 · Die Befunde mit Beleg

Nachgestellt in einer eigenen, leeren Datenbank mit dem Code vom Stand 1a67c3b9; alles zurückgerollt, Datenbank gelöscht.py`, `load.py`. Weder INEXXIO_PROD noch INEXXIO_DEV wurde aufgerufen.

**K1 – Der Auftrag verstummt (Geld).**
- Tatsache: `offers._FINAL_SQL` (offers.py:703–716) verlangt «Fertig bis» vorbei **und** Zusage oder Anzahlung. Bei `at_end` gibt es beides nie. `planning.closed` (:190–206) nennt den Auftrag zu Ende, sobald die Stücke abgeschlossen sind, die Rechnung zählt nicht. Protokoll:

| Verrechnung | angelegt | Offerte gestellt | Zusage | geliefert | + 30 Tage nach «Fertig bis» |
|---|---|---|---|---|---|
| am Schluss | Schritt | – | – | **keine Aufgabe** | **keine Aufgabe** |
| Offerte | **keine** | keine (bis Ablauf) | Schritt | **keine** | final-due |
| Anzahlung | **keine** | keine (bis Ablauf) | **keine** | **keine** | final-due |

- Bester Grund: Jede Quelle wurde mit ihrer Etappe gebaut; niemand prüfte je Auftrag das Ganze. «Warten auf den Kunden ist keine Aufgabe» stimmt, hier warten aber **wir auf uns**.
- Gegenrede: Büro: «Den geldwertesten Handgriff muss ich im Kopf haben.» Skeptiker: «Eine Papierliste mit Häkchen hätte das gezeigt.» Er hat recht.
- Lösung: Der Server kennt den nächsten Schritt schon (`offers._next`: offer, accept, deposit, invoice; heute nur für den Knopf). **Eine** Quelle `money-next:<Beleg>` daraus, Büro: «Offerte» ab Anlegen · «Anzahlung» ab Zusage · «Rechnung» sobald alles abgeschlossen ist (ohne Schritte und Stücke: «Fertig bis», sonst sofort; Mietperiode wie heute). `accept` ist Warten, also keine. `final-due` fällt weg. **4–5 h.** Dazu «gestellt, nicht gesendet» 1–2 h.
- **Wächter, der die Klasse schliesst:** Jeder nicht beendete Auftrag hat eine Aufgabe oder einen Satz «wartet auf …, seit». Beendet heisst: Arbeit fertig und (verrechnet oder «keine Rechnung»). 2 h. Der wichtigste Test dieses Teils.

**K2 – Vier Augen zu zweit.**
- `steps.view` sagt dem Admin «darf prüfen» (`checking.skilled`: Fähigkeit oder Admin). `tasks.may` (tasks.py) kennt nur die Fähigkeit. Gemessen mit Chef (Büro, Lager, Admin) und Schlosser (Bauen): beide sehen `check` als «!» «Niemand im Personal kann das», der Chef könnte es. Zwei Regeln für dieselbe Frage, ein Bug nach Leitbild.
- Grund: Der Admin sollte nicht mit jedem Schweissschritt überschwemmt werden. Richtig für `step`, falsch für «zweite Person».
- Lösung: `Task.admin = True` an `check`, `deviation`, `proof`, `template-confirm`; dort genügt das Recht. **1–1.5 h.**
- Bleibt offen und richtig: Macht der Chef es selbst und hat der andere die Fähigkeit nicht, kann es wirklich niemand. Dann hilft nur, dem Zweiten die Fähigkeit zu geben oder den Prüfpunkt in der Vorlage auf «wer es macht» zu setzen. Das ERP soll das nicht weichmachen. Bei zwei Leuten «jemand anderes» nur dort verlangen, wo es zählt (Tragendes, Kran).

**K3 – Reihenfolge.**
- `planning.since_of` (:40–47) liest Termin und «nicht vor», nie `order.due`. Die Akte §5 sagt «Auftrag bis X → X»; mit E14 ging das verloren. Zudem mischt die Regel zwei Sorten Datum: «wartet seit» und «muss bis». Ein altes ohne Termin schlägt immer das von morgen.
- `pieces._reorder` (:881) nimmt `a.created_at`: Ein Artikel von 2025 steht am Tag, an dem er knapp wird, zuoberst.
- Feed und «Jetzt» widersprechen sich: Der Feed nimmt `offered[0]` (feed-panel.tsx:271), «Jetzt» zuerst den eigenen Termin (now.py:120). Nachgestellt: Feed zeigt Auftrag 1, «Jetzt» Auftrag 2, am Handy untereinander.
- Lösung: **eine** Ordnung am Server (`tasks._order`): (1) Termin nennt mich und ist heute oder früher, (2) muss heute beginnen: Termin ≤ heute oder «Fertig bis» minus übliche Dauer ≤ heute (dieselbe Rechnung wie E15, sonst eine Woche), (3) nach Alter, (4) späterer Termin. Feed und «Jetzt» lesen beide nur sie. **3–4 h.** Datum bei «Nachbestellen» = letzte Bewegung oder Marke, 1 h (ohne Entscheid).
- `not_for`, `orphan`, Recht bleiben.

**K4 – Eine Aufgabe, eine Person.**
- `uq_task_focus_task`; `take` → 409 «hat schon jemand anderes». `tasks.view` blendet sie allen anderen aus. `let_go` gibt nur die eigene frei; auch der Admin kann eine fremde nicht lösen. `step_dates.people` ist dagegen eine Liste.
- Am Auftrag steht «Lea hat ihn», und erledigen darf dort jeder (nichts blockiert). Der Schaden: keine Zeit, kein Hinweis in der Liste, Krankheit = Aufgabe verschwindet.
- Grund: nie doppelt arbeiten; bei Mails und Zahlungen goldrichtig.
- Lösung (Entscheid 1 B): eindeutig bleibt «eine Person, eine Aufgabe» (Primärschlüssel); der zweite Index fällt. In der Liste wird Genommenes weiter **nicht** angeboten, ausser alle Halter fehlen heute (Absenz). Am Datensatz steht «Ueli ist dran. Mitmachen». **Nur an `step`**; Büro-Aufgaben und zweite Prüfung bleiben bei einer Person. 5–6 h mit Migration. Es entfallen: die Frage «Übernehmen», ein Admin-Hebel, eine Übergabe-Funktion.

**K5 – Zeit folgt der Aufgabe.**
- «Erledigt» ohne «Nehmen»: b1 hatte A, erledigte an B. Danach hat b1 weiter A, alle Zeit geht auf A (`takes: ['A']`).
- `tasks.settle` wird nur an sechs Stellen gerufen (steps 260, 283 · finish 256 · checking 176, 276 · invoices 629). Nach Mail, Zahlung, Nachbestellen, Mahnung bleibt der jüngste Eintrag in `task_takes` stehen: Nachgestellt mit «Nachbestellen», Aufgabe weg, Zeit läuft weiter auf den Artikel, bis die Person etwas Neues nimmt, auch am nächsten Morgen.
- R50 verspricht «Unzugeordnetes ist 7 Tage verteilbar». Das ist **nicht gebaut**, `SYSTEM_LOGIC.md` nennt R50 «gebaut». Befund, gehört in den Backlog.
- Folge: Kosten je Auftrag (E14) und gelernte Dauer (`leadtime.py:87` liest `task_takes`) sind nur so gut wie die Disziplin.
- Lösung: (a) Aufräumen **im Takt** (alle 5 Minuten, nur wenn jemand etwas hält): erledigt = losgelassen, für jede Art, höchstens 5 Minuten daneben; die sechs `settle`-Aufrufe fallen weg, damit auch die teure Rechnung bei jedem «erledigt». 2 h. (b) Entscheid 2 B: «Erledigt» an einem Schritt nimmt ihn, **wenn ich nichts habe**; habe ich etwas anderes, steht danach eine Zeile «Deine Zeit läuft auf ‹A›» mit «Hierher wechseln». 2–3 h. (c) In der Zeitkarte am Tag «Ohne Aufgabe 2:10» → «Zuordnen» (von, bis, Auftrag), zwei weitere Zeilen in `task_takes`, keine neue Tabelle, Stempel unberührt, nur eigene Tage bis 7 Tage. 5–6 h.
- Was nie zugeordnet wird (Besprechung, Fahrt, Putzen), bleibt ehrlich «Ohne Aufgabe». Das ist Gemeinkosten, kein Fehler. Kein Ziel «100 %».

**K6 – Tempo.** `tasks.view` rechnet jedes Mal alles neu; die Seite ruft `/tasks` **und** `/now`, beide voll. Lokal gemessen, 6 Schritte, 3 Stücke je Auftrag:

| Laufende Aufträge | Abfragen | Zeit je Aufruf |
|---|---|---|
| 0 | 50 | 0.07 s |
| 20 | 603 | 0.7 s |
| 100 | 2'763 | 3.3 s |
| 100 + 500 abgeschlossene, nicht verrechnete | 5'763 | 5.1 s |

- Grenzen der Messung: ein Rechner, Datenbank am selben Ort; auf Cloud Run nicht gemessen, je Abfrage kommt dort Netzweg dazu. Verrechnete alte Aufträge belasten `place` weniger; die Schritt-Quelle liest trotzdem jeden Auftrag, der je Schritte hatte.
- Teuerste: `finish._tasks` (rund 13 Abfragen je Auftrag), `steps._tasks` (`order_lock` rund 9), `place._register_tasks` (5). «Nehmen» rechnet zweimal, das erste «erledigt» einer Person mit Aufgabe ebenso.
- Lösung: je Lesedurchgang Stand, Beleg, Schloss eines Auftrags einmal (`core/reading` gibt es) und die Quellen in Stapeln laden; `/now` bekommt die schon gerechnete Ansicht; Beendete gar nicht laden. **8–12 h.** Ziel als Test: Abfragen wachsen nicht mit der Zahl der Aufträge. Kein Zwischenspeicher, keine Aufgaben-Tabelle: das wäre die zweite Wahrheit.

## 3 · Die Facetten

| Facette | Bester Grund für heute | Gegenrede | Urteil |
|---|---|---|---|
| **Abgeleitet statt angelegt** | Nie veraltet, nie doppelt, nie falsch abgehakt | Skeptiker: Was die Regel nicht kennt, sieht niemand (K1) | **bleibt**, mit Wächter «nie stumm» |
| **Freie Aufgabe** («Ruf Meier an») | gibt es: am Kollegen «Intern» schreiben, mit «In 1 Std. · Morgen 09:00 · Montag 09:00»; an mich selbst = Erinnerung; Antwort oder «Erledigt ohne Antwort» schliesst | UX: weiss niemand | bleibt; ein Satz in der Anleitung |
| «Halle fegen» | keine Sache mit Datensatz | Lean: Regelmässiges geht unter. Als Abo geht es nicht: die Wiederholung verlangt eine Position mit Preis (`domain/loop:131`) | Wer dran ist: interne Erinnerung. Geräte: Frist am Betriebsmittel. Sonst Plan an der Wand. Nichts bauen |
| **Zuteilen oder selbst nehmen** | Arbeitspsychologie: Wahl gibt Verantwortung; niemand muss verteilen | Vorarbeiter: «Den Kran macht Ueli, nicht wer zuerst tippt» | Selbst nehmen **bleibt**; gewünscht wird mit Name am Termin (steht bei ihr zuoberst), nie gesperrt |
| **Termin mit Person gegen Aufgabe** | Termin ist Plan, Nehmen ist Tatsache | zwei Namen, eine Aufgabe | richtig getrennt; K4 schliesst die Lücke |
| **Eine Aufgabe je Person** | Eine Sache zu Ende bringen; eindeutige Zeit | Büro springt zwanzigmal am Tag | bleibt; Büro muss für eine Mail **nicht** nehmen, antworten genügt |
| Unterbruch | neue nehmen ersetzt | zurück zur alten: heute über «Meine Aufträge», zwei Klicks | reicht |
| Pause, Feierabend | zählt nur gestempelte Zeit; am Morgen läuft sie weiter | falscher Auftrag am Morgen | bleibt; «Jetzt» zeigt meine Aufgabe zuoberst |
| Krankheit, Vertretung, Übergabe | – | Aufgabe weg für alle | K4 |
| **Dringend gegen wichtig** | ein Datum, keine Streitigkeiten | Fälliges morgen kommt zu spät | K3 |
| Blockierende Aufgabe (zweite Prüfung hält Stück auf) | Alter genügt meist | Lean: zuerst, was andere aufhält | Prüfung in Gruppe (2) von K3 einreihen, ohne Aufwand |
| Überfällige Flut | drei Zeilen, je Stelle eine | Büro mit 40 sieht drei, die Zahl nie | ruhig lassen; Regel 3 plus K1 zuerst. «Alle zeigen» erst, wenn jemand sucht |
| **Aufschieben** | Wer verschieben darf, verschiebt | Mitarbeitende: Farbe trocknet | Es gibt es: Termin am Schritt. Kein eigener Knopf; Mail: Erinnerung an mich |
| Warten auf Dritte | keine Aufgabe, solange man wartet | wer merkt, dass der Lackierer nicht liefert? | Termin am Schritt «auswärts»; Wächter aus K1 zeigt «wartet auf … seit» |
| **Geht nicht weiter** | – | Lean: Der wichtigste Knopf der Halle fehlt; heute steht die Aufgabe weiter zuoberst und der Nächste läuft hinein | Entscheid 4, 3–4 h (Vorbelegung wie `lib/note-draft`) |
| **Sichtbar, wer was hat** | keine Kontrolle unter Kollegen | in der Halle ohnehin sichtbar | am Schritt für alle, sonst nur Admin: gut so |
| «!» | ehrlich | lügt in K2 | nach K2 bleibt es |
| **Benachrichtigung** | Pull, Ruhe; ERP ist offen | offene Seite wird nicht frisch: nur eigene Änderungen, neue Mails und Rückkehr ins Fenster laden neu. Uelis «fertig» sieht Nico am stehenden Tablet nicht | **kein Push, keine Mail**; die Minutenabfrage (`messages/latest`) meldet auch «Aufgaben neu», 1–2 h, **erst nach K6** |
| Zahl am Symbol | sagt nur «hier» | «1» nach Nehmen verwirrte im Test | so lassen (B28 entschieden) |
| Erledigt-Rückmeldung | 60 s zurücknehmen, «Fertig» | wer den Auftrag gab, erfährt es im Verlauf | reicht |
| Viele kleine Aufträge | je Auftrag und Schritt eine | 20 kleine = 40 Mal «Nehmen» | Entscheid 2 B nimmt den Klick weg |
| Rosinenpicken | drei zur Wahl, älteste zuerst | geht über die Suche trotzdem | bei 2 bis 10 Leuten spricht man darüber. Nichts bauen, nichts auswerten |
| Neue Mitarbeitende | nur, was sie können | zeigte «Nichts für dich gerade» über drei Aufgaben (chrome3 Teil 2 A1) | Satz: «Du hast noch keine Aufgabe. Die nächsten:» 0.2 h |
| Lehrling | – | Fähigkeit ist ja oder nein, «unter Aufsicht» gibt es nicht | «Mitmachen» löst es: Er hilft mit, ohne die Fähigkeit; erledigen und prüfen tun andere. Entscheid 1 so bauen |
| **Wort** Aufgabe · Schritt · Arbeitsgang | Schritt = Teil des Ablaufs, Aufgabe = was jetzt jemand tun muss | «0 von 9 Arbeitsgänge» war unklar | zwei Wörter genügen; «Arbeitsgänge» gehört in Runde C |
| **KI** | bereitet vor, entscheidet und sortiert nie | könnte die Reihenfolge klug wählen | bleibt draussen: Eine Reihenfolge muss man in einem Satz erklären können |
| Gleichzeitigkeit | Sperre und eindeutiger Schlüssel; geprüft | Sperre hält bei 100 Aufträgen so lange wie die Rechnung (3 s) | mit K6 gelöst |

**Zwei Leute und zehn Leute**
| | 2 Personen | 10 Personen |
|---|---|---|
| Nehmen | fast unnötig zum Absprechen, nötig für die Stunden | nötig, sonst Doppelarbeit |
| Zweite Person | K2 trifft hier jeden Prüfpunkt | trifft nur, wenn Admin die einzige zweite ist |
| Eine Person fehlt | ihre genommene Aufgabe sieht der andere nicht; was nur sie kann, steht als Plan still | ihre genommene Aufgabe sieht niemand, sonst springt jemand ein |
| Reihenfolge | jeder hat fast alles: K3 entscheidet den Tag | verteilt sich nach Fähigkeit |
| Tempo | 20 Aufträge: 0.7 s | 100: untragbar |
Dieselben Regeln tragen beide Grössen, wenn K1 bis K6 erledigt sind. Kein Schalter «kleine Firma».

## 4 · Fünf Tage

**Schlosser (Ueli).** 07:00 Kommen, «Jetzt»: Träger 12, Bohren, gestern genommen. Läuft weiter, gut. 08:10 Nico hilft beim Einheben: **Zeit von Nico fehlt** (K4). 09:30 ruft der Chef: schnell zwei Konsolen. Ueli schneidet und tippt «erledigt», ohne zu nehmen: **40 Minuten stehen auf Träger 12** (K5). 11:00 Bohrbild passt nicht zur Zeichnung: **kein Knopf**, er sucht den Chef (Entscheid 4). 13:00 Schweissen, «jemand anderes prüft»: Chef sieht nichts, **das Stück liegt** (K2). 16:00 Halle fegen: «Ohne Aufgabe», richtig so. 16:30 Gehen.

**Büro (Lea).** 07:45 vier Mails, sie antwortet, ohne zu nehmen: gut, so soll es sein. 09:00 neuer Auftrag mit Offerte, Telefon klingelt, Offerte vergessen: **nichts erinnert sie** (K1). 10:30 Zusage von gestern mit Anzahlung: der Auftrag sagt «Wartet auf die Anzahlung – die Anzahlungsrechnung ist noch nicht gestellt», **nur wer ihn öffnet, liest es**. 13:30 Nachbestellen steht mit Datum 2025 zuoberst (K3). 15:00 geliefert, Rechnung am Schluss: **keine Aufgabe**; sie merkt es am Monatsende oder nie.

**Vorarbeiter (Marco).** Montag: Woche geplant, zwei Namen am Montageschritt, Warnungen gut. Dienstag 07:00 Nico krank: Woche zeigt «fehlt», aber seine genommene Aufgabe **sieht niemand in der Liste** (K4). Er sagt es Ueli mündlich, der arbeitet am Schritt ohne Zeit. Donnerstag: Auftrag «fertig bis Freitag» steht hinter drei alten ohne Datum (K3); er setzt Termine von Hand, das geht.

**Chef (Admin, bei zwei Leuten auch Büro).** Sieht alles, dazu wer dran ist. Morgens: Lohn, Kurse, Mahnung klar geordnet. Am Mittag fragt er Ueli, ob etwas zu prüfen sei, weil das ERP «Niemand kann das» sagt (K2). Abends will er wissen, was fertig und nicht verrechnet ist: **keine Antwort** (K1). Kosten je Auftrag: Zahlen da, wegen K5 zu tief.

**Lehrling (Nils, noch keine Fähigkeit).** «Jetzt»: nur seine eigenen Angaben, sonst Haltung. Korrekt, aber leer. Er hilft Ueli den ganzen Tag; seine Zeit steht unter «Ohne Aufgabe». Mit «Mitmachen» ohne Fähigkeit steht er am richtigen Auftrag, erledigen kann er nichts allein.

## 5 · Drei Grundmodelle, ehrlich

| | Heute: abgeleitet, selbst nehmen | Klassisch: Chef legt an und teilt zu | Mischform: abgeleitet, selbst nehmen, wünschen, mitmachen |
|---|---|---|---|
| Vergessenes | nur, was keine Regel kennt (K1) | alles, was der Chef vergisst | wie heute, mit Wächter |
| Aufwand | keiner | täglich 20 bis 40 Minuten Pflege (Schätzung der Runde, nicht gemessen) | keiner, Name nur bei Bedarf |
| Fehlt der Chef | läuft | steht | läuft |
| Klare Zuständigkeit | erst nach dem Nehmen | sofort | auf Wunsch sofort |
| Zwei an einer Arbeit | nein | ja | ja |
| Falsch abgehakt | unmöglich | jederzeit | unmöglich |
| Druck, Kontrolle | klein | gross | klein |
| Stunden | nur mit Disziplin | meist gar nicht | mit Netz (K5) |

**«Nehmt doch eine Liste mit Häkchen.»** Für zwei Leute und zehn Aufträge reicht sie, und in K1 schlägt sie uns heute. Sie verliert, sobald sich etwas ändert: Ein Häkchen weiss nicht, dass das Stück gesperrt, die Anzahlung offen oder die Rechnung storniert ist. **Wir lernen von ihr eines: Sie zeigt auch, was vergessen ging.** Darum der Wächter.

**Urteil: Mischform.** Sie ist zu neun Zehnteln gebaut.

## 6 · Arbeitsrecht und Datenschutz
- ArGV 3 Art. 26 verbietet Systeme, die das **Verhalten** überwachen sollen; aus anderen Gründen nötige müssen Gesundheit und Bewegungsfreiheit wahren. Die SECO nennt Leistungserfassung mit Mass erlaubt (Beispiel: Zahl produzierter Teile), Zeiterfassung mit Badge gilt nicht als Verhaltensüberwachung. BGE 130 II 425 (zitiert in der Wegleitung): nicht verboten, wenn durch **Organisation oder Planung der Arbeit** gerechtfertigt, verhältnismässig und die Leute **vorher informiert** sind.
- Unser Urteil: Stunden je Auftrag sind durch Preis und Planung begründet und grob genug. Heikel würde es mit Rangliste, Minuten je Stück und Person oder «Aktivität». Das gibt es nicht und kommt nicht. Heute sieht es die Person selbst und der Admin: richtig.
- **Nötig** (Wegleitung Ziff. 1, 3.3, 3.4): vorher informieren und anhören; wo Leistung und Verhalten schwer zu trennen sind, das Interesse kurz schriftlich begründen; Zugriff, Zweck und Aufbewahrung regeln. Eine Seite genügt: Zweck, wer sieht was, «Zuordnen» durch die Person, wie lange. Ob das schon geschehen ist, wissen wir nicht. **Offen und unsicher:** Einträge im Log und in `task_takes` bleiben heute unbegrenzt; für Kosten je Auftrag genügt später die Summe. Frist mit der Fachperson festlegen, kein Bau jetzt.
- Quelle, selbst gelesen: SECO, Wegleitung ArGV 3 Art. 26, Februar 2023, S. 326-1 bis 326-7, https://www.seco.admin.ch/dam/de/sd-web/8lyeSNQ1DUCs/ArGV3-Artikel-26-SECO-AB-2023-DE.pdf (gibt den Verordnungstext wieder; Fedlex selbst liess sich maschinell nicht lesen, den BGE haben wir nicht im Original gelesen).

## 7 · Die kleinsten Änderungen, nach Wirkung

| # | Was | Aufwand | Was wegfällt | Entscheid |
|---|---|---|---|---|
| 1 | **Geld-Lücke**: eine Quelle aus dem nächsten Schritt; Wächter «nie stumm» | 6–7 h | `final-due` und seine Sonderbedingung | nein |
| 2 | **Zweite Person**: Admin wird die Prüfung angeboten | 1–1.5 h | zweite Regel für dieselbe Frage | nein |
| 3 | Datum «Nachbestellen»; Satz statt «Nichts für dich gerade»; `ai-cap` als Meldung statt Aufgabe | 2 h | eine Sonderaufgabe | nein |
| 4 | **Eine Ordnung** für Feed und «Jetzt», mit «Fertig bis» | 3–4 h | zweite Sortierung in `now.view` | **3** |
| 5 | **Aufräumen im Takt**: erledigt = losgelassen | 2 h | sechs `settle`-Aufrufe | nein |
| 6 | **Tempo** | 8–12 h | doppelte Rechnung von `/now` | nein |
| 7 | **«Mitmachen»** am Schritt, auch ohne Fähigkeit; Aufgabe Abwesender wieder sichtbar | 5–6 h | ein eindeutiger Index; Wunsch nach Übergabe | **1** |
| 8 | **«Erledigt» nimmt mit**, wenn ich nichts habe; sonst Zeile «Hierher wechseln» | 2–3 h | viele Klicks auf «Nehmen»; Backlog H2 | **2** |
| 9 | **Zuordnen** in der Zeitkarte (R50 wird wahr) | 5–6 h | – | **2** |
| 10 | **«Geht nicht weiter»** = vorbelegte interne Nachricht | 3–4 h | – | **4** |
| 11 | Gestellt, nicht gesendet; Offenes Fenster lädt nach (nach 6) | 2–4 h | – | nein |

Summe 39–52 h. Aufwände sind Schätzungen aus dem Code. Reihenfolge: 1, 2, 3 sofort · 5, 6 · 4, 8, 7 · 10, 9, 11. Punkt 9 darf warten, bis echte Stunden in Preise fliessen.

## 8 · Bewusst nicht
- **Freie Aufgabe als eigenes Ding** mit Häkchen und Status: die interne Nachricht kann es; ein zweiter Ort für Arbeit wäre das Ende von «Eine Liste».
- **Zuteilen, Prioritäten, Punkte, Ranglisten, Zeitvorgaben je Schritt.**
- **Push und Sammelmail**: Arbeitszeit bleibt Arbeitszeit. Was wirklich eilt, ist ein Anruf.
- **«Nehmen» in der Liste** (R78 bleibt): erst sehen, dann nehmen.
- **Zeit raten** (rückwärts verteilen): eine falsche Zahl ist schlimmer als «Ohne Aufgabe».
- **Aufgaben-Tabelle oder Zwischenspeicher** für das Tempo.
- **Aufgaben automatisch entziehen** beim Gehen: Ueli macht morgen weiter.
- **Eigene Regeln für kleine Teams.**
