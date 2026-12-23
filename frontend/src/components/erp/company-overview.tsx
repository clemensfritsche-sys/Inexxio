'use client';

import { useState, type ReactNode } from 'react';
import { ArrowRight, FileUp } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { jumpToPart } from '@/lib/jump';
import { daysLeft, moneyWeeks, type Due } from '@/lib/money-weeks';
import { qk } from '@/lib/queries';
import { formatAmount } from '@/lib/utils';
import { day, dayWritten, monthTitle, today } from '@/lib/when';
import { joined } from '@/lib/words';
import type { PayRunView, Todo, TodoItem, VatReturn } from '@/types';
import { Card, TileRow } from '@/components/erp/detail-frame';
import { Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';

/**
 * ►►► **Der Anfang der Seite einer eigenen Gesellschaft: was zählt, was zu tun ist** (Kachelseite, Inhaber 23.12.2026). ◄◄◄
 * Zuoberst die schwarze Kachel (verdient, zu tun, offen) und was in den nächsten Wochen kommt und geht; dann «Zu tun», dann MWST,
 * Lohn und Bank mit ihrem Stand. **Nur Auskunft**: jede Zahl kommt aus derselben Abfrage wie ihr Abschnitt weiter unten, ein
 * Klick springt dorthin – gehandelt wird nur dort. Verdient, MWST, Lohn und Bank sieht nur der Admin.
 */
export function CompanyOverview({ company, currency, isAdmin, todo }: {
  company: number; currency: string; isAdmin: boolean; todo: Todo | null | undefined;
}) {
  return (
    <>
      <TileRow cols="5-7">
        <Summary company={company} currency={currency} isAdmin={isAdmin} todo={todo} />
        <Flow company={company} currency={currency} />
      </TileRow>
      <Tasks items={todo?.items ?? []} />
      {isAdmin && (
        <TileRow cols="4-4-4">
          <Vat company={company} />
          <Pay company={company} />
          <Bank company={company} />
        </TileRow>
      )}
    </>
  );
}

/** Ganze Franken: hier zählt die Grösse, die Rappen stehen im Abschnitt. */
const whole = (v: string | number) => (Number(v) < 0 ? `−${formatAmount(Math.abs(Number(v)), 0)}` : formatAmount(v, 0));

/** Zum Abschnitt – ein Wort rechts im Kopf der Kachel. */
function Go({ to }: { to: string }) {
  return <button type="button" className="erp-linkbtn" onClick={() => jumpToPart(to)}>Öffnen <ArrowRight size={13} aria-hidden /></button>;
}

/** Eine Zahl, die zu ihrer Stelle springt. */
function Jump({ to, value, word }: { to: string; value: string; word: string }) {
  return (
    <button type="button" className="erp-go" onClick={() => jumpToPart(to)}>
      <span className="erp-mid">{value}</span><span className="erp-lab">{word}</span>
    </button>
  );
}

// ─── Die schwarze Kachel ────────────────────────────────────────────────────

function Summary({ company, currency, isAdmin, todo }: {
  company: number; currency: string; isAdmin: boolean; todo: Todo | null | undefined;
}) {
  const r = useQuery({
    queryKey: qk.companyLedger(company, null), queryFn: ({ signal }) => api.companyLedger(company, null, { signal }),
    enabled: isAdmin, meta: { what: 'Bilanz und Gewinn' },
  }).data;
  const due = useDue(company).data;
  const sum = (rows: { currency: string; open: string }[] | undefined) => rows?.find((s) => s.currency === currency)?.open ?? 0;
  const sales = Number(r?.parts.find((p) => p.key === 'profit')?.groups.find((g) => g.key === 'sales')?.amount ?? 0);
  const profit = Number(r?.profit ?? 0);
  // Ein Anteil nur, wo er etwas sagt: mit Umsatz und Gewinn.
  const share = sales > 0 && profit > 0 ? Math.min(100, (profit / sales) * 100) : null;
  const n = todo?.count ?? 0;
  return (
    <Card title="Überblick" jump dark right={<span className="erp-lab">in {r ? 'CHF' : currency}</span>}>
      <div className="erp-nums">
        {isAdmin && (r
          ? <div><span className="erp-big">{whole(Math.abs(profit))}</span>
              <span className="erp-lab">{joined([`${profit < 0 ? 'Verlust' : 'Verdient'}${r.since ? ` seit ${dayWritten(r.since)}` : ''}`, r.final ? null : 'vorläufig'])}</span></div>
          : <Skeleton lines={2} />)}
        <div><span className="erp-big">{n}</span><span className="erp-lab">zu tun</span></div>
      </div>
      {share != null && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <div className="erp-meter" aria-hidden><i className="is-now" style={{ flex: `${share} 0 0` }} /><i style={{ flex: `${100 - share} 0 0` }} /></div>
          <span className="erp-lab">{formatAmount(share, 0)} % vom Umsatz bleiben</span>
        </div>
      )}
      {r?.warning && <span style={{ fontSize: 13 }}>{r.warning}</span>}
      <div className="erp-goes">
        {due && <Jump to="offene-posten" value={whole(sum(due.inSums))} word="Kunden schulden uns" />}
        {due && <Jump to="lieferanten" value={whole(sum(due.outSums))} word="Wir schulden Lieferanten" />}
        {r && <Jump to="bilanz" value={whole(r.own)} word="Eigenes Geld" />}
      </div>
    </Card>
  );
}

// ─── Was kommt und geht ─────────────────────────────────────────────────────

/** So viele Seiten zu 30 lädt das Bild höchstens – mehr offene Rechnungen sagt ein Satz. */
const PAGES = 10;

async function all<T, S>(page: (after?: string) => Promise<{ items: T[]; sums?: S[]; next?: string | null }>) {
  const items: T[] = [];
  let next: string | undefined;
  let sums: S[] = [];
  for (let i = 0; i < PAGES; i++) {
    const got = await page(next);
    if (i === 0) sums = got.sums ?? [];
    items.push(...got.items);
    next = got.next ?? undefined;
    if (!next) break;
  }
  return { items, sums, cut: !!next };
}

/** Alle offenen Rechnungen, beide Seiten – unter dem Schlüssel der offenen Posten, lädt also mit ihnen neu. */
function useDue(company: number) {
  return useQuery({
    queryKey: [...qk.openItems(company), 'all'],
    queryFn: async ({ signal }) => {
      const [a, b] = await Promise.all([all((n) => api.openItems(company, n, { signal })), all((n) => api.payables(company, n, { signal }))]);
      return {
        comes: a.items.map((i): Due => ({ due: i.due, overdue: i.overdue, open: i.open, currency: i.currency })),
        goes: b.items.map((i): Due => ({ due: i.due_on, overdue: i.overdue, open: i.open, currency: i.currency })),
        inSums: a.sums, outSums: b.sums, cut: a.cut || b.cut,
      };
    },
    meta: { what: 'Offene Rechnungen' },
  });
}

function Flow({ company, currency }: { company: number; currency: string }) {
  const d = useDue(company).data;
  if (!d) return <Card title="Was kommt und geht"><Skeleton lines={5} /></Card>;
  const weeks = moneyWeeks(d.comes, d.goes, currency, today());
  const total = (side: 'in' | 'out') => weeks.reduce((n, w) => n + w[side], 0);
  const top = Math.max(1, ...weeks.map((w) => w.in));
  const low = Math.max(1, ...weeks.map((w) => w.out));
  // EIN Massstab für beide Seiten: oben 76 px, unten 44 px Platz neben der Zahl.
  const px = Math.min(76 / top, 44 / low);
  const others = [...new Set([...d.inSums, ...d.outSums].map((s) => s.currency))].filter((c) => c !== currency);
  const none = !total('in') && !total('out');
  return (
    <Card title="Was kommt und geht" right={<Go to="offene-posten" />}
      info="Offene Rechnungen nach dem Tag, an dem sie fällig sind. Löhne, Steuern und der Bankstand sind nicht dabei.">
      <div className="erp-nums">
        <div><span className="erp-mid">{whole(total('in'))}</span><span className="erp-lab"><i className="erp-key" />kommt</span></div>
        <div><span className="erp-mid">{whole(total('out'))}</span><span className="erp-lab"><i className="erp-key is-out" />geht</span></div>
        {weeks[0].in + weeks[0].out > 0 && (
          <div><span className="erp-mid">{whole(weeks[0].in + weeks[0].out)}</span><span className="erp-lab"><i className="erp-key is-over" />davon überfällig</span></div>)}
      </div>
      {none ? <Quiet>Keine offenen Rechnungen.</Quiet> : (
        <div className="erp-flow">
          {weeks.map((w) => (
            <div key={w.key} className={w.over ? 'is-over' : undefined}
              data-tip={w.in || w.out ? `${w.over ? 'Überfällig' : `Fällig ${w.label}`}: ${joined([w.in ? `kommt ${currency} ${formatAmount(w.in)}` : null, w.out ? `geht ${currency} ${formatAmount(w.out)}` : null])}` : undefined}>
              <div className="up">{w.in > 0 && <><span className="ix-tnum">{whole(w.in)}</span><i style={{ height: Math.max(3, w.in * px) }} /></>}</div>
              <hr />
              <div className="down">{w.out > 0 && <><i style={{ height: Math.max(3, w.out * px) }} /><span className="ix-tnum">{whole(w.out)}</span></>}</div>
              <small>{w.label}</small>
            </div>
          ))}
        </div>
      )}
      {others.length > 0 && <Quiet>Dazu Rechnungen in {others.join(' und ')}, hier nicht mitgezählt.</Quiet>}
      {d.cut && <Quiet>Das Bild zeigt die {PAGES * 30} ältesten Rechnungen je Seite.</Quiet>}
    </Card>
  );
}

// ─── Zu tun ─────────────────────────────────────────────────────────────────

/** Was eine Aufgabe hier heisst – nach dem Anfang ihres Schlüssels, einzeln und zu mehreren. Eine unbekannte heisst wie ihre
 *  Stelle («Lohn»): sie fehlt nie, sie ist nur weniger genau. */
const WORDS: Record<string, [string, string?]> = {
  'money-pay': ['Rechnung bezahlen', 'Rechnungen bezahlen'], 'money-bill': ['Lieferantenrechnung buchen', 'Lieferantenrechnungen buchen'],
  'money-import': ['Einfuhr buchen', 'Einfuhren buchen'], 'money-rate': ['Kurs eintragen', 'Kurse eintragen'],
  'bank-statement': ['Kontoauszug einlesen', 'Kontoauszüge einlesen'], 'bank-lines': ['Bankzeilen klären'],
  'vat-return': ['MWST einreichen', 'MWST-Quartale einreichen'], 'books-year': ['Jahr abschliessen', 'Jahre abschliessen'],
  'pay-run': ['Löhne freigeben', 'Lohnmonate freigeben'], 'pay-file': ['Zahlungsdatei erstellen', 'Zahlungsdateien erstellen'],
  'pay-paid': ['Löhne als bezahlt markieren'], 'pay-akonto': ['AHV-Akonto melden'], 'pay-qst': ['Quellensteuer abrechnen'],
  'pay-year': ['Jahresliste Lohn freigeben', 'Jahreslisten Lohn freigeben'], 'pay-rates': ['Lohn-Sätze eintragen'],
  'pay-federal': ['Bundeswerte eintragen'], 'pay-tariff': ['Quellensteuer-Tarif ablegen', 'Quellensteuer-Tarife ablegen'],
  holidays: ['Feiertage eintragen'], legal: ['Rechtstext prüfen', 'Rechtstexte prüfen'], msg: ['Nachricht beantworten', 'Nachrichten beantworten'],
  held: ['Aussortierte Anfrage prüfen', 'Aussortierte Anfragen prüfen'], proposal: ['Vorschlag prüfen', 'Vorschläge prüfen'],
};
const kindOf = (i: TodoItem) => i.key.split(':')[0];
const placeWord = (part: string) => part.charAt(0).toUpperCase() + part.slice(1).replace(/-/g, ' ');

function wordOf(items: TodoItem[]): string {
  const [one, many] = WORDS[kindOf(items[0])] ?? [placeWord(items[0].part)];
  return items.length === 1 ? one : `${items.length} ${many ?? `× ${one}`}`;
}

/** So viele Kacheln auf einmal – der Rest auf einen Klick. */
const SHOWN = 8;

/** Je Sache eine Kachel, in der Reihenfolge des Servers (heute nötig zuerst); die erste trägt den einen roten Knopf. */
function Tasks({ items }: { items: TodoItem[] }) {
  const [more, setMore] = useState(false);
  const byKind = new Map<string, TodoItem[]>();
  for (const i of items) { const k = `${kindOf(i)}:${i.part}`; byKind.set(k, [...(byKind.get(k) ?? []), i]); }
  const groups = [...byKind.values()];
  if (!groups.length) return null;
  return (
    <section aria-label="Zu tun" className="erp-todos">
      {(more ? groups : groups.slice(0, SHOWN)).map((g, n) => (
        <div key={g[0].key} className="erp-todo">
          <b>{wordOf(g)}</b>
          <span className="erp-lab">{g[0].orphan && !g[0].mine ? 'Niemand im Personal kann das' : g[0].why}</span>
          <button type="button" className={`erp-actbtn ${n === 0 ? 'erp-actbtn-main' : 'erp-actbtn-neutral'}`}
            aria-label={`${wordOf(g)}: zur Stelle`} onClick={() => jumpToPart(g[0].part)}>Öffnen</button>
        </div>
      ))}
      {!more && groups.length > SHOWN && (
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setMore(true)}>Alle {groups.length} zeigen</button>)}
    </section>
  );
}

// ─── MWST, Lohn, Bank ───────────────────────────────────────────────────────

/** Der Anfang eines Quartals «2027-Q2» als Tag. */
const quarterStart = (q: string) => `${q.slice(0, 4)}-${String((Number(q.slice(6)) - 1) * 3 + 1).padStart(2, '0')}-01`;

/** Ein Ring: wie viel der Zeit schon vorbei ist, in der Mitte die Zahl. */
function Ring({ share, children }: { share: number; children: ReactNode }) {
  const round = 2 * Math.PI * 44;
  return (
    <div style={{ position: 'relative', width: 116, height: 116, flex: 'none' }}>
      <svg viewBox="0 0 100 100" aria-hidden style={{ width: '100%', height: '100%', transform: 'rotate(-90deg)' }}>
        <circle cx="50" cy="50" r="44" fill="none" stroke="var(--bg-4)" strokeWidth="8" />
        <circle cx="50" cy="50" r="44" fill="none" stroke="var(--inexxio-red)" strokeWidth="8"
          strokeDasharray={`${round * Math.min(1, Math.max(0, share))} ${round}`} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 2 }}>{children}</div>
    </div>
  );
}

function Vat({ company }: { company: number }) {
  const r = useQuery({
    queryKey: qk.companyVat(company, null), queryFn: ({ signal }) => api.companyVat(company, null, { signal }), meta: { what: 'MWST' },
  }).data;
  return (
    <Card title={r ? `MWST Q${r.quarter.slice(6)} ${r.quarter.slice(0, 4)}` : 'MWST'} right={<Go to="mwst" />}>
      {r ? <VatState r={r} /> : <Skeleton lines={4} />}
    </Card>
  );
}

function VatState({ r }: { r: VatReturn }) {
  const back = Number(r.payable) < 0;
  const left = daysLeft(today(), r.due);
  const span = daysLeft(quarterStart(r.quarter), r.due);
  return (
    <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 16 }}>
      <Ring share={(span - left) / span}>
        <span className="erp-mid">{Math.abs(left)}</span>
        <span className="erp-lab">{left < 0 ? 'Tage zu spät' : left === 1 ? 'Tag' : 'Tage'}</span>
      </Ring>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 120px', minWidth: 0 }}>
        <span className="erp-mid">{formatAmount(Math.abs(Number(r.payable)), 0)}</span>
        <span className="erp-lab">{joined([back ? 'Guthaben' : 'Zu bezahlen', r.provisional ? 'Quartal läuft' : null])}</span>
        <span className={left < 0 ? 'erp-lab is-over' : 'erp-lab'}>bis {day(r.due)}</span>
      </div>
    </div>
  );
}

const STEPS = ['Freigeben', 'Zahlungsdatei', 'Bezahlt'];

/** Wie weit der Lohnlauf ist: so weit wie die Person, die am wenigsten weit ist. */
function payStep(run: PayRunView): number {
  const at = run.people.map((p) => (!p.released || p.changed ? 0 : ['released', 'filed', 'paid'].indexOf(p.released.state) + 1));
  return at.length ? Math.min(...at) : 0;
}

function Pay({ company }: { company: number }) {
  const month = today().slice(0, 7);
  const q = useQuery({
    queryKey: qk.payRun(company, month), queryFn: ({ signal }) => api.payRun(company, month, { signal }), meta: { what: 'Lohnlauf' },
  });
  const run = q.data;
  return (
    <Card title={`Lohn ${monthTitle(month)}`} right={<Go to="lohn" />}>
      {run ? <PayState run={run} /> : q.error ? <Quiet>{q.error.message}</Quiet> : <Skeleton lines={4} />}
    </Card>
  );
}

function PayState({ run }: { run: PayRunView }) {
  if (!run.people.length) return <Quiet>Niemand mit Lohnvertrag in diesem Monat.</Quiet>;
  const at = payStep(run);
  const halts = run.people.filter((p) => p.halts.length).length;
  const payout = run.people.reduce((n, p) => n + Number(p.slip?.payout ?? 0), 0);
  return (
    <>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <span className="erp-mid">{formatAmount(payout, 0)}</span>
        <span className="erp-lab">Auszahlung an {run.people.length === 1 ? '1 Person' : `${run.people.length} Personen`}, Zahltag {day(run.payday)}</span>
        {halts > 0 && <span className="erp-lab is-over">{halts === 1 ? '1 Abrechnung hält an' : `${halts} Abrechnungen halten an`}</span>}
      </div>
      <div style={{ marginTop: 'auto' }}>
        <div className="erp-meter" aria-hidden>{STEPS.map((s, i) => <i key={s} className={i < at ? 'is-done' : i === at ? 'is-now' : undefined} />)}</div>
        <span className="erp-lab" style={{ display: 'block', marginTop: 8 }}>
          {at >= STEPS.length ? 'Bezahlt' : `Als Nächstes: ${['freigeben', 'Zahlungsdatei erstellen', 'als bezahlt markieren'][at]}`}</span>
      </div>
    </>
  );
}

function Bank({ company }: { company: number }) {
  const view = useQuery({
    queryKey: qk.companyBank(company), queryFn: ({ signal }) => api.companyBank(company, { signal }), meta: { what: 'Bank' },
  }).data;
  if (!view) return <Card title="Bank"><Skeleton lines={4} /></Card>;
  const known = view.accounts.filter((a) => a.balance != null);
  if (!known.length) {
    return (
      <Card title="Bank" dashed>
        <span className="erp-lab" style={{ color: 'var(--fg-2)' }}>Noch kein Kontoauszug. Mit dem ersten steht hier, wie viel auf der Bank liegt.</span>
        <div style={{ marginTop: 'auto' }}>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => jumpToPart('bankdatei')}><FileUp size={14} aria-hidden />Kontoauszug einlesen</button></div>
      </Card>
    );
  }
  return (
    <Card title="Bank" right={<Go to="bank" />}>
      {known.map((a) => {
        const open = a.months.reduce((n, m) => n + m.open, 0);
        return (
          <div key={a.id} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span className="erp-mid">{a.currency} {whole(a.balance ?? 0)}</span>
            <span className="erp-lab">{joined([a.name, a.until ? `Stand ${day(a.until)}` : null, open ? `${open} zu klären` : null])}</span>
          </div>
        );
      })}
    </Card>
  );
}
