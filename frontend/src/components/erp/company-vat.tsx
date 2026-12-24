'use client';

import { useState } from 'react';
import { CalendarDays, ChevronDown, ChevronRight, Coins, FileText, Plus } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day, dayWritten } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import type { VatLine, VatReturn } from '@/types';
import { Card, SectionSep, TileRow } from '@/components/erp/detail-frame';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { VatRelease } from '@/components/erp/vat-release';
import { Skeleton } from '@/components/erp/skeleton';
import { Field, SelectField } from '@/components/form/field';
import { COST_KINDS, type CostKind } from '@/lib/vocab';
import { findDocuments } from '@/lib/find';

/** «2027-Q1» → «Q1 2027». */
const quarterWord = (q: string) => `${q.slice(5)} ${q.slice(0, 4)}`;
/** So viele Quartale stehen zur Wahl: das laufende und die vier davor. */
const QUARTERS = 5;

/**
 * ►►► **Die MWST einer Gesellschaft je Quartal** (Buchhaltung 1a und 1b) – nur für den Admin. ◄◄◄ Zuerst, was zu bezahlen ist
 * und bis wann, was noch fehlt, der nächste Schritt (`vat-release`), dann die Ziffern wie auf dem Formular der ESTV: ein Klick zeigt die Papiere dahinter.
 * Alles ist aus den Belegen gerechnet; von Hand kommen nur 410, 415 und 420 dazu, je mit Grund und Beleg.
 */
export function CompanyVat({ company }: { company: number }) {
  const qc = useQueryClient();
  const [quarter, setQuarter] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const r = useQuery({
    queryKey: qk.companyVat(company, quarter), queryFn: ({ signal }) => api.companyVat(company, quarter, { signal }),
    meta: { what: 'MWST' },
  }).data;
  const took = (got: VatReturn) => {
    qc.setQueryData(qk.companyVat(company, quarter), got);
    void qc.invalidateQueries({ queryKey: qk.companyVat(company, null) });
    setAdding(false);
  };
  /** Freigeben und «Eingereicht» ändern auch die Aufgaben, die Bücher und die Dokumente; das Quartal bleibt stehen. */
  const released = (got: VatReturn) => {
    setQuarter(got.quarter);
    qc.setQueryData(qk.companyVat(company, got.quarter), got);
    void qc.invalidateQueries();
  };
  return (
    <>
      <SectionSep label="MWST" icon={Coins} jump anchor="mwst" />
      {!r ? <Card title="Quartal" icon={CalendarDays}><Skeleton lines={8} /></Card> : (
        <TileRow cols="5-7">
          <Card title="Was zu bezahlen ist" icon={CalendarDays} wide info="Nur für den Admin. Gerechnet aus den Belegen in Franken. Eingereicht wird im ESTV-Portal, von dir.">
            <Segmented value={r.quarter} onChange={setQuarter}
              options={r.quarters.slice(0, QUARTERS).map((q) => ({ value: q, label: quarterWord(q) }))} />
            <Owed r={r} />
            {r.missing.length > 0 && <Missing rows={r.missing} word="Was noch fehlt" info="Was erst nach der Freigabe erfasst wird, kommt ins nächste Quartal." />}
            {r.early.length > 0 && <Missing rows={r.early} word="Zahlung vor der Rechnung"
              info="Das Geld kam in einem früheren Quartal, eingelesen wurde es erst nach der Rechnung. Die Steuer gehörte schon in jenes Quartal und steht hier: bei einem grossen Betrag jenes Quartal bei der ESTV berichtigen." />}
            <VatRelease r={r} company={company} onDone={released} />
          </Card>
          <Card title="Formular der ESTV" icon={FileText} wide info="Je Ziffer Umsatz und Steuer, wie im Portal. Ein Klick zeigt die Papiere dahinter.">
            <div>{r.lines.map((l) => <BoxRow key={`${r.quarter}:${l.box}`} line={l} company={company} quarter={r.quarter} onDone={took} />)}</div>
            {adding
              ? <ByHand company={company} quarter={r.quarter} onDone={took} onCancel={() => setAdding(false)} />
              : <div><button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setAdding(true)}>
                  <Plus size={14} />Vorsteuer von Hand</button></div>}
          </Card>
        </TileRow>
      )}
    </>
  );
}

/** Das Ergebnis zuoberst: wie viel, bis wann – und ob Papiere und Formular zusammenpassen. */
function Owed({ r }: { r: VatReturn }) {
  const back = Number(r.payable) < 0;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>{joined([back ? 'Guthaben' : 'Zu bezahlen', r.provisional ? 'das Quartal läuft noch' : null])}</span>
      <span className="ix-tnum" style={{ font: '600 24px var(--font-body)' }}>CHF {formatAmount(Math.abs(Number(r.payable)))}</span>
      <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>Einreichen{back ? '' : ' und bezahlen'} bis {dayWritten(r.due)}</span>
      {r.too_far
        ? <ErrorText msg={`Die Papiere ergeben CHF ${formatAmount(r.booked)} – ein Unterschied von CHF ${formatAmount(r.difference)}. Das ist mehr als Runden und muss geklärt sein, bevor man einreicht.`} />
        : Number(r.difference) !== 0 && <Quiet>Die Papiere ergeben CHF {formatAmount(r.booked)}; der Unterschied von CHF {formatAmount(r.difference)} ist Runden.</Quiet>}
    </div>
  );
}

/** Papiere, die man vor der Freigabe ansieht: was fehlt, und Geld, das vor seiner Rechnung kam. */
function Missing({ rows, word, info }: { rows: VatReturn['missing']; word: string; info: string }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <span className="ix-micro">{word}<InfoHint text={info} /></span>
      {rows.map((m) => (
        <div key={`${m.word}:${m.object_id}:${m.name}`} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13 }}>
          <ObjId value={m.object_id} /><span>{m.word}</span>
          <span style={{ color: 'var(--fg-3)' }}>{joined([m.name, m.day ? day(m.day) : null])}</span>
        </div>
      ))}
    </div>
  );
}

const SUMS = ['299', '399', '479', '500', '510'];
const CELL = { textAlign: 'right', whiteSpace: 'nowrap' } as const;

/** Eine Ziffer: Umsatz und Steuer; mit Papieren dahinter lässt sie sich aufklappen. */
function BoxRow({ line: l, company, quarter, onDone }: {
  line: VatLine; company: number; quarter: string; onDone: (r: VatReturn) => void;
}) {
  const [open, setOpen] = useState(false);
  const Icon = open ? ChevronDown : ChevronRight;
  const strong = SUMS.includes(l.box);
  const head = <>
    <span className="ix-tnum" style={{ color: 'var(--fg-3)', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
      {l.items.length ? <Icon size={13} /> : <span style={{ width: 13 }} />}{l.box}</span>
    <span style={{ minWidth: 0 }}>{joined([l.word, l.rate ? `${Number(l.rate)} %` : null])}</span>
    <span className="ix-tnum" style={CELL}>{l.shows !== 'tax' ? formatAmount(l.net) : ''}</span>
    <span className="ix-tnum" style={CELL}>{l.shows !== 'net' ? formatAmount(l.tax) : ''}</span>
  </>;
  const grid = { display: 'grid', gridTemplateColumns: '48px minmax(0, 1fr) minmax(min(100%, 72px), auto) minmax(min(100%, 72px), auto)', gap: 12, alignItems: 'center',
    width: '100%', textAlign: 'left', padding: '8px 0', fontSize: 13, fontWeight: strong ? 600 : 400, color: 'var(--fg-1)' } as const;
  return (
    <div style={{ borderBottom: '1px solid var(--border-1)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
        {l.items.length
          ? <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
              style={{ ...grid, background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit' }}>{head}</button>
          : <div style={grid}>{head}</div>}
        <span style={{ width: 18, flex: 'none' }}>{l.hint && <InfoHint text={l.hint} />}</span>
      </div>
      {open && <div style={{ padding: '0 18px 10px 17px', display: 'flex', flexDirection: 'column', gap: 4 }}>
        {l.items.map((i, n) => (
          <div key={n} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5, color: 'var(--fg-2)' }}>
            {i.object_id != null && <ObjId value={i.object_id} />}
            <span>{i.word}</span>
            <span style={{ color: 'var(--fg-3)' }}>{joined([day(i.day), i.note])}</span>
            {i.entry != null && <TakeBack company={company} entry={i.entry} quarter={quarter} onDone={onDone} />}
            <span className="ix-tnum" style={{ marginLeft: 'auto' }}>
              {joined([l.shows !== 'tax' ? formatAmount(i.net) : null, l.shows !== 'net' ? formatAmount(i.tax) : null])}</span>
          </div>
        ))}
      </div>}
    </div>
  );
}

/** Einen Eintrag von Hand zurücknehmen – mit Grund; er bleibt im Verlauf. */
function TakeBack({ company, entry, quarter, onDone }: {
  company: number; entry: number; quarter: string; onDone: (r: VatReturn) => void;
}) {
  const [reason, setReason] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht zurückgenommen.');
  if (reason === null)
    return <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason('')}>Zurücknehmen</button>;
  const go = async () => {
    const got = await run(() => api.voidVat(company, entry, { quarter, reason: reason.trim() }));
    if (got) onDone(got);
  };
  return (
    <div style={{ flexBasis: '100%', display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
      <div style={{ flex: '1 1 220px' }}><Field name="reason" label="Warum zurücknehmen" value={reason} onChange={setReason} required maxLength={200} error={error} /></div>
      <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !reason.trim()} onClick={() => void go()}>Zurücknehmen</button>
      <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setReason(null)}>Abbrechen</button>
    </div>
  );
}

const BOXES = [
  { value: '410', label: 'Einlageentsteuerung', tip: 'Ziffer 410 – Vorsteuer von früher, die man erst jetzt abziehen darf; erhöht die Vorsteuer.' },
  { value: '415', label: 'Korrektur', tip: 'Ziffer 415 – Vorsteuer zurückgeben, z. B. weil etwas nun privat genutzt wird; mindert die Vorsteuer.' },
  { value: '420', label: 'Kürzung', tip: 'Ziffer 420 – z. B. wegen Subventionen; mindert die Vorsteuer.' },
];

const KINDS = (Object.keys(COST_KINDS) as CostKind[]).filter((k) => !COST_KINDS[k].retired && COST_KINDS[k].vat).map((k) => ({ value: k, label: COST_KINDS[k].word }));

/** Was das ERP nicht aus Belegen kennt: Ziffer, Betrag, Grund, wofür und das Dokument, das ihn zeigt. */
function ByHand({ company, quarter, onDone, onCancel }: {
  company: number; quarter: string; onDone: (r: VatReturn) => void; onCancel: () => void;
}) {
  const [box, setBox] = useState('410');
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const [kind, setKind] = useState('');
  const [doc, setDoc] = useState<{ object_id: number; name: string } | null>(null);
  const [fields, setFields] = useState<Record<string, string>>({});
  const { busy, error, run } = useAction('Nicht gespeichert.');
  const go = async () => {
    setFields({});
    const got = await run(() => api.enterVat(company, { quarter, box, amount: amount.trim(), reason: reason.trim(), document: doc!.object_id, cost_kind: kind }),
      (e) => setFields(e instanceof ApiError ? e.fields ?? {} : {}));
    if (got) onDone(got);
  };
  const shown = ['amount', 'reason', 'document', 'cost_kind'];
  return (
    <div style={{ display: 'grid', gap: 12, padding: '4px 0 4px 16px', borderLeft: '1px solid var(--border-1)', maxWidth: 560 }}>
      <Segmented value={box} onChange={setBox} options={BOXES} />
      <Field name="amount" label="Steuer" value={amount} onChange={setAmount} decimals={2} currency="CHF" required error={fields.amount ?? null} />
      <Field name="reason" label="Grund" value={reason} onChange={setReason} required maxLength={200} error={fields.reason ?? null}
        placeholder="z. B. Hebezeug, gekauft vor der Gründung" />
      <SelectField name="cost_kind" label="Wofür" value={kind} onChange={setKind} required error={fields.cost_kind ?? null}
        info="Um diesen Betrag ändert sich der Aufwand in der Buchhaltung." options={[{ value: '', label: 'Bitte wählen' }, ...KINDS]} />
      <ObjectSelect<{ object_id: number; name: string }> label="Beleg" value={doc?.object_id ?? null} selected={doc} required
        onChange={(_, d) => setDoc(d)} find={findDocuments} placeholder="Dokument – Nummer oder Name" error={fields.document ?? null} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !amount.trim() || !reason.trim() || !kind || !doc} onClick={() => void go()}>Speichern</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onCancel}>Abbrechen</button>
      </div>
      {error && !shown.some((k) => fields[k]) && <ErrorText msg={error} />}
    </div>
  );
}
