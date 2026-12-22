'use client';

import { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day as dayText } from '@/lib/when';
import type { BankView, Takeover } from '@/types';
import { ErrorText } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { findDocuments } from '@/components/erp/document-field';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';

type Doc = { object_id: number; name: string };
const PARTS = [
  ['assets', 'Maschinen, Fahrzeuge, Einrichtung', 'Mit ihrem Wert am Tag der Übergabe.'],
  ['goods', 'Material und Waren', 'Gezählt und bewertet am Tag der Übergabe.'],
  ['claims', 'Übernommene Guthaben', 'Zum Beispiel offene Rechnungen an Kunden, die ihr übernehmt.'],
  ['goodwill', 'Goodwill (Kunden, Name)', 'Was vom Preis übrig bleibt.'],
  ['debts', 'Übernommene Schulden', 'Ohne Minus eingeben. Sie gehen vom Preis ab.'],
] as const;
type Part = typeof PARTS[number][0];

/**
 * ►► **Der Kauf des Betriebs** (Buchhaltung 2b) – einmal je Gesellschaft: Preis, Aufteilung, Vertrag. ◄◄ Was davon bezahlt ist, sagen
 * die Bankzeilen «Kaufpreis des Betriebs»; der Rest steht oben als «noch offen». Zurücknehmen mit Grund.
 */
export function TakeoverPart({ company, takeover }: { company: number; takeover: Takeover | null }) {
  const [open, setOpen] = useState(false);
  if (takeover) return <Shown company={company} t={takeover} open={open} onToggle={() => setOpen(!open)} />;
  return open
    ? <Form company={company} onDone={() => setOpen(false)} />
    : <div><button type="button" className="erp-linkbtn" onClick={() => setOpen(true)}
        data-tip="Preis, Aufteilung und Vertrag, wenn die Gesellschaft einen Betrieb übernommen hat">Kauf eines Betriebs erfassen</button></div>;
}

function Shown({ company, t, open, onToggle }: { company: number; t: Takeover; open: boolean; onToggle: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht zurückgenommen.');
  const Icon = open ? ChevronDown : ChevronRight;
  const go = async () => {
    const got = await run(() => api.undoTakeover(company, (reason ?? '').trim()));
    if (got) qc.setQueryData<BankView>(qk.companyBank(company), got);
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <button type="button" aria-expanded={open} onClick={onToggle}
        style={{ background: 'none', border: 'none', padding: '4px 0', cursor: 'pointer', fontFamily: 'inherit', textAlign: 'left', width: '100%' }}>
        <LedgerRow ident={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--fg-1)' }}><Icon size={13} />Kauf des Betriebs</span>}
          meta={t.seller} date={dayText(t.day)} amount={<Amount value={t.price} currency="CHF" />} />
      </button>
      {open && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6, paddingLeft: 17 }}>
          {t.parts.map((p) => (
            <LedgerRow key={p.key} ident={p.word} amount={<Amount value={String(Math.abs(Number(p.amount)))}
              sign={Number(p.amount) < 0 ? '−' : undefined} currency="CHF" />} />
          ))}
          <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>Vertrag <ObjId value={t.document} mono={false} style={{ fontSize: 12 }} />, Journal {t.journal_no}</span>
          {reason === null
            ? <div><button type="button" className="erp-linkbtn" onClick={() => setReason('')}>Zurücknehmen</button></div>
            : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 560 }}>
                <Field name="reason" label="Was war falsch?" value={reason} onChange={setReason} required maxLength={200} autoFocus error={error}
                  onEnter={() => void go()} info="Er wird gegengebucht. Danach lässt er sich neu erfassen." />
                <div style={{ display: 'flex', gap: 8 }}>
                  <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()} onClick={() => void go()}>Zurücknehmen</button>
                  <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason(null)}>Abbrechen</button>
                </div>
              </div>
            )}
        </div>
      )}
    </div>
  );
}

function Form({ company, onDone }: { company: number; onDone: () => void }) {
  const qc = useQueryClient();
  const [when, setWhen] = useState('');
  const [seller, setSeller] = useState('');
  const [price, setPrice] = useState('');
  const [parts, setParts] = useState<Record<Part, string>>({ assets: '', goods: '', claims: '', goodwill: '', debts: '' });
  const [doc, setDoc] = useState<Doc | null>(null);
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht erfasst.');
  const at = (f: string) => (field === f ? error : null);
  const go = async () => {
    setField(null);
    const filled = Object.fromEntries(PARTS.map(([k]) => [k, parts[k].trim() || '0'])) as Record<Part, string>;
    const got = await run(() => api.enterTakeover(company, { day: when, seller: seller.trim(), price: price.trim(), ...filled, document: doc!.object_id }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    if (got) { qc.setQueryData<BankView>(qk.companyBank(company), got); onDone(); }
  };
  const known = ['day', 'seller', 'price', 'document', ...PARTS.map(([k]) => k)];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 560 }}>
      <span style={{ fontSize: 12.5, color: 'var(--fg-2)' }}>
        Nur für den Kauf im Meldeverfahren, also ohne MWST. Die Aufteilung mit dem Treuhänder festlegen: Sie gilt für Abschreibung und Steuern.
      </span>
      <DayField name="day" label="Übergabe" value={when} onChange={setWhen} required error={at('day')} info="Der Tag laut Vertrag." />
      <Field name="seller" label="Von wem" value={seller} onChange={setSeller} required maxLength={200} error={at('seller')} />
      <Field name="price" label="Kaufpreis" value={price} onChange={setPrice} required decimals={2} currency="CHF" error={at('price')}
        info="Der ganze Preis, auch was noch nicht bezahlt ist." />
      {PARTS.map(([k, label, info]) => (
        <Field key={k} name={k} label={label} value={parts[k]} onChange={(v) => setParts({ ...parts, [k]: v })} decimals={2} currency="CHF"
          info={info} error={at(k)} />
      ))}
      <ObjectSelect<Doc> label="Kaufvertrag" value={doc?.object_id ?? null} selected={doc} required onChange={(_, d) => setDoc(d)}
        find={findDocuments} placeholder="Dokument – Nummer oder Name" error={at('document')} />
      {error && !known.includes(field ?? '') && <ErrorText msg={error} />}
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !when || !seller.trim() || !price.trim() || !doc}
          onClick={() => void go()}>Kauf erfassen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onDone}>Abbrechen</button>
      </div>
    </div>
  );
}
