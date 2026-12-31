'use client';

import { useState } from 'react';
import {
  Ban, Eye, FilePlus, Handshake, House, Send, Undo2, UserRound,
  type LucideIcon,
} from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { ASKED, useAction, refusalOf, type Refusal } from '@/lib/use-action';
import { dayWritten, today } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { ACCEPT_WAYS, OWNERSHIP, type Ownership } from '@/lib/vocab';
import { PAPER_WORDS, offerBody } from '@/lib/mail-draft';
import { AnywayButton, Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjectSelect } from '@/components/erp/object-select';
import { Amount } from '@/components/erp/ui/ledger';
import { DraftSheet, Sheet } from '@/components/erp/document-draft';
import { Paper } from '@/components/beleg/paper';
import { DayField, Field } from '@/components/form/field';
import { ReferenceField, ServiceDate, serviceBody, servicePeriod, useOfferPaper, type Service } from './order-paper';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { settleProposal } from '@/lib/assistant';
import { leftOver } from '@/lib/proposal';
import type { ProposedForm } from './order-form';
import type { Order, OrderMoney as Money } from '@/types';
import { SEP } from '@/lib/words';
import { findDocuments, findPeople, type Choice } from '@/lib/find';

/**
 * ►►► **Die Formulare der Papiere am Abschnitt «Geld»** (E4, `docs/konzept/neubau/e4-offerte-schluss.md`;
 * Aufbau E5 Runde 2 C). ◄◄◄ Offerte (mit «gültig bis» und der Anzahlung), Zusage, Ablehnung, Anzahlungs-
 * und Teilrechnung, Rechnung – geöffnet aus «Als Nächstes» (`order-next`), je mit «Zurück»; die drei Knöpfe
 * eines Papiers (`PaperButtons`: per Mail – der eine schwarze –, Vorschau, ohne Mail) und die Eigentumswahl.
 * Die Oberfläche baut keine Regel nach: jede Antwort ist der ganze Abschnitt.
 */

/** Ein Tag in `n` Tagen als «JJJJ-MM-TT» – «gültig bis» ist vorbelegt mit heute + 30. */
const inDays = (n: number) => today(new Date(Date.now() + n * 86_400_000));
const OFFER_DAYS = 30;
/** Die Knöpfe neben «gültig bis» (D3) – in so vielen Tagen. */
const VALID_DAYS = [14, 30, 60] as const;

/** Verlangt die Fassung eine Offerte (Verrechnung «Offerte → …», D1)? */
export const needsOffer = (money: Money) => money.billing === 'offer' || money.billing === 'deposit';

const ROW = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } as const;
const FORM = { display: 'flex', flexDirection: 'column', gap: 12 } as const;
const GRID = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', maxWidth: 400 } as const;

// ─── Eigentum ────────────────────────────────────────────────────────────────

const OWN_ORDER: Ownership[] = ['party', 'us'];
const OWN_ICONS: Record<Ownership, LucideIcon> = { party: UserRound, us: House };

/**
 * **Wohin das Eigentum an der Ware geht** (R15) – zwei Knöpfe, nichts vorbelegt; nur mit einer
 * Position «Ware». Nach der Zusage eingefroren (nur noch das Wort). Steht nicht auf dem Papier.
 */
export function OwnershipChoice({ order, money }: { order: number; money: Money }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht gespeichert.');
  if (!money.needs_ownership && !money.ownership) return null;
  const chosen = (money.ownership ?? null) as Ownership | null;
  const pick = async (o: Ownership) => {
    const res = await run(() => api.setOwnership(order, o));
    if (res) qc.setQueryData(qk.orderMoney(order), res);
  };
  if (!money.may_own) {
    return (
      <div style={{ fontSize: 13, color: 'var(--fg-2)' }} data-tip="Fest seit der Zusage bzw. der ersten Rechnung">
        <span style={{ color: 'var(--fg-3)' }}>Eigentum an der Ware: </span>
        {chosen ? OWNERSHIP[chosen] : 'nicht gewählt'}
      </div>
    );
  }
  return (
    <div>
      <Label missing={!chosen}>Eigentum an der Ware</Label>
      <div className="erp-choice" role="group" aria-label="Eigentum an der Ware">
        {OWN_ORDER.map((k) => {
          const Icon = OWN_ICONS[k];
          return (
            <button key={k} type="button" className="erp-choice-tile" aria-pressed={chosen === k}
              disabled={busy} onClick={() => void pick(k)}>
              <Icon size={20} aria-hidden /> {OWNERSHIP[k].charAt(0).toUpperCase() + OWNERSHIP[k].slice(1)}
            </button>
          );
        })}
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** **Die Knöpfe eines Papiers**: per Mail stellen (der eine schwarze Knopf), Vorschau, ohne Mail, Zurück.
 *  Rot gibt es hier nicht – auch nicht für «Endgültig …» (rot ist nur der Kopf des Auftrags, E5 Runde 2 C2).
 *  `send` · `issue` · `sure` ersetzen die Wörter (Gutschrift «freigeben», Storno «stornieren»). */
export function PaperButtons({ word, busy, onMail, onLook, onIssue, onBack, send, issue, sure: sureWord, halt }: {
  word: string; busy: boolean;
  /** Ohne `onMail` kein Senden: die Partei hat keine E-Mail, oder es entsteht kein Papier – dann ist «Ohne Mail» der schwarze Knopf. */
  onMail?: () => void; onLook: () => void; onIssue: () => void; onBack?: () => void;
  send?: string; issue?: string; sure?: string;
  /** Was dem Papier noch fehlt (der Satz des Servers) – dann stehen nur «Vorschau» und «Zurück» da. */
  halt?: string | null;
}) {
  const [sure, setSure] = useState(false);
  if (halt) {
    return (
      <>
        <GateLock sentence={halt} />
        <div style={ROW}>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={onLook}
            data-tip="Das Papier, wie es freigegeben würde – ohne Nummer"><Eye size={14} /> Vorschau</button>
          {onBack && <BackButton onClick={onBack} />}
        </div>
      </>
    );
  }
  return (
    <div style={ROW}>
      {onMail && (
        <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={onMail}
          disabled={busy} data-tip={`Eine Mail an die Partei – mit «Freigeben und senden» bekommt die ${word} ihre Nummer`}>
          <Send size={14} /> {send ?? `${word} stellen`}</button>
      )}
      <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={onLook}
        data-tip="Das Papier, wie es freigegeben würde – ohne Nummer"><Eye size={14} /> Vorschau</button>
      {!sure
        ? <button type="button" className={`erp-actbtn ${onMail ? 'erp-actbtn-neutral' : 'erp-actbtn-primary'}`}
            onClick={() => setSure(true)} data-tip="Nummer und Papier – ohne Mail; endgültig">{issue ?? 'Ohne Mail stellen'}</button>
        : <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
            onClick={() => { setSure(false); onIssue(); }} style={{ borderColor: 'var(--fg-1)' }}>
            {sureWord ?? 'Endgültig stellen – Nummer ziehen'}</button>}
      {onBack && <BackButton onClick={onBack} />}
    </div>
  );
}

/** **«Zurück»** – jedes Formular hat es; es schliesst nur das Formular. */
export function BackButton({ onClick }: { onClick: () => void }) {
  return <button type="button" className="erp-actbtn" onClick={onClick}><Undo2 size={14} /> Zurück</button>;
}

/** Das Papier ohne Nummer im Blatt über der Seite – beim Storno alle seine Papiere untereinander. */
export function PreviewSheet({ word, html, onClose }: { word: string; html: string | string[]; onClose: () => void }) {
  const all = Array.isArray(html) ? html : [html];
  return (
    <Sheet label={`Vorschau: ${word}`} onClose={onClose}>
      <div style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {all.map((h, n) => <Paper key={n} html={h} label={`Vorschau: ${word}`} />)}
      </div>
    </Sheet>
  );
}

/**
 * **Offerte stellen** – «gültig bis» mit den Knöpfen 14 · 30 · 60 Tage und dem ausgeschriebenen Datum (D3),
 * bei der Verrechnung mit Anzahlung die Anzahlung (D4: vorbelegt mit dem Anteil der Fassung, wahlweise ein
 * Betrag); Vorschau, per Mail oder ohne.
 */
export function OfferForm({ order, money, onDone, given = null }: {
  order: Order; money: Money; onDone: () => void;
  /** Aus einem Vorschlag: die Werte stehen schon da, gestellt wird hier. */
  given?: ProposedForm | null;
}) {
  const said = given?.proposal.body ?? {};
  const qc = useQueryClient();
  const [until, setUntil] = useState(() => (typeof said.valid_until === 'string' ? said.valid_until : inDays(OFFER_DAYS)));
  const deposit = useDepositShare(money.billing !== 'deposit' ? null
    : said.deposit_percent != null ? Number(said.deposit_percent) : money.offer_deposit_percent ?? null,
  said.deposit_amount != null ? String(said.deposit_amount) : null);
  const [paper, setPaper] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gestellt.');
  const mail = useOfferPaper(order);
  const withDeposit = money.billing === 'deposit';
  const share = withDeposit ? deposit.share : { percent: null, amount: null };
  const { body, draft } = offerBody(until, share);
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht gestellt.'));
  const look = async () => {
    setRefusal(null);
    const res = await run(() => api.offerPreview(order.object_id, body), fail);
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    setRefusal(null);
    const res = await run(() => api.issueOffer(order.object_id, body), fail);
    if (!res) return;
    if (given) settleProposal(given.handgriff);
    qc.setQueryData(qk.orderMoney(order.object_id), res);
    onDone();
  };
  const own = ['valid_until', 'deposit_percent', 'deposit_amount'];
  return (
    <div style={FORM}>
      <ProposalLeft items={leftOver(given?.proposal, withDeposit ? own : ['valid_until'])} />
      <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap' }}>
        <div style={{ width: 160 }}>
          <DayField name="valid_until" label="Gültig bis" value={until} onChange={setUntil} min={today()}
            error={refusal?.field === 'valid_until' ? refusal.msg : null}
            info={`Bis dahin lässt sich die Offerte ${mail ? 'über ihren Link' : 'schriftlich'} annehmen oder ablehnen; ist sie danach weder angenommen noch abgelehnt, meldet sich «Offerte nachfassen».`} />
        </div>
        <div style={ROW} role="group" aria-label="Gültig für">
          {VALID_DAYS.map((n) => (
            <button key={n} type="button" className="erp-actbtn erp-actbtn-neutral" aria-pressed={until === inDays(n)}
              onClick={() => setUntil(inDays(n))}>{n} Tage</button>
          ))}
        </div>
        {until && <Quiet>{dayWritten(until)}</Quiet>}
      </div>
      {withDeposit && (
        <DepositShare word="Anzahlung" state={deposit} currency={money.currency} refusal={refusal}
          percentField="deposit_percent" amountField="deposit_amount"
          info={money.offer_deposit_percent != null ? `Aus der Fassung: ${money.offer_deposit_percent} %.` : undefined} />
      )}
      <PaperButtons word={PAPER_WORDS.offer} busy={busy} onBack={onDone}
        onMail={mail && (() => mail({ ...draft, handgriff: given?.handgriff }))}
        onLook={() => void look()} onIssue={() => void issue()} />
      {refusal && !own.includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      {paper !== null && <PreviewSheet word={PAPER_WORDS.offer} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}

/** Ein Anteil am Total: Prozent ODER Betrag brutto – der Zustand der beiden Felder. */
function useDepositShare(percentPreset: number | null, amountPreset: string | null) {
  const [mode, setMode] = useState<string>(amountPreset != null ? 'amount' : 'percent');
  const [percent, setPercent] = useState(percentPreset != null ? String(percentPreset) : '');
  const [amount, setAmount] = useState(amountPreset ?? '');
  const share = mode === 'percent'
    ? { percent: percent.trim() ? Number(percent) : null, amount: null }
    : { percent: null, amount: amount.trim() || null };
  const empty = mode === 'percent' ? !percent.trim() : !amount.trim();
  return { mode, setMode, percent, setPercent, amount, setAmount, share, empty };
}
type DepositState = ReturnType<typeof useDepositShare>;

/** Die Wahl Prozent · Betrag und das eine Feld – für die Offerte (D4) und die Anzahlungs- bzw. Teilrechnung. */
function DepositShare({ word, state, currency, refusal, percentField, amountField, info, amountInfo }: {
  word: string; state: DepositState; currency: string; refusal: Refusal;
  percentField: string; amountField: string; info?: string; amountInfo?: string;
}) {
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  return (
    <>
      <div style={{ maxWidth: 260 }}><Segmented value={state.mode} onChange={state.setMode} options={SHARE} /></div>
      <div style={GRID}>
        {state.mode === 'percent'
          ? <Field name={percentField} label={`${word} (%)`} value={state.percent} onChange={state.setPercent} decimals={0}
              required error={at(percentField)} info={`${info ? `${info} ` : ''}Ganze Zahl 1–100 – vom Total brutto.`} />
          : <Field name={amountField} label={`${word} brutto`} value={state.amount} onChange={state.setAmount}
              decimals={2} currency={currency} required error={at(amountField)} info={amountInfo ?? 'Höchstens das Total; verteilt nach den Sätzen.'} />}
      </div>
    </>
  );
}

const REJECT_ORDER = ['price', 'date', 'competitor', 'postponed', 'other'];

/**
 * **Ablehnung erfassen** (D5) – wer (vorbelegt die Partei), wie (Mail · Telefon · Brief · vor Ort), der
 * Grund freiwillig (die Gründe vom Server) und ein Satz dazu. Genau einmal je Offerte; der Auftrag bleibt.
 */
export function RejectForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState(order.party.name ?? '');
  const [via, setVia] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [note, setNote] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht erfasst.');
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  const words = money.reject_reasons ?? {};
  const reasons = REJECT_ORDER.filter((k) => k in words).map((value) => ({ value, label: words[value] }));
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.rejectOffer(order.object_id, {
      name: name.trim(), via: via as Via, reason: (reason || null) as Reason | null, note: note.trim() || null,
    }), (e) => setRefusal(refusalOf(e, 'Nicht erfasst.')));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  return (
    <div style={FORM}>
      <Field name="name" label="Wer hat abgelehnt" value={name} onChange={setName} maxLength={200} required error={at('name')} />
      <div>
        <Label missing={!via}>Wie</Label>
        <Segmented value={via} onChange={setVia} options={HAND_WAYS} />
        {at('via') && <ErrorText msg={at('via')!} />}
      </div>
      <div>
        <Label>Grund (freiwillig)</Label>
        <Segmented value={reason} onChange={(v) => setReason(v === reason ? '' : v)} options={reasons} />
      </div>
      <Field name="note" label="Ein Satz dazu (freiwillig)" value={note} onChange={setNote} maxLength={500} rows={2}
        error={at('note')} />
      {refusal && !['name', 'via', 'note'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div style={ROW}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !name.trim() || !via}
          onClick={() => void save()}><Ban size={14} /> Ablehnung festhalten</button>
        <BackButton onClick={onDone} />
      </div>
    </div>
  );
}

/** Die Wege einer Zusage von Hand – «per Link» kommt nur von `/dokument`. */
const HAND_WAYS = Object.entries(ACCEPT_WAYS).filter(([k]) => k !== 'link').map(([value, label]) => ({ value, label }));
type Via = 'mail' | 'phone' | 'letter' | 'site';
type Reason = 'price' | 'date' | 'competitor' | 'postponed' | 'other';

/**
 * **Zusage erfassen** – wer (Name vorbelegt mit der Partei, die Person dazu), wie (Mail · Telefon ·
 * Brief · vor Ort, nichts vorbelegt) und optional das Dokument, das sie belegt. Genau einmal.
 */
export function AcceptForm({ order, onDone }: { order: Order; onDone: () => void }) {
  const qc = useQueryClient();
  const party = order.party;
  const [name, setName] = useState(party.name ?? '');
  const [person, setPerson] = useState<number | null>(null);
  const [via, setVia] = useState<string>('');
  const [doc, setDoc] = useState<Choice | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht erfasst.');
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  const save = async () => {
    setRefusal(null);
    const res = await run(() => api.acceptOffer(order.object_id, {
      name: name.trim(), person: person ?? null, via: via as Via, document: doc?.object_id ?? null,
    }), (e) => setRefusal(refusalOf(e, 'Nicht erfasst.')));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  return (
    <div style={FORM}>
      <Field name="name" label="Wer hat zugesagt" value={name} onChange={setName} maxLength={200} required
        error={at('name')} onEnter={() => void save()} info="Der Name, wie die Person ihn gesagt oder geschrieben hat." />
      <ObjectSelect<Choice> label="Person" value={person ?? party.object_id}
        selected={person == null ? { object_id: party.object_id, name: party.name ?? '' } : undefined}
        find={findPeople} placeholder="Nummer oder Name"
        onChange={(id) => setPerson(id == null || id === party.object_id ? null : id)} error={at('person')} />
      <div>
        <Label missing={!via}>Wie</Label>
        <Segmented value={via} onChange={setVia} options={HAND_WAYS} />
        {at('via') && <ErrorText msg={at('via')!} />}
      </div>
      <div style={{ display: 'flex', gap: 6, alignItems: 'flex-start' }}>
        <span style={{ flex: 1, minWidth: 0 }}>
          <ObjectSelect<Choice> label="Beleg (optional)" value={doc?.object_id ?? null} selected={doc} find={findDocuments} kind="object"
            placeholder="Die unterschriebene Bestellung" error={at('document')}
            onChange={(id, opt) => setDoc(id == null ? null : opt ?? { object_id: id, name: String(id) })} />
        </span>
        <button type="button" aria-label="Neues ablegen" data-tip="Neues ablegen – Datei, Scan oder Verfassen"
          onClick={() => setDrafting(true)}
          style={{ border: 0, background: 'none', width: 44, height: 52, marginTop: 8, cursor: 'pointer', color: 'var(--fg-3)',
            display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
          <FilePlus size={16} /></button>
      </div>
      {refusal && !['name', 'person', 'via', 'document'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div style={ROW}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !name.trim() || !via}
          onClick={() => void save()}><Handshake size={14} /> Zusage festhalten</button>
        <BackButton onClick={onDone} />
      </div>
      {drafting && (
        <DraftSheet seed={{ refs: [{ object_id: order.object_id, label: `Auftrag ${order.object_id}` }] }}
          onCancel={() => setDrafting(false)}
          onFiled={(d) => { setDrafting(false); setDoc({ object_id: d.object_id, name: `${d.art}${SEP}${d.name}` }); }} />
      )}
    </div>
  );
}

const SHARE = [{ value: 'percent', label: 'Prozent' }, { value: 'amount', label: 'Betrag' }];

/** Der Halt ohne IBAN für Anzahlung, Teilrechnung und Stornogebühr – solange noch gar nichts bezahlt ist. */
export const unpaidHalt = (money: Money): string | null =>
  (Number(money.paid ?? 0) > 0 ? null : money.iban_why ?? null);

/**
 * **Anzahlungs- oder Teilrechnung** – ein Anteil des Totals: Prozent ODER Betrag (brutto), bei der
 * Anzahlung vorbelegt mit der Anzahlung der angenommenen Offerte (D4); die Teilrechnung nennt ihren Leistungszeitraum.
 * Was noch zu stellen ist, steht dabei (`billable`).
 */
export function PartForm({ order, money, kind, onDone }: {
  order: Order; money: Money; kind: 'deposit' | 'partial'; onDone: () => void;
}) {
  const qc = useQueryClient();
  // Die Anzahlung übernimmt die der angenommenen Offerte (D4) – Prozent oder Betrag, änderbar.
  const preset = kind === 'deposit' ? money.deposit_percent ?? null : null;
  const amountPreset = kind === 'deposit' ? money.deposit_amount ?? null : null;
  const state = useDepositShare(preset, amountPreset);
  const [service, setService] = useState<Service>({ service_from: '', service_to: '' });
  const [reference, setReference] = useState(money.reference ?? '');
  const [paper, setPaper] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gestellt.');
  const mail = useOfferPaper(order);
  const word = PAPER_WORDS[kind];
  const { share, empty } = state;
  const body = { ...share, ...(kind === 'partial' ? serviceBody(service) : { service_from: null, service_to: null }),
    reference: reference.trim() || null, sure: false };
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht gestellt.'));
  const look = async () => {
    setRefusal(null);
    const res = await run(() => api.partPreview(order.object_id, kind, body), fail);
    if (res) setPaper(res.html);
  };
  const issue = async (sure = false) => {
    setRefusal(null);
    // Die Antwort ist die Rechnung; der Abschnitt lädt nach (`feed.TOUCHES`).
    const res = await run(() => api.issuePart(order.object_id, kind, { ...body, sure }), fail);
    if (res) { void qc.invalidateQueries({ queryKey: qk.orderMoney(order.object_id) }); onDone(); }
  };
  return (
    <div style={FORM}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-3)' }}>
        <span>{word}{SEP}noch zu stellen</span>
        <Amount value={money.billable} currency={money.currency} />
        <span>von</span>
        <Amount value={money.gross} currency={money.currency} weight={500} />
      </div>
      <DepositShare word="Anteil" state={state} currency={money.currency} refusal={refusal}
        percentField="percent" amountField="amount"
        info={preset != null || amountPreset != null ? 'Aus der Offerte.' : undefined}
        amountInfo={`Höchstens ${money.currency} ${formatAmount(money.billable)}; verteilt nach den Sätzen.`} />
      {kind === 'partial' && <ServiceDate service={service} setService={setService} />}
      <ReferenceField value={reference} onChange={setReference} />
      {empty ? <div style={ROW}><Quiet>Zuerst den Anteil angeben.</Quiet><BackButton onClick={onDone} /></div> : (
        <PaperButtons word={word} busy={busy} onBack={onDone} halt={unpaidHalt(money)}
          onMail={mail && (() => mail({ paper: kind, reference, ...share, ...(kind === 'partial' ? service : {}) }))}
          onLook={() => void look()} onIssue={() => void issue()} />
      )}
      {refusal && !['percent', 'amount'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      {refusal?.field === ASKED && (
        <div style={ROW}><AnywayButton label="Trotzdem stellen" busy={busy} onClick={() => void issue(true)} /></div>
      )}
      {paper !== null && <PreviewSheet word={word} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}

/**
 * **Rechnung stellen** – Leistungsdatum oder Zeitraum, «Vorschau» (das Papier ohne Nummer), «Rechnung
 * stellen» (die Mail an die Partei, «Freigeben und senden») und – ohne Mail – «Ohne Mail stellen».
 * Geht es nicht, steht nur das Schloss mit dem Satz des Servers.
 */
/** Der Knopf der Rechnung: «Rechnung stellen», über 0 mit Ausfuhr «Proforma stellen» (Abnahme E5b-2). */
export const issueLabel = (money: Money) =>
  (money.invoice_word && money.invoice_word !== PAPER_WORDS.invoice ? 'Proforma stellen' : `${PAPER_WORDS.invoice} stellen`);

export function IssueForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const [service, setService] = useState<Service>(() => servicePeriod(order));
  const [reference, setReference] = useState(money.reference ?? '');
  const body = { ...serviceBody(service), reference: reference.trim() || null };
  const [paper, setPaper] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht gestellt.');
  const offer = useOfferPaper(order);
  // Über 0 mit Ausfuhr heisst das Papier «Proforma-Rechnung» und bringt seinen Satz für die Mail (E5b-2, A4).
  const word = money.invoice_word || PAPER_WORDS.invoice;
  if (!money.may_issue) return <GateLock sentence={money.why ?? ''} />;
  const look = async () => {
    const res = await run(() => api.invoicePreview(order.object_id, body));
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    // Die Antwort lädt den Auftrag nach (`feed.TOUCHES`): danach steht die Rechnung da.
    const res = await run(() => api.issueInvoice(order.object_id, body));
    if (res) onDone();
  };
  return (
    <div style={FORM}>
      <ServiceDate service={service} setService={setService} />
      <ReferenceField value={reference} onChange={setReference} />
      <PaperButtons word={word} busy={busy} onBack={onDone} send={issueLabel(money)} halt={money.iban_why}
        onMail={offer && (() => offer({ ...service, reference, word, lead: money.invoice_lead ?? undefined }))}
        onLook={() => void look()} onIssue={() => void issue()} />
      {error && <ErrorText msg={error} />}
      {paper !== null && <PreviewSheet word={word} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}
