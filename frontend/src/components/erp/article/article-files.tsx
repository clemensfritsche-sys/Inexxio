'use client';

import { useState } from 'react';
import dynamic from 'next/dynamic';
import { Box, FilePlus2 } from 'lucide-react';
import { api } from '@/lib/api';
import { findDocuments, type Choice } from '@/lib/find';
import { ARTICLE_WORDS } from '@/lib/vocab';
import { SEP } from '@/lib/words';
import { isStep } from '@/lib/model';
import { roleOf, type ArticleFile, type ArticleForm } from '@/lib/article-draft';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { DocumentLine } from '@/components/erp/template/template-documents';
import { useErpNav } from '@/components/erp/obj-id';
import { Field } from '@/components/form/field';

const DraftSheet = dynamic(() => import('@/components/erp/document-draft').then((m) => m.DraftSheet), { ssr: false });

const W = ARTICLE_WORDS.fields;
const ROLE_TIP: Record<ArticleFile['role'], string> = {
  drawing: 'Ein PDF. Freiwillig – besser stehen die Masse im 3D-Modell.',
  cut: 'Ein DXF für Laser, Plasma oder Wasserstrahl. Mehrere? Dann je eine Bezeichnung.',
  other: 'Zum Beispiel ein Fräsprogramm oder die CAD-Quelldatei. Bleibt im Büro: nie in der Halle, nie beim Lieferanten.',
};

type Found = Choice & { mime?: string | null };
/** Wie `findDocuments`, dazu die Sorte – sie sagt, was die Datei wohl ist. */
const findFiles = (q: string): Promise<Found[]> => api.getDocuments(q, 20)
  .then((rows) => rows.map((d) => ({ object_id: d.object_id, name: `${d.art}${SEP}${d.name}`, mime: d.mime })));

/**
 * ►►► **Die Unterlagen der nächsten Fassung** ◄◄◄ – das 3D-Modell (STEP, Pflicht bei Stück) und, freiwillig, Zeichnung, Zuschnitt
 * und weitere Dateien. Gesucht oder neu abgelegt; ob sie taugen, sagt der Server am Feld (`content.step` · `content.files.<i>`).
 * Wer beim Modell eine andere Datei ablegt, bekommt sie bei den weiteren – die Sorte entscheidet, nicht der Knopf.
 */
export function ArticleFiles({ form, set, at, readOnly }: {
  form: ArticleForm; set: (p: Partial<ArticleForm>) => void; at: (field: string) => string | null; readOnly: boolean;
}) {
  const [filing, setFiling] = useState(false);
  const nav = useErpNav();
  const { files, step } = form;
  const put = (i: number, p: Partial<ArticleFile>) => set({ files: files.map((f, k) => (k === i ? { ...f, ...p } : f)) });
  const add = (nr: number, mime?: string | null) => {
    if (nr === step || files.some((f) => f.doc === nr)) return;
    if (isStep(mime ?? '') && step == null) { set({ step: nr }); return; }
    set({ files: [...files, { doc: nr, role: roleOf(mime), note: '' }] });
  };
  const cuts = files.filter((f) => f.role === 'cut').length;
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 20 }}>
      <div data-field="content.step" style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8 }}>
        <Label missing={step == null && form.unit in ARTICLE_WORDS.body}>{W.step} (STEP)</Label>
        {step != null && <DocumentLine nr={step} may={!readOnly} onRemove={() => set({ step: null })} />}
        {step != null && nav && (
          <div style={{ justifySelf: 'start' }}><Steady><ActionButton icon={Box} label="3D ansehen" worded onClick={() => nav(step)} /></Steady></div>
        )}
        {step == null && !readOnly && (
          <ObjectSelect value={null} find={findDocuments} placeholder="Nummer oder Name der STEP-Datei"
            onChange={(nr) => { if (nr) set({ step: nr, files: files.filter((f) => f.doc !== nr) }); }} />
        )}
        {at('content.step') && <ErrorText msg={at('content.step')!} />}
        {!readOnly && <Quiet>Die Masse gehören in dieses Modell (STEP AP242).</Quiet>}
      </div>
      {(files.length > 0 || !readOnly) && (
        <div data-field="content.files" style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 12 }}>
          <Label>{W.files}</Label>
          {files.map((f, i) => (
            <div key={f.doc} style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8, paddingBottom: 12, borderBottom: '1px solid var(--border-1)' }}>
              <DocumentLine nr={f.doc} may={!readOnly} onRemove={() => set({ files: files.filter((x) => x !== f) })} />
              <Segmented value={f.role} onChange={(role) => put(i, { role: role as ArticleFile['role'] })} disabled={readOnly}
                options={(Object.keys(ARTICLE_WORDS.role) as ArticleFile['role'][])
                  .map((r) => ({ value: r, label: ARTICLE_WORDS.role[r], tip: ROLE_TIP[r] }))} />
              <Field name={`file-note-${f.doc}`} label="Bezeichnung" value={f.note} maxLength={120} readOnly={readOnly}
                required={f.role === 'other' || (f.role === 'cut' && cuts > 1)}
                placeholder={f.role === 'cut' ? 'S355, 8 mm, 2 Stk' : f.role === 'other' ? 'Fräsprogramm Seite 1' : 'Blatt 1'}
                onChange={(note) => put(i, { note })} error={at(`content.files.${i}.note`)} />
              {(at(`content.files.${i}.doc`) ?? at(`content.files.${i}.role`)) && (
                <ErrorText msg={(at(`content.files.${i}.doc`) ?? at(`content.files.${i}.role`))!} />
              )}
            </div>
          ))}
          {!readOnly && (
            <ObjectSelect<Found> value={null} find={findFiles} placeholder="Nummer oder Name (Zeichnung, DXF …)"
              onChange={(nr, found) => { if (nr) add(nr, found?.mime); }} />
          )}
          {!files.length && !readOnly && <Quiet>Freiwillig: Zeichnung (PDF), Zuschnitt (DXF), weitere Dateien.</Quiet>}
        </div>
      )}
      {!readOnly && (
        <div style={{ justifySelf: 'start' }}><Steady><ActionButton icon={FilePlus2} label="Neue Datei ablegen" worded onClick={() => setFiling(true)} /></Steady></div>
      )}
      {filing && <DraftSheet onCancel={() => setFiling(false)} onFiled={(doc) => { setFiling(false); add(doc.object_id, doc.mime); }} />}
    </div>
  );
}
