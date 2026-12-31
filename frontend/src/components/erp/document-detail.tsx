'use client';

import { useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { errorText, fieldsOf, useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Clock, Download, FileText, Languages, Link2, LockKeyhole, PenLine, ScanLine, Send, Trash2, X } from 'lucide-react';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { documentStatus } from '@/lib/record-status';
import { TodoContext, sectionItems } from '@/lib/todo';
import { day, when } from '@/lib/when';
import { Card, RecordPane, DetailBody, DetailHeader, TileStack, TodoChip } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { Dialog } from '@/components/erp/controls';
import { DayField, Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { LANGUAGES, type Language } from '@/lib/languages';
import { DocumentDeleted, DocumentOverview } from '@/components/erp/document-overview';
import { DocumentTiles, RefChips, mimeIcon } from '@/components/erp/documents';
import { TodoTiles } from '@/components/erp/overview-ui';
import { LOCK_TIP, LockButton, LockMark, LockPeople, OpenForAll } from '@/components/erp/lock';
import type { DocumentDetail as Doc, Todo } from '@/types';
import { tell } from '@/lib/notice';
import { DetailSkeleton } from './skeleton';
import { ModelView } from '@/components/erp/model-view';
import { VideoView } from '@/components/erp/video-view';
import { isStep } from '@/lib/model';
import { Paper } from '@/components/beleg/paper';
import { PdfPages } from '@/components/beleg/pdf-pages';
import { useTouch } from '@/lib/use-touch';
import { offerMail } from '@/lib/mail-draft';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { SignaturePad, pngDataUrl } from '@/components/erp/signature-pad';
import dynamic from 'next/dynamic';
import { GREETING } from '@/lib/vocab';
import { SEP, joined } from '@/lib/words';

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
 * `/dokument`, «Als PDF speichern» nur gespeichert), ein PDF im Betrachter des Browsers
 * (suchen, zoomen, kopieren), am Handy und Tablet Seite für Seite (`beleg/pdf-pages`: jener zeigt dort nur die erste), ein
 * Bild als Bild, ein Video in `VideoView`; alles andere als Kachel zum Herunterladen.
 */
export function DocumentPaper({ url, mime, html, pdf, filename, objectId, file, wide }: {
  url: string | null; mime: string; html?: string | null; filename?: string | null;
  /** Das Papier als PDF (`pdf_url`) – nur gespeichert, nie im Entwurf. */
  pdf?: string | null;
  /** Gespeichert: die Nummer – ein 3D-Modell holt damit seine Masse vom Server. */
  objectId?: number;
  /** Im Entwurf die Datei selbst (für das 3D-Modell). */
  file?: Blob;
  /** Auf der Seite des Dokuments: grosszügig breit statt neben den Angaben. */
  wide?: boolean;
}) {
  const touch = useTouch();
  const box: React.CSSProperties = {
    width: '100%', maxWidth: wide ? 760 : 440, border: '1px solid var(--border-1)', borderRadius: 'var(--r)',
    background: 'var(--bg-1)',
  };
  if (html) return <Paper html={html} label="Dokument" pdf={pdf} />;
  if (url && mime === 'application/pdf') {
    if (touch) return <PdfPages url={url} file={file} name="PDF" label="Dokument" maxWidth={wide ? 760 : 440} />;
    return <iframe title="Dokument" src={url} style={{ ...box, aspectRatio: '210 / 297', display: 'block' }} />;
  }
  if (url && SHOWN_IMAGES.includes(mime)) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url} alt={filename ?? ''} style={{ ...box, display: 'block', height: 'auto',
      ...(wide ? { width: 'auto', maxWidth: '100%', maxHeight: 900 } : null) }} />;
  }
  if (url && isStep(mime, filename)) return <ModelView url={url} file={file} objectId={objectId} wide={wide} />;
  if (url && mime.startsWith('video/')) {
    return <VideoView url={url} mime={mime} style={box} />;
  }
  const Icon = mimeIcon(mime);
  return (
    <div style={{ ...box, minHeight: 220, display: 'flex', flexDirection: 'column',
                  alignItems: 'center', justifyContent: 'center', gap: 10, color: 'var(--fg-3)' }}>
      <Icon size={34} />
      <span style={{ font: '600 13px var(--font-body)', color: 'var(--fg-2)', textAlign: 'center',
                     padding: '0 16px', overflowWrap: 'anywhere' }}>{filename || mime}</span>
      {url && objectId && <FileLink url={url} />}
    </div>
  );
}

/** Die gespeicherte Datei holen; wie sie heisst, sagt der Server. */
export function FileLink({ url }: { url: string }) {
  return (
    <a href={url} download target="_blank" rel="noreferrer" className="erp-actbtn erp-actbtn-neutral">
      <Download size={16} aria-hidden /> Herunterladen
    </a>
  );
}

/**
 * ►►► **Die Referenzen eines Dokuments – EIN Block** im Entwurf und auf der Dokumentseite:
 * die Chips (`children`), darunter das Feld für einen weiteren Datensatz, darunter `after`.
 */
export function RefEditor({ count, onAdd, children, after }: {
  /** Wie viele schon da sind – das Feld heisst dann «Weitere Referenz». */
  count: number;
  onAdd: (objectId: number, label: string) => void;
  children?: React.ReactNode;
  after?: React.ReactNode;
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {children}
      <ObjectSelect<TargetOption> label={count ? 'Weitere Referenz' : 'Referenz'} value={null} find={findTargets}
        placeholder="Nummer oder Name"
        onChange={(id, opt) => { if (id) onAdd(id, opt?.name ?? String(id)); }} />
      {after}
    </div>
  );
}

/**
 * ►►► **Papier, Überblick, der Rest – das eine Raster** für Dokument und Entwurf (`.erp-docgrid`). ◄◄◄ Am Handy untereinander
 * (`head`, Papier, `side`); breiter stehen `head` und `side` nebeneinander über dem Papier, sehr breit neben ihm. Ein
 * 3D-Modell behält immer die ganze Breite (`model`); das Gespräch beim Verfassen bekommt oben mehr Platz (`talk`).
 */
export function DocGrid({ head, paper, side, kind }: {
  head: React.ReactNode; paper: React.ReactNode; side: React.ReactNode; kind?: 'model' | 'talk';
}) {
  return <div className={kind ? `erp-docgrid is-${kind}` : 'erp-docgrid'}><TileStack>{head}</TileStack>{paper}<TileStack>{side}</TileStack></div>;
}

type Act = (call: () => Promise<Doc>) => Promise<boolean>;

/**
 * ►►► **Die Seite eines Dokuments** (Kachelseite). ◄◄◄ Fest sind Datei, Art und Name; ändern lassen sich nur
 * die Referenzen. «Löschen» steht erst da, wenn das Dokument nirgends mehr hängt – vorher
 * nennt der Hover den Grund (Regel 8, `can` als Satz vom Server).
 */
export function DocumentDetail({ objectId }: { objectId: number }) {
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
  const [translating, setTranslating] = useState(false);
  const todo = useContext(TodoContext).get(objectId);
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
      : <DetailSkeleton tiles />;
  }
  const deleted = !!doc.deleted_at;
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="document" title={`${doc.art}${SEP}${doc.name}`} objectId={doc.object_id}
        status={documentStatus(doc)} todo={todo}
        actions={!deleted && <HeadActions doc={doc} onDelete={() => setDeleting(true)} onTranslate={() => setTranslating(true)} />} />
      <RecordPane tiles>
        <DetailBody tiles>
          <Pinned objectId={doc.object_id} />
          {error && !deleting && <ErrorText msg={error} />}
          {deleted ? <DocumentDeleted doc={doc} /> : <>
            <Content doc={doc} todo={todo} act={act} busy={busy} />
            {/* Was an diesem Dokument hängt – eine abgelöste Fassung, eine Anlage (Regel 4). */}
            <DocumentTiles objectId={doc.object_id} />
          </>}
          <HistoryCard objectId={doc.object_id} name={doc.name} />
        </DetailBody>
      </RecordPane>
      {translating && <Translate doc={doc} onClose={() => setTranslating(false)} />}
      {deleting && (
        <DeleteDialog error={failed} busy={busy} onClose={() => { setDeleting(false); setError(null); }}
          onConfirm={(reason) => act(() => api.deleteDocument(doc.object_id, reason))
            .then((ok) => { if (ok) setDeleting(false); })} />
      )}
    </div>
  );
}

/** Rechts vom Zustand: das Verfasste übersetzen, die Datei holen, das Dokument löschen. */
function HeadActions({ doc, onDelete, onTranslate }: { doc: Doc; onDelete: () => void; onTranslate: () => void }) {
  return (
    <>
      {/* Ein Papier aus der Vorlage speichert man am Papier selbst («Als PDF speichern»). `download` ohne Namen: wie die
          Datei heisst, sagt der Server (`documents.download_name`), ein Name hier gewänne in manchen Browsern. */}
      {!doc.pdf_url && doc.file_url && (
        <a className="erp-idbtn" href={assetUrl(doc.file_url)} download target="_blank" rel="noreferrer"
          data-tip="Herunterladen" data-tip-pos="bottom" aria-label="Herunterladen"><Download size={14} /></a>
      )}
      {doc.may_translate && (
        <button type="button" className="erp-idbtn" aria-label="Übersetzen" data-tip="Übersetzen" data-tip-pos="bottom"
          onClick={onTranslate}><Languages size={14} /></button>
      )}
      <button type="button" className="erp-idbtn erp-idbtn-danger" disabled={!!doc.delete_problem} aria-label="Löschen"
        data-tip={doc.delete_problem ?? 'Löschen'} data-tip-pos="bottom" onClick={onDelete}><Trash2 size={14} /></button>
    </>
  );
}

/** Das Papier und was dazu gehört: Überblick, Senden, Bezug, Unterschriften, Schloss. */
function Content({ doc, todo, act, busy }: { doc: Doc; todo?: Todo | null; act: Act; busy: boolean }) {
  const mark = (part: string) => <TodoChip items={sectionItems(todo, part)} />;
  return (
    <DocGrid kind={isStep(doc.mime, doc.filename) ? 'model' : undefined} head={<><DocumentOverview doc={doc} /><TodoTiles items={todo?.items ?? []} /></>}
      paper={(
        <Card title="Dokument" icon={FileText} jump>
          <div style={{ display: 'flex', justifyContent: 'center', minWidth: 0 }}>
            <DocumentPaper url={doc.file_url ? assetUrl(doc.file_url) : null} mime={doc.mime} html={doc.html} pdf={doc.pdf_url}
              filename={doc.filename} objectId={doc.object_id} wide />
          </div>
        </Card>
      )}
      side={<>
        {doc.unsent_to && (
          <Card title="Senden" icon={Send} anchor="senden" extra={mark('senden')}>
            <Unsent doc={doc} to={{ object_id: doc.unsent_to.object_id, name: doc.unsent_to.name ?? '' }} act={act} busy={busy} />
          </Card>
        )}
        {!!doc.signers?.length && (
          <Card title="Unterschriften" icon={PenLine} jump anchor="unterschriften" extra={mark('unterschriften')}>
            <Signatures doc={doc} act={act} />
          </Card>
        )}
        <Card title="Bezug" icon={Link2} jump anchor="referenz" extra={mark('referenz')}>
          <RefEditor count={doc.refs?.length ?? 0} onAdd={(id) => act(() => api.addDocumentRef(doc.object_id, id))}>
            <RefChips refs={doc.refs ?? []} onRemove={(refId) => act(() => api.removeDocumentRef(doc.object_id, refId))} />
          </RefEditor>
          {doc.valid_until_problem ? (
            doc.valid_until && <Quiet>Gültig bis {day(doc.valid_until)}. {doc.valid_until_problem}</Quiet>
          ) : (
            <DayField name="valid_until" label="Gültig bis" value={doc.valid_until ?? ''}
              info={VALID_UNTIL}
              onChange={(iso) => void act(() => api.setValidUntil(doc.object_id, iso || null))} />
          )}
          {doc.valid_until && <LeadField key={doc.object_id} doc={doc} />}
        </Card>
        <Confidential doc={doc} onChange={(ids) => act(() => api.setDocumentViewers(doc.object_id, ids))} />
      </>} />
  );
}

/** **Wie lange vorher das ERP erinnert** – steht am Papier selbst; leer = 30 Tage (an einem Stück der Vorlauf seines Artikels). */
function LeadField({ doc }: { doc: Doc }) {
  const qc = useQueryClient();
  const [days, setDays] = useState(doc.lead_days == null ? '' : String(doc.lead_days));
  const { status, errorMsg, saveNow } = useAutosaveValue(days.trim(), async (v) => {
    try {
      qc.setQueryData(qk.document(doc.object_id), await api.setLeadDays(doc.object_id, v ? Number(v) : null));
    } catch (e) {
      // Der Satz gehört ans Feld, ohne dessen technischen Namen.
      const said = fieldsOf(e).lead_days;
      throw new Error(said ? `Die Zahl ${said}. Möglich sind 0 bis 365 Tage.` : errorText(e, 'Nicht gespeichert.'));
    }
  });
  return (<>
    <Field name="lead_days" label="Erinnern (Tage vorher)" value={days} placeholder="30" onChange={setDays} decimals={0}
      onEnter={() => void saveNow()} error={status === 'error' ? errorMsg : null}
      info="0 bis 365 Tage vor «Gültig bis» wird es eine Aufgabe. Leer: 30 Tage, an einem Stück der Vorlauf seines Artikels." />
    {status !== 'error' && <SaveStatusIndicator status={status} errorMsg={errorMsg} />}
  </>);
}

/** Was «Gültig bis» heisst – im Entwurf und am Dokument derselbe Satz. */
export const VALID_UNTIL = 'Der letzte Tag, an dem das Dokument gilt, etwa Ausweis, Zeugnis oder Vignette. '
  + 'An einem Stück, einer Person oder einer Firma erinnert das ERP davor. Leer: ohne Ende.';

/** **Vertraulich** – wer es sieht (das Schloss, `components/erp/lock`); ändern nur, wer es
 *  freigegeben hat, und der Admin (`may_lock`) – jede Änderung gilt sofort und steht im Log. */
function Confidential({ doc, onChange }: { doc: Doc; onChange: (ids: number[] | null) => void }) {
  const people = (doc.viewers ?? []).map((v) => ({ object_id: v.object_id, name: v.name ?? '' }));
  if (!doc.may_lock) {
    if (!doc.viewers) return null;
    return (
      <Card title="Vertraulich" icon={LockKeyhole} anchor="vertraulich">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 14, color: 'var(--fg-2)' }}>
          <LockMark viewers={doc.viewers} />{people.map((p) => p.name).join(', ')}
        </div>
      </Card>
    );
  }
  return (
    <LockCard button={<LockButton value={doc.viewers ? people : null} me={null} size={44}
      onChange={(v) => onChange(v === null ? null : [])} />}>
      {doc.viewers && (
        <div style={{ flex: 1, minWidth: 0, display: 'grid', gap: 8, justifyItems: 'start' }}>
          <LockPeople value={people} creator={null} onChange={(v) => onChange(v.map((p) => p.object_id))} />
          <OpenForAll onOpen={() => onChange(null)} />
        </div>
      )}
    </LockCard>
  );
}

/** Die Kachel des Schlosses – am Dokument und im Entwurf: der Knopf, daneben wer es sieht oder dass es offen ist. */
export function LockCard({ button, children }: { button: React.ReactNode; children?: React.ReactNode }) {
  return (
    <Card title="Vertraulich" icon={LockKeyhole} anchor="vertraulich" info={LOCK_TIP}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
        <span style={{ display: 'flex', borderRadius: 'var(--r)', background: 'var(--bg-1)' }}>{button}</span>
        {children || <span className="erp-lab">Offen: wer den Datensatz sieht, sieht das Dokument.</span>}
      </div>
    </Card>
  );
}

/**
 * **Gestellt, aber nicht gesendet** (`services/unsent`) – eine Offerte oder Rechnung, die noch niemand bekam: «Senden»
 * öffnet die Mail an die Partei mit dem Papier darin (nur, wenn sie eine E-Mail hat); «Von Hand übergeben» sagt, dass sie
 * es schon hat.
 */
function Unsent({ doc, to, act, busy }: {
  doc: Doc; to: { object_id: number; name: string }; act: Act; busy: boolean;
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
    <>
      <span className="erp-lab">{to.name} hat dieses Papier noch nicht bekommen.{!doc.unsent_by_mail && ' Ohne E-Mail: als PDF drucken und mitgeben oder per Post schicken.'}</span>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        {doc.unsent_by_mail && (
          <button type="button" className="erp-actbtn" onClick={mail}
            data-tip="Eine Mail an die Partei – das Papier steht schon darin"><Send size={14} /> Senden</button>
        )}
        <button type="button" className="erp-actbtn" disabled={busy}
          data-tip="Gedruckt mitgegeben oder per Post geschickt – dann ist nichts mehr zu senden"
          onClick={() => void act(() => api.handOver(doc.object_id))}><Check size={14} /> Von Hand übergeben</button>
      </div>
    </>
  );
}

/** So steht der Stand einer Person – Symbol, Farbe, Wort. */
const SIGNER_LOOK: Record<string, { icon: typeof Check; color: string; word: string }> = {
  signed: { icon: Check, color: 'var(--success)', word: 'unterschrieben' },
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
function Signatures({ doc, act }: { doc: Doc; act: Act }) {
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
    <>
      <div className="erp-cells" style={{ '--cell': '260px' } as React.CSSProperties}>
        {rows.map((s) => {
          const look = SIGNER_LOOK[s.state] ?? SIGNER_LOOK.open;
          const Icon = look.icon;
          return (
            <div key={s.object_id} className="erp-cell" style={{ alignItems: 'center', flexWrap: 'wrap' }}>
              <Icon size={18} style={{ color: look.color, marginTop: 0 }} aria-hidden />
              <div style={{ flex: '1 1 120px' }}>
                <b>{s.name}</b>
                <small>{joined([look.word, s.at ? when(s.at) : null, s.reason ? `«${s.reason}»` : null])}</small>
              </div>
              {s.actions.includes('ask') && (
                <button type="button" className="erp-actbtn"
                  data-tip="Eine Mail an diese Person – das Dokument steht schon darin" onClick={() => ask(s)}>
                  <Send size={14} /> Anfragen</button>
              )}
              {s.actions.includes('sign') && (
                <button type="button" className="erp-actbtn"
                  data-tip="Gleich hier unterschreiben" onClick={() => setSigning(true)}>
                  <PenLine size={14} /> Unterschreiben</button>
              )}
            </div>
          );
        })}
      </div>
      {doc.hangs_at != null ? (
        <span className="erp-lab">Hängt an <ObjId value={doc.hangs_at} />, hier unterschreibt niemand mehr.</span>
      ) : (
        <button type="button" className="erp-actbtn" style={{ justifySelf: 'start', maxWidth: '100%', height: 'auto', whiteSpace: 'normal', textAlign: 'left' }}
          data-tip="Von Hand fertig unterschrieben? Scannen – der Scan löst dieses Dokument ab und übernimmt seine Referenzen"
          onClick={() => setScanning(true)}>
          <ScanLine size={14} /> Unterschriebenes Papier ablegen</button>
      )}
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
    </>
  );
}

/**
 * **Übersetzen** – die Sprache wählen, dann schreibt die KI einen Entwurf (`services/translating`): ein eigenes Dokument, das an
 * diesem hängt und seine Nummer nennt. Es gilt erst als Dokument, wenn ein Mensch es gelesen und freigegeben hat.
 */
function Translate({ doc, onClose }: { doc: Doc; onClose: () => void }) {
  const nav = useErpNav();
  const [into, setInto] = useState<Language | null>(null);
  const name = `${doc.art}${SEP}${doc.name}`;
  const seed = useMemo(() => into && {
    art: doc.art, from: `Übersetzung von ${name}. Massgebend bleibt das Original.`, refs: [{ object_id: doc.object_id, label: name }],
    // Nie offener als das Original.
    viewers: doc.confidential ? (doc.viewers ?? []).map((v) => ({ object_id: v.object_id, name: v.name ?? '' })) : null,
    compose: { turns: [{ who: 'user' as const, text: `Auf ${LANGUAGES[into]} übersetzen.` }], current: null, signers: [],
      language: into, translate: doc.object_id },
  }, [into]); // eslint-disable-line react-hooks/exhaustive-deps
  if (seed) {
    return <DraftSheet seed={seed} onCancel={onClose} onFiled={(d) => { onClose(); nav?.(d.object_id); }}
      onOpen={(id) => { onClose(); nav?.(id); }} />;
  }
  return (
    <Dialog icon={Languages} title="Übersetzen" width={480} onClose={onClose}>
      <span className="erp-lab">Die KI schreibt einen Entwurf, Sie lesen ihn und geben ihn frei. Massgebend bleibt dieses Dokument.</span>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {(Object.keys(LANGUAGES) as Language[]).filter((l) => l !== (doc.language ?? 'de')).map((l) => (
          <button key={l} type="button" className="erp-actbtn" onClick={() => setInto(l)}>{LANGUAGES[l]}</button>
        ))}
      </div>
    </Dialog>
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
