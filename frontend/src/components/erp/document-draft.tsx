'use client';

import { useContext, useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { createPortal } from 'react-dom';
import { FileText, Loader2, PenLine, ScanLine, Sparkles, TriangleAlert, Upload, X } from 'lucide-react';
import { api } from '@/lib/api';
import { jumpTo } from '@/lib/jump';
import { useAction } from '@/lib/use-action';
import { useDialog } from '@/lib/use-dialog';
import { Card, DETAIL_HOST, DETAIL_PANE, DetailBody, DetailClose, DetailHeader, HeaderAction } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { Label } from '@/components/erp/controls';
import { Field } from '@/components/form/field';
import { ObjectSelect } from '@/components/erp/object-select';
import { DocScanner } from '@/components/scan/doc-scanner';
import { ComposeChat, type ComposeSeed } from '@/components/erp/compose-chat';
import { RefChip } from '@/components/erp/documents';
import { LockButton, LockPeople, withCreator } from '@/components/erp/lock';
import { DraftOrigin, ProposalLeft } from '@/components/erp/capture/proposal-left';
import type { Person } from '@/components/erp/communication/shared';
import {
  DocumentPaper, RefEditor,
} from '@/components/erp/document-detail';
import type { DocumentDetail, DocumentProposal, DocumentTarget } from '@/types';
import { formatObjectId } from '@/lib/utils';
import { NOTHING } from '@/lib/when';
import { SEP } from '@/lib/words';

/** Woher ein Entwurf kommt – derselbe Wortschatz wie `domain/documents.SOURCES`. */
type DraftSource = 'file' | 'scan' | 'compose' | 'mail' | 'form' | 'capture' | 'voucher';

/**
 * **Was ein Entwurf schon mitbringt**, wenn er nicht über «+» beginnt: der Anhang einer
 * Mail, das Foto der Datenerfassung, das Feld eines Moduls. Es ist trotzdem DERSELBE Entwurf
 * – ein Interface für alles.
 */
export interface DraftSeed {
  files?: Blob[];
  source?: DraftSource;
  /** Eine Zeile über den Feldern: «Aus der Mail von Peter Baumann · RE-26-4471.pdf». */
  from?: string;
  /** Der Absender, falls bekannt (Zuordnung Stufe 3). */
  sender?: number | null;
  /** Die Anforderung, aus der man kam (sie geht der Zuordnung vor). */
  hint?: string;
  /** Der Anhang einer Mail, aus dem die Datei kommt – nach der Freigabe zeigt die Mail das Dokument. */
  origin?: { message: number; index: number };
  /** Ein Pflichtfeld, das die Freigabe gleich setzt – mit Schloss, nicht änderbar. */
  target?: DocumentTarget & { label?: string; lock?: string };
  art?: string;
  name?: string;
  /** Datensätze, die schon als Referenz dastehen (Foto/Datei aus «+»: der offene Datensatz) –
   *  gewöhnliche Referenzen, wegnehmbar. */
  refs?: { object_id: number; label: string }[];
  /** «+» → 📷: der Entwurf beginnt gleich mit der Kamera (Blatterkennung, sonst Foto). */
  start?: 'scan';
  /** Das Schloss der Mail, aus der die Datei kommt – das Dokument erbt es. */
  viewers?: Person[] | null;
  /** Ein Vorschlag «Verfassen» (Gespräch und/oder fertiges Papier) – der Entwurf beginnt damit. */
  compose?: ComposeSeed;
  /** Löst dieses Dokument ab (von Hand fertig unterschrieben): der Server hängt um – die
   *  Referenzen des alten kommen mit, das alte hängt danach am neuen. */
  replaces?: number;
  /** Ein Vorschlag ohne (lesbare) Datei – der Satz dazu, bis eine gewählt ist. */
  noFile?: string;
  /** Was der Vorschlag sonst noch sagte und hier keinen Platz hat – oben genannt. */
  lost?: string[];
}

/** Eine Referenz im Entwurf: ganzer Datensatz oder (vom Vorschlag) ein Pflichtfeld. */
interface DraftRef { object_id: number; label: string; target?: DocumentTarget; proposed?: boolean }

/**
 * ►►► **Der Entwurf eines Dokuments – lebt nur im Browser.** ◄◄◄
 *
 * Zuerst nur die drei Quellen (Scannen · Datei · Verfassen); ist die Wahl getroffen, steht
 * sie fest – wer sich vertan hat, verwirft den Entwurf. Dann liest die KI (falls es sie gibt)
 * und füllt **Art, Name und Referenz** vor; das sind gewöhnliche Felder, ohne KI tippt sie der
 * Mensch. «Freigeben» legt das Dokument an – erst dann gibt es eine Nummer (Regel 2).
 */
export function DocumentDraft({ seed, onFiled, onCancel, onOpen }: {
  seed?: DraftSeed;
  /** Freigegeben – mit dem Vorschlag, aus dem ein Modul seine Felder vorbelegt. */
  onFiled: (doc: DocumentDetail, proposal: DocumentProposal | null) => void;
  onCancel: () => void;
  /** Dieselbe Datei gibt es schon – das vorhandene Dokument öffnen. */
  onOpen?: (objectId: number) => void;
}) {
  const [files, setFiles] = useState<Blob[]>(seed?.files ?? []);
  const [source, setSource] = useState<DraftSource | null>(seed?.compose ? 'compose'
    : seed?.files?.length ? (seed.source ?? 'file') : null);
  const [art, setArt] = useState(seed?.art ?? '');
  const [name, setName] = useState(seed?.name ?? '');
  /** Was die Person selbst getippt hat, behält sie – das Papier der KI schreibt nur hinein, was sie nicht schrieb. */
  const [typed, setTyped] = useState({ art: false, name: false });
  const [refs, setRefs] = useState<DraftRef[]>(seed?.target
    ? [{ object_id: seed.target.object_id, label: seed.target.label ?? String(seed.target.object_id), target: seed.target }]
    : (seed?.refs ?? []).map((r) => ({ object_id: r.object_id, label: r.label })));
  const [proposal, setProposal] = useState<DocumentProposal | null>(null);
  const [reading, setReading] = useState(false);
  /** Warum das Lesen nicht ging – die Anfrage selbst scheiterte (Netz, Zeitgrenze). */
  const [readError, setReadError] = useState('');
  const { busy, error, run } = useAction();
  const [existing, setExisting] = useState<DocumentDetail | null>(null);
  /** Verfassen: wer einen Unterschriftsblock auf dem Papier bekommt – um die Unterschrift
   *  gebeten wird erst mit «Senden». */
  const [signers, setSigners] = useState<SignerRef[]>([]);
  // Das Schloss: wer es sehen darf – `null` = offen (wer den Datensatz sieht, sieht es).
  const [viewers, setViewers] = useState<Person[] | null>(seed?.viewers ?? null);
  /** Das verfasste Papier (Quelle «Verfassen») – es ist die Datei. */
  const [composed, setComposed] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const [scanning, setScanning] = useState(seed?.start === 'scan');

  // **Lesen, sobald es eine Datei gibt** – einmal je Entwurf. Gespeichert wird dabei nichts.
  // Ein verfasstes Papier liest niemand nach: die KI hat es eben geschrieben.
  useEffect(() => {
    if (!files.length || source === 'compose') return;
    let gone = false;
    setReading(true);
    setReadError('');
    api.readDraft(files, { sender: seed?.sender ?? null, hint: seed?.hint })
      .then((p) => {
        if (gone) return;
        setProposal(p);
        setArt((a) => a || p.art);
        setName((n) => n || p.name);
        setRefs((have) => {
          if (have.some((r) => r.target)) return have;
          const fresh = (p.refs ?? []).map((r): DraftRef => ({
            object_id: r.object_id, label: r.label, proposed: true,
            target: r.field ? { object_id: r.object_id, part: r.part ?? null, field: r.field, extra: {} } : undefined,
          }));
          return [...have, ...fresh.filter((f) => !have.some((h) => h.object_id === f.object_id))];
        });
      })
      // Ohne Vorschlag geht es auch – aber nie stumm: der Mensch soll wissen, dass er tippen muss.
      .catch((e: Error) => { if (!gone) setReadError(e.message || 'Die KI hat nicht geantwortet.'); })
      .finally(() => { if (!gone) setReading(false); });
    return () => { gone = true; };
  }, [files, source, seed?.sender, seed?.hint]);

  const first = useMemo(() => files.slice(0, 1), [files]);
  const preview = useObjectUrls(first)[0] ?? null;

  function choose(list: FileList | null, how: DraftSource) {
    if (!list?.length) return;
    setSource(how);
    setFiles(Array.from(list));
  }

  const release = () => run(async () => {
      const target = refs.find((r) => r.target)?.target ?? null;
      const res = await api.fileDocument(files, {
        art: art.trim(), name: name.trim(), source: source ?? 'file',
        refs: refs.filter((r) => !r.target).map((r) => r.object_id), target,
        text: proposal?.text, keywords: proposal?.keywords,
        facts: proposal?.facts as Record<string, unknown> | undefined,
        origin: seed?.origin ?? null,
        viewers: viewers ? viewers.map((p) => p.object_id) : null,
        replaces: seed?.replaces ?? null,
      });
      // Dieselbe Datei gibt es schon: mit einem Feld ist sie jetzt dort (der Dienst hat es
      // gesetzt), ohne Feld bietet die Seite das vorhandene Dokument an.
      if (res.existed && !target) setExisting(res.document);
      else onFiled(res.document, proposal);
  });

  const ready = files.length > 0 && art.trim() && name.trim() && !busy;
  const why = !files.length ? 'Erst eine Quelle wählen.' : !art.trim() || !name.trim()
    ? 'Art und Name sind Pflicht – ohne KI tippt man sie selbst.' : undefined;
  const missing = [!art.trim() && 'Art', !name.trim() && 'Name'].filter(Boolean) as string[];
  // Konnte die KI die Datei nicht lesen, stehen die Felder vor dem Papier: dort geht es weiter.
  const byHand = source !== 'compose' && !reading && (!!readError || (!!proposal && !proposal.read));
  const fromProposal = useContext(DraftOrigin) != null;
  const mime = files[0]?.type || (files.length > 1 ? 'application/pdf' : '');
  const lockOf = (r: DraftRef) => (r.target ? (seed?.target?.lock ?? (r.proposed ? null : 'Feld des Datensatzes')) : null);

  const paper = () => (
    <Card key="paper" title="Dokument" wide>
      <div style={{ display: 'flex', justifyContent: 'center' }}>
        {source === 'compose'
          ? (composed ? <DocumentPaper url={null} mime="text/html" html={composed} wide /> : <ComposeHint />)
          : files.length > 1 && files.every((f) => f.type.startsWith('image/'))
            ? <Pages files={files} />
            : <DocumentPaper url={preview} mime={mime} filename={(files[0] as File).name} file={files[0]} wide />}
      </div>
    </Card>
  );
  const bezug = () => (
    <Card key="ref" title="Bezug">
      {seed?.from && <div style={{ fontSize: 13, color: 'var(--fg-3)' }}>{seed.from}</div>}
      {source !== 'compose' && (
        <ReadState reading={reading} proposal={proposal} error={readError} />
      )}
      <Field name="art" label="Art" required value={art} maxLength={80} placeholder="z. B. Lieferantenrechnung"
        onChange={(v) => { setArt(v); setTyped((x) => ({ ...x, art: !!v.trim() })); }} />
      <Field name="name" label="Name" required value={name} maxLength={200}
        placeholder="was es von anderen derselben Art unterscheidet"
        onChange={(v) => { setName(v); setTyped((x) => ({ ...x, name: !!v.trim() })); }} />
      <RefEditor count={refs.length}
        onAdd={(id, label) => {
          if (!refs.some((r) => r.object_id === id)) setRefs((rs) => [...rs, { object_id: id, label }]);
        }}
        after={!reading && proposal?.why && (
          <span style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 12.5, lineHeight: 1.45,
                         color: 'var(--fg-2)', background: 'var(--warning-bg)', borderRadius: 'var(--r)', padding: '8px 10px' }}>
            <Sparkles size={14} style={{ color: 'var(--warning)', flex: 'none', marginTop: 2 }} />
            <span><b style={{ color: 'var(--fg-1)' }}>Vorschlag{proposal.read ? ' der KI' : ''}.</b> {proposal.why}</span>
          </span>
        )}>
        {refs.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {refs.map((r) => (
              <RefChip key={`${r.object_id}-${r.target?.field ?? ''}`} objectId={r.object_id} label={r.label}
                proposed={r.proposed} lockTip={lockOf(r)}
                onRemove={() => setRefs((rs) => rs.filter((x) => x !== r))} />
            ))}
          </div>
        )}
      </RefEditor>
      <Confidential value={viewers} onChange={setViewers} />
      {source === 'compose' && <Signers signers={signers} onChange={setSigners} />}
      {source === 'compose' && (
        <div>
          <Label>Verfassen</Label>
          <ComposeChat seed={seed?.compose} signers={signers.map((x) => x.object_id)} onPaper={(p) => {
            setComposed(p.html);
            setFiles([new File([p.html], `${p.art || 'Dokument'}.html`, { type: 'text/html' })]);
            if (p.art && !typed.art) setArt(p.art);
            if (p.name && !typed.name) setName(p.name);
            setSigners(p.signers);
          }} />
        </div>
      )}
    </Card>
  );

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="document" title={art || name ? `${art || '…'}${SEP}${name || '…'}` : null}
        placeholder="Neues Dokument" objectIdText={NOTHING} objectIdHint="Die Nummer entsteht mit der Freigabe."
        onBack={onCancel}
        actions={<HeaderAction label={busy ? 'Freigeben…' : 'Freigeben'} disabled={!ready} hint={why} onClick={release} />} />
      {/* Dieselbe Seite wie das Dokument danach (`document-detail`): Fläche, Abschnitt «Dokument»
          breit, Abschnitt «Bezug» – kein eigener Rahmen für den Entwurf. */}
      <div style={DETAIL_PANE}>
        <DetailBody>
          {error && <ErrorText msg={error} />}
          <ProposalLeft items={seed?.lost} note={source ? undefined : seed?.noFile}
            missing={source && !reading && !existing ? missing : undefined} />
          {existing && (
            <Existing doc={existing} settles={fromProposal}
              // Aus einem Vorschlag: das vorhandene Dokument IST das Ergebnis – er ist damit erledigt.
              onTake={() => (onOpen && !fromProposal ? onOpen(existing.object_id) : onFiled(existing, proposal))} />
          )}
          <input ref={picker} type="file" hidden onChange={(e) => choose(e.target.files, 'file')} />
          {scanning && (
            <DocScanner onCancel={() => setScanning(false)} onDone={(pages) => {
              setScanning(false);
              setSource('scan');
              setFiles(pages.map((b, i) => new File([b], `seite-${i + 1}.jpg`, { type: 'image/jpeg' })));
            }} />
          )}
          {!source && (
            <Card title="Dokument" wide>
              <SourceTiles onScan={() => setScanning(true)} onFile={() => picker.current?.click()}
                onCompose={() => setSource('compose')} />
            </Card>
          )}
          {(files.length > 0 || source === 'compose') && (byHand ? [bezug(), paper()] : [paper(), bezug()])}
        </DetailBody>
      </div>
    </div>
  );
}

/**
 * **Vertraulich** – das Schloss (`components/erp/lock`): offen sieht es, wer den Datensatz sieht;
 * abgeschlossen nur die gewählten Mitarbeitenden, dazu der Admin – die KI nur, wenn sie für eine
 * dieser Personen arbeitet (sie sieht, was ihre Person sieht).
 */
function Confidential({ value, onChange }: { value: Person[] | null; onChange: (v: Person[] | null) => void }) {
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.getMe(), staleTime: Infinity,
    meta: { what: 'Profil' } }).data;
  const mine = me?.object_id
    ? { object_id: me.object_id, name: [me.first_name, me.last_name].filter(Boolean).join(' ') } : null;
  const shown = withCreator(value, mine);
  return (
    <div>
      <Label>Vertraulich</Label>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
        <LockButton value={shown} onChange={onChange} me={mine} size={32} />
        {shown === null
          ? <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>Offen – wer den Datensatz sieht, sieht das Dokument.</span>
          : <LockPeople value={shown} onChange={onChange} creator={mine?.object_id ?? null} />}
      </div>
    </div>
  );
}

/** **Diese Datei gibt es schon** – mit dem Weg zum vorhandenen Dokument, gleich im Blick. */
function Existing({ doc, settles, onTake }: { doc: DocumentDetail; settles: boolean; onTake: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (box.current) jumpTo(box.current, 'center'); }, []);
  return (
    <div ref={box} style={{ background: 'var(--bg-1)', border: '1px solid var(--border-1)', borderRadius: 'var(--r)',
                            padding: 18, display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
      <FileText size={20} style={{ color: 'var(--accent)' }} />
      <div style={{ flex: 1, minWidth: 'min(100%, 200px)' }}>
        <div style={{ font: '700 15px var(--font-body)', color: 'var(--fg-1)' }}>Diese Datei gibt es schon</div>
        <div style={{ fontSize: 13, color: 'var(--fg-3)' }}>{doc.art}{SEP}{doc.name}{SEP}{formatObjectId(doc.object_id)}</div>
        {settles && <div style={{ fontSize: 13, color: 'var(--fg-3)' }}>Der Vorschlag ist damit erledigt.</div>}
      </div>
      <HeaderAction label={settles ? 'Vorhandenes nehmen' : 'Öffnen'} onClick={onTake} />
    </div>
  );
}

/** Eine Person, die unterschreiben soll. */
interface SignerRef { object_id: number; name: string }

/**
 * **Wer unterschreibt** (nur beim Verfassen) – je Person ein Block auf dem Papier; das Feld ist der
 * Meister, die KI ergänzt nur Partei, Firma und Funktion. Gebeten wird erst mit «Senden», das genau
 * diese Personen vorschlägt.
 */
function Signers({ signers, onChange }: { signers: SignerRef[]; onChange: (s: SignerRef[]) => void }) {
  return (
    <div>
      <Label>Unterschreiben</Label>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {signers.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {signers.map((x) => (
              <RefChip key={x.object_id} objectId={x.object_id} label={x.name}
                onRemove={() => onChange(signers.filter((y) => y.object_id !== x.object_id))} />
            ))}
          </div>
        )}
        <ObjectSelect<SignerRef> value={null} find={(q) => api.searchPeople(q, 20)}
          placeholder="Person – Nummer oder Name (niemand: leer lassen)"
          onChange={(id, opt) => {
            if (id && !signers.some((x) => x.object_id === id)) onChange([...signers, { object_id: id, name: opt?.name ?? String(id) }]);
          }} />
      </div>
    </div>
  );
}

function ComposeHint() {
  return (
    <div style={{ width: '100%', maxWidth: 440, aspectRatio: '210 / 297', border: '1.5px dashed var(--border-2)',
                  borderRadius: 'var(--r)', display: 'grid', placeItems: 'center', padding: 24, textAlign: 'center',
                  fontSize: 13, color: 'var(--fg-3)' }}>
      Hier steht das Papier, sobald die KI es geschrieben hat.
    </div>
  );
}

/** Die drei Quellen – zu Beginn das Einzige, was zu sehen ist. */
function SourceTiles({ onScan, onFile, onCompose }: {
  onScan: () => void; onFile: () => void; onCompose: () => void;
}) {
  const tiles: Array<[string, string, React.ElementType, () => void]> = [
    ['Scannen', 'Kamera, mehrere Seiten', ScanLine, onScan],
    ['Datei', 'PDF, Bild, Excel, Video …', Upload, onFile],
    ['Verfassen', 'im Chat mit der KI', PenLine, onCompose],
  ];
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
      {tiles.map(([label, sub, Icon, run]) => (
        <button key={label} type="button" onClick={run}
          style={{ border: '1px solid var(--border-1)', background: 'var(--bg-1)', borderRadius: 'var(--r)',
                   padding: '18px 12px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6,
                   textAlign: 'center', cursor: 'pointer',
                   boxShadow: 'var(--shadow-sm)' }}>
          <span style={{ width: 40, height: 40, borderRadius: 'var(--r)', display: 'grid', placeItems: 'center',
                         background: '#EEEAF4', color: '#6B5A8E' }}><Icon size={19} /></span>
          <span style={{ font: '700 14px var(--font-body)', color: 'var(--fg-1)' }}>{label}</span>
          <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>{sub}</span>
        </button>
      ))}
    </div>
  );
}

/** Gescannte Seiten nebeneinander – beim Freigeben werden sie ein PDF. */
function Pages({ files }: { files: Blob[] }) {
  const urls = useObjectUrls(files);
  return (
    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', justifyContent: 'center' }}>
      {urls.map((u, i) => (
        <div key={u} style={{ position: 'relative', width: 120 }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={u} alt="" style={{ width: 120, aspectRatio: '210 / 297', objectFit: 'cover', objectPosition: 'top',
                                       border: '1px solid var(--border-2)', borderRadius: 'var(--r)', background: '#fff' }} />
          <span className="ix-micro is-quiet" style={{ position: 'absolute', left: 6, bottom: 4 }}>{i + 1}</span>
        </div>
      ))}
    </div>
  );
}

/**
 * **Derselbe Entwurf über einer anderen Seite** – wenn er aus einem Modul, einer Mail oder
 * der Zeiterfassung kommt. Kein zweites Interface: der Rahmen ist neu, der Inhalt derselbe.
 */
export function DraftSheet(props: React.ComponentProps<typeof DocumentDraft>) {
  // An `body` gehängt: ein Vorfahr mit `transform` (eine Modul-Karte) machte aus «fixed» sonst
  // «in der Karte».
  return <Sheet label="Neues Dokument" onClose={props.onCancel}><DocumentDraft {...props} /></Sheet>;
}

/** **Ein Blatt im einen Fenster** – Entwurf, Vorschau eines Papiers. ◄◄◄ Es liegt genau dort, wo
 *  jeder Datensatz steht (im Detailfenster des Feeds, `DETAIL_HOST`), nie über der ganzen Seite:
 *  der Datensatz darunter bleibt, wie er war, und kommt mit dem Schliessen zurück. Ohne
 *  Detailfenster (eine Seite ohne Feed) über der Seite. Ein Dialog wie jeder (`lib/use-dialog`):
 *  Escape schliesst, der Fokus geht hinein und zurück. **Das Blatt schliesst sich selbst**
 *  (× oben rechts) – darum trägt kein Datensatz darin einen Knopf «Abbrechen». */
export function Sheet({ label, onClose, children }: {
  label: string; onClose: () => void; children: React.ReactNode;
}) {
  const dialog = useDialog(onClose);
  const host = document.getElementById(DETAIL_HOST);
  return createPortal(
    <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} role="dialog" aria-modal="true" aria-label={label}
      tabIndex={-1}
      style={{ position: host ? 'absolute' : 'fixed', inset: 0, zIndex: 55, display: 'flex', flexDirection: 'column',
               outline: 'none', background: 'var(--bg-1)', paddingTop: host ? 0 : 'env(safe-area-inset-top, 0px)' }}>
      <button type="button" className="erp-idbtn" onClick={onClose} aria-label="Schliessen"
        data-tip="Schliessen" data-tip-pos="left"
        style={{ position: 'absolute', top: host ? 12 : 'calc(env(safe-area-inset-top, 0px) + 12px)', right: 12, zIndex: 1 }}>
        <X size={15} />
      </button>
      {/* Das Blatt hat sein eigenes ✕ – das des Kopfs schlösse den Datensatz darunter. */}
      <DetailClose.Provider value={null}>{children}</DetailClose.Provider>
    </div>,
    host ?? document.body,
  );
}

/**
 * **Adressen für Dateien im Browser** – angelegt und freigegeben im selben Effekt. Mit
 * `useMemo` angelegt und im Aufräumen freigegeben, blieb nach einem zweiten Lauf des Effekts
 * (StrictMode) eine freigegebene Adresse stehen: das Bild war kaputt.
 */
function useObjectUrls(files: Blob[]): string[] {
  const [urls, setUrls] = useState<string[]>([]);
  useEffect(() => {
    const made = files.map((f) => URL.createObjectURL(f));
    setUrls(made);
    return () => made.forEach((u) => URL.revokeObjectURL(u));
  }, [files]);
  return urls;
}

/**
 * **Was die KI gerade tut** – oben über Art und Name, damit man es sieht: sie liest (Art und
 * Name füllen sich gleich), sie hat gelesen (nichts zu sagen), oder sie konnte nicht – dann der
 * Grund in einem Satz und dass man selbst tippt.
 */
function ReadState({ reading, proposal, error }: {
  reading: boolean; proposal: DocumentProposal | null; error: string;
}) {
  const box: React.CSSProperties = { display: 'flex', alignItems: 'flex-start', gap: 8, fontSize: 12.5,
    lineHeight: 1.45, borderRadius: 'var(--r)', padding: '8px 10px', background: 'var(--bg-3)', color: 'var(--fg-2)' };
  if (reading) {
    return (
      <span style={box}>
        <Loader2 size={14} className="animate-spin" style={{ flex: 'none', marginTop: 2 }} />
        Die KI liest das Dokument – Art, Name und Referenz füllen sich gleich von selbst.
      </span>
    );
  }
  const why = error || (proposal && !proposal.read
    ? proposal.ai_problem || (proposal.ai ? 'Die KI konnte diese Datei nicht lesen.' : 'Keine KI verfügbar.')
    : '');
  if (!why) return null;
  return (
    <span style={box}>
      <TriangleAlert size={14} style={{ flex: 'none', marginTop: 2, color: 'var(--warning)' }} />
      <span>{why} Art und Name eintragen, dann freigeben.</span>
    </span>
  );
}
