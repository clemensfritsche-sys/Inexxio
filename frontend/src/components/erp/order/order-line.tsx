'use client';

import { useContext, useEffect, useRef, type ReactNode } from 'react';
import { ListChecks } from 'lucide-react';
import { jumpToPart } from '@/lib/jump';
import { orderLine, placeOf, type Line as OrderLineData, type Point } from '@/lib/order-line';
import { sectionItems, TodoContext } from '@/lib/todo';
import { dayInText } from '@/lib/when';
import type { Order, OrderFinish, OrderMoney as Money, OrderSteps, TodoItem } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { Line, LineCap, LineLink, LinePoint } from '@/components/erp/flow-line';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { PiecesBody } from '@/components/erp/piece/order-pieces';
import { useOrderDates } from './order-dates';
import { Deviations, VersionProposal } from './order-deviations';
import { FinishBody, useOrderFinish } from './order-finish';
import { MoneyBody, ORDER_MONEY_PART, useOrderMoney } from './order-money';
import { Protocol, StepBody, useOrderSteps } from './order-steps';
import { MaterialBlock } from './order-uses';

/** **Das Sprungziel der Linie** (`data-todo`) – der Feed nennt es, wenn an einem Auftrag die Arbeit gemeint ist. */
const LINE_PART = 'schritte';

export interface OrderFacts { steps: OrderSteps; finish: OrderFinish; money: Money; line: OrderLineData }

/** Die Linie aus den vier Abfragen des Auftrags – eine Rechnung für den Kopf der Seite und die Linie selbst. */
export function useOrderLine(order: Order): { facts: OrderFacts | null; error: string | null } {
  const steps = useOrderSteps(order.object_id);
  const finish = useOrderFinish(order.object_id);
  const money = useOrderMoney(order.object_id);
  const dates = useOrderDates(order.object_id);
  if (!steps.data || !finish.data || !money) return { facts: null, error: (steps.error ?? finish.error)?.message ?? null };
  const facts = { steps: steps.data, finish: finish.data, money };
  return { facts: { ...facts, line: orderLine({ order, dates, ...facts }) }, error: null };
}

/**
 * ►►► **Der Auftrag als Linie** ◄◄◄ – Offerte und Ja, Anzahlung, die Schritte, Ware hinaus, Rechnung, bezahlt; was schiefging,
 * steht daneben (`lib/order-line`, `flow-line`). Ein Tipp öffnet einen Punkt an Ort und Stelle, offen ist, was jetzt dran ist.
 * Die Aufgaben springen an ihren Punkt (`data-todo`).
 */
export function OrderLine({ order, facts, error }: { order: Order; facts: OrderFacts | null; error: string | null }) {
  const id = order.object_id;
  const todo = useContext(TodoContext).get(id);
  const lead = facts?.line.lead ?? null;
  // Ist ein Schritt mit dem eigenen «erledigt» fertig, klappt er zu und der nächste Punkt auf: die Seite geht dorthin. Was
  // jemand anderes erledigt, bewegt sie nicht.
  const from = useRef<string | null>(null);
  useEffect(() => {
    if (from.current == null || from.current === lead) return;
    from.current = null;
    if (lead) jumpToPart(lead.startsWith('step:') ? lead : lead === 'out' ? 'schluss' : ORDER_MONEY_PART);
  }, [lead]);
  const { points } = facts?.line ?? { points: [] };
  const ended = !!facts?.money.cancelled;
  const passed = (p: Point | undefined) => !p || p.state === 'done' || (p.state === 'gone' && !ended);
  return (
    <Card title="Ablauf" icon={ListChecks} jump anchor={LINE_PART}
      info="Was dazukommt, steht auf der Linie. Was schiefging, steht daneben, mit Grund und Name. Aufhalten dürfen nur das Ja, das Geld und die Tür.">
      {!facts ? (error ? <ErrorText msg={error} /> : <Skeleton lines={6} />) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Above order={id} data={facts.steps} />
          <Line label="Ablauf des Auftrags" asides={points.some((p) => p.aside.length > 0)}>
            <LineCap done>{`Auftrag, ${dayInText(order.created_at)}`}</LineCap>
            {points.map((p, i) => (
              <Stop key={p.key} order={order} facts={facts} p={p} before={points[i - 1]} passed={passed} items={itemsAt(p, facts, todo)}
                onDone={() => { from.current = p.key; }} />
            ))}
            <LineLink done={!ended && passed(points.at(-1))} lock={points.at(-1)?.lock} />
            <LineCap done={ended || points.every(passed)}>{ended ? 'Storniert' : 'Fertig'}</LineCap>
          </Line>
        </div>
      )}
    </Card>
  );
}

/** Ein Punkt mit dem Stück Linie davor. */
function Stop({ order, facts, p, before, passed, items, onDone }: {
  order: Order; facts: OrderFacts; p: Point; before: Point | undefined; passed: (p: Point | undefined) => boolean; items: TodoItem[]; onDone: () => void;
}) {
  const { line } = facts;
  return (
    <>
      <LineLink done={passed(before)} lock={before?.lock} />
      <LinePoint point={p} start={line.lead === p.key} lead={line.lead === p.key} anchor={anchorOf(p, line)} todo={items}>
        {(open) => <Body order={order} facts={facts} p={p} open={open} onDone={onDone} />}
      </LinePoint>
    </>
  );
}

/** Wohin die Aufgaben des Servers springen (`Task.part`). */
function anchorOf(p: Point, line: OrderLineData): string | undefined {
  if (p.kind === 'step') return p.key;
  if (p.kind === 'out') return 'schluss';
  if (p.kind === 'pieces') return 'stuecke';
  return p.key === line.money ? ORDER_MONEY_PART : undefined;
}

/** Die Aufgaben an diesem Punkt – sein rotes Zeichen, mit «Nehmen». */
function itemsAt(p: Point, { line }: OrderFacts, todo: Parameters<typeof sectionItems>[0]): TodoItem[] {
  const at = anchorOf(p, line);
  return sectionItems(todo, ...(p.kind === 'out' ? ['schluss', 'versand'] : at ? [at] : []));
}

/** Was in einem Punkt steckt – die bestehenden Bausteine des Auftrags. */
function Body({ order, facts, p, open, onDone }: { order: Order; facts: OrderFacts; p: Point; open: boolean; onDone: () => void }): ReactNode {
  const { steps, finish, money, line } = facts;
  const id = order.object_id;
  const dates = useOrderDates(id);
  const here = (d: OrderSteps['deviations'][number]) => placeOf(d, line.points) === p.key;
  if (p.kind === 'pieces') return <PiecesBody order={id} />;
  if (p.kind === 'out') return <><FinishBody order={id} data={finish} />{steps.deviations.some((d) => !d.void && here(d)) && <Deviations order={id} data={steps} here={here} fixed />}</>;
  if (p.kind !== 'step') return <MoneyBody order={order} money={money} at={p.key} next={p.key === line.money} points={line.points} />;
  const step = steps.steps.find((s) => s.n === p.n);
  if (!step) return null;
  return (
    <>
      <StepBody order={id} step={step} data={steps} shown={open} lead={line.lead === p.key} date={dates.find((d) => d.step === step.n)} onDone={onDone} />
      <MaterialBlock order={id} data={steps} n={step.n} />
      <Deviations order={id} data={steps} n={step.n} here={here} />
      <Protocol order={id} data={steps} n={step.n} start={p.state === 'done'} />
    </>
  );
}

/** Was den ganzen Ablauf betrifft und jemand entscheiden muss – sonst steht hier nichts. */
function Above({ order, data }: { order: number; data: OrderSteps }) {
  return (
    <>
      {data.pieces.filter((p) => p.release_waits).map((p) => (
        <Quiet key={p.object_id}>
          Stück <ObjId value={p.object_id} part="sperre" />: Der Befund gilt nicht mehr, gesperrt ist es noch. {p.release_problem ?? 'Du kannst die Sperre am Stück aufheben.'}
        </Quiet>
      ))}
      <VersionProposal order={order} data={data} />
    </>
  );
}
