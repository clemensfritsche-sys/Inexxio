/**
 * Kopfzeile – Komfort auf einer ohne JS voll funktionsfähigen Navigation:
 *  - ab 8 px Scroll `is-scrolled` (über der Bühne wird der Kopf dann zu Glas)
 *  - Kachelreihen (Hauptpunkte, Sprache, Konto): öffnen beim Zeigen und per Klick auf den
 *    Pfeil, schliessen erst beim Verlassen der Karte; Esc schliesst und gibt den Fokus zurück
 *  - das Menü unter 1200 px: menu.ts
 */
import { initMenu } from './menu';

type Disclosure = { root: HTMLElement; toggle: HTMLButtonElement | null };

function initDisclosures(header: HTMLElement): void {
  const card = header.querySelector<HTMLElement>('[data-hd]') ?? header;
  const items: Disclosure[] = Array.from(header.querySelectorAll<HTMLElement>('[data-dd]')).map((root) => ({
    root, toggle: root.querySelector<HTMLButtonElement>('[data-dd-toggle]'),
  }));
  // EIN Zustand (.is-open). Geöffnet wird beim Zeigen auf einen Punkt, geschlossen erst, wenn
  // der Zeiger die ganze Karte verlässt (kurz verzögert) – nicht schon im Spalt zwischen dem
  // Punkt und seinem Panel. Darum geht unterwegs nichts verloren.
  const setOpen = (d: Disclosure, open: boolean) => {
    d.root.classList.toggle('is-open', open);
    d.toggle?.setAttribute('aria-expanded', String(open));
  };
  const closeAll = (except?: Disclosure) => items.filter((d) => d !== except).forEach((d) => setOpen(d, false));
  const fine = window.matchMedia('(hover: hover) and (pointer: fine)');
  let timer = 0;
  const cancel = () => window.clearTimeout(timer);

  for (const d of items) {
    d.toggle?.addEventListener('click', () => {
      const open = !d.root.classList.contains('is-open');
      closeAll(d);
      setOpen(d, open);
    });
    d.root.addEventListener('mouseenter', () => {
      if (!fine.matches) return;
      cancel();
      closeAll(d);
      setOpen(d, true);
    });
    d.root.addEventListener('focusout', (e) => {
      if (!d.root.contains(e.relatedTarget as Node | null)) setOpen(d, false);
    });
    d.root.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && d.root.classList.contains('is-open')) {
        setOpen(d, false);
        d.toggle?.focus();
      }
    });
  }
  // Zeigt man auf einen Punkt ohne Panel (ERP), schliesst das offene.
  header.querySelectorAll<HTMLElement>('.nav__item:not([data-dd])').forEach((el) => el.addEventListener('mouseenter', () => closeAll()));
  card.addEventListener('mouseenter', cancel);
  card.addEventListener('mouseleave', () => {
    cancel();
    timer = window.setTimeout(() => closeAll(), 150);
  });
  document.addEventListener('click', (e) => {
    for (const d of items) if (!d.root.contains(e.target as Node)) setOpen(d, false);
  });
}

export function initHeader(): void {
  const header = document.querySelector<HTMLElement>('[data-header]');
  // Einmal je Kopf: im Konto/ERP kann ihn React nach einem Seitenwechsel neu einsetzen –
  // dann ist es ein neues Element ohne `data-ready`, und es wird erneut verdrahtet.
  if (!header || header.dataset.ready) return;
  header.dataset.ready = '1';

  initDisclosures(header);

  let ticking = false;
  const onScroll = () => {
    header.classList.toggle('is-scrolled', window.scrollY > 8);
    ticking = false;
  };
  window.addEventListener('scroll', () => {
    if (!ticking) {
      ticking = true;
      requestAnimationFrame(onScroll);
    }
  }, { passive: true });
  onScroll();

  initMenu(header);
}
