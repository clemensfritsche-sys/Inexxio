'use client';

/**
 * **Lohn** – im Konto meldet Personal seine Personalangaben selbst (AHV-Nummer, Lohnkonto,
 * Zivilstand, Kinder …) und sieht ihren Stand: gemeldet · bestätigt. Dieselbe Ansicht wie im
 * ERP-Abschnitt «Lohn» (`components/erp/pay/staff-facts`), über den Selbstbedienungs-Pfad
 * (`/auth/me/staff-facts`); was nur die Administration einträgt, steht hier nicht. Nur für
 * Personal – wer nicht angestellt ist, hat keinen Lohn.
 */
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { KtSection } from '@/components/form/kt-section';
import { ErrorText } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { StaffFacts } from '@/components/erp/pay/staff-facts';
import { rejection } from '@/components/erp/pay/pay-ui';
import { api } from '@/lib/api';
import { useT } from '@/lib/lang';
import { qk } from '@/lib/queries';
import type { StaffFactIn } from '@/types';

export function PaySection() {
  const t = useT();
  const qc = useQueryClient();
  const { data, error } = useQuery({
    queryKey: qk.pay('me'),
    queryFn: ({ signal }) => api.myStaffFacts({ signal }),
    meta: { what: t('Personalangaben') },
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
      text={t('Was die Lohnabrechnung von Ihnen braucht. Sie melden es, die Administration bestätigt – erst dann gilt es.')}>
      {data
        ? <StaffFacts view={data} onWrite={write} />
        : error
          ? <ErrorText msg={rejection(error, t('Keine Verbindung – nicht geladen.')).msg ?? t('Nicht geladen.')} />
          : <Skeleton lines={6} label={t('Personalangaben werden geladen')} />}
    </KtSection>
  );
}
