'use client';

import { useEffect, useId, useRef, useState } from 'react';
import type { Ref } from 'react';
import { Check, ChevronsRight, LoaderCircle } from 'lucide-react';
import { useSlide } from '@/lib/use-slide';

/** So lange steht der Griff am Ziel, wenn etwas aufgeht (Scanner, Eingabe) – und wenn es erledigt ist. */
const OPENS_MS = 350;
const DONE_MS = 1200;

/**
 * ►►► **Die Bahn mit Ziel – einen Schritt erledigen** (U59) ◄◄◄: den Griff bis zum Haken schieben, oder den Haken
 * antippen (ein echter Knopf, auch für Tastatur und Screenreader).
 *
 * Fehlt etwas, ist sie gesperrt und sagt es in Worten (`lock`). Ausgelöst wird genau einmal: ab dem Auslösen, solange
 * `busy` läuft und bis der Griff zurück ist, tut sie nichts. Gelingt es, wird sie grün; weist der Server ab
 * (`failed`), gleitet der Griff zurück, und der Aufrufer zeigt den Satz darunter. Öffnet sie erst die nächste Eingabe
 * (Scanner, Antworten), wird sie nicht grün: erledigt ist dann noch nichts.
 */
export function SlideRail({ label, hint = 'Zum Haken schieben', lock, busy, failed, quiet, onDone }: {
  /** Was geschieht – der Name des Hakens («Montage erledigen»). */
  label: string;
  /** Der Satz auf der Bahn. */
  hint?: string;
  /** Was noch fehlt – dann ist sie gesperrt. */
  lock?: string | null;
  busy: boolean;
  failed: boolean;
  /** Nicht der Schritt, der dran ist: heller. */
  quiet?: boolean;
  onDone: () => void;
}) {
  const [sent, setSent] = useState(false);
  const ran = useRef(false);        // lief daraufhin etwas am Server?
  const going = useRef(false);      // sofort, nicht erst beim nächsten Zeichnen – zwei Tipps im selben Augenblick
  const text = useId();
  const fire = () => {
    if (going.current || busy || lock) return;
    going.current = true;
    setSent(true);
    slide.to(true);
    onDone();
  };
  const slide = useSlide({ off: sent || busy || !!lock, onEnd: fire });
  const { to } = slide;
  // Speichern beginnt auch ohne Zug (nach dem Scan) – dann steht der Griff ebenso am Ziel.
  useEffect(() => {
    if (busy) { ran.current = true; going.current = true; setSent(true); to(true); return; }
    if (!sent) return;
    const timer = setTimeout(() => {
      ran.current = false;
      going.current = false;
      setSent(false);
      to(false);
    }, ran.current ? (failed ? 0 : DONE_MS) : OPENS_MS);
    return () => clearTimeout(timer);
  }, [busy, sent, failed, to]);
  // Wer den Griff nur antippt, sieht, dass man ihn schiebt.
  const nudge = () => {
    if (going.current || lock) return;
    slide.nudge();
  };
  const good = busy || (sent && ran.current && !failed);
  return (
    <div ref={slide.rail} className="erp-rail" data-state={good ? 'good' : lock ? 'lock' : undefined} data-quiet={quiet || undefined}>
      <i className="erp-rail-fill" aria-hidden />
      <span id={text} className="erp-rail-text" role="status">
        {good ? (busy ? 'Wird gespeichert' : 'Erledigt') : lock ? <span className="erp-rail-lock">{lock}</span> : <span className="erp-rail-hint">{hint}</span>}
      </span>
      <button type="button" className="erp-rail-goal" aria-label={label} aria-describedby={text}
        aria-disabled={!!lock || sent || busy} onClick={fire}>
        {busy ? <LoaderCircle size={20} aria-hidden className="erp-rail-spin" /> : <Check size={22} aria-hidden />}
      </button>
      <span ref={slide.grip as Ref<HTMLSpanElement>} className="erp-rail-grip" aria-hidden onClick={nudge}>
        <ChevronsRight size={24} />
      </span>
    </div>
  );
}
