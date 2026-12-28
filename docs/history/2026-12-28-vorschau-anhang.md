# Ein Mail-Anhang zeigt sich in der Vorschau (28.12.2026)

**Auslöser:** Die Quittung einer Behörde (PDF, 72 KB) kam als `application/octet-stream` («unbekannte Datei»). Das ERP
übernahm die Angabe, der Entwurf zeigte statt des Papiers ein Symbol. Beim Freigeben wurde die Sorte schon immer am Inhalt
erkannt – nur die Vorschau davor glaubte dem Absender.

**Jetzt:** eine Regel, `domain/file_text.sniff` (vorher in `services/documents`), an den Stellen, an denen eine Datei
hereinkommt: `mailbox._file` (Verlauf und «Übrige Mails») und `attachments.store_raw` (Dokumente, Gespräch, Claude über MCP).
Dazu erkannt: GIF, und ein PDF mit Leerzeichen vor dem Kopf.

**Verworfen:** im Browser nach der Endung `.pdf` gehen – eine zweite Regel, und die Endung behauptet ebenfalls der Absender.
Eine Migration braucht es nicht: ein Mail-Anhang wird bei jedem Öffnen frisch aus Gmail geholt.
