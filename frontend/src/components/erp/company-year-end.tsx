'use client';

import { useState, type ReactNode } from 'react';
import { Check, ChevronDown, ChevronRight, CircleDashed, Download, FilePen, Plus, RotateCcw, X } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { saveFile } from '@/lib/save-file';
import { day, dayWritten } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import { YEAR_ROWS, type YearRow } from '@/lib/vocab';
import { findDocuments, type Choice } from '@/lib/find';
import type { YearCard, YearEnd, YearSource } from '@/types';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { DocLink, NO_ERROR, rejection, YesNo, type Rejection } from '@/components/erp/pay/pay-ui';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField, Field, SelectField } from '@/components/form/field';
import { MovePreview } from './company-move-preview';
import { YearNotesPart } from './company-year-notes';

const stack = (gap: number) => ({ display: 'flex', flexDirection: 'column', gap }) as const;
const line = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } as const;
const box = { ...stack(12), padding: '4px 0 12px 21px', maxWidth: 560 } as const;
const minus = (v: string) => (Number(v) < 0 ? `−${formatAmount(Math.abs(Number(v)))}` : formatAmount(v));
/** Der Kurs trägt mehr als zwei Stellen, jeder andere Punkt ist ein Betrag. */
const shown = (c: YearCard, v: string) => (c.item === 'rate' ? Number(v).toString() : minus(v));
const KINDS = Object.entries(YEAR_ROWS).map(([value, r]) => ({ value, label: r.word }));
type Kind = YearRow | 'free';

/**
 * ►►► **Der Jahresabschluss** (Buchhaltung 4) – im Abschnitt «Bilanz und Gewinn», nur für den Admin. ◄◄◄ Von oben nach unten: je
 * Punkt ein Satz, was das ERP rechnet und woraus, «Stimmt» oder ein eigener Betrag mit Grund; dann der Anhang, das Ergebnis und das
 * Papier (drucken, von Hand unterschreiben, genehmigen). Offen ist immer nur der nächste Punkt. Was noch fehlt, sagt der Server.
 */
export function YearEndPart({ company }: { company: number }) {
  const [year, setYear] = useState<number | null>(null);
  const { data: y, error } = useQuery({
    queryKey: qk.yearEnd(company, year), queryFn: ({ signal }) => api.yearEnd(company, year, { signal }), meta: { what: 'Jahresabschluss' },
  });
  if (!y) return error ? <ErrorText msg={error.message} /> : <Skeleton rows={2} />;
  return (
    <div style={stack(12)}>
      <div style={line}>
        {y.year != null && <span className="erp-mid">{y.year}</span>}
        {y.due && y.paper?.state !== 'approved' && <span style={{ fontSize: 12.5, color: 'var(--fg-3)' }}>bis {dayWritten(y.due)}</span>}
      </div>
      {y.year == null
        ? <Quiet>Noch nichts zu tun. Ab Dezember steht hier, was für den Abschluss des Jahres nötig ist.</Quiet>
        : <Opened key={y.year} y={y} year={y.year} company={company} />}
      {y.years.length > 1 && (
        <div style={{ maxWidth: 240 }}><SelectField name="year" label="Anderes Jahr" value={String(y.year)} onChange={(v) => setYear(Number(v))}
          options={y.years.map((n) => ({ value: String(n), label: String(n) }))} /></div>
      )}
      {(y.year == null || y.first) && y.paper?.state !== 'signed' && y.paper?.state !== 'approved' && <FirstYear y={y} company={company} />}
    </div>
  );
}

interface Part { y: YearEnd; year: number; company: number }

function Opened({ y, year, company }: Part) {
  const locked = y.paper?.state === 'signed' || y.paper?.state === 'approved';
  const next = y.cards.find((c) => c.state !== 'done')?.item ?? (y.notes_done ? null : 'notes');
  return (
    <>
      <div>
        {y.cards.map((c) => (
          <Line key={`${c.item}:${next === c.item}`} word={c.word} state={c.state} start={next === c.item && !locked}
            amount={c.amount != null ? shown(c, c.amount) : c.rows.length ? minus(String(c.rows.reduce((n, r) => n + Number(r.amount), 0))) : null}>
            <CardBody card={c} y={y} year={year} company={company} locked={locked} />
          </Line>
        ))}
        <Line key={`notes:${next === 'notes'}`} word="Angaben zum Anhang" state={y.notes_done ? 'done' : 'open'} start={next === 'notes' && !locked}>
          <YearNotesPart y={y} year={year} company={company} locked={locked} />
        </Line>
      </div>
      <Result y={y} open={!!next} />
      <PaperPart y={y} year={year} company={company} ready={!next && !y.halts.length} />
    </>
  );
}

const MARK = {
  done: { icon: Check, color: 'var(--success)', word: 'Erledigt' },
  open: { icon: CircleDashed, color: 'var(--fg-3)', word: 'Offen' },
  again: { icon: RotateCcw, color: 'var(--warning)', word: 'Noch einmal ansehen' },
} as const;

/** Ein Punkt als Zeile: Stand, Wort, Betrag – aufgeklappt, was zu tun ist. */
function Line({ word, state, amount, start, children }: {
  word: string; state: YearCard['state']; amount?: string | null; start: boolean; children: ReactNode;
}) {
  const [open, setOpen] = useState(start);
  const Icon = open ? ChevronDown : ChevronRight;
  const m = MARK[state];
  return (
    <div style={{ borderBottom: '1px solid var(--border-1)' }}>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
        style={{ ...line, flexWrap: 'nowrap', width: '100%', padding: '8px 0', background: 'none', border: 'none', cursor: 'pointer',
          textAlign: 'left', fontFamily: 'inherit', fontSize: 14, color: 'var(--fg-1)' }}>
        <Icon size={13} style={{ flex: 'none', color: 'var(--fg-3)' }} />
        <span style={{ minWidth: 0 }}>{word}</span>
        <span style={{ ...line, marginLeft: 'auto', flexWrap: 'nowrap', whiteSpace: 'nowrap' }}>
          {amount != null && <span className="ix-tnum">{amount}</span>}
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 12.5, color: m.color }}>
            <m.icon size={14} />{state !== 'done' && m.word}</span>
        </span>
      </button>
      {open && <div style={box}>{children}</div>}
    </div>
  );
}

// ─── Ein Punkt ──────────────────────────────────────────────────────────────────────────────────────

function CardBody({ card: c, y, year, company, locked }: Part & { card: YearCard; locked: boolean }) {
  const lists = c.item === 'cutoff' || c.item === 'free';
  return (
    <>
      <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>{c.text}</span>
      {c.reason && <Quiet>Grund: {c.reason}</Quiet>}
      {c.gaps.map((g) => <span key={g} style={{ fontSize: 13, color: 'var(--warning)' }}>{g}</span>)}
      {lists ? <Rows card={c} y={y} year={year} company={company} locked={locked} /> : <Sources rows={c.sources} />}
      {c.item === 'stock' && <Counting year={year} company={company} />}
      {!locked && c.item !== 'free' && <Decide card={c} year={year} company={company} />}
    </>
  );
}

/** «So gerechnet» – die Zeilen hinter dem Vorschlag. */
function Sources({ rows }: { rows: YearSource[] }) {
  const [open, setOpen] = useState(false);
  if (!rows.length) return null;
  const Icon = open ? ChevronDown : ChevronRight;
  return (
    <div style={stack(6)}>
      <div><button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}
        style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><Icon size={13} />So gerechnet ({rows.length})</button></div>
      {open && rows.map((r, n) => (
        <div key={n} style={{ ...line, alignItems: 'baseline', fontSize: 12.5, color: 'var(--fg-2)' }}>
          {r.object_id != null && <ObjId value={r.object_id} />}
          <span style={{ minWidth: 0 }}>{r.text}</span>
          <span className="ix-tnum" style={{ marginLeft: 'auto', whiteSpace: 'nowrap' }}>{r.amount != null ? minus(r.amount) : 'ohne Preis'}</span>
        </div>
      ))}
    </div>
  );
}

function Counting({ year, company }: { year: number; company: number }) {
  const { busy, error, run } = useAction('Nicht heruntergeladen.');
  const go = async () => {
    const file = await run(() => api.countingList(company, year));
    if (file) saveFile(file, `Zaehlliste-${year}.csv`);
  };
  return (
    <div><button type="button" className="erp-linkbtn" disabled={busy} onClick={() => void go()}
      style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }} data-tip="Was laut ERP da ist, mit einer leeren Spalte zum Zählen">
      <Download size={13} />Zählliste</button>{error && <ErrorText msg={error} />}</div>
  );
}

/** «Stimmt» übernimmt den Vorschlag; «Ändern» nimmt einen eigenen Betrag mit Grund. Ohne Vorschlag steht das Feld gleich da. */
function Decide({ card: c, year, company }: { card: YearCard; year: number; company: number }) {
  const cutoff = c.item === 'cutoff';
  const [own, setOwn] = useState(false);
  const [amount, setAmount] = useState(c.amount ?? '');
  const [reason, setReason] = useState(c.reason ?? '');
  const [bad, setBad] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction('Nicht gespeichert.');
  const form = !cutoff && (own || c.proposal == null);
  const go = async (body: { amount?: string; reason?: string }) => {
    setBad(NO_ERROR);
    if (await run(() => api.decideYearCard(company, year, c.item, body), (e) => setBad(rejection(e, 'Nicht gespeichert.')))) setOwn(false);
  };
  return (
    <>
      {form && c.stands != null && <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>
        In den Büchern steht heute <span className="ix-tnum">CHF {minus(c.stands)}</span>. Der Betrag hier ersetzt das; weicht er ab, gehört ein Grund dazu.</span>}
      {form && <>
        <Field name="amount" label={c.item === 'rate' ? 'CHF je EUR' : 'Betrag'} value={amount} onChange={setAmount} required
          {...(c.item === 'rate' ? { decimals: 6 } : { decimals: 2, currency: 'CHF', signed: c.item === 'social' })} error={bad.fields.amount ?? null} />
        <Field name="reason" label="Woher ist der Betrag" value={reason} onChange={setReason} maxLength={200} error={bad.fields.reason ?? null}
          info="Zum Beispiel «gezählt am 1. Januar» oder «Schlussabrechnung SVA». Ohne Änderung nicht nötig." />
      </>}
      <div style={line}>
        {form
          ? <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim()}
              onClick={() => void go({ amount: amount.trim(), reason: reason.trim() })}>Übernehmen</button>
          : (c.state !== 'done' || cutoff) && <button type="button" className={`erp-actbtn erp-actbtn-${c.state === 'done' || c.doubt ? 'neutral' : 'primary'}`}
              disabled={busy || c.state === 'done'} onClick={() => void go({})}>
              {cutoff ? c.state === 'done' ? 'Geprüft' : 'Alles geprüft' : `Stimmt, CHF ${minus(c.proposal ?? '0')}`}</button>}
        {!cutoff && c.proposal != null && (
          <button type="button" className={`erp-actbtn erp-actbtn-${c.doubt && !own && c.state !== 'done' ? 'primary' : 'neutral'}`} onClick={() => { setOwn(!own); setBad(NO_ERROR); }}>{own ? 'Abbrechen' : 'Ändern'}</button>)}
      </div>
      {bad.msg && <ErrorText msg={bad.msg} />}
    </>
  );
}

// ─── Zeilen: Rechnungen über Neujahr, Buchungen des Treuhänders ─────────────────────────────────────

function Rows({ card: c, y, year, company, locked }: Part & { card: YearCard; locked: boolean }) {
  const [form, setForm] = useState<YearSource | 'new' | null>(null);
  const { busy, error, run } = useAction('Nicht entfernt.');
  return (
    <>
      {c.rows.map((r) => (
        <div key={r.id} style={{ ...line, alignItems: 'baseline', fontSize: 13 }}>
          <span style={{ minWidth: 0 }}>{r.text}</span>
          <span style={{ color: 'var(--fg-3)' }}>{joined([r.word, c.item === 'free' && r.back ? 'geht am 1. Januar zurück' : null])}</span>
          <span className="ix-tnum" style={{ marginLeft: 'auto' }}>{minus(r.amount)}</span>
          {!locked && <button type="button" className="erp-linkbtn" disabled={busy} aria-label={`${r.text} entfernen`} data-tip="Entfernen"
            onClick={() => void run(() => api.removeYearRow(company, year, r.id))}><X size={13} /></button>}
        </div>
      ))}
      {error && <ErrorText msg={error} />}
      {!locked && c.sources.length > 0 && <span className="ix-micro">Gehört eines davon ins andere Jahr?</span>}
      {!locked && c.sources.map((s) => (
        <div key={`${s.kind}:${s.ref}`} style={stack(6)}>
          <div style={{ ...line, alignItems: 'baseline', fontSize: 13 }}>
            {s.object_id != null && <ObjId value={s.object_id} />}
            <span style={{ minWidth: 0 }}>{s.text}</span>
            <button type="button" className="erp-linkbtn" style={{ marginLeft: 'auto' }} onClick={() => setForm(form === s ? null : s)}>
              {form === s ? 'Abbrechen' : 'Aufnehmen'}</button>
          </div>
          {form === s && <RowForm y={y} year={year} company={company} from={s} free={false} onDone={() => setForm(null)} />}
        </div>
      ))}
      {!locked && (form === 'new'
        ? <RowForm y={y} year={year} company={company} from={null} free={c.item === 'free'} onDone={() => setForm(null)} />
        : <div><button type="button" className="erp-linkbtn" onClick={() => setForm('new')}
            style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><Plus size={13} />{c.item === 'free' ? 'Buchung' : 'Weitere Zeile'}</button></div>)}
    </>
  );
}

function RowForm({ y, year, company, from, free, onDone }: Part & { from: YearSource | null; free: boolean; onDone: () => void }) {
  // Bei «schon bezahlt» und «schon verrechnet» gehört nur ein Teil ins neue Jahr – den sagt der Mensch, nicht die ganze Rechnung.
  const part = from?.kind === 'prepaid' || from?.kind === 'ahead';
  const [f, setF] = useState({ kind: (free ? 'free' : from?.kind ?? 'late') as Kind, amount: part ? '' : from?.amount ?? '', reason: from?.text.slice(0, 200) ?? '',
    account: from?.account != null ? String(from.account) : '', origin: '', to: '', back: false });
  const [bad, setBad] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction('Nicht gespeichert.');
  const set = <K extends keyof typeof f>(k: K) => (v: (typeof f)[K]) => setF((x) => ({ ...x, [k]: v }));
  const pick = (rows: YearEnd['costs']) => [{ value: '', label: 'Bitte wählen' }, ...rows.map((a) => ({ value: String(a.account), label: a.name }))];
  const costs = f.kind === 'late' || f.kind === 'prepaid';
  const go = async () => {
    setBad(NO_ERROR);
    const body = { kind: f.kind, amount: f.amount.trim(), reason: f.reason.trim(), back: free && f.back,
      ...(costs && f.account ? { account: Number(f.account) } : {}), ...(free ? { origin: Number(f.origin), to: Number(f.to) } : {}),
      ...(from?.ref ? { ref: from.ref } : {}) };
    if (await run(() => api.addYearRow(company, year, body), (e) => setBad(rejection(e, 'Nicht gespeichert.')))) onDone();
  };
  const ready = f.amount.trim() && f.reason.trim() && (!costs || f.account) && (!free || (f.origin && f.to));
  const at = (k: string) => bad.fields[k] ?? null;
  return (
    <div style={{ ...stack(12), padding: '4px 0 4px 16px', borderLeft: '1px solid var(--border-1)' }}>
      {!free && !from && <SelectField name="kind" label="Was ist es" value={f.kind} onChange={(v) => set('kind')(v as Kind)} options={KINDS} error={at('kind')}
        info={f.kind === 'free' ? undefined : `Zum Beispiel: ${YEAR_ROWS[f.kind].text}`} />}
      {costs && <SelectField name="account" label="Welche Kosten" value={f.account} onChange={set('account')} options={pick(y.costs)} required error={at('account')} />}
      {free && <>
        <SelectField name="origin" label="Von" value={f.origin} onChange={set('origin')} options={pick(y.accounts)} required error={at('origin')}
          info="Wo der Betrag heute steht. Unten steht, was sich ändert." />
        <SelectField name="to" label="Auf" value={f.to} onChange={set('to')} options={pick(y.accounts)} required error={at('to')}
          info="Wo er hingehört." />
        <YesNo label="Am 1. Januar zurück" value={f.back} onChange={set('back')} info="Ja bei einer Abgrenzung, die im neuen Jahr wieder aufgeht. Eine Rückstellung bleibt: Nein." />
      </>}
      <Field name="amount" label={f.kind === 'prepaid' || f.kind === 'ahead' ? 'Davon gilt fürs neue Jahr, ohne MWST' : 'Betrag ohne MWST'}
        info={part && from?.amount ? `${from.ref?.startsWith('y') ? 'Im Vorjahr waren es' : 'Die ganze Rechnung ist'} CHF ${minus(from.amount)}.` : undefined}
        value={f.amount} onChange={set('amount')} decimals={2} currency="CHF" required error={at('amount')} />
      <Field name="reason" label="Was ist es genau" value={f.reason} onChange={set('reason')} required maxLength={200} error={at('reason')} />
      {free && <MovePreview company={company} origin={f.origin} to={f.to} amount={f.amount} year={year} />}
      <div style={line}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !ready} onClick={() => void go()}>Hinzufügen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onDone}>Abbrechen</button>
      </div>
      {bad.msg && <ErrorText msg={bad.msg} />}
    </div>
  );
}

// ─── Ergebnis, Papier, Genehmigung ──────────────────────────────────────────────────────────────────

function Result({ y, open }: { y: YearEnd; open: boolean }) {
  if (y.profit == null || y.own == null) return null;
  const loss = Number(y.profit) < 0;
  return (
    <div style={stack(6)}>
      <span style={{ fontSize: 14 }}>
        {loss ? 'Verlust' : 'Gewinn'} {open ? 'bisher' : 'nach Steuern'} <strong className="ix-tnum">CHF {minus(String(Math.abs(Number(y.profit))))}</strong>, eigenes Geld{' '}
        <strong className="ix-tnum">CHF {minus(y.own)}</strong></span>
      {y.capital_loss && <ErrorText msg={Number(y.own) < 0
        ? 'Die Firma ist überschuldet: Sie schuldet mehr, als sie hat. Sofort mit dem Treuhänder reden, sonst muss das Gericht benachrichtigt werden (OR 725b).'
        : 'Mehr als die Hälfte des Kapitals ist weg. Vor der Genehmigung prüft ein zugelassener Revisor die Jahresrechnung – jetzt mit dem Treuhänder reden (OR 725a).'} />}
      {y.vat_check && <span style={{ fontSize: 13, color: 'var(--warning)' }}>
        Umsatz in der Buchhaltung CHF {minus(y.vat_check.books)}, in der MWST CHF {minus(y.vat_check.vat)}. Den Unterschied mit dem Treuhänder ansehen.</span>}
    </div>
  );
}

function PaperPart({ y, year, company, ready }: Part & { ready: boolean }) {
  const make = useAction('Nicht erstellt.');
  const [asked, setAsked] = useState(false);
  const go = () => (y.ask && !asked ? setAsked(true) : void make.run(() => api.makeYearPaper(company, year, { sure: asked })));
  const p = y.paper;
  if (!p) return null;
  const papers = <span style={line}>
    {p.document != null && <DocLink nr={p.document} label="Jahresrechnung" />}
    {p.signed != null && <DocLink nr={p.signed} label="Unterschrieben" />}
  </span>;
  if (p.state === 'approved')
    return <div style={stack(6)}><span style={{ fontSize: 14 }}>Genehmigt am {day(p.approved)}.</span>{papers}</div>;
  if (p.state === 'signed') return <div style={stack(12)}>{papers}<Approve y={y} year={year} company={company} /><Reopen year={year} company={company} /></div>;
  const word = p.state === 'waiting' ? 'Jahresrechnung öffnen, drucken, von Hand unterschreiben und dort mit «Unterschriebenes Papier ablegen» scannen.'
    : p.state === 'changed' ? 'Seit dem Drucken hat sich etwas geändert. Das alte Papier wegwerfen und neu erstellen.' : null;
  return (
    <div style={stack(8)}>
      {y.halts.length > 0 && <div style={stack(4)}>
        <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>Vor der Jahresrechnung fehlt noch:</span>
        <ul style={{ margin: 0, paddingLeft: 21, fontSize: 13, color: 'var(--fg-2)', listStyle: 'disc' }}>{y.halts.map((h) => <li key={h}>{h}</li>)}</ul>
      </div>}
      {word && <span style={{ fontSize: 13, color: p.state === 'changed' ? 'var(--warning)' : 'var(--fg-2)' }}>{word}</span>}
      {p.state === 'waiting' && papers}
      {ready && p.state !== 'waiting' && asked && y.ask && <span style={{ fontSize: 13, color: 'var(--warning)' }}>{y.ask}</span>}
      {ready && p.state !== 'waiting' && <div style={line}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={make.busy} onClick={go}><FilePen size={15} />
          {asked && y.ask ? 'Stimmt so, trotzdem erstellen' : `Jahresrechnung ${year} erstellen`}</button>
        {asked && y.ask && <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setAsked(false)}>Abbrechen</button>}
      </div>}
      {make.error && <ErrorText msg={make.error} />}
    </div>
  );
}

function Approve({ y, year, company }: Part) {
  const [on, setOn] = useState('');
  const [review, setReview] = useState<Choice | null>(null);
  const [bad, setBad] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction('Nicht gespeichert.');
  const go = () => run(() => api.approveYear(company, year, { day: on, review: review?.object_id ?? null }), (e) => setBad(rejection(e, 'Nicht gespeichert.')));
  return (
    <div style={{ ...stack(12), maxWidth: 420 }}>
      <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>Jetzt genehmigt sie die Gesellschafterversammlung (Protokoll ablegen).{' '}
        {Number(y.reserve ?? 0) > 0 && <>Dabei gehen CHF {minus(y.reserve!)} in die gesetzliche Reserve, der Rest bleibt in der Firma.{' '}
          <InfoHint text="5 % des Gewinns, bis die Reserven die Hälfte des Stammkapitals erreichen (OR 672). Eine Dividende bespricht man vorher mit dem Treuhänder." /></>}</span>
      <DayField name="day" label="Tag der Versammlung" value={on} onChange={setOn} error={bad.fields.day ?? null} />
      {y.capital_loss && <ObjectSelect<Choice> label="Bericht des Revisors" value={review?.object_id ?? null} selected={review} kind="object"
        find={findDocuments} onChange={(_, d) => setReview(d)} placeholder="Dokument – Nummer oder Name" error={bad.fields.review ?? null} />}
      <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>Danach lässt sich das Jahr nicht mehr öffnen.</span>
      <div><button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !on} onClick={() => void go()}>
        {on ? `Genehmigt am ${day(on)}` : 'Genehmigt'}</button></div>
      {bad.msg && <ErrorText msg={bad.msg} />}
    </div>
  );
}

function Reopen({ year, company }: { year: number; company: number }) {
  const [reason, setReason] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht geöffnet.');
  if (reason === null) return <div><button type="button" className="erp-linkbtn" onClick={() => setReason('')}>Neu öffnen</button></div>;
  return (
    <div style={{ ...stack(12), maxWidth: 420 }}>
      <Field name="reason" label="Warum neu öffnen" value={reason} onChange={setReason} required maxLength={200} error={error}
        info="Danach lässt sich wieder ändern, und es braucht ein neues Papier mit neuer Unterschrift." />
      <div style={line}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()}
          onClick={() => void run(() => api.reopenYear(company, year, { reason: reason.trim() }))}>Neu öffnen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason(null)}>Abbrechen</button>
      </div>
    </div>
  );
}

/** Das erste Geschäftsjahr darf länger sein als ein Kalenderjahr – vom Eintrag im Handelsregister bis zum 31. Dezember danach. */
function FirstYear({ y, company }: { y: YearEnd; company: number }) {
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState(y.first_start ?? '');
  const [end, setEnd] = useState(y.first_end ?? '');
  const [bad, setBad] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction('Nicht gespeichert.');
  const go = async () => {
    setBad(NO_ERROR);
    if (await run(() => api.setFirstYear(company, { start: start || null, end: end || null }), (e) => setBad(rejection(e, 'Nicht gespeichert.')))) setOpen(false);
  };
  return (
    <div style={stack(8)}>
      <div style={{ ...line, fontSize: 13 }}>
        <span style={{ color: 'var(--fg-2)' }}>Erstes Geschäftsjahr: {y.first_start && y.first_end ? `${day(y.first_start)} bis ${day(y.first_end)}` : 'das Kalenderjahr'}</span>
        <button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Abbrechen' : 'Ändern'}</button>
      </div>
      {open && <div style={{ ...stack(12), maxWidth: 420 }}>
        <DayField name="start" label="Eintrag im Handelsregister" value={start} onChange={setStart} error={bad.fields.start ?? null}
          info="Leer, wenn schon das erste Geschäftsjahr ein Kalenderjahr war." />
        <DayField name="end" label="Ende des ersten Geschäftsjahrs" value={end} onChange={setEnd} error={bad.fields.end ?? null}
          info="Der 31. Dezember, wie es in den Statuten oder im Gründungsbeschluss steht. Ein langes erstes Jahr vorher beim Steueramt anfragen." />
        <div><button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={() => void go()}>Speichern</button></div>
        {bad.msg && <ErrorText msg={bad.msg} />}
      </div>}
    </div>
  );
}
