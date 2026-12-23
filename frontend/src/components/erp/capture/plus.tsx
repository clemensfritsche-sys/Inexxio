'use client';

import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { Plus as PlusIcon } from 'lucide-react';
import { WaveSheet } from '@/components/erp/ui/wave-sheet';
import type { CaptureHint, PinHost } from '@/components/erp/capture/capture-sheet';
import type { Creatable } from '@/components/erp/feed-panel';
import { Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { useUnfinished } from '@/lib/assistant';
import { tell } from '@/lib/notice';
import { useNarrow } from '@/lib/use-narrow';
import type { WaveOptions } from '@/lib/wave';
import { SEP } from '@/lib/words';

/** So lange nach der Seite holt der Browser das Gespräch voraus. */
const AHEAD_MS = 2500;

/**
 * **Das Gespräch (Aufnahme, Kamera) ist nicht Teil der ersten Ladung** – es kommt kurz danach, spätestens beim Öffnen.
 * Kein `next/dynamic`: das zeigte auch ein längst geladenes Bauteil erst nach einem Umweg – eine leere Fläche ginge auf.
 */
function useSheet(open: boolean) {
  const [Sheet, setSheet] = useState<typeof import('@/components/erp/capture/capture-sheet').CaptureSheet | null>(null);
  const [failed, setFailed] = useState(false);
  const asked = useRef(false);
  useEffect(() => {
    if (asked.current || failed) return undefined;
    const t = window.setTimeout(() => {
      asked.current = true;
      import('@/components/erp/capture/capture-sheet').then((m) => setSheet(() => m.CaptureSheet), (e: unknown) => {
        asked.current = false;
        setFailed(true);                           // im Blatt steht «Noch einmal», auch wenn es erst danach aufgeht
        if (open) tell('Assistent')(e);
      });
    }, open ? 0 : AHEAD_MS);
    return () => window.clearTimeout(t);
  }, [open, failed]);
  return { Sheet, failed, again: () => setFailed(false) };
}

type Shape = Pick<WaveOptions, 'side' | 'rest' | 'half' | 'at' | 'size' | 'span'>;
const NARROW = 768;
/** So breit ist das Blatt am PC. */
const SHEET = 460;
const height = (h: number, w: number) => (w < NARROW ? h - Math.min(72, h * 0.14) : Math.min(h - 72, 640));

/** ERP: am Handy in der Mitte über die ganze Breite, am PC in der Mitte der Liste (`.erp-listcol`, 300 | 336 px). */
const ERP: Shape = { side: 'bottom', rest: 38, half: 66, size: height,
  at: (w) => (w < NARROW ? w : w < 1024 ? 300 : 336) / 2,
  span: (w) => (w < NARROW ? null : [0, SHEET]) };
/** Website: genau dort, wo ihr «+» steht (`website/src/styles/global.css` `.ix-capture-fab`) – Mitte, ab 1200 px rechts. */
const SITE: Shape = { side: 'bottom', rest: 38, half: 66, size: height,
  at: (w) => (w < 1200 ? w / 2 : w - 102),
  span: (w) => (w < NARROW ? null : w < 1200 ? [(w - SHEET) / 2, (w + SHEET) / 2] : [w - SHEET, w]) };
const COLORS = { '--wave-ink': 'var(--inexxio-red)', '--wave-paper': 'var(--bg-1)' } as CSSProperties;

/**
 * ►►► **Das «+»** – EINE rote Wölbung im unteren Rand, aus der das Gespräch mit dem Assistenten wächst. ◄◄◄ Am Handy über
 * die ganze Breite, am PC ein Blatt unten links; im Rahmen auf der Website (`host`) dasselbe. Zu geht es überall gleich:
 * ✕, daneben, Escape, «Zurück» – ausser eine Aufnahme ist noch nicht Text. **Die Zahl daran** sind meine offenen Gespräche.
 */
export function Plus({ open, onOpen, onGone, hint, onCreate, host }: {
  open: boolean; onOpen: (open: boolean) => void;
  /** Wieder ganz im Rand. */
  onGone?: () => void;
  hint: CaptureHint | null; onCreate: (type: Creatable) => void; host?: PinHost;
}) {
  /** Was das Gespräch gerade verlangt: nicht schliessbar (Aufnahme) | beiseite (die Stecknadel zeigt). */
  const [needs, setNeeds] = useState({ hold: false, away: false });
  const narrow = useNarrow();
  const { count } = useUnfinished();
  const { Sheet, failed, again } = useSheet(open);
  return (
    <WaveSheet shape={host ? SITE : ERP} open={open} onOpen={onOpen} onGone={onGone} {...needs} lazy count={host ? 0 : count}
      label="Assistent" tip={narrow ? undefined : count ? `Assistent${SEP}${count} zu tun` : 'Assistent – sagen, was ist, oder neu anlegen'}
      focus={narrow ? undefined : 'textarea'} icon={<PlusIcon size={22} aria-hidden />} style={COLORS}>
      {Sheet ? <Sheet hint={hint} host={host} focus={!narrow} onClose={() => onOpen(false)} onCreate={onCreate} onNeeds={setNeeds} />
        : <div className="erp-capture-in"><div className="erp-capture-body">
          {failed ? <><Quiet>Der Assistent ist nicht geladen – vermutlich kein Netz.</Quiet>
            <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={again}>Noch einmal</button></>
            : <Skeleton block={220} />}</div></div>}
    </WaveSheet>
  );
}
