'use client';

/**
 * ►►► **Quellensteuer und AHV-Akonto im Lohnlauf** – nur der Admin (Durchlauf 2a). ◄◄◄
 *
 * Alles steht in der Ansicht des Laufs (`RunView.qst` · `akonto`), die
 * Oberfläche rechnet nichts nach: je Kanton der Sätze die **Tarifdatei** des Jahres – ein
 * Pflichtfeld `company.qst_tariff` am Teil `qst:<Kanton>-<Jahr>` (ohne sie hält der Lauf an) – und
 * die **Abrechnung** der Periode, in die der Monat fällt (erst nach ihrem Ende; der Grund vom
 * Server steht am Knopf). Die **Anmeldung** einer Person beim Kanton ist ein Dokument an ihr
 * (`pay-time.PayRegistrations`, Teil `staff:qst-in`). Darunter das **AHV-Akonto** der Periode:
 * gemeldet ist gemeldet, ein zweites Mal weist der Server ab.
 */
import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Check, FileSpreadsheet, HandCoins, Pencil, Percent } from 'lucide-react';
import { DocumentField } from '@/components/erp/document-field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day } from '@/lib/when';
import type { PayRunAkonto, PayRunQst, PayRunView } from '@/types';
import { Card, TileRow } from '@/components/erp/detail-frame';
import { Pill } from '../time/time-ui';
import { DocLink } from './pay-ui';
import { ActionButton } from '@/components/erp/ui/action';
import { Amount } from '@/components/erp/ui/ledger';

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

/** Das Akonto melden – einmal je Periode; ein falsch getippter Betrag lässt sich berichtigen. */
function Akonto({ company, month, a }: { company: number; month: string; a: PayRunAkonto }) {
  const reload = useReload(company, month);
  const { busy, error, run } = useAction();
  const [amount, setAmount] = useState('');
  const [fixing, setFixing] = useState(false);
  const problem = fixing ? null : a.problem;
  const send = () => run(async () => {
    await api.payAkonto(company, a.period, amount.trim(), fixing);
    await reload();
    setFixing(false);
    setAmount('');
  }, () => { void reload(); });
  return (
    <Card title="AHV-Akonto" icon={HandCoins} info={`Die Akontozahlung an die Ausgleichskasse – fällig am ${day(a.due)}; gemeldet, sobald sie bezahlt ist, einmal je Periode.`}>
      {a.reported_at && (
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <Pill tone="done" label={`${a.period_word} gemeldet am ${day(a.reported_at)}`} />
          {a.amount && <Amount value={a.amount} currency="CHF" />}
          {!fixing && <ActionButton icon={Pencil} label="Betrag berichtigen" onClick={() => setFixing(true)} />}
        </div>
      )}
      {(!a.reported_at || fixing) && (
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <Field name="amount" label={fixing ? 'Richtiger Betrag' : 'Betrag'} value={amount} onChange={setAmount} decimals={2} currency="CHF" required
            info="Der bezahlte Betrag der Akontorechnung – daraus rechnet die AHV-Lohnbescheinigung den Ausgleich." />
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy || !!problem || !amount.trim()}
            data-tip={problem ?? undefined} onClick={send}>
            <Check size={15} />{fixing ? 'Berichtigen' : `Bezahlt für ${a.period_word}`}</button>
          {fixing && <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setFixing(false)}>Abbrechen</button>}
        </div>
      )}
      {error && <ErrorText msg={error} />}
    </Card>
  );
}

/** Zwei Kacheln unter dem Lohnlauf – aus der Ansicht seines Monats; ohne Akonto füllt die Quellensteuer die Zeile. */
export function PayQst({ company, run }: { company: number; run: PayRunView }) {
  const tax = (
    <Card title="Quellensteuer" icon={Percent} wide info="Je Kanton die Tarifdatei der ESTV für das Jahr und die Abrechnung je Periode – nach deren Ende.">
      {run.qst?.length
        ? run.qst.map((q) => <CantonQst key={q.canton} company={company} month={run.month} q={q} />)
        : <Quiet>Kein Kanton in den Sätzen dieses Monats.</Quiet>}
    </Card>
  );
  if (!run.akonto) return tax;
  return <TileRow cols="6-6">{tax}<Akonto company={company} month={run.month} a={run.akonto} /></TileRow>;
}
