/**
 * ►►► **Die Linie eines Auftrags** – rein, ohne React. ◄◄◄
 *
 * **Was dazukommt, steht auf der Linie. Was schiefgeht, steht daneben. Aufhalten dürfen nur Geld, Ja und Tür.**
 * Aus Schritten, Schluss, Geld und Terminen werden die Punkte: Offerte und Ja, Anzahlung, Stücke (nur solange keines da ist),
 * die Schritte, Ware hinaus, Rechnung, Bezahlt. **Nur Ansicht: was dran ist, was hält und ob der Auftrag zu Ende ist, sagt der
 * Server** (`MoneyOut.turn` · `work` · `waits`, `StepsOut.lock` · `finished`, `OrderOut.state`); hier entsteht keine Regel, und
 * kein Zustand wird nachgerechnet. Getestet in `scripts/order-line.test.mjs`, mit Invarianten über jeden Fall.
 */
import type { Order, OrderFinish, OrderMoney, OrderSteps, StepDate } from '@/types';
import { formatAmount } from '@/lib/utils';
import { leadStep, stepActive } from '@/lib/step-work';
import { day, dayInText, dayNear, today } from '@/lib/when';
import { CHECK_WORDS, MONEY_EVENT_WORDS, REJECT_REASONS, lookup } from '@/lib/vocab';

type Step = OrderSteps['steps'][number];
type Unit = Step['units'][number];
type Lost = NonNullable<OrderSteps['lost']>[number];
type Deviation = NonNullable<OrderSteps['deviations']>[number];
type Invoice = OrderMoney['invoices'][number];
type MoneyEvent = NonNullable<OrderMoney['events']>[number];

export type PointKind = 'offer' | 'deposit' | 'pieces' | 'step' | 'out' | 'invoice' | 'paid';
/** Fertig, jetzt dran, wartet (mit Grund), kommt noch, entfällt. */
export type PointState = 'done' | 'now' | 'wait' | 'later' | 'gone';

/** Was neben der Linie steht – offen, solange es etwas zu tun gibt oder stört. */
export interface Aside { key: string; open: boolean; title: string; reason: string | null; who: string | null }

/** Ein Schloss auf der Linie: das kurze Wort, und wer gerade aufhält auch der Satz des Servers. */
export interface Lock { word: string; sentence: string | null }

export interface Point {
  key: string; kind: PointKind; name: string; state: PointState;
  /** Die eine Tatsache unter dem Namen. */
  fact: string;
  /** Rechts: «18 von 20». */
  count?: string;
  /** Der Schritt, wenn es einer ist: seine feste Nummer, und der wievielte er ist (das Zeichen). */
  n?: number;
  place?: number;
  /** Ein Schritt nur in diesem Auftrag (R86): wer ihn einfügte und warum. */
  only?: { reason: string | null; who: string | null };
  /** Überfällig oder zu viel bezahlt: die Tatsache steht fett. */
  loud?: boolean;
  /** Hält auf, was darunter kommt. */
  lock?: Lock;
  aside: Aside[];
}

export interface Line {
  points: Point[];
  /** Der Punkt, der offen steht: was jetzt dran ist. */
  lead: string | null;
  /** Der Geldpunkt, an dem «Als Nächstes» steht. */
  money: string | null;
  /** Was am Geld JETZT dran ist (`turn`), wenn genau dieser Punkt offen steht – nur dann trägt der Kopf den roten Knopf. */
  act: string | null;
  /** Der Stand in einem Satz, nie leer – und der Punkt, von dem er spricht. */
  said: string;
  about: string | null;
}

export interface LineInput {
  order: Pick<Order, 'loop' | 'rent_from' | 'state'>;
  steps: OrderSteps;
  finish: OrderFinish;
  money: OrderMoney;
  dates?: StepDate[];
}

const amount = (cur: string, v: string | number | null | undefined) =>
  `${cur} ${formatAmount(Math.abs(Number(v ?? 0)), Number.isInteger(Number(v ?? 0)) ? 0 : 2)}`;
const list = (names: string[]) => [...new Set(names)].join(', ');
const many = (n: number, one: string, more: string) => `${n} ${n === 1 ? one : more}`;
/** «Kim, 12. Jan.» */
const signed = (who: string | null | undefined, at: string | null | undefined) =>
  [who, at ? dayInText(at) : null].filter(Boolean).join(', ') || null;

/** Der Mietmonat: weder Stück noch Schritt, nur die Rechnung. */
export const isRentMonth = (o: Pick<Order, 'loop' | 'rent_from'>) => Boolean(o.loop && o.rent_from);

// ─── Die Schritte ───────────────────────────────────────────────────────────────────────────────────

const CLOSED: readonly string[] = ['done', 'skipped', 'blocked'];

/** Die gesperrten Stücke: was danach käme, kommt für sie nicht mehr. */
const heldPieces = (d: OrderSteps) => new Set(d.steps.flatMap((s) => s.units.filter((u) => u.state === 'blocked').map((u) => u.piece ?? null)));

/** Was an diesem Schritt nach dem Protokoll gilt (ohne Zurückgenommenes). */
const factsOf = (d: OrderSteps, n: number) => d.facts.filter((f) => f.step === n && f.kind !== 'undone' && f.undone_by == null);

function stepStand(s: Step, d: OrderSteps, date: StepDate | undefined, ended: boolean): PointState {
  const held = heldPieces(d);
  const shut = s.units.every((u) => CLOSED.includes(u.state) || held.has(u.piece ?? null));
  if (ended || (s.units.length > 0 && shut)) return s.units.length > 0 && shut && s.units.some((u) => u.state === 'done') ? 'done' : 'gone';
  if (date?.reason && date.day > today()) return 'wait';
  return !d.lock && stepActive(s) ? 'now' : 'later';
}

function stepFact(s: Step, d: OrderSteps, date: StepDate | undefined, state: PointState): string {
  const people = list((date?.people ?? []).map((p) => p.name ?? '').filter(Boolean));
  if (state === 'done') {
    const done = factsOf(d, s.n).filter((f) => f.kind === 'done');
    const last = done.map((f) => f.at).sort().at(-1);
    const checked = list((d.answers ?? []).filter((a) => a.second && !a.replaced && a.by && done.some((f) => f.id === a.fact)).map((a) => a.by!));
    const by = list(done.map((f) => f.by ?? '').filter(Boolean));
    return [by, last ? dayInText(last) : null, checked && checked !== by ? `geprüft von ${checked}` : null].filter(Boolean).join(', ') || 'erledigt';
  }
  if (state === 'gone') return s.units.some((u) => u.state === 'skipped') ? 'nicht nötig' : s.units.some((u) => heldPieces(d).has(u.piece ?? null)) ? 'gesperrt' : 'entfällt';
  if (state === 'wait' && date) return `Wartet bis ${dayNear(date.day)}: ${date.reason}${date.by ? `, ${date.by}` : ''}`;
  const checking = s.units.length > 0 && s.units.every((u) => u.state === 'check' || CLOSED.includes(u.state));
  if (state === 'now' && checking) {
    const who = list(s.check_task?.holder_names ?? []);
    return s.check_task?.mine ? 'Du prüfst' : who ? `${who} prüft` : 'wartet auf die Prüfung';
  }
  if (state === 'now' && s.task?.holder_names.length) return s.task.mine ? 'Du bist dran' : `${list(s.task.holder_names)} ist dran`;
  if (state === 'now' && s.task?.mine) return 'Du bist dran';
  if (date) return [dayNear(date.day), people].filter(Boolean).join(', ').replace(/^./, (c) => c.toUpperCase());
  return [s.who.join(' oder '), s.where === 'customer' ? 'beim Kunden' : s.where === 'away' ? 'auswärts' : null].filter(Boolean).join(', ');
}

/** Wie viele es sind – eine Packung zu 100 Stk zählt 100 (der Server sagt es). */
export const countOf = (rows: { count?: number }[]) => rows.reduce((n, r) => n + (r.count ?? 1), 0);

/** «18 von 20» – der Ausschuss zählt mit, sonst stünde da «18 von 18» und niemand fragte nach den zweien; bis zu dem Schritt, an
 *  dem es geschah, war er erledigt. */
function counted(s: Step, d: OrderSteps, lost: Lost[]): string | undefined {
  const size = new Map(d.pieces.map((p) => [p.object_id, p.count ?? 1]));
  const sum = (units: Unit[]) => units.reduce((n, u) => n + (size.get(u.piece ?? 0) ?? 1), 0);
  const total = sum(s.units) + countOf(lost);
  if (total < 2) return undefined;
  const placeAt = (n: number | null | undefined) => d.steps.find((x) => x.n === n)?.place ?? 0;
  const done = sum(s.units.filter((u) => u.state === 'done')) + countOf(lost.filter((x) => placeAt(x.step) > s.place));
  return done || s.units.some((u) => u.state !== 'later' && u.state !== 'skipped') ? `${done} von ${total}` : undefined;
}

// ─── Daneben ────────────────────────────────────────────────────────────────────────────────────────

/** Gleiches zusammen: «2 Ausschuss» statt zweimal dasselbe. */
function grouped<T>(rows: T[], keyOf: (r: T) => string): T[][] {
  const out = new Map<string, T[]>();
  for (const r of rows) out.set(keyOf(r), [...(out.get(keyOf(r)) ?? []), r]);
  return [...out.values()];
}

function lostAsides(rows: Lost[], closed: Set<number>): Aside[] {
  return grouped(rows, (r) => `${r.kind}:${r.reason}:${r.by}`).map((g) => ({
    key: `lost:${g[0].piece}`, open: g[0].kind === 'blocked' && !g.every((r) => closed.has(r.piece)),
    title: `${countOf(g)} ${g[0].kind === 'scrapped' ? 'Ausschuss' : 'gesperrt'}`,
    reason: g[0].reason, who: signed(g[0].by, g[0].at),
  }));
}

function deviationAside(d: Deviation): Aside {
  const waits = !!d.needs_confirm && !d.confirmed_by;
  const word = d.unchecked ? 'Hinaus mit Grund' : lookup(CHECK_WORDS.deviation, d.kind) ?? d.kind;
  return {
    key: `dev:${d.id}`, open: waits || !!d.may_bill, title: word[0].toUpperCase() + word.slice(1),
    reason: [d.kind === 'drop' ? d.what : null, d.reason].filter(Boolean).join(': ') || null,
    who: [signed(d.by, d.at), waits ? 'noch nicht bestätigt' : null].filter(Boolean).join(', '),
  };
}

function stepAsides(s: Step, d: OrderSteps): Aside[] {
  const out: Aside[] = [];
  const facts = factsOf(d, s.n);
  const again = s.units.filter((u) => u.state === 'rework');
  const bad = (d.answers ?? []).filter((a) => a.good === false && !a.replaced && facts.some((f) => f.id === a.fact));
  const lost = new Set((d.lost ?? []).map((x) => x.piece));
  const past = new Set(bad.map((a) => facts.find((f) => f.id === a.fact)?.piece ?? 0)
    .filter((p) => !lost.has(p) && !again.some((u) => (u.piece ?? 0) === p)));
  const why = (pieces: (number | null | undefined)[]) => bad.find((a) => pieces.includes(facts.find((f) => f.id === a.fact)?.piece));
  if (again.length) {
    const a = why(again.map((u) => u.piece));
    out.push({ key: `rework:${s.n}`, open: true, title: again.length > 1 ? `Nacharbeit an ${again.length} Stück` : 'Nacharbeit',
      reason: a ? `Nicht gut: ${a.ask}` : null, who: signed(a?.by, a?.at) });
  }
  if (past.size) {
    const a = why([...past].map((p) => p || null)) ?? bad[0];
    out.push({ key: `reworked:${s.n}`, open: false, title: past.size > 1 ? `${past.size} nachgearbeitet` : 'Nachgearbeitet',
      reason: a ? `Nicht gut war: ${a.ask}` : null, who: signed(a?.by, a?.at) });
  }
  const alone = (d.answers ?? []).filter((a) => a.alone && !a.replaced && facts.some((f) => f.id === a.fact));
  for (const g of grouped(alone, (a) => `${a.reason}:${a.by}`)) {
    out.push({ key: `alone:${g[0].id}`, open: false, title: 'Allein geprüft', reason: g[0].reason ?? null, who: signed(g[0].by, g[0].at) });
  }
  // Mit Prüfpunkten steht «nicht nötig» schon als Abweichung da.
  if (!(d.deviations ?? []).some((x) => x.kind === 'skip' && x.step === s.n && !x.void)) {
    for (const f of facts.filter((x) => x.kind === 'skipped')) {
      out.push({ key: `skip:${f.id}`, open: false, title: 'Nicht nötig', reason: f.reason ?? null, who: signed(f.by, f.at) });
    }
  }
  // Unser Material beim Kunden (oder umgekehrt), über das noch niemand entschied: es hält die Rechnung.
  const loose = (d.material ?? []).filter((x) => x.step === s.n && !x.decision);
  if (loose.length) out.push({ key: `material:${s.n}`, open: true, title: 'Material nicht entschieden', reason: list(loose.map((x) => x.name)), who: null });
  return out;
}

/** **An welchem Punkt eine Abweichung steht** – ihr Schritt; was hinausging, an der Tür; was den ganzen Auftrag betrifft, am
 *  ersten Schritt. Dieselbe Antwort für das, was daneben steht, und für die Stelle, an der man sie bestätigt. */
export function placeOf(d: Pick<Deviation, 'step' | 'unchecked'>, points: Pick<Point, 'key' | 'kind'>[]): string | null {
  const has = (k: string) => points.some((p) => p.key === k);
  if (d.unchecked && has('out')) return 'out';
  if (d.step != null && has(`step:${d.step}`)) return `step:${d.step}`;
  return points.find((p) => p.kind === 'step')?.key ?? (has('out') ? 'out' : points[0]?.key ?? null);
}

// ─── Das Geld ───────────────────────────────────────────────────────────────────────────────────────

const needsYes = (m: OrderMoney) => m.billing === 'offer' || m.billing === 'deposit';
const valid = (i: Invoice) => i.state !== 'credited' && i.state !== 'replaced';
/** Was die Schlussrechnung ist: die Rechnung selbst, bei einem Storno auch die Gebühr. */
const isBill = (i: Pick<Invoice, 'kind'>) => i.kind !== 'deposit';
const turnIs = (m: OrderMoney, ...turns: string[]) => !!m.turn && turns.includes(m.turn);
const sumOf = (rows: Invoice[], key: 'open' | 'gross') => rows.reduce((n, i) => n + Number(i[key] ?? 0), 0);
const some = (v: number) => v > 0.05;

/** Wie die jüngste Offerte ohne Ja dasteht. */
const NO_YES: Record<string, string> = { rejected: 'abgelehnt', expired: 'abgelaufen', changed: 'gilt nicht mehr' };

function offerPoint(m: OrderMoney, looped: boolean): Point | null {
  const latest = m.offers?.find((o) => o.current);
  const yes = m.acceptance;
  if (!needsYes(m) && !latest && !yes) return null;
  const aside: Aside[] = [];
  const p: Point = { key: 'offer', kind: 'offer', name: 'Offerte und Ja', state: 'gone', fact: 'ohne Ja', aside };
  const dran = turnIs(m, 'offer', 'accept', 'cancel');
  if (yes) {
    p.state = turnIs(m, 'cancel') ? 'now' : 'done';
    p.fact = `Ja von ${signed(yes.name, yes.at)}`;
    if (yes.withdrawn_at) aside.push({ key: 'withdrawn', open: !m.cancelled, title: 'Widerrufen', reason: null, who: signed(yes.withdrawn_by, yes.withdrawn_at) });
    return p;
  }
  if (looped && !dran && !m.work) return { ...p, state: 'done', fact: 'Ja zur Wiederholung' };
  if (dran) { p.state = 'now'; p.fact = 'noch nicht gestellt'; }
  if (latest) {
    p.fact = latest.state === 'open' && dran ? `${amount(m.currency, latest.gross)}, gilt bis ${dayInText(latest.valid_until)}`
      : latest.state === 'expired' ? `abgelaufen am ${day(latest.valid_until)}` : NO_YES[latest.state] ?? 'ohne Ja';
    const no = latest.rejection;
    if (no) aside.push({ key: 'rejected', open: dran, title: 'Abgelehnt', who: signed(no.name, no.at),
      reason: [no.reason ? lookup(REJECT_REASONS, no.reason) : null, no.note].filter(Boolean).join(': ') || null });
    else if (latest.state === 'changed') aside.push({ key: 'changed', open: dran, title: 'Gilt nicht mehr', reason: latest.why ?? null, who: null });
  }
  return p;
}

function depositPoint(m: OrderMoney): Point | null {
  const bills = m.invoices.filter((i) => i.kind === 'deposit');
  if (m.billing !== 'deposit' && !bills.length) return null;
  const live = bills.filter(valid);
  const p: Point = { key: 'deposit', kind: 'deposit', state: 'later', fact: 'nach dem Ja', aside: [],
    name: live.length > 1 ? `${live.length} Anzahlungen` : m.deposit_percent ? `Anzahlung ${m.deposit_percent} %` : 'Anzahlung' };
  const open = sumOf(live, 'open');
  if (live.length) {
    const owed = live.filter((i) => some(Number(i.open ?? 0)));
    const due = owed.map((i) => i.due).filter(Boolean).sort()[0];
    p.loud = owed.some((i) => i.overdue);
    p.state = owed.length ? 'now' : 'done';
    p.fact = owed.length ? `${amount(m.currency, open)} offen${due ? `, ${dueWord(p.loud, due)}` : ''}` : `${amount(m.currency, sumOf(live, 'gross'))} bezahlt`;
  } else if (turnIs(m, 'deposit')) { p.state = 'now'; p.fact = 'noch nicht gestellt'; }
  else if (bills.length) { p.state = 'gone'; p.fact = 'gutgeschrieben'; }
  // Das Ja ist da, und der Server verlangt keine: alles gratis, schon verrechnet oder storniert.
  else if (m.cancelled || (m.acceptance && !m.work) || m.invoices.some((i) => valid(i) && i.kind === 'invoice')) { p.state = 'gone'; p.fact = 'keine gestellt'; }
  return p;
}

const dueWord = (over: boolean, due: string) => `${over ? 'fällig seit' : 'zahlbar bis'} ${dayInText(due)}`;

/** **Im Voraus bezahlt** (Bestellung der Website): die Zahlung kam vor der Rechnung – sie steht auch auf der Linie davor. */
function paidFirst(m: OrderMoney): boolean {
  const events = m.events ?? [];
  const pay = events.filter((e) => e.kind === 'payment' && e.reversed_by == null);
  if (!pay.length || m.cancelled || Number(m.open) > 0.05 || m.invoices.some((i) => i.kind === 'deposit' || i.kind === 'partial')) return false;
  const bill = events.find((e) => e.kind === 'invoice');
  return bill ? pay.every((e) => e.id < bill.id) : Number(m.paid) > 0 && Number(m.paid) + 0.05 >= Number(m.gross);
}

function billPoints(m: OrderMoney): { invoice: Point; paid: Point } | null {
  const bills = m.invoices.filter(isBill);
  if (m.billing === 'none' && !m.invoices.length) return null;
  const live = bills.filter(valid);
  const final = live.some((i) => i.kind === 'invoice');
  const parts = live.filter((i) => i.kind === 'partial');
  const last = live.at(-1);
  const invoice: Point = { key: 'invoice', kind: 'invoice', name: 'Rechnung', state: 'later', fact: 'am Schluss', aside: [] };
  if (turnIs(m, 'invoice')) { invoice.state = 'now'; invoice.fact = 'noch nicht gestellt'; }
  else if (final && last) { invoice.state = 'done'; invoice.fact = `${amount(m.currency, last.gross)}, ${dayInText(last.doc_date)}`; }
  else if (m.cancelled && last) { invoice.state = 'done'; invoice.fact = `${last.word}, ${amount(m.currency, last.gross)}`; }
  else if (m.stage === 'invoiced') { invoice.state = 'gone'; invoice.fact = 'gutgeschrieben'; }
  else if (m.cancelled) { invoice.state = 'gone'; invoice.fact = bills.length ? 'gutgeschrieben' : 'entfällt'; }
  else if (m.waits && !m.work) { invoice.state = 'wait'; invoice.fact = m.waits.replace(/\.$/, ''); }
  if (parts.length && ['later', 'now'].includes(invoice.state)) invoice.fact = many(parts.length, 'Teilrechnung gestellt', 'Teilrechnungen gestellt');
  return { invoice, paid: paidPoint(m, final || (!!m.cancelled && !!last), live) };
}

function paidPoint(m: OrderMoney, final: boolean, live: Invoice[]): Point {
  // Vor der Schlussrechnung zählt nur, was gestellt ist – die Anzahlung steht an ihrem Punkt.
  const open = final ? Number(m.open) : sumOf(live, 'open');
  const paid = Number(m.paid) - Number(m.refunded ?? 0);
  const claimed = m.invoices.filter(valid);
  const ahead = paid - (sumOf(claimed, 'gross') - sumOf(claimed, 'open'));
  const p: Point = { key: 'paid', kind: 'paid', name: 'Bezahlt', state: 'later', fact: 'nach der Rechnung', aside: moneyAsides(m) };
  const over = live.some((i) => i.overdue) || (!!m.overdue && final);
  const due = m.due ?? live.find((i) => some(Number(i.open ?? 0)))?.due;
  if (m.may_refund || some(-Number(m.open))) { p.state = 'now'; p.fact = `${amount(m.currency, m.open)} zu viel bezahlt`; p.loud = final || !!m.cancelled; }
  else if (some(open)) { p.state = 'now'; p.fact = `${amount(m.currency, open)} offen${due ? `, ${dueWord(over, due)}` : ''}`; p.loud = over; }
  else if (paidFirst(m)) { p.state = 'done'; p.fact = `${amount(m.currency, m.paid)}, im Voraus`; }
  else if (final) { p.state = some(paid) ? 'done' : 'gone'; p.fact = some(paid) ? amount(m.currency, paid) : 'nichts offen'; }
  else if (m.cancelled || m.stage === 'invoiced') { p.state = 'gone'; p.fact = some(Number(m.refunded ?? 0)) ? 'zurückbezahlt' : 'nichts offen'; }
  else if (some(ahead)) p.fact = `${amount(m.currency, ahead)} im Voraus bezahlt`;
  return p;
}

/** Mahnung, Gutschrift, Rückzahlung – was am Geld schiefging. Der Storno steht einmal, an seinem Punkt. */
function moneyAsides(m: OrderMoney): Aside[] {
  const out: Aside[] = [];
  for (const i of m.invoices) {
    const last = i.reminders?.at(-1);
    if (last) out.push({ key: `remind:${i.number}`, open: Number(i.open ?? 0) > 0.005 && valid(i), title: last.word, reason: `Neue Frist bis ${dayInText(last.pay_until)}`, who: null });
  }
  if (m.cancelled) return out;
  for (const e of m.events ?? []) {
    if (e.reversed_by != null || e.reverses != null || (e.kind !== 'credit' && e.kind !== 'refund')) continue;
    out.push(eventAside(e, m.currency));
  }
  return out;
}

const eventAside = (e: MoneyEvent, cur: string): Aside => ({
  key: `money:${e.id}`, open: false, title: `${lookup(MONEY_EVENT_WORDS, e.kind) ?? e.word} ${amount(cur, e.gross)}`,
  reason: e.reason ?? null, who: dayInText(e.doc_date),
});

// ─── Die Linie ──────────────────────────────────────────────────────────────────────────────────────

function outPoint(i: LineInput, worked: boolean): Point | null {
  const f = i.finish;
  if (!f.applies) return null;
  const units = f.units;
  const done = units.filter((u) => u.finish != null);
  const lost = (i.steps.lost ?? []).filter((x) => x.kind === 'scrapped');
  const size = new Map(i.steps.pieces.map((p) => [p.object_id, p.count ?? 1]));
  const sum = (rows: typeof units) => rows.reduce((n, u) => n + (size.get(u.piece) ?? 1), 0);
  const total = sum(units) + countOf(lost);
  const p: Point = { key: 'out', kind: 'out', name: f.good === 'stock' ? 'Ins Lager' : 'Ware hinaus', state: 'later', fact: 'wenn jeder Schritt fertig ist', aside: [] };
  if (total > 1 && (done.length || worked)) p.count = `${sum(done.filter((u) => u.target !== 'stay'))} von ${total}`;
  if (units.length && done.length === units.length) {
    const last = done.map((u) => u.day ?? '').sort().at(-1);
    p.state = 'done';
    p.fact = [list(done.map((u) => u.by ?? '').filter(Boolean)), last ? dayInText(last) : null].filter(Boolean).join(', ') || 'abgeschlossen';
  } else if (i.money.cancelled) { p.state = 'gone'; p.fact = 'entfällt'; }
  else if (units.length && !i.steps.lock && (worked || units.some((u) => u.finish == null && !u.problem && !u.blocked))) {
    p.state = 'now';
    p.fact = done.length ? `noch ${total - countOf(lost) - sum(done)} hier` : f.good === 'stock' ? 'bereit fürs Lager' : 'bereit für den Kunden';
  }
  for (const x of f.findings) p.aside.push({ key: `proof:${x.fact}:${x.by}`, open: true, title: 'Ohne Nachweis gemacht', reason: `${x.place}. ${x.what}`, who: x.by ?? null });
  return p;
}

/** **Noch kein Stück im Auftrag** – oder alles darin ist Ausschuss: dann sind neue zu greifen (der Server sagt es, `turn`). */
function piecesPoint(i: LineInput, ended: boolean): Point | null {
  const { start, pieces, lost } = i.steps;
  const { money: m } = i;
  if (start === 'none' || pieces.length || isRentMonth(i.order) || (lost?.length && (ended || !turnIs(m, 'pieces')))) return null;
  return { key: 'pieces', kind: 'pieces', name: start === 'new' ? 'Stücke anlegen' : 'Stücke greifen',
    state: ended ? 'gone' : turnIs(m, 'pieces') ? 'now' : 'later', fact: lost?.length ? 'alles war Ausschuss' : 'noch keines im Auftrag', aside: [] };
}

const AT: Record<string, string> = { offer: 'offer', accept: 'offer', cancel: 'offer', deposit: 'deposit', invoice: 'invoice', refund: 'paid' };

/** Der Geldpunkt mit «Als Nächstes»: der, den der Server nennt (`turn`), sonst der nächste (`next`), sonst der letzte. */
function moneyHolder(m: OrderMoney, points: Point[]): string | null {
  const money = points.filter((p) => ['offer', 'deposit', 'invoice', 'paid'].includes(p.kind));
  const has = (k: string | undefined) => (k && money.some((p) => p.key === k) ? k : null);
  const owed = money.find((p) => p.key === 'deposit' && p.state === 'now') ? 'deposit' : 'paid';
  return (m.turn === 'pay' ? has(owed) : has(AT[m.turn ?? ''])) || has(AT[m.next ?? '']) || money.find((p) => p.state === 'now')?.key || money.at(-1)?.key || null;
}

function locks(i: LineInput, points: Point[]): void {
  const { money: m, steps: d } = i;
  if (m.cancelled || !d.lock || i.order.state === 'abgeschlossen') return door(i, points);
  const at = (k: string) => points.find((p) => p.key === k);
  let said = false;
  const put = (key: string, word: string, holds: boolean) => {
    const p = at(key);
    if (!p || !holds || p.state === 'done' || p.state === 'gone') return;
    p.lock = { word, sentence: said ? null : d.lock ?? null };
    said = true;
  };
  const money = !!m.work || turnIs(m, 'cancel');
  put('offer', turnIs(m, 'cancel') ? 'widerrufen' : 'zuerst Ja', money);
  put('deposit', 'zuerst bezahlt', money && points.some((p) => p.kind === 'step' || p.kind === 'out'));
  put('pieces', 'zuerst die Stücke', points.some((p) => p.kind === 'step'));
}

function door(i: LineInput, points: Point[]): void {
  if (i.money.cancelled) return;
  // Die Tür: alles ist gemacht, und trotzdem geht nichts hinaus – der Satz des Servers sagt, warum.
  const out = points.findIndex((p) => p.key === 'out');
  const held = i.finish.units.filter((u) => u.finish == null);
  if (out > 0 && points[out].state === 'now' && (i.steps.finished || !i.steps.steps.length) && held.length && held.every((u) => u.problem && !u.blocked)) {
    points[out - 1].lock = { word: 'noch nicht hinaus', sentence: held[0].problem ?? null };
  }
}

function saidOf(i: LineInput, points: Point[], lead: Point | undefined, ended: boolean): Pick<Line, 'said' | 'about'> {
  const line = (t: string) => `${t.replace(/\.$/, '')}.`;
  const { money: m, steps: d } = i;
  const say = (said: string, p?: Point) => ({ said, about: p?.key ?? null });
  const due = points.find((p) => (p.kind === 'paid' || p.kind === 'deposit') && p.state === 'now');
  if (m.cancelled) {
    const n = turnIs(m, 'pieces') ? countOf(d.pieces) : 0;
    return say([m.cancelled_words || 'Storniert', due?.fact, n && `${n} Stück noch im Auftrag`].filter(Boolean).map((t) => line(String(t))).join(' '), due);
  }
  // Die Offerte ist abgelaufen, abgelehnt oder gilt nicht mehr: es wartet niemand auf ein Ja, es braucht eine neue.
  const dead = m.offers?.find((o) => o.current && NO_YES[o.state]);
  if (lead?.kind === 'offer' && turnIs(m, 'offer') && dead) return say(`Neue Offerte nötig, die letzte ${dead.state === 'changed' ? 'gilt nicht mehr' : `ist ${NO_YES[dead.state]}`}.`, lead);
  if (d.lock && !ended) return say(d.lock, lead);
  if (due && (due.loud || lead?.key === due.key)) return say(line(due.fact), due);
  if (lead?.kind === 'offer' && turnIs(m, 'accept')) return say('Wartet auf die Zusage.', lead);
  if (lead) return say(`Jetzt: ${lead.name}${lead.count ? `, ${lead.count}` : ''}.`, lead);
  const wait = points.find((p) => p.state === 'wait');
  if (wait) return say(wait.kind === 'step' ? line(`${wait.name} ${wait.fact.replace(/^W/, 'w')}`) : line(wait.fact), wait);
  const next = points.find((p) => p.state === 'later');
  if (next && !ended) return say(`Als Nächstes: ${next.name}.`, next);
  return say(points.some((p) => p.kind === 'paid' && p.state === 'done') ? 'Fertig und bezahlt.' : 'Fertig.');
}

/** Der Server sagt «abgeschlossen»: was nicht kam, kommt nicht mehr. Zu viel Bezahltes bleibt zu entscheiden. */
function close(points: Point[]): void {
  for (const p of points) {
    if (p.state === 'done' || p.state === 'gone' || (p.kind === 'paid' && p.state === 'now')) continue;
    p.state = 'gone';
    p.fact = p.kind === 'paid' ? 'nichts offen' : p.kind === 'invoice' ? 'keine nötig' : 'entfällt';
  }
}

/** **Welcher Punkt offen steht**: mein Schritt, was der Server am Geld oder an den Stücken nennt, dann die Arbeit, dann was sonst dran ist. */
function leadOf(i: LineInput, points: Point[], holder: string | null): Point | undefined {
  const now = points.filter((p) => p.state === 'now');
  const { steps: d, money: m } = i;
  const n = d.steps.find((s) => s.n === leadStep(d.steps))?.task?.mine ? leadStep(d.steps) : null;
  const ours = turnIs(m, 'offer', 'cancel', 'deposit', 'invoice') ? holder : turnIs(m, 'pieces') ? 'pieces' : null;
  return now.find((p) => p.n != null && p.n === n) ?? now.find((p) => p.key === ours) ?? now.find((p) => p.kind === 'step' || p.kind === 'out')
    ?? now.find((p) => p.key === holder) ?? now[0];
}

/** Gehört diese Handlung zu dem, was dran ist? Eine offene Rechnung wird bezahlt, gemahnt oder betrieben. */
export const actFits = (turn: string | null, key: string): boolean =>
  !!turn && (turn === 'pay' ? /^(collect|remind):|^pay$/.test(key) : key === turn);

/** **Jemand war schneller**, während ein Formular offen stand: was geschah, und von wem, wenn es dasteht. */
export function overtaken(m: OrderMoney, key: string, label: string): string {
  const bill = (kind: string) => m.invoices.some((i) => i.kind === kind && valid(i));
  const no = m.offers?.find((o) => o.current)?.rejection;
  const [done, by] = key === 'cancel' ? [!!m.cancelled, m.cancelled_by]
    : key === 'accept' ? [!!m.acceptance, m.acceptance?.recorded_by || m.acceptance?.name]
      : key === 'reject' ? [!!no, no?.name]
        : key === 'pay' ? [!m.cancelled && !some(Number(m.open)), null]
          : key === 'refund' ? [!some(-Number(m.open)), null]
            : [['invoice', 'deposit', 'partial'].includes(key) && bill(key), null];
  const said = done ? `Schon erfasst${by ? ` von ${by}` : ''}.` : `Geht nicht mehr, der Auftrag ist inzwischen weiter.`;
  return `${label}: ${said} Ihre Eingabe ist nicht gespeichert.`;
}

/** Wohin ein Sprung an diesen Punkt führt (`data-todo`) – dieselben Namen wie `Task.part` am Server. */
export function partOf(p: Pick<Point, 'key' | 'kind'>, money: string | null): string {
  if (p.kind === 'step') return p.key;
  if (p.kind === 'out') return 'schluss';
  if (p.kind === 'pieces') return 'stuecke';
  return p.key === money ? 'geld' : `geld-${p.key}`;
}

/** Der Storno steht an dem Punkt, an dem Schluss war – mit seinem Grund. */
function putCancelled(m: OrderMoney, points: Point[]): void {
  const at = points.find((p) => p.state === 'gone') ?? points.at(-1);
  at?.aside.push({ key: 'cancelled', open: false, title: m.cancelled_words ?? 'Storniert', reason: m.cancelled_reason ?? null, who: m.cancelled_by ?? null });
}

export function orderLine(i: LineInput): Line {
  const { steps: d, money: m } = i;
  const closed = i.order.state === 'abgeschlossen';
  const ended = !!m.cancelled || closed;
  const dates = new Map((i.dates ?? []).map((x) => [x.step, x]));
  const scrapped = (d.lost ?? []).filter((x) => x.kind === 'scrapped');
  const work: Point[] = d.steps.map((s) => {
    const date = dates.get(s.n);
    const state = stepStand(s, d, date, ended);
    const own = (d.deviations ?? []).find((x) => x.kind === 'added' && x.step === s.n);
    return { key: `step:${s.n}`, kind: 'step', n: s.n, place: s.place, only: own && { reason: own.reason ?? null, who: signed(own.by, own.at) }, name: s.what, state, fact: stepFact(s, d, date, state),
      count: state === 'gone' ? undefined : counted(s, d, scrapped), aside: stepAsides(s, d) };
  });
  const worked = !d.steps.length || !!d.finished;
  const out = outPoint(i, worked);
  const bills = billPoints(m);
  const early = bills && paidFirst(m);
  const points = [offerPoint(m, !!i.order.loop), depositPoint(m), early ? bills.paid : null, piecesPoint(i, ended), ...work, out,
    bills?.invoice, early ? null : bills?.paid].filter((p): p is Point => !!p);
  const at = (k: string | null) => points.find((p) => p.key === k);
  const left = new Set(i.finish.units.filter((u) => u.finish != null).map((u) => u.piece));
  for (const g of grouped(d.lost ?? [], (x) => String(x.step ?? 0))) {
    at(placeOf({ step: g[0].step ?? null, unchecked: false }, points))?.aside.push(...lostAsides(g, left));
  }
  for (const x of [...(d.deviations ?? [])].reverse()) {
    if (!x.void && !x.withdrawn_by && x.kind !== 'added') at(placeOf(x, points))?.aside.push(deviationAside(x));
  }
  for (const g of grouped(d.outs ?? [], (x) => `${x.reason}:${x.by}`)) {
    at(placeOf({ step: null, unchecked: true }, points))?.aside.push({ key: `out:${g[0].piece}`, open: false,
      title: g.length > 1 ? `${g.length} hinaus mit Grund` : 'Hinaus mit Grund', reason: g[0].reason, who: signed(g[0].by, g[0].at) });
  }
  if (m.cancelled) putCancelled(m, points);
  locks(i, points);
  if (closed) close(points);
  const holder = moneyHolder(m, points);
  const lead = leadOf(i, points, holder);
  const act = m.turn && m.turn !== 'pieces' && lead?.key === holder ? m.turn : null;
  return { points, lead: lead?.key ?? null, money: holder, act, ...saidOf(i, points, lead, closed) };
}

/** ►► **Wo das «+» steht** ◄◄ – je Stück Linie (vor dem Punkt `i`, zuletzt vor dem Ende) der Schritt, nach dem ein neuer käme
 *  (0: am Anfang); `null`: hier gehört keiner hin. Ob es geht, sagt der Server (`StepsOut.places`). */
export function slotsOf(points: Pick<Point, 'kind' | 'n'>[]): (number | null)[] {
  const steps = points.flatMap((p, i) => (p.kind === 'step' ? [i] : []));
  const end = points.findIndex((p) => p.kind === 'out' || p.kind === 'invoice');
  const first = steps[0] ?? (end < 0 ? points.length : end);
  const last = steps.length ? steps[steps.length - 1] + 1 : first;
  return Array.from({ length: points.length + 1 }, (_, i) => (i < first || i > last ? null : points[i - 1]?.kind === 'step' ? points[i - 1].n! : 0));
}

/** **An welchem Punkt ein Geldereignis steht** – die Zahlung vor der Schlussrechnung an der Anzahlung, wenn es eine gibt. */
export function placeOfEvent(e: Pick<MoneyEvent, 'id' | 'kind' | 'credits'>, m: OrderMoney, points: Pick<Point, 'key'>[]): string | null {
  const has = (k: string) => points.some((p) => p.key === k);
  const bill = (m.events ?? []).find((x) => x.kind === 'invoice');
  const want = e.kind === 'deposit' ? 'deposit' : ['invoice', 'partial', 'fee'].includes(e.kind) ? 'invoice'
    : e.kind === 'credit' ? (m.invoices.find((i) => i.number === e.credits)?.kind === 'deposit' ? 'deposit' : 'invoice')
      : e.kind === 'payment' && has('deposit') && (!bill || e.id < bill.id) ? 'deposit' : 'paid';
  return has(want) ? want : has('invoice') ? 'invoice' : points.at(-1)?.key ?? null;
}
