'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import { day, today } from '@/lib/when';
import { Card } from '@/components/erp/detail-frame';
import { Segmented } from '@/components/erp/controls';
import { Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, SumLine } from '@/components/erp/ui/ledger';
import { DayField } from '@/components/form/field';
import { hm } from '@/components/erp/time/time-ui';

/**
 * ►►► **Die Stunden der Gesellschaft** (E14, R72) – nur für den Admin: wie viele gestempelte Stunden eines Jahres an Aufträgen
 * waren, und der Arbeitssatz. Und das Verzeichnis der Anlagen an einem Stichtag. ◄◄◄ Was sie verdient, sagt nur die Buchhaltung
 * (`company-ledger`).
 */
export function CompanyYear({ company }: { company: number }) {
  return <><Hours company={company} /><Register company={company} /></>;
}

function Hours({ company }: { company: number }) {
  const now = Number(today().slice(0, 4));
  const [year, setYear] = useState(now);
  const q = useQuery({
    queryKey: qk.companyResult(company, year), queryFn: ({ signal }) => api.companyResult(company, year, { signal }),
    meta: { what: 'Stunden' },
  });
  const r = q.data;
  const all = r ? r.minutes_orders + r.minutes_other : 0;
  return (
    <Card title="Stunden im Jahr" info="Nur für den Admin. Die gestempelte Zeit aller, und was eine Stunde die Firma kostet.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 480 }}>
        <Segmented value={String(year)} onChange={(v) => setYear(Number(v))}
          options={[now - 2, now - 1, now].map((y) => ({ value: String(y), label: String(y) }))} />
        {!r ? <Skeleton lines={3} /> : <>
          <div>
            <SumLineTime label="Stunden an Aufträgen" minutes={r.minutes_orders} all={all} />
            <SumLineTime label="Stunden ohne Auftrag" minutes={r.minutes_other} all={all} />
          </div>
          {r.rate != null && <Quiet>Arbeitssatz CHF {formatAmount(r.rate)} je Stunde{r.provisional ? ` – vorläufig, aus ${r.rate_months} von 12 Monaten` : ''}.</Quiet>}
        </>}
      </div>
    </Card>
  );
}

function SumLineTime({ label, minutes, all }: { label: string; minutes: number; all: number }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 13, color: 'var(--fg-2)', padding: '2px 0' }}>
      <span>{label}</span>
      <span className="ix-tnum">{joined([hm(minutes), all ? `${Math.round((100 * minutes) / all)} %` : null])}</span>
    </div>
  );
}

function Register({ company }: { company: number }) {
  const [on, setOn] = useState('');
  const q = useQuery({
    queryKey: qk.companyAssets(company, on || null), queryFn: ({ signal }) => api.companyAssets(company, on || null, { signal }),
    meta: { what: 'Anlagen' },
  });
  const r = q.data;
  return (
    <Card title="Anlagen" jump info="Nur für den Admin. Das Verzeichnis für die Bilanz: je Betriebsmittel Anschaffung und Buchwert am Stichtag. Eingetragen wird eine Anlage am Stück.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <div style={{ maxWidth: 200 }}><DayField name="day" label="Stichtag" value={on} onChange={setOn} info="Leer: heute." /></div>
        {!r ? <Skeleton lines={2} /> : !r.rows.length ? <Quiet>Keine Anlagen am {day(r.day)}.</Quiet> : <>
          {r.rows.map((a) => (
            <div key={a.piece} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13, padding: '6px 0', borderBottom: '1px solid var(--border-1)' }}>
              <ObjId value={a.piece} /><span>{a.name}</span>
              <span style={{ color: 'var(--fg-3)' }}>{joined([a.word, `seit ${day(a.since)}`, `gekauft für CHF ${formatAmount(a.cost)}`])}</span>
              <span style={{ marginLeft: 'auto' }}><Amount value={a.book_value} currency="CHF" /></span>
            </div>
          ))}
          <SumLine label={`Buchwert am ${day(r.day)} (Anschaffung CHF ${formatAmount(r.cost)})`} value={r.book_value} strong />
        </>}
      </div>
    </Card>
  );
}
