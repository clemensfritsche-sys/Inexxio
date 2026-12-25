'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { CameraOff, Images, Zap, ZapOff } from 'lucide-react';
import { useCamera } from '@/components/scan/use-camera';
import { BTN, BTN_MAIN } from '@/components/scan/doc-look';
import { type Cv, type Quad, type Seen, WATCH, alike, detect, look, moved, SAME, watch } from '@/lib/doc-scan';
import { PROBE_W, drawn, find, small } from '@/lib/scan-page';

/** Alle wie viele Millisekunden gesucht wird. */
const PROBE_MS = 250;
/** Ein Blatt Papier braucht Bildpunkte: 4K hochkant sind rund 225 dpi (ein Barcode kommt mit einem Neuntel aus). */
const SHARP = 3840;
/** So viele Fehler hintereinander, dann hört das Suchen auf (der Auslöser geht weiter). */
const MISSES = 5;
/** So weit darf sich das Blatt zwischen Suche und Aufnahme höchstens bewegt haben (Anteil der Bildbreite). */
const JOLT = 0.04;

const SAYS: Record<Seen, string> = {
  none: 'Blatt ins Bild halten',
  far: 'Näher heran',
  hold: 'Ruhig halten …',
  taken: 'Schon aufgenommen? Sonst selbst auslösen',
  fire: 'Aufgenommen',
};

/**
 * ►►► **Das laufende Bild** – sucht das Blatt, zeigt es, nimmt auf, wenn es ruhig liegt (`doc-scan.watch`). ◄◄◄
 *
 * Es bleibt stehen, solange der Scanner offen ist, auch hinter der Kontrolle (`paused`): so startet die Kamera nicht je
 * Seite neu. Der Auslöser geht immer. `fresh` ändern heisst: das zuletzt aufgenommene Blatt darf noch einmal.
 */
export function DocCamera({ cv, cvFailed, paused, busy, fresh, onShot, onPick, onFail, children }: {
  cv: Cv | null; cvFailed: boolean; paused: boolean; busy: boolean; fresh: number;
  onShot: (photo: HTMLCanvasElement, quad: Quad | null) => void; onPick: () => void; onFail: (e: unknown) => void;
  children: React.ReactNode;
}) {
  const { videoRef, state, torch, setTorch } = useCamera(true, undefined, SHARP);
  const [quad, setQuad] = useState<Quad | null>(null);
  const [seen, setSeen] = useState<Seen>('none');
  const [flash, setFlash] = useState(0);
  const watching = useRef(WATCH);
  /** Wie das zuletzt aufgenommene Blatt aussieht. */
  const taken = useRef<Float32Array | null>(null);
  const live = state === 'starting' || state === 'scanning';

  useEffect(() => { taken.current = null; watching.current = WATCH; }, [fresh]);

  /** Aufnehmen; von selbst nur, wenn das Blatt im scharfen Bild noch dort liegt. */
  const capture = useCallback((auto: Quad | null) => {
    const v = videoRef.current;
    if (!v?.videoWidth) return;
    const photo = drawn(v, v.videoWidth, v.videoHeight);
    const found = cv && find(cv, photo);
    const k = photo.width / PROBE_W;
    if (auto && (!found || moved(found, auto.map((p) => ({ x: p.x * k, y: p.y * k })) as Quad, photo.width) > JOLT)) return;
    taken.current = cv && found
      ? look(cv, small(photo, photo.width, photo.height), found.map((p) => ({ x: p.x / k, y: p.y / k })) as Quad) : null;
    watching.current = WATCH;
    setFlash((n) => n + 1);
    navigator.vibrate?.(30);
    onShot(photo, found || null);
  }, [cv, onShot, videoRef]);

  const again = useRef({ capture, onFail });
  again.current = { capture, onFail };
  useEffect(() => {
    if (!cv || paused || busy) return;
    let misses = 0;
    const t = setInterval(() => {
      const v = videoRef.current;
      if (!v?.videoWidth || v.paused) return;
      try {
        const px = small(v, v.videoWidth, v.videoHeight);
        const found = detect(cv, px);
        const [now, what] = watch(watching.current, found, px.width, px.height,
          (q) => !!taken.current && alike(look(cv, px, q), taken.current) >= SAME);
        misses = 0;
        watching.current = now;
        setQuad(found);
        setSeen(what);
        if (what === 'fire') again.current.capture(found);
      } catch (e) {
        misses += 1;
        if (misses < MISSES) return;
        clearInterval(t);
        again.current.onFail(e);
      }
    }, PROBE_MS);
    return () => clearInterval(t);
  }, [cv, paused, busy, videoRef]);

  if (!live) {
    return paused ? null : (
      <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center',
                    justifyContent: 'center', gap: 14, padding: 24, textAlign: 'center' }}>
        <CameraOff size={28} strokeWidth={1.5} aria-hidden />
        <span style={{ fontSize: 14, maxWidth: 300 }}>
          {state === 'denied' ? 'Kein Zugriff auf die Kamera. Erlauben lässt er sich in den Einstellungen des Browsers.'
            : state === 'occupied' ? 'Die Kamera ist gerade besetzt, etwa durch einen Anruf. Danach hierher zurückkehren.'
              : 'Dieses Gerät hat keine nutzbare Kamera.'}
        </span>
        <button type="button" onClick={onPick} style={BTN_MAIN}><Images size={18} aria-hidden /> Fotos wählen</button>
        {children}
      </div>
    );
  }
  const v = videoRef.current;
  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', visibility: paused ? 'hidden' : 'visible' }}>
      <div style={{ flex: 1, minHeight: 0, position: 'relative' }}>
        <video ref={videoRef} muted playsInline autoPlay
          style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'contain' }} />
        {quad && v?.videoWidth ? (
          <svg viewBox={`0 0 ${PROBE_W} ${Math.round(v.videoHeight * (PROBE_W / v.videoWidth))}`} preserveAspectRatio="xMidYMid meet"
            aria-hidden style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
            <polygon points={quad.map((p) => `${p.x},${p.y}`).join(' ')} fill="rgba(255,255,255,.12)" stroke="#fff" strokeWidth={2} />
          </svg>
        ) : null}
        {flash > 0 && <div key={flash} className="ix-scan-flash" aria-hidden />}
        {!paused && (
          <span role="status" style={{ position: 'absolute', left: '50%', bottom: 12, transform: 'translateX(-50%)', maxWidth: '92%',
                                       padding: '6px 12px', borderRadius: 'var(--r)', background: 'rgba(0,0,0,.6)', fontSize: 14, textAlign: 'center' }}>
            {busy ? 'Seite wird gerechnet …' : cv ? SAYS[seen] : cvFailed ? 'Ohne Blatterkennung, bitte selbst auslösen' : 'Scanner startet …'}
          </span>
        )}
      </div>
      {!paused && (
        <>
          {children}
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto minmax(0, 1fr)', alignItems: 'center', padding: '10px 14px' }}>
            <button type="button" onClick={onPick} aria-label="Fotos wählen" data-tip="Fotos vom Gerät" style={{ ...BTN, justifySelf: 'start' }}>
              <Images size={18} />
            </button>
            <button type="button" disabled={busy} aria-label="Auslösen"
              onClick={() => { try { capture(null); } catch (e) { onFail(e); } }}
              style={{ width: 64, height: 64, borderRadius: 999, background: '#fff', border: '4px solid #0b0b0c',
                       boxShadow: '0 0 0 3px #fff', opacity: busy ? 0.5 : 1 }} />
            {torch !== null && (
              <button type="button" onClick={() => void setTorch(!torch)} aria-label="Licht" aria-pressed={torch} data-tip="Licht"
                style={{ ...BTN, justifySelf: 'end' }}>{torch ? <ZapOff size={18} /> : <Zap size={18} />}</button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
