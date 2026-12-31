'use client';

import { CircleCheck, Clock, HandCoins } from 'lucide-react';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import { day } from '@/lib/when';
import { MONEY_STATES, lookup } from '@/lib/vocab';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { StatusBadge } from '@/components/erp/fields';
import { Amount } from '@/components/erp/ui/ledger';
import type { OrderMoney as Money } from '@/types';

/**
 * ►►► **Der Stand des Geldes** ◄◄◄ – «Offen CHF … von …», bezahlt, fällig seit. Steht am Punkt «Bezahlt» der Linie; ohne
 * Geldpunkte (Verrechnung «Keine Rechnung») in der Kachel «Geld». Alles vom Server – hier wird nur gezeigt.
 */

/** Der Zustand als Etikett: beglichen grün, sonst gelb (offen, teilweise, überzahlt – es ist etwas zu tun). */
const STATE_ICON = { open: Clock, partial: Clock, settled: CircleCheck, overpaid: HandCoins } as const;
function stateCfg(state: string): StatusCfg | null {
  const label = lookup(MONEY_STATES, state);
  if (!label) return null;
  const tone = state === 'settled' ? TONE.done : TONE.pending;
  return { label, ...tone, icon: STATE_ICON[state as keyof typeof STATE_ICON] };
}

/** Nichts offen – **wovon**? Vor der Schlussrechnung ist erst die Anzahlung oder ein Teil bezahlt, nicht der Auftrag. */
export function settledWord(money: Money): string {
  if (money.stage === 'invoiced' || money.cancelled) return 'beglichen';
  const live = money.invoices.filter((i) => i.state !== 'credited');
  if (live.some((i) => i.kind === 'deposit')) return 'Anzahlung bezahlt';
  return live.length ? 'Teilrechnung bezahlt' : 'im Voraus bezahlt';
}

/** Derselbe Stand in einer Zeile – im zugeklappten Abschnitt. */
export function moneyText(money: Money): string {
  const of = (v: string) => `${money.currency} ${formatAmount(v)}`;
  if (!money.state) return joined([`Total ${of(money.gross)}`, money.lines.length ? 'noch nichts gestellt' : 'noch keine Position']);
  const open = Number(money.open);
  const said = open < 0 ? `Zu viel bezahlt ${of(money.open.replace('-', ''))}` : open > 0.05 ? `Offen ${of(money.open)}` : settledWord(money);
  return joined([said[0].toUpperCase() + said.slice(1), money.overdue && money.due ? `fällig seit ${day(money.due)}` : null]);
}

/** **Die Zeile Geld**: offen von Total (bzw. das Total, solange nichts gestellt ist), bezahlt, fällig. */
export function Balance({ money }: { money: Money }) {
  const cur = money.currency;
  const open = Number(money.open);
  const stand = money.state ? stateCfg(money.state) : null;
  const cfg = stand && money.state === 'settled' ? { ...stand, label: settledWord(money) } : stand;
  const big = { size: 20, weight: 700 } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px 10px', flexWrap: 'wrap' }}>
        {money.state ? <>
          <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>{open < 0 ? 'Zu viel bezahlt' : 'Offen'}</span>
          <Amount value={open < 0 ? money.open.replace('-', '') : money.open} currency={cur} {...big} />
          <span style={{ fontSize: 13, color: 'var(--fg-3)', whiteSpace: 'nowrap' }}>
            von <Amount value={money.gross} currency={cur} size={13} weight={500} /></span>
        </> : <>
          <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>Total</span>
          <Amount value={money.gross} currency={cur} {...big} />
        </>}
        {cfg && <span style={{ alignSelf: 'center' }}><StatusBadge cfg={cfg} size={11} /></span>}
      </div>
      <div style={{ display: 'flex', gap: '2px 12px', flexWrap: 'wrap', fontSize: 12.5, color: 'var(--fg-3)' }}>
        {!money.state && <span>noch nichts gestellt</span>}
        {Number(money.paid) > 0 && (
          <span>bezahlt <Amount value={money.paid} currency={cur} size={12.5} weight={500} /></span>
        )}
        {money.overdue && money.due
          ? <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>fällig seit {day(money.due)}</span>
          : money.due && open > 0.05 && <span>zahlbar bis {day(money.due)}</span>}
      </div>
    </div>
  );
}
