'use client';

import { useState, type ComponentProps } from 'react';
import { Banknote, FilePlus2, Landmark, ReceiptText, Undo2, XCircle } from 'lucide-react';
import { api } from '@/lib/api';
import { ASKED, useAction, refusalOf, type Refusal } from '@/lib/use-action';
import { day, today } from '@/lib/when';
import { EXPENSE_STATES, PAYMENT_METHODS, WRITEOFF_REASONS, lookup, type ExpenseState } from '@/lib/vocab';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { formatAmount } from '@/lib/utils';
import { SEP, joined } from '@/lib/words';
import { findOrders, findPeople, type Choice } from '@/lib/find';
import { Label, Segmented } from '@/components/erp/controls';
import { DraftSheet } from '@/components/erp/document-draft';
import { DocLink } from '@/components/erp/document-field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import { SearchSelect } from '@/components/erp/search-select';
import { readOn } from './bill-seed';
import { BillSheet, type BillPlace } from './bill-sheet';
import { IMPORT_ART, ImportSheet, LandedTable } from './import-sheet';
import { BackButton } from './order-offer';
import { ObjectSelect } from '@/components/erp/object-select';
import { HAND_METHODS, HOME, PayAnyway, chfInfo } from './order-payments';
import { Row } from './order-timeline';
import type { ExpenseVoucher, MoneyEvent, OpenBillDoc, OpenImportDoc, Order, OrderMoney as Money } from '@/types';

/**
 * ►►► **Geld geht hinaus – der Teil «Ausgaben»** (E6-1, Bau-Soll e5b-e6 §4.7). ◄◄◄ Am Auftrag unter den
 * Einnahmen, an der Gesellschaft je Kostenart (`company-expenses`): oben die Papiere «Lieferantenrechnung», die
 * hier auf das Buchen warten (mit «Buchen»; das Zeichen der Aufgaben «buchen» und «bezahlen» trägt der ganze Teil,
 * `Card.anchor` beim Aufrufer), darunter je Lieferant eine Zeile – Name,
 * offen, Etikett offen · fällig · bezahlt –, aufklappbar zu seinen Rechnungen, Zahlungen und Handlungen. Der Knopf
 * «Lieferantenrechnung buchen» ist leise: ohne wartendes Papier legt er es zuerst ab (Entwurf). Rot nie. E6-2: die
 * Veranlagungsverfügungen, die warten, stehen ebenso da (mit «Buchen» → `ImportSheet`), daneben der leise Knopf
 * «Einfuhr buchen»; am Auftrag darunter der Einstand je Ware (`LandedTable`).
 */

/** Die Stelle der Aufgaben «buchen» und «bezahlen» (`services/expenses.PART`). */
export const EXPENSES_PART = 'ausgaben';

const QUIET_TONE = { color: 'var(--fg-2)', bg: 'var(--bg-3)' };
const STATE_TONE: Record<ExpenseState, { color: string; bg: string }> = {
  due: TONE.pending, open: QUIET_TONE, paid: TONE.done, overpaid: TONE.pending, credit: QUIET_TONE,
};

/** Der Stand eines Lieferanten bzw. einer Rechnung als Etikett – Wort vom Server, Ton von hier; nie rot. */
export function expenseBadge(state: string): StatusCfg | null {
  const word = lookup(EXPENSE_STATES, state);
  return word ? { label: word, ...STATE_TONE[state as ExpenseState] } : null;
}

/** **Der Teil «Ausgaben» an einem Ort** – wartende Papiere, Lieferanten, der leise Knopf. */
export function ExpensePlace({ place, vouchers, documents, imports = [], mayBook, quiet }: {
  place: BillPlace; vouchers: ExpenseVoucher[]; documents: OpenBillDoc[]; imports?: OpenImportDoc[];
  mayBook: boolean;
  /** Stehen die Lieferanten schon anderswo (je Kostenart), sagt der leere Teil nichts. */
  quiet?: boolean;
}) {
  const [booking, setBooking] = useState<OpenBillDoc | null>(null);
  const [importing, setImporting] = useState<OpenImportDoc | null>(null);
  const [filing, setFiling] = useState<string | null>(null);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {documents.length + imports.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          {documents.map((d) => <WaitingDoc key={d.object_id} doc={d} may={mayBook} onBook={() => setBooking(d)} />)}
          {imports.map((d) => <WaitingImport key={d.object_id} doc={d} may={mayBook} onBook={() => setImporting(d)} />)}
        </div>
      )}
      {vouchers.length > 0 && (
        <div className="erp-tl" style={{ borderTop: '1px solid var(--border-1)' }}>
          {vouchers.map((v) => <VoucherRow key={v.voucher} v={v} place={place} />)}
        </div>
      )}
      {!quiet && !vouchers.length && !documents.length && !imports.length && <Quiet>Noch keine Lieferantenrechnung.</Quiet>}
      {mayBook && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="erp-actbtn erp-actbtn-neutral"
            data-tip="Aus dem abgelegten Papier – liegt es noch nicht ab, zuerst ablegen"
            onClick={() => (documents.length ? setBooking(documents[0]) : setFiling('Lieferantenrechnung'))}>
            <ReceiptText size={14} /> Lieferantenrechnung buchen</button>
          <button type="button" className="erp-actbtn erp-actbtn-neutral"
            data-tip="Die Einfuhrsteuer aus der Veranlagungsverfügung – liegt sie noch nicht ab, zuerst ablegen"
            onClick={() => (imports.length ? setImporting(imports[0]) : setFiling(IMPORT_ART))}>
            <Landmark size={14} /> Einfuhr buchen</button>
        </div>
      )}
      {filing && (
        <DraftSheet seed={{ art: filing, refs: [{ object_id: place.objectId, label: place.label }] }}
          onCancel={() => setFiling(null)} onFiled={() => setFiling(null)} />
      )}
      {booking && <BillSheet place={place} doc={booking} onClose={() => setBooking(null)} />}
      {importing && <ImportSheet place={place} doc={importing} onClose={() => setImporting(null)} />}
    </div>
  );
}

/**
 * **Ausgaben am Auftrag** (E6-1) – der Inhalt des Abschnitts «Ausgaben» (`order-money.OrderSpend`): je Lieferant eine Zeile mit Stand, wartende Papiere mit
 * «Buchen», der leise Knopf «Lieferantenrechnung buchen». Nie rot.
 */
export function OrderExpenses({ order, money }: { order: Order; money: Money }) {
  const x = money.expenses;
  if (!x) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <ExpensePlace place={{ objectId: order.object_id, label: joined([`Auftrag ${order.object_id}`, order.title]),
        name: order.title ?? '', order: true }} vouchers={x.vouchers ?? []} documents={x.documents ?? []} imports={x.imports ?? []}
        mayBook={!!x.may_book} />
      <Elsewhere rows={x.elsewhere ?? []} />
      {x.landed && <LandedTable landed={x.landed} />}
    </div>
  );
}

/** **Aus Rechnungen an anderen Aufträgen** – Positionen, die zu diesem gehören; bezahlt wird dort. */
function Elsewhere({ rows }: { rows: NonNullable<NonNullable<Money['expenses']>['elsewhere']> }) {
  if (!rows.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <span className="ix-micro" data-tip="Gehört zu diesem Auftrag; die Rechnung ist am genannten Auftrag gebucht und wird dort bezahlt">
        Aus Rechnungen an anderen Aufträgen</span>
      {rows.map((r) => (
        <LedgerRow key={r.line} ident={<span style={{ display: 'inline-flex', gap: 6, alignItems: 'baseline' }}><ObjId value={r.order} /> {r.text}</span>}
          meta={joined([r.party.name, r.number ? `Rechnung ${r.number}` : null])} amount={<Amount value={r.chf} currency={HOME} />} />
      ))}
    </div>
  );
}

/** Ein Papier, das auf das Buchen wartet – mit dem, was die KI gelesen hat, und «Buchen». */
function WaitingDoc({ doc, may, onBook }: { doc: OpenBillDoc; may: boolean; onBook: () => void }) {
  const r = doc.read;
  return (
    <div style={{ padding: '8px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', gap: 12,
                  alignItems: 'center', flexWrap: 'wrap' }}>
      <div style={{ flex: '1 1 240px', minWidth: 0 }}>
        <LedgerRow
          ident={<span style={{ display: 'inline-flex', gap: 6, alignItems: 'baseline', minWidth: 0 }}>
            <FilePlus2 size={13} style={{ color: 'var(--fg-3)', flex: 'none', alignSelf: 'center' }} />
            <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>Noch nicht gebucht</span>
            <DocLink objectId={doc.object_id} label={doc.name} />
          </span>}
          meta={joined([r.reference ? `Nr. ${r.reference}` : null, readOn(r.billed_on)])}
          amount={r.amount ? <Amount value={r.amount} currency={r.currency ?? HOME} /> : null} />
      </div>
      {may && <button type="button" className="erp-actbtn" style={{ height: 30 }} onClick={onBook}>Buchen</button>}
    </div>
  );
}

/** Eine Veranlagungsverfügung, die auf das Buchen wartet – Nummer, Datum und Einfuhrsteuer, wie gelesen. */
function WaitingImport({ doc, may, onBook }: { doc: OpenImportDoc; may: boolean; onBook: () => void }) {
  const r = doc.read;
  return (
    <div style={{ padding: '8px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', gap: 12,
                  alignItems: 'center', flexWrap: 'wrap' }}>
      <div style={{ flex: '1 1 240px', minWidth: 0 }}>
        <LedgerRow
          ident={<span style={{ display: 'inline-flex', gap: 6, alignItems: 'baseline', minWidth: 0 }}>
            <Landmark size={13} style={{ color: 'var(--fg-3)', flex: 'none', alignSelf: 'center' }} />
            <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>Einfuhr nicht gebucht</span>
            <DocLink objectId={doc.object_id} label={doc.name} />
          </span>}
          meta={joined([r.reference ? `Nr. ${r.reference}` : null, readOn(r.date)])}
          amount={r.import_tax ? <Amount value={r.import_tax} currency={HOME} /> : null} />
      </div>
      {may && <button type="button" className="erp-actbtn" style={{ height: 30 }} onClick={onBook}>Buchen</button>}
    </div>
  );
}

/** **Ein Lieferant** – Kopf wie eine Zeile der Zeitlinie, aufklappbar. */
function VoucherRow({ v, place }: { v: ExpenseVoucher; place: BillPlace }) {
  return (
    <Row word={v.party.name ?? 'Lieferant'} nr={v.party.object_id} badge={v.bills.length ? expenseBadge(v.state) : null}
      date={v.due_on ?? ''} amount={<Amount value={v.open} currency={v.currency} />}
      meta={joined([!v.bills.length ? 'alles gegengebucht' : v.bills.length === 1 ? '1 Rechnung' : `${v.bills.length} Rechnungen`,
        Number(v.paid) ? `bezahlt ${formatAmount(v.paid)}` : null])}>
      <VoucherBody v={v} place={place} />
    </Row>
  );
}

type Open = 'pay' | 'off' | null;

function VoucherBody({ v, place }: { v: ExpenseVoucher; place: BillPlace }) {
  const [open, setOpen] = useState<Open>(null);
  const keep = useAction('Nicht gebucht.');
  // Eine gegengebuchte Rechnung oder Einfuhr steht durchgestrichen bei den Bewegungen, die gültigen oben als Rechnung.
  const moves = v.events.filter((e) => e.reverses == null
    && (e.reversed_by != null || !['supplier_invoice', 'import'].includes(e.kind)));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div style={{ display: 'flex', flexDirection: 'column' }}>
        {v.bills.map((b) => (
          <BillRow key={b.id} v={v} place={place} lines={b.lines} e={v.events.find((e) => e.id === b.id && e.can_reverse)}
            ident={<span style={{ display: 'inline-flex', gap: 6, alignItems: 'baseline' }}>
              {b.kind === 'import' ? 'Einfuhr' : 'Rechnung'} {b.number}
              {b.document_object_id != null && <ObjId value={b.document_object_id} />}
            </span>}
            meta={joined([`Journal ${b.journal_no}`, b.due_on ? `fällig ${day(b.due_on)}` : null,
              b.pay_reference ? `Ref. ${b.pay_reference}` : null, b.reason, b.rate_line, b.acquisition])}
            date={day(b.doc_date)} amount={<Amount value={b.gross} currency={v.currency} />} />
        ))}
        {moves.map((e) => <MoveRow key={e.id} v={v} e={e} />)}
      </div>
      {open === 'pay' && <PayOutForm v={v} onDone={() => setOpen(null)} />}
      {open === 'off' && <WriteOffOutForm v={v} onDone={() => setOpen(null)} />}
      {open == null && (v.may_pay || v.may_write_off || v.may_keep) && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {v.may_pay && <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={() => setOpen('pay')}>
            <Banknote size={14} /> Zahlung erfassen</button>}
          {v.may_write_off && <button type="button" className="erp-actbtn" onClick={() => setOpen('off')}>
            <XCircle size={14} /> Rest ausbuchen</button>}
          {v.may_keep && <button type="button" className="erp-actbtn" disabled={keep.busy}
            onClick={() => void keep.run(() => api.keepOut(v.voucher))}>Überzahlung behalten</button>}
        </div>
      )}
      {keep.error && <ErrorText msg={keep.error} />}
    </div>
  );
}

/** Eine Rechnung oder Einfuhr des Lieferanten – mit «Gegenbuchen» (`e`), solange nichts davon bezahlt ist. */
function BillRow({ v, place, e, lines = [], ...row }: { v: ExpenseVoucher; place: BillPlace; e?: MoneyEvent; lines?: Position[] } & Omit<ComponentProps<typeof LedgerRow>, 'actions'>) {
  const [undo, setUndo] = useState(false);
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      <LedgerRow {...row} actions={e && !undo ? (
        <button type="button" className="erp-linkbtn" data-tip="Danach lässt sich dasselbe Papier neu buchen"
          onClick={() => setUndo(true)}>Gegenbuchen</button>) : undefined} />
      {e && undo && <ReverseOut v={v} e={e} onDone={() => setUndo(false)} />}
      {lines.map((l) => <PositionRow key={l.line} v={v} place={place} line={l} />)}
    </div>
  );
}

type Position = NonNullable<ExpenseVoucher['bills'][number]['lines']>[number];

/** Eine Position der Rechnung – und zu welchem Auftrag sie gehört; das lässt sich jederzeit ändern (nur die Kosten wandern). */
function PositionRow({ v, place, line: l }: { v: ExpenseVoucher; place: BillPlace; line: Position }) {
  const [open, setOpen] = useState(false);
  const { busy, error, run } = useAction('Nicht geändert.');
  const move = async (order: number | null) => { if (await run(() => api.moveBillLine(v.voucher, l.line, order))) setOpen(false); };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, paddingLeft: 16 }}>
      <LedgerRow ident={l.text} meta={l.order ? <>zu <ObjId value={l.order.object_id} /></> : l.word}
        actions={v.may_move && !open ? (
          <button type="button" className="erp-linkbtn" data-tip="Nur die Kosten wandern – Rechnung und Zahlung bleiben hier"
            onClick={() => setOpen(true)}>Anderer Auftrag</button>) : undefined}
        amount={<Amount value={l.net} currency={v.currency} weight={400} />} />
      {open && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, paddingBottom: 6 }}>
          <ObjectSelect<Choice> label="Gehört zu Auftrag" value={l.order?.object_id ?? null}
            selected={l.order ? { object_id: l.order.object_id, name: l.order.name ?? '' } : null} onChange={(id) => { if (!busy) void move(id); }}
            find={findOrders} kind="object" scanLabel="Auftrag" emptyOption={l.kind === 'landed' ? 'Nach der Ware verteilt' : { object_id: place.objectId, name: place.name }} placeholder="Nummer oder Name" error={error} />
          <div><BackButton onClick={() => setOpen(false)} /></div>
        </div>
      )}
    </div>
  );
}

/** Eine Zahlung oder Ausbuchung an den Lieferanten – mit «Gegenbuchen», solange es geht. */
function MoveRow({ v, e }: { v: ExpenseVoucher; e: MoneyEvent }) {
  const [undo, setUndo] = useState(false);
  const struck = e.reversed_by != null;
  // Warum etwas nicht mehr gilt, steht an der Gegenbuchung – gezeigt am Durchgestrichenen.
  const undoing = struck ? v.events.find((x) => x.reverses === e.id) : undefined;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', opacity: struck ? 0.55 : 1 }}>
      <LedgerRow ident={<span style={{ textDecoration: struck ? 'line-through' : undefined }}>{e.word}</span>}
        meta={joined([e.reference ? `Ref. ${e.reference}` : null, e.reason])}
        actions={e.can_reverse && !undo ? (
          <button type="button" className="erp-linkbtn" onClick={() => setUndo(true)}>Gegenbuchen</button>) : undefined}
        date={day(e.doc_date)} amount={<Amount value={e.gross} currency={v.currency} />} />
      {undoing?.reason && <Quiet>Gegengebucht: {undoing.reason}</Quiet>}
      {undo && <ReverseOut v={v} e={e} onDone={() => setUndo(false)} />}
    </div>
  );
}

function ReverseOut({ v, e, onDone }: { v: ExpenseVoucher; e: MoneyEvent; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const { busy, error, run } = useAction('Nicht gegengebucht.');
  const go = async () => { if (await run(() => api.reverseOut(v.voucher, e.id, reason.trim()))) onDone(); };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '8px 0 4px' }}>
      <Field name="reason" label="Was war falsch?" value={reason} onChange={setReason} maxLength={200} required
        autoFocus placeholder="Doppelt erfasst" error={error || null} onEnter={() => void go()} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()}
          onClick={() => void go()}><Undo2 size={14} /> Gegenbuchen</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/** Beim Lieferanten dazu «Privat bezahlt»: jemand hat die Rechnung aus der eigenen Tasche bezahlt, die Firma schuldet es dieser Person. */
const OUT_METHODS = [...HAND_METHODS, { value: 'private', label: PAYMENT_METHODS.private }];

/** **Zahlung an den Lieferanten** – Betrag (vorbelegt: was offen ist), in Fremdwährung was die Bank belastete. */
function PayOutForm({ v, onDone }: { v: ExpenseVoucher; onDone: () => void }) {
  // Mehrere offene Rechnungen: welche bezahlt wird, wählt der Mensch – vorbelegt die zuerst fällige.
  const bills = v.bills.filter((b) => Number(b.open) > 0)
    .sort((a, b) => (a.due_on ?? '').localeCompare(b.due_on ?? '') || a.id - b.id);
  const many = v.bills.filter((b) => Number(b.open) > 0).length > 1;
  const [pays, setPays] = useState(many && bills.length ? String(bills[0].id) : '');
  const [amount, setAmount] = useState(many && bills.length ? bills[0].open : v.pay_amount ?? '');
  const choose = (id: string) => { setPays(id); setAmount(bills.find((b) => String(b.id) === id)?.open ?? v.pay_amount ?? ''); };
  const [when, setWhen] = useState(today());
  const [method, setMethod] = useState('bank');
  const [payer, setPayer] = useState<number | null>(null);
  const [reference, setReference] = useState('');
  const [chf, setChf] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  const foreign = v.currency !== HOME;
  const save = async (sure = false) => {
    setRefusal(null);
    const res = await run(() => api.payOut(v.voucher, { amount: amount.trim(), day: when || null, method, payer: method === 'private' ? payer : null,
      reference: reference.trim() || null, chf: foreign ? chf.trim() || null : null,
      pays: pays ? Number(pays) : null, sure }), (e) => setRefusal(refusalOf(e, 'Nicht gebucht.')));
    if (res) onDone();
  };
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {many && bills.length > 0 && (
        <div>
          <SearchSelect label="Für welche Rechnung?" value={pays} onChange={choose} emptyOption="Alle, die älteste zuerst"
            options={bills.map((b) => ({ value: String(b.id),
              label: joined([`${b.kind === 'import' ? 'Einfuhr' : 'Rechnung'} ${b.number}`, b.due_on ? `fällig ${day(b.due_on)}` : null, `offen ${formatAmount(b.open)}`]) }))} />
          {at('pays') && <ErrorText msg={at('pays')!} />}
        </div>
      )}
      <div style={grid}>
        <Field name="amount" label="Betrag" value={amount} onChange={setAmount} decimals={2} currency={v.currency}
          required error={at('amount')} onEnter={() => void save()} info="Brutto, wie er hinausging – mit Skonto weniger." />
        {foreign && <Field name="chf" label="Belastet" value={chf} onChange={setChf} decimals={2} currency={HOME}
          required={method === 'bank'} error={at('chf')} onEnter={() => void save()} info={chfInfo(method, 'out')} />}
        <DayField name="day" label="Valuta" value={when} onChange={setWhen} error={at('day')}
          info="Der Tag, an dem das Geld hinausging – nicht in der Zukunft." />
      </div>
      <div>
        <Label>Weg</Label>
        <Segmented value={method} onChange={setMethod} options={OUT_METHODS} />
        {at('method') && <ErrorText msg={at('method')!} />}
      </div>
      {method === 'private' && (
        <ObjectSelect label="Wer hat bezahlt?" value={payer} onChange={setPayer} find={findPeople} kind="user" scanLabel="Person"
          required error={at('payer')} />
      )}
      <Field name="reference" label="Referenz" value={reference} onChange={setReference} maxLength={80}
        placeholder="Referenz der Bank" error={at('reference')} onEnter={() => void save()} />
      {refusal && !['amount', 'chf', 'day', 'method', 'payer', 'reference', 'pays'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim() || (method === 'private' && !payer)}
          onClick={() => void save()}><Banknote size={14} /> Zahlung buchen</button>
        {refusal?.field === ASKED && <PayAnyway busy={busy} onClick={() => void save(true)} />}
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/** **Rest ausbuchen** beim Lieferanten (Skonto, Rundung) – je Satz, mit Grund. */
function WriteOffOutForm({ v, onDone }: { v: ExpenseVoucher; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const { busy, error, run } = useAction('Nicht ausgebucht.');
  const save = async () => { if (await run(() => api.writeOffOut(v.voucher, { reason: reason.trim() }))) onDone(); };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Segmented value={reason} onChange={setReason} options={WRITEOFF_REASONS.map((r) => ({ value: r, label: r }))} />
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required
        error={error || null} onEnter={() => void save()} info={`Offen ${v.open}${SEP}${v.currency}`} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()}
          onClick={() => void save()}><XCircle size={14} /> Rest ausbuchen</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}
