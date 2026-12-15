'use client';

/**
 * ►►► **Anstellung und Buchungen.** ◄◄◄
 *
 * **Ein Vertrag ist eine Anstellung** (Lohn-Bauplan §6.1): er gilt ab seinem Stichtag (Eintritt =
 * erster, Austritt = 0 h), jede Änderung ist ein neuer Vertrag; mit `monthly_wage` trägt er den
 * Lohn. Gezeigt im Abschnitt «Lohn» (`pay/pay-card`), die Buchungen in «Zeit». Ein falsch erfasster
 * Vertrag wird **berichtigt** (`replaces_id`), solange der Server `can_correct` sagt. Pensum,
 * Lohn bei 100 %, Stundensatz, Probezeit und Dienstjahr rechnet der Server – hier steht nur, was
 * er sagt. Buchungen bewegen Stundenkonto und Ferien direkt und werden nie geändert – ein Fehler
 * ist eine Gegenbuchung. Anlegen darf beides nur die Administration; prüfen tut der Server, und
 * **seine Abweisung steht am Feld** (`ApiError.fields`).
 */
import { useState } from 'react';
import { Check, FileSignature, Pencil, Plus, Undo2 } from 'lucide-react';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Row } from '@/components/erp/fields';
import { Segmented } from '@/components/erp/controls';
import { FactLine, NO_ERROR, type Rejection, YesNo, rejection } from '../pay/pay-ui';
import { LedgerRow } from '@/components/erp/module-ui';
import { useErpNav } from '@/components/erp/obj-id';
import { DocLink } from '@/components/erp/document-field';
import { DayField, Field, SelectField } from '@/components/form/field';
import { CONTRACT_FIELDS } from '@/lib/pay-schema';
import { formatAmount, formatObjectId } from '@/lib/utils';
import { day as dayText } from '@/lib/when';
import type { TimeContract, TimeContractIn, TimeEntryIn, TimeView } from '@/types';
import {
  IconButton, Pill, QuietButton, ROW_FORM, Sect, TimeDate, TimeField, WEEKDAYS, daysLabel, hm, hours, parseHm, parseSigned,
  sgn, vacationText,
} from './time-ui';

const STATE = {
  current: { tone: 'done', label: 'Aktuell' },
  planned: { tone: 'pending', label: 'Geplant' },
  replaced: { tone: 'neutral', label: 'Abgelöst' },
} as const;

type ContractKey = (typeof CONTRACT_FIELDS)[number]['key'];
type EnumOf<K extends ContractKey> = Extract<(typeof CONTRACT_FIELDS)[number], { key: K; enum: readonly string[] }>['enum'][number];

/** Die Beschreibung des Backends – der Hover am Feld. */
const INFO = Object.fromEntries(CONTRACT_FIELDS.map((f) => [f.key, f.description])) as Record<ContractKey, string>;

const ARG_WORD: Record<EnumOf<'arg_group'>, string> = {
  industry: 'Betrieb', office: 'Büro und technisches Personal', executive: 'Höhere leitende Tätigkeit',
};
const FLAT_WORD: Record<EnumOf<'flat_expenses_kind'>, string> = {
  small: 'Klein- und Repräsentationsspesen', car: 'Auto', other: 'Übrige',
};
const EXIT_WORD: Record<EnumOf<'exit_kind'>, string> = {
  employee: 'Kündigung durch die Person', company: 'Kündigung durch die Firma',
  mutual: 'Im gegenseitigen Einverständnis', fixed_end: 'Befristung endet', death: 'Tod',
};
const options = <K extends string>(words: Record<K, string>) =>
  (Object.keys(words) as K[]).map((value) => ({ value, label: words[value] }));

/** «5'360.00» – ein Betrag in Franken. */
const chf = (v: string | number | null | undefined) => formatAmount(v);

/** Der Arbeitsvertrag verfassen – nur die Administration: öffnet den Dokument-Entwurf (Verfassen,
 *  Art «Arbeitsvertrag»). Ob er unterschrieben ist, sagt der Vertrag selbst (`contract_document`
 *  · `contract_signed`, dieselbe Regel wie die Aufgabe `pay-contract`). */
interface ContractPaper {
  onCompose: (c: TimeContract) => void;
}

const SIGNED_TIP = 'Unterschrieben ist er erst, wenn das von Hand gezeichnete Papier abgelegt ist («Unterschriebenes '
  + 'Papier ablegen» am Dokument) – die Unterschrift im ERP genügt nicht (Schriftform, OR 321c, 335b, 335c).';

/** Der Stand des Arbeitsvertrags – für die Person wie für die Administration, mit dem Dokument. */
function ContractPaperState({ c, paper }: { c: TimeContract; paper?: ContractPaper }) {
  const doc = c.contract_signed ?? c.contract_document;
  return (
    <>
      {c.contract_signed != null
        ? <Pill tone="done" label="Arbeitsvertrag unterschrieben" />
        : <Pill tone="pending" label="Arbeitsvertrag nicht unterschrieben" tip={SIGNED_TIP} />}
      {doc != null && <DocLink objectId={doc} label={formatObjectId(doc)} />}
      {c.contract_document == null && paper && (
        <button type="button" className="kt-add" onClick={() => paper.onCompose(c)}
          data-tip="Öffnet den Entwurf «Verfassen» mit den Fakten dieser Anstellung und den Pflichtpunkten eines Arbeitsvertrags">
          <FileSignature size={16} aria-hidden />Vertrag verfassen</button>
      )}
    </>
  );
}

function WageLines({ c }: { c: TimeContract }) {
  const facts = [
    c.wage_100 != null && `bei 100 % = ${chf(c.wage_100)}`,
    c.hourly_rate != null && `Stundensatz ${Number(c.hourly_rate).toFixed(2)}`,
    c.probation_end ? `Probezeit bis ${dayText(c.probation_end)}` : c.probation_months === 0 ? 'Keine Probezeit' : null,
    c.service_year != null && `${c.service_year}. Dienstjahr${c.service_start ? ` (ab ${dayText(c.service_start)})` : ''}`,
    c.notice_months ? `Kündigung ${c.notice_months} Mt.` : null,
    c.arg_group && lookupWord(ARG_WORD, c.arg_group),
    c.no_overtime_surcharge ? 'Überstunden ohne Zuschlag' : null,
    c.flat_expenses ? `Pauschalspesen ${chf(c.flat_expenses)}${c.flat_expenses_kind ? ` (${lookupWord(FLAT_WORD, c.flat_expenses_kind)})` : ''}` : null,
  ].filter(Boolean);
  return (
    <div style={{ fontSize: 13, color: 'var(--fg-3)', lineHeight: 1.5 }} className="tabular-nums">
      {facts.join(' · ')}
    </div>
  );
}

function lookupWord<K extends string>(words: Record<K, string>, key: string): string {
  return (Object.prototype.hasOwnProperty.call(words, key) ? words[key as K] : key);
}

function ContractRow({ c, first, daySoll, admin, paper, onCorrect }: {
  c: TimeContract; first: boolean; daySoll: number; admin: boolean;
  paper?: ContractPaper; onCorrect: () => void;
}) {
  const nav = useErpNav();
  const exit = c.weekly_minutes === 0;
  const wage = c.monthly_wage != null;
  const company = c.company_object_id != null && (
    <button type="button" className="erp-objid" style={{ font: 'inherit', color: 'var(--accent-ink)' }}
      data-tip="Gesellschaft öffnen – Feiertage, Regeln und Lohn-Sätze"
      onClick={() => nav?.(c.company_object_id as number)}>{c.company_name ?? c.company_object_id}</button>
  );
  const s = STATE[c.state];
  const scope = wage && c.pensum != null
    ? `${formatAmount(c.pensum, Number(c.pensum) % 1 ? 1 : 0)} % · ${hours(c.weekly_minutes)} h`
    : `${hours(c.weekly_minutes)} h/Woche`;
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      <FactLine title={`${first ? 'Eintritt' : exit ? 'Austritt' : 'ab'} ${dayText(c.valid_from)}`}
        state={<Pill tone={s.tone} label={s.label} />}
        value={<>{!exit && `${wage && c.function ? `${c.function} · ` : ''}${scope} · ${daysLabel(c.workdays)} · ${Number(c.vacation_weeks) ? `${Number(c.vacation_weeks)} Wochen Ferien` : 'Ferien gesetzlich'}`}
          {wage && !exit && ` · ${chf(c.monthly_wage)} × ${c.thirteenth ? 13 : 12}`}
          {exit && c.exit_kind && lookupWord(EXIT_WORD, c.exit_kind)}{!exit || c.exit_kind ? ' · ' : ''}{company}</>} />
      {wage && !exit && <WageLines c={c} />}
      {c.warnings.map((w) => <Quiet key={w}><span style={{ color: 'var(--warning)' }}>{w}</span></Quiet>)}
      {exit && c.closing_day && c.closing_account != null && c.closing_vacation != null && (
        <Row k={`Schlussstand per ${dayText(c.closing_day)}`}
          v={`${sgn(c.closing_account)} h · Ferien ${Object.values(vacationText(c.closing_vacation, daySoll)).join(' ')}`}
          hint="Stundenkonto und Ferienguthaben am letzten Arbeitstag – der Wert für die Lohnabrechnung." />
      )}
      {((admin && c.can_correct) || (wage && !exit && c.state !== 'replaced')) && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          {wage && !exit && c.state !== 'replaced' && <ContractPaperState c={c} paper={admin ? paper : undefined} />}
          {admin && c.can_correct && (
            <button type="button" className="kt-add" onClick={onCorrect}
              data-tip="Falsch erfasst? Ein berichtigter Vertrag ersetzt diesen – er gilt dann nie. Nur kurz nach der Erfassung.">
              <Pencil size={16} aria-hidden />Berichtigen</button>
          )}
        </div>
      )}
    </div>
  );
}

/** Was im Formular steht – Text, wie getippt. */
interface Draft {
  from: string; unit: 'h' | '%'; amount: string; days: number[]; weeks: string;
  wage: 'time' | 'wage'; monthly: string; fn: string; thirteenth: boolean; arg: string;
  surcharge: boolean; flat: string; flatKind: string; probation: string; notice: string;
  probationDays: string; service: string; waived: boolean; exitKind: string; exitReason: string;
}

function draftOf(base: TimeContract | null, keepDay: boolean): Draft {
  const wage = base ? base.monthly_wage != null : true;
  return {
    from: keepDay && base ? base.valid_from : '',
    unit: wage && base?.pensum != null ? '%' : 'h',
    amount: base ? (wage && base.pensum != null ? String(Number(base.pensum)) : hours(base.weekly_minutes)) : '42',
    days: base?.workdays.length ? [...base.workdays] : [0, 1, 2, 3, 4],
    weeks: base && Number(base.vacation_weeks) ? String(Number(base.vacation_weeks)) : '',
    wage: wage ? 'wage' : 'time',
    monthly: base?.monthly_wage != null ? Number(base.monthly_wage).toFixed(2) : '',
    fn: base?.function ?? '',
    thirteenth: base?.thirteenth !== false,
    arg: base?.arg_group ?? '',
    surcharge: !!base?.no_overtime_surcharge,
    flat: base?.flat_expenses != null ? Number(base.flat_expenses).toFixed(2) : '',
    flatKind: base?.flat_expenses_kind ?? '',
    probation: keepDay && base?.probation_months != null ? String(base.probation_months) : '',
    notice: base?.notice_months != null ? String(base.notice_months) : '',
    probationDays: keepDay && base?.probation_notice_days != null ? String(base.probation_notice_days) : '',
    service: keepDay && base?.service_from ? base.service_from : '',
    waived: !!base?.ahv_allowance_waived,
    exitKind: '', exitReason: '',
  };
}

const num = (v: string) => (v.trim() ? v.trim().replace(',', '.') : null);

function payload(d: Draft, first: boolean, replaces: number | null): TimeContractIn | null {
  const pct = d.unit === '%';
  const minutes = pct ? null : parseHm(d.amount);
  if (!d.from || (!pct && minutes == null) || (pct && !num(d.amount))) return null;
  const exit = !pct && minutes === 0;
  const wage = d.wage === 'wage' && !exit;
  const body: TimeContractIn = {
    valid_from: d.from,
    weekly_minutes: pct ? null : minutes,
    pensum: pct ? num(d.amount) : null,
    workdays: exit ? [] : d.days,
    vacation_weeks: exit ? null : num(d.weeks),
    replaces_id: replaces,
  };
  if (exit) return { ...body, exit_kind: (d.exitKind || null) as TimeContractIn['exit_kind'], exit_reason: d.exitReason.trim() || null };
  if (!wage) return body;
  return {
    ...body,
    monthly_wage: num(d.monthly), function: d.fn.trim() || null,
    thirteenth: d.thirteenth, no_overtime_surcharge: d.surcharge,
    arg_group: (d.arg || null) as TimeContractIn['arg_group'],
    flat_expenses: num(d.flat), flat_expenses_kind: (d.flatKind || null) as TimeContractIn['flat_expenses_kind'],
    notice_months: d.notice.trim() ? Number(d.notice) : null,
    ahv_allowance_waived: d.waived,
    ...(first ? {
      probation_months: d.probation.trim() ? Number(d.probation) : null,
      probation_notice_days: d.probationDays.trim() ? Number(d.probationDays) : null,
      service_from: d.service || null,
    } : {}),
  };
}

function NewContract({ view, base, replaces, onSave, onCancel }: {
  view: TimeView;
  /** Vorbelegt mit diesem Vertrag (der jüngste; beim Berichtigen der falsche). */
  base: TimeContract | null;
  /** Berichtigt diesen Vertrag. */
  replaces: TimeContract | null;
  onSave: (c: TimeContractIn) => Promise<unknown>;
  onCancel?: () => void;
}) {
  const [d, setD] = useState<Draft>(() => draftOf(replaces ?? base, !!replaces));
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setD((x) => ({ ...x, [k]: v }));
  // Probezeit und «Dienstjahre ab» gehören zum ersten Vertrag des Arbeitsverhältnisses.
  const others = view.contracts.filter((c) => c.id !== replaces?.id && c.state !== 'replaced');
  const last = others[others.length - 1];
  const first = !others.some((c) => c.service_from) || (!!last && last.weekly_minutes === 0);
  const body = payload(d, first, replaces?.id ?? null);
  const exit = d.unit === 'h' && parseHm(d.amount) === 0;
  const wage = d.wage === 'wage' && !exit;
  const fe = (k: string) => err.fields[k] ?? null;
  const save = async () => {
    if (!body) return;
    const e = await onSave(body);
    setErr(e ? rejection(e, 'Keine Verbindung – nicht gespeichert.') : NO_ERROR);
  };
  return (
    <div style={{ display: 'grid', gap: 16 }}>
      {replaces && <Quiet>Berichtigt den Vertrag ab {dayText(replaces.valid_from)} – er gilt dann nie.</Quiet>}
      <div style={ROW_FORM}>
        <TimeDate name="valid_from" label="Gültig ab" required value={d.from} onChange={(v) => set('from', v)}
          error={fe('valid_from')} info={INFO.valid_from} />
        <div style={{ display: 'grid', gap: 4 }}>
          <TimeField id="nc-amount" name={d.unit === '%' ? 'pensum' : 'weekly_minutes'}
            label={d.unit === '%' ? 'Pensum %' : 'Wochenstunden'} value={d.amount} onChange={(v) => set('amount', v)}
            bad={d.unit === 'h' ? parseHm(d.amount) == null : !num(d.amount)} width={130}
            info={d.unit === '%' ? INFO.pensum : `${INFO.weekly_minutes} Eingabe in Stunden («42» oder «41:30»).`} />
          <Segmented value={d.unit} onChange={(v) => set('unit', v as 'h' | '%')}
            options={[{ value: 'h', label: 'h' }, { value: '%', label: '%' }]} />
        </div>
        {!exit && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: 'var(--fg-3)' }}
              data-tip="An diesen Tagen gilt das Soll: Wochenstunden ÷ Anzahl Tage. Samstag oder Sonntag möglich (Sonntag braucht eine Bewilligung).">
              Arbeitstage</span>
            <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
              {WEEKDAYS.map((label, i) => {
                const on = d.days.includes(i);
                return (
                  <button key={label} type="button" aria-pressed={on}
                    onClick={() => set('days', on ? d.days.filter((x) => x !== i) : [...d.days, i])}
                    style={{ width: 36, height: 38, borderRadius: 'var(--r-md)', font: '600 12px var(--font-body)', cursor: 'pointer',
                      border: `1px solid ${on ? 'var(--fg-1)' : 'transparent'}`,
                      background: on ? 'var(--bg-1)' : 'var(--bg-2)', color: on ? 'var(--fg-1)' : 'var(--fg-3)' }}>
                    {label}</button>
                );
              })}
            </div>
          </div>
        )}
        {!exit && (
          <TimeField id="nc-weeks" name="vacation_weeks" label="Ferienwochen" value={d.weeks} onChange={(v) => set('weeks', v)}
            placeholder="gesetzlich" width={110}
            info="Leer = gesetzlich (bis zum 20. Geburtstag 5, sonst 4 Wochen, Alter am Stichtag). Mehr ist möglich, weniger nicht." />
        )}
      </div>
      {!exit && (
        <div style={{ justifySelf: 'start' }}>
          <Segmented value={d.wage} onChange={(v) => set('wage', v as Draft['wage'])}
            tip="Mit Lohn ist der Vertrag eine Anstellung für den Lohnlauf; nur Zeit zählt Soll, Ferien und Stundenkonto."
            options={[{ value: 'wage', label: 'Mit Lohn' }, { value: 'time', label: 'Nur Zeit' }]} />
        </div>
      )}
      {wage && (
        <div className="kt-grid2">
          <Field name="monthly_wage" label="Monatslohn brutto (bei diesem Pensum)" value={d.monthly}
            onChange={(v) => set('monthly', v)} decimals={2} placeholder="5360.00" required
            info={INFO.monthly_wage} error={fe('monthly_wage')} />
          <Field name="function" label="Funktion" value={d.fn} onChange={(v) => set('fn', v)} required
            maxLength={80} placeholder="Fahrzeugschlosser" info={INFO.function} error={fe('function')} />
          <SelectField name="arg_group" label="Gruppe nach Arbeitsgesetz" value={d.arg} required
            onChange={(v) => set('arg', v)} info={INFO.arg_group} error={fe('arg_group')}
            options={[{ value: '', label: 'Wählen …' }, ...options(ARG_WORD)]} />
          <YesNo label="13. Monatslohn" info={INFO.thirteenth} value={d.thirteenth} onChange={(v) => set('thirteenth', v)} />
          <Field name="notice_months" label="Kündigungsfrist (Monate)" value={d.notice}
            onChange={(v) => set('notice', v)} decimals={0} placeholder="Gesetz" info={INFO.notice_months} error={fe('notice_months')} />
          <YesNo label="Überstundenzuschlag schriftlich ausgeschlossen" info={INFO.no_overtime_surcharge}
            value={d.surcharge} onChange={(v) => set('surcharge', v)} />
          {first && <>
            <DayField name="service_from" label="Dienstjahre ab" value={d.service} required
              onChange={(v) => set('service', v)} info={INFO.service_from} error={fe('service_from')} />
            <Field name="probation_months" label="Probezeit (Monate)" value={d.probation}
              onChange={(v) => set('probation', v)} decimals={0} placeholder="1 (Gesetz)"
              info={INFO.probation_months} error={fe('probation_months')} />
            <Field name="probation_notice_days" label="Frist in der Probezeit (Tage)" value={d.probationDays}
              onChange={(v) => set('probationDays', v)} decimals={0} placeholder="7 (Gesetz)"
              info={INFO.probation_notice_days} error={fe('probation_notice_days')} />
          </>}
          <Field name="flat_expenses" label="Pauschalspesen je Monat" value={d.flat}
            onChange={(v) => set('flat', v)} decimals={2} placeholder="keine – Spesen gegen Beleg"
            info={INFO.flat_expenses} error={fe('flat_expenses')} />
          {d.flat.trim() && (
            <SelectField name="flat_expenses_kind" label="Art der Pauschale" value={d.flatKind} required
              onChange={(v) => set('flatKind', v)} info={INFO.flat_expenses_kind} error={fe('flat_expenses_kind')}
              options={[{ value: '', label: 'Wählen …' }, ...options(FLAT_WORD)]} />
          )}
          <YesNo label="Verzicht auf den AHV-Freibetrag" info={INFO.ahv_allowance_waived}
            value={d.waived} onChange={(v) => set('waived', v)} />
        </div>
      )}
      {exit && (
        <div className="kt-grid2">
          <SelectField name="exit_kind" label="Wie das Arbeitsverhältnis endet" value={d.exitKind}
            onChange={(v) => set('exitKind', v)} info={INFO.exit_kind} error={fe('exit_kind')}
            options={[{ value: '', label: 'Wählen …' }, ...options(EXIT_WORD)]} />
          <Field name="exit_reason" label="Grund (freiwillig)" value={d.exitReason}
            onChange={(v) => set('exitReason', v)} maxLength={500} info={INFO.exit_reason} error={fe('exit_reason')} />
        </div>
      )}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={!body} onClick={save}>
          <Plus size={15} />{replaces ? 'Berichtigen' : exit ? 'Austritt anlegen' : 'Vertrag anlegen'}</button>
        {onCancel && <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onCancel}>Abbrechen</button>}
      </div>
      {!view.born && <ErrorText msg="Geburtsdatum fehlt in den Stammdaten – es bestimmt Jugendschutz und gesetzliche Ferien." />}
      {err.msg && <ErrorText msg={err.msg} />}
      {Object.entries(err.fields).filter(([k]) => !SHOWN.has(k)).map(([k, m]) => <ErrorText key={k} msg={m} />)}
    </div>
  );
}

/** Felder, an denen die Abweisung schon steht – alle übrigen stehen unter dem Formular. */
const SHOWN = new Set(['valid_from', 'monthly_wage', 'function', 'arg_group', 'notice_months',
  'service_from', 'probation_months', 'probation_notice_days', 'flat_expenses', 'flat_expenses_kind',
  'exit_kind', 'exit_reason']);

/**
 * ►►► **Die Anstellung – die Verträge einer Person.** ◄◄◄ Der jüngste steht unten; «Neuer
 * Vertrag» beginnt mit seinen Werten (eine Änderung ist ein neuer Vertrag ab Stichtag).
 */
export function Contracts({ view, onContract, paper }: {
  view: TimeView;
  /** `null` = gespeichert, sonst die Abweisung (wie sie kam). */
  onContract: (c: TimeContractIn) => Promise<unknown>;
  paper?: ContractPaper;
}) {
  const [open, setOpen] = useState<null | 'new' | TimeContract>(null);
  const live = view.contracts.filter((c) => c.state !== 'replaced');
  const latest = live[live.length - 1] ?? null;
  const form = open && (
    <NewContract key={open === 'new' ? 'new' : open.id} view={view}
      base={latest} replaces={open === 'new' ? null : open}
      onCancel={view.contracts.length ? () => setOpen(null) : undefined}
      onSave={async (c) => { const e = await onContract(c); if (!e) setOpen(null); return e; }} />
  );
  if (!view.contracts.length) {
    if (!view.is_admin) return <Quiet>Noch kein Vertrag – ohne Vertrag gibt es kein Soll und keinen Lohn.</Quiet>;
    return form || <QuietButton icon={Plus} label="Vertrag anlegen" onClick={() => setOpen('new')} />;
  }
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      {view.contracts.map((c, i) => (
        <ContractRow key={c.id} c={c} first={i === 0} daySoll={view.day_soll} admin={view.is_admin}
          paper={paper} onCorrect={() => setOpen(c)} />
      ))}
      {view.is_admin && (form || <QuietButton icon={Plus} label="Neuer Vertrag" onClick={() => setOpen('new')} />)}
    </div>
  );
}

/** Die Arten einer Buchung – Schlüssel und Wort vom Server (`vocab.booking_arts`). */
const PAYOUT = 'payout';
const BOOKING_TIP: Record<string, string> = {
  transfer: 'Saldo aus der Zeit vor der Zeiterfassung – einmal bei der Einführung.',
  payout: 'Stunden in Geld: das Stundenkonto sinkt (negativ), keine Ferien – im Lohn des Folgemonats, Überzeit mit Zuschlag.',
  correction: 'Ein Fehler in einem abgeschlossenen Tag – Gutschrift oder Abzug.',
};

/** Felder der Buchung, an denen die Abweisung schon steht. */
const BOOKING_SHOWN = new Set(['art', 'day', 'minutes', 'vacation_minutes', 'note']);
const OFFLINE = 'Keine Verbindung – nicht gespeichert. Bitte erneut versuchen, sobald das Netz da ist.';

/** **Eine Buchung** – Art, Datum, Stunden ±, Ferien ±, Grund; die Abweisung steht am Feld. */
function NewBooking({ view, onSave }: {
  view: TimeView; onSave: (e: TimeEntryIn) => Promise<unknown>;
}) {
  const arts = Object.entries(view.vocab.booking_arts ?? {});
  const [art, setArt] = useState('');
  const [d, setD] = useState(view.today);
  const [h, setH] = useState('');
  const [f, setF] = useState('');
  const [note, setNote] = useState('');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const payout = art === PAYOUT;
  const iso = d || null;
  const hours = parseSigned(h);
  const vac = payout ? 0 : parseSigned(f);
  const ok = !!art && !!iso && hours != null && vac != null && (!!hours || !!vac) && !!note.trim();
  const fe = (k: string) => err.fields[k] ?? null;
  const save = async () => {
    if (!ok || !iso) return;
    const e = await onSave({ kind: 'booking', art, day: iso, minutes: hours, vacation_minutes: vac, note: note.trim() });
    setErr(e ? rejection(e, OFFLINE) : NO_ERROR);
    if (!e) { setArt(''); setH(''); setF(''); setNote(''); }
  };
  const rest = Object.entries(err.fields).filter(([k]) => !BOOKING_SHOWN.has(k));
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <div style={ROW_FORM}>
        <div style={{ width: 220, maxWidth: '100%' }}>
          <SelectField name="art" label="Art" value={art} required onChange={(v) => { setArt(v); setErr(NO_ERROR); }}
            info={BOOKING_TIP[art] ?? 'Übertrag, Auszahlung oder Korrektur – eine Auszahlung kommt in den Lohn.'}
            error={fe('art')} options={[{ value: '', label: 'Wählen …' }, ...arts.map(([value, label]) => ({ value, label }))]} />
        </div>
        <TimeDate name="day" label="Datum" required value={d} onChange={setD} error={fe('day')} />
        <TimeField id="nb-hours" name="minutes" label={payout ? 'Stunden −' : 'Stunden ±'} value={h} onChange={setH}
          bad={hours == null} placeholder={payout ? '−H:MM' : '±H:MM'} width={110} error={fe('minutes')}
          info={payout ? 'Negativ – so viel sinkt das Stundenkonto (z. B. −10:00), höchstens sein Stand am Vortag.'
            : 'Positiv = Gutschrift, negativ = Abzug.'} />
        {!payout && (
          <TimeField id="nb-vac" name="vacation_minutes" label="Ferien ±" value={f} onChange={setF} bad={vac == null}
            placeholder="±H:MM" width={110} error={fe('vacation_minutes')}
            info={`In Stunden, wie alles. Ein Tag = Tagessoll des Vertrags (${hm(view.day_soll)} h). Ferien werden nie ausbezahlt.`} />
        )}
        <TimeField id="nb-note" name="note" label="Grund" value={note} onChange={setNote} error={fe('note')}
          placeholder={payout ? 'z. B. Auszahlung Oktober' : 'z. B. Übertrag aus der Stempeluhr'} width={220} />
      </div>
      <div>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={!ok} onClick={save}>
          <Check size={15} />Buchen</button>
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
      {rest.map(([k, m]) => <ErrorText key={k} msg={m} />)}
    </div>
  );
}

/** **Die Buchungen** – aufgeklappt unter «Vertrag» in der Zeit. */
export function Bookings({ view, onBook }: {
  view: TimeView;
  /** `null` = gebucht, sonst die Abweisung, wie sie kam. */
  onBook: (e: TimeEntryIn) => Promise<unknown>;
}) {
  const [newB, setNewB] = useState(false);
  /** Die Rücknahme einer Buchung (`voidable`) – ihre Abweisung (409 `filed` …) steht an ihr. */
  const [voidErr, setVoidErr] = useState<{ id: number; msg: string } | null>(null);
  const undo = async (id: number) => {
    const e = await onBook({ kind: 'void', replaces_id: id });
    setVoidErr(e ? { id, msg: rejection(e, OFFLINE).msg ?? 'Nicht zurückgenommen.' } : null);
  };
  return (
    <Sect title="Buchungen" info={view.vocab.texts.bookings}>
      {view.bookings.length ? (
        <div style={{ display: 'grid', gap: 10 }}>
          {view.bookings.map((b) => {
            const parts = [b.minutes ? `${sgn(b.minutes)} h` : '',
              b.vacation_minutes ? `Ferien ${Object.values(vacationText(b.vacation_minutes, view.day_soll, true)).join(' ')}` : '']
              .filter(Boolean);
            return (
              <div key={b.id} style={{ display: 'grid', gap: 4 }}>
                <LedgerRow ident={dayText(b.day)}
                  meta={[b.art ? view.vocab.booking_arts?.[b.art] ?? b.art : '', b.note].filter(Boolean).join(' · ')}
                  actions={view.is_admin && b.voidable
                    ? <IconButton icon={Undo2} label="Zurücknehmen – wird festgehalten, nicht gelöscht" onClick={() => void undo(b.id)} />
                    : undefined}
                  date={b.by ? <span data-tip={`Gebucht von ${b.by}`} style={{ fontSize: 11.5, cursor: 'help' }}>{b.by}</span> : undefined}
                  amount={parts.join(' · ')} />
                {voidErr?.id === b.id && <ErrorText msg={voidErr.msg} />}
              </div>
            );
          })}
        </div>
      ) : <Quiet>Keine Buchungen.</Quiet>}
      {view.is_admin && (newB
        ? <NewBooking view={view} onSave={onBook} />
        : <QuietButton icon={Plus} label="Neue Buchung" onClick={() => setNewB(true)} />)}
    </Sect>
  );
}
