# Stücke in der Liste, ein Ort für Vorschläge (27.12.2026)

**Auftrag (Inhaber):** Stücke sind im Feed nicht sichtbar; wo Vorschläge an einem Datensatz stehen, neu beurteilen – «robust,
einheitlich, klar». Drei Fachleute (Bedienung, Architektur, Kritiker aus dem Betrieb) haben je einen Bericht geschrieben und
danach denselben gemeinsamen Entwurf gegengeprüft.

**Eigentliche Ursache:** «Zu tun» zählte alle Aufgaben, zeigte aber nur Datensätze, deren Zeile schon geladen war. Stücke waren nie
geladen (E9 hatte sie bewusst weggelassen), ebenso jeder Auftrag, Artikel und jedes Dokument hinter Zeile 100. Die Aufgabe war da
und stand nirgends.

**Gebaut**
- «Zu tun» kommt aus den Aufgaben selbst, in der Reihenfolge des Servers, drei Zeilen und «… weitere zeigen» (`feed.pinnedRows`).
- Stücke: Filter, Suche (eigener Block, höchstens 5), Scanner-Vorschläge, «Zu tun»; `GET /erp/pieces/list`. Nicht unter «Alle».
  In der Liste ohne die Artikelnummer im Namen (`record-name.pieceName`), Zeichen ist das Schild statt der zweiten Schachtel.
- Jede Art steht immer im Filter; über der gefilterten Liste steht ihr Name; «100+», solange der Server noch Seiten hat.
- Vorschläge bleiben immer zuoberst, an jedem Datensatz gleich; ihr Platz ist frei, bevor sie geladen sind.
- Einen fremden Vorschlag sieht der Admin nicht mehr als Aufgabe: seine Karte sah er dort nie.
- «Öffnen» ohne bekannte Stelle tat auf derselben Seite nichts: jetzt ein Satz und «Von Hand erledigt».

**Verworfen**
- Der Vorschlag an der Stelle, die er ändert: nur drei Stellen sind bekannt, Abschnitte fehlen je nach Recht oder sind zu.
- Eine eigene Seite für Vorschläge, «Alle übernehmen»: man sähe nicht mehr, worüber man entscheidet.
- Ein Stapel ab zwei Vorschlägen und eine Tür «Nächster Vorschlag» nach «Übernehmen»: beides war gewünscht und fiel in der
  Gegenprüfung – «Zu tun» zeigt jetzt alle. Kommt wieder, wenn jemand bei vielen Vorschlägen trotzdem sucht.
- Stücke mit Bezeichnung oder Betriebsmittel zuerst: Filter und Suche genügen, «das jüngste zuerst» gilt überall.

**Geprüft** im Browser (1440, 390, 360 px) mit echter Datenbank und 120 Schrauben: Filter, Suche, Blättern (123 von 123), vom
«Zu tun» zum Stück, «Übernehmen», danach ist beides weg.
