'use client';

import { Fragment, useMemo, useState } from 'react';
import { Check, Plus, Trash2, TriangleAlert, Undo2, X } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, refusalOf, type Refusal } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import {
  COUNTRIES, HS_RULE, MONEY_LINE_KINDS, MONEY_UNITS, ORIGIN_FIRST, WORK_PLACES, WORK_WHERE, ZERO_REASONS, lookup,
  type MoneyLineKind, type MoneyUnit, type WorkPlace, type WorkWhere, type ZeroReason,
} from '@/lib/vocab';
import { Label, Segmented } from '@/components/erp/controls';
import { SearchSelect } from '@/components/erp/search-select';
import { ObjectSelect } from '@/components/erp/object-select';
import { findPiece } from '@/components/erp/piece/piece-ui';
import { ObjId } from '@/components/erp/obj-id';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { Amount } from '@/components/erp/ui/ledger';
import { IdentText } from '@/components/erp/ident-text';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { findArticles } from '@/lib/find';
import { formatAmount, formatObjectId } from '@/lib/utils';
import { useOrderFinish } from './order-finish';
import { useMoneyForm } from './order-form';
import type { MoneyLine, OrderMoney } from '@/types';
import { SEP } from '@/lib/words';

/** Was eine Position in der Eingabe hält – alles als Text, wie getippt. */
interface LineForm {
  kind: MoneyLineKind; work_place: WorkPlace | ''; text: string; quantity: string; unit: MoneyUnit; price: string;
  tax_code: string; zero_reason: ZeroReason | '';
  /** Die Zollangaben einer Ware mit Ausfuhr (E5b-2): Zolltarifnummer, Ursprung (ISO-2), Zollwert je Einheit. */
  hs_code: string; origin: string; customs_value: string;
  /** Die Garantieverlängerung (E10b): das Stück in diesem Auftrag und um wie viele Monate – beides oder keins. */
  warranty: boolean; warranty_piece: number | null; warranty_months: string;
  /** Garantiefall (E13): das gelieferte Stück, das diese Position betrifft – leer = keiner. */
  claim: boolean; claim_piece: number | null;
  /** Der Artikel hinter einer Ware – leer = keiner. Mit ihm passt nur ein Stück dieses Artikels auf die Position. */
  article: number | null;
}

/** Eine Abweisung des Servers und ihr Feld (`ApiError.field`) – sie steht dort, nicht oben. */

/** Die Einheiten in der Reihenfolge des Servers – die erste («Stk») ist der Vorschlag. */
const UNITS = Object.keys(MONEY_UNITS) as MoneyUnit[];

const EMPTY: LineForm = { kind: 'work', work_place: '', text: '', quantity: '1', unit: UNITS[0], price: '', tax_code: '', zero_reason: '', hs_code: '', origin: '', customs_value: '', warranty: false, warranty_piece: null, warranty_months: '', claim: false, claim_piece: null, article: null };

const formOf = (l: MoneyLine): LineForm => ({
  kind: lookup(MONEY_LINE_KINDS, l.kind) ? l.kind as MoneyLineKind : 'work', text: l.text,
  work_place: l.work_place && lookup(WORK_PLACES, l.work_place) ? l.work_place as WorkPlace : '',
  quantity: l.quantity, unit: lookup(MONEY_UNITS, l.unit) ? l.unit as MoneyUnit : UNITS[0], price: l.price, tax_code: l.tax_code,
  zero_reason: l.zero_reason && lookup(ZERO_REASONS, l.zero_reason) ? l.zero_reason as ZeroReason : '',
  hs_code: l.hs_code ?? '', origin: l.origin ?? '', customs_value: l.customs_value ?? '',
  warranty: l.warranty_piece != null, warranty_piece: l.warranty_piece ?? null,
  warranty_months: l.warranty_months != null ? String(l.warranty_months) : '',
  claim: l.claim_piece != null, claim_piece: l.claim_piece ?? null, article: l.article?.object_id ?? null,
});

/** Fragt eine Ware nach Zollangaben? Nur mit Ausfuhr – der Code, den der Server einer Ware hier gibt, ist
 *  `export` (`money.codes.goods`, A2). Geprüft wird am Server; die Oberfläche fragt nur, wo er fragt. */
const asksCustoms = (f: LineForm, money: OrderMoney) =>
  f.kind === 'goods' && (money.codes.goods ?? []).some((c) => c.code === 'export');

/** Steht ein Preis 0 da? Nur dann fragt die Position nach dem Grund (R68) – geprüft wird am Server. */
const isZero = (price: string) => price.trim() !== '' && Number(price.replace(/['’\s]/g, '')) === 0;

/** Der Schlüssel der Codes, die zu Art und Ort passen (`money.codes`: «goods», «work», «service»,
 *  «work:workshop», «work:site»). */
const codeKey = (f: LineForm) => (f.kind === 'work' && f.work_place ? `work:${f.work_place}` : f.kind);

/** **Zwei Knöpfe: Ware · Arbeit** (R1, Inhaber 20.12.2026) – «Arbeit» ist jede Arbeit (`work`, auch die, die
 *  nur plant, berät, schult: `service`). Die Antwort auf «Wo und woran?» (`WORK_WHERE`) steckt in Art und Ort. */
const mainOf = (f: LineForm): 'goods' | 'work' => (f.kind === 'goods' ? 'goods' : 'work');
const whereOf = (f: LineForm): WorkWhere | '' => (f.kind === 'service' ? 'service' : f.kind === 'work' ? f.work_place : '');
const fromWhere = (w: WorkWhere): Partial<LineForm> =>
  (w === 'service' ? { kind: 'service', work_place: '' } : { kind: 'work', work_place: w });

/** Was an den Dienst geht: der Ort nur bei Arbeit, der Code nur, wenn er zu Art und Ort passt (sonst
 *  wählt der Dienst den Vorschlag nach dem Ort der Leistung), der Grund nur bei Preis 0. */
function bodyOf(f: LineForm, money: OrderMoney) {
  const codes = (money.codes[codeKey(f)] ?? []).map((c) => c.code);
  return {
    kind: f.kind, work_place: f.kind === 'work' && f.work_place ? f.work_place : null, text: f.text.trim(), quantity: f.quantity.trim() || '1', unit: f.unit,
    price: f.price.trim(), tax_code: codes.includes(f.tax_code) ? f.tax_code : null,
    zero_reason: isZero(f.price) && f.zero_reason ? f.zero_reason : null,
    // Leer ("") löscht am Server; an einer Arbeit gehen keine Zollangaben mit.
    // Die Garantieverlängerung: beides oder nichts (null nimmt sie weg); geprüft wird am Server.
    warranty_piece: f.warranty ? f.warranty_piece : null,
    warranty_months: f.warranty && f.warranty_months.trim() ? Number(f.warranty_months.trim()) : null,
    claim_piece: f.claim ? f.claim_piece : null,
    article: f.kind === 'goods' ? f.article : null,
    ...(f.kind === 'goods' ? { hs_code: f.hs_code.trim(), origin: f.origin, customs_value: isZero(f.price) ? f.customs_value.trim() : '' }
      : {}),
  };
}

/** **Die Felder einer Position** – Art (bei Arbeit der Ort), Bezeichnung, Menge, Einheit, Preis, Steuercode, bei Preis 0
 *  der Grund. Gewählt wird mit Knöpfen, nie mit einer Auswahlliste (R82). */
function LineFields({ form, set, money, refusal, onEnter }: {
  form: LineForm; set: (p: Partial<LineForm>) => void; money: OrderMoney; refusal: Refusal;
  onEnter?: () => void;
}) {
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const codes = money.codes[codeKey(form)] ?? [];
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 120px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Segmented value={mainOf(form)}
        onChange={(v) => { if (v !== mainOf(form)) set(v === 'goods' ? { kind: 'goods', work_place: '' } : { kind: 'work', work_place: '' }); }}
        options={(['goods', 'work'] as const).map((value) => ({ value, label: MONEY_LINE_KINDS[value] }))} />
      {at('kind') && <ErrorText msg={at('kind')!} />}
      {/* Nur mit Bezug zum Ausland (`money.abroad`): wo und woran die Arbeit geschieht, entscheidet den Ort der
          Leistung – ohne Vorgabe; fehlt die Antwort, hält das Papier mit dem Satz am Feld. */}
      {mainOf(form) === 'work' && (money.abroad || at('work_place')) && (
        <div>
          <Label missing={!whereOf(form)}>Wo und woran?</Label>
          <Segmented value={whereOf(form)} onChange={(v) => set(fromWhere(v as WorkWhere))}
            options={(Object.keys(WORK_WHERE) as WorkWhere[]).map((value) => ({ value, label: WORK_WHERE[value].label, tip: WORK_WHERE[value].hint }))} />
          {at('work_place') && <ErrorText msg={at('work_place')!} />}
        </div>
      )}
      {form.kind === 'goods' && (
        <div>
          <ObjectSelect label="Artikel" value={form.article} onChange={(article) => set({ article })} find={findArticles} kind="object"
            placeholder="Nummer, Name oder scannen – leer = keiner" scanLabel="Artikel" />
          {at('article') && <ErrorText msg={at('article')!} />}
        </div>
      )}
      <Field name="text" label="Bezeichnung" value={form.text} onChange={(text) => set({ text })} maxLength={500}
        required placeholder="Service Kran Halle 2" error={at('text')} onEnter={onEnter} />
      <div style={grid}>
        <Field name="quantity" label="Menge" value={form.quantity} onChange={(quantity) => set({ quantity })}
          decimals={3} error={at('quantity')} onEnter={onEnter} />
        <Field name="price" label="Preis netto" value={form.price}
          onChange={(price) => set({ price })} decimals={2} currency={money.currency} required error={at('price')} onEnter={onEnter} />
      </div>
      <div>
        <Label>Einheit</Label>
        <Segmented value={form.unit} onChange={(v) => set({ unit: v as MoneyUnit })}
          options={UNITS.map((u) => ({ value: u, label: u }))} />
        {at('unit') && <ErrorText msg={at('unit')!} />}
      </div>
      {/* Die Steuer nur, wenn es eine Wahl gibt (E5 Runde 2, C4) – sonst gilt der eine Code von selbst. */}
      {codes.length > 1 && (
        <div>
          <Label>Steuer</Label>
          <Segmented value={codes.some((c) => c.code === form.tax_code) ? form.tax_code : codes[0].code}
            onChange={(tax_code) => set({ tax_code })}
            options={codes.map((c) => ({ value: c.code, label: `${c.word} ${Number(c.rate)} %` }))} />
          {at('tax_code') && <ErrorText msg={at('tax_code')!} />}
        </div>
      )}
      {isZero(form.price) && (
        <div>
          <Label missing={!form.zero_reason}>Grund für Preis 0</Label>
          <Segmented value={form.zero_reason} onChange={(v) => set({ zero_reason: v as ZeroReason })}
            options={Object.entries(ZERO_REASONS).map(([value, label]) => ({ value, label }))} />
          {at('zero_reason') && <ErrorText msg={at('zero_reason')!} />}
        </div>
      )}
      <WarrantyFields form={form} set={set} at={at} onEnter={onEnter} />
      <ClaimField form={form} set={set} at={at} />
      {asksCustoms(form, money) && <CustomsFields form={form} set={set} money={money} at={at} onEnter={onEnter} />}
      {refusal && !refusal.field && <ErrorText msg={refusal.msg} />}
    </div>
  );
}

const EXTENSION_TIP = 'Verkauft eine längere Garantie für ein Stück, das in diesem Auftrag steckt und uns gehört – '
  + 'nur an Kunden in der Schweiz und in Liechtenstein, immer mit 8.1 %. Gilt ab dem Ende der Garantie des Stücks.';

/** **Garantieverlängerung** (E10b) – zugeklappt ein Link; offen das Stück und die Monate. Der Satz des Servers
 *  steht am Feld (`warranty_piece` · `warranty_months`). */
function WarrantyFields({ form, set, at, onEnter }: {
  form: LineForm; set: (p: Partial<LineForm>) => void; at: (f: string) => string | null; onEnter?: () => void;
}) {
  if (!form.warranty) {
    return (
      <button type="button" className="erp-linkbtn" style={{ alignSelf: 'flex-start' }} data-tip={EXTENSION_TIP}
        onClick={() => set({ warranty: true })}>Garantieverlängerung</button>
    );
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
        <Label>Garantieverlängerung</Label>
        <button type="button" className="erp-linkbtn" onClick={() => set({ warranty: false, warranty_piece: null, warranty_months: '' })}>
          entfernen
        </button>
      </div>
      <ObjectSelect label="Für das Stück" value={form.warranty_piece} onChange={(warranty_piece) => set({ warranty_piece })}
        find={findPiece} kind="object" placeholder="Nummer, Artikel oder scannen" scanLabel="Stück" />
      {at('warranty_piece') && <ErrorText msg={at('warranty_piece')!} />}
      <Field name="warranty_months" label="Um Monate" value={form.warranty_months}
        onChange={(warranty_months) => set({ warranty_months })} decimals={0} required placeholder="24"
        error={at('warranty_months')} onEnter={onEnter} />
      <Quiet>{EXTENSION_TIP}</Quiet>
    </div>
  );
}

/** Die Länder mit ihrem Namen (`Intl.DisplayNames`) – für «andere …» beim Ursprung. */
function useCountryNames() {
  return useMemo(() => {
    let dn: Intl.DisplayNames | null = null;
    try { dn = new Intl.DisplayNames(['de-CH'], { type: 'region' }); } catch { dn = null; }
    const name = (c: string) => { try { return dn?.of(c) ?? c; } catch { return c; } };
    return COUNTRIES.map((c) => ({ value: c, label: `${name(c)} (${c})` })).sort((a, b) => a.label.localeCompare(b.label, 'de-CH'));
  }, []);
}

const FIRST = Object.keys(ORIGIN_FIRST);

/**
 * ►► **Die Zollangaben einer Ware mit Ausfuhr** (E5b-2, A2) – in einer Reihe: «Zolltarifnummer» (die Regel im
 * Hover), «Ursprung» (CH · DE · AT · IT · FR, «andere …» öffnet die Liste aller Länder – ohne Vorbelegung) und
 * nur bei Preis 0 «Zollwert je Einheit». Fehlt etwas, steht der Satz des Servers am Feld (`problem_field`). ◄◄
 */
function CustomsFields({ form, set, money, at, onEnter }: {
  form: LineForm; set: (p: Partial<LineForm>) => void; money: OrderMoney;
  at: (field: string) => string | null; onEnter?: () => void;
}) {
  const countries = useCountryNames();
  const [more, setMore] = useState(() => !!form.origin && !FIRST.includes(form.origin));
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))' } as const;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={grid}>
        <Field name="hs_code" label="Zolltarifnummer" value={form.hs_code} onChange={(hs_code) => set({ hs_code })}
          maxLength={20} required info={HS_RULE} placeholder="8426.19" error={at('hs_code')} onEnter={onEnter} />
        {isZero(form.price) && (
          <Field name="customs_value" label="Zollwert je Einheit" value={form.customs_value}
            onChange={(customs_value) => set({ customs_value })} decimals={2} currency={money.currency} required
            info="Ohne Preis braucht der Zoll einen Wert je Einheit – er steht auf der Proforma-Rechnung."
            error={at('customs_value')} onEnter={onEnter} />
        )}
      </div>
      <div>
        <Label missing={!form.origin}>Ursprung</Label>
        <Segmented value={more ? 'more' : form.origin}
          onChange={(v) => { if (v === 'more') setMore(true); else { setMore(false); set({ origin: v }); } }}
          options={[...FIRST.map((c) => ({ value: c, label: c, tip: countries.find((x) => x.value === c)?.label })),
            { value: 'more', label: 'andere …', tip: 'Ein anderes Land wählen' }]} />
        {more && (
          <div style={{ marginTop: 8, maxWidth: 'min(100%, 320px)' }}>
            <SearchSelect label="Land" value={FIRST.includes(form.origin) ? '' : form.origin} onChange={(origin) => set({ origin })}
              options={countries} placeholder="Land suchen …" />
          </div>
        )}
        {at('origin') && <ErrorText msg={at('origin')!} />}
      </div>
    </div>
  );
}

/**
 * **Eine Position, die es gibt** – speichert selbst (Auto-Save, `PATCH …/lines/{id}`), ✕ entfernt sie.
 * Was der Server an ihr bemängelt (`problem`), steht darunter; die Antwort ist der ganze Abschnitt.
 */
const CLAIM_TIP = 'Ein Garantiefall: die Position betrifft ein Stück, das wir geliefert haben – solange Gewährleistung '
  + 'oder Garantie laufen, steht es in der Liste der Garantiefälle der Gesellschaft.';

/** **Garantiefall** (E13) – zugeklappt ein Link; offen das gelieferte Stück. */
function ClaimField({ form, set, at }: {
  form: LineForm; set: (p: Partial<LineForm>) => void; at: (f: string) => string | null;
}) {
  if (!form.claim) {
    return (
      <button type="button" className="erp-linkbtn" style={{ alignSelf: 'flex-start' }} data-tip={CLAIM_TIP}
        onClick={() => set({ claim: true })}>Garantiefall</button>
    );
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
        <Label>Garantiefall</Label>
        <button type="button" className="erp-linkbtn" onClick={() => set({ claim: false, claim_piece: null })}>entfernen</button>
      </div>
      <ObjectSelect label="Das gelieferte Stück" value={form.claim_piece} onChange={(claim_piece) => set({ claim_piece })}
        find={findPiece} kind="object" placeholder="Nummer, Artikel oder scannen" scanLabel="Stück" />
      {at('claim_piece') && <ErrorText msg={at('claim_piece')!} />}
    </div>
  );
}

/** **Die Stücke einer Position** (E13, S3) – auf Lieferschein und Rechnung; vorgeschlagen werden die gelieferten,
 *  die noch auf keiner Position stehen. Ein gesperrtes Stück kommt nie darauf (der Server sagt es). Geliefert wird nach
 *  der Zusage: darum stehen sie auch an der festen Position, bis die Schlussrechnung gestellt ist. */
function LinePieces({ order, line, below = false }: {
  order: number; line: MoneyLine;
  /** Unter der festen Zeile: eingerückt, mit derselben Haarlinie. */
  below?: boolean;
}) {
  const qc = useQueryClient();
  const finish = useOrderFinish(order);
  const act = useAction('Nicht gespeichert.');
  const unbilled = finish.data?.unbilled ?? [];
  const on = line.pieces ?? [];
  if (!on.length && !unbilled.length) return null;
  const put = (fn: () => Promise<OrderMoney>) => void act.run(async () => { qc.setQueryData(qk.orderMoney(order), await fn()); });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6,
      ...(below ? { padding: '8px 0 12px 17px', borderBottom: '1px solid var(--border-1)' } : null) }}>
      <Label>Stücke</Label>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        {on.map((p) => (
          <span key={p} style={{ display: 'inline-flex', gap: 4, alignItems: 'center' }}>
            <ObjId value={p} />
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Stück wegnehmen" data-tip="Wegnehmen"
              disabled={act.busy} onClick={() => put(() => api.dropLinePiece(order, line.id, p))}><X size={12} /></button>
          </span>
        ))}
        {unbilled.map((p) => (
          <button key={p} type="button" className="erp-linkbtn" disabled={act.busy} data-tip="Geliefert, auf keiner Position – dazu"
            onClick={() => put(() => api.linePiece(order, line.id, p))}>+ <IdentText text={formatObjectId(p)} /></button>
        ))}
      </div>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function LineEditor({ order, line, money, onClose }: {
  order: number; line: MoneyLine; money: OrderMoney; onClose: () => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState<LineForm>(() => formOf(line));
  const [refusal, setRefusal] = useState<Refusal>(null);
  const drop = useAction('Nicht entfernt.');
  // Was der Server an der Position bemängelt und einem Feld zuordnet (Zollangaben), steht an diesem Feld.
  const shown: Refusal = refusal ?? (line.problem && line.problem_field ? { field: line.problem_field, msg: line.problem } : null);
  const { status, errorMsg } = useAutosaveValue(form, async (v) => {
    try {
      qc.setQueryData(qk.orderMoney(order), await api.changeOrderLine(order, line.id, bodyOf(v, money)));
      setRefusal(null);
    } catch (e) { setRefusal(refusalOf(e, 'Nicht gespeichert.')); throw e; }
  });
  const remove = async () => {
    const res = await drop.run(() => api.dropOrderLine(order, line.id));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onClose(); }
  };
  return (
    <div style={{ padding: '12px 0 14px', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span className="ix-micro">Position {line.pos}</span>
        <SaveStatusIndicator status={status} errorMsg={errorMsg} />
        <span style={{ marginLeft: 'auto' }}><Amount value={line.net} currency={money.currency} /></span>
        <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Position entfernen"
          data-tip="Position entfernen" disabled={drop.busy} onClick={() => void remove()}><Trash2 size={14} /></button>
        <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Fertig" data-tip="Fertig – gespeichert wird von selbst"
          onClick={onClose}><Check size={14} /></button>
      </div>
      <LineFields form={form} set={(p) => setForm((f) => ({ ...f, ...p }))} money={money} refusal={shown} />
      {form.kind === 'goods' && <LinePieces order={order} line={line} />}
      {line.problem && !line.problem_field && <p style={{ margin: 0, fontSize: 13, color: 'var(--warning)' }}>{line.problem}</p>}
      {drop.error && <ErrorText msg={drop.error} />}
    </div>
  );
}

/** **Eine Position dazu** – sie entsteht mit «Hinzufügen» (oder Enter), danach speichert sie selbst. */
function NewLine({ order, money, onClose }: { order: number; money: OrderMoney; onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState<LineForm>(EMPTY);
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Nicht hinzugefügt.');
  const add = async () => {
    setRefusal(null);
    const res = await run(() => api.addOrderLine(order, bodyOf(form, money)), (e) => setRefusal(refusalOf(e, 'Nicht gespeichert.')));
    if (res) { qc.setQueryData(qk.orderMoney(order), res); onClose(); }
  };
  return (
    <div style={{ padding: '12px 0 14px', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 10 }}>
      <span className="ix-micro">Neue Position</span>
      <LineFields form={form} set={(p) => setForm((f) => ({ ...f, ...p }))} money={money} refusal={refusal}
        onEnter={() => void add()} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={() => void add()}>
          <Plus size={14} /> Hinzufügen
        </button>
        <button type="button" className="erp-actbtn" onClick={onClose}><Undo2 size={14} /> Zurück</button>
      </div>
    </div>
  );
}

/**
 * ►►► **Die Positionen** (E5 Runde 2, C4) – eine Zeile je Position; ein Klick öffnet den Editor nur für
 * diese (Auto-Save), «+ Position» ist selbst eine Zeile. Nach der Zusage bzw. der ersten Rechnung
 * (`may_edit` aus) ändern sie sich nicht mehr und stehen zugeklappt als eine Zeile. Die Steuer steht an
 * der Zeile nur, wenn der Auftrag mehr als einen Satz hat. ◄◄◄
 */
export function LineList({ order, money }: { order: number; money: OrderMoney }) {
  const form = useMoneyForm();
  const finish = useOrderFinish(order);
  const [unfolded, setUnfolded] = useState<boolean | null>(null);
  // Nach der Zusage bis zur Schlussrechnung: Stücke zuordnen geht noch (`finish.assign`), sonst nichts.
  const assigning = !money.may_edit && !money.cancelled && money.stage !== 'invoiced';
  // Hält ein geliefertes Stück ohne Position die Schlussrechnung (T7), stehen die Positionen von selbst offen da.
  // Ebenso, wenn eine Position mehr zählt, als gut geliefert ist.
  const waiting = assigning && ((money.ownership === 'party' && !!finish.data?.unbilled.length) || money.lines.some((l) => l.short));
  const shown = unfolded ?? (money.may_edit || waiting);
  const editing = form.open?.key.startsWith('line:') ? form.open.key.slice(5) : null;
  const close = () => form.close();
  const rates = money.split.length > 1;
  const cur = money.currency;
  const head = (
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
      <span className="ix-micro">Positionen</span>
      {!money.may_edit && money.lines.length > 0 && (
        <button type="button" className="erp-linkbtn" aria-expanded={shown} onClick={() => setUnfolded(!shown)}>
          {shown ? 'zuklappen' : `${money.lines.length} ${money.lines.length === 1 ? 'Position' : 'Positionen'} zeigen`}
        </button>
      )}
    </div>
  );
  if (!money.may_edit && !shown) return head;
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {head}
      <div style={{ borderTop: '1px solid var(--border-1)', marginTop: 4 }}>
        {money.lines.map((l) => (money.may_edit && editing === String(l.id)
          ? <LineEditor key={l.id} order={order} line={l} money={money} onClose={close} />
          : (
            <Fragment key={l.id}>
              <LineRow line={l} currency={cur} rates={rates}
                onOpen={money.may_edit ? () => form.show(`line:${l.id}`, 'row') : undefined} />
              {assigning && l.kind === 'goods' && <LinePieces order={order} line={l} below />}
              {l.short && <ShortLine order={order} line={l} />}
            </Fragment>
          )))}
        {money.may_edit && (editing === 'new'
          ? <NewLine order={order} money={money} onClose={close} />
          : (
            <button type="button" className="erp-line-add" onClick={() => form.show('line:new', 'row')}>
              <Plus size={14} aria-hidden /> Position
            </button>
          ))}
      </div>
    </div>
  );
}

/** **Nur Geliefertes verrechnen** – die Position zählt mehr, als gut geliefert ist: kürzen, mit Grund (T7). */
function ShortLine({ order, line: l }: { order: number; line: MoneyLine }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState('');
  const act = useAction('Nicht gekürzt.');
  return (
    <div className="erp-box" style={{ margin: '4px 0 12px' }}>
      <Quiet>Geliefert sind {l.short} von {l.quantity} {l.unit}. Nachliefern und zuordnen, oder nur das Gelieferte verrechnen
        {l.short?.startsWith('0 ') ? ' (die Position fällt weg)' : ''}.</Quiet>
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required
        info="Warum weniger geliefert wurde. Steht mit Ihrem Namen bei den Abweichungen am Auftrag." />
      <Steady>
        <ActionButton icon={Check} label="Nur Geliefertes verrechnen" worded height={ACT_H.inline} disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(async () => { qc.setQueryData(qk.orderMoney(order), await api.billDelivered(order, l.id, reason.trim())); })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Eine Position als Zeile – Bezeichnung, Menge × Preis (die Steuer nur bei mehreren Sätzen), Betrag. */
function LineRow({ line: l, currency, rates, onOpen }: {
  line: MoneyLine; currency: string; rates: boolean; onOpen?: () => void;
}) {
  const zero = l.zero_reason ? `${SEP}${lookup(ZERO_REASONS, l.zero_reason) ?? l.zero_reason}` : '';
  const extension = l.warranty_piece != null ? `${SEP}Garantie + ${l.warranty_months} Monate${SEP}Stück ${l.warranty_piece}` : '';
  const article = l.article != null ? `${SEP}Artikel ${formatObjectId(l.article.object_id)}` : '';
  const claim = l.claim_piece != null ? `${SEP}Garantiefall ${formatObjectId(l.claim_piece)}` : '';
  const pieces = l.pieces?.length ? `${SEP}${l.pieces.length} Stück` : '';
  const customs = l.customs ? [l.hs_code && `Zolltarif ${l.hs_code}`, l.origin && `Ursprung ${l.origin}`].filter(Boolean).map((x) => `${SEP}${x}`).join('') : '';
  const body = (
    <>
      <span className="erp-line-text">
        <span style={{ color: 'var(--fg-3)', marginRight: 8 }} className="ix-tnum">{l.pos}</span>{l.text || <Quiet>ohne Bezeichnung</Quiet>}
        <span className="erp-line-meta ix-tnum">{l.quantity} {l.unit} × {formatAmount(l.price)}{rates ? `${SEP}${l.tax_word}` : ''}{zero}<IdentText text={article + extension + claim} />{pieces}{customs}</span>
        {l.problem && <span className="erp-line-problem"><TriangleAlert size={12} aria-hidden /> {l.problem}</span>}
      </span>
      <Amount value={l.net} currency={currency} />
    </>
  );
  return onOpen
    ? <button type="button" className="erp-line" onClick={onOpen} data-tip="Ändern">{body}</button>
    : <div className="erp-line">{body}</div>;
}
