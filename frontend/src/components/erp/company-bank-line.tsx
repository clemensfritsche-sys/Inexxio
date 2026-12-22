'use client';

import { useState } from 'react';
import { Check } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import type { BankChoices, BankLine } from '@/types';
import { ErrorText } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { SearchSelect } from '@/components/erp/search-select';
import { Skeleton } from '@/components/erp/skeleton';
import { findDocuments } from '@/components/erp/document-field';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Field, SelectField } from '@/components/form/field';

type Ask = Parameters<typeof api.explainBankLine>[2];
type Doc = { object_id: number; name: string };
const quiet = { fontSize: 12, color: 'var(--fg-3)', overflowWrap: 'anywhere' } as const;
const column = { display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 560 } as const;

/** Eine Erklärung schicken: die Antwort ist die ganze Bank; die Zeilen lädt der Feed-Plan nach. */
function useExplain(company: number, line: number) {
  const qc = useQueryClient();
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht gebucht.');
  const go = async (body: Ask) => {
    setField(null);
    const got = await run(() => api.explainBankLine(company, line, body), (e) => setField(e instanceof ApiError ? e.field ?? null : null));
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
      <LedgerRow ident={<span style={{ color: 'var(--fg-1)' }}>{l.party ?? l.text ?? 'Ohne Angabe der Bank'}</span>} date={day(l.day)}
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
        {said.document != null && <ObjId value={said.document} mono={false} style={{ fontSize: 12 }} />}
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
          {s ? `Vermutlich ${joined([s.label, s.about, s.note])}` : 'Zu klären'}
        </span>
        {s && (
          <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy}
            onClick={() => void go({ word: s.word, events: s.events, voucher: s.voucher, bill: s.bill, line: s.line, note: s.note })}>
            <Check size={14} />Bestätigen
          </button>
        )}
        <button type="button" className={s ? 'erp-linkbtn' : 'erp-actbtn erp-actbtn-neutral'} onClick={onAsk}>{s ? 'Etwas anderes' : 'Erklären'}</button>
      </div>
      {error && <ErrorText msg={error} />}
    </>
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
  const [amount, setAmount] = useState('');
  const [note, setNote] = useState('');
  const [doc, setDoc] = useState<Doc | null>(null);
  const { busy, error, field, go } = useExplain(company, line.id);
  if (!choices) return <Skeleton rows={2} />;
  const free = choices.words.find((w) => w.key === word);
  const invoice = word === 'invoice' ? choices.invoices.find((_, n) => pick === `i${n}`) : undefined;
  const foreign = !!invoice && invoice.currency !== currency;
  const many = word === 'payment' ? choices.payments : word === 'payout' ? choices.cards : [];
  const ready = !!word && (many.length ? events.length > 0 : word === 'invoice' ? !!invoice && (!foreign || !!amount.trim())
    : word === 'transfer' ? !!pick : !free?.note || !!note.trim());
  const choose = (w: string) => { setWord(w); setEvents([]); setPick(''); setAmount(''); };
  const send = async () => {
    const ok = await go({
      word, events, voucher: invoice?.voucher ?? null, bill: invoice?.bill ?? null, line: word === 'transfer' ? Number(pick) : null,
      amount: foreign ? amount.trim() : null, note: note.trim() || null, document: doc?.object_id ?? null,
    });
    if (ok) onDone();
  };
  const at = (f: string) => (field === f ? error : null);
  const drawn = ['word', 'amount', 'note', 'document'].includes(field ?? '');
  return (
    <div style={{ ...column, padding: '4px 0' }}>
      <SelectField name="word" label="Was ist das?" value={word} onChange={choose} required error={at('word')}
        options={[{ value: '', label: 'Bitte wählen' }, ...kindsOf(choices)]} />
      {free && <span style={quiet}>{free.hint}</span>}
      {many.length > 0 && <Many rows={many} chosen={events} onChange={setEvents} currency={currency} line={line} fee={word === 'payout'} />}
      {word === 'invoice' && (
        <SearchSelect label="Welche Rechnung?" value={pick} onChange={setPick} placeholder="Nummer oder Name"
          options={choices.invoices.map((i, n) => ({ value: `i${n}`, label: joined([i.about, `offen ${formatAmount(i.open)} ${i.currency}`]) }))} />
      )}
      {foreign && <Field name="amount" label="Damit bezahlt" value={amount} onChange={setAmount} decimals={2} currency={invoice.currency}
        required error={at('amount')} info="Wie viel der Rechnung damit bezahlt ist, in ihrer Währung." />}
      {word === 'transfer' && (
        <SearchSelect label="Welche Zeile auf dem anderen Konto?" value={pick} onChange={setPick} placeholder="Betrag oder Konto"
          options={choices.lines.map((o) => ({ value: String(o.id), label: joined([o.about, day(o.day), `${formatAmount(o.amount)} ${o.currency}`]) }))} />
      )}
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
