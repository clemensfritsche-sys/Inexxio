'use client';

import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { formatObjectId } from '@/lib/utils';
import { TYPE_META } from '@/lib/erp-record';
import { absentOn404, api } from '@/lib/api';
import type { Article, CompanySettings, ErpRecordType, Order, OrderSummary, UserProfile } from '@/types';
import { ErpNavContext } from '@/components/erp/obj-id';
import { useScan } from '@/components/scan/scan-provider';
import type { ScanCandidate } from '@/lib/scan';
import type { OrderSeed } from '@/components/erp/order-detail';
import { qk } from '@/lib/queries';
import { tell } from '@/lib/notice';
import { type Row, feedMatch, isPaged, rowTitle, toCandidate, useFeedLists } from '@/lib/use-feed-lists';
import { useMailSync } from '@/lib/use-mail-sync';
import { TodoContext } from '@/lib/todo';
import { useUrlParams } from '@/lib/use-url-params';
import { type Creatable, FeedPanel } from '@/components/erp/feed-panel';
import { DetailPane, type DetailHandlers } from '@/components/erp/detail-pane';
import type { DraftSeed } from '@/components/erp/document-draft';
import dynamic from 'next/dynamic';
import type { CaptureHint } from '@/components/erp/capture/capture-sheet';
import { orderFromProposal } from '@/lib/proposal-draft';

// Das «+» (Gespräch, Aufnahme, Kamera) kommt erst beim ersten Öffnen.
const CaptureSheet = dynamic(() => import('@/components/erp/capture/capture-sheet').then((m) => m.CaptureSheet), { ssr: false });
import { CaptureContext, CREATABLE_OF, draftFrom, type CaptureActions, type DraftFromHandgriff } from '@/components/erp/capture/capture-context';

// Wie viele Vorschläge der Scanner höchstens anbietet (er zeigt ohnehin nur die ersten).
const SUGGEST_LIMIT = 8;

/**
 * ►►► **Der ERP-Feed** – Master-Detail auf EINER Route: die Liste (`FeedPanel`), das Detail
 * (`DetailPane`), dazwischen die Auswahl. Die Listen hält `lib/use-feed-lists`; was nach
 * einer Anlage oder Änderung im Feed passiert, steht hier an EINER Stelle (`handlers`). ◄◄◄
 */
/** Was ein Entwurf mitbringt (aus «+» oder einem Handgriff). */
interface Seeds {
  no: number; draft: DraftSeed | null; record: Record<string, string> | null; handgriff: number | null;
  /** Der ganze Wertesatz eines Vorschlags (Artikel: seine Schritte, wen er ablöst). */
  body: Record<string, unknown> | null;
}

export default function ErpPage() {
  const [search, setSearch] = useState('');
  // **Die Suche, für die der Server gefragt wird** – entprellt (300 ms), leer sofort. Sie ist
  // Teil des Schlüssels: eine ältere Antwort kann eine neuere nicht überholen, und was zu
  // einer anderen Suche gehört, steht nicht da.
  const [query, setQuery] = useState('');
  useEffect(() => {
    const q = search.trim();
    const t = setTimeout(() => setQuery(q), q ? 300 : 0);
    return () => clearTimeout(t);
  }, [search]);
  const current = query === search.trim();
  const feed = useFeedLists(query);
  const { rows, staff, isAdmin, me, todos, mine, offered, patchList, patchPaged } = feed;

  const [typeFilter, setTypeFilter] = useState<ErpRecordType | null>(null);
  const [sel, setSel] = useState<{ type: ErpRecordType; objectId: number } | null>(null);
  const [creating, setCreating] = useState<Creatable | null>(null);
  /**
   * **Der Entwurf mit einer bereits gewählten Einzelinstanz** (Abweichungsauftrag §3.1): ein
   * ganz gewöhnlicher Auftragsentwurf, das Stück steht nur schon drin. Angelegt wird dabei
   * nichts – ein Entwurf lebt im Browser, bis er freigegeben wird (§6.1).
   */
  const [orderSeed, setOrderSeed] = useState<OrderSeed | null>(null);
  /** Was ein Entwurf aus «+» oder einem Handgriff mitbringt; `no` beginnt ihn neu;
   *  `handgriff` ist erledigt, sobald der Entwurf freigegeben ist. */
  const [seeds, setSeeds] = useState<Seeds>({ no: 0, draft: null, record: null, handgriff: null, body: null });
  /** Das «+» (Erfassen) – offen oder zu. */
  const [capture, setCapture] = useState(false);
  const [mobileView, setMobileView] = useState<'list' | 'detail'>('list');
  const scan = useScan();

  useMailSync(staff);
  const open = (type: ErpRecordType, objectId: number) => {
    setCreating(null);
    setSel({ type, objectId });
    setMobileView('detail');
  };
  useUrlParams({ onType: setTypeFilter, onOpen: open,
    onCreate: (type, camera, handgriff) => {
      // «Entwurf öffnen» vom «+» der Website: der Vorschlag selbst sagt, was vorausgefüllt wird.
      if (handgriff) {
        void api.getHandgriff(handgriff).then((h) => {
          const d = draftFrom(h);
          if (d) void openDraft(d);
        }).catch(tell('Vorschlag', 'Nicht geladen'));
        return;
      }
      startCreate(type, undefined, camera ? { draft: { start: 'scan' } } : {});
    } });

  const counts = rows.reduce<Record<string, number>>((acc, r) => {
    acc[r.type] = (acc[r.type] ?? 0) + 1;
    return acc;
  }, {});
  const count = (t: ErpRecordType): number => counts[t] ?? 0;
  const filtered = rows.filter((r) => {
    if (typeFilter && r.type !== typeFilter) return false;
    // Artikel, Aufträge, Instanzen und Dokumente sind auf dem Server durchsucht – aber nur,
    // wenn sie zu DIESER Suche gehören.
    if (isPaged(r.type)) return current;
    return !search || feedMatch(r, search.toLowerCase());
  });

  const selectedRow = sel ? rows.find((r) => r.type === sel.type && r.objectId === sel.objectId) ?? null : null;
  // Ein Artikel, der (noch) nicht im Feed steht (Sprung aus einem anderen Datensatz), wird
  // geholt – derselbe Schlüssel wie das Umfeld im Artikel, EIN Abruf.
  const navId = sel && !selectedRow && sel.type === 'article' ? sel.objectId : null;
  const navArticle = useQuery({
    queryKey: qk.article(navId ?? 0),
    queryFn: ({ signal }) => api.getArticle(navId!, { signal }),
    enabled: navId != null,
    meta: { what: 'Artikel' },
  }).data;
  const activeRow: Row | null = selectedRow ?? (navId != null && navArticle
    ? { type: 'article', key: `a${navArticle.id}`, objectId: navId, data: navArticle } : null);

  // Nachgeladen wird nur, was sichtbar ist (Feed «alle» oder der gewählte Typ).
  const more = feed.hasMore(typeFilter);
  const loadMore = () => { if (current) feed.fetchMore(typeFilter); };

  // Klick/Scan auf eine Objektnummer → Datensatz öffnen. Ist er nicht im geladenen Feed,
  // wird der Typ auf dem Server aufgelöst; was nichts öffnet, sagt warum.
  async function openByObjectId(objectId: number) {
    const row = rows.find((r) => r.objectId === objectId);
    if (row) { open(row.type, objectId); return; }
    try {
      const r = await api.resolveObject(objectId);
      open(r.object_type as ErpRecordType, objectId);
    } catch (e) {
      tell(formatObjectId(objectId), 'Nicht geöffnet')(e);
    }
  }

  /**
   * **Die Suche des Feeds – für den Scanner.** Derselbe Aufruf, nicht nachgebaut: die
   * geladenen Zeilen durch `feedMatch`, Artikel, Aufträge und Instanzen durch dieselbe
   * Server-Suche wie die Liste.
   */
  async function suggestFromFeed(q: string): Promise<ScanCandidate[]> {
    const needle = q.trim().toLowerCase();
    if (!needle) return [];
    const local = rows
      .filter((r) => r.objectId != null && !isPaged(r.type) && feedMatch(r, needle))
      .slice(0, SUGGEST_LIMIT)
      .map(toCandidate);
    // Fällt eine Abfrage aus, bleibt der Rest – gemeldet.
    const ask = <T,>(what: string, p: Promise<T[]>) => p.catch((e: unknown) => { tell(what)(e); return [] as T[]; });
    const [articles, orders, instances] = await Promise.all([
      ask('Artikel', api.getArticles(needle, SUGGEST_LIMIT)),
      ask('Aufträge', api.getOrders(SUGGEST_LIMIT, 0, needle)),
      ask('Instanzen', api.getInstances(SUGGEST_LIMIT, 0, needle)),
    ]);
    const found: Row[] = [
      ...articles.map((a): Row => ({ type: 'article', key: `a${a.id}`, objectId: a.object_id, data: a })),
      ...orders.map((o): Row => ({ type: 'order', key: `o${o.id}`, objectId: o.object_id, data: o })),
      ...instances.map((i): Row => ({ type: 'instance', key: `i${i.id}`, objectId: i.object_id, data: i })),
    ];
    return [...local, ...found.map(toCandidate)];
  }

  /**
   * **Suchen mit der Kamera.** Ein freier Lookup – jede Objektnummer des Hauses darf es
   * sein. `exists` macht aus «tut so» ein «funktioniert»: eine Nummer ohne Datensatz meldet
   * der Rahmen im Bild; `suggest` bietet beim Tippen an, was der Feed findet.
   */
  function openScanner() {
    scan({
      steps: [{
        label: 'Datensatz',
        exists: (id) => api.resolveObject(id).then(() => true, absentOn404),
        suggest: suggestFromFeed,
      }],
      onComplete: ([objectId]) => { void openByObjectId(objectId); },
    });
  }

  function startCreate(type: Creatable, seed?: OrderSeed,
    more: { draft?: DraftSeed; record?: Record<string, string>; handgriff?: number;
      body?: Record<string, unknown> } = {}) {
    setSel(null);
    setOrderSeed(seed ?? null);
    setSeeds((s) => ({ no: s.no + 1, draft: more.draft ?? null, record: more.record ?? null,
      handgriff: more.handgriff ?? null, body: more.body ?? null }));
    setCreating(type);
    setCapture(false);
    setMobileView('detail');
  }

  // ►►► **Erfassen** – der offene Datensatz ist der erste Hinweis (nur seine Nummer). ◄◄◄
  const hint: CaptureHint | null = sel ? {
    objectId: sel.objectId,
    label: (activeRow && rowTitle(activeRow)) || TYPE_META[sel.type]?.label || '',
  } : null;
  /** «Entwurf öffnen» aus einem Handgriff – der Anlege-Entwurf des ERP mit dem **ganzen**
   *  Vorschlag: Person und Firma mit ihren Werten, ein Artikel mit Werten und Schritten, ein
   *  Auftrag mit allen Zeilen, Schritten und der Wiederholung (`lib/proposal-draft`; was nicht
   *  passt, nennt der Entwurf), ein Dokument mit der Datei aus dem Gespräch (`values.file`), Art,
   *  Name und seinen Referenzen (`refs`, auch die Nummer, die ein Vorschlag davor anlegte). */
  async function openDraft(d: DraftFromHandgriff) {
    if (d.kind === 'order') {
      startCreate('order', { proposal: orderFromProposal(d.body) }, { handgriff: d.handgriff });
      return;
    }
    if (d.kind !== 'document') {
      const type: Creatable = CREATABLE_OF[d.kind];
      startCreate(type, undefined, { record: d.values, handgriff: d.handgriff, body: d.body });
      return;
    }
    // Verfassen (Gespräch und/oder fertiges Papier): der Entwurf setzt es selbst.
    const { compose } = d;
    const [file, refs] = await Promise.all([
      d.values.file ? api.attachmentBlob(d.values.file).catch((e: unknown) => {
        tell('Datei aus dem Gespräch', 'Nicht geladen')(e);
        return null;
      }) : null,
      // Die Referenzen mit ihrem Namen – dieselbe Suche wie das Feld im Entwurf (Nummer ODER Name).
      Promise.all(d.refs.map((id) => api.documentTargets(String(id)).then(
        (found) => ({ object_id: id, label: found.find((r) => r.object_id === id)?.label ?? String(id) }),
        (e: unknown) => { tell(`Datensatz ${id}`, 'Nicht geladen')(e); return { object_id: id, label: String(id) }; }))),
    ]);
    startCreate('document', undefined, { handgriff: d.handgriff, draft: {
      ...(file ? { files: [file], source: 'file' as const } : {}), art: d.values.art, name: d.values.name, refs,
      ...(compose ? { compose } : {}),
    } });
  }
  /** Der Entwurf eines Handgriffs ist freigegeben – der Handgriff ist erledigt. */
  const settle = (objectId: number | null | undefined) => {
    const id = seeds.handgriff;
    if (!id) return;
    setSeeds((s) => ({ ...s, handgriff: null }));
    api.handgriffDone(id, objectId ?? null).catch(tell(`Handgriff ${id}`, 'Nicht als erledigt vermerkt'));
  };
  const captureActions: CaptureActions = { openDraft: (d) => void openDraft(d) };
  const select = (s: { type: ErpRecordType; objectId: number | null }) => {
    setCreating(null);
    // Wer den Entwurf eines Handgriffs verlässt, lässt ihn offen – eine spätere Anlage erledigt
    // ihn nicht.
    setSeeds((x) => (x.handgriff ? { ...x, handgriff: null } : x));
    if (s.objectId != null) setSel({ type: s.type, objectId: s.objectId });
  };
  const handlers: DetailHandlers = {
    onArticleSaved: (a: Article) => {
      settle(a.object_id);
      patchPaged<Article>('articles', a);
      select({ type: 'article', objectId: a.object_id });
    },
    // Erst hier existiert der Auftrag: die Anlage liefert ihn samt frisch vergebener
    // Objektnummer zurück, und der Feed übernimmt ihn ohne Nachladen.
    onOrderSaved: (o: Order) => {
      settle(o.object_id);
      patchPaged<OrderSummary>('orders', o);
      select({ type: 'order', objectId: o.object_id });
    },
    onUserSaved: (u: UserProfile) => patchList<UserProfile>('people', (list) => list.map((x) => (x.id === u.id ? u : x))),
    onCompanySaved: (s: CompanySettings) => {
      patchList<CompanySettings>('companies', (list) => list.map((x) => (x.object_id === s.object_id ? s : x)));
      // Betreiber gewechselt: die ganze Liste neu, damit der frühere seinen Titel verliert.
      if (s.is_operator) feed.refresh('companies');
    },
    onPersonCreated: (u: UserProfile) => {
      settle(u.object_id);
      patchList<UserProfile>('people', (list) => [...list, u]);
      select({ type: 'user', objectId: u.object_id });
    },
    onCompanyCreated: (c: CompanySettings) => {
      settle(c.object_id);
      patchList<CompanySettings>('companies', (list) => [...list, c]);
      select({ type: 'organization', objectId: c.object_id ?? null });
    },
    onDocumentFiled: (objectId: number) => {
      settle(objectId);
      select({ type: 'document', objectId });
    },
    onRefreshArticles: () => feed.refresh('articles'),
    onCreate: startCreate,
    onOpen: select,
    onCancelCreate: () => { setCreating(null); setMobileView('list'); },
    onBack: () => setMobileView('list'),
    onReset: () => { setSel(null); setCreating(null); setMobileView('list'); },
  };

  return (
    <ErpNavContext.Provider value={openByObjectId}>
     <TodoContext.Provider value={todos}>
      <CaptureContext.Provider value={captureActions}>
        {/* 100dvh statt 100vh: auf Mobile zählt die Browser-Leiste mit – sonst rutscht «+»
            unter die Adressleiste. */}
        <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100dvh - var(--site-header-h))' }}>
          <div className="flex overflow-hidden" style={{ flex: 1, minHeight: 0 }}>
            <FeedPanel show={mobileView === 'list'} search={search} onSearch={setSearch}
              typeFilter={typeFilter} onTypeFilter={setTypeFilter} rows={filtered} count={count}
              loading={feed.loading} more={more} onMore={loadMore}
              isSelected={(r) => !creating && !!sel && sel.type === r.type && sel.objectId === r.objectId}
              onSelect={(r) => { if (r.objectId != null) open(r.type, r.objectId); }}
              todos={todos} mine={mine} offered={offered} selected={creating ? null : sel?.objectId ?? null}
              onOpen={open} staff={staff} onScan={openScanner}
              onCapture={() => setCapture(true)} />
            <DetailPane show={mobileView !== 'list'} creating={creating} sel={sel} activeRow={activeRow}
              orderSeed={orderSeed} seeds={seeds} isAdmin={isAdmin} me={me} todos={todos} h={handlers} />
          </div>
        </div>
        {capture && (
          <CaptureSheet hint={hint} onClose={() => setCapture(false)} onCreate={(t) => startCreate(t)} />
        )}
      </CaptureContext.Provider>
     </TodoContext.Provider>
    </ErpNavContext.Provider>
  );
}
