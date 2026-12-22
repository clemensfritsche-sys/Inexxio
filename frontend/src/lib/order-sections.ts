/**
 * ►►► **Die Reihenfolge der Abschnitte eines Auftrags** (Klickprüfung H15, Inhaber 22.12.2026: «Ordnung zuerst»). ◄◄◄
 *
 * Zuerst, woran jetzt gearbeitet wird: die Schritte; ist jeder fertig, der Schluss; ist auch der getan (oder gibt es
 * nichts abzuschliessen), das Geld. Dieselbe Seite für alle – keine Ansicht je Rolle. `lead` ist der Abschnitt, der
 * am Handy offen steht. Bestimmt wird das **einmal, beim Öffnen** (`order-detail`): ein Neuladen ordnet nie um.
 * Rein, getestet in `scripts/order-sections.test.mjs`.
 */
export type OrderSection = 'steps' | 'pieces' | 'finish' | 'money' | 'spend' | 'costs'
  | 'buyer' | 'flow' | 'loop' | 'parts' | 'data' | 'history';

/** Nach der Arbeit: was man nachschlägt oder selten ändert. */
const BELOW: OrderSection[] = ['parts', 'buyer', 'flow', 'loop', 'data', 'history'];

export interface OrderStage {
  /** Der Auftrag hat Schritte, und jeder ist fertig. */
  steps: { any: boolean; finished: boolean };
  /** Der Schluss gilt an diesem Auftrag; `open` = noch ein Stück abzuschliessen. */
  finish: { applies: boolean; open: boolean };
  /** Die Verrechnung ist nicht «Keine Rechnung». */
  billed: boolean;
}

export function orderSections(s: OrderStage): { order: OrderSection[]; lead: OrderSection } {
  const work: OrderSection[] = ['steps', 'pieces', 'finish', 'money', 'spend', 'costs'];
  const lead: OrderSection = s.steps.any && !s.steps.finished ? 'steps'
    : s.finish.applies && s.finish.open ? 'finish'
      : s.billed ? 'money'
        : s.steps.any ? 'steps' : s.finish.applies ? 'finish' : 'money';
  const first: OrderSection[] = lead === 'finish' && s.billed ? ['finish', 'money'] : [lead];
  return { order: [...first, ...work.filter((k) => !first.includes(k)), ...BELOW], lead };
}
