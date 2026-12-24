'use client';

/**
 * ►►► **Das Jahresende im Lohn** – nur der Admin (Lohn-Durchlauf 3, `services/payroll_year`). ◄◄◄
 *
 * **Lohnausweis** an der Person (Formular 11) und die **Jahreslisten** an der eigenen Gesellschaft
 * (AHV-Lohnbescheinigung mit FAK und Akonto-Abgleich · Suva-Lohnsummen mit der erwarteten
 * Lohnsumme des Folgejahres · PK-Lohnmeldung für das neue Jahr). Beide gleich gebaut: die
 * **Vorschau** vom Server (GET, speichert nichts – Ziffern bzw. Spalten, Prüfsumme, der Grund, warum
 * es noch nicht geht), **«Prüfen und freigeben»** mit der Prüfsumme der Vorschau; eine Abweisung
 * (409 `not_filed` · `correction` · `stale` · `released`) steht am Knopf und die Vorschau lädt neu.
 * Danach der Link zum Papier. Gerechnet wird hier nichts.
 */
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarCheck, Check } from 'lucide-react';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Skeleton } from '@/components/erp/skeleton';
import { Field, SelectField } from '@/components/form/field';
import { ApiError, api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { todoChanged } from '@/lib/todo';
import { useAction } from '@/lib/use-action';
import { formatAmount } from '@/lib/utils';
import { NOTHING, day, today } from '@/lib/when';
import type { TodoItem } from '@/types';
import { Pill, Sect } from '../time/time-ui';
import { DocLink, FactLine, rejection } from './pay-ui';
import { SEP } from '@/lib/words';

type Paper = Awaited<ReturnType<typeof api.payYearList>>;
type Data = Record<string, unknown>;
const rec = (v: unknown): Data => (v && typeof v === 'object' ? v as Data : {});
const list = (v: unknown): Data[] => (Array.isArray(v) ? v.map(rec) : []);
const str = (v: unknown) => (v == null ? '' : String(v));

/** Die Jahre zur Wahl – das laufende und die zwei davor. */
const years = () => {
  const y = Number(today().slice(0, 4));
  return [y, y - 1, y - 2].map((x) => ({ value: String(x), label: String(x) }));
};

/** Das Jahr, um das es geht – bis Ende Februar das vergangene (Fristen 30./31.1.), danach das laufende. */
const yearNow = () => String(Number(today().slice(0, 4)) - (Number(today().slice(5, 7)) <= 2 ? 1 : 0));

/** Eine Vorschau lesen – eine Abweisung des Servers (ein Jahr, das er nicht rechnet) ist eine
 *  Antwort mit ihrem Satz, kein «Nicht geladen»; nur ohne Netz bleibt es ein Fehler. */
async function asked(fn: () => Promise<Paper>): Promise<{ paper: Paper | null; refused: string | null }> {
  try {
    return { paper: await fn(), refused: null };
  } catch (e) {
    if (!(e instanceof ApiError) || e.code === 'offline') throw e;
    return { paper: null, refused: e.message };
  }
}

/** **Prüfen und freigeben** – mit der Prüfsumme; der Grund vom Server sperrt den Knopf. */
function Release({ paper, word, onRelease, onStale }: {
  paper: Paper; word: string; onRelease: () => Promise<Paper>; onStale: () => void;
}) {
  const { busy, error, run } = useAction();
  const why = paper.problem ?? (paper.current ? `${word} ist mit genau diesen Abrechnungen freigegeben.` : undefined);
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
        <span data-tip={why ?? (paper.released_document ? 'Eine neue Fassung löst die bisherige ab (Rektifikat).' : undefined)}
          style={{ display: 'inline-flex' }}>
          <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !!why || !paper.checksum}
            onClick={() => run(async () => { await onRelease(); todoChanged(); }, onStale)}>
            <Check size={15} />Prüfen und freigeben</button>
        </span>
        {paper.released_document != null && <DocLink nr={paper.released_document} label={word} />}
        {paper.current && <Pill tone="done" label="Freigegeben" />}
      </div>
      {paper.problem && <Quiet>{paper.problem}</Quiet>}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

// ─── Lohnausweis ────────────────────────────────────────────────────────────────────────────

/** Die Ziffern des Formulars 11 – ihr Wort (Wegleitung 2026). */
const DIGIT_WORD: Record<string, string> = {
  1: 'Lohn', 2.1: 'Verpflegung, Unterkunft', 2.2: 'Privatanteil Geschäftsfahrzeug', 2.3: 'Andere Gehaltsnebenleistungen',
  3: 'Unregelmässige Leistungen', 4: 'Kapitalleistungen', 5: 'Beteiligungsrechte', 6: 'Verwaltungsratsentschädigungen',
  7: 'Andere Leistungen', 8: 'Bruttolohn total', 9: 'Beiträge AHV/IV/EO/ALV/NBUV', '10.1': 'Berufliche Vorsorge – ordentlich',
  '10.2': 'Berufliche Vorsorge – Einkauf', 11: 'Nettolohn', 12: 'Quellensteuerabzug',
  '13.1.1': 'Reise, Verpflegung, Übernachtung', '13.1.2': 'Übrige effektive Spesen', '13.2.1': 'Repräsentationsspesen',
  '13.2.2': 'Autospesen', '13.2.3': 'Übrige Pauschalspesen', '13.3': 'Beiträge an die Weiterbildung',
  14: 'Weitere Gehaltsnebenleistungen',
};
const TOTALS = ['8', '11'];

function Digits({ data }: { data: Data }) {
  const shown = rec(data.shown);
  const arts = rec(data.arts);
  const rows = Object.entries(shown).filter(([d, v]) => v != null && (v !== 0 || TOTALS.includes(d)));
  const remarks = Array.isArray(data.remarks) ? data.remarks.map(str) : [];
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      <Quiet>Lohnperiode {day(str(data.from))} – {day(str(data.to))}</Quiet>
      {rows.map(([d, v]) => (
        <LedgerRow key={d} ident={<span><span className="ix-tnum" style={{ color: 'var(--fg-4)', marginRight: 8 }}>{d}</span>
          <span style={{ fontWeight: TOTALS.includes(d) ? 600 : 400 }}>{DIGIT_WORD[d] ?? d}</span></span>}
          meta={str(arts[d]) || undefined}
          amount={<Amount value={Number(v)} decimals={0} weight={TOTALS.includes(d) ? 600 : 500} />} />
      ))}
      {remarks.length > 0 && (
        <div style={{ display: 'grid', gap: 2 }}>
          <span className="ix-micro">15. Bemerkungen</span>
          {remarks.map((r) => <span key={r} style={{ fontSize: 12.5, color: 'var(--fg-2)' }}>{r}</span>)}
        </div>
      )}
    </div>
  );
}

/**
 * ►►► **Lohnausweis** an der Person – je Gesellschaft ihrer Verträge und Jahr die Vorschau und
 * «Prüfen und freigeben». ◄◄◄ Die Aufgabe `pay-cert:<Gesellschaft>:<Person>:<Jahr>` wählt vor.
 */
export function PayCertificate({ person, companies, todo }: {
  person: number; companies: { object_id: number; name: string }[]; todo: TodoItem[];
}) {
  const qc = useQueryClient();
  const due = todo.find((i) => i.key.startsWith('pay-cert:'));
  const [company, setCompany] = useState(() => due?.key.split(':')[1] ?? String(companies[0]?.object_id ?? ''));
  const [year, setYear] = useState(() => due?.key.split(':')[3] ?? yearNow());
  const k = qk.payCertificate(person, company, year);
  const cert = useQuery({
    queryKey: k,
    queryFn: ({ signal }) => asked(() => api.payCertificate(person, Number(company), year, { signal })),
    enabled: !!company,
    meta: { what: 'Lohnausweis' },
  });
  if (!companies.length) return null;
  const mark = todo.filter((i) => i.key === `pay-cert:${company}:${person}:${year}`);
  return (
    <Sect title="Lohnausweis" right={<TodoChip items={mark} />}
      info="Formular 11 aus den freigegebenen Abrechnungen des Jahres – freigebbar, sobald alle in einer Zahlungsdatei stehen und kein Nachlauf offen ist.">
      <div className="kt-grid2">
        {companies.length > 1 && <Segmented value={company} onChange={setCompany} tip="Je Gesellschaft der Anstellung ein Lohnausweis."
          options={companies.map((c) => ({ value: String(c.object_id), label: c.name }))} />}
        <SelectField name="year" label="Jahr" value={year} onChange={setYear} options={years()} />
      </div>
      {cert.data?.refused && <Quiet>{cert.data.refused}</Quiet>}
      {cert.data?.paper
        ? <>
            {cert.data.paper.data ? <Digits data={cert.data.paper.data} /> : null}
            <Release paper={cert.data.paper} word={`Lohnausweis ${year}`} onStale={() => { void cert.refetch(); }}
              onRelease={async () => {
                const v = await api.releaseCertificate(person, Number(company), year, cert.data?.paper?.checksum ?? '');
                qc.setQueryData(k, { paper: v, refused: null });
                return v;
              }} />
          </>
        : cert.data ? null : cert.error
          ? <ErrorText msg={rejection(cert.error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
          : <Skeleton lines={4} label="Lohnausweis wird gerechnet" />}
    </Sect>
  );
}

// ─── Jahreslisten ───────────────────────────────────────────────────────────────────────────

type Kind = 'ahv' | 'suva' | 'pk';
const KINDS: { value: Kind; label: string; word: string; info: string }[] = [
  { value: 'ahv', label: 'AHV', word: 'AHV-Lohnbescheinigung',
    info: 'Je Person die AHV- und ALV-Lohnsumme, die FAK und die ausbezahlten Familienzulagen; die Beiträge als Summe der Abrechnungen, dazu der Abgleich mit dem bezahlten Akonto.' },
  { value: 'suva', label: 'Suva', word: 'Suva-Lohnsummen',
    info: 'UVG-pflichtige Lohnsumme, über dem Höchstbetrag, BU und NBU – mit der Kontrolle gegen die Abrechnungen und der erwarteten Lohnsumme des Folgejahres.' },
  { value: 'pk', label: 'PK', word: 'PK-Lohnmeldung',
    info: 'Für das neue Jahr: je versicherte Person Pensum und massgebender Jahreslohn am 1.1., Ausgetretene mit Datum; den koordinierten Lohn rechnet die Pensionskasse.' },
];

/** Eine Person in einer Liste – Name mit Nummer, darunter die Spalten als Satz. */
function PersonLine({ r, parts }: { r: Data; parts: [string, unknown][] }) {
  return (
    <FactLine title={`${str(r.name)}${r.ahv_nr ? `${SEP}${str(r.ahv_nr)}` : ''}`}
      state={r.from ? <span className="ix-tnum" style={{ fontSize: 12, color: 'var(--fg-4)' }}>{day(str(r.from))} – {day(str(r.to))}</span> : null}
      value={<span className="ix-tnum" style={{ color: 'var(--fg-3)' }}>
        {parts.filter(([, v]) => v != null).map(([w, v]) => `${w} ${formatAmount(str(v))}`).join(SEP) || NOTHING}</span>} />
  );
}

/** Beitrag = Summe der Abrechnungen; daneben die Rechnung der Kasse als Hinweis (Rundung). */
function Contributions({ rows, rounding }: { rows: Data[]; rounding: string }) {
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      {rows.map((c) => (
        <LedgerRow key={str(c.key)} ident={str(c.word)}
          meta={Number(c.difference) ? `Kasse ${formatAmount(str(c.kasse))}${SEP}Rundung ${formatAmount(str(c.difference))}` : undefined}
          tip={rounding} amount={<Amount value={str(c.amount)} currency="CHF" />} />
      ))}
    </div>
  );
}

function AhvBody({ d }: { d: Data }) {
  const t = rec(d.totals);
  const missing = Array.isArray(d.akonto_missing) ? d.akonto_missing.map(str) : [];
  return (
    <>
      {list(d.rows).map((r) => <PersonLine key={str(r.number)} r={r}
        parts={[['AHV', r.ahv_base], ['ALV', r.alv_base], ['FAK', r.fak_base], ['Zulagen', Number(r.allowance) ? r.allowance : null]]} />)}
      <LedgerRow ident={<b>Summe</b>} meta={`ALV ${formatAmount(str(t.alv_base))}${SEP}Zulagen ${formatAmount(str(t.allowance))}`}
        amount={<Amount value={str(t.ahv_base)} currency="CHF" />} />
      <span className="ix-micro">Beiträge</span>
      <Contributions rows={list(d.contributions)} rounding={str(d.rounding)} />
      <span className="ix-micro">Akonto-Abgleich</span>
      {list(d.akonto).map((a) => <LedgerRow key={str(a.period)} ident={`Akonto ${str(a.period)}`}
        amount={a.amount == null ? <Pill tone="pending" label="Ohne Betrag" /> : <Amount value={str(a.amount)} currency="CHF" />} />)}
      <LedgerRow ident="Beiträge total" amount={<Amount value={str(d.total)} currency="CHF" />} />
      <LedgerRow ident="Akonto bezahlt" amount={<Amount value={str(d.akonto_total)} sign="−" currency="CHF" />} />
      <LedgerRow ident={<b>{Number(d.balance) >= 0 ? 'Nachzahlung an die Kasse' : 'Guthaben bei der Kasse'}</b>}
        amount={<Amount value={Math.abs(Number(d.balance))} currency="CHF" />} />
      {missing.length > 0 && <Quiet>Akonto ohne Betrag gemeldet ({missing.join(', ')}) – zählt 0.</Quiet>}
    </>
  );
}

function SuvaBody({ d, expected, setExpected, next }: { d: Data; expected: string; setExpected: (v: string) => void; next: number }) {
  const e = rec(d.expected);
  return (
    <>
      {list(d.rows).map((r) => <PersonLine key={str(r.number)} r={r}
        parts={[['UVG', r.uvg_due], ['über Höchstbetrag', Number(r.over) ? r.over : null], ['BU', r.bu], ['NBU', r.nbu]]} />)}
      <LedgerRow ident={<b>Summe UVG</b>} meta={`BU ${formatAmount(str(d.bu))}${SEP}NBU ${formatAmount(str(d.nbu))}`}
        amount={<Amount value={str(d.uvg_due)} currency="CHF" />} />
      <span className="ix-micro">Kontrolle</span>
      <Contributions rows={list(d.control)} rounding={str(d.rounding)} />
      <div style={{ width: 260, maxWidth: '100%' }}>
        <Field name="expected" label={`Erwartete Lohnsumme ${next}`} value={expected} onChange={setExpected} decimals={2} currency="CHF"
          info={`Vorschlag aus den Verträgen am 1.1.${next}: ${formatAmount(str(e.proposal))} – ändern, wenn mehr oder weniger zu erwarten ist.`} />
      </div>
    </>
  );
}

function PkBody({ d }: { d: Data }) {
  const rows = list(d.rows);
  if (!rows.length) return <Quiet>Niemand mit beruflicher Vorsorge.</Quiet>;
  return (
    <>
      {rows.map((r) => <PersonLine key={str(r.number)} r={r}
        parts={[['Jahreslohn', r.yearly], ['Abzug Vorjahr', r.employee], ['Firma Vorjahr', r.employer]]} />)}
      <LedgerRow ident={<b>Beiträge Vorjahr</b>} meta={`Person ${formatAmount(str(d.employee))}`}
        amount={<Amount value={str(d.employer)} currency="CHF" />} tip="Firma" />
    </>
  );
}

/** Die Vorschau einer Liste – je Art ihr Körper; Suva mit der erwarteten Lohnsumme. */
function ListBody({ kind, d, expected, setExpected, next }: {
  kind: Kind; d: Data; expected: string; setExpected: (v: string) => void; next: number;
}) {
  if (!list(d.rows).length && kind !== 'pk') return <Quiet>Keine Abrechnung in diesem Jahr.</Quiet>;
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      {kind === 'ahv' && <AhvBody d={d} />}
      {kind === 'suva' && <SuvaBody d={d} expected={expected} setExpected={setExpected} next={next} />}
      {kind === 'pk' && <PkBody d={d} />}
    </div>
  );
}

/**
 * ►►► **Jahresende** an der eigenen Gesellschaft – die drei Listen mit Vorschau und Freigabe. ◄◄◄
 * Die PK-Lohnmeldung gilt dem neuen Jahr (Jahr + 1, Beiträge des gewählten Jahres). Die
 * Aufgaben `pay-year:<Gesellschaft>:<Jahr>-<Art>` stehen am Umschalter.
 */
export function PayYearEnd({ company, todo }: { company: number; todo: TodoItem[] }) {
  const qc = useQueryClient();
  const due = todo.find((i) => i.key.startsWith('pay-year:'));
  const [year, setYear] = useState(() => due?.key.split(':')[2]?.slice(0, 4) ?? yearNow());
  const [kind, setKind] = useState<Kind>(() => (due?.key.split('-').pop() as Kind | undefined) ?? 'ahv');
  const wanted = kind === 'pk' ? String(Number(year) + 1) : year;
  const k = qk.payYear(company, wanted, kind);
  const paper = useQuery({
    queryKey: k,
    queryFn: ({ signal }) => asked(() => api.payYearList(company, wanted, kind, { signal })),
    meta: { what: 'Jahresliste' },
  });
  const [typed, setTyped] = useState<Record<string, string>>({});
  const e = rec(rec(paper.data?.paper?.data).expected);
  const expected = typed[wanted] ?? str(e.value ?? e.proposal);
  const meta = KINDS.find((x) => x.value === kind) ?? KINDS[0];
  const mark = (v: Kind) => todo.filter((i) => i.key.endsWith(`-${v}`));
  return (
    <Card title="Jahresende" icon={CalendarCheck} wide info="Die Listen an AHV-Kasse, Suva und Pensionskasse – gerechnet aus den freigegebenen Abrechnungen; freigebbar, sobald jede in einer Zahlungsdatei steht."
      extra={<TodoChip items={todo} />}>
      <div style={{ display: 'grid', gap: 14 }}>
        <div className="kt-grid2">
          <SelectField name="year" label="Jahr" value={year} onChange={setYear} options={years()} />
          <div style={{ display: 'grid', gap: 6, alignContent: 'end' }}>
            <Segmented value={kind} onChange={(v) => setKind(v as Kind)} tip={meta.info}
              options={KINDS.map((x) => ({ value: x.value, label: x.label }))} />
          </div>
        </div>
        <Sect title={`${meta.word} ${wanted}`} info={meta.info}
          right={<TodoChip items={mark(kind)} />}>
          {paper.data?.refused && <Quiet>{paper.data.refused}</Quiet>}
          {paper.data?.paper
            ? <>
                {paper.data.paper.data && <ListBody kind={kind} d={paper.data.paper.data} expected={expected} next={Number(year) + 1}
                  setExpected={(v) => setTyped((t) => ({ ...t, [wanted]: v }))} />}
                <Release paper={paper.data.paper} word={`${meta.word} ${wanted}`} onStale={() => { void paper.refetch(); }}
                  onRelease={async () => {
                    const v = await api.releaseYearList(company, wanted, kind, paper.data?.paper?.checksum ?? '',
                      kind === 'suva' ? expected || null : null);
                    qc.setQueryData(k, { paper: v, refused: null });
                    return v;
                  }} />
              </>
            : paper.data ? null : paper.error
              ? <ErrorText msg={rejection(paper.error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
              : <Skeleton lines={5} label="Liste wird gerechnet" />}
        </Sect>
      </div>
    </Card>
  );
}
