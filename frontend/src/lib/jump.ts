/**
 * ►►► **Ein Sprung – EIN Weg für alle** (Sprungleiste, rotes Zeichen, Hauptknopf, «Jetzt», ein Vorschlag, das Feld
 * einer Abweisung). ◄◄◄
 *
 * Er bewegt nur Flächen, die wirklich scrollen, nie das Fenster (`scrollIntoView` schöbe auch, was nur abschneidet, beim
 * letzten Abschnitt das ganze ERP unter den Kopf der Website). **Nie ins Leere**: was um das Ziel
 * herum zugeklappt ist (`data-fold`: ein Abschnitt am Handy, eine Schrittzeile, «Mehr»), öffnet zuerst. Wächter
 * `scripts/jump.test.mjs`.
 */

/** Der Abstand über einer Überschrift – so weit steht die erste unter dem Kopf (`DETAIL_PANE`), dorthin bringt ein Sprung. */
export const PAGE_TOP = 56;

/** Das Zeichen an ein zugeklapptes Teil, sich zu öffnen (`detail-frame.useFold`). */
export const UNFOLD = 'erp:unfold';

/** Alles Zugeklappte um das Ziel herum und die Klappe, die das Ziel selbst ist oder umschliesst, von aussen nach innen. */
export function foldsAround(el: Element): Element[] {
  const out: Element[] = [];
  for (let p: Element | null = el; p; p = p.parentElement) if (p.hasAttribute('data-fold')) out.unshift(p);
  const own = el.querySelector(':scope > [data-fold]');
  if (own) out.push(own);
  return out;
}

export function reveal(el: Element): void {
  for (const f of foldsAround(el)) f.dispatchEvent(new CustomEvent(UNFOLD));
}

/** Jede scrollende Fläche um das Ziel, von innen nach aussen – der Verlauf scrollt in der Seite, die Seite im ERP. */
function scrollers(el: Element): HTMLElement[] {
  const out: HTMLElement[] = [];
  for (let p = el.parentElement; p; p = p.parentElement) {
    if (/(auto|scroll)/.test(getComputedStyle(p).overflowY)) out.push(p);
  }
  return out;
}

type Block = 'start' | 'center' | 'nearest';

/** Bringt das Ziel ins Bild, in jeder Fläche darum. Gemessen wird, bevor etwas gleitet: was eine innere Fläche es verschiebt
 *  (höchstens bis an ihr Ende), rechnet die nächste mit. */
function move(el: Element, block: Block): void {
  const r = el.getBoundingClientRect();
  const own = parseFloat(getComputedStyle(el).paddingTop) || 0;
  const margin = parseFloat(getComputedStyle(el).scrollMarginTop) || 0;
  let shift = 0;
  const steps = scrollers(el).map((root) => {
    const view = root.getBoundingClientRect();
    const top = r.top - shift - view.top;
    // Die Kachelseite: die Leiste liegt als Glas über dem Anfang der Fläche – das Ziel steht darunter.
    const glass = root.querySelector(':scope > .erp-glassnav')?.getBoundingClientRect().height ?? 0;
    if (block === 'nearest' && top >= glass && top + r.height <= view.height) return null;
    // Was höher ist als die Fläche, beginnt oben – mittig stünde sein Anfang nicht im Bild.
    const above = block === 'center' && r.height < view.height ? (view.height - r.height) / 2
      : block === 'nearest' && top > 0 ? Math.max(0, view.height - r.height - 16)
        : glass ? glass + margin : Math.max(0, PAGE_TOP - own);
    const to = Math.min(Math.max(0, root.scrollTop + top - above), Math.max(0, root.scrollHeight - root.clientHeight));
    shift += to - root.scrollTop;
    return { root, to };
  });
  for (const s of steps) s?.root.scrollTo({ top: s.to, behavior: 'smooth' });
}

/** Zum Element – zuerst öffnen, dann (wenn es steht) nur die Fläche bewegen. */
export function jumpTo(el: Element | null | undefined, block: Block = 'start'): void {
  if (!el) return;
  reveal(el);
  requestAnimationFrame(() => requestAnimationFrame(() => move(el, block)));
}

const at = (part: string) => document.querySelector(`[data-record-pane] [data-todo="${CSS.escape(part)}"]`);

/** Zur ersten dieser Stellen (`data-todo`), die auf der Seite steht. */
export function jumpToPart(...parts: string[]): boolean {
  const el = parts.map(at).find(Boolean);
  jumpTo(el);
  return !!el;
}

let waiting = 0;

/** Die Stelle, die gerade gesucht wird – wer seitenweise lädt (der Verlauf), holt sie herbei. */
let wanted: string | null = null;
const seekers = new Set<() => void>();
export const sought = (): string | null => wanted;
export function onSought(tell: () => void): () => void {
  seekers.add(tell);
  return () => { seekers.delete(tell); };
}
function seek(part: string | null): void {
  wanted = part;
  seekers.forEach((tell) => tell());
}

/**
 * ►► **Zur Stelle, sobald sie da ist** – der Datensatz wird eben erst geöffnet («Jetzt», die Woche). Was darüber noch
 * lädt, verschiebt das Ziel: einmal wird nachgerückt, ausser der Mensch scrollt oder tippt schon selbst. ◄◄
 */
export function jumpWhenThere(part: string): void {
  const run = ++waiting;
  const until = Date.now() + 10_000;
  let touched = false;
  const touch = () => { touched = true; };
  const kinds = ['wheel', 'touchstart', 'keydown', 'pointerdown'];
  const stop = () => {
    kinds.forEach((k) => window.removeEventListener(k, touch));
    if (run === waiting) seek(null);
  };
  seek(part);
  const look = () => {
    if (run !== waiting || touched) return stop();
    if (!jumpToPart(part)) {
      if (Date.now() < until) window.setTimeout(look, 100); else stop();
      return undefined;
    }
    window.setTimeout(() => { if (run === waiting && !touched) jumpToPart(part); stop(); }, 1200);
    return undefined;
  };
  kinds.forEach((k) => window.addEventListener(k, touch, { passive: true }));
  window.setTimeout(look, 60);   // der bisherige Datensatz ist dann weg
}
