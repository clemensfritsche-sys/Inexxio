'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CalendarCheck, Check, FileText, Flag, PenLine, ScanLine, ShieldCheck, Undo2, X, LockOpen } from 'lucide-react';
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
import { DayField, Field } from '@/components/form/field';
import { LANGUAGE_OPTIONS, type Language } from '@/lib/languages';
import type { FinishUnit, OrderFinish } from '@/types';
import { OrderShip, Shipment, useOrderShipping } from './order-ship';

type ProtocolRow = NonNullable<OrderFinish['protocol_rows']>[number];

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
  const ship = useOrderShipping(order).data;
  // Beide Aufgaben stehen hier: «Abschliessen» und die Bestellung der Website («Versenden»).
  const todo = [...useTodoAt('schluss', order), ...useTodoAt('versand', order)];
  if (data && !data.applies) return null;
  const good = data?.good && data.good in TEMPLATE_WORDS.good
    ? TEMPLATE_WORDS.good[data.good as keyof typeof TEMPLATE_WORDS.good] : null;
  return (
    <Card title="Schluss" icon={Flag} jump anchor="schluss" extra={<TodoChip items={todo} />} fold={{ line: data ? finishText(data.units) : 'wird geladen', parts: ['schluss', 'versand'] }}
      info="Wie jedes Stück den Auftrag verlässt: gut dorthin, wo die Vorlage es will – gesperrt bleibt es bei uns oder geht zum Kunden zurück. Erst wenn jedes Stück abgeschlossen ist, geht die Schlussrechnung.">
      {!data ? <Skeleton lines={3} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {ship?.applies && !ship.problem ? <OrderShip order={order} ship={ship} /> : <>
            {good && <Quiet>Gute Stücke gehen «{good}».</Quiet>}
            {data.units.map((u) => <UnitRow key={u.piece} order={order} u={u} />)}
          </>}
          {ship && <Shipment ship={ship} />}
          <Findings order={order} data={data} />
          <Protocols order={order} data={data} />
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
  const [risk, setRisk] = useState('');
  // Spricht etwas dagegen, geht es nur mit Grund hinaus (U131): zuerst der Satz, dann der Knopf.
  const bold = target === 'customer' || target === 'back' ? u.risk : null;
  const wait = act.busy || (!!bold && !risk.trim());
  const go = (scanned: boolean) => void act.run(async () => {
    await api.finishPiece(order, { piece: u.piece, target: target as Parameters<typeof api.finishPiece>[1]['target'], scanned, reason: reason.trim() || null, risk: (bold && risk.trim()) || null });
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
      {bold && !held && <>
        <Quiet>{bold}</Quiet>
        <Field name="risk" label="Warum geht es trotzdem hinaus?" value={risk} onChange={setRisk} maxLength={500} required
          info="Steht mit Ihrem Namen am Auftrag und am Stück." />
      </>}
      {!held && (
        <Steady>
          <ActionButton icon={ScanLine} label={`Abschliessen: ${targetWord(target) ?? ''}`} tone={u.hold ? undefined : 'primary'} worded
            height={ACT_H.main} disabled={wait} onClick={viaScan} />
          <ActionButton icon={asking ? X : PenLine} label={asking ? 'Schliessen' : 'Ohne Scan'} worded height={ACT_H.main} disabled={act.busy} onClick={() => setAsking(!asking)} />
        </Steady>
      )}
      {asking && !held && (
        <div className="erp-box">
          <Field name="reason" label="Warum ohne Scan?" value={reason} onChange={setReason} maxLength={500}
            required={u.trace === 'single' || u.trace === 'lot'}
            info="Pflicht bei einem Stück mit Rückverfolgung." />
          <Steady>
            <ActionButton icon={Check} label="Abschliessen" tone="primary" height={ACT_H.main} disabled={wait}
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

/**
 * ►► **Prüfprotokolle** (wenn die Vorlage sie wählt) ◄◄ – je Stück ohne geltendes eine Zeile mit «Gültig bis», ein Klick
 * für alle. Vorbelegt ist das Datum nur, wenn der Auftrag die Prüfung des Stücks ist; leer gilt die bisherige Frist weiter.
 */
function Protocols({ order, data }: { order: number; data: OrderFinish }) {
  const [open, setOpen] = useState(false);
  if (!data.papers.includes('protocol')) return null;
  const rows = data.protocol_rows ?? [];
  const due = rows.filter((r) => r.document == null);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, borderTop: '1px solid var(--border-2)', paddingTop: 10 }}>
      <span className="ix-micro">Prüfprotokolle</span>
      {rows.filter((r) => r.document != null).map((r) => <DoneProtocol key={r.piece} order={order} r={r} />)}
      {due.length > 1 && (
        <Steady>
          <ActionButton icon={open ? X : FileText} label={open ? 'Schliessen' : `${due.length} Prüfprotokolle erstellen`} worded
            height={ACT_H.main} onClick={() => setOpen(!open)} />
        </Steady>
      )}
      {(due.length === 1 || (due.length > 1 && open)) && <ProtocolForm key={due.map((r) => r.piece).join()} order={order} rows={due} />}
      {data.protocol_problem && <Quiet>{data.protocol_problem}</Quiet>}
    </div>
  );
}

function DoneProtocol({ order, r }: { order: number; r: ProtocolRow }) {
  const [again, setAgain] = useState(false);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 }}>
        <ObjId value={r.document ?? 0} /> <span>für</span> <ObjId value={r.piece} /> <IdentText text={r.label} />
        <ActionButton icon={again ? X : FileText} label={again ? 'Schliessen' : 'Neu erstellen'} worded onClick={() => setAgain(!again)} />
      </div>
      {again && <ProtocolForm order={order} rows={[r]} onDone={() => setAgain(false)} />}
    </div>
  );
}

/** «Gültig bis» je Stück und ein Knopf – die Abweisung des Servers steht an ihrer Zeile. */
function ProtocolForm({ order, rows, onDone }: { order: number; rows: ProtocolRow[]; onDone?: () => void }) {
  const act = useAction('Nicht erstellt.');
  const [until, setUntil] = useState<Record<number, string>>(() =>
    Object.fromEntries(rows.map((r) => [r.piece, r.exam ? r.proposed ?? '' : ''])));
  const [refusal, setRefusal] = useState<{ field: string; msg: string } | null>(null);
  const set = (piece: number, iso: string) => { setRefusal(null); setUntil((all) => ({ ...all, [piece]: iso })); };
  const make = () => void act.run(async () => {
    setRefusal(null);
    await api.makeProtocols(order, rows.map((r) => ({ piece: r.piece, valid_until: until[r.piece] || null })));
    onDone?.();
  }, (e) => { if (e instanceof ApiError && e.field?.startsWith('rows.')) setRefusal({ field: e.field, msg: e.message }); });
  return (
    <div className="erp-box">
      {rows.map((r, i) => (
        <ProtocolLine key={r.piece} r={r} value={until[r.piece] ?? ''} onChange={(iso) => set(r.piece, iso)}
          error={refusal?.field.startsWith(`rows.${i}.`) ? refusal.msg : null} />
      ))}
      <Steady>
        <ActionButton icon={FileText} label={rows.length > 1 ? 'Alle erstellen' : 'Prüfprotokoll erstellen'} tone="primary" worded
          height={ACT_H.main} disabled={act.busy} onClick={make} />
      </Steady>
      {act.error && !refusal && <ErrorText msg={act.error} />}
    </div>
  );
}

function ProtocolLine({ r, value, onChange, error }: { r: ProtocolRow; value: string; onChange: (iso: string) => void; error: string | null }) {
  const replaces = r.replaces.join(', ');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 }}>
        <ObjId value={r.piece} /> <IdentText text={r.label} />
      </div>
      <DayField name={`valid_until_${r.piece}`} label="Gültig bis" value={value} onChange={onChange} error={error}
        info="Steht auf dem Papier und erinnert als Frist am Stück." />
      {!value && <Quiet>Leer: die bisherige Frist gilt weiter.</Quiet>}
      {value && replaces && <Quiet>Löst ab: {replaces}</Quiet>}
      {r.proposed && value !== r.proposed && (
        <div>
          <ActionButton icon={CalendarCheck} label={`Vorschlag: ${day(r.proposed)}`} worded onClick={() => onChange(r.proposed ?? '')} />
        </div>
      )}
    </div>
  );
}

/** Der Lieferschein (immer zum Kunden) und die erstellten Papiere. */
function Papers({ order, data }: { order: number; data: OrderFinish }) {
  const act = useAction('Nicht erstellt.');
  // Das Protokoll, das gilt, steht bei seinem Stück im Kasten «Prüfprotokolle»; hier nur die übrigen.
  const valid = new Set((data.protocol_rows ?? []).map((r) => r.document));
  const protocols = data.protocols.filter((p) => !valid.has(p.number));
  if (!data.deliveries.length && !data.delivery_due.length && !protocols.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, borderTop: '1px solid var(--border-2)', paddingTop: 10 }}>
      <span className="ix-micro">Papiere</span>
      {data.deliveries.map((p) => (
        <span key={p.number} style={{ display: 'inline-flex', gap: 8, fontSize: 13 }}>
          <ObjId value={p.number} /> Lieferschein {p.n} | {p.pieces.length} Stück
        </span>
      ))}
      {protocols.map((p) => (
        <span key={p.number} style={{ display: 'inline-flex', gap: 8, fontSize: 13 }}>
          <ObjId value={p.number} /> Prüfprotokoll {p.n} | {p.pieces.length} Stück
        </span>
      ))}
      <Steady>
        {data.delivery_due.length > 0 && (
          <button type="button" className={WORDED} disabled={act.busy}
            onClick={() => void act.run(async () => { await api.makeDelivery(order); })}>
            <FileText size={15} aria-hidden /> Lieferschein erstellen
          </button>
        )}
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
