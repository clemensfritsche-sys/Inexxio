'use client';

import { useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { ListChecks } from 'lucide-react';
import { jumpToPart } from '@/lib/jump';
import { orderLine, partOf, placeOf, slotsOf, type Line as OrderLineData, type Point } from '@/lib/order-line';
import { sectionItems, TodoContext } from '@/lib/todo';
import { dayInText } from '@/lib/when';
import type { Order, OrderFinish, OrderMoney as Money, OrderSteps, TodoItem } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { Line, LineCap, LineInsert, LineLink, LinePoint } from '@/components/erp/flow-line';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { PiecesBody } from '@/components/erp/piece/order-pieces';
import { useOrderDates } from './order-dates';
import { Deviations, VersionProposal } from './order-deviations';
import { FinishBody, useOrderFinish } from './order-finish';
import { useMoneyForm } from './order-form';
import { AddStep } from './order-add-step';
import { MoneyBody, useOrderMoney } from './order-money';
import { useOrderShipping } from './order-ship';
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
export function OrderLine({ order, facts: read, error }: { order: Order; facts: OrderFacts | null; error: string | null }) {
  const facts = useHeldForm(read);
  const id = order.object_id;
  const todo = useContext(TodoContext).get(id);
  const { points, lead, money } = facts?.line ?? { points: [], lead: null, money: null };
  const now = points.find((p) => p.key === lead);
  const part = now ? partOf(now, money) : null;
  // Ist ein Schritt mit dem eigenen «erledigt» fertig, klappt er zu und der nächste Punkt auf: die Seite geht dorthin. Was
  // jemand anderes erledigt, bewegt sie nicht.
  const from = useRef<string | null>(null);
  useEffect(() => {
    if (from.current == null || from.current === lead) return;
    from.current = null;
    if (part) jumpToPart(part);
  }, [lead, part]);
  const ended = !!facts?.money.cancelled;
  // «Schritt dazu, nur hier» (R86): nach welchem Schritt das Formular offen steht – auch, wenn inzwischen jemand weiter ist.
  const [adding, setAdding] = useState<number | null>(null);
  // Eingefügt steht der neue Punkt da, und dort geht es weiter – das Formular mit dem Knopf ist weg.
  const [inserted, setInserted] = useState<number | null>(null);
  const line = useRef<HTMLDivElement>(null);
  const there = inserted != null && points.some((p) => p.key === `step:${inserted}`);
  useEffect(() => {
    if (!there) return;
    line.current?.querySelector<HTMLElement>(`[data-todo="step:${inserted}"] .erp-pt-btn`)?.focus({ preventScroll: true });
    setInserted(null);
  }, [there, inserted]);
  const slots = slotsOf(points);
  const insert = (i: number) => {
    const place = facts?.steps.places.find((x) => x.after === slots[i]);
    return place && adding !== place.after ? <LineInsert onClick={() => setAdding(place.after)} /> : null;
  };
  const form = (i: number) => slots[i] != null && slots[i] === adding && facts && (
    <AddStep order={id} after={adding} data={facts.steps} onDone={(added) => { setAdding(null); setInserted(added ?? null); }} />
  );
  const passed = (p: Point | undefined) => !p || p.state === 'done' || (p.state === 'gone' && !ended);
  return (
    <Card title="Ablauf" icon={ListChecks} jump anchor={LINE_PART}
      info="Was dazukommt, steht auf der Linie. Was schiefging, steht daneben, mit Grund und Name. Aufhalten dürfen nur das Ja, das Geld und die Tür.">
      {!facts ? (error ? <ErrorText msg={error} /> : <Skeleton lines={6} />) : (
        <div ref={line} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Above order={id} data={facts.steps} />
          <Line label="Ablauf des Auftrags" asides={points.some((p) => p.aside.length > 0)} wide={adding != null}>
            <LineCap done>{`Auftrag, ${dayInText(order.created_at)}`}</LineCap>
            {points.map((p, i) => (
              <Stop key={p.key} order={order} facts={facts} p={p} before={points[i - 1]} passed={passed} items={itemsAt(p, facts, todo)}
                insert={insert(i)} form={form(i)} onDone={() => { from.current = p.key; }} />
            ))}
            <LineLink done={!ended && passed(points.at(-1))} lock={points.at(-1)?.lock}>{insert(points.length)}</LineLink>
            {form(points.length)}
            <LineCap done={ended || points.every(passed)}>{ended ? 'Storniert' : 'Fertig'}</LineCap>
          </Line>
        </div>
      )}
    </Card>
  );
}

/** **Ein offenes Formular bleibt, wo es ist**: wechselt der Geldpunkt mit «Als Nächstes», während jemand tippt (die Kundschaft sagt
 *  online zu), stünde es sonst neu und leer am nächsten Punkt. */
function useHeldForm(facts: OrderFacts | null): OrderFacts | null {
  const { open, given } = useMoneyForm();
  const typing = open?.at === 'bar';
  // Die Offerte der KI öffnet an der Offerte, auch wenn inzwischen anderes als Nächstes käme.
  const offer = given?.key === 'offer' && facts?.line.points.some((p) => p.key === 'offer');
  const money = offer ? 'offer' : facts?.line.money ?? null;
  const [held, setHeld] = useState(money);
  if ((!typing || !facts?.line.points.some((p) => p.key === held)) && held !== money) setHeld(money);
  const at = typing && !offer ? held : money;
  if (!facts || at === facts.line.money) return facts;
  return { ...facts, line: { ...facts.line, money: at } };
}

/** Ein Punkt mit dem Stück Linie davor. */
function Stop({ order, facts, p, before, passed, items, insert, form, onDone }: {
  /** Das «+» vor diesem Punkt, und sein offenes Formular. */
  insert: ReactNode; form: ReactNode;
  order: Order; facts: OrderFacts; p: Point; before: Point | undefined; passed: (p: Point | undefined) => boolean; items: TodoItem[]; onDone: () => void;
}) {
  const { line } = facts;
  return (
    <>
      <LineLink done={passed(before)} lock={before?.lock}>{insert}</LineLink>
      {form}{form && <LineLink />}
      <LinePoint point={p} start={line.lead === p.key} lead={line.lead === p.key} anchor={partOf(p, line.money)} todo={items}>
        {(open) => <Body order={order} facts={facts} p={p} open={open} onDone={onDone} />}
      </LinePoint>
    </>
  );
}

/** Die Aufgaben an diesem Punkt – sein rotes Zeichen, mit «Nehmen». */
function itemsAt(p: Point, { line }: OrderFacts, todo: Parameters<typeof sectionItems>[0]): TodoItem[] {
  return sectionItems(todo, partOf(p, line.money), ...(p.kind === 'out' ? ['versand'] : []));
}

/** Was in einem Punkt steckt – die bestehenden Bausteine des Auftrags. */
function Body({ order, facts, p, open, onDone }: { order: Order; facts: OrderFacts; p: Point; open: boolean; onDone: () => void }): ReactNode {
  const { steps, finish, money, line } = facts;
  const id = order.object_id;
  const dates = useOrderDates(id);
  const here = (d: OrderSteps['deviations'][number]) => placeOf(d, line.points) === p.key;
  if (p.kind === 'pieces') return <PiecesBody order={id} />;
  if (p.kind === 'out') return <><FinishBody order={id} data={finish} /><Deviations order={id} data={steps} here={here} fixed /></>;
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
  const told = useOrderShipping(order).data?.told;
  return (
    <>
      {told && <Quiet>{told}</Quiet>}
      {data.pieces.filter((p) => p.release_waits).map((p) => (
        <Quiet key={p.object_id}>
          Stück <ObjId value={p.object_id} part="sperre" />: Der Befund gilt nicht mehr, gesperrt ist es noch. {p.release_problem ?? 'Du kannst die Sperre am Stück aufheben.'}
        </Quiet>
      ))}
      <VersionProposal order={order} data={data} />
    </>
  );
}
