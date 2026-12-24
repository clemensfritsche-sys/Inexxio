'use client';

/**
 * ►►► **Die Zeit im Lohn** (Durchlauf 2b, Soll `backend/tests/payroll_cases/d2b_soll.md`). ◄◄◄
 *
 * Drei Bauteile, jedes zeigt nur, was der Server sagt:
 * - `TimeBlock` – der Block «Zeit (Vormonat)» einer Abrechnung (`slip.time`, §1.9): Stand am
 *   Monatsende (Stundenkonto, Ferien, Lohnfortzahlung Krankheit) und je Absenz eine Zeile – ohne
 *   Beträge, die stehen oben als Zeilen.
 * - `PayExpenses` – die **Spesenquittungen** einer Person (`PersonPayView.expenses`): hochladen (ein
 *   Dokument im Pflichtfeld `pay.expense`, Teil `pay:expense-<…>`, die Person selbst oder der
 *   Admin; gelesen mit dem Hinweis `pay.expense:<Person>`), der Admin **bestätigt** mit Betrag, Art,
 *   Tag (`api.confirmExpense`), vorbelegt mit dem Gelesenen (`read`); im ERP und im Konto.
 * - `PayRegistrations` – **EO anmelden**, **Unfall der Suva melden** bzw. **bei der Quellensteuer
 *   anmelden** (Beginn der Pflicht, binnen 8 Tagen): die offenen Anmeldungen
 *   der Ansicht (`registrations`: Art, Spanne, Teil, Schlüssel der Aufgabe) mit dem Dokument im Feld
 *   `staff.registration`, Teil
 *   `staff:eo-<Wurzel>` · `staff:suva-<Wurzel>` · `staff:qst-in`; mit der Freigabe ist die Aufgabe erledigt.
 */
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Check, FilePlus2, Upload } from 'lucide-react';
import { Segmented } from '@/components/erp/controls';
import { TodoChip } from '@/components/erp/detail-frame';
import { DraftSheet } from '@/components/erp/document-draft';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton } from '@/components/erp/ui/action';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import { api } from '@/lib/api';
import { useT } from '@/lib/lang';
import { qk } from '@/lib/queries';
import { todoChanged } from '@/lib/todo';
import { addDays, day, dayShort, today, when } from '@/lib/when';
import type { PayExpense, PayExpenseIn, PayRegistration, PersonPayView, TodoItem } from '@/types';
import { Pill, QuietButton, Sect, hm, sgn } from '../time/time-ui';
import { DocLink, FactLine, NO_ERROR, type Rejection, rejection } from './pay-ui';
import { SEP } from '@/lib/words';

// ─── Der Block «Zeit (Vormonat)» ────────────────────────────────────────────────────────────

interface BlockAbsence { label: string; from: string; to: string; days: string; unpaid: string; eo: boolean }
interface BlockSick { year: number; budget: string; left: string; karenz_until: string | null }

const str = (v: unknown) => (v == null ? '' : String(v));
/** «113.50» → «113.5», «17.00» → «17». */
const num = (v: string) => (v === '' ? '' : String(Number(v)));
const record = (v: unknown): Record<string, unknown> | null =>
  v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : null;

/** Den Block lesen, wie ihn `domain/payroll_time._block` schreibt – nur, was gezeigt wird. */
function blockOf(v: unknown) {
  const b = record(v);
  if (!b) return null;
  const s = record(b.sick);
  const sick: BlockSick | null = s ? { year: Number(s.year), budget: str(s.budget), left: str(s.left),
    karenz_until: s.karenz_until == null ? null : str(s.karenz_until) } : null;
  const absences: BlockAbsence[] = (Array.isArray(b.absences) ? b.absences : []).map((x) => {
    const a = record(x) ?? {};
    return { label: str(a.label), from: str(a.from), to: str(a.to), days: str(a.days), unpaid: str(a.unpaid), eo: !!a.eo };
  });
  return { day: str(b.day), account: typeof b.account === 'number' ? b.account : null,
    vacation: typeof b.vacation === 'number' ? b.vacation : null, vacationDays: b.vacation_days == null ? '' : str(b.vacation_days),
    sick, absences };
}

/** **Zeit (Vormonat)** – der Stand am Monatsende und die Absenzen; keine Beträge (Soll §1.9). */
export function TimeBlock({ block }: { block: unknown }) {
  const t = useT();
  const b = blockOf(block);
  if (!b) return null;
  const parts = [
    b.account != null ? t('Stundenkonto {h} h', { h: sgn(b.account) }) : '',
    b.vacation != null ? (b.vacationDays
      ? t('Ferien {n} Tage ({h} h)', { n: num(b.vacationDays), h: hm(b.vacation) })
      : t('Ferien {h} h', { h: hm(b.vacation) })) : '',
    b.sick ? (b.sick.karenz_until
      ? t('Lohnfortzahlung Krankheit ab {tag} (Karenz)', { tag: day(addDays(b.sick.karenz_until, 1)) })
      : t('Lohnfortzahlung Krankheit ({n}. Dienstjahr): noch {rest} von {budget} Tagen',
        { n: String(b.sick.year), rest: num(b.sick.left), budget: num(b.sick.budget) })) : '',
  ].filter(Boolean);
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <span className="ix-micro">{t('Zeit (Vormonat)')}</span>
      <span className="ix-tnum" style={{ fontSize: 13, color: 'var(--fg-2)' }}>
        {t('Stand {tag}', { tag: day(b.day) })}{parts.length ? `: ${parts.join(SEP)}` : ''}</span>
      {b.absences.map((a, i) => {
        const unpaid = Number(a.unpaid) > 0;
        return (
          <LedgerRow key={i} ident={a.label}
            meta={a.from === a.to ? dayShort(a.from) : `${dayShort(a.from)}–${dayShort(a.to)}`}
            date={a.eo ? <Pill tone="neutral" label={t('EO an die Firma')} tip={t('Lohn läuft, die EO geht an die Firma.')} />
              : unpaid ? <Pill tone="pending" label={t('{n} Tage ohne Lohn', { n: num(a.unpaid) })} />
                : <Pill tone="done" label={t('bezahlt')} />}
            amount={<span className="ix-tnum">{t('{n} Tage', { n: num(a.days) })}</span>} />
        );
      })}
    </div>
  );
}

// ─── Spesen ─────────────────────────────────────────────────────────────────────────────────

type Kind = PayExpenseIn['kind'];
const KINDS: { value: Kind; label: string }[] = [
  { value: 'travel', label: 'Reise, Verpflegung, Übernachtung' }, { value: 'other', label: 'Übrige' },
];
const OFFLINE = 'Keine Verbindung – nicht gespeichert.';
const ROW = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 180px), 1fr))' } as const;

/** **Eine Quittung bestätigen** (nur Admin) – Betrag CHF, Art, Tag, bei «Übrige» wofür. */
function ConfirmExpense({ e, onConfirm, onClose }: {
  e: PayExpense; onConfirm: (body: PayExpenseIn) => Promise<unknown>; onClose: () => void;
}) {
  // Vorbelegt mit dem, was die KI auf der Quittung las (`read`) – sonst leer bzw. der Tag der Ablage.
  const [amount, setAmount] = useState(e.read?.amount ?? '');
  const [kind, setKind] = useState<Kind>('travel');
  const [on, setOn] = useState(() => e.read?.day ?? e.created_at.slice(0, 10));
  const [word, setWord] = useState('');
  const [vat, setVat] = useState(e.read?.vat ?? '');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const fe = (k: string) => err.fields[k] ?? null;
  const go = async () => {
    const x = await onConfirm({ amount: amount.trim(), kind, day: on, word: kind === 'other' ? word.trim() : null, vat: vat.trim() || null });
    setErr(x ? rejection(x, OFFLINE) : NO_ERROR);
    if (!x) onClose();
  };
  const ready = !!amount.trim() && !!on && (kind !== 'other' || !!word.trim());
  return (
    <div style={{ display: 'grid', gap: 12, padding: '4px 0 4px 16px', borderLeft: '1px solid var(--border-1)' }}>
      <Segmented value={kind} onChange={(v) => setKind(v as Kind)} options={KINDS} />
      <div style={ROW}>
        <Field name="amount" label="Betrag" value={amount} onChange={setAmount} decimals={2} currency="CHF" required
          info="In Franken – eine Fremdwährung hier umrechnen." error={fe('amount')} />
        <Field name="vat" label="Davon MWST" value={vat} onChange={setVat} decimals={2} currency="CHF"
          info="Wie auf der Quittung, alle Sätze zusammen – die Firma holt sie zurück. Steht keine darauf, leer lassen." error={fe('vat')} />
        <DayField name="day" label="Datum der Quittung" value={on} onChange={setOn} max={today()} required error={fe('day')} />
        {kind === 'other' && (
          <Field name="word" label="Wofür" value={word} onChange={setWord} required maxLength={80}
            placeholder="z. B. Fachbuch" info="Steht im Lohnausweis unter 13.1.2." error={fe('word')} />
        )}
      </div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={!ready} onClick={go}>
          <Check size={15} />Bestätigen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onClose}>Abbrechen</button>
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
      {Object.entries(err.fields).filter(([k]) => !['amount', 'vat', 'day', 'word', 'kind'].includes(k))
        .map(([k, m]) => <ErrorText key={k} msg={m} />)}
    </div>
  );
}

/** Eine Quittung – das Dokument, wann abgelegt, bestätigt (mit Betrag) oder offen. */
function ExpenseRow({ e, view, todo, onConfirm }: {
  e: PayExpense; view: PersonPayView; todo: TodoItem[]; onConfirm?: () => void;
}) {
  const t = useT();
  const line = e.line_id != null ? view.lines.find((l) => l.id === e.line_id) : undefined;
  const mark = todo.filter((i) => i.key.endsWith(`:${e.document}`));
  return (
    <FactLine title={<DocLink nr={e.document} label={e.name || t('Spesenquittung')} />}
      state={e.line_id != null ? <Pill tone="done" label={t('Bestätigt')} />
        : <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
            <Pill tone="pending" label={t('Offen')} tip={t('Gezahlt wird, wenn die Administration sie bestätigt.')} />
            <TodoChip items={mark} /></span>}
      value={line ? <span style={{ color: 'var(--fg-3)' }}>{line.reason}</span> : undefined}
      date={t('abgelegt {wann}', { wann: when(e.created_at) })}
      actions={<>
        {line && <Amount value={line.amount} currency="CHF" />}
        {onConfirm && e.line_id == null && <ActionButton icon={Check} label="Bestätigen" onClick={onConfirm} />}
      </>} />
  );
}

/** Ein freier Teil je Quittung (`pay:expense-<…>`, Buchstaben und Ziffern). */
const freePart = () => `pay:expense-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

export function PayExpenses({ view, admin, todo = [], onConfirm, onFiled }: {
  view: PersonPayView;
  /** Der Admin bestätigt – `null` = bestätigt, sonst die Abweisung, wie sie kam. */
  admin?: boolean;
  todo?: TodoItem[];
  onConfirm?: (document: number, body: PayExpenseIn) => Promise<unknown>;
  /** Nach dem Ablegen einer Quittung (das Konto lädt seine Ansicht neu; im ERP `lib/feed`). */
  onFiled?: () => void;
}) {
  const t = useT();
  const [open, setOpen] = useState<number | null>(null);
  const [part, setPart] = useState<string | null>(null);
  return (
    <Sect title={t('Spesen')}
      info={t('Quittungen für Auslagen – abgelegt als Dokument, bezahlt mit der nächsten Abrechnung, sobald die Administration sie bestätigt.')}>
      {view.expenses.length ? (
        <div style={{ display: 'grid', gap: 8 }}>
          {view.expenses.map((e) => (
            <div key={e.document} style={{ display: 'grid', gap: 8 }}>
              <ExpenseRow e={e} view={view} todo={todo}
                onConfirm={admin && onConfirm ? () => setOpen(e.document) : undefined} />
              {open === e.document && onConfirm && (
                <ConfirmExpense e={e} onClose={() => setOpen(null)} onConfirm={(b) => onConfirm(e.document, b)} />
              )}
            </div>
          ))}
        </div>
      ) : <Quiet>{t('Noch keine Quittung.')}</Quiet>}
      <QuietButton icon={Upload} label={t('Quittung ablegen')} onClick={() => setPart(freePart())}
        tip={t('Scannen oder als Datei – sie wird ein Dokument mit Ihrem Schloss.')} />
      {part && (
        <DraftSheet onCancel={() => setPart(null)}
          seed={{ source: 'scan', art: 'Spesenquittung', hint: `pay.expense:${view.object_id}`,
                  target: { object_id: view.object_id, part, field: 'pay.expense', extra: {},
                            label: 'Spesen', lock: 'Spesenquittung' } }}
          onFiled={() => { setPart(null); todoChanged(); onFiled?.(); }} />
      )}
    </Sect>
  );
}

// ─── EO anmelden · Unfall melden · Quellensteuer ────────────────────────────────────────────────────────────

const REG_WORD = {
  eo: { title: 'EO anmelden', art: 'EO-Anmeldung',
    tip: 'Militär, Zivildienst oder Vaterschaft: der Lohn läuft, die EO steht der Firma zu – die Anmeldung bei der Ausgleichskasse ablegen.' },
  suva: { title: 'Unfall der Suva melden', art: 'Unfallmeldung',
    tip: 'Die Unfallmeldung an die Suva ablegen – das Taggeld zahlt die Firma mit dem Lohn, die Suva vergütet es.' },
  qst: { title: 'Bei der Quellensteuer anmelden', art: 'Anmeldung Quellensteuer',
    tip: 'Die Person ist quellensteuerpflichtig – binnen 8 Tagen beim Kanton anmelden und die Anmeldung ablegen.' },
} as const;

/** **Anmeldungen** – je offene Anmeldung (`PersonPayView.registrations`, nur Admin) eine Zeile
 *  mit Art und Spanne der Absenz und «Ablegen»; das Zeichen ist die Aufgabe dazu. */
export function PayRegistrations({ person, todo }: { person: number; todo: TodoItem[] }) {
  const { data } = useQuery({
    queryKey: qk.paySlips(person),
    queryFn: ({ signal }) => api.personPay(person, { signal }),
    meta: { what: 'Lohnabrechnungen' },
  });
  const [filing, setFiling] = useState<PayRegistration | null>(null);
  const rows = data?.registrations ?? [];
  if (!rows.length && !filing) return null;
  return (
    <Sect title="Anmeldungen" info="Was der Ausgleichskasse, der Suva bzw. dem Kanton (Quellensteuer) zu melden ist – erledigt, sobald das Dokument abgelegt ist.">
      <div style={{ display: 'grid', gap: 8 }}>
        {rows.map((r) => (
          <FactLine key={r.task} title={REG_WORD[r.kind].title}
            state={<span data-tip={REG_WORD[r.kind].tip} style={{ display: 'inline-flex' }}>
              <TodoChip items={todo.filter((i) => i.key === r.task)} /></span>}
            value={<span style={{ color: 'var(--fg-3)' }}>
              {r.due
                ? `pflichtig ab ${day(r.day)}${SEP}anmelden bis ${day(r.due)}`
                : `${r.label} ${r.day === r.until ? day(r.day) : `${dayShort(r.day)}–${day(r.until)}`}${SEP}erfasst ${when(r.since)}`}</span>}
            actions={<ActionButton icon={FilePlus2} label="Ablegen" onClick={() => setFiling(r)} />} />
        ))}
      </div>
      {filing && (
        <DraftSheet onCancel={() => setFiling(null)}
          seed={{ source: 'scan', art: REG_WORD[filing.kind].art,
                  target: { object_id: person, part: filing.part, field: 'staff.registration',
                            extra: {}, label: 'Anmeldung', lock: REG_WORD[filing.kind].art } }}
          onFiled={() => { setFiling(null); todoChanged(); }} />
      )}
    </Sect>
  );
}
