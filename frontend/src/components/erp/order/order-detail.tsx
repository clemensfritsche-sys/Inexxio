'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { orderName } from '@/lib/record-name';
import { useAutosaveValue } from '@/lib/use-autosave';
import { day, NOTHING, when } from '@/lib/when';
import { TONE } from '@/lib/status-tone';
import { TEMPLATE_WORDS } from '@/lib/vocab';
import { Card, DetailBody, DetailHeader, ReadField, RecordPane, TodoAt, jumpToPart } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { OrderPieces } from '@/components/erp/piece/order-pieces';
import { ObjId } from '@/components/erp/obj-id';
import { DayField, Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { GateLock } from '@/components/erp/gate-lock';
import { ORDER_MONEY_PART, OrderMoney, OrderSpend, useOrderMoney } from './order-money';
import { Buyer } from './order-buyer';
import { OrderStepsCard } from './order-steps';
import { OrderFinishCard } from './order-finish';
import { OrderCosts } from './order-costs';
import { BelongsTo, OrderParts } from './order-parts';
import { OrderLoop } from './order-loop';
import { useOfferPaper } from './order-paper';
import { openMoneyForm } from './order-form';
import type { Order } from '@/types';

/**
 * ►►► **Ein Auftrag** – einmal nach einer Vorlage-Fassung, für eine Person (Zielbild 7.3, E2). ◄◄◄
 * Der Datensatz ist eine Query; die Seite füllt sich einmal (Titel und Termine speichern
 * selbst). **Nie aus der Zeile des Feeds vorgefüllt**: die Liste ist dünn (ohne Firma, Schloss
 * von T2, `may_buyer`) – sonst stünde 60 s «Privat» und kein Schloss da (Chrome-Befund B19).
 */
export function OrderDetail({ objectId, isAdmin, onBack }: { objectId: number; isAdmin: boolean; onBack: () => void }) {
  const query = useQuery({
    queryKey: qk.order(objectId),
    queryFn: ({ signal }) => api.order(objectId, { signal }),
    meta: { what: 'Auftrag' },
  });
  if (!query.data) {
    return query.error
      ? <div className="flex-1 flex items-center justify-center text-sm" style={{ color: 'var(--danger)' }}>{query.error.message}</div>
      : <DetailSkeleton />;
  }
  return <OrderPage key={objectId} order={query.data} isAdmin={isAdmin} onBack={onBack} />;
}

interface OrderForm { title: string; not_before: string; due: string }

/** Die Seite: Kopf mit Türen und dem einen roten Knopf, Zahlen, Ablauf, Geld, Stammdaten, Verlauf. */
function OrderPage({ order, isAdmin, onBack }: { order: Order; isAdmin: boolean; onBack: () => void }) {
  const qc = useQueryClient();
  const id = order.object_id;
  const [form, setForm] = useState<OrderForm>({
    title: order.title ?? '', not_before: order.not_before ?? '', due: order.due ?? '',
  });
  const { status, errorMsg } = useAutosaveValue(form, async (v) => {
    qc.setQueryData(qk.order(id), await api.updateOrder(id, {
      title: v.title.trim() || null,
      not_before: v.not_before || null, due: v.due || null,
    }));
  });
  // Ein Mietmonat hat keine Stücke: das Gerät hängt am Mietvertrag.
  const month = Boolean(order.loop && order.rent_from);
  const set = (k: keyof OrderForm) => (val: string) => setForm((f) => ({ ...f, [k]: val }));
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="order" title={orderName({ title: form.title, party: order.party })}
        placeholder="Ohne Titel" objectId={id} onBack={onBack}
        status={order.closed ? { label: 'Abgeschlossen', ...TONE.closed } : undefined}
        actions={<Doors order={order} />}
        right={<>
          <SaveStatusIndicator status={status} errorMsg={errorMsg} />
          <MainButton order={order} />
        </>} />
      <RecordPane>
        <DetailBody>
          {order.lock && <GateLock sentence={order.lock} />}
          <Figures order={order} />
          <Card title="Ablauf" jump>
            <div className="kt-grid2">
              <ReadField label="Vorlage" value={<>
                <ObjId value={order.template.object_id} label={order.version_nr} />
                {order.template.name && <span style={{ marginLeft: 8 }}>{order.template.name}</span>}
              </>} />
              <ReadField label="Verrechnung" value={order.billing && order.billing in TEMPLATE_WORDS.billing
                ? TEMPLATE_WORDS.billing[order.billing as keyof typeof TEMPLATE_WORDS.billing] : NOTHING} />
              {order.device && <ReadField label="Ausgebaut aus" value={<ObjId value={order.device.object_id} mono={false} label={order.device.name || undefined} />} />}
              {order.deadline && <ReadField label="Für die Frist aus" value={<ObjId value={order.deadline.object_id} mono={false} label={order.deadline.name || undefined} />}
                autoHint="Solange dieser Auftrag läuft, ruht die Frist. Erledigt ist sie mit dem neuen Dokument." />}
            </div>
          </Card>
          <Card title="Kunde" jump info="Wer bestellt – immer eine Person; mit Firma: für die Firma oder privat.">
            <Buyer order={order} />
          </Card>
          {!month && <OrderPieces order={id} />}
          <OrderStepsCard order={id} />
          <OrderFinishCard order={id} />
          <OrderLoop order={order} />
          <OrderMoney order={order} />
          <OrderSpend order={order} />
          {isAdmin && <OrderCosts order={id} />}
          <OrderParts order={order} />
          <Card title="Stammdaten" jump>
            <div className="kt-grid2">
              <Field name="title" label="Titel" value={form.title} onChange={set('title')} maxLength={200}
                placeholder="Kran Halle 2 prüfen" />
              <DayField name="not_before" label="Nicht vor" value={form.not_before} onChange={set('not_before')}
                info="Termin am Start: der Auftrag beginnt nicht vor diesem Tag." />
              <TodoAt part="termine" objectId={id}>
                <DayField name="due" label="Fertig bis" value={form.due} onChange={set('due')} min={form.not_before || undefined}
                  info="Termin am Schluss. Ist er vorbei und der Auftrag nicht fertig, wird daraus eine Aufgabe." />
              </TodoAt>
              <ReadField label="Gesellschaft" value={<ObjId value={order.company.object_id} mono={false} label={order.company.name} />} />
              <BelongsTo order={order} />
            </div>
          </Card>
          <HistoryCard objectId={id} />
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/** Was der Hauptknopf je Stufe sagt (`MoneyOut.next`). */
const MAIN_WORD = {
  offer: 'Offerte stellen', accept: 'Zusage erfassen', deposit: 'Anzahlungsrechnung stellen', invoice: 'Rechnung stellen',
} as const;

/**
 * **Der eine Hauptknopf** (Zielbild 7.1 Nr. 4, R44) – nach der Stufe des Geldes (`next`): «Offerte
 * stellen» · «Zusage erfassen» · «Anzahlungsrechnung stellen» · «Rechnung stellen» (nie bei der
 * Verrechnung «Keine Rechnung», T7). Die Rechnung und die Anzahlung (mit der Anzahlung der Offerte) öffnen gleich die
 * Mail an die Partei; sonst – und wenn es noch nicht geht – führt er zum Abschnitt «Geld» und öffnet
 * dort unter «Als Nächstes» sein Formular bzw. zeigt das Schloss mit dem Satz (der Satz auch hier im Hover).
 */
function MainButton({ order }: { order: Order }) {
  const money = useOrderMoney(order.object_id);
  const offer = useOfferPaper(order);
  const next = money?.next;
  if (!money || !next || !(next in MAIN_WORD)) return null;
  if (next === 'invoice' && order.billing === 'none') return null;
  const key = next as keyof typeof MAIN_WORD;
  const direct = key === 'invoice' ? (money.may_issue ? () => offer() : null)
    : key === 'deposit' && money.may_deposit && (money.deposit_percent != null || money.deposit_amount != null)
      ? () => offer({ paper: 'deposit', percent: money.deposit_percent ?? null, amount: money.deposit_amount ?? null }) : null;
  const why = key === 'invoice' ? money.why : key === 'offer' ? money.why_offer
    : key === 'deposit' ? money.why_deposit : money.why_accept;
  const may = key === 'invoice' ? money.may_issue : key === 'offer' ? money.may_offer
    : key === 'deposit' ? money.may_deposit : money.may_accept;
  return (
    <button type="button" className="erp-actbtn erp-actbtn-main" style={{ height: 34 }}
      data-tip={direct ? 'Eine Mail an die Partei – mit «Freigeben und senden» bekommt das Papier seine Nummer'
        : !may ? why ?? undefined : undefined}
      onClick={() => {
        if (direct) return direct();
        // Er springt in den Abschnitt «Geld» und öffnet dort das Formular seiner Stufe (geht es noch nicht: das Schloss).
        jumpToPart(ORDER_MONEY_PART);
        if (may) openMoneyForm(key);
      }}>
      {MAIN_WORD[key]}
    </button>
  );
}

/** **Die Türen im Kopf** – für wen und nach welcher Fassung; ein Klick öffnet (Zielbild 7.3 Nr. 1). */
function Doors({ order }: { order: Order }) {
  const quiet: React.CSSProperties = { fontSize: 13, color: 'var(--fg-3)' };
  return (
    <>
      <span style={quiet}>für</span>
      <ObjId value={order.party.object_id} mono={false} label={order.party.name || undefined} />
      <span style={quiet}>nach</span>
      <ObjId value={order.template.object_id} label={order.version_nr} />
    </>
  );
}

/** **Höchstens vier Zahlen** (Zielbild 7.3 Nr. 3) – heute die Termine, nur wenn sie gesetzt sind. */
function Figures({ order }: { order: Order }) {
  const items = [
    order.due && { label: 'Fertig bis', value: when(order.due), tip: day(order.due) },
    order.not_before && { label: 'Nicht vor', value: when(order.not_before), tip: day(order.not_before) },
  ].filter((x): x is { label: string; value: string; tip: string } => !!x).slice(0, 4);
  if (!items.length) return null;
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', gap: 16 }}>
      {items.map((f) => (
        <div key={f.label} data-tip={f.tip}>
          <div className="ix-micro is-quiet">{f.label}</div>
          <div className="ix-tnum" style={{ font: '700 24px/1.2 var(--font-display)', color: 'var(--fg-1)', marginTop: 4 }}>{f.value}</div>
        </div>
      ))}
    </div>
  );
}
