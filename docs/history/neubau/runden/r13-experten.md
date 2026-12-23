# R13 · Expertenrunde: vereinfachen · drei Prozessfragen · Buchhaltung vorsehen

Stand 18.12.2026 · reine Konzeptarbeit, das Repo ist nur gelesen. Grundlage: r9-synthese (Fassung 8), r9-faelle,
r10-nummer, r10-entscheide, r12-entscheide, r12-prozess (Modell C, gutgeheissen), r12-feed, r12-treuhand, CLAUDE.md.

Runde: **WM** Werkstattmeister Kranbau/Schweissen (EN 1090) · **QM** Qualität (ISO 9001, EN 1090/ISO 3834,
MaschVO 2023/1230) · **PA** Prozess-/Softwarearchitekt · **PD** Produkt-Design · **TH** Treuhänder/Steuerberater ·
**EI** Einsteiger · **RT** Red Team. **G1** robust · **G2** einfach · **G3** günstig.

## Kurz für den Inhaber

1. **Es gibt am Ende EIN Grundelement: den Schritt.** Dazu zwei Ränder, Start und Schluss. Alle 13 Werkstattwörter
   sind ein Schritt mit bestimmten Einträgen, ein Rand oder eine Handlung, die es ohnehin gibt.
2. **Arbeiten und Zuschneiden waren nur im Code verschieden:** Zuschneiden *teilt* eine Stange, Arbeiten *verbraucht*.
   Seit «Menge kleiner als der Inhalt → der Rest bleibt» eine Regel des Materials ist, ist es derselbe Schritt.
3. Fünf weitere Zusammenlegungen tragen am meisten: **eine Frist** («gültig bis» an einem Dokument), **ein Termin**
   (an Start, Schritt oder Schluss), **ein «Womit»** (Material und Hilfsmittel), **ein Zustand** (nur «gesperrt» und
   «verschrottet» sind gespeichert) und **ein Beleg-Ort** (Auftrag *oder* eigene Gesellschaft).
4. Gezählt: **≈ 103 Begriffe und Werte → ≈ 40** (Tabelle A.4).
5. Zweite Person: **der nächste Schritt wartet, je Stück**; wer trotzdem weitermacht, wird nicht abgewiesen, es
   steht als Abweichung da und der Schluss hält. Am Samstag schweisst der Schweisser alle Stücke fertig.
6. «Nicht nötig» dürfen **Büro und die Person am Schritt** sagen, mit Namen. Fällt dadurch eine Prüfung weg,
   braucht es eine zweite Person.
7. Fähigkeiten: **sieben Tätigkeiten** – Büro · Lager · Bauen · Schweissen · Elektrik · Konstruieren · Kranprüfung.
   «Prüfer» als eigene Fähigkeit streichen wir; Schweissen und Kranprüfung brauchen ein gültiges Zeugnis.
8. Buchhaltung: Wir respektieren deinen Entscheid. Vorsehen heisst jetzt: **jedes Geldereignis hat eine feste Form mit
   Steuercode, lückenloser Nummer je Gesellschaft und Periode.** Daraus entstehen später die Buchungen von selbst.

---

## A · Vereinfachen, generalisieren, konsolidieren

### A.1 Die 13 Werkstattwörter im Modell C

**Frage des Inhabers: «Warum sind Arbeiten und Zuschneiden unterschiedliche Elemente?»**
**PA:** «Aus einem Code-Grund. Zuschneiden nimmt eine Teilmenge aus einer Stange; es entstand ein Rest und ein neues
Stück. Arbeiten verbrauchte ganze Teile. In der Halle ist beides ‹ich mache etwas und nehme Material›. Seit Regel 4
(Fassung 8) wird ‹Menge < Inhalt → Rest bleibt› am **Material** entschieden, nicht am Schritt. Damit ist der Grund weg.»
**WM:** «Einverstanden. Der Sägeplan ist eine Unterlage, die Länge ist die Menge im Material. Mehr ist es nicht.»

| Wort (Fassung 8) | im Modell C | Eintrag, der die Wirkung trägt | Element |
|---|---|---|---|
| Arbeiten | Schritt | Was · Wer (leer = Arbeit mit Zeit) | **Schritt** |
| Zuschneiden | Schritt | Womit: «0.6 m Rundrohr» (Menge aus Inhalt, Rest bleibt) | **Schritt** |
| Prüfen | Prüfpunkt an einem Schritt; ein Schritt nur mit Prüfpunkten ist «Prüfen» | Prüfpunkt · Wer prüft · Wenn nicht gut | **Schritt** |
| Bringen | Schritt mit Ziel | Wo: «nach Lager B3», Ziel-Scan ist die Quittung | **Schritt** |
| Auswärts | Schritt | Wo: auswärts bei Partei X (Kosten über den Beleg) | **Schritt** |
| Neues Stück | Start | Stücke «entstehen neu» (Artikel + Fassung) | **Start** |
| Eingang | Start | «kommen vom Lieferanten»; Los und Zeugnis verlangt die Nachweisstufe des Artikels, nicht die Vorlage | **Start** |
| Ausbauen | Start | «kommen aus einem Stück» (das Greifen eines verbauten Stücks ist das Aufheben, wie heute) | **Start** |
| Aussondern | Folge eines Prüfpunkts oder Schluss | «Wenn nicht gut: sperren» · Schluss «gesperrt \| verschrottet» | **Prüfpunkt / Schluss** |
| Rechnung | kein Schritt | Start «Geld vorher», Schluss «Rechnung»; der Beleg läuft als Spur daneben | **Start / Schluss** |
| Dokument | kein Schritt | Prüfpunkt «Unterschrift», Papiere am Schluss, Unterlagen am Schritt | **Prüfpunkt / Schluss** |
| Zählen | eine Vorlage «Inventur» | Start «Stücke am Ort X», Prüfpunkt Zahl mit Soll = Bestand, nicht gut → zweite Person | **Schritt** |
| Teilauftrag | eigener Auftrag | der Schritt wartet auf sein Material («Nichtverfügbarkeit ist kein Zustand») | – |

**Ergebnis: ein Grundelement (Schritt), zwei Ränder (Start, Schluss).** Start und Schluss sind keine Schritte,
weil sie etwas anderes tun: Der Start bestimmt, *welche* Stücke durchgehen. Der Schluss gilt für jedes Stück, auch
das gesperrte, und ist das Tor. **Sie benutzen aber dieselben Einträge** (Womit, Wo, Prüfpunkt, Papier).

*Uneinig – Zählen:* PA will Inventur als gewöhnliche Vorlage (Protokoll, Aufgabe, zweite Person gibt es dann
umsonst). WM: «Für die Jahresinventur ja. Fürs schnelle Nachzählen eines Fachs ist ein Auftrag zu schwer.» Einigung:
Nachzählen eines einzelnen Stücks = **Berichtigen** am Stück (Tatsache mit Grund, die es schon gibt), Inventur = Vorlage.
Ein drittes Element «Zählen» braucht es nicht.

### A.2 Die Einträge eines Schritts – auch dort zusammenlegen

| Vorher (r12 + Fassung 8) | Nachher | Warum |
|---|---|---|
| Material «Nimmt» **und** Hilfsmittel «mit» | **Womit** (Artikel + Menge). Ist der Artikel ein Betriebsmittel, wird er *belegt*, nicht verbraucht | Ein Eintrag; die Wirkung folgt aus dem Artikel. Bringt die Belegungs-Warnung zurück, die r12 verlor (Presse, Hebebühne, Entscheid F2) und den Rückwärtsblick für Prüfmittel (#58) |
| Anleitung (Text) **und** Unterlagen (Dokumente) | **Was** (Titel + Beschreibung) · **Unterlagen** | «Anleitung» ist die Beschreibung des Schritts, kein eigener Begriff |
| 7 Antwort-Arten (✓, Ja/Nein, Auswahl, Zahl, Text, Foto, Unterschrift) | **5 Prüfpunkt-Formen**: Ja/Nein · Zahl · Text · Foto · Unterschrift | ✓ ist «Schritt erledigt», Auswahl gab es nur für Weichen. **Text** fehlte in r12 (Seriennummer Fremdgerät, #49) |
| Prüfpunkt mit Soll **und** «nur festhalten» (Spannweite) | **ein Prüfpunkt; ohne Soll kann er nicht «nicht gut» sein** | Aufmass und Seriennummer sind Prüfpunkte ohne Soll |
| ⛨ Pflicht · frei · zu zweit (Absicherung) | entfällt: **jeder Prüfpunkt ist Pflicht**, «Wer prüft: wer es macht \| jemand anderes» | Absicherung war ein zweites Wort für «Prüfpunkt» + «wer prüft» |
| weiter · nochmal ab X · nacharbeiten · endet, höchstens n×, danach sperren/verschrotten | **nacharbeiten (höchstens n×) · sperren** | wie r12; «verschrotten» entscheidet der Mensch als Aufgabe |
| Termin am Schritt (Vorlage) | Termin gehört dem Auftrag (siehe A.3) | eine Vorlage hat kein Datum |

Ein Schritt hat damit **sieben Einträge**: Was · Wer · Prüfpunkte · Womit · Wo · immer/manchmal · Unterlagen.
Im Normalfall sieht man drei (Was, Wer, Prüfpunkt).

### A.3 Weitere Zusammenlegungen, je Aspekt

| # | Vorschlag | einfacher | verloren | Risiko | Empf. |
|---|---|---|---|---|---|
| V1 | **Stück, Inhalt, Los** statt Instanz · Einzelinstanz · Gebinde · Charge · Los · Material mit Inhalt. Gebinde = Stück mit Inhalt; Charge heisst überall **Los** (das Feld am Eingang «Los / Charge-Nr.», weil das Zeugnis «Charge» sagt). Nachweisstufe: einzeln · Los · ohne | 7 Wörter → 3; ein Etikett-Muster | nichts (Instanz als Gruppe war schon gestrichen) | ein Wort weniger als die Norm benutzt; im Feldnamen gelöst | **übernehmen** |
| V2 | **Zustand eines Stücks ist Ableitung.** Gespeichert sind nur die Tatsachen «gesperrt (Grund)» und «verschrottet»; Im Prozess, Verbaut, Verkauft, Freigegeben folgen aus Auftrag, Ort und Eigentum | 6 gespeicherte Zustände → 2 Tatsachen; kein Status kann der Wirklichkeit widersprechen | nichts; die Wörter bleiben in der Anzeige | Abfrage teurer (Projektion als Zwischenspeicher, Regel 20) | **übernehmen** |
| V3 | **«Aussortiert» = «gesperrt».** r12 führt «aussortiert» als eigenen Begriff ein, gemeint ist «gesperrt» | 1 Begriff weniger; derselbe rote Zettel | – | – | **übernehmen**; Verb «sperren», Zustand «gesperrt» |
| V4 | **Ausgang wird nicht gewählt**: alle Stücke gut = erfüllt, einige = teilweise, keines = gescheitert | 3 Einstellungen → 0 | ein «gescheitert trotz guter Stücke» (Kunde zahlt nicht) – das zeigt der Beleg | – | **übernehmen** |
| V5 | **«Abweichung» hat drei Bedeutungen** (anders als die Fassung · Auftrag mit gesperrten Stücken · Befund). Neu: **Abweichung** = im Auftrag anders gemacht als die Vorlage, mit Grund; **Befund** = Prüfpunkt nicht gut; ein Auftrag mit gesperrten Stücken ist ein gewöhnlicher Auftrag (Grund Pflicht) | ein Wort, eine Bedeutung | das Wort «Abweichungsauftrag» | QM: ISO 9001 10.2 spricht von «Nichtkonformität» – Befund deckt das | **übernehmen** |
| V6 | **Ein Termin**: ein Datum (oder von–bis) an **Start** (= «nicht vor»), **Schritt** (= «am», belegt Personen und Womit) oder **Schluss** (= «fertig bis»). Ersetzt «ab \| bis» am Auftrag und «am» am Schritt | 2 Formen → 1; die Bedeutung folgt aus dem Ort | – | «nie beide» (heute) fällt; Start *und* Schluss mit Datum sind dann erlaubt | **übernehmen** |
| V7 | **Eine Frist: «gültig bis» an einem Dokument.** Schweisszeugnis, Kalibrierschein, MFK-Bericht, Kranprüfprotokoll, ISO-3834-Zertifikat, Offerte. Ein Prüfintervall am Artikel *füllt* nur das «gültig bis» vor, wenn das Protokoll entsteht. Fällig → Aufgabe «Starten» an dem Ding, an dem das Dokument hängt. Ein Kalender-Auslöser (internes Audit) ist ein Dokument an der Gesellschaft | Intervall, gültig bis, Kalender, Kompetenz-Ablauf → **1 Form**; Auslöser einer Vorlage nur noch **Hand · Frist** | **Fristen nach Zählerstand** (Kompressor 500 h, #63) | 2–3 Geräte; Zähler-Frist = Notiz an der Anleitung oder geschätztes Datum | **übernehmen**; Zähler bewusst weg |
| V8 | **Wiederholung = Frist** (K13 vereinen): ein Auftrag mit vereinbartem Geld setzt sein eigenes «nächstes Mal»; Unterschied nur «startet selbst» (Geld vereinbart) vs. «bietet an» | eine Mechanik statt zwei | heutige gebaute Wiederholung muss umziehen | **RT dagegen**: «Die Wiederholung zahlt heute Rechnungen. Umbauen, was funktioniert, ist G3-Verletzung.» | **später**, nicht im ersten Neubau |
| V9 | **Teilauftrag und Projekt** gibt es nicht. Ein Auftrag kann **«gehört zu»** einem anderen zeigen; Stunden, Kosten und Fortschritt rechnen sich hoch (Ableitung) | 3 Begriffe → 1 Verweis | Abhängigkeit «erst wenn» zwischen Aufträgen – ersetzt durch Material, auf das der Schritt wartet | Fremdleistung ohne Material (Elektro-Subunternehmer) wartet auf nichts → als Schritt «Elektro (auswärts)» mit Prüfpunkt «fertig?» | **übernehmen** |
| V10 | **Beleg hängt an einem Auftrag *oder* an der eigenen Gesellschaft** (Miete, Versicherung, Software, Leasing). Löst den Widerspruch Z2/J7 aus r12-treuhand | ein Zahlungsweg für alle Kreditoren | – | Gemeinkosten-Belege brauchen eine Angabe «wofür» (Kostenart) | **übernehmen** (Voraussetzung für C) |
| V11 | **Zu zweit – ein Satz statt dreier Listen**: zu zweit, wenn *Geld hinausgeht* (Zahlungsdatei), *eine Prüfung wegfällt oder sich ändert* (Fassung, «nicht nötig», Prüfpunkt überspringen) oder *ein Wert ab CHF 500 verloren geht* | 3 feste Regeln + ⛨-Regel → 1 Satz | – | – | **übernehmen** |
| V12 | **Tore**: drei (Stück hinaus, Papier/Geld hinaus, Fassung gilt) → **Schluss** (Stück und Papier hinaus nur geprüft) + **Freigabe** (Fassung). Geld hinaus fällt unter V11 | 3 Begriffe → 2 vorhandene | das Wort «Tor» für Bauende | – | **übernehmen**; «Tor» bleibt Code-Wort, nie Oberfläche |
| V13 | **Vorlage = Teil der Artikel-Fassung** (eine Freigabe für Zeichnung und Ablauf) | eine Freigabe, wo es einen Artikel gibt | – | Service, Inventur, Kalibrieren haben keinen Artikel → zwei Wege (Bug nach Leitbild) | **nicht übernehmen**; Vorlage bleibt eigenes Ding mit Fassung, Artikel zeigt auf sie |
| V14 | **Am Schritt nur ein Verb**: «‹Schritt› erledigen». Erledigt ist ein Schritt, wenn seine Prüfpunkte beantwortet sind; ohne Prüfpunkt ein Tipp. Scan ist Teil davon. «Gegenprüfen» ist dasselbe Verb für die zweite Person | 5 Verben (Erfassen, Scannen, Befund erfassen, Gegenprüfen, Erledigt) → 1 | – | – | **übernehmen** (passt zu r12-feed Regel 6) |
| V15 | **Fähigkeit ≠ Recht**: Fähigkeit sagt, wer eine Arbeit *kann* (Aufgaben); Rolle (admin · employee · user) sagt, wer *darf*. Kein Mischen («Verrechnen» war beides) | eine Achse je Frage | – | – | **übernehmen**, siehe B.3 |
| V16 | **Geldort wie Ort** (Bank, Kasse, Stripe als Dinge, zwischen denen Geld sich bewegt) | Kasse, Bank, Stripe-Durchgang einheitlich | – | eleganter als nötig | **für C vormerken**, nicht jetzt |

### A.4 Vorher → nachher (gezählt: Begriffe und Werte, die man kennen muss)

| Aspekt | vorher (Fassung 8 / heute) | Zahl | nachher | Zahl |
|---|---|---|---|---|
| Bauteile der Vorlage | 13 Wörter, 5 Familien | 18 | Schritt · Start · Schluss | 3 |
| Einträge am Schritt | Wort, Titel, Kompetenz, «nicht wer», Antwort, Messgrösse, Einheit, gut bis, Folge, ⛨, einmal/je Stück, Termin, Hilfsmittel, Material, Grund, Anleitung, Unterlage, nur wenn | 18 | Was · Wer · Prüfpunkte · Womit · Wo · immer/manchmal · Unterlagen | 7 |
| Antwort-/Prüfformen | 7 | 7 | Ja/Nein · Zahl · Text · Foto · Unterschrift | 5 |
| Folgen und Weichen | weiter, nochmal ab, nacharbeiten, endet, n×, Startfrage, nur wenn, Gabelung, gleichzeitig | 9 | nacharbeiten (n×) · sperren | 2 |
| Absicherung / Tore | frei, Pflicht, zu zweit, 3 Tore, 3 feste Regeln | 9 | wer prüft (selbst/andere) · «zu zweit»-Satz · Schluss · Freigabe | 4 |
| Stück und Menge | Instanz, Einzelinstanz, Gebinde, Charge, Los, Inhalt, Material mit Inhalt | 7 | Stück · Inhalt · Los | 3 |
| Zustände | 6 Stück-Status + 3 Ausgänge | 9 | gesperrt · verschrottet (gespeichert), Rest abgeleitet | 2 |
| Auftragsformen | Auftrag, Teilauftrag, Abweichungsauftrag, Projekt, Wiederholung | 5 | Auftrag · «gehört zu» · (Wiederholung bis V8) | 3 |
| Fristen und Termine | ab, bis, am, Intervall, gültig bis, Zähler, Kalender, Kompetenz-Ablauf | 8 | Termin · gültig bis | 2 |
| Wer | 8 Kompetenzen + «Prüfer» + verantwortliche Person | 10 | 7 Fähigkeiten | 7 |
| Wort «Abweichung» | 3 Bedeutungen | 3 | Abweichung · Befund | 2 |
| **Summe** | | **≈ 103** | | **≈ 40** |

Was dabei **nicht** verschwindet: Fassung, Freigabe, Los/Zeugnis, Eigentum, Beleg mit Stufen, Protokoll, Lebenslauf.
Das sind keine Begriffe für den Vorlagenbau, sie tauchen erst auf, wenn man ändert oder nachschaut.

---

## B · Drei offene Fragen zum Prozessmodell

### B.1 Zweite Person prüft: wartet der nächste Schritt oder nur das Hinausgehen?

**Praxis (WM):** Die Sichtprüfung einer Naht hat einen Zeitpunkt: *bevor* etwas sie verdeckt (Schleifen, Verzinken,
Lack, Einbau). Danach ist sie nicht mehr prüfbar, und Nacharbeit wird teuer.
**Norm (QM):** EN 1090-2 und ISO 3834 verlangen Prüfungen nach Plan, mit Zeitpunkt, und eine Bewertung vor dem
Weiterverarbeiten. Eine Unabhängigkeit des Prüfers vom Schweisser verlangen sie nach unserem Verständnis nicht
allgemein – das hängt an Ausführungsklasse und Prüfplan (Zertifizierungsstelle bestätigen, Teil G2 aus r9).
Die MaschVO verlangt Prüfungen vor dem Inverkehrbringen, keine bestimmte Person.
**Haftung (QM/TH):** Haftbar ist der Hersteller, nicht der Prüfer. Entscheidend ist der Nachweis, dass *vor dem
Verdecken* geprüft wurde, nicht nur vor der Auslieferung.

| Variante | Samstag-Fall | G1 | G2 | Risiko |
|---|---|---|---|---|
| (a) nächster Schritt wartet, **je Stück** | Schweisser schweisst alle Stücke fertig; erst Schleifen/Verzinken dieser Stücke wartet bis Montag | + | + | – |
| (b) nur der Schluss wartet | weiterarbeiten | – | o | fehlerhafte Naht wird verzinkt; Prüfung am verdeckten Teil wertlos |
| (c) je Prüfpunkt «spätestens vor Schritt X» | flexibel | + | – | eine Einstellung mehr in jedem Prüfpunkt |

**Empfehlung (a), mit zwei Ergänzungen, die keine neue Regel sind:**
1. **Was geschah, wird nie abgewiesen** (Fassung 8, Regel 19): Schleift jemand trotzdem, steht «vor der Prüfung
   gemacht» als Abweichung mit Namen da, und der Schluss hält, bis geprüft ist. Das System hält keine Hand fest.
2. **Prüfen am Foto** (Entscheid F5): Bei gewöhnlichen Nähten prüft die zweite Person auch von zu Hause; tragende
   Nähte und Kranprüfung nur vor Ort.
Damit ist der Samstag selten ein Halt: Die Wartezeit trifft nur das einzelne Stück, und nur beim nächsten Schritt.
**WM:** «Damit kann ich leben. Am Samstag schweisse ich, am Montag schleift ohnehin jemand anderes.»
**RT:** «Ist (a) zu streng, prüfen die Leute ‹selbst›, um nicht zu warten.» → Gegenmittel: Die Wahl
«selbst/andere» steht in der Vorlage, nicht am Schritt im Auftrag; ändern = Fassung = zu zweit (V11).

### B.2 «Manchmal»: Wer darf «nicht nötig» sagen?

**Praxis (WM):** Ob verzinkt wird, weiss oft das Büro beim Anlegen (Kunde will roh). Ob die Kolbenstange gerichtet
werden muss, weiss nur, wer den Zylinder offen hat.
**Norm (QM):** ISO 9001 8.5.1 verlangt beherrschte Bedingungen, keine bestimmte Stelle. Wichtig ist, dass der
Verzicht **geplant oder begründet und nachvollziehbar** ist: wer, wann, warum.
**Haftung (TH):** Steht der Schritt in der Offerte (Preis), ist «nicht nötig» auch eine Geldfrage.

| Variante | G1 | G2 | Problem |
|---|---|---|---|
| (a) nur Büro beim Anlegen | + | – | der Befund kommt erst in der Halle; Rückfrage ans Büro für jeden Zylinder |
| (b) auch die Person am Schritt | o | + | Hintertür, wenn der Schritt Prüfpunkte trägt |
| (c) beide, mit Namen und Grund; **fällt dabei ein Prüfpunkt weg, zu zweit** | + | + | – |

**Empfehlung (c).** Gleiche Regel wie überall (V11): Eine Prüfung fällt nie durch eine Person allein weg.
Damit darf ein «manchmal»-Schritt auch Prüfpunkte tragen (Schichtdicke *im* Schritt Verzinken) – r12 verlor das
(Verlust Nr. 8). Ist der Schritt im Beleg verrechnet, entsteht die Aufgabe «verrechnen?» am Beleg (Fassung 8,
Regel 18). «Nicht nötig» lässt sich bis zum Schluss zurücknehmen.
**EI:** «Ein Satz: ‹Nicht nötig – wer, warum›. Das verstehe ich.»

### B.3 Die Liste der Fähigkeiten

**Personenwort oder Tätigkeitswort?** PD und EI: **Tätigkeit.** «Wer: Schweissen» liest sich als «wer schweissen
kann»; Personenwörter müssen gegendert werden (Schweisser·in, Monteur·in) und klingen nach Stellen, nicht nach
Können. Ein Zeugnis bescheinigt eine Tätigkeit (ISO 9606: Prozess, Werkstoff, Lage), keine Person. WM hält Personen-
wörter für natürlicher in der Halle → **Kompromiss: Tätigkeit, Überschrift «Wer kann das?»**.

| r12-Vorschlag | heute | Befund | Vorschlag |
|---|---|---|---|
| Werkstatt, Monteur | Bauen | **doppelt**: dieselbe Arbeit, verschiedener Ort; der Ort steht am Schritt («Wo: beim Kunden») | **Bauen** |
| Lager | Bewegen | gleich; «Bewegen» kollidierte nur mit der Familie, die es nicht mehr gibt | **Lager** (inkl. Transport) |
| Büro | Kommunizieren, Verrechnen | bei 10 Leuten dieselben Personen; wer Geld *hinausgeben* darf, ist ein **Recht**, keine Fähigkeit (V15) | **Büro** |
| Schweisser | Schweissen | Nachweis nötig | **Schweissen** ⓘ Zeugnis |
| Elektriker | Elektrik | Steuerung, EN 60204-1; Hausinstallation braucht Bewilligung (NIV) – liegt beim Elektro-Subunternehmer | **Elektrik** |
| Prüfer | Prüfen | **streichen**: «Prüfen» ist jeder Prüfpunkt; geprüft wird von «selbst» oder «jemand anderes». Eine eigene Fähigkeit braucht nur eine Prüfung mit Qualifikation | – |
| – | Kranprüfung | **bleibt**, mit Nachweis (sachkundige Person, Kurs/Ausweis) | **Kranprüfung** ⓘ Nachweis |
| **fehlt** | – | Zeichnung, Risikobeurteilung, technische Unterlagen, Betriebsanleitung (MaschVO Anhang IV); wer Vorlagen und Fassungen baut | **Konstruieren** |

**Ergebnis: Büro · Lager · Bauen · Schweissen · Elektrik · Konstruieren · Kranprüfung (7).**

**Ablauf von Zeugnissen (mit V7 – eine Frist):**
- Ein Schweisszeugnis ist ein **Dokument mit «gültig bis»** an der Person; die Fähigkeit gilt an Tagen mit gültigem
  Dokument (Fassung 8, Regel 24).
- ISO 9606-1 verlangt zusätzlich eine **Bestätigung alle 6 Monate** (der Schweisser hat im Geltungsbereich
  geschweisst), dazu Verlängerung nach 2 oder 3 Jahren – Form und Wahl der Variante mit der Zertifizierungsstelle
  klären. Im Modell: Die Bestätigung ist ein kleines Dokument (Unterschrift der Schweissaufsicht) mit «gültig bis»
  = +6 Monate. Gültig ist die Fähigkeit bis zum früheren der beiden Daten. **Das Log liefert den Beleg**: Schritte mit
  «Schweissen», die die Person in den letzten 6 Monaten erledigt hat, schlägt das System für die Bestätigung vor.
- **Schweissaufsicht** (ISO 14731) ist für EN 1090 ab EXC2 Pflicht. QM: als *Rolle* (eine benannte Person, die
  bestätigt und WPS freigibt), nicht als Fähigkeit für Aufgaben – ausser die Runde lernt, dass Aufgaben an sie gehen
  müssen. **Offen, Frage 1.**
- Ausweise für Betriebsmittel (Stapler, Hebebühne, Fahrausweis C/BE) sind später ein «braucht Nachweis» am
  Betriebsmittel, nicht eine Fähigkeit.

**Selbstprüfung und EU-Maschinenverordnung (QM):** Die Einstellung «selbst | jemand anderes» je Schritt ist mit
der MaschVO vereinbar; für Hebezeuge für Lasten gilt nach unserem Verständnis die interne Fertigungskontrolle
(Modul A), ohne benannte Stelle – bestätigen lassen. Was die MaschVO sicher verlangt, deckt der **Schluss**: Die
Konformitätserklärung unterschreibt eine bevollmächtigte Person (Recht, nicht Monteur) und nur, wenn jeder
Prüfpunkt gut ist; technische Unterlagen 10 Jahre ab Inverkehrbringen. Neu zu beachten: Ein **wesentlicher Umbau**
einer bestehenden Maschine (Fahrzeugbau, Kranumbau) macht INEXXIO zum Hersteller → Umbau-Vorlagen tragen den
Prüfpunkt «wesentliche Veränderung?» (Ja → Konformitätserklärung im Schluss).

---

## C · Buchhaltung wird selbst gebaut

**Das Risiko, einmal:** Eine eigene Buchhaltung trägt INEXXIO allein: Fehler in MWST oder Abschluss fallen erst bei
der ESTV-Kontrolle oder der Revision auf, und jede Satz-, Formular- und Gesetzesänderung ist Pflege für immer. Darum
gehört ein Jahr **Parallelbetrieb mit einem Treuhänder** zur Einführung, nicht als Kür.

Danach gilt der Entscheid. **TH:** «Gut. Dann bauen wir sie so, dass sie nichts erfindet, sondern liest, was das ERP
schon weiss.»

### C.1 Leitsatz

**Die Buchhaltung ist eine Folge der Geldereignisse – wie alles andere eine Ableitung, aber festgeschrieben.**
Jedes Geldereignis erzeugt beim Entstehen seine Buchungen nach einer Kontierungsregel und schreibt sie ins
**Journal** (append-only, wie das Log). Eine Korrektur ist eine Gegenbuchung. Festgeschrieben und nicht abgeleitet,
weil eine geänderte Regel frühere Buchungen nie still ändern darf (GeBüV) – dasselbe Muster wie
`settle_lines` am Beleg. Von Hand gebucht wird nur, was kein Ereignis hat (Abschreibung, Abgrenzung, Eröffnung).

### C.2 Minimaler Kern und woher er kommt

| Teil | entsteht automatisch aus | gibt es heute? | neu nötig |
|---|---|---|---|
| Doppelte Buchführung, Journal | jedem Geldereignis | Log append-only ✓ | Tabelle `journal`: Soll, Haben, Betrag, Steuercode, Gesellschaft, Periode, Bezug |
| Kontenplan KMU (Kontenrahmen KMU) | – | – | **Daten** der Gesellschaft mit Stichtag (wie `pay_rates`), nicht Code |
| Debitoren | Rechnung, Anzahlung, Gutschrift, Ausbuchung, Überzahlung, Zahlung (bar, QR, Stripe) | Beleg ✓ | Rechnungsart, Steuerpunkt |
| Kreditoren | Lieferantenrechnung, Einfuhr (Veranlagungsverfügung), Bezugsteuer, Gemeinkosten | Lieferantenrechnung ✓ | **Beleg an der Gesellschaft** (V10), Einfuhr, Kostenart |
| Bank | camt.053/054 (Abgleich über QR-Referenz), Zahlungsdatei pain.001 | pain.001 Lohn ✓ | camt-Import, Kreditoren-Zahlungslauf |
| Lohn | Lohnlauf (Lohnarten, AG-Beiträge), Zahlungsdatei, AHV-Akonto, Spesen | **alles gebaut** ✓ | Zuordnung Lohnart → Kontoart |
| MWST-Abrechnung | Journal nach Steuercode → Ziffern (200, 220/221, 289, 302 …, 383, 400/405) | Sätze ✓ (ohne Datum) | Steuercodes mit Gültigkeit; effektiv **oder** Saldo als Einstellung |
| Lager, angefangene Arbeiten | Stichtagsliste aus Stücken × Einstand, Aufträge × Kosten | Ableitung möglich ✓ | Einstand in CHF am Stück; **Aufwandmethode**: Bestandesänderung einmal am Abschluss |
| Anlagen, Abschreibung | Betriebsmittel mit Anschaffungswert/-datum | Betriebsmittel (Fassung 8) | Vorschlag jährlich, von Hand bestätigt |
| Abgrenzungen | Ferien-/Überstundensaldo, 13. Monatslohn | Zeit ✓ | Vorschlag am Abschluss |
| Perioden, Abschluss, Bilanz, ER | Saldenliste aus Journal | – | Periodensperre je Gesellschaft; Bilanz/ER nach OR 959a/b |
| GeBüV, Export Revision/Steueramt | Journal + Belege | Dokumente, Siegel ✓ | Archiv-Export (CSV + PDF/A), Bucket-Retention |

**Rund drei Viertel der Buchungen eines Jahres entstehen ohne Hand** (Debitoren, Kreditoren mit Dokument, Lohn,
Bank). Von Hand bleiben Abschluss-Buchungen.

### C.3 Was JETZT ins Zielmodell muss (im Neubau Tage, später Monate)

Aus r12-treuhand J1–J10, auf das Nötige verdichtet:

| # | ins Modell | Grund |
|---|---|---|
| J1 | **Geldereignis als eine Form**: Art (Rechnung · Anzahlung · Schluss · Gutschrift · Zahlung · Ausbuchung · Überzahlung · Verrechnung · Lieferantenrechnung · Einfuhr · Lohnlauf · Zahlungsdatei · Spesen), Gesellschaft, Gegenpartei, Belegdatum, **Steuerpunkt**, Beträge **je Steuercode** (netto, Steuer), Währung + **Kurs, Quelle, Stichtag**, Dokument, Bezug | daraus bucht später jede Regel |
| J2 | **Steuercode** statt Satz, **mit Gültigkeit** (Code-Tabelle je Jahr wie `payroll_federal`) | Satzwechsel, Bezugsteuer, Einfuhr, Saldo/effektiv |
| J3 | **Journalnummer lückenlos je Gesellschaft** | Vollständigkeit, Revision |
| J4 | **Belegdatum und Buchungsperiode** getrennt; Periodensperre je Gesellschaft | MWST-Quartal, Abschluss |
| J5 | **Einstand in CHF am Stück/Los** inkl. Bezugskosten | Lager, Kosten |
| J6 | **Beleg an der Gesellschaft** mit Kostenart (V10) | Kreditoren ohne Auftrag |
| J7 | Grund bei Preis 0; Zahler ≠ Partei; Sparte am Auftrag | Eigenverbrauch, Versicherung, Erlöskonten |
| J8 | Betriebsmittel mit Anschaffungswert, -datum, Beleg | Anlagen |
| J9 | Buchungsbelege nie löschbar, Bucket-Retention ≥ 11 Jahre | GeBüV |
| J10 | **Keine Kontonummer im Kern** – die Kontierung ist eine Tabelle daneben | Kontenplan und Treuhänder dürfen wechseln |

**Aufwand jetzt:** etwa **1–2 Wochen** zusätzlich im Neubau des Belegs. **PA:** «Das ist die Stelle, an der man nicht
sparen darf. Alles Spätere ist Lesen.»

### C.4 Etappen (kleinste nützliche zuerst, Richtwerte für eine Person mit Claude)

| # | Etappe | nützt sofort | Aufwand |
|---|---|---|---|
| E0 | J1–J10 im Neubau | nichts sichtbar, alles möglich | 1–2 Wo. |
| E1 | **Journal-Export + Belegpaket** je Gesellschaft und Periode | der Treuhänder bucht parallel – das ist zugleich die Abnahme | 1–2 Wo. |
| E2 | Kontenplan, Kontierung, Journal, Buchung von Hand, Saldenliste | eigene Zahlen monatlich | 4–6 Wo. |
| E3 | MWST-Abrechnung (Methode wählbar), Abstimmung Umsatz | Quartal ohne Treuhänder vorbereitet | 3–4 Wo. |
| E4 | camt-Import, Kreditoren-Zahlungslauf (QR der Lieferantenrechnung lesen), zu zweit | weniger Handarbeit | 3–4 Wo. |
| E5 | Abschluss: Lager, angefangene Arbeiten, Abschreibung, Abgrenzungen, Bilanz/ER | Jahresabschluss im Haus | 4–6 Wo. |
| E6 | Archiv- und Revisions-Export, Verfahrensdokumentation | GeBüV, Steueramt | 1–2 Wo. |

Zusammen **≈ 4–6 Monate** verteilt, dazu ein Jahr Parallelbetrieb (E1 läuft mit).

### C.5 Was ein echter Treuhänder vor dem Einsatz abnehmen muss

1. Kontenplan und **Kontierungsregeln** je Art und Steuercode.
2. **MWST**: Methode (effektiv oder Saldo; vereinbart oder vereinnahmt), Zuordnung Steuercode → Ziffer, Form der
   Schlussrechnung mit Anzahlungen, Bezugsteuer, Einfuhr, Montage im Ausland.
3. **Parallelbetrieb**: monatlicher Vergleich der Saldenliste mit seiner Buchhaltung, mindestens ein Jahresabschluss.
4. Eröffnungsbilanz und Übernahme der Saldi.
5. Lohnbuchungen (AG-Beiträge, Abgrenzung 13.).
6. Periodenabschluss und Korrektur alter Perioden (MWSTG 72).
7. **Verfahrensdokumentation** nach GeBüV 4; Archiv-Export lesbar nach 10 Jahren.
8. Ob eine Revisionsstelle (Grenze 10 Vollzeitstellen, Opting-out) das System akzeptiert.

---

## D · Runder Tisch

### Gemeinsam empfohlen

| | Vorschlag |
|---|---|
| 1 | **Ein Grundelement Schritt** + Start + Schluss; die 13 Wörter verschwinden aus Modell und Oberfläche (A.1). |
| 2 | Einträge am Schritt: **Was · Wer · Prüfpunkte · Womit · Wo · immer/manchmal · Unterlagen**; 5 Prüfpunkt-Formen inkl. Text. |
| 3 | **Stück · Inhalt · Los**; Zustand abgeleitet, gespeichert nur gesperrt/verschrottet; «aussortiert» = «gesperrt». |
| 4 | **Ein Termin** (Start/Schritt/Schluss), **eine Frist** («gültig bis» am Dokument), Zähler-Fristen bewusst weg. |
| 5 | **Ein «zu zweit»-Satz** (Geld hinaus · Prüfung fällt weg · Verlust ≥ 500). |
| 6 | B.1 (a) je Stück + «was geschah, wird festgehalten»; B.2 (c); B.3 sieben Tätigkeiten. |
| 7 | **Beleg an Auftrag oder Gesellschaft**; Geldereignis mit Steuercode, Journalnummer, Periode jetzt ins Modell. |

### Uneinig – offen gezeigt

| Thema | Positionen |
|---|---|
| Wiederholung = Frist (V8) | PA: eine Mechanik. **RT, TH: nicht jetzt** – sie läuft und zahlt Rechnungen. Ergebnis: später. |
| Personen- oder Tätigkeitswörter | PD, EI: Tätigkeit. **WM: Personenwörter** («so redet die Halle»). Kompromiss «Wer kann das?» – WM nicht überzeugt. |
| Zweite Person | QM: (a) genügt nur, wenn der Prüfplan bei tragenden Nähten «andere Person» vorgibt. **WM:** «Die Vorgabe macht der Meister, nicht das System.» Bleibt Einstellung je Schritt (Entscheid R12-2). |
| Inventur | PA: Vorlage. WM: nur die Jahresinventur, Fach nachzählen = Berichtigen. Einig im Ergebnis, nicht im Prinzip. |
| Buchhaltung | **TH bleibt beim Rat** (Export an Treuhänder). Trägt den Entscheid mit, wenn Parallelbetrieb und Abnahme (C.5) verbindlich sind. RT: «Ohne Parallelbetrieb unterschreibe ich nichts.» |

### Fragen an den Inhaber (3)

1. **Fähigkeiten:** Passt *Büro · Lager · Bauen · Schweissen · Elektrik · Konstruieren · Kranprüfung* als Tätigkeiten,
   und wer ist bei uns **Schweissaufsicht** (ISO 14731) – du, jemand im Haus oder extern?
2. **Zähler-Fristen fallen weg** (Kompressor nach Betriebsstunden wird ein geschätztes Datum oder eine Notiz) – damit
   gibt es nur noch «gültig bis» an einem Dokument. Einverstanden?
3. **Buchhaltung:** Bist du bereit, **jetzt einen Treuhänder zu wählen**, der ein Jahr parallel bucht und die Punkte
   in C.5 abnimmt – und soll die MWST effektiv abgerechnet werden (bei Export und Materialeinkauf meist günstiger)?
