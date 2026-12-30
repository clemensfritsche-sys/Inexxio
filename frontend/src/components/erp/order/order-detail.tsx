'use client';

import { Fragment, useContext, useRef, useState, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { IdCard, UserRound, Workflow } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { orderName } from '@/lib/record-name';
import { changesSince } from '@/lib/open-saves';
import { useAutosaveValue } from '@/lib/use-autosave';
import { day, dayInText, NOTHING } from '@/lib/when';
import { orderStatus } from '@/lib/record-status';
import { TEMPLATE_WORDS } from '@/lib/vocab';
import { jumpToPart } from '@/lib/jump';
import { orderBlocks, orderSections, type OrderSection } from '@/lib/order-sections';
import { TodoContext } from '@/lib/todo';
import { joined, WORDS } from '@/lib/words';
import { Card, DetailBody, DetailHeader, FoldPage, ReadField, RecordPane, TileRow, TileStack } from '@/components/erp/detail-frame';
import { IdentText } from '@/components/erp/ident-text';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { OrderPieces } from '@/components/erp/piece/order-pieces';
import { ObjId } from '@/components/erp/obj-id';
import { DayField, Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DetailSkeleton, Skeleton } from '@/components/erp/skeleton';
import { TodoTiles } from '@/components/erp/overview-ui';
import { ORDER_MONEY_PART, OrderMoney, OrderSpend, useOrderMoney } from './order-money';
import { Buyer } from './order-buyer';
import { OrderStepsCard, useOrderSteps } from './order-steps';
import { OrderFinishCard, useOrderFinish } from './order-finish';
import { OrderCosts } from './order-costs';
import { BelongsTo, OrderParts } from './order-parts';
import { OrderLoop } from './order-loop';
import { OrderOverview } from './order-overview';
import { useOfferPaper } from './order-paper';
import { openMoneyForm } from './order-form';
import type { Order, Todo } from '@/types';

/**
 * ►►► **Ein Auftrag** – einmal nach einer Vorlage-Fassung, für eine Person (Zielbild 7.3, E2). ◄◄◄
 * Der Datensatz ist eine Query; die Seite füllt sich einmal (Titel und Termine speichern
 * selbst). **Nie aus der Zeile des Feeds vorgefüllt**: die Liste ist dünn (ohne Firma, Schloss
 * von T2, `may_buyer`) – sonst stünde 60 s «Privat» und kein Schloss da (Chrome-Befund B19).
 */
export function OrderDetail({ objectId, isAdmin, todo }: {
  objectId: number; isAdmin: boolean; todo?: Todo | null;
}) {
  const query = useQuery({
    queryKey: qk.order(objectId),
    queryFn: ({ signal }) => api.order(objectId, { signal }),
    meta: { what: 'Auftrag' },
  });
  if (!query.data) {
    return query.error
      ? <div className="flex-1 flex items-center justify-center text-sm" style={{ color: 'var(--danger)' }}>{query.error.message}</div>
      : <DetailSkeleton tiles />;
  }
  return <OrderPage key={objectId} order={query.data} isAdmin={isAdmin} todo={todo} />;
}

/** Die Reihenfolge der Abschnitte und ob es Schritte gibt (`orderBlocks`). */
type OrderPlan = ReturnType<typeof orderSections> & { long: boolean };

interface OrderForm { title: string; not_before: string; due: string }
const mapUpdate = (v: OrderForm) => ({ title: v.title.trim() || null, not_before: v.not_before || null, due: v.due || null });

/** Die Seite: Kopf mit Türen, Terminen und dem einen roten Knopf, dann die Abschnitte – die Arbeit zuerst (`lib/order-sections`). */
function OrderPage({ order, isAdmin, todo }: { order: Order; isAdmin: boolean; todo?: Todo | null }) {
  const qc = useQueryClient();
  const id = order.object_id;
  const [form, setForm] = useState<OrderForm>({
    title: order.title ?? '', not_before: order.not_before ?? '', due: order.due ?? '',
  });
  const [save] = useState(() => changesSince(mapUpdate(form)));
  const { status, errorMsg } = useAutosaveValue(form, async (v) => {
    await save(mapUpdate(v), async (changed) => { qc.setQueryData(qk.order(id), await api.updateOrder(id, changed)); });
  });
  // Ein Mietmonat hat keine Stücke: das Gerät hängt am Mietvertrag.
  const month = Boolean(order.loop && order.rent_from);
  const set = (k: keyof OrderForm) => (val: string) => setForm((f) => ({ ...f, [k]: val }));
  const plan = useSectionPlan(order);
  const sections: Record<OrderSection, ReactNode> = {
    steps: <OrderStepsCard order={id} />,
    pieces: month ? null : <OrderPieces order={id} />,
    finish: <OrderFinishCard order={id} />,
    money: <OrderMoney order={order} />,
    spend: <OrderSpend order={order} />,
    costs: isAdmin ? <OrderCosts order={id} /> : null,
    parts: <OrderParts order={order} />,
    buyer: (
      <Card title="Kunde" icon={UserRound} jump info="Wer bestellt – immer eine Person; mit Firma: für die Firma oder privat."
        fold={{ line: joined([order.party.name, order.business ? order.firm?.name : null]) || 'Privat' }}>
        <Buyer order={order} />
      </Card>
    ),
    flow: <Flow order={order} />,
    loop: <OrderLoop order={order} />,
    data: (
      <Card title="Stammdaten" icon={IdCard} jump todo={{ part: 'termine', objectId: id }} fold={{ parts: ['termine'],
        line: joined([form.title.trim() || null, form.due ? `fertig bis ${dayInText(form.due)}` : null]) || 'Titel und Termine' }}>
        <div className="kt-grid2">
          <div style={{ gridColumn: '1 / -1' }}>
            <Field name="title" label="Titel" value={form.title} onChange={set('title')} maxLength={200}
              placeholder="Kran Halle 2 prüfen" />
          </div>
          <DayField name="not_before" label="Nicht vor" value={form.not_before} onChange={set('not_before')}
            info="Termin am Start: der Auftrag beginnt nicht vor diesem Tag." />
          <DayField name="due" label="Fertig bis" value={form.due} onChange={set('due')} min={form.not_before || undefined}
            info="Termin am Schluss. Ist er vorbei und der Auftrag nicht fertig, wird daraus eine Aufgabe." />
          <ReadField label="Gesellschaft" value={<ObjId value={order.company.object_id} label={order.company.name} />} />
          <BelongsTo order={order} />
        </div>
      </Card>
    ),
    history: <HistoryCard objectId={id} name={orderName({ title: form.title, party: order.party }) ?? undefined} />,
  };
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="order" title={orderName({ title: form.title, party: order.party })}
        placeholder="Ohne Titel" objectId={id} todo={todo}
        status={orderStatus(order) ?? undefined}
        actions={<Doors order={order} />}
        right={<>
          <SaveStatusIndicator status={status} errorMsg={errorMsg} />
          <MainButton order={order} />
        </>} />
      <RecordPane tiles>
        <DetailBody tiles>
          <Pinned objectId={id} />
          <FoldPage.Provider value={{ lead: (plan && TITLE[plan.lead]) ?? null, object: id }}>
            <OrderTiles order={order} isAdmin={isAdmin} plan={plan} sections={sections} />
          </FoldPage.Provider>
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/**
 * **Die Kacheln** – links der Überblick, rechts, was zu tun ist und die Arbeit samt Geld; unter dem Überblick, was sie kostet und
 * zu wem sie gehört (`orderBlocks`: dieselbe Reihenfolge wie der Plan); dann die Stammdaten, zuletzt der Verlauf.
 */
function OrderTiles({ order, isAdmin, plan, sections }: {
  order: Order; isAdmin: boolean; plan: OrderPlan | null; sections: Record<OrderSection, ReactNode>;
}) {
  const main = useMainStep(order);
  const todo = useContext(TodoContext).get(order.object_id)?.items ?? [];
  const head = <OrderOverview order={order} isAdmin={isAdmin} />;
  if (!plan) return <TileRow cols="5-7">{head}<Skeleton block={360} label="Auftrag wird geladen" /></TileRow>;
  const { main: work, side, below } = orderBlocks(plan.order, plan.long);
  const show = (keys: OrderSection[], pick?: OrderSection[]) => keys.filter((k) => !pick || pick.includes(k))
    .map((k) => <Fragment key={k}>{sections[k]}</Fragment>);
  return (
    <>
      <div className="erp-tilerow is-5-7 is-work">
        {head}
        <TileStack><TodoTiles items={todo} calm={!!main} />{show(work)}</TileStack>
        <TileStack>{show(side)}</TileStack>
      </div>
      <div className={`erp-tilerow is-free ${plan.long ? 'is-5-7' : 'is-6-6'}`}>
        <TileStack>{show(below, ['parts', 'buyer', 'flow'])}</TileStack>
        <TileStack>{show(below, ['loop', 'data'])}</TileStack>
      </div>
      {sections.history}
    </>
  );
}

/** Wie der Abschnitt heisst, der am Handy offen steht (`Card.title`). */
const TITLE: Partial<Record<OrderSection, string>> = { steps: 'Schritte', finish: 'Schluss', money: WORDS.voucher };

/**
 * **Die Reihenfolge – einmal bestimmt, beim Öffnen** (`lib/order-sections`). Solange Schritte und Schluss noch laden,
 * steht die graue Form da; danach ordnet kein Neuladen mehr um. Fällt eine der beiden Abfragen aus, gilt, was da ist.
 */
function useSectionPlan(order: Order): OrderPlan | null {
  const steps = useOrderSteps(order.object_id);
  const finish = useOrderFinish(order.object_id);
  const plan = useRef<OrderPlan | null>(null);
  if (!plan.current && !steps.isPending && !finish.isPending) {
    const any = !!steps.data?.steps.length;
    plan.current = { long: any, ...orderSections({
      steps: { any, finished: !!steps.data?.finished },
      finish: { applies: !!finish.data?.applies, open: !!finish.data?.units.some((u) => u.finish == null) },
      billed: order.billing !== 'none',
    }) };
  }
  return plan.current;
}

/** Nach welcher Fassung der Auftrag läuft und wie er verrechnet wird. */
function Flow({ order }: { order: Order }) {
  const billing = order.billing && order.billing in TEMPLATE_WORDS.billing
    ? TEMPLATE_WORDS.billing[order.billing as keyof typeof TEMPLATE_WORDS.billing] : null;
  return (
    <Card title="Ablauf" icon={Workflow} jump fold={{ line: <IdentText text={joined([order.version_nr, order.template.name, billing])} /> }}>
      <div className="kt-grid2">
        <ReadField label="Vorlage" value={<>
          <ObjId value={order.template.object_id} label={order.version_nr} />
          {order.template.name && <span style={{ marginLeft: 8 }}>{order.template.name}</span>}
        </>} />
        <ReadField label="Verrechnung" value={billing ?? NOTHING} />
        {order.device && <ReadField label="Ausgebaut aus" value={<ObjId value={order.device.object_id} label={order.device.name || undefined} />} />}
        {order.deadline && <ReadField label="Für die Frist aus" value={<ObjId value={order.deadline.object_id} label={order.deadline.name || undefined} />}
          autoHint="Solange dieser Auftrag läuft, ruht die Frist. Erledigt ist sie mit dem neuen Dokument." />}
      </div>
    </Card>
  );
}

/** Was der Hauptknopf je Stufe sagt (`MoneyOut.next`). */
const MAIN_WORD = {
  offer: 'Offerte stellen', accept: 'Zusage erfassen', deposit: 'Anzahlungsrechnung stellen', invoice: 'Rechnung stellen',
  cancel: 'Auftrag stornieren',
} as const;

/** Die Stufe des Geldes, die jetzt geht – ohne sie steht kein Hauptknopf da, und die erste Aufgabe trägt den roten.
 *  Sind zuerst die Stücke anzulegen, ist die Rechnung nicht das Nächste (im Abschnitt «Geld» geht sie). */
function useMainStep(order: Order): keyof typeof MAIN_WORD | null {
  const money = useOrderMoney(order.object_id);
  const making = !!useOrderSteps(order.object_id).data?.may_make;
  const next = money?.next;
  if (!money || !next || !(next in MAIN_WORD) || (next === 'invoice' && (order.billing === 'none' || making))) return null;
  const key = next as keyof typeof MAIN_WORD;
  const may = { invoice: money.may_issue, offer: money.may_offer, deposit: money.may_deposit, cancel: money.may_cancel, accept: money.may_accept };
  return may[key] ? key : null;
}

/**
 * **Der eine Hauptknopf** (Zielbild 7.1 Nr. 4, R44) – nach der Stufe des Geldes (`next`): «Offerte
 * stellen» · «Zusage erfassen» · «Anzahlungsrechnung stellen» · «Rechnung stellen» (nie bei der
 * Verrechnung «Keine Rechnung», T7). Die Rechnung und die Anzahlung (mit der Anzahlung der Offerte) öffnen gleich die
 * Mail an die Partei; sonst führt er zum Abschnitt «Geld» und öffnet dort unter «Als Nächstes» sein Formular. Geht die
 * Stufe noch nicht, steht er nicht da – ein roter Knopf, der nichts tut, gibt es nicht; den Satz sagt «Als Nächstes».
 */
function MainButton({ order }: { order: Order }) {
  const money = useOrderMoney(order.object_id);
  const offer = useOfferPaper(order);
  const key = useMainStep(order);
  if (!money || !key) return null;
  // Ohne E-Mail der Partei öffnet er das Formular: dort stellt man das Papier ohne Mail.
  const direct = !offer ? null : key === 'invoice' ? (money.may_issue ? () => offer() : null)
    : key === 'deposit' && money.may_deposit && (money.deposit_percent != null || money.deposit_amount != null)
      ? () => offer({ paper: 'deposit', percent: money.deposit_percent ?? null, amount: money.deposit_amount ?? null }) : null;
  return (
    <button type="button" className="erp-actbtn erp-actbtn-main" style={{ height: 34 }}
      data-tip={direct ? 'Eine Mail an die Partei – mit «Freigeben und senden» bekommt das Papier seine Nummer' : undefined}
      onClick={() => {
        if (direct) return direct();
        // Er springt in den Abschnitt «Geld» und öffnet dort das Formular seiner Stufe.
        jumpToPart(ORDER_MONEY_PART);
        openMoneyForm(key);
      }}>
      {MAIN_WORD[key]}
    </button>
  );
}

/** **Die Türen im Kopf** – für wen und nach welcher Fassung, dazu die gesetzten Termine; ein Klick öffnet (Zielbild 7.3 Nr. 1). */
function Doors({ order }: { order: Order }) {
  const quiet: React.CSSProperties = { fontSize: 13, color: 'var(--fg-3)' };
  return (
    <>
      <span style={quiet}>für</span>
      <ObjId value={order.party.object_id} label={order.party.name || undefined} />
      <span style={quiet}>nach</span>
      <ObjId value={order.template.object_id} label={order.version_nr} />
      {order.due && <span style={quiet} data-tip={day(order.due)}>fertig bis {dayInText(order.due)}</span>}
      {order.not_before && <span style={quiet} data-tip={day(order.not_before)}>nicht vor {dayInText(order.not_before)}</span>}
    </>
  );
}
