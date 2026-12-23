'use client';

import { createContext, useContext } from 'react';
import { formatObjectId } from '@/lib/utils';

/** Den Datensatz zu einer Objektnummer öffnen – mit `part` (`data-todo`) gleich an dieser Stelle. */
type Nav = (objectId: number, part?: string) => void;
export const ErpNavContext = createContext<Nav | null>(null);

export function useErpNav(): Nav | null {
  return useContext(ErpNavContext);
}

/**
 * Zeigt eine 9-stellige Objektnummer an. Liegt ein Navigations-Handler im Context
 * (ERP-Feed) und ist die Nummer vorhanden, wird sie zum klickbaren Link, der den
 * referenzierten Datensatz öffnet.
 */
export function ObjId({ value, mono = true, label, still = false, part, style }: {
  value: number | null | undefined;
  mono?: boolean;
  /** **Wie die Nummer heisst**, wenn sie genauer ist als der Datensatz (Fassung
   *  `100000123-3` → geöffnet wird der Artikel oder die Vorlage). */
  label?: string;
  /** Die Zeile darum ist schon der Weg zum Datensatz – die Nummer ist nur Kennung (kein Knopf
   *  im Knopf), sieht aber gleich aus und leuchtet mit der Zeile (`.erp-objid`). */
  still?: boolean;
  /** Gleich an diese Stelle des Datensatzes springen (`data-todo`). */
  part?: string;
  style?: React.CSSProperties;
}) {
  const nav = useErpNav();
  const text = label ?? formatObjectId(value);
  // **Eine Objektnummer sieht überall gleich aus**: feste Grösse, Ziffern tabellarisch.
  const baseStyle: React.CSSProperties = {
    fontFamily: mono ? 'var(--font-mono), monospace' : undefined,
    fontSize: 12.5, fontWeight: 600, fontVariantNumeric: 'tabular-nums', lineHeight: 1.4, ...style,
  };
  if (still) return <span className="erp-objid" style={baseStyle}>{text}</span>;
  if (!nav || value == null) {
    return <span style={baseStyle}>{text}</span>;
  }
  // ►►► **Sie sieht aus wie eine Nummer, nicht wie ein Hyperlink** ◄◄◄ – im Ruhezustand in
  // Textfarbe; Farbe und Unterstreichung erst beim Zeigen (`.erp-objid`). Form wie ohne Ziel.
  return (
    <button
      type="button"
      className="erp-objid"
      onClick={(e) => { e.stopPropagation(); nav(value, part); }}
      data-tip="Datensatz öffnen"
      style={baseStyle}
    >
      {text}
    </button>
  );
}
