# Mail-Vorlage: Richtung E «Leicht» (07.12.2026)

## Was
Die eine Mail-Vorlage (`backend/app/services/mail_layout.py`) im Kleid, das der Inhaber im Artefakt
«Mail-Richtung» aus fünf Richtungen zusammengestellt hat:

- weisse Karte mit 8 px Radius auf Grau-100, ohne Rahmen; kein Kasten im Kasten (auch der Knopf einer
  Aktion steht jetzt frei)
- Briefkopf ohne Linie: links INEXXIO mit Unterzeile, rechts «ehemals HS Steiner» in Schwarz
- Überschrift = Betreff (wie Richtung B)
- vor der Unterschrift ein kurzer Strich, nicht bis zum Rand (wie bisher geschätzt)
- Unterschrift mit rundem Foto
- unten ein Bild randlos (wie Richtung C, aber hell) statt des Streifens mit kleinem Bild und Satz
- Fusszeile unter der Karte, mittig

## Warum so
- **Schrift im Bild statt darüber**: Gmail kehrt im dunklen Modus die Schriftfarben um und lässt Bilder
  stehen – weisser Text auf dem Foto würde schwarz. Outlook am PC zeigt kein Hintergrundbild. Ein Bild
  mit eingebrannter Schrift (je Sprache) ist die einfache Form, die überall gleich aussieht. Der Satz
  steht im `alt` und in der Textfassung.
- **Heller Rand um die schwarze Logoschrift**: gemessen – im dunklen Gmail stand das Logo schwarz auf
  fast schwarz (Fehler bestand schon vorher; der Docstring behauptete den Rand, das Bild hatte keinen).
- **Outlook am PC**: kennt `display:none` und `max-width` nicht. Vorher zeigte es das weisse
  Dunkel-Logo mit (Platz) und zog die Mail über die ganze Fensterbreite. Jetzt `<!--[if mso]>`: feste
  600 px, das dunkle Bild bekommt es nicht, «ehemals» fest 200 px.
- **Bilder in der Breite des Logos**: das Logo-PNG war 200 × 30 bei einem Seitenverhältnis von 197 × 30;
  der Wächter des Trennstrichs schlug beim dunklen Bild an (Strich 3 px neben der erwarteten Stelle).
  Die Breite folgt jetzt aus Höhe und Ausschnitt.

## Gebaut
- Bilder: `website/scripts/make-assets.mjs --mail` (Logos mit Prüfsumme im Namen, das Bild unten mit
  Nummer: `inquiry.letter.promo.src = '/mail/uebergabe-1-{lang}.jpg'`).
- Wächter `test_mail_layout`: Karte ohne Rahmen auf Grau; jedes Logo-PNG durchsichtig, das helle mit
  hellem Rand (gegengeprüft: das alte `unterzeile-43474396.png` fällt durch, 0 helle Pixel), das dunkle
  ohne Schwarz; Trennstrich; Briefkopf mit «ehemals», ohne Linie, Outlook-Weichen; kurzer Strich; Bild
  je Sprache vorhanden.

## Gemessen
Echte Offerte aus `compose`, in Chromium gerendert (hell, dunkel per `prefers-color-scheme`, 760 px und
iPhone 13) und nachgestellt (Gmail dunkel: Farben umgekehrt, Bilder nicht; Outlook am PC:
MSO-Weichen aufgelöst, `<style>`, Radien und `max-width` weg). Artefakt «Mail in jedem Postfach».
Nachgestellt heisst nicht geprüft im echten Programm – ein Testmail ins eigene Gmail und Outlook bleibt
der letzte Blick.

## Verworfen
- Text als HTML über einem Hintergrundbild (Gmail dunkel, Outlook am PC).
- Ein Dienst zum Testen in echten Mailprogrammen (Litmus u. ä.) – monatliche Kosten für ein Problem, das
  ein Testmail an sich selbst löst.

## Nachtrag: Testmail (abends)
- Ein Testmail über das Gmail-Werkzeug von Claude kam **ohne jeden Hintergrund und ohne `<style>`**
  an (das Werkzeug putzt das HTML): Karte unsichtbar, Knopf weiss auf weiss. Kein Fehler der
  Vorlage – ein echter Test geht aus dem ERP (dort schickt das Postfach das HTML unverändert).
- Entscheid Inhaber: **Haarlinie um die Karte** (wie die alte Vorlage, man sieht den Behälter
  überall) und **kein heller Rand** um die Logos – im dunklen Gmail lieber schwarz auf dunkel.

## Nachtrag: weisses Band oben
- Die echte Mail aus dem ERP (Gmail dunkel) zeigte: Linie und Bild unten sitzen, die Logos sind
  schwarz auf dunkel kaum lesbar. Idee des Inhabers: **der Kopf als weisses Band, randlos – wie das
  Bild unten, nur weiss**. Gebaut als EIN Bild (`briefkopf-<Prüfsumme>.png`, 600 × 104): in jedem
  Modus gleich, keine helle/dunkle Fassung, keine Outlook-Weichen im Kopf mehr. Einfacher als vorher.

- Danach (Inhaber: «wirkt unscharf»): die Bilder der Mail werden **dreifach** gerechnet (Handys zeigen 3 Pixel je Punkt), das Bild unten als JPEG 90 – `uebergabe-2-*`. Die Schrift bleibt im Bild: als Text würde Gmail dunkel sie umfärben, Outlook am PC zeigt kein Hintergrundbild.

## Nachtrag: Linie unter dem Kopf
- Probe im Artefakt «Mail-Vorlage heute», dann «übernehmen»: unter dem Briefkopf eine Haarlinie so breit
  wie der Text (trennt im hellen Modus Kopf und Inhalt auf derselben weissen Fläche); der kurze Strich
  unter dem Gruss ist weg, die Unterschrift rückt näher (14 px statt Strich und 22 px).
