'use client';

import { useState } from 'react';
import { Check } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { parseDay } from '@/lib/when';
import { COST_KINDS } from '@/lib/vocab';
import { Sheet } from '@/components/erp/document-draft';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { SearchSelect } from '@/components/erp/search-select';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import { DocPreview, type BillPlace } from './bill-sheet';
import { HOME, findPayers, type Choice } from './order-payments';
import type { ImportIn, Landed, OpenImportDoc } from '@/types';

/** Die Art des Papiers der Einfuhr (`services/expenses.IMPORT_ART`). */
export const IMPORT_ART = 'Veranlagungsverfügung Einfuhr';

const COST_OPTIONS = Object.entries(COST_KINDS).filter(([, c]) => !c.retired)
  .map(([value, c]) => ({ value, label: c.word, name: c.hint }));

/** Ein gelesenes Datum («21.12.2026» oder schon ISO) → ISO; unlesbar → leer. */
const isoOf = (t?: string | null) => (!t ? '' : /^\d{4}-\d{2}-\d{2}$/.test(t) ? t : parseDay(t) ?? '');

/**
 * ►►► **«Einfuhr buchen» – ein kleines Blatt** (E6-2, §4.9). ◄◄◄ Links die Veranlagungsverfügung, rechts was
 * darauf steht: wer die Einfuhrsteuer belastet (Spediteur oder BAZG), an der Gesellschaft die Kostenart, Nummer,
 * Datum, fällig und die Einfuhrsteuer in Franken – vorbelegt aus dem Gelesenen. Gebucht wird ohne Vorschau: es
 * gibt nur eine Zeile (Netto 0, Steuer = der Betrag). Jede Abweisung steht an ihrem Feld.
 */
export function ImportSheet({ place, doc, onClose }: { place: BillPlace; doc: OpenImportDoc; onClose: () => void }) {
  const qc = useQueryClient();
  const r = doc.read;
  const [form, setForm] = useState({ party: null as number | null, costKind: '', number: r.reference ?? '',
    day: isoOf(r.date), due: '', tax: r.import_tax ?? '' });
  const [party, setParty] = useState<Choice | null>(null);
  const [refusal, setRefusal] = useState<{ field: string | null; msg: string } | null>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const change = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));
  const body: ImportIn = { document: doc.object_id, party: form.party, number: form.number.trim(),
    day: form.day || null, due_on: form.due || null, tax: form.tax.trim() || null,
    cost_kind: place.order ? null : form.costKind || null };
  const fail = (e: unknown) => setRefusal({ field: e instanceof ApiError ? e.field ?? null : null,
    msg: e instanceof Error ? e.message : 'Nicht gebucht.' });
  const book = async () => {
    setRefusal(null);
    const ok = await run(async () => {
      if (place.order) qc.setQueryData(qk.orderMoney(place.objectId), await api.orderImportBook(place.objectId, body));
      else qc.setQueryData(qk.expenses(place.objectId), await api.companyImportBook(place.objectId, body));
      return true;
    }, fail);
    if (ok) onClose();
  };
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 150px), 1fr))' } as const;
  return (
    <Sheet label="Einfuhr buchen" onClose={onClose}>
      <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '24px 20px 40px' }}>
        <div style={{ display: 'grid', gap: 28, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 360px), 1fr))',
                      maxWidth: 1200, margin: '0 auto' }}>
          <DocPreview nr={doc.object_id} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
            <h2 style={{ margin: 0, font: '600 20px var(--font-display)', color: 'var(--fg-1)' }}>Einfuhr buchen</h2>
            <div>
              <ObjectSelect<Choice> label="Belastet von" required value={form.party} selected={party}
                find={findPayers} placeholder="Spediteur oder BAZG – Nummer oder Name"
                onChange={(id, opt) => { setParty(opt); change({ party: id }); }} />
              {at('party') && <ErrorText msg={at('party')!} />}
            </div>
            {!place.order && (
              <div>
                <SearchSelect label="Kostenart" required value={form.costKind} options={COST_OPTIONS}
                  placeholder="Wofür war die Einfuhr?" onChange={(costKind) => change({ costKind })} />
                {at('cost_kind') && <ErrorText msg={at('cost_kind')!} />}
              </div>
            )}
            <div style={grid}>
              <Field name="number" label="Nummer" value={form.number} onChange={(number) => change({ number })}
                maxLength={60} required error={at('number')} info="Die Nummer der Veranlagungsverfügung." />
              <DayField name="day" label="Datum" value={form.day} onChange={(day) => change({ day })} error={at('day')}
                info="Das Datum der Verfügung – der Steuerpunkt." />
              <DayField name="due_on" label="Fällig" value={form.due} onChange={(due) => change({ due })}
                error={at('due_on')} info="Wie auf der Rechnung des Spediteurs; leer = Datum + 30 Tage." />
            </div>
            <Field name="tax" label="Einfuhrsteuer" value={form.tax} onChange={(tax) => change({ tax })} decimals={2}
              currency={HOME} required error={at('tax')}
              info="Der Betrag «Mehrwertsteuer» der Verfügung – er ist Vorsteuer und geht nie in den Einstand." />
            {refusal && !refusal.field?.match(/^(party|cost_kind|number|day|due_on|tax)$/) && <ErrorText msg={refusal.msg} />}
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy}
                onClick={() => void book()}><Check size={14} /> Buchen</button>
            </div>
          </div>
        </div>
      </div>
    </Sheet>
  );
}

/**
 * ►► **Einstand je Ware** (E6-2, L14) – leise Liste unter den Lieferanten des Auftrags: je Ware Netto in Franken,
 * der Anteil der Bezugskosten und der Einstand; abgeleitet vom Server, nie gespeichert. ◄◄
 */
export function LandedTable({ landed }: { landed: Landed }) {
  if (!landed.rows?.length) return landed.note ? <Quiet>{landed.note}</Quiet> : null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <span className="ix-micro is-quiet" data-tip="Netto in Franken + Anteil der Bezugskosten nach Wert">Einstand</span>
      {landed.rows.map((r) => (
        <LedgerRow key={r.line} ident={r.text}
          meta={<>netto <Amount value={r.net_chf} currency={HOME} size={11.5} weight={400} /> + Bezugskosten{' '}
            <Amount value={r.share} currency={HOME} size={11.5} weight={400} /></>}
          amount={<Amount value={r.landed} currency={HOME} />} />
      ))}
      {landed.rows.length > 1 && (
        <LedgerRow ident={<strong>Total</strong>} amount={<Amount value={landed.total} currency={HOME} weight={700} />} />
      )}
    </div>
  );
}
