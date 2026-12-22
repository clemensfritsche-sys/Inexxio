'use client';

import { createContext, useContext } from 'react';
import type { CSSProperties, ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';

/**
 * **Die Knöpfe des ERP** – Symbol-Knopf, Leiste, Stufen-Handlung. Allgemein, nicht an den
 * Prozess gebunden: Lohn, Zeit, Zahlungen, Feed und Beleg lesen sie. Die Regeln aus
 * `docs/design-system/README.md`, hier **einmal** angewendet.
 */

/**
 * **Die Höhen der Knöpfe eines Moduls** – an einer Stelle. `row` sitzt in einer
 * Tabellenzeile, `inline` in einer Handlungsleiste, `main`/`stage` ist die eine Handlung,
 * die eine Karte bzw. eine Stufe abschliesst.
 */
export const ACT_H = { row: 26, inline: 30, main: 34, stage: 42 } as const;

/**
 * **Ein Knopf ist ein Symbol, und beim Zeigen klappt sein Name daneben auf** (`.ix-tuck`) –
 * nur in einer Leiste, die nicht umbricht (`.ix-actions`). **In einer Zeile (`InRow`) klappt er
 * nicht aus**, der Name steht in der Blase. Der `tip` hängt an einer Hülle, weil ein gesperrter
 * Knopf den Zeiger nicht in jedem Browser meldet.
 *
 * ►► **Die eine schwarze Handlung trägt ihr Wort** (`tone="primary"`, Inhaber 21.12.2026, B8): Symbol und Name
 * stehen immer da – auch in einer Zeile und am Handy, wo es kein Zeigen gibt. Alle übrigen bleiben Symbol, ausser
 * ihr Symbol allein liesse raten (`worded`). ◄◄
 */
const InRow = createContext(false);

export function ActionButton({
  icon: Icon, label, tone = 'neutral', height = ACT_H.row, square, worded, tip, disabled, onClick,
}: {
  icon: LucideIcon;
  /** Was der Knopf tut – das Wort, das beim Zeigen daneben aufklappt, und das `aria-label`. */
  label: string;
  tone?: 'primary' | 'neutral' | 'danger';
  height?: number;
  /** **Ein Quadrat** – über `--actbtn-w`, weil ein Inline-`width` das Ausklappen verhinderte. */
  square?: boolean;
  /** Das Wort steht immer da – wo man es am Handy sonst raten müsste («Nehmen», «Ohne Scan», «Sperren»). */
  worded?: boolean;
  /** Ein **Grund**, keine zweite Beschriftung – als Blase an der Hülle. */
  tip?: string;
  disabled?: boolean;
  onClick: () => void;
}) {
  const steady = useContext(InRow);
  if (tone === 'primary' || worded) {
    const button = (
      <button type="button" disabled={disabled} onClick={onClick} className={`erp-actbtn erp-actbtn-${tone} erp-actbtn-worded`}
        style={{ height }}>
        <Icon size={13} />{label}
      </button>
    );
    return tip ? <span data-tip={tip} className="inline-flex">{button}</span> : button;
  }
  const button = (
    <button type="button" disabled={disabled} onClick={onClick}
      className={`erp-actbtn erp-actbtn-${tone} erp-actbtn-icon${steady ? '' : ' ix-tuck'}`}
      style={square
        ? ({ height, '--actbtn-w': `${height}px` } as CSSProperties)
        : { height }}
      aria-label={label}>
      <Icon size={13} />
      {!steady && <span className="ix-tuck-name">{label}</span>}
    </button>
  );
  const bubble = steady ? (tip ? `${label} — ${tip}` : label) : tip;
  return bubble ? <span data-tip={bubble} className="inline-flex">{button}</span> : button;
}

/** **Knöpfe, die ihre Breite behalten** – für eine Leiste, die umbrechen darf (Name in der Blase). */
export function Steady({ children }: { children: ReactNode }) {
  return <InRow.Provider value>{children}</InRow.Provider>;
}

/** Die Knöpfe **am Ende** ihrer Zeile – siehe `LedgerRow`. Sie behalten ihre Breite (`InRow`). */
export function RowActions({ children }: { children: ReactNode }) {
  return (
    <InRow.Provider value>
      <span className="ix-rowactions ix-actions" style={{ flex: 'none', marginLeft: 'auto' }}>
        {children}
      </span>
    </InRow.Provider>
  );
}

/* **Eine Rückfrage gibt es nicht**: die Sicherheit kommt aus den Guards, nicht aus einem
 * zusätzlichen Klick. */

/** **Die Handlung, die eine Sache eine Stufe weiterbringt**: volle Breite, 42 px (Beleg, Zeiterfassung). */
export function StageAction({ icon: Icon, label, disabled, onClick }: {
  icon: LucideIcon;
  label: string;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <button type="button" className="erp-actbtn erp-actbtn-primary w-full"
      disabled={disabled} style={{ height: ACT_H.stage, fontSize: 14 }} onClick={onClick}>
      <Icon size={16} /> {label}
    </button>
  );
}
