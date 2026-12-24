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
 * **Darüber steht die Eingabe**: an der Person die volle (`communication.tsx`), an jedem anderen
 * Datensatz EINE Zeile für eine Notiz (`note-line.tsx`), dann meine offenen Vorschläge (`pinned.tsx`).
 *
 * **Gefiltert wird am Server** (`HistoryFilter`: Alles, Nachrichten, Dokumente, Änderungen) – geblättert
 * wird nur durch, was gezeigt wird. Der Abgleich des Postfachs (alle fünf Minuten eine Zeile) steht nie da.
 *
 * **Er bleibt kurz**: die zehn jüngsten stehen da, «Ältere zeigen» öffnet den Rest und lädt weiter. Was geladen
 * ist, steht im Baum – ein Sprung zu einer Nachricht öffnet es selbst (`detail-frame.useFold`, `lib/jump`).
 */

import { useEffect, useState, useSyncExternalStore, type ReactNode } from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { FileText, History as HistoryIcon, PenLine, Zap } from 'lucide-react';
import { api } from '@/lib/api';
import { onSought, sought } from '@/lib/jump';
import { qk } from '@/lib/queries';
import { formatWhen, whenDay, whenTime, whenTitle } from '@/lib/when';
import { ObjId } from '@/components/erp/obj-id';
import { IdentText } from '@/components/erp/ident-text';
import type { ChangeBlock, HistoryEntry, Message } from '@/types';
import { Entry, MessageRow, SendingRow, type Sending } from '@/components/erp/communication/timeline';
import { Pinned } from '@/components/erp/pinned';
import { NoteLine } from '@/components/erp/note-line';
import { Card, useFold } from '@/components/erp/detail-frame';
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

/** ►►► **Der Abschnitt «Verlauf»** – an jedem Datensatz derselbe: Titel und Filter, die Zeile für eine Notiz, der Verlauf.
 *  Person und Firma setzen ihre Kommunikation ein (`children`). ◄◄◄ */
export function HistoryCard({ objectId, children }: { objectId: number; children?: (kind: HistoryKind | null) => ReactNode }) {
  const [kind, setKind] = useState<HistoryKind | null>('message');
  const { data } = useHistory(objectId);
  // Eine Nachricht aus der Suche: zwischen vielen Änderungen läge sie Seiten tief.
  const want = useSyncExternalStore(onSought, sought, () => null);
  useEffect(() => { if (want?.startsWith('message:')) setKind('message'); }, [want]);
  return (
    <Card title="Verlauf" icon={HistoryIcon} jump wide right={<HistoryFilter kind={kind} onChange={setKind} />}
      fold={{ line: data ? <IdentText text={lastLine(entriesOf(data.pages))} /> : 'Nachrichten, Dokumente, Änderungen', parts: ['handgriffe'] }}>
      {children ? children(kind) : <><NoteLine objectId={objectId} /><History objectId={objectId} kind={kind} /></>}
    </Card>
  );
}

/** So viele Einträge stehen von Anfang an da. */
const FIRST = 10;

const dayOf = (e: HistoryEntry) => (e.message?.planned ? 'Geplant' : whenDay(e.at));

/** Die Einträge je Tag – `after` ist der Tag, der darüber schon steht. */
function Days({ entries, after, row }: { entries: HistoryEntry[]; after?: string; row: (e: HistoryEntry) => ReactNode }) {
  const days: { label: string; of: HistoryEntry[] }[] = [];
  for (const e of entries) {
    const label = dayOf(e);
    if (days[days.length - 1]?.label === label) days[days.length - 1].of.push(e); else days.push({ label, of: [e] });
  }
  return days.map((d, i) => (
    <div key={d.of[0].key} className="erp-evs">
      {(i > 0 || d.label !== after) && <div className="erp-day">{d.label}</div>}
      {/* Die Adresse des Eintrags (`data-entry`). */}
      {d.of.map((e) => <div key={e.key} data-entry={e.key}>{row(e)}</div>)}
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
  const rest = useFold<HTMLDivElement>(false);
  const entries = q.data ? entriesOf(q.data.pages) : [];
  // Eine gesuchte Nachricht, die noch auf keiner geladenen Seite steht: weiter zurück, bis sie da ist.
  const want = useSyncExternalStore(onSought, sought, () => null);
  const { hasNextPage, isFetching, fetchNextPage } = q;
  const missing = !!want?.startsWith('message:') && kind === 'message' && !entries.some((e) => e.message && `message:${e.message.id}` === want);
  useEffect(() => { if (missing && hasNextPage && !isFetching) void fetchNextPage(); }, [missing, hasNextPage, isFetching, fetchNextPage]);
  const row = (e: HistoryEntry) => (e.message
    ? <MessageRow m={e.message} at={objectId} mirror={mirror} onReply={onReply} onDone={onDone} />
    : e.document ? <DocumentRow e={e} /> : e.change ? <ChangeRow c={e.change} at={e.at} /> : null);
  const first = entries.slice(0, FIRST);
  const older = entries.slice(FIRST);
  return (
    <div className="erp-hist">
      <Pinned objectId={objectId} />
      {sending && <SendingRow s={sending} />}
      {!q.data ? (q.error ? <ErrorText msg={q.error.message || 'Konnte nicht geladen werden.'} /> : <Skeleton rows={3} label="Verlauf wird geladen" />) : <>
        {!entries.length && !sending && <Quiet>{FILTERS.find((f) => f.kind === kind)?.none}</Quiet>}
        <Days entries={first} row={row} />
        <div ref={rest.ref} data-fold={rest.open ? 'open' : 'closed'} hidden={!rest.open} tabIndex={-1} style={{ outline: 'none' }}>
          <Days entries={older} after={first.length ? dayOf(first[first.length - 1]) : undefined} row={row} />
        </div>
        {!rest.open && (older.length > 0 || q.hasNextPage)
          ? <button type="button" className="erp-actbtn erp-actbtn-neutral erp-ev-more" onClick={() => { rest.toggle(); requestAnimationFrame(() => rest.ref.current?.focus({ preventScroll: true })); }}>Ältere zeigen</button>
          : q.hasNextPage && <MoreButton noun="Ältere" busy={q.isFetchingNextPage} onMore={() => void q.fetchNextPage()} />}
      </>}
    </div>
  );
}
