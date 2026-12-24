'use client';

/**
 * **Der Schutz von `/erp` und `/konto` – EIN Bauteil.** Ohne Anmeldung zur Anmeldung
 * (`/login?from=…`). Mit `staffOnly` darf nur Personal hinein (`isStaff`); wer nicht darf, landet
 * im Konto, nie auf «/» (`lib/login-target`). Den Token holt der API-Client je Anfrage.
 */
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { onAuthChange } from '@/lib/firebase';
import { api, loginEnded } from '@/lib/api';
import { toLogin } from '@/lib/login-target';
import { isStaff } from '@/lib/record-status';
import { cachedRole, rememberRole } from '@/lib/account-cache';
import { Skeleton } from '@/components/erp/skeleton';
import { useT } from '@/lib/lang';

export function AuthGate({ staffOnly = false, children }: {
  /** Nur Personal (admin, employee) – sonst ins Konto. */
  staffOnly?: boolean;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const t = useT();

  useEffect(() => {
    let checked: string | null = null;   // je Person EINMAL – der Token erneuert sich stündlich
    return onAuthChange(async (user) => {
      if (!user) {
        checked = null;
        toLogin(router.replace);
        return;
      }
      if (checked === user.uid) return;
      checked = user.uid;
      if (staffOnly) {
        const enter = await mayEnter();
        if (enter === 'ended') return;      // wird gerade abgemeldet – dann geht es zur Anmeldung
        if (!enter) { router.replace('/konto'); return; }
      }
      setLoading(false);
    });
  }, [router, staffOnly]);

  if (loading) {
    return (
      <div style={{ minHeight: MAIN_H, maxWidth: 880, margin: '0 auto', padding: 24 }}>
        <Skeleton rows={6} label={t('Anmeldung wird geprüft')} />
      </div>
    );
  }
  return <>{children}</>;
}

/**
 * ►►► **Ins ERP darf, wer im Haus arbeitet** – zwei Rollen, wie im Backend. Ohne Antwort gilt
 * der letzte bekannte Stand; ein unbekannter ist keiner. `ended`: die Anmeldung gilt nicht mehr.
 */
async function mayEnter(): Promise<boolean | 'ended'> {
  try {
    const { role } = await api.getMe();
    rememberRole(role);
    return isStaff(role);
  } catch (e) {
    return loginEnded(e) ? 'ended' : isStaff(cachedRole());
  }
}

/** Die Höhe der Fläche zwischen Kopf und Fuss – Ladeanzeige und Inhalt gleich. */
export const MAIN_H = 'calc(100vh - var(--site-header-h) - 280px)';
