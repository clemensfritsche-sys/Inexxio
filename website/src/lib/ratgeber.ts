/**
 * Ratgeber – die Artikel liegen als Markdown in src/content/ratgeber/ (ein Artikel = eine
 * Datei, der Dateiname ist die Adresse). Hier werden sie eingelesen, die Kopfangaben
 * geprüft und als fertige Daten geliefert: neueste zuerst.
 *
 * Fehlt eine Pflichtangabe oder zeigt ein Link ins Leere, bricht der Build ab – lieber
 * kein Artikel als ein halber.
 */
import { processHtml } from './text.mjs';
import type { LinkItem } from '../content/types';
import { SOURCE, currentLang } from '../config/languages.mjs';
import { site } from '../config/site.mjs';
import { t } from '../i18n/t.mjs';

export interface Source { label: string; href: string }
export interface Heading { depth: number; slug: string; text: string }
/** Wer den Artikel schreibt – Name und Funktion aus `site.people` (eine Quelle), gewählt in den
    Kopfangaben mit `author: <schlüssel>` (z. B. `owner`). */
export interface Author { key: string; name: string; role: string }

export interface Article {
  slug: string;
  path: string;
  title: string;
  /** Kurzer Titel für <title> (mit Zusatz höchstens 60 Zeichen). */
  seoTitle: string;
  description: string;
  /** JJJJ-MM-TT */
  published: string;
  updated: string;
  author: Author;
  kurz: string[];
  /** Zeichnung (Schlüssel in src/assets/illustrations) – auf der Übersicht und im Kopf des Artikels. */
  illo: string;
  sources: Source[];
  related: LinkItem[];
  html: string;
  headings: Heading[];
}

interface MdModule {
  frontmatter: Record<string, unknown>;
  compiledContent: () => Promise<string>;
  getHeadings: () => Heading[];
}

/** Die Artikel in der Sprache dieses Builds: deutsch in ratgeber/, jede andere in ratgeber/<sprache>/
    (dieselben Dateinamen; scripts/languages.mjs prüft, dass jede Übersetzung da und aktuell ist). */
const LANG = currentLang();
const all = import.meta.glob<MdModule>('../content/ratgeber/**/*.md', { eager: true });
const modules: Record<string, MdModule> = Object.fromEntries(Object.entries(all)
  .filter(([p]) => (LANG.code === SOURCE ? !/ratgeber\/[a-z]{2}\//.test(p) : p.includes(`/ratgeber/${LANG.code}/`)))
  .map(([p, m]) => [`../content/ratgeber/${p.split('/').pop()}`, m]));

const fail = (file: string, msg: string): never => {
  throw new Error(`Ratgeber «${file}»: ${msg}`);
};

const text = (file: string, fm: Record<string, unknown>, key: string): string => {
  const v = fm[key];
  if (typeof v !== 'string' || v.trim() === '') fail(file, `«${key}» fehlt.`);
  return (v as string).trim();
};

/** YAML liest 2026-10-03 als Datum; Astro reicht es als ISO-Text weiter. */
const day = (file: string, fm: Record<string, unknown>, key: string): string => {
  const v = fm[key];
  const s = v instanceof Date ? v.toISOString() : typeof v === 'string' ? v : '';
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(s);
  if (!m) fail(file, `«${key}» muss ein Datum JJJJ-MM-TT sein.`);
  return m![1];
};

const list = <T>(file: string, fm: Record<string, unknown>, key: string, check: (x: unknown) => x is T): T[] => {
  const v = fm[key];
  if (!Array.isArray(v) || v.length === 0 || !v.every(check)) fail(file, `«${key}» fehlt oder ist unvollständig.`);
  return v as T[];
};

const PEOPLE = site.people as unknown as Record<string, { name?: string; role?: string }>;
const author = (file: string, fm: Record<string, unknown>): Author => {
  const key = text(file, fm, 'author');
  const p = PEOPLE[key];
  if (!p?.name || !p.role) fail(file, `«author: ${key}» – diese Person mit Name und Funktion gibt es in site.people nicht.`);
  return { key, name: p!.name!, role: p!.role! };
};

const isText = (x: unknown): x is string => typeof x === 'string' && x.trim() !== '';
const isSource = (x: unknown): x is Source =>
  !!x && typeof x === 'object' && isText((x as Source).label) && /^https:\/\//.test(String((x as Source).href));
const isRelated = (x: unknown): x is LinkItem =>
  !!x && typeof x === 'object' && isText((x as LinkItem).label) && /^\/[a-z0-9/#-]*$/.test(String((x as LinkItem).href));

function load(): Article[] {
  const out: Article[] = [];
  for (const [path, mod] of Object.entries(modules)) {
    const file = path.split('/').pop()!;
    const slug = file.replace(/\.md$/, '');
    if (!/^[a-z0-9-]+$/.test(slug)) fail(file, 'Dateiname nur aus a–z, 0–9 und Bindestrich.');
    const fm = mod.frontmatter;
    const published = day(file, fm, 'published');
    const updated = day(file, fm, 'updated');
    if (updated < published) fail(file, '«updated» liegt vor «published».');
    out.push({
      slug,
      path: `/ratgeber/${slug}`,
      title: text(file, fm, 'title'),
      seoTitle: text(file, fm, 'seoTitle'),
      description: text(file, fm, 'description'),
      published,
      updated,
      author: author(file, fm),
      kurz: list(file, fm, 'kurz', isText),
      illo: text(file, fm, 'illo'),
      sources: list(file, fm, 'sources', isSource),
      related: list(file, fm, 'related', isRelated),
      html: '',
      headings: mod.getHeadings(),
    });
  }
  return out.sort((a, b) => (a.updated === b.updated ? a.title.localeCompare(b.title, LANG.code) : b.updated.localeCompare(a.updated)));
}

const ARTICLES = load();

/** Alle Artikel, neueste zuerst – ohne den Text (der kommt mit `withBody`). */
export const articles = (): Article[] => ARTICLES;

export function article(slug: string): Article {
  const a = ARTICLES.find((x) => x.slug === slug);
  if (!a) throw new Error(`Ratgeber-Artikel «${slug}» gibt es nicht (src/content/ratgeber/${slug}.md).`);
  return a;
}

/**
 * Fussnoten: im Markdown `Satz.[^name]` und am Ende `[^name]: Text.` (GFM). Der Parser setzt die
 * Hochzahl und den Abschnitt am Ende des Texts; hier bekommen nur seine englischen Wörter die
 * Sprache der Seite, und der Titel des Abschnitts ist nur für Screenreader da.
 */
const FN = t('ui', { label: 'Fussnoten', back: 'Zurück zur Stelle {n}' });
const footnotes = (html: string): string =>
  html
    .replace(/<h2 class="sr-only" id="footnote-label">[^<]*<\/h2>/g, `<h2 class="visually-hidden" id="footnote-label">${FN.label}</h2>`)
    .replace(/aria-label="Back to reference ([\w-]+)"/g, (_, n) => `aria-label="${FN.back.replace('{n}', n)}"`);

/** Der Artikel mit fertigem HTML (Werte eingesetzt, Fussnoten in der Sprache der Seite). */
export async function withBody(slug: string): Promise<Article> {
  const a = article(slug);
  const mod = modules[`../content/ratgeber/${slug}.md`];
  return { ...a, html: footnotes(processHtml(await mod.compiledContent())) };
}

const DATE = new Intl.DateTimeFormat(LANG.locale, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
/** «3. Oktober 2026» */
export const formatDay = (iso: string): string => DATE.format(new Date(`${iso}T00:00:00Z`));
