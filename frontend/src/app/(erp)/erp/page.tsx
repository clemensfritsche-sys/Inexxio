'use client';

import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { ArrowLeft, Trash2, List, Plus } from 'lucide-react';
import { formatObjectId } from '@/lib/utils';
import { TYPE_META } from '@/lib/erp-record';
import { absentOn404, api } from '@/lib/api';
import type { ErpRecordType } from '@/types';
import { ErpNavContext } from '@/components/erp/obj-id';
import { useScan } from '@/components/scan/scan-provider';
import type { ScanCandidate } from '@/lib/scan';
import { tell } from '@/lib/notice';
import { settleProposal, useUnfinished } from '@/lib/assistant';
import { ActionButton } from '@/components/erp/ui/action';
import { Dialog } from '@/components/erp/controls';
import { useBack, useBackHost } from '@/lib/use-back';
import { useNarrow } from '@/lib/use-narrow';
import { askCompose } from '@/lib/mail-draft';
import { WaveSheet } from '@/components/erp/ui/wave-sheet';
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
import type { Proposal } from '@/lib/proposal';
import { namedPeople, namedRecords } from '@/lib/open-message';
import type { CaptureHint } from '@/components/erp/capture/capture-sheet';

// Das «+» (Gespräch, Aufnahme, Kamera) kommt erst beim ersten Öffnen.
const CaptureSheet = dynamic(() => import('@/components/erp/capture/capture-sheet').then((m) => m.CaptureSheet), { ssr: false });
import { CaptureContext, CREATABLE_OF, draftFrom, type CaptureActions, type DraftFromHandgriff } from '@/components/erp/capture/capture-context';

// ►►► **Die zwei Wölbungen am Handy** (U56, U58; `lib/wave`): die Liste links auf Daumenhöhe, das «+» unten in der Mitte. ◄◄◄
// Die linke ragt weit herein (U65): die äussersten rund 20 px gehören der Zurück-Geste des Handys – gezogen wird daneben.
const LIST_WAVE = { side: 'left', rest: 43, half: 75, at: (h: number) => h * 0.6, size: (w: number) => Math.min(w - 56, 440) } as const;
const PLUS_WAVE = { side: 'bottom', rest: 38, half: 66, at: (w: number) => w / 2, size: (h: number) => h - Math.min(72, h * 0.14) } as const;
const LIST_COLORS = { '--wave-ink': 'var(--bg-dark)', '--wave-paper': 'var(--bg-1)' } as CSSProperties;
const PLUS_COLORS = { '--wave-ink': 'var(--inexxio-red)', '--wave-paper': 'var(--bg-1)' } as CSSProperties;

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
  /** Der ganze Vorschlag – Werte und Worte. */
  proposal: Proposal | null;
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
  const [seeds, setSeeds] = useState<Seeds>({ no: 0, draft: null, record: null, handgriff: null, proposal: null });
  /** Das «+» (Erfassen) – offen oder zu. */
  const [capture, setCapture] = useState(false);
  /** Was das «+» gerade verlangt: nicht schliessbar (Aufnahme) · beiseite (die Stecknadel zeigt). */
  const [captureNeeds, setCaptureNeeds] = useState({ hold: false, away: false });
  /** Am Handy: liegt die Liste gerade über dem Datensatz? */
  const [listOpen, setListOpen] = useState(false);
  const narrow = useNarrow();
  // Solange das «+» offen ist, behält es seine Form: sonst nähme ein Drehen des Handys Aufnahme und Gespräch weg.
  const plusFrom = useRef(narrow);
  if (!capture) plusFrom.current = narrow;
  const { count: talks } = useUnfinished();
  const scan = useScan();

  useMailSync(staff);
  /** Wann der offene Datensatz geöffnet wurde – ein zweiter Klick schliesst erst danach (B22). */
  const openedAt = useRef(0);
  /** **Eine angefangene Anlage geht nie still weg** – auch nicht mit «Zurück»: hat jemand darin etwas getan, wird gefragt. */
  const touched = useRef(false);
  const [leaving, setLeaving] = useState<{ go: () => void } | null>(null);
  const leave = (go: () => void) => { if (creating && touched.current) setLeaving({ go }); else go(); };
  const open = (type: ErpRecordType, objectId: number) => leave(() => {
    openedAt.current = Date.now();
    setCreating(null);
    setSel({ type, objectId });
    setListOpen(false);
  });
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
      proposal?: Proposal } = {}) {
    setCapture(false);
    leave(() => begin(type, more));
  }

  function begin(type: Creatable, more: NonNullable<Parameters<typeof startCreate>[1]>) {
    // Was schon etwas mitbringt (Datei, Vorschlag), ist angefangen.
    touched.current = !!(more.draft?.files?.length || more.handgriff);
    setSel(null);
    setSeeds((s) => ({ no: s.no + 1, draft: more.draft ?? null, record: more.record ?? null,
      handgriff: more.handgriff ?? null, proposal: more.proposal ?? null }));
    setCreating(type);
    setListOpen(false);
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
      startCreate(type, { record: d.values, handgriff: d.handgriff, proposal: d.proposal });
      return;
    }
    // Verfassen (Gespräch und/oder fertiges Papier): der Entwurf setzt es selbst.
    const { compose } = d;
    const [file, refs, viewers] = await Promise.all([
      d.values.file ? api.attachmentBlob(d.values.file).catch((e: unknown) => {
        tell('Datei aus dem Gespräch', 'Nicht geladen')(e);
        return null;
      }) : null,
      namedRecords(d.refs).then((found) => found.map((r) => ({ object_id: r.object_id, label: r.name }))),
      d.viewers && namedPeople(d.viewers),
    ]);
    // Mit ihrem Namen: ohne ihn hiesse das Dokument danach «blob», und eine Excel-Datei wäre keine mehr.
    const named = file && new File([file], d.proposal.values.find((v) => v.field === 'file')?.after || 'datei', { type: file.type });
    const gone = compose ? undefined : d.values.file ? 'Die Datei ist nicht mehr da. Bitte neu wählen.'
      : 'Zu diesem Vorschlag fehlt die Datei. Bitte wählen.';
    startCreate('document', { handgriff: d.handgriff, draft: {
      ...(named ? { files: [named], source: 'file' as const } : { noFile: gone }), art: d.values.art, name: d.values.name, refs, lost: d.lost,
      ...(viewers ? { viewers } : {}),
      ...(compose ? { compose } : {}),
    } });
  }
  /** Der Entwurf eines Handgriffs ist freigegeben – der Handgriff ist erledigt. */
  const settle = (objectId: number | null | undefined) => {
    const id = seeds.handgriff;
    if (!id) return;
    setSeeds((s) => ({ ...s, handgriff: null }));
    settleProposal(id, objectId ?? null);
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
    onTouch: () => { touched.current = true; },
    onClose: () => leave(handlers.onReset),
    onReset: () => { setSel(null); setCreating(null); setListOpen(false); },
  };
  // **Eine Spalte am Handy**: ohne offenen Datensatz ist die Liste die Seite, mit einem liegt sie hinter der Wölbung.
  // «Zurück» nimmt erst die Liste weg, dann den Datensatz (`lib/use-back`).
  const shown = !!sel || !!creating;
  useBackHost();
  useBack(shown, handlers.onClose);
  useBack(narrow && shown && listOpen, () => setListOpen(false));

  return (
    <ErpNavContext.Provider value={(id, part) => void openByObjectId(id).then(() => { if (part) jumpWhenThere(part); })}>
     <TodoContext.Provider value={todos}>
      <CaptureContext.Provider value={captureActions}>
        {/* 100dvh statt 100vh: am Handy zählt die Browser-Leiste mit – sonst läge das Ende unter ihr. */}
        <div className="erp-area" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100dvh - var(--site-header-h, 64px))' }}>
          <div className="flex overflow-hidden" style={{ flex: 1, minHeight: 0 }}>
            <WaveSheet shape={LIST_WAVE} active={narrow && shown} open={listOpen} onOpen={setListOpen} label="Liste"
              icon={<List size={20} aria-hidden />} className="erp-listcol" style={LIST_COLORS}>
            <FeedPanel narrow={narrow} search={search} query={query} onSearch={setSearch}
              typeFilter={typeFilter} onTypeFilter={setTypeFilter} rows={filtered} count={count}
              loading={feed.loading} pending={!!search.trim() && (!current || feed.searching)}
              onNumber={(nr) => void openByObjectId(nr)} more={more} onMore={loadMore}
              isSelected={(r) => !creating && !!sel && sel.type === r.type && sel.objectId === r.objectId}
              onSelect={(r) => {
                if (r.objectId == null) return;
                const here = !creating && sel?.type === r.type && sel.objectId === r.objectId;
                if (here && narrow) setListOpen(false);
                else if (rowClick(here, openedAt.current, Date.now()) === 'close') handlers.onClose();
                else {
                  open(r.type, r.objectId);
                  // Der eigene Datensatz steht zuoberst, weil dort gestempelt wird – er öffnet bei «Zeit».
                  if (r.type === 'user' && r.objectId === me?.object_id) jumpWhenThere('zeiterfassung');
                }
              }}
              todos={todos} me={me?.object_id ?? null} mine={mine} offered={offered} selected={creating ? null : sel?.objectId ?? null}
              onOpen={open} staff={staff} onScan={openScanner}
              onWrite={(r) => { if (r.objectId != null) { open(r.type, r.objectId); askCompose(r.objectId); } }}
              onCapture={() => setCapture(true)} />
            </WaveSheet>
            <DetailPane show={shown} behind={narrow && listOpen} creating={creating} sel={sel} activeRow={activeRow}
              seeds={seeds} isAdmin={isAdmin} me={me} todos={todos} h={handlers} />
          </div>
        </div>
        {leaving && (
          <Dialog title="Angefangenes verwerfen?" onClose={() => setLeaving(null)} width={420}>
            <p style={{ margin: 0, fontSize: 14, color: 'var(--fg-2)' }}>Es ist noch nichts angelegt. Was Sie eingegeben haben, geht verloren.</p>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <ActionButton icon={ArrowLeft} label="Weiter bearbeiten" tone="primary" onClick={() => setLeaving(null)} />
              <ActionButton icon={Trash2} label="Verwerfen" worded onClick={() => { setLeaving(null); leaving.go(); }} />
            </div>
          </Dialog>
        )}
        {staff && plusFrom.current && (
          <WaveSheet shape={PLUS_WAVE} open={capture} onOpen={setCapture} {...captureNeeds} lazy count={talks}
            label="Assistent" icon={<Plus size={22} aria-hidden />} className="erp-plus" style={PLUS_COLORS}>
            <CaptureSheet hint={hint} onClose={() => setCapture(false)} onCreate={(t) => startCreate(t, seedHere(t))}
              onNeeds={setCaptureNeeds} />
          </WaveSheet>
        )}
        {capture && !plusFrom.current && (
          <CaptureSheet hint={hint} onClose={() => setCapture(false)} onCreate={(t) => startCreate(t, seedHere(t))} />
        )}
      </CaptureContext.Provider>
     </TodoContext.Provider>
    </ErpNavContext.Provider>
  );
}
