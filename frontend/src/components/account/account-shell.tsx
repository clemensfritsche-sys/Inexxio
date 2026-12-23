'use client';

/**
 * **Mein Konto – EINE ruhige Seite** (Entwurf «Mein Konto» A, Oktober 2026).
 *
 * Kopf wie die Website (`StageHero`): der Name als grosses, leises Wort, davor die Person,
 * darunter E-Mail und Benutzernummer und – solange etwas fehlt – ein Glas-Knopf, der genau das
 * Erste nennt, was fehlt. Darunter eine Glas-Leiste mit Sprungmarken, dann die Abschnitte
 * (Person · Adressen · Firma · Newsletter · Sicherheit). Vorher: zwei Reiter, Seitenleiste
 * und ein eigener Handy-Zweig – jetzt eine Anordnung, die das CSS schmal stapelt.
 */

import { useEffect, useRef, useState } from 'react';
import { useFollow } from '@/lib/use-follow';
import type { UserProfile, UserProfileUpdate } from '@/types';
import { userDisplayName, formatObjectId } from '@/lib/utils';
import { isStaff } from '@/lib/record-status';
import { useProfileCompletion } from '@/lib/use-profile-completion';
import { ProfileSection } from './sections/profile-section';
import { SecuritySection } from './sections/security-section';
import { PaySection, useFormerPay } from './sections/pay-section';
import { Skeleton } from '@/components/erp/skeleton';
import { IdentText } from '@/components/erp/ident-text';
import { useT, type T } from '@/lib/lang';
import { SEP } from '@/lib/words';

interface Props {
  profile: UserProfile | null;
  isLoading: boolean;
  onSave: (data: UserProfileUpdate) => Promise<void>;
}

const NAV = (t: T, staff: boolean) => [
  { id: 'person', label: t('Person') },
  { id: 'adressen', label: t('Adressen') },
  { id: 'firma', label: t('Firma') },
  { id: 'newsletter', label: t('Newsletter') },
  ...(staff ? [{ id: 'lohn', label: t('Lohn') }] : []),
  { id: 'sicherheit', label: t('Sicherheit') },
];
const SECTIONS = ['person', 'adressen', 'firma', 'newsletter', 'lohn', 'sicherheit'];

/** Die Wörter der Pflichtangaben (Schlüssel vom Server, `people.missing_fields`). */
const FIELD_WORD = (t: T): Record<string, string> => ({
  first_name: t('Vorname'), last_name: t('Nachname'), phone: t('Telefon'),
  date_of_birth: t('Geburtsdatum'), addresses: t('Adresse'),
});

/** Profilbild oder Initialen auf Rot, im Ring. */
function Avatar({ profile, name }: { profile: UserProfile; name: string }) {
  const initials = name ? name.split(' ').map((n) => n[0]).join('').toUpperCase().slice(0, 2) : '?';
  return (
    <div className="kt-av">
      <span>
        {profile.photo_url
          // eslint-disable-next-line @next/next/no-img-element
          ? <img src={profile.photo_url} alt={name} />
          : initials}
      </span>
    </div>
  );
}

/** Welcher Abschnitt gerade oben steht – die Leiste zeigt ihn als weisse Fläche. */
function useActiveSection(ready: boolean): string {
  const [active, setActive] = useState(SECTIONS[0]);
  useEffect(() => {
    const seen = new Map<string, boolean>();
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) seen.set(e.target.id, e.isIntersecting);
      const first = SECTIONS.find((id) => seen.get(id));
      if (first) setActive(first);
    }, { rootMargin: '-40% 0px -55% 0px' });
    for (const id of SECTIONS) {
      const el = document.getElementById(id);
      if (el) io.observe(el);
    }
    return () => io.disconnect();
  }, [ready]);
  return active;
}

export function AccountShell({ profile, isLoading, onSave }: Props) {
  const completion = useProfileCompletion(profile);
  const active = useActiveSection(!!profile);
  const bar = useRef<HTMLElement>(null);
  useFollow(bar, active);
  const t = useT();
  const former = useFormerPay(!!profile && !isStaff(profile.role));

  if (isLoading || !profile) {
    return (
      <div style={{ maxWidth: 720, margin: '0 auto', padding: '48px 16px' }}>
        {isLoading && <Skeleton block={96} lines={6} label={t('Konto wird geladen')} />}
      </div>
    );
  }

  const name = userDisplayName(profile);
  const word = name || t('Mein Konto');
  const number = profile.object_id != null ? formatObjectId(profile.object_id) : '';
  const next = completion.missing[0];
  const tone = completion.percentage === 100 ? 'var(--success)' : 'var(--fg-1)';

  return (
    <div className="kt">
      <header className="kt-hero">
        {/* Der Name IST die Überschrift – gross und leise hinter der Person. Die Schriftgrösse
            folgt der Länge (`--n` ganze Zeile, `--w` längstes Wort, schmal bricht er um). */}
        <h1 className="kt-word" style={{
          '--n': word.length, '--w': Math.max(...word.split(' ').map((w) => w.length)),
        } as React.CSSProperties}>{word}</h1>
        <Avatar profile={profile} name={name} />
        <p className="kt-meta">
          <span>{profile.email}</span>
          {number && <>{SEP}<span>{t('Benutzernummer')} <b><IdentText text={number} /></b></span></>}
        </p>
        {next && (
          <p className="kt-todo">
            <span className="kt-ring" aria-hidden
              style={{ background: `conic-gradient(${tone} 0 ${completion.percentage}%, var(--border-1) ${completion.percentage}% 100%)` }} />
            {t('Profil zu {p} % vollständig', { p: completion.percentage })} – <a href={`#${next.anchor}`}>{t('{feld} ergänzen', { feld: FIELD_WORD(t)[next.key] ?? next.label })}</a>
          </p>
        )}
      </header>

      <nav ref={bar} className="kt-nav" aria-label={t('Konto')}>
        <div>
          {NAV(t, isStaff(profile.role) || former).map((n) => (
            <a key={n.id} href={`#${n.id}`} aria-current={active === n.id ? 'true' : undefined}>{n.label}</a>
          ))}
        </div>
      </nav>

      <div className="kt-wrap">
        {/* Personal (Admin wie Mitarbeiter) sieht seine Anstellung und ändert seine
            Gesellschaft nicht selbst – dieselbe Frage wie überall: `isStaff`. */}
        <ProfileSection profile={profile} onSave={onSave} isStaff={isStaff(profile.role)} />
        {/* Lohn für Personal – die Personalangaben meldet die Person selbst; nach dem Austritt
            bleiben die Papiere und das Lohnkonto (`former`). */}
        {(isStaff(profile.role) || former) && <PaySection former={former} />}
        <SecuritySection profile={profile} />
      </div>
    </div>
  );
}
