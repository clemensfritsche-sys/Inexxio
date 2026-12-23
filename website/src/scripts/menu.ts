/**
 * Das Menü unter 1200 px (components/MobileMenu.astro): eine Fläche, die aus dem rechten Rand
 * fliesst – geöffnet vom Symbol im Kopf oder vom Körper am Rand (nur Website, rim.ts).
 *  - Form, Ziehen, Schleier, Esc und Fokus zurück: `lib/wave` (derselbe Kern wie im ERP)
 *  - hier: die Ebenen (hinein, zurück, Wischen nach rechts), Fokus hinein, Scroll-Sperre
 *  - die Zurück-Taste des Handys schliesst zuerst die Ebene, dann das Menü – über `CloseWatcher`,
 *    ohne den Verlauf des Browsers anzufassen; wo es ihn nicht gibt, bleibt sie, was sie ist
 */
import { createWave, onPull } from '../../../frontend/src/lib/wave';
import { initRim } from './rim';

interface Watcher { onclose: (() => void) | null; destroy: () => void }
type Watching = typeof window & { CloseWatcher?: new () => Watcher };

/** Ruft `shut`, wenn das Gerät «zurück» sagt; die Antwort hört wieder auf zu warten. */
function onBack(shut: () => void): () => void {
  const Ctor = (window as Watching).CloseWatcher;
  if (!Ctor) return () => {};
  const w = new Ctor();
  w.onclose = shut;
  return () => { w.onclose = null; w.destroy(); };
}

/** Ein Link, der mit Skript ein Knopf ist (ohne Skript führt er zum Anker bzw. auf die Seite). */
function asButton(el: HTMLElement, run: () => void): void {
  el.setAttribute('role', 'button');
  el.addEventListener('click', (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    run();
  });
  el.addEventListener('keydown', (e) => {
    if (e.key === ' ') { e.preventDefault(); run(); }
  });
}

/** Die Ebenen im Menü: höchstens eine liegt über der ersten; verdeckt ist sie `inert`. */
function initLevels(root: HTMLElement): { show: (id: string, focus?: boolean) => void; focus: () => void } {
  const main = root.querySelector<HTMLElement>('[data-mnav-main]')!;
  const stack = main.parentElement!;
  const subs = Array.from(root.querySelectorAll<HTMLElement>('[data-mnav-sub]'));
  const into = Array.from(root.querySelectorAll<HTMLElement>('[data-mnav-in]'));
  let now = '';
  let unwatch = () => {};
  const show = (id: string, focus = true) => {
    const from = now;
    now = id;
    unwatch();
    unwatch = id ? onBack(() => show('')) : () => {};
    main.classList.toggle('is-away', Boolean(id));
    main.inert = Boolean(id);
    for (const s of subs) {
      s.classList.toggle('is-on', s.id === id);
      s.inert = s.id !== id;
    }
    for (const b of into) b.setAttribute('aria-expanded', String(b.dataset.mnavIn === id));
    if (!focus) return;
    const to = id ? subs.find((s) => s.id === id)?.querySelector<HTMLElement>('[data-mnav-back]')
      : into.find((b) => b.dataset.mnavIn === from);
    to?.focus({ preventScroll: true });
  };
  for (const b of into) {
    b.setAttribute('aria-controls', b.dataset.mnavIn ?? '');
    // Die Sprache steht über den Ebenen: ein zweiter Tipp geht zurück.
    asButton(b, () => show(now === b.dataset.mnavIn ? '' : b.dataset.mnavIn ?? ''));
  }
  // Die erste Ebene schaut links hervor – sie ist `inert`, der Tipp landet auf der Fläche darunter.
  stack.addEventListener('click', (e) => { if (now && e.target === stack) show(''); });
  for (const s of subs) {
    asButton(s.querySelector<HTMLElement>('[data-mnav-back]')!, () => show(''));
    // Wischen nach rechts geht zurück – der Zug gehört der Ebene, nicht der Fläche darunter.
    s.addEventListener('pointerdown', (e) => e.stopPropagation());
    onPull(s, 'x', {
      begin: (dx) => { if (dx < 0) return false; s.style.transition = 'none'; },
      move: (dx) => { s.style.transform = `translateX(${Math.max(0, dx)}px)`; },
      end: (dx, _dy, cancelled) => {
        s.style.transition = '';
        s.style.transform = '';
        if (!cancelled && dx > 50) show('');
      },
    });
    s.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { e.preventDefault(); show(''); }
    });
  }
  return { show, focus: () => main.focus({ preventScroll: true }) };
}

export function initMenu(header: HTMLElement): void {
  const root = header.querySelector<HTMLElement>('[data-mnav]');
  const toggle = header.querySelector<HTMLElement>('[data-mnav-toggle]');
  if (!root || !toggle) return;
  const html = document.documentElement;
  html.classList.remove('menu-open');
  const site = html.hasAttribute('data-site');
  const grip = root.querySelector<HTMLElement>('[data-wave-grip]')!;
  const rim = root.querySelector<HTMLElement>('.mnav__rim')!;
  const levels = initLevels(root);
  const label = (open: boolean) => {
    for (const b of [toggle, grip]) b.setAttribute('aria-label', (open ? toggle.dataset.close : root.dataset.label) ?? '');
    toggle.setAttribute('aria-expanded', String(open));
  };
  // Die Fläche ist erst sichtbar, wenn sie sich vom Rand löst – vorher nimmt sie keinen Fokus an.
  const focusIn = () => {
    if (!wave.open || root.querySelector('.mnav__sheet')?.contains(document.activeElement)) return;
    levels.focus();
    requestAnimationFrame(focusIn);
  };
  let unwatch = () => {};
  const wave = createWave(root, {
    side: 'right', rest: 0, half: 142, plateau: true, foot: 27,
    // Ein fester Abstand vom oberen Rand (das Stylesheet): die Adresszeile verschiebt nichts.
    at: () => rim.offsetTop,
    size: (w) => Math.min(360, w * 0.88),
    onBegin: () => { root.classList.add('is-used'); levels.show('', false); },
    onChange: (open) => {
      html.classList.toggle('menu-open', open);
      label(open);
      unwatch();
      unwatch = open ? onBack(() => wave.set(false)) : () => {};
      if (open) {
        root.setAttribute('role', 'dialog');
        root.setAttribute('aria-modal', 'true');
        root.setAttribute('aria-label', root.dataset.label ?? '');
        focusIn();
      } else {
        for (const a of ['role', 'aria-modal', 'aria-label']) root.removeAttribute(a);
        levels.show('', false);
      }
    },
  });
  label(false);
  toggle.setAttribute('aria-controls', root.id);
  asButton(toggle, () => wave.set(!wave.open, toggle));
  // Das Symbol liegt ausserhalb der Fläche – Esc schliesst auch von dort.
  toggle.addEventListener('keydown', (e) => { if (e.key === 'Escape' && wave.open) wave.set(false, toggle); });
  // Offen bleibt der Fokus im Menü und beim Symbol im Kopf – die Seite dahinter ist verdeckt. Der
  // Griff ist das letzte Element, das Symbol das erste: dort geht die Tabulatortaste im Kreis.
  const round = (el: HTMLElement, back: boolean, to: HTMLElement) => el.addEventListener('keydown', (e) => {
    if (e.key === 'Tab' && e.shiftKey === back && wave.open) { e.preventDefault(); to.focus({ preventScroll: true }); }
  });
  round(grip, false, toggle);
  round(toggle, true, grip);
  // Ein Link führt weg (oder an eine Stelle dieser Seite): das Menü macht Platz.
  root.addEventListener('click', (e) => {
    if (!e.defaultPrevented && (e.target as Element).closest('a')) wave.set(false);
  });
  // «Anfrage» springt zur Anfrage dieser Seite, wenn es eine gibt (ContactSection) – sonst /kontakt.
  if (document.getElementById('anfrage')) root.querySelectorAll('[data-ask]').forEach((a) => a.setAttribute('href', '#anfrage'));
  const wide = window.matchMedia('(min-width: 1200px)');
  wide.addEventListener('change', () => { if (wide.matches && wave.open) wave.set(false); });
  if (site) initRim(root, wave);
}
