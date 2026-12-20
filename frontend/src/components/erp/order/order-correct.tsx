'use client';

import { useState } from 'react';
import { AlarmClock, Ban, CircleCheck, Clock, Gavel, Mail, ReceiptText, TriangleAlert, Undo2, type LucideIcon } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day } from '@/lib/when';
import { CREDIT_MODES, FEE_KINDS, INVOICE_STATES, MONEY_STAGES, lookup, type CreditMode, type FeeKind, type InvoiceState as InvoiceStateKey } from '@/lib/vocab';
import { PAPER_WORDS } from '@/lib/mail-draft';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { todoChanged } from '@/lib/todo';
import { StatusBadge } from '@/components/erp/fields';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { DraftSheet } from '@/components/erp/document-draft';
import { Amount } from '@/components/erp/ui/ledger';
import { Field } from '@/components/form/field';
import { PaperButtons, PreviewSheet } from './order-offer';
import { useOfferPaper } from './order-paper';
import type { CancelIn, CreditIn, IssuedInvoice, Order, OrderMoney as Money } from '@/types';

/**
 * ►►► **Korrigieren und mahnen am Abschnitt «Geld»** (E5a, `docs/konzept/neubau/
 * e5-korrigieren-mahnen-ausland.md` «Oberfläche»). ◄◄◄ Je Rechnung ihr Stand (offen · überfällig ·
 * beglichen · gutgeschrieben, fällig, Mahnungen) und leise «Gutschrift» und die nächste Mahnstufe; am
 * Auftrag «Auftrag stornieren» (leise, unten), das Etikett «storniert» und der Lieferstopp als Hinweis.
 * Ob etwas geht, sagt der Server (`may_*` mit `*_why`) – die Oberfläche baut keine Regel nach. Jedes
 * Papier wie jedes andere: per Mail («Freigeben und senden» in der Eingabe der Partei), Vorschau ohne
 * Nummer, oder ohne Mail.
 */

type Refusal = { field: string | null; msg: string } | null;
const refusalOf = (e: unknown, fallback: string): Refusal =>
  ({ field: e instanceof ApiError ? e.field ?? null : null, msg: e instanceof Error ? e.message : fallback });

const ROW = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } as const;
const FORM = { display: 'flex', flexDirection: 'column', gap: 12, padding: '12px 0 4px' } as const;
const GRID = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
const LEISE = { border: 0, background: 'none', padding: '4px 0', cursor: 'pointer', fontSize: 12,
  color: 'var(--accent)', display: 'inline-flex', alignItems: 'center', gap: 4 } as const;

// ─── Stand je Rechnung ───────────────────────────────────────────────────────

/** Ton und Symbol je Stand – gegen die Schlüssel des Servers getippt (ein neuer Stand ist ein Typfehler). */
const STATE_LOOK: Record<InvoiceStateKey, { tone: keyof typeof TONE; icon: LucideIcon }> = {
  overdue: { tone: 'danger', icon: AlarmClock },
  open: { tone: 'pending', icon: Clock },
  settled: { tone: 'done', icon: CircleCheck },
  credited: { tone: 'done', icon: CircleCheck },
};

/** Der Stand einer Rechnung als Etikett mit Wort – vom Server (`state`), die Oberfläche rechnet nichts nach. */
function invoiceCfg(inv: IssuedInvoice): StatusCfg | null {
  const key = inv.state as InvoiceStateKey | null | undefined;
  const word = key ? lookup(INVOICE_STATES, key) : undefined;
  if (!key || !word) return null;
  return { label: word, ...TONE[STATE_LOOK[key].tone], icon: STATE_LOOK[key].icon };
}

/** Was eine Rechnung ausser ihrer Zeile sagt: Stand, fällig, offen, gutgeschrieben, gestellte Mahnungen. */
function InvoiceState({ inv, currency }: { inv: IssuedInvoice; currency: string }) {
  const cfg = invoiceCfg(inv);
  const owed = inv.state === 'open' || inv.state === 'overdue';
  return (
    <span style={{ display: 'inline-flex', flexWrap: 'wrap', alignItems: 'center', gap: '4px 10px', minWidth: 0 }}>
      {cfg && <StatusBadge cfg={cfg} size={10} />}
      {inv.due && owed && (
        <span style={inv.overdue ? { color: 'var(--danger)' } : undefined}>
          {inv.overdue ? 'fällig seit' : 'fällig am'} {day(inv.due)}</span>
      )}
      {owed && inv.open !== inv.gross && (
        <span>offen <Amount value={inv.open} currency={currency} size={12} weight={500} /></span>
      )}
      {Number(inv.credited ?? 0) > 0 && (
        <span>gutgeschrieben <Amount value={inv.credited} currency={currency} size={12} weight={500} /></span>
      )}
      {(inv.reminders ?? []).map((r) => (
        <span key={r.level} data-tip={`Neue Frist bis ${day(r.pay_until)}`}>
          {r.word} {r.document_object_id != null ? <ObjId value={r.document_object_id} mono={false} /> : null}
        </span>
      ))}
    </span>
  );
}

type Open = 'credit' | 'remind' | 'collect' | null;

/**
 * **Eine Rechnung in der Liste der Geldereignisse** – ihr Stand und die leisen Knöpfe: «Gutschrift»
 * (nur wenn sie geht) und die nächste Mahnstufe («Zahlungserinnerung» · «2. Mahnung» · «Letzte
 * Mahnung»; gibt es sie, aber noch nicht heute, gesperrt mit dem Satz des Servers – «… ab dem …»).
 */
export function InvoiceExtras({ order, money, inv }: { order: Order; money: Money; inv: IssuedInvoice }) {
  const [open, setOpen] = useState<Open>(null);
  const toggle = (o: Exclude<Open, null>) => setOpen((now) => (now === o ? null : o));
  const next = inv.reminder;
  return (
    <>
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', fontSize: 12, color: 'var(--fg-3)' }}>
        <InvoiceState inv={inv} currency={money.currency} />
        <span style={{ marginLeft: 'auto', display: 'inline-flex', gap: 14, flex: 'none' }}>
          {inv.may_credit && (
            <button type="button" style={LEISE} aria-pressed={open === 'credit'} onClick={() => toggle('credit')}
              data-tip="Die Rechnung ganz oder teilweise mindern – mit Grund, als eigenes Papier">
              <ReceiptText size={12} /> Gutschrift</button>
          )}
          {next && (
            <span data-tip={inv.may_remind ? undefined : inv.remind_why ?? undefined} className="inline-flex">
              <button type="button" style={{ ...LEISE, ...(inv.may_remind ? {} : { color: 'var(--fg-4)', cursor: 'default' }) }}
                disabled={!inv.may_remind} aria-pressed={open === 'remind'} onClick={() => toggle('remind')}>
                <Mail size={12} /> {next.word}</button>
            </span>
          )}
          {inv.may_collect && inv.collect_part && (
            <button type="button" style={LEISE} aria-pressed={open === 'collect'} onClick={() => toggle('collect')}
              data-tip="Dreimal gemahnt, die Frist ist vorbei – den Zahlungsbefehl scannen oder als Datei ablegen">
              <Gavel size={12} /> Zahlungsbefehl ablegen</button>
          )}
        </span>
      </div>
      {open === 'credit' && inv.may_credit && (
        <CreditForm order={order} money={money} inv={inv} onDone={() => setOpen(null)} />
      )}
      {open === 'remind' && inv.may_remind && next && (
        <ReminderForm order={order} inv={inv} onDone={() => setOpen(null)} />
      )}
      {open === 'collect' && inv.collect_part && (
        <DraftSheet onCancel={() => setOpen(null)}
          seed={{ source: 'scan', art: 'Zahlungsbefehl',
                  target: { object_id: order.object_id, part: inv.collect_part, field: 'money.collection', extra: {},
                            label: 'Betreibung' } }}
          onFiled={() => { setOpen(null); todoChanged(); }} />
      )}
    </>
  );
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
function CreditForm({ order, money, inv, onDone }: { order: Order; money: Money; inv: IssuedInvoice; onDone: () => void }) {
  const qc = useQueryClient();
  const [mode, setMode] = useState<CreditMode>('whole');
  const [perLine, setPerLine] = useState<PerLine>({});
  const [perRate, setPerRate] = useState<Record<string, string>>({});
  const [reason, setReason] = useState('');
  const [paper, setPaper] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gutgeschrieben.');
  const mail = useOfferPaper(order);
  const body = creditBody(inv, mode, perLine, perRate, reason);
  const fail = (e: unknown) => setRefusal(refusalOf(e, 'Nicht gutgeschrieben.'));
  // Die Abweisung steht an ihrem Feld; nur was zu keinem Feld gehört, darunter.
  const placed = refusal ? creditFieldOf(refusal.field, body) : null;
  const errAt = (name: string) => (refusal && placed === name ? refusal.msg : null);
  // Den ersten Satz der Mail sagt der Server (Rest nach der Gutschrift, R81) – vorher gefragt.
  const send = async () => {
    setRefusal(null);
    const res = await run(() => api.creditPreview(order.object_id, body), fail);
    if (res) mail({ paper: 'credit', credit: body, lead: res.lead });
  };
  const modes = (Object.keys(CREDIT_MODES) as CreditMode[])
    .filter((m) => m !== 'lines' || (inv.lines_left?.length ?? 0) > 0)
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
      <Segmented value={reason} onChange={setReason} options={(money.credit_reasons ?? []).map((r) => ({ value: r, label: r }))} />
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required
        info="Steht auf dem Papier – die Partei muss die Minderung verstehen."
        error={errAt('reason')} />
      {!reason.trim() ? <Quiet>Zuerst den Grund angeben.</Quiet> : (
        <PaperButtons word={PAPER_WORDS.credit} main={false} busy={busy}
          send="Gutschrift senden" issue="Ohne Mail freigeben" sure="Endgültig freigeben – Nummer ziehen"
          onMail={() => void send()} onLook={() => void look()} onIssue={() => void issue()} />
      )}
      {refusal && placed === null && <ErrorText msg={refusal.msg} />}
      <div><button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button></div>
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
          <span key={l.code}>{l.word} {Number(l.rate)} % · <Amount value={l.gross} currency={currency} size={13} weight={600} /></span>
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
            <Label>{l.pos} · {l.text}</Label>
            <div style={GRID}>
              <Field name={`quantity-${l.line}`} label="Menge" value={perLine[l.line]?.quantity ?? ''} decimals={3}
                onChange={(v) => set(l.line, 'quantity', v)} info={`Noch gutschreibbar: ${l.quantity} ${l.unit}. Menge ODER Betrag.`}
                error={errAt(`quantity-${l.line}`)} />
              <Field name={`net-${l.line}`} label={`Betrag netto (${currency})`} value={perLine[l.line]?.net ?? ''} decimals={2}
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
        <Field key={l.code} name={`gross-${l.code}`} label={`Brutto ${l.word} ${Number(l.rate)} %`} decimals={2}
          value={perRate[l.code] ?? ''} onChange={(v) => setPerRate({ ...perRate, [l.code]: v })}
          info={`Höchstens ${currency} ${l.gross} brutto.`} error={errAt(`gross-${l.code}`)} />
      ))}
    </div>
  );
}

// ─── Mahnung ─────────────────────────────────────────────────────────────────

/** **Mahnen** – die nächste Stufe; ihr Satz vom Server geht als Text in die Mail (der Mensch sendet, M5). */
function ReminderForm({ order, inv, onDone }: { order: Order; inv: IssuedInvoice; onDone: () => void }) {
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
      <PaperButtons word={next.word} main={false} busy={busy} send={`${next.word} senden`}
        onMail={() => mail({ paper: 'reminder', reminder: inv.number, word: next.word, lead: next.lead })}
        onLook={() => void look()} onIssue={() => void issue()} />
      {error && <ErrorText msg={error} />}
      <div><button type="button" className="erp-actbtn" onClick={onDone}>Zurück</button></div>
      {paper !== null && <PreviewSheet word={next.word} html={paper} onClose={() => setPaper(null)} />}
    </div>
  );
}

// ─── Am Auftrag: storniert, Lieferstopp, stornieren ──────────────────────────

/** **Storniert** als Etikett mit Wort, daneben «Storniert am …»; dazu der Lieferstopp als Hinweis (R75). */
export function MoneyNotes({ money }: { money: Money }) {
  if (!money.cancelled && !money.delivery_hint) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {money.cancelled && (
        // Der Satz «Storniert am …» steht oben am Auftrag (`OrderOut.lock`); hier das Etikett.
        <div style={ROW} data-tip={money.cancelled_words ?? undefined}>
          <StatusBadge cfg={{ label: MONEY_STAGES.cancelled, ...TONE.danger, icon: Ban }} size={11} />
        </div>
      )}
      {money.delivery_hint && (
        <div role="note" style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 13, color: 'var(--fg-2)' }}>
          <TriangleAlert size={15} aria-hidden style={{ flex: 'none', marginTop: 2, color: 'var(--warning)' }} />
          <span>{money.delivery_hint}</span>
        </div>
      )}
    </div>
  );
}

/**
 * **«Auftrag stornieren»** – leise unten (nie der rote Hauptknopf, R79); gesperrt mit dem Satz des
 * Servers, solange es nicht geht; nach dem Storno steht er nicht mehr da.
 */
export function CancelOrder({ order, money }: { order: Order; money: Money }) {
  const [open, setOpen] = useState(false);
  if (money.cancelled || (!money.may_cancel && !money.cancel_why)) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, borderTop: '1px solid var(--border-1)', paddingTop: 12 }}>
      <span data-tip={money.may_cancel ? 'Jede Rechnung mit Rest wird ganz gutgeschrieben, auf Wunsch eine '
        + 'Rechnung «Stornogebühr» – nicht zurückzunehmen' : money.cancel_why ?? undefined} className="inline-flex">
        <button type="button" className="erp-actbtn" disabled={!money.may_cancel} aria-pressed={open}
          onClick={() => setOpen((o) => !o)}><Ban size={14} /> Auftrag stornieren</button>
      </span>
      {open && money.may_cancel && <CancelForm order={order} money={money} onDone={() => setOpen(false)} />}
    </div>
  );
}

const FEE = [{ value: 'none', label: 'Ohne Stornogebühr' }, { value: 'fee', label: 'Mit Stornogebühr' }];
/** Der Name des Knopfs je Rechtsgrund – der ganze Satz kommt vom Server (`FEE_KINDS`). */
const FEE_KIND_LABEL: Record<FeeKind, string> = { remuneration: 'Entgelt (mit MWST)', damages: 'Schadenersatz (ohne MWST)' };
const FEE_KIND_OPTIONS = (Object.keys(FEE_KINDS) as FeeKind[]).map((k) => ({ value: k, label: FEE_KIND_LABEL[k] }));

/**
 * Grund (intern), Schalter «Mit Stornogebühr» (Text, Betrag netto, **Rechtsgrund als zwei Knöpfe ohne
 * Vorbelegung** – Entgelt mit Steuercode als Knöpfe, ebenfalls ohne Vorbelegung; Schadenersatz ohne MWST,
 * E5 Runde 2 A1), Vorschau aller Papiere.
 */
function CancelForm({ order, money, onDone }: { order: Order; money: Money; onDone: () => void }) {
  const qc = useQueryClient();
  const codes = money.codes.service ?? [];
  const [reason, setReason] = useState('');
  const [withFee, setWithFee] = useState('none');
  const [text, setText] = useState('Stornogebühr');
  const [net, setNet] = useState('');
  const [kind, setKind] = useState<FeeKind | ''>('');
  const [code, setCode] = useState('');
  const [papers, setPapers] = useState<string[] | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht storniert.');
  const mail = useOfferPaper(order);
  const body: CancelIn = { reason: reason.trim(),
    fee: withFee === 'fee' ? { text: text.trim(), net: net.trim(), kind: kind || null,
      tax_code: kind === 'remuneration' ? code || null : null } : null };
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
    if (res) mail({ paper: 'cancel', cancel: body, lead: res.lead });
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
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={200} required autoFocus
        info="Intern – auf den Gutschriften steht «Storno»." error={at('reason')} />
      <div style={{ maxWidth: 360 }}><Segmented value={withFee} onChange={setWithFee} options={FEE} /></div>
      {withFee === 'fee' && (
        <>
          <div style={GRID}>
            <Field name="fee_text" label="Text" value={text} onChange={setText} maxLength={500} required error={at('text')} />
            <Field name="fee_net" label={`Betrag netto (${money.currency})`} value={net} onChange={setNet} decimals={2}
              required error={at('net')} />
          </div>
          <div>
            <Label missing={!kind}>Rechtsgrund</Label>
            <Segmented value={kind} onChange={(v) => setKind(v as FeeKind)} options={FEE_KIND_OPTIONS} />
            <Quiet>{kind ? FEE_KINDS[kind] : 'Wählen: Entgelt oder Schadenersatz – davon hängt die MWST ab.'}</Quiet>
            {at('kind') && <ErrorText msg={at('kind') ?? ''} />}
          </div>
          {kind === 'remuneration' && (
            <div>
              <Label missing={!code}>Steuercode</Label>
              <Segmented value={code} onChange={setCode}
                options={codes.map((c) => ({ value: c.code, label: `${c.word} ${Number(c.rate)} %` }))} />
              {at('tax_code') && <ErrorText msg={at('tax_code') ?? ''} />}
            </div>
          )}
        </>
      )}
      {!reason.trim() ? <Quiet>Zuerst den Grund angeben.</Quiet> : (
        <PaperButtons word={PAPER_WORDS.cancel} main={false} busy={busy}
          send="Stornieren und senden" issue="Ohne Mail stornieren" sure="Endgültig stornieren"
          onMail={papered ? () => void send() : undefined} onLook={() => void look()} onIssue={() => void cancel()} />
      )}
      {refusal && !['reason', 'fee.text', 'fee.net', 'fee.kind', 'fee.tax_code', 'text', 'net'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <div><button type="button" className="erp-actbtn" onClick={onDone}><Undo2 size={14} /> Zurück</button></div>
      {papers !== null && (papers.length
        ? <PreviewSheet word={PAPER_WORDS.cancel} html={papers} onClose={() => setPapers(null)} />
        : <Quiet>Der Storno stellt kein Papier – es gibt nichts gutzuschreiben.</Quiet>)}
    </div>
  );
}
