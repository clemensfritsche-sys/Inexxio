'use client';

/**
 * **Lohn** – im Konto meldet Personal seine Personalangaben selbst (AHV-Nummer, Lohnkonto,
 * Zivilstand, Kinder …) und sieht ihren Stand: gemeldet · bestätigt. Dieselbe Ansicht wie im
 * ERP-Abschnitt «Lohn» (`components/erp/pay/staff-facts`), über den Selbstbedienungs-Pfad
 * (`/auth/me/staff-facts`); was nur die Administration einträgt, steht hier nicht. Nur für
 * Personal – wer nicht angestellt ist, hat keinen Lohn. Darunter die eigenen Lohnabrechnungen
 * (`/auth/me/pay`, dieselbe Ansicht wie im ERP, `pay-slips`) und die Spesenquittungen – ablegen
 * über denselben Dokument-Entwurf wie im ERP, bestätigt von der Administration (`pay-time`).
 *
 * **Nach dem Austritt** (`former`: kein Personal mehr, aber Lohnpapiere) bleiben die Papiere; melden
 * kann die Person nur noch ihr Lohnkonto (der Server lässt nur `iban` zu), Spesen nicht mehr.
 */
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { KtSection } from '@/components/form/kt-section';
import { ErrorText } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { StaffFacts } from '@/components/erp/pay/staff-facts';
import { PaySlips } from '@/components/erp/pay/pay-slips';
import { PayExpenses } from '@/components/erp/pay/pay-time';
import { rejection } from '@/components/erp/pay/pay-ui';
import { api } from '@/lib/api';
import { useT } from '@/lib/lang';
import { qk } from '@/lib/queries';
import type { StaffFactIn } from '@/types';

/** Ist die Person ausgetreten, hat aber Lohnpapiere? – gefragt nur, wenn sie kein Personal ist. */
export function useFormerPay(ask: boolean) {
  const { data } = useQuery({
    queryKey: qk.paySlips('me'),
    queryFn: ({ signal }) => api.myPay({ signal }),
    enabled: ask,
    meta: { what: 'Lohnabrechnungen' },
  });
  return ask && !!data && data.slips.length > 0;
}

export function PaySection({ former = false }: { former?: boolean }) {
  const t = useT();
  const qc = useQueryClient();
  const { data, error } = useQuery({
    queryKey: qk.pay('me'),
    queryFn: ({ signal }) => api.myStaffFacts({ signal }),
    meta: { what: t('Personalangaben') },
  });
  const slips = useQuery({
    queryKey: qk.paySlips('me'),
    queryFn: ({ signal }) => api.myPay({ signal }),
    meta: { what: t('Lohnabrechnungen') },
  });
  const write = async (body: StaffFactIn): Promise<unknown> => {
    try {
      qc.setQueryData(qk.pay('me'), await api.reportStaffFact(body));
      return null;
    } catch (e) {
      return e;
    }
  };
  return (
    <KtSection id="lohn" title={t('Lohn')}
      text={former
        ? t('Ihre Lohnpapiere bleiben hier. Ändert Ihr Lohnkonto, melden Sie es – die Administration bestätigt.')
        : t('Was die Lohnabrechnung von Ihnen braucht. Sie melden es, die Administration bestätigt – erst dann gilt es.')}>
      {data
        ? <StaffFacts view={data} onWrite={write} only={former ? ['iban'] : undefined} />
        : error
          ? <ErrorText msg={rejection(error, t('Keine Verbindung – nicht geladen.')).msg ?? t('Nicht geladen.')} />
          : <Skeleton lines={6} label={t('Personalangaben werden geladen')} />}
      {slips.data
        ? <div style={{ display: 'grid', gap: 24, marginTop: 24 }}>
            <PaySlips view={slips.data} />
            {!former && <PayExpenses view={slips.data}
              onFiled={() => { void qc.invalidateQueries({ queryKey: qk.paySlips('me') }); }} />}
          </div>
        : !slips.error && <Skeleton lines={2} label={t('Lohnabrechnungen werden geladen')} />}
    </KtSection>
  );
}
