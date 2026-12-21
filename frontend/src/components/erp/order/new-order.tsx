'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { Card, DETAIL_PANE, DetailBody, DetailHeader, HeaderAction } from '@/components/erp/detail-frame';
import { Label } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { DayField, Field } from '@/components/form/field';
import type { Order } from '@/types';

/** Ein Datensatz zur Wahl – die Form, die `ObjectSelect` kennt. */
interface Choice { object_id: number; name: string; nr?: string }

/** **Nur Vorlagen mit Fassung** – nach einer ohne kann kein Auftrag laufen (R24). Gemeint ist die
 *  jüngste Fassung, nach der der Auftrag laufen wird: «100000202-2 Rechnung Test 1» – ihre Nummer
 *  mit Strich (`version_nr`, R4) und ihr Name (der Name gehört zur Fassung). */
const findTemplates = (q: string): Promise<Choice[]> => api.templates(q).then((rows) => rows
  .filter((t) => t.versions.length > 0)
  .map((t) => {
    const last = t.versions[t.versions.length - 1];
    return { object_id: t.object_id, name: last.name, nr: last.version_nr };
  }));

const findPeople = (q: string): Promise<Choice[]> => api.searchPeople(q)
  .then((rows) => rows.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));

const idOf = (raw: string | undefined): number | null => (Number(raw) > 0 ? Number(raw) : null);

/**
 * ►►► **Einen Auftrag anlegen – Anlegen ist Freigeben** (Zielbild 5.2, R24). ◄◄◄ Bis «Anlegen»
 * lebt der Entwurf im Browser: Vorlage (nur mit Fassung, es gilt die jüngste), Person, Titel,
 * fertig bis. Die Gesellschaft ist die der handelnden Person; alles Weitere am Datensatz.
 * `initial` füllt aus einem Vorschlag vor («Entwurf öffnen»).
 */
export function NewOrder({ initial, onSaved, onBack }: {
  onSaved: (o: Order) => void; onBack: () => void;
  initial?: Record<string, string> | null;
}) {
  const [template, setTemplate] = useState<number | null>(idOf(initial?.template));
  const [party, setParty] = useState<number | null>(idOf(initial?.party));
  const [title, setTitle] = useState(initial?.title ?? '');
  const [due, setDue] = useState(initial?.due ?? '');
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const missing = [!template && 'Vorlage', !party && 'Person'].filter(Boolean) as string[];
  const create = () => run(async () => {
    if (!template || !party) return;
    onSaved(await api.createOrder({ template, party, title: title.trim() || null, due: due || null }));
  });
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="order" title={title.trim() || null} placeholder="Neuer Auftrag"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        onBack={onBack}
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />} />
      <div style={DETAIL_PANE}>
        <DetailBody>
          {error && <ErrorText msg={error} />}
          <Card title="Auftrag">
            <div className="kt-grid2">
              <div>
                <Label missing={!template}>Vorlage</Label>
                <ObjectSelect<Choice> value={template} find={findTemplates} required
                  placeholder="Vorlage – Nummer oder Name" onChange={(id) => setTemplate(id)} />
              </div>
              <div>
                <Label missing={!party}>Für</Label>
                <ObjectSelect<Choice> value={party} find={findPeople} kind="user" scanLabel="Person" required
                  placeholder="Person – Nummer oder Name" onChange={(id) => setParty(id)} />
              </div>
              <Field name="title" label="Titel" value={title} onChange={setTitle} maxLength={200}
                placeholder="Kran Halle 2 prüfen" />
              <DayField name="due" label="Fertig bis" value={due} onChange={setDue} />
            </div>
          </Card>
        </DetailBody>
      </div>
    </div>
  );
}
