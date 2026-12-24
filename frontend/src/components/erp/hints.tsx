'use client';

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { ReactNode } from 'react';
import { AlertCircle, Info } from 'lucide-react';
import { onTap } from '@/lib/use-outside';
import { IdentText } from '@/components/erp/ident-text';

// ►►► **Was erklärt oder meldet** – Hover-Blase (`data-tip`), ⓘ (`InfoHint`),
// Fehlerzeile (`ErrorText`), leiser Satz (`Quiet`). Erklärungen gehören in den Hover, nicht in die Fläche. ◄◄◄

/**
 * ►►► **EINE Hover-Blase für die ganze App** – wer etwas erklärt, setzt `data-tip="…"` an das
 * Element (oder nimmt `InfoHint`); gezeigt wird sie von `TipHost`, der einmal im
 * Wurzel-Layout hängt. ◄◄◄
 *
 * - **Am `body`, nicht im Element** (Portal, `position: fixed` aus dem Rechteck des Auslösers):
 *   kein `overflow: hidden` eines Vorfahren schneidet sie ab, und sie erbt nichts von ihm – keine
 *   Grossschreibung einer Überschrift, keine gesperrte Schrift. Der Text steht, wie er
 *   geschrieben ist (Satzschreibung).
 * - **Sie kippt am Rand**: oben ist die Vorgabe; reicht der Platz nicht, unten (bzw. links ↔
 *   rechts), und waagrecht bleibt sie im Fenster.
 * - **Die innere gewinnt**: gezeigt wird das nächste `[data-tip]` vom Zeiger aus.
 * - **Ohne Zeigegerät ist der Fokus der Hover**; mit Maus nur der Fokus der Tastatur
 *   (`:focus-visible`) – ein Klick lässt keine Blase stehen.
 * - **Am Handy ist das Tippen der Hover** (`useTouchTip`): ein Tipp auf ein `[data-tip]` öffnet
 *   die Blase, ein zweiter Tipp – auf es oder irgendwo sonst – und Scrollen schliessen sie. **Was
 *   eine Handlung ist** (Knopf, Link, Feld), handelt beim Tippen und zeigt keine Blase.
 * - `data-tip-pos="bottom|left|right"` ändert die Vorgabe, `data-tip-list` setzt Zeilen
 *   (`\n`) untereinander, `data-tip-hidden` schweigt.
 */
export function TipHost() {
  const [at, setAt] = useState<Element | null>(null);
  const touched = useTouchTip(setAt);
  useEffect(() => {
    const over = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return;
      setAt(tipOf(e.target));
    };
    const out = (e: PointerEvent) => {
      // Ein Finger «verlässt» das Element nach jedem Tipp – das schliesst nichts (`useTouchTip`).
      if (e.pointerType !== 'touch' && !tipOf(e.relatedTarget)) setAt(null);
    };
    const focus = (e: FocusEvent) => {
      const el = tipOf(e.target);
      // Der Fokus nach einem Tipp gehört dem Tippen – sonst stünde an jedem Knopf eine Blase.
      if (!el || touched()) return;
      const touch = window.matchMedia('(hover: none)').matches;
      if (touch || (e.target as Element).matches(':focus-visible')) setAt(el);
    };
    const blur = () => { if (!touched()) setAt(null); };
    const away = () => setAt(null);
    document.addEventListener('pointerover', over);
    document.addEventListener('pointerout', out);
    document.addEventListener('focusin', focus);
    document.addEventListener('focusout', blur);
    window.addEventListener('scroll', away, true);
    document.addEventListener('keydown', away);
    return () => {
      document.removeEventListener('pointerover', over);
      document.removeEventListener('pointerout', out);
      document.removeEventListener('focusin', focus);
      document.removeEventListener('focusout', blur);
      window.removeEventListener('scroll', away, true);
      document.removeEventListener('keydown', away);
    };
  }, [touched]);
  const gone = useCallback(() => setAt(null), []);
  return at ? <Bubble at={at} onGone={gone} /> : null;
}

const tipOf = (t: EventTarget | null) => (t instanceof Element ? t.closest('[data-tip]') : null);

/** Was beim Tippen **handelt** – dort bleibt es bei der Handlung, ohne Blase. */
const ACTS = 'a[href], button, input, select, textarea, summary, [role="button"], [role="link"], [contenteditable="true"]';
/** So lange (ms) nach einem Tipp gehört ein Fokuswechsel noch dem Tippen. */
const TAP_FOCUS_MS = 800;

/**
 * **Das Tippen als Hover** – ein Tipp (`lib/use-outside.onTap`, nicht Scrollen) auf ein
 * `[data-tip]`, das keine Handlung ist, öffnet seine Blase; derselbe Tipp noch einmal oder ein
 * Tipp daneben schliesst sie. Gibt zurück, ob eben getippt wurde (für den Fokus, der dem Tipp folgt).
 */
function useTouchTip(setAt: (u: (cur: Element | null) => Element | null) => void): () => boolean {
  const last = useRef(0);
  useEffect(() => onTap((e) => {
    last.current = Date.now();
    const t = e.target instanceof Element ? e.target : null;
    const el = tipOf(t);
    const show = el && !t?.closest(ACTS) ? el : null;
    setAt((cur) => (show && cur !== show ? show : null));
  }), [setAt]);
  return useCallback(() => Date.now() - last.current < TAP_FOCUS_MS, []);
}

type Side = 'top' | 'bottom' | 'left' | 'right';
const GAP = 8;
const EDGE = 8;

/** Die Blase an einem Element – folgt ihm (Text, Lage), bis es weg ist. */
function Bubble({ at, onGone }: { at: Element; onGone: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [text, setText] = useState(() => at.getAttribute('data-tip') ?? '');
  useLayoutEffect(() => {
    let frame = 0;
    const place = () => {
      const el = box.current;
      if (!at.isConnected || at.hasAttribute('data-tip-hidden')) { onGone(); return; }
      const now = at.getAttribute('data-tip') ?? '';
      setText((t) => (t === now ? t : now));
      if (el) {
        const p = position(at.getBoundingClientRect(), el.getBoundingClientRect(),
          (at.getAttribute('data-tip-pos') as Side | null) ?? 'top');
        el.style.left = `${p.left}px`;
        el.style.top = `${p.top}px`;
        el.style.visibility = 'visible';
      }
      frame = requestAnimationFrame(place);
    };
    place();
    return () => cancelAnimationFrame(frame);
  }, [at, onGone]);
  if (!text.trim()) return null;
  const list = at.hasAttribute('data-tip-list');
  return createPortal(
    <div ref={box} role="tooltip" className="ix-tip" data-list={list || undefined}><IdentText text={text} /></div>,
    document.body,
  );
}

/** Wohin die Blase kommt: die Vorgabe, sonst die Gegenseite; immer ganz im Fenster. */
function position(r: DOMRect, b: DOMRect, want: Side): { left: number; top: number } {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const clamp = (v: number, max: number) => Math.max(EDGE, Math.min(v, max - EDGE));
  const fits: Record<Side, boolean> = {
    top: r.top - b.height - GAP >= EDGE,
    bottom: r.bottom + b.height + GAP <= vh - EDGE,
    left: r.left - b.width - GAP >= EDGE,
    right: r.right + b.width + GAP <= vw - EDGE,
  };
  const flip: Record<Side, Side> = { top: 'bottom', bottom: 'top', left: 'right', right: 'left' };
  const side = fits[want] || !fits[flip[want]] ? want : flip[want];
  if (side === 'top' || side === 'bottom') {
    return {
      left: clamp(r.left + r.width / 2 - b.width / 2, vw - b.width),
      top: side === 'top' ? r.top - b.height - GAP : r.bottom + GAP,
    };
  }
  return {
    left: side === 'left' ? r.left - b.width - GAP : r.right + GAP,
    top: clamp(r.top + r.height / 2 - b.height / 2, vh - b.height),
  };
}

/** Dezentes ⓘ-Symbol; die Erklärung erscheint im Hover. Ersetzt Infotext-Blöcke. */
export function InfoHint({ text }: { text: string }) {
  // Erreichbar mit der Tastatur (Fokus = Hover), vorgelesen als sein Text; am Handy öffnet ein Tipp.
  return (
    <span data-tip={text} tabIndex={0} role="img" aria-label={text}
      style={{ display: 'inline-flex', alignItems: 'center', cursor: 'help', flexShrink: 0 }}>
      <Info size={13} aria-hidden style={{ color: 'var(--fg-4)' }} />
    </span>
  );
}

/** **Ein leiser Satz, wo sonst nichts steht** («Keine Buchungen.», «Noch kein Vertrag …»). */
export function Quiet({ children }: { children: ReactNode }) {
  return <p style={{ fontSize: 13, color: 'var(--fg-3)', margin: 0 }}>{typeof children === 'string' ? <IdentText text={children} /> : children}</p>;
}

/** **Ein Fehler als Zeile** – rot mit Zeichen, der Satz des Servers. */
export function ErrorText({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginTop: 4, fontSize: 11, color: 'var(--danger)' }}>
      <AlertCircle size={11} style={{ flex: 'none' }} /> <IdentText text={msg} />
    </div>
  );
}
