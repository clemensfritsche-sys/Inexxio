/**
 * ►►► Die Geräteseite (pages/geraet) – was der QR am Schild öffnet. ◄◄◄
 *
 * Die Adresse am Schild (`id.inexxio.com/100000825/K7M2Q9`) liefert dieselbe gebaute Seite aus; Nummer und Code liest dieses Skript
 * aus der Adresse. Der Satz zur Sicherheit und das Telefon stehen im Gebauten: sie sind da, auch wenn unser Server schweigt.
 */
import { devicePath, deviceRef, partMoney } from '../lib/parts.mjs';
import { initModel } from './model';
import { picture, put, type Part } from './parts';

interface Device {
  number: number; code: string; name: string; year: number | null; capacity_kg: string | null; scrapped: boolean;
  picture: string | null; model: string | null; papers: { key: 'manual' | 'conformity'; url: string }[];
  parts: (Pick<Part, 'number' | 'slug' | 'name' | 'sentence' | 'price'> & { picture: string })[];
}

/** So viele Teile stehen zuerst da. */
const FIRST = 6;
const spaced = (n: number | string) => String(n).replace(/(\d{3})(?=\d)/g, '$1 ');

/** Vom Schild her: auf die Hauptadresse und in die Sprache des Handys – `true`: die Seite lädt neu. */
function settle(root: HTMLElement): boolean {
  const { number, code, scanned } = devicePath(location.pathname);
  const host = location.host.replace(/^id\./, '');
  const paths = JSON.parse(root.dataset.paths ?? '{}') as Record<string, string>;
  const page = paths[navigator.language.slice(0, 2)] ?? paths.de;
  const home = host !== location.host;
  if (!home && !scanned) return false;
  location.replace(`${location.protocol}//${host}${page}${number ? `/${number}` : ''}${code ? `/${code}` : ''}${location.hash}`);
  return true;
}

export async function initDevice(): Promise<void> {
  const root = document.querySelector<HTMLElement>('[data-device-page]');
  if (!root || settle(root)) return;
  const at = <T extends HTMLElement>(sel: string) => root.querySelector<T>(sel)!;
  const { number, code } = devicePath(location.pathname);
  const enter = at<HTMLFormElement>('[data-enter]');
  const says = at('[data-enter-says]');
  const [n, c] = ['number', 'code'].map((name) => enter.elements.namedItem(name) as HTMLInputElement);
  enter.addEventListener('submit', (e) => {
    e.preventDefault();
    const ref = deviceRef(n.value, c.value);
    if (ref) location.assign(`${root.dataset.page}/${ref.replace('-', '/')}`);
    else says.textContent = says.dataset.shape ?? '';
  });
  const ask = (text: string) => { enter.hidden = false; says.textContent = text; root.removeAttribute('aria-busy'); };
  n.value = number;
  const ref = deviceRef(number, code);
  if (!ref) return ask(number && code ? says.dataset.shape ?? '' : '');

  const [known, sign] = ref.split('-');
  let found: Device;
  try {
    const res = await fetch(`/api/v1/public/device/${known}/${sign}?lang=${document.documentElement.lang.slice(0, 2)}`,
      { headers: { Accept: 'application/json' }, cache: 'no-store', signal: AbortSignal.timeout(12000) });
    if (res.status === 404) return ask(says.dataset.wrong ?? '');
    if (res.status === 429) return ask(says.dataset.many ?? '');
    if (!res.ok) throw new Error(String(res.status));
    found = (await res.json()) as Device;
  } catch {
    return ask(says.dataset.failed ?? '');
  }
  show(root, found, ref);
}

function show(root: HTMLElement, d: Device, ref: string): void {
  const at = <T extends HTMLElement>(sel: string) => root.querySelector<T>(sel)!;
  document.title = document.title.replace(/^[^|]*/, `${d.name} `);
  put(root, 'h1', d.name);
  put(root, '[data-number]', (root.dataset.number ?? '').replace('{nr}', spaced(d.number)));
  put(root, '[data-facts]', [d.year ? (root.dataset.year ?? '').replace('{year}', String(d.year)) : '',
    d.capacity_kg ? (root.dataset.capacity ?? '').replace('{kg}', d.capacity_kg) : ''].filter(Boolean).join(' | '));
  at('[data-scrapped]').hidden = !d.scrapped;
  if (d.picture) {
    picture(at('[data-main]') as HTMLImageElement, d.picture, '(min-width: 760px) 720px, 100vw', d.name);
    at('[data-main]').hidden = false;
  }
  at('[data-pic]').hidden = !d.picture && !d.model;
  initModel(root, d.model);
  for (const p of d.papers) {
    const link = at<HTMLAnchorElement>(`[data-paper="${p.key}"]`);
    link.href = p.url;
    link.hidden = false;
  }
  at('[data-parts-go]').hidden = false;
  shelf(root, d, ref);

  const field = root.querySelector<HTMLInputElement>('input[name="device"]')!;
  field.value = ref;
  field.dataset.says = `${d.name}, ${spaced(d.number)}`;
  document.getElementById(field.getAttribute('form') ?? '')?.dispatchEvent(new CustomEvent('inquiry:choice'));
  document.querySelectorAll<HTMLAnchorElement>('header a[hreflang], .site-menu a[hreflang], a.mrow[hreflang]')
    .forEach((a) => { a.href = `${a.getAttribute('href')}/${ref.replace('-', '/')}`; });
  root.removeAttribute('aria-busy');
  if (location.hash) document.querySelector(location.hash)?.scrollIntoView();
}

/** Die Teile zum Gerät: die häufigsten zuerst, ab sieben mit Suche und «Alle zeigen». */
function shelf(root: HTMLElement, d: Device, ref: string): void {
  const section = root.querySelector<HTMLElement>('[data-parts]')!;
  section.hidden = false;
  if (!d.parts.length) { section.querySelector<HTMLElement>('[data-none]')!.hidden = false; return; }
  const list = section.querySelector('ul')!;
  const template = section.querySelector('template')!;
  const cards = d.parts.map((p) => {
    const li = (template.content.cloneNode(true) as DocumentFragment).querySelector('li')!;
    const link = li.querySelector('a')!;
    link.href = `${link.getAttribute('href')}/${p.slug}-${p.number}?geraet=${ref}`;
    const img = li.querySelector('img')!;
    picture(img, p.picture, '(min-width: 760px) 230px, 50vw', '');
    put(li, 'b', p.name);
    put(li, 'small', partMoney(p.price) || (section.dataset.onRequest ?? ''));
    return { li, text: `${p.name} ${p.sentence} ${p.number}`.toLowerCase() };
  });
  list.append(...cards.map((c) => c.li));
  const search = section.querySelector<HTMLInputElement>('input[type="search"]')!;
  const more = section.querySelector<HTMLButtonElement>('[data-more]')!;
  const nothing = section.querySelector<HTMLElement>('[data-nothing]')!;
  let all = cards.length <= FIRST;
  const paint = () => {
    const words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
    let seen = 0;
    cards.forEach((c, i) => {
      c.li.hidden = words.length ? !words.every((w) => c.text.includes(w)) : !all && i >= FIRST;
      seen += c.li.hidden ? 0 : 1;
    });
    nothing.hidden = seen > 0;
    more.hidden = all || words.length > 0;
  };
  search.closest('label')!.hidden = all;
  search.addEventListener('input', paint);
  more.addEventListener('click', () => { all = true; paint(); });
  paint();
}
