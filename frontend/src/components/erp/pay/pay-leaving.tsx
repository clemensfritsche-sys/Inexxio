'use client';

/**
 * ►►► **Der Austritt im Abschnitt «Lohn»** – nur der Admin (Lohn-Durchlauf 3). ◄◄◄
 *
 * Erfasst wird die Kündigung als Personalangabe (`staff-facts`, mit Vorschau `pay-notice`). Hier
 * steht, was daraus folgt: der **Austrittstag** aus der Kündigung (die Vorschau des Servers, nie
 * hier gerechnet), der **Austrittsvertrag** (0 h, Stichtag = A + 1, dieselbe Art wie die
 * Kündigung; ein anderer Tag nur mit Grund – `leaving.exit_contract_problem`) und **jede Aufgabe
 * des Austritts** (`payroll_final.due`, Schlüssel `pay-…`): Schlussabrechnung, Nachlauf,
 * Abmeldungen PK · FAK · Suva (ein Dokument im Feld `staff.registration`), Abredeversicherung
 * (`…/pay/uvg`), Rückgabe, Zugang, Zeugnis (Verfassen mit `reference`), Lohnnachgenuss und die
 * Ferienkürzung (eine Buchung `vacation_cut`, auch 0 = «nicht gekürzt»). Eine Aufgabe ist eine
 * Zeile; ist sie erledigt, kommt sie nicht mehr vom Server – die Zeile geht.
 */
import { type ReactNode, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, FilePlus2, FileSignature, LogOut, ShieldCheck } from 'lucide-react';
import { TodoChip } from '@/components/erp/detail-frame';
import { DraftSheet } from '@/components/erp/document-draft';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, Amount } from '@/components/erp/module-ui';
import { Field } from '@/components/form/field';
import { ValidFrom } from '@/components/form/valid-from';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { todoChanged } from '@/lib/todo';
import { useAction } from '@/lib/use-action';
import { day, nextDay, today } from '@/lib/when';
import { STAFF_FACT_CHOICES } from '@/lib/vocab';
import type { PersonPayView, StaffFactsView, TimeContract, TimeContractIn, TimeView, TodoItem } from '@/types';
import { Sect } from '../time/time-ui';
import { useNoticePreview } from './pay-notice';
import { DocLink, FactLine, NO_ERROR, type Rejection, rejection } from './pay-ui';

type VacationCut = PersonPayView['vacation_cut'][number];

const BY_WORD: Record<string, string> = STAFF_FACT_CHOICES.notice.by;

/** Die Kündigung, die gilt – die jüngste ihrer Kette, wenn sie etwas sagt. */
function noticeOf(facts: StaffFactsView) {
  const f = facts.facts.find((x) => x.kind === 'notice' && x.current);
  return f && f.value && Object.keys(f.value).length ? f : null;
}

/** Ein Austrittsvertrag (0 h) nach dem jüngsten Vertrag mit Lohn – oder keiner. */
function exitContract(contracts: TimeContract[]): TimeContract | null {
  const live = contracts.filter((c) => c.state !== 'replaced');
  const wages = live.filter((c) => c.monthly_wage != null);
  const last = wages[wages.length - 1];
  return live.find((c) => last && c.valid_from > last.valid_from && c.weekly_minutes === 0) ?? null;
}

/** **Den Austrittsvertrag anlegen** – letzter Arbeitstag vorbelegt mit A, die Art aus der
 *  Kündigung; weicht der Tag ab, verlangt der Server den Grund (am Feld). */
function ExitContractForm({ person, a, by, onSaved }: {
  person: number; a: string; by: string; onSaved: (v: TimeView) => void;
}) {
  const [last, setLast] = useState(a);
  const [reason, setReason] = useState('');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction();
  const save = () => run(async () => {
    const body: TimeContractIn = { valid_from: nextDay(last), weekly_minutes: 0, workdays: [],
      vacation_weeks: null, exit_kind: by as TimeContractIn['exit_kind'], exit_reason: reason.trim() || null };
    onSaved(await api.timeContract(person, body));
    setErr(NO_ERROR);
    todoChanged();
  }, (e) => setErr(rejection(e, 'Keine Verbindung – nicht gespeichert.')));
  const fe = (k: string) => err.fields[k] ?? null;
  return (
    <div style={{ display: 'grid', gap: 10 }}>
      <div className="kt-grid2">
        <ValidFrom word="Letzter Arbeitstag" value={last} onChange={setLast} fallback={a} required
          error={fe('valid_from')} info={`Aus der Kündigung: ${day(a)}. Der Vertrag mit 0 h gilt ab dem Tag danach.`} />
        {(last !== a || fe('exit_reason')) && (
          <Field name="exit_reason" label="Grund" value={reason} onChange={setReason} maxLength={500}
            required={last !== a} error={fe('exit_reason')}
            info="Warum der Austritt nicht auf den Tag der Kündigung fällt – erscheint nicht im Zeugnis." />
        )}
      </div>
      <div><button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !last} onClick={save}>
        <LogOut size={15} />Austritt anlegen</button></div>
      {err.msg && <ErrorText msg={err.msg} />}
      {fe('exit_kind') && <ErrorText msg={fe('exit_kind') as string} />}
    </div>
  );
}

/** **Austrittstag und Austrittsvertrag** – A aus der Vorschau der gespeicherten Kündigung. */
function ExitDay({ person, facts, time, onTime }: {
  person: number; facts: StaffFactsView; time: TimeView; onTime: (v: TimeView) => void;
}) {
  const n = noticeOf(facts);
  const value = (n?.value ?? {}) as Record<string, unknown>;
  const preview = useNoticePreview(person, n ? value : {}, n?.valid_from ?? '');
  if (!n) return null;
  const by = String(value.by ?? '');
  const p = preview.data;
  const done = exitContract(time.contracts);
  return (
    <>
      <FactLine title="Austrittstag"
        state={p?.day ? <span className="ix-tnum" style={{ fontSize: 13, fontWeight: 600 }}>{day(p.day)}</span>
          : p ? <span style={{ fontSize: 12.5, color: 'var(--danger)' }}>nichtig</span> : null}
        value={<span style={{ color: 'var(--fg-3)' }}>{BY_WORD[by] ?? by} · zugegangen {day(n.valid_from)}</span>} />
      {p?.void && <Quiet>{p.void}</Quiet>}
      {done
        ? <FactLine title="Austrittsvertrag" state={<span className="ix-tnum" style={{ fontSize: 13 }}>ab {day(done.valid_from)}</span>}
            value={done.exit_reason ? <span style={{ color: 'var(--fg-3)' }}>{done.exit_reason}</span> : undefined} />
        : p?.day && time.is_admin && <ExitContractForm person={person} a={p.day} by={by} onSaved={onTime} />}
    </>
  );
}

/** Welche Aufgabe es ist – der Anfang ihres Schlüssels (`pay-<art>:…`). */
const artOf = (i: TodoItem) => i.key.split(':')[0];

/** Ein Dokument im Feld `staff.registration` ablegen (Abmeldung, Beleg des Lohnnachgenusses). */
interface Filing { part: string; art: string }

const OUT: Record<string, { title: string; art: string; tip: string; fund?: 'pk_name' | 'fak_fund_name' }> = {
  'pay-pk-out': { title: 'Abmeldung Pensionskasse', art: 'Abmeldung PK', fund: 'pk_name',
    tip: 'Den Austritt der Pensionskasse melden – erledigt, sobald die Abmeldung als Dokument abgelegt ist.' },
  'pay-fak-out': { title: 'Abmeldung Familienausgleichskasse', art: 'Abmeldung FAK', fund: 'fak_fund_name',
    tip: 'Die Familienzulagen enden mit dem Austritt – die Abmeldung ablegen.' },
  'pay-suva-out': { title: 'Austritt der Suva melden', art: 'Meldung Suva',
    tip: 'Der Unfall läuft über den Austritt – der Suva melden, dass der Lohn endet.' },
};

/** Der Teil des Dokuments einer Abmeldung – wie der Server ihn erwartet (`payroll_final.due`). */
function outPart(i: TodoItem): string {
  const [art, , root] = i.key.split(':');
  return art === 'pay-suva-out' ? `staff:suva-${root}-out` : `staff:${art.slice(4)}`;
}

/** **Abredeversicherung** – das feste Papier ablegen (`…/pay/uvg`); danach der Link darauf. */
function UvgAction({ person }: { person: number }) {
  const { busy, error, run } = useAction();
  const [doc, setDoc] = useState<{ object_id: number; name: string } | null>(null);
  return (
    <span style={{ display: 'inline-flex', gap: 8, alignItems: 'center' }}>
      {doc ? <DocLink nr={doc.object_id} label={doc.name || 'Abredeversicherung'} />
        : <ActionButton icon={ShieldCheck} label="Ablegen" disabled={busy}
            onClick={() => run(async () => { setDoc(await api.payUvg(person)); todoChanged(); })} />}
      {error && <ErrorText msg={error} />}
    </span>
  );
}

type Funds = Partial<Record<'pk_name' | 'fak_fund_name' | 'ahv_fund_name', string>>;

/** Die Zeile einer Aufgabe – Titel, Satz, fällig, Handlung. */
function TaskRow({ item, title, text, action, tip }: {
  item: TodoItem; title: string; text: ReactNode; action?: ReactNode;
  /** Was dahinter steht – im Hover am Titel. */
  tip?: string;
}) {
  return (
    <FactLine title={tip ? <span data-tip={tip} style={{ cursor: 'help' }}>{title}</span> : title}
      state={<TodoChip items={[item]} />}
      value={<span style={{ color: 'var(--fg-3)' }}>{text}</span>}
      date={`fällig ${day(item.since)}`} actions={action} />
  );
}

/** **Eine Aufgabe des Austritts** – je Art ihr Satz und, wo es eine gibt, ihre Handlung. */
function LeavingTask({ item, person, funds, death, onFile, onCompose }: {
  item: TodoItem; person: number; funds: Funds;
  death?: { months: number; amount: string } | null;
  onFile: (f: Filing) => void; onCompose: () => void;
}) {
  const art = artOf(item);
  const out = OUT[art];
  if (out) {
    const fund = out.fund ? funds[out.fund] : undefined;
    return <TaskRow item={item} title={out.title} text={fund ? `${out.tip} (${fund})` : out.tip}
      action={<ActionButton icon={FilePlus2} label="Ablegen" onClick={() => onFile({ part: outPart(item), art: out.art })} />} />;
  }
  switch (art) {
    case 'pay-final': return <TaskRow item={item} title="Schlussabrechnung"
      text="Im Lohnlauf der Gesellschaft freigeben und mit eigener Zahlungsdatei auszahlen – freigebbar ab dem Zahltag." />;
    case 'pay-late': return <TaskRow item={item} title="Nachlauf offen"
      text="Die Schlussabrechnung rechnet heute anders als in der Zahlungsdatei – von Hand richtigstellen; der Lohnausweis wartet darauf." />;
    case 'pay-void': return <TaskRow item={item} title="Kündigung nichtig"
      text={<>Neu kündigen ab <span className="ix-tnum">{day(item.since)}</span> – als «Ändern ab …» an der Kündigung.</>}
      tip="Eine Sperrfrist (Krankheit, Unfall, Militär …) wurde nachgetragen: die Kündigung fiel hinein und ist nichtig (OR 336c Abs. 2)." />;
    case 'pay-exit-contract': return <TaskRow item={item} title="Austrittsvertrag passt nicht"
      text="Der Austrittstag hat sich verschoben – den Austrittsvertrag berichtigen."
      tip="Eine spätere Absenz verschiebt den Austrittstag; der 0-h-Vertrag muss auf den Tag danach lauten." />;
    case 'pay-fixed-over': return <TaskRow item={item} title="Befristung vorbei"
      text="Die Person arbeitet nach dem Ende der Befristung – klären, ob das Arbeitsverhältnis weiterläuft."
      tip="Wer nach dem Ende einer Befristung stillschweigend weiterarbeitet, steht in einem unbefristeten Arbeitsverhältnis (OR 334 Abs. 2)." />;
    case 'pay-uvg': return <TaskRow item={item} title="Abredeversicherung"
      text="Das Merkblatt zur Verlängerung der Nichtberufsunfall-Versicherung ablegen – mit dem Schloss der Person."
      action={<UvgAction person={person} />} />;
    case 'pay-return': return <TaskRow item={item} title="Rückgabe"
      text="Bei der Person liegt noch etwas (Werkzeug, Schlüssel …) – mit «Bewegen» zurücknehmen." />;
    case 'pay-access': return <TaskRow item={item} title="Zugang beenden"
      text="In den Stammdaten die Rolle auf «Benutzer» setzen – das Konto bleibt, der Lohn auch." />;
    case 'pay-reference': return <TaskRow item={item} title="Arbeitszeugnis"
      text="Verfassen, unterschreiben und das von Hand unterschriebene Papier ablegen."
      action={<ActionButton icon={FileSignature} label="Zeugnis verfassen" onClick={onCompose} />} />;
    case 'pay-death': return <TaskRow item={item} title="Lohnnachgenuss"
      text={<>{death ? <><span className="ix-tnum">{death.months}</span> {death.months === 1 ? 'Monat' : 'Monate'} · <Amount value={death.amount} currency="CHF" /> – </> : null}
        als Zeile von Hand «Lohnnachgenuss (OR 338)» auszahlen oder einen Beleg «kein Anspruch» ablegen.</>}
      action={<ActionButton icon={FilePlus2} label="Beleg ablegen" onClick={() => onFile({ part: 'staff:death-pay', art: 'Lohnnachgenuss' })} />} />;
    default: return null;
  }
}

/** Die Aufgaben, die dieser Abschnitt zeigt. */
const LEAVING_TASKS = ['pay-void', 'pay-exit-contract', 'pay-fixed-over', 'pay-final', 'pay-late', 'pay-pk-out', 'pay-fak-out', 'pay-suva-out', 'pay-uvg',
  'pay-return', 'pay-access', 'pay-reference', 'pay-death'];

/**
 * ►►► **Austritt** – Kündigung, Austrittstag, Austrittsvertrag und die Aufgaben. Ohne Kündigung
 * und ohne Aufgabe steht nichts da.
 */
export function PayLeaving({ person, me, facts, time, todo, onTime }: {
  person: number; me?: number | null; facts: StaffFactsView; time: TimeView; todo: TodoItem[];
  onTime: (v: TimeView) => void;
}) {
  const qc = useQueryClient();
  const tasks = todo.filter((i) => LEAVING_TASKS.includes(artOf(i)));
  const company = time.contracts.find((c) => c.company_object_id != null)?.company_object_id ?? null;
  const rates = useQuery({
    queryKey: qk.payRates(company ?? 0),
    queryFn: ({ signal }) => api.payRates(company ?? 0, { signal }),
    enabled: company != null && tasks.some((i) => OUT[artOf(i)]?.fund),
    meta: { what: 'Lohn-Sätze' },
  });
  const pay = useQuery({
    queryKey: qk.paySlips(person),
    queryFn: ({ signal }) => api.personPay(person, { signal }),
    enabled: tasks.some((i) => artOf(i) === 'pay-death'),
    meta: { what: 'Lohnabrechnungen' },
  });
  const [filing, setFiling] = useState<Filing | null>(null);
  const [compose, setCompose] = useState(false);
  if (!noticeOf(facts) && !tasks.length) return null;
  const funds = (rates.data?.current ?? {}) as Funds;
  return (
    <Sect title="Austritt" info="Aus der Kündigung folgt der Austrittstag; danach der Austrittsvertrag (0 h) und was beim Austritt zu tun ist – jede Aufgabe geht, sobald sie erledigt ist.">
      <ExitDay person={person} facts={facts} time={time} onTime={onTime} />
      {tasks.map((i) => (
        <LeavingTask key={i.key} item={i} person={person} funds={funds} death={pay.data?.death_pay}
          onFile={setFiling} onCompose={() => setCompose(true)} />
      ))}
      {filing && (
        <DraftSheet onCancel={() => setFiling(null)}
          seed={{ source: 'scan', art: filing.art,
                  target: { object_id: person, part: filing.part, field: 'staff.registration', extra: {},
                            label: 'Austritt', lock: filing.art } }}
          onFiled={() => { setFiling(null); todoChanged(); void qc.invalidateQueries({ queryKey: qk.paySlips(person) }); }} />
      )}
      {compose && <ReferenceDraft person={person} me={me} onClose={() => setCompose(false)} />}
    </Sect>
  );
}

/** **Das Arbeitszeugnis verfassen** – der Entwurf mit Person und Sorte (`ComposeIn.reference`),
 *  im Feld `staff.reference` am Teil `staff:reference`; unterschreibt, wer arbeitet. */
function ReferenceDraft({ person, me, onClose }: { person: number; me?: number | null; onClose: () => void }) {
  return (
    <DraftSheet onCancel={onClose}
      seed={{ source: 'compose', art: 'Arbeitszeugnis',
              target: { object_id: person, part: 'staff:reference', field: 'staff.reference', extra: {},
                        label: 'Anstellung', lock: 'Arbeitszeugnis' },
              compose: { turns: [{ who: 'user', text: 'Arbeitszeugnis für diese Person.' }], current: null,
                         signers: me != null && me !== person ? [me] : [], reference: { person, sort: 'full' } } }}
      onFiled={() => { onClose(); todoChanged(); }} />
  );
}

// ─── Ferienkürzung (OR 329b) ────────────────────────────────────────────────────────────────

/** **Ferienkürzung entscheiden** – kürzen um Stunden (eine Buchung `vacation_cut`, negativ) oder
 *  «nicht kürzen» (dieselbe Buchung mit 0); beides mit Grund. Die Abweisung steht am Feld. */
function CutForm({ person, year, proposal, onTime }: {
  person: number; year: string; proposal?: VacationCut; onTime: (v: TimeView) => void;
}) {
  const [hours, setHours] = useState(() => (proposal?.minutes ? (proposal.minutes / 60).toFixed(2) : ''));
  const [note, setNote] = useState(() => (proposal?.months
    ? `${proposal.months} ${proposal.months === 1 ? 'voller Monat' : 'volle Monate'} Verhinderung` : ''));
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction();
  const now = today();
  // Bis zu diesem Tag (31.12. bzw. der Austrittstag) – nie später als heute.
  const on = proposal?.day ? (proposal.day < now ? proposal.day : now) : now.startsWith(year) ? now : `${year}-12-31`;
  const book = (minutes: number, why: string) => run(async () => {
    onTime(await api.timeEntry(person, { kind: 'booking', art: 'vacation_cut', day: on, minutes: 0,
      vacation_minutes: minutes, note: why }));
    setErr(NO_ERROR);
    todoChanged();
  }, (e) => setErr(rejection(e, 'Keine Verbindung – nicht gebucht.')));
  const h = Number(hours.replace(',', '.'));
  const fe = (k: string) => err.fields[k] ?? null;
  return (
    <div style={{ display: 'grid', gap: 10 }}>
      <div className="kt-grid2">
        <Field name="vacation_minutes" label="Kürzen um (Stunden)" value={hours} onChange={setHours} decimals={2}
          error={fe('vacation_minutes')} info="Vorschlag des Servers: je vollen Monat Verhinderung ab dem zweiten ein Zwölftel der Jahresferien, abzüglich schon gebuchter Kürzung." />
        <Field name="note" label="Grund" value={note} onChange={setNote} maxLength={300} error={fe('note')}
          placeholder="z. B. Krankheit März–Juni" />
      </div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !(h > 0) || !note.trim()}
          onClick={() => book(-Math.round(h * 60), note.trim())}><Check size={15} />Kürzen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
          data-tip="Entschieden: die Ferien bleiben, wie sie sind (eine Buchung mit 0)."
          onClick={() => book(0, note.trim() || 'nicht gekürzt')}>Nicht kürzen</button>
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
    </div>
  );
}

/** **Ferienkürzung** – je offenes Jahr (`pay-cut:<Person>:<Jahr>`) ein Vorschlag mit Entscheid. */
export function PayCut({ person, todo, onTime }: { person: number; todo: TodoItem[]; onTime: (v: TimeView) => void }) {
  const items = todo.filter((i) => artOf(i) === 'pay-cut');
  const pay = useQuery({
    queryKey: qk.paySlips(person),
    queryFn: ({ signal }) => api.personPay(person, { signal }),
    enabled: items.length > 0,
    meta: { what: 'Lohnabrechnungen' },
  });
  if (!items.length) return null;
  return (
    <Sect title="Ferienkürzung" info="Nach mehr als einem vollen Monat Absenz (Krankheit, Unfall ohne Verschulden) dürfen die Ferien gekürzt werden – OR 329b. Die Administration entscheidet; gebucht ist es eine Buchung «Ferienkürzung».">
      {items.map((i) => {
        const year = i.key.split(':')[2] ?? '';
        const proposal = pay.data?.vacation_cut.find((c) => String(c.year) === year);
        return (
          <div key={i.key} style={{ display: 'grid', gap: 8 }}>
            <TaskRow item={i} title={`Ferienkürzung ${year}`}
              text={proposal
                ? <><span className="ix-tnum">{proposal.months}</span> volle Monate Verhinderung – Vorschlag <span className="ix-tnum">{(proposal.minutes / 60).toFixed(2)}</span> h; kürzen oder bewusst nicht kürzen.</>
                : 'Eine lange Absenz erlaubt eine Kürzung – kürzen oder bewusst nicht kürzen.'} />
            {pay.data && <CutForm person={person} year={year} proposal={proposal} onTime={onTime} />}
          </div>
        );
      })}
    </Sect>
  );
}
