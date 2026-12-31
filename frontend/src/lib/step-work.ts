/**
 * ►►► **Woran an einem Schritt gearbeitet wird** (E10a–E13) – rein, ohne React; der Server entscheidet (`may_do`,
 * `blocked`, `targets`), hier steht nur, was daraus auf der Seite wird. Getestet in `scripts/step-work.test.mjs`. ◄◄◄
 */
import type { OrderStep } from '@/types';
import { formatObjectId } from '@/lib/utils';

type Unit = OrderStep['units'][number];

/** Was ein Eintrag «Womit» beim Erledigen mitbringt: die Quellen, gescannt oder nicht. */
export interface UseDraft { pieces: number[]; scanned: boolean; quantity?: string }

const typed = (d: UseDraft | undefined) => (d?.quantity ?? '').trim();

/** Die Stücke (`null` = der Auftrag), an denen der Schritt jetzt erledigt werden kann – dran, Nacharbeit oder vor der
 *  Prüfung davor (R34): genau die, an denen der Server es annimmt. */
export function openUnits(step: Pick<OrderStep, 'units'>): Unit[] {
  return step.units.filter((u) => u.may_do);
}

/** «1 von 9 erledigt» – ein Auftrag, der dazu gehört. */
export const stepsDone = (done: number, total: number): string => `${done} von ${total} erledigt`;

/** Wer an einem Schritt dran ist – ein Satz («Du bist dran, mit Lea Kern.»). */
export function crewText(task: Pick<NonNullable<OrderStep['task']>, 'mine' | 'holder_names'>): string {
  const names = task.holder_names;
  const list = names.length > 1 ? `${names.slice(0, -1).join(', ')} und ${names[names.length - 1]}` : names[0];
  if (task.mine) return list ? `Du bist dran, mit ${list}.` : 'Du bist dran.';
  return list ? `${list} ${names.length > 1 ? 'sind' : 'ist'} dran.` : '';
}

/** Ist an diesem Schritt jetzt etwas zu tun? Dann steht er offen, sonst als Zeile. Was nur vor einer Prüfung ginge
 *  (R34, `early`), ist nicht dran: es bleibt möglich, drängt sich aber nicht auf. */
export function stepActive(step: Pick<OrderStep, 'units'>): boolean {
  return step.units.some((u) => (u.may_do && !u.early) || NOW.includes(u.state));
}
const NOW: readonly string[] = ['next', 'check', 'rework', 'confirm'];

/** ►► **Der eine Schritt, der jetzt dran ist** (Regel «ein schwarzer Knopf», Design-System) – der, den ich genommen habe,
 *  sonst der erste, an dem etwas zu tun ist. Jeder andere Schritt lässt sich erledigen, nur leiser. ◄◄ */
export function leadStep(steps: Pick<OrderStep, 'n' | 'units' | 'task'>[]): number | null {
  const can = steps.filter((s) => openUnits(s).length > 0);
  return (can.find((s) => s.task?.mine) ?? can.find(stepActive))?.n ?? null;
}

/** Wie der Knopf eines Schritts heisst – ist nur noch Nacharbeit offen, sagt er das. */
export function doLabel(step: Pick<OrderStep, 'what' | 'units'>): string {
  const open = openUnits(step);
  return open.length > 0 && open.every((u) => u.state === 'rework') ? 'Nacharbeit erledigen' : `${step.what} erledigen`;
}

/** Wie ein Stück in der Wahl heisst: die Nummer, an einer Nacharbeit mit ihrem Wort. */
export function unitLabel(u: Unit): string {
  const nr = u.piece != null ? formatObjectId(u.piece) : 'Auftrag';
  return u.state === 'rework' ? `${nr} Nacharbeit` : nr;
}

/** Warum gerade nicht ich prüfe (oder nur allein, mit Grund) – je Satz einmal, auch wenn ihn mehrere Stücke tragen. */
export function checkSentences(step: Pick<OrderStep, 'units'>): string[] {
  return [...new Set(step.units.filter((u) => u.state === 'check' && (!u.may_check || u.check_alone))
    .map((u) => u.check_problem).filter((s): s is string => !!s))];
}

/** **Vorbelegt** (E12): ein Betriebsmittel, wenn es genau eines gibt – Material nie, das wird gescannt. */
export function initialUses(step: Pick<OrderStep, 'uses'>): Record<number, UseDraft> {
  const out: Record<number, UseDraft> = {};
  for (const u of step.uses) {
    out[u.j] = { pieces: u.asset && u.suggest.length === 1 ? [u.suggest[0].object_id] : [], scanned: false };
  }
  return out;
}

/** ►► **Braucht dieser Eintrag noch ein Stück?** Ein Betriebsmittel genau eines; Material, bis der Rest der gewählten die
 *  Menge deckt – der Server weist ein überflüssiges Stück ab. Bei Nacharbeit zählt nur, was zusätzlich angegeben ist. Von einem Stück, dessen Rest hier niemand kennt, weiss es
 *  erst der Server: dann bleibt die Wahl offen. ◄◄ */
export function needsMore(plan: OrderStep['uses'][number], draft: UseDraft, rework = false): boolean {
  if (rework && !plan.asset && !typed(draft)) return false;
  if (!draft.pieces.length) return true;
  if (plan.asset) return false;
  const rests = draft.pieces.map((p) => plan.suggest.find((s) => s.object_id === p)?.rest);
  if (rests.some((r) => r == null)) return true;
  return rests.reduce<number>((sum, r) => sum + Number(r), 0) < Number(rework ? typed(draft).replace(',', '.') : plan.quantity) - 1e-9;
}

/** Ist Material gewählt, das nicht gescannt wurde? Dann braucht es den Grund (ein Betriebsmittel nie). */
export function materialUnscanned(step: Pick<OrderStep, 'uses'>, drafts: Record<number, UseDraft>): boolean {
  return step.uses.some((u) => !u.asset && (drafts[u.j]?.pieces.length ?? 0) > 0 && !drafts[u.j].scanned);
}

/** Material oder Betriebsmittel, das noch keine Quelle hat – «welches Stück?» (`services/uses.prepare`). Bei Nacharbeit
 *  steckt das Material schon darin: es fehlt nur, wenn jemand eine Menge angibt. */
export function missingUses(step: Pick<OrderStep, 'uses'>, drafts: Record<number, UseDraft>, rework = false): string[] {
  return step.uses.filter((u) => !drafts[u.j]?.pieces.length && (!rework || u.asset || !!typed(drafts[u.j])))
    .map((u) => `${u.name} scannen`);
}

/** ►► **Was auf der gesperrten Bahn steht** (U59): was als Erstes kommt. ◄◄ `null` = frei. */
export function lockText(missing: string[]): string | null {
  return missing.length ? `${missing.length > 1 ? 'Zuerst' : 'Noch'}: ${missing[0]}` : null;
}

/** Die Entnahmen für `stepDone` – nur Einträge mit Quelle; der eine Grund «Warum ohne Scan?» steht an jeder, die nicht
 *  gescannt ist. Was fehlt, sagt der Server. */
export function usesOut(drafts: Record<number, UseDraft>, reason: string | null, rework = false) {
  return Object.entries(drafts).filter(([, d]) => d.pieces.length).map(([j, d]) => ({
    use: Number(j), pieces: d.pieces, scanned: d.scanned, reason: d.scanned ? null : reason,
    ...(rework && typed(d) ? { quantity: typed(d) } : {}),
  }));
}

/** Wohin «Abschliessen» führt: die Wahl, solange der Server sie noch anbietet – sonst das erste Ziel. Ein Stück, das
 *  eben gesperrt wurde, hat andere Ziele als vorher. */
export function finishTarget(targets: readonly string[], picked: string | null): string {
  return picked != null && targets.includes(picked) ? picked : targets[0] ?? '';
}

/** Die Entnahmen eines Stücks: verbaut wird Material (mit Menge), ein Betriebsmittel (ohne) hat nur geholfen. */
export function byUse<T extends { quantity?: string | number | null }>(rows: T[]): { material: T[]; tools: T[] } {
  return { material: rows.filter((r) => r.quantity != null), tools: rows.filter((r) => r.quantity == null) };
}
