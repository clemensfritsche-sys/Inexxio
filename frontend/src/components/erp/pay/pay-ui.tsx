'use client';

/**
 * ►►► **Kleinteile der Lohnbuchhaltung** – Ja/Nein als Feld und die Abweisung des Servers je
 * Feld. ◄◄◄ Gebraucht von Anstellung, Personalangaben (ERP und Konto) und Lohn-Sätzen.
 */
import type { ReactNode } from 'react';
import { Segmented } from '@/components/erp/controls';
import { FieldFrame } from '@/components/form/field';
import { ApiError } from '@/lib/api';
import { useT } from '@/lib/lang';

/** Ein Ja/Nein als zwei Knöpfe – mit Beschriftung, Hover und Abweisung wie jedes Feld. */
export function YesNo({ label, info, value, onChange, error }: {
  label: string; info?: string; value: boolean | null; onChange: (v: boolean) => void; error?: string | null;
}) {
  const t = useT();
  return (
    <FieldFrame label={label} info={info} mark={value == null && 'missing'}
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
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0, fontSize: 13 }}>
          <span className="tabular-nums" style={{ color: 'var(--fg-1)', flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>{value}</span>
          {date && <span className="tabular-nums" style={{ color: 'var(--fg-4)', fontSize: 12, flex: 'none' }}>{date}</span>}
          {actions}
        </div>
      )}
    </div>
  );
}
