'use client';

/**
 * ►►► **Lohn-Sätze einer eigenen Gesellschaft** – nur der Admin (Lohn-Bauplan §6.4). ◄◄◄
 *
 * Die Sätze (AHV, ALV, UVG, FAK, Normalarbeitszeit, Nummern der Kassen …) gelten **je Stichtag**:
 * ein neuer Satz ist immer der **ganze** Satz ab dem 1. eines Monats, nie eine einzelne Zahl
 * (`pay_rates`, append-only). Die Felder und ihre Beschreibungen kommen aus dem Backend
 * (`lib/pay-schema.RATE_FIELDS`) – der Hover am Feld ist der Satz von dort, mit Quelle und Bereich.
 * Hier stehen nur die Beschriftungen, getippt gegen die generierten Schlüssel.
 */
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Plus } from 'lucide-react';
import { Card } from '@/components/erp/detail-frame';
import { Row } from '@/components/erp/fields';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { LedgerRow } from '@/components/erp/module-ui';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField, Field } from '@/components/form/field';
import { api } from '@/lib/api';
import { RATE_FIELDS } from '@/lib/pay-schema';
import { qk } from '@/lib/queries';
import { formatAmount } from '@/lib/utils';
import { NOTHING, day as dayText, today } from '@/lib/when';
import type { Rates, RatesView } from '@/types';
import { HR, Pill, QuietButton, Sect, hours, parseHm } from '../time/time-ui';
import { NO_ERROR, type Rejection, YesNo, rejection } from './pay-ui';

type RateKey = (typeof RATE_FIELDS)[number]['key'];
type RateField = (typeof RATE_FIELDS)[number];

const LABEL: Record<RateKey, string> = {
  normal_weekly_minutes: 'Normalarbeitszeit bei 100 % (h/Woche)',
  ahv_employee_pct: 'AHV/IV/EO Person %', ahv_employer_pct: 'AHV/IV/EO Firma %',
  admin_cost_pct: 'Verwaltungskosten % der AHV-Beiträge', admin_cost_tiered: 'Verwaltungskosten gestaffelt',
  alv_employee_pct: 'ALV Person %', alv_employer_pct: 'ALV Firma %', alv_ceiling_year: 'ALV-Höchstlohn je Jahr',
  fak_pct: 'FAK-Beitrag %', uvg_bu_pct: 'UVG Berufsunfall %', uvg_nbu_pct: 'UVG Nichtberufsunfall %',
  uvg_nbu_pct_female: 'UVG Nichtberufsunfall Frauen %', uvg_ceiling_year: 'UVG-Höchstverdienst je Jahr',
  allowance_child: 'Kinderzulage je Monat', allowance_education: 'Ausbildungszulage je Monat',
  allowance_min_wage_month: 'Mindestlohn für Familienzulagen je Monat',
  retiree_allowance_month: 'AHV-Freibetrag Rentner je Monat', low_wage_year: 'Geringfügiger Lohn je Jahr',
  bvg_entry_threshold_year: 'BVG-Eintrittsschwelle je Jahr', ahv_akonto_monthly: 'AHV-Akonto monatlich',
  ahv_account_number: 'Abrechnungsnummer Ausgleichskasse', suva_customer_number: 'Kundennummer Suva',
  pk_contract_number: 'Vertragsnummer Pensionskasse', qst_debtor_number: 'Abrechnungsnummer Quellensteuer',
  qst_commission_pct: 'Bezugsprovision Quellensteuer %',
  expense_rules_approved_on: 'Spesenreglement genehmigt am', expense_rules_document_id: 'Genehmigung (Dokument)',
};

/** In Abschnitten – wie auf den Verfügungen der Kassen. */
const GROUPS: { title: string; keys: RateKey[] }[] = [
  { title: 'Arbeitszeit', keys: ['normal_weekly_minutes'] },
  { title: 'AHV/IV/EO und ALV', keys: ['ahv_employee_pct', 'ahv_employer_pct', 'admin_cost_pct', 'admin_cost_tiered',
    'ahv_akonto_monthly', 'alv_employee_pct', 'alv_employer_pct', 'alv_ceiling_year', 'retiree_allowance_month',
    'low_wage_year', 'ahv_account_number'] },
  { title: 'Unfall (UVG)', keys: ['uvg_bu_pct', 'uvg_nbu_pct', 'uvg_nbu_pct_female', 'uvg_ceiling_year',
    'suva_customer_number'] },
  { title: 'Familienzulagen', keys: ['fak_pct', 'allowance_child', 'allowance_education', 'allowance_min_wage_month'] },
  { title: 'Pensionskasse, Quellensteuer, Spesen', keys: ['bvg_entry_threshold_year', 'pk_contract_number',
    'qst_debtor_number', 'qst_commission_pct', 'expense_rules_approved_on', 'expense_rules_document_id'] },
];

const FIELD = Object.fromEntries(RATE_FIELDS.map((f) => [f.key, f])) as Record<RateKey, RateField>;
const isChf = (k: RateKey) => /_(year|month)$|^allowance_(child|education)$/.test(k);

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
  return Object.fromEntries(RATE_FIELDS.map((f) => {
    const v = r?.[f.key];
    if (f.type === 'boolean') return [f.key, v == null ? null : !!v];
    if (f.key === 'normal_weekly_minutes') return [f.key, v == null ? '' : hours(Number(v))];
    return [f.key, v == null ? '' : String(v)];
  })) as Draft;
}

function payload(d: Draft): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of RATE_FIELDS) {
    const v = d[f.key];
    if (f.type === 'boolean') { if (v != null) out[f.key] = v; continue; }
    const s = typeof v === 'string' ? v.trim() : '';
    if (!s) continue;
    out[f.key] = f.key === 'normal_weekly_minutes' ? parseHm(s) ?? s : s;
  }
  return out;
}

/** Der erste des nächsten Monats – der früheste sinnvolle Stichtag. */
function nextFirst(): string {
  const n = new Date();
  const d = new Date(n.getFullYear(), n.getMonth() + 1, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-01`;
}

function NewRates({ base, onSave, onCancel }: {
  base: Record<string, unknown> | null | undefined;
  onSave: (validFrom: string, rates: Rates) => Promise<unknown>;
  onCancel?: () => void;
}) {
  const [from, setFrom] = useState(nextFirst);
  const [d, setD] = useState<Draft>(() => draftOf(base));
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const fe = (k: string) => err.fields[`rates.${k}`] ?? err.fields[k] ?? null;
  const set = (k: RateKey, v: string | boolean) => setD((x) => ({ ...x, [k]: v }));
  const save = async () => {
    const e = await onSave(from, payload(d) as unknown as Rates);
    setErr(e ? rejection(e, 'Keine Verbindung – nicht gespeichert.') : NO_ERROR);
  };
  const known = new Set(['valid_from', ...RATE_FIELDS.flatMap((f) => [f.key, `rates.${f.key}`])]);
  return (
    <div style={{ display: 'grid', gap: 18 }}>
      <div className="kt-grid2">
        <DayField name="valid_from" label="Gilt ab (1. eines Monats)" required value={from} onChange={setFrom}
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
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={save}>
          <Check size={15} />Sätze anlegen</button>
        {onCancel && <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onCancel}>Abbrechen</button>}
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
      {Object.entries(err.fields).filter(([k]) => !known.has(k)).map(([k, m]) => <ErrorText key={k} msg={m} />)}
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
    </div>
  );
}

export function PayRates({ company }: { company: number }) {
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
      <Card title="Lohn-Sätze" anchor="lohn-saetze" jump="Lohn-Sätze" info={info}>
        {error ? <ErrorText msg={rejection(error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
          : <Skeleton lines={5} label="Lohn-Sätze werden geladen" />}
      </Card>
    );
  }
  const now = today();
  const newest = data.rows[0]?.rates as Record<string, unknown> | undefined;
  return (
    <Card title="Lohn-Sätze" anchor="lohn-saetze" jump="Lohn-Sätze" info={info} wide>
      {data.warnings.map((w) => <Quiet key={w}><span style={{ color: 'var(--warning)' }}>{w}</span></Quiet>)}
      {data.current ? <Current rates={data.current} />
        : <Quiet>Noch keine Sätze – ohne sie rechnet kein Lohnlauf.</Quiet>}
      {data.rows.length > 0 && (
        <>
          {HR}
          <Sect title="Stichtage">
            <div style={{ display: 'grid', gap: 8 }}>
              {data.rows.map((r) => (
                <LedgerRow key={r.id} ident={`ab ${dayText(r.valid_from)}`}
                  meta={r.created_by ? `erfasst von ${r.created_by}` : undefined}
                  amount={r.valid_from > now
                    ? <Pill tone="pending" label="Geplant" />
                    : r.id === data.rows.find((x) => x.valid_from <= now)?.id
                      ? <Pill tone="done" label="Aktuell" /> : <Pill tone="neutral" label="Abgelöst" />} />
              ))}
            </div>
          </Sect>
        </>
      )}
      {open
        ? <NewRates base={newest ?? data.current} onSave={save} onCancel={() => setOpen(false)} />
        : <QuietButton icon={Plus} label={data.rows.length ? 'Neue Sätze ab Stichtag' : 'Sätze anlegen'}
            onClick={() => setOpen(true)} tip="Beginnt mit den jüngsten Sätzen – geändert wird, was die neue Verfügung sagt." />}
    </Card>
  );
}
