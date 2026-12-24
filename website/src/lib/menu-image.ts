/**
 * Bild einer Seite im Menü – EINE Stelle für den Kopf (Kacheln) und das Menü am Handy (Zeilen):
 * ihr Titelbild (lib/titles), klein gerechnet auf `width`, sonst ihre Zeichnung.
 */
import { getImage } from 'astro:assets';
import { titleImage } from './titles';

/** Die Zeichnungen – als Datei (einmal geladen, lange im Cache), nicht im HTML. */
const illos = import.meta.glob<string>('../assets/illustrations/**/*.svg', { eager: true, query: '?url', import: 'default' });
const illo = (key: string): string => {
  const url = illos[`../assets/illustrations/${key}.svg`];
  if (!url) throw new Error(`Menü: Zeichnung «${key}» fehlt in src/assets/illustrations/.`);
  return url;
};

export async function menuImage(href: string, key: string, width: number): Promise<string> {
  const src = titleImage(href);
  return src ? (await getImage({ src, width, format: 'webp', quality: 70 })).src : illo(key);
}
