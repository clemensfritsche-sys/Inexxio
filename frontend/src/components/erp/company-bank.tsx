'use client';

import { useState } from 'react';
import { ChevronDown, ChevronRight, Plus } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day, monthTitle } from '@/lib/when';
import { joined } from '@/lib/words';
import type { BankAccount, BankLine } from '@/types';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Field, SelectField } from '@/components/form/field';

/**
 * ►►► **Die Bankkonten einer Gesellschaft** (Buchhaltung 2a) – nur für den Admin. ◄◄◄ Je Konto der Stand, den die Bank zuletzt
 * nannte, und was dazwischen fehlt; ein Klick zeigt die Zeilen, Monat für Monat. Hinein kommen sie über «Bankdatei einlesen».
 */
export function BankAccounts({ company }: { company: number }) {
  const [adding, setAdding] = useState(false);
  const accounts = useQuery({
    queryKey: qk.companyBank(company), queryFn: ({ signal }) => api.companyBank(company, { signal }), meta: { what: 'Bank' },
  }).data?.accounts;
  if (!accounts) return <Skeleton rows={2} />;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {accounts.length === 0 && <Quiet>Noch kein Kontoauszug eingelesen. Das Konto mit der IBAN der Gesellschaft entsteht mit dem ersten.</Quiet>}
      {accounts.map((a) => <Account key={a.id} account={a} company={company} />)}
      {adding
        ? <AddAccount company={company} onDone={() => setAdding(false)} />
        : <div><button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setAdding(true)}
            data-tip="Ein weiteres Konto, zum Beispiel in Euro"><Plus size={14} />Konto hinzufügen</button></div>}
    </div>
  );
}

function Account({ account: a, company }: { account: BankAccount; company: number }) {
  const [open, setOpen] = useState(false);
  const Icon = open ? ChevronDown : ChevronRight;
  return (
    <div style={{ borderBottom: '1px solid var(--border-1)', paddingBottom: 8, display: 'flex', flexDirection: 'column', gap: 4 }}>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
        style={{ background: 'none', border: 'none', padding: '4px 0', cursor: 'pointer', fontFamily: 'inherit', textAlign: 'left', width: '100%' }}>
        <LedgerRow
          ident={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--fg-1)', fontWeight: 600 }}><Icon size={13} />{a.name}</span>}
          date={a.until ? `Stand ${day(a.until)}` : 'noch kein Auszug'}
          amount={a.balance != null ? <Amount value={a.balance} currency={a.currency} /> : ''} />
      </button>
      <span className="ix-tnum" style={{ fontSize: 12, color: 'var(--fg-3)', paddingLeft: 17 }}>{a.iban}</span>
      {a.gaps.map((g) => <span key={g} style={{ fontSize: 12.5, color: 'var(--warning)', paddingLeft: 17 }}>{g}</span>)}
      {open && <Opened account={a} company={company} />}
    </div>
  );
}

/** Die Zeilen eines Monats – und das Konto entfernen, falls es das falsche war. */
function Opened({ account: a, company }: { account: BankAccount; company: number }) {
  const [picked, setPicked] = useState<string | null>(null);
  const month = picked ?? a.months[0];
  const lines = useQuery({
    queryKey: qk.bankLines(company, a.id, month ?? ''), queryFn: ({ signal }) => api.bankLines(company, a.id, month ?? '', { signal }),
    enabled: !!month, meta: { what: 'Bankzeilen' },
  }).data?.lines;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '4px 0 0 17px' }}>
      {month && (
        <div style={{ maxWidth: 220 }}>
          <SelectField name="month" label="Monat" value={month} onChange={setPicked}
            options={a.months.map((m) => ({ value: m, label: monthTitle(m) }))} />
        </div>
      )}
      {!month ? <Quiet>Keine Zeilen.</Quiet> : !lines ? <Skeleton rows={3} /> : <div>{lines.map((l) => <Row key={l.id} line={l} currency={a.currency} />)}</div>}
      {!!lines?.length && (
        <span style={{ fontSize: 12, color: 'var(--fg-3)', display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          Kontoauszug {[...new Set(lines.map((l) => l.document))].map((d) => <ObjId key={d} value={d} mono={false} style={{ fontSize: 12 }} />)}
        </span>
      )}
      <Remove account={a} company={company} />
    </div>
  );
}

function Row({ line: l, currency }: { line: BankLine; currency: string }) {
  const out = Number(l.amount) < 0;
  const extra = joined([l.reversal ? 'Storno der Bank' : null, l.party ? l.text : null, l.reference ? `Ref. ${l.reference}` : null,
    l.value_day !== l.day ? `Valuta ${day(l.value_day)}` : null, l.journal_no != null ? `gebucht, Journal ${l.journal_no}` : null]);
  return (
    <div style={{ padding: '6px 0', borderTop: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 2 }}>
      <LedgerRow ident={<span style={{ color: 'var(--fg-1)' }}>{l.party ?? l.text ?? 'Ohne Angabe der Bank'}</span>} date={day(l.day)}
        amount={<Amount value={String(Math.abs(Number(l.amount)))} sign={out ? '−' : undefined} currency={currency} />} />
      {extra && <span style={{ fontSize: 12, color: l.reversal ? 'var(--warning)' : 'var(--fg-3)', overflowWrap: 'anywhere' }}>{extra}</span>}
    </div>
  );
}

function Remove({ account, company }: { account: BankAccount; company: number }) {
  const qc = useQueryClient();
  const [sure, setSure] = useState(false);
  const { busy, error, run } = useAction('Nicht entfernt.');
  const go = async () => {
    const got = await run(() => api.removeBankAccount(company, account.id));
    if (got) qc.setQueryData(qk.companyBank(company), got);
  };
  return (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
      {!sure
        ? <button type="button" className="erp-linkbtn" onClick={() => setSure(true)}>Konto entfernen</button>
        : <>
            <span style={{ fontSize: 12.5, color: 'var(--fg-2)' }}>Stand und Zeilen verschwinden aus der Ansicht. Die Auszüge lassen sich neu einlesen.</span>
            <button type="button" className="erp-actbtn" disabled={busy} style={{ color: 'var(--danger)' }} onClick={() => void go()}>{account.name} entfernen</button>
            <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setSure(false)}>Abbrechen</button>
          </>}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

function AddAccount({ company, onDone }: { company: number; onDone: () => void }) {
  const qc = useQueryClient();
  const [iban, setIban] = useState('');
  const [currency, setCurrency] = useState<BankAccount['currency']>('CHF');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht hinzugefügt.');
  const go = async () => {
    setField(null);
    const got = await run(() => api.addBankAccount(company, { iban, currency: currency === 'EUR' ? 'EUR' : 'CHF' }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    if (got) { qc.setQueryData(qk.companyBank(company), got); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 420 }}>
      <Field name="iban" label="IBAN" value={iban} onChange={setIban} required maxLength={50} autoFocus
        info="Wie sie im Kontoauszug steht, nicht die QR-IBAN." error={field === 'iban' ? error : null} />
      <Segmented value={currency} onChange={setCurrency} options={[{ value: 'CHF', label: 'CHF' }, { value: 'EUR', label: 'EUR' }]} />
      {error && field !== 'iban' && <ErrorText msg={error} />}
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !iban.trim()} onClick={() => void go()}>Hinzufügen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onDone}>Abbrechen</button>
      </div>
    </div>
  );
}
