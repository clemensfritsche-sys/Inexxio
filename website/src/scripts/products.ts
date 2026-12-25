/**
 * ►►► Der Konfigurator (components/Konfigurator.astro): das Bild antwortet, der Preis folgt. ◄◄◄
 *
 * Die Antworten sind gewöhnliche Radios, die zum Anfrage-Formular gehören (`form="…"`) – ohne dieses Skript lässt sich
 * genauso wählen und anfragen, nur wechselt das Bild nicht und statt des Betrags steht ein Satz da.
 *
 * - **Bild:** es zählt, was zuletzt geschah – gewählt oder zu einer Frage gescrollt. Gewechselt wird erst, wenn das neue
 *   Bild fertig ist; kommt es nicht, bleibt das alte. Geladen wird je Frage, sobald sie dran ist.
 * - **Farbe:** eine Antwort mit `data-paint` färbt das Bild um (SVG-Filter im Konfigurator).
 * - **Preis:** `GET /api/v1/public/prices` (Artikel im ERP, Kachel «Verkauf»). Ohne Antwort bleibt der Satz stehen.
 */
import { francs, isCustom, pictureOf, spanOf } from '../lib/choice.mjs';

interface Option { id: string; place?: string; custom?: boolean }
interface Setup {
  questions: { id: string; options: Option[] }[];
  pictures: { when: Record<string, string>; asks?: string }[];
  /** Das Bild zeigt alles Gewählte zusammen, nicht die Frage, bei der man gerade ist. */
  sum?: boolean;
  words: { range: string; noRange: string; price: string; noRangeText: string; custom: string };
}
type Prices = Record<string, { low: number; high: number }>;

const WAIT = 4000;

async function loadPrices(): Promise<Prices> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), WAIT);
  try {
    const res = await fetch('/api/v1/public/prices', { headers: { Accept: 'application/json' }, signal: ctrl.signal });
    if (!res.ok) return {};
    const { prices } = (await res.json()) as { prices: Record<string, { low: string | number; high: string | number }> };
    return Object.fromEntries(Object.entries(prices).map(([k, p]) => [k, { low: Number(p.low), high: Number(p.high) }]));
  } catch {
    return {};
  } finally {
    window.clearTimeout(timer);
  }
}

export function initProducts(): void {
  document.querySelectorAll<HTMLElement>('[data-konfig]').forEach(setup);
}

function setup(root: HTMLElement): void {
  const { questions, pictures, sum, words }: Setup = JSON.parse(root.dataset.konfig ?? '{}');
  const views = Array.from(root.querySelectorAll<HTMLElement>('[data-view]'));
  const asks = Array.from(root.querySelectorAll<HTMLElement>('[data-ask]'));
  const says = root.querySelector<HTMLElement>('[data-says]');
  const stage = root.querySelector<HTMLElement>('[data-stage]');
  const [amount, note] = ['amount', 'note'].map((n) => root.querySelector<HTMLElement>(`[data-price="${n}"]`));
  const form = document.getElementById(root.dataset.form ?? '') as HTMLFormElement | null;
  const order = questions.map((q) => q.id);
  let active = order[0];
  let shown = 0;
  let wanted = 0;
  let prices: Prices = {};

  const answers = () => Object.fromEntries(Array.from(root.querySelectorAll<HTMLInputElement>('input[type="radio"]:checked'))
    .map((el) => [el.name.replace('choice_', ''), el.value]));

  /** Die Bilder einer Frage holen, bevor sie gebraucht werden (`hidden` = noch nicht geladen). */
  const fetchFor = (question: string) => pictures.forEach((p, i) => { if ((question in p.when || p.asks === question) && views[i]) views[i].hidden = false; });

  const paint = async () => {
    const next = pictureOf(pictures, order, answers(), sum ? order[order.length - 1] : active);
    if (next === wanted) return;
    wanted = next;
    const view = views[next];
    view.hidden = false;
    try { await view.querySelector('img')?.decode(); } catch { if (wanted === next) wanted = shown; return; }
    if (wanted !== next) return;            // inzwischen anders gewählt
    views.forEach((v, i) => { v.classList.toggle('is-under', i === shown && view.classList.contains('kf__view--photo')); v.classList.toggle('is-on', i === next); });
    shown = next;
    if (says) says.textContent = view.dataset.view ?? '';
  };

  const write = () => {
    const now = answers();
    const paint = root.querySelector<HTMLInputElement>('input[data-paint]:checked')?.dataset.paint;
    stage?.style.setProperty('--paint', paint ? `url("#${paint}")` : 'none');
    const span = spanOf(questions, now, prices);
    const text = span ? words.range.replace('{low}', francs(span.low)).replace('{high}', francs(span.high)) : words.noRange;
    if (amount && amount.textContent !== text) amount.textContent = text;
    if (note) note.textContent = span ? words.price : isCustom(questions, now) ? words.custom : words.noRangeText;
  };

  root.addEventListener('change', (e) => {
    const el = e.target as HTMLInputElement;
    if (!el.name?.startsWith('choice_')) return;
    active = el.name.replace('choice_', '');
    fetchFor(active);
    void paint();
    write();
    form?.dispatchEvent(new CustomEvent('inquiry:choice'));
  });
  form?.addEventListener('reset', () => window.setTimeout(() => { active = order[0]; void paint(); write(); }));

  // Welche Frage gerade gilt: die letzte, deren Anfang über der Leselinie steht.
  let line = '';
  let waiting = 0;
  const read = () => {
    waiting = 0;
    const narrow = stage && stage.getBoundingClientRect().width > root.clientWidth * 0.9;
    const at = narrow ? stage.getBoundingClientRect().bottom + 160 : window.innerHeight * 0.45;
    const now = asks.filter((el) => el.getBoundingClientRect().top < at).pop()?.dataset.ask ?? order[0];
    if (now === line) return;
    line = now;
    active = now;
    fetchFor(now);
    void paint();
  };
  addEventListener('scroll', () => { waiting ||= window.setTimeout(read, 120); }, { passive: true });
  read();

  // Solange er im Bild ist, ist sein Knopf der eine rote: «Anfrage stellen» im Kopf ist dann weiss (global.css).
  new IntersectionObserver(([e]) => document.documentElement.classList.toggle('kf-out', !e.isIntersecting)).observe(root);

  // Der Browser stellt nach «Zurück» die Wahl wieder her – Bild und Preis ziehen nach.
  addEventListener('pageshow', () => { void paint(); write(); form?.dispatchEvent(new CustomEvent('inquiry:choice')); });
  void loadPrices().then((p) => { prices = p; write(); });
}
