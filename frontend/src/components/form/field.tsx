import { useEffect, useId, useState } from 'react';
import type { CSSProperties, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react';
import { InfoHint } from '@/components/erp/hints';
import { day, parseDay, typeDay } from '@/lib/when';
import { useT } from '@/lib/lang';
import { useField, type FieldNote, type FieldSpec } from './use-field';
import { SEP } from '@/lib/words';

/**
 * ►►► **Der Feld-Baustein des ERP** – jedes bearbeitbare Feld eines Datensatzes steht hier
 * (Projektakte «Die lernende Firma» §4.3, Schritt 2.1). ◄◄◄
 *
 * Die Logik steht EINMAL in `useField` (Wert, Pflicht, Format, Zahl, Meldung, Enter). Zwei
 * Formen tragen sie:
 *
 * - **`Field` · `SelectField` · `DayField`** – **die eine Form eines Feldes** (wie im Konto):
 *   Beschriftung mit dem Feld verbunden, graue Fläche ohne Rahmen, «· fehlt», höchstens eine
 *   Meldung; nur lesen sieht aus wie Text. `FieldFrame` gibt dieselbe Beschriftung einem Feld,
 *   das kein Text ist. **Jedes beschriftete Feld steht so** (Wächter `scripts/field.test.mjs`).
 * - **`Input` · `Select` · `TextArea`** – dieselbe Logik **ohne Beschriftung**, Klasse und Stil
 *   vom Aufrufer: eine Zelle in einer Zeile (Menge, Preis), ein Wert auf dem Beleg, der aussieht
 *   wie gedrucktes Papier.
 *
 * Ein loses `<input>`/`<select>`/`<textarea>` unter `components/erp/` weist ESLint ab
 * (`eslint.config.mjs`, «RAW_FIELD»); die begründeten Ausnahmen stehen dort.
 */

/** Was am Element frei bleibt – alles, was nicht Logik des Feldes ist. */
type Look<A> = Omit<A, 'name' | 'value' | 'onChange' | 'onKeyDown' | 'readOnly' | 'required' | 'type'>;

/** Die Meldung unter einem Feld. */
const NOTE_COLOR: Record<FieldNote['tone'], string> = {
  danger: 'var(--danger)', warning: 'var(--warning)', quiet: 'var(--fg-4)',
};
function Note({ note }: { note: FieldNote | null }) {
  return note && <p className="kt-f-note" style={{ color: NOTE_COLOR[note.tone] }}>{note.text}</p>;
}

/**
 * ►►► **Der Rahmen jedes Feldes – EINE Form im ganzen ERP und im Konto** (Inhaber 06.12.2026). ◄◄◄
 * Die Beschriftung (13 px, `fg-3`) ist mit ihrem Feld verbunden (`htmlFor`); darunter die graue
 * Fläche ohne Rahmen (`.kt-input`, beim Tippen weiss mit dunkler Linie), darunter höchstens eine
 * Meldung. **Ein Pflichtwert, der fehlt, sagt «· fehlt»** in Rot an der Beschriftung – nur
 * solange das Feld leer ist; ein `*` gibt es nicht. `info` ist der Satz im Hover (ⓘ).
 *
 * Für ein Feld, das kein Text ist (Referenz, Adresssuche, Auswahl mit Suche, Dokument), gibt
 * `FieldFrame` dieselbe Beschriftung; die Kinder bekommen die `id`, die ihr Element trägt.
 */
export function FieldFrame({ id: given, label, mark, info, aside, note, children }: {
  label: string; id?: string;
  /** Das Wort an der Beschriftung: `missing` = «· fehlt», `invalid` = «· ungültig». */
  mark?: 'missing' | 'invalid' | null | false;
  info?: string; note?: FieldNote | null;
  /** Rechts in der Zeile der Beschriftung – eine kleine Handlung am Feld (z. B. «Feld entfernen»). */
  aside?: ReactNode;
  children: (id: string) => ReactNode;
}) {
  const auto = useId();
  const id = given ?? auto;
  const t = useT();
  return (
    <div className="kt-f">
      <div className="kt-f-h">
        <label htmlFor={id}>
          {label}{mark && <em>{SEP}{mark === 'invalid' ? t('ungültig') : t('fehlt')}</em>}
        </label>
        {info && <InfoHint text={info} />}
        {aside && <span style={{ marginLeft: 'auto', display: 'inline-flex' }}>{aside}</span>}
      </div>
      {children(id)}
      <Note note={note ?? null} />
    </div>
  );
}

interface FieldProps extends FieldSpec {
  label: string;
  /** Die `id` des Elements – sonst eine eigene (`useId`). */
  id?: string;
  placeholder?: string;
  /** `id` einer `<datalist>` – Vorschläge beim Tippen, Freitext bleibt möglich. */
  list?: string;
  /** Mehrzeilig mit so vielen Zeilen – Enter ist dann eine neue Zeile. */
  rows?: number;
  /** Der Satz im Hover neben der Beschriftung. */
  info?: string;
  /** Rechts neben der Beschriftung (`FieldFrame.aside`). */
  aside?: ReactNode;
  autoComplete?: string;
  maxLength?: number;
  autoFocus?: boolean;
}

/**
 * ►►► **Das Feld** – Text, Telefon, E-Mail, Zahl (`decimals`), Betrag (`currency`) oder mehrzeilig (`rows`); nur
 * lesen (`readOnly`) sieht aus wie Text unter derselben Beschriftung. ◄◄◄
 */
export function Field({ label, id, placeholder, list, rows, info, aside, autoComplete, maxLength, autoFocus, ...spec }: FieldProps) {
  const [editing, set] = useState(false);
  const f = useField(rows ? { ...spec, onEnter: undefined } : spec, { editing, set });
  return (
    <FieldFrame id={id} label={label} info={info} aside={aside} note={f.note} mark={f.empty && !spec.readOnly && 'missing'}>
      {(fid) => rows ? (
        <textarea id={fid} name={spec.name} rows={rows} placeholder={placeholder} maxLength={maxLength}
          autoFocus={autoFocus} className="kt-input" {...f.control} />
      ) : spec.currency ? (
        <div className="kt-amount">
          <input id={fid} name={spec.name} type="text" placeholder={placeholder} maxLength={maxLength}
            autoFocus={autoFocus} className="kt-input ix-tnum" {...f.control} />
          <span aria-hidden>{spec.currency}</span>
        </div>
      ) : (
        <input id={fid} name={spec.name} type={spec.type ?? 'text'} placeholder={placeholder} list={list}
          maxLength={maxLength} autoComplete={autoComplete} autoFocus={autoFocus} className="kt-input" {...f.control} />
      )}
    </FieldFrame>
  );
}

interface SelectFieldProps extends Omit<FieldSpec, 'type' | 'readOnly' | 'onEnter' | 'hint' | 'decimals' | 'signed' | 'currency'> {
  label: string;
  id?: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
  info?: string;
  aside?: ReactNode;
  /** Gesperrt – der Wert bleibt sichtbar. */
  disabled?: boolean;
}

/** **Eine Auswahl** aus wenigen festen Werten (Rolle, Währung …) – dieselbe Form wie `Field`. */
export function SelectField({ label, id, options, info, aside, disabled, ...spec }: SelectFieldProps) {
  const f = useField(spec);
  return (
    <FieldFrame id={id} label={label} info={info} aside={aside} note={f.note} mark={f.empty && 'missing'}>
      {(fid) => (
        <select id={fid} name={spec.name} value={f.control.value} onChange={f.control.onChange}
          disabled={disabled} className="kt-input kt-select">
          {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      )}
    </FieldFrame>
  );
}

/** «JJJJ-MM-TT» → «TT.MM.JJJJ», leer bleibt leer. */
const dayText = (iso: string) => (iso ? day(iso) : '');

/** Was das Feld aus dem Text macht: ein Tag in den Grenzen, leer, oder `null` (ungültig). */
function dayOf(text: string, min?: string, max?: string): string | null {
  if (!text.trim()) return '';
  const iso = parseDay(text);
  return iso && (!min || iso >= min) && (!max || iso <= max) ? iso : null;
}

/** Ein Jahr ist erst mit vier Ziffern fertig – vorher würde «15.08.19» schon 2019 speichern. */
const COMPLETE = /^\d{1,2}\.\d{1,2}\.\d{4}$/;

interface DayFieldProps {
  label: string; id?: string; name: string;
  /** «JJJJ-MM-TT» oder leer. */
  value: string;
  /** Bekommt «JJJJ-MM-TT» oder leer – nie einen halben Tag. */
  onChange?: (iso: string) => void;
  onEnter?: (el: HTMLElement) => void;
  required?: boolean; readOnly?: boolean;
  /** Früheste und späteste erlaubte Tage («JJJJ-MM-TT») – z. B. ein Geburtstag nicht in der Zukunft. */
  min?: string; max?: string;
  info?: string; hint?: string; error?: string | null; placeholder?: string; autoComplete?: string;
}

/**
 * **Die Logik eines Tages** – getippt wie überall (`lib/when`: «3.12.26», «031226», «3.12» = dieses
 * Jahr; die Punkte kommen von selbst, `typeDay`), gelesen mit `parseDay` – kein Kalender des
 * Browsers (zu einem Geburtstag blättert niemand gern). Weitergegeben wird nur ein gültiger Tag in
 * `min`…`max` (oder leer): mit vierstelligem Jahr sofort, sonst beim Verlassen (Enter, Fokus weg) –
 * dann steht er als «TT.MM.JJJJ» da. `invalid`: der Text ist kein solcher Tag.
 */
function useDay({ name, value, onChange, onEnter, required, readOnly, min, max, hint, error }: Omit<DayFieldProps, 'label' | 'id' | 'info' | 'placeholder' | 'autoComplete'>) {
  const [text, setText] = useState(() => dayText(value));
  const [left, setLeft] = useState(false);
  // Ein neuer Wert von aussen (anderer Datensatz) ersetzt die Eingabe – der eigene nicht.
  useEffect(() => {
    setText((cur) => (dayOf(cur, min, max) === value ? cur : dayText(value)));
  }, [value, min, max]);
  const iso = dayOf(text, min, max);
  const settle = () => {
    setLeft(true);
    if (iso !== null && iso !== value) onChange?.(iso);
    if (iso) setText(dayText(iso));
  };
  const f = useField({
    name, value: text, required, readOnly, error, hint,
    onChange: onChange && ((raw) => {
      const next = typeDay(text, raw);
      setText(next);
      setLeft(false);
      const nextIso = dayOf(next, min, max);
      if (nextIso !== null && nextIso !== value && (nextIso === '' || COMPLETE.test(next))) onChange(nextIso);
    }),
    onEnter: (el) => { settle(); onEnter?.(el); },
  });
  const invalid = iso === null && !readOnly && (left || COMPLETE.test(text));
  return { f, invalid, onBlur: readOnly ? undefined : settle };
}

/**
 * ►►► **Das Datumsfeld – EINES für jeden Tag** (Geburtstag, Wiederholung, Termin, Rechnung). ◄◄◄
 * Die Logik ist `useDay`; ungültig sagt die Beschriftung «· ungültig».
 */
export function DayField({ label, id, info, placeholder, autoComplete = 'off', ...spec }: DayFieldProps) {
  const t = useT();
  const { f, invalid, onBlur } = useDay(spec);
  return (
    <FieldFrame id={id} label={label} info={info} note={f.note}
      mark={invalid ? 'invalid' : f.empty && !spec.readOnly && 'missing'}>
      {(fid) => (
        <input id={fid} name={spec.name} className="kt-input" placeholder={spec.readOnly ? undefined : placeholder ?? t('TT.MM.JJJJ')}
          autoComplete={autoComplete} onBlur={onBlur} {...f.control} inputMode="numeric" />
      )}
    </FieldFrame>
  );
}

/**
 * **Ein Tag ohne Beschriftung** – dieselbe Logik (`useDay`) als Zelle einer Zeile («Ab» der
 * Wiederholung, «ab»/«bis» am Auftrag); Klasse und Stil vom Aufrufer, ungültig = rote Linie.
 */
export function DayInput({ className, style, 'aria-label': ariaLabel, ...spec }: Omit<DayFieldProps, 'label' | 'id' | 'info' | 'autoComplete'> & {
  className?: string; style?: CSSProperties; 'aria-label': string;
}) {
  const t = useT();
  const { f, invalid, onBlur } = useDay(spec);
  return (
    <input name={spec.name} className={className} style={style} aria-label={ariaLabel} autoComplete="off"
      placeholder={spec.readOnly ? undefined : spec.placeholder ?? t('TT.MM.JJJJ')}
      onBlur={onBlur} {...f.control} aria-invalid={invalid || f.control['aria-invalid'] || undefined} inputMode="numeric" />
  );
}

/**
 * **Ein Feld in freiem Aussehen** – die Logik von `useField`, Klasse und Stil vom Aufrufer.
 * `required` bleibt am Element, wie der Aufrufer es setzt.
 */
export function Input({ name, value, onChange, type, required, readOnly, onEnter, error, hint, decimals, signed, currency, ...look }:
  FieldSpec & Look<InputHTMLAttributes<HTMLInputElement>>) {
  const [editing, set] = useState(false);
  const f = useField({ name, value, onChange, type, required, readOnly, onEnter, error, hint, decimals, signed, currency },
    { editing, set });
  return <input type={type} required={required} {...look} {...f.control}
    inputMode={look.inputMode ?? f.control.inputMode} />;
}

/** **Eine Auswahl in freiem Aussehen** – die Optionen sind die Kinder. */
export function Select({ name, value, onChange, required, error, children, ...look }:
  Omit<FieldSpec, 'type' | 'readOnly' | 'onEnter' | 'hint'> & Look<SelectHTMLAttributes<HTMLSelectElement>> & { children: ReactNode }) {
  const f = useField({ name, value, onChange, required, error });
  return (
    <select required={required} {...look} value={f.control.value} onChange={f.control.onChange}>
      {children}
    </select>
  );
}

/** **Mehrzeilig in freiem Aussehen** – Enter ist eine neue Zeile, kein «fertig». */
export function TextArea({ name, value, onChange, required, readOnly, error, ...look }:
  Omit<FieldSpec, 'type' | 'onEnter' | 'hint'> & Look<TextareaHTMLAttributes<HTMLTextAreaElement>>) {
  const f = useField({ name, value, onChange, required, readOnly, error });
  return <textarea required={required} {...look} {...f.control} />;
}
