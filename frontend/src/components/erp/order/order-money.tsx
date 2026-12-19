'use client';

import { useState } from 'react';
import { Eye, Send } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { orderName } from '@/lib/record-name';
import { useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { offerMail } from '@/lib/mail-draft';
import { day } from '@/lib/when';
import { GREETING, ZERO_REASONS, lookup } from '@/lib/vocab';
import { WORDS } from '@/lib/words';
import { Card } from '@/components/erp/detail-frame';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Sheet } from '@/components/erp/document-draft';
import { Paper } from '@/components/beleg/paper';
import { DayField, Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { LineEditor, NewLine } from './order-lines';
import { MoneyActions, MoneyBalance, MoneyEvents } from './order-payments';
import type { Order, OrderMoney as Money } from '@/types';

/** **Das Sprungziel des Abschnitts «Geld»** (`data-todo`). */
export const ORDER_MONEY_PART = 'geld';

/** Der Abschnitt «Geld» eines Auftrags als Query – derselbe Schlüssel für Abschnitt und Hauptknopf. */
export function useOrderMoney(order: number) {
  return useQuery({
    queryKey: qk.orderMoney(order),
    queryFn: ({ signal }) => api.orderMoney(order, { signal }),
    meta: { what: WORDS.voucher },
  }).data;
}

/** Leistungsdatum bzw. -zeitraum, wie der Dienst sie nimmt (ISO, leer = das Rechnungsdatum). */
interface Service { service_from: string; service_to: string }
const serviceBody = (s: Service) => ({ service_from: s.service_from || null, service_to: s.service_to || null });

/**
 * ►►► **«Rechnung stellen» = eine Mail an die Partei, mit der Rechnung darin** (Senden U20). ◄◄◄ Es
 * gibt keine zweite Maske: der Entwurf geht in die Eingabe der Person (`lib/mail-draft`), dort heisst
 * «Senden» dann «Freigeben und senden» – erst damit bekommt die Rechnung ihre Nummer.
 */
export function useOfferInvoice(order: Order): (service?: Service) => void {
  const nav = useErpNav();
  return (service) => {
    const party = order.party;
    const name = orderName({ title: order.title ?? null, party }) ?? `Auftrag ${order.object_id}`;
    offerMail({
      person: party.object_id, to: [party], subject: `Rechnung · ${name}`,
      body: `${GREETING} ${party.name}\n\nGerne stelle ich Ihnen unsere Rechnung zu «${name}». Herzlichen Dank für Ihren Auftrag.`,
      about: [], documents: [],
      invoice: { order: { object_id: order.object_id, name }, service_from: service?.service_from ?? '', service_to: service?.service_to ?? '' },
    });
    nav?.(party.object_id);
  };
}

/**
 * ►►► **Der Abschnitt «Geld» am Auftrag** (Zielbild 7.1 Nr. 6, E2). ◄◄◄ Positionen (Leistung oder
 * Ware, Auto-Save), Summen je Steuersatz und Total, die gestellte Rechnung mit ihrem Papier – und
 * «Rechnung stellen» oder das Schloss mit dem Satz des Servers (`why`, R84). Oben Saldo, Geldereignisse
 * und die Handlungen am Geld (E3, `order-payments`). Nach der Rechnung lassen
 * sich die Positionen nicht mehr ändern (`may_edit`).
 */
export function OrderMoney({ order }: { order: Order }) {
  const money = useOrderMoney(order.object_id);
  return (
    <Card title={WORDS.voucher} jump anchor={ORDER_MONEY_PART}>
      {!money ? <Skeleton lines={4} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <MoneyBalance money={money} />
          {money.events?.length ? <MoneyEvents order={order} money={money} /> : <Issued money={money} />}
          <MoneyActions order={order} money={money} />
          <div>
            {money.may_edit
              ? money.lines.map((l) => <LineEditor key={l.id} order={order.object_id} line={l} money={money} />)
              : money.lines.map((l) => (
                <LedgerRow key={l.id} ident={`${l.pos} · ${l.text}`}
                  meta={`${l.quantity}${l.unit ? ` ${l.unit}` : ''} × ${l.price} · ${l.tax_word}${
                    l.zero_reason ? ` · ${lookup(ZERO_REASONS, l.zero_reason) ?? l.zero_reason}` : ''}`}
                  amount={<Amount value={l.net} currency={money.currency} />} />
              ))}
            {money.may_edit && <NewLine order={order.object_id} money={money} />}
          </div>
          <Totals money={money} />
          {money.may_edit && <Terms order={order.object_id} money={money} />}
          {!money.invoices.length && <Issue order={order} money={money} />}
        </div>
      )}
    </Card>
  );
}

/** **Die gestellten Rechnungen** – Nummer, Papier (ein Klick öffnet das Dokument), Datum, Betrag. */
function Issued({ money }: { money: Money }) {
  if (!money.invoices.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {money.invoices.map((i) => (
        <LedgerRow key={i.journal_no} tip={`Journal ${i.journal_no}`}
          ident={<>Rechnung {i.number} · <ObjId value={i.document_object_id} label="Papier" mono={false} /></>}
          date={day(i.doc_date)} amount={<Amount value={i.gross} currency={money.currency} />} />
      ))}
    </div>
  );
}

/** **Summen je Steuersatz und das Total** – gerechnet vom Server, hier nur gezeigt. */
function Totals({ money }: { money: Money }) {
  if (!money.lines.length) return <Quiet>Noch keine Position.</Quiet>;
  const cur = money.currency;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      {money.split.map((s) => (
        <LedgerRow key={s.code} ident={`${s.word} ${Number(s.rate)} %`} tip={s.note ?? undefined}
          meta={<>netto <Amount value={s.net} currency={cur} size={11.5} weight={400} /></>}
          amount={<Amount value={s.tax} currency={cur} />} />
      ))}
      <LedgerRow ident="Netto" amount={<Amount value={money.net} currency={cur} />} />
      <LedgerRow ident="MWST" amount={<Amount value={money.tax} currency={cur} />} />
      <div style={{ borderTop: '1px solid var(--border-2)', paddingTop: 6 }}>
        <LedgerRow ident={<strong>Total</strong>} amount={<Amount value={money.gross} currency={cur} size={15} weight={700} />} />
      </div>
    </div>
  );
}

/** **Die Zahlungsfrist** – speichert selbst (`PATCH …/money`). */
function Terms({ order, money }: { order: number; money: Money }) {
  const qc = useQueryClient();
  const [days, setDays] = useState(String(money.due_days));
  const { status, errorMsg } = useAutosaveValue(days, async (v) => {
    if (v.trim() === '') return;
    qc.setQueryData(qk.orderMoney(order), await api.setOrderTerms(order, { due_days: Number(v) }));
  });
  return (
    <div style={{ maxWidth: 240 }}>
      <Field name="due_days" label="Zahlungsfrist (Tage)" value={days} onChange={setDays} decimals={0}
        info="Ab Rechnungsdatum; 0 = sofort." aside={<SaveStatusIndicator status={status} errorMsg={errorMsg} />} />
    </div>
  );
}

/** Warum das Leistungsdatum gefragt ist – und warum es nicht die Termine des Auftrags sind. */
const SERVICE_WHY = 'Jede Rechnung nennt Datum oder Zeitraum der Leistung (MWSTG Art. 26). Ohne Angabe ist es '
  + 'das Rechnungsdatum. Das ist etwas anderes als die Termine des Auftrags («nicht vor», «fertig bis») – '
  + 'die sind Planung.';

/**
 * **Das Leistungsdatum – EINE Stelle** (Inhaber 19.12.2026): leise «am Rechnungsdatum»; erst «Anderes
 * Datum oder Zeitraum» zeigt die zwei Tage. Die Mail übernimmt die Wahl nur als Text (`lib/mail-draft`).
 */
function ServiceDate({ service, setService }: { service: Service; setService: (s: Service) => void }) {
  const [open, setOpen] = useState(Boolean(service.service_from || service.service_to));
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', maxWidth: 400 } as const;
  if (!open) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-3)' }}>
        <span>Leistung: am Rechnungsdatum</span>
        <InfoHint text={SERVICE_WHY} />
        <button type="button" onClick={() => setOpen(true)}
          style={{ border: 0, background: 'none', padding: 0, cursor: 'pointer', fontSize: 12, color: 'var(--accent)' }}>
          Anderes Datum oder Zeitraum
        </button>
      </div>
    );
  }
  return (
    <div style={grid}>
      <DayField name="service_from" label="Leistung am / ab" value={service.service_from}
        onChange={(v) => setService({ ...service, service_from: v })} info={SERVICE_WHY} />
      <DayField name="service_to" label="bis" value={service.service_to} min={service.service_from || undefined}
        onChange={(v) => setService({ ...service, service_to: v })} info="Nur für einen Leistungszeitraum." />
    </div>
  );
}

/**
 * **Rechnung stellen** – Leistungsdatum oder Zeitraum, «Vorschau» (das Papier ohne Nummer), «Rechnung
 * stellen» (die Mail an die Partei, «Freigeben und senden») und – ohne Mail – «Ohne Mail stellen».
 * Geht es nicht, steht nur das Schloss mit dem Satz des Servers.
 */
function Issue({ order, money }: { order: Order; money: Money }) {
  const [service, setService] = useState<Service>({ service_from: '', service_to: '' });
  const [paper, setPaper] = useState<string | null>(null);
  const [sure, setSure] = useState(false);
  const { busy, error, run } = useAction('Nicht gestellt.');
  const offer = useOfferInvoice(order);
  if (!money.may_issue) return <GateLock sentence={money.why ?? ''} />;
  const look = async () => {
    const res = await run(() => api.invoicePreview(order.object_id, serviceBody(service)));
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    // Die Antwort lädt den Auftrag nach (`feed.TOUCHES`): danach steht die Rechnung da.
    await run(() => api.issueInvoice(order.object_id, serviceBody(service)));
    setSure(false);
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <ServiceDate service={service} setService={setService} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <button type="button" className="erp-actbtn erp-actbtn-main" onClick={() => offer(service)}
          data-tip="Eine Mail an die Partei – mit «Freigeben und senden» bekommt die Rechnung ihre Nummer">
          <Send size={14} /> Rechnung stellen</button>
        <button type="button" className="erp-actbtn" disabled={busy} onClick={() => void look()}
          data-tip="Das Papier, wie es freigegeben würde – ohne Nummer"><Eye size={14} /> Vorschau</button>
        {!sure
          ? <button type="button" className="erp-actbtn" onClick={() => setSure(true)}
              data-tip="Nummer, Papier und Buchung – ohne Mail; endgültig">Ohne Mail stellen</button>
          : <button type="button" className="erp-actbtn" disabled={busy} onClick={() => void issue()}
              style={{ color: 'var(--danger)' }}>Endgültig stellen – Nummer ziehen</button>}
      </div>
      {error && <ErrorText msg={error} />}
      {paper !== null && (
        <Sheet label="Vorschau der Rechnung" onClose={() => setPaper(null)}>
          <div style={{ flex: 1, overflow: 'auto' }}><Paper html={paper} label="Vorschau der Rechnung" printable={false} /></div>
        </Sheet>
      )}
    </div>
  );
}
