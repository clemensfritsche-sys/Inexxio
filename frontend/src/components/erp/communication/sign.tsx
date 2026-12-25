'use client';

import { ChevronDown, LockKeyhole } from 'lucide-react';
import { signOf, type Sign } from '@/lib/mail-sign';
import { useMe } from '@/lib/use-me';

/** ►► **«Nur du» oder «Vertraulich»** – Schloss und Wort, immer vor dem Betreff (`lib/mail-sign`); sehen sie alle, steht nichts. ◄◄ */
export function MailSign({ m, change }: { m: Parameters<typeof signOf>[0]; change?: Change }) {
  const sign = signOf(m, useMe()?.object_id ?? null);
  return sign && <SignBadge sign={sign} change={change} />;
}

/** **Das Zeichen ist auch der Knopf** (U97): wer den Kreis ändern darf, tut es hier – dasselbe Zeichen mit Pfeil. Wer es
 *  nicht darf, sieht es ohne. */
type Change = { tip: string; open: boolean; onClick: () => void };
export function SignBadge({ sign, change }: { sign: Sign; change?: Change }) {
  const face = <><LockKeyhole size={14} aria-hidden />{sign.word}</>;
  if (!change) return <span className="erp-sign" data-tip={sign.tip}>{face}</span>;
  return (
    <button type="button" className="erp-sign is-button erp-reach" data-tip={`${sign.tip}\n${change.tip}`} data-tip-list=""
      aria-label={`${sign.word}: ändern, wer es sieht`} aria-expanded={change.open} onClick={change.onClick}>
      {face}<ChevronDown size={13} aria-hidden /></button>
  );
}
