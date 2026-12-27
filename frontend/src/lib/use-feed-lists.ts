'use client';

import { useEffect, useState } from 'react';
import { type InfiniteData, useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { FEED_PAGE, TASKS_WAIT_MS, feedKey, nextOffset } from '@/lib/feed';
import { TYPE_META } from '@/lib/erp-record';
import { orderName, organizationName, pieceName, userName } from '@/lib/record-name';
import { articleStatus, documentStatus, isAdmin, isStaff, orderStatus, organizationStatus, pieceStatus, templateStatus, userStatus } from '@/lib/record-status';
import { userDisplayName } from '@/lib/utils';
import type { ScanCandidate } from '@/lib/scan';
import type { StatusCfg } from '@/lib/status-tone';
import type { Article, CompanySettings, DocumentSummary, ErpRecordType, Order, PieceListed, Tasks, Todo, TodoItem, Template, UserProfile } from '@/types';
import { SEP } from '@/lib/words';
import { identMatch, phoneMatch } from '@/lib/ident';

/**
 * ►►► **Die Listen des ERP-Feeds – als Queries, zusammengeführt zu EINER Zeilenfolge.** ◄◄◄
 *
 * Jede Liste ist eine Query (`lib/feed.ts`, `lib/use-feed.ts`): EINE Datenquelle je Liste,
 * nachgeladen nur, was ein Schreibvorgang betrifft, und beim Zurückkommen nach einer Pause.
 * Ein Fehler meldet sich über `meta.what` (`lib/notice`). Name, Zustand und Suchtext einer
 * Zeile kommen aus den EINEN Ableitungen (`lib/record-name`, `lib/record-status`).
 */

/** Die Aufgaben, die ich sehe, je Datensatz (die Zahl am Symbol) – dazu meine und die, die ich
 *  nehmen kann (die Liste zuoberst im Feed, in der Reihenfolge des Servers: früheste zuerst). */
function todoByObject(t: Tasks): { marks: Map<number, Todo>; mine: TodoItem | null; offered: TodoItem[] } {
  const marks = new Map<number, Todo>();
  for (const i of t.visible) {
    const row = marks.get(i.object_id) ?? { object_id: i.object_id, count: 0, orphan: true, items: [] };
    row.items.push(i);
    row.count += 1;
    row.orphan = row.orphan && !!i.orphan && !i.mine;
    marks.set(i.object_id, row);
  }
  return { marks, mine: t.mine ?? null, offered: t.visible.filter((i) => i.offered) };
}

/**
 * **Die Listen, die der Server blättert und durchsucht** – ein Weg für alle (Suche, `limit`,
 * `offset`, `lib/feed.nextOffset`): Dokumente, Vorlagen, Aufträge, Artikel, Stücke. Ihre Zeilen gehören zu
 * genau einer Suche; der Feed filtert sie nicht noch einmal im Browser.
 */
const PAGED = ['document', 'template', 'order', 'article', 'piece'] as const;
type Paged = (typeof PAGED)[number];
const NO_TASKS: TodoItem[] = [];

export const isPaged = (t: ErpRecordType): t is Paged => (PAGED as readonly string[]).includes(t);

/** Eine Seite kann sich mit der nächsten überschneiden, wenn dazwischen etwas dazukam. */
function rowsOf<T extends { object_id: number | null }>(data: InfiniteData<T[]> | undefined): T[] {
  const seen = new Set<number | null>();
  return (data?.pages.flat() ?? []).filter((r) => (seen.has(r.object_id) ? false : (seen.add(r.object_id), true)));
}

/** Eine Liste des Feeds, seitenweise und auf dem Server durchsucht. */
function usePaged<T>(list: 'documents' | 'templates' | 'orders' | 'articles' | 'pieces', query: string,
  fetch: (offset: number, req: { signal: AbortSignal }) => Promise<T[]>, what: string, enabled = true) {
  return useInfiniteQuery({
    queryKey: [...feedKey(list), query],
    queryFn: ({ pageParam, signal }) => fetch(pageParam, { signal }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    enabled,
    meta: { what },
  });
}

export type Row =
  | { type: 'user'; key: string; objectId: number | null; data: UserProfile }
  | { type: 'organization'; key: string; objectId: number | null; data: CompanySettings }
  | { type: 'document'; key: string; objectId: number | null; data: DocumentSummary }
  | { type: 'template'; key: string; objectId: number | null; data: Template }
  | { type: 'order'; key: string; objectId: number | null; data: Order }
  | { type: 'article'; key: string; objectId: number | null; data: Article }
  | { type: 'piece'; key: string; objectId: number | null; data: PieceListed };

// Der Name eines Datensatzes kommt aus der EINEN Ableitung (`lib/record-name`) – nie steht
// hier der Typ (den sagt das Symbol). `null` = noch ohne Namen.
export function rowTitle(row: Row): string | null {
  if (row.type === 'user') return userName(row.data);
  if (row.type === 'organization') return organizationName(row.data);
  if (row.type === 'template') return row.data.name;
  if (row.type === 'article') return row.data.name;
  if (row.type === 'piece') return pieceName(row.data.name);
  if (row.type === 'order') return orderName(row.data);
  return `${row.data.art}${SEP}${row.data.name}`;
}

// Der Zustand kommt aus der EINEN Ableitung (`lib/record-status`) – genau wie der Name.
// Hier wird nur verteilt, nie gebaut: sonst läuft der Feed vom Detail weg.
export function rowStatus(row: Row): StatusCfg | null {
  if (row.type === 'user') return userStatus(row.data);
  if (row.type === 'organization') return organizationStatus(row.data);
  if (row.type === 'template') return templateStatus(row.data);
  if (row.type === 'article') return articleStatus(row.data);
  if (row.type === 'order') return orderStatus(row.data);
  if (row.type === 'piece') return pieceStatus(row.data.state) ?? null;
  return documentStatus(row.data);
}

/** **In der Liste steht nur die Ausnahme** (U67): «Freigegeben» und die Rolle sind der Normalfall – sie stehen im Datensatz. */
export function rowNote(row: Row): StatusCfg | null {
  if (row.type === 'user') return null;
  if (row.type === 'organization' && row.data.is_active !== false) return null;
  if (row.type === 'document' && row.data.status === 'freigegeben') return null;
  if (row.type === 'piece' && row.data.state === 'free') return null;
  return rowStatus(row);
}

// Gesucht wird über Name + Typ-Wort + Objektnummer: «dokument» bleibt als Suchwort nützlich,
// obwohl es nicht mehr als Bezeichnung angezeigt wird.
function rowSearchText(row: Row): string {
  const parts = [rowTitle(row) ?? '', TYPE_META[row.type].label, String(row.objectId ?? '')];
  // Eine Person findet man auch über Firma und Ort, wie auf dem Server (`people.matching`).
  if (row.type === 'user') parts.push(row.data.email ?? '', row.data.company?.legal_name ?? '', ...(row.data.addresses ?? []).map((a) => a.city ?? ''));
  return parts.join(' ').toLowerCase();
}

/**
 * **Die EINE Suchregel des Feeds.** Sie gilt für die Liste **und** für die Vorschläge im
 * Scanner – derselbe Aufruf, sonst fände die eine Suche etwas, das die andere nicht kennt.
 * Eine Nummer findet sie mit und ohne Abstände, eine Person auch über ihr Telefon (`lib/ident`).
 */
export function feedMatch(row: Row, needle: string): boolean {
  return identMatch(rowSearchText(row), needle) || (row.type === 'user' && phoneMatch(row.data.phone, needle));
}

/** Ein Datensatz als Scanner-Vorschlag: Nummer + «Typ · Name». */
export function toCandidate(row: Row): ScanCandidate {
  const label = TYPE_META[row.type].label;
  const title = rowTitle(row);
  return { objectId: row.objectId as number, label: title ? `${label}${SEP}${title}` : label };
}

/** Alle Zeilen, höchste Objektnummer zuerst (Zeilen ohne Nummer stabil ans Ende). */
function toRows(l: {
  companies: CompanySettings[]; users: UserProfile[]; documents: DocumentSummary[];
  templates: Template[]; orders: Order[]; articles: Article[]; pieces: PieceListed[];
}): Row[] {
  return [
    // Jede **Firma** ist ein nummerierter ERP-Datensatz – eigene wie fremde.
    ...l.companies.map((s): Row => ({
      type: 'organization', key: `org${s.object_id}`, objectId: s.object_id ?? null, data: s,
    })),
    ...l.users.map((u): Row => ({ type: 'user', key: `u${u.id}`, objectId: u.object_id, data: u })),
    ...l.documents.map((d): Row => ({ type: 'document', key: `d${d.object_id}`, objectId: d.object_id, data: d })),
    ...l.templates.map((t): Row => ({ type: 'template', key: `t${t.object_id}`, objectId: t.object_id, data: t })),
    ...l.articles.map((a): Row => ({ type: 'article', key: `a${a.object_id}`, objectId: a.object_id, data: a })),
    ...l.pieces.map((p): Row => ({ type: 'piece', key: `p${p.object_id}`, objectId: p.object_id, data: p })),
    ...l.orders.map((o): Row => ({ type: 'order', key: `o${o.object_id}`, objectId: o.object_id, data: o })),
  ].sort((x, y) => (y.objectId ?? 0) - (x.objectId ?? 0));
}

/** Warten die Zeilen noch auf die erste Antwort der Aufgaben? Ab den Zeilen gezählt, höchstens {@link TASKS_WAIT_MS}. */
function useTasksWait(rowsThere: boolean, tasksPending: boolean): boolean {
  const [over, setOver] = useState(false);
  const counting = rowsThere && tasksPending;
  useEffect(() => {
    if (!counting) return;
    const t = setTimeout(() => setOver(true), TASKS_WAIT_MS);
    return () => clearTimeout(t);
  }, [counting]);
  return tasksPending && !over;
}

/**
 * Die Listen für die Suche `query` (Dokumente, Vorlagen, Aufträge, Artikel und Stücke sucht und blättert der Server).
 * **Stücke** nur, wo jemand sie meint – im Filter `filter` oder in der Suche, nie unter «Alle». Firmen, Dokumente und «zu tun» fragen erst, wenn die Rolle feststeht
 * (Personal-Endpunkte).
 */
export function useFeedLists(query: string, filter: ErpRecordType | null) {
  const profile = useQuery({ queryKey: ['me'], queryFn: () => api.getMe(), staleTime: Infinity, meta: { what: 'Profil' } }).data;
  // Ins ERP kommt ohnehin nur Personal (`AuthGate staffOnly`) – `staff` sagt, dass die
  // Antwort da ist.
  const staff = !!profile && isStaff(profile.role);
  const users = useQuery({ queryKey: feedKey('people'), queryFn: () => api.getErpRecords(), meta: { what: 'Personen' } });
  const companies = useQuery({
    queryKey: feedKey('companies'), queryFn: () => api.getCompanies(), enabled: staff, meta: { what: 'Firmen' },
  });
  const todo = useQuery({
    queryKey: feedKey('todo'), queryFn: () => api.tasks(), enabled: staff, meta: { what: 'Aufgaben' },
    select: todoByObject,
  });
  const tasksPending = useTasksWait(!users.isPending, todo.isPending);
  const paged = {
    document: usePaged('documents', query, (at, req) => api.getDocuments(query, FEED_PAGE, at, req), 'Dokumente', staff),
    template: usePaged('templates', query, (offset, req) => api.templates(query, { limit: FEED_PAGE, offset }, req), 'Vorlagen', staff),
    order: usePaged('orders', query, (offset, req) => api.orders(query, { limit: FEED_PAGE, offset }, req), 'Aufträge', staff),
    article: usePaged('articles', query, (offset, req) => api.articles(query, { limit: FEED_PAGE, offset }, req), 'Artikel', staff),
    piece: usePaged('pieces', query, (offset, req) => api.pieces(query, { limit: FEED_PAGE, offset }, req), 'Stücke',
      staff && (filter === 'piece' || !!query)),
  };
  /** Die geblätterten Listen, die der Feed gerade zeigt (`null` = alle, ohne Stücke – die haben ihren Block). */
  const shown = (t: ErpRecordType | null) => PAGED.filter((k) => (t === null ? k !== 'piece' : t === k)).map((k) => paged[k]);

  return {
    profile, staff, isAdmin: isAdmin(profile?.role),
    // **Kommunikation**: wer gerade arbeitet.
    me: profile?.object_id ? { object_id: profile.object_id, name: userDisplayName(profile) } : null,
    rows: toRows({
      companies: companies.data ?? [], users: users.data ?? [], documents: rowsOf(paged.document.data),
      templates: rowsOf(paged.template.data), orders: rowsOf(paged.order.data), articles: rowsOf(paged.article.data),
      pieces: rowsOf(paged.piece.data),
    }),
    todos: todo.data?.marks ?? new Map<number, Todo>(),
    /** **Meine Aufgabe** und **die, die ich nehmen kann** – ohne Filter zuoberst im Feed. */
    mine: todo.data?.mine ?? null,
    offered: todo.data?.offered ?? NO_TASKS,
    // Die Shell erscheint sofort; «Laden…» steht nur, bis die Kern-Listen geantwortet haben.
    loading: users.isPending,
    /** «Zu tun» steht zuoberst: ohne Filter wartet der Feed kurz darauf, sonst rutschen die Zeilen nach unten. */
    tasksPending,
    /** Fragt eine durchsuchte Liste den Server noch für diese Suche? (B14: dann kein «Keine Treffer».) */
    searching: PAGED.map((k) => paged[k]).some((q) => q.isLoading),
    /** Lädt der gewählte Filter seine erste Seite? (Auch dann kein «Keine Treffer».) */
    opening: filter !== null && shown(filter).some((q) => q.isLoading),
    /** Hat eine gezeigte Liste noch eine Seite? */
    hasMore: (t: ErpRecordType | null) => shown(t).some((q) => q.hasNextPage),
    /** Die nächste Seite jeder gezeigten Liste – ein Fehler meldet sich über die Query (`meta.what`). */
    fetchMore: (t: ErpRecordType | null) => {
      for (const q of shown(t)) if (q.hasNextPage && !q.isFetchingNextPage) void q.fetchNextPage();
    },
  };
}
