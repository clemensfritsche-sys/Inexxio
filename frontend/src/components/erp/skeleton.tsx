'use client';

import type { CSSProperties } from 'react';

/**
 * ►►► **Laden = die graue Form dessen, was kommt** – EIN Baustein für jede Stelle, an der das
 * ERP auf den Server wartet. ◄◄◄
 *
 * Kein «Lädt …», kein Kreisel: die Fläche zeigt schon ihre Form (Zeilen, eine Liste, eine
 * Karte), damit nichts springt, wenn die Antwort da ist. Der Schimmer ist `.erp-skel`
 * (`globals.css`, bei «weniger Bewegung» still). Vier Formen:
 *
 * - `lines` – Textzeilen (Verlauf, Protokoll, eine Karte)
 * - `rows`  – Listenzeilen mit Symbol (Nummern, der Kopf eines Datensatzes)
 * - `tiles` – die Zeilen der Liste (Feed)
 * - `block` – eine Fläche bestimmter Höhe (Karte, Bild)
 */
export function Skeleton({ lines, rows, tiles, block, label = 'Wird geladen', style }: {
  lines?: number; rows?: number; tiles?: number; block?: number; label?: string; style?: CSSProperties;
}) {
  return (
    <div role="status" aria-busy="true" aria-label={label}
      style={{ display: 'flex', flexDirection: 'column', gap: rows ? 14 : tiles ? 0 : 8, ...style }}>
      {block != null && <span className="erp-skel" style={{ height: block, borderRadius: 'var(--r)' }} />}
      {Array.from({ length: tiles ?? 0 }, (_, i) => (
        <div key={i} className="erp-tile" aria-hidden>
          <span className="erp-tile-ic"><span className="erp-skel" style={{ width: 20, height: 20, borderRadius: 'var(--r)' }} /></span>
          <span className="erp-tile-text">
            <span className="erp-skel" style={{ height: 11, width: `${70 - (i % 3) * 12}%` }} />
            <span className="erp-skel" style={{ height: 9, width: `${42 - (i % 2) * 10}%` }} />
          </span>
        </div>
      ))}
      {Array.from({ length: rows ?? 0 }, (_, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span className="erp-skel" style={{ width: 28, height: 28, borderRadius: 'var(--r)', flex: 'none' }} />
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span className="erp-skel" style={{ height: 11, width: `${70 - (i % 3) * 12}%` }} />
            <span className="erp-skel" style={{ height: 9, width: `${42 - (i % 2) * 10}%` }} />
          </div>
        </div>
      ))}
      {Array.from({ length: lines ?? (rows || tiles || block != null ? 0 : 3) }, (_, i) => (
        <span key={i} className="erp-skel" style={{ height: 12, width: `${92 - (i % 3) * 18}%` }} />
      ))}
    </div>
  );
}

/** **Ein ganzes Datensatz-Fenster lädt** – Kopf, dann zwei Karten in der Breite des Fensters; `tiles` = die Kachelseite
 *  (Benutzer, Dokument, Artikel, Unternehmen): dieselben Reihen wie danach, damit nichts springt. */
export function DetailSkeleton({ tiles }: { tiles?: boolean }) {
  if (tiles) {
    return (
      <div role="status" aria-busy="true" aria-label="Datensatz wird geladen" style={{ flex: 1, overflow: 'hidden', background: 'var(--bg-1)' }}>
        <div className="erp-head" style={{ paddingBottom: 16 }}><Skeleton rows={1} /></div>
        <div className="erp-secs erp-tiles" style={{ maxWidth: 1240, marginInline: 'auto', padding: 'clamp(12px, 2vw, 20px)' }}>
          {(['5-7', '7-5'] as const).map((cols, i) => (
            <div key={cols} className={`erp-tilerow is-${cols}`}>
              <Skeleton block={i ? 420 : 300} /><Skeleton block={i ? 420 : 300} />
            </div>
          ))}
        </div>
      </div>
    );
  }
  return (
    <div style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 20 }}>
      <Skeleton rows={1} label="Datensatz wird geladen" />
      <Skeleton block={120} label="Datensatz wird geladen" />
      <Skeleton lines={4} label="Datensatz wird geladen" />
    </div>
  );
}
