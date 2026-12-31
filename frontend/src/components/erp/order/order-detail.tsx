'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Clock, IdCard, UserRound } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { orderName } from '@/lib/record-name';
import { changesSince } from '@/lib/open-saves';
import { useAutosaveValue } from '@/lib/use-autosave';
import { dayInText, NOTHING } from '@/lib/when';
import { orderStatus } from '@/lib/record-status';
import { TEMPLATE_WORDS } from '@/lib/vocab';
import { jumpToPart } from '@/lib/jump';
import { isRentMonth } from '@/lib/order-line';
import { joined } from '@/lib/words';
import { Card, DetailBody, DetailHeader, FoldPage, ReadField, RecordPane } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { OrderPieces } from '@/components/erp/piece/order-pieces';
import { ObjId } from '@/components/erp/obj-id';
import { DayField, Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { hm } from '@/components/erp/time/time-ui';
import { ORDER_MONEY_PART, OrderMoney, OrderSpend, useOrderMoney } from './order-money';
import { Buyer } from './order-buyer';
import { useOrderSteps } from './order-steps';
import { OrderLine, useOrderLine } from './order-line';
import { OrderCosts } from './order-costs';
import { BelongsTo, OrderParts } from './order-parts';
import { OrderLoop } from './order-loop';
import { OrderOverview } from './order-overview';
import { useOfferPaper } from './order-paper';
import { MoneyFormHost, openMoneyForm } from './order-form';
import type { Order, OrderSteps, Todo } from '@/types';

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

interface OrderForm { title: string; not_before: string; due: string }
const mapUpdate = (v: OrderForm) => ({ title: v.title.trim() || null, not_before: v.not_before || null, due: v.due || null });

/** Die Seite: der Kopf mit dem einen roten Knopf, um was es geht, die Linie – und darunter zugeklappt, was man nachschlägt. */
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
  const set = (k: keyof OrderForm) => (val: string) => setForm((f) => ({ ...f, [k]: val }));
  const { facts, error } = useOrderLine(order);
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
          <FoldPage.Provider value={{ lead: null, object: id }}>
            <OrderOverview order={order} facts={facts} />
            <MoneyFormHost order={id}>
              <OrderLine order={order} facts={facts} error={error} />
              <div className="erp-folds">
                {facts && !facts.line.money && <OrderMoney order={order} money={facts.money} />}
                {facts && !isRentMonth(order) && !facts.line.points.some((p) => p.kind === 'pieces') && <OrderPieces order={id} />}
                <OrderSpend order={order} />
                {isAdmin && <OrderCosts order={id} />}
                {facts && facts.steps.hours.length > 0 && <OrderHours data={facts.steps} />}
                <OrderParts order={order} />
                <Card title="Kunde" icon={UserRound} jump info="Wer bestellt – immer eine Person; mit Firma: für die Firma oder privat."
                  fold={{ line: joined([order.party.name, order.business ? order.firm?.name : null]) || 'Privat' }}>
                  <Buyer order={order} />
                </Card>
                <OrderLoop order={order} />
                <Master order={order} form={form} set={set} />
                <HistoryCard objectId={id} name={orderName({ title: form.title, party: order.party }) ?? undefined} />
              </div>
            </MoneyFormHost>
          </FoldPage.Provider>
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/** Titel und Termine, die Vorlage, nach der er läuft, und wozu er gehört. */
function Master({ order, form, set }: { order: Order; form: OrderForm; set: (k: keyof OrderForm) => (v: string) => void }) {
  const billing = order.billing && order.billing in TEMPLATE_WORDS.billing
    ? TEMPLATE_WORDS.billing[order.billing as keyof typeof TEMPLATE_WORDS.billing] : null;
  return (
    <Card title="Stammdaten" icon={IdCard} jump todo={{ part: 'termine', objectId: order.object_id }} fold={{ parts: ['termine'],
      line: joined([form.due ? `fertig bis ${dayInText(form.due)}` : null]) || 'Titel, Termine, Vorlage' }}>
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

/** Stunden je Person an diesem Auftrag – aus «Nehmen» und den Stempeln abgeleitet. */
function OrderHours({ data }: { data: OrderSteps }) {
  return (
    <Card title="Stunden" icon={Clock} jump info="Gestempelte Zeit, während die Person eine Aufgabe dieses Auftrags hatte."
      fold={{ line: `${hm(data.hours.reduce((n, h) => n + h.minutes, 0))} h` }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxWidth: 480 }}>
        {data.hours.map((h) => (
          <div key={h.person} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 14 }}>
            <span>{h.name}</span><span className="ix-tnum">{hm(h.minutes)}</span>
          </div>
        ))}
      </div>
    </Card>
  );
}

/** Was der Hauptknopf je Stufe sagt (`MoneyOut.next`). */
const MAIN_WORD = {
  offer: 'Offerte stellen', accept: 'Zusage erfassen', deposit: 'Anzahlungsrechnung stellen', invoice: 'Rechnung stellen',
  cancel: 'Auftrag stornieren',
} as const;

/** Die Stufe des Geldes, die jetzt geht – ohne sie steht kein Hauptknopf da.
 *  Sind zuerst die Stücke anzulegen, ist die Rechnung nicht das Nächste (an ihrem Punkt geht sie). */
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
 * Mail an die Partei; sonst führt er zum Geldpunkt der Linie und öffnet dort unter «Als Nächstes» sein Formular. Geht die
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
        // Er springt an den Geldpunkt der Linie und öffnet dort das Formular seiner Stufe.
        jumpToPart(ORDER_MONEY_PART);
        openMoneyForm(key);
      }}>
      {MAIN_WORD[key]}
    </button>
  );
}

/** **Die Tür im Kopf** – nach welcher Fassung er läuft; für wen und bis wann steht gleich darunter. */
function Doors({ order }: { order: Order }) {
  return (
    <>
      <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>nach</span>
      <ObjId value={order.template.object_id} label={order.version_nr} />
    </>
  );
}
