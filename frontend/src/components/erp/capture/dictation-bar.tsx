'use client';

import { Loader2, Square, X } from 'lucide-react';
import { runtime } from '@/lib/dictation';
import { useDictation, type Dictated } from '@/lib/use-dictation';
import { StatusDot } from '@/components/erp/fields';

/**
 * ►►► **Das Diktat – in der Leiste der Eingabe.** ◄◄◄ Der Text erscheint im Feld, während man spricht; hier laufen
 * ✕ (verwerfen), Zeit und Pegel, ■ hält an. Steht live gerade nichts da, sagt es ein kurzer Satz – aufgenommen wird
 * weiter, und der Text kommt nach dem Anhalten (`lib/use-dictation`).
 */
export function DictationBar({ onText, onDone, onDiscard, onFailed, stopRef }: {
  onText: (text: string, now: string) => void;
  onDone: (d: Dictated) => void;
  onDiscard: () => void;
  onFailed: (why: string) => void;
  /** Enter im Feld hält an wie ■. */
  stopRef: { current: () => void };
}) {
  const d = useDictation({ onText, onDone, onFailed });
  const live = d.phase === 'live';
  stopRef.current = d.stop;
  return (
    <div className="erp-rec-line" aria-live="off">
      <button type="button" onClick={() => { d.discard(); onDiscard(); }} className="erp-icbtn"
        aria-label="Verwerfen" data-tip="Verwerfen – nichts davon bleibt"><X size={18} /></button>
      <span className="erp-rec-dot" aria-hidden data-live={live || undefined} />
      <span className="erp-rec-time">{d.phase === 'starting' ? 'Mikrofon …' : runtime(d.elapsed)}</span>
      <div className="erp-rec-level" aria-hidden hidden={live && !!d.broken}>
        {d.levels.map((v, i) => (
          // Feste Stellen, keine Datensätze: die Stelle ist der Schlüssel.
          <span key={i} style={{ height: 3 + Math.round(v * 18), opacity: live ? 1 : 0.35 }} />
        ))}
      </div>
      <span role="status" className="erp-rec-trouble" hidden={!live || !d.broken} data-tip={d.broken || undefined}>
        {live && d.broken && <><StatusDot color="var(--warning)" /><span className="truncate">Text kommt nach dem Stopp</span></>}
      </span>
      <button type="button" onClick={d.stop} disabled={!live} className="erp-send erp-send-stop"
        aria-label={d.phase === 'finishing' ? 'Schreibt die letzten Wörter' : 'Fertig'}
        data-tip={live ? 'Fertig (Enter, nach 30 s Stille von selbst)' : undefined}>
        {d.phase === 'finishing' ? <Loader2 size={15} className="animate-spin" /> : <Square size={13} fill="currentColor" />}
      </button>
    </div>
  );
}
