'use client';

/**
 * ►►► **Anstellung und Buchungen.** ◄◄◄
 *
 * **Ein Vertrag ist eine Anstellung** (Lohn-Bauplan §6.1): er gilt ab seinem Stichtag (Eintritt =
 * erster), jede Änderung ist ein neuer Vertrag, jeder trägt den Lohn. **Das Ende ist die Kündigung**
 * (Personalangabe, `pay/pay-notice`): am Austrittstag endet die Anstellung von selbst – der Vertrag,
 * mit dem sie endet, nennt ihn (`closing_day`) und danach den Schlussstand; ein Vertrag danach ist
 * ein Wiedereintritt. Gezeigt im Abschnitt «Lohn» (`pay/pay-card`), die Buchungen in «Zeit». Ein falsch erfasster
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
import { FactLine, NO_ERROR, type Rejection, YesNo, rejection } from '../pay/pay-ui';
import { LedgerRow } from '@/components/erp/ui/ledger';
import { ObjId } from '@/components/erp/obj-id';
import { DayField, Field, SelectField } from '@/components/form/field';
import { ValidFrom } from '@/components/form/valid-from';
import { CONTRACT_FIELDS } from '@/lib/pay-schema';
import { formatAmount } from '@/lib/utils';
import { day as dayText, monthFirst, today } from '@/lib/when';
import type { TimeContract, TimeContractIn, TimeEntryIn, TimeView } from '@/types';
import {
  IconButton, Pill, QuietButton, ROW_FORM, Sect, TimeDate, TimeField, WEEKDAYS, daysLabel, hm, hours, parseHm, parseSigned,
  sgn, vacationText,
} from './time-ui';
import { SEP, joined } from '@/lib/words';

const STATE = {
  current: { tone: 'done', label: 'Aktuell' },
  planned: { tone: 'pending', label: 'Geplant' },
  replaced: { tone: 'neutral', label: 'Abgelöst' },
  ended: { tone: 'neutral', label: 'Beendet' },
} as const;

type ContractKey = (typeof CONTRACT_FIELDS)[number]['key'];
type EnumOf<K extends ContractKey> = Extract<(typeof CONTRACT_FIELDS)[number], { key: K; enum: readonly string[] }>['enum'][number];

/** Die Beschreibung des Backends – der Hover am Feld. */
const INFO = Object.fromEntries(CONTRACT_FIELDS.map((f) => [f.key, f.description])) as Record<ContractKey, string>;

const FLAT_WORD: Record<EnumOf<'flat_expenses_kind'>, string> = {
  small: 'Klein- und Repräsentationsspesen', car: 'Auto', other: 'Übrige',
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
      {doc != null && <ObjId value={doc} />}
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
    c.notice_months ? `Kündigung ${c.notice_months} Mt. (Gesetz)` : null,
    c.overtime_included ? 'Überstunden im Lohn enthalten, kein Stundenkonto' : null,
    c.flat_expenses ? `Pauschalspesen ${chf(c.flat_expenses)}${c.flat_expenses_kind ? ` (${lookupWord(FLAT_WORD, c.flat_expenses_kind)})` : ''}` : null,
  ].filter(Boolean);
  return (
    <div style={{ fontSize: 13, color: 'var(--fg-3)', lineHeight: 1.5 }} className="tabular-nums">
      {facts.join(SEP)}
    </div>
  );
}

function lookupWord<K extends string>(words: Record<K, string>, key: string): string {
  return (Object.prototype.hasOwnProperty.call(words, key) ? words[key as K] : key);
}

function ContractRow({ c, daySoll, admin, paper, onCorrect }: {
  c: TimeContract; daySoll: number; admin: boolean;
  paper?: ContractPaper; onCorrect: () => void;
}) {
  const s = STATE[c.state];
  const scope = c.pensum != null
    ? `${formatAmount(c.pensum, Number(c.pensum) % 1 ? 1 : 0)} %${SEP}${hours(c.weekly_minutes)} h`
    : `${hours(c.weekly_minutes)} h/Woche`;
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      <FactLine title={`${c.service_from ? 'Eintritt' : 'ab'} ${dayText(c.valid_from)}`}
        state={<Pill tone={s.tone} label={s.label} />}
        value={<>{`${c.function ? `${c.function}${SEP}` : ''}${scope}${SEP}${daysLabel(c.workdays)}${SEP}${Number(c.vacation_weeks) ? `${Number(c.vacation_weeks)} Wochen Ferien` : `Ferien ${c.vacation_legal ?? 'gesetzlich'}`}`}
          {`${SEP}${chf(c.monthly_wage)} × ${c.thirteenth ? 13 : 12}`}</>} />
      <WageLines c={c} />
      {c.warnings.map((w) => <Quiet key={w}><span style={{ color: 'var(--warning)' }}>{w}</span></Quiet>)}
      {c.closing_day && (
        <Row k={`Austritt am ${dayText(c.closing_day)}`}
          v={c.closing_account != null && c.closing_vacation != null
            ? `Schlussstand ${sgn(c.closing_account)} h${SEP}Ferien ${Object.values(vacationText(c.closing_vacation, daySoll)).join(' ')}`
            : 'aus der Kündigung'}
          hint="Die Anstellung endet am Austrittstag aus der Kündigung. Danach Stundenkonto und Ferienguthaben am Ende dieses Tages – der Wert für die Schlussabrechnung." />
      )}
      {((admin && c.can_correct) || c.state !== 'replaced') && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          {c.state !== 'replaced' && <ContractPaperState c={c} paper={admin ? paper : undefined} />}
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
  from: string; amount: string; days: number[]; weeks: string;
  monthly: string; fn: string; thirteenth: boolean;
  flat: string; flatKind: string; probation: string;
  service: string; waived: boolean; included: boolean;
}

/** Vorbelegt mit dem Vertrag `base`; ohne ihn die Normalarbeitszeit der Gesellschaft (Lohn-Sätze). */
function draftOf(base: TimeContract | null, keepDay: boolean, normal: number | null | undefined): Draft {
  return {
    // Der erste Vertrag ab dem 1.: ab heute wäre der erste Lohn still gekürzt.
    from: !base ? monthFirst() : keepDay ? base.valid_from : today(),
    amount: base ? hours(base.weekly_minutes) : normal ? hours(normal) : '',
    days: base?.workdays.length ? [...base.workdays] : [0, 1, 2, 3, 4],
    weeks: base && Number(base.vacation_weeks) ? String(Number(base.vacation_weeks)) : '',
    monthly: base ? Number(base.monthly_wage).toFixed(2) : '',
    fn: base?.function ?? '',
    thirteenth: base?.thirteenth !== false,
    flat: base?.flat_expenses != null ? Number(base.flat_expenses).toFixed(2) : '',
    flatKind: base?.flat_expenses_kind ?? '',
    probation: keepDay && base?.probation_months != null ? String(base.probation_months) : '',
    service: keepDay && base?.service_from ? base.service_from : '',
    waived: !!base?.ahv_allowance_waived,
    included: !!base?.overtime_included,
  };
}

/** «17/31», wenn der Vertrag mitten im Monat beginnt – der Lohn zählt Kalendertage; am 1. nichts. */
function partOfMonth(from: string): string | null {
  const [y, m, d] = from.split('-').map(Number);
  if (!d || d === 1) return null;
  const days = new Date(y, m, 0).getDate();
  return `${days - d + 1}/${days}`;
}

const num = (v: string) => (v.trim() ? v.trim().replace(',', '.') : null);

/** Jeder Vertrag trägt den Lohn – ohne Lohn gibt es keine Anstellung; das Ende ist die Kündigung. */
function payload(d: Draft, first: boolean, replaces: number | null): TimeContractIn | null {
  const minutes = parseHm(d.amount);
  if (!d.from || !minutes) return null;
  return {
    valid_from: d.from,
    weekly_minutes: minutes,
    workdays: d.days,
    vacation_weeks: num(d.weeks),
    replaces_id: replaces,
    monthly_wage: num(d.monthly), function: d.fn.trim() || null,
    thirteenth: d.thirteenth,
    flat_expenses: num(d.flat), flat_expenses_kind: (d.flatKind || null) as TimeContractIn['flat_expenses_kind'],
    ahv_allowance_waived: d.waived,
    overtime_included: d.included,
    ...(first ? {
      probation_months: d.probation.trim() ? Number(d.probation) : null,
      service_from: d.service || null,
    } : {}),
  };
}

/** «= 80 % von 42.5 h» – das Pensum aus der Normalarbeitszeit der Gesellschaft (Lohn-Sätze). */
function pensumOf(minutes: number | null, normal: number | null | undefined): string | null {
  if (minutes == null || !minutes || !normal) return null;
  const pct = Math.round((minutes / normal) * 1000) / 10;
  return `= ${formatAmount(pct, pct % 1 ? 1 : 0)} % von ${hours(normal)} h`;
}

function Workdays({ days, onChange }: { days: number[]; onChange: (d: number[]) => void }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <span style={{ fontSize: 13, fontWeight: 500, color: 'var(--fg-3)' }}
        data-tip="An diesen Tagen gilt das Soll: Wochenstunden ÷ Anzahl Tage. Samstag oder Sonntag möglich (Sonntag braucht eine Bewilligung).">
        Arbeitstage</span>
      <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
        {WEEKDAYS.map((label, i) => {
          const on = days.includes(i);
          return (
            <button key={label} type="button" aria-pressed={on}
              onClick={() => onChange(on ? days.filter((x) => x !== i) : [...days, i])}
              style={{ width: 36, height: 38, borderRadius: 'var(--r)', font: '600 12px var(--font-body)', cursor: 'pointer',
                border: `1px solid ${on ? 'var(--fg-1)' : 'transparent'}`,
                background: on ? 'var(--bg-1)' : 'var(--bg-2)', color: on ? 'var(--fg-1)' : 'var(--fg-3)' }}>
              {label}</button>
          );
        })}
      </div>
    </div>
  );
}

type SetDraft = <K extends keyof Draft>(k: K, v: Draft[K]) => void;

/** Die Lohnfelder – Pflicht an jedem Vertrag. Kündigungsfrist und Frist in der
 *  Probezeit stehen nicht zur Wahl: sie gelten nach dem Gesetz (OR 335b, 335c). */
function WageFields({ d, set, fe, first, waiver }: {
  d: Draft; set: SetDraft; fe: (k: string) => string | null; first: boolean; waiver: boolean;
}) {
  return (
    <div className="kt-grid2">
      <Field name="monthly_wage" label="Monatslohn brutto (bei diesem Pensum)" value={d.monthly}
        onChange={(v) => set('monthly', v)} decimals={2} currency="CHF" placeholder="5360.00" required
        info={INFO.monthly_wage} error={fe('monthly_wage')} />
      <Field name="function" label="Funktion" value={d.fn} onChange={(v) => set('fn', v)} required
        maxLength={80} placeholder="Fahrzeugschlosser" info={INFO.function} error={fe('function')} />
      <YesNo label="13. Monatslohn" info={INFO.thirteenth} value={d.thirteenth} onChange={(v) => set('thirteenth', v)} />
      {first && <>
        <DayField name="service_from" label="Dienstjahre ab" value={d.service} required
          onChange={(v) => set('service', v)} info={INFO.service_from} error={fe('service_from')} />
        <Field name="probation_months" label="Probezeit (Monate)" value={d.probation}
          onChange={(v) => set('probation', v)} decimals={0} placeholder="3"
          info={INFO.probation_months} error={fe('probation_months')} />
      </>}
      <Field name="flat_expenses" label="Pauschalspesen je Monat" value={d.flat}
        onChange={(v) => set('flat', v)} decimals={2} currency="CHF" placeholder="keine – Spesen gegen Beleg"
        info={INFO.flat_expenses} error={fe('flat_expenses')} />
      {d.flat.trim() && (
        <SelectField name="flat_expenses_kind" label="Art der Pauschale" value={d.flatKind} required
          onChange={(v) => set('flatKind', v)} info={INFO.flat_expenses_kind} error={fe('flat_expenses_kind')}
          options={[{ value: '', label: 'Wählen …' }, ...options(FLAT_WORD)]} />
      )}
      <YesNo label="Überstunden im Lohn enthalten" info={INFO.overtime_included}
        value={d.included} onChange={(v) => set('included', v)} />
      {waiver && (
        <YesNo label="Verzicht auf den AHV-Freibetrag" info={INFO.ahv_allowance_waived}
          value={d.waived} onChange={(v) => set('waived', v)} />
      )}
    </div>
  );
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
  const [d, setD] = useState<Draft>(() => draftOf(replaces ?? base, !!replaces, view.normal_minutes));
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const set: SetDraft = (k, v) => setD((x) => ({ ...x, [k]: v }));
  // Probezeit und «Dienstjahre ab» gehören zum ersten Vertrag des Arbeitsverhältnisses – auch nach
  // einem Austritt (Wiedereintritt: der Stichtag liegt nach dem Austrittstag des Vertrags davor).
  const others = view.contracts.filter((c) => c.id !== replaces?.id && c.state !== 'replaced');
  const before = others.filter((c) => c.valid_from < d.from);
  const last = before[before.length - 1];
  const first = !last || (!!last.closing_day && last.closing_day < d.from);
  const body = payload(d, first, replaces?.id ?? null);
  const minutes = parseHm(d.amount);
  const fe = (k: string) => err.fields[k] ?? null;
  const save = async () => {
    if (!body) return;
    const e = await onSave(body);
    setErr(e ? rejection(e, 'Keine Verbindung – nicht gespeichert.') : NO_ERROR);
  };
  const part = first ? partOfMonth(d.from) : null;
  const pensum = pensumOf(minutes, view.normal_minutes);
  return (
    <div style={{ display: 'grid', gap: 16 }}>
      {replaces && <Quiet>Berichtigt den Vertrag ab {dayText(replaces.valid_from)} – er gilt dann nie.</Quiet>}
      <ValidFrom word="Gilt ab" value={d.from} onChange={(v) => set('from', v)} required
        error={fe('valid_from')} info={INFO.valid_from} />
      {part && <Quiet>Der erste Lohn ist anteilig: {part} Tage. Arbeitet die Person schon länger hier, den 1. des Monats wählen.</Quiet>}
      <div style={ROW_FORM}>
        <div style={{ display: 'grid', gap: 4 }}>
          <TimeField id="nc-amount" name="weekly_minutes" label="Wochenstunden" value={d.amount}
            onChange={(v) => set('amount', v)} bad={minutes == null} width={130} error={fe('weekly_minutes')}
            info={`${INFO.weekly_minutes} Eingabe in Stunden («42» oder «41:30»).`} />
          {pensum && <span style={{ fontSize: 12.5, color: 'var(--fg-3)' }} className="tabular-nums"
            data-tip="Das Pensum ist eine Ableitung: Wochenstunden ÷ Normalarbeitszeit der Gesellschaft (Lohn-Sätze).">{pensum}</span>}
        </div>
        <Workdays days={d.days} onChange={(v) => set('days', v)} />
        <TimeField id="nc-weeks" name="vacation_weeks" label="Ferienwochen" value={d.weeks} onChange={(v) => set('weeks', v)}
          placeholder={view.vacation_legal ?? 'Gesetz'} width={200} error={fe('vacation_weeks')}
          info="Leer = gesetzlich (bis zum 20. Geburtstag 5, sonst 4 Wochen, OR 329a). Mehr ist möglich, weniger nicht." />
      </div>
      <WageFields d={d} set={set} fe={fe} first={first}
        waiver={view.ahv_waiver || !!(replaces ?? base)?.ahv_allowance_waived} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={!body} onClick={save}>
          <Plus size={15} />{replaces ? 'Berichtigen' : 'Vertrag anlegen'}</button>
        {onCancel && <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onCancel}>Abbrechen</button>}
      </div>
      {!view.born && <ErrorText msg="Geburtsdatum fehlt in den Stammdaten – es bestimmt Jugendschutz und gesetzliche Ferien." />}
      {err.msg && <ErrorText msg={err.msg} />}
      {Object.entries(err.fields).filter(([k]) => !SHOWN.has(k)).map(([k, m]) => <ErrorText key={k} msg={m} />)}
    </div>
  );
}

/** Felder, an denen die Abweisung schon steht – alle übrigen stehen unter dem Formular. */
const SHOWN = new Set(['valid_from', 'weekly_minutes', 'vacation_weeks', 'monthly_wage', 'function',
  'service_from', 'probation_months', 'flat_expenses', 'flat_expenses_kind']);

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
      {view.contracts.map((c) => (
        <ContractRow key={c.id} c={c} daySoll={view.day_soll} admin={view.is_admin}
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
  payout: 'Stunden in Geld: das Stundenkonto sinkt (negativ), keine Ferien – im Lohn des Folgemonats, immer mit 25 % Zuschlag.',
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
                  meta={joined([b.art ? view.vocab.booking_arts?.[b.art] ?? b.art : '', b.note])}
                  actions={view.is_admin && b.voidable
                    ? <IconButton icon={Undo2} label="Zurücknehmen – wird festgehalten, nicht gelöscht" onClick={() => void undo(b.id)} />
                    : undefined}
                  date={b.by ? <span data-tip={`Gebucht von ${b.by}`} style={{ fontSize: 11.5, cursor: 'help' }}>{b.by}</span> : undefined}
                  amount={parts.join(SEP)} />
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
