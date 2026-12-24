'use client';

import { useState } from 'react';
import { Check, X } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, fieldOf } from '@/lib/use-action';
import { jumpToPart } from '@/lib/jump';
import { day } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import { findDocuments } from '@/lib/find';
import type { BankChoices, BankLine } from '@/types';
import { ErrorText } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { SearchSelect } from '@/components/erp/search-select';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Field, SelectField } from '@/components/form/field';

type Ask = Parameters<typeof api.explainBankLine>[2];
type Doc = { object_id: number; name: string };
const quiet = { fontSize: 12, color: 'var(--fg-3)', overflowWrap: 'anywhere' } as const;
/** Ein Name in einer Geldzeile bricht um, statt am Handy abgeschnitten zu sein. */
export const WRAPS = { whiteSpace: 'normal', overflowWrap: 'anywhere' } as const;
const column = { display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 560 } as const;

/** Eine Erklärung schicken: die Antwort ist die ganze Bank; die Zeilen lädt der Feed-Plan nach. */
function useExplain(company: number, line: number) {
  const qc = useQueryClient();
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht gebucht.');
  const go = async (body: Ask) => {
    setField(null);
    const got = await run(() => api.explainBankLine(company, line, body), (e) => setField(fieldOf(e)));
    if (got) qc.setQueryData(qk.companyBank(company), got);
    return !!got;
  };
  return { busy, error, field, go };
}

/**
 * ►►► **Eine Bankzeile und was sie ist** (Buchhaltung 2b). ◄◄◄ Schon klar: das Wort, der Satz, das Journal, «Zurücknehmen» mit Grund.
 * Noch offen: höchstens ein Vorschlag des Servers mit «Bestätigen» – oder «Erklären». Gebucht wird nur, was ein Mensch bestätigt.
 */
export function BankRow({ line: l, currency, company }: { line: BankLine; currency: string; company: number }) {
  const [asking, setAsking] = useState(false);
  const out = Number(l.amount) < 0;
  const extra = joined([l.reversal ? 'Storno der Bank' : null, l.party ? l.text : null, l.reference ? `Ref. ${l.reference}` : null,
    l.value_day !== l.day ? `Valuta ${day(l.value_day)}` : null, l.journal_no != null ? `Zahlung gebucht, Journal ${l.journal_no}` : null]);
  return (
    <div style={{ padding: '8px 0', borderTop: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 4 }}>
      <LedgerRow ident={<span style={{ ...WRAPS, color: 'var(--fg-1)' }}>{l.party ?? l.text ?? 'Ohne Angabe der Bank'}</span>} date={day(l.day)}
        amount={<Amount value={String(Math.abs(Number(l.amount)))} sign={out ? '−' : undefined} currency={currency} />} />
      {extra && <span style={{ ...quiet, color: l.reversal ? 'var(--warning)' : 'var(--fg-3)' }}>{extra}</span>}
      {l.explained && <Explained company={company} said={l.explained} />}
      {l.open && !asking && <Open company={company} line={l} onAsk={() => setAsking(true)} />}
      {l.open && asking && <Explain company={company} line={l} currency={currency} onDone={() => setAsking(false)} />}
    </div>
  );
}

function Explained({ company, said }: { company: number; said: NonNullable<BankLine['explained']> }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht zurückgenommen.');
  const go = async () => {
    const got = await run(() => api.undoBankExplanation(company, said.id, (reason ?? '').trim()));
    if (got) qc.setQueryData(qk.companyBank(company), got);
  };
  return (
    <>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'baseline' }}>
        <span style={{ fontSize: 12.5, color: 'var(--fg-2)' }}>
          {joined([said.label, said.note, said.fee != null ? `Gebühr ${formatAmount(said.fee)}` : null, said.journal.length ? `Journal ${said.journal.join(', ')}` : null])}
        </span>
        {said.document != null && <ObjId value={said.document} />}
        {reason === null && <button type="button" className="erp-linkbtn" onClick={() => setReason('')}>Zurücknehmen</button>}
      </div>
      {reason !== null && (
        <div style={{ ...column, paddingTop: 4 }}>
          <Field name="reason" label="Was war falsch?" value={reason} onChange={setReason} required maxLength={200} autoFocus
            error={error} onEnter={() => void go()} info="Was dabei gebucht wurde, wird gegengebucht. Das Original bleibt." />
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()} onClick={() => void go()}>Zurücknehmen</button>
            <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason(null)}>Abbrechen</button>
          </div>
        </div>
      )}
    </>
  );
}

/** Offen: der Vorschlag mit einem Klick – oder selbst erklären. */
function Open({ company, line, onAsk }: { company: number; line: BankLine; onAsk: () => void }) {
  const { busy, error, go } = useExplain(company, line.id);
  const s = line.suggestion;
  return (
    <>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, color: s ? 'var(--fg-2)' : 'var(--warning)' }}>
          {!s ? 'Zu klären' : s.other_name ? `Gleicher Betrag, anderer Name: ${joined([s.label, s.about, s.note])}`
            : `Vermutlich ${joined([s.label, s.about, s.note])}`}
        </span>
        {s && (
          <button type="button" className={`erp-actbtn ${s.other_name ? 'erp-actbtn-neutral' : 'erp-actbtn-primary'}`} disabled={busy}
            onClick={() => void go({ word: s.word, events: s.events, pays: s.pays, over: false, line: s.line, note: s.note })}>
            <Check size={14} />Bestätigen
          </button>
        )}
        <button type="button" className={s ? 'erp-linkbtn' : 'erp-actbtn erp-actbtn-neutral'} onClick={onAsk}>{s ? 'Etwas anderes' : 'Erklären'}</button>
      </div>
      {error && <ErrorText msg={error} />}
    </>
  );
}

/** **Bezahlt, aber keine Rechnung im ERP** – der häufigste Grund, warum eine Belastung nichts vorschlägt. Der Weg steht einmal über den
 *  Zeilen, und nur, wenn er einer hilft: nicht bei einem Vorschlag und nicht bei einer Gebühr der Bank (sie nennt keinen Empfänger). */
export function BillHint({ lines }: { lines: BankLine[] }) {
  if (!lines.some((l) => l.open && !l.suggestion && !l.reversal && l.party && Number(l.amount) < 0)) return null;
  return (
    <span style={quiet}>
      Eine Rechnung oder Quittung? Zuerst unter{' '}
      <button type="button" className="erp-linkbtn" onClick={() => jumpToPart('ausgaben')}>Ausgaben</button>
      {' '}buchen (oder am Auftrag, zu dem sie gehört), dann steht sie hier zur Wahl.
    </span>
  );
}

/** Was es sein kann: zuerst, was im ERP schon steht oder offen ist, dann die Wörter der freien Buchung. */
function kindsOf(c: BankChoices) {
  return [
    ...(c.payroll ? [{ value: 'payroll', label: 'Lohnlauf' }] : []),
    ...(c.payments.length ? [{ value: 'payment', label: 'Zahlung, schon erfasst' }] : []),
    ...(c.invoices.length ? [{ value: 'invoice', label: 'Offene Rechnung' }] : []),
    ...(c.cards.length ? [{ value: 'payout', label: 'Auszahlung der Kartenzahlungen' }] : []),
    ...(c.lines.length ? [{ value: 'transfer', label: 'Anderes Bankkonto' }] : []),
    ...(c.returns.length ? [{ value: 'returned', label: 'Eine Zahlung kam zurück' }] : []),
    ...c.words.map((w) => ({ value: w.key, label: w.word })),
  ];
}

function Explain({ company, line, currency, onDone }: { company: number; line: BankLine; currency: string; onDone: () => void }) {
  const choices = useQuery({
    queryKey: qk.bankChoices(company, line.id), queryFn: ({ signal }) => api.bankChoices(company, line.id, { signal }), meta: { what: 'Auswahl' },
  }).data;
  const [word, setWord] = useState('');
  const [events, setEvents] = useState<number[]>([]);
  const [pick, setPick] = useState('');
  const [pays, setPays] = useState<string[]>([]);
  const [over, setOver] = useState(false);
  const [amount, setAmount] = useState('');
  const [note, setNote] = useState('');
  const [doc, setDoc] = useState<Doc | null>(null);
  const { busy, error, field, go } = useExplain(company, line.id);
  if (!choices) return <Skeleton rows={2} />;
  const free = choices.words.find((w) => w.key === word);
  const chosen = word === 'invoice' ? chosenOf(choices.invoices, pays) : [];
  const foreign = chosen.find((i) => i.currency !== currency);
  const many = word === 'payment' ? choices.payments : word === 'payout' ? choices.cards : [];
  // Zwei Zeilen gehören zusammen: die auf dem anderen Konto, oder die frühere, deren Betrag zurückkam.
  const pairs = word === 'transfer' ? choices.lines : word === 'returned' ? choices.returns : null;
  const ready = !!word && (many.length ? events.length > 0 : word === 'invoice' ? chosen.length > 0 && (!foreign || !!amount.trim())
    : pairs ? !!pick : !free?.note || !!note.trim());
  const choose = (w: string) => { setWord(w); setEvents([]); setPick(''); setPays([]); setOver(false); setAmount(''); };
  const send = async () => {
    const ok = await go({
      word, events, pays: chosen.map(({ voucher, bill }) => ({ voucher, bill })), over, line: pairs ? Number(pick) : null,
      amount: foreign ? amount.trim() : null, note: note.trim() || null, document: doc?.object_id ?? null,
    });
    if (ok) onDone();
  };
  const at = (f: string) => (field === f ? error : null);
  const drawn = ['word', 'line', 'amount', 'note', 'document'].includes(field ?? '');
  return (
    <div style={{ ...column, padding: '4px 0' }}>
      <SelectField name="word" label="Was ist das?" value={word} onChange={choose} required error={at('word')}
        options={[{ value: '', label: 'Bitte wählen' }, ...kindsOf(choices)]} />
      {free && <span style={quiet}>{free.hint}</span>}
      {many.length > 0 && <Many rows={many} chosen={events} onChange={setEvents} currency={currency} line={line} fee={word === 'payout'} />}
      {word === 'invoice' && (
        <Invoices all={choices.invoices} chosen={pays} onChange={(p) => { setPays(p); setOver(false); }} currency={currency}
          line={line} over={over} onOver={setOver} refused={field === 'over'} />
      )}
      {foreign && <Field name="amount" label="Damit bezahlt" value={amount} onChange={setAmount} decimals={2} currency={foreign.currency}
        required error={at('amount')} info="Wie viel der Rechnung damit bezahlt ist, in ihrer Währung." />}
      {pairs && (
        <SearchSelect label={word === 'transfer' ? 'Welche Zeile auf dem anderen Konto?' : 'Welche Zahlung kam zurück?'} value={pick}
          onChange={setPick} placeholder={word === 'transfer' ? 'Betrag oder Konto' : 'Name oder Tag'} error={at('line')}
          options={pairs.map((o) => ({ value: String(o.id), label: joined([o.about, day(o.day), `${formatAmount(o.amount)} ${o.currency ?? currency}`]) }))} />
      )}
      {word === 'returned' && <span style={quiet}>Was damit bezahlt war, wird gegengebucht und ist wieder offen.</span>}
      {free && (
        <>
          <Field name="note" label="Wer, und wofür" value={note} onChange={setNote} maxLength={200} required={free.note} error={at('note')}
            info={free.note ? undefined : 'Freiwillig.'} />
          <ObjectSelect<Doc> label="Beleg, freiwillig" value={doc?.object_id ?? null} selected={doc} onChange={(_, d) => setDoc(d)}
            find={findDocuments} placeholder="Dokument – Nummer oder Name" error={at('document')} />
        </>
      )}
      {error && !drawn && <ErrorText msg={error} />}
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !ready} onClick={() => void send()}>Speichern</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onDone}>Abbrechen</button>
      </div>
    </div>
  );
}

/** Die Rechnung bleibt dieselbe, auch wenn die Liste neu lädt – gemerkt wird sie selbst, nie ihre Stelle in der Liste. */
const keyOf = (i: BankChoices['invoices'][number]) => `${i.voucher}:${i.bill ?? ''}`;
const chosenOf = (all: BankChoices['invoices'], keys: string[]) => keys.flatMap((k) => all.filter((i) => keyOf(i) === k));

/**
 * ►► **Die Rechnungen, die diese Bankzeile bezahlt** – eine oder mehrere, in der gewählten Reihenfolge gefüllt. ◄◄ Reicht das Geld nicht,
 * bleibt der Rest an der letzten offen; ist es mehr, als offen ist, bestätigt der Mensch das Guthaben (sonst fehlt wohl eine Rechnung).
 */
function Invoices({ all, chosen, onChange, currency, line, over, onOver, refused }: {
  all: BankChoices['invoices']; chosen: string[]; onChange: (p: string[]) => void; currency: string; line: BankLine;
  over: boolean; onOver: (v: boolean) => void; refused: boolean;
}) {
  const cents = (v: string) => Math.abs(Math.round(Number(v) * 100));
  const picked = chosenOf(all, chosen);
  const foreign = picked.some((i) => i.currency !== currency);
  const left = cents(line.amount) - picked.reduce((sum, i) => sum + cents(i.open), 0);
  // Schon vor der letzten ist nichts mehr übrig: sie bekäme nichts.
  const spare = picked.length > 1 && left + cents(picked[picked.length - 1].open) <= 0;
  const rest = `${formatAmount(String(Math.abs(left) / 100))} ${currency}`;
  // Aus einem Konto in CHF bezahlt eine Rechnung in Fremdwährung genau eine; mehrere gehen nur in der Währung des Kontos.
  const options = all.filter((i) => !picked.includes(i) && (!picked.length || i.currency === currency));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {picked.map((i) => (
        <LedgerRow key={keyOf(i)} ident={i.about} amount={<Amount value={i.open} currency={i.currency} />}
          actions={<button type="button" className="erp-idbtn" aria-label="Rechnung weglassen" data-tip="Weglassen"
            onClick={() => onChange(chosen.filter((k) => k !== keyOf(i)))}><X size={14} /></button>} />
      ))}
      {!foreign && options.length > 0 && (
        <SearchSelect label={picked.length ? 'Noch eine Rechnung, freiwillig' : 'Welche Rechnung?'} value="" placeholder="Nummer oder Name"
          onChange={(v) => { if (v) onChange([...chosen, v]); }}
          options={options.map((i) => ({ value: keyOf(i), label: joined([i.about, `offen ${formatAmount(i.open)} ${i.currency}`]) }))} />
      )}
      {!foreign && picked.length > 0 && (
        <span className="ix-tnum" style={quiet}>
          {spare ? 'Für die letzte ist nichts mehr übrig' : left === 0 ? 'Geht genau auf' : left < 0 ? `An der letzten bleiben ${rest} offen` : `${rest} mehr, als offen ist`}
        </span>
      )}
      {(refused || (!foreign && picked.length > 0 && left > 5)) && (
        <label style={{ display: 'flex', gap: 8, alignItems: 'baseline', cursor: 'pointer', fontSize: 12.5, color: 'var(--fg-2)' }}>
          <input type="checkbox" checked={over} onChange={(e) => onOver(e.target.checked)} />
          Keine Rechnung fehlt, der Rest bleibt als Guthaben stehen
        </label>
      )}
    </div>
  );
}

/** Eine oder mehrere erfasste Zahlungen ankreuzen – darunter, was sie ergeben (bei Karten: die Gebühr). */
function Many({ rows, chosen, onChange, currency, line, fee }: {
  rows: BankChoices['payments']; chosen: number[]; onChange: (ids: number[]) => void; currency: string; line: BankLine; fee: boolean;
}) {
  const sum = rows.filter((r) => chosen.includes(r.id)).reduce((n, r) => n + Math.round(Number(r.amount) * 100), 0);
  const left = (sum - Math.round(Number(line.amount) * 100)) / 100;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {rows.map((r) => (
        <label key={r.id} style={{ display: 'flex', gap: 8, alignItems: 'baseline', cursor: 'pointer' }}>
          <input type="checkbox" checked={chosen.includes(r.id)}
            onChange={(e) => onChange(e.target.checked ? [...chosen, r.id] : chosen.filter((x) => x !== r.id))} />
          <span style={{ flex: 1, minWidth: 0 }}><LedgerRow ident={r.about} amount={<Amount value={String(Math.abs(Number(r.amount)))}
            sign={Number(r.amount) < 0 ? '−' : undefined} currency={currency} />} /></span>
        </label>
      ))}
      {chosen.length > 0 && (
        <span className="ix-tnum" style={quiet}>
          {joined([`Gewählt ${formatAmount(String(sum / 100))} ${currency}`,
            fee ? `Gebühr ${formatAmount(String(left))} ${currency}` : left ? `Differenz ${formatAmount(String(left))} ${currency}` : 'stimmt'])}
        </span>
      )}
    </div>
  );
}
