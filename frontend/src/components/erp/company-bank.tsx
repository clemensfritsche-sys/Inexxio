'use client';

import { useState } from 'react';
import { ChevronDown, ChevronRight, Plus } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, fieldOf } from '@/lib/use-action';
import { day, monthTitle } from '@/lib/when';
import type { BankAccount, BankView } from '@/types';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { IdentText } from '@/components/erp/ident-text';
import { IbanField } from '@/components/erp/iban-field';
import { SelectField } from '@/components/form/field';
import { BankRow, BillHint, WRAPS } from './company-bank-line';
import { TakeoverPart } from './company-takeover';

/**
 * ►►► **Die Bankkonten einer Gesellschaft** (Buchhaltung 2a) – nur für den Admin. ◄◄◄ Je Konto der Stand, den die Bank zuletzt
 * nannte, und was dazwischen fehlt; ein Klick zeigt die Zeilen, Monat für Monat – dort sagt man, was sie sind (`company-bank-line`).
 * Hinein kommen sie über «Bankdatei einlesen». Darunter, was neben der Bank liegt (Kasse, Kartengeld …), alles abgeleitet, und der
 * Kauf des Betriebs (`company-takeover`).
 */
export function BankAccounts({ company }: { company: number }) {
  const [adding, setAdding] = useState(false);
  const view = useQuery({
    queryKey: qk.companyBank(company), queryFn: ({ signal }) => api.companyBank(company, { signal }), meta: { what: 'Bank' },
  }).data;
  if (!view) return <Skeleton rows={2} />;
  const { accounts } = view;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {accounts.length === 0 && <Quiet>Noch kein Kontoauszug eingelesen. Das Konto mit der IBAN der Gesellschaft entsteht mit dem ersten.</Quiet>}
      {accounts.map((a) => <Account key={a.id} account={a} company={company} />)}
      {adding
        ? <AddAccount company={company} onDone={() => setAdding(false)} />
        : <div><button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setAdding(true)}
            data-tip="Ein weiteres Konto, zum Beispiel in Euro"><Plus size={14} />Konto hinzufügen</button></div>}
      <Beside view={view} />
      <TakeoverPart company={company} takeover={view.takeover ?? null} />
    </div>
  );
}

/** Was neben der Bank liegt – und was erfasst ist, aber nicht auf dem Konto steht. */
function Beside({ view }: { view: BankView }) {
  const small = { fontSize: 12.5, color: 'var(--warning)' } as const;
  return (
    <>
      {view.pockets.map((p) => (
        <div key={p.key} style={{ borderBottom: '1px solid var(--border-1)', padding: '4px 0 8px', display: 'flex', flexDirection: 'column', gap: 4 }}>
          <LedgerRow ident={<span style={{ ...WRAPS, color: 'var(--fg-1)' }}>{p.word}</span>}
            amount={<Amount value={String(Math.abs(Number(p.amount)))} sign={Number(p.amount) < 0 ? '−' : undefined} currency="CHF" />} />
          {p.warning && <span style={small}>{p.warning}</span>}
        </div>
      ))}
      {view.unseen.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, padding: '4px 0 8px' }}>
          <span style={small}>Als Überweisung erfasst, aber auf keinem Kontoauszug:</span>
          {view.unseen.map((u) => (
            <LedgerRow key={u.id} ident={u.about} meta={`Journal ${u.journal_no}`} date={day(u.day)}
              amount={<Amount value={String(Math.abs(Number(u.amount)))} sign={Number(u.amount) < 0 ? '−' : undefined} currency="CHF" />} />
          ))}
        </div>
      )}
    </>
  );
}

function Account({ account: a, company }: { account: BankAccount; company: number }) {
  const [open, setOpen] = useState(false);
  const Icon = open ? ChevronDown : ChevronRight;
  const left = a.months.reduce((n, m) => n + m.open, 0);
  return (
    <div style={{ borderBottom: '1px solid var(--border-1)', paddingBottom: 8, display: 'flex', flexDirection: 'column', gap: 4 }}>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
        style={{ background: 'none', border: 'none', padding: '4px 0', cursor: 'pointer', fontFamily: 'inherit', textAlign: 'left', width: '100%' }}>
        <LedgerRow
          ident={<span style={{ ...WRAPS, display: 'inline-flex', alignItems: 'baseline', gap: 4, color: 'var(--fg-1)', fontWeight: 600 }}><Icon size={13} style={{ flex: 'none', alignSelf: 'center' }} />{a.name}</span>}
          amount={a.balance != null ? <Amount value={a.balance} currency={a.currency} /> : ''} />
      </button>
      <span className="ix-tnum" style={{ fontSize: 12, color: 'var(--fg-3)', paddingLeft: 17, display: 'flex', flexWrap: 'wrap', gap: '0 12px' }}>
        <span><IdentText text={a.iban} /></span>
        <span>{a.until ? `Stand ${day(a.until)}` : 'noch kein Auszug'}</span>
        {left > 0 && <span style={{ color: 'var(--warning)' }}>{left} zu klären</span>}
      </span>
      {a.gaps.map((g) => <span key={g} style={{ fontSize: 12.5, color: 'var(--warning)', paddingLeft: 17 }}>{g}</span>)}
      {open && <Opened account={a} company={company} />}
    </div>
  );
}

/** Die Zeilen eines Monats – und das Konto entfernen, falls es das falsche war. */
function Opened({ account: a, company }: { account: BankAccount; company: number }) {
  const [picked, setPicked] = useState<string | null>(null);
  // Zuerst, was zu tun ist: der älteste Monat mit offenen Zeilen, sonst der jüngste.
  const month = picked ?? a.months.findLast((m) => m.open)?.month ?? a.months[0]?.month;
  const lines = useQuery({
    queryKey: qk.bankLines(company, a.id, month ?? ''), queryFn: ({ signal }) => api.bankLines(company, a.id, month ?? '', { signal }),
    enabled: !!month, meta: { what: 'Bankzeilen' },
  }).data?.lines;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '4px 0 0 17px' }}>
      {month && (
        <div style={{ maxWidth: 320 }}>
          <SelectField name="month" label="Monat" value={month} onChange={setPicked}
            options={a.months.map((m) => ({ value: m.month, label: m.open ? `${monthTitle(m.month)}, ${m.open} zu klären` : monthTitle(m.month) }))} />
        </div>
      )}
      {!month ? <Quiet>Keine Zeilen.</Quiet> : !lines ? <Skeleton rows={3} />
        : <div><BillHint lines={lines} />{lines.map((l) => <BankRow key={l.id} line={l} currency={a.currency} company={company} />)}</div>}
      {!!lines?.length && (
        <span style={{ fontSize: 12, color: 'var(--fg-3)', display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          Kontoauszug {[...new Set(lines.map((l) => l.document))].map((d) => <ObjId key={d} value={d} />)}
        </span>
      )}
      {a.closed_on ? <Quiet>Aufgelöst am {day(a.closed_on)}</Quiet> : <Remove account={a} company={company} />}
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
        ? <button type="button" className="erp-linkbtn" onClick={() => setSure(true)}>{account.kept ? 'Konto ist bei der Bank aufgelöst' : 'Konto entfernen'}</button>
        : <>
            <span style={{ fontSize: 12.5, color: 'var(--fg-2)' }}>{account.kept
              ? 'Alle Zeilen bleiben. Es wird kein Auszug mehr erwartet.'
              : 'Stand und Zeilen verschwinden aus der Ansicht. Die Auszüge lassen sich neu einlesen.'}</span>
            <button type="button" className="erp-actbtn" disabled={busy} style={{ color: 'var(--danger)' }} onClick={() => void go()}>{account.name} {account.kept ? 'auflösen' : 'entfernen'}</button>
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
      (e) => setField(fieldOf(e)));
    if (got) { qc.setQueryData(qk.companyBank(company), got); onDone(); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 420 }}>
      <IbanField value={iban} onChange={setIban} required autoFocus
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
