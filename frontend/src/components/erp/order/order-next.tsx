'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import {
  Ban, Banknote, ChevronDown, CircleDollarSign, FileSignature, Gavel, HandCoins, Layers, Mail, Redo2,
  Send, XCircle, type LucideIcon,
} from 'lucide-react';
import { PAPER_WORDS } from '@/lib/mail-draft';
import { notify } from '@/lib/notice';
import { actFits, overtaken } from '@/lib/order-line';
import { acting } from '@/lib/use-action';
import { useOutside } from '@/lib/use-outside';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { formWithButton, useMoneyForm } from './order-form';
import { AcceptForm, IssueForm, OfferForm, PartForm, RejectForm, issueLabel, needsOffer } from './order-offer';
import { PaymentForm, RefundForm, WriteOffForm, useKeep } from './order-payments';
import { CancelForm, CollectSheet, ReminderForm } from './order-correct';
import type { IssuedInvoice, Order, OrderMoney as Money } from '@/types';

/**
 * ►►► **Als Nächstes** (E5 Runde 2, C2) – genau EINE Handlung schwarz, alles andere, was in dieser Stufe
 * geht, hinter «Weitere ▾» (ist zu viel bezahlt, stehen «Rückzahlung erfassen» und «Überzahlung behalten» gleich daneben). ◄◄◄ Was geht, sagt der Server (`may_*`); was erst später geht, steht nicht da.
 * Welche Handlung vorne steht: was jetzt dran ist (`turn`: eine offene Rechnung bezahlen, zu viel Bezahltes zurückgeben), sonst die
 * Stufe des Servers (`next`: Offerte · Zusage · Anzahlung · Rechnung); an der offenen Rechnung der Zahlungsbefehl, die fällige Mahnung, die Zahlung. Geht die Stufe
 * noch nicht, steht ihr Schloss mit dem Satz des Servers (R84). Ein Formular zugleich (`order-form`): ist
 * eines offen, steht es hier statt der Knöpfe – oder, liegt es in einer Zeile, steht das mit einem Satz hier.
 */

interface Act {
  key: string; label: string; icon: LucideIcon; tip?: string;
  /** Nie vorne – nur unter «Weitere» (ablehnen, Teilrechnung, ausbuchen, stornieren, Zahlung ohne Offenes). */
  aside?: boolean;
  /** Steht neben der ersten Handlung, nicht unter «Weitere» – bei zu viel bezahltem Geld ist beides gleich naheliegend. */
  beside?: boolean;
  /** Eine Handlung ohne Formular (Überzahlung behalten). */
  now?: () => void;
}

/** Die Rechnung, die als Nächstes gemahnt werden kann bzw. deren Zahlungsbefehl fällig ist. */
const remindable = (m: Money) => m.invoices.find((i) => i.may_remind && i.reminder);
const collectable = (m: Money) => m.invoices.find((i) => i.may_collect && i.collect_part);

/** **Was in dieser Stufe geht** – in der Reihenfolge, in der es vorne stünde. */
function actsOf(money: Money, keep: () => void): Act[] {
  const remind = remindable(money);
  const collect = collectable(money);
  const owed = Number(money.open) > 0.005;
  const all: (Act | false)[] = [
    money.may_offer && { key: 'offer', label: money.offers?.length ? 'Neue Offerte' : 'Offerte stellen', icon: Layers },
    money.may_accept && { key: 'accept', label: 'Zusage erfassen', icon: FileSignature },
    money.may_deposit && { key: 'deposit', label: `${PAPER_WORDS.deposit} stellen`, icon: HandCoins },
    money.may_issue && money.billing !== 'none' && { key: 'invoice', label: issueLabel(money), icon: Send },
    !!collect && { key: `collect:${collect.number}`, label: 'Zahlungsbefehl ablegen', icon: Gavel,
      tip: `Rechnung ${collect.number} – dreimal gemahnt, die Frist ist vorbei` },
    !!remind && { key: `remind:${remind.number}`, label: remind.reminder!.word, icon: Mail, tip: `Zu Rechnung ${remind.number}` },
    money.may_pay && owed && { key: 'pay', label: money.pay_word, icon: Banknote },
    money.may_refund && { key: 'refund', label: 'Rückzahlung erfassen', icon: Redo2, beside: money.may_keep,
      tip: 'Geld geht an die Partei zurück – Überweisung, bar oder Karte am Terminal.' },
    money.may_reject && { key: 'reject', label: 'Ablehnung erfassen', icon: Ban, aside: true },
    money.may_partial && { key: 'partial', label: `${PAPER_WORDS.partial} stellen`, icon: CircleDollarSign, aside: true },
    money.may_pay && !owed && { key: 'pay', label: money.pay_word, icon: Banknote, aside: true },
    money.may_write_off && { key: 'writeoff', label: 'Rest ausbuchen', icon: XCircle, aside: true,
      tip: 'Der offene Rest je Steuersatz – Entgeltsminderung' },
    money.may_keep && { key: 'keep', label: 'Überzahlung behalten', icon: HandCoins, beside: true,
      tip: 'Das Zuviel wird Entgelt, je Steuersatz', now: keep },
    money.may_cancel && !money.cancelled && { key: 'cancel', label: 'Auftrag stornieren', icon: Ban, aside: true,
      tip: 'Jede Rechnung mit Rest wird ganz gutgeschrieben, auf Wunsch eine Rechnung «Stornogebühr» – nicht zurückzunehmen' },
  ];
  return all.filter((a): a is Act => !!a);
}

/** Die Stufe des Servers, die (noch) nicht geht – ihr Satz statt eines toten Knopfs. */
function lockOf(money: Money): string | null {
  const next = money.next;
  // Zuerst kommt Geld herein oder geht zurück: die Rechnung danach hält hier nichts auf.
  if (money.turn === 'pay' || money.turn === 'refund') return null;
  if (next === 'offer' && !money.may_offer) return money.why_offer ?? null;
  if (next === 'accept' && !money.may_accept) return money.why_accept ?? null;
  if (next === 'deposit' && !money.may_deposit) return money.why_deposit ?? null;
  if (next === 'invoice' && !money.may_issue && money.billing !== 'none') return money.why ?? null;
  if (next == null && !money.acceptance && needsOffer(money) && !money.may_offer && money.stage !== 'invoiced'
    && !money.cancelled) return money.why_offer ?? null;
  return null;
}

/** Was vorne steht: die Stufe des Servers, wenn sie geht – sonst die erste Handlung der Liste. */
function mainOf(money: Money, acts: Act[], lock: string | null): Act | null {
  if (money.turn === 'pay') return acts.find((a) => actFits('pay', a.key)) ?? null;
  // Zurückzahlen oder behalten ist eine Wahl (`beside`): dann stehen beide nebeneinander, keine vorne.
  if (money.turn === 'refund') return acts.find((a) => a.key === 'refund' && !a.beside) ?? null;
  const staged = acts.find((a) => a.key === money.turn) ?? acts.find((a) => a.key === money.next);
  if (staged) return staged;
  if (lock) return null;
  const first = acts[0];
  return first && !first.aside && !first.beside ? first : null;
}

/** **Der Schlüssel der Handlung, die vorne steht** (`remind:<Nr>`, `pay` …) – die Zeitlinie zeigt sie nicht
 * noch einmal (C2: eine Handlung, eine Stelle). Dieselbe Wahl wie `NextStep`. */
export function mainKey(money: Money): string | null {
  const acts = actsOf(money, () => undefined);
  return mainOf(money, acts, lockOf(money))?.key ?? null;
}

/** **Der rote Knopf im Kopf**: genau die Handlung des Punkts, der jetzt dran ist (`Line.act`) – sonst keiner. */
export function headAct(money: Money, turn: string | null): { key: string; label: string } | null {
  const main = mainOf(money, actsOf(money, () => undefined), lockOf(money));
  return main && actFits(turn, main.key) ? main : null;
}

export function NextStep({ order, money }: { order: Order; money: Money }) {
  const form = useMoneyForm();
  const keep = useKeep(order.object_id);
  const acts = actsOf(money, () => void keep.run());
  const lock = lockOf(money);
  const main = mainOf(money, acts, lock);
  const beside = acts.filter((a) => a !== main && a.beside);
  const more = acts.filter((a) => a !== main && !a.beside);
  const open = form.open;
  // Ein Formular, das (noch) nicht geht, öffnet nicht – dann steht hier, was fehlt.
  const act = open?.at === 'bar' ? acts.find((a) => a.key === open.key) : undefined;
  const here = act?.key ?? null;
  // Ist es inzwischen hinfällig (die Kundschaft sagte online zu, während jemand die Zusage erfasst), geht es zu und sagt, warum.
  const shown = useRef<{ key: string; label: string } | null>(null);
  const { close } = form;
  const [key, label] = [here, act?.label ?? ''];
  useEffect(() => {
    const was = shown.current;
    shown.current = key ? { key, label } : null;
    if (!was || key || open?.at !== 'bar' || open.key !== was.key) return;
    // Während das eigene Speichern läuft, ist die Änderung meist die eigene: kein «Schon erfasst».
    if (!acting()) notify(overtaken(money, was.key, was.label), undefined, { tone: 'info' });
    close();
  }, [key, label, open, money, close]);
  const note = money.refund_note ?? (money.may_refund ? money.keep_why : null);
  if (!main && !beside.length && !more.length && !lock && !note) return null;
  const pick = (a: Act) => (a.now ? a.now() : form.show(a.key, 'bar'));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <span className="ix-micro">Als Nächstes</span>
      {money.next === 'cancel' && !here && (
        <Quiet>Die Kundschaft hat den Vertrag widerrufen – der Storno schreibt gut, was gestellt ist.</Quiet>
      )}
      {money.waits && money.waits !== lock && !here && <Quiet>{money.waits}</Quiet>}
      {lock && <GateLock sentence={lock} />}
      {here ? <BarForm order={order} money={money} which={here} onDone={form.close} />
        : formWithButton(open) ? <Quiet>Unten ist ein Formular offen. Mit «Zurück» steht hier wieder, was geht.</Quiet>
        : (main || beside.length > 0 || more.length > 0) && (
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            {main && (
              <button type="button" className="erp-actbtn erp-actbtn-primary" data-tip={main.tip} onClick={() => pick(main)}>
                <main.icon size={14} /> {main.label}</button>
            )}
            {beside.map((a) => (
              <button key={a.key} type="button" className="erp-actbtn erp-actbtn-neutral" data-tip={a.tip} disabled={keep.busy}
                onClick={() => pick(a)}><a.icon size={14} /> {a.label}</button>
            ))}
            {more.length > 0 && <More acts={more} onPick={pick} busy={keep.busy} />}
          </div>
        )}
      {note && <div style={{ fontSize: 12.5, color: 'var(--fg-3)' }}>{note}</div>}
      {keep.error && <ErrorText msg={keep.error} />}
    </div>
  );
}

/** **«Weitere ▾»** – die übrigen Handlungen dieser Stufe als Liste; ein Klick daneben schliesst. */
function More({ acts, onPick, busy }: { acts: Act[]; onPick: (a: Act) => void; busy: boolean }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useOutside(open, () => setOpen(false), [box]);
  return (
    <div ref={box} style={{ position: 'relative' }}>
      <button type="button" className="erp-actbtn erp-actbtn-neutral" aria-expanded={open} aria-haspopup="menu"
        onClick={() => setOpen((o) => !o)}>Weitere <ChevronDown size={14} /></button>
      {open && (
        <div role="menu" className="erp-menu">
          {acts.map((a) => (
            <button key={a.key} type="button" role="menuitem" className="erp-menu-item" disabled={busy}
              data-tip={a.tip} data-tip-pos="right" onClick={() => { setOpen(false); onPick(a); }}>
              <a.icon size={14} aria-hidden /> {a.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Die Rechnung hinter einem Schlüssel `remind:<Nr>` · `collect:<Nr>`. */
const invoiceOf = (money: Money, key: string): IssuedInvoice | undefined =>
  money.invoices.find((i) => i.number === key.split(':')[1]);

/** **Das Formular der gewählten Handlung** – an der Stelle der Knöpfe, mit «Zurück». */
function BarForm({ order, money, which, onDone }: { order: Order; money: Money; which: string; onDone: () => void }) {
  const inv = invoiceOf(money, which);
  const { given } = useMoneyForm();
  const forms: Record<string, ReactNode> = {
    offer: money.may_offer && <OfferForm key={given?.handgriff ?? 0} given={given} order={order} money={money} onDone={onDone} />,
    accept: money.may_accept && <AcceptForm order={order} onDone={onDone} />,
    reject: money.may_reject && <RejectForm order={order} money={money} onDone={onDone} />,
    deposit: money.may_deposit && <PartForm order={order} money={money} kind="deposit" onDone={onDone} />,
    partial: money.may_partial && <PartForm order={order} money={money} kind="partial" onDone={onDone} />,
    invoice: <IssueForm order={order} money={money} onDone={onDone} />,
    pay: money.may_pay && <PaymentForm order={order} money={money} onDone={onDone} />,
    writeoff: money.may_write_off && <WriteOffForm order={order.object_id} onDone={onDone} />,
    refund: money.may_refund && <RefundForm order={order} money={money} onDone={onDone} />,
    cancel: money.may_cancel && <CancelForm order={order} money={money} onDone={onDone} />,
  };
  if (which.startsWith('remind:')) {
    return inv?.may_remind && inv.reminder ? <ReminderForm order={order} inv={inv} onDone={onDone} /> : null;
  }
  if (which.startsWith('collect:')) {
    return inv?.collect_part ? <CollectSheet order={order} inv={inv} onDone={onDone} /> : null;
  }
  return <>{forms[which] || null}</>;
}
