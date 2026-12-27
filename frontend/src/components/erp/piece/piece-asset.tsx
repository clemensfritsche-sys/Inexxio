'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, LineChart, LogOut, PenLine, Plus, Trash2, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { ASSET_CLASSES, ASSET_LIMIT, lookup } from '@/lib/vocab';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import { day, monthTitle, today } from '@/lib/when';
import { Card } from '@/components/erp/detail-frame';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { SumLine } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import type { PieceAsset } from '@/types';

type Row = PieceAsset['rows'][number];
type Open = { kind: 'enter'; row: Row | null } | { kind: 'retire' } | { kind: 'void'; id: number } | null;

const amount = (v: string): string | null => v.trim().replace(/['’\s]/g, '').replace(',', '.') || null;

/**
 * ►►► **Die Anlage an einem Betriebsmittel** (E14) – nur für den Admin: Anschaffung und Investitionen, Buchwert heute,
 * Abschreibung im Monat, Abgang. Gebucht wird sie mit «abgeschlossen bis», von selbst. ◄◄◄
 */
export function PieceAssetCard({ piece }: { piece: number }) {
  const q = useQuery({
    queryKey: qk.asset(piece), queryFn: ({ signal }) => api.pieceAsset(piece, { signal }), meta: { what: 'Anlage' },
  });
  const [open, setOpen] = useState<Open>(null);
  const a = q.data;
  if (!a || (a.problem && !a.rows.length)) return null;
  const close = () => setOpen(null);
  return (
    <Card title="Anlage" icon={LineChart} jump anchor="anlage" info={`Nur für den Admin. Ein Betriebsmittel ab CHF ${ASSET_LIMIT} netto wird über die Jahre abgeschrieben, darunter ist es Aufwand. Linear vom Anschaffungswert, höchstens zum halben Satz des Merkblatts der Steuerverwaltung.`}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {!a.rows.length && <Quiet>Keine Anlage – der Kauf ist Aufwand.</Quiet>}
        {a.rows.map((r) => (
          <div key={r.id} style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 14 }}>
            <span style={{ flex: '1 1 200px', minWidth: 0 }}>{joined([r.word, `${Number(r.rate)} % im Jahr`, `${r.day > today() ? 'ab' : 'seit'} ${day(r.day)}`, `CHF ${formatAmount(r.value)}`,
              r.opening != null ? `Buchwert am Stichtag CHF ${formatAmount(r.opening)}` : null, r.reason])}</span>
            <Steady>
              <ActionButton icon={PenLine} label="Berichtigen" onClick={() => setOpen({ kind: 'enter', row: r })} />
              <ActionButton icon={Trash2} label="Entfernen" onClick={() => setOpen({ kind: 'void', id: r.id })} />
            </Steady>
          </div>
        ))}
        {a.rows.length > 0 && <Values a={a} />}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {!open && !a.problem && a.end == null && <ActionButton icon={Plus} label={a.rows.length ? 'Investition eintragen' : 'Als Anlage eintragen'} worded
            tip={a.rows.length ? 'Nur, was den Wert erhöht oder die Nutzung verlängert. Eine Reparatur ist Aufwand.' : undefined}
            onClick={() => setOpen({ kind: 'enter', row: null })} />}
          {!open && a.rows.length > 0 && a.end == null && <ActionButton icon={LogOut} label="Abgang eintragen" worded
            tip="Verkauft oder weggegeben. Verschrotten bucht den Abgang selbst." onClick={() => setOpen({ kind: 'retire' })} />}
          {open && <ActionButton icon={X} label="Schliessen" worded onClick={close} />}
          {!open && a.out != null && <ActionButton icon={Trash2} label="Abgang entfernen" worded onClick={() => setOpen({ kind: 'void', id: a.out! })} />}
        </div>
        {open?.kind === 'enter' && <EnterForm key={open.row?.id ?? 0} piece={piece} a={a} row={open.row} onDone={close} />}
        {open?.kind === 'retire' && <RetireForm piece={piece} onDone={close} />}
        {open?.kind === 'void' && <VoidForm key={open.id} piece={piece} id={open.id} onDone={close} />}
      </div>
    </Card>
  );
}

function Values({ a }: { a: PieceAsset }) {
  // Vor dem Beginn wäre der Buchwert 0.00 – das liest sich wie «wertlos».
  if (a.end == null && a.rows[0].day.slice(0, 7) > today().slice(0, 7)) {
    return <Quiet>Beginnt am {day(a.rows[0].day)}. Bis dahin zählt sie nicht zu den Anlagen.{a.until && ` Abgeschrieben bis ${monthTitle(a.until.slice(0, 7))}.`}</Quiet>;
  }
  return (
    <div style={{ maxWidth: 480 }}>
      {a.end == null ? <>
        <SumLine label="Buchwert Ende dieses Monats" value={a.book_value ?? 0} strong />
        <SumLine label="Abschreibung in diesem Monat" value={a.month ?? 0} />
        {a.until && <Quiet>Abgeschrieben bis {monthTitle(a.until.slice(0, 7))}.</Quiet>}
      </> : <>
        <SumLine label={`Erlös beim Abgang am ${day(a.end)}`} value={a.proceeds ?? 0} />
        <SumLine label={Number(a.result) < 0 ? 'Verlust' : 'Gewinn'} value={String(a.result ?? 0).replace('-', '')} strong />
      </>}
    </div>
  );
}

function EnterForm({ piece, a, row, onDone }: { piece: number; a: PieceAsset; row: Row | null; onDone: () => void }) {
  const qc = useQueryClient();
  const [refused, setRefused] = useState<{ field: string | null; msg: string } | null>(null);
  const act = useAction('Nicht eingetragen.');
  const [kind, setKind] = useState(row?.asset_class ?? a.rows[0]?.asset_class ?? '');
  const [from, setFrom] = useState(row?.day ?? '');
  const [value, setValue] = useState(row?.value ?? (a.rows.length ? '' : a.proposal ?? ''));
  const [rate, setRate] = useState(row?.rate ?? '');
  const [reason, setReason] = useState(row?.reason ?? '');
  const [old, setOld] = useState(row?.opening != null);
  const [opening, setOpening] = useState(row?.opening ?? '');
  const cls = lookup(ASSET_CLASSES, kind);
  const err = (f: string) => (refused?.field === f ? refused.msg : null);
  const save = () => void act.run(async () => {
    qc.setQueryData(qk.asset(piece), await api.enterAsset(piece, {
      asset_class: kind, day: from, value: amount(value), rate: amount(rate), reason: reason.trim() || null,
      opening: old ? amount(opening) : null, replaces: row?.id ?? null,
    }));
    onDone();
  }, (e) => setRefused(e instanceof ApiError ? { field: e.field ?? null, msg: e.message } : null));
  return (
    <div className="erp-box">
      <div>
        <Label missing={!kind}>Klasse</Label>
        <Segmented value={kind} onChange={(k) => { setKind(k); setRate(''); }}
          options={Object.entries(ASSET_CLASSES).map(([k, c]) => ({ value: k, label: c.word, tip: `Höchstens ${c.rate} % im Jahr` }))} />
      </div>
      <div className="kt-grid2">
        <DayField name="day" label={old ? 'Stichtag' : 'In Betrieb ab'} value={from} onChange={setFrom} error={err('day')}
          info={old ? 'Der erste Tag des Monats, ab dem das ERP abschreibt, z. B. 01.01.2027.' : 'Der Monat zählt ganz.'} />
        <Field name="value" label="Anschaffungswert" value={value} onChange={setValue} decimals={2} currency="CHF" error={err('value')}
          info="Netto, der ursprüngliche Kaufpreis. Leer: der Einstand aus der Lieferantenrechnung." />
        <Field name="rate" label="Satz im Jahr (%)" value={rate} onChange={setRate} decimals={2} error={err('rate')}
          placeholder={cls?.rate} info={cls ? `Leer: ${cls.rate} %, das ist der höchste. Ein tieferer braucht einen Grund.` : undefined} />
        <Field name="reason" label="Grund für einen tieferen Satz" value={reason} onChange={setReason} maxLength={500} error={err('reason')} />
      </div>
      <Segmented value={old ? 'old' : 'new'} onChange={(v) => setOld(v === 'old')} options={[
        { value: 'new', label: 'Neu gekauft' },
        { value: 'old', label: 'Schon in der Bilanz', tip: 'Mit dem Buchwert aus der letzten unterschriebenen Bilanz.' }]} />
      {old && <Field name="opening" label="Buchwert am Stichtag" value={opening} onChange={setOpening} decimals={2} currency="CHF" required
        error={err('opening')} info="Aus der letzten Bilanz. Mehr als diesen Wert schreibt das ERP nicht ab." />}
      <Steady>
        <ActionButton icon={Check} label={row ? 'Berichtigen' : 'Eintragen'} tone="primary" height={ACT_H.main}
          disabled={act.busy || !kind || !from || (old && !opening.trim())} onClick={save} />
      </Steady>
      {act.error && !refused?.field && <ErrorText msg={act.error} />}
    </div>
  );
}

function RetireForm({ piece, onDone }: { piece: number; onDone: () => void }) {
  const qc = useQueryClient();
  const act = useAction('Nicht eingetragen.');
  const [on, setOn] = useState(today());
  const [proceeds, setProceeds] = useState('');
  return (
    <div className="erp-box">
      <div className="kt-grid2">
        <DayField name="day" label="Abgang am" value={on} onChange={setOn} info="In diesem Monat wird nicht mehr abgeschrieben." />
        <Field name="proceeds" label="Erlös" value={proceeds} onChange={setProceeds} decimals={2} currency="CHF" required
          info="Netto; 0, wenn nichts hereinkam." />
      </div>
      <Steady>
        <ActionButton icon={Check} label="Abgang eintragen" tone="primary" height={ACT_H.main} disabled={act.busy || !on || !proceeds.trim()}
          onClick={() => void act.run(async () => {
            qc.setQueryData(qk.asset(piece), await api.retireAsset(piece, { day: on, proceeds: amount(proceeds) ?? '0' }));
            onDone();
          })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function VoidForm({ piece, id, onDone }: { piece: number; id: number; onDone: () => void }) {
  const qc = useQueryClient();
  const act = useAction('Nicht entfernt.');
  const [reason, setReason] = useState('');
  return (
    <div className="erp-box">
      <Field name="reason" label="Warum entfernen?" value={reason} onChange={setReason} maxLength={500} required
        info="Was in abgeschlossenen Büchern steht, bleibt; die Korrektur kommt mit dem nächsten Abschluss." />
      <Steady>
        <ActionButton icon={Trash2} label="Entfernen" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(async () => {
            qc.setQueryData(qk.asset(piece), await api.voidAsset(piece, id, reason.trim()));
            onDone();
          })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
