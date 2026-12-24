'use client';

/**
 * ►►► **Der Lohnlauf an der eigenen Gesellschaft** – nur der Admin (Lohn-Bauplan §11, Durchlauf 2a). ◄◄◄
 *
 * Monat wählen → die **Vorschau** vom Server (`GET …/runs/{JJJJ-MM}`, speichert nichts): je Person
 * Brutto, Abzüge, Netto und Auszahlung – oder die Sätze, warum sie anhält. **Freigeben** schickt je
 * Person die Prüfsumme, die man gesehen hat; hat sich inzwischen etwas geändert (409 `stale` ·
 * `halt` · `filed` · `later` · `order`), steht der Satz an der Stelle und die Vorschau lädt neu. Wer noch
 * nicht mitgehen kann (`early`: Zahltag, Vormonat fehlt), bleibt zurück, die übrigen gehen durch. Danach je Person
 * die **Lohnabrechnung** als Dokument, die **Zahlungsdatei** (pain.001: herunterladen, bei der Bank hochladen) und
 * ab ihrem Ausführungstag **bezahlt** – je Datei. Eine Person steht im Monat zweimal da, wenn zur bezahlten
 * Schlussabrechnung ein **Nachlauf** kommt (`kind = late`, nur der Unterschied). Darunter Quellensteuer (Tarifdatei je Kanton und Jahr als Pflichtfeld
 * `company.qst_tariff`, Abrechnung je Periode) und das AHV-Akonto. Nichts wird hier gerechnet –
 * jede Zahl kommt vom Server (`services/payroll_view`). Unter den Zeilen einer Person der Block
 * «Zeit (Vormonat)» (`pay-time.TimeBlock`, Durchlauf 2b); hält sie an, stehen alle Sätze da.
 */
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Banknote, Check, CheckCheck, ChevronDown, ChevronUp, Download, FileDown, Receipt, UserCheck, Users } from 'lucide-react';
import { Card, SectionSep, TileRow, TileStack, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField, Field, SelectField } from '@/components/form/field';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { formatAmount } from '@/lib/utils';
import { day, monthTitle, today } from '@/lib/when';
import type { PayRunFile, PayRunPerson, PayRunView, TodoItem } from '@/types';
import { Pill, Sect } from '../time/time-ui';
import { PayQst } from './pay-qst';
import { SlipState } from './pay-slips';
import { DocLink, FactLine, SLIP_KIND, monthChoices, rejection } from './pay-ui';
import { TimeBlock } from './pay-time';
import { PayChecker, PayOrder } from './pay-second';
import { SEP } from '@/lib/words';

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
        <LedgerRow key={i} ident={l.note ? `${l.word}${SEP}${l.note}` : l.word}
          meta={l.base != null ? `${formatAmount(l.base)}${l.rate != null ? ` × ${l.rate} %` : ''}` : undefined}
          // Ein Abzug mit Minus kommt zurück (Nachlauf) – er steht als Plus da, nie mit zwei Vorzeichen.
          amount={sign && Number(l.amount) < 0 ? <Amount value={-Number(l.amount)} weight={500} />
            : <Amount value={l.amount} sign={sign} weight={500} />} />
      ))}
    </div>
  );
}

/** Die Schlussabrechnung einer Person (`slip.final`: Austrittstag, wer kündigte, Zahltag) – sonst null. */
function finalOf(p: PayRunPerson): { exit_day: string; payday: string } | null {
  const f = p.slip?.final as Record<string, unknown> | null | undefined;
  return f && typeof f.payday === 'string' ? { exit_day: String(f.exit_day ?? ''), payday: f.payday } : null;
}

function PersonState({ p }: { p: PayRunPerson }) {
  const final = finalOf(p);
  if (p.halts.length) return <Pill tone="danger" label="Hält an" />;
  if (p.released && p.changed) return <Pill tone="pending" label="Geändert" tip="Freigegeben, aber die Rechnung ist heute anders – neu freigeben." />;
  if (p.released) return <SlipState state={p.released.state} />;
  if (p.kind === 'late') return <Pill tone="neutral" label="Vorschau"
    tip="Der Unterschied zu dem, was beim Austritt schon abgerechnet ist – freigeben und mit eigener Zahlungsdatei auszahlen." />;
  if (final) return <Pill tone="neutral" label="Vorschau" tip={`Austritt am ${day(final.exit_day)} – eigene Zahlungsdatei.`} />;
  return <Pill tone="neutral" label="Vorschau" />;
}

/** **Von Hand geregelt** – ein Nachlauf, den das ERP nie auszahlt (`settle`: genau dieser Unterschied), mit Grund. */
function SettleLate({ p, digest, company, month }: { p: PayRunPerson; digest: string; company: number; month: string }) {
  const qc = useQueryClient();
  const { busy, error, run: act } = useAction();
  const [reason, setReason] = useState<string | null>(null);
  if (reason === null) {
    return <div><ActionButton icon={CheckCheck} label="Von Hand geregelt" onClick={() => setReason('')} /></div>;
  }
  const go = () => act(async () => {
    qc.setQueryData(qk.payRun(company, month), await api.settleLate(company, month, p.object_id, digest, reason.trim()));
  }, () => { void qc.invalidateQueries({ queryKey: qk.payRun(company, month) }); });
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <Field name="reason" label="Wie ist es geregelt?" required maxLength={300} value={reason} onChange={setReason}
        info="Gilt für genau diesen Unterschied – ändert er sich, ist der Nachlauf wieder offen. Abrechnungen und Lohnausweis bleiben, wie sie sind." />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()} onClick={go}><CheckCheck size={15} />Von Hand geregelt</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason(null)}>Abbrechen</button>
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** **Eine Person im Lauf** – Zeile mit den Summen, darunter Halt, Hinweise und auf Wunsch die Zeilen. */
function PersonRun({ p, company, month }: { p: PayRunPerson; company: number; month: string }) {
  const [open, setOpen] = useState(false);
  const c = p.slip ? calcOf(p.slip) : null;
  return (
    <div style={{ display: 'grid', gap: 6, minWidth: 0 }}>
      <FactLine title={<span style={{ display: 'inline-flex', gap: 8, alignItems: 'baseline', minWidth: 0 }}>
          <ObjId value={p.object_id} /><span style={{ color: 'var(--fg-1)' }}>{p.name}{p.kind !== 'regular' && `${SEP}${SLIP_KIND[p.kind]}`}</span></span>}
        state={<PersonState p={p} />}
        value={c ? <span style={{ color: 'var(--fg-3)', fontSize: 12.5 }}>
          Brutto {formatAmount(c.gross)}{SEP}Abzüge {formatAmount(c.deductions)}{SEP}Netto {formatAmount(c.net)}</span> : undefined}
        actions={c ? <>
          <Steady><ActionButton icon={open ? ChevronUp : ChevronDown} label={open ? 'Zeilen zu' : 'Zeilen zeigen'}
            onClick={() => setOpen(!open)} /></Steady>
          <Amount value={c.payout} currency="CHF" tip="Auszahlung" />
        </> : undefined} />
      {p.halts.map((h, i) => <ErrorText key={i} msg={h} />)}
      {p.settle && <SettleLate p={p} digest={p.settle} company={company} month={month} />}
      {p.early && <Quiet>{p.early}</Quiet>}
      {p.drift && <Quiet><span style={{ color: 'var(--warning)' }}>{p.drift}</span></Quiet>}
      {c?.warnings.map((w) => <Quiet key={w}><span style={{ color: 'var(--warning)' }}>{w}</span></Quiet>)}
      {p.released?.document != null && (
        <div><DocLink nr={p.released.document} label={`${SLIP_KIND[p.kind]} ${monthTitle(p.released.month)}`} /></div>
      )}
      {open && c && (
        <div style={{ display: 'grid', gap: 12, padding: '8px 0 4px 16px', borderLeft: '1px solid var(--border-1)' }}>
          <CalcLines title="Lohn" lines={c.earnings} />
          <CalcLines title="Abzüge" lines={c.deducted} sign="−" />
          <CalcLines title="Nach dem Netto" lines={c.after} />
          <TimeBlock block={p.slip?.time} />
        </div>
      )}
    </div>
  );
}

/** Wer freizugeben ist: gerechnet, nicht angehalten, neu oder geändert – nie, was schon in einer
 *  Zahlungsdatei steht. */
const candidates = (run: PayRunView) => run.people.filter((p) => p.checksum && !p.halts.length
  && (!p.released || (p.changed && p.released.state === 'released')));
/** Davon jetzt: wer noch nicht mitgehen kann (`early`), bleibt zurück, die übrigen gehen durch; Schlussabrechnung
 *  und Nachlauf gehen auch, solange der Monat sonst noch nicht freigebbar ist. */
const releasable = (run: PayRunView) => candidates(run).filter((p) => !p.early && (p.kind !== 'regular' || !run.release_problem));

/** **Freigeben** – mit den Prüfsummen der Vorschau; eine Abweisung steht hier, die Vorschau lädt neu. */
function Release({ run, company }: { run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const { busy, error, run: act } = useAction();
  const todo = releasable(run);
  const go = () => act(async () => {
    const people = Object.fromEntries(todo.map((p) => [p.object_id, p.checksum ?? '']));
    qc.setQueryData(qk.payRun(company, run.month), await api.releasePayRun(company, run.month, people));
  }, () => { void qc.invalidateQueries({ queryKey: qk.payRun(company, run.month) }); });
  const waiting = candidates(run);
  if (!waiting.length && !error) return null;
  // Warum eine Person zurückbleibt, steht schon bei ihr – hier nur, was den ganzen Monat aufhält.
  const whole = todo.length ? null : run.release_problem;
  const why = todo.length ? undefined : (whole ?? waiting.find((p) => p.early)?.early ?? undefined);
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <div><span data-tip={why ?? `Je Person ein Papier – ${todo.length} ${todo.length === 1 ? 'Abrechnung' : 'Abrechnungen'}.`}
        style={{ display: 'inline-flex' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !!why || !todo.length} onClick={go}>
          <Check size={15} />{todo.some((p) => p.released) ? 'Neu freigeben' : 'Freigeben'}
        </button>
      </span></div>
      {whole && <Quiet>{whole}</Quiet>}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** **Als bezahlt markieren** – genau diese Datei (`msg_id`), nie vor ihrem Ausführungstag. */
function MarkPaid({ f, run, company }: { f: PayRunFile; run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const { busy, error, run: act } = useAction();
  const [on, setOn] = useState(today());
  if (today() < f.execution) {
    return <Quiet>Die Bank zahlt am {day(f.execution)} – ab dann lässt sich die Datei als bezahlt markieren.</Quiet>;
  }
  const go = () => act(async () => {
    qc.setQueryData(qk.payRun(company, run.month), await api.payPaid(company, run.month, on, f.msg_id));
  }, () => { void qc.invalidateQueries({ queryKey: qk.payRun(company, run.month) }); });
  return (
    <>
      <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap' }}>
        <div style={{ width: 160, maxWidth: '100%' }}>
          <DayField name="day" label="Ausgeführt am" value={on} onChange={setOn} min={f.execution} max={today()} required />
        </div>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy || !on}
          data-tip={`Die Bank hat die Datei ${f.msg_id} ausgeführt.`} style={{ marginBottom: 6 }} onClick={go}>
          <Receipt size={15} />Als bezahlt markieren</button>
      </div>
      {error && <ErrorText msg={error} />}
    </>
  );
}

/** Eine Zahlungsdatei des Monats – das Dokument, wann erstellt, ob bezahlt; solange sie offen ist, was zu tun ist. */
function FileRow({ f, run, company }: { f: PayRunFile; run: PayRunView; company: number }) {
  return (
    <div style={{ display: 'grid', gap: 10, minWidth: 0 }}>
      <FactLine title={<DocLink nr={f.document} label={f.msg_id} />}
        state={f.paid ? <Pill tone="done" label="Bezahlt" /> : <Pill tone="pending" label="Offen" />}
        value={<span style={{ color: 'var(--fg-3)', fontSize: 12.5 }}>
          {f.final ? `Austritt${SEP}` : ''}erstellt {day(f.created)}{SEP}{f.paid ? `bezahlt ${day(f.paid)}` : `Ausführung ${day(f.execution)}`}
          {f.journal_no != null ? `${SEP}Journal ${f.journal_no}` : ''}</span>} />
      {!f.paid && (
        <>
          {f.url && (
            <div><a className="erp-actbtn erp-actbtn-primary" href={assetUrl(f.url)} download={`${f.msg_id}.xml`} target="_blank" rel="noreferrer">
              <Download size={15} />Herunterladen</a></div>
          )}
          <Quiet>Herunterladen, im E-Banking der Bank hochladen und dort freigeben – erst dann fliesst Geld.</Quiet>
          <MarkPaid f={f} run={run} company={company} />
        </>
      )}
    </div>
  );
}

/** **Zahlungsdateien und bezahlt** – jede Datei eines Monats bleibt (eine Abrechnung steht in genau
 *  einer). Eine Abweisung (409 `stale`: eine Abrechnung rechnet inzwischen anders) steht am Knopf, die
 *  Vorschau lädt neu. */
function PayFile({ run, company }: { run: PayRunView; company: number }) {
  const qc = useQueryClient();
  const make = useAction();
  const reload = () => { void qc.invalidateQueries({ queryKey: qk.payRun(company, run.month) }); };
  const unfiled = run.people.filter((p) => p.released?.state === 'released' && Number(p.released.payout) > 0);
  const open = unfiled.length > 0;
  const leaving = unfiled.some((p) => p.kind !== 'regular' && !p.halts.length);
  const files = run.files ?? [];
  if (!files.length && !open) return null;
  return (
    <Sect title="Zahlungsdatei" info={`pain.001 zum Hochladen im E-Banking – Ausführung ${day(run.execution)}, Zahltag ${day(run.payday)}.`}>
      {files.length > 0 && <div style={{ display: 'grid', gap: 18 }}>{files.map((x) => <FileRow key={x.msg_id} f={x} run={run} company={company} />)}</div>}
      {open && <PayOrder run={run} company={company} />}
      {open && (
        <div><button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={make.busy || !!run.file_problem}
          data-tip={run.file_problem ?? (leaving ? 'Schlussabrechnungen und Nachläufe kommen in eine eigene Datei, ausgeführt heute – die übrigen danach.'
            : files.length ? 'Nur die Abrechnungen, die noch in keiner Datei stehen – die bisherigen Dateien bleiben.' : undefined)}
          onClick={() => make.run(() => api.payFile(company, run.month), reload)}>
          <FileDown size={15} />{leaving ? 'Zahlungsdatei Austritt' : files.length ? 'Weitere Zahlungsdatei' : 'Zahlungsdatei erstellen'}</button></div>
      )}
      {run.left_out?.map((why) => <ErrorText key={why} msg={why} />)}
      {make.error && <ErrorText msg={make.error} />}
    </Sect>
  );
}

function RunBody({ run, company }: { run: PayRunView; company: number }) {
  return (
    <>
      <Quiet>Zahltag {day(run.payday)}{SEP}Ausführung {day(run.execution)}
        {run.journal_no.length > 0 && <>{SEP}Journal {run.journal_no.join(', ')}</>}</Quiet>
      {run.people.length
        ? <div style={{ display: 'grid', gap: 14 }}>{run.people.map((p) => <PersonRun key={`${p.object_id}:${p.kind}:${p.released?.id ?? 0}`} p={p} company={company} month={run.month} />)}</div>
        : <Quiet>Niemand mit Lohnvertrag in diesem Monat.</Quiet>}
      <Release run={run} company={company} />
      {run.file_problem && !run.order && <GateLock sentence={run.file_problem} />}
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
    <>
      <SectionSep label="Lohn" icon={Banknote} jump />
      <TileRow cols="8-4">
        <Card title="Lohnlauf" icon={Users} anchor="lohn" wide extra={todo?.length ? <TodoChip items={todo} /> : undefined}
          info="Je Monat die Abrechnungen aller Personen mit Lohnvertrag – erst als Vorschau, dann freigegeben als Papier mit dem Schloss der Person, danach Zahlungsdatei und bezahlt.">
          <div style={{ width: 220, maxWidth: '100%' }}>
            <SelectField name="month" label="Monat" value={month} onChange={setMonth} options={monthChoices(today().slice(0, 7))} />
          </div>
          {run.data
            ? <RunBody run={run.data} company={company} />
            : run.error
              ? <ErrorText msg={rejection(run.error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
              : <Skeleton lines={4} label="Lohnlauf wird geladen" />}
        </Card>
        <TileStack>
          <PayPayments company={company} />
          {run.data && <Card title="Zweite Person" icon={UserCheck} info="Wer jede Zahlungsdatei als zweite Person freigibt – mit der Unterschrift auf dem Zahlungsauftrag. Niemand hinterlegt: die Datei entsteht allein.">
            <PayChecker run={run.data} company={company} /></Card>}
        </TileStack>
      </TileRow>
      {run.data && <PayQst company={company} run={run.data} />}
    </>
  );
}

/** **Die Lohnzahlungen** der Gesellschaft je Monat – Zahl, Zahltag, Stand, Summe der Auszahlungen. */
function PayPayments({ company }: { company: number }) {
  const { data } = useQuery({
    queryKey: qk.payPayments(company),
    queryFn: ({ signal }) => api.payPayments(company, { signal }),
    meta: { what: 'Lohnzahlungen' },
  });
  return (
    <Card title="Lohnzahlungen" icon={Receipt} info="Je Monat die freigegebenen Auszahlungen – in Datei, bezahlt.">
      {!data ? <Skeleton lines={2} label="Lohnzahlungen werden geladen" />
        : data.months.length ? (
          <div style={{ display: 'grid', gap: 8 }}>
            {data.months.map((m) => (
              <div key={m.month} className="erp-cell">
                <div style={{ flex: 1 }}><b>{monthTitle(m.month)}</b>
                  <small>{m.count} {m.count === 1 ? 'Person' : 'Personen'}{SEP}Zahltag {day(m.payday)}</small></div>
                <div style={{ display: 'grid', justifyItems: 'end', gap: 4 }}><Amount value={m.payout} currency="CHF" /><SlipState state={m.state} /></div>
              </div>
            ))}
          </div>
        ) : <Quiet>Noch keine Lohnzahlung.</Quiet>}
    </Card>
  );
}
