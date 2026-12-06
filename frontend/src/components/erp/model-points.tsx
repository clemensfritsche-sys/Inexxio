'use client';

import { useState } from 'react';
import { Box } from 'lucide-react';
import type { ModuleDraft, PointDraft, RefDraft } from '@/lib/modules';
import { NEEDS_TARGET } from '@/lib/modules';
import { generalTolerance } from '@/lib/model';
import { formatQuantityNumber } from '@/lib/utils';
import { tell } from '@/lib/notice';
import type { ModelDim } from '@/types';
import { Dialog } from '@/components/erp/controls';
import { ModelView } from '@/components/erp/model-view';

/**
 * ►►► **Masse aus dem 3D-Modell wählen** (Etappe 2 von «3D statt Zeichnung»). ◄◄◄
 *
 * Nur, was man anklickt, wird ein Prüfpunkt (Soll-Ist mit Bezug aufs Mass, `model`); ein
 * zweiter Klick nimmt ihn wieder weg. Toleranz aus dem Modell, sonst ISO 2768-m. Das Modell muss
 * eine **Unterlage des Schritts** sein – so hängt es mit Schloss am Datensatz (der Server prüft
 * es, `workstep._model_problems`). Wann und wie oft geprüft wird, sagen der Ort des Schritts im
 * Prozess und die Stichprobe – nicht das Mass.
 */
export function ModelPointsButton({ module: m, onChange }: {
  module: ModuleDraft; onChange: (next: Partial<ModuleDraft>) => void;
}) {
  const [open, setOpen] = useState(false);
  if (!m.documents.length) return null;
  return (
    <>
      <button type="button" className="ix-palette ix-palette-sm ix-tuck" aria-label="Masse aus dem 3D-Modell"
        onClick={() => setOpen(true)}>
        <Box size={14} />
        <span className="ix-tuck-name">Masse aus dem 3D-Modell</span>
      </button>
      {open && <Picker module={m} onChange={onChange} onClose={() => setOpen(false)} />}
    </>
  );
}

function Picker({ module: m, onChange, onClose }: {
  module: ModuleDraft; onChange: (next: Partial<ModuleDraft>) => void; onClose: () => void;
}) {
  const [doc, setDoc] = useState<RefDraft>(m.documents[0]);
  const picked = m.points.filter((p) => p.model?.document === doc.object_id).map((p) => p.model!.dim);
  const toggle = (d: ModelDim) => {
    if (picked.includes(d.id)) {
      onChange({ points: m.points.filter((p) => !(p.model?.document === doc.object_id && p.model.dim === d.id)) });
      return;
    }
    if (d.value == null) { tell('Dieses Mass hat im Modell keinen Wert.'); return; }
    onChange({ points: [...m.points, pointOf(d, doc.object_id)] });
  };
  return (
    <Dialog icon={Box} title="Masse aus dem 3D-Modell" tone="var(--fg-2)" width={720} onClose={onClose}>
      <div className="flex flex-col gap-3" style={{ padding: 16 }}>
        <p style={{ margin: 0, font: '400 13px/1.45 var(--font-body)', color: 'var(--fg-3)' }}>
          Ein Klick auf ein Mass macht es zum Prüfpunkt, ein zweiter nimmt es weg. Ohne Toleranz im
          Modell gilt ISO 2768-m.
        </p>
        {m.documents.length > 1 && (
          <div className="flex flex-wrap gap-1.5">
            {m.documents.map((d) => (
              <button key={d.object_id} type="button" onClick={() => setDoc(d)}
                className="rounded-ds-md px-2 py-1"
                style={{ font: '500 12.5px var(--font-body)', border: '1px solid',
                  borderColor: d.object_id === doc.object_id ? 'var(--accent)' : 'var(--border-1)',
                  color: d.object_id === doc.object_id ? 'var(--accent)' : 'var(--fg-2)' }}>
                {d.name || d.object_id}
              </button>
            ))}
          </div>
        )}
        <ModelView key={doc.object_id} objectId={doc.object_id} picked={picked} onPick={toggle} />
      </div>
    </Dialog>
  );
}

/** Ein Mass als Prüfpunkt: «Achsabstand 90», Soll, Toleranz aus dem Modell oder ISO 2768-m. */
export function pointOf(d: ModelDim, document: number): PointDraft {
  const value = d.value ?? 0;
  const sign = d.kind === 'Durchmesser' ? 'Ø' : d.kind === 'Radius' ? 'R' : '';
  const up = d.hi ?? (d.lo != null ? -d.lo : generalTolerance(value));
  const down = d.lo != null ? -d.lo : up;
  return {
    label: `${d.kind} ${sign}${formatQuantityNumber(value, 3)}`,
    type: NEEDS_TARGET,
    target: String(value),
    tolerance: String(up),
    below: down !== up ? String(down) : '',
    unit: 'mm',
    model: { document, dim: d.id },
  };
}
