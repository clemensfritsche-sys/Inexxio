'use client';

import { AlertCircle, Check, CheckCheck, Loader2, Sparkles, SquareArrowOutUpRight, TriangleAlert, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { jumpTo } from '@/lib/jump';
import { api, ApiError } from '@/lib/api';
import { areaKey, HANDGRIFF_TAKEN } from '@/lib/feed';
import { flushOpen, whileOpen } from '@/lib/open-saves';
import { taken } from '@/lib/take-proposal';
import { useAction } from '@/lib/use-action';
import { when, whenTitle } from '@/lib/when';
import { TileIcon } from '@/components/erp/detail-frame';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { draftFrom, useCapture } from '@/components/erp/capture/capture-context';
import { NOT_NEEDED } from '@/components/erp/capture/proposal-left';
import { ProposalValues } from '@/components/erp/capture/proposal-values';
import { filledForm, messageOf, missingOf, placeErrors, planOf, proposalOf, rowsOf, spotOf } from '@/lib/proposal';
import { proposeMoneyForm } from '@/components/erp/order/order-form';
import { proposeVersion } from '@/lib/version-draft';
import { openMessage } from '@/lib/open-message';
import type { Handgriff, Pinned as PinnedOut } from '@/types';
import { SEP } from '@/lib/words';

/**
 * ►►► **Ein Vorschlag als Karte** – im Gespräch und am Datensatz, den er betrifft. ◄◄◄
 *
 * Die KI führt nie aus; sie schlägt vor, der Mensch entscheidet – **und er sieht alles, worüber er entscheidet**: jeden
 * Wert in Worten, bei einer Änderung alt → neu, und was noch fehlt (`lib/proposal`).
 *
 * - **Im Gespräch** nur **Öffnen** und **Nicht mehr nötig**. Öffnen führt hin: zum Entwurf (überall, wo es «Neu
 *   anlegen» gibt: ausgefüllt, angelegt erst mit «Freigeben»), in die Eingabe (jede Nachricht) oder zum Datensatz.
 * - **Am Datensatz** entscheidet `planOf`: **Übernehmen** – genau einmal, durch die echte Route, mit meinen Rechten –,
 *   «Entwurf öffnen», oder «Öffnen» an der Stelle mit dem Formular und seiner Vorschau. **Eine E-Mail wird nie an der
 *   Karte übernommen**: sie geht nur aus der Eingabe hinaus.
 *
 * **Öffnen führt zum Vorschlag, nicht nur zum Datensatz** (Testlauf B33): ohne Entwurf öffnet es
 * den Datensatz, und die Karte dort scrollt sich ins Bild und leuchtet kurz (`want` ↔ `useWanted`).
 * Weist der Server ab, steht sein Satz am Wert, den er meint, und die Karte lädt neu.
 */
export function HandgriffCard({ h, at = 'talk', record, onChanged, onLeave }: {
  h: Handgriff;
  /** Wo die Karte steht: im Gespräch (`talk`) oder am Datensatz (`record`). */
  at?: 'talk' | 'record';
  /** Der Datensatz, auf dessen Seite sie steht. */
  record?: number;
  /** Nach einer Handlung – das Gespräch bzw. der Datensatz lädt nach (`lib/feed`). */
  onChanged?: () => void;
  /** Öffnen führt woandershin – das «+» tritt zur Seite. */
  onLeave?: () => void;
}) {
  const { busy, error: problem, run } = useAction('Ging nicht.');
  const [refused, setRefused] = useState<Record<string, string>>({});
  const capture = useCapture();
  const nav = useErpNav();
  const qc = useQueryClient();
  const draft = capture ? draftFrom(h) : null;
  const live = h.state === 'open';
  const plan = planOf(h, at, !!draft);
  const missing = missingOf(h);
  const { ref, lit } = useWanted(h.id, at === 'record' && live);

  const act = (call: () => Promise<unknown>) => {
    setRefused({});
    return run(async () => { await call(); onChanged?.(); }, (e) => {
      if (!(e instanceof ApiError)) return;
      setRefused(e.fields ?? (e.field ? { [e.field]: e.message } : {}));
      // Was jetzt gilt, hat sich vielleicht eben geändert (409 «stale») – die Karte zeigt den neuen Stand.
      for (const area of ['pins', 'talks'] as const) void qc.invalidateQueries({ queryKey: areaKey(area) });
    });
  };
  // **Übernommen ist es, sobald der Server es sagt** – nicht erst, wenn die Seite nachgeladen hat: das geschieht dahinter,
  // einmal (`DATA_CHANGED`), und die Ansicht beginnt neu, sobald sie die neuen Werte hat (`lib/detail-fresh`). Getipptes geht
  // vorher hinaus. Eine Notiz ändert nur den Verlauf: er bleibt offen, und sie steht darin.
  const take = () => act(() => whileOpen(async () => {
    await flushOpen();
    const done = await taken(h);
    // Bis das Nachladen sie wegnimmt, sagt die Karte «Übernommen».
    qc.setQueriesData<PinnedOut>({ queryKey: areaKey('pins') },
      (old) => old && { ...old, handgriffe: old.handgriffe.map((x) => (x.id === h.id ? done : x)) });
    if (!messageOf(h)) window.dispatchEvent(new CustomEvent(HANDGRIFF_TAKEN, { detail: { objectId: record ?? h.object_id } }));
  }));
  const toCard = () => { want(h.id); nav?.(h.object_id); };
  const open = () => run(async () => {
    if (plan.act === 'draft' && draft) capture?.openDraft(draft);
    else if (plan.act === 'form') {
      const spot = spotOf(h);
      const form = filledForm(h);
      if (form === 'version') proposeVersion({ nr: spot.objectId, handgriff: h.id, rev: h.rev ?? 0, at: h.at, proposal: proposalOf(h) });
      else if (form) proposeMoneyForm({ order: spot.objectId, key: form, handgriff: h.id, proposal: proposalOf(h) });
      nav?.(spot.objectId, spot.part);
    }
    else if (plan.act === 'message') {
      const person = await openMessage(messageOf(h)!);
      // Kein Datensatz mit Eingabe dabei (die Notiz an einem Artikel): sie wird an ihrer Karte abgelegt.
      if (person != null) nav?.(person);
      else if (at === 'talk') toCard();
      else throw new Error('Hier gibt es keine Eingabe. Im Gespräch ergänzen lassen oder weglegen.');
    } else toCard();
    onLeave?.();
  });

  const rows = live ? rowsOf(h) : [];
  const { at: placed, rest } = placeErrors(rows, refused);
  const said = Object.values(placed).flat();
  return (
    <div ref={ref} className="erp-hg" data-state={h.state} data-wanted={lit || undefined}>
      <div className="erp-hg-top">
        <TileIcon icon={h.state === 'done' ? Check : h.state === 'dropped' ? X : Sparkles} />
        <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 3 }}>
          <span className="erp-hg-line">{h.line || h.summary}</span>
          <span className="erp-hg-meta">
            <ObjId value={h.object_id} />
            <span className="truncate" style={{ minWidth: 0 }}>{h.label}</span>
            <span aria-hidden>{SEP.trim()}</span>
            <span>{h.source}</span>
            <span aria-hidden>{SEP.trim()}</span>
            <span className="tabular-nums" data-tip={whenTitle(h.at)}>{when(h.at)}</span>
          </span>
          <ProposalValues h={h} rows={rows} problems={placed} />
          <StateLine h={h} onLeave={onLeave} />
        </div>
      </div>
      {live && missing && (
        <p className="erp-hg-missing"><TriangleAlert size={15} aria-hidden />
          <span><b>Fehlt noch:</b> {missing}</span></p>
      )}
      {problem && !said.includes(problem) && (
        <p role="alert" className="erp-capture-problem"><AlertCircle size={15} aria-hidden />{problem}</p>
      )}
      {rest.filter((x) => x !== problem).map((x) => (
        <p key={x} role="alert" className="erp-capture-problem"><AlertCircle size={15} aria-hidden />{x}</p>
      ))}
      {live && plan.act === 'hand' && <p className="erp-hg-hand">Bitte auf dieser Seite von Hand eintragen.</p>}
      {live && (
        <div className="erp-hg-actions">
          {plan.act !== 'hand' && (plan.act === 'take' || nav || draft) && (
            // Die Blase hängt an der Hülle – an einem gesperrten Knopf feuert kein Zeiger-Ereignis.
            <span data-tip={plan.locked || undefined} style={{ display: 'inline-flex' }}>
              <button type="button" disabled={busy || !!plan.locked} onClick={() => void (plan.act === 'take' ? take() : open())}
                className="erp-actbtn erp-actbtn-primary erp-hg-btn">
                {busy ? <Loader2 size={14} className="animate-spin" />
                  : plan.act === 'take' ? <Check size={14} /> : <SquareArrowOutUpRight size={14} />}
                {plan.act === 'take' ? (messageOf(h)?.note ? 'Ablegen' : 'Übernehmen')
                  : at === 'record' && plan.act !== 'form' ? 'Entwurf öffnen' : 'Öffnen'}
              </button>
            </span>
          )}
          {plan.byHand && (
            <button type="button" disabled={busy} onClick={() => void act(() => api.handgriffDone(h.id, null))}
              data-tip="Ich habe es selbst eingetragen – der Vorschlag verschwindet, geändert wird nichts"
              className="erp-actbtn erp-actbtn-neutral erp-hg-btn"><CheckCheck size={14} />Von Hand erledigt</button>
          )}
          <span style={{ flex: 1 }} />
          <button type="button" disabled={busy} onClick={() => void act(() => api.dropHandgriff(h.id))}
            data-tip={NOT_NEEDED} className="erp-actbtn erp-actbtn-neutral erp-hg-btn">Nicht mehr nötig
          </button>
        </div>
      )}
    </div>
  );
}

/** Der Vorschlag, zu dem «Öffnen» eben führte – und wann (nach 15 s gilt er nicht mehr). */
let wanted: { id: number; at: number } | null = null;
const WANTED = 'inexxio:handgriff-wanted';

function want(id: number): void {
  wanted = { id, at: Date.now() };
  window.dispatchEvent(new Event(WANTED));
}

/**
 * **Die Karte am Datensatz meldet sich**, wenn «Öffnen» zu ihr führte – sofort, wenn sie schon
 * steht, sonst sobald sie geladen ist: ins Bild scrollen, kurz hervorheben.
 */
function useWanted(id: number, on: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  const [lit, setLit] = useState(false);
  useEffect(() => {
    if (!on) return undefined;
    const look = () => {
      if (!wanted || wanted.id !== id || !ref.current) return;
      const fresh = Date.now() - wanted.at < 15_000;
      wanted = null;
      if (!fresh) return;
      jumpTo(ref.current, 'center');
      setLit(true);
    };
    look();
    window.addEventListener(WANTED, look);
    return () => window.removeEventListener(WANTED, look);
  }, [id, on]);
  useEffect(() => {
    if (!lit) return undefined;
    const t = window.setTimeout(() => setLit(false), 2500);
    return () => window.clearTimeout(t);
  }, [lit]);
  return { ref, lit };
}

function StateLine({ h, onLeave }: { h: Handgriff; onLeave?: () => void }) {
  const nav = useErpNav();
  if (h.state === 'done') {
    const made = h.method === 'POST' && !!h.result && h.result !== h.object_id;
    return <span className="erp-hg-state">{made ? 'Angelegt' : 'Übernommen'}{h.result ? <>{SEP}<ObjId value={h.result} /></> : null}
      {made && nav && <>{SEP}<button type="button" className="erp-linkbtn" onClick={() => { nav(h.result!); onLeave?.(); }}>Öffnen</button></>}
    </span>;
  }
  if (h.state === 'dropped') return <span className="erp-hg-state">Weggelegt</span>;
  return null;
}
