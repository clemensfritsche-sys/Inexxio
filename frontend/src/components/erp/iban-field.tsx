'use client';

import { useLayoutEffect, useRef } from 'react';
import type { ClipboardEvent } from 'react';
import { Field } from '@/components/form/field';
import { groupIban, plainIban, typeIban } from '@/lib/ident';

/**
 * ►►► **Das eine IBAN-Feld** – gezeigt in Vierergruppen, auch beim Tippen und Einfügen; der Wert (und was man daraus
 * kopiert) trägt keine Abstände (U56). ◄◄◄ Die Schreibmarke bleibt hinter ihrem Zeichen (`lib/ident.typeIban`).
 */
export function IbanField({ value, onChange, name = 'iban', label = 'IBAN', ...field }: {
  value: string; onChange: (plain: string) => void; name?: string; label?: string; required?: boolean;
  info?: string; error?: string | null; autoFocus?: boolean; onEnter?: (el: HTMLElement) => void;
}) {
  const typed = useRef<{ el: HTMLInputElement; caret: number; kind?: string } | null>(null);
  // Vor dem Zeichnen, nach jedem Tippen: React setzt den gruppierten Wert und schöbe die Marke sonst ans Ende.
  useLayoutEffect(() => {
    const at = typed.current;
    typed.current = null;
    if (at && document.activeElement === at.el) at.el.setSelectionRange(at.caret, at.caret);
  });
  const change = (raw: string) => {
    const at = typed.current;
    const next = typeIban(value, raw, at?.caret ?? raw.length, at?.kind);
    if (at) at.caret = next.caret;
    onChange(next.value);
  };
  const copy = (e: ClipboardEvent<HTMLDivElement>) => {
    const el = e.target;
    if (!(el instanceof HTMLInputElement) || el.selectionStart === el.selectionEnd) return;
    e.preventDefault();
    e.clipboardData.setData('text/plain', plainIban(el.value.slice(el.selectionStart ?? 0, el.selectionEnd ?? 0)));
    // `preventDefault` hält auch das Löschen auf; über den Browser gelöscht bleibt «Rückgängig» am Leben.
    if (e.type === 'cut') document.execCommand('delete');
  };
  return (
    <div onCopy={copy} onCut={copy} style={{ display: 'contents' }}
      onChangeCapture={(e) => {
        const el = e.target as HTMLInputElement;
        typed.current = { el, caret: el.selectionStart ?? el.value.length, kind: (e.nativeEvent as InputEvent).inputType };
      }}>
      <Field {...field} name={name} label={label} value={groupIban(value)} onChange={change}
        placeholder="CH00 0000 0000 0000 0000 0" autoComplete="off" maxLength={50} />
    </div>
  );
}
