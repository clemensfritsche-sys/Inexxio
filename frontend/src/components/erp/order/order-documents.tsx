'use client';

import { Fragment, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Box, ExternalLink } from 'lucide-react';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { isStep } from '@/lib/model';
import { mimeIcon } from '@/components/erp/documents';
import { DocumentPaper } from '@/components/erp/document-detail';
import { useTouch } from '@/lib/use-touch';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { IdentText } from '@/components/erp/ident-text';
import { ObjId } from '@/components/erp/obj-id';
import type { StepDocument } from '@/types';

/**
 * ►►► **Die Unterlagen eines Schritts in der Halle** ◄◄◄ – je Unterlage ein grosser Knopf, dahinter 3D-Modell, Zeichnungen und
 * Zuschnitte der Artikelfassung, die gebaut wird. Ein Tipp öffnet sie gleich hier, ein zweiter schliesst sie; geholt wird erst beim Tippen.
 * Lesen ist keine Arbeit: sie stehen auch bei verschlossenem Auftrag da.
 */
export function StepDocuments({ documents, models }: { documents: StepDocument[]; models: StepDocument[] }) {
  const [open, setOpen] = useState<number | null>(null);
  const all = [...documents, ...models.filter((m) => !documents.some((d) => d.object_id === m.object_id))];
  if (!all.length) return null;
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8 }}>
      {/* Geöffnet steht sie gleich unter ihrem Knopf; breit rücken die übrigen Knöpfe in die Lücke daneben (`dense`). */}
      <div className="erp-choice" role="group" aria-label="Unterlagen" style={{ gridAutoFlow: 'dense' }}>
        {all.filter((d) => !d.problem).map((d) => {
          const Icon = isStep(d.mime ?? '') ? Box : mimeIcon(d.mime ?? '');
          return (
            <Fragment key={d.object_id}>
              <button type="button" className="erp-choice-tile" aria-pressed={open === d.object_id}
                onClick={() => setOpen(open === d.object_id ? null : d.object_id)}>
                <Icon size={20} aria-hidden />
                <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}><IdentText text={!d.version_nr ? d.name ?? '' : isStep(d.mime ?? '') ? `3D-Modell ${d.version_nr}` : `${d.name} ${d.version_nr}`} /></span>
              </button>
              {open === d.object_id && <Opened id={d.object_id} />}
            </Fragment>
          );
        })}
      </div>
      {all.filter((d) => d.problem).map((d) => (
        <Quiet key={d.object_id}>Unterlage <ObjId value={d.object_id} />: {d.problem}</Quiet>
      ))}
    </div>
  );
}

/** Eine geöffnete Unterlage. Ein PDF zeigt das iPhone eingebettet oft nur mit der ersten Seite, darum dazu ganz. */
function Opened({ id }: { id: number }) {
  // Einmal geholt genügt: jedes Holen steht als «geöffnet» im Log.
  const q = useQuery({ queryKey: qk.document(id), queryFn: ({ signal }) => api.getDocument(id, { signal }), staleTime: Infinity,
    meta: { what: 'Dokument' } });
  const touch = useTouch();   // am Handy trägt die Ansicht selbst den Knopf
  const doc = q.data;
  if (!doc) return <div style={{ gridColumn: '1 / -1' }}>{q.error ? <ErrorText msg={q.error.message} /> : <Quiet>Wird geladen</Quiet>}</div>;
  const url = doc.file_url ? assetUrl(doc.file_url) : null;
  return (
    <div style={{ gridColumn: '1 / -1', display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8, justifyItems: 'start' }}>
      {url && !touch && doc.mime === 'application/pdf' && (
        <a href={url} target="_blank" rel="noreferrer" className="erp-actbtn erp-actbtn-neutral">
          <ExternalLink size={16} aria-hidden /> Ganzes PDF öffnen
        </a>
      )}
      <DocumentPaper url={url} mime={doc.mime} html={doc.html} pdf={doc.pdf_url} filename={doc.filename} objectId={doc.object_id}
        wide={!isStep(doc.mime, doc.filename)} />
    </div>
  );
}
