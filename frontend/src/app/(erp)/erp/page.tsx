'use client';

import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { ArrowLeft, Trash2, List } from 'lucide-react';
import { formatObjectId } from '@/lib/utils';
import { TYPE_META } from '@/lib/erp-record';
import { absentOn404, api } from '@/lib/api';
import type { ErpRecordType } from '@/types';
import { ErpNavContext } from '@/components/erp/obj-id';
import { useScan } from '@/components/scan/scan-provider';
import type { ScanCandidate } from '@/lib/scan';
import { tell } from '@/lib/notice';
import { settleProposal } from '@/lib/assistant';
import { ActionButton } from '@/components/erp/ui/action';
import { Dialog } from '@/components/erp/controls';
import { useBack, useBackHost } from '@/lib/use-back';
import { useNarrow } from '@/lib/use-narrow';
import { askCompose } from '@/lib/mail-draft';
import { WaveSheet } from '@/components/erp/ui/wave-sheet';
import { feedWaits, rowClick } from '@/lib/feed';
import { type Row, feedMatch, isPaged, rowTitle, toCandidate, useFeedLists } from '@/lib/use-feed-lists';
import { jumpWhenThere } from '@/lib/jump';
import { useMailSync } from '@/lib/use-mail-sync';
import { TodoContext } from '@/lib/todo';
import { useUrlParams } from '@/lib/use-url-params';
import { type Creatable, FeedPanel } from '@/components/erp/feed-panel';
import { DetailPane, type DetailHandlers } from '@/components/erp/detail-pane';
import type { DraftSeed } from '@/components/erp/document-draft';
import type { Proposal } from '@/lib/proposal';
import { namedPeople, namedRecords } from '@/lib/open-message';
import type { CaptureHint } from '@/components/erp/capture/capture-sheet';
import { Plus } from '@/components/erp/capture/plus';
import { CaptureContext, CREATABLE_OF, draftFrom, type CaptureActions, type DraftFromHandgriff } from '@/components/erp/capture/capture-context';

// ►►► **Die Wölbung der Liste am Handy** (U56; `lib/wave`): links auf Daumenhöhe – die des «+» steht in `capture/plus`. ◄◄◄
// Sie ragt weit herein (U67): die äussersten rund 20 px gehören der Zurück-Geste des Handys – gezogen wird daneben.
const LIST_WAVE = { side: 'left', rest: 43, half: 75, at: (h: number) => h * 0.6, size: (w: number) => Math.min(w - 56, 440) } as const;
const LIST_COLORS = { '--wave-ink': 'var(--bg-dark)', '--wave-paper': 'var(--bg-1)' } as CSSProperties;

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
  const [typeFilter, setTypeFilter] = useState<ErpRecordType | null>(null);
  const feed = useFeedLists(query, typeFilter);
  const { rows, staff, isAdmin, me, todos, mine, offered } = feed;

  const [sel, setSel] = useState<{ type: ErpRecordType; objectId: number } | null>(null);
  const [creating, setCreating] = useState<Creatable | null>(null);
  /** Was ein Entwurf aus «+» oder einem Handgriff mitbringt; `no` beginnt ihn neu;
   *  `handgriff` ist erledigt, sobald der Entwurf freigegeben ist. */
  const [seeds, setSeeds] = useState<Seeds>({ no: 0, draft: null, record: null, handgriff: null, proposal: null });
  /** Das «+» (Erfassen) – offen oder zu. */
  const [capture, setCapture] = useState(false);
  /** Am Handy: liegt die Liste gerade über dem Datensatz? So beginnt es – dahinter der eigene Datensatz. */
  const [listOpen, setListOpen] = useState(true);
  const narrow = useNarrow();
  const scan = useScan();

  useMailSync(staff);
  /** Wann der offene Datensatz geöffnet wurde – ein zweiter Klick schliesst erst danach (B22). */
  const openedAt = useRef(0);
  /** **Eine angefangene Anlage geht nie still weg** – auch nicht mit «Zurück»: hat jemand darin etwas getan, wird gefragt. */
  const touched = useRef(false);
  const [leaving, setLeaving] = useState<{ go: () => void } | null>(null);
  const leave = (go: () => void) => { if (creating && touched.current) setLeaving({ go }); else go(); };
  /** ►► **Der eigene Datensatz** – am Handy steht er immer da, wo sonst nichts offen ist: es gibt keine zweite Form der Liste. ◄◄ */
  const own = me?.object_id ?? null;
  const home = !creating && sel?.type === 'user' && sel.objectId === own;
  useEffect(() => {
    if (!narrow || sel || creating || own == null) return;
    setSel({ type: 'user', objectId: own });
    jumpWhenThere('stempeln');
  }, [narrow, sel, creating, own]);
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
  /** Wie viele es sind – «100+», solange der Server noch eine Seite hat; ohne Antwort keine Zahl, nie eine falsche Null. */
  const count = (t: ErpRecordType): string => (counts[t] ? `${counts[t]}${feed.hasMore(t) ? '+' : ''}` : '');
  const filtered = rows.filter((r) => {
    // Stücke stehen nur in ihrem Filter – in der Suche haben sie ihren eigenen Block (`pieces`).
    if (typeFilter ? r.type !== typeFilter : r.type === 'piece') return false;
    // Dokumente, Vorlagen, Aufträge, Artikel und Stücke sind auf dem Server durchsucht – aber nur, wenn sie zu
    // DIESER Suche gehören.
    if (isPaged(r.type)) return current;
    return !search || feedMatch(r, search.toLowerCase());
  });

  const pieces = search.trim() && !typeFilter && current ? rows.filter((r) => r.type === 'piece') : [];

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
    const [documents, orders, templates, articles, pieces] = await Promise.all([
      api.getDocuments(needle, SUGGEST_LIMIT).catch((e: unknown) => { tell('Dokumente')(e); return []; }),
      api.orders(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Aufträge')(e); return []; }),
      api.templates(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Vorlagen')(e); return []; }),
      api.articles(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Artikel')(e); return []; }),
      api.pieces(needle, { limit: SUGGEST_LIMIT }).catch((e: unknown) => { tell('Stücke')(e); return []; }),
    ]);
    const found = [
      ...orders.map((o): Row => ({ type: 'order', key: `o${o.object_id}`, objectId: o.object_id, data: o })),
      ...documents.map((d): Row => ({ type: 'document', key: `d${d.object_id}`, objectId: d.object_id, data: d })),
      ...templates.map((t): Row => ({ type: 'template', key: `t${t.object_id}`, objectId: t.object_id, data: t })),
      ...articles.map((a): Row => ({ type: 'article', key: `a${a.object_id}`, objectId: a.object_id, data: a })),
      ...pieces.map((p): Row => ({ type: 'piece', key: `p${p.object_id}`, objectId: p.object_id, data: p })),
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
  // Der eigene Datensatz hinter der offenen Liste (Start am Handy) ist nicht gewählt – der Assistent bezieht sich nicht darauf.
  const hint: CaptureHint | null = sel && !(narrow && home && listOpen) ? {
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
      ...(named ? { files: [named], source: 'file' as const } : { noFile: gone }), art: d.values.art, name: d.values.name, validUntil: d.values.valid_until, refs, lost: d.lost,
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
    startOrder: (values, lines) => startCreate('order', { record: values, ...(lines ? { proposal: { body: { lines }, values: [] } } : {}) }),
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
    onReset: () => { if (!(narrow && home)) setSel(null); setCreating(null); setListOpen(true); },
  };
  // **Eine Spalte am Handy**: ein Datensatz, die Liste am linken Rand – hin und her, vom Start an gleich (Inhaber 24.12.2026).
  // Zuhause ist die offene Liste über dem eigenen Datensatz: «Zurück» führt dorthin, von dort hinaus (`lib/use-back`).
  const shown = !!sel || !!creating;
  useBackHost();
  useBack(shown && !(narrow && home && listOpen), handlers.onClose);
  useBack(narrow && shown && !home && listOpen, () => setListOpen(false));

  return (
    <ErpNavContext.Provider value={(id, part) => void openByObjectId(id).then(() => { if (part) jumpWhenThere(part); })}>
     <TodoContext.Provider value={todos}>
      <CaptureContext.Provider value={captureActions}>
        {/* 100dvh statt 100vh: am Handy zählt die Browser-Leiste mit – sonst läge das Ende unter ihr. */}
        <div className="erp-area" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100dvh - var(--site-header-h, 64px))' }}>
          <div className="flex overflow-hidden" style={{ flex: 1, minHeight: 0 }}>
            <WaveSheet shape={LIST_WAVE} active={narrow} still open={listOpen} onOpen={setListOpen} label="Liste"
              icon={<List size={20} aria-hidden />} className="erp-listcol" style={LIST_COLORS}>
            <FeedPanel narrow={narrow} search={search} query={query} onSearch={setSearch}
              typeFilter={typeFilter} onTypeFilter={setTypeFilter} rows={filtered} pieces={pieces} count={count}
              loading={feedWaits({ loading: feed.loading, tasksPending: feed.tasksPending, filter: typeFilter, search })}
              pending={feed.opening || (!!search.trim() && (!current || feed.searching))}
              onNumber={(nr) => void openByObjectId(nr)} more={more} onMore={loadMore}
              isSelected={(r) => !creating && !!sel && sel.type === r.type && sel.objectId === r.objectId}
              onSelect={(r) => {
                if (r.objectId == null) return;
                const here = !creating && sel?.type === r.type && sel.objectId === r.objectId;
                if (here && narrow) setListOpen(false);
                else if (rowClick(here, openedAt.current, Date.now()) === 'close') { handlers.onClose(); return; }
                else open(r.type, r.objectId);
                // Der eigene Datensatz steht zuoberst, weil dort gestempelt wird – er öffnet bei «Zeit».
                if (r.type === 'user' && r.objectId === own) jumpWhenThere('stempeln');
              }}
              todos={todos} me={me?.object_id ?? null} mine={mine} offered={offered} selected={creating ? null : sel?.objectId ?? null}
              onOpen={open} staff={staff} onScan={openScanner}
              onWrite={(r) => { if (r.objectId != null) { open(r.type, r.objectId); askCompose(r.objectId); } }} />
            </WaveSheet>
            <DetailPane narrow={narrow} behind={narrow && listOpen} creating={creating} sel={sel} activeRow={activeRow}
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
        {staff && <Plus open={capture} onOpen={setCapture} hint={hint} onCreate={(t) => startCreate(t, seedHere(t))} />}
      </CaptureContext.Provider>
     </TodoContext.Provider>
    </ErpNavContext.Provider>
  );
}
