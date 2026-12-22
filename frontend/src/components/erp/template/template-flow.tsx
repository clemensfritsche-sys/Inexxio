'use client';

import { useEffect, useRef, useState } from 'react';
import { CircleSlash, HandCoins, Handshake, ReceiptSwissFranc, type LucideIcon } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { TEMPLATE_WORDS } from '@/lib/vocab';
import { WORDS } from '@/lib/words';
import { Label } from '@/components/erp/controls';
import { Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { FinishChoice, StartChoice, StepsEditor } from '@/components/erp/template/template-steps';
import { DraftBand } from '@/components/erp/version-draft-note';
import { contentOf, dirtyOf, versionsText, type TemplateForm } from '@/lib/template-draft';
import type { Template } from '@/types';

/** Die Verrechnung – EINE Frage (`domain/template`, D1): Pflicht, ohne Vorbelegung. */
export type Billing = keyof typeof TEMPLATE_WORDS.billing;

/** Die Reihenfolge der Knöpfe – vom Einfachen zum Vollen. */
const BILLING_ORDER: Billing[] = ['none', 'at_end', 'offer', 'deposit'];
const BILLING_ICONS: Record<Billing, LucideIcon> = {
  none: CircleSlash, at_end: ReceiptSwissFranc, offer: Handshake, deposit: HandCoins,
};
const BILLING_TIP: Record<Billing, string> = {
  none: 'Der Auftrag stellt keine Rechnung.',
  at_end: 'Die Arbeit beginnt gleich; am Schluss die Rechnung.',
  offer: 'Zuerst die Offerte – die Arbeit beginnt mit der Zusage; am Schluss die Schlussrechnung.',
  deposit: 'Zuerst die Offerte – die Arbeit beginnt, wenn die Anzahlung bezahlt ist; am Schluss die Schlussrechnung.',
};

/**
 * ►►► **Der Ablauf einer Vorlage – der Entwurf der nächsten Fassung** (Zielbild 5.1, E2; D1; R1 Punkt 1). ◄◄◄
 *
 * Zuoberst der **Name** (er gehört zur Fassung), dann der **Start** (ohne Stück · vorhandene · neue Stücke), die
 * **Verrechnung** als EINE Pflichtfrage mit vier Knöpfen, nichts vorbelegt (mit dem Anteil der Anzahlung in
 * Prozent), die **Schritte** (E10a, `template-steps`). Darunter das Freigeben – **nur bei einer Änderung** (`lib/template-draft.dirtyOf`); vor der ersten
 * Fassung immer, der Name speichert dort selbst (`onName`). Darf ich nicht, steht das Schloss mit dem Satz des
 * Servers (R84).
 */
export function TemplateFlow({ template, form, setForm, draft, onName, onReleased }: {
  template: Template; form: TemplateForm; setForm: (f: TemplateForm) => void; draft: Draft;
  onName?: React.ReactNode; onReleased: (t: Template) => void;
}) {
  const [error, setError] = useState<{ field: string | null; msg: string | null }>({ field: null, msg: null });
  const root = useRef<HTMLDivElement>(null);
  // Der Knopf steht unten, die Lücke oft weit oben: die Seite geht zum Feld, das der Server nennt.
  useEffect(() => {
    if (!error.field) return;
    const names = error.field.split('.').map((_, i, all) => all.slice(0, all.length - i).join('.'));
    const el = names.map((n) => root.current?.querySelector(`[name="${n}"], [data-field="${n}"]`)).find(Boolean);
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [error]);
  const may = template.may_release;
  const billing = form.billing && (BILLING_ORDER as string[]).includes(form.billing) ? form.billing as Billing : null;
  return (
    <div ref={root} style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div className="kt-grid2">
        {onName ?? (
          <Field name="name" label="Name" value={form.name} onChange={(name) => setForm({ ...form, name })} maxLength={200}
            required readOnly={!may} info={`Der Name gehört zur ${WORDS.version} – er ändert sich nur mit ihr.`} />
        )}
      </div>
      <StartChoice value={form.start} onChange={(start) => setForm({ ...form, start })} may={may} />
      <div>
        <Label missing={!billing}>Verrechnung</Label>
        <div className="erp-choice" role="group" aria-label="Verrechnung">
          {BILLING_ORDER.map((k) => {
            const Icon = BILLING_ICONS[k];
            return (
              <button key={k} type="button" className="erp-choice-tile" aria-pressed={billing === k}
                disabled={!may} onClick={() => setForm({ ...form, billing: k })} data-tip={BILLING_TIP[k]}>
                <Icon size={20} aria-hidden /> {TEMPLATE_WORDS.billing[k]}
              </button>
            );
          })}
        </div>
        {billing === 'deposit' && (
          <div style={{ maxWidth: 200, marginTop: 12 }}>
            <Field name="deposit_percent" label="Anzahlung (%)" value={form.percent} onChange={(percent) => setForm({ ...form, percent })}
              decimals={0} required readOnly={!may}
              info="Der Anteil am Total brutto, ganze Zahl 1–100 – vorbelegt in der Offerte, die Anzahlungsrechnung übernimmt sie." />
          </div>
        )}
      </div>
      <StepsEditor steps={form.steps} onChange={(steps) => setForm({ ...form, steps })} may={may} error={error} />
      <FinishChoice good={form.good} papers={form.papers} start={form.start} may={may}
        error={error.field?.startsWith('content.finish') ? error.msg : null}
        onChange={(good, papers) => setForm({ ...form, good, papers })} />
      <Release template={template} form={form} billing={billing} draft={draft}
        onReleased={onReleased} onError={setError} />
    </div>
  );
}

/** Was `lib/use-version-draft` vom Entwurf sagt: geändert?, auf welcher Fassung begonnen, verwerfen. */
interface Draft { dirty: boolean; base: number; reset: () => void }

/**
 * **Die nächste Fassung freigeben** – nach der ersten Fassung **nur bei einer Änderung**: sonst ein stiller Satz
 * «Fassung n gilt …»; geändert das Band des Entwurfs (`DraftBand`, auch vor der ersten), Grund, Knopf und
 * «Verwerfen» (zurück auf die jüngste Fassung). Darf ich nicht, oder fehlt die Verrechnung, steht das Schloss mit
 * genau dem Satz des Servers – kein toter Knopf. Eine Abweisung steht an ihrem Feld **und** hier beim Knopf.
 */
function Release({ template, form, billing, draft, onReleased, onError }: {
  template: Template; form: TemplateForm; billing: Billing | null; draft: Draft;
  onReleased: (t: Template) => void; onError: (e: { field: string | null; msg: string | null }) => void;
}) {
  const [reason, setReason] = useState('');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const n = template.versions.length + 1;
  const first = n === 1;
  if (!template.may_release) return <GateLock sentence={template.release_problem ?? ''} />;
  if (!first && !dirtyOf(template, form)) {
    return <Quiet>{versionsText(template.versions)} Ändern Sie etwas, dann entsteht {WORDS.version} {n}.</Quiet>;
  }
  const discard = draft.dirty && (
    <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
      onClick={() => { setReason(''); setField(null); onError({ field: null, msg: null }); draft.reset(); }}>
      Verwerfen
    </button>
  );
  if (!billing) {
    return (
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />{discard}
      </div>
    );
  }
  const release = async () => {
    setField(null); onError({ field: null, msg: null });
    const content = contentOf(template, { ...form, billing }) as Template['draft'];
    const done = await run(() => api.releaseVersion(template.object_id, { content, reason, name: first ? null : form.name.trim() || null }),
      (e) => {
        const f = e instanceof ApiError ? e.field ?? null : null;
        setField(f);
        onError({ field: f, msg: e instanceof ApiError ? e.message : null });
      });
    if (done) { setReason(''); onReleased(done); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {draft.dirty && <DraftBand base={draft.base} latest={n - 1} />}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000}
        placeholder={first ? 'Erste Fassung' : 'Was ändert sich und warum?'}
        error={field === 'reason' ? error : null} />
      {error && field !== 'reason' && <ErrorText msg={field === 'content.deposit_percent' ? `Anzahlung: ${error}` : error} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy}
          onClick={() => void release()}>
          {WORDS.version} {n} freigeben
        </button>
        {discard}
      </div>
    </div>
  );
}
