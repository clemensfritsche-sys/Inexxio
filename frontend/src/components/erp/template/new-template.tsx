'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { Card, DETAIL_PANE, DetailBody, DetailHeader, HeaderAction } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import type { Template } from '@/types';

/**
 * ►►► **Eine Vorlage anlegen – dieselbe Seite wie danach** (Stammdaten). ◄◄◄ Pflicht ist nur
 * der Name; angelegt wird sie ohne Fassung – Start, Schluss und die erste Fassung kommen an ihrem
 * Datensatz. `initial` füllt aus einem Vorschlag vor («Entwurf öffnen»).
 */
export function NewTemplate({ initial, onSaved, onBack }: {
  onSaved: (t: Template) => void; onBack: () => void;
  initial?: Record<string, string> | null;
}) {
  const [name, setName] = useState(initial?.name ?? '');
  const [branch, setBranch] = useState(initial?.branch ?? '');
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const create = () => run(async () => onSaved(await api.createTemplate({
    name: name.trim(), branch: branch.trim() || null,
  })));
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="template" title={name.trim() || null} placeholder="Neue Vorlage"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        onBack={onBack}
        actions={<HeaderAction label="Anlegen" disabled={busy || !name.trim()}
          hint={name.trim() ? undefined : 'Es fehlt: Name.'} onClick={() => void create()} />} />
      <div style={DETAIL_PANE}>
        <DetailBody>
          {error && <ErrorText msg={error} />}
          <Card title="Stammdaten">
            <div className="kt-grid2">
              <Field name="name" label="Name" required value={name} onChange={setName} maxLength={200}
                placeholder="Service Regie" autoFocus />
              <Field name="branch" label="Sparte" value={branch} onChange={setBranch} maxLength={80}
                placeholder="Service" info="Der Auftrag übernimmt sie für die Buchhaltung." />
            </div>
          </Card>
        </DetailBody>
      </div>
    </div>
  );
}
