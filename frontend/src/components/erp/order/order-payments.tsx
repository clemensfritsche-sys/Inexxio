'use client';

import { useState } from 'react';
import { Banknote, CreditCard, MailCheck, Redo2, Undo2, XCircle } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, refusalOf, type Refusal } from '@/lib/use-action';
import { NOTHING, today } from '@/lib/when';
import { PAYMENT_METHODS, WRITEOFF_REASONS } from '@/lib/vocab';
import { type Choice } from '@/lib/find';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { DayField, Field } from '@/components/form/field';
import { BackButton } from './order-offer';
import type { MoneyEvent, Order, OrderMoney as Money } from '@/types';

/**
 * ►►► **Geld kommt herein – die Formulare** (E3, `docs/konzept/neubau/e3-geld-herein.md`; Aufbau E5 Runde 2 C). ◄◄◄
 * Zahlung, Rest ausbuchen, Rückzahlung (aus «Als Nächstes», `order-next`), Gegenbuchen und «Mit Karte
 * erstatten» (in der Zeile der Zahlung, `order-timeline`), «Überzahlung behalten» ohne Formular. Was geht,
 * sagt der Server (`may_*`, `can_*`). Jede Antwort ist der ganze Abschnitt – sie geht in den Cache.
 */

/** **Gegenbuchen** – mit Grund; die Gegenbuchung hebt die Zeile auf, nichts wird gelöscht. */
export function Reverse({ order, event, onDone }: { order: number; event: MoneyEvent; onDone: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gegengebucht.');
  const go = async () => {
    setRefusal(null);
    const res = await run(() => api.reverseMoney(event.id, reason.trim()), (e) => setRefusal(refusalOf(e, 'Nicht gebucht.')));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '8px 0 4px' }}>
      <Field name="reason" label="Was war falsch?" value={reason} onChange={setReason} maxLength={200} required
        autoFocus placeholder="Doppelt erfasst" error={refusal ? refusal.msg : null} onEnter={() => void go()} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()}
          onClick={() => void go()}><Undo2 size={14} /> Gegenbuchen</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/**
 * **«Bestätigung senden»** an einer Zahlung oder Rückzahlung (R1 Punkt 8, Inhaber 20.12.2026) – ein Klick schickt
 * der Partei eine Mail des Hauses, ohne Papier und ohne MWST (`payments.confirm`). Ist sie schon hinaus, heisst der
 * Knopf «Neu senden». Geht es nicht (`can_confirm`, Grund `confirm_why`), steht er nicht da.
 */
export function ConfirmPayment({ order, event }: { order: number; event: MoneyEvent }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht gesendet.');
  const again = event.confirmed_at != null;
  if (!event.can_confirm) return null;
  const go = async () => {
    const res = await run(() => api.confirmMoney(event.id, again));
    if (res) qc.setQueryData(qk.orderMoney(order), res);
  };
  return (
    <>
      <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ height: 30 }} disabled={busy}
        data-tip={again ? 'Die Bestätigung noch einmal schicken' : 'Eine Mail an die Partei – ohne Papier, ohne MWST'}
        onClick={() => void go()}>
        <MailCheck size={13} /> {again ? 'Neu senden' : 'Bestätigung senden'}
      </button>
      {error && <ErrorText msg={error} />}
    </>
  );
}

/** Ein neuer Schlüssel je Dialog – derselbe Schlüssel erstattet beim Dienst nie zweimal (E2). */
const dialogKey = () => (typeof crypto !== 'undefined' && 'randomUUID' in crypto
  ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`);

/**
 * **Mit Karte erstatten** (E5 Runde 2, E2) – Betrag (vorbelegt: was sich von DIESER Zahlung noch erstatten lässt,
 * `card_refund_left` vom Server), ein Schlüssel je Versuch: nach einer Abweisung zieht der Dialog einen neuen –
 * der alte ist beim Server verbraucht, ein zweiter Versuch mit anderem Betrag scheitert so nie an der Idempotenz.
 * Gebucht wird nichts: bis der Zahlungsdienst meldet, steht an der Zahlung «Erstattung ausgelöst, wird gebucht».
 */
export function CardRefund({ order, money, event, onDone }: { order: number; money: Money; event: MoneyEvent; onDone: () => void }) {
  const qc = useQueryClient();
  const [key, setKey] = useState(dialogKey);
  const cap = event.card_refund_left ?? '';
  const [amount, setAmount] = useState(cap);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht erstattet.');
  const go = async () => {
    setRefusal(null);
    const res = await run(() => api.cardRefund(order, { payment: event.id, amount: amount.trim(), key }),
      (e) => {
        setRefusal(refusalOf(e, 'Nicht erstattet.'));
        // Keine Antwort des Dienstes ist keine Abweisung: derselbe Schlüssel fragt noch einmal, nie doppelt.
        if (!(e instanceof ApiError && e.code === 'unsure')) setKey(dialogKey());
      });
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '8px 0 4px' }}>
      <Field name="amount" label="Betrag" value={amount} onChange={setAmount} decimals={2} currency={money.currency}
        required autoFocus error={refusal ? refusal.msg : null} onEnter={() => void go()}
        info={`Brutto, Teilbetrag erlaubt – höchstens ${cap || NOTHING}.`} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim()}
          onClick={() => void go()}><CreditCard size={14} /> Mit Karte erstatten</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/** Wie man eine Karte erstattet – an der Zahlung; das ERP bucht die Rückzahlung, sobald der Dienst meldet (E2). */
export const CARD_REFUND = 'Eine Kartenzahlung erstattet man an ihrer Zeile mit «Mit Karte erstatten» – gebucht wird, sobald der Zahlungsdienst es meldet.';

/** **Überzahlung behalten** – eine Handlung ohne Formular: das Zuviel wird Entgelt, je Steuersatz. */
export function useKeep(order: number) {
  const keep = useAction('Nicht gebucht.');
  const qc = useQueryClient();
  const run = async () => {
    const res = await keep.run(() => api.keepOverpayment(order));
    if (res) qc.setQueryData(qk.orderMoney(order), res);
  };
  return { run, busy: keep.busy, error: keep.error };
}

/** Wer bezahlt hat – eine Person oder eine Firma (dieselbe Suche wie überall). */
export const findPayers = (q: string): Promise<Choice[]> => Promise.all([api.searchPeople(q), api.searchCompanies(q)])
  .then(([people, firms]) => [
    ...people.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })),
    ...firms.map((f) => ({ object_id: f.object_id, name: f.legal_name })),
  ]);

/** Die Hauswährung – in ihr fragt kein Formular nach Franken. */
export const HOME = 'CHF';

/**
 * **Was das Feld «in CHF» braucht** (E5b-1, W6): bei einer Überweisung der Betrag der Bank (Pflicht, er steht auf
 * dem Auszug), bar oder mit Karte am Terminal freiwillig – leer gilt der Monatskurs.
 */
export function chfInfo(method: string, way: 'in' | 'out'): string {
  if (method === 'bank') return way === 'in' ? 'Was die Bank in Franken gutschrieb, wie auf dem Auszug. Eine Vorauszahlung mit MWST rechnet zum Kurs der ESTV.'
    : 'Was die Bank in Franken belastete – er steht auf dem Auszug.';
  if (method === 'card' && way === 'out') return 'Der Betrag in Franken auf der Kartenabrechnung – mit ihm stimmt die Firmenkarte auf den Rappen; leer = Monatskurs.';
  if (method === 'card') return 'Der Betrag in Franken auf dem Beleg des Terminals; leer = Monatskurs.';
  return 'Freiwillig – leer gilt der Monatskurs.';
}

/** Das Feld der Rückfrage «vielleicht schon erfasst» (`payments.twin_question`) – beantwortet mit «Trotzdem buchen». */
export const ASKED = 'sure';

/** **«Trotzdem buchen»** – steht neben «Zahlung buchen», sobald der Server nachfragt. */
export function PayAnyway({ busy, onClick }: { busy: boolean; onClick: () => void }) {
  return <button type="button" className="erp-actbtn" disabled={busy} onClick={onClick}>Trotzdem buchen</button>;
}

/** Die Wege, die von Hand gehen – online bucht nur der Zahlungsdienst selbst, privat bezahlt ist nur eine Lieferantenrechnung. */
export const HAND_METHODS = Object.entries(PAYMENT_METHODS)
  .filter(([k]) => k !== 'online' && k !== 'private').map(([value, label]) => ({ value, label }));

/**
 * **Zahlung erfassen** – Betrag (vorbelegt: was offen ist), Valuta (heute), Weg, Zahler (vorbelegt: die
 * Partei – nur ändern, wenn jemand anderes bezahlt hat), Referenz. Vor der Rechnung wird es eine
 * Vorauszahlung mit Quittung; die steht danach in der Liste.
 */
export function PaymentForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const [amount, setAmount] = useState(Number(money.open) > 0 ? money.open : '');
  const [when, setWhen] = useState(today());
  const [method, setMethod] = useState('bank');
  const [payer, setPayer] = useState<number | null>(null);
  const [reference, setReference] = useState('');
  const [chf, setChf] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const party = order.party;
  const foreign = money.currency !== HOME;
  const save = async (sure = false) => {
    setRefusal(null);
    const res = await run(() => api.recordPayment(order.object_id, {
      amount: amount.trim(), day: when || null, method,
      payer: payer ?? null, reference: reference.trim() || null, chf: foreign ? chf.trim() || null : null, sure,
    }), (e) => setRefusal(refusalOf(e, 'Nicht gebucht.')));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, }}>
      <div style={grid}>
        <Field name="amount" label="Betrag" value={amount} onChange={setAmount} decimals={2} currency={money.currency}
          required error={at('amount')} onEnter={() => void save()} info="Brutto, wie er einging." />
        {foreign && (
          <Field name="chf" label="Gutgeschrieben" value={chf} onChange={setChf} decimals={2} currency={HOME}
            required={method === 'bank'} error={at('chf')} onEnter={() => void save()} info={chfInfo(method, 'in')} />
        )}
        <DayField name="day" label="Valuta" value={when} onChange={setWhen} error={at('day')}
          info="Der Tag, an dem das Geld einging – nicht in der Zukunft." />
      </div>
      <div>
        <Label>Weg</Label>
        <Segmented value={method} onChange={setMethod} options={HAND_METHODS} />
        {at('method') && <ErrorText msg={at('method')!} />}
      </div>
      <ObjectSelect<Choice> label="Bezahlt von" value={payer ?? party.object_id}
        selected={payer == null ? { object_id: party.object_id, name: party.name ?? '' } : undefined}
        find={findPayers} placeholder="Nummer oder Name"
        onChange={(id) => setPayer(id == null || id === party.object_id ? null : id)} error={at('payer')} />
      <Field name="reference" label="Referenz" value={reference} onChange={setReference} maxLength={80}
        placeholder="Referenz der Bank" error={at('reference')} onEnter={() => void save()}
        info="Die Referenz der Gutschrift – eine Referenz gehört zu genau einer Zahlung." />
      {/* Ein Feld, das dieses Formular nicht hat (z. B. der Halt einer Position «lines.0.work_place»), steht hier als Satz. */}
      {refusal && !['amount', 'chf', 'day', 'method', 'payer', 'reference'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim()}
          onClick={() => void save()}><Banknote size={14} /> Zahlung buchen</button>
        {refusal?.field === ASKED && <PayAnyway busy={busy} onClick={() => void save(true)} />}
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/** **Rest ausbuchen** – mit Grund; die Vorschläge sind Knöpfe, der Text bleibt frei. */
export function WriteOffForm({ order, onDone }: { order: number; onDone: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht ausgebucht.');
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.writeOff(order, { reason: reason.trim() }), (e) => setRefusal(refusalOf(e, 'Nicht gebucht.')));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, }}>
      <Segmented value={reason} onChange={setReason}
        options={WRITEOFF_REASONS.map((r) => ({ value: r, label: r }))} />
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required
        error={refusal?.field === 'reason' || refusal?.field == null ? refusal?.msg ?? null : null}
        onEnter={() => void save()} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()}
          onClick={() => void save()}><XCircle size={14} /> Rest ausbuchen</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/**
 * **Rückzahlung erfassen** (Z1) – Betrag (vorbelegt: die Überzahlung), Tag (heute), Weg (ohne online –
 * eine Karte erstattet der Zahlungsdienst), Empfänger (vorbelegt: wer zuletzt bezahlt hat), Referenz.
 */
export function RefundForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const preset = money.refund_payee ?? { object_id: order.party.object_id, name: order.party.name ?? null };
  const [amount, setAmount] = useState(money.refund_amount ?? '');
  const [when, setWhen] = useState(today());
  const [method, setMethod] = useState('bank');
  const [payee, setPayee] = useState<number | null>(null);
  const [reference, setReference] = useState('');
  const [chf, setChf] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const foreign = money.currency !== HOME;
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.recordRefund(order.object_id, {
      amount: amount.trim(), day: when || null, method,
      payee: payee ?? preset.object_id, reference: reference.trim() || null, chf: foreign ? chf.trim() || null : null,
    }), (e) => setRefusal(refusalOf(e, 'Nicht gebucht.')));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, }}>
      <div style={grid}>
        <Field name="amount" label="Betrag" value={amount} onChange={setAmount} decimals={2} currency={money.currency}
          required error={at('amount')} onEnter={() => void save()} info="Brutto, höchstens die Überzahlung." />
        {foreign && (
          <Field name="chf" label="Belastet" value={chf} onChange={setChf} decimals={2} currency={HOME}
            required={method === 'bank'} error={at('chf')} onEnter={() => void save()} info={chfInfo(method, 'out')} />
        )}
        <DayField name="day" label="Tag" value={when} onChange={setWhen} error={at('day')}
          info="Der Tag, an dem das Geld hinausging – nicht in der Zukunft." />
      </div>
      <div>
        <Label>Weg</Label>
        <Segmented value={method} onChange={setMethod} options={HAND_METHODS} tip={CARD_REFUND} />
        {at('method') && <ErrorText msg={at('method')!} />}
      </div>
      <ObjectSelect<Choice> label="An" value={payee ?? preset.object_id}
        selected={payee == null ? { object_id: preset.object_id, name: preset.name ?? '' } : undefined}
        find={findPayers} placeholder="Nummer oder Name"
        onChange={(id) => setPayee(id == null || id === preset.object_id ? null : id)} error={at('payee')} />
      <Field name="reference" label="Referenz" value={reference} onChange={setReference} maxLength={80}
        placeholder="Referenz der Bank" error={at('reference')} onEnter={() => void save()} />
      {refusal && !['amount', 'chf', 'day', 'method', 'payee', 'reference'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim()}
          onClick={() => void save()}><Redo2 size={14} /> Rückzahlung buchen</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}
