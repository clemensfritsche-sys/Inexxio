'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { Home, Loader2, Plus, ScanLine, Search, X } from 'lucide-react';
import { cn, formatObjectId } from '@/lib/utils';
import { FILTER_TYPES, TYPE_META } from '@/lib/erp-record';
import { CLOSE_TIP, pinnedRows } from '@/lib/feed';
import { typedNumber } from '@/lib/ident';
import { type Row, rowNote, rowTitle } from '@/lib/use-feed-lists';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useErpNav } from '@/components/erp/obj-id';
import { useUnfinished } from '@/lib/assistant';
import { PullRefresh, rowActs, SwipeRow, type RowAct } from '@/components/erp/feed-gestures';
import { IdentText } from '@/components/erp/ident-text';
import { when } from '@/lib/when';
import type { ErpRecordType, Todo, TodoItem } from '@/types';
import { Skeleton } from './skeleton';
import { Now } from './now';
import { SEP } from '@/lib/words';
import { hump } from '@/lib/wave';
import { todoTip } from '@/lib/todo';

/** Was «+» anlegen kann – ein Anlageweg je Sorte (`capture/capture-sheet.CREATE`). */
export type Creatable = 'order' | 'person' | 'company' | 'document' | 'template' | 'article';

/** Wie viele Zeilen auf einmal gerendert werden; der Rest kommt beim Scrollen. */
const CHUNK = 50;

// ─── Feed item ───────────────────────────────────────────────────────────────

/** **Was zu tun ist – EIN roter Punkt**, das einzige Rot der Liste; wie viel es ist, steht im Datensatz (Grund im Hover). */
function TodoDot({ todo }: { todo?: Todo | null }) {
  if (!todo?.count) return null;
  const tip = todoTip(todo.items);
  return <span className="erp-tile-dot" role="img" aria-label={tip} data-tip={tip} />;
}

/** **Eine Zeile steht offen auf Weiss** (U64 «Offen»): das Symbol leise davor, Name, darunter Nummer und nur die Ausnahme.
 *  Kein Kasten, keine Farbe; die gewählte ist hellgrau hinterlegt. */
function Tile({ type, photo, own, title, empty, sub, todo, sel, onClick }: {
  type: ErpRecordType; photo?: string | null;
  /** Eine **unserer** Gesellschaften – das Haus statt des Gebäudes. */
  own?: boolean;
  title: string; empty?: boolean; sub: ReactNode; todo?: Todo | null; sel: boolean; onClick: () => void;
}) {
  const Icon = own ? Home : TYPE_META[type].icon;
  return (
    <button type="button" className="erp-tile" onClick={onClick} aria-current={sel || undefined}
      data-tip={sel ? CLOSE_TIP : undefined}>
      <span className="erp-tile-ic">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {photo ? <img src={photo} alt="" /> : <Icon size={19} strokeWidth={1.75} aria-hidden />}
      </span>
      <span className="erp-tile-text">
        <span className={cn('erp-tile-name', empty && 'is-empty')}>{title}</span>
        <span className="erp-tile-sub">{sub}</span>
      </span>
      <TodoDot todo={todo} />
    </button>
  );
}

function FeedItem({ row, sel, onClick, todo }: {
  row: Row; sel: boolean; onClick: () => void;
  /** Was zu tun ist – der rote Punkt (`lib/todo`). */
  todo?: Todo | null;
}) {
  const title = rowTitle(row);
  const note = rowNote(row);
  return (
    <Tile type={row.type} sel={sel} onClick={onClick} empty={!title} todo={todo}
      title={title ?? (row.type === 'user' ? 'Kein Name' : 'Ohne Bezeichnung')}
      photo={row.type === 'user' ? row.data.photo_url : undefined} own={row.type === 'organization' && !!row.data.is_own}
      sub={<><IdentText text={formatObjectId(row.objectId)} />{note && <span>{note.label}</span>}</>} />
  );
}

// ─── Aufgaben ─────────────────────────────────────────────────────────────────

const isRecordType = (t: string | null | undefined): t is ErpRecordType => !!t && t in TYPE_META;

/** ►► **Die eine Aufgabe zuoberst, wenn ihr Datensatz (noch) nicht in der Liste steht** – Symbol,
 *  Name, Datum; kein Knopf (R78: «Nehmen» steht am Datensatz). Steht er darin, rückt seine eigene Zeile nach oben (keine Kopie). ◄◄ */
function TaskItem({ task, sel, onOpen }: {
  task: TodoItem; sel: boolean; onOpen: (type: ErpRecordType, objectId: number) => void;
}) {
  const type = isRecordType(task.type) ? task.type : null;
  if (!type) return null;
  return (
    <Tile type={type} sel={sel} onClick={() => onOpen(type, task.object_id)} title={task.name || formatObjectId(task.object_id)}
      todo={{ object_id: task.object_id, count: 1, orphan: false, items: [task] }}
      sub={<><IdentText text={formatObjectId(task.object_id)} /><span>{when(task.since)}</span></>} />
  );
}

/** Suche + Scan – die eine Eingabe über der Liste: Lupe, Eingabe und der Scan als Symbol, ohne Kasten. */
function SearchBar({ search, onSearch, onScan }: {
  search: string; onSearch: (q: string) => void; onScan: () => void;
}) {
  return (
    <div className="erp-find">
      <Search size={18} aria-hidden />
      <input value={search} onChange={(e) => onSearch(e.target.value)} placeholder="Suchen…" aria-label="Datensätze suchen"
        enterKeyHint="search" />
      {search && (
        <button type="button" onClick={() => onSearch('')} data-tip="Eingabe löschen" aria-label="Eingabe löschen"><X size={15} /></button>
      )}
      <button type="button" onClick={onScan} data-tip="Datensatz scannen" data-tip-pos="bottom"
        aria-label="Datensatz scannen"><ScanLine size={19} /></button>
    </div>
  );
}

/** Typ-Filter – Wörter in einer Zeile, die zur Seite wischt; das gewählte ist schwarz und fett (die Anzahl im Hover). */
function TypeChips({ typeFilter, onTypeFilter, count }: {
  typeFilter: ErpRecordType | null; onTypeFilter: (t: ErpRecordType | null) => void;
  count: (t: ErpRecordType) => number;
}) {
  const box = useRef<HTMLDivElement>(null);
  // Zur Seite wischen gehört hier den Filtern, nicht der Liste dahinter (`lib/wave` hört an der Fläche selbst).
  useEffect(() => {
    const el = box.current;
    const mine = (e: PointerEvent) => e.stopPropagation();
    el?.addEventListener('pointerdown', mine);
    return () => el?.removeEventListener('pointerdown', mine);
  }, []);
  return (
    <div ref={box} className="erp-chips" role="group" aria-label="Art">
      <button type="button" onClick={() => onTypeFilter(null)} aria-pressed={!typeFilter} aria-label="Alle zeigen">Alle</button>
      {FILTER_TYPES.filter((t) => count(t) || typeFilter === t).map((t) => {
        const active = typeFilter === t;
        const { many } = TYPE_META[t];
        return (
          <button key={t} type="button" onClick={() => onTypeFilter(active ? null : t)} aria-pressed={active}
            aria-label={`Nur ${many} zeigen (${count(t)})`} data-tip={`${many}${SEP}${count(t)}`}>{many}</button>
        );
      })}
    </div>
  );
}

/** Die Wölbung am PC: dieselbe Form wie am Handy (`lib/wave.hump`), hier fest gezeichnet. */
const HUMP = { w: 150, h: 42 };
const HUMP_PATH = hump(HUMP.w, HUMP.h);

/**
 * **«+» = der Assistent** – öffnet das «+» (`capture/capture-sheet.tsx`). Am PC eine kleine rote Wölbung aus dem unteren
 * Rand der Liste (U58), kein Kreis über den Zeilen; am Handy dieselbe Wölbung unten am Bildschirm (`erp/page`,
 * `ui/wave-sheet`). **Die Zahl daran** sind meine offenen Gespräche (`useUnfinished`).
 */
function CaptureButton({ onCapture }: { onCapture: () => void }) {
  const { count } = useUnfinished();
  const tip = count ? `Assistent${SEP}${count} zu tun` : 'Assistent – sagen, was ist, oder neu anlegen';
  return (
    <button type="button" className="erp-hump" onClick={onCapture} data-tip={tip} aria-label={tip}>
      <svg viewBox={`0 0 ${HUMP.w} ${HUMP.h}`} width={HUMP.w} height={HUMP.h} aria-hidden><path d={HUMP_PATH} /></svg>
      <span><Plus size={22} aria-hidden />{count > 0 && <b aria-hidden className="erp-wave-n tabular-nums">{count > 9 ? '9+' : count}</b>}</span>
    </button>
  );
}

/**
 * ►►► **Die Liste des Feeds** – Suche, Typ-Filter, die Zeilen und «+». ◄◄◄ Gerendert wird
 * in Häppchen (`CHUNK`); erreicht man das Ende, kommen die nächsten Zeilen und – wo
 * Dokumente dazugehören – die nächste Seite vom Server (`onMore`).
 */
/** So viele Zeichen braucht die Suche in Nachrichten (`message_search.MIN`). */
const HIT_MIN = 3;

function useMessageHits(q: string, on: boolean) {
  return useQuery({ queryKey: qk.messageHits(q), queryFn: ({ signal }) => api.searchMessages(q, { signal }),
    enabled: on && q.length >= HIT_MIN, meta: { what: 'Suche in Nachrichten' } }).data ?? [];
}

/** ►►► **Was in Nachrichten und Notizen steht** – dieselbe Suche, unter den Datensätzen: der Datensatz und die Stelle.
 *  Ein Klick öffnet ihn an der Nachricht. ◄◄◄ */
function MessageHits({ hits }: { hits: ReturnType<typeof useMessageHits> }) {
  const nav = useErpNav();
  if (!hits.length) return null;
  return (
    <section aria-label="In Nachrichten und Notizen" className="erp-feed-part">
      <h3 className="erp-feed-h">In Nachrichten und Notizen</h3>
      {hits.map((h) => (
        <button key={h.message_id} type="button" className="erp-hit"
          onClick={() => nav?.(h.object_id, `message:${h.message_id}`)}>
          <span className="block truncate text-sm font-semibold text-fg-1">{h.subject || h.snippet}</span>
          {h.subject && <span className="block truncate text-[13px] text-fg-2">{h.snippet}</span>}
          <span className="block truncate text-xs text-fg-4">
            {[isRecordType(h.type) ? TYPE_META[h.type].label : null, h.name || formatObjectId(h.object_id), when(h.at)]
              .filter(Boolean).join(SEP)}</span>
        </button>
      ))}
    </section>
  );
}

/** Keine Zeile: «Keine Treffer» – ist die Suche eine Objektnummer, dazu «<Nr> öffnen» (B14). */
function Empty({ search, typeFilter, onNumber }: {
  search: string; typeFilter: ErpRecordType | null; onNumber: (objectId: number) => void;
}) {
  const nr = typedNumber(search);
  return (
    <div className="p-6 text-center text-sm text-fg-4" style={{ display: 'grid', gap: 8, justifyItems: 'center' }}>
      {search || typeFilter ? 'Keine Treffer' : 'Keine Datensätze'}
      {nr != null && (
        <button type="button" className="text-accent" onClick={() => onNumber(nr)}>
          {formatObjectId(nr)} öffnen
        </button>
      )}
    </div>
  );
}

export function FeedPanel({ search, query, onSearch, typeFilter, onTypeFilter, rows, count, loading, pending, onNumber,
  more, onMore, isSelected, onSelect, todos, me, mine, offered, selected, onOpen, onWrite, staff, narrow, onScan, onCapture }: {
  search: string; onSearch: (q: string) => void;
  /** Die Suche, für die der Server gefragt wird (entprellt). */
  query: string;
  typeFilter: ErpRecordType | null; onTypeFilter: (t: ErpRecordType | null) => void;
  rows: Row[];
  count: (t: ErpRecordType) => number;
  loading: boolean;
  /** Die Suche ist noch unterwegs (entprellt oder beim Server) – dann die graue Form, nie «Keine Treffer». */
  pending: boolean;
  /** Eine getippte Objektnummer öffnen, auch wenn keine Zeile sie zeigt. */
  onNumber: (objectId: number) => void;
  /** Gibt es auf dem Server noch mehr (Dokumente)? */
  more: boolean;
  onMore: () => void;
  isSelected: (row: Row) => boolean;
  onSelect: (row: Row) => void;
  todos: Map<number, Todo>;
  /** Der eigene Datensatz (Nummer) – er steht zuoberst (`lib/feed.pinnedRows`). */
  me: number | null;
  /** Meine Aufgabe und die, die ich nehmen kann – ohne Filter und Suche zuoberst (`services/tasks`). */
  mine: TodoItem | null;
  offered: TodoItem[];
  /** Der offene Datensatz (Nummer) – hebt seine Aufgabe hervor. */
  selected: number | null;
  /** Den Datensatz einer Aufgabe öffnen. */
  onOpen: (type: ErpRecordType, objectId: number) => void;
  /** «Schreiben» an einer Person (Zeile zur Seite). */
  onWrite: (row: Row) => void;
  staff: boolean;
  /** Am Handy: «Jetzt» oben in der Liste; das «+» ist die Wölbung der Seite. */
  narrow: boolean;
  onScan: () => void;
  /** «+» – das Blatt «Erfassen». */
  onCapture: () => void;
}) {
  const client = useQueryClient();
  const scroller = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(CHUNK);
  /** Die Zeile, die gerade zur Seite steht – höchstens eine. */
  const [swiped, setSwiped] = useState<string | null>(null);
  const found = useMessageHits(query, staff && !typeFilter);
  const hits = search.trim() === query ? found : [];   // nie Fundstellen einer früheren Eingabe
  // ►► **«Zu tun» zuoberst** (U56): die eine Aufgabe – meine, sonst die früheste, die ich nehmen kann (Inhaber
  //    06.12.2026) –, darunter was sonst ein rotes Zeichen trägt; nur ohne Filter und Suche. Ein Datensatz, eine Zeile. ◄◄
  const top = !typeFilter && !search ? mine ?? offered[0] ?? null : null;
  const { own, task: topRow, marked, rest: list } = pinnedRows(rows, { me, task: top?.object_id ?? null, filter: typeFilter, search,
    marked: (nr) => !!todos.get(nr)?.count });
  // Wechselt die Suche oder der Filter, beginnt die Liste wieder oben.
  useEffect(() => { setVisible(CHUNK); setSwiped(null); scroller.current?.scrollTo({ top: 0 }); }, [typeFilter, search]);
  const next = useRef(() => {});
  next.current = () => { setVisible((c) => c + CHUNK); if (more) onMore(); };
  // Der Beobachter hängt per Callback-Ref am Ende der Liste (auch wenn es erst nach dem
  // Laden erscheint) und ruft den stets frischen Handler.
  const observer = useRef<IntersectionObserver | null>(null);
  const sentinel = useCallback((node: HTMLDivElement | null) => {
    observer.current?.disconnect();
    if (!node) return;
    observer.current = new IntersectionObserver(
      (entries) => { if (entries[0].isIntersecting) next.current(); }, { threshold: 0.1 });
    observer.current.observe(node);
  }, []);
  const refresh = () => client.refetchQueries({ type: 'active', predicate: (q) => q.queryKey[0] === 'feed' || q.queryKey[0] === 'now' });
  const line = (r: Row) => {
    const acts: RowAct[] = rowActs(r, me, onWrite);
    return (
      <SwipeRow key={r.key} acts={acts} open={swiped === r.key} onOpen={(o) => setSwiped((k) => (o ? r.key : k === r.key ? null : k))}>
        <FeedItem row={r} sel={isSelected(r)} onClick={() => onSelect(r)} todo={r.objectId != null ? todos.get(r.objectId) : null} />
      </SwipeRow>
    );
  };
  const loose = top && isRecordType(top.type) && !topRow && top.object_id !== own?.objectId ? top : null;
  const doing = !!topRow || !!loose || marked.length > 0;

  return (
    <div className="erp-feed">
      <div className="erp-feed-top">
        <SearchBar search={search} onSearch={onSearch} onScan={onScan} />
        <TypeChips typeFilter={typeFilter} onTypeFilter={onTypeFilter} count={count} />
      </div>
      <div ref={scroller} className="erp-feed-list erp-scroll">
        <PullRefresh scroller={scroller} onRefresh={refresh} />
        {loading && <Skeleton tiles={8} label="Datensätze werden geladen" />}
        {!loading && rows.length === 0 && (pending
          ? <Skeleton tiles={4} label="Suche läuft" />
          : !hits.length && <Empty search={search} typeFilter={typeFilter} onNumber={onNumber} />)}
        {own && line(own)}
        {doing && (
          <section aria-label="Zu tun" className="erp-feed-part">
            <h3 className="erp-feed-h">Zu tun</h3>
            {topRow && line(topRow)}
            {loose && <div className="erp-row"><TaskItem task={loose} sel={selected === loose.object_id} onOpen={onOpen} /></div>}
            {marked.map(line)}
          </section>
        )}
        {/* Am Handy stehen meine Aufträge und die Woche unter «Zu tun» und scrollen mit weg (am Computer füllt «Jetzt» den
            leeren Detailbereich; ohne Aufgabe die Haltung) – nur ohne Suche und Filter. */}
        {narrow && !search && !typeFilter && <Now compact />}
        {list.length > 0 && (
          <section aria-label="Alle" className="erp-feed-part">
            {doing && <h3 className="erp-feed-h">Alle</h3>}
            {list.slice(0, visible).map(line)}
          </section>
        )}
        {(visible < list.length || more) && (
          <div ref={sentinel} className="flex items-center justify-center gap-2 p-3.5 text-fg-3 text-xs">
            <Loader2 size={15} className="animate-spin" />
            <span>Weitere werden geladen…</span>
          </div>
        )}
        {!pending && <MessageHits hits={hits} />}
      </div>
      {staff && !narrow && <CaptureButton onCapture={onCapture} />}
    </div>
  );
}
