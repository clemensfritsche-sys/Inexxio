/** Wo auf einem Papier unserer Vorlage die Nummer steht – dieselbe Marke wie `a4.NR_MARK` im Backend. */
const NR_MARK = '<!--nr-->';

/**
 * **Das Papier im Entwurf** – die Nummer entsteht erst mit der Freigabe; bis dahin steht an ihrer Stelle, dass sie
 * kommt. Nur für die Anzeige: die Datei behält ihre Marke, sonst fände der Server die Stelle nicht mehr.
 */
export function draftPaper(html: string): string {
  return html.replaceAll(NR_MARK, 'Nr. folgt mit «Freigeben»&ensp;|&ensp;');
}
