'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Camera, Check, Crop, Maximize, RotateCw, Trash2, type LucideIcon } from 'lucide-react';
import { BTN, BTN_MAIN } from '@/components/scan/doc-look';
import { type Quad, frame } from '@/lib/doc-scan';
import type { ScanPage } from '@/lib/scan-page';
import { useObjectUrls } from '@/lib/use-object-urls';

/** Was sich an einer Seite tun lässt. */
export type PageAct = 'turn' | 'crop' | 'again' | 'drop' | 'up' | 'down';

/** Ein Bild aus dem Speicher – je Bild seine Adresse: kommt eine Seite dazu, laden die anderen nicht neu. */
function Pic({ blob, ...img }: { blob: Blob } & React.ImgHTMLAttributes<HTMLImageElement>) {
  const url = useObjectUrls(useMemo(() => [blob], [blob]))[0];
  // eslint-disable-next-line @next/next/no-img-element
  return url ? <img alt="" decoding="async" {...img} src={url} /> : null;
}

/** Die aufgenommenen Seiten als kleine Bilder – antippen öffnet die Kontrolle bei dieser Seite. */
export function PageStrip({ pages, onOpen }: { pages: ScanPage[]; onOpen: (id: number) => void }) {
  const end = useRef<HTMLDivElement>(null);
  // Die neuste Seite steht immer da.
  useEffect(() => { if (end.current) end.current.scrollLeft = end.current.scrollWidth; }, [pages]);
  return (
    <div ref={end} style={{ display: 'flex', gap: 8, overflowX: 'auto', padding: '10px 14px 0', minHeight: 82 }}>
      {pages.map((p, i) => (
        <button key={p.id} type="button" onClick={() => onOpen(p.id)} aria-label={`Seite ${i + 1} ansehen`}
          style={{ position: 'relative', flex: 'none', width: 52, height: 72, padding: 0, border: 0, borderRadius: 'var(--r)', overflow: 'hidden', background: '#fff' }}>
          <Pic blob={p.thumb} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top' }} />
          <span className="ix-tnum" style={{ position: 'absolute', left: 0, bottom: 0, padding: '1px 5px', background: 'rgba(0,0,0,.7)', color: '#fff', fontSize: 11 }}>{i + 1}</span>
        </button>
      ))}
    </div>
  );
}

const TOOLS: [PageAct, string, LucideIcon][] = [
  ['turn', 'Drehen', RotateCw], ['crop', 'Zuschneiden', Crop], ['again', 'Neu', Camera], ['drop', 'Löschen', Trash2],
];

/** ►► **Die Kontrolle** – jede Seite gross, eine unter der anderen: ist alles drauf, ist es lesbar? ◄◄ */
export function PageReview({ pages, at, working, canCrop, onAct }: {
  pages: ScanPage[]; at: number | null; working: number | null; canCrop: boolean; onAct: (page: ScanPage, act: PageAct) => void;
}) {
  const target = useRef<HTMLElement>(null);
  useEffect(() => { target.current?.scrollIntoView({ block: 'start' }); }, [at]);
  return (
    <div style={{ height: '100%', overflowY: 'auto', padding: '4px 14px 14px', display: 'grid', gap: 28, justifyItems: 'center', alignContent: 'start' }}>
      {pages.map((p, i) => (
        <section key={p.id} ref={p.id === at ? target : undefined} aria-label={`Seite ${i + 1}`}
          style={{ width: '100%', maxWidth: 640, display: 'grid', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, minHeight: 44 }}>
            <b className="ix-tnum" style={{ flex: 1, fontSize: 14 }}>Seite {i + 1} von {pages.length}</b>
            {i > 0 && <button type="button" disabled={working !== null} onClick={() => onAct(p, 'up')} aria-label={`Seite ${i + 1} nach vorne`} style={BTN}><ArrowUp size={18} /></button>}
            {i < pages.length - 1 && <button type="button" disabled={working !== null} onClick={() => onAct(p, 'down')} aria-label={`Seite ${i + 1} nach hinten`} style={BTN}><ArrowDown size={18} /></button>}
          </div>
          {/* Bis das Bild da ist, hält das Blatt seinen Platz – sonst springt die Seite, zu der man wollte. */}
          <div style={{ display: 'grid', justifyItems: 'center', minHeight: 'min(60vh, 120vw)', opacity: working === p.id ? 0.4 : 1 }}>
            <Pic blob={p.sheet} alt={`Seite ${i + 1}`} loading="lazy" style={{ maxWidth: '100%', maxHeight: '78vh', background: '#fff', borderRadius: 'var(--r)' }} />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 6 }}>
            {TOOLS.filter(([act]) => act !== 'crop' || canCrop).map(([act, label, Icon]) => (
              <button key={act} type="button" disabled={working !== null} onClick={() => onAct(p, act)}
                style={{ ...BTN, height: 54, minWidth: 0, padding: 0, flexDirection: 'column', gap: 4, fontSize: 12 }}>
                <Icon size={18} aria-hidden />{label}
              </button>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

/**
 * ►► **Zuschneiden** – das ganze Foto mit den vier Ecken. ◄◄ Gezogen wird überall: es bewegt sich die Ecke, die dem Finger am
 * nächsten ist, und der Finger muss sie nicht zudecken.
 */
export function PageCrop({ page, busy, onTake }: {
  page: ScanPage; busy: boolean; onTake: (q: Quad) => void;
}) {
  const all = useMemo(() => frame(page.width, page.height), [page.width, page.height]);
  const [quad, setQuad] = useState<Quad>(page.quad ?? all);
  const url = useObjectUrls(useMemo(() => [page.photo], [page.photo]))[0];
  const svg = useRef<SVGSVGElement | null>(null);
  const drag = useRef<{ i: number; dx: number; dy: number } | null>(null);
  const [held, setHeld] = useState<number | null>(null);
  const { width: w, height: h } = page;

  const at = (e: React.PointerEvent) => {
    const pt = svg.current!.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    return pt.matrixTransform(svg.current!.getScreenCTM()?.inverse());
  };
  const start = (e: React.PointerEvent) => {
    const p = at(e);
    const i = quad.map((q) => Math.hypot(q.x - p.x, q.y - p.y)).reduce((best, d, j, all_) => (d < all_[best] ? j : best), 0);
    drag.current = { i, dx: quad[i].x - p.x, dy: quad[i].y - p.y };
    setHeld(i);
    svg.current?.setPointerCapture?.(e.pointerId);
  };
  const move = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    const p = at(e);
    setQuad((q) => q.map((c, j) => (j === d.i ? { x: clamp(p.x + d.dx, w), y: clamp(p.y + d.dy, h) } : c)) as Quad);
  };
  const end = () => { drag.current = null; setHeld(null); };
  const r = Math.max(w, h) / 45;
  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <svg ref={svg} viewBox={`${-r} ${-r} ${w + 2 * r} ${h + 2 * r}`} preserveAspectRatio="xMidYMid meet" aria-label="Ecken des Blatts"
        onPointerDown={start} onPointerMove={move} onPointerUp={end} onPointerCancel={end}
        style={{ flex: 1, minHeight: 0, width: '100%', touchAction: 'none', display: 'block', cursor: 'grab' }}>
        {url && <image href={url} width={w} height={h} />}
        <polygon points={quad.map((p) => `${p.x},${p.y}`).join(' ')} fill="rgba(255,255,255,.12)" stroke="#fff" strokeWidth={r / 4} />
        {quad.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r={r} fill={held === i ? 'none' : 'rgba(255,255,255,.35)'} stroke="#fff" strokeWidth={r / 5} />
        ))}
      </svg>
      <div style={{ display: 'flex', gap: 8, padding: '10px 14px', justifyContent: 'center', flexWrap: 'wrap' }}>
        <button type="button" onClick={() => setQuad(all)} disabled={busy} style={BTN}><Maximize size={18} aria-hidden /> Ganzes Bild</button>
        <button type="button" onClick={() => onTake(quad)} disabled={busy} style={BTN_MAIN}><Check size={18} aria-hidden /> Übernehmen</button>
      </div>
    </div>
  );
}

const clamp = (v: number, max: number) => Math.min(max, Math.max(0, v));
