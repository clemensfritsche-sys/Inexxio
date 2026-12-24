'use client';

/**
 * ►►► **Lohn-Sätze einer eigenen Gesellschaft** – nur der Admin (Lohn-Bauplan §6.4). ◄◄◄
 *
 * Die Sätze der Gesellschaft (Verwaltungskosten, UVG, FAK, Normalarbeitszeit, Nummern der Kassen …) gelten **je Stichtag**:
 * ein neuer Satz ist immer der **ganze** Satz ab dem 1. eines Monats, nie eine einzelne Zahl
 * (`pay_rates`, append-only). Die Felder und ihre Beschreibungen kommen aus dem Backend
 * (`lib/pay-schema.RATE_FIELDS`) – der Hover am Feld ist der Satz von dort, mit Quelle und Bereich.
 * Hier stehen nur die Beschriftungen, getippt gegen die generierten Schlüssel.
 */
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarDays, Check, Landmark, Plus, SlidersHorizontal, X } from 'lucide-react';
import { Card, TileRow, TodoChip } from '@/components/erp/detail-frame';
import { Row } from '@/components/erp/fields';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField, Field, SelectField } from '@/components/form/field';
import { ValidFrom } from '@/components/form/valid-from';
import { api } from '@/lib/api';
import { QST_CANTON_FIELDS, RATE_FIELDS } from '@/lib/pay-schema';
import { qk } from '@/lib/queries';
import { formatAmount } from '@/lib/utils';
import { NOTHING, day as dayText, monthFirst, nextMonthFirst, today } from '@/lib/when';
import { CANTONS, FEDERAL_RATES } from '@/lib/vocab';
import type { Rates, RatesView, TodoItem } from '@/types';
import { IconButton, Pill, QuietButton, Sect, hours, parseHm } from '../time/time-ui';
import { NO_ERROR, type Rejection, YesNo, rejection } from './pay-ui';
import { SEP } from '@/lib/words';

type AnyKey = (typeof RATE_FIELDS)[number]['key'];
/** Die Quellensteuer ist eine Liste je Kanton – sie hat ihr eigenes Feld (`QstList`). */
type RateKey = Exclude<AnyKey, 'qst'>;
type RateField = (typeof RATE_FIELDS)[number];
const SCALAR = RATE_FIELDS.filter((f): f is Extract<RateField, { key: RateKey }> => f.key !== 'qst');

const LABEL: Record<AnyKey, string> = {
  normal_weekly_minutes: 'Normalarbeitszeit bei 100 % (h/Woche)',
  admin_cost_pct: 'Verwaltungskosten % der AHV-Beiträge',
  fak_pct: 'FAK-Beitrag %', uvg_bu_pct: 'UVG Berufsunfall %', uvg_nbu_pct: 'UVG Nichtberufsunfall %',
  uvg_nbu_pct_female: 'UVG Nichtberufsunfall Frauen %',
  allowance_child: 'Kinderzulage je Monat', allowance_education: 'Ausbildungszulage je Monat',
  ahv_akonto_monthly: 'AHV-Akonto monatlich',
  ahv_account_number: 'Abrechnungsnummer Ausgleichskasse', suva_customer_number: 'Kundennummer Suva',
  pk_contract_number: 'Vertragsnummer Pensionskasse', ahv_fund_name: 'Name der Ausgleichskasse',
  fak_fund_name: 'Name der Familienausgleichskasse', pk_name: 'Name der Pensionskasse', qst: 'Quellensteuer je Kanton',
  expense_rules_approved_on: 'Spesenreglement genehmigt am', expense_rules_document_id: 'Genehmigung (Dokument)',
};

/** In Abschnitten – wie auf den Verfügungen der Kassen. */
const GROUPS: { title: string; keys: RateKey[] }[] = [
  { title: 'Arbeitszeit', keys: ['normal_weekly_minutes'] },
  { title: 'Ausgleichskasse', keys: ['admin_cost_pct', 'ahv_akonto_monthly', 'ahv_account_number', 'ahv_fund_name'] },
  { title: 'Unfall (UVG)', keys: ['uvg_bu_pct', 'uvg_nbu_pct', 'uvg_nbu_pct_female', 'suva_customer_number'] },
  { title: 'Familienzulagen', keys: ['fak_pct', 'allowance_child', 'allowance_education', 'fak_fund_name'] },
  { title: 'Pensionskasse und Spesen', keys: ['pk_name', 'pk_contract_number',
    'expense_rules_approved_on', 'expense_rules_document_id'] },
];

const FIELD_QST = RATE_FIELDS.find((f) => f.key === 'qst')!;
const FIELD = Object.fromEntries(SCALAR.map((f) => [f.key, f])) as Record<RateKey, RateField>;
const isChf = (k: RateKey) => /^allowance_(child|education)$|^ahv_akonto_monthly$/.test(k);

/** Ein Wert, wie er in der Zeile steht. */
function shown(k: RateKey, v: unknown): string {
  if (v == null || v === '') return NOTHING;
  const f = FIELD[k];
  if (k === 'normal_weekly_minutes') return `${hours(Number(v))} h`;
  if (f.type === 'boolean') return v ? 'Ja' : 'Nein';
  if (f.type === 'date') return dayText(String(v));
  if (isChf(k)) return formatAmount(String(v));
  if (f.type === 'number') return `${formatAmount(String(v), String(v).split('.')[1]?.length > 2 ? 3 : 2)} %`;
  return String(v);
}

type Draft = Record<RateKey, string | boolean | null>;

function draftOf(r: Record<string, unknown> | null | undefined): Draft {
  return Object.fromEntries(SCALAR.map((f) => {
    const v = r?.[f.key];
    if (f.type === 'boolean') return [f.key, v == null ? null : !!v];
    if (f.key === 'normal_weekly_minutes') return [f.key, v == null ? '' : hours(Number(v))];
    return [f.key, v == null ? '' : String(v)];
  })) as Draft;
}

function payload(d: Draft, qst: QstDraft[]): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  if (qst.length) out.qst = qst.map(qstPayload);
  for (const f of SCALAR) {
    const v = d[f.key];
    if (f.type === 'boolean') { if (v != null) out[f.key] = v; continue; }
    const s = typeof v === 'string' ? v.trim() : '';
    if (!s) continue;
    out[f.key] = f.key === 'normal_weekly_minutes' ? parseHm(s) ?? s : s;
  }
  return out;
}

// ─── Quellensteuer je Kanton ─────────────────────────────────────────────────────────

type QstKey = (typeof QST_CANTON_FIELDS)[number]['key'];
type QstDraft = Record<QstKey, string>;
type QstField = (typeof QST_CANTON_FIELDS)[number];
const QST = Object.fromEntries(QST_CANTON_FIELDS.map((f) => [f.key, f])) as
  { [K in QstKey]: Extract<QstField, { key: K }> };
const PERIOD_WORD: Record<string, string> = { monthly: 'monatlich', quarterly: 'vierteljährlich' };
const CANTON_OPTIONS = [{ value: '', label: 'Kanton wählen' },
  ...CANTONS.map((c) => ({ value: c.code, label: `${c.code} – ${c.name}` }))];
const PERIOD_OPTIONS = QST.period.enum.map((p) => ({ value: p, label: PERIOD_WORD[p] ?? p }));

function qstDraftOf(r: unknown): QstDraft[] {
  if (!Array.isArray(r)) return [];
  return r.map((x: Record<string, unknown>) => ({
    canton: String(x.canton ?? ''), debtor_number: String(x.debtor_number ?? ''),
    period: String(x.period ?? 'quarterly'), deadline_days: x.deadline_days == null ? '' : String(x.deadline_days),
  }));
}

function qstPayload(q: QstDraft): Record<string, unknown> {
  return { canton: q.canton, debtor_number: q.debtor_number.trim() || null, period: q.period,
    deadline_days: q.deadline_days.trim() ? Number(q.deadline_days) : q.deadline_days };
}

/** Ein Kanton als Zeile, wie er dasteht. */
function qstText(r: Record<string, unknown>): string {
  const parts = [PERIOD_WORD[String(r.period)] ?? String(r.period), `Frist ${r.deadline_days} Tage`];
  if (r.debtor_number) parts.push(`Nr. ${r.debtor_number}`);
  return parts.join(SEP);
}

/** **Die Quellensteuer je Kanton** – eine Zeile je Kanton, mit dem abgerechnet wird. */
function QstList({ rows, onChange, error, errorAt }: {
  rows: QstDraft[]; onChange: (rows: QstDraft[]) => void; error?: string | null;
  /** Der Satz des Servers an einem Feld einer Zeile (`rates.qst.<i>.<feld>`). */
  errorAt: (i: number, k: QstKey) => string | null;
}) {
  const set = (i: number, k: QstKey, v: string) => onChange(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  return (
    <Sect title={LABEL.qst} info={FIELD_QST.description}>
      {rows.length === 0 && <Quiet>Kein Kanton – nötig, sobald jemand Quellensteuer zahlt.</Quiet>}
      {rows.map((r, i) => (
        <div key={i} style={{ display: 'grid', gap: 12, gridTemplateColumns: 'minmax(0, 1fr) auto', alignItems: 'start' }}>
          <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', alignItems: 'start' }}>
          <SelectField name={`qst.${i}.canton`} label="Kanton" info={QST.canton.description} required
            value={r.canton} onChange={(v) => set(i, 'canton', v)} options={CANTON_OPTIONS} error={errorAt(i, 'canton')} />
          <Field name={`qst.${i}.debtor_number`} label="Abrechnungsnummer" info={QST.debtor_number.description}
            value={r.debtor_number} onChange={(v) => set(i, 'debtor_number', v)} maxLength={QST.debtor_number.maxLength}
            error={errorAt(i, 'debtor_number')} />
          <SelectField name={`qst.${i}.period`} label="Periode" info={QST.period.description} required
            value={r.period} onChange={(v) => set(i, 'period', v)} options={PERIOD_OPTIONS} error={errorAt(i, 'period')} />
          <Field name={`qst.${i}.deadline_days`} label="Frist (Tage)" info={QST.deadline_days.description} required
            value={r.deadline_days} onChange={(v) => set(i, 'deadline_days', v)} decimals={0}
            error={errorAt(i, 'deadline_days')} />
          </div>
          <div style={{ paddingTop: 30 }}>
            <IconButton icon={X} label="Kanton entfernen" onClick={() => onChange(rows.filter((_, j) => j !== i))} />
          </div>
        </div>
      ))}
      <QuietButton icon={Plus} label="Kanton hinzufügen"
        onClick={() => onChange([...rows, { canton: '', debtor_number: '', period: 'quarterly', deadline_days: '15' }])} />
      {error && <ErrorText msg={error} />}
    </Sect>
  );
}


function NewRates({ base, onSave, onCancel }: {
  base: Record<string, unknown> | null | undefined;
  onSave: (validFrom: string, rates: Rates) => Promise<unknown>;
  onCancel?: () => void;
}) {
  // Die ersten Sätze gelten ab diesem Monat – sonst rechnet der erste Lohnlauf nicht; neue ab dem nächsten.
  const suggested = base ? nextMonthFirst() : monthFirst();
  const [from, setFrom] = useState(suggested);
  const [d, setD] = useState<Draft>(() => draftOf(base));
  const [qst, setQst] = useState<QstDraft[]>(() => qstDraftOf(base?.qst));
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const fe = (k: string) => err.fields[`rates.${k}`] ?? err.fields[k] ?? null;
  const set = (k: RateKey, v: string | boolean) => setD((x) => ({ ...x, [k]: v }));
  const save = async () => {
    const e = await onSave(from, payload(d, qst) as unknown as Rates);
    setErr(e ? rejection(e, 'Keine Verbindung – nicht gespeichert.') : NO_ERROR);
  };
  const atQst = (i: number, k: QstKey) => err.fields[`rates.qst.${i}.${k}`] ?? null;
  const known = new Set(['valid_from', 'qst', 'rates.qst', ...SCALAR.flatMap((f) => [f.key, `rates.${f.key}`]),
    ...qst.flatMap((_, i) => QST_CANTON_FIELDS.map((f) => `rates.qst.${i}.${f.key}`))]);
  // Der Server nennt das genaue Feld und das Feld oben («rates») – der Satz steht einmal, am genauen.
  const loose = Object.entries(err.fields).filter(([k]) => !known.has(k)
    && !Object.keys(err.fields).some((other) => other.startsWith(`${k}.`)));
  return (
    <div style={{ display: 'grid', gap: 18 }}>
      <div className="kt-grid2">
        <ValidFrom word="Gilt ab" required value={from} onChange={setFrom} fallback={suggested}
          error={err.fields.valid_from ?? null}
          info="Ein neuer Satz gilt immer ganz, ab dem 1. eines Monats – die bisherigen bleiben für ihre Monate." />
      </div>
      {GROUPS.map((g) => (
        <Sect key={g.title} title={g.title}>
          <div className="kt-grid2">
            {g.keys.map((k) => {
              const f = FIELD[k];
              if (f.type === 'boolean') {
                return <YesNo key={k} label={LABEL[k]} info={f.description} value={d[k] as boolean | null}
                  onChange={(v) => set(k, v)} error={fe(k)} />;
              }
              if (f.type === 'date') {
                return <DayField key={k} name={k} label={LABEL[k]} info={f.description} value={String(d[k] ?? '')}
                  onChange={(v) => set(k, v)} error={fe(k)} />;
              }
              return <Field key={k} name={k} label={LABEL[k]} info={f.description} value={String(d[k] ?? '')}
                required={f.required} onChange={(v) => set(k, v)} error={fe(k)}
                decimals={f.type === 'integer' && k !== 'normal_weekly_minutes' ? 0 : f.type === 'number' ? 3 : undefined} />;
            })}
          </div>
        </Sect>
      ))}
      <QstList rows={qst} onChange={setQst} error={fe('qst')} errorAt={atQst} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={save}>
          <Check size={15} />Sätze anlegen</button>
        {onCancel && <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onCancel}>Abbrechen</button>}
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
      {loose.map(([k, m]) => <ErrorText key={k} msg={m} />)}
    </div>
  );
}

function Current({ rates }: { rates: Record<string, unknown> }) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))', gap: '16px 32px' }}>
      {GROUPS.map((g) => (
        <div key={g.title} style={{ display: 'grid', gap: 6, alignContent: 'start' }}>
          <span className="ix-micro">{g.title}</span>
          {g.keys.map((k) => <Row key={k} k={LABEL[k]} v={shown(k, rates[k])} hint={FIELD[k].description} />)}
        </div>
      ))}
      <div style={{ display: 'grid', gap: 6, alignContent: 'start' }}>
        <span className="ix-micro">Quellensteuer</span>
        {Array.isArray(rates.qst) && rates.qst.length
          ? (rates.qst as Record<string, unknown>[]).map((r) => (
            <Row key={String(r.canton)} k={String(r.canton)} v={qstText(r)} hint={FIELD_QST.description} />))
          : <Row k="Kantone" v={NOTHING} hint={FIELD_QST.description} />}
      </div>
    </div>
  );
}

/** **Die Werte des Bundes** – fest im Code je Jahr (`domain/payroll_federal`), nur gelesen. Fehlt ein
 *  Jahr, ist es eine Aufgabe (`pay-federal:<Gesellschaft>:<Jahr>`, wie die Feiertage). */
function Federal({ todo }: { todo: TodoItem[] }) {
  const years = Object.keys(FEDERAL_RATES).sort();
  const missing = todo.filter((i) => i.key.startsWith('pay-federal:')).map((i) => i.key.split(':')[2]);
  const pct = (k: string) => k.endsWith('_pct');
  return (
    <Card title="Werte des Bundes" icon={Landmark} wide info={'AHV/IV/EO, ALV, Höchstlöhne, Mindestlohn der Familienzulagen, Freibetrag, '
      + 'geringfügiger Lohn und BVG-Schwelle stehen je Jahr fest im ERP (Merkblätter AHV/IV, BSV, UVV, BVV 2). '
      + 'Fehlt ein Jahr, hält der Lohnlauf an – eine Schnittstelle des Bundes dafür gibt es nicht.'}>
      {missing.map((y) => (
        <Quiet key={y}>Die Werte {y} (AHV/IV/EO, ALV, BVG, FAK) fehlen noch – sie kommen mit einer neuen Fassung des ERP.
          Ohne sie hält der Lohnlauf {y} an.</Quiet>
      ))}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))', gap: '16px 32px' }}>
        {years.map((y) => (
          <div key={y} style={{ display: 'grid', gap: 6, alignContent: 'start' }}>
            <span className="ix-micro">{y}</span>
            {FEDERAL_RATES[y].map(([k, word, v]) => (
              <Row key={k} k={word} v={pct(k) ? `${formatAmount(v)} %` : formatAmount(v)} />))}
          </div>
        ))}
      </div>
    </Card>
  );
}

export function PayRates({ company, todo = [] }: { company: number; todo?: TodoItem[] }) {
  const qc = useQueryClient();
  const { data, error } = useQuery({
    queryKey: qk.payRates(company),
    queryFn: ({ signal }) => api.payRates(company, { signal }),
    meta: { what: 'Lohn-Sätze' },
  });
  const [open, setOpen] = useState(false);
  const save = async (validFrom: string, rates: Rates): Promise<unknown> => {
    try {
      const v: RatesView = await api.addPayRates(company, { valid_from: validFrom, rates });
      qc.setQueryData(qk.payRates(company), v);
      setOpen(false);
      return null;
    } catch (e) {
      return e;
    }
  };
  const info = 'Die Sätze für den Lohnlauf – aus den Verfügungen von Ausgleichskasse, Suva, Familienausgleichskasse '
    + 'und Pensionskasse. Ein neuer Satz gilt ganz, ab dem 1. eines Monats.';
  if (!data) {
    return (
      <Card title="Lohn-Sätze" icon={SlidersHorizontal} anchor="lohn-saetze" info={info}>
        {error ? <ErrorText msg={rejection(error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
          : <Skeleton lines={5} label="Lohn-Sätze werden geladen" />}
      </Card>
    );
  }
  const now = today();
  const newest = data.rows[0]?.rates as Record<string, unknown> | undefined;
  // Neueste zuerst: gilt heute nichts, ist die letzte Zeile die nächste, die gilt.
  const planned = data.current ? undefined : data.rows[data.rows.length - 1];
  const rates = (
    <Card title="Lohn-Sätze" icon={SlidersHorizontal} anchor="lohn-saetze" info={info} wide
      extra={todo.length ? <TodoChip items={todo} /> : undefined}>
      {data.current ? <Current rates={data.current} />
        : planned ? <>
            <Quiet>Heute gelten noch keine Sätze – diese gelten ab {dayText(planned.valid_from)}. Für einen Monat davor rechnet kein Lohnlauf.</Quiet>
            <Current rates={planned.rates as Record<string, unknown>} /></>
          : <Quiet>Noch keine Sätze – ohne sie rechnet kein Lohnlauf.</Quiet>}
      {open
        ? <NewRates base={newest ?? data.current} onSave={save} onCancel={() => setOpen(false)} />
        : <QuietButton icon={Plus} label={data.rows.length ? 'Neue Sätze ab Stichtag' : 'Sätze anlegen'}
            onClick={() => setOpen(true)} tip="Beginnt mit den jüngsten Sätzen – geändert wird, was die neue Verfügung sagt." />}
    </Card>
  );
  return (
    <>
      {data.rows.length > 0 ? (
        <TileRow cols="8-4">
          {rates}
          <Card title="Stichtage" icon={CalendarDays} wide>
            <div style={{ display: 'grid', gap: 8 }}>
              {data.rows.map((r) => (
                <div key={r.id} className="erp-cell">
                  <div style={{ flex: 1 }}><b>ab {dayText(r.valid_from)}</b>{r.created_by && <small>erfasst von {r.created_by}</small>}</div>
                  {r.valid_from > now
                    ? <Pill tone="pending" label="Geplant" />
                    : r.id === data.rows.find((x) => x.valid_from <= now)?.id
                      ? <Pill tone="done" label="Aktuell" /> : <Pill tone="neutral" label="Abgelöst" />}
                </div>
              ))}
            </div>
          </Card>
        </TileRow>
      ) : rates}
      <Federal todo={todo} />
    </>
  );
}
