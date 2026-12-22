'use client';

import { useEffect, useId, useRef, useState } from 'react';
import type { ElementType, ReactNode } from 'react';
import { type LucideIcon } from 'lucide-react';
import { useDialog } from '@/lib/use-dialog';
import { SEP } from '@/lib/words';

// ►►► **Die Bedienelemente** – die Haut einer Feld-Zelle ohne Beschriftung (`inputClass`), die
// Beschriftung einer Wahl (`Label`), Schieber (`IconSwitch`), Umschalter (`Segmented`), Dialog
// und der Symbol-Knopf im Feld (`FieldAction`). Das beschriftete Feld ist `form/field`. ◄◄◄

/**
 * ►►► **Die Haut einer Feld-Zelle ohne Beschriftung** – eine Menge, ein Preis, ein Satz in einer
 * Zeile (`form/field.Input` in einer Tabelle). ◄◄◄ Dieselbe Haut wie das Feld (`.kt-input`: graue
 * Fläche ohne Rahmen, beim Tippen weiss mit dunkler Linie), nur so hoch wie eine Zeile; je Lage
 * ändert sich nur die Farbe. **Ein Feld mit Beschriftung ist nie das hier**, sondern
 * `form/field` (Wächter `scripts/field.test.mjs`). Ein Wert auf dem Beleg ist gedruckter Text mit
 * `.ix-editable` (`beleg/shared.DOC_FIELD`).
 */
const INPUT_FORM = 'w-full rounded-ds-md border px-3 py-2 text-sm outline-none placeholder:text-fg-4 transition-colors';
const INPUT_TONE = {
  normal: 'border-transparent bg-bg-2 text-fg-1 focus:bg-bg-1 focus:border-fg-1',
  /** Pflicht und leer, oder das Format stimmt nicht – gemeldet, nicht gesperrt. */
  warn: 'border-warning bg-warning-bg text-fg-1 focus:bg-bg-1',
  /** Nur lesen sieht aus wie Text: keine Fläche, kein Rahmen, beim Klicken keine Linie. */
  read: 'border-transparent bg-transparent px-0 text-fg-1 cursor-default focus:border-transparent',
} as const;

export function inputClass(tone: keyof typeof INPUT_TONE = 'normal'): string {
  return `${INPUT_FORM} ${INPUT_TONE[tone]}`;
}

export const inputCls = inputClass();

/**
 * **Schieber** für wenige, einander ausschliessende Optionen: ein Reiter gleitet zur aktiven.
 * Gesperrte Optionen bleiben sichtbar und nennen ihren Grund im Hover (`data-tip`, nie `title`).
 */
export function IconSwitch<T extends string>({ value, onChange, options, labelActiveOnly }: {
  value: T; onChange: (v: T) => void;
  /** ``mark`` setzt einen dezenten Punkt an eine nicht gewählte Option (z. B. die Empfehlung). */
  options: { value: T; icon: ElementType; label: string; hint?: string; disabled?: boolean; mark?: boolean }[];
  /** Nur die AKTIVE Option zeigt ihr Wort – für Achsen mit vielen Werten (Mengeneinheit). */
  labelActiveOnly?: boolean;
}) {
  const index = Math.max(0, options.findIndex((o) => o.value === value));
  const wrapRef = useRef<HTMLDivElement>(null);
  // Der Reiter wird **gemessen** – die Optionen sind unterschiedlich breit.
  // Auch Höhe und Lage: am Handy bricht der Regler um, der Reiter gehört dann in seine Zeile.
  const [thumb, setThumb] = useState<{ left: number; top: number; width: number; height: number } | null>(null);
  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const measure = () => {
      const el = wrap.querySelector<HTMLElement>(`[data-ix-idx="${index}"]`);
      if (el) setThumb({ left: el.offsetLeft, top: el.offsetTop, width: el.offsetWidth, height: el.offsetHeight });
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(wrap);
    return () => ro.disconnect();
  }, [index, options.length, labelActiveOnly]);

  return (
    // Mit ``labelActiveOnly`` schmiegt sich der Regler an seinen Inhalt.
    <div ref={wrapRef} style={{
      position: 'relative', display: labelActiveOnly ? 'inline-flex' : 'flex',
      alignSelf: 'flex-start', maxWidth: '100%', flexWrap: 'wrap',
      padding: 3, borderRadius: 20, background: 'var(--bg-2)', border: '1px solid var(--border-1)',
    }}>
      <span aria-hidden style={{
        position: 'absolute', top: thumb ? thumb.top : 3, height: thumb ? thumb.height : 0,
        left: thumb ? thumb.left : 3, width: thumb ? thumb.width : 0,
        opacity: thumb ? 1 : 0,
        transition: 'left .18s cubic-bezier(.4,0,.2,1), top .18s cubic-bezier(.4,0,.2,1), width .18s cubic-bezier(.4,0,.2,1)',
        borderRadius: 999, background: 'var(--bg-1)', boxShadow: '0 1px 2px rgba(0,0,0,.12)',
      }} />
      {options.map((o, i) => {
        const active = o.value === value;
        const Icon = o.icon;
        const showLabel = !labelActiveOnly || active;
        return (
          <button key={o.value} type="button" role="tab" aria-selected={active} data-ix-idx={i}
            aria-label={o.label}
            // Der Name wächst im Hover heraus; der Tooltip nur, wenn er mehr sagt.
            data-tip={o.hint && o.hint !== o.label ? o.hint : undefined} data-tip-pos="bottom"
            className="ix-seg"
            onClick={o.disabled ? undefined : () => onChange(o.value)} disabled={o.disabled}
            style={{
              position: 'relative', flex: labelActiveOnly ? '0 0 auto' : 1,
              display: 'inline-flex', alignItems: 'center',
              justifyContent: 'center', gap: 6, padding: '7px 12px',
              border: 'none', background: 'none', borderRadius: 999,
              font: '600 12px var(--font-body)', cursor: o.disabled ? 'not-allowed' : 'pointer',
              opacity: o.disabled ? 0.4 : 1, transition: 'color .18s',
              color: active ? 'var(--accent-ink)' : 'var(--fg-3)', whiteSpace: 'nowrap',
            }}>
            <Icon size={14} />
            {showLabel ? o.label : (
              <span className="ix-seg-label"><span>{o.label}</span></span>
            )}
            {o.mark && !active && <span aria-hidden style={{ width: 5, height: 5, borderRadius: 999, background: 'var(--accent)', flexShrink: 0 }} />}
          </button>
        );
      })}
    </div>
  );
}

/** **Dialog** – die EINE Fensterform für eine Entscheidung; Klick daneben und `Esc` schliessen
 *  (kein ×, kein «Abbrechen»). */
export function Dialog({ icon: Icon, title, tone = 'var(--warning)', width = 520, onClose, children }: {
  icon?: ElementType; title: string; tone?: string; width?: number;
  onClose: () => void; children: ReactNode;
}) {
  const titleId = useId();
  // Fokus hinein und zurück, Escape, Tab im Kreis – das eine Verhalten (`lib/use-dialog`).
  const { ref: panel, onKeyDown } = useDialog(onClose);
  return (
    <div onClick={onClose}
      style={{ position: 'fixed', inset: 0, background: 'color-mix(in srgb, var(--bg-dark) 45%, transparent)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 60, padding: 16 }}>
      <div ref={panel} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}
        onClick={(e) => e.stopPropagation()} onKeyDown={onKeyDown}
        style={{ background: 'var(--bg-1)', borderRadius: 'var(--r-lg)', width: `min(${width}px, 100%)`, maxHeight: '86vh', overflowY: 'auto', boxShadow: 'var(--shadow-lg)', outline: 'none' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '16px 20px', borderBottom: '1px solid var(--border-1)' }}>
          {Icon && <Icon size={18} aria-hidden style={{ color: tone }} />}
          <h2 id={titleId} style={{ font: '700 15px var(--font-display)', color: 'var(--fg-1)', margin: 0 }}>{title}</h2>
        </div>
        <div style={{ padding: '16px 20px', display: 'flex', flexDirection: 'column', gap: 12 }}>{children}</div>
      </div>
    </div>
  );
}

/**
 * ►►► **Die Beschriftung einer Wahl, die kein Feld ist** (Schieber, Umschalter, Liste) –
 * dasselbe Aussehen wie die Beschriftung jedes Feldes (`form/field.FieldFrame`: 13 px, `fg-3`,
 * «· fehlt» in Rot). Ein Eingabefeld bekommt seine Beschriftung NIE hier, sondern aus
 * `form/field` – dort ist sie mit ihm verbunden (Wächter `scripts/field.test.mjs`). ◄◄◄
 */
export function Label({ children, missing }: { children: React.ReactNode; missing?: boolean }) {
  return (
    <div className="kt-f-label" style={{ marginBottom: 6 }}>
      {children}{missing && <em>{SEP}fehlt</em>}
    </div>
  );
}

/**
 * ►►► **Eine Aktion sitzt IM Feld, nicht daneben** ◄◄◄ (z. B. die Kamera am rechten
 * Innenrand) – ein Bauteil für jedes Suchfeld. `onMouseDown` hält den Fokus aus dem Feld.
 */
export function FieldAction({ icon, label, disabled, onClick }: {
  icon: ReactNode; label: string; disabled?: boolean; onClick: () => void;
}) {
  return (
    <button
      type="button"
      className="erp-fieldaction"
      data-tip={label}
      aria-label={label}
      disabled={disabled}
      onMouseDown={(e) => e.preventDefault()}
      onClick={onClick}
    >
      {icon}
    </button>
  );
}

/**
 * **Eine Wahl aus wenigen Werten** – zwei bis vier Möglichkeiten nebeneinander. Mit Symbol
 * stehen sie auf Inhaltsbreite, ohne gleichmässig verteilt; **das Wort bleibt immer** – bei
 * einer Wahl ist es die Sache selbst (anders als bei einem Knopf).
 */
export function Segmented({ value, onChange, options, disabled, tip }: {
  value: string; onChange: (v: string) => void;
  /** ``tip`` je Knopf: was er bedeutet (Hover). */
  options: { value: string; label: string; icon?: LucideIcon; tip?: string }[];
  /** Gesperrt – der Wert bleibt sichtbar, der Grund steht in ``tip`` (Hover). */
  disabled?: boolean;
  tip?: string;
}) {
  const tucked = options.some((o) => o.icon);
  return (
    <div data-tip={tip}>
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        {options.map((o) => {
          const active = value === o.value;
          const Icon = o.icon;
          return (
            <button
              key={o.value}
              type="button"
              className="erp-seg"
              onClick={() => onChange(o.value)}
              disabled={disabled}
              aria-label={o.label}
              aria-pressed={active}
              data-tip={o.tip}
              style={{
                display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
                gap: 6,
                flex: tucked ? 'none' : 1,
                padding: '6px 10px',
                fontSize: 13, fontWeight: 600,
                borderRadius: 8, cursor: disabled ? 'default' : 'pointer',
                border: `1px solid ${active ? 'var(--accent)' : 'var(--border-2)'}`,
                background: active ? 'var(--accent-soft)' : 'var(--bg-1)',
                color: active ? 'var(--accent-ink)' : 'var(--fg-3)',
              }}
            >
              {Icon && <Icon size={14} style={{ flex: 'none' }} />}
              {o.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
