/**
 * ►►► Die Teile aus dem ERP: Regale (components/PartShelf) und die Produktseite (pages/produkte). ◄◄◄
 *
 * Beides liest EINE Liste, `GET /api/v1/public/parts` in der Sprache der Seite. Antwortet das ERP nicht, bleibt im Regal
 * der feste Katalog stehen, und die Produktseite sagt es mit dem Weg zurück.
 */
import { bookPage, inStock, noPage } from './part-index';
import { deviceOf, partMoney, partNumber } from '../lib/parts.mjs';
import { initModel } from './model';
import { initBuy } from './shop';

export interface Part { number: number; slug: string; shelf: string; name: string; sentence: string; fits: string; price: string | number | null; price_eur: string | number | null; model: string | null; pictures: { view: string; url: string }[] }

const WAIT = 12000;
let asked: Promise<Part[] | null> | undefined;

/** Die Liste – je Seite einmal geholt; `null` = keine Antwort. */
function load(): Promise<Part[] | null> {
  return (asked ??= (async () => {
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => ctrl.abort(), WAIT);
    try {
      const res = await fetch(`/api/v1/public/parts?lang=${document.documentElement.lang.slice(0, 2)}`, { headers: { Accept: 'application/json' }, signal: ctrl.signal });
      return res.ok ? ((await res.json()) as { parts: Part[] }).parts : null;
    } catch {
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  })());
}

export const at = (url: string, width: number) => url.replace('{w}', String(width));
export function picture(img: HTMLImageElement, url: string, sizes: string, alt: string): void {
  img.sizes = sizes;
  img.srcset = `${at(url, 700)} 700w, ${at(url, 1400)} 1400w`;
  img.src = at(url, 1400);
  img.alt = alt;
}
export const put = (root: ParentNode, sel: string, text: string) => {
  const el = root.querySelector<HTMLElement>(sel);
  if (el) { el.textContent = text; el.hidden = !text; }
};

export function initShelves(): void {
  document.querySelectorAll<HTMLElement>('[data-shelf]').forEach(async (root) => {
    const parts = (await load())?.filter((p) => p.shelf === root.dataset.shelf) ?? [];
    const list = root.querySelector('ul');
    const template = root.querySelector('template');
    if (!parts.length || !list || !template) return;
    const cards = parts.map((p) => {
      const card = template.content.cloneNode(true) as DocumentFragment;
      picture(card.querySelector('img')!, p.pictures[0].url, '(min-width: 960px) 600px, 100vw', p.name);
      put(card, '.pc__title', p.name);
      put(card, '.pc__text', p.sentence);
      put(card, '[data-price]', partMoney(p.price) || (root.dataset.onRequest ?? ''));
      const link = card.querySelector('a')!;
      link.href = `${link.getAttribute('href')}/${p.slug}-${p.number}`;
      return card;
    });
    list.querySelectorAll(':scope > li:not([data-keep])').forEach((li) => li.remove());
    list.prepend(...cards);
    root.closest<HTMLElement>('[data-shelf-section]')?.removeAttribute('hidden');
  });
}

export async function initPartPage(): Promise<void> {
  const root = document.querySelector<HTMLElement>('[data-part-page]');
  if (!root) return;
  const [shown, missing] = ['[data-part]', '[data-missing]'].map((s) => root.querySelector<HTMLElement>(s)!);
  const number = partNumber(location.pathname);
  const part = number ? (await load())?.find((p) => p.number === number) : undefined;
  root.removeAttribute('aria-busy');
  if (!part) { shown.hidden = true; missing.hidden = false; if (await load()) noPage(); return; }

  document.title = document.title.replace(/^[^|]*/, `${part.name} `);
  put(shown, 'h1', part.name);
  put(shown, '[data-sentence]', part.sentence);
  put(shown, '[data-fits]', part.fits);
  root.querySelector<HTMLElement>('[data-fits-row]')!.hidden = !part.fits;
  put(shown, '[data-price]', partMoney(part.price) || (root.dataset.onRequest ?? ''));
  root.querySelector<HTMLElement>('[data-tax]')!.hidden = part.price === null;
  const euro = Number(part.price_eur ?? 0);
  put(shown, '[data-euro]', euro ? (root.dataset.euro ?? '').replace('{amount}', new Intl.NumberFormat('de-CH', { minimumFractionDigits: 2 }).format(euro)) : '');
  put(shown, '[data-number]', String(part.number).replace(/(?=(\d{3})+$)/g, ' ').trim());
  views(root, part);
  initModel(root, part.model);
  bookPage(part);
  forDevice(root);
  void initBuy(root.querySelector<HTMLElement>('[data-buy]')!, part.number).then((sold) => { if (sold) inStock(); });

  const field = root.querySelector<HTMLInputElement>('input[name="part"]')!;
  field.value = String(part.number);
  field.dataset.says = part.name;
  const form = document.getElementById(field.getAttribute('form') ?? '') as HTMLFormElement | null;
  const source = form?.querySelector<HTMLInputElement>('input[name="source"]');
  if (source) source.value = location.pathname.slice(0, 80);
  form?.dispatchEvent(new CustomEvent('inquiry:choice'));

  // Dieselbe Seite in einer anderen Sprache: die Nummer findet das Teil, der Name in der Adresse ist nur zum Lesen.
  document.querySelectorAll<HTMLAnchorElement>('header a[hreflang], .site-menu a[hreflang], a.mrow[hreflang]').forEach((a) => { a.href = `${a.getAttribute('href')}/${part.slug}-${part.number}`; });
}

/** «Für Ihr Gerät»: wer vom Schild kam, nimmt es in Anfrage und Bestellung mit – geprüft wird es erst auf dem Server. */
function forDevice(root: HTMLElement): void {
  const device = deviceOf(location.search);
  if (!device) return;
  const link = root.querySelector<HTMLAnchorElement>('[data-device]')!;
  const number = device.slice(0, 9);
  link.href = `${link.getAttribute('href')}/${device.replace('-', '/')}`;
  link.querySelector('span')!.textContent = (link.dataset.text ?? '').replace('{nr}', number.replace(/(\d{3})(?=\d)/g, '$1 '));
  link.hidden = false;
  root.querySelector<HTMLInputElement>('input[name="device"]')!.value = device;
}

/** Das Hauptbild und, ab zwei Ansichten, die kleinen darunter. */
function views(root: HTMLElement, part: Part): void {
  const main = root.querySelector<HTMLImageElement>('[data-main]')!;
  const strip = root.querySelector<HTMLElement>('[data-views]')!;
  const template = strip.querySelector('template')!;
  const show = (i: number) => {
    picture(main, part.pictures[i].url, '(min-width: 960px) 60vw, 100vw', part.name);
    strip.querySelectorAll('button').forEach((b, n) => b.setAttribute('aria-pressed', String(n === i)));
  };
  if (part.pictures.length > 1) {
    strip.append(...part.pictures.map((p, i) => {
      const b = (template.content.cloneNode(true) as DocumentFragment).querySelector('button')!;
      b.setAttribute('aria-label', strip.dataset[p.view] ?? part.name);
      b.querySelector('img')!.src = at(p.url, 700);
      b.addEventListener('click', () => show(i));
      return b;
    }));
    strip.hidden = false;
  }
  show(0);
  main.hidden = false;
}
