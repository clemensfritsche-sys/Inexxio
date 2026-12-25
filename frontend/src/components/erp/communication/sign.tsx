'use client';

import { LockKeyhole } from 'lucide-react';
import { signOf } from '@/lib/mail-sign';
import { useMe } from '@/lib/use-me';

/** ►► **«Nur du» oder «Vertraulich»** – Schloss und Wort, immer vor dem Betreff (`lib/mail-sign`); sehen sie alle, steht nichts. ◄◄ */
export function MailSign({ m }: { m: Parameters<typeof signOf>[0] }) {
  const sign = signOf(m, useMe()?.object_id ?? null);
  if (!sign) return null;
  return <span className="erp-sign" data-tip={sign.tip}><LockKeyhole size={14} aria-hidden />{sign.word}</span>;
}
