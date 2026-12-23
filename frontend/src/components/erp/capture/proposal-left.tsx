import { TriangleAlert } from 'lucide-react';
import { SEP } from '@/lib/words';

/** ►► **Was aus einem Vorschlag nicht in den Entwurf passte** (`lib/proposal.leftOver`) – oben, bevor jemand freigibt:
 *  mit der Freigabe ist der Vorschlag erledigt, und niemand sähe es sonst wieder. ◄◄ */
export function ProposalLeft({ items }: { items: readonly string[] | null | undefined }) {
  if (!items?.length) return null;
  return (
    <p role="note" className="erp-hg-missing">
      <TriangleAlert size={15} aria-hidden />
      <span><b>Aus dem Vorschlag nicht übernommen:</b> {items.join(SEP)}</span>
    </p>
  );
}
