'use client';

import { useCallback } from 'react';
import { FileText, Plus, Trash2, Wrench } from 'lucide-react';
import { api } from '@/lib/api';
import { formatObjectId } from '@/lib/utils';
import { MODULE_EQUIPS, MODULE_GUIDES, STEP_LIMITS } from '@/lib/vocab';
import type { ModuleDraft, RefDraft } from '@/lib/modules';
import type { DiagramStep } from '@/lib/process-graph';
import type { ArticleOption } from '@/types';
import { Label, inputCls } from '@/components/erp/controls';
import { InfoHint } from '@/components/erp/hints';
import { Input } from '@/components/form/field';
import { ObjectSelect } from '@/components/erp/object-select';
import { ObjId } from '@/components/erp/obj-id';

/**
 * ►►► **Der Arbeitsschritt – Anleitung, Unterlagen, Hilfsmittel** (Testlauf B4/B23/B50). ◄◄◄
 *
 * Wo es sie gibt, sagt der Server (`MODULE_GUIDES` · `MODULE_EQUIPS`, generiert aus
 * `Module.guides` · `equips`): die Anleitung nur beim Verbrauch (bei der Datenerfassung SIND die
 * Erfassungspunkte die Anleitung), Unterlagen und Hilfsmittel bei Verbrauch und Datenerfassung.
 * Der erste Punkt der Anleitung ist der Name des Schritts.
 */

const has = (list: readonly string[], key: string) => list.includes(key);

/** Ein Dokument zum Wählen – «Art · Name», wie überall. */
const findDocuments = (q: string): Promise<RefDraft[]> =>
  api.getDocuments(q, 20).then((rows) => rows.map((d) => ({ object_id: d.object_id, name: `${d.art} · ${d.name}` })));

/** **Im Editor** – dieselben Felder am Artikel wie im Auftrag; eingefroren gesperrt. */
export function StepFrameFields({ module: m, onChange }: {
  module: ModuleDraft; onChange: (next: Partial<ModuleDraft>) => void;
}) {
  const findArticles = useCallback(
    (q: string) => api.getArticleOptions({ search: q, limit: 20 }), []);
  return (
    <>
      {has(MODULE_GUIDES, m.moduleType) && <GuideFields guide={m.guide} onChange={(guide) => onChange({ guide })} />}
      {has(MODULE_EQUIPS, m.moduleType) && (
        <>
          <RefFields label="Unterlagen" hint="Dokumente zum Schritt – Gravurdatei, 3D-Modell, Foto «so soll es aussehen». Sie hängen danach am Datensatz und lassen sich dort nicht ablösen."
            add="Unterlage" rows={m.documents} find={findDocuments}
            onChange={(documents) => onChange({ documents })} />
          <RefFields label="Hilfsmittel" hint="Werkzeug, Maschine, Lehre – ein Artikel. Der Schritt zeigt, wo seine Instanzen liegen; verbraucht oder reserviert wird nichts."
            add="Hilfsmittel" rows={m.aids} kind="article"
            find={(q) => findArticles(q).then((rows: ArticleOption[]) => rows.map((a) => ({ object_id: a.object_id, name: a.name })))}
            onChange={(aids) => onChange({ aids })} />
        </>
      )}
    </>
  );
}

/** Die Anleitung: je Punkt eine Zeile, kein Fliesstext. */
function GuideFields({ guide, onChange }: { guide: string[]; onChange: (g: string[]) => void }) {
  const rows = guide.length ? guide : [''];
  const set = (i: number, v: string) => onChange(rows.map((p, j) => (j === i ? v : p)));
  return (
    <div className="flex flex-col gap-1.5">
      <span className="inline-flex items-center gap-1.5">
        <Label>Anleitung</Label>
        <InfoHint text="Schritt für Schritt, je Punkt ein kurzer Satz. Der erste Punkt ist der Name des Schritts. Längeres gehört in eine Unterlage." />
      </span>
      {rows.map((p, i) => (
        <div key={i} className="flex items-center gap-2" style={{ minWidth: 0 }}>
          <span className="ix-tnum flex-none" style={{ width: 18, textAlign: 'right', font: '600 12px var(--font-body)', color: 'var(--fg-4)' }}>{i + 1}.</span>
          <Input name={`guide.${i}`} className={inputCls} value={p} maxLength={STEP_LIMITS.point}
            aria-label={`Punkt ${i + 1}`} placeholder={i === 0 ? 'Was ist zu tun? (Name des Schritts)' : 'Nächster Punkt'}
            onChange={(v) => set(i, v)} />
          {rows.length > 1 && <Remove label="Punkt entfernen" onClick={() => onChange(rows.filter((_, j) => j !== i))} />}
        </div>
      ))}
      {rows.length < STEP_LIMITS.guide && (
        <AddButton label="Punkt" onClick={() => onChange([...rows, ''])} />
      )}
    </div>
  );
}

/** Eine Liste von Verweisen – je Zeile Nummer und Name, dazu ein Feld für den nächsten. */
function RefFields({ label, hint, add, rows, find, kind, onChange }: {
  label: string; hint: string; add: string; rows: RefDraft[];
  find: (q: string) => Promise<RefDraft[]>; kind?: 'article';
  onChange: (rows: RefDraft[]) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="inline-flex items-center gap-1.5"><Label>{label}</Label><InfoHint text={hint} /></span>
      {rows.map((r, i) => (
        <div key={r.object_id} className="flex items-center gap-2" style={{ minWidth: 0 }}>
          <div className="flex-1" style={{ minWidth: 0 }}>
            <ObjectSelect<RefDraft> value={r.object_id} selected={r.name ? r : null} find={find}
              kind={kind} scanLabel={label}
              onChange={(nr, opt) => onChange(nr === null
                ? rows.filter((_, j) => j !== i)
                : rows.map((x, j) => (j === i ? { object_id: nr, name: opt?.name ?? '' } : x)))} />
          </div>
          <Remove label={`${add} entfernen`} onClick={() => onChange(rows.filter((_, j) => j !== i))} />
        </div>
      ))}
      {rows.length < STEP_LIMITS.refs && (
        <ObjectSelect<RefDraft> value={null} find={find} kind={kind} scanLabel={label}
          placeholder={`${add} – Nummer oder Name`}
          onChange={(nr, opt) => {
            if (nr !== null && !rows.some((r) => r.object_id === nr)) {
              onChange([...rows, { object_id: nr, name: opt?.name ?? '' }]);
            }
          }} />
      )}
    </div>
  );
}

function Remove({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} data-tip={label} onClick={onClick}
      className="flex items-center justify-center rounded flex-none"
      style={{ width: 26, height: 26, color: 'var(--danger)' }}>
      <Trash2 size={14} />
    </button>
  );
}

function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick}
      className="self-start inline-flex items-center gap-1 text-xs px-2 py-1 rounded-ds-md"
      style={{ border: '1px dashed var(--border-2)', color: 'var(--fg-3)' }}>
      <Plus size={12} /> {label}
    </button>
  );
}

/**
 * ►►► **Am Schritt, wenn er läuft** – Anleitung als nummerierte Liste, Unterlagen und
 * Hilfsmittel mit Nummer (ein Klick öffnet sie), beim Hilfsmittel der Ort seiner Instanzen. ◄◄◄
 * Ohne etwas davon steht nichts da.
 */
export function StepFrame({ step }: { step: DiagramStep }) {
  const guide = step.guide ?? [];
  const documents = step.documents ?? [];
  const aids = step.aids ?? [];
  if (!guide.length && !documents.length && !aids.length) return null;
  return (
    <div className="flex flex-col gap-3">
      {guide.length > 0 && (
        <ol className="flex flex-col gap-1" style={{ margin: 0, padding: 0, listStyle: 'none' }}>
          {guide.map((p, i) => (
            <li key={i} className="flex gap-2" style={{ font: '400 14px/1.45 var(--font-body)', color: 'var(--fg-1)' }}>
              <span className="ix-tnum flex-none" style={{ width: 18, textAlign: 'right', fontWeight: 600, color: 'var(--fg-4)' }}>{i + 1}.</span>
              <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>{p}</span>
            </li>
          ))}
        </ol>
      )}
      {documents.length > 0 && (
        <FrameList label="Unterlagen">
          {documents.map((d) => (
            <FrameRow key={d.object_id} icon={<FileText size={14} />} objectId={d.object_id} name={d.name} />
          ))}
        </FrameList>
      )}
      {aids.length > 0 && (
        <FrameList label="Hilfsmittel">
          {aids.map((a) => (
            <FrameRow key={a.article_object_id} icon={<Wrench size={14} />} objectId={a.article_object_id} name={a.name}
              where={a.instances?.length
                ? a.instances.map((i) => `${formatObjectId(i.object_id)}${i.place ? ` · ${i.place.label}` : ''}`).join('  ·  ')
                : 'keine Instanz vorhanden'} />
          ))}
        </FrameList>
      )}
    </div>
  );
}

function FrameList({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <Label>{label}</Label>
      {children}
    </div>
  );
}

function FrameRow({ icon, objectId, name, where }: {
  icon: React.ReactNode; objectId: number; name: string; where?: string;
}) {
  return (
    <div className="flex items-start gap-2" style={{ minWidth: 0, font: '400 13.5px/1.4 var(--font-body)' }}>
      <span className="flex-none" style={{ color: 'var(--fg-4)', marginTop: 2 }}>{icon}</span>
      <span className="flex flex-col" style={{ minWidth: 0 }}>
        <span className="flex items-baseline gap-2" style={{ minWidth: 0 }}>
          <ObjId value={objectId} />
          <span style={{ color: 'var(--fg-1)', overflowWrap: 'anywhere' }}>{name}</span>
        </span>
        {where && <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>{where}</span>}
      </span>
    </div>
  );
}
