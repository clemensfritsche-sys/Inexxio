'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BellRing, PackageCheck, ScanLine, Truck } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { formatAmount } from '@/lib/utils';
import { Label } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { useScan } from '@/components/scan/scan-provider';
import { Field } from '@/components/form/field';
import type { OrderShipping } from '@/types';

/** Der Versand als Query – derselbe Schlüssel überall. */
export function useOrderShipping(order: number) {
  return useQuery({
    queryKey: qk.orderShipping(order),
    queryFn: ({ signal }) => api.orderShipping(order, { signal }),
    meta: { what: 'Versand' },
  });
}

/**
 * ►►► **Versenden – ein Knopf** (Stufe 2). ◄◄◄ Für einen bezahlten Auftrag, dessen Vorlage keine Schritte hat: die Stücke scannen, die
 * Sendungsnummer eintippen, «Versendet». Damit sind die Stücke abgeschlossen, Lieferschein und Rechnung gestellt und der
 * Kunde benachrichtigt. Bei Abholung zuerst «Bereit zum Abholen», dann «Abgeholt».
 */
export function OrderShip({ order, ship }: { order: number; ship: OrderShipping }) {
  const scan = useScan();
  const qc = useQueryClient();
  const act = useAction('Nicht gespeichert.');
  const [scanned, setScanned] = useState<{ piece: number; real: boolean }[]>([]);
  const [tracking, setTracking] = useState('');
  const [reason, setReason] = useState<string | null>(null);
  const [wrong, setWrong] = useState<string | null>(null);
  /** Darin steckt Sicherheitsrelevantes ohne gute Prüfung: der Satz des Servers – dann gehört ein Grund dazu. */
  const [ask, setAsk] = useState<string | null>(null);
  const [risk, setRisk] = useState('');
  const count = ship.lines.reduce((n, l) => n + l.count, 0);
  const held = ship.lines.flatMap((l) => l.pieces);
  const going = scanned.length ? scanned : held.map((piece) => ({ piece, real: false }));
  const full = going.length === count;
  const put = (s: OrderShipping) => qc.setQueryData(qk.orderShipping(order), s);
  const start = () => scan({
    steps: Array.from({ length: count }, (_, i) => ({ label: count > 1 ? `Stück ${i + 1} von ${count}` : 'Stück', kind: 'object' as const })),
    onComplete: (ids, via) => { setScanned(ids.map((piece) => ({ piece, real: via === 'scan' }))); setReason(null); setAsk(null); setRisk(''); },
  });
  const go = () => {
    setWrong(null);
    void act.run(async () => put(await api.shipOrder(order, {
      pieces: going.map((p) => ({ piece: p.piece, scanned: p.real, reason: reason?.trim() || null, risk: risk.trim() || null })),
      tracking: tracking.trim() || null, expected: ship.issues ? ship.gross : null,
    })), (e) => {
      if (!(e instanceof ApiError)) return;
      if (e.field === 'reason') setReason((r) => r ?? '');
      if (e.field === 'tracking') setWrong(e.message);
      if (e.field === 'risk') setAsk(e.message);
      if (e.code === 'piece' || e.field?.startsWith('pieces')) setScanned([]);
    });
  };
  const tell = () => void act.run(async () => put(await api.orderReady(order)));
  const what = ship.pickup ? 'Abgeholt' : 'Versendet';
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div>
        <Label>{ship.pickup ? 'Holt ab' : 'Geht an'}</Label>
        <div style={{ fontSize: 14, color: 'var(--fg-1)', whiteSpace: 'pre-line', overflowWrap: 'anywhere' }}>{ship.address.join('\n')}</div>
      </div>
      {ship.lines.map((l) => (
        <div key={l.article} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'baseline', fontSize: 14 }}>
          <b className="ix-tnum">{l.count} ×</b><span>{l.name}</span>
          {!scanned.length && l.pieces.map((p) => <ObjId key={p} value={p} />)}
        </div>
      ))}
      {scanned.length > 0 && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <Label>Gescannt</Label>{scanned.map((p) => <ObjId key={p.piece} value={p.piece} />)}
        </div>
      )}
      {ship.problem ? <Quiet>{ship.problem}</Quiet> : <>
        {held.length < count && <Quiet>Es fehlen freie Stücke. Rufen Sie den Kunden an – oder scannen Sie, was da ist.</Quiet>}
        {!ship.pickup && (
          <Field name="tracking" label="Sendungsnummer" value={tracking} onChange={(v) => { setTracking(v); setWrong(null); }} maxLength={60}
            placeholder="99.00.123456.12345678" error={wrong} info="Von der Etikette der Post. Der Kunde erhält sie per E-Mail. Leer = ohne." />
        )}
        {ship.hint && <Quiet>{ship.hint}</Quiet>}
        {reason != null && (
          <Field name="reason" label="Warum ohne Scan?" value={reason} onChange={setReason} maxLength={500} required
            info="Pflicht bei einem Stück mit Rückverfolgung." />
        )}
        {ask && <>
          <Quiet>{ask}</Quiet>
          <Field name="risk" label="Warum geht es trotzdem hinaus?" value={risk} onChange={setRisk} maxLength={500} required
            info="Steht mit Ihrem Namen am Auftrag und am Stück." />
        </>}
        {ship.pickup && ship.ready && <Quiet>Der Kunde weiss, dass es bereitliegt.</Quiet>}
        <Steady>
          <ActionButton icon={ScanLine} label={scanned.length ? 'Neu scannen' : 'Scannen'} worded height={ACT_H.main} disabled={act.busy} onClick={start} />
          {ship.pickup && !ship.ready && (
            <ActionButton icon={BellRing} label="Bereit zum Abholen" worded tone="primary" height={ACT_H.main} disabled={act.busy || held.length < count} onClick={tell} />
          )}
          <ActionButton icon={ship.pickup ? PackageCheck : Truck} worded height={ACT_H.main}
            label={ship.issues ? `${what}, Rechnung ${ship.currency} ${formatAmount(ship.gross)} freigeben` : what}
            tone={ship.pickup && !ship.ready ? undefined : 'primary'} disabled={act.busy || !full || (reason != null && !reason.trim()) || (ask != null && !risk.trim())} onClick={go} />
        </Steady>
      </>}
      {act.error && !wrong && act.error !== ask && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Die Sendung, wenn sie weg ist – ein Klick zeigt sie bei der Post. */
export function Shipment({ ship }: { ship: OrderShipping }) {
  if (!ship.tracking) return null;
  return (
    <Quiet>Sendungsnummer {ship.tracking_url
      ? <a className="erp-linkbtn" href={ship.tracking_url} target="_blank" rel="noreferrer">{ship.tracking}</a> : ship.tracking}</Quiet>
  );
}
