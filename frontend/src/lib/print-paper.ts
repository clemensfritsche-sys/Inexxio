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

/** **Ein HTML vom Server drucken** (Etikett eines Artikels oder Stücks): in einem unsichtbaren Rahmen, der Druck
 *  des Browsers über `printFrame`. */
export async function printHtml(html: string): Promise<void> {
  const frame = document.createElement('iframe');
  frame.style.cssText = 'position:fixed;width:0;height:0;border:0;right:0;bottom:0';
  frame.setAttribute('aria-hidden', 'true');
  document.body.appendChild(frame);
  await new Promise<void>((done) => { frame.onload = () => done(); frame.srcdoc = html; });
  printFrame(frame);
  setTimeout(() => frame.remove(), 60_000);
}
