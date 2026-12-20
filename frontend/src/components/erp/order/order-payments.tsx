'use client';

import { useState } from 'react';
import { Banknote, CircleCheck, Clock, HandCoins, Redo2, Undo2, XCircle } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day, today } from '@/lib/when';
import { MONEY_EVENT_WORDS, MONEY_STATES, PAYMENT_METHODS, WRITEOFF_REASONS, lookup } from '@/lib/vocab';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { StatusBadge } from '@/components/erp/fields';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { ObjId } from '@/components/erp/obj-id';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import { InvoiceExtras } from './order-correct';
import type { MoneyEvent, Order, OrderMoney as Money } from '@/types';

/**
 * ►►► **Geld kommt herein** (E3, `docs/konzept/neubau/e3-geld-herein.md` «Was man sieht»). ◄◄◄
 * Oben der Saldo mit seinem Zustand, darunter die Geldereignisse (je Zeile «Gegenbuchen», wo es
 * geht), dann die Handlungen, die der Server erlaubt (`may_pay` · `may_write_off` · `may_keep`).
 * Jede Antwort ist der ganze Abschnitt – sie geht in den Cache, nichts wird von Hand nachgebaut.
 */

/** Der Zustand als Etikett: beglichen grün, sonst gelb (offen, teilweise, überzahlt – es ist etwas zu tun). */
const STATE_ICON = { open: Clock, partial: Clock, settled: CircleCheck, overpaid: HandCoins } as const;
function stateCfg(state: string): StatusCfg | null {
  const label = lookup(MONEY_STATES, state);
  if (!label) return null;
  const tone = state === 'settled' ? TONE.done : TONE.pending;
  return { label, ...tone, icon: STATE_ICON[state as keyof typeof STATE_ICON] };
}

/** Eine Abweisung des Servers und ihr Feld – sie steht dort, nicht oben. */
type Refusal = { field: string | null; msg: string } | null;
const refusalOf = (e: unknown): Refusal =>
  ({ field: e instanceof ApiError ? e.field ?? null : null, msg: e instanceof Error ? e.message : 'Nicht gebucht.' });

/** **Der Saldo**: was offen ist, der Zustand als Etikett mit Wort, fällig bzw. zahlbar bis. */
export function MoneyBalance({ money }: { money: Money }) {
  if (!money.state) return null;
  const cfg = stateCfg(money.state);
  const open = Number(money.open);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>{open < 0 ? 'Zu viel bezahlt' : 'Offen'}</span>
        <Amount value={open < 0 ? money.open.replace('-', '') : money.open} currency={money.currency}
          size={20} weight={700} />
        {cfg && <span style={{ alignSelf: 'center' }}><StatusBadge cfg={cfg} size={11} /></span>}
      </div>
      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', fontSize: 12.5, color: 'var(--fg-3)' }}>
        {money.overdue && money.due
          ? <span style={{ color: 'var(--danger)', fontWeight: 600 }}>fällig seit {day(money.due)}</span>
          : money.due && open > 0.05 && <span>zahlbar bis {day(money.due)}</span>}
        {Number(money.paid) > 0 && (
          <span>bezahlt <Amount value={money.paid} currency={money.currency} size={12.5} weight={500} /></span>
        )}
      </div>
    </div>
  );
}

/** Eine Rechnung – Schluss-, Anzahlungs-, Teilrechnung (E4) oder Stornogebühr (E5a): ihr Papier IST die Zeile. */
const BILLS = new Set(['invoice', 'deposit', 'partial', 'fee']);
/** Ein Papier, das selbst die Zeile ist – die Rechnungen und die Gutschrift (E5a). */
const OWN_PAPER = new Set([...BILLS, 'credit']);

/** Das Papier eines Ereignisses: Rechnung oder – eine Zahlung vor der Rechnung – Quittung. */
function paperWord(e: MoneyEvent): string {
  return BILLS.has(e.kind) ? 'Rechnung' : e.kind === 'payment' ? 'Quittung' : 'Papier';
}

/** Was eine Zeile ausser Datum und Betrag sagt: Weg, Zahler (wenn nicht die Partei), Referenz, Grund. */
function metaOf(e: MoneyEvent, party: number): string[] {
  const method = e.method ? lookup(PAYMENT_METHODS, e.method) ?? e.method : null;
  return [
    method,
    e.payer && e.payer.object_id !== party
      ? `${e.kind === 'refund' ? 'an' : 'von'} ${e.payer.name ?? e.payer.object_id}` : null,
    e.credits ? `zu Rechnung ${e.credits}` : null,
    e.reference ? `Ref. ${e.reference}` : null,
    e.reason ? `«${e.reason}»` : null,
  ].filter((x): x is string => !!x);
}

/** **Die Geldereignisse** – Rechnung, Quittung, Zahlung, Ausbuchung, Überzahlung, Gegenbuchung. */
export function MoneyEvents({ order, money }: { order: Order; money: Money }) {
  const events = money.events ?? [];
  if (!events.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {events.map((e) => <EventRow key={e.id} order={order} money={money} event={e} />)}
    </div>
  );
}

function EventRow({ order, money, event: e }: { order: Order; money: Money; event: MoneyEvent }) {
  const [asking, setAsking] = useState(false);
  const undone = e.reversed_by != null;
  const meta = [
    ...(undone ? ['gegengebucht'] : e.reverses != null ? ['hebt eine Buchung auf'] : []),
    ...metaOf(e, money.party),
  ];
  const word = lookup(MONEY_EVENT_WORDS, e.kind) ?? e.word;
  // Eine Rechnung trägt darunter ihren Stand, Gutschrift und Mahnung (E5a).
  const bill = BILLS.has(e.kind) && !undone
    ? money.invoices.find((i) => i.document_object_id === e.document_object_id) : undefined;
  return (
    <div style={{ padding: '8px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 2 }}>
      <LedgerRow
        ident={<>
          <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>{word}</span>
          {e.document_object_id != null && <> {OWN_PAPER.has(e.kind) ? '' : `· ${paperWord(e)} `}<ObjId value={e.document_object_id} mono={false} /></>}
        </>}
        date={day(e.doc_date)}
        tip={`Journal ${e.journal_no} · Periode ${day(e.period)}`}
        amount={<span style={undone ? { textDecoration: 'line-through', color: 'var(--fg-4)' } : undefined}>
          <Amount value={e.gross} currency={money.currency} /></span>} />
      {(meta.length > 0 || (e.can_reverse && !asking)) && (
        <div style={{ display: 'flex', gap: 12, alignItems: 'baseline', fontSize: 12, color: 'var(--fg-3)' }}>
          <span style={{ overflowWrap: 'anywhere', minWidth: 0 }}>{meta.join(' · ')}</span>
          {/* Sichtbar auch am Handy – kein Knopf, der erst beim Zeigen erscheint. */}
          {e.can_reverse && !asking && (
            <button type="button" onClick={() => setAsking(true)}
              style={{ marginLeft: 'auto', flex: 'none', border: 0, background: 'none', padding: '4px 0', cursor: 'pointer',
                       fontSize: 12, color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <Undo2 size={12} /> Gegenbuchen</button>
          )}
        </div>
      )}
      {asking && <Reverse order={order.object_id} event={e} onDone={() => setAsking(false)} />}
      {bill && <InvoiceExtras order={order} money={money} inv={bill} />}
    </div>
  );
}

/** **Gegenbuchen** – mit Grund; die Gegenbuchung hebt die Zeile auf, nichts wird gelöscht. */
function Reverse({ order, event, onDone }: { order: number; event: MoneyEvent; onDone: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gegengebucht.');
  const go = async () => {
    setRefusal(null);
    const res = await run(() => api.reverseMoney(event.id, reason.trim()), (e) => setRefusal(refusalOf(e)));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '8px 0 4px' }}>
      <Field name="reason" label="Was war falsch?" value={reason} onChange={setReason} maxLength={200} required
        autoFocus placeholder="Doppelt erfasst" error={refusal ? refusal.msg : null} onEnter={() => void go()} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-danger" disabled={busy || !reason.trim()}
          onClick={() => void go()}><Undo2 size={14} /> Gegenbuchen</button>
        <button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button>
      </div>
    </div>
  );
}

type Open = 'pay' | 'writeoff' | 'refund' | null;

/** Wie man eine Karte erstattet – im Zahlungsdienst; das ERP bucht die Rückzahlung dann selbst (Z2). */
const CARD_REFUND = 'Eine Kartenzahlung erstattet man im Dashboard des Zahlungsdienstes – das ERP bucht sie dann selbst.';

/** **Die Handlungen am Geld** – nur, was der Server erlaubt; je eine Maske in der Zeile. */
export function MoneyActions({ order, money }: { order: Order; money: Money }) {
  const [open, setOpen] = useState<Open>(null);
  const keep = useAction('Nicht gebucht.');
  const qc = useQueryClient();
  // Der Satz zur Karte steht auch ohne «Rückzahlung erfassen» – ist die Überzahlung ganz online, erstattet
  // man sie nur im Zahlungsdienst (Z2).
  if (!money.may_pay && !money.may_write_off && !money.may_keep && !money.may_refund && !money.refund_note) return null;
  const doKeep = async () => {
    const res = await keep.run(() => api.keepOverpayment(order.object_id));
    if (res) qc.setQueryData(qk.orderMoney(order.object_id), res);
  };
  const toggle = (o: Exclude<Open, null>) => setOpen((now) => (now === o ? null : o));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {money.may_pay && (
          <button type="button" className="erp-actbtn" aria-pressed={open === 'pay'} onClick={() => toggle('pay')}>
            <Banknote size={14} /> {money.pay_word}</button>
        )}
        {money.may_write_off && (
          <button type="button" className="erp-actbtn" aria-pressed={open === 'writeoff'} onClick={() => toggle('writeoff')}
            data-tip="Der offene Rest je Steuersatz – Entgeltsminderung"><XCircle size={14} /> Rest ausbuchen</button>
        )}
        {money.may_keep && (
          <button type="button" className="erp-actbtn" disabled={keep.busy} onClick={() => void doKeep()}
            data-tip="Das Zuviel wird Entgelt, je Steuersatz"><HandCoins size={14} /> Überzahlung behalten</button>
        )}
        {money.may_refund && (
          <button type="button" className="erp-actbtn" aria-pressed={open === 'refund'} onClick={() => toggle('refund')}
            data-tip={`Geld geht an die Partei zurück – Überweisung, bar oder Karte am Terminal. ${CARD_REFUND}`}>
            <Redo2 size={14} /> Rückzahlung erfassen</button>
        )}
      </div>
      {(money.refund_note || (money.may_refund && money.keep_why)) && (
        <div style={{ fontSize: 12.5, color: 'var(--fg-3)' }}>{money.refund_note ?? money.keep_why}</div>
      )}
      {keep.error && <ErrorText msg={keep.error} />}
      {open === 'pay' && <PaymentForm order={order} money={money} onDone={() => setOpen(null)} />}
      {open === 'writeoff' && <WriteOffForm order={order.object_id} onDone={() => setOpen(null)} />}
      {open === 'refund' && <RefundForm order={order} money={money} onDone={() => setOpen(null)} />}
    </div>
  );
}

/** Wer bezahlt hat – eine Person oder eine Firma (dieselbe Suche wie überall). */
interface Choice { object_id: number; name: string }
const findPayers = (q: string): Promise<Choice[]> => Promise.all([api.searchPeople(q), api.searchCompanies(q)])
  .then(([people, firms]) => [
    ...people.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })),
    ...firms.map((f) => ({ object_id: f.object_id, name: f.legal_name })),
  ]);

/** Die Wege, die von Hand gehen – online bucht nur der Zahlungsdienst selbst. */
const HAND_METHODS = Object.entries(PAYMENT_METHODS)
  .filter(([k]) => k !== 'online').map(([value, label]) => ({ value, label }));

/**
 * **Zahlung erfassen** – Betrag (vorbelegt: was offen ist), Valuta (heute), Weg, Zahler (vorbelegt: die
 * Partei – nur ändern, wenn jemand anderes bezahlt hat), Referenz. Vor der Rechnung wird es eine
 * Vorauszahlung mit Quittung; die steht danach in der Liste.
 */
function PaymentForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const [amount, setAmount] = useState(Number(money.open) > 0 ? money.open : '');
  const [when, setWhen] = useState(today());
  const [method, setMethod] = useState('bank');
  const [payer, setPayer] = useState<number | null>(null);
  const [reference, setReference] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const party = order.party;
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.recordPayment(order.object_id, {
      amount: amount.trim(), day: when || null, method,
      payer: payer ?? null, reference: reference.trim() || null,
    }), (e) => setRefusal(refusalOf(e)));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0', borderTop: '1px solid var(--border-1)' }}>
      <div style={grid}>
        <Field name="amount" label={`Betrag (${money.currency})`} value={amount} onChange={setAmount} decimals={2}
          required error={at('amount')} onEnter={() => void save()} info="Brutto, wie er einging." />
        <DayField name="day" label="Valuta" value={when} onChange={setWhen} error={at('day')}
          info="Der Tag, an dem das Geld einging – nicht in der Zukunft." />
      </div>
      <div>
        <Label>Weg</Label>
        <Segmented value={method} onChange={setMethod} options={HAND_METHODS} />
        {at('method') && <ErrorText msg={at('method')!} />}
      </div>
      <div>
        <Label>Bezahlt von</Label>
        <ObjectSelect<Choice> value={payer ?? party.object_id}
          selected={payer == null ? { object_id: party.object_id, name: party.name ?? '' } : undefined}
          find={findPayers} placeholder="Person oder Firma – Nummer oder Name"
          onChange={(id) => setPayer(id == null || id === party.object_id ? null : id)} />
        {at('payer') && <ErrorText msg={at('payer')!} />}
      </div>
      <Field name="reference" label="Referenz" value={reference} onChange={setReference} maxLength={80}
        placeholder="Referenz der Bank" error={at('reference')} onEnter={() => void save()}
        info="Die Referenz der Gutschrift – eine Referenz gehört zu genau einer Zahlung." />
      {refusal && !refusal.field && <ErrorText msg={refusal.msg} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim()}
          onClick={() => void save()}><Banknote size={14} /> Zahlung buchen</button>
        <button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button>
      </div>
    </div>
  );
}

/** **Rest ausbuchen** – mit Grund; die Vorschläge sind Knöpfe, der Text bleibt frei. */
function WriteOffForm({ order, onDone }: { order: number; onDone: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht ausgebucht.');
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.writeOff(order, { reason: reason.trim() }), (e) => setRefusal(refusalOf(e)));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0', borderTop: '1px solid var(--border-1)' }}>
      <Segmented value={reason} onChange={setReason}
        options={WRITEOFF_REASONS.map((r) => ({ value: r, label: r }))} />
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required
        error={refusal?.field === 'reason' || refusal?.field == null ? refusal?.msg ?? null : null}
        onEnter={() => void save()} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()}
          onClick={() => void save()}><XCircle size={14} /> Rest ausbuchen</button>
        <button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button>
      </div>
    </div>
  );
}

/**
 * **Rückzahlung erfassen** (Z1) – Betrag (vorbelegt: die Überzahlung), Tag (heute), Weg (ohne online –
 * eine Karte erstattet der Zahlungsdienst), Empfänger (vorbelegt: wer zuletzt bezahlt hat), Referenz.
 */
function RefundForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const preset = money.refund_payee ?? { object_id: order.party.object_id, name: order.party.name ?? null };
  const [amount, setAmount] = useState(money.refund_amount ?? '');
  const [when, setWhen] = useState(today());
  const [method, setMethod] = useState('bank');
  const [payee, setPayee] = useState<number | null>(null);
  const [reference, setReference] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.recordRefund(order.object_id, {
      amount: amount.trim(), day: when || null, method,
      payee: payee ?? preset.object_id, reference: reference.trim() || null,
    }), (e) => setRefusal(refusalOf(e)));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0', borderTop: '1px solid var(--border-1)' }}>
      <div style={grid}>
        <Field name="amount" label={`Betrag (${money.currency})`} value={amount} onChange={setAmount} decimals={2}
          required error={at('amount')} onEnter={() => void save()} info="Brutto, höchstens die Überzahlung." />
        <DayField name="day" label="Tag" value={when} onChange={setWhen} error={at('day')}
          info="Der Tag, an dem das Geld hinausging – nicht in der Zukunft." />
      </div>
      <div>
        <Label>Weg</Label>
        <Segmented value={method} onChange={setMethod} options={HAND_METHODS} tip={CARD_REFUND} />
        {at('method') && <ErrorText msg={at('method')!} />}
      </div>
      <div>
        <Label>An</Label>
        <ObjectSelect<Choice> value={payee ?? preset.object_id}
          selected={payee == null ? { object_id: preset.object_id, name: preset.name ?? '' } : undefined}
          find={findPayers} placeholder="Person oder Firma – Nummer oder Name"
          onChange={(id) => setPayee(id == null || id === preset.object_id ? null : id)} />
        {at('payee') && <ErrorText msg={at('payee')!} />}
      </div>
      <Field name="reference" label="Referenz" value={reference} onChange={setReference} maxLength={80}
        placeholder="Referenz der Bank" error={at('reference')} onEnter={() => void save()} />
      {refusal && !refusal.field && <ErrorText msg={refusal.msg} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim()}
          onClick={() => void save()}><Redo2 size={14} /> Rückzahlung buchen</button>
        <button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button>
      </div>
    </div>
  );
}
