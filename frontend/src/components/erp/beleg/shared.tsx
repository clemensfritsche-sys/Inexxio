'use client';

import { useCallback, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Check, PenLine, Send as SendIcon } from 'lucide-react';
import { useOutside } from '@/lib/use-outside';
import type { LucideIcon } from 'lucide-react';
import type { CSSProperties, ReactNode } from 'react';
import { ObjectSelect } from '@/components/erp/object-select';
import { SearchSelect } from '@/components/erp/search-select';
import type { VoucherEmbed, VoucherUpdate } from '@/types';

/**
 * **Die Bausteine des Belegs** – die Formen, die jeder Abschnitt der Karte teilt
 * (`beleg-work.tsx` setzt sie zusammen). Eine Form je Sache: `Editable` (die
 * Auszeichnung), darauf `DocPick` (Aufzählung), `DocRef` (Datensatz) und `DocFind`
 * (gesuchte Belege); `Section` ist der ruhige Kopf jedes Abschnitts.
 */
export type Filled = Omit<VoucherEmbed,
  'stages' | 'entries' | 'allowed' | 'can' | 'quotes' | 'lines' | 'documents'> & {
  stages: NonNullable<VoucherEmbed['stages']>;
  entries: NonNullable<VoucherEmbed['entries']>;
  allowed: NonNullable<VoucherEmbed['allowed']>;
  can: NonNullable<VoucherEmbed['can']>;
  quotes: NonNullable<VoucherEmbed['quotes']>;
  lines: NonNullable<VoucherEmbed['lines']>;
  documents: NonNullable<VoucherEmbed['documents']>;
};

/** Der Beleg mit den Listen, die der Dienst immer liefert – leer statt fehlend. */
export function filled(v: VoucherEmbed): Filled {
  return {
    ...v,
    stages: v.stages ?? [], entries: v.entries ?? [], allowed: v.allowed ?? [],
    can: v.can ?? [], quotes: v.quotes ?? [], lines: v.lines ?? [],
    documents: v.documents ?? [],
  };
}

/** Eine Handlung am Beleg – `action` ist eines der Verben (`VERBS`, generiert). */
export type Action = { action: VoucherUpdate['action'] } & Record<string, unknown>;
export type Send = (body: Action) => Promise<unknown> | void;

/**
 * **Darf man das hier tun?** – `can` ist Auskunft **und** Tor (`services/voucher`):
 * dieselbe Liste rendert die Knöpfe und weist ab.
 */
export function may(d: Filled, action: string): boolean {
  return d.can.includes(action);
}

/**
 * **Das Symbol sagt, ob etwas hinausgeht** (B28, B35): gibt dieses Verb ein Papier an die Partei
 * hinaus (`paper_verbs` vom Server), fliegt der Papierflieger; sonst wird nur erfasst – der Stift.
 * Die eine Stelle für jeden Knopf am Beleg, der nach «senden» aussehen könnte.
 */
export function paperIcon(d: Filled, verb: string): LucideIcon {
  return (d.paper_verbs ?? []).includes(verb) ? SendIcon : PenLine;
}

/** **Was fehlt, damit der Knopf kann** – die erste Lücke vom Server (`gaps`), als Satz; ohne
 *  Lücke `fallback`. Der eine Wortlaut für jeden gesperrten Beleg-Knopf. */
export function gapsWord<F extends string | null = string>(
  d: Filled, fallback: F = 'Geht in dieser Lage nicht.' as F,
): string | F {
  const g = (d.gaps ?? [])[0];
  return g ? `Dafür fehlt ${g.field_label} bei «${g.record_label}».` : fallback;
}

/**
 * **Gibt das Modul diesen Wert vor?** (`fixed`) – dann steht er fest, punktiert, mit dem
 * Grund im Hover (`fixed_hint`). Das Modul ist Master.
 */
export function isFixed(d: Filled, field: string): boolean {
  return (d.fixed ?? []).includes(field);
}

/**
 * **Ein Feld auf dem Beleg sieht aus wie der Beleg**: kein Rahmen, keine Fläche – was es
 * von einer gedruckten Zeile unterscheidet, ist allein `.ix-editable`.
 */
export const DOC_FIELD: CSSProperties = {
  background: 'transparent', border: 0, outline: 'none', padding: 0,
  font: 'inherit', color: 'inherit',
};

/** Wo noch nichts dasteht («—»), muss der Wähler trotzdem zu treffen sein. */
const MIN_PICK = 44;

/**
 * **Ein Wert, den man ändern kann** – die eine Hülle: `.ix-editable` (getönt, ohne
 * Layoutwirkung, so gross wie das Feld). Ein Pflichtwert ohne Wert trägt sie warnfarben
 * (`missing`); die Regel selbst steht im Dienst (`voucher.ask_problem`).
 */
export function Editable({ as: Tag = 'span', style, title, missing, children }: {
  as?: 'span' | 'div';
  style?: CSSProperties;
  title?: string;
  missing?: boolean;
  children: ReactNode;
}) {
  const box: CSSProperties = Tag === 'span'
    ? { display: 'inline-flex', width: 'fit-content', maxWidth: '100%', ...style }
    : { display: 'flex', ...style };
  return (
    <Tag className={`ix-editable${missing ? ' is-missing' : ''}`}
      style={box}
      {...(missing ? { 'aria-invalid': true as const } : {})}
      {...(title ? { 'data-tip': missing ? `${title} – Pflichtangabe` : title } : {})}>
      {children}
    </Tag>
  );
}

/**
 * **Ein Wert, den das Modul vorgibt** – gedruckt, punktiert unterstrichen, der Grund im
 * Hover. Er sieht nicht änderbar aus, weil er es nicht ist.
 */
export function FixedValue({ hint, face, children }: {
  hint: string; face?: CSSProperties; children: ReactNode;
}) {
  return (
    <span data-tip={hint} style={{
      width: 'fit-content', borderBottom: '1px dotted var(--fg-3)', ...face,
    }}>{children}</span>
  );
}

/**
 * **Der gedruckte Wert IST das Bedienelement**: sichtbar ein `<span>` in der Schrift, die
 * dort ohnehin steht, bedienbar über **die Liste des Hauses** (dieselbe wie jede Suche,
 * `search-select`): ein Klick öffnet sie unter dem Wert, die gewählte Zeile ist hell, Pfeile und
 * Enter wählen, Escape oder ein Klick daneben schliessen. Keine Liste des Browsers – die sah in
 * jedem Browser anders aus und nie wie der Beleg.
 */
export function DocPick({ on, value, text, options, face, tip, aria, missing, onChange }: {
  /** API-Schlüssel des Wertes – wie an jedem Feld (für die Stelle, an der eine Abweisung steht). */
  name: string;
  on: boolean;
  value: string;
  text: ReactNode;
  options: { value: string; label: string }[];
  face?: CSSProperties;
  tip?: string;
  aria: string;
  missing?: boolean;
  onChange: (value: string) => void;
}) {
  const shown = <span aria-hidden style={{ whiteSpace: 'pre-line', ...face }}>{text}</span>;
  if (!on) return shown;
  return (
    <Editable title={tip} missing={missing} style={{ maxWidth: '100%' }}>
      <PickList value={value} options={options} aria={aria} onChange={onChange}>{shown}</PickList>
    </Editable>
  );
}

/** Die Liste hinter einem gedruckten Wert – am `body` (kein Vorfahr schneidet sie ab). */
function PickList({ value, options, aria, onChange, children }: {
  value: string; options: { value: string; label: string }[]; aria: string;
  onChange: (value: string) => void; children: ReactNode;
}) {
  const [at, setAt] = useState<number | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<{ left?: number; right?: number; top: number; minWidth: number } | null>(null);
  const open = at !== null;
  const close = () => setAt(null);
  useOutside(open, close, [button, list]);
  function show() {
    const r = button.current?.getBoundingClientRect();
    if (!r) return;
    // Unter dem Wert; steht er weit rechts (die Währung an der Summe), bündig an seinem rechten Rand.
    const minWidth = Math.max(r.width + 4, 200);
    const side = r.left + 360 > window.innerWidth
      ? { right: Math.max(8, window.innerWidth - r.right - 2) } : { left: Math.max(8, r.left - 2) };
    setBox({ ...side, top: r.bottom + 6, minWidth });
    setAt(Math.max(0, options.findIndex((o) => o.value === value)));
  }
  function pick(v: string) { close(); button.current?.focus(); if (v !== value) onChange(v); }
  function key(e: React.KeyboardEvent) {
    if (!open) {
      if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(); }
      return;
    }
    // Nur die Liste – nicht auch den Dialog, in dem der Beleg steht (`lib/use-dialog`).
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); setAt((at + 1) % options.length); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setAt((at - 1 + options.length) % options.length); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); const o = options[at]; if (o) pick(o.value); }
    else if (e.key === 'Tab') close();
  }
  return (
    <>
      <button ref={button} type="button" aria-label={aria} aria-haspopup="listbox" aria-expanded={open}
        onClick={() => (open ? close() : show())} onKeyDown={key}
        style={{ ...DOC_FIELD, cursor: 'pointer', textAlign: 'left', maxWidth: '100%', minWidth: 24 }}>
        {children}
      </button>
      {open && box && createPortal(
        <div ref={list} role="listbox" aria-label={aria}
          style={{ position: 'fixed', zIndex: 70, left: box.left, right: box.right, top: box.top, minWidth: box.minWidth,
                   maxWidth: 'min(360px, calc(100vw - 16px))', maxHeight: 320, overflowY: 'auto', padding: 4,
                   background: 'var(--bg-1)', border: '1px solid var(--border-1)', borderRadius: 'var(--r-md)',
                   boxShadow: 'var(--shadow-lg)' }}>
          {options.map((o, i) => {
            const chosen = o.value === value;
            return (
              <button key={o.value} type="button" role="option" aria-selected={chosen}
                onMouseEnter={() => setAt(i)} onClick={() => pick(o.value)}
                style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', textAlign: 'left',
                         padding: '7px 10px', border: 'none', borderRadius: 'var(--r-sm)', fontSize: 13,
                         cursor: 'pointer', color: chosen ? 'var(--accent-ink)' : 'var(--fg-1)',
                         fontWeight: chosen ? 600 : 400,
                         background: i === at ? 'var(--bg-2)' : chosen ? 'var(--accent-soft)' : 'transparent' }}>
                <span style={{ flex: 1, minWidth: 0, whiteSpace: 'nowrap' }}>{o.label}</span>
                {chosen && <Check size={14} />}
              </button>
            );
          })}
        </div>,
        document.body,
      )}
    </>
  );
}

/**
 * **Ein Datensatz auf dem Beleg** – im Ruhezustand der gedruckte Name mit der
 * Auszeichnung, der Klick macht daraus die Suche (`ObjectSelect`). `open` darf der Aufrufer
 * setzen: «Partner wählen» in der Leiste öffnet genau diese Suche.
 */
export function DocRef<T extends { object_id: number; name: string }>({
  on, text, placeholder, value, selected, find, face, tip, open: opened, onOpen, onChange,
}: {
  on: boolean;
  text: ReactNode;
  placeholder: string;
  value: number | null;
  selected?: T | null;
  find: (query: string) => Promise<T[]>;
  face?: CSSProperties;
  tip?: string;
  open?: boolean;
  onOpen?: (open: boolean) => void;
  onChange: (objectId: number | null, option: T | null) => void;
}) {
  const [own, setOwn] = useState(false);
  const open = opened ?? own;
  const setOpen = onOpen ?? setOwn;
  // **Wer klickt, will tippen** – ohne den Sprung ins Feld kostet die Wahl zwei Klicks.
  const focus = useCallback((node: HTMLDivElement | null) => {
    node?.querySelector('input')?.focus();
  }, []);

  if (!on) return <span style={face}>{text}</span>;
  if (!open) {
    return (
      <Editable title={tip}>
        <button type="button" onClick={() => setOpen(true)}
          style={{ ...DOC_FIELD, ...face, cursor: 'pointer', textAlign: 'left',
                   maxWidth: '100%' }}>
          {text}
        </button>
      </Editable>
    );
  }
  return (
    <div ref={focus} style={{ minWidth: 0 }}>
      <Editable as="div" style={{ minWidth: 190 }}>
        <ObjectSelect<T>
          value={value} selected={selected} placeholder={placeholder} find={find}
          onChange={(n, option) => { setOpen(false); onChange(n, option); }}
        />
      </Editable>
    </div>
  );
}

/**
 * **Eine Liste von Belegen** – gesucht auf dem Server (`SearchSelect.search`), die
 * Vorschläge vorab (`options`). Ohne Kamera: eine Rechnung zieht keine Objektnummer.
 */
export function DocFind({ on, text, value, options, placeholder, emptyOption, face, tip,
                          search, onChange }: {
  on: boolean;
  text: ReactNode;
  value: string;
  options: { value: string; label: string }[];
  placeholder: string;
  emptyOption: string;
  face?: CSSProperties;
  tip?: string;
  search: (query: string) => Promise<{ value: string; label: string }[]>;
  onChange: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const focus = useCallback((node: HTMLDivElement | null) => {
    node?.querySelector('input')?.focus();
  }, []);

  if (!on) return <span style={face}>{text}</span>;
  if (!open) {
    return (
      <Editable title={tip} style={{ minWidth: MIN_PICK }}>
        <button type="button" onClick={() => setOpen(true)}
          style={{ ...DOC_FIELD, ...face, cursor: 'pointer', textAlign: 'left',
                   maxWidth: '100%' }}>
          {text}
        </button>
      </Editable>
    );
  }
  return (
    <div ref={focus} style={{ minWidth: 0 }}>
      <Editable as="div" style={{ minWidth: 'min(100%, 220px)' }}>
        <SearchSelect value={value} options={options} placeholder={placeholder}
          emptyOption={emptyOption} search={search}
          onChange={(v) => { setOpen(false); onChange(v); }} />
      </Editable>
    </div>
  );
}

/** **Der Abstand zwischen zwei Abschnitten** – er gehört der Gattung, nicht der Aufrufstelle. */
const SECTION_GAP = 30;

/**
 * **Ein Abschnitt des Belegs** – ein ruhiger Kopf (Titel links, eine leise Auskunft
 * rechts), keine Leiste, kein Punkt: wie weit der Beleg ist, sagen die Stationen oben.
 * Eingefrorene Abschnitte bleiben offen sichtbar – es wird nichts zusammengeklappt.
 */
export function Section({ title, aside, first, children }: {
  title: string;
  aside?: ReactNode;
  first?: boolean;
  children: ReactNode;
}) {
  return (
    <section data-where-section={title} style={{ marginTop: first ? 0 : SECTION_GAP, minWidth: 0 }}>
      <header className="flex items-baseline justify-between" style={{
        gap: 12, margin: '0 0 14px', font: '600 14px var(--font-display)',
        letterSpacing: '-.01em', color: 'var(--fg-1)',
      }}>
        <span>{title}</span>
        {aside && (
          <small style={{ font: '400 12.5px var(--font-body)', color: 'var(--fg-3)',
                          textAlign: 'right' }}>{aside}</small>
        )}
      </header>
      {children}
    </section>
  );
}

/** **Beschriftung über dem Wert** – die Anatomie jeder benannten Angabe dieses Belegs. */
export function Stacked({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col" style={{ gap: 2, minWidth: 0 }}>
      <span className="ix-micro">{label}</span>
      {children}
    </div>
  );
}

/** Eine Pflichtangabe, die fehlt – klein, rot, an ihrer Stelle. Erfunden wird nichts. */
export function Missing({ what }: { what: string }) {
  return <span className="ix-micro" style={{ color: 'var(--danger)' }}>{what} fehlt</span>;
}

/**
 * **Eine leise Auskunft** – die Blase steht darüber; `width: fit-content` hält das Element
 * so breit wie seinen Text.
 */
export function Note({ tip, color, children }: {
  tip?: string | null; color?: string; children: ReactNode;
}) {
  return (
    <span className="inline-flex items-center"
      style={{ gap: 6, fontSize: 11.5, color: color ?? 'var(--fg-3)', width: 'fit-content',
               flex: 'none', minWidth: 0 }}
      {...(tip ? { 'data-tip': tip } : {})}>
      {children}
    </span>
  );
}

/**
 * **Ein Kasten, in dem etwas erfasst wird** – grau getönt, ohne Rahmen: die Offerte des
 * Lieferanten, die Lieferantenrechnung, der Ausfuhrnachweis, eine Zahlung.
 */
export function FieldBox({ children, tone }: {
  children: ReactNode;
  /** Ein Hinweis, der eine Entscheidung verlangt (Abweichung, Nachweis fehlt). */
  tone?: 'warning';
}) {
  return (
    <div className="flex flex-col kt-on-grey" style={{
      gap: 10, padding: '10px 12px', borderRadius: 'var(--r-md)', minWidth: 0,
      background: tone ? 'var(--warning-bg)' : 'var(--bg-2)',
      border: tone ? '1px solid var(--warning)' : '1px solid var(--border-1)',
    }}>{children}</div>
  );
}

/** Ein Satz ohne Zahl-Vorzeichen – für «0.42» aus «-0.42». */
export function unsigned(amount: string): string {
  return amount.trim().replace(/^[-+]/, '');
}
