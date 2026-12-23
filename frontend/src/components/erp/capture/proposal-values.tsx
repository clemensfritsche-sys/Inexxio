'use client';

import { useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { isChange } from '@/lib/proposal';
import { day, NOTHING, whenTitle } from '@/lib/when';
import type { Handgriff, HandgriffValue } from '@/types';

/** ►► **Jeder Wert eines Vorschlags** (`lib/proposal.rowsOf`) – das Wort, der Wert; eine Änderung alt → neu. Nichts wird
 *  still gekürzt: ein langer Text klappt auf. `problems` = die Sätze des Servers je Feld, am Wert, den er meint. ◄◄ */
export function ProposalValues({ h, rows, problems }: {
  h: Handgriff; rows: HandgriffValue[]; problems: Record<string, string[]>;
}) {
  if (!rows.length) return null;
  return (
    <dl className="erp-hg-values">
      {rows.map((r) => (
        <div key={r.field} style={{ display: 'contents' }}>
          <dt>{r.word}</dt>
          <dd>
            {isChange(h) ? <Change r={r} /> : <Said text={r.after ?? ''} />}
            {(problems[r.field] ?? []).map((x) => <span key={x} role="alert" className="erp-hg-refused">{x}</span>)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Change({ r }: { r: HandgriffValue }) {
  // Leer heisst hier: der Wert wird geleert – das steht da, nicht ein Strich.
  const after = r.after ? <Said text={r.after} /> : <b>wird geleert</b>;
  // Weiss niemand, was jetzt dort steht, gibt es kein «alt → neu» – nur den neuen Wert.
  if (!r.known) return after;
  return (
    <span className="erp-hg-change">
      <span className="erp-hg-before"><Said text={r.before ?? ''} /></span>
      <ArrowRight size={12} aria-label="neu" style={{ flex: 'none', color: 'var(--fg-4)' }} />
      <span style={{ minWidth: 0 }}>{after}</span>
    </span>
  );
}

/** Ab hier ist ein Text lang: mehr als vier Zeilen auf einer schmalen Karte. */
const isLong = (text: string) => text.length > 240 || text.split('\n').length > 4;

function Said({ text }: { text: string }) {
  const [all, setAll] = useState(false);
  const shown = dated(text);
  if (!isLong(shown)) return <span className="erp-hg-text">{shown || NOTHING}</span>;
  return (
    <>
      <span className="erp-hg-text" data-short={all ? undefined : true}>{shown}</span>
      <button type="button" className="erp-linkbtn" aria-expanded={all} onClick={() => setAll(!all)}>
        {all ? 'Weniger' : 'Alles zeigen'}</button>
    </>
  );
}

/** Ein Datum kommt als «2027-01-09» – gezeigt wie überall. */
function dated(text: string): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return day(text);
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text)) return whenTitle(text) ?? text;
  return text;
}
