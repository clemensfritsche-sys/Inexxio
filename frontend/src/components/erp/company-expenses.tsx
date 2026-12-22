'use client';

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { day } from '@/lib/when';
import { SEP } from '@/lib/words';
import { MoreButton } from '@/components/erp/fields';
import { Quiet } from '@/components/erp/hints';
import { useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { TodoAt } from '@/components/erp/detail-frame';
import { EXPENSES_PART, ExpensePlace } from '@/components/erp/order/order-expenses';
import type { Payable } from '@/types';

/**
 * ►►► **Ausgaben der Gesellschaft** (E6-1) – Kosten ohne Auftrag, je Kostenart (Wort, Erklärung im Hover) die
 * Lieferanten mit Stand; darüber die Papiere «Lieferantenrechnung», die hier auf das Buchen warten (die Aufgabe
 * `money-bill` und `money-import`), darunter der leise Knopf. Die Kostenart wählt der Dialog. ◄◄◄
 */
export function CompanyExpenses({ company, name }: { company: number; name: string }) {
  const x = useQuery({ queryKey: qk.expenses(company), queryFn: ({ signal }) => api.companyExpenses(company, { signal }),
    meta: { what: 'Ausgaben' } }).data;
  if (!x) return <Skeleton rows={2} />;
  const place = { objectId: company, label: name, order: false };
  return (
    <TodoAt part={EXPENSES_PART} objectId={company}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        {x.kinds.map((k) => (
          <div key={k.kind} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--fg-1)', alignSelf: 'flex-start' }}
              data-tip={k.hint ?? undefined}>{k.word}</span>
            <ExpensePlace place={place} vouchers={k.vouchers} documents={[]} mayBook={false} />
          </div>
        ))}
        <ExpensePlace place={place} vouchers={[]} documents={x.documents} imports={x.imports ?? []}
          mayBook={!!x.may_book}
          quiet={x.kinds.length > 0} />
      </div>
    </TodoAt>
  );
}

/**
 * ►►► **Offene Lieferantenrechnungen** einer Gesellschaft (E6-1) – an Aufträgen und an der Gesellschaft, die
 * fälligen zuerst, 30 je Seite, oben die Summe je Währung; fällig gelb, nie rot (wir schulden, niemand mahnt
 * uns hier). Ein Klick öffnet den Ort. ◄◄◄
 */
export function Payables({ company }: { company: number }) {
  const q = useInfiniteQuery({
    queryKey: qk.payables(company),
    queryFn: ({ pageParam, signal }) => api.payables(company, pageParam, { signal }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next ?? undefined,
    meta: { what: 'Offene Lieferantenrechnungen' },
  });
  if (!q.data) return <Skeleton rows={2} />;
  const items = q.data.pages.flatMap((p) => p.items ?? []);
  if (!items.length) return <Quiet>Keine offenen Lieferantenrechnungen.</Quiet>;
  const sums = q.data.pages[0]?.sums ?? [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {sums.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 2, paddingBottom: 8, borderBottom: '1px solid var(--border-2)' }}>
          {sums.map((t) => (
            <LedgerRow key={t.currency} ident={<strong>Zu zahlen {t.currency}</strong>}
              meta={t.count === 1 ? '1 Rechnung' : `${t.count} Rechnungen`}
              amount={<Amount value={t.open} currency={t.currency} weight={700} />} />
          ))}
        </div>
      )}
      {items.map((i) => <PayableRow key={i.bill} item={i} />)}
      {q.hasNextPage && (
        <MoreButton noun="weitere Rechnungen" busy={q.isFetchingNextPage} onMore={() => void q.fetchNextPage()} />
      )}
    </div>
  );
}

function PayableRow({ item: i }: { item: Payable }) {
  const nav = useErpNav();
  return (
    <button type="button" onClick={() => nav?.(i.place)} data-tip="Ort der Rechnung öffnen"
      style={{ all: 'unset', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: 2,
               padding: '8px 0', borderBottom: '1px solid var(--border-1)' }}>
      <LedgerRow
        ident={<span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>{i.party.name ?? i.party.object_id}</span>}
        date={i.overdue
          ? <span style={{ color: 'var(--warning)', fontWeight: 600 }}>fällig seit {day(i.due_on)}</span>
          : <>fällig {day(i.due_on)}</>}
        amount={<Amount value={i.open} currency={i.currency} />} />
      <span style={{ fontSize: 12, color: 'var(--fg-3)', overflowWrap: 'anywhere' }}>
        {i.number ? `Nr. ${i.number}${SEP}` : ''}vom {day(i.doc_date)}</span>
    </button>
  );
}
