'use client';

/**
 * ►►► **«Gilt ab heute · ändern»** – der eine Stichtag einer Angabe. ◄◄◄
 *
 * Meist gilt eine Angabe ab dem vorgeschlagenen Tag (heute, der 1. des nächsten Monats, der Tag
 * aus der Kündigung): dann steht nur der Satz da, «ändern» öffnet das Datumsfeld. Ein anderer Tag
 * steht ausgeschrieben («Gilt ab 1. Februar 2027 · ändern»). Steht am Stichtag eine Abweisung, ist
 * das Feld offen – die Abweisung steht an ihm.
 */
import { useState } from 'react';
import { DayField } from '@/components/form/field';
import { currentLang, useT } from '@/lib/lang';
import { day, dayWritten, today } from '@/lib/when';
import { SEP } from '@/lib/words';

export interface ValidFromProps {
  /** Das Wort davor – «Gilt ab», «Geändert ab», «Letzter Arbeitstag» … */
  word: string;
  name?: string;
  /** Der Tag als «JJJJ-MM-TT»; leer = `fallback` (für den Server: heute). */
  value: string;
  onChange: (v: string) => void;
  /** Was ein leerer Wert bedeutet – sonst heute. */
  fallback?: string;
  error?: string | null;
  info?: string;
  min?: string;
  max?: string;
  required?: boolean;
}

export function ValidFrom({ word, name = 'valid_from', value, onChange, fallback, error, info, min, max, required }: ValidFromProps) {
  const t = useT();
  const [open, setOpen] = useState(false);
  if (open || error) {
    return (
      <DayField name={name} label={word} value={value} onChange={onChange} error={error ?? null} info={info}
        min={min} max={max} required={required} placeholder={fallback ? day(fallback) : t('heute')} />
    );
  }
  const shown = value || fallback || today();
  const said = shown === today() ? t('heute') : currentLang() === 'de' ? dayWritten(shown) : day(shown);
  return (
    <div className="valid-from" data-tip={info}
      style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: 6, fontSize: 14, color: 'var(--fg-2)',
        alignSelf: 'end', minHeight: 38 }}>
      <span>{word} <strong style={{ fontWeight: 600, color: 'var(--fg-1)' }}>{said}</strong></span>
      <span aria-hidden>{SEP.trim()}</span>
      <button type="button" onClick={() => setOpen(true)}
        style={{ border: 'none', background: 'none', padding: 0, font: 'inherit', color: 'var(--accent-ink)', cursor: 'pointer' }}>
        {t('ändern')}</button>
    </div>
  );
}
