'use client';

/**
 * ►►► **Die eine Weltkarte des ERP** – Länder als echte Umrisse (`lib/world-map.ts`, Natural Earth,
 * Equal Earth). ◄◄◄ Dieselbe Karte für die Website-Statistik (Besuche je Land) und die Gebiete
 * (welche Gesellschaft welches Land fakturiert): wer sie nutzt, sagt je Land Farbe, Hover und Klick;
 * Punkte und Beschriftungen gibt er als `children` mit, in Kartenkoordinaten (`WORLD.centers`,
 * `WORLD.anchors`) und mit `unit` = eine Bildschirm-Einheit des Ausschnitts.
 *
 * **Randlos** (U56): kein Kasten und kein Meer – die Länder liegen auf der Fläche, auf der die Karte steht. Gleiches
 * fliesst zu einer Fläche zusammen, ohne Linien kreuz und quer; wo Nachbarn sich unterscheiden sollen, gibt der Nutzer
 * den Spalt in der Farbe der Fläche mit (`stroke`: `var(--map-gap)`). Sie nimmt keine Geste an sich: gescrollt
 * wird über sie hinweg.
 *
 * Ausschnitt «Welt» oder «Europa» (`zoomable`, darunter – nie über einem Land): derselbe Inhalt, ein anderer `viewBox`;
 * Linien bleiben gleich dünn (`non-scaling-stroke`).
 */

import { useState } from 'react';
import { WORLD } from '@/lib/world-map';
import { Segmented } from '@/components/erp/controls';

export { WORLD };

type GeoView = keyof typeof WORLD.views;

export function GeoMap({ fill, opacity, stroke, tip, onSelect, label, zoomable = false, children }: {
  /** Fläche je Land (ISO-2); ein Land ohne Angabe ist neutral. */
  fill: (code: string) => string;
  opacity?: (code: string) => number;
  /** Kontur je Land – sonst seine eigene Farbe, also keine. */
  stroke?: (code: string) => string | undefined;
  tip?: (code: string) => string;
  onSelect?: (code: string) => void;
  /** Name der Karte für Screenreader. */
  label: string;
  zoomable?: boolean;
  /** Was über den Ländern liegt – `unit` = Massstab des Ausschnitts (1 in der Welt). */
  children?: (unit: number) => React.ReactNode;
}) {
  const [view, setView] = useState<GeoView>('world');
  const [x, y, w, h] = WORLD.views[view];
  const unit = w / WORLD.w;
  return (
    <div className="erp-map">
      <svg viewBox={`${x} ${y} ${w} ${h}`} width="100%" role="img" aria-label={label}>
        {Object.entries(WORLD.paths).map(([code, d]) => (
          <path key={code} d={d} fill={fill(code)} fillOpacity={opacity?.(code) ?? 1}
            stroke={stroke?.(code) ?? fill(code)} strokeWidth={0.6} vectorEffect="non-scaling-stroke"
            data-tip={tip?.(code)} data-pick={onSelect ? '' : undefined} onClick={onSelect ? () => onSelect(code) : undefined} />
        ))}
        {children?.(unit)}
      </svg>
      {zoomable && (
        <Segmented value={view} onChange={(v) => setView(v as GeoView)}
          options={[{ value: 'world', label: 'Welt' }, { value: 'europe', label: 'Europa' }]} />
      )}
    </div>
  );
}
