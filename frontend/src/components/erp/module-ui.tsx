'use client';

import type { CSSProperties } from 'react';
import { StatusDot } from '@/components/erp/fields';

/**
 * **Was nur der Prozess braucht** – Fläche und Name einer Modul-Karte, Feldabstand des Belegs,
 * die Anteil-Leiste des Bestands. Knöpfe, Zeilen und Beträge sind allgemein und liegen in
 * `components/erp/ui/` (Lohn, Zeit, Zahlungen, Feed lesen sie von dort).
 */

/** **Die Fläche einer Modul-Karte** – weiss mit Haarlinie, schmal gepolstert; die Modulfarbe
 *  lebt in der Marke, nicht in der Fläche. */
export const MODULE_CARD: CSSProperties = {
  background: 'var(--bg-1)',
  border: '1px solid var(--border-1)',
  borderRadius: 'var(--r-lg)',
  boxShadow: 'var(--shadow-sm)',
  padding: '16px 18px',
};

/** **Der Name des Moduls** – ruhig, eine Nummer kleiner als ein Abschnitt. */
export const MODULE_TITLE: CSSProperties = {
  font: '700 16px var(--font-display)',
  letterSpacing: '-.01em',
  color: 'var(--fg-1)',
};

/** **Der Abstand zwischen zwei Feldern einer Formular-Zeile**; unter der Beschriftung bringt
 *  `controls.Label` seine 4 px mit. */
export const FIELD_GAP = 12;

/**
 * **Ein Anteil an einem Ganzen — Leiste, Wort, Zahl.** `StockBar` ist ihre Ausprägung für
 * die Zustände von Einzelinstanzen.
 *
 * - **Die Beschriftung gehört zur Leiste**: zwei gleichfarbige Segmente sind nur am
 *   **Wort** zu unterscheiden.
 * - **Eine Haarlinie zwischen den Segmenten** als `border`, nicht als `gap` – sonst
 *   summierten sich die Breiten über 100 %.
 * - **Der Gewählte tritt hervor, die anderen verschwinden nicht** – sonst wäre es ein Filter.
 */
type BarSegment = {
  key: string;
  label: string;
  /** Der Anteil – dieselbe Einheit wie bei den Geschwistern (Stück, Geld, Schritte). */
  value: number;
  /** Der Ampelton bzw. die Farbe dieses Segments. */
  color: string;
  /** Was rechts neben dem Wort steht. Ohne Angabe: nichts. */
  text?: string;
  /** Die Erklärung am Segment der Leiste. */
  hint?: string;
};

export function ValueBar({ segments, height = 10, onPick, active, legendHint }: {
  segments: BarSegment[];
  height?: number;
  /** Klick auf ein Segment bzw. seine Beschriftung. Ohne Handler ist alles Anzeige. */
  onPick?: (key: string) => void;
  /** Welches Segment gerade offen ist – es tritt hervor, die anderen zurück. */
  active?: string | null;
  /** Was der Klick bedeutet, je nachdem ob dieses Segment offen ist. */
  legendHint?: (open: boolean) => string | undefined;
}) {
  const total = segments.reduce((n, s) => n + s.value, 0);
  const faded = (key: string) => active != null && active !== key;
  return (
    <div className="flex flex-col gap-2">
      {total === 0 ? (
        <div className="rounded-full" style={{ height, background: 'var(--bg-3)' }} aria-hidden />
      ) : (
        <div className="flex w-full overflow-hidden rounded-full" style={{ height }}>
          {segments.map((s, i) => {
            const dimmed = faded(s.key);
            const style: CSSProperties = {
              width: `${(s.value / total) * 100}%`,
              background: s.color,
              opacity: dimmed ? 0.3 : 1,
              borderRight: i < segments.length - 1 ? '1px solid var(--bg-1)' : undefined,
              transition: 'opacity .12s',
            };
            if (!onPick) return <span key={s.key} data-tip={s.hint} style={style} />;
            return (
              <button key={s.key} type="button" aria-label={s.hint ?? s.label}
                data-tip={s.hint} style={style}
                onClick={(e) => { e.stopPropagation(); onPick(s.key); }} />
            );
          })}
        </div>
      )}
      {/* Bricht um statt zu scrollen (seitwärts scrollen ist im ERP verboten). */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        {segments.map((s) => (
          <SegmentMark key={s.key} seg={s} open={active === s.key}
            dimmed={faded(s.key)} hint={legendHint} onPick={onPick} />
        ))}
      </div>
    </div>
  );
}

/** **Punkt · Wort · Zahl** – wie jeder Status im Haus, die Zahl in Tabellenziffern. */
function SegmentMark({ seg, open, dimmed, hint, onPick }: {
  seg: BarSegment; open: boolean; dimmed: boolean;
  hint?: (open: boolean) => string | undefined;
  onPick?: (key: string) => void;
}) {
  const body = (
    <>
      <StatusDot color={seg.color} />
      <span className={open ? 'font-medium' : undefined}
        style={{ color: open ? 'var(--fg-1)' : 'var(--fg-2)' }}>{seg.label}</span>
      {seg.text && <span className="ix-tnum" style={{ color: 'var(--fg-3)' }}>{seg.text}</span>}
    </>
  );
  const style: CSSProperties = {
    opacity: dimmed ? 0.55 : 1,
    borderBottom: `1px solid ${open ? seg.color : 'transparent'}`,
    paddingBottom: 1,
    transition: 'opacity .12s',
  };
  if (!onPick) {
    return <span className="flex items-center gap-1.5 text-[12.5px]" style={style}>{body}</span>;
  }
  return (
    <button type="button" aria-pressed={open} data-tip={hint?.(open)}
      className="flex items-center gap-1.5 text-[12.5px]" style={style}
      onClick={(e) => { e.stopPropagation(); onPick(seg.key); }}>
      {body}
    </button>
  );
}
