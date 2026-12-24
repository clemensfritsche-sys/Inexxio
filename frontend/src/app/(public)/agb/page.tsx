import type { Metadata } from 'next';
import { LegalPage } from '@/components/beleg/legal-page';
import { ShellLanguage } from '@/components/layout/site-shell';

/** **Die AGB** (`/agb`) – als A4-Dokument in der Vorlage aller Belege. */
export const metadata: Metadata = {
  title: 'Allgemeine Geschäftsbedingungen',
};

export default function Page() {
  return (
    <>
      <ShellLanguage />
      <LegalPage kind="agb" />
    </>
  );
}
