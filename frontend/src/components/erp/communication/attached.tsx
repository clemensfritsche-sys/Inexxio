'use client';

import { useState, type ReactNode } from 'react';
import { FilePlus, X } from 'lucide-react';
import { api } from '@/lib/api';
import type { Ref } from '@/lib/mail-draft';
import { RefChip } from '@/components/erp/documents';
import { ObjectSelect } from '@/components/erp/object-select';
import { DraftSheet } from '@/components/erp/document-draft';

/** Eine Zeile der Eingabe – dieselbe Form wie «An», «Cc», «Betreff». */
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', padding: '7px 0',
      borderBottom: '1px solid var(--border-1)' }}>
      <span style={{ width: 84, flex: 'none', fontSize: 12, color: 'var(--fg-3)', paddingTop: 6 }}>{label}</span>
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
        {children}
      </div>
    </div>
  );
}

/** Dokumente zur Wahl – Nummer, Art oder Name (die Suche des Feeds). Ein vertrauliches nur, wenn
 *  jeder Empfänger in seinem Schloss steht (Entscheid 9 – dieselbe Regel wie `sending.send_problem`). */
const findDocuments = (recipients: number[]) => (q: string) => api.getDocuments(q, 20)
  .then((rows) => rows
    .filter((d) => !d.lock || recipients.every((r) => d.lock!.includes(r)))
    .map((d) => ({ object_id: d.object_id, name: `${d.art} · ${d.name}` })));

/**
 * ►►► **Was eine Mail trägt** (Senden U20): «Betrifft» – die Datensätze, an denen sie im Verlauf
 * steht (der Auftrag) – und «Dokumente», die sie hinausträgt. Ein Papier eines Belegs entsteht
 * erst mit «Freigeben und senden» (`paper`); es lässt sich nicht einzeln entfernen – ohne es ist es
 * eine gewöhnliche Mail (× am Papier). Ein vertrauliches Dokument geht nur an Personen in seinem
 * Schloss – die Auswahl bietet es sonst gar nicht an, und der Server weist es am Feld ab.
 * **«Neues ablegen»** öffnet den Entwurf eines Dokuments an der Person; freigegeben steht es hier. ◄◄◄
 */
/** «Betrifft: <Person>» – die Person, an der geschrieben wird, wenn sie nicht Empfänger ist;
 *  `onDrop` = ✕ (fehlt, wenn die Nachricht sonst niemandem gehörte). */
export type HomeChip = { ref: Ref; onDrop: (() => void) | null };

/** Die Zeile «Betrifft»: wo die Nachricht danach steht – sichtbar, nie still angehängt. */
export function Concerns({ home, about, setAbout }: {
  home: HomeChip | null; about: Ref[]; setAbout: (v: Ref[]) => void;
}) {
  if (!home && !about.length) return null;
  return (
    <Row label="Betrifft">
      {home && (
        <RefChip objectId={home.ref.object_id} label={home.ref.name}
          onRemove={home.onDrop ?? undefined} />
      )}
      {about.filter((r) => r.object_id !== home?.ref.object_id).map((r) => (
        <RefChip key={r.object_id} objectId={r.object_id} label={r.name}
          onRemove={() => setAbout(about.filter((x) => x.object_id !== r.object_id))} />
      ))}
    </Row>
  );
}

export function AttachedRows({ home, about, setAbout, documents, setDocuments, paper, onDropPaper,
  recipients, person }: {
  home: HomeChip | null;
  about: Ref[]; setAbout: (v: Ref[]) => void;
  documents: Ref[]; setDocuments: (v: Ref[]) => void;
  /** Das Papier, das die Handlung am Beleg ausgibt («Offerte 100000123-1»), sonst `null`. */
  paper: string | null; onDropPaper: () => void;
  /** Wer die Mail bekommt (An, Cc, Bcc) – für das Schloss. */
  recipients: number[];
  /** Die Person, an der geschrieben wird – dort hängt ein neues Dokument. */
  person: Ref;
}) {
  const [drafting, setDrafting] = useState(false);
  const add = (id: number | null, opt: Ref | null) => {
    if (id && !documents.some((d) => d.object_id === id)) {
      setDocuments([...documents, { object_id: id, name: opt?.name ?? String(id) }]);
    }
  };
  return (
    <>
      <Concerns home={home} about={about} setAbout={setAbout} />
      <Row label="Dokumente">
        {paper && (
          <span data-tip="Entsteht mit «Freigeben und senden»" style={{ display: 'inline-flex',
            alignItems: 'center', gap: 6, padding: '4px 10px', borderRadius: 999,
            border: '1px dashed var(--border-2)', font: '500 13px var(--font-body)' }}>
            {paper}
            <button type="button" onClick={onDropPaper} aria-label="Ohne Papier"
              data-tip="Ohne Papier – eine gewöhnliche Mail"
              style={{ border: 0, background: 'none', padding: 0, cursor: 'pointer', color: 'var(--fg-4)', display: 'flex' }}><X size={13} /></button>
          </span>
        )}
        {documents.map((d) => (
          <RefChip key={d.object_id} objectId={d.object_id} label={d.name}
            onRemove={() => setDocuments(documents.filter((x) => x.object_id !== d.object_id))} />
        ))}
        <span style={{ flex: 1, minWidth: 180 }}>
          <ObjectSelect<Ref> value={null} find={findDocuments(recipients)} kind="object"
            placeholder="Dokument – Nummer oder Name" onChange={add} />
        </span>
        <button type="button" aria-label="Neues ablegen" data-tip="Neues ablegen – Datei, Scan oder Verfassen"
          onClick={() => setDrafting(true)}
          style={{ border: 0, background: 'none', padding: 4, cursor: 'pointer', color: 'var(--fg-3)',
            display: 'inline-flex' }}><FilePlus size={16} /></button>
      </Row>
      {drafting && (
        <DraftSheet seed={{ refs: [{ object_id: person.object_id, label: person.name }] }}
          onCancel={() => setDrafting(false)}
          onFiled={(doc) => { setDrafting(false); add(doc.object_id, { object_id: doc.object_id, name: `${doc.art} · ${doc.name}` }); }} />
      )}
    </>
  );
}
