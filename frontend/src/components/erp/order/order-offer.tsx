'use client';

import { useState, type ReactNode } from 'react';
import {
  Check, CircleDollarSign, Eye, FilePlus, FileSignature, HandCoins, Handshake, House, Layers, Send, UserRound,
  type LucideIcon,
} from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day, today } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { ACCEPT_WAYS, OWNERSHIP, type Ownership } from '@/lib/vocab';
import { PAPER_WORDS } from '@/lib/mail-draft';
import { Label, Segmented } from '@/components/erp/controls';
import { StatusDot } from '@/components/erp/fields';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjectSelect } from '@/components/erp/object-select';
import { ObjId } from '@/components/erp/obj-id';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DraftSheet, Sheet } from '@/components/erp/document-draft';
import { Paper } from '@/components/beleg/paper';
import { DayField, Field } from '@/components/form/field';
import { ServiceDate, serviceBody, useOfferPaper, type Service } from './order-paper';
import type { Order, OrderMoney as Money } from '@/types';

/**
 * ►►► **Offerte, Zusage, Anzahlung und Teil am Abschnitt «Geld»** (E4, `docs/konzept/neubau/
 * e4-offerte-schluss.md` «Was man sieht»). ◄◄◄ Oben die Stufen als Leiste (Offerte · Zusage ·
 * Rechnungen), darunter EIN Hauptknopf nach `MoneyOut.next` – «Offerte stellen» → «Zusage erfassen»
 * → «Anzahlungsrechnung stellen» → «Rechnung stellen» (`order-money.Issue`). «Teilrechnung» und eine
 * Anzahlung von Hand sind leise Knöpfe; was nicht geht, sagt seinen Grund im Hover (`why_*`). Die
 * Oberfläche baut keine Regel nach: jede Antwort ist der ganze Abschnitt.
 */

/** Eine Abweisung des Servers und ihr Feld – sie steht dort, nicht oben. */
type Refusal = { field: string | null; msg: string } | null;
const refusalOf = (e: unknown, fallback: string): Refusal =>
  ({ field: e instanceof ApiError ? e.field ?? null : null, msg: e instanceof Error ? e.message : fallback });

/** Ein Tag in `n` Tagen als «JJJJ-MM-TT» – «gültig bis» ist vorbelegt mit heute + 30. */
const inDays = (n: number) => today(new Date(Date.now() + n * 86_400_000));
const OFFER_DAYS = 30;

const ROW = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } as const;
const FORM = { display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0', borderTop: '1px solid var(--border-1)' } as const;
const GRID = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', maxWidth: 400 } as const;

// ─── Die Stufen ──────────────────────────────────────────────────────────────

/** Gilt die Stufe des Belegs mit Offerte? Sonst gibt es keine Leiste (Fassung «Nichts vorher», ohne Offerte). */
export function withOffer(money: Money): boolean {
  return money.money_before !== 'nothing' || !!money.offers?.length || !!money.acceptance;
}

/**
 * **Die Stufen als Leiste** – Offerte · Zusage · Rechnungen; erledigt mit Haken, die laufende mit dem
 * leisen Akzent, darunter je ein kurzer Satz (Nummer, wer zusagte, wie viele Rechnungen).
 */
export function MoneyStages({ money }: { money: Money }) {
  const latest = money.offers?.find((o) => o.current);
  const yes = money.acceptance;
  const bills = money.invoices.length;
  const final = money.stage === 'invoiced';
  const steps: { word: string; done: boolean; now: boolean; said: string }[] = [
    { word: 'Offerte', done: !!yes || money.stage === 'offered', now: money.stage === 'draft',
      said: latest ? `${latest.number}${latest.state === 'open' ? ` · bis ${day(latest.valid_until)}` : ''}` : 'noch keine' },
    { word: 'Zusage', done: !!yes, now: money.stage === 'offered',
      said: yes ? `${yes.name} · ${day(yes.at)}` : 'ausstehend' },
    { word: 'Rechnungen', done: final, now: money.stage === 'accepted',
      said: final ? 'verrechnet' : bills ? `${bills} gestellt` : 'noch keine' },
  ];
  return (
    <ol className="erp-stages" aria-label="Stufen">
      {steps.map((s) => (
        <li key={s.word} data-done={s.done || undefined} data-now={(!s.done && s.now) || undefined}>
          <span className="erp-stage-mark" aria-hidden>{s.done ? <Check size={12} strokeWidth={3} /> : null}</span>
          <span className="erp-stage-word">{s.word}</span>
          <span className="erp-stage-said ix-tnum">{s.said}</span>
        </li>
      ))}
    </ol>
  );
}

// ─── Offerten und Zusage ─────────────────────────────────────────────────────

/** Der Zustand einer Offerte als Punkt und kurzes Wort – der Satz dazu im Hover (`why`). */
const OFFER_STATE: Record<string, { word: string; color: string }> = {
  open: { word: 'gilt', color: 'var(--warning)' },
  accepted: { word: 'angenommen', color: 'var(--success)' },
  superseded: { word: 'ersetzt', color: 'var(--fg-4)' },
  changed: { word: 'gilt nicht mehr', color: 'var(--danger)' },
  expired: { word: 'abgelaufen', color: 'var(--danger)' },
  cancelled: { word: 'storniert', color: 'var(--fg-4)' },
};

/** **Die Offerten** – jüngste zuerst, je mit Zustand und Papier; darunter die Zusage. */
export function OfferList({ money }: { money: Money }) {
  const offers = money.offers ?? [];
  const yes = money.acceptance;
  if (!offers.length && !yes) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {offers.map((o) => {
        const st = OFFER_STATE[o.state] ?? { word: o.state, color: 'var(--fg-3)' };
        return (
          <div key={o.number} data-tip={o.why ?? undefined}>
            <LedgerRow
              ident={<>Offerte <ObjId value={o.document_object_id} mono={false} /></>}
              // Der Zustand schrumpft nie (Platz des Datums); «gültig bis» gibt am Handy zuerst nach.
              meta={`gültig bis ${day(o.valid_until)}`}
              date={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <StatusDot color={st.color} />{st.word}</span>}
              amount={<span style={o.current ? undefined : { color: 'var(--fg-4)' }}>
                <Amount value={o.gross} currency={money.currency} /></span>} />
          </div>
        );
      })}
      {yes && (
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-2)' }}>
          <span style={{ flex: '1 1 0', minWidth: 0 }}>
            <Handshake size={15} style={{ color: 'var(--success)', display: 'inline', verticalAlign: '-2px', marginRight: 8 }} aria-hidden />
            Angenommen von <strong style={{ color: 'var(--fg-1)' }}>{yes.name}</strong> am {day(yes.at)} {yes.via_word}
            {' '}· Offerte {yes.offer}</span>
          {yes.document_object_id != null && <ObjId value={yes.document_object_id} label="Beleg" mono={false} />}
          {/* Welche AGB galten: die Fassung, die die angenommene Offerte nannte (Inhaber 20.12.2026). */}
          {yes.agb_object_id != null && (
            <span data-tip="Die AGB, die die angenommene Offerte nannte">
              <ObjId value={yes.agb_object_id} label={`AGB vom ${day(yes.agb_valid_from)}`} mono={false} />
            </span>
          )}
        </div>
      )}
    </div>
  );
}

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

// ─── Der Hauptknopf je Stufe und die leisen Knöpfe ───────────────────────────

type Open = 'offer' | 'accept' | 'deposit' | 'partial' | null;

/**
 * **Was als Nächstes kommt** – nach `next`: «Offerte stellen» (mit «gültig bis»), «Zusage erfassen»,
 * «Anzahlungsrechnung stellen» (vorbelegt mit dem Anteil der Fassung). «Rechnung stellen» baut
 * `order-money.Issue` und kommt als `invoice` herein – verdeckt, solange ein anderes Papier offen ist. Daneben leise: «Neue Offerte», «Anzahlung», «Teilrechnung» – nur solange der
 * Beleg nicht verrechnet ist; was nicht geht, sagt im Hover warum.
 */
export function OfferSteps({ order, money, invoice }: { order: Order; money: Money; invoice?: ReactNode }) {
  const [open, setOpen] = useState<Open>(null);
  const next = money.next ?? null;
  // Der Hauptknopf steht immer offen da (ausser «Zusage erfassen» – erst die Offerte nennen).
  const main: Open = next === 'offer' || next === 'deposit' ? next : null;
  const shown: Open = open ?? main;
  const toggle = (o: Exclude<Open, null>) => setOpen((now) => (now === o ? null : o));
  const final = money.stage === 'invoiced';
  const latest = money.offers?.find((o) => o.current);
  // Die Fassung verlangt eine Offerte, sie geht aber noch nicht (`next` leer): das Schloss mit dem Satz.
  const offerLock = !final && !money.acceptance && !money.may_offer && money.money_before !== 'nothing'
    && (next === 'offer' || next == null) ? money.why_offer ?? null : null;
  const quiet = (o: 'offer' | 'deposit' | 'partial', label: string, Icon: LucideIcon, may: boolean, why?: string | null) => (
    <span data-tip={may ? undefined : why ?? undefined} className="inline-flex">
      <button type="button" className="erp-actbtn" aria-pressed={shown === o} disabled={!may} onClick={() => toggle(o)}>
        <Icon size={14} /> {label}</button>
    </span>
  );
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {next === 'accept' && latest && (
        <div style={ROW}>
          <Quiet>Wartet auf die Zusage zur Offerte {latest.number} – gültig bis {day(latest.valid_until)}.</Quiet>
          {money.may_accept && (
            <button type="button" className="erp-actbtn erp-actbtn-main" aria-pressed={shown === 'accept'}
              onClick={() => toggle('accept')}><FileSignature size={14} /> Zusage erfassen</button>
          )}
        </div>
      )}
      {offerLock && <GateLock sentence={offerLock} />}
      {!final && money.lines.length > 0 && (
        <div style={ROW}>
          {next !== 'offer' && !money.acceptance && !offerLock && quiet('offer', money.offers?.length ? 'Neue Offerte' : 'Offerte',
            Layers, money.may_offer, money.why_offer)}
          {next !== 'deposit' && quiet('deposit', 'Anzahlung', HandCoins, money.may_deposit, money.why_deposit)}
          {quiet('partial', PAPER_WORDS.partial, CircleDollarSign, money.may_partial, money.why_partial)}
        </div>
      )}
      {shown === 'offer' && money.may_offer && <OfferForm order={order} main={main === 'offer'} />}
      {shown === 'accept' && money.may_accept && <AcceptForm order={order} onDone={() => setOpen(null)} />}
      {shown === 'deposit' && money.may_deposit && <PartForm order={order} money={money} kind="deposit" main={main === 'deposit'} />}
      {shown === 'partial' && money.may_partial && <PartForm order={order} money={money} kind="partial" main={false} />}
      {/* Die Schlussrechnung steht da, solange kein anderes Papier offen ist – nie zwei Formulare übereinander. */}
      {shown == null && invoice}
    </div>
  );
}

/** Die drei Knöpfe eines Papiers: per Mail stellen (der eine rote, sonst schwarz), Vorschau, ohne Mail.
 *  `send` · `issue` · `sure` ersetzen die Wörter (Gutschrift «freigeben», Storno «stornieren»). */
export function PaperButtons({ word, main, busy, onMail, onLook, onIssue, send, issue, sure: sureWord }: {
  word: string; main: boolean; busy: boolean;
  /** Ohne `onMail` kein Senden – es entsteht kein Papier, das in eine Mail gehörte. */
  onMail?: () => void; onLook: () => void; onIssue: () => void;
  send?: string; issue?: string; sure?: string;
}) {
  const [sure, setSure] = useState(false);
  return (
    <div style={ROW}>
      {onMail && (
        <button type="button" className={`erp-actbtn ${main ? 'erp-actbtn-main' : 'erp-actbtn-primary'}`} onClick={onMail}
          disabled={busy} data-tip={`Eine Mail an die Partei – mit «Freigeben und senden» bekommt die ${word} ihre Nummer`}>
          <Send size={14} /> {send ?? `${word} stellen`}</button>
      )}
      <button type="button" className="erp-actbtn" disabled={busy} onClick={onLook}
        data-tip="Das Papier, wie es freigegeben würde – ohne Nummer"><Eye size={14} /> Vorschau</button>
      {!sure
        ? <button type="button" className="erp-actbtn" onClick={() => setSure(true)}
            data-tip="Nummer und Papier – ohne Mail; endgültig">{issue ?? 'Ohne Mail stellen'}</button>
        : <button type="button" className="erp-actbtn" disabled={busy} onClick={() => { setSure(false); onIssue(); }}
            style={{ color: 'var(--danger)' }}>{sureWord ?? 'Endgültig stellen – Nummer ziehen'}</button>}
    </div>
  );
}

/** Das Papier ohne Nummer im Blatt über der Seite – beim Storno alle seine Papiere untereinander. */
export function PreviewSheet({ word, html, onClose }: { word: string; html: string | string[]; onClose: () => void }) {
  const all = Array.isArray(html) ? html : [html];
  return (
    <Sheet label={`Vorschau: ${word}`} onClose={onClose}>
      <div style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {all.map((h, n) => <Paper key={n} html={h} label={`Vorschau: ${word}`} printable={false} />)}
      </div>
    </Sheet>
  );
}

/** **Offerte stellen** – «gültig bis» (vorbelegt heute + 30), Vorschau, per Mail oder ohne. */
function OfferForm({ order, main }: { order: Order; main: boolean }) {
  const qc = useQueryClient();
  const [until, setUntil] = useState(() => inDays(OFFER_DAYS));
  const [paper, setPaper] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gestellt.');
  const mail = useOfferPaper(order);
  const body = { valid_until: until || null };
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht gestellt.'));
  const look = async () => {
    setRefusal(null);
    const res = await run(() => api.offerPreview(order.object_id, body), fail);
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    setRefusal(null);
    const res = await run(() => api.issueOffer(order.object_id, body), fail);
    if (res) qc.setQueryData(qk.orderMoney(order.object_id), res);
  };
  return (
    <div style={FORM}>
      <div style={GRID}>
        <DayField name="valid_until" label="Gültig bis" value={until} onChange={setUntil} min={today()}
          error={refusal?.field === 'valid_until' ? refusal.msg : null}
          info="Bis dahin lässt sich die Offerte über ihren Link annehmen; danach meldet sich «Offerte nachfassen»." />
      </div>
      <PaperButtons word={PAPER_WORDS.offer} main={main} busy={busy}
        onMail={() => mail({ paper: 'offer', valid_until: until })} onLook={() => void look()} onIssue={() => void issue()} />
      {refusal && refusal.field !== 'valid_until' && <ErrorText msg={refusal.msg} />}
      {paper !== null && <PreviewSheet word={PAPER_WORDS.offer} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}

/** Die Wege einer Zusage von Hand – «über den Link» kommt nur von `/dokument`. */
const HAND_WAYS = Object.entries(ACCEPT_WAYS).filter(([k]) => k !== 'link').map(([value, label]) => ({ value, label }));
type Via = 'mail' | 'phone' | 'letter' | 'site';

interface Choice { object_id: number; name: string }
const findPeople = (q: string): Promise<Choice[]> => api.searchPeople(q)
  .then((rows) => rows.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));
const findDocuments = (q: string): Promise<Choice[]> => api.getDocuments(q, 20)
  .then((rows) => rows.map((d) => ({ object_id: d.object_id, name: `${d.art} · ${d.name}` })));

/**
 * **Zusage erfassen** – wer (Name vorbelegt mit der Partei, die Person dazu), wie (Mail · Telefon ·
 * Brief · vor Ort, nichts vorbelegt) und optional das Dokument, das sie belegt. Genau einmal.
 */
function AcceptForm({ order, onDone }: { order: Order; onDone: () => void }) {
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
      <div>
        <Label>Person</Label>
        <ObjectSelect<Choice> value={person ?? party.object_id}
          selected={person == null ? { object_id: party.object_id, name: party.name ?? '' } : undefined}
          find={findPeople} placeholder="Person – Nummer oder Name"
          onChange={(id) => setPerson(id == null || id === party.object_id ? null : id)} />
        {at('person') && <ErrorText msg={at('person')!} />}
      </div>
      <div>
        <Label missing={!via}>Wie</Label>
        <Segmented value={via} onChange={setVia} options={HAND_WAYS} />
        {at('via') && <ErrorText msg={at('via')!} />}
      </div>
      <div>
        <Label>Beleg (optional)</Label>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span style={{ flex: 1, minWidth: 0 }}>
            <ObjectSelect<Choice> value={doc?.object_id ?? null} selected={doc} find={findDocuments} kind="object"
              placeholder="Die unterschriebene Bestellung – Nummer oder Name"
              onChange={(id, opt) => setDoc(id == null ? null : opt ?? { object_id: id, name: String(id) })} />
          </span>
          <button type="button" aria-label="Neues ablegen" data-tip="Neues ablegen – Datei, Scan oder Verfassen"
            onClick={() => setDrafting(true)}
            style={{ border: 0, background: 'none', padding: 4, cursor: 'pointer', color: 'var(--fg-3)', display: 'inline-flex' }}>
            <FilePlus size={16} /></button>
        </div>
        {at('document') && <ErrorText msg={at('document')!} />}
      </div>
      {refusal && !['name', 'person', 'via', 'document'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div style={ROW}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !name.trim() || !via}
          onClick={() => void save()}><Handshake size={14} /> Zusage festhalten</button>
        <button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button>
      </div>
      {drafting && (
        <DraftSheet seed={{ refs: [{ object_id: order.object_id, label: `Auftrag ${order.object_id}` }] }}
          onCancel={() => setDrafting(false)}
          onFiled={(d) => { setDrafting(false); setDoc({ object_id: d.object_id, name: `${d.art} · ${d.name}` }); }} />
      )}
    </div>
  );
}

const SHARE = [{ value: 'percent', label: 'Prozent' }, { value: 'amount', label: 'Betrag' }];

/**
 * **Anzahlungs- oder Teilrechnung** – ein Anteil des Totals: Prozent ODER Betrag (brutto), bei der
 * Anzahlung vorbelegt mit dem Anteil der Fassung; die Teilrechnung nennt ihren Leistungszeitraum.
 * Was noch zu stellen ist, steht dabei (`billable`).
 */
function PartForm({ order, money, kind, main }: {
  order: Order; money: Money; kind: 'deposit' | 'partial'; main: boolean;
}) {
  const qc = useQueryClient();
  const preset = kind === 'deposit' ? money.deposit_percent ?? null : null;
  const [mode, setMode] = useState<string>('percent');
  const [percent, setPercent] = useState(preset != null ? String(preset) : '');
  const [amount, setAmount] = useState('');
  const [service, setService] = useState<Service>({ service_from: '', service_to: '' });
  const [paper, setPaper] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gestellt.');
  const mail = useOfferPaper(order);
  const word = PAPER_WORDS[kind];
  const share = mode === 'percent'
    ? { percent: percent.trim() ? Number(percent) : null, amount: null }
    : { percent: null, amount: amount.trim() || null };
  const body = { ...share, ...(kind === 'partial' ? serviceBody(service) : { service_from: null, service_to: null }) };
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht gestellt.'));
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  const look = async () => {
    setRefusal(null);
    const res = await run(() => api.partPreview(order.object_id, kind, body), fail);
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    setRefusal(null);
    // Die Antwort ist die Rechnung; der Abschnitt lädt nach (`feed.TOUCHES`).
    const res = await run(() => api.issuePart(order.object_id, kind, body), fail);
    if (res) void qc.invalidateQueries({ queryKey: qk.orderMoney(order.object_id) });
  };
  const empty = mode === 'percent' ? !percent.trim() : !amount.trim();
  return (
    <div style={FORM}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-3)' }}>
        <span>{word} · noch zu stellen</span>
        <Amount value={money.billable} currency={money.currency} />
        <span>von</span>
        <Amount value={money.gross} currency={money.currency} weight={500} />
      </div>
      <div style={{ maxWidth: 260 }}><Segmented value={mode} onChange={setMode} options={SHARE} /></div>
      <div style={GRID}>
        {mode === 'percent'
          ? <Field name="percent" label="Anteil (%)" value={percent} onChange={setPercent} decimals={0} required
              error={at('percent')} info={preset != null ? `Aus der Fassung: ${preset} %. Ganze Zahl 1–100.` : 'Ganze Zahl 1–100 – vom Total brutto.'} />
          : <Field name="amount" label={`Betrag brutto (${money.currency})`} value={amount} onChange={setAmount} decimals={2} required
              error={at('amount')} info={`Höchstens ${money.currency} ${formatAmount(money.billable)}; verteilt nach den Sätzen.`} />}
      </div>
      {kind === 'partial' && <ServiceDate service={service} setService={setService} />}
      {empty ? <Quiet>Zuerst den Anteil angeben.</Quiet> : (
        <PaperButtons word={word} main={main} busy={busy}
          onMail={() => mail({ paper: kind, ...share, ...(kind === 'partial' ? service : {}) })}
          onLook={() => void look()} onIssue={() => void issue()} />
      )}
      {refusal && !['percent', 'amount'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      {paper !== null && <PreviewSheet word={word} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}
