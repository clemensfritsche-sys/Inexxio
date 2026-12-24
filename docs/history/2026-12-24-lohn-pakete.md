# Lohn: Paket 1, Paket 2 und die Nachzahlung nach dem Austritt (24.12.2026)

Anlass: die Rundum-Prüfung des Lohns. Der gewöhnliche Fall rechnete auf den Rappen richtig, die Ränder nicht. Entscheide U70–U72.

## Was gebaut wurde
- **Rechnung**: Pensionskasse über das Kalenderjahr nachgeholt; 13. aus der Basis des Jahres statt aus dem Vertrag im Dezember, nach
  Austritt und Wiedereintritt nicht doppelt; unbezahlter Urlaub je Kalendermonat mit Deckel; negative Auszahlung mit Ausweg im Satz;
  Quellensteuer: Überstunden, Ferienentschädigung und Minusstunden aperiodisch (KS 45 Ziffer 6.6), Gesamtgrad ohne Deckel.
- **Lauf**: wer nicht kann, wartet allein; Aufgaben 12 Monate zurück; Datei nie mit einem Tag in der Vergangenheit, «bezahlt» je Datei
  und erst ab dem Ausführungstag; Zeilen, die nie bezahlt würden, werden abgewiesen; ein Monat gehört einer Gesellschaft.
- **Nachlauf** (Migration 264): neu gerechnete Schlussabrechnung minus schon Abgerechnetes, als eigene Abrechnung.
- **Bank und Buchhaltung**: Lohndatei bis 60 Tage zurück, «Lohn zurück», Kostenart «Sozialversicherungen» auf 223.
- **Papiere**: `services/a4_flow` bricht um; Quellensteuer-Abrechnung zeigt alle Spalten.
- **Zweite Person**: sieht den Zahlungsauftrag ohne Rechte, bekommt die Aufgabe, ihre Unterschrift deckt Name, Konto und Betrag.
- **Oberfläche**: «Herunterladen», «bezahlt» je Datei, Vorbelegungen am 1. des Monats, Handy.

## Abweichungen vom Soll und warum
- **Monat des Nachlaufs** = heute, höchstens Dezember des Austrittsjahrs; das Soll verlangte den Monat nach A und hielt im neuen Jahr
  an. Alle Forderungen werden mit dem Austritt fällig (OR 339) – ein Austritt am 31.12. hätte sonst nie korrigiert werden können.
- **Mehrere Nachläufe im Monat** sind möglich; das Soll liess einen zu.
- **Fristloser Austritt im bezahlten Monat** ist ein Nachlauf gegen die gewöhnliche Abrechnung, kein Halt.

## Bewusst nicht
Quellensteuer Thurgau · Quellensteuer im Nachlauf · Kleinstlohn · eigene Absenzarten für krankes Kind und Betreuung (nur ein Hinweis) ·
«nochmals bezahlen» nach einer Rückweisung der Bank (Gefahr der Doppelzahlung).

## Was die unabhängige Prüfung fand (und behoben ist)
Zwei Prüfende bauten einen eigenen Rechner und stellten die Lagen gegen die Datenbank nach; ein dritter Durchgang lief im Browser.
- **Doppelt oder nie bezahlt**: jede Abrechnung hält jetzt ihre Zeilen von Hand fest (`slip.lines`, `pay_slips.used_lines`). Vorher zahlte
  der erste Monat nach einem Wiedereintritt eine schon ausbezahlte Zeile nochmals, und eine Zeile nach dem Austritt ging verloren.
- **Austritt**: der im Januar 2027 las die Zeit nicht; eine geplante Lohnerhöhung nach dem Austritt galt als Wiedereintritt
  (`time_book.lapsed`); freigegebene Monate danach ohne Datei galten als bezahlt.
- **Sackgasse**: ein Nachlauf mit Quellensteuer oder nach einem Todesfall lässt sich «von Hand regeln», mit Grund.
- **Konto und Gesellschaft**: es zählt das Konto am Tag der Zahlung und die Gesellschaft, die den Monat abrechnete; eine unbrauchbare
  Anschrift hält nur diese Person auf.
- **Abzüge**: alle Zeilen «Lohn entfällt» eines Monats zusammen höchstens der verdiente Lohn; Unfall im Austrittsmonat.
- **Quellensteuer**: der 13. am Austritt und mit zweiter Stelle nach den Beispielen im KS 45.

Gemessen: 325 Anstellungen mit 2'716 Abrechnungen gegen den eigenen Rechner ohne Abweichung; 10 Personen über 24 Monate: Aufgabenliste
0,7 s, Lohnlauf 0,9 s. Offen: `docs/backlog.md`.
