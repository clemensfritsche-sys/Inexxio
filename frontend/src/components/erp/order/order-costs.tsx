'use client';

import { useQuery } from '@tanstack/react-query';
import { Calculator } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { formatAmount } from '@/lib/utils';
import { Card } from '@/components/erp/detail-frame';
import { Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { SumLine } from '@/components/erp/ui/ledger';
import { hm } from '@/components/erp/time/time-ui';

/**
 * ►►► **Was der Auftrag kostet** (E14, R72) – nur für den Admin: Preis, Material, Fremdleistungen, Arbeit zum echten
 * Satz, was bleibt. Was keinen Preis hat, wird genannt, nie als 0 gerechnet. ◄◄◄
 */
export function OrderCosts({ order }: { order: number }) {
  const q = useQuery({
    queryKey: qk.orderCosts(order), queryFn: ({ signal }) => api.orderCosts(order, { signal }), meta: { what: 'Kosten' },
  });
  const c = q.data;
  const gap = (line: string) => !!c?.gaps.some((g) => g.line === line);
  // 0.00 neben einer Lücke ist kein Preis, sondern nichts Gemessenes: «—».
  const shown = (line: string, v: string) => (gap(line) && Number(v) === 0 ? null : v);
  return (
    <Card title="Kosten" icon={Calculator} jump anchor="kosten" fold={{ line: !c ? 'wird geladen' : c.left != null ? `${c.gaps.length ? 'Bleibt (unvollständig)' : c.final ? 'Bleibt' : 'Bleibt bisher'} CHF ${formatAmount(c.left)}` : 'unvollständig' }}
      info="Nur für den Admin. In Franken, netto. Der Arbeitssatz sind die echten Lohnkosten geteilt durch die gestempelten Stunden der letzten zwölf Monate; Miete, Büro und Leerlauf stehen an der Gesellschaft.">
      {!c ? <Skeleton lines={4} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxWidth: 480 }}>
          <SumLine label="Preis" value={shown('price', c.price)} />
          <SumLine label="Material" value={shown('material', c.material)} minus />
          <SumLine label="Fremdleistungen" value={c.outside} minus />
          <SumLine label={c.rate != null ? `Arbeit ${hm(c.minutes)} h zu CHF ${formatAmount(c.rate)}` : `Arbeit ${hm(c.minutes)} h`} value={shown('labour', c.labour)} minus />
          {c.gaps.map((g) => <Quiet key={g.text}>Fehlt: {g.text}</Quiet>)}
          <SumLine label={c.gaps.length ? 'Bleibt (unvollständig)' : c.final ? 'Bleibt' : 'Bleibt (Zwischenstand)'} value={c.left} strong />
          {c.per_hour != null && <SumLine label="Je Stunde, bevor die Arbeit bezahlt ist" value={c.per_hour} />}
          {c.orders > 1 && <Quiet>Mit {c.orders - 1} {c.orders === 2 ? 'Auftrag, der' : 'Aufträgen, die'} dazugehör{c.orders === 2 ? 't' : 'en'}.</Quiet>}
          {c.provisional && c.rate != null && <Quiet>Arbeitssatz vorläufig – gemessen aus {c.rate_months} von 12 Monaten.</Quiet>}
        </div>
      )}
    </Card>
  );
}
