'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAction } from '@/lib/use-action';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Clock, Download, Send, Trash2, X } from 'lucide-react';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { statusCfg } from '@/lib/process-status';
import { when } from '@/lib/when';
import { Card, RecordPane, DetailBody, DetailHeader, ReadField, TodoAt } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { Dialog, Label } from '@/components/erp/controls';
import { Field } from '@/components/form/field';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { DocumentTiles, RefChip, RefChips, mimeIcon } from '@/components/erp/documents';
import { LOCK_TIP, LockButton, LockMark, LockPeople } from '@/components/erp/lock';
import type { DocumentDetail as Doc } from '@/types';
import { tell } from '@/lib/notice';
import { DetailSkeleton } from './skeleton';
import { ModelView } from '@/components/erp/model-view';
import { isStep } from '@/lib/model';
import { printHtml } from '@/lib/print-paper';

/** Ein Datensatz zum Referenzieren – in der Form, die `ObjectSelect` kennt. */
interface TargetOption { object_id: number; name: string }

const findTargets = (q: string): Promise<TargetOption[]> =>
  api.documentTargets(q).then((rows) => rows.map((r) => ({ object_id: r.object_id, name: r.label })));

/**
 * ►►► **Das Papier – so, wie die Datei ist.** ◄◄◄ Ein Papier aus unserer Vorlage (Beleg,
 * Verfasstes) als HTML in einem abgeschirmten Rahmen, ein PDF im Betrachter des Browsers, ein
 * Bild als Bild; alles andere als Kachel zum Herunterladen.
 */
export function DocumentPaper({ url, mime, html, filename, objectId, file, wide }: {
  url: string | null; mime: string; html?: string | null; filename?: string | null;
  /** Gespeichert: die Nummer – ein 3D-Modell holt damit seine Masse vom Server. */
  objectId?: number;
  /** Im Entwurf die Datei selbst (für das 3D-Modell). */
  file?: Blob;
  /** Auf der Seite des Dokuments: grosszügig breit statt neben den Angaben. */
  wide?: boolean;
}) {
  const box: React.CSSProperties = {
    width: '100%', maxWidth: wide ? 760 : 440, border: '1px solid var(--border-1)', borderRadius: 4,
    background: '#fff', boxShadow: '0 1px 2px rgba(10,10,11,.06), 0 12px 40px rgba(10,10,11,.10)',
  };
  if (html) {
    return <iframe title="Dokument" sandbox="" srcDoc={html} style={{ ...box, aspectRatio: '210 / 297', display: 'block' }} />;
  }
  if (url && mime === 'application/pdf') {
    return <iframe title="Dokument" src={url} style={{ ...box, aspectRatio: '210 / 297', display: 'block' }} />;
  }
  if (url && mime.startsWith('image/')) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url} alt={filename ?? ''} style={{ ...box, display: 'block', height: 'auto' }} />;
  }
  if (url && isStep(mime, filename)) return <ModelView url={url} file={file} objectId={objectId} />;
  if (url && mime.startsWith('video/')) {
    return <video src={url} controls style={{ ...box, display: 'block' }} />;
  }
  const Icon = mimeIcon(mime);
  return (
    <div style={{ ...box, aspectRatio: '210 / 297', display: 'flex', flexDirection: 'column',
                  alignItems: 'center', justifyContent: 'center', gap: 10, color: 'var(--fg-3)' }}>
      <Icon size={34} />
      <span style={{ font: '600 13px var(--font-body)', color: 'var(--fg-2)', textAlign: 'center',
                     padding: '0 16px', overflowWrap: 'anywhere' }}>{filename || mime}</span>
    </div>
  );
}

/**
 * ►►► **Die Referenzen eines Dokuments – EIN Block** im Entwurf und auf der Dokumentseite:
 * die Chips (`children`), darunter das Feld für einen weiteren Datensatz, darunter `after`.
 */
export function RefEditor({ count, onAdd, children, after }: {
  /** Wie viele schon da sind – das Feld sagt dann «Weiterer Datensatz». */
  count: number;
  onAdd: (objectId: number, label: string) => void;
  children?: React.ReactNode;
  after?: React.ReactNode;
}) {
  return (
    <div>
      <Label>Referenz</Label>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {children}
        <ObjectSelect<TargetOption> value={null} find={findTargets}
          placeholder={count ? 'Weiterer Datensatz – Nummer oder Name' : 'Datensatz – Nummer oder Name'}
          onChange={(id, opt) => { if (id) onAdd(id, opt?.name ?? String(id)); }} />
        {after}
      </div>
    </div>
  );
}

/**
 * ►►► **Die Seite eines Dokuments.** ◄◄◄ Fest sind Datei, Art und Name; ändern lassen sich nur
 * die Referenzen. «Löschen» steht erst da, wenn das Dokument nirgends mehr hängt – vorher
 * nennt der Hover den Grund (Regel 8, `can` als Satz vom Server).
 */
export function DocumentDetail({ objectId, onBack }: { objectId: number; onBack: () => void }) {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: qk.document(objectId),
    queryFn: ({ signal }) => api.getDocument(objectId, { signal }),
    meta: { what: 'Dokument' },
  });
  const doc = query.data ?? null;
  // Die Antwort einer Handlung IST das Dokument – sie geht direkt in den Cache.
  const setDoc = useCallback((d: Doc) => { qc.setQueryData(qk.document(objectId), d); }, [qc, objectId]);
  const { busy, error: failed, setError, run } = useAction();
  const error = failed || (!doc && query.error ? query.error.message : '');
  const [deleting, setDeleting] = useState(false);
  const [sending, setSending] = useState(false);
  const readOnce = useRef(false);

  // **Das Lesen nachholen** – einmal, still: ohne KI freigegeben, jetzt gibt es sie.
  useEffect(() => {
    if (!doc?.read_later || readOnce.current) return;
    readOnce.current = true;
    api.readDocumentLater(objectId).then(setDoc).catch(tell('Dokument', 'Nicht gelesen'));
  }, [doc?.read_later, objectId, setDoc]);

  /** Eine Handlung – `true`, wenn sie ging; sonst steht der Grund da und ein Dialog bleibt offen. */
  async function act(call: () => Promise<Doc>): Promise<boolean> {
    return !!(await run(async () => { setDoc(await call()); return true; }));
  }

  if (!doc) {
    return error
      ? <div className="flex-1 flex items-center justify-center text-sm" style={{ color: 'var(--danger)' }}>{error}</div>
      : <DetailSkeleton />;
  }
  const deleted = !!doc.deleted_at;
  const url = doc.file_url ? assetUrl(doc.file_url) : null;
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="document" title={`${doc.art} · ${doc.name}`} objectId={doc.object_id}
        status={statusCfg(doc.status)} onBack={onBack}
        actions={!deleted && (
          <>
            {doc.html ? (
              <button type="button" className="erp-idbtn" style={{ width: 28, height: 28 }}
                aria-label="Als PDF speichern" data-tip="Als PDF speichern" onClick={() => printHtml(doc.html ?? '')}>
                <Download size={15} />
              </button>
            ) : url && (
              <a className="erp-idbtn" href={url} download={doc.filename ?? undefined} target="_blank" rel="noreferrer"
                data-tip="Herunterladen" aria-label="Herunterladen" style={{ width: 28, height: 28 }}>
                <Download size={15} />
              </a>
            )}
            <button type="button" className="erp-idbtn" style={{ width: 28, height: 28 }}
              aria-label="Senden" data-tip="Senden – je Empfänger ein Link, auf Wunsch zum Unterschreiben"
              onClick={() => setSending(true)}>
              <Send size={15} />
            </button>
            <button type="button" className="erp-idbtn erp-idbtn-danger" style={{ width: 28, height: 28 }}
              disabled={!!doc.delete_problem} aria-label="Löschen"
              data-tip={doc.delete_problem ?? 'Löschen'} onClick={() => setDeleting(true)}>
              <Trash2 size={15} />
            </button>
          </>
        )} />
      <RecordPane>
        <DetailBody>
          {error && <ErrorText msg={error} />}
          {deleted ? (
            <>
              <div style={{ border: '1.5px dashed var(--border-2)', borderRadius: 12, padding: 30, textAlign: 'center' }}>
                <Trash2 size={22} style={{ color: 'var(--fg-3)' }} />
                <div style={{ font: '600 16px var(--font-display)', color: 'var(--fg-1)', marginTop: 6 }}>Inhalt gelöscht</div>
                <div style={{ fontSize: 13, color: 'var(--fg-3)', marginTop: 4 }}>
                  {when(doc.deleted_at)}{doc.deleted_by ? ` von ${doc.deleted_by}` : ''} · Grund: «{doc.delete_reason}»
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))', gap: 22 }}>
                <ReadField label="Art" value={doc.art} />
                <ReadField label="Name" value={doc.name} />
              </div>
            </>
          ) : (
            <>
            {/* ►►► **Das Dokument breit** (T3 Nr. 19) – Papier, Bild oder 3D-Modell über die
                ganze Seite; darunter, woran es hängt. */}
            <Card title="Dokument" wide jump>
              <div style={{ display: 'flex', justifyContent: 'center' }}>
                <DocumentPaper url={url} mime={doc.mime} html={doc.html} filename={doc.filename} objectId={doc.object_id} wide />
              </div>
            </Card>
            <Card title="Bezug" jump>
              <ReadField label="Art" value={doc.art} />
              <TodoAt part="referenz" objectId={doc.object_id}>
                <RefEditor count={doc.refs?.length ?? 0}
                  onAdd={(id) => act(() => api.addDocumentRef(doc.object_id, id))}>
                  <RefChips refs={doc.refs ?? []}
                    onRemove={(refId) => act(() => api.removeDocumentRef(doc.object_id, refId))} />
                </RefEditor>
              </TodoAt>
              <Signatures doc={doc} />
              <Confidential doc={doc} onChange={(ids) => act(() => api.setDocumentViewers(doc.object_id, ids))} />
            </Card>
            </>
          )}
          {/* Was an diesem Dokument hängt – eine abgelöste Fassung, eine Anlage (Regel 4). */}
          {!deleted && <DocumentTiles objectId={doc.object_id} />}
          <HistoryCard objectId={doc.object_id} />
        </DetailBody>
      </RecordPane>
      {sending && (
        <SendDialog doc={doc} error={failed} busy={busy} onClose={() => { setSending(false); setError(null); }}
          onSend={(to, sign, note) => act(() => api.sendDocument(doc.object_id, to, sign, note))
            .then((ok) => { if (ok) setSending(false); })} />
      )}
      {deleting && (
        <DeleteDialog error={failed} busy={busy} onClose={() => { setDeleting(false); setError(null); }}
          onConfirm={(reason) => act(() => api.deleteDocument(doc.object_id, reason))
            .then((ok) => { if (ok) setDeleting(false); })} />
      )}
    </div>
  );
}

/** **Vertraulich** – wer es sieht (das Schloss, `components/erp/lock`); ändern nur, wer es
 *  freigegeben hat, und der Admin (`may_lock`) – jede Änderung gilt sofort und steht im Log. */
function Confidential({ doc, onChange }: { doc: Doc; onChange: (ids: number[] | null) => void }) {
  const people = (doc.viewers ?? []).map((v) => ({ object_id: v.object_id, name: v.name ?? '' }));
  if (!doc.may_lock) {
    if (!doc.viewers) return null;
    return (
      <div>
        <Label>Vertraulich</Label>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--fg-2)' }}>
          <LockMark viewers={doc.viewers} />{people.map((p) => p.name).join(', ')}
        </div>
      </div>
    );
  }
  return (
    <div>
      <Label>Vertraulich</Label>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
        <LockButton value={doc.viewers ? people : null} me={null} size={32}
          onChange={(v) => onChange(v === null ? null : [])} />
        {doc.viewers
          ? <LockPeople value={people} creator={null} onChange={(v) => onChange(v.map((p) => p.object_id))} />
          : <span style={{ fontSize: 13, color: 'var(--fg-3)' }} data-tip={LOCK_TIP}>Offen – wer den Datensatz sieht, sieht das Dokument.</span>}
      </div>
    </div>
  );
}

/** Wer unterschreiben soll, und wer es getan hat – sichtbar ist die Unterschrift im Papier. */
function Signatures({ doc }: { doc: Doc }) {
  const sigs = doc.signatures ?? [];
  if (!sigs.length) return null;
  return (
    <div>
      <Label>Unterschriften</Label>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, font: '500 13.5px var(--font-body)' }}>
        {sigs.map((s) => (
          <span key={s.id} style={{ display: 'flex', alignItems: 'center', gap: 6,
            color: s.signed_at ? 'var(--success)' : s.declined_at ? 'var(--danger)' : 'var(--fg-3)' }}>
            {s.signed_at ? <Check size={14} /> : s.declined_at ? <X size={14} /> : <Clock size={14} />} {s.name}
            {s.signed_at ? ` · ${when(s.signed_at)}` : s.declined_at ? ` · «${s.reason ?? ''}»` : ' · angefragt'}
          </span>
        ))}
      </div>
    </div>
  );
}

/**
 * **Senden** – an wen (Personen mit E-Mail), ob sie unterschreiben sollen, ein Satz dazu. Je
 * Empfänger ein Link ohne Ablauf; die Mail steht im Verlauf der Person. **Erst hier wird um eine
 * Unterschrift gebeten**: vorgeschlagen sind die Personen der Blöcke auf dem Papier
 * (`signers_on_paper`, vom Server) und wer schon gebeten ist – ohne die, die schon unterschrieben
 * oder abgelehnt haben.
 */
function SendDialog({ doc, error, busy, onClose, onSend }: {
  doc: Doc; error: string | null; busy: boolean; onClose: () => void; onSend: (to: number[], sign: boolean, note: string) => void;
}) {
  const sigs = doc.signatures ?? [];
  const over = new Set(sigs.filter((x) => x.signed_at || x.declined_at).map((x) => x.person_object_id));
  const asked = sigs.filter((x) => !over.has(x.person_object_id)).map((x) => ({ object_id: x.person_object_id, name: x.name }));
  const due = [...(doc.signers_on_paper ?? []).filter((x) => !over.has(x.object_id)), ...asked]
    .filter((x, i, all) => all.findIndex((y) => y.object_id === x.object_id) === i);
  const [to, setTo] = useState<{ object_id: number; name: string }[]>(due);
  const [sign, setSign] = useState(due.length > 0);
  const [note, setNote] = useState('');
  return (
    <Dialog icon={Send} title="Senden" width={520} onClose={onClose}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <Label missing={!to.length}>An</Label>
        {to.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {to.map((x) => (
              <RefChip key={x.object_id} objectId={x.object_id} label={x.name}
                onRemove={() => setTo(to.filter((y) => y.object_id !== x.object_id))} />
            ))}
          </div>
        )}
        <ObjectSelect<{ object_id: number; name: string }> value={null} find={(q) => api.searchPeople(q, 20)}
          placeholder="Person – Nummer oder Name"
          onChange={(id, opt) => { if (id && !to.some((x) => x.object_id === id)) setTo([...to, { object_id: id, name: opt?.name ?? String(id) }]); }} />
      </div>
      <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13.5, color: 'var(--fg-1)' }}>
        <input type="checkbox" checked={sign} onChange={(e) => setSign(e.target.checked)} />
        Sie sollen unterschreiben
      </label>
      <Field name="note" label="Ein Satz dazu" rows={3} maxLength={1000} value={note} onChange={setNote}
        placeholder="z. B. Bitte bis Freitag unterschreiben." />
      {error && <ErrorText msg={error} />}
      <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !to.length}
        style={{ height: 42, justifyContent: 'center' }} onClick={() => onSend(to.map((x) => x.object_id), sign, note.trim())}>
        <Send size={15} /> Senden{to.length > 1 ? ` (${to.length})` : ''}
      </button>
    </Dialog>
  );
}

function DeleteDialog({ error, busy, onClose, onConfirm }: {
  error: string | null; busy: boolean; onClose: () => void; onConfirm: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  return (
    <Dialog icon={Trash2} title="Löschen" tone="var(--danger)" width={480} onClose={onClose}>
      <div style={{ background: 'var(--warning-bg)', color: 'var(--warning)', borderRadius: 10, padding: '10px 12px', fontSize: 13 }}>
        Nicht umkehrbar: Datei und Text sind danach weg. Der Datensatz bleibt mit Art und Name.
      </div>
      <Field name="reason" label="Grund" required value={reason} autoFocus maxLength={300}
        onChange={setReason} placeholder="Warum wird es gelöscht?" />
      {error && <ErrorText msg={error} />}
      <button type="button" className="erp-actbtn erp-actbtn-danger" disabled={busy || !reason.trim()}
        style={{ height: 42, justifyContent: 'center' }} onClick={() => onConfirm(reason.trim())}>
        Löschen
      </button>
    </Dialog>
  );
}
