'use client';

import { useEffect, useRef, type ReactNode, type RefObject } from 'react';
import { Mail, Phone, RefreshCw } from 'lucide-react';
import { useOutside } from '@/lib/use-outside';
import type { Row } from '@/lib/use-feed-lists';
import { onPull } from '@/lib/wave';
import { telHref } from '@/lib/web-link';

// ►►► **Die Gesten der Liste** (U57) – Zeile zur Seite zeigt ihre Knöpfe, ganz oben nach unten ziehen lädt neu (auch am Datensatz). ◄◄◄
// Beide sind Zugabe: dieselben Handlungen stehen am Datensatz, und nachgeladen wird ohnehin von selbst.

export interface RowAct { key: 'call' | 'write'; label: string; href?: string; onClick?: () => void }

/** **Was eine Zeile wirklich anbieten kann** – aus dem, was die Liste schon weiss; ohne eine Handlung wischt sie nicht.
 *  Nie an mir selbst und nie an der eigenen Gesellschaft: dort gibt es niemanden anzurufen. */
export function rowActs(row: Row, me: number | null, onWrite: (row: Row) => void): RowAct[] {
  if (row.objectId == null || row.objectId === me) return [];
  if (row.type !== 'user' && (row.type !== 'organization' || row.data.is_own)) return [];
  const { phone } = row.data;
  return [
    ...(phone?.trim() ? [{ key: 'call' as const, label: 'Anrufen', href: telHref(phone) }] : []),
    // Geschrieben wird immer einer Person (`communication/composer`) – eine Firma hat keine Eingabe.
    ...(row.type === 'user' ? [{ key: 'write' as const, label: 'Schreiben', onClick: () => onWrite(row) }] : []),
  ];
}

const ACT_W = 76;
const ICONS = { call: Phone, write: Mail };

/**
 * **Eine Zeile, die sich zur Seite schieben lässt** – nach rechts, dahinter liegen ihre Knöpfe. Die Liste selbst schiebt
 * man nach links zurück (`lib/wave`), die Seite scrollt senkrecht: drei Richtungen, kein Streit. Nur am Finger.
 */
export function SwipeRow({ acts, open, onOpen, children }: {
  acts: RowAct[]; open: boolean; onOpen: (open: boolean) => void; children: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  const face = useRef<HTMLDivElement>(null);
  const width = acts.length * ACT_W;
  const now = useRef({ open, onOpen });
  now.current = { open, onOpen };
  useOutside(open, () => onOpen(false), [box]);
  const put = (x: number, glide: boolean) => {
    if (!face.current) return;
    face.current.style.transition = glide ? 'transform var(--dur-base) var(--ease-out)' : 'none';
    face.current.style.transform = x ? `translateX(${x}px)` : '';
    box.current?.toggleAttribute('data-out', x > 0);
  };
  useEffect(() => { put(open ? width : 0, true); }, [open, width]);
  useEffect(() => {
    const el = face.current;
    if (!el || !width || !window.matchMedia('(hover: none)').matches) return undefined;
    // Steht sie offen, gehört die Bewegung zurück ihr allein – sonst ginge die Liste mit zu.
    const mine = (e: PointerEvent) => { if (now.current.open) e.stopPropagation(); };
    el.addEventListener('pointerdown', mine);
    let start = 0;
    const at = (dx: number) => Math.max(0, Math.min(width + 24, start + dx));
    const stop = onPull(el, 'x', {
      begin: (dx) => { start = now.current.open ? width : 0; return now.current.open || dx > 0; },
      move: (dx) => put(at(dx), false),
      end: (dx, _dy, cancelled) => {
        const next = cancelled ? now.current.open : at(dx) > width / 2;
        put(next ? width : 0, true);
        now.current.onOpen(next);
      },
    });
    return () => { stop(); el.removeEventListener('pointerdown', mine); };
  }, [width]);
  if (!width) return <div className="erp-row">{children}</div>;
  return (
    <div ref={box} className="erp-row">
      <div className="erp-row-acts" inert={!open} style={{ width }}>
        {acts.map((a) => {
          const Icon = ICONS[a.key];
          const body = <><Icon size={18} aria-hidden />{a.label}</>;
          return a.href
            ? <a key={a.key} href={a.href} onClick={() => onOpen(false)}>{body}</a>
            : <button key={a.key} type="button" onClick={() => { onOpen(false); a.onClick?.(); }}>{body}</button>;
        })}
      </div>
      <div ref={face} className="erp-row-face"
        // Ein Tipp auf die offene Zeile schliesst sie – er öffnet nicht den Datensatz.
        onClickCapture={(e) => { if (open) { e.preventDefault(); e.stopPropagation(); onOpen(false); } }}>{children}</div>
    </div>
  );
}

/** Darf dieser Finger neu laden? Nicht, wo er etwas anderes tut: eine eigene Fläche (Karte, Modell, Griff) oder eine
 *  Liste darin, die noch nicht oben steht. */
function mayPull(target: EventTarget | null, top: HTMLElement): boolean {
  for (let el = target instanceof Element ? target : null; el; el = el.parentElement) {
    if (el.scrollTop > 0) return false;
    if (el === top) return true;
    if (getComputedStyle(el).touchAction === 'none') return false;
  }
  return false;
}

/** So weit gezogen, dass Loslassen neu lädt; weiter als das Doppelte geht die Liste nicht mit. */
const LOAD_AT = 64;
const RESIST = 0.5;

/**
 * **Ganz oben nach unten ziehen lädt neu** – die Liste und der offene Datensatz (`RecordPane`). Der Finger zieht die Liste nur, wenn sie wirklich oben steht; sonst scrollt
 * er wie immer. Berührungen statt Zeiger: nur `touchmove` lässt sich dem Scrollen des Browsers wegnehmen.
 * Der Streifen sagt in Worten, was gerade gilt; für den Screenreader meldet er «Wird neu geladen».
 */
export function PullRefresh({ scroller, onRefresh }: { scroller: RefObject<HTMLElement | null>; onRefresh: () => Promise<unknown> }) {
  const strip = useRef<HTMLDivElement>(null);
  const load = useRef(onRefresh);
  load.current = onRefresh;
  useEffect(() => {
    const el = scroller.current;
    const bar = strip.current;
    if (!el || !bar) return undefined;
    let from: { x: number; y: number } | null = null;
    let pulled = 0;
    let busy = false;
    let gone = false;
    const show = (h: number, state: 'pull' | 'ready' | 'busy' | '') => {
      bar.style.transition = state === 'pull' || state === 'ready' ? 'none' : '';
      bar.style.height = `${h}px`;
      bar.dataset.state = state;
      const word = { pull: 'Ziehen lädt neu', ready: 'Loslassen lädt neu', busy: 'Wird neu geladen', '': '' }[state];
      bar.querySelector('span')!.textContent = word;
    };
    const down = (e: TouchEvent) => {
      if (pulled) show(0, '');          // ein zweiter Finger bricht den Zug ab
      from = !busy && e.touches.length === 1 && mayPull(e.target, el) ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : null;
      pulled = 0;
    };
    const move = (e: TouchEvent) => {
      if (!from) return;
      const dy = e.touches[0].clientY - from.y;
      const dx = Math.abs(e.touches[0].clientX - from.x);
      if (!pulled && (dy <= 0 || dx > dy || el.scrollTop > 0)) { if (Math.abs(dy) > 4 || dx > 4) from = null; return; }
      if (e.cancelable) e.preventDefault();
      pulled = Math.max(1, Math.min(LOAD_AT * 2, dy * RESIST));
      show(pulled, pulled >= LOAD_AT ? 'ready' : 'pull');
    };
    const up = (e: TouchEvent) => {
      const go = e.type === 'touchend' && pulled >= LOAD_AT;
      const moved = pulled > 0;
      from = null;
      pulled = 0;
      if (!moved) return;
      if (!go) { show(0, ''); return; }
      busy = true;
      show(44, 'busy');
      // Mindestens einen Augenblick sichtbar – sonst sähe man nicht, dass es geschah.
      void Promise.all([load.current(), new Promise((r) => { setTimeout(r, 500); })]).finally(() => {
        busy = false;
        if (!gone) show(0, '');
      });
    };
    el.addEventListener('touchstart', down, { passive: true });
    el.addEventListener('touchmove', move, { passive: false });
    el.addEventListener('touchend', up);
    el.addEventListener('touchcancel', up);
    return () => {
      gone = true;
      el.removeEventListener('touchstart', down);
      el.removeEventListener('touchmove', move);
      el.removeEventListener('touchend', up);
      el.removeEventListener('touchcancel', up);
    };
  }, [scroller]);
  return <div ref={strip} className="erp-refresh" role="status"><RefreshCw size={16} aria-hidden /><span /></div>;
}
