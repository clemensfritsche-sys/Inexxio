'use client';

/**
 * ►►► **Die zweite Person der Lohnzahlungen** (E7, Tor T11, Zielbild R69) – nur der Admin. ◄◄◄
 *
 * Ist an der Gesellschaft niemand hinterlegt, entsteht die Zahlungsdatei allein (wie bisher). Ist
 * jemand hinterlegt, nie allein: zuerst der **Zahlungsauftrag** – ein Papier mit jeder Auszahlung –,
 * den diese Person unterschreibt (die Bitte geht als Mail vom Dokument aus, «Anfragen»); erst danach
 * kommt die Datei, und nur für genau diese Abrechnungen. Ob es weitergeht, sagt der Server
 * (`RunView.order` · `file_problem`) – die Oberfläche baut die Regel nicht nach.
 */
import { useQueryClient } from '@tanstack/react-query';
import { FilePen } from 'lucide-react';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjectSelect } from '@/components/erp/object-select';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import type { PayRunView } from '@/types';
import { DocLink } from './pay-ui';

interface Choice { object_id: number; name: string }

const findPeople = (q: string): Promise<Choice[]> => api.searchPeople(q)
  .then((rows) => rows.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));

const ORDER_WORD: Record<string, string> = {
  waiting: 'wartet auf die Unterschrift',
  signed: 'unterschrieben',
  declined: 'abgelehnt',
  changed: 'veraltet',
};

/** **Wer gibt als zweite Person frei?** – leer heisst: allein (die Funktion ist aus). */
export function PayChecker({ run, company }: { run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const set = useAction();
  const who = run.checker ?? null;
  const pick = (id: number | null) => set.run(async () => {
    await api.setPayChecker(company, id);
    await qc.invalidateQueries({ queryKey: qk.payRun(company, run.month) });
  });
  return (
    <div style={{ display: 'grid', gap: 4, maxWidth: 420 }}>
      <ObjectSelect<Choice> label="Zweite Person" value={who?.object_id ?? null} selected={who}
        find={findPeople} kind="user" scanLabel="Person" emptyOption="Niemand – die Datei entsteht allein"
        placeholder="Person – Nummer oder Name" onChange={(id) => { void pick(id); }} />
      <Quiet>{who
        ? `Jede Zahlungsdatei braucht zuerst den Zahlungsauftrag, unterschrieben von «${who.name}».`
        : 'Niemand hinterlegt – die Zahlungsdatei entsteht ohne zweite Person.'}</Quiet>
      {set.error && <ErrorText msg={set.error} />}
    </div>
  );
}

/** **Der Zahlungsauftrag** des Monats – erstellen, sein Stand, das Papier; sonst der Satz des Tors. */
export function PayOrder({ run, company }: { run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const make = useAction();
  const order = run.order;
  if (!run.checker || !order) return null;
  const again = order.state === 'none' || order.state === 'declined' || order.state === 'changed';
  const go = () => make.run(() => api.payOrder(company, run.month),
    () => { void qc.invalidateQueries({ queryKey: qk.payRun(company, run.month) }); });
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      {order.document != null && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap' }}>
          <DocLink nr={order.document} label="Zahlungsauftrag" />
          <Quiet>{ORDER_WORD[order.state] ?? order.state}</Quiet>
        </div>
      )}
      {run.file_problem && <GateLock sentence={run.file_problem} />}
      {order.state === 'waiting' && (
        <Quiet>Im Zahlungsauftrag «Anfragen» – die Bitte um die Unterschrift geht als Mail an «{run.checker.name}».</Quiet>
      )}
      {again && (
        <div><button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={make.busy} onClick={go}>
          <FilePen size={15} />{order.state === 'none' ? 'Zahlungsauftrag erstellen' : 'Neuen Zahlungsauftrag erstellen'}
        </button></div>
      )}
      {make.error && <ErrorText msg={make.error} />}
    </div>
  );
}
