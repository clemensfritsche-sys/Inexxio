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

/**
 * Rechts am Rand, unter dem Daumen, auf jedem Fenster und auf der Website gleich (`website/src/styles/global.css`
 * `.ix-capture-fab`): tiefer als die Liste links (60 %), damit nie beide dieselbe Zeile zusammendrücken, und auf der
 * Website unter dem Körper mit Menü und Anrufen (52 %).
 */
const SHAPE = { side: 'right', rest: 43, half: 66, size: (w: number) => Math.min(w - 44, 460),
  at: (h: number) => Math.min(Math.max(h * 0.8, h * 0.52 + 210), h - 76) } as const;
const COLORS = { '--wave-ink': 'var(--inexxio-red)', '--wave-paper': 'var(--bg-1)' } as CSSProperties;

/**
 * ►►► **Das «+»** – EINE rote Wölbung am rechten Rand, aus der das Gespräch mit dem Assistenten kommt. ◄◄◄ Links sind
 * die Datensätze, rechts der Assistent – am Handy und am PC, im Rahmen auf der Website (`host`) dasselbe. Zu geht es überall gleich:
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
    <WaveSheet shape={SHAPE} open={open} onOpen={onOpen} onGone={onGone} {...needs} lazy count={host ? 0 : count}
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
