'use client';

import { useState, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, CircleAlert, CircleCheck, Copy, FilePlus2, PenLine, Sparkles, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { CONFORMITY_EXCLUDED, CONFORMITY_WORDS, lookup } from '@/lib/vocab';
import { formatObjectId } from '@/lib/utils';
import { loadMachineDraft, saveMachineDraft } from '@/lib/machine-draft';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { joined } from '@/lib/words';
import { formatWhen } from '@/lib/when';
import { Card } from '@/components/erp/detail-frame';
import { Label, Segmented } from '@/components/erp/controls';
import { DraftSheet, type DraftSeed } from '@/components/erp/document-draft';
import { findDocuments } from '@/components/erp/document-field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { StatusBadge } from '@/components/erp/fields';
import { ActionButton, ACT_H, Steady as InRow } from '@/components/erp/ui/action';
import { Field, SelectField } from '@/components/form/field';
import type { PieceConformity } from '@/types';
import { findPiece } from './piece-ui';

type Point = PieceConformity['points'][number];
type Case = NonNullable<PieceConformity['case']>;
type Data = NonNullable<PieceConformity['data']>;
type Entry = Point['entry'];
/** Was gerade offen ist: Einordnung, Angaben, Übernehmen oder ein Punkt. */
type Open = 'case' | 'data' | 'take' | `p:${string}` | null;

const BOX = { display: 'flex', flexDirection: 'column', gap: 12, padding: 12, border: '1px solid var(--border-1)', borderRadius: 8 } as const;
const LINE = { display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13 } as const;
const STATE: Record<PieceConformity['state'], StatusCfg | null> = {
  none: null,
  waiting: { label: 'Erklärung wartet auf Unterschrift', ...TONE.pending },
  signed: { label: 'Erklärung unterschrieben', ...TONE.done },
  declined: { label: 'Erklärung abgelehnt', ...TONE.danger },
  outdated: { label: 'Mappe geändert, Erklärung neu erstellen', ...TONE.danger },
};
/** Die Knöpfe einer Zeile – nebeneinander, so breit wie ihr Wort. */
function Steady({ children }: { children: ReactNode }) {
  return <InRow><span style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>{children}</span></InRow>;
}

const amount = (v: string): string | null => v.trim() || null;
const lines = (v: string): string[] => v.split('\n').map((x) => x.trim()).filter(Boolean);

/** Der Satz des Servers an seinem Feld (`norms.0` steht am Feld «norms»). */
function useRefusal() {
  const [refused, setRefused] = useState<{ field: string; msg: string } | null>(null);
  return {
    at: (f: string) => (refused && refused.field.split('.')[0] === f ? refused.msg : null),
    catch: (e: unknown) => setRefused(e instanceof ApiError && e.field ? { field: e.field, msg: e.message } : null),
    known: (fields: string[]) => !!refused && fields.includes(refused.field.split('.')[0]),
  };
}

/**
 * ►►► **Die Mappe zur Konformität eines Stücks** – einordnen, Angaben, Punkt für Punkt ein Dokument oder ein Satz. ◄◄◄
 * Der Server sagt, was es braucht und was fehlt; die Erklärung selbst entsteht am Schluss des Auftrags, aus festen Sätzen.
 */
export function PieceConformityCard({ piece, name }: { piece: number; name: string }) {
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: qk.conformity(piece), queryFn: ({ signal }) => api.pieceConformity(piece, { signal }), meta: { what: 'Konformität' },
  });
  const [open, setOpen] = useState<Open>(null);
  const c = q.data;
  if (!c || (c.locked && !c.case)) return null;      // geliefert und nie eingeordnet: hier gibt es nichts mehr zu tun
  const may = !c.locked;
  const put = (next: PieceConformity) => { qc.setQueryData(qk.conformity(piece), next); setOpen(null); };
  const row = { piece, may, onOpen: setOpen, onDone: put };
  return (
    <Card title="Konformität" jump info="Nur für Maschinen. Die Mappe sammelt die technischen Unterlagen nach der Maschinenverordnung (ab 20.1.2027). Vollständig heisst nicht richtig: Ob die Unterlagen stimmen, prüft der Mensch, der unterschreibt.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <Head c={c} />
        {!c.case && open !== 'case' && open !== 'take' && may && (
          <Steady>
            <ActionButton icon={PenLine} label="Einordnen" worded onClick={() => setOpen('case')} />
            <ActionButton icon={Copy} label="Von einem Stück übernehmen" worded onClick={() => setOpen('take')} />
          </Steady>
        )}
        {open === 'take' && <TakeOver piece={piece} onDone={put} onClose={() => setOpen(null)} />}
        {c.case && open !== 'case' && (
          <Summary label="Was es ist" text={joined([lookup(CONFORMITY_WORDS.kind, c.case.kind), c.case.reason])} entry={c.case_entry}
            point="case" {...row} />
        )}
        {open === 'case' && <CaseForm piece={piece} given={c.case ?? null} asksBefore={c.asks_before} onDone={put} onClose={() => setOpen(null)} />}
        {c.paper === 'own' && open !== 'data' && (
          <Summary label="Angaben" text={c.data ? dataText(c.data) : 'Fehlen noch'} entry={c.data_entry} missing={!c.data} point="data" {...row} />
        )}
        {open === 'data' && <DataForm piece={piece} name={name} given={c.data ?? null} norms={c.norms} onDone={put} onClose={() => setOpen(null)} />}
        {c.points.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            {c.points.map((p) => (
              <div key={p.key} style={{ borderTop: '1px solid var(--border-1)', padding: '10px 0' }}>
                {open === `p:${p.key}` ? <PointForm piece={piece} name={name} p={p} data={c.data ?? null} onDone={put} onClose={() => setOpen(null)} />
                  : <PointRow p={p} {...row} />}
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}

/** Wo es steht: was die Einordnung ergibt, wie viel fehlt, die Erklärung. */
function Head({ c }: { c: PieceConformity }) {
  const badge = STATE[c.state];
  if (!c.case) return <Quiet>Ist dieses Stück eine Maschine, ein Kran oder ein Umbau? Dann hier einordnen. Sonst braucht es nichts.</Quiet>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <span style={{ fontSize: 13 }}>{c.sentence}</span>
      {(badge || c.paper_doc != null) && (
        <span style={LINE}>{badge && <StatusBadge cfg={badge} />}{c.paper_doc != null && <ObjId value={c.paper_doc} />}</span>
      )}
      {c.locked && <Quiet>{c.locked}</Quiet>}
      {!c.locked && c.points.length > 0 && (c.missing > 0 ? <Quiet>{c.missing === 1 ? 'Ein Punkt fehlt' : `${c.missing} Punkte fehlen`} noch.</Quiet>
        : c.paper === 'own' && c.state !== 'signed' && c.state !== 'waiting' ? (
          <span style={LINE}>Die Unterlagen sind vollständig. {c.order != null ? <>Die Erklärung entsteht im Schluss des Auftrags <ObjId value={c.order} />.</>
            : 'Die Erklärung entsteht im Schluss eines Auftrags mit diesem Stück.'}</span>
        ) : null)}
      {c.alone && c.missing === 0 && !c.locked && <Quiet>Bisher hat nur eine Person die Unterlagen gesehen: die, die unterschreibt.</Quiet>}
    </div>
  );
}

const dataText = (d: Data) => joined([d.product, d.year, d.lifts ? `${d.capacity_kg} kg` : 'hebt keine Lasten', d.site || null,
  d.eu ? 'geht in die EU' : null, d.norms?.length ? d.norms.join(', ') : 'keine Norm']);

function By({ entry }: { entry: Entry }) {
  if (!entry) return null;
  const w = formatWhen(entry.at);
  return <span style={{ fontSize: 12, color: 'var(--fg-4)' }} data-tip={w.title}>{joined([entry.by, w.text])}</span>;
}

/** «Bestätigen» einer übernommenen Antwort und «Ändern» – dieselben Knöpfe an jeder Zeile. */
function Acts({ piece, point, entry, open, label, onOpen, onDone }: {
  piece: number; point: string; entry: Entry; open: Open; label: string; onOpen: (o: Open) => void; onDone: (c: PieceConformity) => void;
}) {
  const act = useAction('Nicht bestätigt.');
  return (
    <span style={{ flex: 'none', maxWidth: '100%', marginLeft: 'auto' }}>
      <Steady>
        {entry?.again && (
          <ActionButton icon={Check} label="Bestätigen" worded disabled={act.busy}
            tip={entry.confirmed ? 'Die Angaben haben sich geändert. Passt das Papier noch? Dann bestätigen.'
              : `Übernommen von Stück ${formatObjectId(entry.from_piece ?? 0)}. Ansehen, dann bestätigen.`}
            onClick={() => void act.run(async () => onDone(await api.confirmConformity(piece, point)))} />
        )}
        <ActionButton icon={PenLine} label={label} worded={!entry} onClick={() => onOpen(open)} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </span>
  );
}

function Summary({ label, text, entry, missing, point, piece, may, onOpen, onDone }: {
  label: string; text: string; entry?: Entry; missing?: boolean; point: 'case' | 'data';
  piece: number; may: boolean; onOpen: (o: Open) => void; onDone: (c: PieceConformity) => void;
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <Label missing={missing}>{label}</Label>
      <div style={LINE}>
        <span style={{ overflowWrap: 'anywhere' }}>{text}</span>
        <By entry={entry ?? null} />
        {may && <Acts piece={piece} point={point} entry={entry ?? null} open={point} label={missing ? 'Eintragen' : 'Ändern'} onOpen={onOpen} onDone={onDone} />}
      </div>
    </div>
  );
}

function PointRow({ p, piece, may, onOpen, onDone }: {
  p: Point; piece: number; may: boolean; onOpen: (o: Open) => void; onDone: (c: PieceConformity) => void;
}) {
  const Icon = p.problem ? CircleAlert : CircleCheck;
  const loads = p.key === 'load' ? [p.static_kg && `statisch ${p.static_kg} kg`, p.dynamic_kg && `dynamisch ${p.dynamic_kg} kg`]
    : p.key === 'plate' ? [p.capacity_kg && `${p.capacity_kg} kg`, p.ce ? 'mit CE' : null] : [];
  return (
    <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
      <Icon size={16} aria-label={p.problem ? 'Fehlt' : 'Beantwortet'} style={{ flex: 'none', marginTop: 2, color: p.problem ? 'var(--warning)' : 'var(--success)' }} />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0, flex: 1 }}>
        <div style={LINE}>
          <span style={{ fontWeight: 600 }} data-tip={p.hint}>{p.word}</span>
          <By entry={p.entry ?? null} />
        </div>
        {(p.documents ?? []).map((d) => <span key={d.object_id} style={{ fontSize: 13 }}><ObjId value={d.object_id} /> {d.name}</span>)}
        {(p.note || loads.some(Boolean)) && <span style={{ fontSize: 13, overflowWrap: 'anywhere' }}>{joined([...loads, p.note])}</span>}
        {p.problem && <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>{p.entry ? p.problem : p.hint}</span>}
      </div>
      {may && <Acts piece={piece} point={p.key} entry={p.entry ?? null} open={`p:${p.key}`} label={p.entry ? 'Ändern' : 'Eintragen'}
        onOpen={onOpen} onDone={onDone} />}
    </div>
  );
}

function Foot({ busy, disabled, error, label = 'Speichern', onSave, onClose }: {
  busy: boolean; disabled?: boolean; error: string | null; label?: string; onSave: () => void; onClose: () => void;
}) {
  return (
    <>
      <Steady>
        <ActionButton icon={Check} label={label} tone="primary" height={ACT_H.main} disabled={busy || disabled} onClick={onSave} />
        <ActionButton icon={X} label="Schliessen" worded height={ACT_H.main} onClick={onClose} />
      </Steady>
      {error && <ErrorText msg={error} />}
    </>
  );
}

const YES_NO = [{ value: 'yes', label: 'Ja' }, { value: 'no', label: 'Nein' }];

/** Ja oder Nein – solange nichts gewählt ist, steht «fehlt» da, und die Mappe hält dort an. */
function YesNo({ label, value, onChange, tip }: { label: string; value: boolean | null | undefined; onChange: (v: boolean) => void; tip?: string }) {
  return (
    <div>
      <Label missing={value == null}>{label}</Label>
      <div style={{ maxWidth: 220 }}><Segmented value={value == null ? '' : value ? 'yes' : 'no'} onChange={(v) => onChange(v === 'yes')} options={YES_NO} tip={tip} /></div>
    </div>
  );
}

type Form = { piece: number; onDone: (c: PieceConformity) => void; onClose: () => void };

function CaseForm({ piece, given, asksBefore, onDone, onClose }: Form & { given: Case | null; asksBefore: boolean }) {
  const [f, setF] = useState<Case>(given ?? { kind: '' });
  const set = (x: Partial<Case>) => setF((old) => ({ ...old, ...x }));
  const act = useAction('Nicht gespeichert.');
  const no = useRefusal();
  const change = f.kind === 'change';
  const minor = change && [f.unforeseen, f.risk, f.measure].includes(false);
  return (
    <div style={BOX}>
      <SelectField name="kind" label="Was ist es?" value={f.kind} required onChange={(kind) => set({ kind })} error={no.at('kind')}
        options={[...(f.kind ? [] : [{ value: '', label: 'Bitte wählen' }]), ...Object.entries(CONFORMITY_WORDS.kind).map(([value, label]) => ({ value, label }))]} />
      {change && (Object.entries(CONFORMITY_WORDS.change) as [keyof typeof CONFORMITY_WORDS.change, string][]).map(([k, w]) => (
        <YesNo key={k} label={w} value={f[k]} onChange={(v) => set({ [k]: v })} />
      ))}
      {(f.kind === 'built' || (change && !minor)) && (
        <YesNo label={`Ist es ${CONFORMITY_EXCLUDED}?`} value={f.excluded} onChange={(excluded) => set({ excluded })} />
      )}
      {asksBefore && (f.kind === 'built' || (change && !minor)) && (
        <YesNo label="Wird sie vor dem 20.1.2027 geliefert?" value={f.before} onChange={(before) => set({ before })}
          tip="Vorher gilt das alte Recht. Danach das neue, dann entsteht die Erklärung im ERP." />
      )}
      {f.kind && f.kind !== 'built' && (
        <Field name="reason" label={change ? 'Was wurde umgebaut, und warum so eingeordnet?' : 'Warum so eingeordnet?'} value={f.reason ?? ''} rows={2} required
          maxLength={1000} onChange={(reason) => set({ reason })} error={no.at('reason')} />
      )}
      <Foot busy={act.busy} disabled={!f.kind} error={no.known(['reason']) ? null : act.error} onClose={onClose}
        onSave={() => void act.run(async () => onDone(await api.setConformityCase(piece, f)), no.catch)} />
    </div>
  );
}

const EMPTY: Data = { product: '', description: '', year: null, lifts: null, capacity_kg: null, moment_nm: null, hand: false, mobile: false, fixed: null, site: null, eu: false, acts: [], more_acts: [], norms: [] };
const DATA_FIELDS = ['product', 'description', 'year', 'capacity_kg', 'moment_nm', 'fixed', 'site', 'norms', 'more_acts'];

function DataForm({ piece, name, given, norms, onDone, onClose }: Form & { name: string; given: Data | null; norms: string[] }) {
  const [f, setF] = useState<Data>({ ...EMPTY, product: name, ...(given ?? {}) });
  const set = (x: Partial<Data>) => setF((old) => ({ ...old, ...x }));
  const [normText, setNormText] = useState((given?.norms ?? norms).join('\n'));
  const [moreText, setMoreText] = useState((given?.more_acts ?? []).join('\n'));
  const act = useAction('Nicht gespeichert.');
  const no = useRefusal();
  const acts = f.acts ?? [];
  const save = () => void act.run(async () => onDone(await api.setConformityData(piece, {
    ...f, norms: lines(normText), more_acts: lines(moreText), capacity_kg: f.lifts ? f.capacity_kg : null, moment_nm: f.lifts ? f.moment_nm : null,
  })), no.catch);
  return (
    <div style={BOX}>
      <Field name="product" label="Bezeichnung auf der Erklärung" value={f.product} maxLength={200} required onChange={(product) => set({ product })}
        placeholder="Säulenschwenkkran" error={no.at('product')} />
      <Field name="description" label="Was sie tut und wofür sie gedacht ist" value={f.description} rows={3} maxLength={2000} required
        onChange={(description) => set({ description })} error={no.at('description')} />
      <div className="kt-grid2">
        <Field name="year" label="Baujahr" value={f.year == null ? '' : String(f.year)} maxLength={4} required error={no.at('year')}
          onChange={(v) => set({ year: /^\d+$/.test(v.trim()) ? Number(v) : null })} />
        <YesNo label="Hebt sie Lasten?" value={f.lifts} onChange={(lifts) => set({ lifts })} />
        {f.lifts && <>
          <Field name="capacity_kg" label="Tragfähigkeit (kg)" value={f.capacity_kg ?? ''} decimals={3} required error={no.at('capacity_kg')}
            onChange={(v) => set({ capacity_kg: amount(v) })} />
          <Field name="moment_nm" label="Kippmoment (Nm)" value={f.moment_nm ?? ''} decimals={3} error={no.at('moment_nm')}
            onChange={(v) => set({ moment_nm: amount(v) })}
            info="Last mal 9.81 mal Ausladung in Metern. Ab 1000 kg oder 40'000 Nm braucht es eine Überlastsicherung und ein Kranbuch." />
          <YesNo label="Von Hand betrieben, oder ein Greifer, eine Traverse?" value={f.hand} onChange={(hand) => set({ hand })} tip="Die statische Prüflast ist dann 1.5 statt 1.25 mal." />
        </>}
        <YesNo label="Fährt sie oder wird sie gezogen?" value={f.mobile} onChange={(mobile) => set({ mobile })} />
        <YesNo label="Wird sie fest in ein Gebäude eingebaut?" value={f.fixed} onChange={(fixed) => set({ fixed })} tip="Und erst dort zusammengebaut." />
        <YesNo label="Geht sie in die EU?" value={f.eu} onChange={(eu) => set({ eu })} tip="Dann nennt die Erklärung EU-Recht, und das Schild trägt CE. Das Land kann Erklärung und Anleitung in seiner Sprache verlangen." />
      </div>
      {f.fixed && (
        <Field name="site" label="Anschrift, wo sie eingebaut wird" value={f.site ?? ''} maxLength={300} required onChange={(site) => set({ site })} error={no.at('site')} />
      )}
      <Field name="norms" label="Angewandte Normen, je Zeile eine" value={normText} rows={3} onChange={setNormText} error={no.at('norms')}
        placeholder="EN ISO 12100:2010" info="Mit Ausgabe. Nur Teile angewandt? Dahinter schreiben, welche. Nur Normen, deren Text wir haben." />
      <div>
        <Label>Weitere Vorschriften</Label>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', fontSize: 13 }}>
          {Object.entries(CONFORMITY_WORDS.acts).map(([k, w]) => (
            <button key={k} type="button" className="erp-seg" aria-pressed={acts.includes(k)}
              onClick={() => set({ acts: acts.includes(k) ? acts.filter((x) => x !== k) : [...acts, k] })}
              style={{ padding: '6px 10px', fontSize: 13, fontWeight: 600, borderRadius: 6, cursor: 'pointer',
                border: `1px solid ${acts.includes(k) ? 'var(--accent)' : 'var(--border-2)'}`,
                background: acts.includes(k) ? 'var(--accent-soft)' : 'var(--bg-1)', color: acts.includes(k) ? 'var(--accent-ink)' : 'var(--fg-3)' }}>{w}</button>
          ))}
        </div>
        <Quiet>Mit Motor oder Steuerung gilt in der Regel die elektromagnetische Verträglichkeit, mit Funk die Funkanlage.</Quiet>
      </div>
      <Field name="more_acts" label="Seltene weitere Vorschriften, je Zeile eine" value={moreText} rows={2} onChange={setMoreText} error={no.at('more_acts')} />
      <Foot busy={act.busy} disabled={f.lifts == null || f.fixed == null} error={no.known(DATA_FIELDS) ? null : act.error} onSave={save} onClose={onClose} />
    </div>
  );
}

function TakeOver({ piece, onDone, onClose }: Form) {
  const [from, setFrom] = useState<number | null>(null);
  const act = useAction('Nicht übernommen.');
  return (
    <div style={BOX}>
      <ObjectSelect label="Von welchem Stück?" value={from} find={findPiece} kind="object" required placeholder="Nummer oder Artikel" onChange={setFrom} />
      <Quiet>Übernommen werden Einordnung, Angaben und gemeinsame Unterlagen. Probe, Schild und Prüfungen gehören zu jedem Stück selbst. Jeden Punkt danach ansehen und bestätigen.</Quiet>
      <Foot busy={act.busy} disabled={from == null} label="Übernehmen" error={act.error} onClose={onClose}
        onSave={() => void act.run(async () => onDone(await api.takeOverConformity(piece, from!)))} />
    </div>
  );
}

const DRAFT_ART = { risk: 'Risikobeurteilung', manual: 'Betriebsanleitung' } as const;

/** Der Entwurf eines Papiers mit der KI – ein angefangenes geht dort weiter, wo es stand. */
function seedOf(piece: number, name: string, p: Point, ai: boolean): DraftSeed {
  const refs = [{ object_id: piece, label: name }];
  if (!ai || !p.draft) return { art: p.word, refs };
  const machine = { piece, kind: p.draft };
  const kept = loadMachineDraft(machine);
  return { art: DRAFT_ART[p.draft], refs, compose: {
    turns: kept?.turns ?? [{ who: 'user', text: `Bitte schreibe die ${DRAFT_ART[p.draft]} aus den Unterlagen der Mappe.` }],
    current: (kept?.current ?? null) as NonNullable<DraftSeed['compose']>['current'], signers: [], machine } };
}

function PointForm({ piece, name, p, data, onDone, onClose }: Form & { name: string; p: Point; data: Data | null }) {
  const [docs, setDocs] = useState(p.documents ?? []);
  const [note, setNote] = useState(p.note ?? '');
  const [stat, setStat] = useState(p.static_kg ?? '');
  const [dyn, setDyn] = useState(p.dynamic_kg ?? '');
  const [cap, setCap] = useState(p.capacity_kg ?? '');
  const [ce, setCe] = useState<boolean | null>(p.ce ?? null);
  const [drafting, setDrafting] = useState<DraftSeed | null>(null);
  const act = useAction('Nicht gespeichert.');
  const no = useRefusal();
  const save = () => void act.run(async () => {
    const next = await api.setConformityPoint(piece, p.key, {
      documents: docs.map((d) => d.object_id), note: note.trim() || null, static_kg: amount(stat), dynamic_kg: amount(dyn), capacity_kg: amount(cap), ce,
    });
    if (p.draft) saveMachineDraft({ piece, kind: p.draft }, null);
    onDone(next);
  }, no.catch);
  return (
    <div style={BOX}>
      <div><span style={{ fontWeight: 600, fontSize: 13 }}>{p.word}</span><Quiet>{p.hint}</Quiet></div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {docs.map((d) => (
          <div key={d.object_id} style={LINE}><ObjId value={d.object_id} /> {d.name}
            <Steady><ActionButton icon={X} label="Aus der Mappe nehmen" onClick={() => setDocs(docs.filter((x) => x !== d))} /></Steady></div>
        ))}
        <ObjectSelect label={docs.length ? 'Noch ein Dokument' : 'Dokument'} value={null} find={findDocuments} required={p.must && !docs.length} placeholder="Nummer oder Name"
          error={no.at('documents')} onChange={(id, o) => { if (id && !docs.some((d) => d.object_id === id)) setDocs([...docs, { object_id: id, name: o?.name ?? '' }]); }} />
        <Steady>
          <ActionButton icon={FilePlus2} label="Neu ablegen" worded onClick={() => setDrafting(seedOf(piece, name, p, false))} />
          {p.draft && data && <ActionButton icon={Sparkles} label={loadMachineDraft({ piece, kind: p.draft }) ? 'Mit der KI weiterschreiben' : 'Mit der KI entwerfen'} worded
            tip="Sie schreibt nur aus den Unterlagen dieser Mappe. Was sie nicht belegen kann, markiert das ERP." onClick={() => setDrafting(seedOf(piece, name, p, true))} />}
        </Steady>
      </div>
      {p.key === 'load' && (
        <div className="kt-grid2">
          <Field name="static_kg" label="Statisch gehoben (kg)" value={stat} onChange={setStat} decimals={3} required error={no.at('static_kg')} />
          <Field name="dynamic_kg" label="Dynamisch gehoben (kg)" value={dyn} onChange={setDyn} decimals={3} error={no.at('dynamic_kg')} />
        </div>
      )}
      {p.key === 'plate' && (
        <div className="kt-grid2">
          {data?.lifts && <Field name="capacity_kg" label="Tragfähigkeit auf dem Schild (kg)" value={cap} onChange={setCap} decimals={3} required error={no.at('capacity_kg')} />}
          <YesNo label="Trägt es das CE-Zeichen?" value={ce} onChange={setCe} tip="Pflicht für die EU, in der Schweiz freiwillig." />
        </div>
      )}
      <Field name="note" label={p.must ? 'Bemerkung' : 'Bemerkung, oder warum es kein Dokument braucht'} value={note} rows={2} maxLength={1000} onChange={setNote} error={no.at('note')} />
      <Foot busy={act.busy} error={no.known(['documents', 'note', 'static_kg', 'dynamic_kg', 'capacity_kg']) ? null : act.error} onSave={save} onClose={onClose} />
      {drafting && <DraftSheet seed={drafting} onCancel={() => setDrafting(null)}
        onFiled={(doc) => { setDrafting(null); setDocs((old) => (old.some((d) => d.object_id === doc.object_id) ? old : [...old, { object_id: doc.object_id, name: doc.name }])); }} />}
    </div>
  );
}
