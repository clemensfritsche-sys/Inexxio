'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Check, FileText, Flag, PenLine, ScanLine, ShieldCheck, Undo2, X, LockOpen } from 'lucide-react';
import { useTodoAt } from '@/lib/todo';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { FINISH_WORDS, TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { finishTarget, finishText } from '@/lib/step-work';
import { day } from '@/lib/when';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { formatObjectId } from '@/lib/utils';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { StatusBadge } from '@/components/erp/fields';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { IdentText } from '@/components/erp/ident-text';
import { useScan } from '@/components/scan/scan-provider';
import { Field } from '@/components/form/field';
import { LANGUAGE_OPTIONS, type Language } from '@/lib/languages';
import type { FinishUnit, OrderFinish } from '@/types';

const KE_CFG: Record<FinishUnit['conformity'], StatusCfg> = {
  none: { label: 'KE fehlt', ...TONE.pending },
  waiting: { label: 'KE wartet auf Unterschrift', ...TONE.pending },
  signed: { label: 'KE unterschrieben', ...TONE.done },
  declined: { label: 'KE abgelehnt', ...TONE.danger },
  outdated: { label: 'KE veraltet, neu erstellen', ...TONE.danger },
};

/** Der Schluss als Query – derselbe Schlüssel für den Abschnitt und die Reihenfolge der Seite. */
export function useOrderFinish(order: number) {
  return useQuery({
    queryKey: qk.orderFinish(order),
    queryFn: ({ signal }) => api.orderFinish(order, { signal }),
    meta: { what: 'Schluss' },
  });
}

/**
 * ►►► **Der Schluss** (E13, R41–R48): je Stück «Abschliessen» – gut dorthin, wo die Vorlage es will, gesperrt bleibt
 * es (vom Kunden: zurück zu ihm); der Satz des Servers, warum es noch nicht hinausgeht (T5, T6, T10); die Papiere
 * Lieferschein, Prüfprotokoll und Konformitätserklärung; die Befunde ohne Nachweis (R47) mit «Bestätigen». ◄◄◄
 */
export function OrderFinishCard({ order }: { order: number }) {
  const q = useOrderFinish(order);
  const data = q.data;
  const todo = useTodoAt('schluss', order);
  if (data && !data.applies) return null;
  const good = data?.good && data.good in TEMPLATE_WORDS.good
    ? TEMPLATE_WORDS.good[data.good as keyof typeof TEMPLATE_WORDS.good] : null;
  return (
    <Card title="Schluss" icon={Flag} jump anchor="schluss" extra={<TodoChip items={todo} />} fold={{ line: data ? finishText(data.units) : 'wird geladen', parts: ['schluss'] }}
      info="Wie jedes Stück den Auftrag verlässt: gut dorthin, wo die Vorlage es will – gesperrt bleibt es bei uns oder geht zum Kunden zurück. Erst wenn jedes Stück abgeschlossen ist, geht die Schlussrechnung.">
      {!data ? <Skeleton lines={3} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {good && <Quiet>Gute Stücke gehen «{good}».</Quiet>}
          {data.units.map((u) => <UnitRow key={u.piece} order={order} u={u} />)}
          <Findings order={order} data={data} />
          <Papers order={order} data={data} />
        </div>
      )}
    </Card>
  );
}

function targetWord(t: string | null | undefined): string | undefined {
  return t ? lookup(FINISH_WORDS.target, t) : undefined;
}

function UnitRow({ order, u }: { order: number; u: FinishUnit }) {
  const done = u.finish != null;
  return (
    <div style={{ borderTop: '1px solid var(--border-2)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <ObjId value={u.piece} />
        <span style={{ fontSize: 13 }}><IdentText text={u.label} /></span>
        {u.blocked && <StatusBadge cfg={{ label: 'gesperrt', ...TONE.danger }} />}
        {done && <StatusBadge cfg={{ label: joined([targetWord(u.target), u.day ? day(u.day) : null]), ...TONE.done }} />}
        {(u.conformity_needed || u.conformity !== 'none') && <StatusBadge cfg={KE_CFG[u.conformity]} />}
        {u.conformity_doc != null && <ObjId value={u.conformity_doc} />}
      </div>
      {done ? <Undo order={order} u={u} /> : <Finish order={order} u={u} />}
      {!done && u.conformity_needed && !u.conformity_problem && (
        <Conformity order={order} u={u} />
      )}
    </div>
  );
}

/** «Abschliessen» – mit Scan, oder ohne Scan mit Grund (Pflicht bei Rückverfolgung). */
function Finish({ order, u }: { order: number; u: FinishUnit }) {
  const scan = useScan();
  const nav = useErpNav();
  const act = useAction('Nicht abgeschlossen.');
  const [picked, setPicked] = useState<string | null>(null);
  const target = finishTarget(u.targets, picked);
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const go = (scanned: boolean) => void act.run(async () => {
    await api.finishPiece(order, { piece: u.piece, target: target as Parameters<typeof api.finishPiece>[1]['target'], scanned, reason: reason.trim() || null });
    setAsking(false);
  }, (e) => { if (e instanceof ApiError && e.field === 'reason') setAsking(true); });
  const viaScan = () => scan({
    steps: [{ label: 'Stück', kind: 'object', expected: u.piece }],
    onComplete: (ids, via) => { if (ids[0] === u.piece) go(via === 'scan'); },
  });
  const held = !u.blocked && u.problem;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {u.targets.length > 1 && (
        <Segmented value={target} onChange={setPicked}
          options={u.targets.map((t) => ({ value: t, label: targetWord(t) ?? t }))} />
      )}
      {held && <Quiet>{u.problem}{u.locked && ' Soll es trotzdem weg: am Stück umlagern, mit Grund.'}</Quiet>}
      {u.hold && (
        <Steady>
          <Quiet>{u.hold}</Quiet>
          <ActionButton icon={LockOpen} label="Zur Sperre" tone="primary" height={ACT_H.main} onClick={() => nav?.(u.piece, 'sperre')} />
        </Steady>
      )}
      {!held && (
        <Steady>
          <ActionButton icon={ScanLine} label={`Abschliessen: ${targetWord(target) ?? ''}`} tone={u.hold ? undefined : 'primary'} worded
            height={ACT_H.main} disabled={act.busy} onClick={viaScan} />
          <ActionButton icon={asking ? X : PenLine} label={asking ? 'Schliessen' : 'Ohne Scan'} worded height={ACT_H.main} disabled={act.busy} onClick={() => setAsking(!asking)} />
        </Steady>
      )}
      {asking && !held && (
        <div className="erp-box">
          <Field name="reason" label="Warum ohne Scan?" value={reason} onChange={setReason} maxLength={500}
            required={u.trace === 'single' || u.trace === 'lot'}
            info="Pflicht bei einem Stück mit Rückverfolgung." />
          <Steady>
            <ActionButton icon={Check} label="Abschliessen" tone="primary" height={ACT_H.main} disabled={act.busy}
              onClick={() => go(false)} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function Undo({ order, u }: { order: number; u: FinishUnit }) {
  const act = useAction('Nicht zurückgenommen.');
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  if (u.undo_problem) return <Quiet>{u.undo_problem}</Quiet>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Steady>
        <ActionButton icon={asking ? X : Undo2} label={asking ? 'Schliessen' : 'Zurücknehmen'} worded disabled={act.busy} onClick={() => setAsking(!asking)} />
      </Steady>
      {asking && (
        <div className="erp-box">
          <Field name="reason" label="Warum zurücknehmen?" value={reason} onChange={setReason} maxLength={500} required />
          <Steady>
            <ActionButton icon={Undo2} label="Zurücknehmen" tone="primary" height={ACT_H.main}
              disabled={act.busy || !reason.trim()}
              onClick={() => void act.run(async () => { await api.undoFinish(order, u.finish ?? 0, reason.trim()); })} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Ein Papier erstellen – mit sichtbarem Wort: am Blatt-Symbol allein ist nicht zu sehen, welches. */
const WORDED = 'erp-actbtn erp-actbtn-worded erp-actbtn-neutral';

/** Steht nur da, wenn sie jetzt erstellt werden kann; was vorher fehlt, sagt der Satz des Schlusses. */
function Conformity({ order, u }: { order: number; u: FinishUnit }) {
  const act = useAction('Nicht erstellt.');
  const [language, setLanguage] = useState<Language>('de');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div>
        <span className="erp-lab">Sprache der Konformitätserklärung</span>
        <Segmented value={language} onChange={(v) => setLanguage(v as Language)} options={LANGUAGE_OPTIONS}
          tip="Die Pflichtsätze stehen in dieser Sprache, Angaben und Normen so wie in der Mappe." />
      </div>
      <Steady>
        <button type="button" className={WORDED} disabled={act.busy}
          onClick={() => void act.run(async () => { await api.makeConformity(order, u.piece, language); })}>
          <FileText size={15} aria-hidden /> Konformitätserklärung erstellen
        </button>
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Befunde ohne Nachweis (R47) – bestätigen mit Grund, nie wer es machte. */
function Findings({ order, data }: { order: number; data: OrderFinish }) {
  if (!data.findings.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, borderTop: '1px solid var(--border-2)', paddingTop: 10 }}>
      <span className="ix-micro">Ohne Nachweis gemacht</span>
      {data.findings.map((f) => <Finding key={`${f.fact}-${f.by}`} order={order} f={f} />)}
    </div>
  );
}

function Finding({ order, f }: { order: number; f: OrderFinish['findings'][number] }) {
  const act = useAction('Nicht bestätigt.');
  const [reason, setReason] = useState('');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <span style={{ fontSize: 13 }}><IdentText text={joined([`${f.step}. ${f.what}`, f.piece != null ? formatObjectId(f.piece) : null, f.by])} /></span>
      <Field name="reason" label="Warum es trotzdem gut ist" value={reason} onChange={setReason} maxLength={500} />
      <Steady>
        <ActionButton icon={ShieldCheck} label="Bestätigen" disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(async () => { await api.confirmProof(order, f.fact, reason.trim()); })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Lieferschein (immer zum Kunden) und Prüfprotokoll (wenn die Vorlage es wählt). */
function Papers({ order, data }: { order: number; data: OrderFinish }) {
  const act = useAction('Nicht erstellt.');
  const protocol = data.papers.includes('protocol');
  if (!data.deliveries.length && !data.delivery_due.length && !protocol) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, borderTop: '1px solid var(--border-2)', paddingTop: 10 }}>
      <span className="ix-micro">Papiere</span>
      {data.deliveries.map((p) => (
        <span key={p.number} style={{ display: 'inline-flex', gap: 8, fontSize: 13 }}>
          <ObjId value={p.number} /> Lieferschein {p.n} | {p.pieces.length} Stück
        </span>
      ))}
      {data.protocols.map((p) => (
        <span key={p.number} style={{ display: 'inline-flex', gap: 8, fontSize: 13 }}>
          <ObjId value={p.number} /> Prüfprotokoll {p.n} | {p.pieces.length} Stück
        </span>
      ))}
      <Steady>
        {data.delivery_due.length > 0 && (
          <button type="button" className={WORDED} disabled={act.busy}
            onClick={() => void act.run(async () => { await api.finishPaper(order, 'delivery'); })}>
            <FileText size={15} aria-hidden /> Lieferschein erstellen
          </button>
        )}
        {protocol && !data.protocol_problem && (
          <button type="button" className={WORDED} disabled={act.busy}
            onClick={() => void act.run(async () => { await api.finishPaper(order, 'protocol'); })}>
            <FileText size={15} aria-hidden /> Prüfprotokoll erstellen
          </button>
        )}
      </Steady>
      {protocol && data.protocol_problem && <Quiet>{data.protocol_problem}</Quiet>}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
