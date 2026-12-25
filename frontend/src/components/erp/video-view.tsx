'use client';

import { useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useQuery } from '@tanstack/react-query';
import { qk } from '@/lib/queries';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { FileLink } from '@/components/erp/document-detail';

/** Was dasteht, wenn dieses Gerät das Video nicht zeigen kann (HEVC, MOV). */
export const NO_VIDEO = 'Dieses Video spielt hier nicht. Bitte als MP4 (H.264) speichern.';

/**
 * ►►► **Ein Video abspielen** ◄◄◄ – die Datei wird ganz geholt und aus dem Speicher gespielt (`blob:`). Safari spielt eine
 * Adresse nur, wenn der Server einzelne Bereiche liefert; aus dem Speicher holt es sie sich selbst, auch beim Spulen.
 * Kennt das Gerät das Format nicht, steht der Satz da, nie ein schwarzes Feld.
 */
export function VideoView({ url, mime, style }: {
  /** Gespeichert die Adresse der Datei; im Entwurf schon ein `blob:` (den liesse die CSP nicht noch einmal holen). */
  url: string; mime: string; style: CSSProperties;
}) {
  const local = url.startsWith('blob:');
  const file = useQuery({
    queryKey: qk.video(url), enabled: !local, staleTime: Infinity, meta: { what: 'Video' },
    queryFn: async ({ signal }) => {
      const r = await fetch(url, { signal });
      if (!r.ok) throw new Error('Das Video lässt sich nicht laden.');
      const got = await r.blob();
      return got.type === mime ? got : new Blob([got], { type: mime });
    },
  });
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    setFailed(false);
    if (!file.data) return;
    const made = URL.createObjectURL(file.data);
    setSrc(made);
    return () => { URL.revokeObjectURL(made); setSrc(null); };
  }, [file.data, url]);
  const at = local ? url : src;
  if (failed || file.error) {
    return (
      <div style={{ display: 'grid', gap: 10, justifyItems: 'start' }}>
        <ErrorText msg={failed ? NO_VIDEO : 'Das Video lässt sich nicht laden.'} />
        {!local && <FileLink url={url} />}
      </div>
    );
  }
  if (!at) return <Quiet>Video wird geladen</Quiet>;
  return (
    <video src={at} controls playsInline preload="metadata" onError={() => setFailed(true)}
      // Ton ohne Bild: manche Browser spielen von einem fremden Format nur den Ton und melden keinen Fehler.
      onLoadedData={(e) => { if (!e.currentTarget.videoWidth) setFailed(true); }}
      style={{ ...style, display: 'block', maxHeight: '80vh', background: 'var(--bg-dark)' }} />
  );
}
