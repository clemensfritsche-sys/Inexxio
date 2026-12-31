'use client';

import { useState, type ReactNode } from 'react';
import { Ban, BellOff, ChevronRight, Clock, CreditCard, Gavel, Handshake, Mail, Phone, ReceiptText, Replace, Send, Undo2 } from 'lucide-react';
import { day } from '@/lib/when';
import { MONEY_EVENT_WORDS, PAYMENT_METHODS, REJECT_REASONS, lookup } from '@/lib/vocab';
import { StatusBadge } from '@/components/erp/fields';
import { Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Amount } from '@/components/erp/ui/ledger';
import { useMoneyForm } from './order-form';
import { useAskOffer, useSendReceipt } from './order-paper';
import { CardRefund, ConfirmPayment, Reverse } from './order-payments';
import { CollectSheet, CreditForm, PauseForm, Paused, ReminderForm, invoiceCfg } from './order-correct';
import { ReplaceForm } from './order-replace';
import { mainKey } from './order-next';
import { placeOfEvent, type Point } from '@/lib/order-line';
import type { StatusCfg } from '@/lib/status-tone';
import type { IssuedInvoice, MoneyEvent, Order, OrderMoney as Money } from '@/types';
import { SEP } from '@/lib/words';

/**
 * ►►► **Papiere und Zahlungen** – an ihrem Punkt der Linie (E5 Runde 2, C3). ◄◄◄ Eine Zeile je Ereignis, nach dem Tag:
 * Offerten, Ablehnung und Zusage (E4) und die Geldereignisse (E3/E5a) – Rechnung, Quittung, Zahlung,
 * Ausbuchung, Gutschrift, Rückzahlung. Der Stand steht als Etikett (vom Server: `IssuedOut.state`, der
 * Zustand der Offerte). Ein Klick auf eine Zeile klappt auf, was dazu gehört – an der Rechnung Stand,
 * Mahnungen und ihre Handlungen («Gutschrift», die nächste Mahnstufe, «Zahlungsbefehl ablegen»), an der
 * Zahlung Weg, Referenz, «Quittung senden», «Bestätigung senden», «Mit Karte erstatten», «Gegenbuchen». Eine Zahlung und ihre
 * Gegenbuchung sind EINE durchgestrichene Zeile. Jede Nummer steht genau einmal und wird nie gekürzt.
 */

type Offer = NonNullable<Money['offers']>[number];
type Acceptance = NonNullable<Money['acceptance']>;
type Item =
  | { t: 'offer'; date: string; o: Offer }
  | { t: 'accept'; date: string; yes: Acceptance }
  | { t: 'withdrawn'; date: string; yes: Acceptance }
  | { t: 'event'; date: string; e: MoneyEvent; undo?: MoneyEvent };

/** Eine Rechnung – Schluss-, Anzahlungs-, Teilrechnung (E4) oder Stornogebühr (E5a). */
const BILLS = new Set(['invoice', 'deposit', 'partial', 'fee']);

/** Die Zeilen in der Reihenfolge der Tage – bei gleichem Tag Offerte, Zusage, dann das Geld. */
function itemsOf(money: Money): Item[] {
  const events = money.events ?? [];
  const undoOf = new Map(events.filter((e) => e.reverses != null).map((e) => [e.reverses!, e]));
  const items: Item[] = [];
  for (const o of [...(money.offers ?? [])].reverse()) {
    // Eine Ablehnung ist keine eigene Zeile: sie steht an ihrer Offerte (Etikett «abgelehnt | <Grund>»).
    items.push({ t: 'offer', date: o.doc_date ?? '', o });
  }
  if (money.acceptance) items.push({ t: 'accept', date: money.acceptance.at.slice(0, 10), yes: money.acceptance });
  if (money.acceptance?.withdrawn_at) {
    items.push({ t: 'withdrawn', date: money.acceptance.withdrawn_at.slice(0, 10), yes: money.acceptance });
  }
  for (const e of events) {
    // Die Gegenbuchung steht in der Zeile der Buchung, die sie aufhebt.
    if (e.reverses != null && events.some((x) => x.id === e.reverses)) continue;
    items.push({ t: 'event', date: e.doc_date, e, undo: undoOf.get(e.id) });
  }
  return items.map((it, n) => ({ it, n }))
    .sort((a, b) => (a.it.date < b.it.date ? -1 : a.it.date > b.it.date ? 1 : a.n - b.n))
    .map(({ it }) => it);
}

/** ►► **Die Papiere und Zahlungen eines Punkts der Linie** ◄◄ – die Offerte mit ihrem Ja, die Anzahlung, die Rechnung, bezahlt:
 *  jede Zeile steht genau an einem (`placeOfEvent`). Ohne `at` alle, wo es keine Geldpunkte gibt. */
export function MoneyRows({ order, money, at, points }: { order: Order; money: Money; at?: string; points?: Point[] }) {
  const items = itemsOf(money).filter((it) => !at || at === (it.t === 'event' ? placeOfEvent(it.e, money, points ?? []) : 'offer'));
  if (!items.length) return null;
  return (
    <div className="erp-tl">
      {items.map((it) => {
        if (it.t === 'offer') return <OfferRow key={`o${it.o.number}`} order={order} money={money} o={it.o} />;
        if (it.t === 'accept') return <AcceptRow key="yes" yes={it.yes} />;
        if (it.t === 'withdrawn') return <WithdrawRow key="withdrawn" yes={it.yes} />;
        return <EventRow key={it.e.id} order={order} money={money} e={it.e} undo={it.undo} />;
      })}
    </div>
  );
}

/** **Eine Zeile** – Kopf (Wort, Nummer, Etikett · Datum, Betrag), darunter auf Klick, was dazu gehört. */
export function Row({ word, nr, badge, date, amount, meta, struck, start = false, children }: {
  word: ReactNode; nr?: number | null; badge?: StatusCfg | null; date: string; amount?: ReactNode;
  meta?: ReactNode; struck?: boolean; children?: ReactNode;
  /** Von Anfang an aufgeklappt – es ist etwas zu tun. */
  start?: boolean;
}) {
  const [open, setOpen] = useState(start);
  const able = children != null && children !== false;
  const toggle = () => able && setOpen((o) => !o);
  return (
    <div className="erp-tl-row" data-struck={struck || undefined}>
      <div className="erp-tl-head" data-open-able={able || undefined} aria-expanded={able ? open : undefined}
        role={able ? 'button' : undefined} tabIndex={able ? 0 : undefined} onClick={toggle}
        onKeyDown={(e) => { if (able && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); toggle(); } }}>
        <span className="erp-tl-left">
          <ChevronRight size={13} className="erp-tl-chev" aria-hidden style={able ? undefined : { visibility: 'hidden' }} />
          <span className="erp-tl-word">{word}</span>
          {nr != null && <span className="erp-tl-nr"><ObjId value={nr} /></span>}
          {badge && <StatusBadge cfg={badge} size={10} />}
        </span>
        <span className="erp-tl-right">
          {date && <span className="erp-tl-date">{day(date)}</span>}
          {amount != null && <span className="erp-tl-amount ix-tnum">{amount}</span>}
        </span>
        {meta && <span className="erp-tl-meta" style={{ paddingLeft: 21 }}>{meta}</span>}
      </div>
      {able && open && <div className="erp-tl-body">{children}</div>}
    </div>
  );
}

/** Der Zustand einer Offerte als Etikett – das Wort kurz, der Satz dazu beim Aufklappen (`why`). */
const OFFER_BADGE: Record<string, StatusCfg> = {
  open: { label: 'gilt', color: 'var(--warning)', bg: 'var(--warning-bg)' },
  accepted: { label: 'angenommen', color: 'var(--success)', bg: 'var(--success-bg)' },
  rejected: { label: 'abgelehnt', color: 'var(--fg-2)', bg: 'var(--bg-3)' },
  superseded: { label: 'ersetzt', color: 'var(--fg-3)', bg: 'var(--bg-3)' },
  changed: { label: 'gilt nicht mehr', color: 'var(--fg-2)', bg: 'var(--bg-3)' },
  expired: { label: 'abgelaufen', color: 'var(--fg-2)', bg: 'var(--bg-3)' },
  cancelled: { label: 'storniert', color: 'var(--fg-3)', bg: 'var(--bg-3)' },
};

/**
 * **Eine Offerte – eine Zeile** (R1 Punkt 4): Etikett mit dem Zustand; bei «abgelehnt» der Grund als Wort aus dem
 * Vokabular gleich im Etikett («abgelehnt | Preis» – der Server liefert den Schlüssel `reason`, die Oberfläche
 * schneidet nichts aus einem Text). Aufgeklappt nur, was die Zeile nicht sagt: offen «gültig bis», offen oder
 * angenommen die Anzahlung, abgelehnt wann, von wem, wie und der Satz des Kunden (`note`, nur hier); der Satz des
 * Servers (`why`). Steht die Aufgabe «Nachfragen» (`ask`), ist die Zeile offen und trägt ihren Knopf.
 */
function OfferRow({ order, money, o }: { order: Order; money: Money; o: Offer }) {
  const ask = useAskOffer(order);
  const no = o.rejection;
  const plain = OFFER_BADGE[o.state] ?? { label: o.state, color: 'var(--fg-3)', bg: 'var(--bg-3)' };
  const reason = no?.reason ? lookup(REJECT_REASONS, no.reason) : undefined;
  const badge = reason ? { ...plain, label: `${plain.label} | ${reason}` } : plain;
  const live = o.state === 'open' || o.state === 'accepted';
  const meta = o.state === 'open' ? `gültig bis ${day(o.valid_until)}` : undefined;
  const deposit = live && o.deposit;
  const body = deposit || no || o.why || o.ask;
  return (
    <Row word="Offerte" nr={o.document_object_id} badge={badge} date={o.doc_date ?? ''}
      amount={<span style={o.current ? undefined : { color: 'var(--fg-4)' }}><Amount value={o.gross} currency={money.currency} /></span>}
      meta={meta} start={o.ask}>
      {body ? (
        <>
          {deposit && <span>Anzahlung <Amount value={o.deposit!} currency={money.currency} size={12.5} weight={500} /></span>}
          {no && (
            <span>
              <Ban size={13} aria-hidden style={{ display: 'inline', verticalAlign: '-2px', marginRight: 6, color: 'var(--fg-3)' }} />
              Abgelehnt am {day(no.at.slice(0, 10))} von <strong style={{ color: 'var(--fg-1)' }}>{no.name}</strong> ({no.via_word}){no.recorded_by && `, erfasst von ${no.recorded_by}`}
            </span>
          )}
          {no?.note && <span>«{no.note}»</span>}
          {o.why && !no && <Quiet>{o.why}</Quiet>}
          {o.ask && (
            <div>
              <button type="button" className={QUIET_BTN} style={BTN} onClick={() => ask(o.document_object_id)}
                data-tip="Seit zehn Tagen draussen: anrufen oder schreiben – der erste Kontakt erledigt die Aufgabe">
                <Phone size={13} /> Nachfragen</button>
            </div>
          )}
        </>
      ) : null}
    </Row>
  );
}

function AcceptRow({ yes }: { yes: Acceptance }) {
  const extra = yes.document_object_id != null || yes.agb_object_id != null;
  return (
    <Row word={<><Handshake size={13} aria-hidden style={{ display: 'inline', verticalAlign: '-2px', marginRight: 6, color: 'var(--success)' }} />Zusage</>}
      date={yes.at.slice(0, 10)} meta={<>von <strong style={{ color: 'var(--fg-1)' }}>{yes.name}</strong> {yes.via_word}{yes.recorded_by && `, erfasst von ${yes.recorded_by}`}</>}>
      {extra && (
        <span style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'baseline' }}>
          {yes.document_object_id != null && <span>Beleg <ObjId value={yes.document_object_id} /></span>}
          {/* Welche AGB galten: die Fassung, die die angenommene Offerte nannte (Inhaber 20.12.2026). */}
          {yes.agb_object_id != null && (
            <span data-tip="Die AGB, die die angenommene Offerte nannte">
              AGB vom {day(yes.agb_valid_from)} <ObjId value={yes.agb_object_id} /></span>
          )}
        </span>
      )}
    </Row>
  );
}

/** **Der Widerruf** einer Privatperson aus der EU (`/dokument`) – was zu tun ist, steht in der offenen Nachricht. */
function WithdrawRow({ yes }: { yes: Acceptance }) {
  return (
    <Row word={<><Undo2 size={13} aria-hidden style={{ display: 'inline', verticalAlign: '-2px', marginRight: 6, color: 'var(--danger)' }} />Widerruf</>}
      date={yes.withdrawn_at?.slice(0, 10) ?? ''}
      meta={<>von <strong style={{ color: 'var(--fg-1)' }}>{yes.withdrawn_by}</strong>, was zu tun ist, steht im Verlauf</>} />
  );
}

/** Weg, Zahler (wenn nicht die Partei), Referenz, Grund – was eine Buchung ausser Datum und Betrag sagt. */
function metaOf(e: MoneyEvent, party: number): string[] {
  const method = e.method ? lookup(PAYMENT_METHODS, e.method) ?? e.method : null;
  return [
    method,
    e.payer && e.payer.object_id !== party ? `${e.kind === 'refund' ? 'an' : 'von'} ${e.payer.name ?? e.payer.object_id}` : null,
    e.credits ? `zu Rechnung ${e.credits}` : null,
    e.reference ? `Ref. ${e.reference}` : null,
    e.reason ? `«${e.reason}»` : null,
  ].filter((x): x is string => !!x);
}

const PENDING: StatusCfg = { label: 'Erstattung ausgelöst', color: 'var(--warning)', bg: 'var(--warning-bg)', icon: Clock };
const UNDONE: StatusCfg = { label: 'gegengebucht', color: 'var(--fg-3)', bg: 'var(--bg-3)' };

function EventRow({ order, money, e, undo }: { order: Order; money: Money; e: MoneyEvent; undo?: MoneyEvent }) {
  const inv = BILLS.has(e.kind) ? money.invoices.find((i) => i.document_object_id === e.document_object_id) : undefined;
  const word = inv?.word ?? lookup(MONEY_EVENT_WORDS, e.kind) ?? e.word;
  const undone = e.reversed_by != null;
  const meta = metaOf(e, money.party);
  const badge = undone ? UNDONE : inv ? invoiceCfg(inv) : e.card_pending ? PENDING : null;
  // Eine Rechnung und die Gutschrift sind ihr Papier; die Zahlung vor der Rechnung trägt eine Quittung.
  const own = BILLS.has(e.kind) || e.kind === 'credit';
  // Weg und Referenz stehen gleich unter der Zeile; Grund und Bezug der Gutschrift und die Gegenbuchung beim Aufklappen.
  const inline = !inv && !undone && e.kind !== 'credit' && meta.length > 0;
  const body = !!inv || !!undo || !!e.card_pending || (!inline && meta.length > 0)
    || (!undone && (e.can_card_refund || e.can_reverse || e.can_confirm || e.confirmed_at != null
      || (e.kind === 'payment' && e.document_object_id != null)));
  return (
    <Row word={word} nr={own ? e.document_object_id : null} badge={badge} date={e.doc_date} struck={undone}
      amount={<Amount value={e.gross} sign={e.minus ? '−' : undefined} currency={money.currency} />} meta={inline ? meta.join(SEP) : undefined}>
      {!body ? null : inv ? <InvoiceBody order={order} money={money} inv={inv} />
        : <EventBody order={order} money={money} e={e} undo={undo} meta={inline ? [] : meta} />}
    </Row>
  );
}

/** Ein leiser Knopf in einer aufgeklappten Zeile. */
const QUIET_BTN = 'erp-actbtn erp-actbtn-neutral';
const BTN = { height: 30 } as const;

/** **Aufgeklappt an einer Buchung**: was sie sagt, die Gegenbuchung, ihre Handlungen. */
function EventBody({ order, money, e, undo, meta }: {
  order: Order; money: Money; e: MoneyEvent; undo?: MoneyEvent; meta: string[];
}) {
  const form = useMoneyForm();
  const sendReceipt = useSendReceipt(order);
  const undone = e.reversed_by != null;
  const receipt = e.kind === 'payment' && !undone && e.document_object_id != null ? e.document_object_id : null;
  const key = (k: string) => `${k}:${e.id}`;
  const acts = !undone && ((receipt != null && sendReceipt) || e.can_card_refund || e.can_reverse || e.can_confirm);
  return (
    <>
      {meta.length > 0 && <span>{meta.join(SEP)}</span>}
      {receipt != null && <span>Quittung <ObjId value={receipt} /></span>}
      {e.confirmed_at && !undone && <span>Bestätigung gesendet am {day(e.confirmed_at)}</span>}
      {undo && <span>Gegengebucht am {day(undo.doc_date)}{undo.reason ? ` – «${undo.reason}»` : ''}</span>}
      {e.card_pending && (
        <span>Erstattung ausgelöst, wird gebucht{SEP}<Amount value={e.card_pending} currency={money.currency} size={12.5} weight={500} /></span>
      )}
      {acts && !form.open?.key.endsWith(`:${e.id}`) && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {receipt != null && sendReceipt && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => sendReceipt(receipt)}
              data-tip="Eine Mail an die Partei – die Quittung steht schon darin"><Send size={13} /> Quittung senden</button>
          )}
          {e.can_confirm && <ConfirmPayment order={order.object_id} event={e} />}
          {e.can_card_refund && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('card'), 'row')}
              data-tip="Über den Zahlungsdienst zurück auf die Karte – gebucht wird, sobald er es meldet">
              <CreditCard size={13} /> Mit Karte erstatten</button>
          )}
          {e.can_reverse && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('reverse'), 'row')}>
              <Undo2 size={13} /> Gegenbuchen</button>
          )}
        </div>
      )}
      {form.is(key('reverse'), 'row') && <Reverse order={order.object_id} event={e} onDone={form.close} />}
      {form.is(key('card'), 'row') && <CardRefund order={order.object_id} money={money} event={e} onDone={form.close} />}
    </>
  );
}

/** **Aufgeklappt an einer Rechnung**: fällig, offen, gutgeschrieben, die Mahnungen und ihre Handlungen. */
function InvoiceBody({ order, money, inv }: { order: Order; money: Money; inv: IssuedInvoice }) {
  const form = useMoneyForm();
  const cur = money.currency;
  const owed = inv.state === 'open' || inv.state === 'overdue';
  const key = (k: string) => `${k}:${inv.number}`;
  const mine = form.open?.at === 'row' && form.open.key.endsWith(`:${inv.number}`);
  // Was als Hauptknopf «Als Nächstes» steht (z. B. «2. Mahnung»), steht hier nicht noch einmal (C2).
  const main = mainKey(money);
  const next = inv.reminder && main !== key('remind') ? inv.reminder : null;
  const pause = inv.may_pause && !inv.paused_until;
  const collect = inv.may_collect && !!inv.collect_part && main !== key('collect');
  return (
    <>
      <span style={{ display: 'flex', gap: '2px 14px', flexWrap: 'wrap' }}>
        {inv.due && owed && <span style={inv.overdue ? { color: 'var(--fg-1)', fontWeight: 600 } : undefined}>
          {inv.overdue ? 'fällig seit' : 'zahlbar bis'} {day(inv.due)}</span>}
        {owed && inv.open !== inv.gross && <span>offen <Amount value={inv.open} currency={cur} size={12.5} weight={500} /></span>}
        {Number(inv.credited ?? 0) > 0 && <span>gutgeschrieben <Amount value={inv.credited} currency={cur} size={12.5} weight={500} /></span>}
      </span>
      {inv.replaced_by && <span>Ersetzt durch die Rechnung <ObjId value={Number(inv.replaced_by)} /></span>}
      {inv.replaces && <span>Ersetzt die Rechnung <ObjId value={Number(inv.replaces)} /></span>}
      {(inv.reminders ?? []).map((r) => (
        <span key={r.level} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap' }}>
          <Mail size={12} aria-hidden style={{ alignSelf: 'center', color: 'var(--fg-3)' }} />
          {r.word} {r.document_object_id != null && <ObjId value={r.document_object_id} />}
          <span style={{ color: 'var(--fg-3)' }}>neue Frist bis {day(r.pay_until)}</span>
        </span>
      ))}
      {inv.paused_until && <Paused order={order} inv={inv} />}
      {next && !inv.paused_until && !inv.may_remind && inv.remind_why && <Quiet>{inv.remind_why}</Quiet>}
      {/* Bezahlt oder ausgebucht: niemand will sie ersetzen – dann kein Satz. */}
      {!inv.may_replace && inv.replace_why && inv.state !== 'settled' && !money.cancelled && <Quiet>{inv.replace_why}</Quiet>}
      {!mine && (inv.may_replace || inv.may_credit || (next && inv.may_remind) || collect || pause) && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {next && inv.may_remind && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('remind'), 'row')}>
              <Mail size={13} /> {next.word}</button>
          )}
          {collect && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('collect'), 'row')}
              data-tip="Dreimal gemahnt, die Frist ist vorbei – den Zahlungsbefehl scannen oder als Datei ablegen">
              <Gavel size={13} /> Zahlungsbefehl ablegen</button>
          )}
          {pause && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('pause'), 'row')}
              data-tip="Zahlungsvereinbarung, Reklamation, Konkurs: bis zu einem Tag keine Mahnung und keine Betreibung">
              <BellOff size={13} /> Nicht mahnen bis</button>
          )}
          {inv.may_replace && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('replace'), 'row')}
              data-tip="Anschrift, Firma oder Bestellnummer stimmt nicht: gutschreiben und neu stellen in einem Zug">
              <Replace size={13} /> Ersetzen</button>
          )}
          {inv.may_credit && (
            <button type="button" className={QUIET_BTN} style={BTN} onClick={() => form.show(key('credit'), 'row')}
              data-tip="Die Rechnung ganz oder teilweise mindern – mit Grund, als eigenes Papier">
              <ReceiptText size={13} /> Gutschrift</button>
          )}
        </div>
      )}
      {form.is(key('replace'), 'row') && inv.may_replace && <ReplaceForm order={order} money={money} inv={inv} onDone={form.close} />}
      {form.is(key('credit'), 'row') && inv.may_credit && <CreditForm order={order} money={money} inv={inv} onDone={form.close} />}
      {form.is(key('remind'), 'row') && inv.may_remind && inv.reminder && <ReminderForm order={order} inv={inv} onDone={form.close} />}
      {form.is(key('pause'), 'row') && pause && <PauseForm order={order} inv={inv} onDone={form.close} />}
      {form.is(key('collect'), 'row') && <CollectSheet order={order} inv={inv} onDone={form.close} />}
    </>
  );
}
