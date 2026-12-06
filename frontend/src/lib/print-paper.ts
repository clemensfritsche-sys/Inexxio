/**
 * ►►► **Ein Papier als PDF speichern – der Druck des Browsers, kein PDF-Generator.** ◄◄◄
 *
 * Die A4-Vorlage (`services/a4.py`) trägt ihren Druckstil selbst; der Dateiname des PDF ist der
 * Titel der Seite – für die Dauer des Drucks der des Papiers. EINE Stelle für die Dokumentseite
 * (`beleg/paper`) und den Datensatz im ERP (`document-detail`).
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

/** Ein Papier, das nicht schon in einem Rahmen steht: unsichtbar laden, drucken, wieder weg. */
export function printHtml(html: string): void {
  const frame = document.createElement('iframe');
  frame.setAttribute('sandbox', 'allow-same-origin allow-modals');
  frame.setAttribute('aria-hidden', 'true');
  frame.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0';
  frame.onload = () => {
    const gone = () => frame.remove();
    frame.contentWindow?.addEventListener('afterprint', gone);
    printFrame(frame);
    setTimeout(gone, 60_000);
  };
  frame.srcdoc = html;
  document.body.appendChild(frame);
}
