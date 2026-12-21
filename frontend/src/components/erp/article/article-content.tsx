'use client';

import { useState } from 'react';
import { Download, Search } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { ARTICLE_WORDS, HS_RULE, MONEY_UNITS } from '@/lib/vocab';
import { SEP } from '@/lib/words';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { SearchSelect } from '@/components/erp/search-select';
import { ObjId } from '@/components/erp/obj-id';
import { Field } from '@/components/form/field';
import type { ArticleForm, OnshapeLink } from '@/lib/article-draft';

const W = ARTICLE_WORDS.fields;
const UNITS = Object.keys(MONEY_UNITS);
const GRID = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))' } as const;

/** Die Erklärung jeder Pflichtwahl – im Hover (R9). */
const TRACE_TIP: Record<keyof typeof ARTICLE_WORDS.trace, string> = {
  single: 'Jedes Stück trägt seine eigene Nummer – man weiss von jedem, woher es kommt und wo es ist.',
  lot: 'Ein Los (eine Lieferung, ein Guss) trägt eine Nummer – die Stücke darin gleich.',
  none: 'Nur die Menge zählt – Schrauben, Kleinteile.',
};
const MATURITY_TIP: Record<keyof typeof ARTICLE_WORDS.maturity, string> = {
  sample: 'Erst ein Muster – noch nicht für die Serie freigegeben.',
  series: 'Bewährt – so bauen und verkaufen wir ihn.',
};

/** Eine Pflichtwahl als Knöpfe – ohne Vorbelegung, «fehlt» an der Beschriftung, die Abweisung darunter. */
function Pick<K extends string>({ label, value, words, tips, onChange, error, readOnly }: {
  label: string; value: K | null; words: Record<K, string>; tips?: Record<K, string>;
  onChange: (v: K) => void; error?: string | null; readOnly?: boolean;
}) {
  return (
    <div>
      <Label missing={value == null}>{label}</Label>
      <Segmented value={value ?? ''} onChange={(v) => onChange(v as K)} disabled={readOnly}
        options={(Object.keys(words) as K[]).map((k) => ({ value: k, label: words[k], tip: tips?.[k] }))} />
      {error && <ErrorText msg={error} />}
    </div>
  );
}

const YES_NO = { yes: 'Ja', no: 'Nein' } as const;
const yn = (v: boolean | null): 'yes' | 'no' | null => (v == null ? null : v ? 'yes' : 'no');

/**
 * ►►► **Der Inhalt der nächsten Fassung** (R9) – Einheit, die drei Pflichtwahlen ohne Vorbelegung (Rückverfolgung,
 * sicherheitsrelevant, Reifegrad), Betriebsmittel, Spezifikation, Zoll und das Teil in Onshape. Eine Abweisung des
 * Servers steht an ihrem Feld (`content.<teil>`). ◄◄◄
 */
export function ArticleContent({ articleId, form, set, at, readOnly }: {
  articleId: number; form: ArticleForm; set: (p: Partial<ArticleForm>) => void;
  at: (field: string) => string | null; readOnly: boolean;
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div>
        <Label>{W.unit}</Label>
        <Segmented value={form.unit} onChange={(unit) => set({ unit })} disabled={readOnly}
          options={UNITS.map((u) => ({ value: u, label: u, tip: MONEY_UNITS[u as keyof typeof MONEY_UNITS].word }))} />
      </div>
      <Pick label={W.trace} value={form.trace as keyof typeof ARTICLE_WORDS.trace | null} words={ARTICLE_WORDS.trace}
        tips={TRACE_TIP} onChange={(trace) => set({ trace })} error={at('content.trace')} readOnly={readOnly} />
      <Pick label={W.safety} value={yn(form.safety)} words={YES_NO} onChange={(v) => set({ safety: v === 'yes' })}
        tips={{ yes: 'Ein Fehler daran kann Menschen gefährden – eine neue Fassung gilt erst nach einer zweiten Person.',
          no: 'Nicht sicherheitsrelevant.' }}
        error={at('content.safety')} readOnly={readOnly} />
      <Pick label={W.maturity} value={form.maturity as keyof typeof ARTICLE_WORDS.maturity | null}
        words={ARTICLE_WORDS.maturity} tips={MATURITY_TIP} onChange={(maturity) => set({ maturity })}
        error={at('content.maturity')} readOnly={readOnly} />
      <Pick label={W.asset} value={yn(form.asset)} words={YES_NO} onChange={(v) => set({ asset: v === 'yes' })}
        tips={{ yes: 'Wir nutzen oder vermieten ihn selbst – nie verkauft, nie verbraucht.', no: 'Wir verkaufen oder verbauen ihn.' }}
        readOnly={readOnly} />
      <Field name="spec" label={W.spec} value={form.spec} onChange={(spec) => set({ spec })} rows={3} maxLength={4000}
        readOnly={readOnly} placeholder="S355, verzinkt, Blech 5 mm" error={at('content.spec')} />
      <div style={GRID}>
        <Field name="hs_code" label={W.hs_code} value={form.hs_code} onChange={(hs_code) => set({ hs_code })}
          maxLength={20} info={HS_RULE} placeholder="8431.49" readOnly={readOnly} error={at('content.hs_code')} />
        <Field name="origin" label={W.origin} value={form.origin} onChange={(origin) => set({ origin })} maxLength={2}
          info="Das Ursprungsland als ISO-2, z. B. CH, DE." placeholder="CH" readOnly={readOnly} error={at('content.origin')} />
      </div>
      <OnshapePart articleId={articleId} form={form} set={set} at={at} readOnly={readOnly} />
    </div>
  );
}

/**
 * ►► **Das Teil in Onshape** – Link einfügen, «Lesen» zeigt Versionen und Teile, gewählt wird ein Teil in einer
 * Version; «STEP holen» legt den STEP-Abzug als Dokument «3D-Modell» an den Artikel und setzt ihn in den Entwurf
 * (Pflicht, sobald das Teil steht – T1). Nach dem Freigeben schreibt das ERP die Nummer ins Teil zurück. ◄◄
 */
function OnshapePart({ articleId, form, set, at, readOnly }: {
  articleId: number; form: ArticleForm; set: (p: Partial<ArticleForm>) => void;
  at: (field: string) => string | null; readOnly: boolean;
}) {
  const [url, setUrl] = useState(form.onshape?.url ?? '');
  const [look, setLook] = useState<Awaited<ReturnType<typeof api.onshapeLook>> | null>(null);
  const reading = useAction('Onshape nicht gelesen.');
  const fetching = useAction('STEP nicht geholt.');
  const link = form.onshape;
  const read = (version?: string) => void reading.run(async () => setLook(await api.onshapeLook(url.trim(), version)));
  const choose = (part: string) => {
    if (!look) return;
    const p = look.parts.find((x) => x.id === part);
    const v = look.versions.find((x) => x.id === look.version);
    const next: OnshapeLink = { url: url.trim(), version: look.version, part, document: look.document,
      version_name: v?.name, part_name: p?.name };
    set({ onshape: next, step: null });
  };
  const step = () => link && void fetching.run(async () => {
    const got = await api.articleStep(articleId, { url: link.url, version: link.version, part: link.part,
      name: link.part_name ?? null });
    set({ step: got.document.object_id });
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Field name="onshape" label={W.onshape} value={url} onChange={setUrl} maxLength={500} readOnly={readOnly}
        placeholder="https://cad.onshape.com/documents/…" info="Der Link des Part Studios – freiwillig."
        error={at('content.onshape') ?? at('content.onshape.url')}
        aside={!readOnly && url.trim() ? (
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={reading.busy} onClick={() => read()}>
            <Search size={14} aria-hidden /> Lesen
          </button>) : undefined} />
      {reading.error && <ErrorText msg={reading.error} />}
      {look && !readOnly && (
        <div style={GRID}>
          <SearchSelect label="Version" value={look.version} onChange={(v) => read(v)}
            options={look.versions.map((v) => ({ value: v.id, label: v.name }))} />
          <SearchSelect label="Teil" value={link?.version === look.version ? link.part : ''} onChange={choose}
            options={look.parts.map((p) => ({ value: p.id, label: p.number ? `${p.name} (${p.number})` : p.name }))} />
        </div>
      )}
      {link && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-2)' }}>
          <span>{link.part_name ?? link.part}{link.version_name ? `${SEP}${link.version_name}` : ''}</span>
          {form.step != null
            ? <span>{W.step} <ObjId value={form.step} /></span>
            : !readOnly && (
              <button type="button" className="erp-actbtn erp-actbtn-main" disabled={fetching.busy} onClick={step}>
                <Download size={14} aria-hidden /> STEP holen
              </button>
            )}
          {!readOnly && (
            <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => { set({ onshape: null, step: null }); setLook(null); setUrl(''); }}>
              Ohne Onshape
            </button>
          )}
        </div>
      )}
      {fetching.error && <ErrorText msg={fetching.error} />}
      {at('content.step') && <ErrorText msg={at('content.step')!} />}
      {!link && !look && <Quiet>Ohne Teil in Onshape – das ist erlaubt.</Quiet>}
    </div>
  );
}
