# Gestaltung «Zeigen»: Heukran und Trommeltausch

Baubare Vorgabe, 25.12.2026. Gemessen an einem Probeaufbau mit den echten Tokens und Bildern (`mock-k.html`, `mock-t.html`, Bild `mock.png`, 1440 × 900 und 390 × 844). Wo Mock und Text abweichen, gilt der Text.
**[Wissen]** = über Tesla und Apple aus Erfahrung, nicht geprüft (Tesla sperrt Abrufe). Alles andere stammt aus dem Repo oder ist hier gemessen.

**Der Leitsatz:** Das Bild antwortet. Links steht es, rechts wird gefragt, unten stehen Preis und ein roter Knopf. Sonst nichts.
Von Tesla: stehendes Bild, eine Frage je Bildschirm, Ansichtswechsel je Frage, Preis immer sichtbar [Wissen]. Von Apple: ein Satz je Frage, viel Luft [Wissen].
Von uns: Kopfkarte, Inter Tight, 4 px, echte Anlagen und «Rot ist, was wir erneuern».

## 1 Aufbau

Ein Baustein `Konfigurator.astro` (Klasse `.kf`), **zuoberst auf der Seite, anstelle von `StageHero`**.

| | Rechner ab 1200 | Tablet quer 960 bis 1199 | darunter, Handy 390 |
|---|---|---|---|
| Raster | `minmax(0,1fr) 408px`, Abstand 48, max. 1392 mittig (bündig mit der Kopfkarte), Rand 24 | `minmax(0,1fr) 360px`, Abstand 32, Rand 24 | eine Spalte |
| Bühne | sticky, `top: 88px`, Höhe `calc(100svh - 112px)`, Radius `--r` (bei 1440 × 900: 936 × 788) | sticky, `top: 76px`, Höhe `calc(100svh - 100px)` | sticky, `top: 64px`, randlos, Radius 0, Höhe `min(75vw, 40svh)` (390: 292 px), `z-index: 2` |
| Spalte | oben 32 | oben 24 | Rand 16 (ab 768: 24, höchstens 640 breit, mittig), oben 28 |
| Preisleiste | sticky unten in der Spalte, weiss, Linie oben, innen 16 oben / 24 unten, **gestapelt**: Preis, Zusatz, Knopf über die ganze Spalte | gleich | fixed unten, volle Breite, 12 / 16 + `env(safe-area-inset-bottom)`, **nebeneinander**, etwa 72 px hoch |

- Bühnengrund wie `StageHero`: Verlauf `--white` nach `--paper`. Foto `object-fit: cover`, Zeichnung `contain`. Kein Schatten, kein Rahmen.
- Kein Vorfahre von `.kf__stage` darf `overflow: hidden` haben (`clip` ist erlaubt), sonst steht sie nicht.
- Fenster unter 520 px Höhe (Handy quer): Bühne `position: static`, sonst bleibt für die Frage nichts.
- **Platz am Handy (390 × 844):** 64 Kopf + 292 Bild + 72 Leiste lässt 416 px. Genau eine Frage mit drei Antworten passt. Mehr als vier Antworten je Frage gibt es nie.
- **Der Körper am rechten Rand** (`rim.ts`: Mail, Menü, Anrufen) weicht, solange `.kf` im Bild ist (neuer Grund in `keep()`). Sonst liegt er auf den Antworten, und es gibt zwei rote Flächen. Menü und Telefon stehen weiter im Kopf. Damit entfällt hier der rechte Freiraum von 56 px (`global.css`, Ausnahme `data-hero="konfig"`; `check-site.mjs` Zeile 278 prüfen).
- **«Anfrage stellen» im Kopf** wird weiss (`.btn--quiet`), solange `.kf` im Bild ist (A6 der Akte): genau ein roter Knopf je Bildschirm.

**Schrift und Abstand in der Spalte**

| Teil | Form |
|---|---|
| Titel (`h1`) | Inter Tight 600, 40 px / 1.05, Handy 32, `--tracking-tight`. Nicht 48 oder 72 px: «Neue Trommel. Gleicher Fahrmischer.» nimmt sonst die halbe Spalte (im Mock gesehen) |
| Satz | `.v4-sub`, 12 px darunter, höchstens ein Satz |
| Frage (`legend`) | Klasse `.h3` (20 bis 24 px, 600), darunter höchstens ein Satz, 15 px `--ink-3` |
| Abstand zwischen Fragen | 72 px, Handy 56. Bei 1440 ist die nächste Frage unten angeschnitten: das ist die Einladung zum Scrollen |
| Antworten | untereinander, Abstand 8, volle Breite. Keine Zweierreihe: die Texte sind je Sprache verschieden lang |
| Sprungziel | `legend` trägt am Handy `scroll-margin-top` = Kopf + Bühne + 24 |

## 2 Bildlogik

**Eine Regel:** Jede Frage hat eine Ansicht. Ist sie beantwortet, ist die Ansicht das Bild der Antwort. Es zählt, was zuletzt geschah:
1. **Wählen** wechselt sofort zum Bild der Antwort.
2. **Scrollen** wechselt zur Ansicht der Frage, die gerade gilt: die letzte, deren `legend` über der Linie steht (Rechner 45 % der Fensterhöhe; Handy 120 px unter der Bühne). `IntersectionObserver`, 120 ms Ruhe gegen Flackern.
3. Zeigen mit der Maus wechselt **nichts**. Nach dem Wählen scrollt die Seite **nie** von selbst.

**Übergang:** Überblenden 450 ms, `--ease`; das neue Foto kommt mit `scale(1.015)` nach `1`. Kein Schieben, kein Drehen. Das alte bleibt deckend darunter, bis das neue steht (sonst blitzt der Grund). Gewechselt wird nach `img.decode()`; bis dahin bleibt das alte stehen, ohne Ladezeichen. Bei schnellem Wählen gewinnt das letzte.
**Trommel:** transparente Bilder können nicht übereinander stehen bleiben. Hier blenden alt und neu gegenläufig, 450 ms, ohne `scale`. Das Fahrgestell steht still, nur das Rot wächst. Das ist der stärkste Moment der Seite.
**Bildzeile:** unten links 16 px (Handy 12), `.plate--dark`, 13 px, 500: sagt, was man sieht («Brückenkran im Schafstall»). Nie «Ihre Anlage».

| Fall | Was geschieht |
|---|---|
| `prefers-reduced-motion` | dieselben Wechsel, sofort, ohne Blende |
| ohne JavaScript | Bühne steht mit dem ersten Bild, nicht sticky; die Antworten sind lesbar, mit Kleinbild; der Knopf ist ein Link auf das Formular, das klassisch an den Server geht. Dort steht «Schreiben Sie uns, was Sie gewählt haben» |
| Bild lädt nicht | das vorige bleibt, die Wahl gilt trotzdem |

## 3 Bildtechnik

**Entscheid: Heukran mit echten Fotos, Trommel mit einer deckungsgleichen Serie aus den vorhandenen Bildern. Keine gerechneten Bilder in Stufe 1, kein live three.js.**

| Weg | Wirkung | Gewicht | Urteil |
|---|---|---|---|
| live three.js | frei drehbar, aber Spielzeug-Licht | sprengt 30 KB gzip JavaScript je Seite | nein |
| gerechnet (Blender Cycles) | Probe `probe-web.png`: sauberes Licht, saubere Kanten, aber **ein erfundener Kran**. Neben dem Foto von Heiris Anlage sieht man es sofort | 65 s je Bild (1600 × 1200, 96 Samples), 33 KB AVIF | erst mit echtem CAD |
| Fotos | Heu, Holz, Schafe, Mensch: glaubwürdig, von uns, sofort da | AVIF 57 bis 133 KB (1400 breit), 23 bis 50 KB (800) | **Heukran** |
| Serie «grau gezeichnet, rot und echt» | Bildsprache des Hauses; das Auto steht still, das Rot wächst | AVIF 80 bis 95 KB (1400) | **Trommel** |

**Der ehrliche Nachteil der Fotos:** Sie lassen sich nicht kombinieren. «Brücke, Rundballen, alte Scheune» gibt es nicht als ein Bild. Darum zeigt die Bühne die **zuletzt berührte Frage**, nie eine Summe, und die Bildzeile nennt die Anlage. Die Kameras sind verschieden; das trägt, weil je Frage ohnehin die Ansicht wechselt.
**Zweiter Punkt:** Laut `photos.mjs` sind diese Fotos mit KI aufbereitet (schärfer, Umgebung aufgeräumt). Grundlage sind wirkliche Anlagen; umgebaut oder ergänzt wird daran nichts.

**Wo der Prototyp billig wirkt:** `kran.js`: Würfel und Zylinder ohne Schweissnähte und Kabel, gleichmässiger Glanz, Zimmerlicht aus dem Baukasten. `scheune.js`: Halle als Clipart, Strichmensch, Heu als Hügel. Beides kommt nicht auf die Website.
**So wird Gerechnetes hochwertig (später):** STEP des gebauten Krans; Fasen 0.5 bis 2 mm; Kabel, Schläuche, Schrauben, Schilder; Lack mit Klarlack und leichter Rauheit; matter Schienenstahl; drei grosse Flächenlichter; Brennweite 60 bis 85 mm; Kontaktschatten; Halle als Linienzeichnung wie in `heukran-titel`. Farbe `view_transform = Standard`, denn AgX hat unser Rot in der Probe ins Lachs gezogen. **Tor:** neben `heukran-katze.jpg` gelegt, erkennt der Inhaber seinen Kran. Sonst nicht zeigen.

**Laden:** `<Picture>` AVIF, dann WebP; Breiten 640, 960, 1400, 1800; `sizes="(min-width:1200px) 936px, (min-width:960px) 60vw, 100vw"`. Erstes Bild `eager`, `fetchpriority=high`. Alle übrigen in `<template data-view>`: zuerst das nächste, der Rest im Leerlauf nach `load`; bei `saveData` erst beim Wählen.
**Budget:** Skript `konfig.ts` höchstens 4 KB gzip (die Heukran-Seite hat heute rund 12 KB, erlaubt 30). Neu in `check-site.mjs`: je Produktseite erstes Bild höchstens 140 KB, alle Bühnenbilder zusammen höchstens 900 KB (1400er Breite). Heute zählt das Bildbudget nur auf der Startseite.

## 4 Wählen, Preis, Anfrage

**Antwort** = `<label class="kf-opt"><input type="radio"><span>` in `<fieldset><legend>`. Kein eigener Schalter-Nachbau.

| Zustand | Form |
|---|---|
| Ruhe | weiss, 1 px `--field-line`, `--r`, mindestens 64 px hoch, innen 12 / 16; Titel 16 px 600 `--ink`, Satz 13 px `--ink-3` |
| mit Kleinbild (nur Bauform) | 72 × 54, Radius 2 px, innen 7 px; Titel daneben |
| Zeigen | Linie `--field-line-empty`, sonst nichts |
| gewählt | Linie `--ink` 1 px + innen 1 px, dazu Haken `check` 18 px rechts (nie nur die Linie). **Nie rot** |
| Fokus | `--focus-ring` |
| «Weiss ich nicht» | dieselbe Gruppe, leise Zeile 14 px unterstrichen, 44 px hoch; gewählt mit Haken. Bild bleibt, Spanne bleibt weit |

- **Nichts ist vorgewählt.** Tesla wählt vor [Wissen], weil dort ein genauer Preis steht. Bei uns wäre es eine Behauptung über die Scheune des Kunden.
- Tastatur: Tab je Frage, Pfeile in der Frage (kommt vom Radio). Im Quelltext: Bühne, Titel, Fragen, Leiste.
- Screenreader: Das erste Bild trägt einen Alt-Text, die Wechselbilder sind `aria-hidden`, denn die Antworten sagen dasselbe in Worten. Der Preis steht in `role="status"`, 600 ms verzögert, als Satz: «Richtpreis jetzt 63'000 bis 71'500 Franken».
- `sessionStorage` merkt die Wahl; die Adresse trägt sie (`?bauform=bruecke`, `replaceState`), damit man sie weitergeben kann. `canonical` bleibt ohne.

| Preisleiste | Heukran | Trommeltausch |
|---|---|---|
| Preis | «CHF 63'000 bis 71'500» (Beispielzahl), Inter Tight 600, 24 px, Handy 18 ohne «CHF», `nowrap`, `.tnum` | «Preis nach der Kontrolle» |
| Zusatz | «Richtpreis, montiert, inkl. MWST», 13 px, Handy 12 | «Verbindliche Offerte vor jeder Arbeit» |
| Knopf | «Besichtigung anfragen», Handy «Anfragen», 48 px, `.btn--primary` | «Trommel prüfen lassen», Handy «Anfragen» |
| **Solange der Inhaber keine Spanne genannt hat** | «Verbindliche Offerte», Zusatz «nach der Besichtigung, gratis in der ganzen Schweiz» | unverändert |

Jede Antwort macht die Spanne enger, nie breiter. Die Zahl wechselt mit 180 ms Blende, sie zählt nicht hoch. Die Zahlen kommen aus **einer** Datei; ohne sie baut die Seite trotzdem.

**Anfrage in derselben Spalte, als letzter Abschnitt** (`#besichtigung`): `h2.h3` «Wir schauen es uns an.», darunter die Zusammenfassung an Haarlinien (`.facts`: Frage, Antwort, «ändern» springt zur Frage), dann **`InquiryForm` mit eigener `id`**, direkt auf Schritt 2.
- `form.ts` erhält ein Ereignis `inquiry:fill` (Nachricht setzen, Schritt 2 zeigen). Die Nachricht ist lesbar: «Heukran | Bauform: über die ganze Breite | Greift: Rundballen | Scheune: steht schon». Der Kunde kann sie ändern, tippt aber nichts zweimal.
- Ist das Formular zu 40 % im Bild, verschwindet die Leiste: dann ist «Anfrage senden» der eine rote Knopf. In der Spalte steht `.iform__row` einspaltig (heute ab 640 px Fensterbreite zwei).
- Bühne dazu: das Bild der ersten Antwort. Beim Tippen am Handy löst sich die Bühne (`static`), sonst bleibt über der Tastatur kein Platz.
- Danach steht `FormResult` am selben Ort. `ContactSection` am Seitenende bleibt unverändert, für alle, die nicht wählen wollen.

## 5 Wo es sitzt

**Auf den bestehenden Seiten, keine neue Seite.** `/krantechnik/heukrananlagen` und `/fahrzeugtechnik/trommeltausch` haben Adresse, Menükachel, FAQ und Übersetzung; eine zweite Seite wäre dieselbe Sache an zwei Stellen und konkurrierte bei Google mit der ersten.

- **Heukran:** Konfigurator (`id="neuanlage"` bleibt gültig) → `RadioControl` → `SolutionPath` → `SeasonCalendar` → HS-Anlagen → `FaqStage` → `ContactSection`. **Weg:** `StageHero` und die Bauformen als `PhotoRows`: sie sind jetzt die erste Frage; ihre Sätze gehen in die Antworten, «An das Gebäude angepasst» wird ein Link auf Krane nach Mass.
- **Trommel:** Konfigurator (`id="wahl"` bleibt gültig) → `SolutionPath` → `SeasonCalendar` → `BrandBand` → `Guarantees` → `FaqStage` → `ContactSection`. **Weg:** `StageHero` und `SpecialStage`. Ihr ehrlicher dritter Fall bleibt als Satz unter der ersten Frage: «Ist auch das Fahrgestell am Ende, sagen wir es offen.»

## 6 Bausteine

- **Wiederverwendet:** `InquiryForm`, `FormResult`, `ContactSection`, `Icon`, `Rich`, `.btn`, `.h3`, `.v4-sub`, `.facts`, `.plate--dark`, `.tnum`, `<Picture>`, alle Tokens.
- **Neu (3):** `components/Konfigurator.astro` | `scripts/konfig.ts` | `content/konfigurator.ts` (Fragen, Sätze, Bilder, später Spanne; durch `t()`).
- **Angepasst:** `form.ts`, `rim.ts`, `global.css`, `check-site.mjs`, die zwei Seiten. Kein neues Token. README §6 erhält eine Zeile.

## 7 Fünf Fehler, die es mittelmässig machen

1. **Ein erfundener Kran.** Gerechnete Klötze neben Heiris Fotos: das Vertrauen ist weg, bevor der Preis kommt.
2. **Das Fahrgestell springt um zwei Pixel** beim Wechsel. Die vier Trommelbilder haben dieselbe Leinwand, oder sie gehen nicht online.
3. **Zu viele Fragen.** Drei beim Kran, zwei bei der Trommel. Was weder Bild noch Preis ändert, gehört ins Gespräch.
4. **Leere Mechanik:** eine Antwort, bei der das Bild nicht oder verspätet wechselt. Ohne eigenes Bild gibt es die Antwort nicht.
5. **Zu viel Rot, zu viele Rahmen:** rote Auswahl, zweiter roter Knopf im Kopf, Schatten, Kasten im Kasten. Rot gehört dem Knopf und dem Teil, das wir bauen.

## 8 Bildliste

**Heukran, 3 Fragen** (Dateien aus `website/src/assets/photos/`, Ausschnitt = `object-position`, am Gerät nachstellen)

| Ansicht | Datei | Ausschnitt | Bildzeile |
|---|---|---|---|
| Einstieg | `../illustrations/heukran-titel.webp`, dahinter das graue Wort «Heukran» wie im `StageHero` | contain, Breite 115 % | keine |
| **1 Wo soll der Kran überall hin?** Entlang einer Schiene | `heukran-einsatz.webp` | 45 % 40 % | Einschienenkran |
| Über die ganze Breite | `heukran-bruecke.webp` | 50 % 40 % | Brückenkran im Schafstall |
| Auch in Ecken und Nischen | `heukran-drehkran.webp` | 40 % 50 % | Drehkran mit Ausleger |
| **2 Was soll er greifen?** (Frage) und Loses Heu | `heukran-greifer.jpg` | 45 % 45 % | Zinkengreifer im Heu |
| Rundballen | `heukran-angepasst.webp` | 55 % 70 % | Greifer für Rundballen |
| **3 Steht die Scheune schon?** (Frage) und Neubau | `heukran-funk.jpg` (hochkant) | 50 % 35 % | Neue Scheune, bedient per Funk |
| Sie steht schon | `heukran-angepasst.webp`, eigener Zuschnitt: x 0 bis 1500, y 0 bis 1120 | cover | Kran im alten Gebälk |

- Frage 1 hält den Einstieg, bis gewählt wird. So ist der erste Tipper der grosse Moment: aus der Zeichnung wird die echte Anlage.
- «Heu und Mist» stand im Muster, hat aber kein Foto und keinen Satz auf der Website. Es kommt erst mit beidem.
- Die **Breite in Metern** stand im Muster als erste Frage; ich ersetze sie durch die Bauform, weil sie Bild und Technik bestimmt. Braucht die Spanne des Inhabers Meter, kommt sie als leises Zahlenfeld unter Frage 1.
- **Fotowunsch mit dem grössten Gewinn:** alte Scheune mit Kran im Weitwinkel, damit `heukran-angepasst` nicht zweimal dient.

**Trommeltausch, 2 Fragen** (Serie liegt als Probe in `s1/trommel/`, 1800 × 780, transparent; Übersicht `serie.png`)

| Ansicht | Datei | Bildzeile |
|---|---|---|
| Einstieg und **1 Was soll neu werden?** «Rot ist, was wir erneuern.» | `illustrations/trommel-titel.webp`, Zuschnitt x 170 bis 1970, y 230 bis 1010 für dieselbe Leinwand; graues Wort dahinter | keine |
| Trommel überholen | `fahrmischer-ueberholen.webp` | Lager, Laufring und Mischspiralen neu |
| Neue Trommel | `fahrmischer-trommel.webp` | Neue Trommel, Ihr Fahrgestell |
| Trommel und Antrieb | `fahrmischer-antrieb.webp` | Dazu Getriebe und Hydraulik |
| Der ganze Aufbau | `fahrmischer-aufbau.webp` | Dazu Trichter, Schurre und Rinne |
| **2 Wann passt es Ihnen?** (Frage) und Im Winter, wenn der Bau ruht | `photos/fahrmischer-werkstatt.jpg`, 50 % 45 % | Trommeltausch bei INEXXIO |
| So bald wie möglich | `photos/fahrmischer-aufbau.jpg`, 45 % 50 % | Neuer Aufbau auf dem Fahrgestell |

- **So entstand die Serie:** Die drei Zeichnungen zeigen dasselbe Fahrzeug. Auf der Leinwand von `trommel-titel` (2000 × 1128): `trommel-ueberholen` Faktor 1.114, Versatz 182.8 / 297.5; `fahrzeug-titel` Faktor 0.959, Versatz 119.9 / 227.1. «Trommel» und «Antrieb» sind aus Rot (Fahrzeug) und Linie (Überholen) zusammengesetzt. Rechenweg: `werkzeug/al.py`, `werkzeug/fin.py`.
- **Noch zu retuschieren** in `fahrmischer-trommel.webp`: Helligkeitsstufe unten in der Trommel, rote Stütze hinten auf Linie setzen, heller Punkt am Laufring. Bis dahin nicht produktiv. `fahrmischer-reparatur.webp` passt nicht (andere Perspektive).
- Der Name `fahrmischer-aufbau.webp` stösst an das Foto `fahrmischer-aufbau.jpg`: im Repo als `illustrations/serie/trommel-1.webp` bis `-4` ablegen.
- Marke und Typ fragt das Formular im Text. Achszahl und Lackfarbe **nicht**: dafür gibt es keine Bilder, und ob wir in Kundenfarbe liefern, steht nirgends. Sagt der Inhaber ja, wird die Farbe die beste dritte Frage (Rot der Serie umfärben, dieselbe Leinwand).
