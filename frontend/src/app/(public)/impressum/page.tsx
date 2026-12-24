import type { Metadata } from 'next';
import { ShellLanguage } from '@/components/layout/site-shell';
import { LegalPage } from '@/components/beleg/legal-page';

/** **Das Impressum** (`/impressum`) – als A4-Dokument, wie die AGB. */
export const metadata: Metadata = {
  title: 'Impressum',
};

export default function Page() {
  return <><ShellLanguage /><LegalPage kind="impressum" /></>;
}
