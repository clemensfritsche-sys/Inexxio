'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CalendarDays, ChevronLeft, ChevronRight, TriangleAlert } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { joined } from '@/lib/words';
import { addDays, daySpan, dayTitle, today } from '@/lib/when';
import { Quiet } from '@/components/erp/hints';
import { useErpNav } from '@/components/erp/obj-id';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import type { WeekDay, WeekItem } from '@/types';

/** Eine Woche – ohne Tag die laufende (dieselbe Abfrage für «Jetzt», das fragt, ob etwas darin steht). */
export function useWeek(day: string | null) {
  return useQuery({ queryKey: qk.week(day), queryFn: ({ signal }) => api.week(day, { signal }), meta: { what: 'Woche' } });
}

export const hasContent = (d: WeekDay): boolean => d.items.length > 0 || d.due.length > 0 || d.absent.length > 0;

/**
 * ►►► **Die Woche** (E14, R53) – je Tag, was geplant ist, wer fehlt (nie warum) und was fertig sein soll. Was nicht
 * aufgeht, steht als Hinweis da; gesperrt wird nichts. Am Handy erst auf Wunsch. ◄◄◄
 */
export function Week({ compact = false }: { compact?: boolean }) {
  const [day, setDay] = useState<string | null>(null);
  const [open, setOpen] = useState(!compact);
  const q = useWeek(day);
  const data = q.data;
  if (!open) {
    return <div style={{ marginTop: 16 }}><Steady><ActionButton icon={CalendarDays} label="Woche zeigen" worded onClick={() => setOpen(true)} /></Steady></div>;
  }
  const move = (by: number) => { if (data) setDay(addDays(data.monday, by)); };
  const days = (data?.days ?? []).filter(hasContent);
  return (
    <section style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 24 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <span className="ix-micro">Woche</span>
        {data && <span className="ix-tnum" style={{ fontSize: 13, color: 'var(--fg-2)' }}>{daySpan(data.monday, addDays(data.monday, 6))}</span>}
        <span style={{ marginLeft: 'auto' }}>
          <Steady>
            <ActionButton icon={ChevronLeft} label="Woche davor" disabled={!data} onClick={() => move(-7)} />
            {day && <ActionButton icon={CalendarDays} label="Diese Woche" onClick={() => setDay(null)} />}
            <ActionButton icon={ChevronRight} label="Woche danach" disabled={!data} onClick={() => move(7)} />
          </Steady>
        </span>
      </div>
      {data && !days.length && <Quiet>Nichts geplant. Einen Termin setzt man am Schritt des Auftrags.</Quiet>}
      {days.map((d) => <Day key={d.day} d={d} />)}
    </section>
  );
}

function Day({ d }: { d: WeekDay }) {
  const nav = useErpNav();
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap' }}>
        <strong style={{ fontSize: 13, color: 'var(--fg-1)' }}>{dayTitle(d.day)}</strong>
        {d.day === today() && <span style={{ fontSize: 12, color: 'var(--accent-ink)' }}>heute</span>}
        {d.absent.length > 0 && <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>fehlt: {d.absent.join(', ')}</span>}
      </div>
      {d.items.map((t) => <Item key={`${t.order}-${t.step}`} t={t} />)}
      {d.due.map((o) => (
        <button key={o.object_id} type="button" className="erp-now-row" onClick={() => nav?.(o.object_id, 'termine')}>
          <span style={{ minWidth: 0, flex: '1 1 auto' }}>
            <span className="erp-now-name">{o.name}</span>
            <span className="erp-now-meta">soll fertig sein</span>
          </span>
          <ChevronRight size={16} aria-hidden />
        </button>
      ))}
    </div>
  );
}

function Item({ t }: { t: WeekItem }) {
  const nav = useErpNav();
  const who = t.people.length ? t.people.map((p) => p.name).join(', ') : `offen für ${t.who.join(' oder ')}`;
  return (
    <button type="button" className="erp-now-row" onClick={() => nav?.(t.order, `step:${t.step}`)} data-tip="Den Schritt öffnen">
      <span style={{ minWidth: 0, flex: '1 1 auto' }}>
        <span className="erp-now-name" style={t.done ? { color: 'var(--fg-3)' } : undefined}>{t.what}</span>
        <span className="erp-now-meta">{joined([t.name, t.reason && !t.done ? `wartet: ${t.reason}` : who, t.done ? 'erledigt' : null])}</span>
        {t.warnings.map((w) => (
          <span key={w} style={{ display: 'flex', gap: 4, alignItems: 'center', fontSize: 12, color: 'var(--warning)' }}>
            <TriangleAlert size={12} aria-hidden /> {w}
          </span>
        ))}
      </span>
      <ChevronRight size={16} aria-hidden />
    </button>
  );
}
