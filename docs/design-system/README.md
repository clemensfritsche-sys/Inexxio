# INEXXIO Design System

> **Stand v4, November 2026 – verbindlich für jede Oberfläche:** Website, Konto, ERP, E-Mail,
> Papiere (Offerte bis Mahnung). **Der Code ist die Wahrheit.** Diese Datei beschreibt, was gebaut
> ist; das Artefakt [«INEXXIO Design System»](https://claude.ai/artifact/6CQGEWynpkcEskuDzVkKbn)
> zeigt dasselbe zum Anschauen und wird nach dieser Datei nachgezogen, nie umgekehrt.
> Was entfernt wurde (Mockups v4, Dunkelmodus, v2/v3-Aliase, ungenutzte Tokens und Klassen),
> steht in `docs/history/2026-11-22-design-system-aufgeraeumt.md`.

## 1. Wo was steht

| Pfad | Rolle |
|---|---|
| **`frontend/src/styles/design-system/colors_and_type.css`** | **Die eine Quelle aller Werte**: Skalen → Rollen, Schrift, Form, Schatten, Bewegung, Glas, `@font-face`, `.ix-tnum`. Erstes CSS-Modul in `frontend/src/app/layout.tsx`. |
| `frontend/tailwind.config.js` | Die Rollen als Utilities (`bg-bg-2`, `text-fg-3`, `text-accent`, `border-border-1`, `rounded-ds-lg`, `shadow-ds-md`, `font-display` …) – nur `var(--…)`, keine Werte. |
| `website/scripts/tokens.mjs` → `website/src/styles/tokens.css` | Die Website liest dieselben Werte unter eigenen Namen (`--ink`, `--line`, `--red` …), generiert bei jedem Build. Fehlt ein Token, bricht der Build. |
| `website/src/styles/global.css` | Masse der Website (`--maxw`, `--gutter`, `--header-h`, `--section-y`) und die Klassen, die mehrere Bausteine teilen: `.btn*`, `.v4-h2`/`.v4-sub`, `.v4-section`, `.plate`/`.plate--dark`, `.garrow`, `.cdot`, `.zoom-on-hover`. |
| `website/src/components/` | **Die Bausteine der Website** (§6). Je Baustein eine Datei, der Kopfkommentar sagt, was er ist. |
| `frontend/src/app/globals.css` · `frontend/src/components/erp/` | ERP und Konto: Klassen `.erp-*`, `.kt-*`, `.ix-login-*`; Bausteine §7. |
| `backend/app/services/mail_layout.py` | **Die eine Mail-Vorlage** (§8). |
| `backend/app/services/a4.py` | **Die eine Papier-Vorlage** (§9). |
| `docs/design-system/reference/assets/logo/` | Das Logo als Vektor, erzeugt von `generator/make_logos.py` (§10). |
| `frontend/public/fonts/` · `website/src/assets/fonts/` · `backend/app/assets/fonts/` | Inter (variabel) und Inter Tight 600–700, selbst gehostet – kein Abruf bei Google. |
| `.claude/skills/inexxio-design-system/SKILL.md` | Legt jeder Claude-Sitzung bei UI-Arbeit diese Datei vor. |

**Wächter** (`frontend/scripts/design.test.mjs`): jede `var(--x)` ist definiert · jede `ix-`-Klasse
hat einen Stil · keine Alt-Palette (auch als Hex) · Status über `StatusDot` · **jedes Token wird
gelesen** – ein Token, das niemand liest, wird gelöscht, nicht gepflegt.

## 2. Grundsätze

1. **Farbe = Bedeutung.** Kühles, neutrales Grau trägt die Fläche – überall gleich. **Rot ist der
   eine laute Akzent**: auf der Website nur die Anfrage, im ERP der aktive Zustand und echte Fehler.
   Nie dekorativ, **nie in einer Überschrift**. **Slate** ist die leise Stimme im ERP (Info, Links,
   aktive Zeile) und konkurriert nie mit Rot.
2. **Struktur vor Fläche.** Haarlinien und Weissraum trennen, nicht Rahmen und Schatten. Schatten
   nur, was schwebt (Menü, Dialog, Toast).
3. **Nie nur Farbe.** Ein Zustand trägt immer sein Wort – im ERP als Etikett mit Symbol
   (`fields.StatusBadge`, Feed und Kopf), in einer Zeile als Punkt + Wort (`fields.StatusDot`); ein
   Fehler ist ein Satz an der Stelle.
4. **Symbol vor Text** im ERP: Lucide-Symbole, der Name im Hover (`data-tip`). Keine Emoji, kein
   zweites Icon-Set. **Ausnahme: die eine schwarze Handlung eines Blocks trägt ihr Wort** (Symbol und Name,
   `ActionButton tone="primary"`, Inhaber 21.12.2026) – am Handy gibt es kein Hover. **Ebenso die Knöpfe der Halle**
   (`worded`, Klickprüfung 22.12.2026): «Nehmen», «Loslassen», «Ohne Scan», «Nicht nötig», «Prüfen», «Stück wählen»,
   der Termin. **Ohne Maus ist jede Fläche zum Tippen mindestens 44 px** (`@media (hover: none)` in `globals.css`,
   eine Stelle); Ja und Nein beim Prüfen sind zwei grosse Knöpfe (`.erp-yesno`).
5. **Ruhig.** Flach, kurze Bewegungen, bei «weniger Bewegung» steht alles.
6. **Was nicht feststeht, steht nicht da** – keine Platzhalter, keine erfundenen Zahlen.

## 3. Farbe

Verwendet werden die **Rollen**, nie Hexwerte. Die Skalen speisen die Rollen; direkt gelesen wird
eine Skala nur in Zeichnungen (Kran-Szenen) und für einzelne Grautöne.

| Rolle | Token (Website-Name) | Wert | Einsatz |
|---|---|---|---|
| Text | `fg-1` (`--ink`) · `fg-2` · `fg-3` · `fg-4` | `#0A0A0B` · `#44464A` · `#5E6064` · `#A3A5AA` | Titel · Text · der graue Satz, Metadaten · Deaktiviertes |
| Fläche | `bg-1` (`--white`) · `bg-2` (`--paper`) · `bg-3` · `bg-4` | `#FFF` · `#F5F6F7` · `#EEEFF1` · `#E3E4E7` | Grund · Gruppen · Hover · tiefer |
| Dunkel | `bg-dark` · `bg-dark-2` | `#0A0A0B` · `#191A1C` | Fusszeile, dunkle Karten |
| Linie | `border-1` (`--line`) · `border-2` · `border-strong` · `border-on-dark` | `#E3E4E7` · `#D0D2D6` · Ink · Weiss 12 % | Trenner · Feldrahmen · Fokus · auf Dunkel |
| Rot | `inexxio-red` (`--red`) · `-hover` · `-deep` | `#E51A14` · `#C8140F` · `#A5110D` | Anfrage, aktiv, Fehler |
| Slate | `accent` · `accent-soft` · `accent-ink` | `#2C6E8F` · `#EEF4F7` · `#1C4D66` | Info, Links, aktive Zeile (ERP) |
| Bedeutung | `success` · `warning` · `danger`, je `-bg` | `#1E7F46` · `#94570A` · `#C8140F` | Freigegeben/fertig · im Prozess · Problem |

- **Status im Prozess:** Grün = Freigegeben, Anfang und Ende · Amber = im Prozess · Rot = Problem.
  Die Farbe hängt am Status (`domain/statuses.CATALOG`), nie an der Position.
- **Die Alt-Palette ist weg** (`slate-*`, `blue-*`, `gray-*`, `brand-*`, `#2563eb`: 0 Vorkommen;
  eigene Palette nur die Gebietskarte). **Kein Dunkelmodus** – es gibt ihn nirgends.

## 4. Schrift

- **Inter Tight 600–700** für Titel, **Inter** für alles andere (400 Text, 500 Bedienelemente,
  600 kleine Titel). Kein Gewicht über 700, keine weitere Schrift.
- Laufweite Titel −0.03 em (`--tracking-tight`), Zwischentitel −0.015 em (`--tracking-snug`),
  Versalien +0.08 em nur im Mikro-Label des ERP (Klasse `.ix-micro`).
- **Zahlen, die untereinander stehen, sind tabellarisch** (`.ix-tnum`, `tabular-nums`).
- **Schweiz:** `1'240.50`, `CHF 1'240.50` (in Tabellen die Währung im Kopf), `14.10.2026`, `14:30`,
  Leerschlag vor der Einheit (`75 %`, `24.5 kg`), **ss** statt ß, Anführungszeichen «so».
  Datum im Frontend nur über `lib/when.ts`, Telefonnummern international («+41 52 378 22 47»).
- **Ein Trennzeichen:** was nebeneinander steht (Nummer | Datum, Art | Name), trennt « | »
  (`lib/words.SEP` · `joined`, im Backend `domain/words`, auf Papier und in der Mail der Strich
  `a4.SEP`); eine Aufzählung im Satz trennt das Komma, zuletzt «oder». **Kein «·»** – nirgends
  sichtbar (Wächter `test_kein_punkt.py`, `sep.test.mjs`, `check-site`).

## 5. Form, Schatten, Bewegung

- **Radius: EINER, 4 px, überall** (Token `--r`, `rounded-ds`; Inhaber 23.12.2026) – Knopf, Feld, Etikett, Karte, Bild,
  Dialog, Kopf; Website, Konto, ERP, Mail. Was in einer Fläche als dünner Balken oder Strich liegt, trägt 2 px. Keine Grösse je
  Bauteil, kein zweites Token (Wächter `design.test.mjs`, Regel 8). Der offene Menüpunkt wird nur
  **fett**, keine Fläche darum – ebenso Sprache und Konto (Striche des Symbols dicker, Kürzel fett).
  Beim Zeigen auf das Logo zeichnet sich der rote Schwung neu (14.12.2026). Kreise bleiben rund. **Keine Pillen-Knöpfe**, keine festen Radien in Bausteinen.
- **Schatten** `--shadow-sm` … `-xl` nur für Schwebendes; `--shadow-red` nur beim Zeigen auf den
  roten Knopf, nie im Ruhezustand.
- **Bewegung:** `--dur-fast` 120 ms (Farbe, Hover) · `--dur-base` 180 ms (Anhebung), Kurve
  `--ease-out`. Auf der Website dürfen Überblendungen 350–600 ms dauern. Bei
  `prefers-reduced-motion` steht alles still.

## 6. Website (v4)

Haltung wie porsche.com in Struktur und Ruhe: grosse Bilder und Videos, wenige Worte, präzise
Raster, weiche Übergänge. Gefühl: leicht, vertrauenswürdig, kompetent, nahbar. Jede Seite will eine
**Anfrage** oder einen **Anruf**.

**Masse:** Inhalt bis 1264 px (`--maxw`) mittig, Seitenrand 16 / 24 px (`--gutter`, ab 768 px),
12 Spalten ab 960 px, Kopf 64 / 76 px (`--header-h`). Abschnitte `.v4-section` 72 px oben (ab
960 px 120 px); nach den drei Bereichen der Startseite etwas mehr (96 / 152 px).

**Regeln**
- **Überschrift – eine Form:** `.v4-h2` (Inter Tight 600, 48 px, mobil 32 px, −0.03 em), darunter
  höchstens ein grauer Satz `.v4-sub` (17 / 16 px, `--ink-3`). **Immer linksbündig.** Keine Kicker,
  keine roten Wörter, kein Mono, keine gesperrte Schrift (`SectionHead.astro`).
- **Knöpfe** (`.btn`, 40 px, gross 48 px): **Rot nur für die Anfrage** («Anfrage
  stellen», «Weiter», «Anfrage senden», «Aufgabe schildern») – unter 1200 px heisst Rot im Körper am Rand und im Menü **Anrufen**. Abschnitts-Links hellgrau
  (`.btn--grey`). Auf Bildkarten der runde Pfeil `.garrow` (44 px, hell auf Foto, `--ink` auf Grau).
- **Karten:** Foto randlos, Text direkt auf dem Bild über einem dunklen Verlauf oder auf der
  dunklen Fläche `.plate--dark`. **Kein Kasten im Kasten** – Text und Knopf nie gemeinsam in einem
  Rahmen. Flächen im Inhalt sind weiss mit feiner Linie (`.plate`), ohne Schatten.
- **Glas nur, wo etwas über der Seite schwebt:** die Kopfleiste (`Header.astro`, Tokens `--glass-*`,
  nur unter `html[data-site]` – im ERP und Konto ist derselbe Kopf deckend weiss) und kleine Knöpfe auf Fotos (Telefon und Pause auf der Bühne, der runde Pfeil
  `.garrow`). Kein Glas im Inhalt: keine Glaskarten, keine Glasfelder, kein Glas-Akkordeon.
- **Beim Überfahren:** ein Foto in einem Rahmen zoomt langsam um 5 % (1.4 s, `.zoom-on-hover` am
  Rahmen) – überall gleich, ob Link oder nicht. Freigestellte Bilder und Zeichnungen heben sich nur,
  wenn die ganze Fläche ein Link ist (Kachel im Kopf, Feldkarte); sonst stehen sie still.
- **Freigestellt und auslaufend** (`.fade-out` in `global.css`, EINE Regel): eine freigestellte Figur
  ohne Kasten und ohne Rand läuft unten und an beiden Seiten weich in die Seite aus – die Übergabe auf
  der Startseite und auf «Über uns». Die Fläche hat das Seitenverhältnis des Bilds.
- **Karussell** (`scripts/carousel.ts`, `[data-carousel]`): eingerastet, beginnt in der Mitte,
  Nachbarn angeschnitten, Punkte darunter (`.cdot`), mit der Maus ziehbar – und **endlos**: nach dem
  letzten kommt der erste. Breit, wo alles nebeneinander passt, ist es eine Reihe.
- **Zeichnungen:** isometrisch, Grau-Rampe – «**Grau ist die Serie, Rot ist, was wir dazubauen.**»
  Garantien zeigen Schemata, keine Stockfotos. Zeichnungen per Schlüssel über `lib/illustrations.ts`.
- **Bilder:** echte Arbeit (Anlagen, Montage, Menschen), natürliches Licht, keine Filter. Ein
  fehlendes Foto ist der graue Rahmen «Foto fehlt» – keine Beispielbilder. Video als `<video>` mit
  Standbild, schmal die Hochkant-Fassung, bei «weniger Bewegung» das Standbild.
- **Wörter:** kein «Fixpreis» (in keiner Form), keine «Werkstatt» – «Standort», «Betrieb», «bei
  INEXXIO» (`check-site` bricht ab). Jeder Text in jeder gebauten Sprache (`t()`).

**Bausteine** (`website/src/components/`)

| Baustein | Was er ist |
|---|---|
| `Header` | Logo · fünf Menüpunkte · Telefon · «Anfrage stellen». Öffnet zu Glas mit Kacheln (Titelbild der Seite, sonst Zeichnung); mobil dasselbe Menü. |
| `Stage` | Bühne der Startseite: Video oder Foto über die ganze Breite, Titel unten links, Rot + runder Knopf. |
| `StageHero` | Seitenkopf der Unterseiten: grosses graues Wort hinten, freigestelltes Bild davor, weich auslaufend. |
| `SectionHead` | Die eine Überschrift-Form. |
| `home/AreaTrio` | Drei Bereiche: hohe Bildkarten, beim Darüberfahren breiter mit Kran-Szene; schmal ein Karussell. |
| `home/Handover` | Nachfolge: Collage – in der Mitte Heiri und Clemens freigestellt (`.fade-out`), links und rechts ihre Fotos davor, Text darunter. |
| `home/WhyNumbers` | Grosse Zahlen an Haarlinien (2 × 2) neben einem freigestellten Porträt. |
| `home/Stagger` · `home/Guarantees` | Drei versetzte Karten, Überschrift dazwischen (Garantien, Funk). |
| `home/SpecialStage` | Bühne mit drei Plätzen und Umschalter (bis vier Felder). |
| `home/ArticleCarousel` | Ratgeber als Karussell, Text auf `.plate--dark`. |
| `spezial/FieldCards` | Graue Karten, das Bild steht auf ihrer Oberkante; schmal ein Karussell. |
| `spezial/SolutionPath` | Jeder Ablauf als senkrechter Weg: «Ihr Problem» → Stationen → roter Punkt «Ihre Lösung». |
| `spezial/PracticeCase` · `spezial/SeriesGap` | Ein Fall aus der Praxis · Serie gegen Einzelstück. |
| `PhotoCard` · `Magazine` | Bildkarte · zwei Spalten versetzt (schmal zum Wischen). |
| `PartShelf` · Seite `produkte` | Teile aus dem ERP: Bildkarten wie im Katalog mit Preis · die Seite eines Teils, aufgebaut wie der Konfigurator: links das Bild mit kleinen Ansichten darunter, rechts Name, Preis, Angaben mit Haarlinien und das Formular. |
| `ProductCard` | Breite Bildkarte mit Titel, einem Satz und weissem Knopf: die Einladung zum Konfigurator, sichtbar erst mit Preisen im ERP. |
| `Konfigurator` | Produkt mit Wahl auf eigener Seite, oben der Weg zurück zum Angebot: links steht das Bild, rechts drei bis vier Fragen (Farben als Farbfeld, zwei nebeneinander), Richtpreis und Anfrage; das Bild folgt der Antwort. Gewählt ist ein schwarzer Rahmen mit Haken, nie Rot. Schmal steht das Bild oben und der Preis unten fest. Solange er zu sehen ist, ist «Anfrage stellen» in der Kopfleiste weiss: ein roter Knopf je Bildschirm. |
| `FactGrid` · `ServiceTiers` · `SeasonCalendar` | Sätze an Haarlinien · drei Stufen als Treppe · Wandkalender (Jan–Dez). |
| `FaqStage` | Höchstens fünf Fragen: links ein Bild zur offenen Frage, rechts eine Liste mit feinen Linien. |
| `ContactSection` · `InquiryForm` · `ContactPanel` | Die Anfrage auf der Standortkarte, in zwei Schritten (erst ein Feld, dann Kontakt); darunter der direkte Kontakt. |
| `CallPanel` | Dunkle Karte für den direkten Weg (Notfall, Bewerbung). |
| `Footer` | Dunkel: Logo oben links, je Menüpunkt eine Spalte, unten der grosse Schriftzug. |
| `MobileMenu` | Unter 1200 px: Menü-Symbol im Kopf und (nur Website) der Körper am rechten Rand mit Mail, Menü und Anrufen im roten Fuss; auf Unterseiten immer da (der Seitenkopf lässt rechts 56 px frei), auf der Startseite nach der Bühne. Innen liegt ein Bereich mit Unterseiten wie ein Blatt über der ersten Ebene, zuoberst «Alles zu …» als Kachel. |
| `Media` · `Photo` · `Icon` · `Logo` | Bild oder Video · ein Foto aus der Fotoliste · Lucide inline (Strich 1.75) · das Logo als `<symbol>` (`wordmark` · `ehemals`, Ton `light` · `dark`) – Grösse nur über `--logo-h`, die Breite rechnet es selbst (Höhe × Verhältnis des viewBox); nie nur `height` + `aspect-ratio` (Safari: 300 px breit, Wächter `website/scripts/logo.test.mjs`). |

## 7. Konto und ERP

- **Konto** sieht aus wie die Website (Kopf, Fuss, Schrift, Radien), ohne Glas; der Name als
  grosses Wort im Kopf, Karten `.kt-*`.
- **ERP – dicht, 14 px:** Struktur vor Fläche, Haarlinien statt Kartenrahmen mit Schatten, 8-px-Raster,
  Infotexte im Hover, Zahlen tabellarisch. **Eine Nummer, die sich öffnen lässt, ist eine graue Marke** (`ObjId`) in
  Dreiergruppen, eine IBAN steht in Vierergruppen (`lib/ident`); der Abstand ist CSS, kopiert wird ohne. Rot nur aktiv
  und «zu tun», Slate für Info und Links. Der Kopf ist der der Website.
- **Ein Datensatz ist eine weisse Seite aus Abschnitten – dieselben wie im Konto** (November 2026):
  links der Titel (28 px, ohne Untertitel, daneben ⓘ und «zu tun»), rechts die Sache, eine Haarlinie
  dazwischen (`Card` = `.kt-sec`); keine Karte in der Karte. Breiter Inhalt (Diagramme, Listen):
  Titel darüber (`Card wide`, `SectionSep`). Gestapelt wird nach der Breite des Fensters, nicht des
  Bildschirms (Container-Abfrage `.erp-secs`). **Eine Seite, keine Reiter** (Dezember 2026, T3 Nr. 19 ·
  40 · 41): über der Fläche mittig die Sprungleiste des Kontos (`RecordPane`, `.kt-nav.erp-jump`);
  ihre Einträge tragen die Abschnitte selbst (`Card jump`, `SectionSep jump`). Der Abstand oben
  gehört der Fläche (56 px), nicht dem ersten Abschnitt; ein Sprung setzt jede Überschrift genau dorthin. Das Dokument, der
  Bestand und der Prozess stehen breit (`wide`). **Ein Entwurf ist dieselbe Seite wie der Datensatz
  danach** (dieselbe Fläche, dieselben Abschnitte – bei der Firma derselbe Baustein); **kein
  «Abbrechen», kein «Verwerfen»** im Kopf: einen Entwurf verlässt man wie jeden Datensatz, ein Blatt
  über der Seite (`Sheet`) schliesst sich selbst mit ×. **Neben der Liste schliesst ein ✕ im Kopf den Datensatz**
  (ab 768 px, `DetailClose`; am Handy die Wölbung oder die Zurück-Geste); Escape tut nichts. Wächter `frontend/scripts/record-page.test.mjs`.
- **Die Kachelseite – «Hell | Schwarz | Foto»** (Inhaber 23. und 24.12.2026: **jeder Datensatz** samt Entwurf und Lade-Form; `RecordPane tiles` ·
  `DetailBody tiles`, Klassen `.erp-tiles`, Breite 1240 px): dieselben Abschnitte (`Card`), jeder als Kachel.
  - **Hell:** weisser Grund, Kacheln Grau-50 ohne Rahmen und Schatten; Zeilen und innere Flächen (`.erp-cell`) weiss, Felder nur, wo etwas
    fehlt oder geschieht (siehe «Felder»).
  - **Schwarz:** vor jedem Titel ein Lucide-Symbol weiss auf schwarzem Kästchen (36 px, `Card icon` · `SectionSep icon` →
    `TileIcon`), auf der schwarzen Kachel umgekehrt. Gewählt in einer Reihe (`.erp-seg`, Filter) = schwarz.
  - **Foto:** **genau eine schwarze Kachel** (`Card dark`, der Überblick) mit einem echten Bild (`public/brand/
    ueberblick-stahlbau-<Prüfsumme>.webp`, neue Fassung = neuer Name) unter einem dunklen Schleier, darauf Felder aus Glas
    (`.erp-go`). Text darauf ist weiss oder Grau-200.
  - **Glas** gibt es im ERP nur auf diesen Feldern. Die Sprungleiste der Kachelseite (`.erp-jumpbar`) klebt oben und ist
    deckend weiss wie der Kopf darüber, unten eine Haarlinie.
  - **Das rote Zeichen und «Nehmen»** stehen in der Titelzeile gleich nach dem Titel (`Card todo`), nie an einer Ecke.
  - Nebeneinander in `TileRow` («5-7», «7-5», «8-4», «4-8», «6-6», «4-4-4»; ohne Angabe eine Spalte, schmal untereinander),
    mehrere in einer Spalte `TileStack`; ein Bereichstitel `SectionSep` (28 px) mit Symbol über seinen Kacheln. Gestrichelt
    (`Card dashed`), wo etwas fehlt und angeboten wird.
  - **Rot ist hier auch Akzent**: der eine Hauptknopf, Fortschritt, Ring – nie in einer Überschrift; was überfällig ist, trägt
    immer sein Wort. Zahlen gross in ganzen Franken, die Rappen stehen im Abschnitt. Kein Dunkelmodus.
  - Der Anfang der Seite (`company-overview` · `user-overview` · `document-overview` · `article-overview` · `order-overview` · `piece-overview` · `template-overview`, gemeinsam
    `overview-ui`: `Go` · `Jump` · `TodoTiles`) ist nur Auskunft: jede Zahl aus der Abfrage ihres Abschnitts, ein Klick springt
    dorthin.
  - **Zwischen den Kacheln 32 px Weiss** (`--tile-gap`, Reihen, Spalten, Stapel; Inhaber 24.12.2026): man sieht, wo ein Abschnitt endet, auch
    wenn die Seite länger wird. Eng (14 px) steht nur, was zusammengehört: die Aufgaben. Nie ein eigener Abstand zwischen Kacheln.
- **Die Linie** (`flow-line`: `Line` · `LineCap` · `LineLink` · `LinePoint` · `LineFold`; Auftrag und Vorlage): senkrecht, am Handy gleich. Was dazukommt, steht
  auf der Linie, was schiefging, daneben (schmal darunter, eingerückt). Arbeit ist ein Kreis mit Nummer, Geld und Ware ein Quadrat, fertig ein Haken; dunkel ist
  die zurückgelegte Linie, gestrichelt das Geld, das noch kommt, **rot nur das eine Jetzt**, bernstein, was offen danebensteht. Ein Schloss ist ein schwarzes
  Etikett auf der Linie. Je Punkt eine Zeile, höchstens eine Tatsache. Breite 560 px, zum Bearbeiten 720 px (`wide`). Das kleine «+» auf der
  Linie (`LineInsert`) fügt ein: an der Vorlage überall, am Auftrag nur, wo der Server es erlaubt (R86), am Punkt steht dann «nur hier». Darüber das schwarze Band `.erp-gist`.
- **Zuklappen – EINE Stelle** (`Card fold`, `useFold`; heute nur der Auftrag): unter der Linie ist jeder Abschnitt auf jeder Breite eine Zeile mit seinem
  Stand und seinem roten Zeichen (`.erp-folds`). Der Kopf ist ein Knopf (`aria-expanded`), zugeklappt ist nur Darstellung: der Inhalt
  bleibt im Baum, keine Eingabe geht verloren. **Ein Sprung geht nie ins Leere** (`lib/jump`, der eine Weg für
  Sprungleiste, rotes Zeichen, «Jetzt», Feld einer Abweisung): er öffnet zuerst, was um sein Ziel zu ist, und bewegt nur die
  Fläche – nie `scrollIntoView`. Wächter `frontend/scripts/jump.test.mjs`.
- **Was in der Seite nach etwas fragt, ist ein grauer Kasten** (`.erp-box`), die Felder darin weiss. Derselbe Knopf, der ihn
  öffnet, schliesst ihn («Schliessen» mit ✕ – nie «Abbrechen», es ist noch nichts begonnen). Seltenes steht hinter «Mehr»
  mit dem, was davon gewählt ist, nie eine Pflichtwahl. Wächter `frontend/scripts/order-page.test.mjs`.
- **Am Handy (360–430 px) trägt jede Seite** (Dezember 2026): nichts ragt über den Rand, die Fläche
  schiebt sich nie seitwärts; was breiter ist (Tabelle, Sprungleiste), wischt in seinem eigenen
  Kasten. Zwei Regeln für alles: **jede Rasterspur `fr` ist `minmax(0, …fr)`** (eine nackte `1fr`
  wächst mit ihrem breitesten Inhalt – eine gekürzte Zeile tief darin schob den Verlauf 160 px über
  den Rand), eine Kachelreihe `minmax(min(100%, 240px), 1fr)`; **keine feste Breite ab 200 px ohne
  Grenze** (`maxWidth` oder `min(100%, …)`). Was schmal anders steht, sagt eine Container-Abfrage am
  Bauteil, nicht der Bildschirm: der Kopf eines Datensatzes (unter 560 px gehört dem Namen die ganze
  Breite unter Eyebrow und Status, er bricht um), die Parteien eines Belegs (untereinander), das
  Datum am Prozessbild (Wort über dem Feld). Wächter `frontend/scripts/narrow.test.mjs`.
- **Felder – «leise gefüllt, deutlich leer»** (ERP, Konto, Anmeldung, Website; Inhaber 23.12.2026): die
  Beschriftung sitzt in der oberen Linie. **Weiss heisst «hier fehlt oder geschieht etwas»** (U98): in der Kachel eines Datensatzes
  trägt ein gefülltes Feld in Ruhe das Grau der Kachel und behält seine Linie (`--field-rest`); leer, abgewiesen, unter der Maus und
  beim Tippen ist es weiss. Nie auch die leeren grau: das sähe gesperrt aus. In Formular, grauem Kasten, weisser Zelle, Pop-up, Konto und Website ist jedes Feld weiss. Gefüllt `--field-line`, leer `--field-line-empty` (mindestens 3:1), beim Tippen
  schwarz, Fehler rot mit Satz; nur lesbar ist Text ohne Rahmen. «Leer» bestimmt eine Stelle (`use-field`, `data-empty`); **ein Feld für alles** (`form/field.tsx`: `Field`, `SelectField`, `DayField`, Rahmen `FieldFrame`;
  Pflicht «| fehlt» nur solange leer). Wächter `frontend/scripts/field.test.mjs`.
- **Der Datensatz statt eines Worts dafür** (Inhaber 27.12.2026): meint ein Feld einen bestimmten Datensatz, steht er da, mit Nummer und Name,
  auch wenn er nur gilt, weil nichts gewählt ist (am Stück «Gehört»: unsere Gesellschaft, nicht «Uns»). Gelesen ist die Nummer eine Marke, die ihn
  öffnet (`ObjId`), am gespeicherten Feld öffnet ihn der Pfeil neben der Beschriftung (`ObjectSelect.opens`). Ein Wort steht nur für «nichts»
  («Keine»), für eine Regel («Nach der Ware verteilt») und für einen Zustand («frei bei uns»). Wächter `frontend/scripts/reference-field.test.mjs`.
- **Keine Farbe je Art**: das Symbol eines Datensatzes ist in Liste, Kopf und «+» schwarz bzw. weiss auf Schwarz.
- **Links die Datensätze, rechts der Assistent** (Inhaber 24.12.2026): das «+» (`capture/plus`) ist auf jeder Breite und auf der Website eine
  rote Wölbung am **rechten Rand** (43 px, Mitte auf 80 % der Höhe, tiefer als die Liste), das Blatt kommt von rechts (höchstens 460 px), in der
  Richtung des Fingers. Jede Wölbung trägt dieselbe helle Haarlinie (1 px, im Kern `lib/wave`). Auf dem Blatt zieht nur der Finger, die Maus markiert Text. Darin Grau-50-Kacheln mit schwarzem Kästchen, unten immer das weisse Feld.
- **Die Liste: «Zu tun» in einer Kachel, der Rest offen auf Weiss** (Inhaber 23.12.2026, gleich am Handy und am PC): oben ein graues
  Suchfeld, darunter der Filter als **Symbole**, gleich breit, das gewählte schwarz mit einem Strich (Name und Anzahl im Hover, der Name dazu über der Liste); jede Art steht immer da. Zuoberst
  der eigene Datensatz, dann die Kachel «Zu tun» (Grau-50, `.erp-feed-do`, drei Zeilen, `feed.TODO_ROWS`, dann «… weitere zeigen»; rechts, wie viele Datensätze
  warten), dann «Alle». Wo etwas zu tun ist, sagt die Zeile **was und seit wann** statt der Nummer (`what` vom Server, `lib/todo.todoWord`); beim
  Suchen und Filtern steht überall die Nummer. **Ein roter Punkt** heisst «zu tun», sonst keine Farbe; die gewählte Zeile ist nur grau; ein
  Zustand steht nur bei der Ausnahme (`use-feed-lists.rowNote`).
- **Die Hülle am Handy** (unter 768 px, `globals.css` «Die Hülle des ERP»; Inhaber 23.12.2026): es steht immer ein Datensatz da, die
  Liste liegt davor oder hinter einer **schwarzen Wölbung am linken Rand** (ziehen oder tippen; beim Öffnen wird sie weiss; sie ragt 43 px herein, weil die äussersten rund 20 px der
  Zurück-Geste des Handys gehören), das «+» in einer
  roten rechts. **Vom Start an gleich** (Inhaber 24.12.2026): er beginnt mit offener Liste, dahinter der eigene Datensatz bei «Zeit»; eine Liste
  über die ganze Seite gibt es nicht. **Eine Form für alle Wölbungen**: `lib/wave` (ERP `ui/wave-sheet`, Website
  `scripts/menu.ts`). Senkrecht scrollt **eine** Fläche (`.erp-scroll`), das ERP hat keinen Fuss, Schreiben öffnet ein Blatt über
  den ganzen Bildschirm. **Zurück schliesst die oberste Ebene** (`lib/use-back`); eine angefangene Anlage fragt vorher (`erp/page.leave`), eine
  unberührte nicht. **Gewählt ist überall schwarz** (`.erp-seg`, `.erp-pick`, `.erp-choice-tile`; nur die Zeile der Liste ist hellgrau). Gesten sind immer der zweite Weg, Tippen genügt:
  Zeile zur Seite = ihre Knöpfe, Liste nach unten = neu laden, Blatt nach unten = schliessen (`lib/use-pull-down`, auch die Anmeldung). **Ein Griff
  steht nur, wo sich das Blatt wirklich ziehen lässt.**
- **Einen Schritt erledigt die Bahn mit Ziel** (`ui/slide-rail`): den Griff bis zum Haken schieben oder den Haken antippen; fehlt
  etwas, ist sie gesperrt und sagt es. Kommen und Gehen nutzen dieselbe Grundlage (`lib/use-slide`).
- **Karten sind randlos:** kein Kasten, kein Meer, Länder ohne Daten hellgrau.
- **Verlauf – EIN Baustein an jedem Datensatz** (`history.tsx`, Inhaber 23.12.2026): oben die Filter «Nachrichten |
  Dokumente | Änderungen | Alles» (Vorgabe: Nachrichten), darunter die Eingabe, dann je Tag eine Linie mit Datum und je Eintrag dieselbe Zeile (`timeline.Entry`):
  Kästchen mit Symbol, fett was, grau wer, rechts Nummer und Uhrzeit, darunter der Inhalt. Eine Haarlinie verbindet die
  Kästchen. Eine Änderung steht technisch darunter (`feld: alt → neu`, Festbreite), auf drei Zeilen gekürzt mit «n weitere».
- **Die Bausteine** (nicht neu erfinden): `detail-frame.tsx` (Anatomie eines Datensatzes:
  `DetailHeader`, `RecordIcon`, `Card`, `SectionSep`, `TileIcon`, `TileRow`, `DETAIL_PANE`, `DetailBody`,
  `SpecSection`, `ReadField`, `DETAIL_MAXW`) · `history.tsx` (`HistoryCard`) · `controls.tsx`
  (`Label`, `Segmented`, `Dialog`) · `fields.tsx` (`StatusDot`)
  · `hints.tsx` (die eine Hover-Blase) · `ui/` (`ActionButton`, `LedgerRow`,
  `Amount`) · `module-ui.tsx` (`ValueBar`) · `object-select.tsx` (jedes Referenzfeld) · `form/field.tsx` (jedes
  Eingabefeld: `Field` · `SelectField` · `DayField`) · `fields.tsx` `MoreButton` (mehr laden) · `hints.tsx` `ErrorText` · `Quiet` · Klasse `.ix-micro` (Kleinschrift, Token `--micro`) · `skeleton.tsx` (Laden = die graue Form dessen, was kommt). Regeln und die ganze
  Liste: `frontend/CLAUDE.md`.

## 8. E-Mail

**Eine Vorlage für jede Mail des Hauses – wie ein Brief** (`mail_layout.compose`, Inhaber 28.11.2026;
**Richtung E «Leicht»** 07.12.2026, gewählt im Artefakt «Mail-Richtung»): eine **weisse Karte** (4 px wie der Kopf der Website, Knopf ebenso; Inhaber 20.12.2026;
Haarlinie Grau-200) auf Grau-100, kein Kasten im Kasten · **oben steht nur der Betreff** (Inter Tight 700, 18 px;
Inhaber 28.12.2026, Artefakt «INEXXIO E-Mail-Layout»), kein Logo, keine Linie ·
**drei Grössen** (Inhaber 10.12.2026, wie Googles eigene Mails): Betreff 18 · alles andere 14 (Text, Gruss, Knopf, Unterschrift – die Grösse einer gewöhnlichen Gmail-Mail) · Fusszeile 12; Inhalt und «Beste Grüsse aus ‹Ort›» in der Schrift des Textes (Inter 14 px, Ink) · gleich darunter, ohne
Strich, die **Unterschrift**: **ein Bild in der Schräge** (ohne Schatten, Ecken 3 px, durchsichtig, 50 px = so hoch wie die drei Zeilen daneben): das Foto der Person, die unterschreibt (`services/portrait`), sonst das Zeichen weiss auf Rot, einmal unter einer Sekunde bewegt (`mail_layout.SIGNET`),
daneben Name, Telefon, E-Mail des Postfachs · ein Knopf ohne Adresse darunter, **keine Tabelle** (was zählt, steht im Satz) ·
rechts daneben **das Bild der Übergabe** (250 × 50, gleich hoch und gleich schräg wie das Zeichen, der Titel weiss **im Bild**, nie in
Grossbuchstaben, je Sprache `uebergabe-<Nummer>-<Sprache>.png`; rechts ein kleines weisses Schild mit Pfeil in derselben Schräge, nicht rot; das ganze Bild ist der Link) · Unterschrift und Bild
rutschen am Handy untereinander · unter der Karte **eine ruhige Zeile**: am Rand links INEXXIO (67 × 18), rechts klein «ehemals» über
HS Steiner (88 × 28, je Sprache), **beide grau auf durchsichtigem Grund**, lesbar auf hell und dunkel; dazwischen, mittig, Kranbau |
Fahrzeugbau | Service und darunter Gesellschaft, Anschrift, Website (12 px, Grau-600). Am Handy stehen die Logos nebeneinander, der Text
darunter, die Website auf eigener Zeile. Bilder aus `make-assets.mjs --mail`: neue Fassung = neuer Name (Prüfsumme), frühere bleiben
liegen, gesendete Mails zeigen sie. Farben
nur aus den Tokens (Ink Grau-950, Text Grau-700, leise Grau-600, Haarlinie Grau-200); kein Rot ausser im
Zeichen der Unterschrift. Knöpfe in Ink; Links öffnen ein neues Fenster.
**Hell und dunkel**: wo das Programm den dunklen Modus meldet (Apple Mail, Outlook), trägt die Mail
ihre dunkle Fassung; Gmail kehrt selbst um und lässt Bilder stehen – darum sind die Logos grau
und die Schrift der Übergabe ist Teil des Bildes. **Outlook am PC**: feste 600 px, kein verstecktes Bild. Gruss und Bild stehen
in `website/src/config/inquiry.mjs` (`letter`, je Sprache). Alle Szenarien: Artefakt «Mail in jedem
Postfach».

## 9. Papier (A4)

**Eine Vorlage für jedes Papier** (`a4.py`: Offerte, Auftragsbestätigung, Rechnung, Proforma-Rechnung,
Quittung, Stornierung, Gutschrift, Mahnung, verfasstes Papier, AGB, Datenschutz, Impressum) – **ein
Standard für alle, nie je Papier** (Inhaber 07.12.2026): A4, Ränder 20 mm. **Der Kopf steht auf jeder
Seite** (`a4._head`): das Wort gross und blass (56 px für jedes Papier; nur ein Wort über 19 Zeichen wird im Verhältnis kleiner), das
Logo mit Unterzeile (39 mm, Vektor `backend/app/assets/logo-unterzeile.svg`) rechts, darunter «Nr. · Datum» (Rechtstext «Gültig ab …») auf einer Haarlinie. Links die
Anschrift (Fensterkuvert), rechts die Fakten (kleine graue Etiketten in gewöhnlicher Schrift wie der Unterschriftsblock, nie in Grossbuchstaben – Inhaber 14.12.2026); Positionen mit Seriennummer,
Köpfe einzeilig, Beträge rechtsbündig und tabellarisch; die Summe endet mit «Total CHF» fett über
einer Linie. **Der Absender steht einmal – in der Fusszeile** (Name, Sitz, MWST-Nummer, Seite x von n).
Rot nur im Logo. Die Schrift steckt im Dokument, die Seiten sind echte A4-Seiten (der Download hat so
viele Seiten, wie «Seite x von n» sagt) und bleiben auch am Handy ein A4-Blatt, als Ganzes verkleinert (`lib/paper-fit`). **Das PDF zum
Speichern macht der Server** aus demselben HTML (`services/paper_pdf`), nie der Druck des Browsers – ein Betrachter (`beleg/paper.Paper`,
alle Seiten untereinander) auf `/dokument` und im ERP-Datensatz. **Verfasste Papiere und Rechtstexte**
(Inhaber 08.12.2026): unter dem Kopf der **Titel** als Überschrift (600, 17 px, `fg-1`); Absätze und
Aufzählungen im **Blocksatz mit Trennung** (Kopf, Überschriften, Unterschriften linksbündig; Belege
nicht); der **Unterschriftsblock** in gewöhnlicher grauer Schrift (11 px, `fg-3`, keine Grossbuchstaben,
kein Sperrsatz), die Zeile «Partei · Firma» immer reserviert – alle Linien auf einer Höhe; darunter 11 mm plus die
12 mm hohe Linie Platz zum Unterschreiben. Keine Überschrift «Unterschriften»: 12 mm Abstand trennen die Blöcke vom Text. **Die Unterschrift** sitzt
auf der Linie, das Datum davor: nur Tinte auf durchsichtigem Grund, eng zugeschnitten (`lib/signature-ink.paperSignature`),
**die Tinte bis 16 mm hoch**, eine breite begrenzt die freie Breite der Spalte (`object-fit: contain`), links, ihr tiefster Punkt
berührt die Linie gerade (Inhaber 09.12.2026, Variante B); `mix-blend-mode: multiply` lässt die Linie auch unter einer älteren
(weissen) Unterschrift durchscheinen.

## 10. Logo

**Logo v5 «F1»** (Oktober 2026): Pfeil-E, das verschachtelte XX, der rote Schwung; O als gerundetes
Rechteck. **Nie umfärben, verzerren, nachbauen** – eine Änderung geht über den Generator
(`reference/assets/logo/generator/`, Kopien und Masse: dessen README).

| Datei | Wo |
|---|---|
| `inexxio-horizontal-light` · `-dark` | **Wortmarke allein:** Website-Kopf und Mobil-Menü (30 px, auch über dem Bild in Weiss; `Logo.astro`, Kopie `website/public/logo/inexxio-horizontal-*.svg`), Anmeldung (28 px, Kopie `frontend/public/brand/`), Suchmaschinen (`inexxio-horizontal-light.png`, JSON-LD), Laufkatze der Kran-Szenen, Schriftzug im Fuss (`schriftzug-fuss.svg`). |
| `inexxio-horizontal-tagline-*` | Mit «Kranbau \| Fahrzeugbau \| Service»: Papiere (39 mm, SVG), Vorschaubild (60 px, `make-assets.mjs`). `-light` auch auf Französisch, Englisch und Italienisch (`generator/make_taglines.py`). |
| `inexxio-horizontal-tagline-ehemals-*` | Dazu «ehemals HS Steiner»: Fuss der Website (56 px, dunkel); in der Mail nur HS Steiner, grau in der Fusszeile (88 px, PNG). `-light` in allen vier Sprachen. |
| `inexxio-symbol-red` | **Favicon** (Website `favicon.svg`, ERP `app/icon.svg`, PNG-Abzüge `make-assets.mjs`). |
| `inexxio-*-mono` | Einfarbig Ink: Gravur, Typenschild, Stempel. |
| `inexxio-*-red`, `inexxio-symbol-on-red` | Auf Logo-Rot. |

Schutzraum rundum ≈ ¼ der Versalhöhe; Mindestbreite Wortmarke 96 px, mit Unterzeile 196 px (Papier 39 mm ≈ 147 px am Bildschirm, gedruckt scharf), Symbol
16 px; nur auf Weiss, hellem Grau, Ink oder Logo-Rot. Kein zweiter Schwung neben dem Logo.

## 11. Schreiben

- **Sie**, kurze Sätze, eine Sache je Satz, Nutzen vor Aufzählung. Kein Werbe-Superlativ, kein
  Ausrufezeichen, kein Emoji. Versprechen so, dass man sie prüfen kann.
- Die Marke heisst **INEXXIO** (Versalien, auch im Fliesstext).
- **Oberfläche:** Knopf = Verb («Speichern», «Auftrag freigeben») · Bestätigung = Partizip
  («Gespeichert») · Fehler = ein Satz an der Stelle, der sagt, was zu tun ist, mit der Sache in «»
  · leer = «—» (`NOTHING`).

## 12. Das System ändern

1. Einen Wert ändern: nur in `colors_and_type.css`. Website und Frontend bauen ihn mit.
2. Ein neues Token nur, wenn es jemand liest – der Wächter verlangt es.
3. Einen neuen Website-Baustein: aus den Bausteinen §6 zusammensetzen; erst wenn keiner passt, ein
   neuer – mit Kopfkommentar und einer Zeile in §6.
4. Danach das Artefakt nachziehen (README, Tokens, Komponente).
5. Hinsehen, nicht nur bauen: eine unbekannte Tailwind-Klasse oder CSS-Variable erzeugt still
   nichts (`bg-dark` gibt es nicht, `bg-bg-dark` schon).
