'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { templateStatus } from '@/lib/record-status';
import { useAutosaveValue } from '@/lib/use-autosave';
import { formatWhen } from '@/lib/when';
import { WORDS } from '@/lib/words';
import { Card, DetailBody, DetailHeader, RecordPane } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { Quiet } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { TemplateFlow } from './template-flow';
import type { Template, TemplateVersion } from '@/types';

/**
 * ►►► **Eine Vorlage** – so machen wir es immer (Zielbild 5.1, Neubau E2). ◄◄◄ Der Datensatz ist
 * eine Query; die Seite füllt sich einmal (Name und Sparte speichern selbst). `initial` ist die
 * Zeile des Feeds – dieselbe Form wie die Antwort.
 */
export function TemplateDetail({ objectId, initial, onBack }: {
  objectId: number; initial?: Template | null; onBack: () => void;
}) {
  const query = useQuery({
    queryKey: qk.template(objectId),
    queryFn: ({ signal }) => api.template(objectId, { signal }),
    initialData: initial ?? undefined,
    meta: { what: 'Vorlage' },
  });
  if (!query.data) {
    return query.error
      ? <div className="flex-1 flex items-center justify-center text-sm" style={{ color: 'var(--danger)' }}>{query.error.message}</div>
      : <DetailSkeleton />;
  }
  return <TemplatePage key={objectId} template={query.data} onBack={onBack} />;
}

/** Die Seite: Kopf (Name, Nummer, jüngste Fassung), Ablauf, Fassungen, Stammdaten, Verlauf. */
function TemplatePage({ template, onBack }: { template: Template; onBack: () => void }) {
  const qc = useQueryClient();
  const id = template.object_id;
  const put = (t: Template) => qc.setQueryData(qk.template(id), t);
  const [form, setForm] = useState({ name: template.name, branch: template.branch ?? '' });
  const { status, errorMsg } = useAutosaveValue(form, async (v) => {
    // Ein leerer Name geht nicht hinaus – das Feld sagt «fehlt».
    if (!v.name.trim()) return;
    put(await api.updateTemplate(id, { name: v.name.trim(), branch: v.branch.trim() || null }));
  });
  const latest = template.versions.at(-1);
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="template" title={form.name.trim() || null} placeholder="Ohne Name"
        objectId={id} onBack={onBack} status={templateStatus(template) ?? undefined}
        right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
        actions={latest && (
          <span className="ix-tnum" style={{ fontSize: 13, color: 'var(--fg-3)' }}
            data-tip={`Die jüngste ${WORDS.version} – nach ihr laufen neue Aufträge.`} data-tip-pos="bottom">
            {WORDS.version} {latest.version_nr}
          </span>
        )} />
      <RecordPane>
        <DetailBody>
          <Card title="Ablauf" jump info="Start · Schritte · Schluss – ändert sich nur über eine neue Fassung.">
            <TemplateFlow template={template} onReleased={put} />
          </Card>
          <Card title={`${WORDS.version}en`} jump>
            <Versions versions={template.versions} />
          </Card>
          <Card title="Stammdaten" jump>
            <div className="kt-grid2">
              <Field name="name" label="Name" required value={form.name} maxLength={200}
                onChange={(name) => setForm((f) => ({ ...f, name }))} />
              <Field name="branch" label="Sparte" value={form.branch} maxLength={80} placeholder="Service"
                info="Der Auftrag übernimmt sie für die Buchhaltung."
                onChange={(branch) => setForm((f) => ({ ...f, branch }))} />
            </div>
          </Card>
          <HistoryCard objectId={id} />
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/** **Die Fassungen** – die jüngste zuoberst: Nummer, Grund, wer, wann. Eingefroren (R19). */
function Versions({ versions }: { versions: TemplateVersion[] }) {
  if (!versions.length) return <Quiet>Noch keine {WORDS.version} – erst mit ihr kann ein Auftrag nach dieser Vorlage laufen.</Quiet>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {[...versions].reverse().map((v) => {
        const w = formatWhen(v.released_at);
        return (
          <div key={v.n} style={{ display: 'flex', alignItems: 'baseline', gap: 12, padding: '10px 0',
            borderBottom: '1px solid var(--border-1)', minWidth: 0 }}>
            <span className="ix-tnum" style={{ flex: 'none', fontWeight: 600, fontSize: 13, color: 'var(--fg-1)' }}>
              {v.version_nr}
            </span>
            <span style={{ flex: 1, minWidth: 0, fontSize: 13, color: 'var(--fg-2)', overflowWrap: 'anywhere' }}>{v.reason}</span>
            <span style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }}>{v.released_by?.name}</span>
            <span className="ix-tnum" style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }} data-tip={w.title}>{w.text}</span>
          </div>
        );
      })}
    </div>
  );
}
