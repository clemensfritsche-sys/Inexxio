/**
 * ►►► **Ein Papier als PDF speichern – der Druck des Browsers, kein PDF-Generator.** ◄◄◄
 *
 * Die A4-Vorlage (`services/a4.py`) trägt ihren Druckstil selbst; der Dateiname des PDF ist der
 * Titel der Seite – für die Dauer des Drucks der des Papiers. EINE Stelle, gerufen vom EINEN
 * Betrachter `beleg/paper.Paper` (Dokumentseite und ERP) über seinen sichtbaren Rahmen.
 */
export function printFrame(frame: HTMLIFrameElement): void {
  const win = frame.contentWindow;
  if (!win) return;
  const before = document.title;
  const title = frame.contentDocument?.title;
  if (title) document.title = title;
  try {
    win.focus();
    win.print();
  } finally {
    setTimeout(() => { document.title = before; }, 0);
  }
}
