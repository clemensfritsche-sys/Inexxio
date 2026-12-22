# R3 – Klickprüfung E11–E14 (22.12.2026)

> Rundenbericht (kein Ist-Stand). Befunde und Urteile je Punkt: `2026-12-22-expertenrunde-chrome-e11-e14.md`.

**Auslöser.** Drei Testläufe mit Claude in Chrome auf Dev, 58 Punkte. Die Runde prüfte jeden: stimmt er, warum ist es so,
was ist die kleinste Lösung. Gebaut wurde, was «Fehler» oder «lohnt» hiess; der Inhaber entschied vier Fragen (Akte U44).

**Die Ursachen, die mehr erklärten als einen Befund**
- Die Oberfläche fragte nur nach «ist dran». Nacharbeit, der Schritt vor einer offenen Prüfung und die Stückwahl fehlten darum
  zusammen. Jetzt sagt der Server je Stück, ob es geht (`may_do`). Der Server konnte es immer, und nur ihn prüften die Tests.
- Ein von Hand gesperrtes, abgeschlossenes Stück hielt den Auftrag für immer offen: der Ablauf kannte nur die Sperre der Prüfung.
- `money.addressee` schnitt die erste Zeile der Anschrift weg, im Glauben, dort stehe der Name. Der Test benutzte eine Adresse in
  genau dieser falschen Form. Auf Produktion seit E4; behoben mit dem nächsten Release.
- Der Satz einer Abweisung wurde am Knopf unterdrückt, wenn er zu einem Feld im Schritt gehörte. Zeigte das Feld ihn nicht, blieb
  es still. Jetzt steht er immer auch beim Knopf.

**Bedienung.** Am Handy begann die Arbeit nach 1'517 px. Der Auftrag beginnt jetzt mit dem, was dran ist; der Rest ist je eine
Zeile. Das grosse Schritt-Blatt (Variante B) wartet, bis jemand aus der Halle damit gearbeitet hat. Eine eigene Hallen-Oberfläche
ist verworfen.

**Verworfen.** Erledigen nimmt den Schritt still mit (verschiebt die Zeit einer anderen Aufgabe) · Kosten und Ausgaben zusammenlegen
(verschiedene Rechte) · die Berichtigung sperrt die zweite Prüfung (Inhaber: so lassen).

**Nicht gesehen.** Echtes iPhone, echte Kamera, Entwurf am Artikel mit Änderung, Prüfprotokoll und Konformitätserklärung mit den neuen
Zeilen, Lohn mit Vertrag.

**Rollback** auf develop: `2b2834522195512efb7f6f9b7721b0a68ae6d360` (E15). Migration 242 entfernt Anmelde-Codes endgültig.
