'use client';

import { useState } from 'react';
import { LockKeyhole } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, fieldOf } from '@/lib/use-action';
import { dayWritten, today } from '@/lib/when';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField } from '@/components/form/field';
import { BankAccounts } from './company-bank';
import { BankFile, OpenItems } from './company-money';
import { CompanyExpenses, Payables } from './company-expenses';
import { Rates } from './company-rates';
import { Card, TodoAt } from '@/components/erp/detail-frame';

/** Der Vorschlag: das Monatsende nach dem bisherigen Abschluss – sonst das Ende des Vormonats. */
function proposal(closed: string | null | undefined): string {
  if (!closed) {
    const now = new Date();
    return today(new Date(now.getFullYear(), now.getMonth(), 0));
  }
  const [y, m] = closed.split('-').map(Number);
  return today(new Date(y, m + 1, 0));
}

/**
 * ►►► **Der Abschnitt «Geld» einer eigenen Gesellschaft** (Neubau E2 · E3). ◄◄◄ Offene Posten, Bankdatei
 * einlesen (`company-money`) und «Abgeschlossen bis»; «Abschliessen» bis zu einem Monatsende (Tor T13) steht für den Admin
 * unter «Bilanz und Gewinn» (`company-ledger`). Endgültig: eine Periode öffnet sich nie wieder, darum fragt der Knopf
 * einmal nach. Welche Tage gehen, sagt der Server (am Feld). Am Betreiber für den Admin dazu die **Kurse** fremder
 * Währungen (E5b-1, `company-rates`) – dort steht die Aufgabe «Kurs eintragen» (Teil `geld`). Der Admin sieht dazu die **Bank**
 * mit Stand und Zeilen (`company-bank`, Teil `bank`: Kontoauszug fehlt, Zeilen ohne Erklärung). Seit E6-1 zuoberst die
 * **Ausgaben** je Kostenart und nach den offenen Posten die **offenen Lieferantenrechnungen** (`company-expenses`).
 */
export function CompanyBooks({ company, name, isAdmin, operator }: {
  company: number; name: string; isAdmin: boolean; operator: boolean;
}) {
  // Wer nicht buchen darf (Büro, Admin), sieht keinen Knopf, der nie etwas tut – dieselbe Abfrage wie «Ausgaben».
  const mayBook = !!useQuery({ queryKey: qk.expenses(company),
    queryFn: ({ signal }) => api.companyExpenses(company, { signal }), meta: { what: 'Ausgaben' } }).data?.may_book;
  return (
    <Card title="Geld" jump wide>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <span className="ix-micro is-quiet">Ausgaben</span>
          <CompanyExpenses company={company} name={name} />
        </div>
        <div data-todo="offene-posten" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <span className="ix-micro is-quiet">Offene Posten</span>
          <OpenItems company={company} />
        </div>
        <div data-todo="lieferanten" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <span className="ix-micro is-quiet">Offene Lieferantenrechnungen</span>
          <Payables company={company} />
        </div>
        {isAdmin && (
          <TodoAt part="bank" objectId={company}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <span className="ix-micro is-quiet">Bank</span>
              <BankAccounts company={company} />
            </div>
          </TodoAt>
        )}
        {mayBook && (
          <div data-todo="bankdatei" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span className="ix-micro is-quiet">Bankdatei</span>
            <BankFile company={company} />
          </div>
        )}
        {!isAdmin && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span className="ix-micro is-quiet">Bücher</span>
            <Books company={company} isAdmin={false} />
          </div>
        )}
        {operator && isAdmin && (
          <TodoAt part="geld" objectId={company}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <span className="ix-micro is-quiet">Kurse</span>
              <Rates />
            </div>
          </TodoAt>
        )}
      </div>
    </Card>
  );
}

/** «Abgeschlossen bis» und – nur der Admin, im Abschnitt «Bilanz und Gewinn» – «Abschliessen». */
export function Books({ company, isAdmin }: { company: number; isAdmin: boolean }) {
  const qc = useQueryClient();
  const period = useQuery({
    queryKey: qk.period(company),
    queryFn: ({ signal }) => api.companyPeriod(company, { signal }),
    meta: { what: 'Bücher' },
  }).data;
  const [until, setUntil] = useState<string | null>(null);
  const [sure, setSure] = useState(false);
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht abgeschlossen.');
  if (!period) return <Skeleton lines={2} />;
  const value = until ?? proposal(period.closed_until);
  const close = async () => {
    setField(null);
    const res = await run(() => api.closePeriod(company, { until: value }),
      (e) => setField(fieldOf(e)));
    setSure(false);
    if (res) { qc.setQueryData(qk.period(company), res); setUntil(null); }
  };
  return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <p style={{ margin: 0, fontSize: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
          <LockKeyhole size={14} style={{ color: 'var(--fg-3)' }} />
          {period.closed_until ? <>Abgeschlossen bis <strong>{dayWritten(period.closed_until)}</strong></> : 'Noch keine Periode abgeschlossen.'}
        </p>
        {isAdmin && <>
        <div style={{ maxWidth: 240 }}>
          <DayField name="until" label="Abschliessen bis" value={value} onChange={(v) => { setUntil(v); setSure(false); }}
            info="Das Ende eines Monats – höchstens das des laufenden." error={field === 'until' ? error : null} />
        </div>
        <Quiet>Endgültig: eine abgeschlossene Periode öffnet sich nie wieder – in sie wird nichts mehr gebucht.</Quiet>
        <div>
          {!sure
            ? <button type="button" className="erp-actbtn" disabled={!value} onClick={() => setSure(true)}>Abschliessen</button>
            : <button type="button" className="erp-actbtn" disabled={busy} onClick={() => void close()}
                style={{ color: 'var(--danger)' }}>Endgültig abschliessen bis {dayWritten(value)}</button>}
        </div>
        {error && field !== 'until' && <ErrorText msg={error} />}
        </>}
      </div>
  );
}
