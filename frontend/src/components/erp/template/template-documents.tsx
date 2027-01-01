'use client';

import { useState } from 'react';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import { FilePlus2, X } from 'lucide-react';
import { qk } from '@/lib/queries';
import { findDocuments } from '@/lib/find';
import { Label } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { ActionButton, Steady } from '@/components/erp/ui/action';

const DraftSheet = dynamic(() => import('@/components/erp/document-draft').then((m) => m.DraftSheet), { ssr: false });

/** Der Name kommt aus der Suche, nicht aus dem Dokument: ein Dokument zu lesen steht als «geöffnet» im Log. */
export function DocumentLine({ nr, may, onRemove }: { nr: number; may: boolean; onRemove: () => void }) {
  const name = useQuery({
    queryKey: qk.catalog('object-name', 'document', nr), staleTime: Infinity, meta: { what: 'Name des Datensatzes' },
    queryFn: () => findDocuments(String(nr)).then((rows) => rows.find((d) => d.object_id === nr)?.name ?? null),
  }).data;
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 14 }}>
      <ObjId value={nr} /><span style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>{name}</span>
      {may && <Steady><ActionButton icon={X} label="Unterlage entfernen" onClick={onRemove} /></Steady>}
    </div>
  );
}

/**
 * ►►► **Die Unterlagen eines Schritts** ◄◄◄ – Zeichnung, Bild, 3D-Modell oder Video, gesucht oder neu abgelegt. Eine Fassung
 * hält sie fest; ob sie taugen, sagt der Server beim Freigeben am Feld `content.steps.<i>.documents`.
 */
export function DocumentsEditor({ at, documents, scope, may, error, onChange }: {
  /** Wofür sie gelten. */
  scope: string; at: string; documents: number[]; may: boolean; error: string | null; onChange: (d: number[]) => void;
}) {
  const [filing, setFiling] = useState(false);
  if (!may && !documents.length) return null;
  const add = (nr: number) => { if (!documents.includes(nr)) onChange([...documents, nr]); };
  return (
    <div data-field={`${at}.documents`} style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8, alignContent: 'start' }}>
      <Label>Unterlagen</Label>
      {documents.map((nr) => <DocumentLine key={nr} nr={nr} may={may} onRemove={() => onChange(documents.filter((d) => d !== nr))} />)}
      {may && (
        <>
          <ObjectSelect label={documents.length ? 'Noch ein Dokument' : 'Dokument'} value={null} find={findDocuments}
            placeholder="Nummer oder Name" error={error} onChange={(nr) => { if (nr) add(nr); }} />
          <div style={{ justifySelf: 'start' }}><Steady><ActionButton icon={FilePlus2} label="Neu ablegen" worded onClick={() => setFiling(true)} /></Steady></div>
          <Quiet>{`Gilt ${scope}. Ein Video als MP4.`}</Quiet>
        </>
      )}
      {!may && error && <ErrorText msg={error} />}
      {filing && <DraftSheet onCancel={() => setFiling(false)} onFiled={(doc) => { setFiling(false); add(doc.object_id); }} />}
    </div>
  );
}
