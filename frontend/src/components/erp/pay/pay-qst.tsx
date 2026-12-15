'use client';

/**
 * ►►► **Quellensteuer und AHV-Akonto im Lohnlauf** – nur der Admin (Durchlauf 2a). ◄◄◄
 *
 * Alles steht in der Ansicht des Laufs (`RunView.qst` · `akonto` · `qst_registration`), die
 * Oberfläche rechnet nichts nach: je Kanton der Sätze die **Tarifdatei** des Jahres – ein
 * Pflichtfeld `company.qst_tariff` am Teil `qst:<Kanton>-<Jahr>` (ohne sie hält der Lauf an) – und
 * die **Abrechnung** der Periode, in die der Monat fällt (erst nach ihrem Ende; der Grund vom
 * Server steht am Knopf). Dann wessen **Anmeldung** beim Kanton offen ist – je Person «Angemeldet»
 * an der Stelle, auf die ihre Aufgabe zeigt (`data-todo`). Darunter das **AHV-Akonto** der Periode:
 * gemeldet ist gemeldet, ein zweites Mal weist der Server ab.
 */
import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Check, FileSpreadsheet, UserCheck } from 'lucide-react';
import { TodoAt } from '@/components/erp/detail-frame';
import { DocumentField } from '@/components/erp/document-field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import { ObjId } from '@/components/erp/obj-id';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day } from '@/lib/when';
import type { PayRunAkonto, PayRunQst, PayRunRegistration, PayRunView } from '@/types';
import { Pill, Sect } from '../time/time-ui';
import { DocLink, FactLine } from './pay-ui';

type Canton = Parameters<typeof api.payQst>[1]['canton'];
const TARIFF = 'company.qst_tariff';

/** Nach einer Handlung die Ansicht des Laufs neu laden – sie sagt, was jetzt gilt. */
function useReload(company: number, month: string) {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: qk.payRun(company, month) });
}

function CantonQst({ company, month, q }: { company: number; month: string; q: PayRunQst }) {
  const reload = useReload(company, month);
  const { busy, error, run } = useAction();
  const part = `qst:${q.canton}-${q.year}`;
  const report = () => run(async () => {
    await api.payQst(company, { canton: q.canton as Canton, month });
  }, () => { void reload(); });
  const why = q.report_problem ?? undefined;
  return (
    <div style={{ display: 'grid', gap: 10 }}>
      <DocumentField value={q.tariff ?? null} label={`Tarif ${q.canton} ${q.year}`} field={`Tarifdatei ${q.canton} ${q.year}`}
        target={{ object_id: company, part, field: TARIFF, extra: {}, label: 'Gesellschaft', lock: `Tarif ${q.canton} ${q.year}` }}
        seed={{ art: 'Quellensteuer-Tarif' }} />
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
        <span data-tip={why ?? `Die Abrechnung ${q.canton} für ${q.period_word}${q.report ? ' – eine neue Fassung löst die bisherige ab' : ''}.`}
          style={{ display: 'inline-flex' }}>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy || !!why} onClick={report}>
            <FileSpreadsheet size={15} />{q.report ? 'Neue Abrechnung' : 'Abrechnung'} {q.period_word}</button>
        </span>
        {q.report != null && <DocLink nr={q.report} label={`Quellensteuer ${q.canton} ${q.period}`} />}
      </div>
      {why && !error && <Quiet>{why}</Quiet>}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** **Bei der Quellensteuer angemeldet** – je Person eine Zeile, dort sitzt ihre Aufgabe. */
function Registration({ company, month, r }: { company: number; month: string; r: PayRunRegistration }) {
  const reload = useReload(company, month);
  const { busy, error, run } = useAction();
  return (
    <TodoAt part={r.part} objectId={company}>
      <div style={{ paddingRight: 16 }}><FactLine
        title={<span style={{ display: 'inline-flex', gap: 8, alignItems: 'baseline', minWidth: 0 }}>
          <ObjId value={r.object_id} /><span style={{ color: 'var(--fg-1)' }}>{r.name}</span></span>}
        state={<Pill tone="pending" label={`bis ${day(r.due)}`} tip={`Pflichtig ab ${day(r.start)} – beim Kanton anmelden, binnen 8 Tagen.`} />}
        value={<span style={{ color: 'var(--fg-3)', fontSize: 12.5 }}>Anmeldung beim Kanton offen</span>}
        actions={
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
            data-tip="Beim Kanton gemeldet – damit fällt die Aufgabe weg."
            onClick={() => run(async () => { await api.payQstRegistered(company, r.object_id); await reload(); })}>
            <UserCheck size={15} />Angemeldet</button>
        } /></div>
      {error && <ErrorText msg={error} />}
    </TodoAt>
  );
}

function Akonto({ company, month, a }: { company: number; month: string; a: PayRunAkonto }) {
  const reload = useReload(company, month);
  const { busy, error, run } = useAction();
  const [amount, setAmount] = useState('');
  return (
    <Sect title="AHV-Akonto" info={`Die Akontozahlung an die Ausgleichskasse – fällig am ${day(a.due)}; gemeldet, sobald sie bezahlt ist, einmal je Periode.`}>
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
        {a.reported_at
          ? <Pill tone="done" label={`${a.period_word} gemeldet am ${day(a.reported_at)}`} />
          : <>
              <Field name="amount" label="Betrag CHF" value={amount} onChange={setAmount} decimals={2} required
                info="Der bezahlte Betrag der Akontorechnung – daraus rechnet die AHV-Lohnbescheinigung den Ausgleich." />
              <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy || !!a.problem || !amount.trim()}
                data-tip={a.problem ?? undefined}
                onClick={() => run(async () => { await api.payAkonto(company, a.period, amount.trim()); await reload(); },
                  () => { void reload(); })}>
                <Check size={15} />Bezahlt für {a.period_word}</button>
            </>}
      </div>
      {error && <ErrorText msg={error} />}
    </Sect>
  );
}

export function PayQst({ company, run }: { company: number; run: PayRunView }) {
  const regs = run.qst_registration ?? [];
  return (
    <>
      <Sect title="Quellensteuer" info="Je Kanton die Tarifdatei der ESTV für das Jahr und die Abrechnung je Periode – nach deren Ende.">
        {run.qst?.length
          ? run.qst.map((q) => <CantonQst key={q.canton} company={company} month={run.month} q={q} />)
          : <Quiet>Kein Kanton in den Sätzen dieses Monats.</Quiet>}
        {regs.length > 0 && (
          <div style={{ display: 'grid', gap: 8 }}>
            <span className="ix-micro">Anmeldung offen</span>
            {regs.map((r) => <Registration key={r.object_id} company={company} month={run.month} r={r} />)}
          </div>
        )}
      </Sect>
      {run.akonto && <Akonto company={company} month={run.month} a={run.akonto} />}
    </>
  );
}
