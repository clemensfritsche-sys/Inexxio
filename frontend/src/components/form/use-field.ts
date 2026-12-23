import type { ChangeEvent, KeyboardEvent } from 'react';
import { t } from '@/lib/lang';
import { formatAmount } from '@/lib/utils';

/**
 * ►►► **Die Logik eines Feldes – EINE Stelle für das ganze ERP** (Projektakte «Die lernende
 * Firma» §4.3). ◄◄◄ Das **Aussehen** bleibt frei (`form/field.tsx`: `Field` ist die
 * Standardform, `Input` · `Select` · `TextArea` dieselbe Logik in freiem Aussehen).
 *
 * **Was das Feld weiss:**
 * - **Wert und Änderung** – `onChange` bekommt den Text, nicht das Ereignis. Ohne `onChange`
 *   ist das Feld nur Anzeige.
 * - **Pflicht** – `required` und leer heisst `empty`; gemeldet, nicht gesperrt.
 * - **Format** – Telefon und E-Mail werden weich geprüft (`fieldFormatIssue`; der Satz in der
 *   Sprache der Seite – das Konto sieht auch der Kunde).
 * - **Meldung** – `note`: zuerst eine Abweisung (`error`), dann das Format, dann der Hinweis.
 * - **Zahl** – `decimals` (mit `signed`) lässt nur eine Zahl zu (`numericOnly`): Ziffern, EIN
 *   Trenner (Komma → Punkt), so viele Nachkommastellen wie gesagt; am Handy der Ziffernblock.
 *   Bewusst statt `type="number"`, das bei ungültiger Eingabe einen leeren Wert liefert.
 * - **Enter** – heisst «fertig»: `onEnter` läuft (das Auto-Save speichert sofort), und kein
 *   Formular schickt sich ab. Ein Feld nur zur Anzeige tut nichts. Mehrzeilig gibt es kein
 *   `onEnter` – dort ist Enter eine neue Zeile.
 *
 * Was die KI an einem Feld ändern will, ist ein **Vorschlag** im Verlauf (Phase 5) – das
 * Feld selbst trägt kein Zeichen.
 */
export interface FieldSpec {
  /** API-Schlüssel des Feldes (`first_name`, `voucher.reference` …) – nicht das HTML-`name`. */
  name: string;
  value: string;
  onChange?: (value: string) => void;
  /** HTML-Typ: `text` · `tel` · `email` · `number` · `date` … – entscheidet die Format-Prüfung. */
  type?: string;
  required?: boolean;
  readOnly?: boolean;
  /** Enter = fertig. Bekommt das Feld, falls es z. B. den Fokus abgeben will. */
  onEnter?: (el: HTMLElement) => void;
  /** Eine Abweisung (Server, Regel) – steht vor jeder anderen Meldung. */
  error?: string | null;
  /** Ein leiser Satz unter dem Feld, solange nichts zu melden ist. */
  hint?: string;
  /**
   * **Ein Zahlenfeld**: `true` = beliebig viele Nachkommastellen, eine Zahl = so viele (die
   * Währung sagt es), `0`/`false` = ganze Zahl. Ohne `decimals` ist das Feld Text.
   */
  decimals?: number | boolean;
  /** Mit `decimals`: ein Minus ganz vorn ist erlaubt. */
  signed?: boolean;
  /**
   * **Ein Betrag** (R1 Punkt 6): die Währung steht grau im Feld (nie in der Beschriftung), die Zahl rechtsbündig
   * und tabellarisch; ausserhalb des Tippens zeigt das Feld ihn so, wie das ERP Beträge zeigt («1000» →
   * «1'000.00», `amountShown` über `formatAmount`). **Nur die Anzeige**: der Wert bleibt, wie er getippt wurde –
   * das Verlassen ändert nichts, also speichert ein Auto-Save nicht noch einmal (R1-Prüfung 4). Leer bleibt leer.
   */
  currency?: string;
}

export interface FieldNote { text: string; tone: 'danger' | 'warning' | 'quiet' }

type FieldElement = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

interface FieldState {
  /** Pflicht und leer. */
  empty: boolean;
  /** Was am Format nicht stimmt (weich – gespeichert wird trotzdem). */
  issue: string | null;
  /** Die eine Meldung unter dem Feld, oder nichts. */
  note: FieldNote | null;
  /** Was an das Element geht: Wert, Änderung, Enter, Tastatur am Handy. */
  control: {
    value: string;
    readOnly?: boolean;
    onChange?: (e: ChangeEvent<FieldElement>) => void;
    onKeyDown: (e: KeyboardEvent<FieldElement>) => void;
    onFocus?: () => void;
    onBlur?: () => void;
    inputMode?: 'tel' | 'email' | 'decimal' | 'numeric';
    autoComplete?: 'off';
  } & FieldMarks;
  /** Dasselbe für eine Auswahl (`<select>`) – ohne, was nur ein Textfeld kennt. */
  select: { value: string; onChange?: (e: ChangeEvent<FieldElement>) => void } & FieldMarks;
}

/** Was die Linie des Feldes sagt (`.kt-input` in `globals.css`): leer, abgewiesen, oder nur ein Hinweis zum Format. */
interface FieldMarks { 'data-empty'?: true; 'data-soft'?: true; 'aria-invalid'?: true }

/**
 * **Weiche Format-Prüfung** für Telefon und E-Mail – **melden statt blockieren**: jede strenge
 * Regex sperrt irgendwann eine echte Nummer aus; gespeichert wird trotzdem.
 */
function fieldFormatIssue(type: string, value: string): string | null {
  const v = value.trim();
  if (!v) return null;
  if (type === 'tel') {
    if (/[^\d\s+()/.-]/.test(v)) return t('Enthält Zeichen, die in einer Telefonnummer nicht vorkommen.');
    const digits = v.replace(/\D/g, '');
    if (digits.length < 7) return t('Wirkt zu kurz für eine Telefonnummer.');
    if (digits.length > 15) return t('Wirkt zu lang – international sind max. 15 Ziffern üblich.');
    return null;
  }
  if (type === 'email' && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)) {
    return t('Sieht nicht wie eine E-Mail-Adresse aus.');
  }
  return null;
}

/**
 * Die EINE Regel für Zahlenfelder: nur Ziffern, optional EIN Dezimaltrenner (Komma → Punkt).
 * ►►► **Wie viele Nachkommastellen, sagt die WÄHRUNG** ◄◄◄ (JPY null, KWD drei); `true` = unbegrenzt.
 */
export function numericOnly(
  raw: string, opts: { decimals?: boolean | number; signed?: boolean } = {},
): string {
  const { decimals = true, signed = false } = opts;
  // Ein Minus nur ganz vorn (mit `signed`).
  const minus = signed && raw.trimStart().startsWith('-') ? '-' : '';
  const cleaned = raw.replace(',', '.').replace(/[^\d.]/g, '');
  if (decimals === false || decimals === 0) return minus + cleaned.replace(/\./g, '');
  const [head, ...rest] = cleaned.split('.');       // höchstens EIN Trenner
  const tail = rest.join('');
  const kept = typeof decimals === 'number' ? tail.slice(0, decimals) : tail;
  return minus + (rest.length ? `${head}.${kept}` : head);
}

/**
 * ►► **Ein Betrag, wie das Feld ihn zeigt, wenn niemand tippt** – Schweizer Schreibweise mit Tausendertrennung und
 * so vielen Nachkommastellen, wie `decimals` sagt («1000» → «1'000.00», «12.5» → «12.50», «.5» → «0.50»); EINE
 * Formatier-Stelle (`lib/utils.formatAmount`). Leer, «-» und was keine Zahl ist, bleiben, wie sie sind; ohne feste
 * Stellenzahl unverändert. Gelesen wird die Eingabe von `numericOnly` (Apostroph weg, Komma → Punkt). ◄◄
 */
export function amountShown(raw: string, decimals: FieldSpec['decimals']): string {
  const v = raw.trim();
  if (typeof decimals !== 'number' || decimals < 0 || !/^-?\d*\.?\d*$/.test(v) || !/\d/.test(v)) return raw;
  return formatAmount(v, decimals);
}

/** Die Tastatur am Handy: Telefon, E-Mail, Ziffernblock (mit Komma, wenn es eines geben kann). */
function keyboard(type: string, decimals: FieldSpec['decimals'], signed?: boolean): FieldState['control']['inputMode'] {
  if (decimals !== undefined) return decimals === false || decimals === 0 ? (signed ? 'decimal' : 'numeric') : 'decimal';
  return type === 'tel' ? 'tel' : type === 'email' ? 'email' : undefined;
}

/**
 * `focus` gehört dem Bauteil, das das Element zeichnet (`Field`, `Input`): tippt man gerade (`editing`), steht
 * der Wert roh da, sonst ein Betrag in seiner Anzeige (`amountShown`); `set` meldet Fokus und Verlassen.
 */
export function useField(spec: FieldSpec, focus?: { editing: boolean; set: (editing: boolean) => void }): FieldState {
  const { value, onChange, type = 'text', required, readOnly, onEnter, error, hint, decimals, signed, currency } = spec;
  const amount = !!currency;
  const shown = amount && !focus?.editing ? amountShown(value, decimals) : value;
  const empty = !!required && !value.trim();
  const issue = readOnly ? null : fieldFormatIssue(type, value);
  const note: FieldNote | null = error ? { text: error, tone: 'danger' }
    : issue ? { text: issue, tone: 'warning' }
      : hint ? { text: hint, tone: 'quiet' } : null;
  const marks: FieldMarks = {
    ...(!value.trim() ? { 'data-empty': true as const } : null),
    ...(issue || error ? { 'aria-invalid': true as const } : null),
    ...(issue && !error ? { 'data-soft': true as const } : null),
  };
  const change = onChange ? (e: ChangeEvent<FieldElement>) => onChange(decimals === undefined ? e.target.value
    : numericOnly(e.target.value, { decimals, signed })) : undefined;
  return {
    empty,
    issue,
    note,
    control: {
      value: shown,
      readOnly,
      onChange: change,
      onKeyDown: (e) => {
        if (e.key === 'Enter' && !readOnly && onEnter) { e.preventDefault(); onEnter(e.currentTarget); }
      },
      ...(amount && focus ? { onFocus: () => focus.set(true), onBlur: () => focus.set(false) } : null),
      inputMode: keyboard(type, decimals, signed),
      ...(decimals !== undefined ? { autoComplete: 'off' as const } : null),
      ...marks,
    },
    select: { value: shown, onChange: change, ...marks },
  };
}
