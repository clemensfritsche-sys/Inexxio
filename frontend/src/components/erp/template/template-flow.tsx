'use client';

import { useState } from 'react';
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
import { contentOf, dirtyOf, formOf, versionsText, type TemplateForm } from '@/lib/template-draft';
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
export function TemplateFlow({ template, form, setForm, onName, onReleased }: {
  template: Template; form: TemplateForm; setForm: (f: TemplateForm) => void;
  onName?: React.ReactNode; onReleased: (t: Template) => void;
}) {
  const [error, setError] = useState<{ field: string | null; msg: string | null }>({ field: null, msg: null });
  const may = template.may_release;
  const billing = form.billing && (BILLING_ORDER as string[]).includes(form.billing) ? form.billing as Billing : null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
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
      <Release template={template} form={form} billing={billing} onReset={() => setForm(formOf(template))}
        onReleased={onReleased} onError={setError} />
    </div>
  );
}

/** Diese Felder zeigen ihren Satz selbst, an ihrer Stelle (Schritte, Schluss) – über dem Knopf stünde er doppelt. */
const atPlace = (field: string | null) => !!field && (field.startsWith('content.steps.') || field.startsWith('content.finish'));

/** Das Band über dem Freigeben: es ist geändert, gilt aber noch nicht. */
const BAND: React.CSSProperties = { padding: '10px 12px', borderRadius: 'var(--r-md)', background: 'var(--warning-bg)',
  color: 'var(--fg-1)', fontSize: 13 };

/**
 * **Die nächste Fassung freigeben** – nach der ersten Fassung **nur bei einer Änderung**: sonst ein stiller Satz
 * «Fassung n gilt …»; geändert ein Band «Geändert. Gilt erst, wenn Sie Fassung n+1 freigeben.», Grund, Knopf und
 * «Verwerfen» (zurück auf die jüngste Fassung). Darf ich nicht, oder fehlt die Verrechnung, steht das Schloss mit
 * genau dem Satz des Servers – kein toter Knopf. Eine Abweisung steht an ihrem Feld.
 */
function Release({ template, form, billing, onReset, onReleased, onError }: {
  template: Template; form: TemplateForm; billing: Billing | null; onReset: () => void;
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
  if (!billing) return <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />;
  const release = async () => {
    setField(null); onError({ field: null, msg: null });
    const content = contentOf(template, { ...form, billing }) as Template['draft'];
    const done = await run(() => api.releaseVersion(template.object_id, { content, reason, name: first ? null : form.name.trim() || null }),
      (e) => {
        const f = e instanceof ApiError ? e.field ?? null : null;
        setField(f);
        if (atPlace(f)) onError({ field: f, msg: e instanceof ApiError ? e.message : null });
      });
    if (done) { setReason(''); onReleased(done); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {!first && <div style={BAND} role="status">Geändert. Gilt erst, wenn Sie {WORDS.version} {n} freigeben.</div>}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000}
        placeholder={first ? 'Erste Fassung' : 'Was ändert sich und warum?'}
        error={field === 'reason' ? error : null} />
      {error && field !== 'reason' && !atPlace(field) && <ErrorText msg={field === 'content.deposit_percent' ? `Anzahlung: ${error}` : error} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy}
          onClick={() => void release()}>
          {WORDS.version} {n} freigeben
        </button>
        {!first && (
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
            onClick={() => { setReason(''); setField(null); onReset(); }}>
            Verwerfen
          </button>
        )}
      </div>
    </div>
  );
}
