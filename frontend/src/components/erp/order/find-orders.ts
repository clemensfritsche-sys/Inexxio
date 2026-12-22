import { api } from '@/lib/api';
import { orderName } from '@/lib/record-name';

/** Ein Auftrag zur Wahl – die Form, die `ObjectSelect` kennt. */
export interface OrderChoice { object_id: number; name: string }

/** ►► **Einen Auftrag finden** – Nummer oder Name; EINE Suche für «Gehört zu» und die Zeitkarte. ◄◄ */
export const findOrders = (q: string): Promise<OrderChoice[]> => api.orders(q)
  .then((rows) => rows.map((o) => ({ object_id: o.object_id, name: orderName(o) ?? '' })));
