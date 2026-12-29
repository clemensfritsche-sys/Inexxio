'use client';

import { useContext, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ClipboardList, Files, FileText, Link2, Loader2, PenLine, ScanLine, Sparkles, TriangleAlert, Upload, X, type LucideIcon } from 'lucide-react';
import { api } from '@/lib/api';
import { jumpTo } from '@/lib/jump';
import { notify } from '@/lib/notice';
import { useAction } from '@/lib/use-action';
import { useMe } from '@/lib/use-me';
import { useDialog } from '@/lib/use-dialog';
import { PullBar } from '@/components/erp/ui/wave-sheet';
import { IdentText } from '@/components/erp/ident-text';
import { Card, DETAIL_HOST, DetailBody, DetailClose, DetailHeader, HeaderAction, TILES_PANE, TileIcon, TileRow } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { DayField, Field } from '@/components/form/field';
import { ObjectSelect } from '@/components/erp/object-select';
import { DocScanner } from '@/components/scan/doc-scanner';
import type { ScanPage } from '@/lib/scan-page';
import { useObjectUrls } from '@/lib/use-object-urls';
import { ComposeChat, type ComposeSeed } from '@/components/erp/compose-chat';
import { RefChip } from '@/components/erp/documents';
import { LockButton, LockPeople, OpenForAll, withCreator } from '@/components/erp/lock';
import { DraftOrigin, ProposalLeft } from '@/components/erp/capture/proposal-left';
import type { Person } from '@/components/erp/communication/shared';
import { DocGrid, DocumentPaper, LockCard, RefEditor, VALID_UNTIL } from '@/components/erp/document-detail';
import type { DocumentDetail, DocumentProposal, DocumentTarget } from '@/types';
import { draftPaper } from '@/lib/draft-paper';
import { isStep } from '@/lib/model';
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
  /** «Gültig bis» als `JJJJ-MM-TT`. */
  validUntil?: string;
  /** Datensätze, die schon als Referenz dastehen (Foto/Datei aus «+»: der offene Datensatz) –
   *  gewöhnliche Referenzen, wegnehmbar. */
  refs?: { object_id: number; label: string }[];
  /** «+» → 📷: der Entwurf beginnt gleich mit der Kamera (Blatterkennung, sonst Foto). */
  start?: 'scan';
  /** Das Schloss der Mail, aus der die Datei kommt – vorbelegt; wer es im Entwurf öffnet, sagt es ausdrücklich. */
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
 * Zuerst nur die drei Quellen (Scannen, Datei, Verfassen); ist die Wahl getroffen, steht
 * sie fest – wer sich vertan hat, verwirft den Entwurf. Dann liest die KI (falls es sie gibt)
 * und füllt **Art, Name und Referenz** vor; das sind gewöhnliche Felder, ohne KI tippt sie der
 * Mensch. «Freigeben» legt das Dokument an – erst dann gibt es eine Nummer (Regel 2).
 */
export function DocumentDraft({ seed, onFiled, onOpen }: {
  seed?: DraftSeed;
  /** Freigegeben – mit dem Vorschlag, aus dem ein Modul seine Felder vorbelegt. */
  onFiled: (doc: DocumentDetail, proposal: DocumentProposal | null) => void;
  /** Dieselbe Datei gibt es schon – das vorhandene Dokument öffnen. */
  onOpen?: (objectId: number) => void;
}) {
  const [files, setFiles] = useState<Blob[]>(seed?.files ?? []);
  const [source, setSource] = useState<DraftSource | null>(seed?.compose ? 'compose'
    : seed?.files?.length ? (seed.source ?? 'file') : null);
  const [art, setArt] = useState(seed?.art ?? '');
  const [name, setName] = useState(seed?.name ?? '');
  const [until, setUntil] = useState(seed?.validUntil ?? '');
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
  /** Eine Übersetzung: was beim Nachzählen nicht mit dem Original übereinstimmt – `null`, solange es kein Papier gibt. */
  const [differences, setDifferences] = useState<string[] | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const [scanning, setScanning] = useState(seed?.start === 'scan');
  /** Die Seiten aus dem Scanner mit ihrem ganzen Foto – so lässt sich ein Zuschnitt bis zur Freigabe berichtigen. */
  const [scanned, setScanned] = useState<ScanPage[]>([]);

  // **Lesen, sobald es eine Datei gibt** – einmal je Entwurf. Gespeichert wird dabei nichts.
  // Ein verfasstes Papier liest niemand nach: die KI hat es eben geschrieben.
  useEffect(() => {
    if (!files.length || source === 'compose') return;
    let gone = false;
    setReading(true);
    setReadError('');
    // Andere Seiten: was die KI zur vorigen Fassung sagte, gehört nicht zu dieser.
    setProposal(null);
    api.readDraft(files, { sender: seed?.sender ?? null, hint: seed?.hint })
      .then((p) => {
        if (gone) return;
        setProposal(p);
        setArt((a) => a || p.art);
        setName((n) => n || p.name);
        setUntil((u) => u || (p.valid_until ?? ''));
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
  /** Ein Papier als HTML-Datei (aus einem Vorschlag): im Entwurf steht es ganz da, wie nach der Freigabe. */
  const [sheet, setSheet] = useState<string | null>(null);
  useEffect(() => {
    setSheet(null);
    if (source === 'compose' || first[0]?.type.split(';')[0] !== 'text/html') return;
    let gone = false;
    first[0].text().then((t) => { if (!gone) setSheet(t); })
      .catch(() => { if (!gone) notify('Die Vorschau des Papiers lässt sich nicht laden. Bitte den Entwurf neu öffnen.'); });
    return () => { gone = true; };
  }, [first, source]);
  const written = source === 'compose' ? composed : sheet;
  const shown = useMemo(() => written && draftPaper(written), [written]);

  function choose(list: FileList | null, how: DraftSource) {
    if (!list?.length) return;
    const chosen = Array.from(list);
    if (chosen.length > 1 && !chosen.every((f) => f.type.startsWith('image/'))) {
      notify('Mehrere Dateien auf einmal gehen nur mit Bildern, sie werden ein PDF. Anderes bitte einzeln.');
      return;
    }
    setSource(how);
    setFiles(chosen);
  }

  const release = () => run(async () => {
      const target = refs.find((r) => r.target)?.target ?? null;
      const res = await api.fileDocument(files, {
        art: art.trim(), name: name.trim(), source: source ?? 'file',
        refs: refs.filter((r) => !r.target).map((r) => r.object_id), target,
        text: proposal?.text, keywords: proposal?.keywords,
        facts: proposal?.facts as Record<string, unknown> | undefined,
        origin: seed?.origin ?? null,
        // Ohne Schloss sagt der Entwurf nichts – ausser es war eines vorbelegt und jemand hat es geöffnet.
        viewers: viewers ? viewers.map((p) => p.object_id) : seed?.origin && seed.viewers ? null : undefined,
        replaces: seed?.replaces ?? null, translates: seed?.compose?.translate ?? null,
        valid_until: until,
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
  const fromProposal = useContext(DraftOrigin) != null;
  const mime = files[0]?.type || (files.length > 1 ? 'application/pdf' : '');
  const lockOf = (r: DraftRef) => (r.target ? (seed?.target?.lock ?? (r.proposed ? null : 'Feld des Datensatzes')) : null);

  const compose = source === 'compose';
  const paper = compose && !composed ? (
    <Card title="Dokument" icon={FileText} dashed>
      <span className="erp-lab" style={{ maxWidth: 260 }}>Hier steht das Papier, sobald die KI es geschrieben hat.</span>
    </Card>
  ) : (
    <Card title="Dokument" icon={FileText}
      right={scanned.length > 0 && !existing && <HeaderAction label="Seiten bearbeiten" disabled={busy} onClick={() => setScanning(true)} />}>
      <div style={{ display: 'flex', justifyContent: 'center', minWidth: 0 }}>
        {shown ? <DocumentPaper url={null} mime="text/html" html={shown} wide />
          : files.length > 1 && files.every((f) => f.type.startsWith('image/')) ? <Pages files={files} />
            : <DocumentPaper url={preview} mime={mime} filename={(files[0] as File | undefined)?.name} file={files[0]} wide />}
      </div>
    </Card>
  );
  const facts = (
    <Card title="Angaben" icon={ClipboardList}>
      {seed?.from && <span className="erp-lab">{seed.from}</span>}
      {!compose && <ReadState reading={reading} proposal={proposal} error={readError} />}
      {seed?.compose?.translate && differences && <Counted differences={differences} />}
      <Field name="art" label="Art" required value={art} maxLength={80} placeholder="z. B. Lieferantenrechnung"
        onChange={(v) => { setArt(v); setTyped((x) => ({ ...x, art: !!v.trim() })); }} />
      <Field name="name" label="Name" required value={name} maxLength={200}
        placeholder="was es von anderen derselben Art unterscheidet"
        onChange={(v) => { setName(v); setTyped((x) => ({ ...x, name: !!v.trim() })); }} />
      <DayField name="valid_until" label="Gültig bis" value={until} info={VALID_UNTIL} onChange={setUntil} />
      {compose && !seed?.compose?.translate && <Signers signers={signers} onChange={setSigners} />}
    </Card>
  );
  const side = (
    <>
      {compose && facts}
      <Card title="Bezug" icon={Link2}>
        <RefEditor count={refs.length}
          onAdd={(id, label) => {
            if (!refs.some((r) => r.object_id === id)) setRefs((rs) => [...rs, { object_id: id, label }]);
          }}
          after={!reading && proposal?.why && <Why proposal={proposal} />}>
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
      </Card>
      <Confidential value={viewers} onChange={setViewers} />
    </>
  );
  const chat = compose && (
    <Card title={seed?.compose?.translate ? 'Übersetzen' : 'Verfassen'} icon={PenLine}>
      <ComposeChat seed={seed?.compose} signers={signers.map((x) => x.object_id)}
        refs={refs.filter((r) => !r.target).map((r) => r.object_id)} onPaper={(p) => {
        setComposed(p.html);
        setDifferences(p.differences);
        setFiles([new File([p.html], `${p.art || 'Dokument'}.html`, { type: 'text/html' })]);
        if (p.art && !typed.art) setArt(p.art);
        if (p.name && !typed.name) setName(p.name);
        setSigners(p.signers);
      }} />
    </Card>
  );

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="document" title={art || name ? `${art || '…'}${SEP}${name || '…'}` : null}
        placeholder="Neues Dokument" objectIdText={NOTHING} objectIdHint="Die Nummer entsteht mit der Freigabe."
        actions={<HeaderAction label={busy ? 'Freigeben…' : 'Freigeben'} disabled={!ready} hint={why} onClick={release} />} />
      {/* Dieselbe Seite wie das Dokument danach (`document-detail.DocGrid`): Papier, Bezug, Schloss – wo dort der Überblick
          steht, ist hier, was zu tun ist (Angaben bzw. das Gespräch). */}
      <div style={TILES_PANE}>
        <DetailBody tiles>
          {error && <ErrorText msg={error} />}
          <ProposalLeft items={seed?.lost} note={source ? undefined : seed?.noFile}
            missing={source && !reading && !existing ? missing : undefined} />
          {existing && (
            <Existing doc={existing} settles={fromProposal}
              // Aus einem Vorschlag: das vorhandene Dokument IST das Ergebnis – er ist damit erledigt.
              onTake={() => (onOpen && !fromProposal ? onOpen(existing.object_id) : onFiled(existing, proposal))} />
          )}
          <input ref={picker} type="file" multiple hidden onChange={(e) => { choose(e.target.files, 'file'); e.target.value = ''; }} />
          {scanning && (
            <DocScanner start={scanned.length ? scanned : undefined} onCancel={() => setScanning(false)} onDone={(pages) => {
              setScanning(false);
              setSource('scan');
              setScanned(pages);
              setFiles(pages.map((p, i) => new File([p.sheet], `seite-${i + 1}.jpg`, { type: 'image/jpeg' })));
            }} />
          )}
          {!source && (
            <SourceTiles onScan={() => setScanning(true)} onFile={() => picker.current?.click()}
              onCompose={() => setSource('compose')} />
          )}
          {(files.length > 0 || compose) && (
            <DocGrid head={chat || facts} paper={paper} side={side}
              kind={compose ? 'talk' : isStep(mime, (files[0] as File | undefined)?.name) ? 'model' : undefined} />
          )}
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
  const mine = useMe();
  const shown = withCreator(value, mine);
  return (
    <LockCard button={<LockButton value={shown} onChange={onChange} me={mine} size={44} />}>
      {shown && (
        <div style={{ flex: 1, minWidth: 0, display: 'grid', gap: 8, justifyItems: 'start' }}>
          <LockPeople value={shown} onChange={onChange} creator={mine?.object_id ?? null} />
          <OpenForAll onOpen={() => onChange(null)} />
        </div>
      )}
    </LockCard>
  );
}

/** **Diese Datei gibt es schon** – mit dem Weg zum vorhandenen Dokument, gleich im Blick. */
function Existing({ doc, settles, onTake }: { doc: DocumentDetail; settles: boolean; onTake: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (box.current) jumpTo(box.current, 'center'); }, []);
  return (
    <div ref={box}>
      <Card title="Diese Datei gibt es schon" icon={Files}
        right={<HeaderAction label={settles ? 'Vorhandenes nehmen' : 'Öffnen'} onClick={onTake} />}>
        <span className="erp-lab">{doc.art}{SEP}{doc.name}{SEP}<IdentText text={formatObjectId(doc.object_id)} />
          {settles && <><br />Der Vorschlag ist damit erledigt.</>}</span>
      </Card>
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
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <ObjectSelect<SignerRef> label="Unterschreiben" value={null} find={(q) => api.searchPeople(q, 20)}
        placeholder="Person, oder leer lassen"
        onChange={(id, opt) => {
          if (id && !signers.some((x) => x.object_id === id)) onChange([...signers, { object_id: id, name: opt?.name ?? String(id) }]);
        }} />
      {signers.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {signers.map((x) => (
            <RefChip key={x.object_id} objectId={x.object_id} label={x.name}
              onRemove={() => onChange(signers.filter((y) => y.object_id !== x.object_id))} />
          ))}
        </div>
      )}
    </div>
  );
}

/** Warum die Referenz vorgeschlagen ist. */
function Why({ proposal }: { proposal: DocumentProposal }) {
  return (
    <span style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 13, lineHeight: 1.45,
                   color: 'var(--fg-2)', background: 'var(--warning-bg)', borderRadius: 'var(--r)', padding: '8px 10px' }}>
      <Sparkles size={14} style={{ color: 'var(--warning)', flex: 'none', marginTop: 2 }} aria-hidden />
      <span><b style={{ color: 'var(--fg-1)' }}>Vorschlag{proposal.read ? ' der KI' : ''}.</b> {proposal.why}</span>
    </span>
  );
}

/** **Nachgezählt** (`translating.differences`): steht jede Zahl gleich oft wie im Original? Der Mensch liest es vor der Freigabe. */
function Counted({ differences }: { differences: string[] }) {
  const good = !differences.length;
  return (
    <span style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 13, lineHeight: 1.45, borderRadius: 'var(--r)',
                   padding: '8px 10px', background: good ? 'var(--bg-3)' : 'var(--warning-bg)', color: 'var(--fg-2)' }}>
      {!good && <TriangleAlert size={14} style={{ flex: 'none', marginTop: 2, color: 'var(--warning)' }} aria-hidden />}
      <span>{good ? 'Nachgezählt: Zahlen und Abschnitte stimmen mit dem Original überein. Bitte den Text lesen, dann freigeben.'
        : <><b style={{ color: 'var(--fg-1)' }}>Weicht vom Original ab, bitte prüfen.</b> {differences.join(' ')}</>}</span>
    </span>
  );
}

/** Die drei Quellen – zu Beginn das Einzige, was zu sehen ist: je Quelle eine Kachel. */
function SourceTiles({ onScan, onFile, onCompose }: {
  onScan: () => void; onFile: () => void; onCompose: () => void;
}) {
  const tiles: [string, string, LucideIcon, () => void][] = [
    ['Scannen', 'Kamera, mehrere Seiten', ScanLine, onScan],
    ['Datei', 'PDF, Bild, Excel, Video …', Upload, onFile],
    ['Verfassen', 'im Gespräch mit der KI', PenLine, onCompose],
  ];
  return (
    <TileRow cols="4-4-4">
      {tiles.map(([label, sub, icon, run]) => (
        <button key={label} type="button" className="erp-way" onClick={run}>
          <TileIcon icon={icon} /><b>{label}</b><span className="erp-lab">{sub}</span>
        </button>
      ))}
    </TileRow>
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
          <span className="ix-micro" style={{ position: 'absolute', left: 6, bottom: 4 }}>{i + 1}</span>
        </div>
      ))}
    </div>
  );
}

/**
 * **Derselbe Entwurf über einer anderen Seite** – wenn er aus einem Modul, einer Mail oder
 * der Zeiterfassung kommt. Kein zweites Interface: der Rahmen ist neu, der Inhalt derselbe.
 */
export function DraftSheet({ onCancel, ...draft }: React.ComponentProps<typeof DocumentDraft> & { onCancel: () => void }) {
  // An `body` gehängt: ein Vorfahr mit `transform` (eine Modul-Karte) machte aus «fixed» sonst
  // «in der Karte».
  return <Sheet label="Neues Dokument" onClose={onCancel}><DocumentDraft {...draft} /></Sheet>;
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
      tabIndex={-1} className={host ? 'erp-sheet' : 'erp-sheet is-page'}>
      <PullBar sheet={() => dialog.ref.current} onClose={onClose} />
      <button type="button" className="erp-idbtn erp-sheet-x" onClick={onClose} aria-label="Schliessen"
        data-tip="Schliessen" data-tip-pos="left">
        <X size={16} />
      </button>
      {/* Das Blatt hat sein eigenes ✕ – das des Kopfs schlösse den Datensatz darunter. */}
      <DetailClose.Provider value={null}>{children}</DetailClose.Provider>
    </div>,
    host ?? document.body,
  );
}

/**
 * **Was die KI gerade tut** – oben über Art und Name, damit man es sieht: sie liest (Art und
 * Name füllen sich gleich), sie hat gelesen (nichts zu sagen), oder sie konnte nicht – dann der
 * Grund in einem Satz und dass man selbst tippt.
 */
function ReadState({ reading, proposal, error }: {
  reading: boolean; proposal: DocumentProposal | null; error: string;
}) {
  const box: React.CSSProperties = { display: 'flex', alignItems: 'flex-start', gap: 8, fontSize: 13,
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
