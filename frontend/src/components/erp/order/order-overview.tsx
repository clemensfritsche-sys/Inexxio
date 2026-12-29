'use client';

import type { ReactNode } from 'react';
import { Boxes, CalendarDays, LayoutDashboard, LockKeyhole, PiggyBank, Repeat } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { orderEnded } from '@/lib/record-status';
import { jumpToPart } from '@/lib/jump';
import { daysLeft } from '@/lib/money-weeks';
import { qk } from '@/lib/queries';
import { leadStep, stepActive } from '@/lib/step-work';
import { formatAmount } from '@/lib/utils';
import { dayInText, dayShort, today } from '@/lib/when';
import { joined } from '@/lib/words';
import type { Order, OrderMoney, OrderSteps } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { IdentText } from '@/components/erp/ident-text';
import { Jump } from '@/components/erp/overview-ui';
import { Skeleton } from '@/components/erp/skeleton';
import { ORDER_MONEY_PART, useOrderMoney } from './order-money';
import { settledWord } from './order-stand';
import { ORDER_STEPS_PART, useOrderSteps } from './order-steps';

/** So viele Striche hat der Fortschritt höchstens – bis dahin einer je Schritt. */
const TICKS = 40;
/** So viele Felder stehen in einer Reihe. */
const FIELDS = 3;

/** Ganze Franken: hier zählt die Grösse, die Rappen stehen im Abschnitt. */
const whole = (v: string | number) => formatAmount(Math.abs(Number(v)), 0);

/**
 * ►►► **Der Anfang der Seite eines Auftrags – die schwarze Kachel** (Kachelseite). ◄◄◄ Für wen, wie viel Geld noch offen ist, wie
 * weit die Schritte sind und welcher dran ist, bis wann. **Nur Auskunft**: jede Zahl kommt aus der Abfrage ihres Abschnitts, ein
 * Klick springt dorthin. Was der Auftrag bringt, sieht nur der Admin (wie «Kosten»).
 */
export function OrderOverview({ order, isAdmin }: { order: Order; isAdmin: boolean }) {
  const id = order.object_id;
  const money = useOrderMoney(id);
  const { data: steps } = useOrderSteps(id);
  const cancelled = !!money?.cancelled;
  const flow = !cancelled && !!steps?.steps.length;
  // «Keine Rechnung» und noch nichts erfasst: 0 Franken sagen nichts.
  const amount = money && (order.billing !== 'none' || Number(money.gross) > 0) ? moneyFigure(money) : null;
  return (
    <Card title="Überblick" icon={LayoutDashboard} jump dark>
      <div className="erp-who"><div>
        <b>{order.party.name}</b>
        <span className="erp-lab">{order.business && order.firm ? order.firm.name : 'Privat'}</span>
      </div></div>
      {order.lock && (
        <div className="erp-order-lock" role="note"><LockKeyhole size={16} aria-label="Schloss" /><span><IdentText text={order.lock} /></span></div>)}
      {!money || !steps ? <Skeleton lines={2} /> : (amount || flow) && (
        <div className={amount && flow ? 'erp-duo' : undefined}>
          {amount && <Figure to={ORDER_MONEY_PART} {...amount} />}
          {flow && <Figure to={ORDER_STEPS_PART} value={String(steps.done)} word={`von ${steps.total} erledigt`} />}
        </div>
      )}
      {flow && <Progress steps={steps} />}
      <Fields order={order} isAdmin={isAdmin} />
    </Card>
  );
}

/** Eine grosse Zahl, die zu ihrem Abschnitt springt. */
function Figure({ to, value, word }: { to: string; value: string; word: ReactNode }) {
  return (
    <button type="button" className="erp-figure" onClick={() => jumpToPart(to)}>
      <span className="erp-big">{value}</span><span className="erp-lab">{word}</span>
    </button>
  );
}

/** Was offen ist – vor dem ersten Papier das Total, danach der Rest, beglichen wieder das Total. */
function moneyFigure(m: OrderMoney): { value: string; word: string } {
  const open = Number(m.open);
  if (m.cancelled && Math.abs(open) <= 0.05) return { value: whole(m.gross), word: `${m.currency} storniert` };
  if (!m.state) return { value: whole(m.gross), word: `${m.currency} Total` };
  if (open < -0.005) return { value: whole(open), word: `${m.currency} zu viel bezahlt` };
  if (open <= 0.05) {
    const word = settledWord(m);
    return word === 'beglichen' ? { value: whole(m.gross), word: `${m.currency} ${word}` }
      : { value: whole(m.paid), word: joined([`${m.currency} ${word}`, `von ${whole(m.gross)}`]) };
  }
  return { value: whole(open), word: joined([`${m.currency} offen`, m.overdue && m.due ? `fällig seit ${dayInText(m.due)}` : `von ${whole(m.gross)}`]) };
}

/** Der Fortschritt als Striche und welcher Schritt dran ist. */
function Progress({ steps }: { steps: OrderSteps }) {
  const n = Math.min(TICKS, Math.max(1, steps.total));
  const on = Math.round((steps.done / Math.max(1, steps.total)) * n);
  const lead = leadStep(steps.steps);
  const now = steps.steps.find((s) => s.n === lead) ?? steps.steps.find(stepActive);
  return (
    <div>
      <div className="erp-ticks" aria-hidden>{Array.from({ length: n }, (_, i) => <i key={i} className={i < on ? 'is-on' : undefined} />)}</div>
      <span className="erp-lab">{steps.finished ? 'Jeder Schritt ist fertig'
        : now ? `Jetzt: ${now.n}. ${now.what}` : steps.pieces.length || steps.start === 'none' ? 'Kein Schritt ist dran' : 'Noch kein Stück im Auftrag'}</span>
    </div>
  );
}

/** Bis wann, was darin steckt, wie es weitergeht, was bleibt – je Sache ein Feld, das Wichtigste zuerst. */
function Fields({ order, isAdmin }: { order: Order; isAdmin: boolean }) {
  const id = order.object_id;
  const pieces = useQuery({
    queryKey: qk.orderPieces(id), queryFn: ({ signal }) => api.orderPieces(id, { signal }), meta: { what: 'Stücke im Auftrag' },
  }).data?.length ?? 0;
  const loop = useQuery({
    queryKey: qk.orderLoop(id), queryFn: ({ signal }) => api.orderLoop(id, { signal }), meta: { what: 'Wiederholung' },
  }).data;
  const costs = useQuery({
    queryKey: qk.orderCosts(id), queryFn: ({ signal }) => api.orderCosts(id, { signal }), enabled: isAdmin, meta: { what: 'Kosten' },
  }).data;
  const left = costs?.left != null && !costs.gaps.length && Number(costs.price) > 0 ? Number(costs.left) : null;
  const fields = [
    (order.due || !orderEnded(order)) && <Jump key="due" icon={CalendarDays} to="termine" value={order.due ? dayShort(order.due) : 'Kein'} word={dueWord(order)} />,
    pieces > 0 && <Jump key="pieces" icon={Boxes} to="stuecke" value={String(pieces)} word={pieces === 1 ? 'Stück' : 'Stücke'} />,
    loop?.next && <Jump key="loop" icon={Repeat} to="wiederholung" value={dayShort(loop.next.on)} word={`${loop.rent ? 'nächste Miete' : 'nächster Termin'}${yearOf(loop.next.on)}`} />,
    left != null && <Jump key="left" icon={PiggyBank} to="kosten" value={left < 0 ? `−${whole(left)}` : whole(left)} word={costs?.final ? 'CHF bleiben' : 'CHF bleiben bisher'} />,
  ].filter(Boolean).slice(0, FIELDS);
  return fields.length > 0 && <div className="erp-goes">{fields}</div>;
}

/** Das Jahr, wenn es nicht das laufende ist – die Zahl gross ist nur Tag und Monat. */
const yearOf = (iso: string) => (iso.slice(0, 4) === today().slice(0, 4) ? '' : ` ${iso.slice(0, 4)}`);

/** Der Termin in Worten: wie lange noch, oder dass er vorbei ist (solange der Auftrag läuft). */
function dueWord(order: Order): string {
  if (!order.due) return 'Termin';
  const n = daysLeft(today(), order.due);
  const ended = orderEnded(order);
  if (ended || Math.abs(n) <= 1) return n < 0 && !ended ? 'Termin vorbei' : 'fertig bis';
  return n < 0 ? `Termin seit ${-n} Tagen vorbei` : `fertig bis, in ${n} Tagen`;
}
