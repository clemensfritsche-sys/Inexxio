'use client';

import { useState } from 'react';
import { CircleSlash, HandCoins, Handshake, ReceiptSwissFranc, type LucideIcon } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { WORDS } from '@/lib/words';
import { Label } from '@/components/erp/controls';
import { Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { contentOf, dirtyOf, formOf, type TemplateForm } from '@/lib/template-draft';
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

/** Ein Teil des Inhalts (`draft`), wie ihn der Server schickt – ein Objekt oder nichts. */
function part(content: Template['draft'], key: string): Record<string, unknown> {
  const v = content[key];
  return v && typeof v === 'object' && !Array.isArray(v) ? v as Record<string, unknown> : {};
}

/** Ein Wert als Etikett – heute die einzige Wahl, darum keine Auswahl (R82). */
function Chip({ children }: { children: React.ReactNode }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', height: 28, padding: '0 10px',
      borderRadius: 'var(--r-md)', background: 'var(--bg-2)', color: 'var(--fg-2)', fontSize: 13, fontWeight: 600 }}>
      {children}
    </span>
  );
}

/**
 * ►►► **Der Ablauf einer Vorlage – der Entwurf der nächsten Fassung** (Zielbild 5.1, E2; D1; R1 Punkt 1). ◄◄◄
 *
 * Zuoberst der **Name** (er gehört zur Fassung), dann Start (heute eine Wahl, Etikett), die **Verrechnung** als
 * EINE Pflichtfrage mit vier Knöpfen, nichts vorbelegt (mit dem Anteil der Anzahlung in Prozent), Schritte
 * später. Darunter das Freigeben – **nur bei einer Änderung** (`lib/template-draft.dirtyOf`); vor der ersten
 * Fassung immer, der Name speichert dort selbst (`onName`). Darf ich nicht, steht das Schloss mit dem Satz des
 * Servers (R84).
 */
export function TemplateFlow({ template, form, setForm, onName, onReleased }: {
  template: Template; form: TemplateForm; setForm: (f: TemplateForm) => void;
  onName?: React.ReactNode; onReleased: (t: Template) => void;
}) {
  const start = part(template.draft, 'start');
  const pieces = lookup(TEMPLATE_WORDS.pieces, String(start.pieces ?? 'none'));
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
      <div>
        <Label>Start</Label>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {pieces && <Chip>{pieces}</Chip>}
        </div>
      </div>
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
      <div>
        <Label>Schritte</Label>
        <Quiet>Schritte kommen mit der nächsten Etappe – heute läuft ein Auftrag von Start bis Schluss.</Quiet>
      </div>
      <Release template={template} form={form} billing={billing} onReset={() => setForm(formOf(template))}
        onReleased={onReleased} />
    </div>
  );
}

/** Das Band über dem Freigeben: es ist geändert, gilt aber noch nicht. */
const BAND: React.CSSProperties = { padding: '10px 12px', borderRadius: 'var(--r-md)', background: 'var(--warning-bg)',
  color: 'var(--fg-1)', fontSize: 13 };

/**
 * **Die nächste Fassung freigeben** – nach der ersten Fassung **nur bei einer Änderung**: sonst ein stiller Satz
 * «Fassung n gilt …»; geändert ein Band «Geändert. Gilt erst, wenn Sie Fassung n+1 freigeben.», Grund, Knopf und
 * «Verwerfen» (zurück auf die jüngste Fassung). Darf ich nicht, oder fehlt die Verrechnung, steht das Schloss mit
 * genau dem Satz des Servers – kein toter Knopf. Eine Abweisung steht an ihrem Feld.
 */
function Release({ template, form, billing, onReset, onReleased }: {
  template: Template; form: TemplateForm; billing: Billing | null; onReset: () => void;
  onReleased: (t: Template) => void;
}) {
  const [reason, setReason] = useState('');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const n = template.versions.length + 1;
  const first = n === 1;
  if (!template.may_release) return <GateLock sentence={template.release_problem ?? ''} />;
  if (!first && !dirtyOf(template, form)) {
    return <Quiet>{WORDS.version} {n - 1} gilt. Ändern Sie etwas, dann entsteht {WORDS.version} {n}.</Quiet>;
  }
  if (!billing) return <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />;
  const release = async () => {
    setField(null);
    const content = contentOf(template, { ...form, billing }) as Template['draft'];
    const done = await run(() => api.releaseVersion(template.object_id, { content, reason, name: first ? null : form.name.trim() || null }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    if (done) { setReason(''); onReleased(done); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {!first && <div style={BAND} role="status">Geändert. Gilt erst, wenn Sie {WORDS.version} {n} freigeben.</div>}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000}
        placeholder={first ? 'Erste Fassung' : 'Was ändert sich und warum?'}
        error={field === 'reason' ? error : null} />
      {error && field !== 'reason' && <ErrorText msg={field === 'content.deposit_percent' ? `Anzahlung: ${error}` : error} />}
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
