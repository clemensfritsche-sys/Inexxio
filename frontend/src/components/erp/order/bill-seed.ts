import { parseDay } from '@/lib/when';
import { PURCHASE_CODES, type PurchaseCode } from '@/lib/vocab';
import type { OpenBillDoc } from '@/types';
import type { OrderChoice } from './find-orders';

/** Eine Position, wie getippt. */
export interface LineDraft { kind: string; text: string; quantity: string; unit: string; price: string; tax_code: string;
  /** Gehört sie zu einem anderen Auftrag als dem, an dem gebucht wird? `undefined` = nicht gefragt. */
  order?: OrderChoice | null }

/** Die Sätze einer Position – ohne die Einfuhrsteuer (sie kommt nur mit der Veranlagungsverfügung, `ImportSheet`). */
export const CODES: PurchaseCode[] = (Object.keys(PURCHASE_CODES) as PurchaseCode[]).filter((c) => c !== 'import');

/** Ein gelesenes Datum («21.12.2026» oder schon ISO) → ISO; unlesbar → leer. */
const isoOf = (t?: string | null) => (!t ? '' : /^\d{4}-\d{2}-\d{2}$/.test(t) ? t : parseDay(t) ?? '');

/**
 * ►►► **Was gelesen und erkannt ist → die Vorbelegung der Maske.** ◄◄◄ Je Satz mit Netto eine Position, die gedruckte
 * Steuer je Satz, der erkannte Lieferant und an der Gesellschaft seine Kostenart. Nachgerechnet und erkannt hat der
 * Server (`doubts`, `supplier`, `cost_kind`); was nicht aufging, kommt leer.
 */
export function seeded(doc: OpenBillDoc, order: boolean) {
  const r = doc.read as Record<string, string | null | undefined>;
  const lines: LineDraft[] = CODES.filter((c) => r[`net_${c}`])
    .map((c) => ({ kind: 'cost', text: doc.name, quantity: '1', unit: 'Stk', price: r[`net_${c}`] ?? '', tax_code: c }));
  const taxes: Record<string, string> = {};
  for (const c of CODES) if (r[`tax_${c}`]) taxes[c] = r[`tax_${c}`]!;
  return {
    number: r.reference ?? '', day: isoOf(r.billed_on), due: isoOf(r.due_on), currency: r.currency ?? 'CHF', taxes,
    payRef: r.pay_reference ?? '', reason: '', party: doc.supplier?.object_id ?? null as number | null,
    costKind: order ? '' : doc.cost_kind ?? '',
    lines: lines.length ? lines : [{ kind: order ? 'goods' : 'cost', text: doc.name, quantity: '1', unit: 'Stk', price: '', tax_code: 'normal' }],
  };
}

export type BillForm = ReturnType<typeof seeded>;

/** Ein anderer Lieferant: die vorgeschlagene Kostenart gehörte zum erkannten – sie geht mit ihm. */
export function withParty(form: BillForm, doc: OpenBillDoc, party: number | null): Partial<BillForm> {
  const suggested = form.party === doc.supplier?.object_id && !!doc.cost_kind && form.costKind === doc.cost_kind;
  return suggested && party !== form.party ? { party, costKind: '' } : { party };
}

/** Die Zweifel, die nach einer Änderung noch stehen: was der Mensch selbst angefasst hat, ist geprüft. */
export function doubtsLeft(doubts: Record<string, string>, patch: Partial<BillForm>): Record<string, string> {
  const left = Object.entries(doubts).filter(([field]) => !(field in patch));
  return left.length === Object.keys(doubts).length ? doubts : Object.fromEntries(left);
}

/** Wo ein Feld der Abweisung in der Maske steht (`data-at`, sonst `name`) – vom Genauen zum Ganzen: `lines.0.price` → `lines.0` → `lines`. */
export function spot(root: ParentNode | null, field: string): Element | null {
  for (let at = field; at; at = at.slice(0, Math.max(0, at.lastIndexOf('.')))) {
    const el = root?.querySelector(`[data-at="${at}"], [name="${at}"]`);
    if (el) return el;
  }
  return null;
}
