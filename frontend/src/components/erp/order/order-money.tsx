'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { HandCoins, Receipt } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAutosaveValue } from '@/lib/use-autosave';
import { OWNERSHIP, type Ownership } from '@/lib/vocab';
import { WORDS, joined } from '@/lib/words';
import { useTodoAt } from '@/lib/todo';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { LineList } from './order-lines';
import { OwnershipChoice } from './order-offer';
import { MoneyNotes } from './order-correct';
import { PlaceChoice, PlaceNotes, assemblyAsked, assemblyMissing, assemblyWord, placeShown, termWord } from './order-place';
import { Balance, moneyText } from './order-stand';
import { CurrencyChoice, RateLine } from './order-currency';
import { LanguageChoice, languageWord } from './order-language';
import { NextStep } from './order-next';
import { MoneyRows } from './order-timeline';
import { EXPENSES_PART, OrderExpenses } from './order-expenses';
import type { Point } from '@/lib/order-line';
import type { Order, OrderMoney as Money } from '@/types';

/** **Das Sprungziel des Abschnitts «Geld»** (`data-todo`). */
export const ORDER_MONEY_PART = 'geld';

/** Der Abschnitt «Geld» eines Auftrags als Query – derselbe Schlüssel für die Linie und den Hauptknopf. */
export function useOrderMoney(order: number) {
  return useQuery({
    queryKey: qk.orderMoney(order),
    queryFn: ({ signal }) => api.orderMoney(order, { signal }),
    meta: { what: WORDS.voucher },
  }).data;
}

const STACK = { display: 'flex', flexDirection: 'column', gap: 20 } as const;

/** Der Punkt der Linie, an dem die Positionen stehen: die Offerte, ohne sie die Rechnung. */
export const linesAt = (points: Pick<Point, 'key'>[]) => (points.some((p) => p.key === 'offer') ? 'offer' : 'invoice');

/**
 * ►►► **Das Geld an seinem Punkt der Linie** (Zielbild 7.1 Nr. 6, E2–E5a). ◄◄◄ «Als Nächstes» steht genau einmal, am Punkt, den
 * `lib/order-line` nennt (`next`: eine Handlung schwarz, der Rest hinter «Weitere ▾», `order-next` · `order-form`); an der Offerte
 * bzw. Rechnung die Positionen, Summen und Bedingungen, an «Bezahlt» der Stand mit der Kurszeile; überall die Papiere und
 * Zahlungen, die dorthin gehören (`order-timeline`). Was geht, sagt der Server (`may_*`, `can_*`).
 */
export function MoneyBody({ order, money, at, next, points }: { order: Order; money: Money; at: string; next: boolean; points: Point[] }) {
  return (
    <div style={STACK}>
      {next && <MoneyNotes money={money} />}
      {at === 'paid' && (!!money.state || Number(money.paid) > 0) && <Stand money={money} />}
      {next && <NextStep order={order} money={money} />}
      <MoneyRows order={order} money={money} at={at} points={points} />
      {at === linesAt(points) && <Positions order={order} money={money} />}
    </div>
  );
}

/** **Das Geld ohne Geldpunkte** – «Keine Rechnung»: es drängt sich nicht auf, die Kachel steht zugeklappt unter der Linie. */
export function OrderMoney({ order, money }: { order: Order; money: Money }) {
  const todo = useTodoAt(ORDER_MONEY_PART, order.object_id);
  return (
    <Card title={WORDS.voucher} icon={Receipt} jump anchor={ORDER_MONEY_PART} extra={<TodoChip items={todo} />}
      fold={{ line: moneyText(money), parts: [ORDER_MONEY_PART] }}
      info="Dieser Auftrag stellt keine Rechnung. Was er uns kostet, steht unter «Ausgaben».">
      <div style={STACK}>
        <MoneyNotes money={money} />
        <Stand money={money} />
        <NextStep order={order} money={money} />
        <MoneyRows order={order} money={money} />
        <Positions order={order} money={money} />
      </div>
    </Card>
  );
}

const Stand = ({ money }: { money: Money }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}><Balance money={money} /><RateLine money={money} /></div>
);

/** Positionen, Summen und Bedingungen – in Fremdwährung bis zum ersten Papier darüber die Wahl «CHF · EUR». */
function Positions({ order, money }: { order: Order; money: Money }) {
  return (
    <>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <CurrencyChoice order={order.object_id} money={money} />
        {money.may_edit && money.language_hint && <Quiet>{money.language_hint}</Quiet>}
        <LineList order={order.object_id} money={money} />
        <Totals money={money} />
      </div>
      <Conditions order={order.object_id} money={money} />
    </>
  );
}

/**
 * **Der Abschnitt «Ausgaben»** (E6) – eigener Abschnitt unter der Linie: auf der Linie steht,
 * was der Kunde uns zahlt; «Ausgaben» ist, was dieser Auftrag uns kostet (Lieferanten, Einfuhr, Einstand).
 */
export function OrderSpend({ order }: { order: Order }) {
  const money = useOrderMoney(order.object_id);
  const todo = useTodoAt(EXPENSES_PART, order.object_id);
  if (money && !money.expenses) return null;
  return (
    <Card title="Ausgaben" icon={HandCoins} jump anchor={EXPENSES_PART} extra={<TodoChip items={todo} />} info={SPEND_INFO} fold={{ line: spendText(money), parts: [EXPENSES_PART] }}>
      {!money ? <Skeleton lines={2} /> : <OrderExpenses order={order} money={money} />}
    </Card>
  );
}

/** Der Stand der Ausgaben in einer Zeile: was wartet, sonst wie viele Lieferanten. */
function spendText(money: Money | undefined): string {
  if (!money?.expenses) return 'wird geladen';
  const { vouchers = [], documents = [], elsewhere = [] } = money.expenses;
  return joined([documents.length ? `${documents.length} zu buchen` : null,
    vouchers.length ? `${vouchers.length} ${vouchers.length === 1 ? 'Lieferant' : 'Lieferanten'}` : null,
    elsewhere.length ? `${elsewhere.length} aus anderen Aufträgen` : null]) || 'Keine';
}

const SPEND_INFO = 'Was dieser Auftrag uns kostet: Rechnungen der Lieferanten, Einfuhr, Einstand je Ware. '
  + 'Auf der Linie steht, was der Kunde uns zahlt.';

/** **Summen** – je Steuersatz nur, wenn es mehr als einen gibt; gerechnet vom Server, hier nur gezeigt. */
function Totals({ money }: { money: Money }) {
  if (!money.lines.length) return null;
  const cur = money.currency;
  const one = money.split.length === 1 ? money.split[0] : null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      {!one && money.split.map((s) => (
        <LedgerRow key={s.code} ident={`${s.word} ${Number(s.rate)} %`} tip={s.note ?? undefined}
          meta={<>netto <Amount value={s.net} currency={cur} size={11.5} weight={400} /></>}
          amount={<Amount value={s.tax} currency={cur} />} />
      ))}
      <LedgerRow ident="Netto" amount={<Amount value={money.net} currency={cur} />} />
      <LedgerRow ident={one ? `MWST ${one.word} ${Number(one.rate)} %` : 'MWST'} tip={one?.note ?? undefined}
        amount={<Amount value={money.tax} currency={cur} />} />
      <div style={{ borderTop: '1px solid var(--border-2)', paddingTop: 6 }}>
        <LedgerRow ident={<strong>Total</strong>} amount={<Amount value={money.gross} currency={cur} size={15} weight={700} />} />
      </div>
    </div>
  );
}

/**
 * **Bedingungen als eine Zeile** (E5 Runde 2, C5) – Zahlungsfrist, Eigentum an der Ware und, im Ausland,
 * Lieferbedingung und Montage (G), dazu die Sprache der Papiere, wenn sie nicht Deutsch ist; «ändern» öffnet die Felder,
 * solange sie sich ändern lassen (`may_edit` · `may_own`; die Sprache immer). Fehlt eine Pflichtwahl (Eigentum, Montage, Lieferbedingung bei Ausfuhr), steht sie gleich offen da; darunter Halt und
 * Hinweise zum Ort der Leistung.
 */
function Conditions({ order, money }: { order: number; money: Money }) {
  const owned = money.needs_ownership || !!money.ownership;
  // Fehlt eine Pflichtwahl (Eigentum, Montage, mit Ausfuhr die Lieferbedingung samt Ort – E5b-2), steht sie offen.
  const missing = (money.needs_ownership && !money.ownership && money.may_own) || assemblyMissing(money)
    || (!!money.incoterm_need && money.may_edit);
  const shown = placeShown(money);
  const [open, setOpen] = useState(false);
  const chosen = money.ownership as Ownership | null | undefined;
  const parts = joined([
    `Zahlungsfrist ${money.due_days === 0 ? 'sofort' : `${money.due_days} Tage`}`,
    owned ? `Eigentum ${chosen ? OWNERSHIP[chosen] : 'nicht gewählt'}` : null,
    shown ? `Lieferbedingung ${termWord(money) ?? 'keine'}` : null,
    assemblyAsked(money) ? `Montage ${assemblyWord(money)}` : null,
    languageWord(money) ? `Sprache ${languageWord(money)}` : null,
  ]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-2)' }}>
        <span className="ix-micro">Bedingungen</span>
        <span>{parts}</span>
        {!missing && (
          <button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            {open ? 'fertig' : 'ändern'}</button>
        )}
      </div>
      {(open || missing) && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {money.may_edit && <Terms order={order} money={money} />}
          {owned && money.may_own && <OwnershipChoice order={order} money={money} />}
          {money.may_edit && shown && <PlaceChoice order={order} money={money} />}
          <LanguageChoice order={order} money={money} />
        </div>
      )}
      <PlaceNotes order={order} money={money} />
    </div>
  );
}

/** **Die Zahlungsfrist** – speichert selbst (`PATCH …/money`). */
function Terms({ order, money }: { order: number; money: Money }) {
  const qc = useQueryClient();
  const [days, setDays] = useState(String(money.due_days));
  const { status, errorMsg } = useAutosaveValue(days, async (v) => {
    if (v.trim() === '') return;
    qc.setQueryData(qk.orderMoney(order), await api.setOrderTerms(order, { due_days: Number(v) }));
  });
  return (
    <div style={{ maxWidth: 240 }}>
      <Field name="due_days" label="Zahlungsfrist (Tage)" value={days} onChange={setDays} decimals={0}
        info="Ab Rechnungsdatum; 0 = sofort." aside={<SaveStatusIndicator status={status} errorMsg={errorMsg} />} />
    </div>
  );
}
