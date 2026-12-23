'use client';

/**
 * ►►► **Kommen ↔ Gehen: ein kleiner Knopf auf dem Tagesbalken.** ◄◄◄
 *
 * Die Bahn ist das Soll (grau), die grüne Fläche das Ist. Der Knopf zeigt die **nächste**
 * Handlung: abwesend → links grün «Kommen», nach rechts wischen; anwesend → rechts rot
 * «Gehen», nach links. Gezogen wird über die gemeinsame Bahn (`lib/use-slide`, ab 70 % des Weges);
 * Tastatur: Pfeil oder Enter. Ein Klick allein stempelt nicht – das Wischen ist die Bestätigung.
 */
import type { Ref } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { hm } from './time-ui';
import { useSlide } from '@/lib/use-slide';
import { SEP } from '@/lib/words';

export function TimeSwipe({ present, since, lastOut, ist, soll, busy, onSwipe }: {
  present: boolean; since: string | null; lastOut: string | null;
  ist: number; soll: number; busy: boolean; onSwipe: () => void;
}) {
  const { rail, grip } = useSlide({ dir: present ? -1 : 1, off: busy, onEnd: onSwipe });
  // Ohne Soll (kein Arbeitstag, Feiertag) gibt es keinen Fortschritt – die Bahn bleibt grau.
  const pct = soll > 0 ? Math.min(100, Math.round((ist / soll) * 100)) : 0;
  const figure = soll > 0 ? `${hm(ist)} / ${hm(soll)} h` : `${hm(ist)} h${SEP}heute kein Soll`;
  const tip = `${present ? `Anwesend seit ${since}` : lastOut ? `Gegangen um ${lastOut}` : 'Noch nicht gekommen'}`
    + (soll > 0 ? `${SEP}heute ${hm(ist)} h von ${hm(soll)} h` : `${SEP}heute ${hm(ist)} h – kein Arbeitstag, kein Soll`);
  return (
    <div ref={rail} data-tip={tip} style={{ position: 'relative', height: 48, borderRadius: 'var(--r)',
      background: 'var(--bg-3)', userSelect: 'none', WebkitUserSelect: 'none', touchAction: 'pan-y' }}>
      <div aria-hidden style={{ position: 'absolute', inset: 0, borderRadius: 'var(--r)', overflow: 'hidden' }}>
        <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${pct}%`,
          background: 'color-mix(in srgb, var(--success) 22%, transparent)' }} />
      </div>
      {/* Die Zahl steht in der Mitte der freien Bahn – nie unter dem Knopf (schmal). */}
      <span aria-hidden className="tabular-nums" style={{ position: 'absolute', inset: 0, display: 'flex',
        alignItems: 'center', justifyContent: 'center', font: '600 13px var(--font-body)',
        color: 'var(--fg-3)', pointerEvents: 'none',
        ...(present ? { paddingRight: 120 } : { paddingLeft: 120 }) }}>{figure}</span>
      <button ref={grip as Ref<HTMLButtonElement>} type="button" disabled={busy}
        aria-label={present ? 'Gehen – nach links wischen' : 'Kommen – nach rechts wischen'}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || (present ? e.key === 'ArrowLeft' : e.key === 'ArrowRight')) {
            e.preventDefault(); onSwipe();
          }
        }}
        className="erp-swipe" style={{ position: 'absolute', top: 4, ...(present ? { right: 4 } : { left: 4 }), height: 40,
          padding: '0 16px', borderRadius: 'var(--r)', border: 0, color: '#fff', display: 'flex',
          alignItems: 'center', gap: 6, font: '600 14px var(--font-body)', touchAction: 'pan-y',
          cursor: busy ? 'wait' : 'grab', boxShadow: 'var(--shadow-sm)',
          background: present ? 'var(--danger)' : 'var(--success)',
          transform: `translateX(calc(var(--slide, 0px) * ${present ? -1 : 1}))` }}>
        {present ? <><ChevronLeft size={16} />Gehen</> : <>Kommen<ChevronRight size={16} /></>}
      </button>
    </div>
  );
}
