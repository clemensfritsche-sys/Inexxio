'use client';

/**
 * Zeiterfassung – kleine Bausteine und Formate. Jede Zahl kommt in **Minuten** vom Server
 * (`services/time_book` · `time_ledger`); hier wird sie nur gezeigt.
 *
 * Die **Symbole** der Absenzarten und Hinweise sind getippt gegen `TimeIconName` (generiert aus
 * `domain/timekeeping`, `Art.icon` und `HINTS`): ein Name ohne Symbol baut nicht. Ein
 * unbekannter Schlüssel sieht unbekannt aus (`HelpCircle`), nie wie eine andere Art.
 */
import { typeClock } from '@/lib/clock';
import type { CSSProperties, ElementType, ReactNode } from 'react';
import {
  Activity, AlertTriangle, Baby, CalendarCheck, CalendarX, FileWarning, HelpCircle,
  OctagonAlert, Shield, Sun, Thermometer,
} from 'lucide-react';
import { InfoHint } from '@/components/erp/hints';
import { StatusBadge } from '@/components/erp/fields';
import { DayField, FieldFrame, Input } from '@/components/form/field';
import { TONE } from '@/lib/status-tone';
import { NOTHING } from '@/lib/when';
import { lookup, type TimeIconName } from '@/lib/vocab';

/** Lucide-Name (Backend) → Symbol. */
const TIME_ICONS: Record<TimeIconName, ElementType> = {
  sun: Sun,
  thermometer: Thermometer,
  activity: Activity,
  shield: Shield,
  baby: Baby,
  'calendar-check': CalendarCheck,
  'calendar-x': CalendarX,
  'alert-triangle': AlertTriangle,
  'octagon-alert': OctagonAlert,
  'file-warning': FileWarning,
};

export const timeIcon = (name: string): ElementType => lookup(TIME_ICONS, name) ?? HelpCircle;

// ─── Formate ────────────────────────────────────────────────────────────────────────

const MINUS = '−';

/** «8:24» – Minuten als Stunden; ein Minus ist ein echtes Minus. */
export function hm(min: number): string {
  const m = Math.round(min);
  const a = Math.abs(m);
  return `${m < 0 ? MINUS : ''}${Math.floor(a / 60)}:${String(a % 60).padStart(2, '0')}`;
}

/** «42» oder «41:30» – Wochenstunden, ohne «:00». */
export function hours(min: number): string {
  return min % 60 ? hm(min) : String(Math.round(min / 60));
}

/** «+6:30» / «−4:45» – ein Saldo mit Vorzeichen. */
export function sgn(min: number): string {
  return Math.round(min) > 0 ? `+${hm(min)}` : hm(min);
}

/** «121:48 h (14.5 Tage)» – Ferien in Stunden, in Klammern in Tagen (Tagessoll). */
export function vacationText(min: number, daySoll: number, signed = false): { h: string; d: string } {
  const h = `${signed ? sgn(min) : hm(min)} h`;
  if (!daySoll) return { h, d: '' };
  const days = Math.round((min / daySoll) * 10) / 10;
  const abs = Math.abs(days).toFixed(1).replace(/\.0$/, '');
  return { h, d: `(${days < 0 ? MINUS : signed && days > 0 ? '+' : ''}${abs} Tage)` };
}

/** «8:24» oder «8» → Minuten; ungültig → `null`. */
export function parseHm(raw: string): number | null {
  const v = raw.trim();
  const m = /^(\d{1,3}):([0-5]\d)$/.exec(v);
  if (m) return Number(m[1]) * 60 + Number(m[2]);
  const n = /^(\d{1,3})(?:[.,](\d{1,2}))?$/.exec(v);
  return n ? Math.round(Number(`${n[1]}.${n[2] ?? 0}`) * 60) : null;
}

/** «±H:MM» → Minuten mit Vorzeichen (leer = 0). */
export function parseSigned(raw: string): number | null {
  const v = raw.trim().replace(MINUS, '-');
  if (!v) return 0;
  const neg = v.startsWith('-');
  const n = parseHm(v.replace(/^[+-]/, ''));
  return n == null ? null : neg ? -n : n;
}

/** «07:45» – eine Uhrzeit als Minute des Tages; ungültig → `null`. */


/** Wochentag eines Tages, 0 = Mo … 6 = So. */
export function weekday(iso: string): number {
  return (new Date(`${iso}T12:00:00`).getDay() + 6) % 7;
}

export const WEEKDAYS = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

/** «Mo–Fr» oder «Mo, Mi, Fr». */
export function daysLabel(days: number[]): string {
  const d = [...days].sort((a, b) => a - b);
  if (!d.length) return NOTHING;
  const run = d.every((x, i) => x === d[0] + i);
  return run && d.length > 2 ? `${WEEKDAYS[d[0]]}–${WEEKDAYS[d[d.length - 1]]}` : d.map((x) => WEEKDAYS[x]).join(', ');
}

// ─── Bausteine ──────────────────────────────────────────────────────────────────────

/** Ein Zustand als Pille – Ton + Wort (+ Symbol), Einzelheiten im Hover. */
export function Pill({ tone, label, icon, tip }: {
  tone: 'pending' | 'done' | 'danger' | 'neutral'; label: string; icon?: ElementType; tip?: string;
}) {
  const t = tone === 'neutral' ? { color: 'var(--fg-3)', bg: 'var(--bg-3)' } : TONE[tone];
  const badge = <StatusBadge cfg={{ label, icon, ...t }} size={10.5} />;
  return tip
    ? <span data-tip={tip} style={{ display: 'inline-flex', cursor: 'help' }}>{badge}</span>
    : badge;
}


export const ROW_FORM: CSSProperties = {
  display: 'flex', flexWrap: 'wrap', gap: '12px 16px', alignItems: 'flex-end',
};

/**
 * **Ein Feld der Zeiterfassung** – das eine Feld (`form/field.FieldFrame`) in fester Breite,
 * Zahlen tabellarisch. `bad`: der Wert stimmt nicht – leer «· fehlt», sonst «· ungültig».
 * Ein Tag ist `DayField` (`form/field`), kein `TimeField`.
 */
export function TimeField({ id, name, label, value, onChange, info, bad, placeholder, width, onEnter, clock, error }: {
  /** API-Schlüssel des Feldes (`useField`). */
  name: string;
  id: string; label: string; value: string; onChange: (v: string) => void; info?: string;
  bad?: boolean; placeholder?: string; width?: number; onEnter?: () => void;
  /** Eine Uhrzeit: der Doppelpunkt kommt beim Tippen von selbst (`typeClock`). */
  clock?: boolean;
  /** Die Abweisung des Servers an diesem Feld (`ApiError.fields`). */
  error?: string | null;
}) {
  return (
    <div style={{ width, maxWidth: '100%' }}>
      <FieldFrame id={id} label={label} info={info} mark={bad && (value.trim() ? 'invalid' : 'missing')}
        note={error ? { text: error, tone: 'danger' } : null}>
        {(fid) => (
          <Input id={fid} name={name} value={value} placeholder={placeholder} autoComplete="off"
            className="kt-input tabular-nums" aria-invalid={bad && !!value.trim() ? true : undefined}
            inputMode={clock ? 'numeric' : undefined}
            onChange={clock ? (v) => onChange(typeClock(value, v)) : onChange}
            onEnter={onEnter} />
        )}
      </FieldFrame>
    </div>
  );
}

/** **Ein Tag der Zeiterfassung** – das eine Datumsfeld (`DayField`, «JJJJ-MM-TT») in fester Breite. */
export function TimeDate({ width = 160, ...props }: Parameters<typeof DayField>[0] & { width?: number }) {
  return <div style={{ width, maxWidth: '100%' }}><DayField {...props} /></div>;
}

/**
 * **Nur Symbole, feste Breite** – die Wahl der Art im Werkzeug «Erfassen». Nichts wächst beim
 * Darüberfahren (ein ausklappender Name liess am rechten Rand die Zeile umbrechen und das
 * Symbol unter dem Zeiger springen); der Name steht in der Blase und im Titel darüber.
 */
export function IconBar<T extends string>({ value, options, onChange }: {
  value: T | null; onChange: (v: T) => void;
  options: { value: T; label: string; icon: ElementType }[];
}) {
  return (
    <div role="tablist" style={{ display: 'inline-flex', flexWrap: 'wrap', justifySelf: 'start',
      width: 'fit-content', maxWidth: '100%', gap: 2, padding: 3, borderRadius: 'var(--r-md)',
      background: 'var(--bg-2)' }}>
      {options.map((o) => {
        const on = o.value === value;
        const Icon = o.icon;
        return (
          <button key={o.value} type="button" role="tab" aria-selected={on} aria-label={o.label}
            data-tip={o.label} data-tip-pos="bottom" onClick={() => onChange(o.value)}
            style={{ width: 34, height: 30, display: 'inline-flex', alignItems: 'center',
              justifyContent: 'center', border: 'none', borderRadius: 4, cursor: 'pointer',
              background: on ? 'var(--bg-1)' : 'none',
              boxShadow: on ? '0 1px 2px rgba(0,0,0,.12)' : undefined,
              color: on ? 'var(--accent-ink)' : 'var(--fg-3)' }}>
            <Icon size={15} />
          </button>
        );
      })}
    </div>
  );
}

/** Ein Symbol-Knopf, der **nicht** ausklappt – der Name steht in der Blase (wie in einer
 *  Zeile, `module-ui.RowActions`), damit nichts unter dem Zeiger springt. */
export function IconButton({ icon: Icon, label, onClick, height = 26 }: {
  icon: ElementType; label: string; onClick: () => void; height?: number;
}) {
  return (
    <span data-tip={label} className="inline-flex">
      <button type="button" aria-label={label} onClick={onClick}
        className="erp-actbtn erp-actbtn-neutral erp-actbtn-icon"
        style={{ height, '--actbtn-w': `${height}px` } as CSSProperties}>
        <Icon size={13} />
      </button>
    </span>
  );
}

/** Ein leiser Knopf mit Symbol und Wort («Erfassen», «Neuer Vertrag») – dieselbe Form wie
 *  «Lieferadresse hinzufügen» im Konto (`.kt-add`). */
export function QuietButton({ icon: Icon, label, onClick, disabled, tip }: {
  icon: ElementType; label: string; onClick: () => void; disabled?: boolean; tip?: string;
}) {
  return (
    <div>
      <button type="button" className="kt-add" disabled={disabled}
        onClick={onClick} {...(tip ? { 'data-tip': tip } : {})}>
        <Icon size={16} aria-hidden />{label}
      </button>
    </div>
  );
}

/** Ein Teil in einem Abschnitt: kleiner Titel + ⓘ, rechts ein Platz – ohne Symbol, ohne
 *  Versalien (wie die Titel im Konto, nur eine Stufe kleiner). */
export function Sect({ title, info, right, children }: {
  title: ReactNode; info?: string; right?: ReactNode; children: ReactNode;
}) {
  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
        <h3 style={{ margin: 0, font: '600 15px/1.3 var(--font-display)', color: 'var(--fg-1)',
          display: 'inline-flex', alignItems: 'center', gap: 6 }}>{title}</h3>
        {info && <InfoHint text={info} />}
        <span style={{ flex: 1 }} />
        {right}
      </div>
      {children}
    </div>
  );
}

export const HR = <div style={{ height: 1, background: 'var(--border-1)' }} />;
