'use client';

/**
 * ►►► **Der Lohnlauf an der eigenen Gesellschaft** – nur der Admin (Lohn-Bauplan §11, Durchlauf 2a). ◄◄◄
 *
 * Monat wählen → die **Vorschau** vom Server (`GET …/runs/{JJJJ-MM}`, speichert nichts): je Person
 * Brutto, Abzüge, Netto und Auszahlung – oder die Sätze, warum sie anhält. **Freigeben** schickt je
 * Person die Prüfsumme, die man gesehen hat; hat sich inzwischen etwas geändert (409 `stale` ·
 * `halt` · `filed`), steht der Satz an der Stelle und die Vorschau lädt neu. Danach je Person die
 * **Lohnabrechnung** als Dokument, die **Zahlungsdatei** (pain.001, ein Dokument zum Hochladen im
 * E-Banking) und **bezahlt**. Darunter Quellensteuer (Tarifdatei je Kanton und Jahr als Pflichtfeld
 * `company.qst_tariff`, Abrechnung je Periode) und das AHV-Akonto. Nichts wird hier gerechnet –
 * jede Zahl kommt vom Server (`services/payroll_view`).
 */
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, ChevronDown, ChevronUp, FileDown, Receipt } from 'lucide-react';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, Amount, LedgerRow, Steady } from '@/components/erp/module-ui';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField, SelectField } from '@/components/form/field';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { formatAmount } from '@/lib/utils';
import { day, monthTitle, today } from '@/lib/when';
import type { PayRunPerson, PayRunView, TodoItem } from '@/types';
import { HR, Pill, Sect } from '../time/time-ui';
import { PayQst } from './pay-qst';
import { SlipState } from './pay-slips';
import { DocLink, FactLine, monthChoices, rejection } from './pay-ui';

// ─── Die Abrechnung, wie der Server sie rechnet (`domain/payroll.calc`) ─────────────────────

interface CalcLine { word: string; note: string; base: string | null; rate: string | null; amount: string }
interface Calc {
  gross: string; deductions: string; net: string; payout: string; warnings: string[];
  earnings: CalcLine[]; deducted: CalcLine[]; after: CalcLine[];
}

const text = (v: unknown) => (v == null ? '' : String(v));
const linesOf = (v: unknown): CalcLine[] => (Array.isArray(v) ? v : []).map((x: Record<string, unknown>) => ({
  word: text(x.word), note: text(x.note), base: x.base == null ? null : text(x.base),
  rate: x.rate == null ? null : text(x.rate), amount: text(x.amount),
}));

/** Die Vorschau einer Person lesen – nur, was die Oberfläche zeigt. */
function calcOf(slip: Record<string, unknown>): Calc {
  return {
    gross: text(slip.gross), deductions: text(slip.total_deductions), net: text(slip.net), payout: text(slip.payout),
    warnings: Array.isArray(slip.warnings) ? slip.warnings.map(text) : [],
    earnings: linesOf(slip.earnings), deducted: linesOf(slip.deductions), after: linesOf(slip.after_net),
  };
}

/** **Die Zeilen einer Abrechnung** – Lohnart, Basis × Satz, Betrag; wie auf dem Papier. */
function CalcLines({ title, lines, sign }: { title: string; lines: CalcLine[]; sign?: string }) {
  if (!lines.length) return null;
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <span className="ix-micro">{title}</span>
      {lines.map((l, i) => (
        <LedgerRow key={i} ident={l.note ? `${l.word} · ${l.note}` : l.word}
          meta={l.base != null ? `${formatAmount(l.base)}${l.rate != null ? ` × ${l.rate} %` : ''}` : undefined}
          amount={<Amount value={l.amount} sign={sign} weight={500} />} />
      ))}
    </div>
  );
}

function PersonState({ p }: { p: PayRunPerson }) {
  if (p.halts.length) return <Pill tone="danger" label="Hält an" />;
  if (p.released && p.changed) return <Pill tone="pending" label="Geändert" tip="Freigegeben, aber die Rechnung ist heute anders – neu freigeben." />;
  if (p.released) return <SlipState state={p.released.state} />;
  return <Pill tone="neutral" label="Vorschau" />;
}

/** **Eine Person im Lauf** – Zeile mit den Summen, darunter Halt, Hinweise und auf Wunsch die Zeilen. */
function PersonRun({ p }: { p: PayRunPerson }) {
  const [open, setOpen] = useState(false);
  const c = p.slip ? calcOf(p.slip) : null;
  return (
    <div style={{ display: 'grid', gap: 6, minWidth: 0 }}>
      <FactLine title={<span style={{ display: 'inline-flex', gap: 8, alignItems: 'baseline', minWidth: 0 }}>
          <ObjId value={p.object_id} /><span style={{ color: 'var(--fg-1)' }}>{p.name}</span></span>}
        state={<PersonState p={p} />}
        value={c ? <span style={{ color: 'var(--fg-3)', fontSize: 12.5 }}>
          Brutto {formatAmount(c.gross)} · Abzüge {formatAmount(c.deductions)} · Netto {formatAmount(c.net)}</span> : undefined}
        actions={c ? <>
          <Steady><ActionButton icon={open ? ChevronUp : ChevronDown} label={open ? 'Zeilen zu' : 'Zeilen zeigen'}
            onClick={() => setOpen(!open)} /></Steady>
          <Amount value={c.payout} currency="CHF" tip="Auszahlung" />
        </> : undefined} />
      {p.halts.map((h) => <ErrorText key={h} msg={h} />)}
      {c?.warnings.map((w) => <Quiet key={w}><span style={{ color: 'var(--warning)' }}>{w}</span></Quiet>)}
      {p.released?.document != null && (
        <div><DocLink nr={p.released.document} label={`Lohnabrechnung ${monthTitle(p.released.month)}`} /></div>
      )}
      {open && c && (
        <div style={{ display: 'grid', gap: 12, padding: '8px 0 4px 16px', borderLeft: '1px solid var(--border-1)' }}>
          <CalcLines title="Lohn" lines={c.earnings} />
          <CalcLines title="Abzüge" lines={c.deducted} sign="−" />
          <CalcLines title="Nach dem Netto" lines={c.after} />
        </div>
      )}
    </div>
  );
}

/** Wer jetzt freigegeben werden kann: gerechnet, nicht angehalten, neu oder geändert. */
const releasable = (run: PayRunView) => run.people.filter((p) => p.checksum && !p.halts.length && (!p.released || p.changed));

/** **Freigeben** – mit den Prüfsummen der Vorschau; eine Abweisung steht hier, die Vorschau lädt neu. */
function Release({ run, company }: { run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const { busy, error, run: act } = useAction();
  const todo = releasable(run);
  const go = () => act(async () => {
    const people = Object.fromEntries(todo.map((p) => [p.object_id, p.checksum ?? '']));
    qc.setQueryData(qk.payRun(company, run.month), await api.releasePayRun(company, run.month, people));
  }, () => { void qc.invalidateQueries({ queryKey: qk.payRun(company, run.month) }); });
  if (!todo.length && !error) return null;
  const why = run.release_problem ?? undefined;
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <div><span data-tip={why ?? `Je Person ein Papier – ${todo.length} ${todo.length === 1 ? 'Abrechnung' : 'Abrechnungen'}.`}
        style={{ display: 'inline-flex' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !!why || !todo.length} onClick={go}>
          <Check size={15} />{todo.some((p) => p.released) ? 'Neu freigeben' : 'Freigeben'}
        </button>
      </span></div>
      {why && <Quiet>{why}</Quiet>}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** **Zahlungsdatei und bezahlt** – die Datei ist ein Dokument; bezahlt meldet der Admin mit dem Tag. */
function PayFile({ run, company }: { run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const make = useAction();
  const paid = useAction();
  const [on, setOn] = useState(today());
  const open = run.people.some((p) => p.released?.state === 'released' && Number(p.released.payout) > 0);
  const f = run.file;
  if (!f && !open) return null;
  return (
    <Sect title="Zahlungsdatei" info={`pain.001 zum Hochladen im E-Banking – Ausführung ${day(run.execution)}, Zahltag ${day(run.payday)}.`}>
      {f && (
        <LedgerRow ident={<DocLink nr={f.document} label={`Zahlungsdatei ${f.msg_id}`} />}
          meta={`erstellt ${day(f.created)}`}
          date={f.paid ? <Pill tone="done" label="Bezahlt" /> : <Pill tone="pending" label="Offen" />}
          amount={f.paid ? day(f.paid) : ''} />
      )}
      {open && (
        <div><button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={make.busy}
          data-tip={f ? 'Neu Freigegebenes dazu – die neue Datei löst die bisherige ab.' : undefined}
          onClick={() => make.run(() => api.payFile(company, run.month))}>
          <FileDown size={15} />{f ? 'Neue Zahlungsdatei' : 'Zahlungsdatei erstellen'}</button></div>
      )}
      {make.error && <ErrorText msg={make.error} />}
      {f && !f.paid && (
        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ width: 160, maxWidth: '100%' }}>
            <DayField name="day" label="Ausgeführt am" value={on} onChange={setOn} max={today()} required />
          </div>
          <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={paid.busy || !on}
            style={{ marginBottom: 6 }} onClick={() => paid.run(async () => {
              qc.setQueryData(qk.payRun(company, run.month), await api.payPaid(company, run.month, on));
            })}>
            <Receipt size={15} />Als bezahlt markieren</button>
        </div>
      )}
      {paid.error && <ErrorText msg={paid.error} />}
    </Sect>
  );
}

function RunBody({ run, company }: { run: PayRunView; company: number }) {
  return (
    <>
      <Quiet>Zahltag {day(run.payday)} · Ausführung {day(run.execution)}</Quiet>
      {run.people.length
        ? <div style={{ display: 'grid', gap: 14 }}>{run.people.map((p) => <PersonRun key={p.object_id} p={p} />)}</div>
        : <Quiet>Niemand mit Lohnvertrag in diesem Monat.</Quiet>}
      <Release run={run} company={company} />
      <PayFile run={run} company={company} />
    </>
  );
}

export function PayRun({ company, todo }: { company: number; todo?: TodoItem[] }) {
  const [month, setMonth] = useState(() => today().slice(0, 7));
  const run = useQuery({
    queryKey: qk.payRun(company, month),
    queryFn: ({ signal }) => api.payRun(company, month, { signal }),
    meta: { what: 'Lohnlauf' },
  });
  return (
    <Card title="Lohnlauf" anchor="lohn" jump="Lohnlauf" wide extra={todo?.length ? <TodoChip items={todo} /> : undefined}
      info="Je Monat die Abrechnungen aller Personen mit Lohnvertrag – erst als Vorschau, dann freigegeben als Papier mit dem Schloss der Person, danach Zahlungsdatei und bezahlt.">
      <div style={{ width: 220, maxWidth: '100%' }}>
        <SelectField name="month" label="Monat" value={month} onChange={setMonth} options={monthChoices(today().slice(0, 7))} />
      </div>
      {run.data
        ? <RunBody run={run.data} company={company} />
        : run.error
          ? <ErrorText msg={rejection(run.error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
          : <Skeleton lines={4} label="Lohnlauf wird geladen" />}
      {HR}
      <PayQst company={company} month={month} />
    </Card>
  );
}

/** **Die Lohnzahlungen** der Gesellschaft je Monat – Zahl, Zahltag, Stand, Summe der Auszahlungen. */
export function PayPayments({ company }: { company: number }) {
  const { data } = useQuery({
    queryKey: qk.payPayments(company),
    queryFn: ({ signal }) => api.payPayments(company, { signal }),
    meta: { what: 'Lohnzahlungen' },
  });
  return (
    <Card title="Lohnzahlungen" jump="Lohnzahlungen" info="Je Monat die freigegebenen Auszahlungen – in Datei, bezahlt.">
      {!data ? <Skeleton lines={2} label="Lohnzahlungen werden geladen" />
        : data.months.length ? (
          <div style={{ display: 'grid', gap: 8 }}>
            {data.months.map((m) => (
              <LedgerRow key={m.month} ident={monthTitle(m.month)}
                meta={`${m.count} ${m.count === 1 ? 'Person' : 'Personen'} · Zahltag ${day(m.payday)}`}
                date={<SlipState state={m.state} />} amount={<Amount value={m.payout} currency="CHF" />} />
            ))}
          </div>
        ) : <Quiet>Noch keine Lohnzahlung.</Quiet>}
    </Card>
  );
}
