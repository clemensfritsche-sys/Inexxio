'use client';

import { useState } from 'react';
import { Workflow } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { Card, DetailBody, DetailHeader, HeaderAction, TileRow, TILES_PANE } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { leftOver, type Proposal } from '@/lib/proposal';
import { Field } from '@/components/form/field';
import { TemplateStart } from './template-overview';
import type { Template } from '@/types';

/**
 * ►►► **Eine Vorlage anlegen – dieselbe Seite wie danach** (Grundlage, daneben, was noch fehlt). ◄◄◄ Pflicht ist nur
 * der Name; angelegt wird sie ohne Fassung – Start, Schluss und die erste Fassung kommen an ihrem
 * Datensatz. `initial` füllt aus einem Vorschlag vor («Entwurf öffnen»).
 */
export function NewTemplate({ initial, proposal, onSaved }: {
  onSaved: (t: Template) => void;
  initial?: Record<string, string> | null;
  proposal?: Proposal | null;
}) {
  const [name, setName] = useState(initial?.name ?? '');
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const create = () => run(async () => onSaved(await api.createTemplate({
    name: name.trim(),
  })));
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="template" title={name.trim() || null} placeholder="Neue Vorlage"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        actions={<HeaderAction label="Anlegen" disabled={busy || !name.trim()}
          hint={name.trim() ? undefined : 'Es fehlt: Name.'} onClick={() => void create()} />} />
      <div style={TILES_PANE}>
        <DetailBody tiles>
          {error && <ErrorText msg={error} />}
          <ProposalLeft items={leftOver(proposal, ['name'])} missing={name.trim() ? [] : ['Name']} />
          <TileRow cols="7-5">
            <Card title="Grundlage" icon={Workflow}>
              <Field name="name" label="Name" required value={name} onChange={setName} maxLength={200}
                placeholder="Service Regie" autoFocus />
            </Card>
            <TemplateStart name={name} />
          </TileRow>
        </DetailBody>
      </div>
    </div>
  );
}
