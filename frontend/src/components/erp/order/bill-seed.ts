import { day, parseDay } from '@/lib/when';
import { COST_KINDS, PURCHASE_CODES, type CostKind, type PurchaseCode } from '@/lib/vocab';
import type { OpenBillDoc } from '@/types';
import type { Choice } from '@/lib/find';

/** Eine Position, wie getippt. */
export interface LineDraft { kind: string; text: string; quantity: string; unit: string; price: string; tax_code: string;
  /** Gehört sie zu einem anderen Auftrag als dem, an dem gebucht wird? `undefined` = nicht gefragt. */
  order?: Choice | null }

/** Die Maske, wie getippt. */
export interface BillForm { number: string; day: string; due: string; currency: string; taxes: Record<string, string>;
  payRef: string; reason: string; party: number | null; costKind: string; lines: LineDraft[] }

/** Die Sätze einer Position – ohne die Einfuhrsteuer (sie kommt nur mit der Veranlagungsverfügung, `ImportSheet`). */
export const CODES: PurchaseCode[] = (Object.keys(PURCHASE_CODES) as PurchaseCode[]).filter((c) => c !== 'import');

/** Ein gelesenes Datum («21.12.2026» oder schon ISO) → ISO; unlesbar → leer. */
export const isoOf = (t?: string | null) => (!t ? '' : /^\d{4}-\d{2}-\d{2}$/.test(t) ? t : parseDay(t) ?? '');

/** Ein gelesenes Datum als Zusatz einer Zeile («vom 05.01.2027») – nie über `day()` allein: das läse «05.01.» als 1. Mai. */
export const readOn = (t?: string | null) => (t ? `vom ${isoOf(t) ? day(isoOf(t)) : t}` : null);

/**
 * ►►► **Was gelesen und erkannt ist → die Vorbelegung der Maske.** ◄◄◄ Je Satz mit Netto eine Position, die gedruckte
 * Steuer je Satz, der erkannte Lieferant und an der Gesellschaft seine Kostenart. Nachgerechnet und erkannt hat der
 * Server (`doubts`, `supplier`, `cost_kind`); was nicht aufging, kommt leer.
 */
export function seeded(doc: OpenBillDoc, order: boolean): BillForm {
  const r = doc.read as Record<string, string | null | undefined>;
  const lines: LineDraft[] = CODES.filter((c) => r[`net_${c}`])
    .map((c) => ({ kind: 'cost', text: doc.name, quantity: '1', unit: 'Stk', price: r[`net_${c}`] ?? '', tax_code: c }));
  const taxes: Record<string, string> = {};
  for (const c of CODES) if (r[`tax_${c}`]) taxes[c] = r[`tax_${c}`]!;
  const form: BillForm = {
    number: r.reference ?? '', day: isoOf(r.billed_on), due: isoOf(r.due_on), currency: r.currency ?? 'CHF', taxes,
    payRef: r.pay_reference ?? '', reason: '', party: doc.supplier?.object_id ?? null,
    costKind: order ? '' : doc.cost_kind ?? '',
    lines: lines.length ? lines : [{ kind: order ? 'goods' : 'cost', text: doc.name, quantity: '1', unit: 'Stk', price: '', tax_code: 'normal' }],
  };
  return order ? form : { ...form, ...withKind(form, form.costKind) };
}

/** Eine andere Kostenart: trägt sie nie MWST (Sozialversicherungen), stehen die Positionen gleich auf «Ohne MWST» – ausser auf
 *  der Rechnung steht eine Steuer; dann weist der Server die Kostenart ab. */
export function withKind(form: Pick<BillForm, 'lines' | 'taxes'>, costKind: string): Partial<BillForm> {
  const kind = COST_KINDS[costKind as CostKind];
  const untaxed = kind && !kind.vat && !Object.values(form.taxes).some((t) => t.trim());
  return !untaxed || form.lines.every((l) => l.tax_code === 'none') ? { costKind }
    : { costKind, lines: form.lines.map((l) => ({ ...l, tax_code: 'none' as const })) };
}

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

/** Wie ein Feld der Abweisung in der Maske heisst, wo es anders heisst als am Server. */
const FORM_NAME: Record<string, keyof BillForm> = { due_on: 'due', pay_reference: 'payRef', cost_kind: 'costKind' };

/** Trifft die Änderung das abgewiesene Feld (`lines.0.price` → `lines`)? Dann ist sein Satz überholt. */
export function answers(field: string | null | undefined, patch: Partial<BillForm>): boolean {
  const head = field?.split('.')[0] ?? '';
  return (FORM_NAME[head] ?? head) in patch;
}

/** Wo ein Feld der Abweisung in der Maske steht (`data-at`, sonst `name`) – vom Genauen zum Ganzen: `lines.0.price` → `lines.0` → `lines`. */
export function spot(root: ParentNode | null, field: string): Element | null {
  for (let at = field; at; at = at.slice(0, Math.max(0, at.lastIndexOf('.')))) {
    const el = root?.querySelector(`[data-at="${at}"], [name="${at}"]`);
    if (el) return el;
  }
  return null;
}
