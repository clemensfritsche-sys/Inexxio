'use client';

import { type InfiniteData, useInfiniteQuery, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { FEED_PAGE, feedKey, nextOffset } from '@/lib/feed';
import { TYPE_META } from '@/lib/erp-record';
import { articleName, orderName, organizationName, userName } from '@/lib/record-name';
import { articleStatus, isAdmin, isStaff, orderStatus, organizationStatus, userStatus } from '@/lib/record-status';
import { statusCfg } from '@/lib/process-status';
import { userDisplayName } from '@/lib/utils';
import type { ScanCandidate } from '@/lib/scan';
import type { StatusCfg } from '@/lib/status-tone';
import type {
  Article, CompanySettings, DocumentSummary, ErpRecordType, InstanceSummary, OrderSummary, Tasks, Todo, TodoItem,
  UserProfile,
} from '@/types';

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
const PAGED = ['article', 'order', 'instance', 'document'] as const;
type Paged = (typeof PAGED)[number];
const NO_TASKS: TodoItem[] = [];

export const isPaged = (t: ErpRecordType): t is Paged => (PAGED as readonly string[]).includes(t);

/** Eine Seite kann sich mit der nächsten überschneiden, wenn dazwischen etwas dazukam. */
function rowsOf<T extends { object_id: number | null }>(data: InfiniteData<T[]> | undefined): T[] {
  const seen = new Set<number | null>();
  return (data?.pages.flat() ?? []).filter((r) => (seen.has(r.object_id) ? false : (seen.add(r.object_id), true)));
}

/** Eine Liste des Feeds, seitenweise und auf dem Server durchsucht. */
function usePaged<T>(list: 'articles' | 'orders' | 'instances' | 'documents', query: string,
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
  | { type: 'article'; key: string; objectId: number | null; data: Article }
  | { type: 'order'; key: string; objectId: number | null; data: OrderSummary }
  | { type: 'instance'; key: string; objectId: number | null; data: InstanceSummary }
  | { type: 'organization'; key: string; objectId: number | null; data: CompanySettings }
  | { type: 'document'; key: string; objectId: number | null; data: DocumentSummary };

// Der Name eines Datensatzes kommt aus der EINEN Ableitung (`lib/record-name`) – nie steht
// hier der Typ (den sagt das Symbol). `null` = noch ohne Namen.
export function rowTitle(row: Row): string | null {
  if (row.type === 'user') return userName(row.data);
  if (row.type === 'order') return orderName(row.data);
  if (row.type === 'instance') return row.data.article_name?.trim() || null;
  if (row.type === 'organization') return organizationName(row.data);
  if (row.type === 'document') return `${row.data.art} · ${row.data.name}`;
  return articleName(row.data);
}

// Der Zustand kommt aus der EINEN Ableitung (`lib/record-status`) – genau wie der Name.
// Hier wird nur verteilt, nie gebaut: sonst läuft der Feed vom Detail weg.
export function rowStatus(row: Row): StatusCfg | null {
  if (row.type === 'user') return userStatus(row.data);
  if (row.type === 'order') return orderStatus(row.data);
  // Die Instanz ist eine Gruppe und trägt keinen Zustand – ein Wort hier wäre bei einer
  // Charge mit gemischten Stücken eine Behauptung.
  if (row.type === 'instance') return null;
  if (row.type === 'organization') return organizationStatus(row.data);
  if (row.type === 'document') return statusCfg(row.data.status);
  return articleStatus(row.data);
}

// Gesucht wird über Name + Typ-Wort + Objektnummer: «auftrag» bleibt als Suchwort nützlich,
// obwohl es nicht mehr als Bezeichnung angezeigt wird.
function rowSearchText(row: Row): string {
  const parts = [rowTitle(row) ?? '', TYPE_META[row.type].label, String(row.objectId ?? '')];
  if (row.type === 'user') parts.push(row.data.email);
  if (row.type === 'article') parts.push(row.data.size ?? '');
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
  return { objectId: row.objectId as number, label: title ? `${label} · ${title}` : label };
}

/** Alle Zeilen, höchste Objektnummer zuerst (Zeilen ohne Nummer stabil ans Ende). */
function toRows(l: {
  companies: CompanySettings[]; users: UserProfile[]; articles: Article[]; orders: OrderSummary[];
  instances: InstanceSummary[]; documents: DocumentSummary[];
}): Row[] {
  return [
    // Jede **Firma** ist ein nummerierter ERP-Datensatz – eigene wie fremde.
    ...l.companies.map((s): Row => ({
      type: 'organization', key: `org${s.object_id}`, objectId: s.object_id ?? null, data: s,
    })),
    ...l.users.map((u): Row => ({ type: 'user', key: `u${u.id}`, objectId: u.object_id, data: u })),
    ...l.articles.map((a): Row => ({ type: 'article', key: `a${a.id}`, objectId: a.object_id, data: a })),
    ...l.orders.map((o): Row => ({ type: 'order', key: `o${o.id}`, objectId: o.object_id, data: o })),
    ...l.instances.map((i): Row => ({ type: 'instance', key: `i${i.id}`, objectId: i.object_id, data: i })),
    ...l.documents.map((d): Row => ({ type: 'document', key: `d${d.object_id}`, objectId: d.object_id, data: d })),
  ].sort((x, y) => (y.objectId ?? 0) - (x.objectId ?? 0));
}

/**
 * Die Listen für die Suche `query` (Artikel, Aufträge, Instanzen und Dokumente sucht und blättert
 * der Server). Firmen, Dokumente und «zu tun» fragen erst, wenn die Rolle feststeht
 * (Personal-Endpunkte).
 */
export function useFeedLists(query: string) {
  const qc = useQueryClient();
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
  const paged = {
    article: usePaged('articles', query, (at) => api.getArticles(query, FEED_PAGE, at), 'Artikel'),
    order: usePaged('orders', query, (at) => api.getOrders(FEED_PAGE, at, query), 'Aufträge'),
    instance: usePaged('instances', query, (at) => api.getInstances(FEED_PAGE, at, query), 'Instanzen'),
    document: usePaged('documents', query, (at) => api.getDocuments(query, FEED_PAGE, at), 'Dokumente', staff),
  };
  /** Die geblätterten Listen, die der Feed gerade zeigt (`null` = alle). */
  const shown = (t: ErpRecordType | null) => PAGED.filter((k) => t === null || t === k).map((k) => paged[k]);

  /** Eine Liste im Cache ändern (Antwort einer Anlage/Änderung) – derselbe Speicher. */
  const patchList = <T,>(list: 'people' | 'companies', fn: (rows: T[]) => T[]) =>
    qc.setQueryData<T[]>(feedKey(list), (rows) => fn(rows ?? []));
  /** Eine angelegte oder geänderte Zeile in die geblätterte Liste der laufenden Suche – ersetzt,
   *  wo sie steht, sonst zuoberst. */
  const patchPaged = <T extends { object_id: number | null }>(list: 'articles' | 'orders', row: T) =>
    qc.setQueryData<InfiniteData<T[]>>([...feedKey(list), query], (d) => {
      if (!d) return d;
      const hit = d.pages.some((p) => p.some((x) => x.object_id === row.object_id));
      return { ...d, pages: d.pages.map((p, i) => (hit ? p.map((x) => (x.object_id === row.object_id ? row : x))
        : i === 0 ? [row, ...p] : p)) };
    });

  return {
    profile, staff, isAdmin: isAdmin(profile?.role),
    // **Kommunikation**: wer gerade arbeitet.
    me: profile?.object_id ? { object_id: profile.object_id, name: userDisplayName(profile) } : null,
    rows: toRows({
      companies: companies.data ?? [], users: users.data ?? [], articles: rowsOf(paged.article.data),
      orders: rowsOf(paged.order.data), instances: rowsOf(paged.instance.data), documents: rowsOf(paged.document.data),
    }),
    todos: todo.data?.marks ?? new Map<number, Todo>(),
    /** **Meine Aufgabe** und **die, die ich nehmen kann** – ohne Filter zuoberst im Feed. */
    mine: todo.data?.mine ?? null,
    offered: todo.data?.offered ?? NO_TASKS,
    // Die Shell erscheint sofort; «Laden…» steht nur, bis die Kern-Listen geantwortet haben.
    loading: users.isPending || paged.article.isPending || paged.order.isPending,
    /** Hat eine gezeigte Liste noch eine Seite? */
    hasMore: (t: ErpRecordType | null) => shown(t).some((q) => q.hasNextPage),
    /** Die nächste Seite jeder gezeigten Liste – ein Fehler meldet sich über die Query (`meta.what`). */
    fetchMore: (t: ErpRecordType | null) => {
      for (const q of shown(t)) if (q.hasNextPage && !q.isFetchingNextPage) void q.fetchNextPage();
    },
    patchList, patchPaged,
    refresh: (list: 'articles' | 'companies') => { void qc.invalidateQueries({ queryKey: feedKey(list) }); },
  };
}
