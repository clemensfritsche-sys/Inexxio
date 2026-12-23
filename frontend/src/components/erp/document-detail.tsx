'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAction } from '@/lib/use-action';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Clock, Download, PenLine, ScanLine, Send, Trash2, X } from 'lucide-react';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { documentStatus } from '@/lib/record-status';
import { TONE } from '@/lib/status-tone';
import { StatusBadge } from '@/components/erp/fields';
import { when } from '@/lib/when';
import { Card, RecordPane, DetailBody, DetailHeader, ReadField, TodoAt } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { Dialog, Label } from '@/components/erp/controls';
import { DayField, Field } from '@/components/form/field';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { DocumentTiles, RefChips, mimeIcon } from '@/components/erp/documents';
import { LOCK_TIP, LockButton, LockMark, LockPeople } from '@/components/erp/lock';
import type { DocumentDetail as Doc } from '@/types';
import { tell } from '@/lib/notice';
import { DetailSkeleton } from './skeleton';
import { ModelView } from '@/components/erp/model-view';
import { isStep } from '@/lib/model';
import { Paper } from '@/components/beleg/paper';
import { offerMail } from '@/lib/mail-draft';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { SignaturePad, pngDataUrl } from '@/components/erp/signature-pad';
import dynamic from 'next/dynamic';
import { GREETING } from '@/lib/vocab';
import { SEP } from '@/lib/words';

/** Der Entwurf eines Dokuments – erst beim Ablegen geladen (er liest selbst aus dieser Datei). */
const DraftSheet = dynamic(() => import('@/components/erp/document-draft').then((m) => m.DraftSheet), { ssr: false });

/** Ein Datensatz zum Referenzieren – in der Form, die `ObjectSelect` kennt. */
interface TargetOption { object_id: number; name: string }

const findTargets = (q: string): Promise<TargetOption[]> =>
  api.documentTargets(q).then((rows) => rows.map((r) => ({ object_id: r.object_id, name: r.label })));

/** Bilder, die jeder Browser zeigt – ein HEIC oder eine DXF wäre ein leeres Feld. */
const SHOWN_IMAGES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/svg+xml', 'image/avif'];

/**
 * ►►► **Das Papier – so, wie die Datei ist.** ◄◄◄ Ein Papier aus unserer Vorlage (Beleg,
 * Verfasstes) im EINEN Betrachter `beleg/paper.Paper` (alle Seiten untereinander wie auf
 * `/dokument`, «Als PDF speichern» nur mit Nummer), ein PDF im Betrachter des Browsers, ein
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
    width: '100%', maxWidth: wide ? 760 : 440, border: '1px solid var(--border-1)', borderRadius: 'var(--r)',
    background: '#fff', boxShadow: '0 1px 2px rgba(10,10,11,.06), 0 12px 40px rgba(10,10,11,.10)',
  };
  if (html) return <Paper html={html} label="Dokument" printable={objectId != null} />;
  if (url && mime === 'application/pdf') {
    return <iframe title="Dokument" src={url} style={{ ...box, aspectRatio: '210 / 297', display: 'block' }} />;
  }
  if (url && SHOWN_IMAGES.includes(mime)) {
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
      <DetailHeader type="document" title={`${doc.art}${SEP}${doc.name}`} objectId={doc.object_id}
        status={documentStatus(doc)} onBack={onBack}
        actions={!deleted && (
          <>
            {/* Ein Papier aus der Vorlage speichert man am Papier selbst («Als PDF speichern»). */}
            {!doc.html && url && (
              <a className="erp-idbtn" href={url} download={doc.filename ?? undefined} target="_blank" rel="noreferrer"
                data-tip="Herunterladen" aria-label="Herunterladen" style={{ width: 28, height: 28 }}>
                <Download size={15} />
              </a>
            )}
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
              <div style={{ border: '1.5px dashed var(--border-2)', borderRadius: 'var(--r)', padding: 30, textAlign: 'center' }}>
                <Trash2 size={22} style={{ color: 'var(--fg-3)' }} />
                <div style={{ font: '600 16px var(--font-display)', color: 'var(--fg-1)', marginTop: 6 }}>Inhalt gelöscht</div>
                <div style={{ fontSize: 13, color: 'var(--fg-3)', marginTop: 4 }}>
                  {when(doc.deleted_at)}{doc.deleted_by ? ` von ${doc.deleted_by}` : ''}{SEP}Grund: «{doc.delete_reason}»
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
              {doc.unsent_to && (
                <TodoAt part="senden" objectId={doc.object_id}>
                  <Unsent doc={doc} to={{ object_id: doc.unsent_to.object_id, name: doc.unsent_to.name ?? '' }} act={act} busy={busy} />
                </TodoAt>
              )}
              {/* Was ein Modul über das Dokument sagt (E6-1: «gebucht | Journal 17») – ein Etikett, keine Handlung. */}
              {doc.stamp && (
                <span style={{ alignSelf: 'flex-start' }}>
                  <StatusBadge size={11} cfg={{ label: doc.stamp, ...(doc.stamp.startsWith('gebucht') ? TONE.done : TONE.pending) }} />
                </span>
              )}
              <TodoAt part="referenz" objectId={doc.object_id}>
                <RefEditor count={doc.refs?.length ?? 0}
                  onAdd={(id) => act(() => api.addDocumentRef(doc.object_id, id))}>
                  <RefChips refs={doc.refs ?? []}
                    onRemove={(refId) => act(() => api.removeDocumentRef(doc.object_id, refId))} />
                </RefEditor>
              </TodoAt>
              <DayField name="valid_until" label="Gültig bis" value={doc.valid_until ?? ''}
                info="Der letzte Tag, an dem das Dokument gilt – etwa ein Schweisszeugnis als Nachweis einer Fähigkeit. Leer: ohne Ende."
                onChange={(iso) => void act(() => api.setValidUntil(doc.object_id, iso || null))} />
              {!!doc.signers?.length && (
                <TodoAt part="unterschriften" objectId={doc.object_id}><Signatures doc={doc} act={act} /></TodoAt>
              )}
              <Confidential doc={doc} onChange={(ids) => act(() => api.setDocumentViewers(doc.object_id, ids))} />
            </Card>
            </>
          )}
          {/* Was an diesem Dokument hängt – eine abgelöste Fassung, eine Anlage (Regel 4). */}
          {!deleted && <DocumentTiles objectId={doc.object_id} />}
          <HistoryCard objectId={doc.object_id} />
        </DetailBody>
      </RecordPane>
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

/**
 * **Gestellt, aber nicht gesendet** (`services/unsent`) – eine Offerte oder Rechnung, die noch niemand bekam: «Senden»
 * öffnet die Mail an die Partei mit dem Papier darin; «Von Hand übergeben» sagt, dass sie es schon hat.
 */
function Unsent({ doc, to, act, busy }: {
  doc: Doc; to: { object_id: number; name: string }; act: (call: () => Promise<Doc>) => Promise<boolean>; busy: boolean;
}) {
  const nav = useErpNav();
  const mail = () => {
    const paper = `${doc.art} ${doc.object_id}`;
    offerMail({ person: to.object_id, to: [to], subject: paper,
      body: `${GREETING} ${to.name}\n\nGerne schicke ich Ihnen unser Papier «${paper}».`, about: [],
      documents: [{ object_id: doc.object_id, name: `${doc.art}${SEP}${doc.name}` }] });
    nav?.(to.object_id);
  };
  return (
    <div>
      <Label>Senden</Label>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>{to.name} hat dieses Papier noch nicht bekommen.</span>
        <button type="button" className="erp-actbtn" onClick={mail}
          data-tip="Eine Mail an die Partei – das Papier steht schon darin"><Send size={14} /> Senden</button>
        <button type="button" className="erp-actbtn" disabled={busy}
          data-tip="Gedruckt mitgegeben oder per Post geschickt – dann ist nichts mehr zu senden"
          onClick={() => void act(() => api.handOver(doc.object_id))}><Check size={14} /> Von Hand übergeben</button>
      </div>
    </div>
  );
}

/** So steht der Stand einer Person – Symbol, Farbe, Wort. */
const SIGNER_LOOK: Record<string, { icon: typeof Check; color: string; word: string }> = {
  signed: { icon: Check, color: 'var(--success)', word: '' },
  declined: { icon: X, color: 'var(--danger)', word: 'abgelehnt' },
  asked: { icon: Clock, color: 'var(--fg-3)', word: 'angefragt' },
  open: { icon: Clock, color: 'var(--fg-3)', word: 'offen' },
};

/**
 * ►►► **Unterschriften – EINE Liste vom Server** (`signing.signers`). ◄◄◄ Je Block auf dem Papier
 * eine Zeile mit Stand und Handlung; die Seite rechnet nichts nach. «Anfragen» = eine Mail an diese
 * eine Person (`lib/mail-draft`, das Dokument steht schon darin – nur so unterschreibt sie ohne
 * Anmeldung); «Unterschreiben» = mein Block gleich hier, mit meiner hinterlegten Unterschrift.
 * **Von Hand fertig unterschrieben**: «Unterschriebenes Papier ablegen» scannt es; der Scan löst das
 * Original ab (`replaces`): er übernimmt die Referenzen, das Original hängt danach an ihm
 * (`hangs_at`) – dann geht hier nichts mehr.
 */
function Signatures({ doc, act }: { doc: Doc; act: (call: () => Promise<Doc>) => Promise<boolean> }) {
  const nav = useErpNav();
  const [signing, setSigning] = useState(false);
  const [scanning, setScanning] = useState(false);
  const rows = doc.signers ?? [];
  if (!rows.length) return null;
  const ask = (who: { object_id: number; name: string }) => {
    offerMail({ person: who.object_id, to: [who], subject: doc.name || doc.art,
      body: `${GREETING} ${who.name}\n\nGerne schicke ich Ihnen das Dokument zum Unterschreiben.`, about: [],
      documents: [{ object_id: doc.object_id, name: `${doc.art}${SEP}${doc.name}` }] });
    nav?.(who.object_id);
  };
  return (
    <div>
      <Label>Unterschriften</Label>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, font: '500 13.5px var(--font-body)' }}>
        {rows.map((s) => {
          const look = SIGNER_LOOK[s.state] ?? SIGNER_LOOK.open;
          const Icon = look.icon;
          return (
            <span key={s.object_id} style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap', color: look.color }}>
              <Icon size={14} /> {s.name}
              {s.at ? `${SEP}${when(s.at)}` : ''}{look.word ? `${SEP}${look.word}` : ''}{s.reason ? ` «${s.reason}»` : ''}
              {s.actions.includes('ask') && (
                <button type="button" className="erp-actbtn" style={{ marginLeft: 'auto' }}
                  data-tip="Eine Mail an diese Person – das Dokument steht schon darin" onClick={() => ask(s)}>
                  <Send size={14} /> Anfragen</button>
              )}
              {s.actions.includes('sign') && (
                <button type="button" className="erp-actbtn" style={{ marginLeft: 'auto' }}
                  data-tip="Gleich hier unterschreiben" onClick={() => setSigning(true)}>
                  <PenLine size={14} /> Unterschreiben</button>
              )}
            </span>
          );
        })}
        {doc.hangs_at != null ? (
          <span style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, color: 'var(--fg-3)' }}>
            Hängt an <ObjId value={doc.hangs_at} /> – hier unterschreibt niemand mehr.
          </span>
        ) : (
          <button type="button" className="erp-actbtn" style={{ alignSelf: 'flex-start', marginTop: 4 }}
            data-tip="Von Hand fertig unterschrieben? Scannen – der Scan löst dieses Dokument ab und übernimmt seine Referenzen"
            onClick={() => setScanning(true)}>
            <ScanLine size={14} /> Unterschriebenes Papier ablegen</button>
        )}
      </div>
      {signing && (
        <Dialog icon={PenLine} title="Unterschreiben" width={520} onClose={() => setSigning(false)}>
          <SignaturePad value={null} onChange={() => {}} offer
            onSigned={async (png) => {
              const image = await pngDataUrl(png);
              if (await act(() => api.signMyBlock(doc.object_id, image))) setSigning(false);
            }} />
        </Dialog>
      )}
      {scanning && (
        <DraftSheet seed={{ start: 'scan', source: 'scan', art: doc.art, name: `${doc.name} (unterschrieben)`,
          replaces: doc.object_id, from: `Löst ${doc.art}${SEP}${doc.name} ab – übernimmt seine Referenzen.` }}
          onCancel={() => setScanning(false)}
          onFiled={(d) => { setScanning(false); nav?.(d.object_id); }}
          onOpen={(id) => { setScanning(false); nav?.(id); }} />
      )}
    </div>
  );
}

function DeleteDialog({ error, busy, onClose, onConfirm }: {
  error: string | null; busy: boolean; onClose: () => void; onConfirm: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  return (
    <Dialog icon={Trash2} title="Löschen" tone="var(--danger)" width={480} onClose={onClose}>
      <div style={{ background: 'var(--warning-bg)', color: 'var(--warning)', borderRadius: 'var(--r)', padding: '10px 12px', fontSize: 13 }}>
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
