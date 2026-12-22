/**
 * ►►► **Ein Sprung – EIN Weg für alle** (Sprungleiste, rotes Zeichen, Hauptknopf, «Jetzt», ein Vorschlag, das Feld
 * einer Abweisung). ◄◄◄
 *
 * Er bewegt nur die Fläche, in der das Ziel steht, nie das Fenster (`scrollIntoView` schöbe jeden scrollenden
 * Vorfahren mit, beim letzten Abschnitt das ganze ERP unter den Kopf der Website). **Nie ins Leere**: was um das Ziel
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

function scroller(el: Element): HTMLElement | null {
  for (let p = el.parentElement; p; p = p.parentElement) {
    if (/(auto|scroll)/.test(getComputedStyle(p).overflowY)) return p;
  }
  return null;
}

type Block = 'start' | 'center' | 'nearest';

function move(el: Element, block: Block): void {
  const root = scroller(el);
  if (!root) return;
  const r = el.getBoundingClientRect();
  const view = root.getBoundingClientRect();
  const top = r.top - view.top;
  if (block === 'nearest' && top >= 0 && r.bottom <= view.bottom) return;
  const own = parseFloat(getComputedStyle(el).paddingTop) || 0;
  // Was höher ist als die Fläche, beginnt oben – mittig stünde sein Anfang nicht im Bild.
  const above = block === 'center' && r.height < view.height ? (view.height - r.height) / 2
    : block === 'nearest' && top > 0 ? Math.max(0, view.height - r.height - 16)
      : Math.max(0, PAGE_TOP - own);
  root.scrollTo({ top: Math.max(0, root.scrollTop + top - above), behavior: 'smooth' });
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
  const stop = () => kinds.forEach((k) => window.removeEventListener(k, touch));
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
