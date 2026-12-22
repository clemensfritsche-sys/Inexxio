'use client';

import { type InfiniteData, useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { FEED_PAGE, feedKey, nextOffset } from '@/lib/feed';
import { TYPE_META } from '@/lib/erp-record';
import { orderName, organizationName, userName } from '@/lib/record-name';
import { articleStatus, documentStatus, isAdmin, isStaff, orderStatus, organizationStatus, templateStatus, userStatus } from '@/lib/record-status';
import { userDisplayName } from '@/lib/utils';
import type { ScanCandidate } from '@/lib/scan';
import type { StatusCfg } from '@/lib/status-tone';
import type { Article, CompanySettings, DocumentSummary, ErpRecordType, Order, Tasks, Todo, TodoItem, Template, UserProfile } from '@/types';
import { SEP } from '@/lib/words';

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
 * **Die Listen, die der Server blättert und durchsucht** – ein Weg für alle (`search`, `limit`,
 * `offset`, `lib/feed.nextOffset`). Ihre Zeilen gehören zu genau einer Suche.
 */
const PAGED = ['document'] as const;
type Paged = (typeof PAGED)[number];
const NO_TASKS: TodoItem[] = [];

export const isPaged = (t: ErpRecordType): t is Paged => (PAGED as readonly string[]).includes(t);

/** **Die Listen, die der Server durchsucht** (`q`): die geblätterten und Vorlagen und Aufträge
 *  (Neubau E2, je höchstens 200 – der Server blättert sie noch nicht). Ihre Zeilen gehören zu
 *  genau einer Suche; der Feed filtert sie nicht noch einmal im Browser. */
const SEARCHED: readonly ErpRecordType[] = [...PAGED, 'template', 'order', 'article'];
export const isSearched = (t: ErpRecordType): boolean => SEARCHED.includes(t);

/** Eine Seite kann sich mit der nächsten überschneiden, wenn dazwischen etwas dazukam. */
function rowsOf<T extends { object_id: number | null }>(data: InfiniteData<T[]> | undefined): T[] {
  const seen = new Set<number | null>();
  return (data?.pages.flat() ?? []).filter((r) => (seen.has(r.object_id) ? false : (seen.add(r.object_id), true)));
}

/** Eine Liste des Feeds, seitenweise und auf dem Server durchsucht. */
function usePaged<T>(list: 'documents', query: string,
  fetch: (offset: number) => Promise<T[]>, what: string, enabled = true) {
  return useInfiniteQuery({
    queryKey: [...feedKey(list), query],
    queryFn: ({ pageParam }) => fetch(pageParam),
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
  | { type: 'article'; key: string; objectId: number | null; data: Article };

// Der Name eines Datensatzes kommt aus der EINEN Ableitung (`lib/record-name`) – nie steht
// hier der Typ (den sagt das Symbol). `null` = noch ohne Namen.
export function rowTitle(row: Row): string | null {
  if (row.type === 'user') return userName(row.data);
  if (row.type === 'organization') return organizationName(row.data);
  if (row.type === 'template') return row.data.name;
  if (row.type === 'article') return row.data.name;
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
  return documentStatus(row.data);
}

// Gesucht wird über Name + Typ-Wort + Objektnummer: «dokument» bleibt als Suchwort nützlich,
// obwohl es nicht mehr als Bezeichnung angezeigt wird.
function rowSearchText(row: Row): string {
  const parts = [rowTitle(row) ?? '', TYPE_META[row.type].label, String(row.objectId ?? '')];
  if (row.type === 'user') parts.push(row.data.email);
  return parts.join(' ').toLowerCase();
}

/**
 * **Die EINE Suchregel des Feeds.** Sie gilt für die Liste **und** für die Vorschläge im
 * Scanner – derselbe Aufruf, sonst fände die eine Suche etwas, das die andere nicht kennt.
 * `needle` kommt bereits in Kleinschreibung.
 */
export function feedMatch(row: Row, needle: string): boolean {
  return rowSearchText(row).includes(needle);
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
  templates: Template[]; orders: Order[]; articles: Article[];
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
    ...l.orders.map((o): Row => ({ type: 'order', key: `o${o.object_id}`, objectId: o.object_id, data: o })),
  ].sort((x, y) => (y.objectId ?? 0) - (x.objectId ?? 0));
}

/**
 * Die Listen für die Suche `query` (Dokumente sucht und blättert der Server). Firmen, Dokumente und «zu tun» fragen erst, wenn die Rolle feststeht
 * (Personal-Endpunkte).
 */
export function useFeedLists(query: string) {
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
  // Neubau E2: Vorlagen und Aufträge – auf dem Server durchsucht (`q`), noch nicht geblättert.
  const templates = useQuery({
    queryKey: [...feedKey('templates'), query], queryFn: ({ signal }) => api.templates(query, { signal }),
    enabled: staff, meta: { what: 'Vorlagen' },
  });
  const orders = useQuery({
    queryKey: [...feedKey('orders'), query], queryFn: ({ signal }) => api.orders(query, { signal }),
    enabled: staff, meta: { what: 'Aufträge' },
  });
  // Neubau E8: Artikel – auf dem Server durchsucht (`q`), die jüngsten 200.
  const articles = useQuery({
    queryKey: [...feedKey('articles'), query], queryFn: ({ signal }) => api.articles(query, { signal }),
    enabled: staff, meta: { what: 'Artikel' },
  });
  const paged = {
    document: usePaged('documents', query, (at) => api.getDocuments(query, FEED_PAGE, at), 'Dokumente', staff),
  };
  /** Die geblätterten Listen, die der Feed gerade zeigt (`null` = alle). */
  const shown = (t: ErpRecordType | null) => PAGED.filter((k) => t === null || t === k).map((k) => paged[k]);

  return {
    profile, staff, isAdmin: isAdmin(profile?.role),
    // **Kommunikation**: wer gerade arbeitet.
    me: profile?.object_id ? { object_id: profile.object_id, name: userDisplayName(profile) } : null,
    rows: toRows({
      companies: companies.data ?? [], users: users.data ?? [], documents: rowsOf(paged.document.data),
      templates: templates.data ?? [], orders: orders.data ?? [], articles: articles.data ?? [],
    }),
    todos: todo.data?.marks ?? new Map<number, Todo>(),
    /** **Meine Aufgabe** und **die, die ich nehmen kann** – ohne Filter zuoberst im Feed. */
    mine: todo.data?.mine ?? null,
    offered: todo.data?.offered ?? NO_TASKS,
    // Die Shell erscheint sofort; «Laden…» steht nur, bis die Kern-Listen geantwortet haben.
    loading: users.isPending,
    /** Fragt eine durchsuchte Liste den Server noch für diese Suche? (B14: dann kein «Keine Treffer».) */
    searching: [templates, orders, articles, paged.document].some((q) => q.isLoading),
    /** Hat eine gezeigte Liste noch eine Seite? */
    hasMore: (t: ErpRecordType | null) => shown(t).some((q) => q.hasNextPage),
    /** Die nächste Seite jeder gezeigten Liste – ein Fehler meldet sich über die Query (`meta.what`). */
    fetchMore: (t: ErpRecordType | null) => {
      for (const q of shown(t)) if (q.hasNextPage && !q.isFetchingNextPage) void q.fetchNextPage();
    },
  };
}
