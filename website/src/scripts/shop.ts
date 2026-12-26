/**
 * ►►► Direkt bestellen (pages/produkte, pages/bestellung) – nur über die öffentliche Schnittstelle des ERP. ◄◄◄
 *
 * Der Block auf der Teileseite erscheint nur, wenn das ERP das Teil jetzt gerade verkauft; sonst bleibt die Anfrage. Name,
 * Adresse und Karte tippt der Kunde ins Zahlfeld von Stripe – unsere Seite sieht sie nie. Stripe lädt erst beim Klick.
 */
import { deviceOf, partMoney } from '../lib/parts.mjs';

/** Dieselbe Fassung wie im ERP (`@stripe/stripe-js`, Wächter frontend/scripts/stripe.test.mjs). */
const STRIPE_JS = 'https://js.stripe.com/endive/stripe.js';

interface Stock { most: number; price: string | number | null; shipping: (string | number)[]; paused_until: string | null }
interface Order {
  state: 'open' | 'ordered' | 'ready' | 'shipped' | 'picked' | 'cancelled'; number: string | null; article: number; name: string; count: number;
  price: string; shipping: string; total: string; pickup: boolean; day: string | null; short: boolean;
  tracking: string | null; tracking_url: string | null; may_cancel: boolean; papers: { word: string; number: string; url: string }[];
}
interface Field { mount: (el: HTMLElement) => void; destroy: () => void }
interface StripeJs { createEmbeddedCheckoutPage: (o: { fetchClientSecret: () => Promise<string> }) => Promise<Field> }

class Refused extends Error { constructor(readonly code: string) { super(code); } }

async function call<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(path, {
    method: body ? 'POST' : 'GET', cache: 'no-store', signal: AbortSignal.timeout(30000),
    headers: { Accept: 'application/json', ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body && JSON.stringify(body),
  });
  if (res.ok) return await res.json() as T;
  const said = await res.json().catch(() => ({})) as { code?: string };
  throw new Refused(res.status === 404 ? 'not_found' : said.code ?? 'failed');
}

const lang = () => document.documentElement.lang;
const words = (root: HTMLElement) => JSON.parse(root.dataset.words ?? '{}') as Record<string, string>;
/** Eine Nummer, wie wir sie überall schreiben: 100 034 912. */
const nr = (n: string) => n.replace(/\D/g, '').replace(/(\d{3})(?=\d)/g, '$1 ');
const day = (iso: string) => new Intl.DateTimeFormat(lang(), { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(`${iso}T12:00:00`));
const fill = (text: string, values: Record<string, string>) => text.replace(/\{(\w+)\}/g, (m, k: string) => values[k] ?? m);

function stripe(key: string): Promise<StripeJs> {
  return new Promise((resolve, reject) => {
    const make = () => resolve((window as unknown as { Stripe: (k: string) => StripeJs }).Stripe(key));
    if ('Stripe' in window) return make();
    const s = document.createElement('script');
    s.src = STRIPE_JS;
    s.onload = make;
    s.onerror = () => { s.remove(); reject(new Refused('failed')); };
    document.head.append(s);
  });
}

/** Der Block «Bestellen» eines Teils – `false`: es bleibt bei der Anfrage. */
export async function initBuy(root: HTMLElement, number: number): Promise<boolean> {
  const W = words(root);
  const at = <T extends HTMLElement>(sel: string) => root.querySelector<T>(sel)!;
  const [count, ways, sum, button, says, field, panel] = [
    at<HTMLOutputElement>('[data-count]'), at('[data-ways]'), at('[data-total]'), at<HTMLButtonElement>('[data-order]'), at('[data-says]'), at('[data-field]'), at('[data-panel]')];
  const [less, more] = [at<HTMLButtonElement>('[data-less]'), at<HTMLButtonElement>('[data-more]')];
  let stock: Stock;
  let n = 1;
  let before: string | null = null;
  let open: Field | null = null;
  const load = async () => { stock = await call<Stock>(`/api/v1/public/shop/parts/${number}`); };
  try { await load(); } catch { return false; }
  const pickup = () => root.querySelector<HTMLInputElement>('input[name="way"]:checked')?.value === 'pickup';
  const cost = () => (pickup() ? 0 : Number(stock.shipping[n - 1] ?? 0));
  const total = () => (Math.round(Number(stock.price) * 100) * n + Math.round(cost() * 100)) / 100;
  const show = () => {
    n = Math.max(1, Math.min(n, stock.most));
    count.value = String(n);
    less.disabled = n <= 1;
    more.disabled = n >= stock.most;
    const post = ways.querySelector<HTMLInputElement>('input[value="post"]')!;
    post.closest('label')!.hidden = !stock.shipping.length;
    if (!stock.shipping.length) ways.querySelector<HTMLInputElement>('input[value="pickup"]')!.checked = true;
    at('[data-cost]').textContent = partMoney(stock.shipping[n - 1] ?? 0);
    sum.textContent = partMoney(total());
  };
  const paused = at('[data-paused]');
  if (stock!.most < 1) {
    if (stock!.paused_until) { paused.textContent = fill(W.paused, { day: day(stock!.paused_until) }); paused.hidden = false; panel.hidden = true; root.hidden = false; }
    return false;
  }
  less.addEventListener('click', () => { n -= 1; show(); });
  more.addEventListener('click', () => { n += 1; show(); });
  ways.addEventListener('change', show);
  const back = () => { open?.destroy(); open = null; field.hidden = true; panel.hidden = false; button.focus(); };
  at('[data-back]').addEventListener('click', back);
  button.addEventListener('click', async () => {
    button.disabled = true;
    says.textContent = '';
    try {
      const made = await call<{ token: string; client_secret: string; publishable_key: string }>('/api/v1/public/shop/checkout', {
        article: number, count: n, pickup: pickup(), total: total().toFixed(2), lang: lang().slice(0, 2), before,
        device: deviceOf(location.search) || null });
      before = made.token;
      const js = await stripe(made.publishable_key);
      open = await js.createEmbeddedCheckoutPage({ fetchClientSecret: () => Promise.resolve(made.client_secret) });
      panel.hidden = true;
      field.hidden = false;
      open.mount(field.querySelector<HTMLElement>('[data-mount]')!);
      root.scrollIntoView({ block: 'start', behavior: 'smooth' });
    } catch (e) {
      const code = e instanceof Refused ? e.code : 'failed';
      says.textContent = W[code] ?? W.failed;
      if (code in W && code !== 'failed') {
        // Preis oder Bestand haben sich geändert: neu lesen, damit der nächste Klick stimmt.
        await load().then(() => { if (stock.most > 0) show(); else button.hidden = true; }).catch(() => undefined);
      }
    } finally { button.disabled = false; }
  });
  show();
  root.hidden = false;
  return true;
}

/** «Ihre Bestellung» – nach dem Bezahlen und über den Knopf jeder Mail. */
export async function initOrder(): Promise<void> {
  const root = document.querySelector<HTMLElement>('[data-order-page]');
  if (!root) return;
  const W = words(root);
  const asked = new URLSearchParams(location.search);
  const token = asked.get('t') ?? '';
  const key = encodeURIComponent(token);
  const at = <T extends HTMLElement>(sel: string) => root.querySelector<T>(sel)!;
  const missing = (key: 'missing' | 'failed') => {
    at('[data-title]').textContent = W[key];
    at('[data-lead]').textContent = W[`${key}Lead`];
    at('[data-body]').hidden = true;
    root.removeAttribute('aria-busy');
  };
  // Dieselbe Bestellung in einer anderen Sprache.
  document.querySelectorAll<HTMLAnchorElement>('a[hreflang]').forEach((a) => { a.search = `?t=${key}`; });
  const put = (sel: string, text: string) => { const el = at(sel); el.textContent = text; el.hidden = !text; };

  const show = (o: Order, pending = false) => {
    const state = pending ? 'pending' : o.state;
    const values = { nr: nr(o.number ?? ''), day: o.day ? day(o.day) : '', amount: partMoney(o.total) };
    at('[data-title]').textContent = W[state];
    at('[data-lead]').textContent = fill(o.short ? W.short : o.state === 'ordered' ? (o.pickup ? W.orderedPickup : W.orderedLead) : W[`${state}Lead`], values);
    put('[data-number]', o.number ? fill(W.number, values) : '');
    at('[data-item]').textContent = `${o.count} × ${o.name}`;
    at('[data-item-sum]').textContent = partMoney(Number(o.price) * o.count);
    at('[data-way]').textContent = o.pickup ? W.pickup : W.shipping;
    at('[data-way-sum]').textContent = partMoney(o.shipping);
    at('[data-sum]').textContent = partMoney(o.total);
    const track = at<HTMLAnchorElement>('[data-track]');
    track.hidden = !o.tracking_url;
    if (o.tracking_url) { track.href = o.tracking_url; track.querySelector('span')!.textContent = fill(W.track, { nr: o.tracking ?? '' }); }
    const again = at<HTMLAnchorElement>('[data-again]');
    again.hidden = o.state !== 'open' || pending;
    again.href = `${again.dataset.base}/${o.article}`;
    at('[data-papers]').replaceChildren(...o.papers.map((p) => {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = p.url;
      a.textContent = `${p.word} ${nr(p.number)}`;
      li.append(a);
      return li;
    }));
    at('[data-cancel]').hidden = !o.may_cancel;
    at('[data-sure]').hidden = true;
    put('[data-sure-says]', fill(W.sure, values));
    at('[data-body]').hidden = false;
    root.removeAttribute('aria-busy');
  };

  at('[data-cancel]').addEventListener('click', () => { at('[data-cancel]').hidden = true; at('[data-sure]').hidden = false; at<HTMLButtonElement>('[data-yes]').focus(); });
  at('[data-no]').addEventListener('click', () => { at('[data-cancel]').hidden = false; at('[data-sure]').hidden = true; });
  at('[data-yes]').addEventListener('click', async () => {
    const yes = at<HTMLButtonElement>('[data-yes]');
    yes.disabled = true;
    at('[data-says]').textContent = '';
    try { show(await call<Order>(`/api/v1/public/shop/orders/${key}/cancel`, {})); } catch (e) {
      const gone = e instanceof Refused && e.code === 'shipped';
      if (gone) await call<Order>(`/api/v1/public/shop/orders/${key}`).then((o) => show(o)).catch(() => undefined);
      at('[data-says]').textContent = gone ? W.tooLate : W.cancelFailed;
    } finally { yes.disabled = false; }
  });

  if (!token) return missing('missing');
  try {
    if (!asked.has('danke')) return show(await call<Order>(`/api/v1/public/shop/orders/${key}`));
    // Eben bezahlt: der Server fragt beim Dienst nach und legt den Auftrag an, falls die Meldung noch aussteht.
    for (let i = 0; i < 8; i += 1) {
      const got = await call<{ state: 'open' | 'pending' | 'paid'; order: Order }>(`/api/v1/public/shop/orders/${key}/arrive`, {});
      show(got.order, got.state === 'pending');
      if (got.state !== 'pending') break;
      await new Promise((r) => { setTimeout(r, 2500); });
    }
    history.replaceState(null, '', `${location.pathname}?t=${key}`);
  } catch (e) { missing(e instanceof Refused && e.code === 'not_found' ? 'missing' : 'failed'); }
}
