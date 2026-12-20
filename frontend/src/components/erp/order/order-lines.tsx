'use client';

import { useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { MONEY_LINE_KINDS, MONEY_UNITS, ZERO_REASONS, lookup, type MoneyLineKind, type MoneyUnit, type ZeroReason } from '@/lib/vocab';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { Amount } from '@/components/erp/ui/ledger';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import type { MoneyLine, OrderMoney } from '@/types';

/** Was eine Position in der Eingabe hält – alles als Text, wie getippt. */
interface LineForm {
  kind: MoneyLineKind; text: string; quantity: string; unit: MoneyUnit; price: string;
  tax_code: string; zero_reason: ZeroReason | '';
}

/** Eine Abweisung des Servers und ihr Feld (`ApiError.field`) – sie steht dort, nicht oben. */
type Refusal = { field: string | null; msg: string } | null;

/** Die Einheiten in der Reihenfolge des Servers – die erste («Stk») ist der Vorschlag. */
const UNITS = Object.keys(MONEY_UNITS) as MoneyUnit[];

const EMPTY: LineForm = { kind: 'service', text: '', quantity: '1', unit: UNITS[0], price: '', tax_code: '', zero_reason: '' };

const formOf = (l: MoneyLine): LineForm => ({
  kind: lookup(MONEY_LINE_KINDS, l.kind) ? l.kind as MoneyLineKind : 'service', text: l.text,
  quantity: l.quantity, unit: lookup(MONEY_UNITS, l.unit) ? l.unit as MoneyUnit : UNITS[0], price: l.price, tax_code: l.tax_code,
  zero_reason: l.zero_reason && lookup(ZERO_REASONS, l.zero_reason) ? l.zero_reason as ZeroReason : '',
});

/** Steht ein Preis 0 da? Nur dann fragt die Position nach dem Grund (R68) – geprüft wird am Server. */
const isZero = (price: string) => price.trim() !== '' && Number(price.replace(/['’\s]/g, '')) === 0;

/** Was an den Dienst geht: der Code nur, wenn er zur Art passt (sonst wählt der Dienst den
 *  Vorschlag nach Anschrift), der Grund nur bei Preis 0. */
function bodyOf(f: LineForm, money: OrderMoney) {
  const codes = (money.codes[f.kind] ?? []).map((c) => c.code);
  return {
    kind: f.kind, text: f.text.trim(), quantity: f.quantity.trim() || '1', unit: f.unit,
    price: f.price.trim(), tax_code: codes.includes(f.tax_code) ? f.tax_code : null,
    zero_reason: isZero(f.price) && f.zero_reason ? f.zero_reason : null,
  };
}

const refusalOf = (e: unknown): Refusal =>
  ({ field: e instanceof ApiError ? e.field ?? null : null, msg: e instanceof Error ? e.message : 'Nicht gespeichert.' });

/** **Die Felder einer Position** – Art, Bezeichnung, Menge, Einheit, Preis, Steuercode, bei Preis 0
 *  der Grund. Gewählt wird mit Knöpfen, nie mit einer Auswahlliste (R82). */
function LineFields({ form, set, money, refusal, onEnter }: {
  form: LineForm; set: (p: Partial<LineForm>) => void; money: OrderMoney; refusal: Refusal;
  onEnter?: () => void;
}) {
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const codes = money.codes[form.kind] ?? [];
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 120px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Segmented value={form.kind} onChange={(v) => set({ kind: v as MoneyLineKind })}
        options={Object.entries(MONEY_LINE_KINDS).map(([value, label]) => ({ value, label }))} />
      <Field name="text" label="Bezeichnung" value={form.text} onChange={(text) => set({ text })} maxLength={500}
        required placeholder="Service Kran Halle 2" error={at('text')} onEnter={onEnter} />
      <div style={grid}>
        <Field name="quantity" label="Menge" value={form.quantity} onChange={(quantity) => set({ quantity })}
          decimals={3} error={at('quantity')} onEnter={onEnter} />
        <Field name="price" label={`Preis netto (${money.currency})`} value={form.price}
          onChange={(price) => set({ price })} decimals={2} required error={at('price')} onEnter={onEnter} />
      </div>
      <div>
        <Label>Einheit</Label>
        <Segmented value={form.unit} onChange={(v) => set({ unit: v as MoneyUnit })}
          options={UNITS.map((u) => ({ value: u, label: u }))} />
        {at('unit') && <ErrorText msg={at('unit')!} />}
      </div>
      {codes.length > 0 && (
        <div>
          <Label>Steuer</Label>
          <Segmented value={codes.some((c) => c.code === form.tax_code) ? form.tax_code : codes[0].code}
            onChange={(tax_code) => set({ tax_code })}
            options={codes.map((c) => ({ value: c.code, label: `${c.word} ${Number(c.rate)} %` }))} />
          {at('tax_code') && <ErrorText msg={at('tax_code')!} />}
        </div>
      )}
      {isZero(form.price) && (
        <div>
          <Label missing={!form.zero_reason}>Grund für Preis 0</Label>
          <Segmented value={form.zero_reason} onChange={(v) => set({ zero_reason: v as ZeroReason })}
            options={Object.entries(ZERO_REASONS).map(([value, label]) => ({ value, label }))} />
          {at('zero_reason') && <ErrorText msg={at('zero_reason')!} />}
        </div>
      )}
      {refusal && !refusal.field && <ErrorText msg={refusal.msg} />}
    </div>
  );
}

/**
 * **Eine Position, die es gibt** – speichert selbst (Auto-Save, `PATCH …/lines/{id}`), ✕ entfernt sie.
 * Was der Server an ihr bemängelt (`problem`), steht darunter; die Antwort ist der ganze Abschnitt.
 */
export function LineEditor({ order, line, money }: { order: number; line: MoneyLine; money: OrderMoney }) {
  const qc = useQueryClient();
  const [form, setForm] = useState<LineForm>(() => formOf(line));
  const [refusal, setRefusal] = useState<Refusal>(null);
  const drop = useAction('Nicht entfernt.');
  const { status, errorMsg } = useAutosaveValue(form, async (v) => {
    try {
      qc.setQueryData(qk.orderMoney(order), await api.changeOrderLine(order, line.id, bodyOf(v, money)));
      setRefusal(null);
    } catch (e) { setRefusal(refusalOf(e)); throw e; }
  });
  const remove = async () => {
    const res = await drop.run(() => api.dropOrderLine(order, line.id));
    if (res) qc.setQueryData(qk.orderMoney(order), res);
  };
  return (
    <div style={{ padding: '14px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span className="ix-micro is-quiet">Position {line.pos}</span>
        <SaveStatusIndicator status={status} errorMsg={errorMsg} />
        <span style={{ marginLeft: 'auto' }}><Amount value={line.net} currency={money.currency} /></span>
        <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Position entfernen"
          data-tip="Position entfernen" disabled={drop.busy} onClick={() => void remove()}><Trash2 size={14} /></button>
      </div>
      <LineFields form={form} set={(p) => setForm((f) => ({ ...f, ...p }))} money={money} refusal={refusal} />
      {line.problem && <p style={{ margin: 0, fontSize: 13, color: 'var(--warning)' }}>{line.problem}</p>}
      {drop.error && <ErrorText msg={drop.error} />}
    </div>
  );
}

/** **Eine Position dazu** – sie entsteht mit «Hinzufügen» (oder Enter), danach speichert sie selbst. */
export function NewLine({ order, money }: { order: number; money: OrderMoney }) {
  const qc = useQueryClient();
  const [form, setForm] = useState<LineForm>(EMPTY);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht hinzugefügt.');
  const add = async () => {
    setRefusal(null);
    const res = await run(() => api.addOrderLine(order, bodyOf(form, money)), (e) => setRefusal(refusalOf(e)));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); setForm({ ...EMPTY, kind: form.kind }); }
  };
  return (
    <div style={{ padding: '14px 0', display: 'flex', flexDirection: 'column', gap: 10 }}>
      <span className="ix-micro is-quiet">Neue Position</span>
      <LineFields form={form} set={(p) => setForm((f) => ({ ...f, ...p }))} money={money} refusal={refusal}
        onEnter={() => void add()} />
      <div>
        <button type="button" className="erp-actbtn" disabled={busy} onClick={() => void add()}>
          <Plus size={14} /> Hinzufügen
        </button>
      </div>
    </div>
  );
}
