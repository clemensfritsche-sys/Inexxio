'use client';

/**
 * ►►► **Der Verlauf – EIN Verlauf für jeden Datensatz** (Projektakte «Die lernende Firma» §4.2). ◄◄◄
 *
 * Eine Komponente an jeder Detailansicht (Person, Firma, Auftrag, Artikel, Stück, Dokument …),
 * eine Abfrage (`GET /erp/history/{nummer}`, `services/history`): **das Neueste zuoberst**, je Tag eine
 * Gruppe, und alles hat dieselbe Zeile (`timeline.Entry`: Symbol, was und wer, Stand, Uhrzeit) –
 * **Nachrichten** (Mail, Anruf, intern, Notiz), **Dokumente**, die am Datensatz hängen, und
 * **Änderungen** aus dem Log – je Handlung eine Zeile, technisch: wer, Tabelle, darunter
 * `feld: alt → neu` in Festbreite. Übersetzt sind nur die Tabellennamen (vom Server).
 *
 * **Darüber steht die eine Eingabe** (`communication/composer.tsx`): an der Person mit Mail und Anruf
 * (`communication.tsx`), an jedem anderen Datensatz nur intern (`communication/record-composer.tsx`).
 *
 * **Gefiltert wird am Server** (`HistoryFilter`: Alles, Nachrichten, Dokumente, Änderungen) – geblättert
 * wird nur durch, was gezeigt wird. Der Abgleich des Postfachs (alle fünf Minuten eine Zeile) steht nie da.
 *
 * **Er bleibt kurz**: die fünf jüngsten stehen da, dazu Geplantes und **alles, was auf eine Antwort wartet, egal wie alt**
 * (`history-shown.shownKeys`, U97). «Ältere zeigen» öffnet den Rest und lädt weiter. Was geladen ist, steht im Baum – ein
 * Sprung zu einer Nachricht öffnet es selbst (`lib/jump.UNFOLD`).
 */

import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { FileText, History as HistoryIcon, PenLine, Zap } from 'lucide-react';
import { api } from '@/lib/api';
import { shownKeys, waitsFurther } from '@/lib/history-shown';
import { UNFOLD, onSought, sought } from '@/lib/jump';
import { qk } from '@/lib/queries';
import { useTodoAt } from '@/lib/todo';
import { formatWhen, whenDay, whenTime, whenTitle } from '@/lib/when';
import { ObjId } from '@/components/erp/obj-id';
import { IdentText } from '@/components/erp/ident-text';
import type { ChangeBlock, HistoryEntry, Message } from '@/types';
import { Entry, MessageRow, SendingRow, type Sending } from '@/components/erp/communication/timeline';
import { RecordComposer } from '@/components/erp/communication/record-composer';
import { Card } from '@/components/erp/detail-frame';
import { MoreButton } from '@/components/erp/fields';
import { Skeleton } from './skeleton';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { SEP } from '@/lib/words';

/** Was gezeigt wird – `null` ist alles. Vorgabe sind die Nachrichten: um sie geht es fast immer. */
export type HistoryKind = 'message' | 'document' | 'change';
const FILTERS: { kind: HistoryKind | null; word: string; none: string }[] = [
  { kind: 'message', word: 'Nachrichten', none: 'Noch keine Nachricht oder Notiz.' },
  { kind: 'document', word: 'Dokumente', none: 'Noch kein Dokument.' },
  { kind: 'change', word: 'Änderungen', none: 'Noch keine Änderung.' },
  { kind: null, word: 'Alles', none: 'Noch nichts im Verlauf.' },
];

/** Die Seiten des Verlaufs – eine Query je Nummer und Filter (die Eingabe der Person liest daraus die Nachrichten). */
export function useHistory(objectId: number, kind: HistoryKind | null = null, enabled = true) {
  return useInfiniteQuery({
    queryKey: qk.history(objectId, kind), enabled,
    queryFn: ({ pageParam, signal }) => api.history(objectId, pageParam, kind, { signal }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.before ?? undefined,
    meta: { what: 'Verlauf' },
  });
}

/** Alle geladenen Einträge, die neuesten zuerst – **jeder einmal**: überlappen zwei Seiten
 *  (Neues kam beim Nachladen dazu), zählt die erste Fundstelle. */
export function entriesOf(pages: { entries?: HistoryEntry[] | null }[]): HistoryEntry[] {
  const seen = new Set<string>();
  return pages.flatMap((p) => p.entries ?? []).filter((e) => !seen.has(e.key) && !!seen.add(e.key));
}

/** Die geladenen Nachrichten – chronologisch (die Eingabe liest daraus Offenes und Anliegen). */
export function loadedMessages(entries: HistoryEntry[]): Message[] {
  return entries.filter((e) => e.message).map((e) => e.message as Message).reverse();
}

/** Wer gehandelt hat – die Person beim Namen, sonst die Art (System, von aussen, KI). */
function actorOf(c: ChangeBlock): string {
  const name = c.actor_name ?? (c.actor_id != null ? String(c.actor_id) : null);
  if (c.actor_kind === 'ai') return name ? `KI für ${name}` : 'KI';
  if (c.actor_kind === 'system') return 'System';
  if (c.actor_kind === 'external') return 'Von aussen';
  return name ?? 'Unbekannt';
}

const NIL = '∅';
/** So viele Zeilen einer Änderung stehen da – der Rest auf einen Klick. */
const FEW = 3;

/** ►►► **Eine Handlung** – was (Tabelle oder Ereignis) und wer, darunter je Zeile `feld: alt → neu` (neu angelegt:
 *  `feld: neu`, gelöscht: `feld: alt`). Ein Ereignis steht mit seinem Namen und seinen einfachen Angaben da. ◄◄◄ */
function ChangeRow({ c, at }: { c: ChangeBlock; at: string }) {
  const [open, setOpen] = useState(false);
  const words = [...new Set(c.rows.map((r) => r.word ?? r.table ?? r.event ?? ''))].filter(Boolean);
  const lines: ReactNode[] = c.rows.flatMap((r) => [
    ...(c.rows.length > 1 ? [<span key="h" style={{ color: 'var(--fg-3)' }}>
      {r.event ?? `${r.word ?? r.table}${SEP}${r.action}`}{r.row && !r.event ? ` #${r.row}` : ''}</span>] : []),
    ...(r.event ? Object.entries(r.payload ?? {}).map(([k, v]) => <>{k}: {v}</>)
      : (r.changes ?? []).map((ch) => <>{ch.field}: {r.action === 'insert' ? ch.new ?? NIL
        : r.action === 'delete' && ch.new == null ? ch.old ?? NIL : <><s>{ch.old ?? NIL}</s> → {ch.new ?? NIL}</>}</>)),
  ]);
  const shown = open || lines.length <= FEW + 1 ? lines : lines.slice(0, FEW);
  return (
    <Entry icon={c.rows.every((r) => r.event) ? Zap : PenLine} tone="change" title={words.join(', ') || 'Änderung'}
      who={actorOf(c)} tip={`Quelle: ${c.source}`} time={whenTime(at)} timeTip={whenTitle(at)}>
      {lines.length > 0 && (
        <div className="erp-ev-diff">
          {shown.map((l, i) => <div key={i}>{l}</div>)}
          {shown.length < lines.length && (
            <button type="button" className="erp-linkbtn" onClick={() => setOpen(true)}>{lines.length - shown.length} weitere</button>)}
        </div>
      )}
    </Entry>
  );
}

/** Ein Dokument, das an diesem Datensatz hängt – Name, Art, Nummer. */
function DocumentRow({ e }: { e: HistoryEntry }) {
  const d = e.document!;
  return (
    <Entry icon={FileText} tone="document" title={d.name} who={d.deleted ? `${d.art}, gelöscht` : d.art} faded={d.deleted}
      right={<ObjId value={d.object_id} />} time={whenTime(e.at)} timeTip={whenTitle(e.at)} />
  );
}

/** Die Filter des Verlaufs – rechts im Kopf des Abschnitts. */
function HistoryFilter({ kind, onChange }: { kind: HistoryKind | null; onChange: (k: HistoryKind | null) => void }) {
  return (
    <div className="erp-fil" role="group" aria-label="Was der Verlauf zeigt">
      {FILTERS.map((f) => (
        <button key={f.word} type="button" aria-pressed={f.kind === kind} onClick={() => onChange(f.kind)}>{f.word}</button>
      ))}
    </div>
  );
}

/** Die zugeklappte Zeile sagt, was zuletzt geschah – «Lackfarbe | vor 2 Tagen». */
export function lastLine(entries: HistoryEntry[]): string {
  const e = entries.find((x) => (x.message && !x.message.planned) || x.document) ?? entries.find((x) => x.change);
  if (!e) return 'Noch nichts';
  const what = e.change ? 'Geändert' : e.document ? e.document.name
    : e.message?.topic || e.message?.body.trim().split('\n')[0] || 'Nachricht';
  return `${what}${SEP}${formatWhen(e.at).text}`;
}

/** ►►► **Der Abschnitt «Verlauf»** – an jedem Datensatz derselbe: Titel und Filter, die Eingabe, der Verlauf.
 *  Person und Firma setzen ihre Kommunikation ein (`children`). ◄◄◄ */
export function HistoryCard({ objectId, name = '', children }: { objectId: number; name?: string; children?: (kind: HistoryKind | null) => ReactNode }) {
  const [kind, setKind] = useState<HistoryKind | null>('message');
  const [sending, setSending] = useState<Sending | null>(null);
  const { data } = useHistory(objectId);
  // Eine Nachricht aus der Suche: zwischen vielen Änderungen läge sie Seiten tief.
  const want = useSyncExternalStore(onSought, sought, () => null);
  useEffect(() => { if (want?.startsWith('message:')) setKind('message'); }, [want]);
  return (
    <Card title="Verlauf" icon={HistoryIcon} jump wide todo={{ part: 'kommunikation', objectId }} right={<HistoryFilter kind={kind} onChange={setKind} />}
      fold={{ line: data ? <IdentText text={lastLine(entriesOf(data.pages))} /> : 'Nachrichten, Dokumente, Änderungen', parts: ['kommunikation'] }}>
      {children ? children(kind) : <>
        <RecordComposer objectId={objectId} name={name || String(objectId)} onSending={setSending} />
        <History objectId={objectId} kind={kind} sending={sending} />
      </>}
    </Card>
  );
}

const dayOf = (e: HistoryEntry) => (e.message?.planned ? 'Geplant' : whenDay(e.at));

/** Ein Eintrag mit seiner Adresse (`data-entry`); ein verborgener öffnet auf den Sprung zu ihm. */
function Slot({ id, hidden, onUnfold, children }: { id: string; hidden: boolean; onUnfold: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const tell = useRef(onUnfold);
  tell.current = onUnfold;
  useEffect(() => {
    const el = ref.current;
    if (!el || !hidden) return undefined;
    const unfold = () => tell.current();
    el.addEventListener(UNFOLD, unfold);
    return () => el.removeEventListener(UNFOLD, unfold);
  }, [hidden]);
  return <div ref={ref} data-entry={id} data-fold={hidden ? 'closed' : undefined} hidden={hidden}>{children}</div>;
}

/** Die Einträge je Tag; ein Tag, von dem nichts dasteht, steht auch nicht da. */
function Days({ entries, shown, onUnfold, row }: {
  entries: HistoryEntry[]; shown: ReadonlySet<string> | null; onUnfold: () => void; row: (e: HistoryEntry) => ReactNode;
}) {
  const days: { label: string; of: HistoryEntry[] }[] = [];
  for (const e of entries) {
    const label = dayOf(e);
    if (days[days.length - 1]?.label === label) days[days.length - 1].of.push(e); else days.push({ label, of: [e] });
  }
  const off = (e: HistoryEntry) => !!shown && !shown.has(e.key);
  return days.map((d) => (
    <div key={d.of[0].key} className="erp-evs" hidden={d.of.every(off)}>
      <div className="erp-day">{d.label}</div>
      {d.of.map((e) => <Slot key={e.key} id={e.key} hidden={off(e)} onUnfold={onUnfold}>{row(e)}</Slot>)}
    </div>
  ));
}

export function History({ objectId, mirror = true, onReply, onDone, sending, kind = null }: {
  objectId: number;
  kind?: HistoryKind | null;
  /** Nur lesend (jeder Datensatz ausser der Person): kein offen, kein überfällig. */
  mirror?: boolean;
  onReply?: (m: Message) => void; onDone?: (m: Message) => void;
  /** Die Mail, die gerade drei Sekunden wartet – sie steht schon zuoberst im Verlauf. */
  sending?: Sending | null;
}) {
  const q = useHistory(objectId, kind);
  const [all, setAll] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  const entries = q.data ? entriesOf(q.data.pages) : [];
  // Eine gesuchte Nachricht, die noch auf keiner geladenen Seite steht: weiter zurück, bis sie da ist.
  const want = useSyncExternalStore(onSought, sought, () => null);
  const { hasNextPage, isFetching, fetchNextPage } = q;
  const missing = !!want?.startsWith('message:') && kind === 'message' && !entries.some((e) => e.message && `message:${e.message.id}` === want);
  // Wartet eine ältere Nachricht auf Antwort, als geladen ist: weiter zurück, bis sie dasteht.
  const waiting = useTodoAt('kommunikation', objectId);
  const further = missing || (!mirror && (kind === 'message' || kind === null) && waitsFurther(entries, waiting));
  useEffect(() => { if (further && hasNextPage && !isFetching) void fetchNextPage(); }, [further, hasNextPage, isFetching, fetchNextPage]);
  const row = (e: HistoryEntry) => (e.message
    ? <MessageRow m={e.message} at={objectId} mirror={mirror} onReply={onReply} onDone={onDone} />
    : e.document ? <DocumentRow e={e} /> : e.change ? <ChangeRow c={e.change} at={e.at} /> : null);
  const shown = all ? null : shownKeys(entries, !mirror);
  return (
    <div className="erp-hist">
      {sending && <SendingRow s={sending} />}
      {!q.data ? (q.error ? <ErrorText msg={q.error.message || 'Konnte nicht geladen werden.'} /> : <Skeleton rows={3} label="Verlauf wird geladen" />) : <>
        {!entries.length && !sending && <Quiet>{FILTERS.find((f) => f.kind === kind)?.none}</Quiet>}
        <div ref={list} tabIndex={-1} style={{ outline: 'none' }}>
          <Days entries={entries} shown={shown} onUnfold={() => setAll(true)} row={row} />
        </div>
        {shown && (shown.size < entries.length || q.hasNextPage)
          ? <button type="button" className="erp-actbtn erp-actbtn-neutral erp-ev-more" onClick={() => { setAll(true); list.current?.focus({ preventScroll: true }); }}>Ältere zeigen</button>
          : q.hasNextPage && <MoreButton noun="Ältere" busy={q.isFetchingNextPage} onMore={() => void q.fetchNextPage()} />}
      </>}
    </div>
  );
}
