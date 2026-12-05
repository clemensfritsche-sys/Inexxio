'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Box } from 'lucide-react';
import { api } from '@/lib/api';
import { Dialog, inputCls } from '@/components/erp/controls';
import { Input, Select } from '@/components/form/field';
import { ErrorText } from '@/components/erp/hints';
import { MICRO_LABEL } from '@/components/erp/fields';
import { useAction } from '@/lib/use-action';
import { when } from '@/lib/when';
import { notify } from '@/lib/notice';
import type { components } from '@/types/api';

type Part = components['schemas']['OnshapePart'];

/** Was der Artikel-Entwurf aus Onshape bekommt. */
export type FromOnshape = {
  name: string; size: string; material: string; cad_url: string;
  /** Nur, wenn die Person es angekreuzt hat (ein Vorschlag, nie still). */
  weight_kg: string | null;
  /** Die STEP-Datei – wird mit der Freigabe ein Dokument am Artikel. */
  step: File | null;
  /** Die Abwicklung eines Blechteils (DXF, für den Laser) – ebenso. */
  dxf: File | null;
  /** Wohin die Artikelnummer nach der Freigabe geht (das Teil im Arbeitsstand). */
  link: { url: string; part: string };
};

const LINK = /\/documents\/([0-9a-f]{24})\/[wvm]\/[0-9a-f]{24}\/e\/([0-9a-f]{24})/;
const mm = (n: number) => String(Math.round(n * 10) / 10);

/**
 * ►►► **Aus Onshape übernehmen** (Etappe 3 von «3D statt Zeichnung»). ◄◄◄
 * Link des Part Studios einfügen → Version (neueste) und Teil wählen → Name, Hüllmass, Material
 * und der Link auf genau diese Version gehen in den Entwurf; das Gewicht nur angekreuzt (ohne
 * Material in Onshape gibt es keins), die STEP-Datei und bei einem Blechteil die Abwicklung (DXF) auf
 * Wunsch. Gelesen wird am Server (`services/onshape`); gespeichert wird hier nichts – nach der Freigabe
 * schreibt `article-detail` die Artikelnummer ans Teil.
 */
export function OnshapeImport({ onApply, onClose }: {
  onApply: (v: FromOnshape) => void; onClose: () => void;
}) {
  const [url, setUrl] = useState('');
  const [version, setVersion] = useState<string | null>(null);
  const [partId, setPartId] = useState<string | null>(null);
  const [weight, setWeight] = useState(false);
  const [step, setStep] = useState(true);
  const [flat, setFlat] = useState(true);
  const { busy, error, run } = useAction('Übernehmen fehlgeschlagen');
  const link = url.trim().match(LINK);

  const look = useQuery({
    queryKey: ['onshape', url.trim(), version],
    queryFn: ({ signal }) => api.onshapeLook(url.trim(), version, { signal }),
    enabled: !!link,
    staleTime: 60_000,
    meta: { what: 'Onshape' },
  });
  const data = look.data;
  const parts: Part[] = data?.parts ?? [];
  const part = parts.find((p) => p.id === partId) ?? (parts.length === 1 ? parts[0] : null);

  async function apply() {
    if (!data || !part || !link) return;
    await run(async () => {
      const at = { url: url.trim(), version: data.version, part: part.id };
      const file = step ? await api.onshapeStep(at, `${part.name}.step`) : null;
      // Die Abwicklung ist eine Kür: scheitert sie, kommt alles andere trotzdem (mit Meldung).
      const laser = flat && part.dxf
        ? await api.onshapeDxf(at, `${part.name}.dxf`).catch((e) => {
          notify(`Abwicklung (DXF) nicht übernommen – ${e instanceof Error ? e.message : 'Fehler'}`, Date.now(), { sticky: true });
          return null;
        })
        : null;
      onApply({
        name: part.name,
        // Abmessungen klein → gross (die Regel am Feld, `normalize_size`)
        size: [...part.size].sort((a, b) => a - b).map(mm).join('x'),
        material: part.material ?? '',
        cad_url: `https://cad.onshape.com/documents/${link[1]}/v/${data.version}/e/${link[2]}`,
        weight_kg: weight && part.mass_kg != null ? String(part.mass_kg) : null,
        step: file,
        dxf: laser,
        link: { url: url.trim(), part: part.id },
      });
      onClose();
    });
  }

  return (
    <Dialog icon={Box} title="Aus Onshape übernehmen" tone="var(--accent)" width={560} onClose={onClose}>
      <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <span style={MICRO_LABEL}>Link des Part Studios</span>
        <Input name="onshape_url" className={inputCls} value={url}
          onChange={(v) => { setUrl(v); setVersion(null); setPartId(null); }}
          placeholder="https://cad.onshape.com/documents/…/w/…/e/…" />
      </label>
      {url.trim() && !link && <ErrorText msg="Das ist kein Link auf ein Part Studio – die Adresse kopieren, während es in Onshape offen ist." />}
      {link && look.isLoading && <Quiet>liest Onshape …</Quiet>}
      {look.error && <ErrorText msg={look.error.message} />}
      {data && (
        <>
          <Quiet>{data.document}</Quiet>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span style={MICRO_LABEL}>Version (ändert sich nie mehr)</span>
            <Select name="onshape_version" className={inputCls} value={data.version}
              onChange={(v) => { setVersion(v); setPartId(null); }}>
              {data.versions.map((v) => (
                <option key={v.id} value={v.id}>{v.name}{v.at ? ` · ${when(v.at)}` : ''}</option>
              ))}
            </Select>
          </label>
          {parts.length === 0 && <ErrorText msg="In dieser Version gibt es kein Teil." />}
          {parts.length > 1 && (
            <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <span style={MICRO_LABEL}>Teil</span>
              <Select name="onshape_part" className={inputCls} value={partId ?? ''} onChange={setPartId}>
                <option value="" disabled>Teil wählen …</option>
                {parts.map((p) => <option key={p.id} value={p.id}>{p.name}{p.number ? ` · ${p.number}` : ''}</option>)}
              </Select>
            </label>
          )}
          {part && <PartFacts part={part} weight={weight} setWeight={setWeight} step={step} setStep={setStep}
            flat={flat} setFlat={setFlat} />}
        </>
      )}
      {error && <ErrorText msg={error} />}
      <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !part} onClick={apply}>
        {busy && (step || (flat && part?.dxf)) ? 'holt Dateien aus Onshape …' : 'Übernehmen'}
      </button>
    </Dialog>
  );
}

function PartFacts({ part, weight, setWeight, step, setStep, flat, setFlat }: {
  part: Part; weight: boolean; setWeight: (v: boolean) => void; step: boolean; setStep: (v: boolean) => void;
  flat: boolean; setFlat: (v: boolean) => void;
}) {
  const box = { display: 'flex', alignItems: 'center', gap: 8, fontSize: 13.5, color: 'var(--fg-1)' } as const;
  return (
    <>
      <Quiet>
        {[`Hüllmass ${part.size.map(mm).join(' × ')} mm`, part.material ? `Material ${part.material}` : 'ohne Material']
          .join(' · ')}
      </Quiet>
      {part.mass_kg != null ? (
        <label style={box}>
          <input type="checkbox" checked={weight} onChange={(e) => setWeight(e.target.checked)} />
          Gewicht {part.mass_kg} kg übernehmen (aus dem Material in Onshape – bitte prüfen)
        </label>
      ) : (
        <Quiet>Kein Gewicht: in Onshape ist kein Material gesetzt.</Quiet>
      )}
      <label style={box}>
        <input type="checkbox" checked={step} onChange={(e) => setStep(e.target.checked)} />
        3D-Modell (STEP) mit der Freigabe als Dokument ablegen
      </label>
      {part.dxf && (
        <label style={box}>
          <input type="checkbox" checked={flat} onChange={(e) => setFlat(e.target.checked)} />
          Abwicklung (DXF, Blechteil) mit der Freigabe als Dokument ablegen
        </label>
      )}
      <Quiet>Nach der Freigabe schreibt das ERP die Artikelnummer ans Teil in Onshape («Part number»).</Quiet>
    </>
  );
}

function Quiet({ children }: { children: React.ReactNode }) {
  return <span style={{ font: '400 12.5px var(--font-body)', color: 'var(--fg-3)' }}>{children}</span>;
}
