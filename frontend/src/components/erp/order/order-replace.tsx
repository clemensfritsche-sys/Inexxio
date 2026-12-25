'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { refusalOf, useAction, type Refusal } from '@/lib/use-action';
import { PAPER_WORDS } from '@/lib/mail-draft';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { PaperButtons, PreviewSheet } from './order-offer';
import { ReferenceField, useOfferPaper } from './order-paper';
import type { IssuedInvoice, Order, OrderMoney as Money, ReplaceIn } from '@/types';

/**
 * ►►► **«Rechnung ersetzen»** – in einem Zug: die alte ganz gutschreiben und dieselbe Leistung mit der heutigen Anschrift neu
 * stellen. ◄◄◄ Oben stehen beide Anschriften nebeneinander (vom Server: die alte aus dem Papier, die neue aus dem Adressbuch);
 * wählen lässt sich nur, für wen sie ist, und «Ihre Referenz». Vorschau und Mail tragen beide Papiere.
 */
export function ReplaceForm({ order, money, inv, onDone }: { order: Order; money: Money; inv: IssuedInvoice; onDone: () => void }) {
  const qc = useQueryClient();
  const [business, setBusiness] = useState(order.business && !!order.firm);
  const [reference, setReference] = useState(money.reference ?? '');
  const [papers, setPapers] = useState<string[] | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht ersetzt.');
  const mail = useOfferPaper(order);
  const nr = order.object_id;
  const body: ReplaceIn = { invoice: inv.number, business: order.firm ? business : null, reference: reference.trim() || null };

  // Die Anschriften gleich beim Öffnen – und neu, wenn die Wahl wechselt; eine Abweisung (Steuercode) steht dann schon da.
  const chosen = body.business ?? null;
  const { data: seen, error: held } = useQuery({
    queryKey: qk.replacing(nr, inv.number, chosen), retry: false,
    queryFn: () => api.replacePreview(nr, { invoice: inv.number, business: chosen, reference: null }),
  });

  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht ersetzt.'));
  const ask = async () => { setRefusal(null); return run(() => api.replacePreview(nr, body), fail); };
  const look = async () => { const res = await ask(); if (res) setPapers(res.papers.map((p) => p.html)); };
  const send = async () => { const res = await ask(); if (res) mail?.({ paper: 'replace', replace: body, lead: res.lead }); };
  const issue = async () => {
    setRefusal(null);
    const res = await run(() => api.replaceInvoice(nr, body), fail);
    if (res) { qc.setQueryData(qk.orderMoney(nr), res.money); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0 4px' }}>
      {order.firm && (
        <div style={{ maxWidth: 400 }}>
          <Label>Die neue Rechnung geht an</Label>
          <Segmented value={business ? 'firm' : 'private'} onChange={(v) => { setRefusal(null); setBusiness(v === 'firm'); }}
            options={[{ value: 'firm', label: order.firm.name ?? 'die Firma' }, { value: 'private', label: 'Privat' }]} />
        </div>
      )}
      {seen && (
        <div style={{ display: 'grid', gap: 16, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))' }}>
          <Recipient title="Bisher" lines={seen.old_to} quiet />
          <Recipient title="Neu" lines={seen.new_to} />
        </div>
      )}
      <Quiet>
        Die neue Anschrift kommt von {order.party.name} <ObjId value={order.party.object_id} />. Stimmt sie noch nicht, ändere sie zuerst dort.
        Leistung, Preise und Steuer bleiben, bezahlt bleibt bezahlt.
      </Quiet>
      <Quiet>
        Preis, Menge, Steuersatz oder Kunde stimmt nicht? Dann nicht ersetzen: Zu viel verrechnet schreibst du mit «Gutschrift» gut.
        Für alles andere stornierst du den Auftrag und legst einen neuen an.
      </Quiet>
      <ReferenceField value={reference} onChange={setReference} />
      <PaperButtons word={PAPER_WORDS.replace} busy={busy || !seen} onBack={onDone} halt={seen?.halt}
        send="Ersetzen und senden" issue="Ohne Mail ersetzen" sure="Endgültig ersetzen – Nummern ziehen"
        onMail={mail && (() => void send())} onLook={() => void look()} onIssue={() => void issue()} />
      {(refusal || held) && <ErrorText msg={(refusal ?? refusalOf(held, 'Nicht ersetzt.'))!.msg} />}
      {papers !== null && <PreviewSheet word={PAPER_WORDS.replace} html={papers} onClose={() => setPapers(null)} />}
    </div>
  );
}

/** Eine Anschrift, wie sie auf dem Papier steht. */
function Recipient({ title, lines, quiet }: { title: string; lines: string[]; quiet?: boolean }) {
  return (
    <div>
      <Label>{title}</Label>
      <div style={{ fontSize: 13, lineHeight: '20px', color: quiet ? 'var(--fg-3)' : 'var(--fg-1)', overflowWrap: 'anywhere' }}>
        {lines.map((l, n) => <div key={n}>{l}</div>)}
      </div>
    </div>
  );
}
