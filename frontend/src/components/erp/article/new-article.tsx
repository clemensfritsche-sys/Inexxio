'use client';

import { useState } from 'react';
import { PencilRuler } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { Card, DetailBody, DetailHeader, HeaderAction, TileRow, TILES_PANE } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { leftOver, type Proposal } from '@/lib/proposal';
import { Field } from '@/components/form/field';
import { ArticleStart } from './article-overview';
import type { Article } from '@/types';

/**
 * ►►► **Einen Artikel anlegen – dieselbe Seite wie danach** (E8). ◄◄◄ Pflicht ist nur der Name; angelegt wird er
 * ohne Fassung – Rückverfolgung, Sicherheit, Reifegrad und die erste Fassung kommen an seinem Datensatz.
 * `initial` füllt aus einem Vorschlag vor («Entwurf öffnen»).
 */
export function NewArticle({ initial, proposal, onSaved }: {
  onSaved: (a: Article) => void;
  initial?: Record<string, string> | null;
  proposal?: Proposal | null;
}) {
  const [name, setName] = useState(initial?.name ?? '');
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const create = () => run(async () => onSaved(await api.createArticle({ name: name.trim() })));
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="article" title={name.trim() || null} placeholder="Neuer Artikel"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        actions={<HeaderAction label="Anlegen" disabled={busy || !name.trim()}
          hint={name.trim() ? undefined : 'Es fehlt: Name.'} onClick={() => void create()} />} />
      <div style={TILES_PANE}>
        <DetailBody tiles>
          {error && <ErrorText msg={error} />}
          <ProposalLeft items={leftOver(proposal, ['name'])} missing={name.trim() ? [] : ['Name']} />
          <TileRow cols="7-5">
            <Card title="Inhalt" icon={PencilRuler}>
              <Field name="name" label="Name" required value={name} onChange={setName} maxLength={200}
                placeholder="Konsole Heckkran" autoFocus />
            </Card>
            <ArticleStart name={name} />
          </TileRow>
        </DetailBody>
      </div>
    </div>
  );
}
