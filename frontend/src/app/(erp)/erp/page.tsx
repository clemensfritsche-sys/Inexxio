'use client';

import { useEffect, useRef, useState } from 'react';
import { formatObjectId } from '@/lib/utils';
import { TYPE_META } from '@/lib/erp-record';
import { absentOn404, api } from '@/lib/api';
import type { ErpRecordType } from '@/types';
import { ErpNavContext } from '@/components/erp/obj-id';
import { useScan } from '@/components/scan/scan-provider';
import type { ScanCandidate } from '@/lib/scan';
import { tell } from '@/lib/notice';
import { rowClick } from '@/lib/feed';
import { type Row, feedMatch, isPaged, rowTitle, toCandidate, useFeedLists } from '@/lib/use-feed-lists';
import { jumpWhenThere } from '@/lib/jump';
import { useMailSync } from '@/lib/use-mail-sync';
import { TodoContext } from '@/lib/todo';
import { useUrlParams } from '@/lib/use-url-params';
import { type Creatable, FeedPanel } from '@/components/erp/feed-panel';
import { DetailPane, type DetailHandlers } from '@/components/erp/detail-pane';
import type { DraftSeed } from '@/components/erp/document-draft';
import dynamic from 'next/dynamic';
import type { CaptureHint } from '@/components/erp/capture/capture-sheet';

// Das «+» (Gespräch, Aufnahme, Kamera) kommt erst beim ersten Öffnen.
const CaptureSheet = dynamic(() => import('@/components/erp/capture/capture-sheet').then((m) => m.CaptureSheet), { ssr: false });
import { CaptureContext, CREATABLE_OF, draftFrom, type CaptureActions, type DraftFromHandgriff } from '@/components/erp/capture/capture-context';

// Wie viele Vorschläge der Scanner höchstens anbietet (er zeigt ohnehin nur die ersten).
const SUGGEST_LIMIT = 8;

/**
 * ►►► **Der ERP-Feed** – Master-Detail auf EINER Route: die Liste (`FeedPanel`), das Detail
 * (`DetailPane`), dazwischen die Auswahl. Die Listen hält `lib/use-feed-lists`; was nach
 * einer Anlage passiert, steht hier an EINER Stelle (`handlers.onCreated`); nach einer Änderung lädt
 * `lib/use-feed` die Listen nach (`DATA_CHANGED`). ◄◄◄
 */
/** Was ein Entwurf mitbringt (aus «+» oder einem Handgriff). */
interface Seeds {
  no: number; draft: DraftSeed | null; record: Record<string, string> | null; handgriff: number | null;
  /** Der ganze Wertesatz eines Vorschlags. */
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
  const { rows, staff, isAdmin, me, todos, mine, offered } = feed;

  const [typeFilter, setTypeFilter] = useState<ErpRecordType | null>(null);
  const [sel, setSel] = useState<{ type: ErpRecordType; objectId: number } | null>(null);
  const [creating, setCreating] = useState<Creatable | null>(null);
  /** Was ein Entwurf aus «+» oder einem Handgriff mitbringt; `no` beginnt ihn neu;
   *  `handgriff` ist erledigt, sobald der Entwurf freigegeben ist. */
  const [seeds, setSeeds] = useState<Seeds>({ no: 0, draft: null, record: null, handgriff: null, body: null });
  /** Das «+» (Erfassen) – offen oder zu. */
  const [capture, setCapture] = useState(false);
  const [mobileView, setMobileView] = useState<'list' | 'detail'>('list');
  const scan = useScan();

  useMailSync(staff);
  /** Wann der offene Datensatz geöffnet wurde – ein zweiter Klick schliesst erst danach (B22). */
  const openedAt = useRef(0);
  const open = (type: ErpRecordType, objectId: number) => {
    openedAt.current = Date.now();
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
      startCreate(type, camera ? { draft: { start: 'scan' } } : {});
    } });

  const counts = rows.reduce<Record<string, number>>((acc, r) => {
    acc[r.type] = (acc[r.type] ?? 0) + 1;
    return acc;
  }, {});
  const count = (t: ErpRecordType): number => counts[t] ?? 0;
  const filtered = rows.filter((r) => {
    if (typeFilter && r.type !== typeFilter) return false;
    // Dokumente, Vorlagen, Aufträge und Artikel sind auf dem Server durchsucht – aber nur, wenn sie zu
    // DIESER Suche gehören.
    if (isPaged(r.type)) return current;
    return !search || feedMatch(r, search.toLowerCase());
  });

  const activeRow: Row | null = sel ? rows.find((r) => r.type === sel.type && r.objectId === sel.objectId) ?? null : null;

  // Nachgeladen wird nur, was sichtbar ist (Feed «alle» oder der gewählte Typ).
  const more = feed.hasMore(typeFilter);
  const loadMore = () => { if (current) feed.fetchMore(typeFilter); };

  // Klick/Scan auf eine Objektnummer → Datensatz öffnen. Ist er nicht im geladenen Feed,
  // wird der Typ auf dem Server aufgelöst; was nichts öffnet, sagt warum.
  // **Der Scan** öffnet, was die Suche öffnet (Zielbild 7.1.3): ein Stück in einem laufenden Auftrag den Auftrag
  // (`opens`). Ein Klick auf die Nummer öffnet immer den Datensatz selbst – sonst käme man vom Auftrag nie zum Stück.
  async function openByObjectId(objectId: number, scanned = false) {
    const row = scanned ? null : rows.find((r) => r.objectId === objectId);
    if (row) { open(row.type, objectId); return; }
    try {
      const r = await api.resolveObject(objectId);
      if (scanned && r.opens != null && r.opens_type) open(r.opens_type as ErpRecordType, r.opens);
      else open(r.object_type as ErpRecordType, objectId);
    } catch (e) {
      tell(formatObjectId(objectId), 'Nicht geöffnet')(e);
    }
  }

  /**
   * **Die Suche des Feeds – für den Scanner.** Derselbe Aufruf, nicht nachgebaut: die
   * geladenen Zeilen durch `feedMatch`, die geblätterten Listen durch dieselbe Server-Suche wie im Feed.
   */
  async function suggestFromFeed(q: string): Promise<ScanCandidate[]> {
    const needle = q.trim().toLowerCase();
    if (!needle) return [];
    const local = rows
      .filter((r) => r.objectId != null && !isPaged(r.type) && feedMatch(r, needle))
      .slice(0, SUGGEST_LIMIT)
      .map(toCandidate);
    // Fällt die Abfrage aus, bleibt der Rest – gemeldet.
    const [documents, orders, templates, articles] = await Promise.all([
      api.getDocuments(needle, SUGGEST_LIMIT).catch((e: unknown) => { tell('Dokumente')(e); return []; }),
      api.orders(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Aufträge')(e); return []; }),
      api.templates(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Vorlagen')(e); return []; }),
      api.articles(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Artikel')(e); return []; }),
    ]);
    const found = [
      ...orders.map((o): Row => ({ type: 'order', key: `o${o.object_id}`, objectId: o.object_id, data: o })),
      ...documents.map((d): Row => ({ type: 'document', key: `d${d.object_id}`, objectId: d.object_id, data: d })),
      ...templates.map((t): Row => ({ type: 'template', key: `t${t.object_id}`, objectId: t.object_id, data: t })),
      ...articles.map((a): Row => ({ type: 'article', key: `a${a.object_id}`, objectId: a.object_id, data: a })),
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
      onComplete: ([objectId]) => { void openByObjectId(objectId, true); },
    });
  }

  function startCreate(type: Creatable,
    more: { draft?: DraftSeed; record?: Record<string, string>; handgriff?: number;
      body?: Record<string, unknown> } = {}) {
    setSel(null);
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
  /** **Was «Neu anlegen» vom offenen Datensatz mitnimmt**: ein Dokument hängt an ihm, ein Auftrag läuft nach der
   *  offenen Vorlage (wenn sie schon eine Fassung hat) – beides änderbar im Entwurf. */
  const seedHere = (type: Creatable): { draft?: DraftSeed; record?: Record<string, string> } => {
    if (type === 'document' && hint) return { draft: { refs: [{ object_id: hint.objectId, label: hint.label }] } };
    if (type === 'order' && activeRow?.type === 'template' && activeRow.data.versions.length) {
      return { record: { template: String(activeRow.objectId) } };
    }
    return {};
  };
  /** «Entwurf öffnen» aus einem Handgriff – der Anlege-Entwurf des ERP mit dem **ganzen**
   *  Vorschlag: Person und Firma mit ihren Werten, ein Dokument mit der Datei aus dem Gespräch (`values.file`), Art,
   *  Name und seinen Referenzen (`refs`, auch die Nummer, die ein Vorschlag davor anlegte). */
  async function openDraft(d: DraftFromHandgriff) {
    if (d.kind !== 'document') {
      const type: Creatable = CREATABLE_OF[d.kind];
      startCreate(type, { record: d.values, handgriff: d.handgriff, body: d.body });
      return;
    }
    // Verfassen (Gespräch und/oder fertiges Papier): der Entwurf setzt es selbst.
    const { compose } = d;
    const [file, refs, viewers] = await Promise.all([
      d.values.file ? api.attachmentBlob(d.values.file).catch((e: unknown) => {
        tell('Datei aus dem Gespräch', 'Nicht geladen')(e);
        return null;
      }) : null,
      // Die Referenzen mit ihrem Namen – dieselbe Suche wie das Feld im Entwurf (Nummer ODER Name).
      Promise.all(d.refs.map((id) => api.documentTargets(String(id)).then(
        (found) => ({ object_id: id, label: found.find((r) => r.object_id === id)?.label ?? String(id) }),
        (e: unknown) => { tell(`Datensatz ${id}`, 'Nicht geladen')(e); return { object_id: id, label: String(id) }; }))),
      // Das Schloss mit Namen – dieselbe Personensuche wie im Entwurf (nur Personal).
      d.viewers && Promise.all(d.viewers.map((id) => api.searchPeople(String(id), 5, true).then(
        (found) => ({ object_id: id, name: found.find((p) => p.object_id === id)?.name || String(id) }),
        (e: unknown) => { tell(`Person ${id}`, 'Nicht geladen')(e); return { object_id: id, name: String(id) }; }))),
    ]);
    startCreate('document', { handgriff: d.handgriff, draft: {
      ...(file ? { files: [file], source: 'file' as const } : {}), art: d.values.art, name: d.values.name, refs,
      ...(viewers ? { viewers } : {}),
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
  const captureActions: CaptureActions = {
    openDraft: (d) => void openDraft(d),
    startOrder: (values) => startCreate('order', { record: values }),
  };
  const select = (s: { type: ErpRecordType; objectId: number | null }) => {
    setCreating(null);
    // Wer den Entwurf eines Handgriffs verlässt, lässt ihn offen – eine spätere Anlage erledigt
    // ihn nicht.
    setSeeds((x) => (x.handgriff ? { ...x, handgriff: null } : x));
    if (s.objectId != null) setSel({ type: s.type, objectId: s.objectId });
  };
  const handlers: DetailHandlers = {
    // **Nach einer Anlage nur EIN Weg**: der Handgriff ist erledigt, der neue Datensatz gewählt.
    // Die Listen lädt `lib/use-feed` nach (`DATA_CHANGED` → `lib/feed.TOUCHES`) – hier wird
    // nichts von Hand in den Cache geschrieben.
    onCreated: (type: ErpRecordType, objectId: number | null | undefined) => {
      settle(objectId);
      select({ type, objectId: objectId ?? null });
    },
    onOpen: select,
    onCancelCreate: () => { setCreating(null); setMobileView('list'); },
    onBack: () => setMobileView('list'),
    onReset: () => { setSel(null); setCreating(null); setMobileView('list'); },
  };

  return (
    <ErpNavContext.Provider value={(id, part) => void openByObjectId(id).then(() => { if (part) jumpWhenThere(part); })}>
     <TodoContext.Provider value={todos}>
      <CaptureContext.Provider value={captureActions}>
        {/* 100dvh statt 100vh: auf Mobile zählt die Browser-Leiste mit – sonst rutscht «+»
            unter die Adressleiste. */}
        <div className="erp-area" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100dvh - var(--site-header-h, 64px))' }}>
          <div className="flex overflow-hidden" style={{ flex: 1, minHeight: 0 }}>
            <FeedPanel show={mobileView === 'list'} search={search} onSearch={setSearch}
              typeFilter={typeFilter} onTypeFilter={setTypeFilter} rows={filtered} count={count}
              loading={feed.loading} pending={!!search.trim() && (!current || feed.searching)}
              onNumber={(nr) => void openByObjectId(nr)} more={more} onMore={loadMore}
              isSelected={(r) => !creating && !!sel && sel.type === r.type && sel.objectId === r.objectId}
              onSelect={(r) => {
                if (r.objectId == null) return;
                const shown = mobileView === 'detail' && !creating && sel?.type === r.type && sel.objectId === r.objectId;
                if (rowClick(shown, openedAt.current, Date.now()) === 'close') handlers.onReset();
                else open(r.type, r.objectId);
              }}
              todos={todos} mine={mine} offered={offered} selected={creating ? null : sel?.objectId ?? null}
              onOpen={open} staff={staff} onScan={openScanner}
              onCapture={() => setCapture(true)} />
            <DetailPane show={mobileView !== 'list'} creating={creating} sel={sel} activeRow={activeRow}
              seeds={seeds} isAdmin={isAdmin} me={me} todos={todos} h={handlers} />
          </div>
        </div>
        {capture && (
          <CaptureSheet hint={hint} onClose={() => setCapture(false)} onCreate={(t) => startCreate(t, seedHere(t))} />
        )}
      </CaptureContext.Provider>
     </TodoContext.Provider>
    </ErpNavContext.Provider>
  );
}
