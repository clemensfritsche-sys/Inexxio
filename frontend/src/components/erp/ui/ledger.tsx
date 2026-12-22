'use client';

import type { ReactNode } from 'react';
import { formatAmount } from '@/lib/utils';
import { NOTHING } from '@/lib/when';
import { RowActions } from './action';

/** **Zeile und Betrag** – wie das ERP Geld und Zeit in Zeilen zeigt (Lohn, Zeit, Zahlungen, Beleg). */

/**
 * **DIE ZEILEN-GRAMMATIK — eine Zeile, fünf Plätze, immer dieselben.**
 *
 * ```
 * [ Identifikator ] [ Meta ] ······ [ Aktion ] [ Datum ] [ Betrag ]
 * ```
 *
 * * **Der Identifikator steht links** (Rechnungsnummer, Zahlungsart) – nichts davor.
 * * **Meta folgt in derselben Zeile** und gibt als Erstes Platz ab.
 * * **Die Aktionen** (`RowActions`) sind im Ruhezustand unsichtbar, bei Hover und Fokus
 *   da, auf einem Gerät ohne Zeiger dauerhaft (`.ix-row`/`.ix-rowactions`) – und
 *   **belegen ihren Platz immer** (`opacity`, kein `display`), sonst rutschte der Betrag
 *   unter dem Zeiger.
 * * **Das Datum** ist die zweite Zahl der Zeile und steht direkt links vom Betrag; es
 *   schrumpft nicht («20.8.2026» hat keine Umbruchstelle).
 * * **Der Betrag steht IMMER ganz rechts** – auf derselben Flucht in jeder Zeile, weil er
 *   das letzte Element ist.
 *
 * **Strikt einreihig**: was nicht passt, wird gekappt (Meta zuerst).
 */
export function LedgerRow({ ident, meta, actions, date, amount, tip }: {
  /** Was diese Zeile **ist** – Rechnungsnummer, Zahlungsart. */
  ident: ReactNode;
  /** Zusatzangaben – geben als Erstes Platz ab. */
  meta?: ReactNode;
  /** Korrekturen an **dieser** Zeile; sie erscheinen bei Hover und Fokus. */
  actions?: ReactNode;
  /** Datum bzw. Fälligkeit – direkt links vom Betrag, schrumpft nicht. */
  date?: ReactNode;
  /** Die Zahl. Sie steht rechts, tabellarisch, und rührt sich nie. */
  amount: ReactNode;
  /** Die Erklärung am Betrag – dort trägt die Farbe den Zustand. */
  tip?: string;
}) {
  return (
    <div className="ix-row flex items-baseline" style={{ gap: 10, minWidth: 0, flexWrap: 'nowrap' }}>
      <span className="truncate" style={{
        flex: '0 1 auto', minWidth: 0, fontSize: 12.5, color: 'var(--fg-2)',
      }}>{ident}</span>
      <span className="truncate" style={{
        flex: '1 1 auto', minWidth: 0, fontSize: 11.5, color: 'var(--fg-3)',
        fontVariantNumeric: 'tabular-nums',
      }}>{meta}</span>
      {actions && <RowActions>{actions}</RowActions>}
      {date != null && date !== '' && (
        <span style={{
          flex: 'none', marginLeft: actions ? undefined : 'auto',
          fontSize: 11.5, color: 'var(--fg-3)', textAlign: 'right',
          fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap',
        }}>{date}</span>
      )}
      <span style={{
        flex: 'none', font: '600 13px var(--font-body)',
        fontVariantNumeric: 'tabular-nums',
      }} {...(tip ? { 'data-tip': tip } : {})}>{amount}</span>
    </div>
  );
}

/**
 * **EIN Betrag — Zahl, Währung, Zustandsfarbe.** Die Währung ist ein Kind der Zahl und erbt
 * ihre Farbe; formatiert wird hier, sonst nirgends. `currency` darf ein Knoten sein (Wähler).
 */
export function Amount({ value, sign, currency, decimals = 2, color, size = 13, weight = 600,
                         tip, children }: {
  value?: string | number | null;
  /** Ein Vorzeichen vor der Zahl (`+` Einnahme, `−`/`-` Ausgabe) – nur, wo es eine Zahl gibt. */
  sign?: string;
  /** Der Code – oder der Wähler, wo er einer ist. Ohne Angabe steht nur die Zahl. */
  currency?: ReactNode;
  decimals?: number;
  /** Der Ampelton des Zustands; ohne Angabe die Schriftfarbe der Umgebung. */
  color?: string;
  size?: number;
  weight?: number;
  tip?: string;
  /** **Derselbe Betrag, nur eingegeben**: ein Feld statt der Zahl, die Währung bleibt als Suffix. */
  children?: ReactNode;
}) {
  return (
    <span {...(tip ? { 'data-tip': tip } : {})}
      className={children ? 'inline-flex items-baseline' : undefined}
      style={{
        color, font: `${weight} ${size}px var(--font-body)`,
        fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap',
      }}>
      {children ?? (value == null || value === '' ? NOTHING : `${sign ?? ''}${formatAmount(value, decimals)}`)}
      {currency != null && currency !== '' && (
        <span style={{ color: 'inherit', opacity: 0.72, fontSize: size - 1,
                       fontWeight: 500, marginLeft: 4, flex: 'none' }}>{currency}</span>
      )}
    </span>
  );
}

/** **Eine Zeile einer Rechnung** – Wort links, Franken rechts (Kosten eines Auftrags, das Jahr einer Gesellschaft, E14).
 *  `minus` = sie geht ab; `strong` = das Ergebnis, mit einer Linie darüber. */
export function SumLine({ label, value, minus = false, strong = false }: {
  label: string; value: string | number | null; minus?: boolean; strong?: boolean;
}) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 13, padding: '2px 0',
      ...(strong ? { fontWeight: 600, borderTop: '1px solid var(--border-1)', paddingTop: 6, marginTop: 2 } : { color: 'var(--fg-2)' }) }}>
      <span>{label}</span>
      <Amount value={value} sign={minus && Number(value) > 0 ? '−' : undefined} currency={value == null ? undefined : 'CHF'} weight={strong ? 700 : 500} />
    </div>
  );
}
