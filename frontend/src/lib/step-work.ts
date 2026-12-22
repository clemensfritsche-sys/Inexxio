/**
 * ►►► **Woran an einem Schritt gearbeitet wird** (E10a–E13) – rein, ohne React; der Server entscheidet (`may_do`,
 * `blocked`, `targets`), hier steht nur, was daraus auf der Seite wird. Getestet in `scripts/step-work.test.mjs`. ◄◄◄
 */
import type { OrderStep, OrderSteps } from '@/types';
import { formatObjectId } from '@/lib/utils';

type Unit = OrderStep['units'][number];

/** Was ein Eintrag «Womit» beim Erledigen mitbringt: die Quellen, gescannt oder nicht. */
export interface UseDraft { pieces: number[]; scanned: boolean }

/** Die Stücke (`null` = der Auftrag), an denen der Schritt jetzt erledigt werden kann – dran, Nacharbeit oder vor der
 *  Prüfung davor (R34): genau die, an denen der Server es annimmt. */
export function openUnits(step: Pick<OrderStep, 'units'>): Unit[] {
  return step.units.filter((u) => u.may_do);
}

/** Wie weit der Ablauf ist, in Worten – ein gesperrtes Stück ist fertig, aber nicht «erledigt» (R41). */
export function progressText(d: Pick<OrderSteps, 'finished' | 'done' | 'total' | 'blocked' | 'pieces'>): string {
  if (!d.finished) return `${d.done} von ${d.total} Arbeitsgängen erledigt`;
  const blocked = d.blocked ?? 0;
  if (!blocked) return 'Fertig – jeder Schritt ist erledigt.';
  return `Fertig – ${d.pieces.length - blocked} gut, ${blocked} gesperrt.`;
}

/** Wie ein Stück in der Wahl heisst: die Nummer, an einer Nacharbeit mit ihrem Wort. */
export function unitLabel(u: Unit): string {
  const nr = u.piece != null ? formatObjectId(u.piece) : 'Auftrag';
  return u.state === 'rework' ? `${nr} Nacharbeit` : nr;
}

/** Warum gerade nicht ich prüfe – je Satz einmal, auch wenn ihn mehrere Stücke tragen. */
export function checkSentences(step: Pick<OrderStep, 'units'>): string[] {
  return [...new Set(step.units.filter((u) => u.state === 'check' && !u.may_check)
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

/** Ist Material gewählt, das nicht gescannt wurde? Dann braucht es den Grund (ein Betriebsmittel nie). */
export function materialUnscanned(step: Pick<OrderStep, 'uses'>, drafts: Record<number, UseDraft>): boolean {
  return step.uses.some((u) => !u.asset && (drafts[u.j]?.pieces.length ?? 0) > 0 && !drafts[u.j].scanned);
}

/** Die Entnahmen für `stepDone` – nur Einträge mit Quelle; der eine Grund «Warum ohne Scan?» steht an jeder, die nicht
 *  gescannt ist. Was fehlt, sagt der Server. */
export function usesOut(drafts: Record<number, UseDraft>, reason: string | null) {
  return Object.entries(drafts).filter(([, d]) => d.pieces.length).map(([j, d]) => ({
    use: Number(j), pieces: d.pieces, scanned: d.scanned, reason: d.scanned ? null : reason,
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
