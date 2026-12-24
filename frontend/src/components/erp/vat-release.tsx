'use client';

import { useState } from 'react';
import { Download } from 'lucide-react';
import { api } from '@/lib/api';
import { saveFile } from '@/lib/save-file';
import { useAction } from '@/lib/use-action';
import { day, dayWritten, today } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { joined } from '@/lib/words';
import type { VatReturn } from '@/types';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { DocLink } from '@/components/erp/pay/pay-ui';
import { DayField } from '@/components/form/field';

type Release = VatReturn['releases'][number];

/**
 * ►►► **Freigeben, einreichen, vermerken** (Buchhaltung 1b) – immer genau ein nächster Schritt. ◄◄◄ Freigeben friert die Zahlen
 * ein und schliesst die Bücher; die Datei lädt ein Mensch im Portal der ESTV hoch und vermerkt hier den Tag.
 */
export function VatRelease({ r, company, onDone }: { r: VatReturn; company: number; onDone: (r: VatReturn) => void }) {
  const last = r.releases[0];
  const again = !!last && r.changed;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {again && <Quiet>{r.correction
        ? 'Seit der Freigabe hat sich etwas geändert. Eine Korrekturabrechnung ersetzt bei der ESTV die eingereichte ganz.'
        : 'Seit der Freigabe hat sich etwas geändert – bitte neu freigeben.'}</Quiet>}
      {(!last || again) && (r.problem
        ? <Quiet>{r.problem}</Quiet>
        : <Free key={r.checksum} r={r} company={company} onDone={onDone} />)}
      {last && !again && !last.submitted && <Submit release={last} company={company} onDone={onDone} />}
      {r.to_pay != null && <Quiet>Eingereicht, aber noch nicht bezahlt: CHF {formatAmount(r.to_pay)} bis {dayWritten(r.due)}. Erledigt ist es, sobald die
        Bankzeile «MWST bezahlt oder erhalten» heisst.</Quiet>}
      {r.releases.length > 0 && <div>
        {r.releases.map((x) => <ReleaseRow key={x.id} release={x} company={company} old={x !== last} />)}
      </div>}
    </div>
  );
}

/** Freigeben – mit dem Satz, was danach nicht mehr geht, und einem zweiten Klick. */
function Free({ r, company, onDone }: { r: VatReturn; company: number; onDone: (r: VatReturn) => void }) {
  const [sure, setSure] = useState(false);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const go = async () => {
    const got = await run(() => api.releaseVat(company, { quarter: r.quarter, checksum: r.checksum }));
    if (got) onDone(got);
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-start' }}>
      {sure && <Quiet>{r.closes
        ? `Endgültig: die Bücher sind danach bis ${dayWritten(r.closes)} abgeschlossen. Was später noch kommt, steht im nächsten Quartal.`
        : 'Die Zahlen stehen danach fest, und die Datei für die ESTV liegt bereit.'}</Quiet>}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {!sure
          ? <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={() => setSure(true)}>
              {r.correction ? 'Korrektur freigeben' : 'MWST freigeben'}</button>
          : <>
              <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={() => void go()}>
                {r.closes ? 'Endgültig freigeben' : 'Freigeben'}</button>
              <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setSure(false)}>Abbrechen</button>
            </>}
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Der nächste Schritt nach der Freigabe: hochladen im Portal, dann hier der Tag. */
function Submit({ release, company, onDone }: { release: Release; company: number; onDone: (r: VatReturn) => void }) {
  const [on, setOn] = useState(today());
  const { busy, error, run } = useAction('Nicht vermerkt.');
  const go = async () => {
    const got = await run(() => api.submitVat(company, release.id, { day: on }));
    if (got) onDone(got);
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Quiet>Jetzt die Datei herunterladen, im ESTV-Portal hochladen und einreichen, danach hier den Tag vermerken.</Quiet>
      <div><a href={release.url} download={release.filename} className="erp-actbtn erp-actbtn-neutral"><Download size={14} />Datei herunterladen</a></div>
      <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
        <div style={{ flex: '0 1 180px' }}><DayField name="day" label="Eingereicht am" value={on} onChange={setOn} /></div>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !on} onClick={() => void go()}>Eingereicht</button>
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Eine Freigabe: was, wann, wie viel – mit der Datei für die ESTV und dem Paket für den Treuhänder. */
function ReleaseRow({ release: x, company, old }: { release: Release; company: number; old: boolean }) {
  const { busy, error, run } = useAction('Das Paket liess sich nicht laden.');
  const load = async () => {
    const file = await run(() => api.vatPackage(company, x.id));
    if (file) saveFile(file, 'MWST.zip');
  };
  const back = Number(x.payable) < 0;
  return (
    <div style={{ borderTop: '1px solid var(--border-1)', padding: '10px 0', display: 'flex', gap: '6px 16px', flexWrap: 'wrap', alignItems: 'center', fontSize: 13 }}>
      <div style={{ flex: '1 1 260px', minWidth: 0 }}>
        <div className="ix-tnum" style={{ fontWeight: 600, color: old ? 'var(--fg-3)' : 'var(--fg-1)' }}>
          {joined([x.correction ? 'Korrekturabrechnung' : 'Abrechnung', `${back ? 'Guthaben ' : ''}CHF ${formatAmount(Math.abs(Number(x.payable)))}`])}</div>
        <div style={{ color: 'var(--fg-3)' }}>{joined([`Freigegeben ${day(x.day)}`,
          x.submitted ? `Eingereicht ${day(x.submitted)}` : old ? 'ersetzt, nicht eingereicht' : 'noch nicht eingereicht'])}</div>
      </div>
      <DocLink nr={x.document} label="Datei für die ESTV" />
      {(!old || x.submitted) && <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={() => void load()}
        data-tip="ZIP mit Abrechnung, Posten, Journal und allen Belegen"><Download size={14} />Paket für den Treuhänder</button>}
      {error && <div style={{ flexBasis: '100%' }}><ErrorText msg={error} /></div>}
    </div>
  );
}
