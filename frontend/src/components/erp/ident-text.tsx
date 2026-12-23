import type { ReactNode } from 'react';
import { identParts } from '@/lib/ident';

/**
 * ►►► **Text, in dem Kennungen lesbar stehen** – Objektnummern «100 000 216», IBAN «CH93 0076 …» (U56). ◄◄◄
 * Der Abstand ist CSS (`.ix-id`), kein Zeichen: kopiert und gesucht wird ohne ihn, und umgebrochen wird nie mitten
 * in einer Nummer. Was sonst im Text steht, bleibt unberührt.
 */
export function IdentText({ text }: { text: string }): ReactNode {
  const parts = identParts(text);
  if (parts.every((p) => typeof p === 'string')) return text;
  const nodes = parts.map((p, i) => (typeof p === 'string' ? p
    : <span key={i} className="ix-id">{p.map((g, j) => <span key={j}>{g}</span>)}</span>));
  // Eine Hülle: in einer Flex-Zeile wäre sonst jedes Stück ein eigenes Glied mit Abstand.
  return nodes.length === 1 ? nodes[0] : <span>{nodes}</span>;
}
