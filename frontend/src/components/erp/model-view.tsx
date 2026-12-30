'use client';

import { useEffect, useRef, useState } from 'react';
import { Box, Ruler, Scan } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { envelope, readBody } from '@/lib/model';
import type { Scene } from '@/lib/model-scene';
import type { ModelDim, ModelOut } from '@/types';
import { SEP, joined } from '@/lib/words';

/**
 * ►►► **Der 3D-Betrachter** – ein STEP-Modell mit seinen Massen (Testlauf B1/B5/B19). ◄◄◄
 *
 * Der Körper kommt aus der Datei (OpenCascade im Browser), die Masse vom Server (`domain/step`):
 * gespeichert über die Nummer, im Entwurf aus der Datei selbst. Ein Klick auf ein Mass (im Modell
 * oder in der Liste) hebt es hervor; das Lineal blendet die Masse aus und wieder ein. Navigation wie im CAD (`lib/model-controls`): drehen um den angefassten Punkt,
 * schieben, zoomen zum Zeiger; «Einpassen» oder Doppelklick holt das ganze Modell mittig zurück.
 * Die Höhe folgt der Breite (am Handy kleiner), höchstens 340 px; auf der Dokumentseite (`wide`) dem Fenster.
 */
export function ModelView({ url, file, objectId, wide }: {
  /** Im Entwurf die Datei selbst (eine `blob:`-Adresse liesse die CSP nicht lesen); ohne
   *  `url` holt der Betrachter die Adresse über die Nummer (am Schritt, im Editor). */
  url?: string; file?: Blob; objectId?: number;
  /** Auf der Seite des Dokuments: die ganze Breite der Kachel, höher. */
  wide?: boolean;
}) {
  const el = useRef<HTMLDivElement>(null);
  const scene = useRef<Scene | null>(null);
  const [model, setModel] = useState<ModelOut | null>(null);
  const [hull, setHull] = useState('');
  const [state, setState] = useState<'loading' | 'ready' | string>('loading');
  const [chosen, setChosen] = useState<string | null>(null);
  const [shown, setShown] = useState(true);
  const pick = useRef<(id: string) => void>(() => {});
  pick.current = (id) => {
    if (!model?.dims.some((x) => x.id === id)) return;
    // Aus der Liste gewählt, während die Masse ausgeblendet sind: dann will man es sehen
    setChosen((c) => (c === id && shown ? null : id));
    setShown(true);
  };

  // Datei und Masse: gelesen über useQuery; der Effekt baut nur die Szene daraus.
  const q = useQuery({
    queryKey: qk.model(url ?? '', objectId),
    staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const doc = url ? null : await api.getDocument(objectId!, { signal });
      const at: string = url ?? (doc?.file_url ? assetUrl(doc.file_url) : '');
      const bytes = file ? await file.arrayBuffer() : await fetch(at, { signal }).then((r) => {
        if (!r.ok) throw new Error('Die Datei lässt sich nicht laden');
        return r.arrayBuffer();
      });
      const m = objectId ? await api.documentModel(objectId, { signal }) : await api.modelOfDraft(file ?? new Blob([bytes]));
      return { bytes, model: m };
    },
  });
  const data = q.data;

  useEffect(() => {
    if (!data || !el.current) return;
    let gone = false;
    let made: Scene | null = null;
    (async () => {
      const { mount } = await import('@/lib/model-scene');
      if (gone || !el.current) return;
      made = await mount(el.current, colors(el.current), (id) => pick.current(id));
      if (gone) { made.dispose(); return; }
      scene.current = made;
      setModel(data.model);
      made.dims(data.model.dims, data.model.marks);
      try {
        setHull(envelope(made.body(await readBody(data.bytes))));
        if (!gone) setState('ready');
      } catch (e) {
        if (!gone) setState(`Körper nicht geladen (${e instanceof Error ? e.message : 'Fehler'}) – die Masse stehen trotzdem da.`);
      }
    })();
    return () => { gone = true; made?.dispose(); scene.current = null; };
  }, [data]);

  useEffect(() => {
    if (q.error) setState(q.error instanceof Error ? q.error.message : 'Das Modell lässt sich nicht öffnen.');
  }, [q.error]);

  useEffect(() => { scene.current?.mark(chosen); }, [chosen, model]);
  useEffect(() => { scene.current?.showDims(shown); }, [shown, model]);
  const drawn = !!model && [...model.dims, ...model.marks].some((d) => d.lines?.length || d.tris?.length);

  return (
    <div className="flex flex-col gap-2" style={{ width: '100%', maxWidth: wide ? undefined : 640 }}>
      <div ref={el} data-where-part="model" style={{ position: 'relative', width: '100%',
        height: wide ? 'clamp(260px, 60vh, 640px)' : 'clamp(200px, 66vw, 340px)',
        border: '1px solid var(--border-1)', borderRadius: 'var(--r)', background: 'var(--bg-2)', overflow: 'hidden',
        touchAction: 'none' }}>
        {state !== 'ready' && (
          <span className="flex items-center gap-2" style={{ position: 'absolute', left: 12, top: 10,
            font: '400 12.5px var(--font-body)', color: 'var(--fg-3)', pointerEvents: 'none', maxWidth: '90%' }}>
            <Box size={14} />{state === 'loading' ? 'lädt Modell …' : state}
          </span>
        )}
        <div style={{ position: 'absolute', right: 8, top: 8, display: 'grid', gap: 8 }}>
          {state === 'ready' && (
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Einpassen"
              data-tip={`Einpassen (Doppelklick)${SEP}drehen: ziehen${SEP}schieben: rechte Taste, Shift oder zwei Finger${SEP}zoomen: Rad`}
              data-tip-pos="left" onClick={() => scene.current?.fit()} style={{ background: 'var(--bg-1)' }}>
              <Scan size={15} />
            </button>
          )}
          {drawn && (
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Masse zeigen" aria-pressed={shown}
              data-tip={shown ? 'Masse ausblenden' : 'Masse einblenden'} data-tip-pos="left" onClick={() => setShown(!shown)}
              style={{ background: 'var(--bg-1)', color: shown ? 'var(--accent)' : 'var(--fg-3)' }}>
              <Ruler size={15} />
            </button>
          )}
        </div>
      </div>
      {(hull || model?.product) && (
        <span style={{ font: '400 12.5px var(--font-body)', color: 'var(--fg-3)' }}>
          {joined([model?.product, hull && `Hüllmass ${hull}`])}
        </span>
      )}
      {model && <DimList dims={model.dims} chosen={chosen} onClick={(id) => pick.current(id)} />}
    </div>
  );
}

function DimList({ dims, chosen, onClick }: {
  dims: ModelDim[]; chosen: string | null; onClick: (id: string) => void;
}) {
  if (!dims.length) {
    return <span style={{ font: '400 12.5px var(--font-body)', color: 'var(--fg-3)' }}>Keine Masse im Modell (nur Geometrie).</span>;
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {dims.map((d) => {
        const on = chosen === d.id;
        return (
          <button key={d.id} type="button" onClick={() => onClick(d.id)}
            className="ix-tnum rounded-ds px-2 py-1"
            style={{ font: '500 12.5px var(--font-body)', border: '1px solid',
              borderColor: on ? 'var(--inexxio-red)' : 'var(--border-1)',
              color: on ? 'var(--inexxio-red)' : 'var(--fg-2)', background: 'var(--bg-1)' }}>
            {d.label}
          </button>
        );
      })}
    </div>
  );
}

/** Die Farben aus den Tokens – über ein Element gelesen (`light-dark()` kennt Three.js nicht). */
export function colors(host: HTMLElement) {
  const probe = document.createElement('span');
  host.appendChild(probe);
  const read = (v: string) => { probe.style.color = `var(${v})`; return getComputedStyle(probe).color; };
  const out = { body: read('--gray-300'), edge: read('--gray-600'), dim: read('--fg-1'),
                pick: read('--inexxio-red'), bg: read('--bg-2') };
  probe.remove();
  return out;
}
