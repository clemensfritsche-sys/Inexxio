'use client';

import { MailSign } from '@/components/erp/communication/sign';
import { useQuery } from '@tanstack/react-query';
import { ChevronRight, Hand, Undo2 } from 'lucide-react';
import { api } from '@/lib/api';
import { feedKey } from '@/lib/feed';
import { useAction } from '@/lib/use-action';
import { joined } from '@/lib/words';
import { planned, sinceDay } from '@/lib/when';
import { formatObjectId } from '@/lib/utils';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { Haltung } from '@/components/erp/haltung';
import { hasContent, useWeek, Week } from '@/components/erp/week';
import { IdentText } from '@/components/erp/ident-text';
import type { NowTask, NowView } from '@/types';

/**
 * ►►► **«Jetzt»** (E10a) – was ich gerade tue, was als Nächstes kommt, meine laufenden Aufträge, die Woche (E14). Statt der
 * leeren Seite; am Handy in der Liste, dort ohne «Jetzt» und «Als Nächstes»: das steht darüber unter «Zu tun» (U67). **Kein «Nehmen» hier** (R78): ein Klick öffnet den Datensatz,
 * an der Stelle, genommen wird dort. «Loslassen» schon – die Zeit läuft danach auf keine Aufgabe. Steht
 * gar nichts da: die Haltung. ◄◄◄
 */
export function Now({ compact = false }: { compact?: boolean }) {
  const q = useQuery({ queryKey: feedKey('todo'), queryFn: () => api.tasks(), select: (t) => t.now, meta: { what: 'Aufgaben' } });
  const week = useWeek(null);
  const data = q.data;
  if (!data) return compact ? null : <div style={{ width: 'min(100%, 560px)' }}><Skeleton lines={4} /></div>;
  const empty = !data.mine && !data.next.length && !data.orders.length && !week.data?.days.some(hasContent);
  if (empty) return <Haltung compact={compact} />;
  if (compact && !data.orders.length && !week.data?.days.some(hasContent)) return null;
  return (
    <div className={compact ? 'erp-now erp-now-mob' : 'erp-now'}>
      {!compact && <><Mine data={data} /><List title="Als Nächstes" items={data.next} /></>}
      <List title="Meine Aufträge" items={data.orders} />
      <Week compact={compact} />
    </div>
  );
}

function Mine({ data }: { data: NowView }) {
  const act = useAction('Nicht losgelassen.');
  return (
    <section style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <h2 className="erp-now-h">Jetzt</h2>
      {data.mine ? <>
        <TaskRow t={data.mine} strong />
        <Steady>
          <ActionButton icon={Undo2} label="Loslassen" worded disabled={act.busy}
            tip="Die Aufgabe ist wieder frei; deine Zeit läuft danach auf keine Aufgabe."
            onClick={() => void act.run(() => api.letGo())} />
        </Steady>
        {act.error && <ErrorText msg={act.error} />}
      </> : <Quiet>{data.next.length ? 'Du hast noch keine Aufgabe genommen – tippe unten eine an.' : 'Nichts für dich gerade.'}</Quiet>}
    </section>
  );
}

function List({ title, items }: { title: string; items: NowTask[] }) {
  if (!items.length) return null;
  return (
    <section style={{ display: 'flex', flexDirection: 'column', gap: 4, marginTop: 16 }}>
      <span className="ix-micro">{title}</span>
      {items.map((t) => <TaskRow key={t.key} t={t} />)}
    </section>
  );
}

/** Eine Zeile: der Datensatz, was zu tun ist, wie weit – ein Klick öffnet ihn (dort «Nehmen»). */
function TaskRow({ t, strong = false }: { t: NowTask; strong?: boolean }) {
  const nav = useErpNav();
  const meta = joined([t.what, (t.n ?? 1) > 1 ? `${t.n} Aufgaben` : null, t.count?.replace('/', ' von '),
    t.day ? planned(t.day, t.until) : sinceDay(t.since)]);
  return (
    <button type="button" className="erp-now-row" onClick={() => nav?.(t.object_id, t.part)}
      data-tip={strong ? undefined : t.why || undefined}>
      {strong ? <Hand size={16} aria-hidden /> : null}
      <span style={{ minWidth: 0, flex: '1 1 auto' }}>
        <span className="erp-now-name"><MailSign m={t} /><IdentText text={formatObjectId(t.object_id)} /> {t.name ?? ''}</span>
        {meta && <span className="erp-now-meta">{meta}</span>}
      </span>
      <ChevronRight size={16} aria-hidden />
    </button>
  );
}
