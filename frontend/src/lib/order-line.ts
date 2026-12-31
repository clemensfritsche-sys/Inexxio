/**
 * ►►► **Die Linie eines Auftrags** – rein, ohne React. ◄◄◄
 *
 * **Was dazukommt, steht auf der Linie. Was schiefgeht, steht daneben. Aufhalten dürfen nur Geld, Ja und Tür.**
 * Aus Schritten, Schluss, Geld und Terminen werden die Punkte: Offerte und Ja, Anzahlung, Stücke (nur solange keines da ist),
 * die Schritte, Ware hinaus, Rechnung, Bezahlt. Nur Ansicht: was geht und was hält, sagt der Server (`lock`, `next`, `may_*`,
 * `problem`); hier entsteht keine Regel. Getestet in `scripts/order-line.test.mjs`.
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
  /** Der Schritt, wenn es einer ist. */
  n?: number;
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
  /** Der Stand in einem Satz. */
  said: string;
}

export interface LineInput {
  order: Pick<Order, 'loop' | 'rent_from'>;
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

/** Was an diesem Schritt nach dem Protokoll gilt (ohne Zurückgenommenes). */
const factsOf = (d: OrderSteps, n: number) => d.facts.filter((f) => f.step === n && f.kind !== 'undone' && f.undone_by == null);

function stepStand(s: Step, d: OrderSteps, date: StepDate | undefined, ended: boolean): PointState {
  const units = s.units;
  if (units.length && units.every((u) => CLOSED.includes(u.state))) return units.some((u) => u.state === 'done') ? 'done' : 'gone';
  if (ended) return 'gone';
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
  if (state === 'gone') return s.units.some((u) => u.state === 'skipped') ? 'nicht nötig' : s.units.some((u) => u.state === 'blocked') ? 'gesperrt' : 'entfällt';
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

/** «18 von 20» – der Ausschuss zählt mit, sonst stünde da «18 von 18» und niemand fragte nach den zweien. */
function counted(units: Unit[], lost: Lost[], n: number): string | undefined {
  const total = units.length + lost.length;
  if (total < 2) return undefined;
  const done = units.filter((u) => u.state === 'done').length + lost.filter((x) => (x.step ?? 0) >= n).length;
  return done || units.some((u) => u.state !== 'later' && u.state !== 'skipped') ? `${done} von ${total}` : undefined;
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
    title: g[0].kind === 'scrapped' ? `${g.length} Ausschuss` : `${g.length} gesperrt`,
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

function offerPoint(m: OrderMoney): Point | null {
  const latest = m.offers?.find((o) => o.current);
  const yes = m.acceptance;
  if (!needsYes(m) && !latest && !yes) return null;
  const aside: Aside[] = [];
  const p: Point = { key: 'offer', kind: 'offer', name: 'Offerte und Ja', state: 'now', fact: 'noch nicht gestellt', aside };
  if (yes) {
    p.state = 'done';
    p.fact = `Ja von ${signed(yes.name, yes.at)}`;
    if (yes.withdrawn_at) aside.push({ key: 'withdrawn', open: !m.cancelled, title: 'Widerrufen', reason: null, who: signed(yes.withdrawn_by, yes.withdrawn_at) });
  } else if (latest) {
    p.fact = latest.state === 'open' ? `${amount(m.currency, latest.gross)}, gilt bis ${dayInText(latest.valid_until)}`
      : latest.state === 'expired' ? `abgelaufen am ${day(latest.valid_until)}` : amount(m.currency, latest.gross);
    // Die Offerte ist freiwillig (Rechnung am Schluss): sie hält nichts auf.
    if (!needsYes(m)) p.state = 'done';
    const no = latest.rejection;
    if (no) aside.push({ key: 'rejected', open: true, title: 'Abgelehnt', who: signed(no.name, no.at),
      reason: [no.reason ? lookup(REJECT_REASONS, no.reason) : null, no.note].filter(Boolean).join(': ') || null });
    else if (latest.state === 'changed') aside.push({ key: 'changed', open: true, title: 'Gilt nicht mehr', reason: latest.why ?? null, who: null });
  }
  if (m.cancelled && !yes) p.state = 'gone';
  return p;
}

function depositPoint(m: OrderMoney): Point | null {
  const bills = m.invoices.filter((i) => i.kind === 'deposit');
  if (m.billing !== 'deposit' && !bills.length) return null;
  const live = bills.filter(valid);
  const p: Point = { key: 'deposit', kind: 'deposit', name: m.deposit_percent ? `Anzahlung ${m.deposit_percent} %` : 'Anzahlung', state: 'later', fact: 'nach dem Ja', aside: [] };
  if (live.length) {
    const open = live.reduce((n, i) => n + Number(i.open ?? 0), 0);
    const due = live.map((i) => i.due).filter(Boolean).sort().at(-1);
    p.state = open > 0.005 ? 'now' : 'done';
    p.fact = open > 0.005 ? `${amount(m.currency, open)} offen${due ? `, ${dueWord(live.some((i) => i.overdue), due)}` : ''}`
      : `${amount(m.currency, live.reduce((n, i) => n + Number(i.gross), 0))} bezahlt`;
    p.loud = open > 0.005 && live.some((i) => i.overdue);
  } else if (m.cancelled || m.invoices.some((i) => valid(i) && i.kind === 'invoice')) {
    p.state = 'gone'; p.fact = 'keine gestellt';
  } else if (m.acceptance) { p.state = 'now'; p.fact = 'noch nicht gestellt'; }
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

function billPoints(m: OrderMoney, worked: boolean): { invoice: Point; paid: Point } | null {
  const bills = m.invoices.filter(isBill);
  if (m.billing === 'none' && !m.invoices.length) return null;
  const live = bills.filter(valid);
  const final = m.stage === 'invoiced' || live.some((i) => i.kind === 'invoice');
  const parts = live.filter((i) => i.kind === 'partial');
  const last = live.at(-1);
  const invoice: Point = { key: 'invoice', kind: 'invoice', name: 'Rechnung', state: 'later', fact: 'am Schluss', aside: [] };
  if (final && last) { invoice.state = 'done'; invoice.fact = `${amount(m.currency, last.gross)}, ${dayInText(last.doc_date)}`; }
  else if (m.cancelled) { invoice.state = last ? 'done' : 'gone'; invoice.fact = last ? `${last.word}, ${amount(m.currency, last.gross)}` : 'entfällt'; }
  else {
    if (m.next === 'invoice' && worked) { invoice.state = 'now'; invoice.fact = 'noch nicht gestellt'; }
    if (parts.length) invoice.fact = many(parts.length, 'Teilrechnung gestellt', 'Teilrechnungen gestellt');
  }
  return { invoice, paid: paidPoint(m, final || (!!m.cancelled && !!last), live) };
}

function paidPoint(m: OrderMoney, final: boolean, live: Invoice[]): Point {
  const open = Number(m.open);
  const p: Point = { key: 'paid', kind: 'paid', name: 'Bezahlt', state: 'later', fact: 'nach der Rechnung', aside: moneyAsides(m) };
  const over = live.some((i) => i.overdue) || (!!m.overdue && final);
  if (open < -0.05) { p.state = 'now'; p.fact = `${amount(m.currency, open)} zu viel bezahlt`; p.loud = true; }
  else if (final && open > 0.05) { p.state = 'now'; p.fact = `${amount(m.currency, open)} offen${m.due ? `, ${dueWord(over, m.due)}` : ''}`; p.loud = over; }
  else if (final) { p.state = 'done'; p.fact = Number(m.paid) > 0 ? amount(m.currency, m.paid) : 'nichts offen'; }
  else if (m.cancelled) { p.state = Number(m.paid) > 0 ? 'done' : 'gone'; p.fact = 'nichts offen'; }
  else if (paidFirst(m)) { p.state = 'done'; p.fact = `${amount(m.currency, m.paid)}, im Voraus`; }
  else if (live.length && open > 0.05) { p.state = 'now'; p.fact = `${amount(m.currency, open)} offen`; }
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
  const total = units.length + lost.length;
  const p: Point = { key: 'out', kind: 'out', name: f.good === 'stock' ? 'Ins Lager' : 'Ware hinaus', state: 'later', fact: 'wenn jeder Schritt fertig ist', aside: [] };
  if (total > 1 && (done.length || worked)) p.count = `${done.filter((u) => u.target !== 'stay').length} von ${total}`;
  if (units.length && done.length === units.length) {
    const last = done.map((u) => u.day ?? '').sort().at(-1);
    p.state = 'done';
    p.fact = [list(done.map((u) => u.by ?? '').filter(Boolean)), last ? dayInText(last) : null].filter(Boolean).join(', ') || 'abgeschlossen';
  } else if (i.money.cancelled) { p.state = 'gone'; p.fact = 'entfällt'; }
  else if (units.length && !i.steps.lock && !i.money.cancelled && (worked || units.some((u) => u.finish == null && !u.problem && !u.blocked))) {
    p.state = worked ? 'now' : 'later';
    p.fact = done.length ? `noch ${units.length - done.length} hier` : f.good === 'stock' ? 'bereit fürs Lager' : 'bereit für den Kunden';
  }
  for (const x of f.findings) p.aside.push({ key: `proof:${x.fact}:${x.by}`, open: true, title: 'Ohne Nachweis gemacht', reason: `${x.step}. ${x.what}`, who: x.by ?? null });
  return p;
}

function piecesPoint(i: LineInput): Point | null {
  const { start, pieces, lost } = i.steps;
  if (start === 'none' || pieces.length || lost?.length || isRentMonth(i.order)) return null;
  return { key: 'pieces', kind: 'pieces', name: start === 'new' ? 'Stücke anlegen' : 'Stücke greifen',
    state: i.money.cancelled ? 'gone' : waitsForMoney(i.money) ? 'later' : 'now', fact: 'noch keines im Auftrag', aside: [] };
}

/** Steht die Arbeit noch, weil das Ja oder die Anzahlung fehlt? */
const waitsForMoney = (m: OrderMoney) => (needsYes(m) && !m.acceptance)
  || (m.billing === 'deposit' && depositPoint(m)?.state !== 'done' && depositPoint(m)?.state !== 'gone');

/** Der Geldpunkt mit «Als Nächstes»: der, dessen Stufe der Server nennt – sonst der erste, der nicht fertig ist. */
function moneyHolder(m: OrderMoney, points: Point[]): string | null {
  const money = points.filter((p) => ['offer', 'deposit', 'invoice', 'paid'].includes(p.kind));
  const has = (k: string) => (money.some((p) => p.key === k) ? k : null);
  const next = m.next ? { offer: 'offer', accept: 'offer', deposit: 'deposit', invoice: 'invoice', cancel: 'offer' }[m.next as string] : null;
  return (next && has(next)) || money.find((p) => p.state === 'now')?.key
    || money.find((p) => p.state === 'later')?.key || money.at(-1)?.key || null;
}

function locks(i: LineInput, points: Point[]): void {
  if (i.money.cancelled) return;
  const at = (k: string) => points.find((p) => p.key === k);
  const sentence = i.steps.lock ?? null;
  const work = points.some((p) => p.kind === 'step' || p.kind === 'out');
  let said = false;
  const put = (key: string, word: string, holds: boolean) => {
    const p = at(key);
    if (!p || !holds) return;
    p.lock = { word, sentence: said ? null : sentence };
    said = true;
  };
  put('offer', 'zuerst Ja', needsYes(i.money) && !i.money.acceptance);
  put('deposit', 'zuerst bezahlt', work && !['done', 'gone'].includes(at('deposit')?.state ?? 'gone'));
  put('pieces', 'zuerst die Stücke', points.some((p) => p.kind === 'step') && at('pieces')?.state !== 'gone');
  // Die Tür: alles ist gemacht, und trotzdem geht nichts hinaus – der Satz des Servers sagt, warum.
  const out = points.findIndex((p) => p.key === 'out');
  const held = i.finish.units.filter((u) => u.finish == null);
  if (out > 0 && points[out].state === 'now' && held.length && held.every((u) => u.problem && !u.blocked)) {
    points[out - 1].lock = { word: 'noch nicht hinaus', sentence: held[0].problem ?? null };
  }
}

function saidOf(i: LineInput, points: Point[], lead: Point | undefined): string {
  if (i.money.cancelled) return i.money.cancelled_words ? `${i.money.cancelled_words}.` : 'Storniert.';
  if (i.steps.lock) return i.steps.lock;
  const due = points.find((p) => p.kind === 'paid' && p.state === 'now');
  if (due && (due.loud || lead?.key === due.key)) return `${due.fact.replace(/\.$/, '')}.`;
  const wait = points.find((p) => p.state === 'wait');
  if (!lead) return wait ? `${wait.name} ${wait.fact.replace(/^W/, 'w').replace(/\.$/, '')}.` : points.every((p) => p.state === 'done' || p.state === 'gone')
    ? points.some((p) => p.kind === 'paid') ? 'Fertig und bezahlt.' : 'Fertig.' : '';
  return `Jetzt: ${lead.name}${lead.count ? `, ${lead.count}` : ''}.`;
}

/** Der Storno steht an dem Punkt, an dem Schluss war – mit seinem Grund. */
function putCancelled(m: OrderMoney, points: Point[]): void {
  const at = points.find((p) => p.state === 'gone') ?? points.at(-1);
  at?.aside.push({ key: 'cancelled', open: false, title: m.cancelled_words ?? 'Storniert', reason: m.cancelled_reason ?? null, who: m.cancelled_by ?? null });
}

export function orderLine(i: LineInput): Line {
  const { steps: d, money: m } = i;
  const ended = !!m.cancelled;
  const dates = new Map((i.dates ?? []).map((x) => [x.step, x]));
  const scrapped = (d.lost ?? []).filter((x) => x.kind === 'scrapped');
  const work: Point[] = d.steps.map((s) => {
    const date = dates.get(s.n);
    const state = stepStand(s, d, date, ended);
    return { key: `step:${s.n}`, kind: 'step', n: s.n, name: s.what, state, fact: stepFact(s, d, date, state),
      count: state === 'gone' ? undefined : counted(s.units, scrapped, s.n), aside: stepAsides(s, d) };
  });
  const worked = !d.steps.length || !!d.finished;
  const out = outPoint(i, worked);
  const shut = !out || out.state === 'done' || out.state === 'gone';
  const bills = billPoints(m, worked && shut);
  const early = bills && paidFirst(m);
  const points = [offerPoint(m), depositPoint(m), early ? bills.paid : null, piecesPoint(i), ...work, out,
    bills?.invoice, early ? null : bills?.paid].filter((p): p is Point => !!p);
  const at = (k: string | null) => points.find((p) => p.key === k);
  const closed = new Set(i.finish.units.filter((u) => u.finish != null).map((u) => u.piece));
  for (const g of grouped(d.lost ?? [], (x) => String(x.step ?? 0))) {
    at(placeOf({ step: g[0].step ?? null, unchecked: false }, points))?.aside.push(...lostAsides(g, closed));
  }
  for (const x of [...(d.deviations ?? [])].reverse()) {
    if (!x.void && !x.withdrawn_by) at(placeOf(x, points))?.aside.push(deviationAside(x));
  }
  for (const g of grouped(d.outs ?? [], (x) => `${x.reason}:${x.by}`)) {
    at(placeOf({ step: null, unchecked: true }, points))?.aside.push({ key: `out:${g[0].piece}`, open: false,
      title: g.length > 1 ? `${g.length} hinaus mit Grund` : 'Hinaus mit Grund', reason: g[0].reason, who: signed(g[0].by, g[0].at) });
  }
  if (m.cancelled) putCancelled(m, points);
  locks(i, points);
  // Zuerst mein Schritt, sonst der erste Punkt, an dem jetzt etwas zu tun ist.
  const mine = !d.lock && d.steps.find((s) => s.n === leadStep(d.steps))?.task?.mine ? at(`step:${leadStep(d.steps)}`) : undefined;
  const lead = ended ? undefined : (mine?.state === 'now' ? mine : undefined) ?? points.find((p) => p.state === 'now');
  return { points, lead: lead?.key ?? null, money: moneyHolder(m, points), said: saidOf(i, points, lead) };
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
