'use client';

import { createContext, useContext } from 'react';
import { IdentText } from '@/components/erp/ident-text';
import { formatObjectId } from '@/lib/utils';

/** Den Datensatz zu einer Objektnummer öffnen – mit `part` (`data-todo`) gleich an dieser Stelle. */
type Nav = (objectId: number, part?: string) => void;
export const ErpNavContext = createContext<Nav | null>(null);

export function useErpNav(): Nav | null {
  return useContext(ErpNavContext);
}

/**
 * ►►► **Eine Nummer, die sich öffnen lässt, ist eine Marke** (U56, U58) ◄◄◄ – graue Fläche, überall dieselbe Form
 * (`.erp-objid`): in Feldern, Zeilen, Tabellen, Sätzen und im Verlauf. Ohne Ziel (kein ERP darum, keine Nummer) steht
 * nur der Text da. Wer eine Nummer bloss zeigt, nimmt `IdentText`.
 */
export function ObjId({ value, label, still = false, part }: {
  value: number | null | undefined;
  /** **Wie die Nummer heisst**, wenn sie genauer ist als der Datensatz (Fassung
   *  `100000123-3` → geöffnet wird der Artikel oder die Vorlage), oder sein Name. */
  label?: string;
  /** Die Zeile darum ist schon der Weg zum Datensatz – die Marke ist nur Kennung (kein Knopf im Knopf). */
  still?: boolean;
  /** Gleich an diese Stelle des Datensatzes springen (`data-todo`). */
  part?: string;
}) {
  const nav = useErpNav();
  const text = <IdentText text={label ?? formatObjectId(value)} />;
  if (still) return <span className="erp-objid">{text}</span>;
  if (!nav || value == null) return <span className="ix-tnum">{text}</span>;
  return (
    <button type="button" className="erp-objid" data-tip="Datensatz öffnen"
      onClick={(e) => { e.stopPropagation(); nav(value, part); }}>{text}</button>
  );
}
