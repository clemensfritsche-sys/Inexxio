'use client';

import type { ReactNode } from 'react';
import { LockKeyhole } from 'lucide-react';
import { orderEnded } from '@/lib/record-status';
import { daysLeft } from '@/lib/money-weeks';
import { jumpToPart } from '@/lib/jump';
import { isRentMonth } from '@/lib/order-line';
import { dayInText, today } from '@/lib/when';
import type { Order } from '@/types';
import { IdentText } from '@/components/erp/ident-text';
import { ObjId } from '@/components/erp/obj-id';
import type { OrderFacts } from './order-line';

/**
 * ►►► **Der Anfang der Seite eines Auftrags – die schwarze Kachel** ◄◄◄: um was es geht (Was, Für wen, Menge, Fertig bis) und der
 * Stand in einem Satz. **Nur Auskunft**: alles Übrige steht auf der Linie darunter.
 */
export function OrderOverview({ order, facts }: { order: Order; facts: OrderFacts | null }) {
  const n = facts ? amountOf(order, facts) : null;
  const late = !!order.due && !orderEnded(order) && daysLeft(today(), order.due) < 0;
  const held = !!facts?.steps.lock && !facts.money.cancelled;
  return (
    <section className="kt-sec erp-sec erp-sec--dark erp-gist" aria-label="Überblick">
      <dl>
        <Fact word="Was">{order.title || order.template.name}</Fact>
        <Fact word="Für wen">
          <ObjId value={order.party.object_id} label={(order.business && order.firm?.name) || order.party.name || undefined} />
          {order.business && order.firm && <small>{order.party.name}</small>}
        </Fact>
        {n != null && <Fact word="Menge">{n}</Fact>}
        <Fact word="Fertig bis">
          <button type="button" className="erp-gist-date" onClick={() => jumpToPart('termine')}>{order.due ? dayInText(order.due) : 'Kein Termin'}</button>
          {late ? <small>Termin vorbei</small> : order.not_before && !orderEnded(order) && <small>nicht vor {dayInText(order.not_before)}</small>}
        </Fact>
      </dl>
      {facts?.line.said && <p>{held && <LockKeyhole size={16} aria-label="Schloss" />}<span><IdentText text={facts.line.said} /></span></p>}
    </section>
  );
}

function Fact({ word, children }: { word: string; children: ReactNode }) {
  return <div><dt>{word}</dt><dd>{children}</dd></div>;
}

/** Wie viele Stücke – mit denen, die verschrottet sind: so viele waren gemeint. */
function amountOf(order: Order, { steps }: OrderFacts): string | null {
  if (steps.start === 'none' || isRentMonth(order)) return null;
  const n = steps.pieces.length + (steps.lost ?? []).filter((x) => x.kind === 'scrapped').length;
  return n ? `${n} Stück` : null;
}
