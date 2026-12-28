'use client';

import { useState } from 'react';
import { AlarmClock, Ban, Bell, BellOff, CircleCheck, Clock, TriangleAlert, type LucideIcon } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, refusalOf, type Refusal } from '@/lib/use-action';
import { CREDIT_MODES, FEE_KINDS, INVOICE_STATES, MONEY_STAGES, lookup, type CreditMode, type FeeKind, type InvoiceState as InvoiceStateKey } from '@/lib/vocab';
import { PAPER_WORDS } from '@/lib/mail-draft';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { StatusBadge } from '@/components/erp/fields';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Amount } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import { day } from '@/lib/when';
import { BackButton, PaperButtons, PreviewSheet, unpaidHalt } from './order-offer';
import { ReferenceField, useOfferPaper } from './order-paper';
import { todoChanged } from '@/lib/todo';
import { DraftSheet } from '@/components/erp/document-draft';
import type { CancelIn, CreditIn, IssuedInvoice, Order, OrderMoney as Money } from '@/types';
import { SEP } from '@/lib/words';

/**
 * ►►► **Korrigieren und mahnen am Abschnitt «Geld»** (E5a, `docs/konzept/neubau/
 * e5-korrigieren-mahnen-ausland.md` «Oberfläche»; Aufbau E5 Runde 2 C). ◄◄◄ Der Stand einer Rechnung als
 * Etikett (`invoiceCfg`), die Formulare «Gutschrift», Mahnung und «Auftrag stornieren» (geöffnet in der
 * Zeile der Rechnung bzw. unter «Als Nächstes»), das Etikett «storniert» und der Lieferstopp als Hinweis.
 * Ob etwas geht, sagt der Server (`may_*` mit `*_why`) – die Oberfläche baut keine Regel nach. Jedes
 * Papier wie jedes andere: per Mail («Freigeben und senden» in der Eingabe der Partei), Vorschau ohne
 * Nummer, oder ohne Mail.
 */

const ROW = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } as const;
const FORM = { display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0 4px' } as const;
const GRID = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;

// ─── Stand je Rechnung ───────────────────────────────────────────────────────

/** Ton und Symbol je Stand – gegen die Schlüssel des Servers getippt (ein neuer Stand ist ein Typfehler). */
const STATE_LOOK: Record<InvoiceStateKey, { tone: keyof typeof TONE; icon: LucideIcon }> = {
  // Gelb, nicht rot: rot ist nur der Kopf des Auftrags (E5 Runde 2 C2); das Wort sagt «überfällig».
  overdue: { tone: 'pending', icon: AlarmClock },
  open: { tone: 'pending', icon: Clock },
  settled: { tone: 'done', icon: CircleCheck },
  credited: { tone: 'done', icon: CircleCheck },
  replaced: { tone: 'done', icon: CircleCheck },
};

/** Der Stand einer Rechnung als Etikett mit Wort – vom Server (`state`), die Oberfläche rechnet nichts nach. */
export function invoiceCfg(inv: IssuedInvoice): StatusCfg | null {
  const key = inv.state as InvoiceStateKey | null | undefined;
  const word = key ? lookup(INVOICE_STATES, key) : undefined;
  if (!key || !word) return null;
  return { label: word, ...TONE[STATE_LOOK[key].tone], icon: STATE_LOOK[key].icon };
}

// ─── Gutschrift ──────────────────────────────────────────────────────────────

/** Je Position: Menge ODER Betrag netto (Texte, wie getippt). */
type PerLine = Record<number, { quantity: string; net: string }>;

/** Was der Dienst nimmt – dieselben Werte für Vorschau, Freigabe und Mail. */
function creditBody(inv: IssuedInvoice, mode: CreditMode, perLine: PerLine, perRate: Record<string, string>,
  reason: string): CreditIn {
  return {
    invoice: inv.number, mode, reason: reason.trim(),
    lines: mode !== 'lines' ? [] : Object.entries(perLine)
      .filter(([, v]) => v.quantity.trim() || v.net.trim())
      .map(([line, v]) => ({ line: Number(line), quantity: v.quantity.trim() || null, net: v.net.trim() || null })),
    rates: mode !== 'rates' ? [] : Object.entries(perRate)
      .filter(([, v]) => v.trim()).map(([code, gross]) => ({ code, gross: gross.trim() })),
  };
}

/**
 * Wo eine Abweisung hingehört: der Server nennt den Pfad im Rumpf (`lines.<i>.quantity` · `lines.<i>.net` ·
 * `lines.<i>` · `rates.<i>.gross` · `rates.<i>.code`), hier wird daraus das Feld der Zeile bzw. des Satzes.
 */
function creditFieldOf(field: string | null, body: CreditIn): string | null {
  if (!field) return null;
  const [list, n, part] = field.split('.');
  const i = Number(n);
  if (list === 'lines' && body.lines?.[i]) return `${part === 'net' ? 'net' : 'quantity'}-${body.lines[i].line}`;
  if (list === 'rates' && body.rates?.[i]) return `gross-${body.rates[i].code}`;
  return field === 'reason' ? 'reason' : null;
}

/**
 * **Gutschrift zu einer Rechnung** – Segment «Ganze Rechnung · Je Position · Betrag je Satz» («Je
 * Position» nur an einer Rechnung mit Positionen), der Rest steht daneben; Grund mit Vorschlägen.
 */
export function CreditForm({ order, money, inv, onDone }: { order: Order; money: Money; inv: IssuedInvoice; onDone: () => void }) {
  const qc = useQueryClient();
  const [mode, setMode] = useState<CreditMode>(inv.credit_whole_why ? 'rates' : 'whole');
  const [perLine, setPerLine] = useState<PerLine>({});
  const [perRate, setPerRate] = useState<Record<string, string>>({});
  const [reason, setReason] = useState('');
  const [paper, setPaper] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gutgeschrieben.');
  const mail = useOfferPaper(order);
  // Was die Gutschrift an einer Anzahlung bewirkt – der Satz des Servers, ganz oder zum Teil.
  const effect = mode === 'whole' ? inv.credit_whole : inv.credit_part;
  const body = creditBody(inv, mode, perLine, perRate, reason);
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht gutgeschrieben.'));
  // Die Abweisung steht an ihrem Feld; nur was zu keinem Feld gehört, darunter.
  const placed = refusal ? creditFieldOf(refusal.field, body) : null;
  const errAt = (name: string) => (refusal && placed === name ? refusal.msg : null);
  // Den ersten Satz der Mail sagt der Server (Rest nach der Gutschrift, R81) – vorher gefragt.
  const send = async () => {
    setRefusal(null);
    const res = await run(() => api.creditPreview(order.object_id, body), fail);
    if (res) mail?.({ paper: 'credit', credit: body, lead: res.lead });
  };
  const modes = (Object.keys(CREDIT_MODES) as CreditMode[])
    .filter((m) => (m !== 'lines' || (inv.lines_left?.length ?? 0) > 0) && (m !== 'whole' || !inv.credit_whole_why))
    .map((m) => ({ value: m, label: CREDIT_MODES[m] }));
  const look = async () => {
    setRefusal(null);
    const res = await run(() => api.creditPreview(order.object_id, body), fail);
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    setRefusal(null);
    const res = await run(() => api.issueCredit(order.object_id, body), fail);
    if (res) { void qc.invalidateQueries({ queryKey: qk.orderMoney(order.object_id) }); onDone(); }
  };
  return (
    <div style={FORM}>
      <Segmented value={mode} onChange={(v) => setMode(v as CreditMode)} options={modes} />
      <CreditAmounts inv={inv} mode={mode} currency={money.currency}
        perLine={perLine} setPerLine={setPerLine} perRate={perRate} setPerRate={setPerRate} errAt={errAt} />
      {effect && <Quiet>{effect}</Quiet>}
      {inv.credit_whole_why && <Quiet>{inv.credit_whole_why}</Quiet>}
      <Segmented value={reason} onChange={setReason} options={(money.credit_reasons ?? []).map((r) => ({ value: r, label: r }))} />
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required
        info="Steht auf dem Papier – die Partei muss die Minderung verstehen."
        error={errAt('reason')} />
      {!reason.trim() ? <Quiet>Zuerst den Grund angeben.</Quiet> : (
        <PaperButtons word={PAPER_WORDS.credit} busy={busy} onBack={onDone}
          send="Gutschrift senden" issue="Ohne Mail freigeben" sure="Endgültig freigeben – Nummer ziehen"
          onMail={mail && (() => void send())} onLook={() => void look()} onIssue={() => void issue()} />
      )}
      {!reason.trim() && <div><BackButton onClick={onDone} /></div>}
      {refusal && placed === null && <ErrorText msg={refusal.msg} />}
      {paper !== null && <PreviewSheet word={PAPER_WORDS.credit} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}

/** Die Beträge je Form: ganz = der Rest je Satz (nur gezeigt), je Position Menge oder Betrag, je Satz brutto. */
function CreditAmounts({ inv, mode, currency, perLine, setPerLine, perRate, setPerRate, errAt }: {
  inv: IssuedInvoice; mode: CreditMode; currency: string;
  perLine: PerLine; setPerLine: (v: PerLine) => void;
  perRate: Record<string, string>; setPerRate: (v: Record<string, string>) => void;
  errAt: (name: string) => string | null;
}) {
  if (mode === 'whole') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 2, fontSize: 13, color: 'var(--fg-2)' }}>
        {(inv.credit_left ?? []).map((l) => (
          <span key={l.code}>{l.word} {Number(l.rate)} %{SEP}<Amount value={l.gross} currency={currency} size={13} weight={600} /></span>
        ))}
      </div>
    );
  }
  if (mode === 'lines') {
    const set = (line: number, k: 'quantity' | 'net', v: string) =>
      setPerLine({ ...perLine, [line]: { ...(perLine[line] ?? { quantity: '', net: '' }), [k]: v } });
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {(inv.lines_left ?? []).map((l) => (
          <div key={l.line}>
            <Label>{l.pos}{SEP}{l.text}</Label>
            <div style={GRID}>
              <Field name={`quantity-${l.line}`} label="Menge" value={perLine[l.line]?.quantity ?? ''} decimals={3}
                onChange={(v) => set(l.line, 'quantity', v)} info={`Noch gutschreibbar: ${l.quantity} ${l.unit}. Menge ODER Betrag.`}
                error={errAt(`quantity-${l.line}`)} />
              <Field name={`net-${l.line}`} label="Betrag netto" value={perLine[l.line]?.net ?? ''} decimals={2} currency={currency}
                onChange={(v) => set(l.line, 'net', v)} info={`Noch gutschreibbar: ${currency} ${l.net} netto.`}
                error={errAt(`net-${l.line}`)} />
            </div>
          </div>
        ))}
      </div>
    );
  }
  return (
    <div style={GRID}>
      {(inv.credit_left ?? []).map((l) => (
        <Field key={l.code} name={`gross-${l.code}`} label={`Brutto ${l.word} ${Number(l.rate)} %`} decimals={2} currency={currency}
          value={perRate[l.code] ?? ''} onChange={(v) => setPerRate({ ...perRate, [l.code]: v })}
          info={`Höchstens ${currency} ${l.gross} brutto.`} error={errAt(`gross-${l.code}`)} />
      ))}
    </div>
  );
}

// ─── Mahnung ─────────────────────────────────────────────────────────────────

/** **Mahnen** – die nächste Stufe; ihr Satz vom Server geht als Text in die Mail (der Mensch sendet, M5). */
export function ReminderForm({ order, inv, onDone }: { order: Order; inv: IssuedInvoice; onDone: () => void }) {
  const qc = useQueryClient();
  const [paper, setPaper] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht gemahnt.');
  const mail = useOfferPaper(order);
  const next = inv.reminder!;
  const body = { invoice: inv.number };
  const look = async () => {
    const res = await run(() => api.reminderPreview(order.object_id, body));
    if (res) setPaper(res.html);
  };
  const issue = async () => {
    const res = await run(() => api.issueReminder(order.object_id, body));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); onDone(); }
  };
  return (
    <div style={FORM}>
      {next.lead && <Quiet>«{next.lead}»</Quiet>}
      <PaperButtons word={next.word} busy={busy} send={`${next.word} senden`} onBack={onDone}
        onMail={mail && (() => mail({ paper: 'reminder', reminder: inv.number, word: next.word, lead: next.lead }))}
        onLook={() => void look()} onIssue={() => void issue()} />
      {error && <ErrorText msg={error} />}
      {paper !== null && <PreviewSheet word={next.word} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}

/** **«Nicht mahnen bis»** – ein Tag mit Grund; bis dahin ruhen Mahnung und Betreibung, offen bleibt die Rechnung. */
export function PauseForm({ order, inv, onDone }: { order: Order; inv: IssuedInvoice; onDone: () => void }) {
  const qc = useQueryClient();
  const [until, setUntil] = useState('');
  const [reason, setReason] = useState('');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gespeichert.');
  const at = (name: string) => (refusal && refusal.field === name ? refusal.msg : null);
  const go = async () => {
    setRefusal(null);
    const res = await run(() => api.pauseReminders(order.object_id, { invoice: inv.number, until, reason: reason.trim() }),
      (e) => setRefusal(refusalOf(e, 'Nicht gespeichert.')));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); todoChanged(); onDone(); }
  };
  return (
    <div style={FORM}>
      <div style={GRID}>
        <DayField name="until" label="Nicht mahnen bis" value={until} onChange={setUntil} error={at('until')} />
        <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required
          placeholder="Zahlung in drei Raten vereinbart" info="Intern, steht an der Rechnung." error={at('reason')} />
      </div>
      <div style={ROW}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !until || !reason.trim()}
          onClick={() => void go()}><BellOff size={14} /> Nicht mahnen</button>
        <BackButton onClick={onDone} />
      </div>
      {refusal && !at('until') && !at('reason') && <ErrorText msg={refusal.msg} />}
    </div>
  );
}

/** Der Satz «Nicht mahnen bis …» an einer Rechnung und der Weg zurück. */
export function Paused({ order, inv }: { order: Order; inv: IssuedInvoice }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht gespeichert.');
  const go = async () => {
    const res = await run(() => api.pauseReminders(order.object_id, { invoice: inv.number }));
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res); todoChanged(); }
  };
  return (
    <div style={ROW}>
      <span>Nicht mahnen bis {day(inv.paused_until!)}: «{inv.pause_reason}»</span>
      {inv.may_pause && (
        <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ height: 30 }} disabled={busy}
          onClick={() => void go()}><Bell size={13} /> Wieder mahnen</button>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

// ─── Am Auftrag: storniert, Lieferstopp, stornieren ──────────────────────────

/** **Storniert** als Etikett mit Wort, daneben «Storniert am …»; dazu der Lieferstopp als Hinweis (R75). */
export function MoneyNotes({ money }: { money: Money }) {
  const hints = [money.sample_hint, money.delivery_hint].filter((h): h is string => !!h);
  if (!money.cancelled && !hints.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {money.cancelled && (
        // Der Satz «Storniert am …» steht oben am Auftrag (`OrderOut.lock`); hier das Etikett.
        <div style={ROW} data-tip={money.cancelled_words ?? undefined}>
          <StatusBadge cfg={{ label: MONEY_STAGES.cancelled, color: 'var(--fg-2)', bg: 'var(--bg-3)', icon: Ban }} size={11} />
        </div>
      )}
      {hints.map((h) => (
        <div key={h} role="note" style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 13, color: 'var(--fg-2)' }}>
          <TriangleAlert size={15} aria-hidden style={{ flex: 'none', marginTop: 2, color: 'var(--warning)' }} />
          <span>{h}</span>
        </div>
      ))}
    </div>
  );
}

const FEE = [{ value: 'none', label: 'Ohne Stornogebühr' }, { value: 'fee', label: 'Mit Stornogebühr' }];
/** Der Name des Knopfs je Rechtsgrund – der ganze Satz kommt vom Server (`FEE_KINDS`). */
const FEE_KIND_LABEL: Record<FeeKind, string> = { remuneration: 'Vergütung (mit MWST)', damages: 'Annullierungsentschädigung (ohne MWST)' };
/** Wann welcher Rechtsgrund – im Hover am Knopf (R1, Inhaber 20.12.2026: keine Prüfung, der Mensch entscheidet). */
const FEE_KIND_TIP: Record<FeeKind, string> = {
  remuneration: 'Für Arbeit, die schon geleistet ist – mit der MWST der Leistung.',
  damages: 'Nur, wenn der Kunde vor der Ablieferung zurücktritt und es nicht um geleistete Arbeit geht (die ist Vergütung). Nicht bei Privatkunden in der EU während der Widerrufsfrist.',
};

/**
 * Grund (intern), Schalter «Mit Stornogebühr» (Text, Betrag netto, **Rechtsgrund als Knöpfe ohne
 * Vorbelegung** – die Vergütung mit dem Code der Leistung (`fee_codes`; Knöpfe nur bei mehr als einem);
 * die Annullierungsentschädigung ohne MWST, immer wählbar – wann sie passt, sagt der Hover am Knopf;
 * E5 Runde 2 A1, R1), Vorschau aller Papiere.
 */
export function CancelForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const known = new Map(Object.values(money.codes).flat().map((c) => [c.code, c]));
  const codes = (money.fee_codes ?? []).map((k) => known.get(k) ?? { code: k, word: k, rate: '0' });
  const kinds = Object.keys(FEE_KINDS) as FeeKind[];
  const [reason, setReason] = useState('');
  const [withFee, setWithFee] = useState('none');
  const [text, setText] = useState('Stornogebühr');
  const [net, setNet] = useState('');
  const [damages, setDamages] = useState('');
  const [kind, setKind] = useState<FeeKind | ''>('');
  const [code, setCode] = useState('');
  const [reference, setReference] = useState(money.reference ?? '');
  const [papers, setPapers] = useState<string[] | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht storniert.');
  const mail = useOfferPaper(order);
  // Der erste Auftrag trägt die Kette: mit ihm endet sie (`services/loops.chains`).
  const loop = useQuery({ queryKey: qk.orderLoop(order.object_id), meta: { what: 'Wiederholung' },
    queryFn: ({ signal }) => api.orderLoop(order.object_id, { signal }) }).data;
  const body: CancelIn = { reason: reason.trim(),
    fee: withFee === 'fee' ? { text: text.trim(), net: net.trim(), kind: kind || null,
      tax_code: kind === 'remuneration' ? (codes.length === 1 ? codes[0].code : code || null) : null,
      damages: kind === 'remuneration' ? damages.trim() || null : null, reference: reference.trim() || null } : null };
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht storniert.'));
  const at = (f: string) => (refusal?.field === f || refusal?.field === `fee.${f}` ? refusal.msg : null);
  const look = async () => {
    setRefusal(null);
    const res = await run(() => api.cancelPreview(order.object_id, body), fail);
    if (res) setPapers((res.papers ?? []).map((p) => p.html));
  };
  // Den ersten Satz der Mail sagt der Server (welche Papiere, `{papers}`) – vorher gefragt.
  const send = async () => {
    setRefusal(null);
    const res = await run(() => api.cancelPreview(order.object_id, body), fail);
    if (res) mail?.({ paper: 'cancel', cancel: body, lead: res.lead });
  };
  // «Stornieren und senden» nur, wenn ein Papier entsteht: eine Gutschrift oder die Stornogebühr.
  const papered = withFee === 'fee' || (money.cancel_credits ?? 0) > 0;
  const cancel = async () => {
    setRefusal(null);
    const res = await run(() => api.cancelOrder(order.object_id, body), fail);
    if (res) { qc.setQueryData(qk.orderMoney(order.object_id), res.money); onDone(); }
  };
  return (
    <div style={FORM}>
      {loop?.root === order.object_id && !loop.ended && (
        <span role="note" style={{ fontSize: 13, color: 'var(--warning)' }}>
          Das ist der erste Auftrag der Wiederholung: mit ihm endet sie ganz. Schon angelegte Aufträge bleiben.
        </span>
      )}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required autoFocus
        info="Intern – auf den Gutschriften steht «Storno»." error={at('reason')} />
      {(money.billing !== 'none' || money.invoices.length > 0) && (
        <div style={{ maxWidth: 360 }}><Segmented value={withFee} onChange={setWithFee} options={FEE} /></div>
      )}
      {withFee === 'fee' && (
        <>
          <div style={GRID}>
            <Field name="fee_text" label="Text" value={text} onChange={setText} maxLength={500} required error={at('text')} />
            <Field name="fee_net" label="Betrag netto" value={net} onChange={setNet} decimals={2} currency={money.currency}
              required error={at('net')} />
          </div>
          <div>
            <Label missing={!kind}>Rechtsgrund</Label>
            <Segmented value={kind} onChange={(v) => setKind(v as FeeKind)}
              options={kinds.map((k) => ({ value: k, label: FEE_KIND_LABEL[k], tip: FEE_KIND_TIP[k] }))} />
            <Quiet>{kind ? FEE_KIND_TIP[kind] : 'Wählen: Vergütung oder Annullierungsentschädigung – davon hängt die MWST ab.'}</Quiet>
            {at('kind') && <ErrorText msg={at('kind') ?? ''} />}
          </div>
          {kind === 'remuneration' && codes.length > 1 && (
            <div>
              <Label missing={!code}>Steuercode</Label>
              <Segmented value={code} onChange={setCode}
                options={codes.map((c) => ({ value: c.code, label: `${c.word} ${Number(c.rate)} %` }))} />
              {at('tax_code') && <ErrorText msg={at('tax_code') ?? ''} />}
            </div>
          )}
          {kind === 'remuneration' && (
            <Field name="fee_damages" label="Dazu Annullierungsentschädigung netto" value={damages} onChange={setDamages} decimals={2} currency={money.currency}
              info="Freiwillig, ohne MWST: nach unseren AGB (Ziffer 12.2) 10 % vom Nettopreis der Leistung, die wir nicht mehr ausführen. Zusammen nie mehr als der vereinbarte Preis."
              error={at('damages')} />
          )}
          <ReferenceField value={reference} onChange={setReference} />
        </>
      )}
      {!reason.trim() ? <Quiet>Zuerst den Grund angeben.</Quiet> : (
        <PaperButtons word={PAPER_WORDS.cancel} busy={busy} onBack={onDone} halt={withFee === 'fee' ? unpaidHalt(money) : null}
          send="Stornieren und senden" issue={papered ? 'Ohne Mail stornieren' : 'Stornieren'} sure="Endgültig stornieren"
          onMail={papered && mail ? () => void send() : undefined} onLook={() => void look()} onIssue={() => void cancel()} />
      )}
      {!reason.trim() && <div><BackButton onClick={onDone} /></div>}
      {refusal && !['reason', 'fee.text', 'fee.net', 'fee.kind', 'fee.tax_code', 'fee.damages', 'text', 'net'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      {papers !== null && (papers.length
        ? <PreviewSheet word={PAPER_WORDS.cancel} html={papers} onClose={() => setPapers(null)} />
        : <Quiet>Der Storno stellt kein Papier – es gibt nichts gutzuschreiben.</Quiet>)}
    </div>
  );
}

/** **Zahlungsbefehl ablegen** – der Entwurf eines Dokuments im Feld `money.collection` der Rechnung. */
export function CollectSheet({ order, inv, onDone }: { order: Order; inv: IssuedInvoice; onDone: () => void }) {
  if (!inv.collect_part) return null;
  return (
    <DraftSheet onCancel={onDone}
      seed={{ source: 'scan', art: 'Zahlungsbefehl',
              target: { object_id: order.object_id, part: inv.collect_part, field: 'money.collection', extra: {},
                        label: 'Betreibung' } }}
      onFiled={() => { onDone(); todoChanged(); }} />
  );
}
