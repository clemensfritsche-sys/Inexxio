'use client';

import { useState, type ReactNode } from 'react';
import { ArrowLeftRight, BookOpen, CalendarCheck, ChartNoAxesColumn, ChevronDown, ChevronRight, Download, Package, PiggyBank, Receipt, Scale, TrendingUp, type LucideIcon } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, fieldsOf } from '@/lib/use-action';
import { saveFile } from '@/lib/save-file';
import { day, dayWritten, monthTitle, today } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import type { Ledger, LedgerGroup, LedgerMove, LedgerPart } from '@/types';
import { Card, SectionSep, TileRow, TodoAt } from '@/components/erp/detail-frame';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField, Field, SelectField } from '@/components/form/field';
import { Books } from './company-books';
import { MovePreview } from './company-move-preview';
import { YearEndPart } from './company-year-end';

const PARTS: Record<LedgerPart['key'], { word: string; sum: string; icon: LucideIcon }> = {
  profit: { word: 'Gewinn oder Verlust', sum: 'Verdient', icon: TrendingUp },
  assets: { word: 'Was wir haben', sum: 'Zusammen', icon: Package },
  debts: { word: 'Was wir schulden', sum: 'Zusammen', icon: Receipt },
  equity: { word: 'Eigenes Geld', sum: 'Zusammen', icon: PiggyBank },
};
/** Am PC stehen die Gruppen offen, am Handy zu – beim ersten Zeigen entschieden. */
const wide = () => window.matchMedia('(min-width: 720px)').matches;
const stack = (gap: number) => ({ display: 'flex', flexDirection: 'column', gap }) as const;
/** «seit 1. Januar» – oder seit dem ersten Tag, wenn das erste Geschäftsjahr kein Kalenderjahr ist. */
const since = (r: Ledger) => (r.since ? `seit ${dayWritten(r.since).replace(/ \d{4}$/, '')}` : 'seit dem Anfang');
const minus = (v: string) => (Number(v) < 0 ? `−${formatAmount(Math.abs(Number(v)))}` : formatAmount(v));

/**
 * ►►► **Bilanz und Gewinn einer Gesellschaft** (Buchhaltung 3) – nur für den Admin. ◄◄◄ Zuoberst drei Zahlen: verdient, auf der
 * Bank, eigenes Geld; dann, was fehlt oder nicht aufgeht, und die vier Teile. Ein Klick auf eine Zeile zeigt ihre Buchungen, von dort
 * geht es zum Beleg. Kein Soll und Haben: jede Zahl steht mit dem Vorzeichen, das man erwartet. Darunter die Bücher –
 * abschliessen, festschreiben – und das Umbuchen.
 */
export function CompanyLedger({ company }: { company: number }) {
  const [month, setMonth] = useState<string | null>(null);
  const { data: r, error } = useQuery({
    queryKey: qk.companyLedger(company, month), queryFn: ({ signal }) => api.companyLedger(company, month, { signal }),
    meta: { what: 'Bilanz und Gewinn' },
  });
  return (
    <>
      <SectionSep label="Bilanz und Gewinn" icon={Scale} jump anchor="bilanz" />
      <Card title="Stand" icon={ChartNoAxesColumn} wide
        info="Nur für den Admin. In Franken, gerechnet aus Belegen, Bank und Lohn. Der Abschluss mit dem Treuhänder kann davon abweichen.">
        {!r ? (error ? <ErrorText msg={error.message} /> : <Skeleton lines={8} />) : <>
          <div style={{ width: 240, maxWidth: '100%' }}>
            <SelectField name="month" label="Stand Ende" value={r.month} onChange={setMonth}
              options={r.months.map((m, i) => ({ value: m, label: i === 0 ? `${monthTitle(m)} (heute)` : monthTitle(m) }))} />
          </div>
          <Top r={r} />
        </>}
      </Card>
      {r && <>
        <TileRow cols="6-6">{r.parts.map((p) => <Part key={`${r.month}:${p.key}`} part={p} r={r} company={company} />)}</TileRow>
        <TodoAt part="abschluss" objectId={company}>
          <Card title="Jahresabschluss" icon={CalendarCheck} wide><YearEndPart company={company} /></Card>
        </TodoAt>
        <TileRow cols="6-6">
          <TodoAt part="buecher" objectId={company}>
            <Writing r={r} company={company} />
          </TodoAt>
          <Card title={`Umgebucht ${r.month.slice(0, 4)}`} icon={ArrowLeftRight} wide><Moves r={r} company={company} /></Card>
        </TileRow>
      </>}
    </>
  );
}

/** Die drei Zahlen – und was man dazu wissen muss, bevor man ihnen glaubt. */
function Top({ r }: { r: Ledger }) {
  const [open, setOpen] = useState(false);
  const Icon = open ? ChevronDown : ChevronRight;
  const loss = Number(r.profit) < 0;
  return (
    <div style={stack(12)}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '12px 40px' }}>
        <Big word={`${loss ? 'Verlust' : 'Verdient'} ${since(r)}`} value={r.profit} note={r.final ? undefined : 'vorläufig'} />
        <Big word="Auf der Bank" value={r.bank} />
        <Big word="Eigenes Geld" value={r.own} info="Was der Firma bliebe, wenn alles zu diesen Werten verkauft und jede Schuld bezahlt wäre." />
      </div>
      {r.warning && <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}><ErrorText msg={r.warning} />
        <InfoHint text="Kapitalverlust und Überschuldung, OR 725a und 725b." /></div>}
      {r.from_last_year && <Quiet>Darin sind CHF {minus(r.from_last_year)} aus dem Jahresabschluss davor. Die Rechnungen dazu heben das wieder auf.</Quiet>}
      {r.differences.map((d) => <span key={d} style={{ fontSize: 13, color: 'var(--warning)' }}>{d}</span>)}
      {r.unclear > 0 && <span style={{ fontSize: 13, color: 'var(--warning)' }}>
        {r.unclear === 1 ? 'Eine Bankzeile ist' : `${r.unclear} Bankzeilen sind`} noch zu klären, unter «Geld», Bank.</span>}
      {r.left_out.length > 0 && <div>
        <button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}
          style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><Icon size={13} />Noch nicht eingerechnet</button>
        {open && <ul style={{ margin: '6px 0 0', paddingLeft: 32, fontSize: 13, color: 'var(--fg-2)', listStyle: 'disc' }}>
          {r.left_out.map((t) => <li key={t}>{t}</li>)}</ul>}
      </div>}
    </div>
  );
}

function Big({ word, value, note, info }: { word: string; value: string; note?: string; info?: string }) {
  return (
    <div style={stack(2)}>
      <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>{joined([word, note])}{info && <> <InfoHint text={info} /></>}</span>
      <span className="ix-tnum" style={{ font: '600 24px var(--font-body)' }}>CHF {minus(value)}</span>
    </div>
  );
}

const ROW = { display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '8px 0', textAlign: 'left', fontSize: 13,
  color: 'var(--fg-1)', background: 'none', border: 'none', fontFamily: 'inherit' } as const;

/** Eine Zeile, die sich aufklappen lässt – Name links, Betrag rechts. */
function Fold({ word, amount, hint, depth = 0, start = false, children }: {
  word: string; amount: string; hint?: string | null; depth?: number; start?: boolean; children: ReactNode;
}) {
  const [open, setOpen] = useState(start);
  const Icon = open ? ChevronDown : ChevronRight;
  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', borderBottom: '1px solid var(--border-1)', paddingLeft: depth * 17 }}>
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} style={{ ...ROW, cursor: 'pointer', fontWeight: 400 }}>
          <Icon size={13} style={{ flex: 'none', color: 'var(--fg-3)' }} />
          <span style={{ minWidth: 0 }}>{word}</span>
          <span className="ix-tnum" style={{ marginLeft: 'auto', whiteSpace: 'nowrap' }}>{minus(amount)}</span>
        </button>
        <span style={{ width: 24, flex: 'none', textAlign: 'right' }}>{hint && <InfoHint text={hint} />}</span>
      </div>
      {open && children}
    </div>
  );
}

function Part({ part, r, company }: { part: LedgerPart; r: Ledger; company: number }) {
  const equity = part.key === 'equity';
  const total = equity ? r.own : part.key === 'profit' ? r.profit : part.amount;
  if (!part.groups.length && !equity) return null;
  return (
    <Card title={PARTS[part.key].word} icon={PARTS[part.key].icon} wide><div style={stack(2)}>
      {part.groups.map((g) => <Group key={g.key} group={g} month={r.month} company={company} start={wide()} />)}
      {equity && Number(r.before) !== 0 && <Plain word="Gewinn oder Verlust der Vorjahre" amount={r.before} />}
      {equity && <Plain word={`Verdient ${since(r)}`} amount={r.profit} />}
      <Plain word={part.key === 'profit' && Number(total) < 0 ? 'Verlust' : PARTS[part.key].sum} amount={total} strong />
    </div></Card>
  );
}

function Plain({ word, amount, strong }: { word: string; amount: string; strong?: boolean }) {
  return (
    <div style={{ ...ROW, fontWeight: strong ? 600 : 400, borderBottom: strong ? undefined : '1px solid var(--border-1)', paddingLeft: 21, paddingRight: 24 }}>
      <span>{word}</span><span className="ix-tnum" style={{ marginLeft: 'auto', whiteSpace: 'nowrap' }}>{minus(amount)}</span>
    </div>
  );
}

/** Eine Gruppe; steht nur ein Konto darin, führt sie gleich zu seinen Buchungen. */
function Group({ group: g, month, company, start }: { group: LedgerGroup; month: string; company: number; start: boolean }) {
  const only = g.lines.length === 1 ? g.lines[0] : null;
  if (only)
    return <Fold word={only.name} amount={only.amount} hint={only.hint}><Sheet company={company} account={only.account} month={month} /></Fold>;
  return (
    <Fold word={g.word} amount={g.amount} start={start}>
      {g.lines.map((l) => (
        <Fold key={l.account} word={l.name} amount={l.amount} hint={l.hint} depth={1}>
          <Sheet company={company} account={l.account} month={month} />
        </Fold>
      ))}
    </Fold>
  );
}

/** Die Buchungen eines Kontos in einem Monat: Anfang, jede mit ihrem Beleg, Ende. */
function Sheet({ company, account, month }: { company: number; account: number; month: string }) {
  const [at, setAt] = useState(month);
  const s = useQuery({
    queryKey: qk.ledgerSheet(company, account, at), queryFn: ({ signal }) => api.ledgerSheet(company, account, at, { signal }),
    meta: { what: 'Konto' },
  }).data;
  const small = { display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5, color: 'var(--fg-2)' } as const;
  const step = (n: number) => {
    const [y, m] = at.split('-').map(Number);
    const d = new Date(Date.UTC(y, m - 1 + n, 1));
    setAt(d.toISOString().slice(0, 7));
  };
  return (
    <div style={{ ...stack(6), padding: '10px 18px 12px 34px', borderBottom: '1px solid var(--border-1)' }}>
      <div style={{ display: 'flex', gap: 12, alignItems: 'baseline', fontSize: 12.5 }}>
        <button type="button" className="erp-linkbtn" onClick={() => step(-1)}>Monat davor</button>
        <span style={{ fontWeight: 600 }}>{monthTitle(at)}</span>
        {at < month && <button type="button" className="erp-linkbtn" onClick={() => step(1)}>Monat danach</button>}
      </div>
      {!s ? <Skeleton rows={2} /> : <>
        <div style={small}><span>Stand am Anfang</span><span className="ix-tnum" style={{ marginLeft: 'auto' }}>{minus(s.opening)}</span></div>
        {s.rows.map((row, n) => (
          <div key={n} style={small}>
            <span className="ix-tnum" style={{ color: 'var(--fg-3)' }}>{day(row.day)}</span>
            {row.object_id != null && <ObjId value={row.object_id} />}
            <span style={{ minWidth: 0 }}>{row.text}</span>
            <span className="ix-tnum" style={{ marginLeft: 'auto', whiteSpace: 'nowrap' }}>{Number(row.amount) > 0 ? '+' : ''}{minus(row.amount)}</span>
          </div>
        ))}
        <div style={{ ...small, fontWeight: 600, color: 'var(--fg-1)' }}><span>Stand am Ende</span>
          <span className="ix-tnum" style={{ marginLeft: 'auto' }}>{minus(s.closing)}</span></div>
      </>}
    </div>
  );
}

// ─── Umbuchen ───────────────────────────────────────────────────────────────────────────────────────

function Moves({ r, company }: { r: Ledger; company: number }) {
  const [adding, setAdding] = useState(false);
  return (
    <div style={stack(8)}>
      {!r.moves.length && !adding && <Quiet>Nichts umgebucht.</Quiet>}
      {r.moves.map((m) => <MoveRow key={m.id} move={m} company={company} />)}
      {adding ? <Rebook r={r} company={company} onDone={() => setAdding(false)} /> : (
        <div><button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setAdding(true)}
          data-tip="Einen Betrag auf eine andere Zeile legen, zum Beispiel bei falscher Kostenart"><ArrowLeftRight size={14} />Umbuchen</button></div>
      )}
    </div>
  );
}

function MoveRow({ move: m, company }: { move: LedgerMove; company: number }) {
  const [reason, setReason] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht zurückgenommen.');
  const go = () => run(() => api.undoLedgerMove(company, m.id, { reason: (reason ?? '').trim() }));
  return (
    <div style={{ ...stack(6), fontSize: 13, paddingBottom: 8, borderBottom: '1px solid var(--border-1)' }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap' }}>
        <span>Von «{m.origin}» auf «{m.to}»</span>
        <span style={{ color: 'var(--fg-3)' }}>{joined([day(m.day), m.reason, `Journal ${m.journal_no}`])}</span>
        <span className="ix-tnum" style={{ marginLeft: 'auto', fontWeight: 600 }}>{formatAmount(m.amount)}</span>
      </div>
      {reason === null
        ? <div><button type="button" className="erp-linkbtn" onClick={() => setReason('')}>Zurücknehmen</button></div>
        : <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
            <div style={{ flex: '1 1 220px' }}><Field name="reason" label="Warum zurücknehmen" value={reason} onChange={setReason} required maxLength={200} error={error} /></div>
            <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()} onClick={() => void go()}>Zurücknehmen</button>
            <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason(null)}>Abbrechen</button>
          </div>}
    </div>
  );
}

function Rebook({ r, company, onDone }: { r: Ledger; company: number; onDone: () => void }) {
  const [form, setForm] = useState({ day: today(), origin: '', to: '', amount: '', reason: '' });
  const [fields, setFields] = useState<Record<string, string>>({});
  const { busy, error, run } = useAction('Nicht umgebucht.');
  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));
  const accounts = [{ value: '', label: 'Bitte wählen' }, ...r.accounts.map((a) => ({ value: String(a.account), label: a.name }))];
  const go = async () => {
    setFields({});
    const got = await run(() => api.rebookLedger(company, { day: form.day, origin: Number(form.origin), to: Number(form.to),
      amount: form.amount.trim(), reason: form.reason.trim() }),
      (e) => setFields(fieldsOf(e)));
    if (got) onDone();
  };
  const ready = form.day && form.origin && form.to && form.amount.trim() && form.reason.trim();
  return (
    <div style={{ display: 'grid', gap: 12, padding: '4px 0 4px 16px', borderLeft: '1px solid var(--border-1)', maxWidth: 560 }}>
      <SelectField name="origin" label="Von" value={form.origin} onChange={set('origin')} options={accounts} required error={fields.origin ?? null}
        info="Wo der Betrag heute steht. Unten steht, was sich ändert." />
      <SelectField name="to" label="Auf" value={form.to} onChange={set('to')} options={accounts} required error={fields.to ?? null}
        info="Wo er hingehört. Bank, offene Rechnungen und MWST lassen sich nicht umbuchen – sie folgen den Belegen." />
      <Field name="amount" label="Betrag" value={form.amount} onChange={set('amount')} decimals={2} currency="CHF" required error={fields.amount ?? null} />
      <DayField name="day" label="Datum" value={form.day} onChange={set('day')} error={fields.day ?? null} />
      <Field name="reason" label="Grund" value={form.reason} onChange={set('reason')} required maxLength={200} error={fields.reason ?? null} />
      <MovePreview company={company} origin={form.origin} to={form.to} amount={form.amount} day={form.day} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !ready} onClick={() => void go()}>Umbuchen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onDone}>Abbrechen</button>
      </div>
      {error && !Object.keys(fields).some((k) => k in form) && <ErrorText msg={error} />}
    </div>
  );
}

// ─── Die Bücher: abschliessen, festschreiben ────────────────────────────────────────────

/** Abgeschlossen heisst: es kommt nichts mehr hinein. Festgeschrieben: auch die Buchungen stehen fest, mit Prüfsumme. */
function Writing({ r, company }: { r: Ledger; company: number }) {
  const post = useAction('Nicht festgeschrieben.');
  const ready = r.due > 0 && !r.halt;
  return (
    <Card title="Bücher" icon={BookOpen} wide>
      <Books company={company} isAdmin />
      <div style={stack(6)}>
        <span style={{ fontSize: 14 }}>{r.written ? <>Festgeschrieben bis <strong>{dayWritten(r.written)}</strong></> : 'Noch nichts festgeschrieben.'}{' '}
          <InfoHint text="Festgeschrieben heisst: jede Buchung ist gespeichert und mit einer Prüfsumme gesichert. Es geschieht beim Abschliessen von selbst, sobald nichts mehr fehlt." /></span>
        {r.halt && <span style={{ fontSize: 13, color: 'var(--warning)' }}>
          {r.due > 0 ? `${r.due === 1 ? 'Ein abgeschlossener Monat wartet' : `${r.due} abgeschlossene Monate warten`}: ` : ''}{r.halt}</span>}
        {ready && <div><button type="button" className="erp-actbtn erp-actbtn-primary" disabled={post.busy}
          onClick={() => void post.run(() => api.postLedger(company))}>Festschreiben</button></div>}
        {post.error && <ErrorText msg={post.error} />}
      </div>
      <Export r={r} company={company} />
    </Card>
  );
}

function Export({ r, company }: { r: Ledger; company: number }) {
  const { busy, error, run } = useAction('Nicht heruntergeladen.');
  const [own, setOwn] = useState<string | null>(null);
  const year = Number(own ?? r.export_years[0]);
  const go = async () => {
    const file = await run(() => api.ledgerExport(company, year));
    if (file) saveFile(file, `Buchhaltung-${year}.zip`);
  };
  return (
    <div style={stack(8)}>
      {r.export_years.length > 1 && <div style={{ width: 240, maxWidth: '100%' }}>
        <SelectField name="export-year" label="Geschäftsjahr" value={String(year)} onChange={setOwn}
          options={r.export_years.map((n) => ({ value: String(n), label: String(n) }))} /></div>}
      <div><button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={() => void go()}
        data-tip="Alle Buchungen mit Soll und Haben, Salden, Jahresabschluss, offene Rechnungen, Anlagen und jeder Beleg"><Download size={14} />Für den Treuhänder {year}</button></div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}
