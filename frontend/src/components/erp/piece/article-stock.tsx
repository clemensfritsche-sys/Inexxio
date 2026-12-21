'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PackagePlus } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { PIECE_WORDS } from '@/lib/vocab';
import { SEP } from '@/lib/words';
import { Label, Segmented } from '@/components/erp/controls';
import { Card, TodoAt } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import { findHolder, findParty, PieceLine } from './piece-ui';
import type { Article, OpenLine, Stock } from '@/types';

type Origin = keyof typeof PIECE_WORDS.origin;

/**
 * ►►► **Bestand** am Artikel (E9): «frei bei uns» (R14) neben dem Mindestbestand – darunter liegt die Aufgabe
 * «Nachbestellen» (Sprungziel `bestand`) –, die Stücke, und «Eingang»: Stücke entstehen vom Lieferanten, vom Kunden
 * oder gefunden, je Stück eine Nummer. ◄◄◄
 */
export function ArticleStock({ article }: { article: Article }) {
  const id = article.object_id;
  const stock = useQuery({
    queryKey: qk.stock(id),
    queryFn: ({ signal }) => api.articleStock(id, { signal }),
    meta: { what: 'Bestand' },
  });
  const [open, setOpen] = useState(false);
  const s = stock.data;
  return (
    <Card title="Bestand" jump info="Frei bei uns zählt nur, was uns gehört, bei uns liegt, nicht gesperrt und in keinem Auftrag ist.">
      <TodoAt part="bestand" objectId={id}>
        {!s ? <Skeleton lines={3} /> : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Summary s={s} />
            {s.may_receive ? (
              open ? <Receive article={id} s={s} onDone={() => setOpen(false)} />
                : (
                  <Steady>
                    <ActionButton icon={PackagePlus} label="Eingang" tone="primary" height={ACT_H.inline}
                      onClick={() => setOpen(true)} />
                  </Steady>
                )
            ) : s.receive_problem && <Quiet>{s.receive_problem}</Quiet>}
            {s.pieces.length ? s.pieces.map((p) => <PieceLine key={p.object_id} p={p} />)
              : <Quiet>Noch keine Stücke.</Quiet>}
          </div>
        )}
      </TodoAt>
    </Card>
  );
}

function Summary({ s }: { s: Stock }) {
  const counts = Object.entries(s.by_state)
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

/** Was der Eingang braucht, als Text, wie getippt. */
interface Form {
  origin: Origin | ''; count: string; content: string; lot: string; party: number | null;
  line: string; holder: number | null; certificate: number | null; reason: string;
}
const EMPTY: Form = { origin: '', count: '1', content: '', lot: '', party: null, line: '', holder: null, certificate: null, reason: '' };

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
  const submit = () => void run(async () => {
    await api.receivePieces(article, {
      origin: f.origin as Origin, count: Number(f.count || '1'), content: f.content.trim() || null,
      lot: f.lot.trim() || null, party: f.party, line: f.line ? Number(f.line) : null, holder: f.holder,
      certificate: f.certificate, reason: f.reason.trim() || null,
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
              onChange={(party) => set({ party, line: '' })} find={findParty} kind="object" />
          )}
          {supplier && (
            <Field name="lot" label="Los / Charge-Nr." value={f.lot} onChange={(lot) => set({ lot })} maxLength={100}
              required={s.needs_lot} error={at.lot} info="Wie es der Lieferant auf Lieferschein oder Zeugnis nennt." />
          )}
          {supplier && s.needs_certificate && (
            <ObjectSelect label="Zeugnis" value={f.certificate} required onChange={(certificate) => set({ certificate })}
              find={findDocument} kind="object" placeholder="Das abgelegte Zeugnis – Nummer oder Name" />
          )}
          {supplier && f.party != null && (
            <LinePick lines={lines.data ?? []} value={f.line} onChange={(line) => set({ line })} error={at.line} />
          )}
          {f.origin === 'found' && (
            <Field name="reason" label="Grund" value={f.reason} onChange={(reason) => set({ reason })} maxLength={500}
              required error={at.reason} info="Etwa «Anfangsbestand» oder «bei der Inventur gefunden»." />
          )}
          <ObjectSelect label="Ort" value={f.holder} onChange={(holder) => set({ holder })} find={findHolder}
            kind="object" placeholder="Leer = die Gesellschaft" emptyOption="Die Gesellschaft" />
        </div>
      )}
      {(at.party || at.certificate || at.holder || at.n) && <ErrorText msg={at.party || at.certificate || at.holder || at.n} />}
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
