'use client';

import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Loader2, Plus, ScanLine, Search, X } from 'lucide-react';
import { cn, formatObjectId } from '@/lib/utils';
import { FILTER_TYPES, TYPE_META } from '@/lib/erp-record';
import { CLOSE_TIP, pinnedRows, typedNumber } from '@/lib/feed';
import { type Row, rowStatus, rowTitle } from '@/lib/use-feed-lists';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useErpNav } from '@/components/erp/obj-id';
import { useUnfinished } from '@/lib/assistant';
import { ERP_HEAD_H, RecordIcon } from '@/components/erp/detail-frame';
import { StatusBadge } from '@/components/erp/fields';
import { userInitials } from '@/components/erp/user-detail';
import { when } from '@/lib/when';
import type { ErpRecordType, Todo, TodoItem } from '@/types';
import { Skeleton } from './skeleton';
import { Now } from './now';
import { SEP } from '@/lib/words';

/** Was «+» anlegen kann – ein Anlageweg je Sorte (`capture/capture-sheet.CREATE`). */
export type Creatable = 'order' | 'person' | 'company' | 'document' | 'template' | 'article';

/** Wie viele Zeilen auf einmal gerendert werden; der Rest kommt beim Scrollen. */
const CHUNK = 50;

// ─── Feed item ───────────────────────────────────────────────────────────────

function FeedItem({ row, sel, onClick, todo, after }: {
  row: Row; sel: boolean; onClick: () => void;
  /** Was zu tun ist – das rote Zeichen am Symbol (`lib/todo`). */
  todo?: Todo | null;
  /** Rechts neben der Zeile (die Aufgabe zuoberst: «Nehmen»). */
  after?: React.ReactNode;
}) {
  const title = rowTitle(row);
  const badge = rowStatus(row);
  const item = (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        // Der Feed ist eine Liste zum Überfliegen – die Trennung machen Weissraum und
        // Ausrichtung, nicht Fläche. Eine Zeile geht über die ganze Breite (kein Kasten in der
        // Liste); die gewählte liegt auf dem hellen Ton ihrer Art – derselbe Ton wie ihr Symbol.
        'w-full flex items-center gap-3 px-5 py-3 text-left transition-colors',
        !sel && 'hover:bg-bg-2',
      )}
      style={sel ? { background: TYPE_META[row.type].bg } : undefined}
      aria-current={sel || undefined}
      data-tip={sel ? CLOSE_TIP : undefined}
    >
      {/* **Dieselbe Komponente wie im Detail-Kopf** – Symbol, Farbfamilie, Form und Zeichen
          kommen aus EINER Stelle; nur die Grösse unterscheidet sie. */}
      <RecordIcon
        type={row.type}
        size={28}
        photoUrl={row.type === 'user' ? row.data.photo_url : undefined}
        initials={row.type === 'user' ? userInitials(title ?? '', row.data.email) : undefined}
        own={row.type === 'organization' && !!row.data.is_own}
        todo={todo}
      />
      <div className="min-w-0 flex-1">
        <div className={cn('text-sm font-semibold truncate', title ? 'text-fg-1' : 'text-fg-4 italic')}>
          {title ?? (row.type === 'user' ? 'Kein Name' : 'Ohne Bezeichnung')}
        </div>
        {/* Zweite Zeile: Kennung + Zustand – dieselbe Pille wie im Detail-Kopf. */}
        <div className="flex items-center gap-2.5 mt-1">
          <span className="text-fg-4 tabular-nums" style={{ font: 'var(--mono-sm)' }}>{formatObjectId(row.objectId)}</span>
          {badge && <StatusBadge cfg={badge} size={11} />}
        </div>
      </div>
    </button>
  );
  if (!after) return item;
  return (
    <div className="flex items-center pr-5" style={sel ? { background: TYPE_META[row.type].bg } : undefined}>
      <div className="min-w-0 flex-1">{item}</div>
      {after}
    </div>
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
  return (
    <div className={cn('flex items-center gap-3 px-5 py-2.5', !sel && 'hover:bg-bg-2')}
      style={sel && type ? { background: TYPE_META[type].bg } : undefined}>
      <button type="button" className="min-w-0 flex-1 flex items-center gap-3 text-left"
        onClick={() => { if (type) onOpen(type, task.object_id); }} aria-current={sel || undefined}>
        {type && (
          <RecordIcon type={type} size={28}
            initials={type === 'user' ? userInitials(task.name ?? '', '') : undefined}
            todo={{ object_id: task.object_id, count: 1, orphan: false, items: [task] }} />
        )}
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold truncate text-fg-1">{task.name || formatObjectId(task.object_id)}</div>
          <div className="flex items-center gap-2.5 mt-1 text-fg-4" style={{ font: 'var(--mono-sm)' }}>
            <span className="tabular-nums">{formatObjectId(task.object_id)}</span>
            <span>{when(task.since)}</span>
          </div>
        </div>
      </button>
    </div>
  );
}

/** Suche + Scan – die eine Eingabe über der Liste: eine graue Fläche wie die Felder im Konto,
 *  darin Lupe, Eingabe und der Scan als Symbol (kein Kasten im Kasten). */
function SearchBar({ search, onSearch, onScan }: {
  search: string; onSearch: (q: string) => void; onScan: () => void;
}) {
  return (
    <div className="flex items-center px-5 pt-4 pb-3">
      <div className="flex-1 min-w-0 h-11 flex items-center gap-2.5 rounded-ds-md bg-bg-2 pl-3 pr-1 focus-within:bg-bg-1 focus-within:ring-1 focus-within:ring-fg-1">
        <Search size={17} className="flex-none text-fg-4" aria-hidden />
        <input
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          placeholder="Suchen…"
          aria-label="Datensätze suchen"
          className="flex-1 min-w-0 border-none outline-none bg-transparent text-sm text-fg-1 placeholder:text-fg-4"
        />
        {search && (
          <button type="button" onClick={() => onSearch('')} data-tip="Eingabe löschen" aria-label="Eingabe löschen"
            className="flex-none w-8 h-8 rounded-ds-md flex items-center justify-center text-fg-4 hover:text-fg-1 transition-colors">
            <X size={13} />
          </button>
        )}
        <button type="button" onClick={onScan} data-tip="Datensatz scannen" data-tip-pos="bottom"
          aria-label="Datensatz scannen"
          className="flex-none w-9 h-9 rounded-ds-md flex items-center justify-center text-fg-3 hover:text-fg-1 hover:bg-bg-3 transition-colors">
          <ScanLine size={18} />
        </button>
      </div>
    </div>
  );
}

/** Typ-Filter – nur das Symbol in seiner Art-Farbe; aktiv auf dem hellen Ton mit der Anzahl (das
 *  Wort im Hover). **Eine Zeile, nie zwei**: der Kopf ist genau `ERP_HEAD_H` hoch – eine zweite
 *  Zeile läge über der Liste. */
function TypeChips({ typeFilter, onTypeFilter, count }: {
  typeFilter: ErpRecordType | null; onTypeFilter: (t: ErpRecordType | null) => void;
  count: (t: ErpRecordType) => number;
}) {
  return (
    <div className="flex flex-nowrap items-center gap-0.5 px-4 pb-3 min-h-[52px] overflow-hidden">
      {FILTER_TYPES.filter((t) => count(t)).map((t) => {
        const active = typeFilter === t;
        const meta = TYPE_META[t];
        const Icon = meta.icon;
        return (
          <button
            key={t}
            type="button"
            onClick={() => onTypeFilter(active ? null : t)}
            aria-label={`Nur ${meta.label} zeigen (${count(t)})`}
            aria-pressed={active}
            data-tip={`${meta.label}${SEP}${count(t)}`}
            className={cn(
              'h-10 rounded-ds-md flex flex-none items-center justify-center gap-1.5 transition-colors',
              active ? 'px-2.5' : 'min-w-[38px] hover:bg-bg-2',
            )}
            style={active ? { background: meta.bg, color: meta.fg } : { color: meta.fg }}
          >
            <Icon size={18} />
            {active && <span className="text-[12.5px] font-bold tabular-nums">{count(t)}</span>}
          </button>
        );
      })}
    </div>
  );
}

/**
 * **«+» = der Assistent** – öffnet das «+» (`capture/capture-sheet.tsx`): oben die Eingabe, darunter
 * das Gespräch und die offenen Gespräche, unten neu anlegen. Er schwebt über der Liste (Schatten
 * der schwebenden Ebene); der rote Schatten ist nur der Hover-Akzent des roten Knopfs.
 * **Die Zahl daran** sind meine offenen Gespräche – im ERP und aus Claude – und Aufnahmen, die nicht
 * abgeschrieben werden konnten (`useUnfinished`): im Rot der Aufgaben («zu tun», wie `TodoChip`),
 * mit weissem Rand, damit sie auf dem roten Knopf steht.
 */
function CaptureButton({ onCapture }: { onCapture: () => void }) {
  const unfiled = useUnfinished();
  const tip = unfiled.count
    ? `Assistent${SEP}${unfiled.count} zu tun` : 'Assistent – sagen, was ist, oder neu anlegen';
  return (
    <div className="absolute left-5 bottom-5 z-20">
      <button
        type="button"
        onClick={onCapture}
        data-tip={tip}
        aria-label={tip}
        className="relative w-[54px] h-[54px] rounded-full bg-inexxio hover:bg-inexxio-deep text-fg-on-red shadow-ds-md hover:shadow-ds-red flex items-center justify-center transition-all hover:-translate-y-0.5"
      >
        <Plus size={24} />
        {unfiled.count > 0 && (
          <span aria-hidden className="erp-fab-count tabular-nums">
            {unfiled.count > 9 ? '9+' : unfiled.count}
          </span>
        )}
      </button>
    </div>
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
    <section aria-label="In Nachrichten und Notizen" className="border-t border-border-1 pt-3">
      <h3 className="ix-micro is-quiet" style={{ padding: '0 20px 4px' }}>In Nachrichten und Notizen</h3>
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

export function FeedPanel({ show, search, query, onSearch, typeFilter, onTypeFilter, rows, count, loading, pending, onNumber,
  more, onMore, isSelected, onSelect, todos, me, mine, offered, selected, onOpen, staff, onScan, onCapture }: {
  /** Schmal ist entweder die Liste oder das Detail zu sehen. */
  show: boolean;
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
  staff: boolean;
  onScan: () => void;
  /** «+» – das Blatt «Erfassen». */
  onCapture: () => void;
}) {
  const [visible, setVisible] = useState(CHUNK);
  const found = useMessageHits(query, staff && !typeFilter);
  const hits = search.trim() === query ? found : [];   // nie Fundstellen einer früheren Eingabe
  // ►► **EINE Aufgabe zuoberst** (Inhaber 06.12.2026) – meine, sonst die früheste, die ich nehmen
  //    kann; nur ohne Filter und Suche. Ihr Datensatz rückt mit SEINER Zeile nach oben und steht
  //    darunter nicht noch einmal – ein Datensatz, eine Zeile. ◄◄
  const top = !typeFilter && !search ? mine ?? offered[0] ?? null : null;
  const { own, task: topRow, rest: list } = pinnedRows(rows, { me, task: top?.object_id ?? null, filter: typeFilter, search });
  // Wechselt die Suche oder der Filter, beginnt die Liste wieder oben.
  useEffect(() => { setVisible(CHUNK); }, [typeFilter, search]);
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

  return (
    <div className={cn(
      // Die Anzeige (`flex` · `hidden`) steht nur in der Bedingung – `cn` mischt keine
      // Klassen, zwei widersprüchliche gälten nach ihrer Reihenfolge im CSS.
      'flex-shrink-0 border-r border-border-1 flex-col bg-bg-1 relative',
      'w-full md:w-[300px] lg:w-[336px]',
      show ? 'flex' : 'hidden md:flex',
    )}>
      {/* Der Kopf des Feeds ist genau so hoch wie der Kopf eines Datensatzes (`ERP_HEAD_H`) –
          die Linie darunter läuft ohne Versatz in die Linie unter dem Kopf rechts. */}
      <div className="flex flex-col justify-end border-b border-border-1 flex-none"
        style={{ height: ERP_HEAD_H, boxSizing: 'border-box' }}>
        <SearchBar search={search} onSearch={onSearch} onScan={onScan} />
        <TypeChips typeFilter={typeFilter} onTypeFilter={onTypeFilter} count={count} />
      </div>
      <div className="flex-1 overflow-y-auto min-h-0 pb-24">
        {loading && <Skeleton rows={8} label="Datensätze werden geladen" style={{ padding: 16 }} />}
        {!loading && rows.length === 0 && (pending
          ? <Skeleton rows={4} label="Suche läuft" style={{ padding: 16 }} />
          : !hits.length && <Empty search={search} typeFilter={typeFilter} onNumber={onNumber} />)}
        {own && (
          <div className="border-b border-border-1">
            <FeedItem row={own} sel={isSelected(own)} onClick={() => onSelect(own)}
              todo={own.objectId != null ? todos.get(own.objectId) : null} />
          </div>
        )}
        {/* Am Handy steht «Jetzt» oben in der Liste und scrollt mit weg (am Computer füllt es den
            leeren Detailbereich; ohne Aufgabe die Haltung) – nur ohne Suche und Filter. */}
        {!search && !typeFilter && <div className="md:hidden"><Now compact /></div>}
        {top && top.object_id !== own?.objectId && (
          <div className="border-b border-border-1">
            {topRow ? (
              <FeedItem row={topRow} sel={isSelected(topRow)} onClick={() => onSelect(topRow)}
                todo={todos.get(top.object_id)} />
            ) : <TaskItem task={top} sel={selected === top.object_id} onOpen={onOpen} />}
          </div>
        )}
        {list.slice(0, visible).map((r) => (
          <FeedItem key={r.key} row={r} sel={isSelected(r)} onClick={() => onSelect(r)}
            todo={r.objectId != null ? todos.get(r.objectId) : null} />
        ))}
        {(visible < list.length || more) && (
          <div ref={sentinel} className="flex items-center justify-center gap-2 p-3.5 text-fg-4 text-xs">
            <Loader2 size={15} className="animate-spin" />
            <span>Weitere werden geladen…</span>
          </div>
        )}
        {!pending && <MessageHits hits={hits} />}
      </div>
      {staff && <CaptureButton onCapture={onCapture} />}
    </div>
  );
}
