'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Boxes, Check, PackagePlus } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { PIECE_WORDS } from '@/lib/vocab';
import { SEP } from '@/lib/words';
import { day } from '@/lib/when';
import { Label, Segmented } from '@/components/erp/controls';
import { Card } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { BackButton } from '@/components/erp/order/order-offer';
import { Field } from '@/components/form/field';
import { findHolder, findParty, PieceLine } from './piece-ui';
import type { Article, OpenLine, Stock, Supply } from '@/types';

type Origin = keyof typeof PIECE_WORDS.origin;

/** So viele Stücke stehen im Abschnitt, die übrigen auf einen Klick darunter in voller Breite. */
const SHOWN = 3;

function useStock(id: number) {
  return useQuery({
    queryKey: qk.stock(id),
    queryFn: ({ signal }) => api.articleStock(id, { signal }),
    meta: { what: 'Bestand' },
  });
}

/**
 * ►►► **Bestand** am Artikel (E9): «frei bei uns» (R14) neben dem Mindestbestand – darunter liegt die Aufgabe
 * «Nachbestellen» (Sprungziel `bestand`) –, die Stücke, und «Eingang»: Stücke entstehen vom Lieferanten, vom Kunden
 * oder gefunden, je Stück eine Nummer. Ohne Stück ist die Kachel gestrichelt und bietet den Eingang an. ◄◄◄
 */
export function ArticleStock({ article }: { article: Article }) {
  const id = article.object_id;
  const [open, setOpen] = useState(false);
  const s = useStock(id).data;
  const none = !!s && !open && !s.below && !Object.keys(s.by_state).length;
  return (
    <Card title="Bestand" icon={Boxes} jump dashed={none} todo={{ part: 'bestand', objectId: id }}
      info="Frei bei uns zählt nur, was uns gehört, bei uns liegt, nicht gesperrt und in keinem Auftrag ist.">
      {!s ? <Skeleton lines={3} /> : (
        <>
          {none ? s.may_receive && <span className="erp-lab">Noch keine Stücke.</span> : <Summary s={s} />}
          <SupplyNotice article={id} />
          {s.may_receive ? (
            open ? <Receive article={id} s={s} onDone={() => setOpen(false)} />
              : (
                <div>
                  <ActionButton icon={PackagePlus} label="Eingang" tone="primary" height={ACT_H.main}
                    onClick={() => setOpen(true)} />
                </div>
              )
          ) : s.receive_problem && <span className="erp-lab">{s.receive_problem}</span>}
          {s.pieces.length > 0 && <div>{s.pieces.slice(0, SHOWN).map((p) => <PieceLine key={p.object_id} p={p} />)}</div>}
        </>
      )}
    </Card>
  );
}

/** ►► **Die übrigen Stücke** – unter dem Bestand, in voller Breite, zuerst nur ihre Zahl: hundert Zeilen machten sonst die
 *  Kachel daneben so hoch wie sich. Dieselbe Abfrage. ◄◄ */
export function ArticlePieces({ article }: { article: Article }) {
  const [all, setAll] = useState(false);
  const rest = useStock(article.object_id).data?.pieces.slice(SHOWN) ?? [];
  if (!rest.length) return null;
  if (!all) {
    return (
      <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ height: ACT_H.stage }} onClick={() => setAll(true)}>
        {rest.length === 1 ? 'Ein weiteres Stück zeigen' : `${rest.length} weitere Stücke zeigen`}</button>
    );
  }
  return (
    <Card title="Weitere Stücke" icon={Boxes}>
      <div>{rest.map((p) => <PieceLine key={p.object_id} p={p} />)}</div>
    </Card>
  );
}

function Summary({ s }: { s: Stock }) {
  const counts = Object.entries(s.by_state)
    // «frei bei uns» steht schon fett davor – je Stück gezählt nur, wo Menge und Zahl der Stücke auseinandergehen.
    .filter(([k, n]) => !(k === 'free' && n === Number(s.free)))
    .map(([k, n]) => `${n} ${(PIECE_WORDS.state as Record<string, string>)[k] ?? k}`).join(SEP);
  return (
    <div style={{ display: 'flex', gap: 16, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13 }}>
      <span style={{ color: 'var(--fg-1)', fontWeight: 600 }} className="ix-tnum">
        Frei bei uns {Number(s.free)} {s.unit}
      </span>
      {s.min_stock != null && (
        <span className="ix-tnum" style={{ color: s.below ? 'var(--warning)' : 'var(--fg-3)' }}
          data-tip={s.below ? 'Darunter ist «Nachbestellen» eine Aufgabe (Büro).' : undefined}>
          Mindestbestand {Number(s.min_stock)} {s.unit}{s.below ? ' – nachbestellen' : ''}
        </span>
      )}
      {counts && <span style={{ color: 'var(--fg-3)' }}>{counts}</span>}
    </div>
  );
}

/**
 * ►► **«Ware fehlt»** (E15, R39) – was die nächsten Wiederholungen brauchen und nicht da ist: ein Satz mit Menge,
 * Termin und «bestellen bis», dazu «Bestellt» mit der Menge. Danach ruht die Meldung, bis die Ware da sein müsste. ◄◄
 */
function SupplyNotice({ article }: { article: number }) {
  const q = useQuery({
    queryKey: qk.supply(article), queryFn: ({ signal }) => api.articleSupply(article, { signal }), meta: { what: 'Ware fehlt' },
  });
  const [quantity, setQuantity] = useState<string | null>(null);
  const act = useAction('Nicht gespeichert.');
  const d = q.data;
  const coming = d?.coming ?? [];
  if (!d || (!d.miss && !coming.length)) return null;
  const value = quantity ?? (d.miss ? String(Number(d.miss.short)) : '');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
      {d.miss && <span style={{ color: d.miss.due ? 'var(--warning)' : 'var(--fg-2)' }}>{d.miss.sentence}</span>}
      {coming.map((c) => <Coming key={c.id} article={article} c={c} unit={d.unit} />)}
      {d.miss && !d.miss.made && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ width: 160 }}>
            <Field name="quantity" label={`Menge (${d.unit})`} value={value} onChange={setQuantity}
              info="So viel haben Sie bestellt. Aus Bestellung und Eingang lernt das ERP die Lieferzeit." />
          </div>
          <Steady>
            <ActionButton icon={Check} label="Bestellt" tone="primary" height={ACT_H.inline} disabled={act.busy || !value.trim()}
              onClick={() => void act.run(async () => { await api.markOrdered(article, value.trim()); setQuantity(null); })} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** ►► **Eine Bestellung, die noch unterwegs ist** – was davon fehlt, bis wann; kommt der Rest nicht mehr (oder war es
 *  vertippt), sagt das jemand mit einem Grund. ◄◄ */
function Coming({ article, c, unit }: { article: number; c: NonNullable<Supply['coming']>[number]; unit: string }) {
  const [reason, setReason] = useState<string | null>(null);
  const act = useAction('Nicht gespeichert.');
  const drop = () => void act.run(() => api.dropOrdered(article, c.id, (reason ?? '').trim()));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 12, alignItems: 'baseline', flexWrap: 'wrap' }}>
        <span className="ix-tnum" style={{ color: c.late ? 'var(--warning)' : 'var(--fg-3)' }}>
          {c.quantity === c.whole ? '' : `Noch ${Number(c.quantity)} von `}{Number(c.whole)} {unit} bestellt am {day(c.day)}, {c.late ? 'überfällig seit' : 'erwartet bis'} {day(c.expected)}
        </span>
        {reason == null && (
          <button type="button" className="erp-linkbtn" data-tip="Was noch fehlt, ist dann nicht mehr unterwegs"
            onClick={() => setReason('')}>Kommt nicht mehr</button>
        )}
      </div>
      {reason != null && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 200px' }}>
            <Field name="reason" label="Warum kommt es nicht mehr?" value={reason} onChange={setReason} maxLength={500} required autoFocus
              placeholder="Nicht mehr lieferbar" error={act.error || null} onEnter={drop} />
          </div>
          <Steady>
            <ActionButton icon={Check} label="Kommt nicht mehr" tone="primary" height={ACT_H.inline} disabled={act.busy || !reason.trim()} onClick={drop} />
            <BackButton onClick={() => { setReason(null); act.setError(null); }} />
          </Steady>
        </div>
      )}
    </div>
  );
}

/** Was der Eingang braucht, als Text, wie getippt. */
interface Form {
  origin: Origin | ''; count: string; content: string; lot: string; party: number | null;
  line: string; holder: number | null; certificate: number | null; owner: number | null; reason: string; name: string;
}
const EMPTY: Form = { origin: '', count: '1', content: '', lot: '', party: null, line: '', holder: null, certificate: null, owner: null, reason: '', name: '' };

function findDocument(q: string) {
  return api.documentTargets(q).then((rows) => rows
    .filter((r) => r.type === 'document').map((r) => ({ object_id: r.object_id, name: r.label })));
}

/**
 * **Eingang** – woher (ohne Vorbelegung), wie viele, Inhalt je Stück; vom Lieferanten dazu Los und Zeugnis, wenn der
 * Artikel sie verlangt (R12), und die Ware-Zeile seiner Lieferantenrechnung (der Einstand); gefunden mit Grund.
 * Die Abweisung steht an ihrem Feld.
 */
function Receive({ article, s, onDone }: { article: number; s: Stock; onDone: () => void }) {
  const [f, setF] = useState<Form>(EMPTY);
  const [at, setAt] = useState<Record<string, string>>({});
  const { busy, error, setError, run } = useAction('Nicht eingegangen.');
  const set = (p: Partial<Form>) => { setF((x) => ({ ...x, ...p })); setAt({}); setError(null); };
  const lines = useQuery({
    queryKey: qk.openLines(article, f.party),
    queryFn: () => api.openLines(article, f.party as number),
    enabled: f.origin === 'supplier' && f.party != null,
    meta: { what: 'Belegzeilen' },
  });
  // Bestelltes, das als «gefunden» erfasst wird, käme mit der Lieferung ein zweites Mal herein.
  const supply = useQuery({
    queryKey: qk.supply(article), queryFn: ({ signal }) => api.articleSupply(article, { signal }), meta: { what: 'Ware fehlt' },
  }).data;
  const underway = (supply?.coming ?? []).reduce((n, c) => n + Number(c.quantity), 0);
  // Mit einer Belegzeile haben wir es gekauft; Material eines Kunden und Gefundenes sagen selbst, wem es gehört.
  const ownable = f.origin === 'supplier' && !f.line;
  const submit = () => void run(async () => {
    await api.receivePieces(article, {
      origin: f.origin as Origin, count: Number(f.count || '1'), content: f.content.trim() || null,
      lot: f.lot.trim() || null, party: f.party, line: f.line ? Number(f.line) : null, holder: f.holder,
      certificate: f.certificate, owner: ownable ? f.owner : null, reason: f.reason.trim() || null, designation: f.count.trim() === '1' ? f.name.trim() || null : null,
    });
    onDone();
  }, (e) => {
    if (e instanceof ApiError && e.field) { setAt({ [e.field]: e.message, ...(e.fields ?? {}) }); setError(null); }
  });
  const supplier = f.origin === 'supplier';
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16, padding: '12px 0', borderTop: '1px solid var(--border-1)' }}>
      <div>
        <Label missing={!f.origin}>Woher</Label>
        <Segmented value={f.origin} onChange={(v) => set({ origin: v as Origin, party: null, line: '' })}
          options={(Object.keys(PIECE_WORDS.origin) as Origin[]).map((k) => ({ value: k, label: PIECE_WORDS.origin[k] }))} />
        {at.origin && <ErrorText msg={at.origin} />}
      </div>
      {f.origin && (
        <div className="kt-grid2">
          <Field name="count" label="Wie viele Stücke" value={f.count} onChange={(count) => set({ count })} decimals={0}
            required error={at.count} info="Je Stück eine eigene Nummer, 1 bis 500." />
          <Field name="content" label={`Inhalt je Stück${s.unit ? ` (${s.unit})` : ''}`} value={f.content}
            onChange={(content) => set({ content })} decimals={3} error={at.content}
            info="Etwa «6» bei einer Stange zu 6 m; leer = 1." />
          {f.origin !== 'found' && (
            <ObjectSelect label={supplier ? 'Lieferant' : 'Kunde'} value={f.party} required
              onChange={(party) => set({ party, line: '' })} find={findParty} kind="object" error={at.party} />
          )}
          {(supplier || s.needs_lot) && (
            <Field name="lot" label="Los / Charge-Nr." value={f.lot} onChange={(lot) => set({ lot })} maxLength={100}
              required={supplier && s.needs_lot} error={at.lot}
              info={supplier ? 'Wie es der Lieferant auf Lieferschein oder Zeugnis nennt.' : 'Wie es am Stück oder auf seinem Papier steht. Leer, wenn unbekannt.'} />
          )}
          {supplier && s.needs_certificate && (
            <ObjectSelect label="Zeugnis" value={f.certificate} required onChange={(certificate) => set({ certificate })}
              find={findDocument} kind="object" placeholder="Das abgelegte Zeugnis – Nummer oder Name" error={at.certificate} />
          )}
          {supplier && f.party != null && (
            <LinePick lines={lines.data ?? []} value={f.line} onChange={(line) => set({ line })} error={at.line} />
          )}
          {f.origin === 'found' && (
            <Field name="reason" label="Grund" value={f.reason} onChange={(reason) => set({ reason })} maxLength={500}
              required error={at.reason} info="Etwa «Anfangsbestand» oder «bei der Inventur gefunden»." />
          )}
          {f.count.trim() === '1' && (
            <Field name="designation" label="Bezeichnung" value={f.name} onChange={(name) => set({ name })} maxLength={120}
              error={at.designation} info="Etwa «Halle 2, 5 t». Steht auch auf Lieferschein und Prüfprotokoll. Internes gehört in eine Notiz." />
          )}
          {ownable && (
            <ObjectSelect label="Gehört" value={f.owner} onChange={(owner) => set({ owner })} find={findParty} kind="object"
              emptyOption={s.company} error={at.owner} />
          )}
          <ObjectSelect label="Ort" value={f.holder} onChange={(holder) => set({ holder })} find={findHolder}
            kind="object" emptyOption={s.company} error={at.holder} />
        </div>
      )}
      {f.origin === 'found' && underway > 0 && (
        <Quiet>Bestellt sind noch {underway} {supply?.unit}. Ist es diese Lieferung, oben «Vom Lieferanten» wählen.</Quiet>
      )}
      {at.n && <ErrorText msg={at.n} />}
      {error && <ErrorText msg={error} />}
      <Steady>
        <div style={{ display: 'flex', gap: 8 }}>
          <ActionButton icon={PackagePlus} label="Eingang buchen" tone="primary" height={ACT_H.main}
            disabled={busy || !f.origin} onClick={submit} />
          <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ height: ACT_H.main }} onClick={onDone}>
            Zurück
          </button>
        </div>
      </Steady>
    </div>
  );
}

/** **Woher der Einstand kommt**: eine Ware-Zeile der Lieferantenrechnungen dieses Lieferanten – oder ohne Preis. */
function LinePick({ lines, value, onChange, error }: {
  lines: OpenLine[]; value: string; onChange: (v: string) => void; error?: string;
}) {
  if (!lines.length) return <Quiet>Keine offene Ware-Zeile einer Lieferantenrechnung – das Stück ist ohne Preis.</Quiet>;
  return (
    <div style={{ gridColumn: '1 / -1' }}>
      <Label>Belegzeile</Label>
      <Segmented value={value} onChange={(v) => onChange(v === value ? '' : v)}
        options={lines.map((l) => ({
          value: String(l.id),
          label: [`Rechnung ${l.bill}`, l.text, `noch ${Number(l.left)} ${l.same_unit ? l.unit : 'Stk'}`].join(SEP),
        }))} />
      {error && <ErrorText msg={error} />}
    </div>
  );
}
