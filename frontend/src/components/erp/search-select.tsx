'use client';

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { ReactNode, RefObject } from 'react';
import { ChevronDown, Search } from 'lucide-react';
import { useSearch } from '@/lib/use-search';
import { useOutside } from '@/lib/use-outside';
import { FieldAction, inputCls } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { FieldFrame } from '@/components/form/field';
import { enterHit, holdClick, unchosen } from '@/lib/unchosen';
import { IdentText } from '@/components/erp/ident-text';
import { groupNr, identMatch } from '@/lib/ident';
import { NOTHING } from '@/lib/when';
import { SEP } from '@/lib/words';

/**
 * **Eine Zeile der Auswahl – in der Form des Scanners**: `label` die Hauptangabe (Objektnummer,
 * tabellarisch), `name` leise daneben. Ohne `name` eine schlichte Zeile.
 */
export interface SelectOption { value: string; label: string; name?: string }

/** Wie eine Zeile als **Text** aussieht – im geschlossenen Feld und beim Filtern. */
export const optionText = (o: SelectOption) => (o.name ? `${o.label}${SEP}${o.name}` : o.label);

/** Durchsuchbare Referenz-Auswahl (Combobox). Filtert Optionen per Tippen –
 *  z. B. «003» findet die Objektnummer 100000003. */
/**
 * Neueste zuerst: die grösste Objektnummer oben – gemeint ist fast immer ein zuletzt angelegter
 * Datensatz. Greift nur, wenn ALLE Werte Zahlen sind.
 */
function newestFirst(options: SelectOption[]): SelectOption[] {
  const isNum = (v: string) => v !== '' && Number.isFinite(Number(v));
  const numeric = options.filter((o) => isNum(o.value));
  // Nicht-numerische Einträge (Platzhalter) bleiben vorn; mehr als einer heisst gemischte
  // Liste – dann bleibt die Reihenfolge des Aufrufers.
  const others = options.filter((o) => !isNum(o.value));
  if (numeric.length < 2 || others.length > 1) return options;
  return [...others, ...numeric.sort((a, b) => Number(b.value) - Number(a.value))];
}

/** Wo die Vorschlagsliste steht – in Bildschirm-Koordinaten, weil sie `fixed` hängt. */
type ListBox = { left: number; top: number; width: number; maxHeight: number };

// Die Masse der Liste an EINER Stelle. `LIST_Z` liegt über dem Dialog des Hauses (60) und
// unter dem Scan-Vollbild (100).
const LIST_GAP = 4;    // Luft zum Feld
const LIST_EDGE = 8;   // Luft zum Fensterrand
const LIST_MIN = 160;  // darunter lohnt sich das Aufklappen nach unten nicht mehr
const LIST_MAX = 240;
const LIST_Z = 70;
const LIST_FLOOR = 96;  // so wenig Platz es auch hat: drei Zeilen
const LIFT_TOP = 16;    // am Handy: so weit unter dem oberen Rand des Sichtbaren steht das Feld
const TELL_WAIT = 300;  // ms: so lange wartet «… ist nicht gewählt», bis der Klick daneben angekommen ist
const LIFT_WAIT = 400;  // ms: so lange wartet das Feld höchstens auf die Tastatur

/**
 * **Was man gerade sieht** (Bildschirm-Koordinaten wie `getBoundingClientRect`): am Handy der
 * `visualViewport` – ohne die eingeblendete Tastatur –, sonst das Fenster.
 */
function visible(): { top: number; bottom: number } {
  const vv = window.visualViewport;
  return vv ? { top: vv.offsetTop, bottom: vv.offsetTop + vv.height } : { top: 0, bottom: window.innerHeight };
}

/** Ein Finger statt einer Maus – dort hebt sich das Feld über die Tastatur. */
const touchScreen = () => window.matchMedia('(hover: none)').matches;

/**
 * ►►► **Am Handy rückt das Feld nach oben** ◄◄◄ – so weit unter den oberen Rand des Sichtbaren,
 * dass die Liste zwischen Feld und Tastatur Platz hat. Gescrollt werden die Flächen, in denen es
 * steht (die Fläche eines Datensatzes scrollt selbst, `DETAIL_PANE`), zuletzt das Fenster.
 */
function lift(el: Element) {
  const view = visible();
  for (let p = el.parentElement; p; p = p.parentElement) {
    if (!/(auto|scroll)/.test(getComputedStyle(p).overflowY) || p.scrollHeight <= p.clientHeight) continue;
    const target = Math.max(view.top, p.getBoundingClientRect().top) + LIFT_TOP;
    p.scrollTop += el.getBoundingClientRect().top - target;
  }
  const r = el.getBoundingClientRect();
  if (r.top < view.top || r.bottom + LIST_MIN > view.bottom) window.scrollBy(0, r.top - view.top - LIFT_TOP);
}

/**
 * ►►► **Die Liste steht am Feld – aber nicht IN ihm.** ◄◄◄ Sie hängt an `document.body` und
 * steht `fixed` an der gemessenen Stelle des Feldes: kein Vorfahr mit `overflow: hidden`
 * oder eigenem Stapelkontext kann sie schneiden oder überdecken.
 */
function useListBox(open: boolean, ref: RefObject<HTMLElement | null>): ListBox | null {
  const [box, setBox] = useState<ListBox | null>(null);
  const measure = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    // Gemessen am Sichtbaren – am Handy endet es über der Tastatur, nicht am Fensterrand.
    const view = visible();
    const below = view.bottom - r.bottom - LIST_GAP - LIST_EDGE;
    const above = r.top - view.top - LIST_GAP - LIST_EDGE;
    // Nach oben nur, wenn es unten wirklich eng wird.
    const up = below < LIST_MIN && above > below;
    const maxHeight = Math.max(LIST_FLOOR, Math.min(LIST_MAX, up ? above : below));
    setBox({
      left: r.left, width: r.width, maxHeight,
      top: up ? Math.max(view.top + LIST_EDGE, r.top - LIST_GAP - maxHeight) : r.bottom + LIST_GAP,
    });
  }, [ref]);

  // Gemessen wird vor dem Zeichnen (`useLayoutEffect`) – sonst blitzt die Liste oben links auf.
  useLayoutEffect(() => {
    if (!open) { setBox(null); return; }
    measure();
    // `capture: true`, damit auch innere Scroll-Container melden – die Liste wandert mit.
    // Die Tastatur kommt und geht über den `visualViewport` – auch dann misst die Liste neu.
    window.addEventListener('scroll', measure, true);
    window.addEventListener('resize', measure);
    const vv = window.visualViewport;
    vv?.addEventListener('resize', measure);
    vv?.addEventListener('scroll', measure);
    return () => {
      window.removeEventListener('scroll', measure, true);
      window.removeEventListener('resize', measure);
      vv?.removeEventListener('resize', measure);
      vv?.removeEventListener('scroll', measure);
    };
  }, [open, measure]);
  return box;
}

/** Am Handy erst heben, wenn die Tastatur steht (der `visualViewport` wird kleiner) – sonst
 *  stimmt das Sichtbare noch nicht; ohne Meldung nach kurzer Zeit (Tastatur schon offen). */
function liftSoon(el: Element) {
  const vv = window.visualViewport;
  let done = false;
  const go = () => {
    if (done) return;
    done = true;
    vv?.removeEventListener('resize', go);
    lift(el);
  };
  vv?.addEventListener('resize', go);
  window.setTimeout(go, LIFT_WAIT);
}

export function SearchSelect({ label, value, onChange, options, required, placeholder,
                               search, emptyOption, action, aside, error, disabled }: {
  label?: string; value: string; onChange: (v: string) => void;
  options: SelectOption[]; required?: boolean; placeholder?: string;
  /**
   * **Eine Handlung AM Feld, nicht daneben** – am rechten Innenrand anstelle des Chevrons.
   */
  action?: { icon: ReactNode; label: string; onClick: () => void; disabled?: boolean };
  /** Rechts neben der Beschriftung (`FieldFrame.aside`). */
  aside?: ReactNode;
  /**
   * **«Nichts» ist eine Wahl – also steht sie in der Liste**: erste Zeile mit dem Wert `''`,
   * und ein leeres Feld zeigt sie an. Ohne die Angabe heisst leer «noch nicht gewählt».
   */
  emptyOption?: string;
  /**
   * **Wo die Auswahl zu gross für eine Liste ist: suchen statt mitgeben.** Mit ihr fragt das
   * Feld beim Tippen den Server; `options` trägt dann nur die gewählte Option. Dieselbe Bauart
   * wie beim Scanner (`candidates` ↔ `suggest`).
   */
  search?: (query: string) => Promise<SelectOption[]>;
  /** Die Abweisung des Servers an diesem Feld. */
  error?: string | null;
  /** Nur lesen: der Wert steht als Text da wie bei jedem Feld. */
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const ref = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  // Die Leer-Zeile steht vor der Sortierung und bleibt vorn.
  const all = emptyOption ? [{ value: '', label: emptyOption }, ...options] : options;
  const selected = all.find((o) => o.value === value);
  const ordered = newestFirst(all);

  // ►► **Getippt ist nicht gewählt – und verschwindet nie still** (`lib/unchosen`). ◄◄ Der Text bleibt beim Klick
  // daneben stehen, darunter der Satz. Er kommt einen Augenblick später: erschiene er mit dem Druck, rückte der
  // Knopf darunter weg, bevor der Klick ankommt.
  const [told, setTold] = useState(false);
  const left = !open && query.trim() !== '';
  useEffect(() => {
    if (!left) { setTold(false); return; }
    const timer = setTimeout(() => setTold(true), TELL_WAIT);
    return () => clearTimeout(timer);
  }, [left]);
  const problem = told && left ? unchosen(query, value !== '' && selected ? optionText(selected) : null) : error || null;
  const shown = selected ? groupNr(optionText(selected)) : '';

  // Entprellt, mit Veralterungs-Schutz – die eine Suche des Hauses (`useSearch`).
  const { hits: found, pending } = useSearch(query, search);

  const box = useListBox(open, ref);

  // Die Liste ist kein Nachfahre des Feldes – darum zählt sie mit, sonst schlösse der Druck
  // sie, bevor der Klick auf eine Zeile ankommt.
  useOutside(open, () => { setOpen(false); if (query.trim()) holdClick(); }, [ref, listRef]);

  // Esc schliesst – wie überall im Haus.
  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      // Nur die Liste – nicht auch den Dialog, in dem das Feld steht (`lib/use-dialog` hört am `window`).
      if (e.key === 'Escape') { e.stopPropagation(); setOpen(false); setQuery(''); }
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  const q = query.trim().toLowerCase();
  const empty = emptyOption ? [{ value: '', label: emptyOption }] : [];
  const filtered = search
    // Serverseitig ist die Antwort die Liste (kein zweiter Filter); die Leer-Zeile bleibt
    // als Rücknahme immer erreichbar.
    ? (q ? [...empty, ...found] : ordered)
    : (q ? ordered.filter((o) => identMatch(optionText(o), q)) : ordered);

  // Gewählt ist gewählt: die Liste zu, und das Feld gibt den Fokus ab (am Handy geht die Tastatur).
  function pick(v: string) { onChange(v); setOpen(false); setQuery(''); input.current?.blur(); }

  // Enter wählt den einen Treffer – nie einen von mehreren und nie, solange die Antwort noch aussteht. Tab geht weiter.
  function onKey(e: React.KeyboardEvent) {
    if (e.key === 'Tab') setOpen(false);
    if (e.key !== 'Enter' || !q) return;
    e.preventDefault();
    const hit = pending ? null : enterHit(filtered, q);
    if (hit) pick(hit.value);
  }

  // Ein stehen gebliebener Text bleibt: wer zurückkommt, sieht seine Treffer wieder.
  function opened() {
    setOpen(true);
    if (touchScreen() && ref.current) liftSoon(ref.current);
  }

  // Mit Beschriftung ist es das eine Feld (`FieldFrame`, `.kt-input`); ohne eine Zelle in einer Zeile.
  const control = (id?: string) => (
    <div style={{ position: 'relative' }}>
      <input
        id={id}
        ref={input}
        value={disabled ? shown || NOTHING : open || left ? query : shown}
        readOnly={disabled}
        aria-invalid={problem ? true : undefined}
        onKeyDown={onKey}
        placeholder={placeholder ?? '— wählen —'}
        onFocus={disabled ? undefined : opened}
        // Schon im Fokus (nach einer Wahl, nach «daneben»): ein Tipp öffnet die Liste wieder.
        onClick={() => { if (!open && !disabled) setOpen(true); }}
        onChange={(e) => { setQuery(e.target.value); if (!open) setOpen(true); }}
        className={label ? 'kt-input' : inputCls}
        style={disabled ? undefined : { paddingRight: label ? 48 : action ? 34 : 28 }}
      />
      {disabled ? null : action ? (
        // Die Liste schliesst, bevor die Aktion läuft – sie steht INNERHALB des Feldes,
        // also greift der Klick-daneben-Schliesser nicht.
        <FieldAction {...action}
          onClick={() => { setOpen(false); setQuery(''); action.onClick(); }} />
      ) : open
        ? <Search size={label ? 16 : 14} style={label ? glyphWide : glyph} />
        : <ChevronDown size={label ? 16 : 14} style={label ? glyphWide : glyph} />}
    </div>
  );

  return (
    <div ref={ref} style={{ position: 'relative' }}>
      {label ? <FieldFrame label={label} aside={aside} mark={required && !value && !disabled && 'missing'}
        note={problem ? { text: problem, tone: 'danger' } : null}>{control}</FieldFrame> : <>{control()}{problem && <ErrorText msg={problem} />}</>}
      {open && box && createPortal(
        // `onMouseDown`: der Druck auf eine Zeile nimmt dem Feld den Fokus nicht – sonst ginge am
        // Handy die Tastatur zu, alles verschöbe sich, und der Tipp träfe daneben.
        <div ref={listRef} onMouseDown={(e) => e.preventDefault()} style={{ position: 'fixed', zIndex: LIST_Z, left: box.left, top: box.top, width: box.width, maxHeight: box.maxHeight, overflowY: 'auto', background: 'var(--bg-1)', border: '1px solid var(--border-1)', borderRadius: 'var(--r)', boxShadow: 'var(--shadow-lg)' }}>
          {filtered.length === 0 ? (
            <div style={{ padding: '10px 12px', fontSize: 13, color: 'var(--fg-4)' }}>
              {search && !q ? 'Nummer oder Name eingeben' : pending ? 'Sucht …' : 'Keine Treffer'}
            </div>
          ) : filtered.map((o) => (
            <button key={o.value} type="button" onClick={() => pick(o.value)}
              style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', textAlign: 'left', padding: '8px 12px', fontSize: 13, border: 'none',
                background: o.value === value ? 'var(--accent-soft)' : 'var(--bg-1)', color: o.value === value ? 'var(--accent-ink)' : 'var(--fg-1)', cursor: 'pointer' }}>
              <OptionRow option={o} />
            </button>
          ))}
        </div>,
        document.body,
      )}
    </div>
  );
}

/**
 * **Die eine Zeilenform einer Datensatz-Auswahl** – identisch im Feld und in der Suchleiste
 * des Scanners (`components/scan/scan-dialog.tsx`). Ohne `name` eine schlichte Zeile.
 */
export function OptionRow({ option }: { option: SelectOption }) {
  if (!option.name) return <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}><IdentText text={option.label} /></span>;
  return (
    <>
      <span className="ix-tnum" style={{ fontWeight: 600, flex: 'none' }}><IdentText text={option.label} /></span>
      <span style={{ opacity: .75, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{option.name}</span>
    </>
  );
}

const glyph: React.CSSProperties = {
  position: 'absolute', right: 9, top: '50%', transform: 'translateY(-50%)',
  color: 'var(--fg-4)', pointerEvents: 'none',
};
const glyphWide: React.CSSProperties = { ...glyph, right: 16 };
