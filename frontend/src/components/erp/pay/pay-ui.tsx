'use client';

/**
 * ►►► **Kleinteile der Lohnbuchhaltung** – Ja/Nein als Feld und die Abweisung des Servers je
 * Feld. ◄◄◄ Gebraucht von Anstellung, Personalangaben (ERP und Konto) und Lohn-Sätzen.
 */
import type { ReactNode } from 'react';
import { FileText } from 'lucide-react';
import { Segmented } from '@/components/erp/controls';
import { useErpNav } from '@/components/erp/obj-id';
import { FieldFrame } from '@/components/form/field';
import { ApiError } from '@/lib/api';
import { useT } from '@/lib/lang';
import { formatObjectId } from '@/lib/utils';
import { monthTitle } from '@/lib/when';

/** **Das Wort je Art einer Abrechnung** (`wage_slips.kind`) – im Lohnlauf; im Konto geht es durch `t()`. */
export const SLIP_KIND = { regular: 'Lohnabrechnung', final: 'Schlussabrechnung', late: 'Nachlauf' } as const;

/** Ein Ja/Nein als zwei Knöpfe – mit Beschriftung, Hover und Abweisung wie jedes Feld. */
export function YesNo({ label, info, value, onChange, error, optional = false }: {
  label: string; info?: string; value: boolean | null; onChange: (v: boolean) => void; error?: string | null;
  /** Ohne Antwort gilt «nein» – die Angabe fehlt dann nicht. */
  optional?: boolean;
}) {
  const t = useT();
  return (
    <FieldFrame label={label} info={info} mark={value == null && !optional && 'missing'}
      note={error ? { text: error, tone: 'danger' } : null}>
      {() => (
        <Segmented value={value == null ? '' : value ? 'yes' : 'no'} onChange={(v) => onChange(v === 'yes')}
          options={[{ value: 'yes', label: t('Ja') }, { value: 'no', label: t('Nein') }]} />
      )}
    </FieldFrame>
  );
}

/** Die Abweisung des Servers: je Feld der Satz (`ApiError.fields`), sonst der eine Satz. */
export function rejection(e: unknown, offline: string): { msg: string | null; fields: Record<string, string> } {
  if (!(e instanceof ApiError) || e.code === 'offline') return { msg: offline, fields: {} };
  const fields = { ...(e.fields ?? {}) };
  if (e.field && !fields[e.field]) fields[e.field] = e.message;
  return { msg: Object.keys(fields).length ? null : e.message, fields };
}

export const NO_ERROR = { msg: null, fields: {} } as const;
export type Rejection = ReturnType<typeof rejection>;

/**
 * **Eine Zeile mit Wert und Stand** – oben was es ist und der Stand, darunter der Wert (darf
 * umbrechen) und der Stichtag; die Handlungen am Ende der zweiten Zeile (wie `LedgerRow`: in
 * Ruhe unsichtbar, auf Touch dauerhaft). Schmal bleibt so jedes Wort lesbar.
 */
export function FactLine({ title, state, value, date, actions }: {
  title: ReactNode; state: ReactNode; value?: ReactNode; date?: ReactNode; actions?: ReactNode;
}) {
  return (
    <div className="ix-row" style={{ display: 'grid', gap: 2, minWidth: 0 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
        <span style={{ fontSize: 13, color: 'var(--fg-2)', fontWeight: 500, minWidth: 0, overflowWrap: 'anywhere' }}>{title}</span>
        <span style={{ marginLeft: 'auto', flex: 'none' }}>{state}</span>
      </div>
      {(value || date || actions) && (
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '2px 8px', minWidth: 0, fontSize: 13 }}>
          {/* Was nicht bricht (eine IBAN), schiebt den Stichtag auf die nächste Zeile, statt ihn zu überdecken. */}
          <span className="tabular-nums" style={{ color: 'var(--fg-1)', flex: 1, minWidth: 'min-content', overflowWrap: 'anywhere' }}>{value}</span>
          {date && <span className="tabular-nums" style={{ color: 'var(--fg-4)', fontSize: 12, flex: 'none' }}>{date}</span>}
          {actions}
        </div>
      )}
    </div>
  );
}

/**
 * **Ein Dokument des Lohns** (Lohnabrechnung, Zahlungsdatei, QST-Abrechnung) – im ERP öffnet ein
 * Klick den Datensatz (`useErpNav`), im Konto der Link des Papiers (`url`, auch nach dem Austritt),
 * sonst ins ERP (`?open=`).
 */
export function DocLink({ nr, label, tip, url }: {
  nr: number; label: ReactNode; tip?: string;
  /** Ausserhalb des ERP (Konto): der Link des Papiers vom Server (`SlipOut.url`, `/dokument?t=…`). */
  url?: string | null;
}) {
  const nav = useErpNav();
  const style = { display: 'inline-flex', alignItems: 'center', gap: 5, background: 'none', border: 'none', padding: 0,
    cursor: 'pointer', font: '500 12.5px var(--font-body)', color: 'var(--accent-ink)', textDecoration: 'none',
    minWidth: 0, maxWidth: '100%' } as const;
  const inner = <><FileText size={13} aria-hidden style={{ flex: 'none' }} /><span className="truncate">{label}</span></>;
  const tipAttr = { 'data-tip': tip ?? `Dokument ${formatObjectId(nr)} öffnen` };
  return nav
    ? <button type="button" onClick={(e) => { e.stopPropagation(); nav(nr); }} style={style} {...tipAttr}>{inner}</button>
    : <a href={url ?? `/erp?open=${nr}`} style={style} {...tipAttr}>{inner}</a>;
}

/** Ein Monat als «JJJJ-MM», `n` Monate nach `month` (auch zurück). */
function shiftMonth(month: string, n: number): string {
  const [y, m] = month.split('-').map(Number);
  const d = new Date(y, m - 1 + n, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/** Die Monate zur Wahl – die neusten zuerst, von `ahead` voraus bis `back` zurück. */
export function monthChoices(around: string, back = 12, ahead = 2): { value: string; label: string }[] {
  return Array.from({ length: back + ahead + 1 }, (_, i) => shiftMonth(around, ahead - i))
    .map((m) => ({ value: m, label: monthTitle(m) }));
}
