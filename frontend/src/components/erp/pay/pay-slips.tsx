'use client';

/**
 * ►►► **Die Lohnabrechnungen einer Person** – im ERP-Abschnitt «Lohn» und im Konto dieselbe
 * Ansicht (`GET /erp/records/{nr}/pay` bzw. `/auth/me/pay`, Durchlauf 2a). ◄◄◄
 *
 * Je Abrechnung eine Zeile: der Monat ist das Papier (ein Dokument mit dem Schloss der Person), der Zustand
 * (freigegeben → in Datei → bezahlt, abgeleitet am Server) und rechts die Auszahlung; Brutto und
 * Netto im Hover; aufgeklappt der Block «Zeit (Vormonat)» (`slip.time`, `pay-time.TimeBlock`). Darunter die **Zeilen von Hand** (Bonus, Nachzahlung, Vorschuss …) mit Monat
 * und Betrag – eine Rücknahme ist eine Gegenzeile, nie ein Löschen. Was der Admin daran tun
 * kann (eintragen, zurücknehmen), bringt er über `lineAction` und `children` mit
 * (`pay-lines.tsx`) – hier steht nur, was auch die Person sieht.
 */
import { type ReactNode, useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { Quiet } from '@/components/erp/hints';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { useT } from '@/lib/lang';
import { formatAmount } from '@/lib/utils';
import { day, monthTitle } from '@/lib/when';
import type { PayLine, PaySlip, PersonPayView } from '@/types';
import { IconButton, Pill, Sect } from '../time/time-ui';
import { TimeBlock } from './pay-time';
import { DocLink, FactLine } from './pay-ui';
import { SEP } from '@/lib/words';

/** Der Zustand einer Abrechnung als Etikett – das Wort und sein Ton. */
export function SlipState({ state }: { state: PaySlip['state'] }) {
  const t = useT();
  if (state === 'paid') return <Pill tone="done" label={t('Bezahlt')} />;
  if (state === 'filed') return <Pill tone="pending" label={t('In Zahlungsdatei')} />;
  return <Pill tone="neutral" label={t('Freigegeben')} />;
}

/** Eine Abrechnung – aufgeklappt mit dem Block «Zeit (Vormonat)», wie er auf dem Papier steht. */
function SlipRow({ slip }: { slip: PaySlip }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const kind = slip.kind === 'late' ? t('Nachlauf') : slip.kind === 'final' ? t('Schlussabrechnung') : null;
  const title = `${monthTitle(slip.month)}${kind ? `${SEP}${kind}` : ''}`;
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          {/* Schmal rutschen Stand und Betrag auf die zweite Zeile – Monat und Jahr bleiben immer ganz. */}
          <div className="ix-row" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '4px 10px' }}>
            <span style={{ flex: '1 0 auto', maxWidth: '100%', fontSize: 12.5, color: 'var(--fg-2)' }}>
              {slip.document != null
                ? <DocLink nr={slip.document} url={slip.url} label={title} tip={t('Lohnabrechnung öffnen')} /> : title}</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10, marginLeft: 'auto' }}>
              <SlipState state={slip.state} />
              <Amount value={slip.payout} currency="CHF" tip={t('Brutto {brutto} | Netto {netto} | Auszahlung {aus}',
                { brutto: formatAmount(slip.gross), netto: formatAmount(slip.net), aus: formatAmount(slip.payout) })} />
            </span>
          </div>
        </div>
        {slip.time && <IconButton icon={open ? ChevronUp : ChevronDown} label={open ? t('Zeit zu') : t('Zeit zeigen')}
          onClick={() => setOpen(!open)} />}
      </div>
      {open && <TimeBlock block={slip.time} />}
    </div>
  );
}

/** Eine Zeile von Hand – eine zurückgenommene bleibt stehen, durchgestrichen, mit dem Grund. */
function LineRow({ line, action }: { line: PayLine; action?: ReactNode }) {
  const t = useT();
  const voided = line.voided_reason != null;
  return (
    <div data-tip={voided ? t('Zurückgenommen – gilt nicht, steht auf keiner Abrechnung.')
      : t('Zeile von Hand – steht auf der Abrechnung ihres Monats.')}>
      <FactLine title={`${monthTitle(line.month)}${SEP}${line.word}`}
        state={voided
          ? <span style={{ display: 'inline-flex', gap: 8, alignItems: 'baseline' }}>
              <Pill tone="neutral" label={t('Zurückgenommen')} />
              <span style={{ textDecoration: 'line-through', color: 'var(--fg-3)' }}>
                <Amount value={line.amount} currency="CHF" /></span>
            </span>
          : <Amount value={line.amount} currency="CHF" />}
        value={<span style={{ color: 'var(--fg-3)' }}>
          {line.reason}
          {voided && <><br />{t('Zurückgenommen {wann}: {grund}', { wann: day(line.voided_at), grund: line.voided_reason ?? '' })}</>}
        </span>}
        actions={action} />
    </div>
  );
}

export function PaySlips({ view, lineAction, children }: {
  view: PersonPayView;
  /** Die Handlung an einer Zeile von Hand (der Admin: «Zurücknehmen»). */
  lineAction?: (line: PayLine) => ReactNode;
  /** Unter den Zeilen von Hand: das Eintragen (nur der Admin). */
  children?: ReactNode;
}) {
  const t = useT();
  return (
    <>
      <Sect title={t('Lohnabrechnungen')}
        info={t('Je Monat das Papier der Abrechnung, sein Stand und die Auszahlung.')}>
        {view.slips.length
          ? <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 8 }}>{view.slips.map((s) => <SlipRow key={s.id} slip={s} />)}</div>
          : <Quiet>{t('Noch keine Lohnabrechnung.')}</Quiet>}
      </Sect>
      {view.certificates.length > 0 && (
        <Sect title={t('Lohnausweise')} info={t('Je Jahr der Lohnausweis für die Steuererklärung.')}>
          <div style={{ display: 'grid', gap: 8 }}>
            {view.certificates.map((c) => (
              <LedgerRow key={`${c.year}-${c.company}`} ident={String(c.year)}
                meta={<DocLink nr={c.document} url={c.url} label={t('Lohnausweis {jahr}', { jahr: c.year })}
                  tip={t('Lohnausweis öffnen')} />}
                amount={null} />
            ))}
          </div>
        </Sect>
      )}
      {(view.lines.length > 0 || children) && (
        <Sect title={t('Zeilen von Hand')}
          info={t('Bonus, Nachzahlung, Korrektur, Vorschuss – für einen Monat eingetragen; eine Rücknahme ist eine Gegenzeile.')}>
          {view.lines.length > 0 && (
            <div style={{ display: 'grid', gap: 8 }}>
              {view.lines.map((l) => <LineRow key={l.id} line={l} action={lineAction?.(l)} />)}
            </div>
          )}
          {children}
        </Sect>
      )}
    </>
  );
}
