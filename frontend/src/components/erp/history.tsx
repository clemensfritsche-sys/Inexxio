'use client';

/**
 * ►►► **Der Verlauf – EIN Verlauf für jeden Datensatz** (Projektakte «Die lernende Firma» §4.2). ◄◄◄
 *
 * Eine Komponente an jeder Detailansicht (Person, Firma, Auftrag, Artikel, Instanz, Dokument),
 * eine Abfrage (`GET /erp/history/{nummer}`, `services/history`): gemischt nach Zeit stehen
 * **Nachrichten** (Mail, Anruf, intern, Notiz – als Blasen, wie in der Kommunikation),
 * **Dokumente**, die am Datensatz hängen, und **Änderungen** aus dem Log – je Handlung ein Block,
 * technisch: wer · wann · Tabelle, darunter `feld: alt → neu` in Festbreite. Übersetzt sind nur
 * die Tabellennamen (vom Server); keine Sätze je Ereignis.
 *
 * **In Seiten wie WhatsApp**: unten das Neueste, nach oben rollen lädt die ältere Seite (der
 * Cursor kommt vom Server). Der Verlauf wächst nie mit – geladen ist, was man gesehen hat.
 *
 * Die volle Eingabe gibt es nur an der Person (`communication.tsx`); jeder andere Datensatz hat
 * darunter EINE Zeile für eine Notiz (`note-line.tsx`).
 *
 * **Unten beim Neuesten steht «Auf einen Blick»** (`pinned.tsx`): offene Vorschläge, dann die
 * Hinweise der KI – an jedem Datensatz, der einen Verlauf hat, auch wenn er noch leer ist.
 *
 * ►►► **Die Änderungen sind da, aber nicht ungefragt.** ◄◄◄ Der Schalter «Änderungen zeigen»
 * (`ChangesSwitch`, standardmässig aus) blendet die Blöcke aus dem Log ein; geladen, gespeichert und
 * von der KI gelesen wird immer alles – nur die Anzeige wählt. Ein Abschnitt «Verlauf» mit Schalter
 * für jeden Datensatz: `HistoryCard`.
 */

import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { FileText, PenLine, Zap } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { formatWhen, whenDay, whenTitle } from '@/lib/when';
import { ObjId } from '@/components/erp/obj-id';
import type { ChangeBlock, HistoryEntry, Message } from '@/types';
import { Bubble, Divider, SendingBubble, type Sending } from '@/components/erp/communication/timeline';
import { Pinned } from '@/components/erp/pinned';
import { NoteLine } from '@/components/erp/note-line';
import { Card } from '@/components/erp/detail-frame';
import { MoreButton } from '@/components/erp/fields';
import { Skeleton } from './skeleton';
import { ErrorText } from '@/components/erp/hints';
import { SEP } from '@/lib/words';

/** Die Seiten des Verlaufs – eine Query je Nummer; dieselbe für den Verlauf und die
 *  Kommunikation darüber (React Query fragt nur einmal). */
/** Der Verlauf in Seiten – **nur, was gezeigt wird**: ohne `changes` fragt der Server keine
 *  Änderungen ab. Sonst blätterte der Beobachter durch Seiten voller verborgener Änderungen
 *  (das Postfach einer Gesellschaft schreibt bei jedem Abgleich), und «Lädt …» zuckte. */
export function useHistory(objectId: number, changes = false) {
  return useInfiniteQuery({
    queryKey: qk.history(objectId, changes),
    queryFn: ({ pageParam, signal }) => api.history(objectId, pageParam, changes, { signal }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.before ?? undefined,
    meta: { what: 'Verlauf' },
  });
}

/** Alle geladenen Einträge, die neuesten zuerst – **jeder einmal**: überlappen zwei Seiten
 *  (Neues kam beim Nachladen dazu), zählt die erste Fundstelle. */
export function entriesOf(pages: { entries?: HistoryEntry[] | null }[]): HistoryEntry[] {
  const seen = new Set<string>();
  return pages.flatMap((p) => p.entries ?? []).filter((e) => !seen.has(e.key) && !!seen.add(e.key));
}

/** Die geladenen Nachrichten – chronologisch (die Eingabe liest daraus Offenes und Anliegen). */
export function loadedMessages(entries: HistoryEntry[]): Message[] {
  return entries.filter((e) => e.message).map((e) => e.message as Message).reverse();
}

/** Wer gehandelt hat – die Person beim Namen, sonst die Art (System, von aussen, KI). */
function actorOf(c: ChangeBlock): string {
  const name = c.actor_name ?? (c.actor_id != null ? String(c.actor_id) : null);
  if (c.actor_kind === 'ai') return name ? `KI für ${name}` : 'KI';
  if (c.actor_kind === 'system') return 'System';
  if (c.actor_kind === 'external') return 'Von aussen';
  return name ?? 'Unbekannt';
}

const MONO = { fontFamily: 'var(--font-mono)', fontSize: 12, lineHeight: '17px',
  color: 'var(--fg-2)', overflowWrap: 'anywhere' } as const;
const NIL = '∅';

/** ►►► **Eine Handlung** – eine Kopfzeile «wer · wann · Tabelle», darunter je Zeile
 *  `feld: alt → neu` (neu angelegt: `feld: neu`, gelöscht: `feld: alt`). Ein Ereignis steht
 *  mit seinem Namen und seinen einfachen Angaben da. ◄◄◄ */
function ChangeRow({ c, at }: { c: ChangeBlock; at: string }) {
  const words = [...new Set(c.rows.map((r) => r.word ?? r.table ?? r.event ?? ''))].filter(Boolean);
  const evented = c.rows.every((r) => r.event);
  const Icon = evented ? Zap : PenLine;
  return (
    <div className="ix-row" style={{ alignSelf: 'stretch', padding: '6px 2px 6px 10px',
      borderLeft: '1px solid var(--border-1)', margin: '2px 0' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: 'var(--fg-3)',
        minWidth: 0 }}>
        <Icon size={12} style={{ flex: 'none' }} />
        <span className="truncate" data-tip={`Quelle: ${c.source}`}>{actorOf(c)}</span>
        <span aria-hidden>{SEP.trim()}</span>
        <span className="tabular-nums" style={{ flex: 'none' }} data-tip={whenTitle(at)}>{formatWhen(at).text}</span>
        {words.length > 0 && <><span aria-hidden>{SEP.trim()}</span><span className="truncate">{words.join(', ')}</span></>}
      </div>
      {c.rows.map((r, i) => (
        <div key={i} style={{ ...MONO, marginTop: 2 }}>
          {c.rows.length > 1 && (
            <div style={{ color: 'var(--fg-3)' }}>
              {r.event ?? `${r.word ?? r.table}${SEP}${r.action}`}{r.row && !r.event ? ` #${r.row}` : ''}
            </div>
          )}
          {r.event
            ? Object.entries(r.payload ?? {}).map(([k, v]) => <div key={k}>{k}: {v}</div>)
            : (r.changes ?? []).map((ch) => (
              <div key={ch.field}>
                {ch.field}: {r.action === 'insert' ? ch.new ?? NIL
                  : r.action === 'delete' && ch.new == null ? ch.old ?? NIL
                    : `${ch.old ?? NIL} → ${ch.new ?? NIL}`}
              </div>
            ))}
        </div>
      ))}
    </div>
  );
}

/** Ein Dokument, das an diesem Datensatz hängt – Nummer, «Art · Name», wann. */
function DocumentRow({ e }: { e: HistoryEntry }) {
  const d = e.document!;
  return (
    <div className="ix-row" style={{ alignSelf: 'stretch', display: 'flex', alignItems: 'center', gap: 8,
      padding: '6px 2px 6px 10px', borderLeft: '1px solid var(--border-1)', margin: '2px 0',
      fontSize: 13, color: d.deleted ? 'var(--fg-4)' : 'var(--fg-2)', minWidth: 0 }}>
      <FileText size={14} style={{ flex: 'none', color: 'var(--fg-3)' }} />
      <ObjId value={d.object_id} />
      <span className="truncate" style={{ flex: 1, minWidth: 0 }}>
        {d.art}{SEP}{d.name}{d.deleted ? ' (gelöscht)' : ''}</span>
      <span className="tabular-nums" style={{ flex: 'none', fontSize: 11, color: 'var(--fg-3)' }}
        data-tip={whenTitle(e.at)}>{formatWhen(e.at).text}</span>
    </div>
  );
}

/** Der Schalter «Änderungen zeigen» – unter dem Titel des Abschnitts «Verlauf». */
export function ChangesSwitch({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  return (
    <div className="kt-switch" style={{ alignItems: 'center', gap: 12 }}>
      <button type="button" role="switch" aria-checked={on} aria-label="Änderungen zeigen"
        onClick={() => onChange(!on)} />
      <p style={{ fontSize: 14, color: 'var(--fg-2)' }}>Änderungen zeigen</p>
    </div>
  );
}

/** Die zugeklappte Zeile sagt, was zuletzt geschah – «Lackfarbe | vor 2 Tagen». */
export function lastLine(entries: HistoryEntry[]): string {
  const e = entries.find((x) => (x.message && !x.message.planned) || x.document);
  if (!e) return 'Noch nichts';
  const what = e.document ? e.document.name
    : e.message?.topic || e.message?.body.trim().split('\n')[0] || 'Nachricht';
  return `${what}${SEP}${formatWhen(e.at).text}`;
}

/** ►►► **Der Abschnitt «Verlauf»** – Titel und Schalter links, der Verlauf rechts, darunter die Zeile für eine
 *  Notiz; an jedem Datensatz ausser Person und Firma. ◄◄◄ */
export function HistoryCard({ objectId }: { objectId: number }) {
  const [changes, setChanges] = useState(false);
  const { data } = useHistory(objectId);
  return (
    <Card title="Verlauf" jump right={<ChangesSwitch on={changes} onChange={setChanges} />}
      fold={{ line: data ? lastLine(entriesOf(data.pages)) : 'Nachrichten, Dokumente, Änderungen', parts: ['handgriffe'] }}>
      <History objectId={objectId} changes={changes} />
      <NoteLine objectId={objectId} />
    </Card>
  );
}

export function History({ objectId, mirror = true, personId, meId, onReply, onDone, sending, changes = false }: {
  objectId: number;
  /** Die Änderungen aus dem Log zeigen (`ChangesSwitch`) – sonst nur Nachrichten und Dokumente. */
  changes?: boolean;
  /** Nur lesend (Firma, jeder Datensatz ausser der Person): Namen an jeder Blase, kein
   *  offen/überfällig. */
  mirror?: boolean;
  personId?: number; meId?: number;
  onReply?: (m: Message) => void; onDone?: (m: Message) => void;
  /** Die Mail, die gerade drei Sekunden wartet – sie steht schon am Ende des Verlaufs. */
  sending?: Sending | null;
}) {
  const q = useHistory(objectId, changes);
  const more = useRef<HTMLButtonElement>(null);
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = q;
  // ►►► Älteres kommt von selbst, sobald man nach oben rollt; der Knopf bleibt als Weg für
  // die Tastatur – der Beobachter drückt ihn, sobald er in Sicht kommt. ◄◄◄
  useEffect(() => {
    const el = more.current;
    if (!el || !hasNextPage || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver((seen) => {
      if (seen.some((x) => x.isIntersecting) && !isFetchingNextPage) void fetchNextPage();
    });
    io.observe(el);
    return () => io.disconnect();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  if (!q.data && q.error) {
    return <ErrorText msg={q.error.message || 'Konnte nicht geladen werden.'} />;
  }
  if (!q.data) return <Skeleton rows={3} label="Verlauf wird geladen" />;
  const entries = entriesOf(q.data.pages).reverse();
  const rows: ReactNode[] = [];
  if (!entries.length && !sending) {
    rows.push(<p key="empty" style={{ color: 'var(--fg-3)', fontSize: 14, padding: '6px 0 12px', margin: 0 }}>
      {changes ? 'Noch nichts im Verlauf.' : 'Noch keine Nachrichten, Notizen oder Dokumente.'}</p>);
  }
  if (hasNextPage) rows.push(
    <MoreButton key="more" ref={more} noun="Ältere" busy={isFetchingNextPage}
      onMore={() => void fetchNextPage()} />);
  let last = '';
  for (const e of entries) {
    const m = e.message;
    const label = m?.planned ? 'Geplant' : whenDay(e.at);
    if (label !== last) rows.push(<Divider key={`d-${e.key}`} label={label} />);
    last = label;
    const named = !!m && (mirror || (m.ours ? m.sender.object_id !== meId : m.sender.object_id !== personId));
    const row = m ? <Bubble m={m} at={objectId} mirror={mirror} named={named} onReply={onReply} onDone={onDone} />
      : e.document ? <DocumentRow e={e} /> : e.change ? <ChangeRow c={e.change} at={e.at} /> : null;
    // Die Adresse des Eintrags für einen Hinweis «Auf einen Blick» – ohne eigene Box.
    if (row) rows.push(<div key={e.key} data-entry={e.key} style={{ display: 'contents' }}>{row}</div>);
  }
  // ►►► Der Verlauf steht beim NEUESTEN. ◄◄◄ `column-reverse` verankert das Rollen am unteren
  // Ende: ohne Skript beim Öffnen unten, Neues bleibt im Blick, und «ältere laden» schiebt
  // nichts weg. Höhe begrenzt, damit darunter alles erreichbar bleibt; oben läuft er weich aus.
  return (
    <div style={{ maxHeight: 'min(60vh, 560px)', overflowY: 'auto', display: 'flex',
      flexDirection: 'column-reverse',
      maskImage: 'linear-gradient(to bottom, transparent 0, #000 32px)',
      WebkitMaskImage: 'linear-gradient(to bottom, transparent 0, #000 32px)' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, padding: '4px 0' }}>
        {rows}
        {sending && <SendingBubble s={sending} />}
        <Pinned objectId={objectId} />
      </div>
    </div>
  );
}
