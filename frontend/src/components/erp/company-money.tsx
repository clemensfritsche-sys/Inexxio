'use client';

import { useRef, useState, type ReactNode } from 'react';
import { FileUp } from 'lucide-react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { day, daySpan } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { MoreButton } from '@/components/erp/fields';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { IdentText } from '@/components/erp/ident-text';
import type { BankDebitRow, BankFileOut, BankRow, OpenItem } from '@/types';
import { SEP, joined } from '@/lib/words';

/** Ein kleiner Titel innerhalb des Abschnitts «Geld» – kein Untertitel, nur das Wort. */
function Part({ children }: { children: React.ReactNode }) {
  return <span className="ix-micro is-quiet">{children}</span>;
}

/**
 * ►►► **Offene Posten** einer eigenen Gesellschaft (E3) – je Rechnung, die noch offen ist: Nummer,
 * Partei, Datum, fällig, offen in seiner Währung; die ältesten fälligen zuerst, 30 je Seite; oben die Summe je
 * Währung (E5b-1 – nie gemischt). Ein Klick öffnet den Auftrag. ◄◄◄
 */
export function OpenItems({ company }: { company: number }) {
  const q = useInfiniteQuery({
    queryKey: qk.openItems(company),
    queryFn: ({ pageParam, signal }) => api.openItems(company, pageParam, { signal }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next ?? undefined,
    meta: { what: 'Offene Posten' },
  });
  if (!q.data) return <Skeleton rows={3} />;
  const items = q.data.pages.flatMap((p) => p.items ?? []);
  if (!items.length) return <Quiet>Keine offenen Posten.</Quiet>;
  const sums = q.data.pages[0]?.sums ?? [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {sums.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 2, paddingBottom: 8, borderBottom: '1px solid var(--border-2)' }}>
          {sums.map((t) => (
            <LedgerRow key={t.currency} ident={<strong>Offen {t.currency}</strong>}
              meta={t.count === 1 ? '1 Posten' : `${t.count} Posten`}
              amount={<Amount value={t.open} currency={t.currency} weight={700} />} />
          ))}
        </div>
      )}
      {items.map((i) => <OpenItemRow key={i.invoice_object_id} item={i} />)}
      {q.hasNextPage && (
        <MoreButton noun="weitere Posten" busy={q.isFetchingNextPage} onMore={() => void q.fetchNextPage()} />
      )}
    </div>
  );
}

function OpenItemRow({ item: i }: { item: OpenItem }) {
  const nav = useErpNav();
  const target = i.order ?? i.invoice_object_id;
  return (
    <button type="button" onClick={() => nav?.(target)} data-tip={i.order ? 'Auftrag öffnen' : 'Rechnung öffnen'}
      style={{ all: 'unset', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: 2,
               padding: '8px 0', borderBottom: '1px solid var(--border-1)' }}>
      <LedgerRow
        ident={<span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>Rechnung <IdentText text={String(i.invoice)} /></span>}
        date={i.overdue
          ? <span style={{ color: 'var(--danger)', fontWeight: 600 }}>fällig seit {day(i.due)}</span>
          : <>fällig {day(i.due)}</>}
        amount={<Amount value={i.open} currency={i.currency}
          color={i.overdue ? 'var(--danger)' : undefined} />} />
      <span style={{ fontSize: 12, color: 'var(--fg-3)', overflowWrap: 'anywhere' }}>
        {i.party.name ?? i.party.object_id}{SEP}vom {day(i.doc_date)}</span>
    </button>
  );
}

const GROUPS: { state: BankRow['state']; title: string }[] = [
  { state: 'matched', title: 'Zugeordnet' },
  { state: 'maybe', title: 'Vielleicht schon erfasst' },
  { state: 'known', title: 'Schon erfasst' },
  { state: 'unmatched', title: 'Ohne Zuordnung' },
];

/**
 * ►►► **Bankdatei einlesen** (camt.054 / camt.053, E3). ◄◄◄ Die Datei wählen → die Vorschau des
 * Servers (schreibt nichts): zugeordnet, schon erfasst, ohne Zuordnung (mit Grund) → «<n> Zahlungen
 * übernehmen» bucht die zugeordneten mit derselben Datei; die Datei wird ein Dokument. Ein **Kontoauszug** (camt.053) wird
 * dabei ganz übernommen (Buchhaltung 2a) – auch ohne eine einzige Zuordnung. Eine Zeile ohne
 * Zuordnung bucht man von Hand am richtigen Auftrag («Zahlung erfassen»). **Belastungen** (E6-3) stehen als
 * eigene Gruppe darunter – zugeordnet nur über die Zahlungsreferenz der Lieferantenrechnung.
 */
export function BankFile({ company }: { company: number }) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [view, setView] = useState<BankFileOut | null>(null);
  const [booked, setBooked] = useState<BankFileOut | null>(null);
  const [also, setAlso] = useState<string[]>([]);
  const { busy, error, run } = useAction('Die Datei liess sich nicht lesen.');
  const pick = async (f: File | undefined) => {
    if (input.current) input.current.value = '';
    if (!f) return;
    setFile(f); setView(null); setBooked(null); setAlso([]);
    const res = await run(() => api.bankFilePreview(company, f));
    if (res) setView(res);
  };
  const book = async () => {
    if (!file) return;
    const res = await run(() => api.bankFileBook(company, file, also));
    if (res) { setBooked(res); setView(null); setFile(null); }
  };
  const matched = [...(view?.rows ?? []), ...(view?.debits ?? [])].filter((r) => r.state === 'matched').length + also.length;
  const payments = matched === 1 ? '1 Zahlung' : `${matched} Zahlungen`;
  const isNew = (view?.statements ?? []).some((s) => !s.seen || s.new > 0);
  const pickRow = (key: string) => setAlso((a) => (a.includes(key) ? a.filter((k) => k !== key) : [...a, key]));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        {/* Dateiwahl: das Feld bleibt unsichtbar, der Knopf öffnet es (Ausnahme RAW_FIELD). */}
        <input ref={input} type="file" accept=".xml,application/xml,text/xml" hidden
          onChange={(e) => void pick(e.target.files?.[0])} />
        <button type="button" className="erp-actbtn" disabled={busy} onClick={() => input.current?.click()}
          data-tip="Kontoauszug camt.053 aus dem E-Banking – oder die Anzeige camt.054, sie nennt keinen Kontostand">
          <FileUp size={14} /> Bankdatei einlesen</button>
        {file && <span style={{ fontSize: 12.5, color: 'var(--fg-3)', overflowWrap: 'anywhere' }}>{file.name}</span>}
      </div>
      {error && <ErrorText msg={error} />}
      {booked && (
        <p style={{ margin: 0, fontSize: 13, display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'baseline' }}>
          <strong>{joined([booked.statements?.length ? 'Auszug übernommen' : null,
            booked.booked || !booked.statements?.length ? `${booked.booked} gebucht` : null])}</strong>
          {booked.document_object_id != null && <>{SEP}Bankauszug <ObjId value={booked.document_object_id} /></>}
        </p>
      )}
      <Notes of={view ?? booked} />
      {view && (
        <>
          {(view.statements ?? []).map((s) => <StatementLine key={`${s.iban}:${s.start}:${s.end}:${s.opening}`} statement={s} />)}
          {!view.rows?.length && !view.debits?.length && !view.statements?.length && <Quiet>Die Datei enthält keine Gutschrift und keine Belastung.</Quiet>}
          {GROUPS.map((g) => {
            const rows = (view.rows ?? []).filter((r) => r.state === g.state);
            if (!rows.length) return null;
            return (
              <div key={g.state} style={{ display: 'flex', flexDirection: 'column' }}>
                <Part>{g.title}{SEP}{rows.length}</Part>
                {rows.map((r) => <BankRowLine key={r.key} row={r} pick={<Pick row={r} also={also} onPick={pickRow} />} />)}
              </div>
            );
          })}
          {!!view.debits?.length && <Debits rows={view.debits} also={also} onPick={pickRow} />}
          {(matched > 0 || isNew) && (
            <div>
              <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={() => void book()}>
                {isNew ? (matched ? `Auszug übernehmen und ${payments} buchen` : 'Auszug übernehmen') : `${payments} übernehmen`}</button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

/** Der Kontoauszug der Datei: Zeitraum, Anfangs- und Schlussstand, wie viel davon neu ist. */
function StatementLine({ statement: s }: { statement: NonNullable<BankFileOut['statements']>[number] }) {
  const count = s.new === 0 ? 'schon übernommen' : s.new === s.lines ? (s.lines === 1 ? '1 Zeile' : `${s.lines} Zeilen`) : `${s.new} von ${s.lines} Zeilen neu`;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2, padding: '8px 0', borderBottom: '1px solid var(--border-1)' }}>
      <LedgerRow ident={<strong style={{ color: 'var(--fg-1)' }}>Auszug {daySpan(s.start, s.end)}</strong>} date="Schlussstand"
        amount={<Amount value={s.closing} currency={s.currency} />} />
      <span className="ix-tnum" style={{ fontSize: 12, color: 'var(--fg-3)' }}>
        <IdentText text={joined([s.iban, `Anfangsstand ${formatAmount(s.opening)}`, count])} /></span>
    </div>
  );
}

/** Was ein Mensch wissen muss: ein fehlender Auszug, ein Storno der Bank. */
function Notes({ of }: { of: BankFileOut | null }) {
  if (!of?.notes?.length) return null;
  return <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
    {of.notes.map((n) => <span key={n} style={{ fontSize: 13, color: 'var(--warning)' }}>{n}</span>)}</div>;
}

/** **Vielleicht schon von Hand erfasst** – die Zeile ist nicht vorgewählt; «Trotzdem buchen» nimmt sie dazu. */
function Pick({ row, also, onPick }: { row: { key: string; state: BankRow['state'] }; also: string[]; onPick: (key: string) => void }) {
  if (row.state !== 'maybe') return null;
  const on = also.includes(row.key);
  return (
    <button type="button" className="erp-linkbtn" aria-pressed={on} onClick={() => onPick(row.key)} style={{ alignSelf: 'flex-start' }}
      data-tip={on ? 'Doch nicht buchen' : 'Nur, wenn es wirklich eine zweite Zahlung ist'}>
      {on ? 'Wird gebucht – doch nicht' : 'Trotzdem buchen'}</button>
  );
}

/** **Belastungen** (E6-3) – eine eigene Gruppe, darin dieselben Stände wie bei den Gutschriften. */
function Debits({ rows, also, onPick }: { rows: BankDebitRow[]; also: string[]; onPick: (key: string) => void }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, paddingTop: 8, borderTop: '1px solid var(--border-2)' }}>
      <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--fg-1)' }}
        data-tip="Was im E-Banking bezahlt wurde – zugeordnet nur über die Zahlungsreferenz der Lieferantenrechnung">
        Belastungen</span>
      {GROUPS.map((g) => {
        const part = rows.filter((r) => r.state === g.state);
        if (!part.length) return null;
        return (
          <div key={g.state} style={{ display: 'flex', flexDirection: 'column' }}>
            <Part>{g.title}{SEP}{part.length}</Part>
            {part.map((r) => <DebitLine key={r.key} row={r} pick={<Pick row={r} also={also} onPick={onPick} />} />)}
          </div>
        );
      })}
    </div>
  );
}

/** Eine Belastung: die Lieferantenrechnung und ihr Lieferant (zugeordnet) bzw. Empfänger, Referenz und Grund. */
function DebitLine({ row: r, pick }: { row: BankDebitRow; pick: ReactNode }) {
  const extra = joined([r.bill ? r.bill.party.name : null, r.instructed ? `bezahlt ${r.instructed}` : null,
    r.reference ? `Ref. ${r.reference}` : null, r.reason]);
  return (
    <div style={{ padding: '8px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 2 }}>
      <LedgerRow
        ident={r.bill
          ? <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>Lieferantenrechnung {r.bill.number}</span>
          : <span style={{ color: 'var(--fg-1)' }}>{r.creditor ?? 'Unbekannt'}</span>}
        date={day(r.day)}
        amount={<Amount value={r.amount} sign="−" currency={r.currency} />} />
      {(extra || r.bill) && (
        <span style={{ fontSize: 12, color: r.state === 'unmatched' || r.state === 'maybe' ? 'var(--warning)' : 'var(--fg-3)', overflowWrap: 'anywhere' }}>
          {r.bill && <><ObjId value={r.bill.place_object_id} />{extra && SEP}</>}
          {extra}
        </span>
      )}
      {pick}
    </div>
  );
}

/** Eine Gutschrift der Datei: Rechnung und Partei (zugeordnet) bzw. ihre Angaben und der Grund. */
function BankRowLine({ row: r, pick }: { row: BankRow; pick: ReactNode }) {
  const extra = joined([r.invoice ? r.invoice.party.name : null, r.instructed ? `bezahlt ${r.instructed}` : null,
    r.reference ? `Ref. ${r.reference}` : null, r.reason]);
  return (
    <div style={{ padding: '8px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 2 }}>
      <LedgerRow
        ident={r.invoice
          ? <><span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>Rechnung <IdentText text={String(r.invoice.number)} /></span></>
          : <span style={{ color: 'var(--fg-1)' }}>{r.debtor ?? 'Unbekannt'}</span>}
        date={day(r.day)}
        amount={<Amount value={r.amount} currency={r.currency} />} />
      {(extra || r.invoice) && (
        <span style={{ fontSize: 12, color: r.state === 'unmatched' || r.state === 'maybe' ? 'var(--warning)' : 'var(--fg-3)', overflowWrap: 'anywhere' }}>
          {r.invoice && <>Auftrag <ObjId value={r.invoice.order_object_id} />{extra && SEP}</>}
          {extra}
        </span>
      )}
      {pick}
    </div>
  );
}
