'use client';

import { WORDS } from '@/lib/words';
import { Card } from '@/components/erp/detail-frame';
import { Quiet } from '@/components/erp/hints';
import type { Order } from '@/types';

/** **Das Sprungziel des Abschnitts «Geld»** (`data-todo`) – der Hauptknopf «Rechnung stellen»
 *  führt hierher (`detail-frame.jumpToPart`). */
export const ORDER_MONEY_PART = 'geld';

/**
 * ►►► **Der Abschnitt «Geld» am Auftrag** (Zielbild 7.1 Nr. 6: was keinen eigenen Datensatz hat,
 * ist ein Abschnitt). ◄◄◄ Heute nur die Hülle; Positionen und Rechnung folgen (E2, zweiter Schritt).
 * `order` ist der ganze Auftrag, wie ihn `GET /erp/orders/{nr}` liefert – `invoices_at_end` sagt,
 * ob am Schluss eine Rechnung steht.
 */
export function OrderMoney({ order }: { order: Order }) {
  return (
    <Card title={WORDS.voucher} jump anchor={ORDER_MONEY_PART}>
      <Quiet>
        {order.invoices_at_end ? 'Positionen und Rechnung folgen.' : 'Positionen folgen – dieser Auftrag stellt am Schluss keine Rechnung.'}
      </Quiet>
    </Card>
  );
}
