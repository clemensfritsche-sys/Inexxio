'use client';

import { type SyntheticEvent, useEffect, useRef, useState } from 'react';
import { HANDGRIFF_TAKEN } from '@/lib/feed';
import { whenFresh } from '@/lib/detail-fresh';
import { useQueryClient } from '@tanstack/react-query';
import { Now } from '@/components/erp/now';
import type { Row } from '@/lib/use-feed-lists';
import { ErpNavContext } from '@/components/erp/obj-id';
import { ErrorBoundary } from '@/components/erp/error-boundary';
import dynamic from 'next/dynamic';
import type { DraftSeed } from '@/components/erp/document-draft';
import { DraftOrigin } from '@/components/erp/capture/proposal-left';
import { DETAIL_HOST, DetailClose } from '@/components/erp/detail-frame';
import { DetailSkeleton } from '@/components/erp/skeleton';
import type { Creatable } from '@/components/erp/feed-panel';
import type { ErpRecordType, Todo } from '@/types';
import type { Proposal } from '@/lib/proposal';

// ►►► **Jede Ansicht wird erst geladen, wenn man sie öffnet** (Änderungsakte U18) – das ERP
// startet schlank, die Gebietskarte oder der Lohn kommen beim ersten Öffnen nach; bis dahin steht die graue Form des Fensters. ◄◄◄
const OrganizationDetail = dynamic(() => import('@/components/erp/organization-detail').then((m) => m.OrganizationDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const UserDetail = dynamic(() => import('@/components/erp/user-detail').then((m) => m.UserDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const NewCompany = dynamic(() => import('@/components/erp/new-record').then((m) => m.NewCompany), { loading: () => <DetailSkeleton tiles />, ssr: false });
const NewPerson = dynamic(() => import('@/components/erp/new-record').then((m) => m.NewPerson), { loading: () => <DetailSkeleton tiles />, ssr: false });
const DocumentDetail = dynamic(() => import('@/components/erp/document-detail').then((m) => m.DocumentDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const TemplateDetail = dynamic(() => import('@/components/erp/template/template-detail').then((m) => m.TemplateDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const NewTemplate = dynamic(() => import('@/components/erp/template/new-template').then((m) => m.NewTemplate), { loading: () => <DetailSkeleton tiles />, ssr: false });
const OrderDetail = dynamic(() => import('@/components/erp/order/order-detail').then((m) => m.OrderDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const NewOrder = dynamic(() => import('@/components/erp/order/new-order').then((m) => m.NewOrder), { loading: () => <DetailSkeleton tiles />, ssr: false });
const ArticleDetail = dynamic(() => import('@/components/erp/article/article-detail').then((m) => m.ArticleDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const NewArticle = dynamic(() => import('@/components/erp/article/new-article').then((m) => m.NewArticle), { loading: () => <DetailSkeleton tiles />, ssr: false });
const PieceDetail = dynamic(() => import('@/components/erp/piece/piece-detail').then((m) => m.PieceDetail), { loading: () => <DetailSkeleton tiles />, ssr: false });
const DocumentDraft = dynamic(() => import('@/components/erp/document-draft').then((m) => m.DocumentDraft), { loading: () => <DetailSkeleton tiles />, ssr: false });

/** Was sich über seine Nummer selbst lädt (nicht über die Zeile des Feeds). */
const SELF_LOADING: readonly ErpRecordType[] = ['document', 'template', 'order', 'article', 'piece'];

/** Was der Feed nach einer Anlage tut – an EINER Stelle (Feed-Seite). Nach einer Änderung tut
 *  er nichts: die Listen lädt `lib/use-feed` nach (`DATA_CHANGED`). */
export interface DetailHandlers {
  /** Ein Datensatz ist angelegt (Person, Firma, Dokument) – öffnen. */
  onCreated: (type: ErpRecordType, objectId: number | null | undefined) => void;
  onOpen: (sel: { type: ErpRecordType; objectId: number }) => void;
  onReset: () => void;
  /** Wie `onReset`, fragt aber, bevor Angefangenes verloren geht (✕, «Zurück»). */
  onClose: () => void;
  /** In der Anlage wurde etwas getan. */
  onTouch: () => void;
}

/**
 * ►►► **Das Detail des Feeds** – was gerade angelegt wird (`creating`) oder ausgewählt ist
 * (`sel` → `activeRow`). ◄◄◄ Ein Render-Fehler in EINEM Datensatz sperrt nie die ganze
 * Oberfläche: der Boundary zeigt eine erholbare Meldung und setzt sich beim Wechsel der
 * Auswahl zurück. Im Entwurf führt keine Nummer weg – er lebt nur im Browser.
 */
export function DetailPane({ narrow, behind, creating, sel, activeRow, seeds, isAdmin, me, todos, h }: {
  /** Am Handy steht immer ein Datensatz da – «Jetzt» zeigt dort die Liste. */
  narrow: boolean;
  /** Die Liste liegt gerade darüber – dann ist hier nichts zu bedienen. */
  behind: boolean;
  creating: Creatable | null;
  /** Was ein Entwurf schon mitbringt – aus «+» (Foto, Datei) oder einem Handgriff
   *  («Entwurf öffnen»); `no` zählt je Anlage hoch, damit ein neuer Entwurf neu beginnt. */
  seeds: { no: number; handgriff: number | null; draft: DraftSeed | null; record: Record<string, string> | null;
    proposal: Proposal | null };
  sel: { type: ErpRecordType; objectId: number } | null;
  activeRow: Row | null;
  isAdmin: boolean;
  me: { object_id: number; name: string } | null;
  todos: Map<number, Todo>;
  h: DetailHandlers;
}) {
  const todoOf = (id: number | null | undefined) => (id != null ? todos.get(id) : null);
  // Nach einem übernommenen Vorschlag beginnt SEINE Ansicht neu, sobald sie die neuen Werte hat (`HANDGRIFF_TAKEN`) – eine
  // andere, die inzwischen offen ist, bleibt, wie sie ist.
  const qc = useQueryClient();
  const [taken, setTaken] = useState(0);
  const shown = useRef<number | null>(null);
  shown.current = sel?.objectId ?? null;
  useEffect(() => {
    const waits = new Set<() => void>();
    const onTaken = (e: Event) => {
      const { objectId } = (e as CustomEvent<{ objectId: number }>).detail;
      const stop = whenFresh(qc, () => {
        waits.delete(stop);
        if (shown.current === objectId) setTaken((n) => n + 1);
      });
      waits.add(stop);
    };
    window.addEventListener(HANDGRIFF_TAKEN, onTaken);
    return () => { window.removeEventListener(HANDGRIFF_TAKEN, onTaken); waits.forEach((stop) => stop()); };
  }, [qc]);
  // Nach «Nicht mehr nötig» zurück zur Liste – die Karte ist weg, der Entwurf auch.
  const origin = seeds.handgriff ? { handgriff: seeds.handgriff, onDropped: h.onReset } : null;
  const live = creating ? null : activeRow;
  const row = live && { ...live, key: `${live.key}:${taken}` } as Row;
  // Dokument, Vorlage und Auftrag holen sich selbst (über ihre Nummer) – auch ausserhalb der Liste.
  const byNumber = sel && SELF_LOADING.includes(sel.type) ? sel : null;
  const hasDetail = creating !== null || activeRow !== null || byNumber !== null;
  // Getippt, gewählt oder eine Datei geholt – auch in einem Blatt darüber (React reicht es durch). ✕ und Sprungleiste zählen nicht.
  const touch = (e: SyntheticEvent) => {
    if (!creating) return;
    const at = e.target as Element;
    if (e.type !== 'click' || (at.closest?.('button') && !at.closest('.erp-head-close, .erp-head-jump'))) h.onTouch();
  };
  return (
    <div id={DETAIL_HOST} inert={behind} onInput={touch} onChange={touch} onClick={touch} className="relative flex flex-1 flex-col overflow-hidden">
      <ErrorBoundary resetKey={creating ?? (sel ? `${sel.type}-${sel.objectId}` : 'none')} onReset={h.onReset}>
       <DetailClose.Provider value={h.onClose}>
        <ErpNavContext.Provider value={null}>
         <DraftOrigin.Provider value={origin}>
          {creating === 'person' && (
            <NewPerson key={`new-person-${seeds.no}`} isAdmin={isAdmin} initial={seeds.record} proposal={seeds.proposal} onSaved={(u) => h.onCreated('user', u.object_id)} />
          )}
          {creating === 'company' && (
            <NewCompany key={`new-company-${seeds.no}`} isAdmin={isAdmin} initial={seeds.record} proposal={seeds.proposal} onSaved={(c) => h.onCreated('organization', c.object_id)} />
          )}
          {creating === 'template' && (
            <NewTemplate key={`new-template-${seeds.no}`} initial={seeds.record} proposal={seeds.proposal}
              onSaved={(t) => h.onCreated('template', t.object_id)} />
          )}
          {creating === 'article' && (
            <NewArticle key={`new-article-${seeds.no}`} initial={seeds.record} proposal={seeds.proposal}
              onSaved={(a) => h.onCreated('article', a.object_id)} />
          )}
          {creating === 'order' && (
            <NewOrder key={`new-order-${seeds.no}`} initial={seeds.record} proposal={seeds.proposal}
              onSaved={(o) => h.onCreated('order', o.object_id)} />
          )}
          {creating === 'document' && (
            <DocumentDraft key={`new-document-${seeds.no}`} seed={seeds.draft ?? undefined}
              onFiled={(d) => h.onCreated('document', d.object_id)}
              onOpen={(oid) => h.onOpen({ type: 'document', objectId: oid })} />
          )}
         </DraftOrigin.Provider>
        </ErpNavContext.Provider>
        {row?.type === 'user' && (
          <UserDetail key={row.key} record={row.data} isAdmin={isAdmin}
            me={me} todo={todoOf(row.data.object_id)} />
        )}
        {!creating && sel?.type === 'document' && (
          <DocumentDetail key={`d-${sel.objectId}:${taken}`} objectId={sel.objectId} />
        )}
        {!creating && sel?.type === 'template' && (
          <TemplateDetail key={`t-${sel.objectId}:${taken}`} objectId={sel.objectId}
            initial={row?.type === 'template' ? row.data : null} />
        )}
        {!creating && sel?.type === 'article' && (
          <ArticleDetail key={`a-${sel.objectId}:${taken}`} objectId={sel.objectId}
            initial={row?.type === 'article' ? row.data : null} />
        )}
        {!creating && sel?.type === 'piece' && (
          <PieceDetail key={`p-${sel.objectId}:${taken}`} objectId={sel.objectId} isAdmin={isAdmin} me={me?.object_id ?? null} />
        )}
        {!creating && sel?.type === 'order' && (
          <OrderDetail key={`o-${sel.objectId}:${taken}`} objectId={sel.objectId} isAdmin={isAdmin}
            todo={todoOf(sel.objectId)} />
        )}
        {row?.type === 'organization' && (
          <OrganizationDetail key={row.key} record={row.data} isAdmin={isAdmin}
            todo={todoOf(row.data.object_id)} />
        )}
        {/* Gewählt, aber die Zeile ist noch nicht da (eben angelegt, die Liste lädt nach). */}
        {!hasDetail && (sel || narrow) && <DetailSkeleton tiles />}
        {!hasDetail && !sel && !narrow && (
          // Mittig, solange es Platz hat (`my-auto`) – mit `justify-center` stünde bei viel Inhalt der Anfang über dem Rand.
          <div className="erp-scroll flex-1 flex flex-col items-center bg-bg-2 overflow-y-auto px-8 py-9">
            <div className="my-auto w-full flex flex-col items-center"><Now /></div>
          </div>
        )}
       </DetailClose.Provider>
      </ErrorBoundary>
    </div>
  );
}
