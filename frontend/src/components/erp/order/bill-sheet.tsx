'use client';

import { useEffect, useRef, useState } from 'react';
import { Check, Eye, Plus, X } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, fieldOf, refusalOf, type Refusal } from '@/lib/use-action';
import { jumpTo } from '@/lib/jump';
import { day, today } from '@/lib/when';
import { BILL_KINDS, COST_KINDS, MONEY_UNITS, PURCHASE_CODES, PURCHASE_RATES, type BillKind, type PurchaseCode } from '@/lib/vocab';
import { SEP, joined } from '@/lib/words';
import { findOrders, type Choice } from '@/lib/find';
import { Label, Segmented } from '@/components/erp/controls';
import { DocumentPaper } from '@/components/erp/document-detail';
import { Sheet } from '@/components/erp/document-draft';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { SearchSelect } from '@/components/erp/search-select';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { DayField, Field } from '@/components/form/field';
import { CODES, answers, doubtsLeft, seeded, spot, withKind, withParty, type BillForm, type LineDraft } from './bill-seed';
import { HOME, findPayers } from './order-payments';
import type { AccountNote, BillIn, BillPreview, OpenBillDoc } from '@/types';

/** Wo gebucht wird: ein Auftrag (Ware oder Kosten) oder eine eigene Gesellschaft (nur Kosten, mit Kostenart). */
export interface BillPlace { objectId: number; label: string; name: string; order: boolean }

/** Die Einheit einer Position – dieselbe feste Liste wie am Verkauf; der Eingang am Artikel liest Menge in ihr. */
const UNIT_OPTIONS = Object.keys(MONEY_UNITS).map((u) => ({ value: u, label: u }));

/** Die Währungen als Etiketten – CHF zuerst; eine gelesene andere kommt dazu. */
const CURRENCIES = [HOME, 'EUR', 'USD'];
/** Sätze ohne gedruckte Steuer: «Ohne MWST» und die Bezugsteuer (abgeleitet, nie gespeichert). */
const UNTAXED: PurchaseCode[] = ['none', 'acquisition'];
const COST_OPTIONS = Object.entries(COST_KINDS).filter(([, c]) => !c.retired)
  .map(([value, c]) => ({ value, label: c.word, name: c.hint }));

/** **Die Maske im Gang** – Eingabe, Zweifel am Gelesenen, Vorschau (beim Öffnen von selbst), Buchen, Abweisung am Feld. */
function useBill({ place, doc, onClose }: { place: BillPlace; doc: OpenBillDoc; onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState(() => seeded(doc, place.order));
  const [doubts, setDoubts] = useState<Record<string, string>>(doc.doubts ?? {});
  const [shown, setShown] = useState<BillPreview | null>(null);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht gebucht.');
  const pane = useRef<HTMLDivElement>(null);
  /** Wie oft geändert wurde – eine Vorschau aus der Zeit vor der Änderung gilt nicht mehr. */
  const edits = useRef(0);
  const change = (patch: Partial<BillForm>) => {
    edits.current += 1;
    setForm((f) => ({ ...f, ...patch }));
    setDoubts((d) => doubtsLeft(d, patch));
    setRefusal((r) => (r && answers(r.field, patch) ? null : r));
    setShown(null);
  };
  const body: BillIn = {
    document: doc.object_id, party: form.party, number: form.number.trim(), day: form.day || null,
    due_on: form.due || null, currency: form.currency, reason: form.reason.trim() || null,
    pay_reference: form.payRef.trim() || null,
    cost_kind: place.order ? null : form.costKind || null,
    lines: form.lines.map((l) => ({ ...l, kind: place.order ? l.kind : 'cost', order: l.order?.object_id ?? null })),
    taxes: Object.entries(form.taxes).filter(([c, t]) => t.trim() && form.lines.some((l) => l.tax_code === c))
      .map(([code, tax]) => ({ code, tax: tax.trim() })),
  };
  const show = (field?: string | null) => { if (field) requestAnimationFrame(() => jumpTo(spot(pane.current, field), 'center')); };
  const fail = (e: unknown) => {
    setRefusal(refusalOf(e, 'Nicht gebucht.'));
    show(fieldOf(e));
  };
  const check = async (opening = false) => {
    setRefusal(null);
    const asked = edits.current;
    const res = await run(() => (place.order ? api.orderBillPreview(place.objectId, body)
      : api.companyBillPreview(place.objectId, body)), fail);
    if (!res || asked !== edits.current) return;
    const doubt = opening ? Object.keys(doubts)[0] : undefined;
    if (doubt) show(doubt); else setShown(res);
  };
  // Beim Öffnen nur, wenn schon etwas zu rechnen ist: was der Mensch noch gar nicht wählen konnte, ist kein Fehler.
  const first = useRef(() => { if (form.party && (place.order || form.costKind)) void check(true); });
  useEffect(() => first.current(), []);
  const book = async () => {
    setRefusal(null);
    const ok = await run(async () => {
      if (place.order) qc.setQueryData(qk.orderMoney(place.objectId), await api.orderBillBook(place.objectId, body));
      else qc.setQueryData(qk.expenses(place.objectId), await api.companyBillBook(place.objectId, body));
      return true;
    }, fail);
    if (ok) onClose();
  };
  const at = (f: string) => (refusal?.field === f ? refusal.msg : null);
  return { form, doubts, shown, refusal, busy, pane, change, check, book, at };
}

/** Wer uns noch nie etwas verkaufte, ist nicht zu finden – angelegt wird er am «+», nicht hier. */
export const NEW_PARTY = 'Noch nicht im ERP? Zuerst über «+» als Firma anlegen, dann hier wählen.';

/**
 * ►►► **«Lieferantenrechnung buchen» – ein Blatt** (E6-1, §4.7). ◄◄◄ Links das Papier, rechts was darauf steht:
 * Lieferant, Nummer, Datum, fällig, Währung, an der Gesellschaft die Kostenart (Suchblatt – 15 Arten), die
 * Positionen (Art Ware · Kosten · Bezugskosten, der Satz als Etiketten) und die MWST je Satz wie gedruckt – vorbelegt aus dem
 * Gelesenen und dem erkannten Lieferanten (`bill-seed`). «Vorschau» rechnet am Server (Zeilen, Hinweise, Vergleich mit
 * dem gelesenen Betrag), erst danach «Buchen». **Beim Öffnen rechnet sie von selbst**: geht alles auf, genügt ein Klick
 * auf «Buchen»; sonst steht der Satz am ersten Feld, das nicht stimmt oder zu prüfen ist, und es rückt ins Bild. Fehlt noch
 * der Lieferant oder die Kostenart, wartet sie auf den Menschen – nichts ist rot, bevor er etwas tat. Gebucht wird
 * nie von selbst. Jede Abweisung steht an ihrem Feld (`lines.0.tax_code`, `taxes.0.tax`, `number` …).
 */
export function BillSheet({ place, doc, onClose }: { place: BillPlace; doc: OpenBillDoc; onClose: () => void }) {
  const { form, doubts, shown, refusal, busy, pane, change, check, book, at } = useBill({ place, doc, onClose });
  return (
    <Sheet label="Lieferantenrechnung buchen" onClose={onClose}>
      <div ref={pane} style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '24px 20px 40px' }}>
        <div style={{ display: 'grid', gap: 28, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 360px), 1fr))',
                      maxWidth: 1200, margin: '0 auto' }}>
          <DocPreview nr={doc.object_id} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
            <h2 style={{ margin: 0, font: '600 20px var(--font-display)', color: 'var(--fg-1)' }}>Lieferantenrechnung buchen</h2>
            <BillHead place={place} form={form} change={change} at={at} doc={doc} doubt={doubts.currency} hint={shown?.party_hint} shown={shown} />
            <BillLines place={place} billed={form.day} lines={form.lines} change={(lines) => change({ lines })} refusal={refusal} doubt={doubts.lines} />
            <BillTaxes lines={form.lines} taxes={form.taxes} currency={form.currency} at={at}
              change={(taxes) => change({ taxes })} />
            {(shown && Number(shown.gross) < 0 || refusal?.field === 'reason' || form.reason) && (
              <Field name="reason" label="Grund" value={form.reason} onChange={(reason) => change({ reason })}
                maxLength={200} required error={at('reason')} info="Eine Gutschrift des Lieferanten nennt ihren Grund – Rücksendung, Preisnachlass." />
            )}
            {refusal && !refusal.field?.match(/^(party|number|day|due_on|currency|cost_kind|reason|lines|taxes|pay_reference)/) && <ErrorText msg={refusal.msg} />}
            {shown && <BillResult shown={shown} read={doc.read.amount} />}
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" className={`erp-actbtn${shown ? '' : ' erp-actbtn-primary'}`} disabled={busy}
                onClick={() => void check()}><Eye size={14} /> Vorschau</button>
              {shown && <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy}
                onClick={() => void book()}><Check size={14} /> Buchen</button>}
            </div>
          </div>
        </div>
      </div>
    </Sheet>
  );
}

/** Das Papier links – so, wie es abgelegt ist (auch im Blatt «Einfuhr buchen»). */
export function DocPreview({ nr }: { nr: number }) {
  const doc = useQuery({ queryKey: qk.document(nr), queryFn: ({ signal }) => api.getDocument(nr, { signal }),
    meta: { what: 'Dokument' } }).data;
  if (!doc) return <Skeleton block={480} />;
  return (
    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'flex-start', minWidth: 0 }}>
      <DocumentPaper url={doc.file_url ? assetUrl(doc.file_url) : null} mime={doc.mime} html={doc.html} pdf={doc.pdf_url}
        filename={doc.filename} objectId={doc.object_id} />
    </div>
  );
}

/** Was am Gelesenen zu prüfen ist – der Satz des Servers, bis der Mensch das Feld anfasst. */
function Doubt({ msg }: { msg?: string | null }) {
  return msg ? <p style={{ margin: '6px 0 0', fontSize: 12.5, color: 'var(--warning)' }}>{msg}</p> : null;
}

/**
 * **Das gelesene Konto** – und ob es bei diesem Lieferanten neu ist: rot, wenn er bisher andere hatte, leise beim ersten; ist es
 * bekannt, steht nur das Konto da. Der Satz kommt vom Server, zum gewählten Lieferanten (Vorschau) bzw. zum vorgeschlagenen.
 */
function BillAccount({ iban, note }: { iban?: string | null; note?: AccountNote | null }) {
  if (!iban) return null;
  return (
    <div data-at="account">
      <span data-tip="Dasselbe Konto muss im E-Banking stehen, auch nach dem Scannen des QR-Codes">
        <Quiet>{`Konto auf der Rechnung: ${iban}`}</Quiet></span>
      {note && (note.changed ? <ErrorText msg={note.text} /> : <Quiet>{note.text}</Quiet>)}
    </div>
  );
}

function BillHead({ place, form, change, at, doc, doubt, hint, shown }: {
  place: BillPlace; form: BillForm; change: (p: Partial<BillForm>) => void; at: (f: string) => string | null;
  doc: OpenBillDoc; doubt?: string; hint?: string | null; shown: BillPreview | null;
}) {
  const [party, setParty] = useState<Choice | null>(doc.supplier ?? null);
  const suggested = !!doc.supplier && form.party === doc.supplier.object_id;
  const read = joined([doc.read.party_name, doc.read.party_uid && `MWST-Nummer ${doc.read.party_uid}`]);
  const currencies = CURRENCIES.includes(form.currency) ? CURRENCIES : [...CURRENCIES, form.currency];
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 150px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div data-at="party">
        <ObjectSelect<Choice> label="Lieferant" required value={form.party} selected={party} find={findPayers}
          placeholder="Firma oder Person – Nummer, Name oder MWST-Nummer"
          onChange={(id, opt) => { setParty(opt); change(withParty(form, doc, id)); }} />
        {suggested && <Quiet>{`Vorgeschlagen: ${doc.supplier!.why}.`}</Quiet>}
        {!form.party && <Quiet>{`${read ? `Gelesen: ${read} – danach suchen. ` : ''}${NEW_PARTY}`}</Quiet>}
        {at('party') && <ErrorText msg={at('party')!} />}
        <Doubt msg={hint} />
      </div>
      <BillAccount iban={doc.read.iban} note={shown ? shown.account_note : suggested ? doc.account_note : null} />
      {!place.order && (
        <div data-at="cost_kind">
          <SearchSelect label="Kostenart" required value={form.costKind} options={COST_OPTIONS}
            placeholder="Wofür ging das Geld?" onChange={(costKind) => change(withKind(form, costKind))} />
          {suggested && !!form.costKind && form.costKind === doc.cost_kind
            && <Quiet>Vorgeschlagen: wie bei der letzten Rechnung dieses Lieferanten.</Quiet>}
          {at('cost_kind') && <ErrorText msg={at('cost_kind')!} />}
        </div>
      )}
      <div style={grid}>
        <Field name="number" label="Nummer" value={form.number} onChange={(number) => change({ number })} maxLength={60}
          required error={at('number')} info="Wie der Lieferant sie druckt – je Lieferant nur einmal." />
        <DayField name="day" label="Datum" value={form.day} onChange={(day) => change({ day })} error={at('day')}
          info="Das Datum der Rechnung – der Steuerpunkt." />
        <DayField name="due_on" label="Fällig" value={form.due} onChange={(due) => change({ due })} error={at('due_on')}
          info="Wie auf der Rechnung; leer = Datum + 30 Tage." />
      </div>
      <Field name="pay_reference" label="Zahlungsreferenz" value={form.payRef} onChange={(payRef) => change({ payRef })}
        maxLength={40} error={at('pay_reference')}
        info="Aus dem Zahlteil: QR-Referenz (27 Ziffern) oder RF… – über sie findet die Bankdatei die Belastung. Leer = von Hand bezahlen." />
      <div data-at="currency">
        <Label>Währung</Label>
        <Segmented value={form.currency} onChange={(currency) => change({ currency })}
          options={currencies.map((c) => ({ value: c, label: c }))} />
        <Doubt msg={doubt} />
        {at('currency') && <ErrorText msg={at('currency')!} />}
      </div>
    </div>
  );
}

/** Was jede Art einer Position heisst – im Hover am Knopf. */
const KIND_TIPS: Record<BillKind, string> = {
  goods: 'Ware, die wir einkaufen und weiterverkaufen oder einbauen – sie bekommt einen Einstand.',
  cost: 'Was uns direkt kostet und keine Ware ist: Fremdarbeit (Verzinken, Lasern), Material ohne Lager, Dienste.',
  landed: 'Was es kostet, die Ware dieses Auftrags zu uns zu bringen: Fracht, Zoll, Transportversicherung – '
    + 'wird auf die Ware verteilt (Einstand).',
};
const KIND_OPTIONS = (Object.keys(BILL_KINDS) as BillKind[])
  .map((value) => ({ value, label: BILL_KINDS[value], tip: KIND_TIPS[value] }));

/** Die Sätze am Tag der Rechnung (ohne Tag: heute) – nur die Anzeige «Normalsatz 8.1 %»; gerechnet wird am Server. */
function codeOptions(billed: string) {
  const on = billed || today();
  const since = Object.keys(PURCHASE_RATES).filter((d) => d <= on).sort();
  const rates: Partial<Record<string, string>> = since.length
    ? PURCHASE_RATES[since[since.length - 1] as keyof typeof PURCHASE_RATES] : {};
  return CODES.map((c) => ({ value: c, label: rates[c] ? `${PURCHASE_CODES[c]} ${rates[c]} %` : PURCHASE_CODES[c] }));
}

function BillLines({ place, billed, lines, change, refusal, doubt }: {
  place: BillPlace; billed: string; lines: LineDraft[]; change: (l: LineDraft[]) => void;
  refusal: Refusal; doubt?: string;
}) {
  const codes = codeOptions(billed);
  const set = (i: number, patch: Partial<LineDraft>) => change(lines.map((l, n) => (n === i ? { ...l, ...patch } : l)));
  const at = (i: number, f: string) => (refusal?.field === `lines.${i}.${f}` ? refusal.msg : null);
  return (
    <div data-at="lines" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Label>Positionen</Label>
      <Doubt msg={doubt} />
      {refusal?.field === 'lines' && <ErrorText msg={refusal.msg} />}
      {lines.map((l, i) => (
        <div key={i} data-at={`lines.${i}`} style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '10px 0',
                              borderTop: '1px solid var(--border-1)' }}>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            {place.order && <Segmented value={l.kind} onChange={(kind) => set(i, { kind })} options={KIND_OPTIONS} />}
            <Segmented value={l.tax_code} onChange={(tax_code) => set(i, { tax_code })} options={codes} />
            {lines.length > 1 && (
              <button type="button" className="erp-idbtn" aria-label="Position entfernen" data-tip="Position entfernen"
                onClick={() => change(lines.filter((_, n) => n !== i))}><X size={14} /></button>
            )}
          </div>
          {(at(i, 'kind') || at(i, 'tax_code')) && <ErrorText msg={(at(i, 'kind') || at(i, 'tax_code'))!} />}
          <Segmented value={l.unit} onChange={(unit) => set(i, { unit })} options={UNIT_OPTIONS} />
          {at(i, 'unit') && <ErrorText msg={at(i, 'unit')!} />}
          <Field name={`text-${i}`} label="Text" value={l.text} onChange={(text) => set(i, { text })} maxLength={500}
            required error={at(i, 'text')} />
          <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 2fr)' }}>
            <Field name={`quantity-${i}`} label="Menge" value={l.quantity} onChange={(quantity) => set(i, { quantity })}
              decimals={3} error={at(i, 'quantity')} />
            <Field name={`price-${i}`} label="Preis netto" value={l.price} onChange={(price) => set(i, { price })}
              decimals={2} required error={at(i, 'price')} info="Je Einheit, ohne MWST; negativ für einen Rabatt." />
          </div>
          {place.order && (l.order === undefined ? (
            <div><button type="button" className="erp-linkbtn" data-tip="Eine Rechnung für mehrere Aufträge: jede Position kostet dort, wo sie hingehört"
              onClick={() => set(i, { order: null })}>Gehört zu einem anderen Auftrag</button></div>
          ) : (
            <ObjectSelect<Choice> label="Gehört zu Auftrag" value={l.order?.object_id ?? null} selected={l.order}
              onChange={(_, o) => set(i, { order: o })} find={findOrders} kind="object" scanLabel="Auftrag" emptyOption={l.kind === 'landed' ? 'Nach der Ware verteilt' : { object_id: place.objectId, name: place.name }}
              placeholder="Nummer oder Name" error={at(i, 'order')} />
          ))}
        </div>
      ))}
      <div>
        <button type="button" className="erp-linkbtn"
          onClick={() => change([...lines, { kind: place.order ? 'goods' : 'cost', text: '', quantity: '1', unit: 'Stk', price: '',
            tax_code: lines[lines.length - 1]?.tax_code ?? 'normal' }])}><Plus size={13} /> Position</button>
      </div>
    </div>
  );
}

/** Die MWST je Satz, wie gedruckt – nur für die Sätze mit Position und Steuer. */
function BillTaxes({ lines, taxes, currency, change, at }: {
  lines: LineDraft[]; taxes: Record<string, string>; currency: string;
  change: (t: Record<string, string>) => void; at: (f: string) => string | null;
}) {
  const used = CODES.filter((c) => !UNTAXED.includes(c) && lines.some((l) => l.tax_code === c));
  if (!used.length) return null;
  const sent = Object.keys(taxes).filter((c) => taxes[c].trim() && used.includes(c as PurchaseCode));
  return (
    <div data-at="taxes" style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' }}>
      {used.map((c) => (
        <Field key={c} name={`tax-${c}`} label={`MWST ${PURCHASE_CODES[c]}`} value={taxes[c] ?? ''} decimals={2}
          currency={currency} onChange={(v) => change({ ...taxes, [c]: v })}
          error={at(`taxes.${sent.indexOf(c)}.tax`) || at(`taxes.${sent.indexOf(c)}.code`)}
          info="Wie gedruckt – leer wird sie gerechnet." />
      ))}
    </div>
  );
}

/** Was der Server rechnet: je Satz, das Total, in Fremdwährung die Franken, die Hinweise. */
function BillResult({ shown, read }: { shown: BillPreview; read?: string | null }) {
  const cur = shown.currency;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, padding: '10px 0', borderTop: '1px solid var(--border-2)' }}>
      {shown.rows.map((r) => (
        <LedgerRow key={r.code} ident={`${r.word} ${Number(r.rate)} %`}
          meta={<>netto <Amount value={r.net} currency={cur} size={11.5} weight={400} /></>}
          amount={<Amount value={r.tax} currency={cur} />} />
      ))}
      <LedgerRow ident={<strong>Total</strong>} meta={read ? `gelesen ${read}` : undefined}
        amount={<Amount value={shown.gross} currency={cur} size={15} weight={700} />} />
      {shown.chf && <LedgerRow ident="In Franken" meta={shown.rate_line ?? undefined}
        amount={<Amount value={shown.chf} currency={HOME} />} />}
      {shown.acquisition && <Quiet>{shown.acquisition}</Quiet>}
      {shown.hints?.map((h) => <Quiet key={h}>{h}</Quiet>)}
      <Quiet>{`Fällig ${day(shown.due_on)}${SEP}gebucht wird, was gedruckt ist.`}</Quiet>
    </div>
  );
}
