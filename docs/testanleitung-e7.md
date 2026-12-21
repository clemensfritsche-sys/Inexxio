# Testanleitung E7 «Lohn als Geldereignis» (Dev)

Nur auf https://inexxio-dev.web.app, als Admin. Voraussetzung: eine eigene Gesellschaft mit Lohn-Sätzen und
mindestens eine Person mit Lohnvertrag und Bankkonto (wie beim Lohnlauf bisher).

## A. Ohne zweite Person – wie bisher
1. Gesellschaft öffnen → «Lohnlauf» → Monat wählen.
2. Unter «Zweite Person» steht «Niemand – die Datei entsteht allein».
3. «Freigeben». Erwartet: oben «Zahltag … | Ausführung … | Journal <Nr>».
4. «Zahlungsdatei erstellen». Erwartet: die Datei steht da, mit «Journal <Nr>» (die nächste Nummer).

## B. Mit zweiter Person
1. Unter «Zweite Person» eine Person wählen, die eine E-Mail hat (z. B. eine Testperson «Treuhand»).
   Erwartet: «Jede Zahlungsdatei braucht zuerst den Zahlungsauftrag, unterschrieben von «…».»
2. Einen anderen Monat freigeben (oder neu freigeben). Erwartet: «Zahlungsdatei erstellen» ist gesperrt, das
   Schloss sagt «Zuerst den Zahlungsauftrag erstellen …».
3. «Zahlungsauftrag erstellen». Erwartet: ein Link «Zahlungsauftrag | wartet auf die Unterschrift».
4. Das Papier öffnen. Erwartet: je Person Name, IBAN gekürzt und Betrag, darunter die Summe und das
   Ausführungsdatum, ein Unterschriftsblock «Freigegeben als zweite Person».
5. Am Papier bei der zweiten Person «Anfragen». Die Mail geht an sie. Mit ihrem Konto über den Link
   unterschreiben (oder ist sie Personal: «Unterschreiben» im ERP).
6. Zurück im Lohnlauf. Erwartet: «unterschrieben», «Zahlungsdatei erstellen» ist frei. Datei erstellen.

## C. Was abgewiesen wird
- Die zweite Person bin ich selbst (Admin): Das Schloss sagt, jemand anderes macht die Datei.
- Ablehnen statt unterschreiben: «abgelehnt», es braucht einen neuen Auftrag («Neuen Zahlungsauftrag erstellen»).
- Nach der Unterschrift eine Abrechnung neu freigeben: Der Auftrag ist «veraltet», es braucht einen neuen.
- Eine Person ohne E-Mail als zweite Person wählen: Das wird mit einem Satz abgewiesen.

## D. Spesen
1. An einer Person «Quittung ablegen», dann «Bestätigen».
2. Erwartet: Im Verlauf (nur Admin) steht das Ereignis mit einer Journalnummer, ohne Betrag.

## E. Zurück auf «allein»
Unter «Zweite Person» wieder «Niemand» wählen. Erwartet: Die Datei entsteht ohne Auftrag.
