'use client';

import { createContext, useContext } from 'react';
import { TriangleAlert } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { SEP } from '@/lib/words';

/** **Der Vorschlag, aus dem der offene Entwurf kommt** – `null`: selbst begonnen. Gesetzt vom Detail des Feeds. */
export const DraftOrigin = createContext<{ handgriff: number; onDropped: () => void } | null>(null);

/**
 * ►►► **Die Zeile zuoberst in einem Entwurf.** ◄◄◄ Was aus dem Vorschlag nicht hineinpasste (`lib/proposal.leftOver`; mit der
 * Freigabe sähe es sonst niemand wieder), was noch fehlt (am Handy zeigt ein gesperrter Knopf keinen Grund), und der
 * Ausweg: verlassen lässt den Vorschlag offen, «Nicht mehr nötig» legt ihn weg.
 */
export function ProposalLeft({ items, missing, note }: {
  items: readonly string[] | null | undefined;
  /** Was noch fehlt, in den Worten der Felder – steht nur bei einem Vorschlag. */
  missing?: readonly string[];
  /** Ein Satz, der immer dasteht. */
  note?: string;
}) {
  const from = useContext(DraftOrigin);
  const lacks = from && missing?.length ? missing.join(', ') : '';
  return (
    <>
      {(note || lacks) && (
        <p role="note" className="erp-hg-missing">
          <TriangleAlert size={15} aria-hidden />
          <span>{note || <><b>Fehlt noch:</b> {lacks}</>}</span>
        </p>
      )}
      {!!items?.length && (
        <p role="note" className="erp-hg-missing">
          <TriangleAlert size={15} aria-hidden />
          <span><b>Aus dem Vorschlag nicht übernommen:</b> {items.join(SEP)}</span>
        </p>
      )}
      {from && <Origin {...from} />}
    </>
  );
}

function Origin({ handgriff, onDropped }: { handgriff: number; onDropped: () => void }) {
  const { busy, error, run } = useAction('Ging nicht.');
  return (
    <div className="erp-hg-origin">
      <span>{error || 'Aus einem Vorschlag. Zurück lässt ihn offen.'}</span>
      <button type="button" className="erp-actbtn erp-actbtn-neutral erp-hg-btn" disabled={busy} data-tip={NOT_NEEDED}
        onClick={() => void run(async () => { await api.dropHandgriff(handgriff); onDropped(); })}>Nicht mehr nötig</button>
    </div>
  );
}

/** Was «Nicht mehr nötig» tut – an der Karte und im Entwurf derselbe Satz. */
export const NOT_NEEDED = 'Der Vorschlag verschwindet. Im ERP ändert sich nichts.';
