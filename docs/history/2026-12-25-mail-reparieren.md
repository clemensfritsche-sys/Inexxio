# Mail, Schritt 1: Reparieren (25.12.2026)

Auftrag: alle Mails an einem Ort (Änderungsakte U86). Bevor das persönliche Postfach dazukommt, stimmt das Bestehende.

## Was falsch war und jetzt stimmt
| Bisher | Jetzt |
|---|---|
| Der Filter warf jede Mail weg, die Gmail unter «Benachrichtigungen» einordnet oder die einen Abmelde-Kopf trägt, auch von bekannten Kunden, still | Eine Regel (`mail_parse.belongs`): Antworten auf unsere Mails, bekannte Absender und automatische Mails mit PDF kommen immer herein |
| Abwesenheitsnotizen fielen nur zum Teil heraus | Nie eine Nachricht, nie eine Aufgabe |
| Eine Mail nur in HTML verlor die Adresse hinter jedem Link und Knopf | «Jetzt ansehen <https://…>», wie Gmail es im Klartext schreibt |
| Das Schloss wanderte über den Betreff: eine abgeschlossene «Offerte» schloss die «Offerte» fremder Kunden ab | Es folgt der Nachricht, auf die geantwortet wird (`MessageIn.answers`, `References`, Gmails Unterhaltung) |
| War die Nachricht wieder offen, konnte eine Antwort trotzdem abgeschlossen werden | Der Stand der beantworteten Nachricht entscheidet |
| Betreff und Text einer Nachricht standen im Klartext im Log | «[geheim]» (neue Einträge; die alten bleiben, das Log ist unveränderlich). Die gebaute Mail steht wie bisher als Prüfsumme da: sie belegt, was hinausging |
| Trug eine andere Nachricht schon Gmails Kennung, machte der Fehler den Versand ungeschehen, und die Mail ging noch einmal hinaus | Die Kennung steht im eigenen Savepoint, und die Notiz `mail.sent` nennt die Nachricht: was draussen ist, geht nie wieder |
| Lief die Verbindung zu Google ab, sagte es nur ein Punkt an der Gesellschaft | Aufgabe «Postfach neu verbinden» für den Admin |

## Bewusst so
- Ohne Angabe, worauf geantwortet wird, bleibt eine Mail von uns unter demselben Betreff an dieselbe Person abgeschlossen: lieber einmal
  zu viel als einmal offen. «Für alle öffnen» steht daneben.
- Der Newsletter eines Lieferanten, der im ERP steht, kommt jetzt herein. «Nie ins ERP» je Absender folgt mit Schritt 2.

## Geprüft
Jeder neue Test wurde gegen seine Bug-Form gegengeprüft (Filter, Abwesenheit, Kennung, Betreff, fremde Person, zweites Senden, Log).
