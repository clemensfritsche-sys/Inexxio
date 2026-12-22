'use client';

import { useMemo } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { templateStatus } from '@/lib/record-status';
import { useAutosaveValue } from '@/lib/use-autosave';
import { formatWhen } from '@/lib/when';
import { WORDS, SEP, joined } from '@/lib/words';
import { Card, DetailBody, DetailHeader, RecordPane, TodoAt } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { StatusBadge } from '@/components/erp/fields';
import { ActionButton } from '@/components/erp/ui/action';
import { useAction } from '@/lib/use-action';
import { CHECK_WORDS, lookup } from '@/lib/vocab';
import { TONE } from '@/lib/status-tone';
import { ShieldCheck } from 'lucide-react';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { TemplateFlow } from './template-flow';
import { contentOf, dirtyOf, formOf, type TemplateForm } from '@/lib/template-draft';
import { useVersionDraft } from '@/lib/use-version-draft';
import { DraftBadge } from '@/components/erp/version-draft-note';
import type { Template, TemplateVersion } from '@/types';

/**
 * ►►► **Eine Vorlage** – so machen wir es immer (Zielbild 5.1, Neubau E2). ◄◄◄ Der Datensatz ist
 * eine Query; die Seite füllt sich einmal (der Name speichert selbst). `initial` ist die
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

/** Die Seite: Kopf (Name, Nummer, jüngste Fassung), Ablauf (mit dem Namen), Fassungen, Verlauf. */
function TemplatePage({ template, onBack }: { template: Template; onBack: () => void }) {
  const qc = useQueryClient();
  const id = template.object_id;
  const put = (t: Template) => qc.setQueryData(qk.template(id), t);
  // ►► **Der Name gehört zur Fassung**: vor der ersten Fassung speichert er selbst; danach ändert ihn nur
  // die nächste Fassung (`rename_problem`). ◄◄
  const free = !template.rename_problem;
  const count = template.versions.length;
  // Der Entwurf der nächsten Fassung (`lib/template-draft`): gilt erst mit ihr und bleibt bis dahin im Browser.
  const draft = useVersionDraft<TemplateForm>(id, count, {
    fresh: () => formOf(template),
    read: (d) => formOf({ name: free ? template.name : d.name, draft: d.content }),
    write: (f) => (dirtyOf(template, free ? { ...f, name: template.name } : f)
      ? { name: f.name, content: contentOf(template, f) } : null),
  });
  const { form, setForm } = draft;
  const name = useMemo(() => ({ name: form.name }), [form.name]);
  const { status, errorMsg } = useAutosaveValue(name, async (v) => {
    // Ein leerer Name geht nicht hinaus – das Feld sagt «fehlt».
    if (!free || !v.name.trim() || v.name.trim() === template.name) return;
    put(await api.updateTemplate(id, { name: v.name.trim() }));
  });
  const valid = template.versions.find((v) => v.state === 'valid');
  const waiting = template.versions.find((v) => v.state === 'waiting');
  const shown = free ? form.name.trim() : template.name;
  const released = (t: Template) => { put(t); draft.reset(formOf(t), t.versions.length); };
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="template" title={shown || null} placeholder="Ohne Name"
        objectId={id} onBack={onBack} status={templateStatus(template) ?? undefined}
        right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
        actions={(valid || waiting) && (
          <span className="ix-tnum" style={{ fontSize: 13, color: 'var(--fg-3)' }}
            data-tip={valid ? `Nach ihr laufen neue Aufträge; aussen heisst sie «${valid.version_nr}».` : undefined}
            data-tip-pos="bottom">
            {joined([valid ? `${WORDS.version} ${valid.n}` : null, waiting ? `${WORDS.version} ${waiting.n} wartet` : null])}
          </span>
        )} />
      <RecordPane>
        <DetailBody>
          <Card title="Ablauf" jump info="Name, Start, Verrechnung und Schritte – gilt erst mit der nächsten Fassung."
            right={draft.dirty && <DraftBadge base={draft.base} latest={count} />}>
            <TemplateFlow template={template} form={form} setForm={setForm} draft={draft} onReleased={released}
              onName={free ? <Field name="name" label="Name" required value={form.name} maxLength={200}
                onChange={(n) => setForm({ ...form, name: n })} /> : undefined} />
          </Card>
          <Card title={`${WORDS.version}en`} jump>
            <TodoAt part="fassungen" objectId={id}><Versions objectId={id} versions={template.versions} /></TodoAt>
          </Card>
          <HistoryCard objectId={id} />
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/** Der Zustand einer Fassung (T9): gilt · abgelöst · wartet auf Bestätigung · nie gültig; «Bestätigen» als zweite
 *  Person – nie, wer freigab; sonst der Satz des Servers. */
function VersionState({ objectId, v }: { objectId: number; v: TemplateVersion }) {
  const act = useAction('Nicht bestätigt.');
  const word = lookup(CHECK_WORDS.version, v.state);
  const tone = v.state === 'valid' ? TONE.done : v.state === 'waiting' ? TONE.pending : TONE.closed;
  return (
    <span style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', fontSize: 12, color: 'var(--fg-3)' }}>
      {word && <StatusBadge cfg={{ label: word, ...tone }} />}
      {v.confirmed_by && <span>bestätigt von {v.confirmed_by.name}</span>}
      {v.state === 'waiting' && (v.may_confirm
        ? <ActionButton icon={ShieldCheck} label="Bestätigen" tone="primary" disabled={act.busy}
            onClick={() => void act.run(() => api.confirmTemplateVersion(objectId, v.n))} />
        : v.confirm_problem && <span data-tip={v.confirm_problem}>wartet auf die zweite Person</span>)}
      {act.error && <ErrorText msg={act.error} />}
    </span>
  );
}

/** **Die Fassungen** – die jüngste zuoberst: «Fassung n» (an der Vorlage nur die Zahl), ihr Name, Grund, wer, wann. Eingefroren (R19). */
function Versions({ objectId, versions }: { objectId: number; versions: TemplateVersion[] }) {
  if (!versions.length) return <Quiet>Noch keine {WORDS.version} – erst mit ihr kann ein Auftrag nach dieser Vorlage laufen.</Quiet>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {[...versions].reverse().map((v) => {
        const w = formatWhen(v.released_at);
        return (
          <div key={v.n} style={{ display: 'flex', alignItems: 'baseline', flexWrap: 'wrap', gap: '4px 12px', padding: '10px 0',
            borderBottom: '1px solid var(--border-1)', minWidth: 0 }}>
            <span className="ix-tnum" style={{ flex: 'none', fontWeight: 600, fontSize: 13, color: 'var(--fg-1)' }}>
              {WORDS.version} {v.n}
            </span>
            <span style={{ flex: '1 1 220px', minWidth: 0, fontSize: 13, color: 'var(--fg-2)', overflowWrap: 'anywhere' }}>
              <span style={{ color: 'var(--fg-1)' }}>{v.name}</span>{SEP}{v.reason}
            </span>
            <span style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }}>{v.released_by?.name}</span>
            <span className="ix-tnum" style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }} data-tip={w.title}>{w.text}</span>
            <VersionState objectId={objectId} v={v} />
          </div>
        );
      })}
    </div>
  );
}
