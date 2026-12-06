'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { Label, inputCls } from '@/components/erp/controls';
import { Input, Select } from '@/components/form/field';
import { ErrorText } from '@/components/erp/hints';
import { useAction } from '@/lib/use-action';
import { NOTHING, when } from '@/lib/when';
import { Skeleton } from '@/components/erp/skeleton';
import type { components } from '@/types/api';

type Part = components['schemas']['OnshapePart'];

/** Was der Artikel-Entwurf aus Onshape bekommt. */
export type FromOnshape = {
  name: string; size: string; material: string;
  /** Nur, wenn die Person es angekreuzt hat (ein Vorschlag, nie still). */
  weight_kg: string | null;
  /** Das 3D-Modell – schon ein Dokument (ohne Referenz); mit der Freigabe hängt es am Artikel. */
  model: { object_id: number; name: string } | null;
  /** Warum es kein 3D-Modell gab (die Werte stehen trotzdem im Entwurf). */
  modelProblem: string | null;
  /** Woher der Artikel kommt – nach der Freigabe geht die Artikelnummer dorthin. */
  link: { url: string; part: string; version: string };
  /** Was oben im Feld steht, wenn übernommen ist. */
  said: string;
};

const LINK = /\/documents\/[0-9a-f]{24}\/[wvm]\/[0-9a-f]{24}\/e\/[0-9a-f]{24}/;
const mm = (n: number) => String(Math.round(n * 10) / 10);

/**
 * ►►► **Onshape – ein Feld der Spezifikation** (T3 Befunde 8, 11, 17). ◄◄◄
 * Kein eigener Knopf: «Onshape» steht im «+ Feld hinzufügen» wie jedes optionale Feld. Link des
 * Part Studios einfügen → Version (neueste) und Teil → «Übernehmen»: Name, Hüllmass, Material
 * (Gewicht nur angekreuzt) gehen in den Entwurf, das **3D-Modell wird sofort ein Dokument** – so
 * steht es schon im Entwurf als Unterlage eines Schritts zur Wahl. Gelesen wird am Server
 * (`services/onshape`); nach der Freigabe hängt `article-detail` das Modell an den Artikel und
 * schreibt die Artikelnummer ans Teil.
 */
export function OnshapeField({ value, onApply, onRemove }: {
  value: FromOnshape | null; onApply: (v: FromOnshape) => void; onRemove: () => void;
}) {
  const [url, setUrl] = useState('');
  const [version, setVersion] = useState<string | null>(null);
  const [partId, setPartId] = useState<string | null>(null);
  const [weight, setWeight] = useState(false);
  const { busy, error, run } = useAction('Übernehmen fehlgeschlagen');
  const link = LINK.test(url.trim());

  const look = useQuery({
    queryKey: ['onshape', url.trim(), version],
    queryFn: ({ signal }) => api.onshapeLook(url.trim(), version, { signal }),
    enabled: link,
    staleTime: 60_000,
    meta: { what: 'Onshape' },
  });
  const data = look.data;
  const parts: Part[] = data?.parts ?? [];
  const part = parts.find((p) => p.id === partId) ?? (parts.length === 1 ? parts[0] : null);

  async function apply() {
    if (!data || !part) return;
    await run(async () => {
      const at = { url: url.trim(), version: data.version, part: part.id };
      const name = `${part.name}`;
      // Das 3D-Modell: ein Dokument ohne Referenz (dieselbe Datei ist dasselbe Dokument). Scheitert
      // der Export, stehen die Werte trotzdem – der Satz sagt es, «Übernehmen» versucht es noch einmal.
      let model: FromOnshape['model'] = null;
      let modelProblem: string | null = null;
      try {
        const file = await api.onshapeStep(at, `${name}.step`);
        const doc = await api.fileDocument([file], { art: '3D-Modell', name, source: 'file', refs: [] });
        model = { object_id: doc.document.object_id, name: doc.document.name };
      } catch (e) {
        modelProblem = e instanceof Error ? e.message : 'Fehler';
      }
      const ver = data.versions.find((v) => v.id === data.version)?.name ?? data.version;
      onApply({
        name: part.name,
        // Abmessungen klein → gross (die Regel am Feld, `normalize_size`)
        size: [...part.size].sort((a, b) => a - b).map(mm).join('x'),
        material: part.material ?? '',
        weight_kg: weight && part.mass_kg != null ? String(part.mass_kg) : null,
        model, modelProblem, link: at,
        said: `${data.document} · ${ver} · ${part.name}`,
      });
      setUrl(''); setVersion(null); setPartId(null);
    });
  }

  return (
    <div style={{ gridColumn: '1 / -1', display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Label>Onshape</Label>
        <button type="button" onClick={onRemove} data-tip="Feld entfernen" aria-label="Feld entfernen"
          style={{ border: 'none', background: 'none', color: 'var(--fg-4)', cursor: 'pointer', padding: 0, marginBottom: 4 }}>
          <Trash2 size={13} />
        </button>
      </div>
      {value && (
        <span style={{ font: '500 13.5px var(--font-body)', color: 'var(--fg-1)' }}
          data-tip="Mit der Freigabe hängt das 3D-Modell am Artikel, und die Artikelnummer steht am Teil in Onshape.">
          Übernommen: {value.said}
        </span>
      )}
      {value?.modelProblem && <ErrorText msg={`Kein 3D-Modell – ${value.modelProblem}`} />}
      <Input name="onshape_url" className={inputCls} value={url}
        onChange={(v) => { setUrl(v); setVersion(null); setPartId(null); }}
        placeholder={value ? 'anderes Teil: Link des Part Studios' : 'Link des Part Studios – https://cad.onshape.com/documents/…'} />
      {url.trim() && !link && <ErrorText msg="Das ist kein Link auf ein Part Studio – die Adresse kopieren, während es in Onshape offen ist." />}
      {link && look.isLoading && <Skeleton lines={1} label="liest Onshape" />}
      {look.error && <ErrorText msg={look.error.message} />}
      {data && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))', gap: 8 }}>
          <Select name="onshape_version" className={inputCls} value={data.version}
            onChange={(v) => { setVersion(v); setPartId(null); }}>
            {data.versions.map((v) => (
              <option key={v.id} value={v.id}>{v.name}{v.at ? ` · ${when(v.at)}` : ''}</option>
            ))}
          </Select>
          {parts.length > 1 && (
            <Select name="onshape_part" className={inputCls} value={partId ?? ''} onChange={setPartId}>
              <option value="" disabled>Teil wählen …</option>
              {parts.map((p) => <option key={p.id} value={p.id}>{p.name}{p.number ? ` · ${p.number}` : ''}</option>)}
            </Select>
          )}
        </div>
      )}
      {data && parts.length === 0 && <ErrorText msg="In dieser Version gibt es kein Teil." />}
      {part && (
        <>
          {/* ►►► **Was übernommen wird – eine kurze Liste, kein Satz** (T3 Nr. 9). */}
          <dl className="erp-take">
            <dt>Name</dt><dd>{part.name}</dd>
            <dt>Abmessungen</dt><dd className="ix-tnum">{[...part.size].sort((x, y) => x - y).map(mm).join(' × ')} mm</dd>
            <dt>Material</dt><dd>{part.material || NOTHING}</dd>
            {part.mass_kg != null && <>
              <dt>Gewicht</dt>
              <dd><label style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}
                data-tip="Aus dem Material in Onshape – bitte prüfen">
                <input type="checkbox" checked={weight} onChange={(e) => setWeight(e.target.checked)} />
                <span className="ix-tnum">{part.mass_kg} kg</span> übernehmen
              </label></dd>
            </>}
            <dt>3D-Modell</dt><dd>wird ein Dokument</dd>
          </dl>
          <div>
            <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={apply}>
              {busy ? 'holt das 3D-Modell aus Onshape …' : 'Übernehmen'}
            </button>
          </div>
        </>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}
