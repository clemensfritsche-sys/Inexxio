'use client';

import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { LANGUAGES, type Language } from '@/components/erp/languages';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import type { OrderMoney as Money } from '@/types';

const OPTIONS = (Object.keys(LANGUAGES) as Language[]).map((l) => ({ value: l, label: LANGUAGES[l] }));

/** Die Sprache in einem Wort – `null`, wenn sie Deutsch ist (dann steht sie nirgends). */
export const languageWord = (money: Money): string | null =>
  (money.language === 'de' ? null : LANGUAGES[money.language as Language] ?? money.language);

/**
 * ►►► **Die Sprache der Papiere** – vorbelegt mit der Sprache der Person, immer änderbar (auch nach Offerte, Zusage und
 * Rechnung): was ausgestellt ist, bleibt; das nächste Papier und seine Mail folgen. ◄◄◄
 */
export function LanguageChoice({ order, money }: { order: number; money: Money }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht geändert.');
  const pick = async (v: string) => {
    if (v === money.language) return;
    const res = await run(() => api.setOrderLanguage(order, v as Language));
    if (res) qc.setQueryData(qk.orderMoney(order), res);
  };
  return (
    <div>
      <Label>Sprache der Papiere</Label>
      <Segmented value={money.language} disabled={busy} onChange={(v) => void pick(v)} options={OPTIONS}
        tip="Gilt für das nächste Papier und seine Mail. Ausgestellte bleiben, wie sie sind." />
      {error && <ErrorText msg={error} />}
    </div>
  );
}
