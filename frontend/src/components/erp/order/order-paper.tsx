'use client';

import { useState } from 'react';
import { orderName } from '@/lib/record-name';
import { offerMail, PAPER_WORDS, type InvoiceDraft } from '@/lib/mail-draft';
import { InfoHint } from '@/components/erp/hints';
import { useErpNav } from '@/components/erp/obj-id';
import { DayField, Field } from '@/components/form/field';
import { useOrderMoney } from './order-money';
import type { Order, OrderMoney } from '@/types';

/**
 * ►►► **Ein Papier aus dem Geld des Auftrags** – was Rechnung, Offerte, Anzahlungs- und Teilrechnung,
 * Gutschrift, Storno und Mahnung (E5a) teilen: die Mail an die Partei (`useOfferPaper`) und das Leistungsdatum an EINER Stelle
 * (`ServiceDate`). Gelesen von `order-money` und `order-offer`. ◄◄◄
 */

/** Leistungsdatum bzw. -zeitraum, wie der Dienst sie nimmt (ISO, leer = das Rechnungsdatum). */
export interface Service { service_from: string; service_to: string }
/** Bei einer Miete ist die Leistung ihr Zeitraum (R73) – so schlägt ihn jede Rechnung vor. */
export const servicePeriod = (order: Order): Service => ({ service_from: order.rent_from ?? '', service_to: order.rent_to ?? '' });
export const serviceBody = (s: Service) => ({ service_from: s.service_from || null, service_to: s.service_to || null });

/** **Der Text der Mail zu einem Papier** – Anrede und erster Satz kommen vom Server (`MoneyOut.mail`), in der Sprache des
 *  Belegs; die Person ändert ihn in der Eingabe. */
function mailText(mail: OrderMoney['mail'], lead: string | undefined, name: string, invoice: string): string {
  const text = (lead ?? '').replace('{name}', name).replace('{invoice}', invoice);
  return [mail?.hello, text].filter(Boolean).join('\n\n');
}

/** Was ein Papier ausser dem Auftrag trägt – Art, Leistung, gültig bis, Anteil (`lib/mail-draft`). */
type PaperMail = Omit<InvoiceDraft, 'order' | 'service_from' | 'service_to'> & Partial<Service> & {
  /** Der erste Satz, wenn der Server ihn sagt (Gutschrift, Storno, Mahnung). */
  lead?: string;
  /** Der Vorschlag, der mit dem Senden erledigt ist. */
  handgriff?: number;
};

/**
 * ►►► **Ein Papier stellen = eine Mail an die Partei, mit dem Papier darin** (Senden U20, E4). ◄◄◄
 * Rechnung, Offerte, Anzahlungs- oder Teilrechnung: es gibt keine zweite Maske – der Entwurf geht in
 * die Eingabe der Person (`lib/mail-draft`), dort heisst «Senden» dann «Freigeben und senden» – erst
 * damit bekommt das Papier seine Nummer. **Ohne E-Mail der Partei** (`MoneyOut.mail` leer) `undefined`: dann stellt man
 * es ohne Mail und druckt es.
 */
export function useOfferPaper(order: Order): ((paper?: PaperMail) => void) | undefined {
  const nav = useErpNav();
  const mail = useOrderMoney(order.object_id)?.mail;
  if (!mail) return undefined;
  return (p = {}) => {
    const party = order.party;
    const kind = p.paper ?? 'invoice';
    const name = orderName({ title: order.title ?? null, party }) ?? `Auftrag ${order.object_id}`;
    const { lead, handgriff, ...draft } = p;
    const invoice = draft.credit?.invoice ?? draft.replace?.invoice ?? draft.reminder ?? '';
    offerMail({
      // Der Betreff ist das Papier mit seiner Nummer – die setzt der Server beim Freigeben.
      person: party.object_id, to: [party], subject: draft.word ?? PAPER_WORDS[kind],
      body: mailText(mail, lead || mail.leads[kind], name, invoice),
      about: [], documents: [], handgriff, place: party.object_id,
      invoice: { ...draft, order: { object_id: order.object_id, name }, paper: kind,
        ...(kind === 'invoice' ? servicePeriod(order) : { service_from: '', service_to: '' }),
        ...(draft.service_from ? { service_from: draft.service_from, service_to: draft.service_to ?? '' } : {}) },
    });
    nav?.(party.object_id);
  };
}

/**
 * **«Quittung senden»** (E5 Runde 2, E4) – nach einer Vorauszahlung: die Eingabe der Partei mit der Quittung als
 * Dokument (derselbe Weg wie «Anfragen» an einem Dokument, `lib/mail-draft`); das Papier steht schon, es wird
 * nichts freigegeben.
 */
export function useSendReceipt(order: Order): ((receipt: number) => void) | undefined {
  const nav = useErpNav();
  const mail = useOrderMoney(order.object_id)?.receipt_mail;
  if (!mail) return undefined;      // ohne E-Mail: drucken und mitgeben
  return (receipt) => {
    const party = order.party;
    const name = orderName({ title: order.title ?? null, party }) ?? `Auftrag ${order.object_id}`;
    offerMail({
      person: party.object_id, to: [party], subject: `${mail.receipt} ${receipt}`,
      body: mailText(mail, mail.leads.receipt, name, ''),
      about: [], documents: [{ object_id: receipt, name: `Quittung ${receipt}` }],
    });
    nav?.(party.object_id);
  };
}

/**
 * **«Nachfragen»** zu einer Offerte, die seit zehn Tagen draussen ist (`offers[].ask`): die Eingabe der Partei als Anruf –
 * Betreff die Offerte, betrifft der Auftrag: so beendet der erste Kontakt die Aufgabe (`services/unsent.asks`). Mail oder
 * Erinnerung wählt man dort in der Leiste.
 */
export function useAskOffer(order: Order): (offer: number) => void {
  const nav = useErpNav();
  return (offer) => {
    const party = order.party;
    offerMail({
      person: party.object_id, mode: 'phone', to: [party], subject: `Offerte ${offer}`, body: '', documents: [],
      about: [{ object_id: order.object_id, name: orderName({ title: order.title ?? null, party }) ?? `Auftrag ${order.object_id}` }],
    });
    nav?.(party.object_id);
  };
}

/** **«Ihre Referenz»** – EINE Stelle für jede Rechnung: die Bestellnummer der Partei, vorbelegt aus der letzten Rechnung. */
export function ReferenceField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div style={{ maxWidth: 400 }}>
      <Field name="reference" label="Ihre Referenz (freiwillig)" value={value} onChange={onChange} maxLength={60}
        placeholder="Bestellnummer des Kunden" info="Steht als «Ihre Referenz» auf dieser Rechnung und nirgends sonst." />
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
export function ServiceDate({ service, setService }: { service: Service; setService: (s: Service) => void }) {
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
