# Runde 13 · Fristen nach Betriebsstunden – was ist die beste Lösung?

Frage des Inhabers: Kompressor alle 500 h wäre «perfekt», Daten anzapfen ist schwierig.
Runde: Instandhaltungsleiter (IH), Werkstattmeister (WM), Softwarearchitekt (SA), Produkt-Designer (PD), Red Team (RT).
Grundlage: r13-experten V7 (eine Frist = «gültig bis» an einem Dokument; ein Intervall *füllt nur vor*),
r9-synthese Regel 23, r12-prozess (Prüfpunkt Messwert, Soll, «nur festhalten»).

## 1. Was im Betrieb überhaupt einen Zähler hat – und was verlangt ist

| Gerät | Zähler | Was Hersteller/Gesetz verlangen | Zählt der Stand wirklich? |
|---|---|---|---|
| Schraubenkompressor | Betriebsstunden (Steuerung) | Hersteller: Öl/Filter alle *x* h **oder** jährlich, was zuerst kommt. Druckbehälter: Sichtkontrolle nach Datum (Druckgeräteverordnung) | Ja, aber Last ist im KMU gleichmässig → «jährlich» trifft meist |
| Stapler | Betriebsstunden | Hersteller: Service 500/1000 h **oder** jährlich. Gesetzlich (Suva/EKAS): jährliche Prüfung → Datum | Nur bei stark wechselnder Nutzung |
| Hallenkran / Heukran (eigener) | Betriebsstunden, z. T. Lastkollektiv | Gesetzlich: jährliche Prüfung (Datum). Restnutzungsdauer (FEM 9.755 / ISO 12482): wird *bei der Jahresprüfung* abgelesen | Ja, aber Ablesen genau beim Anlass genügt |
| Fahrzeuge (eigene, Kundenfahrzeuge) | km | Service nach km **oder** Zeit; MFK nach Datum (Gesetz) | km beim Service ohnehin auf dem Papier |
| Schweissgerät | meist keiner (manche Lichtbogenzeit) | Prüfung EN 60974-4 jährlich → Datum | Nein |

**Befund:** Fast überall heisst es «*x* h **oder** *y* Monate, was zuerst eintritt». Das Gesetz verlangt nur Daten.
Stunden sind nirgends Pflicht, nur genauer. Betroffen sind im Haus 2–3 Geräte (Kompressor, Stapler, ev. Kran).

## 2. Die Varianten

| | Was | Neue Begriffe / Regeln | Wenn niemand abliest | Bau | Betrieb |
|---|---|---|---|---|---|
| **A** Nur Datum geschätzt | Intervall «jährlich» bzw. von Hand geschätzt | 0 / 0 | unverändert (Datum läuft) | 0 | 0 |
| **B** Monatlich ablesen | wiederkehrende Vorlage «Zählerstand» (ein Messwert-Prüfpunkt), System rechnet das Datum | 0 / 1 (Schätzregel) | Monatsaufgabe bleibt offen → Rauschen in «zu tun»; Schätzung bleibt auf dem alten Stand | wie D | 12 Aufgaben je Gerät und Jahr (~5 Min.) |
| **C** Anbindung | Steuerung/Telematik liefert den Stand | 1–2 (Gerät-Datenquelle, Takt-Abholung) / 2+ | Sensor fällt still aus → **gefährlicher** als kein Zähler | CHF 500–2'000 Hardware + 3–10 Tage je Gerätetyp, Pflege bei jedem Modellwechsel | Abos/Portale |
| **D** Ablesen beim Anlass | im Service-Schritt ein Prüfpunkt «Zählerstand» (Messwert, nur festhalten); daraus füllt das System das «gültig bis» des Protokolls vor | **0 / 1** (die Vorbelegung kennt «oder *x* h») | nichts zu vergessen – abgelesen wird, wenn man ohnehin davor steht; ohne Stand gilt das Monatsintervall | ~1 Tag | 0 |

**Die eine Regel (D, auch B):** «gültig bis» des Serviceprotokolls = das **frühere** von
(Datum + Monatsintervall) und (Datum + Stundenintervall ÷ Stunden je Tag), Stunden je Tag aus den letzten zwei
abgelesenen Ständen. Kein neuer Begriff: der Zählerstand ist ein gewöhnlicher Messwert-Prüfpunkt, die Frist bleibt
**ein Datum** (V7 hält), das Intervall am Artikel bekommt nur eine zweite Einheit (h oder km). Der Mensch sieht das
vorgeschlagene Datum beim Abschluss und kann es ändern (nie still).

## 3. Die Runde

- **IH:** «Oder-was-zuerst-kommt» ist der Normalfall. D bildet genau das ab. Das Datum bleibt das Netz, die Stunden
  ziehen es nur nach vorn.
- **WM:** Monatlich ablesen (B) macht in einem 10-Leute-Betrieb niemand länger als drei Monate. Beim Service steht man
  sowieso vor der Anzeige – das schreibt man auf.
- **SA:** D braucht keinen neuen Begriff und keine Datenquelle. Das Intervall füllt nur vor (V7). B ist **dasselbe**
  plus eine Vorlage – kein Umbau nötig, wenn ein Gerät es später braucht.
- **PD:** Am Gerät steht: «Nächster Service: ca. 14. März 2027 (bei ~3'500 h, Stand 3'012 h am 2. Dez.)». Eine Zeile,
  verständlich.
- **RT – Widerspruch 1:** Die Schätzung friert beim Service ein. Läuft der Kompressor plötzlich doppelt so viel
  (Grossauftrag), kommt der Service zu spät. *Antwort:* Das Monatsintervall bleibt die Obergrenze; wer die Spitze
  kennt, startet früher von Hand oder schaltet für dieses Gerät B ein (eine Vorlage, kein Bau). Restrisiko bewusst.
- **RT – Widerspruch 2:** Viele Kompressoren und Stapler haben einen **Servicevertrag mit dem Händler** – deren
  Steuerung/Portal meldet die Stunden selbst. Dann ist der Zähler im ERP doppelt. *Antwort:* Dann genügt A (Datum des
  Händlerbesuchs, Protokoll als Dokument). D lohnt nur für Geräte, die wir selbst warten.
- **RT – C:** Für 2–3 Geräte kostet die Anbindung mehr als ein Leben lang Ablesen, und ein still toter Sensor ist das
  schlimmste Fehlerbild («Nichts scheitert still»). Abgelehnt.

## 4. Empfehlung

**D – Ablesen beim Anlass, das System schätzt das Datum.** Funktioniert robust (Datum bleibt Netz, nichts zu
vergessen), einfach (0 neue Begriffe, 1 Vorbelegungsregel, V7 bleibt «eine Frist = ein Datum»), günstig (~1 Tag Bau,
0 Betrieb). **B** ist keine eigene Variante, sondern D plus eine wiederkehrende Vorlage – nur für ein Gerät mit stark
schwankender Nutzung, wenn der Inhaber es will. **A** für Geräte mit Händler-Servicevertrag. **C** nicht.

Entscheid für den Inhaber: Zähler-Fristen **nicht** streichen (Korrektur zu r13-experten V7), sondern als
«oder *x* h/km» am Intervall – Frist bleibt ein Datum. Welche Geräte warten wir selbst (→ D), welche der Händler (→ A)?
