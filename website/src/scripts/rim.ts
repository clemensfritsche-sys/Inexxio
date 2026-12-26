/**
 * ►►► Der Körper am rechten Rand – nur auf der Website (U60, U61). ◄◄◄
 *
 * Mail, Menü und Anrufen in einer Wölbung. **Auf Unterseiten steht er immer da**, von Anfang an und
 * ohne Bewegung (U67); der Seitenkopf lässt ihm rechts Platz (global.css). **Auf der Startseite**
 * (`data-hero="stage"`, die Bühne) und bei einem Konfigurator fliesst er erst herein, wenn sie aus dem Bild ist, stupst beim ersten
 * Mal je Sitzung nach innen und weicht über der Anfrage und dem Fuss. Neben Beträgen (`data-rim-away`) weicht er überall. Solange jemand etwas eintippt,
 * macht er überall Platz.
 */
import type { Wave } from '../../../frontend/src/lib/wave';

/** So weit ragt er herein – Platz für ein Zeichen von 20 px. */
const REST = 40;
const NUDGE = 14;
const SEEN = 'inexxio_rim';
const FIELD = 'input, textarea, select';

/** Nur einmal je Sitzung; ohne Speicher lieber gar nicht als auf jeder Seite. */
function firstTime(): boolean {
  try {
    if (sessionStorage.getItem(SEEN)) return false;
    sessionStorage.setItem(SEEN, '1');
    return true;
  } catch {
    return false;
  }
}

export function initRim(root: HTMLElement, wave: Wave): void {
  /** Was ihn gerade fernhält – leer heisst: er ist da. */
  const away = new Set<unknown>();
  let shown = false;
  const stage = document.querySelector('[data-hero="stage"], [data-konfig]');
  const update = () => {
    if (shown === !away.size) return;
    shown = !away.size;
    root.classList.toggle('is-in', shown);
    if (!shown) { wave.rest(0); return; }
    if (!stage || window.matchMedia('(prefers-reduced-motion: reduce)').matches || !firstTime()) { wave.rest(REST); return; }
    wave.rest(REST + NUDGE);
    window.setTimeout(() => { if (shown) wave.rest(REST); }, 480);
  };
  const keep = (why: unknown, on: boolean) => {
    if (on) away.add(why); else away.delete(why);
    update();
  };
  const watch = (els: Iterable<Element>, rootMargin: string) => {
    const seen = new IntersectionObserver((entries) => entries.forEach((e) => keep(e.target, e.isIntersecting)), { rootMargin });
    for (const el of els) seen.observe(el);
  };
  // Wo am rechten Rand Beträge stehen (Bestellen, Ihre Bestellung), macht er Platz, solange sie in seinem Band sind.
  if ('IntersectionObserver' in window) watch(document.querySelectorAll('[data-rim-away]'), '-32% 0px -28% 0px');
  if (stage && 'IntersectionObserver' in window) {
    away.add(stage);
    watch([stage], '0px');
    // Nur das Band, in dem er steht (52 % der Höhe, rund 140 px nach oben und unten).
    const ends = Array.from(document.querySelectorAll('#anfrage:not([data-hero]), .site-footer'));
    watch(ends, '-32% 0px -28% 0px');
  }
  const typing = (t: EventTarget | null) => t instanceof Element && t.matches(FIELD);
  document.addEventListener('focusin', (e) => keep(FIELD, typing(e.target)));
  document.addEventListener('focusout', (e) => { if (!typing(e.relatedTarget)) keep(FIELD, false); });
  update();
  if (!stage) wave.rest(REST, true);
}
