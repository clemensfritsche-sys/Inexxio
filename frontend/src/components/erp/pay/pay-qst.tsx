'use client';

/**
 * ►►► **Quellensteuer und AHV-Akonto im Lohnlauf** – nur der Admin (Durchlauf 2a). ◄◄◄
 *
 * Je Kanton aus den Sätzen (`Rates.qst`) die **Tarifdatei** des Jahres – ein Pflichtfeld
 * `company.qst_tariff` am Teil `qst:<Kanton>-<Jahr>` (ohne sie hält der Lauf an) – und die
 * **Abrechnung** der Periode, in die der gewählte Monat fällt (eine neue Fassung löst die vorige ab).
 * Darunter das **AHV-Akonto** dieser Periode als bezahlt melden. Welche Periode gilt (Monat oder
 * Quartal), sagen die Sätze; was fällig ist, steht als Aufgabe am Abschnitt.
 */
import { useState } from 'react';
import { useQueries, useQuery } from '@tanstack/react-query';
import { Check, FileSpreadsheet } from 'lucide-react';
import { DocumentField } from '@/components/erp/document-field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { api } from '@/lib/api';
import { qk, useDocumentsOf } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { monthTitle } from '@/lib/when';
import type { DocumentDetail } from '@/types';
import { Sect } from '../time/time-ui';
import { DocLink } from './pay-ui';

type Canton = Parameters<typeof api.payQst>[1]['canton'];
interface QstSetting { canton: string; period: string }
const TARIFF = 'company.qst_tariff';

/** Die Periode eines Monats: «2027-03» oder «2027-Q1» – und wie sie heisst. */
function periodOf(month: string, monthly: boolean): { key: string; word: string } {
  if (monthly) return { key: month, word: monthTitle(month) };
  const [y, m] = month.split('-').map(Number);
  const q = Math.floor((m - 1) / 3) + 1;
  return { key: `${y}-Q${q}`, word: `${q}. Quartal ${y}` };
}

/** Welches Dokument im Pflichtfeld am Teil steht – die Kacheln nennen das Feld, die Referenz den Teil. */
function useFieldDocument(company: number, field: string, part: string): number | null {
  const docs = (useDocumentsOf(company).data ?? []).filter((d) => (d.fields ?? []).includes(field));
  const details = useQueries({
    queries: docs.map((d) => ({
      queryKey: qk.document(d.object_id),
      queryFn: ({ signal }: { signal: AbortSignal }) => api.getDocument(d.object_id, { signal }),
      meta: { what: 'Tarifdatei' },
    })),
  });
  const hit = details.map((q) => q.data).find((d?: DocumentDetail) =>
    d?.refs?.some((r) => r.object_id === company && r.field === field && r.part === part));
  return hit?.object_id ?? null;
}

function CantonQst({ company, month, setting }: { company: number; month: string; setting: QstSetting }) {
  const year = month.slice(0, 4);
  const part = `qst:${setting.canton}-${year}`;
  const tariff = useFieldDocument(company, TARIFF, part);
  const period = periodOf(month, setting.period === 'monthly');
  const { busy, error, run } = useAction();
  const [made, setMade] = useState<{ nr: number; name: string } | null>(null);
  const report = () => run(async () => {
    const d = await api.payQst(company, { canton: setting.canton as Canton, month });
    setMade({ nr: d.object_id, name: d.name });
  });
  return (
    <div style={{ display: 'grid', gap: 10 }}>
      <DocumentField value={tariff} label={`Tarif ${setting.canton} ${year}`} field={`Tarifdatei ${setting.canton} ${year}`}
        target={{ object_id: company, part, field: TARIFF, extra: {}, label: 'Gesellschaft', lock: `Tarif ${setting.canton} ${year}` }}
        seed={{ art: 'Quellensteuer-Tarif' }} />
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={report}
          data-tip={`Die Abrechnung ${setting.canton} für ${period.word} – eine neue Fassung löst die vorige ab.`}>
          <FileSpreadsheet size={15} />Abrechnung {period.word}</button>
        {made && <DocLink nr={made.nr} label={made.name} />}
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

function Akonto({ company, month, monthly }: { company: number; month: string; monthly: boolean }) {
  const period = periodOf(month, monthly);
  const { busy, error, run } = useAction();
  const [done, setDone] = useState<string | null>(null);
  return (
    <Sect title="AHV-Akonto" info="Die Akontozahlung an die Ausgleichskasse – gemeldet, sobald sie bezahlt ist; damit fällt die Aufgabe weg.">
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
          onClick={() => run(async () => { await api.payAkonto(company, period.key); setDone(period.key); })}>
          <Check size={15} />Bezahlt für {period.word}</button>
        {done === period.key && <Quiet>Gemeldet.</Quiet>}
      </div>
      {error && <ErrorText msg={error} />}
    </Sect>
  );
}

export function PayQst({ company, month }: { company: number; month: string }) {
  const { data } = useQuery({
    queryKey: qk.payRates(company),
    queryFn: ({ signal }) => api.payRates(company, { signal }),
    meta: { what: 'Lohn-Sätze' },
  });
  const rates = data?.current as { qst?: QstSetting[]; ahv_akonto_monthly?: boolean } | null | undefined;
  if (!rates) return null;
  const cantons = rates.qst ?? [];
  return (
    <>
      <Sect title="Quellensteuer" info="Je Kanton die Tarifdatei der ESTV für das Jahr und die Abrechnung je Periode.">
        {cantons.length
          ? cantons.map((s) => <CantonQst key={s.canton} company={company} month={month} setting={s} />)
          : <Quiet>Kein Kanton in den Sätzen.</Quiet>}
      </Sect>
      <Akonto company={company} month={month} monthly={!!rates.ahv_akonto_monthly} />
    </>
  );
}
