'use client';

import { useState } from 'react';
import { ArrowLeftRight, BookOpen, Coins, FileUp, Landmark, LockKeyhole, Receipt, ShoppingCart, Truck } from 'lucide-react';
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
import { EXPENSES_PART } from '@/components/erp/order/order-expenses';
import { Card, SectionSep, TileRow, TileStack } from '@/components/erp/detail-frame';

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
  const bankFile = mayBook && (
    <Card title="Bankdatei" icon={FileUp} anchor="bankdatei" info="Der Kontoauszug aus dem E-Banking. Zuerst kommt eine Vorschau, gebucht wird erst danach.">
      <BankFile company={company} /></Card>);
  const spending = (
    <Card title="Ausgaben" icon={ShoppingCart} wide todo={{ part: EXPENSES_PART, objectId: company }} info="Was ohne Auftrag bezahlt wird: Miete, Versicherung, Büromaterial.">
      <CompanyExpenses company={company} name={name} /></Card>);
  return (
    <>
      <SectionSep label="Geld" icon={Coins} jump />
      <TileRow cols="6-6">
        <Card title="Kunden schulden uns" icon={Receipt} wide anchor="offene-posten" info="Offene Posten: jede Rechnung, die noch nicht ganz bezahlt ist.">
          <OpenItems company={company} /></Card>
        <Card title="Wir schulden Lieferanten" icon={Truck} wide anchor="lieferanten" info="Offene Lieferantenrechnungen, an Aufträgen und an der Gesellschaft.">
          <Payables company={company} /></Card>
      </TileRow>
      {isAdmin ? <>
        <TileRow cols={bankFile ? '8-4' : undefined}>
          <Card title="Bank" icon={Landmark} wide todo={{ part: 'bank', objectId: company }}><BankAccounts company={company} /></Card>
          {bankFile}
        </TileRow>
        {operator ? <TileRow cols="6-6">
          {spending}
          <Card title="Kurse" icon={ArrowLeftRight} wide todo={{ part: 'geld', objectId: company }}><Rates /></Card>
        </TileRow> : spending}
      </> : (
        <TileRow cols="8-4">
          {spending}
          <TileStack>{bankFile}<Card title="Bücher" icon={BookOpen}><Books company={company} isAdmin={false} /></Card></TileStack>
        </TileRow>
      )}
    </>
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
